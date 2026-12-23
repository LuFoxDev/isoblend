"""
Blender-side entry point, started by ``isoblend render``:

    blender --background --factory-startup --python run.py -- WORK_DIR RUN_DIR

Builds the scene from RUN_DIR/config.json and WORK_DIR/manifest.json, then
renders every frame listed in the manifest as soon as its surfaces arrive in
WORK_DIR (see isoblend.exchange). Needs only bpy and Blender's bundled numpy.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

_SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import bpy  # noqa: E402

from isoblend import exchange  # noqa: E402
from isoblend.blender import geometry, materials, meshes, scene  # noqa: E402
from isoblend.config import config_from_dict  # noqa: E402
from isoblend.scene_math import to_blender  # noqa: E402


def _fmt(seconds: float) -> str:
    s = int(seconds)
    if s < 60:
        return f"{seconds:.1f}s"
    m, s = divmod(s, 60)
    return f"{m}m {s:02d}s" if m < 60 else f"{m // 60}h {m % 60:02d}m"


def _wait_for(path: Path, work: Path) -> None:
    while not path.exists():
        if (work / exchange.ABORT).exists():
            scene.log("aborted by the isoblend process")
            sys.exit(3)
        time.sleep(0.05)


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:]
    work, run_dir = Path(argv[0]), Path(argv[1])
    manifest = exchange.read_manifest(work)
    cfg = config_from_dict(json.loads((run_dir / "config.json").read_text(encoding="utf-8")))
    up = cfg.camera.up_axis

    scene.log(f"Blender {bpy.app.version_string}")
    scene.clear_scene()
    scene.configure_render(cfg.render, cfg.animation.fps, manifest["n_frames"])
    scene.setup_world(cfg.lighting)
    view = manifest["camera"]
    scene.setup_camera(view, cfg.camera)
    for i, spec in enumerate(manifest["lights"]):
        scene.add_light(spec, f"Light{i + 1}")
    geo_specs = manifest.get("geometry", [])
    for spec, (v, f) in zip(geo_specs, exchange.read_geometry(work, len(geo_specs)), strict=True):
        geometry.create_geometry(spec, to_blender(v, up), f)
    objects = []
    for spec in manifest["surfaces"]:
        mat = materials.make_material(f"{spec['name']}Mat", spec["color"], spec["alpha"], spec["material"])
        objects.append(meshes.create_surface_object(spec["name"], mat, cfg.surfaces))

    frames, n_total = manifest["frames"], manifest["n_frames"]
    t_loop = time.perf_counter()
    for i, frame in enumerate(frames):
        path = exchange.frame_file(work, frame)
        _wait_for(path, work)
        t0 = time.perf_counter()
        for obj, item in zip(objects, exchange.read_frame(path, len(objects)), strict=True):
            if item is None:
                meshes.clear_mesh(obj)
                continue
            v, f, n = item
            normals = to_blender(n, up) if n is not None and cfg.surfaces.gradient_normals else None
            meshes.set_mesh(obj, to_blender(v, up), f, normals)
        os.remove(path)
        bpy.context.scene.frame_set(frame + 1)
        if i == 0 and cfg.output.save_blend:
            blend = run_dir / "scene.blend"
            bpy.ops.wm.save_as_mainfile(filepath=str(blend), copy=True)
            scene.log(f"scene saved: {blend}")
        bpy.context.scene.render.filepath = str(run_dir / f"frame_{frame:04d}")
        bpy.ops.render.render(write_still=True)
        done = i + 1
        eta = (time.perf_counter() - t_loop) / done * (len(frames) - done)
        scene.log(f"frame {frame + 1}/{n_total} rendered in {_fmt(time.perf_counter() - t0)}"
                  + (f"  ETA {_fmt(eta)}" if done < len(frames) else ""))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        import traceback

        traceback.print_exc()
        sys.stdout.flush()
        sys.exit(1)
