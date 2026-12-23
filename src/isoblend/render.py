"""
``isoblend render``: run the pipeline here, render in a Blender subprocess.

    run_dir = <output.dir>/<name>_<timestamp>/
        config.json            the effective config (absolute paths) — used by --resume
        frame_0000.png ...
        .exchange/             surfaces handed to Blender (removed at the end)
    <output.dir>/<name>_<timestamp>.mp4      (more than one frame, ffmpeg found)
    <output.dir>/<name>_<timestamp>.png      (single frame: flattened out of run_dir)
"""

from __future__ import annotations

import dataclasses
import json
import re
import shutil
import subprocess
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np

from isoblend import exchange
from isoblend.blender_launch import find_blender
from isoblend.config import Config, config_from_dict, save_config
from isoblend.geometry import GeometryItem, build_geometry
from isoblend.pipeline import Pipeline
from isoblend.scene_math import frame_camera, studio_lights, to_blender

RUN_SCRIPT = Path(__file__).resolve().parent / "blender" / "run.py"
MAX_AHEAD = 3          # frames computed ahead of Blender


class RenderError(RuntimeError):
    pass


def quick_settings(cfg: Config) -> Config:
    """Low samples, half resolution, at most 12 frames — for a fast look."""
    cfg = dataclasses.replace(cfg)
    cfg.render = dataclasses.replace(cfg.render, samples=min(cfg.render.samples, 16),
                                     resolution=[max(16, r // 2) for r in cfg.render.resolution])
    cfg.animation = dataclasses.replace(cfg.animation, frames=min(cfg.animation.frames, 12))
    return cfg


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.+-]+", "_", name).strip("_") or "surface"


def camera_view(cfg: Config, bounds, items, geometry=()) -> tuple[dict, np.ndarray, np.ndarray]:
    """
    (view, fit_lo, fit_hi): the resolved camera in Blender coordinates (see
    scene_math.frame_camera) and the physical box it is fitted to. Used by the
    render and by the GUI preview.
    """
    fit_lo, fit_hi = bounds
    verts = [it.surface.vertices for it in items if it.surface is not None and len(it.surface.vertices)]
    if cfg.camera.fit == "scene":
        verts += [g.vertices for g in geometry]
    if cfg.camera.fit in ("scene", "surfaces") and verts:
        allv = np.vstack(verts)
        fit_lo, fit_hi = allv.min(axis=0), allv.max(axis=0)
    w, h = cfg.render.resolution
    return frame_camera(cfg.camera, fit_lo, fit_hi, w, h), fit_lo, fit_hi


def build_manifest(cfg: Config, pipe: Pipeline, first_items, frames: list[int], n_frames: int,
                   geometry: list[GeometryItem] = ()) -> dict:
    lo, hi = pipe.bounds()
    view, fit_lo, fit_hi = camera_view(cfg, (lo, hi), first_items, geometry)
    up = cfg.camera.up_axis
    lights = []
    if cfg.lighting.preset == "studio":
        radius = 0.5 * float(np.linalg.norm(fit_hi - fit_lo))
        lights += studio_lights(view["location"], view["target"], radius, cfg.lighting.intensity)
    for spec in cfg.lighting.lights:
        s = dict(spec)
        s["location"] = to_blender(s["location"], up)
        if s.get("target") is not None:
            s["target"] = to_blender(s["target"], up)
        lights.append(s)
    names: dict[str, int] = {}
    surfaces = []
    for it in first_items:
        base = _safe(it.label)
        names[base] = names.get(base, 0) + 1
        surfaces.append({"name": base if names[base] == 1 else f"{base}_{names[base]}",
                         "color": list(it.color), "alpha": it.alpha, "material": dict(it.material),
                         "layer": it.layer_index, "sign": it.sign, "level_abs": it.level_abs})
    geo = [{"name": "Geo_" + _safe(g.name), "display": g.display, "color": list(g.color), "alpha": g.alpha,
            "grid_spacing": g.grid_spacing, "roughness": g.roughness} for g in geometry]
    return {"n_frames": n_frames, "frames": frames, "camera": view, "lights": lights,
            "surfaces": surfaces, "geometry": geo, "bounds": [lo, hi]}


class _BlenderProcess:
    """Blender subprocess; forwards its own log lines and any errors."""

    def __init__(self, blender: str, work: Path, run_dir: Path, verbose: bool, log):
        cmd = [blender, "--background", "--factory-startup", "--python", str(RUN_SCRIPT),
               "--", str(work), str(run_dir)]
        self.log, self.verbose = log, verbose
        self.tail: deque[str] = deque(maxlen=40)
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                     encoding="utf-8", errors="replace", bufsize=1)
        self._thread = threading.Thread(target=self._pump, daemon=True)
        self._thread.start()

    def _pump(self) -> None:
        in_traceback = False
        for line in self.proc.stdout:
            line = line.rstrip()
            self.tail.append(line)
            in_traceback = in_traceback or line.startswith("Traceback")
            if self.verbose or in_traceback or line.startswith("[isoblend]") or "Error" in line:
                self.log(line)

    @property
    def alive(self) -> bool:
        return self.proc.poll() is None

    def wait(self) -> int:
        code = self.proc.wait()
        self._thread.join(timeout=5)
        return code

    def kill(self) -> None:
        if self.alive:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def failure(self, what: str) -> RenderError:
        return RenderError(f"{what} (exit code {self.proc.poll()}). Last Blender output:\n"
                           + "\n".join(self.tail))


def _new_run_dir(cfg: Config) -> Path:
    name = _safe(cfg.output.name or "isoblend")
    run_dir = Path(cfg.output.dir) / f"{name}_{datetime.now():%Y-%m-%d_%H-%M-%S}"
    run_dir.mkdir(parents=True, exist_ok=False)
    return run_dir


def render(cfg: Config | None = None, *, resume: str | Path | None = None, blender: str | None = None,
           quick: bool = False, verbose: bool = False, log=print) -> Path:
    """Render cfg (or resume the run folder ``resume``). Returns the video, image or run folder."""
    if resume is not None:
        run_dir = Path(resume)
        cfg = config_from_dict(json.loads((run_dir / "config.json").read_text(encoding="utf-8")))
    else:
        if cfg is None:
            raise ValueError("render() needs a config or resume=")
        if quick:
            cfg = quick_settings(cfg)
        run_dir = _new_run_dir(cfg)
        save_config(cfg, run_dir / "config.json")
    exe = find_blender(blender)
    log(f"[isoblend] run folder: {run_dir}")
    log(f"[isoblend] Blender: {exe}")

    pipe = Pipeline(cfg, log=log).load()
    log(pipe.summary())
    times = pipe.times()
    frames = [i for i in range(len(times)) if not (run_dir / f"frame_{i:04d}.png").exists()]
    if not frames:
        log("[isoblend] all frames are already rendered")
    else:
        if resume is not None:
            log(f"[isoblend] resuming: {len(frames)} of {len(times)} frames left")
        _render_frames(cfg, pipe, times, frames, run_dir, exe, verbose, log)
    return _finish(cfg, run_dir, len(times), log)


def _render_frames(cfg, pipe, times, frames, run_dir: Path, exe: str, verbose: bool, log) -> None:
    work = run_dir / ".exchange"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    first = pipe.frame(times[frames[0]])
    geometry = build_geometry(cfg, pipe, log=log)
    exchange.write_geometry(work, [(g.vertices, g.faces) for g in geometry])
    exchange.write_manifest(work, build_manifest(cfg, pipe, first, frames, len(times), geometry))
    exchange.write_frame(work, frames[0], [it.surface for it in first])

    proc = _BlenderProcess(exe, work, run_dir, verbose, log)
    ok = False
    try:
        for frame in frames[1:]:
            items = pipe.frame(times[frame])
            while len(list(work.glob("frame_*.npz"))) >= MAX_AHEAD:
                if not proc.alive:
                    raise proc.failure("Blender stopped before all frames were rendered")
                time.sleep(0.05)
            if not proc.alive:
                raise proc.failure("Blender stopped before all frames were rendered")
            exchange.write_frame(work, frame, [it.surface for it in items])
        code = proc.wait()
        missing = [f for f in frames if not (run_dir / f"frame_{f:04d}.png").exists()]
        if code != 0 or missing:
            raise proc.failure(f"Blender failed; {len(missing)} frame(s) missing")
        ok = True
    finally:
        if not ok:
            exchange.signal(work, exchange.ABORT)
            proc.kill()
        else:
            shutil.rmtree(work, ignore_errors=True)


def _finish(cfg: Config, run_dir: Path, n_frames: int, log) -> Path:
    pngs = sorted(run_dir.glob("frame_*.png"))
    if n_frames == 1 and len(pngs) == 1:
        image = run_dir.parent / (run_dir.name + ".png")
        shutil.move(str(pngs[0]), image)
        shutil.move(str(run_dir / "config.json"), run_dir.parent / f"{run_dir.name}_config.json")
        if not any(run_dir.iterdir()):
            run_dir.rmdir()
        log(f"[isoblend] image: {image}")
        return image
    if cfg.output.video and len(pngs) > 1:
        video = make_video(run_dir, cfg.animation.fps, cfg.output.ffmpeg, log)
        if video is not None:
            return video
    return run_dir


def make_video(run_dir: Path, fps: int, ffmpeg: str = "ffmpeg", log=print) -> Path | None:
    """
    frames → H.264 MP4 next to the run folder. Transparent frames are composited
    over white; full-range flags keep white white in players such as PowerPoint.
    """
    exe = shutil.which(ffmpeg) or (ffmpeg if Path(ffmpeg).is_file() else None)
    if exe is None:
        log("[isoblend] ffmpeg not found — frames kept, no video (install ffmpeg or set output.ffmpeg)")
        return None
    video = run_dir.parent / (run_dir.name + ".mp4")
    cmd = [exe, "-y", "-loglevel", "error", "-r", str(fps), "-i", str(run_dir / "frame_%04d.png"),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-color_range", "2", "-filter_complex",
           "[0:v]split[fg][bg];[bg]drawbox=c=white:t=fill[wb];[wb][fg]overlay=format=auto,"
           "scale=trunc(iw/2)*2:trunc(ih/2)*2:in_range=full:out_range=full", str(video)]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        log(f"[isoblend] ffmpeg failed:\n{res.stderr[-2000:]}")
        return None
    log(f"[isoblend] video: {video}")
    return video
