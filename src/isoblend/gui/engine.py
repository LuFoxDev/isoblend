"""
Preview computation, off the UI thread: the same Pipeline and geometry the
render uses, at a reduced sampling resolution. The loaded pipeline is kept as
long as the data-related settings do not change, so changing levels, colours
or the frame only re-runs marching cubes.

The requested frame is computed first; fill() then computes all other frames in
the background, so that moving the slider and playing show them at once.
"""

from __future__ import annotations

import copy
import json
import sys
import threading
import time
import traceback
from dataclasses import dataclass, field, replace

import numpy as np
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from isoblend.config import config_from_dict
from isoblend.geometry import build_geometry
from isoblend.pipeline import Pipeline


@dataclass
class PreviewResult:
    items: list
    geometry: list
    bounds: tuple
    times: list
    frame: int
    norms: list = field(default_factory=list)
    omega: float = 0.0
    summary: str = ""


def _data_key(raw: dict) -> str:
    keep = {k: raw.get(k) for k in ("sources", "coordinates", "sampling")}
    keep["layers"] = [(ly.get("source", "main"), ly.get("field"), ly.get("component"), ly.get("part", "real"),
                       ly.get("normalization", "max")) for ly in raw.get("isosurfaces", [])]
    anim = raw.get("animation", {})
    keep["anim"] = [anim.get(k) for k in ("omega", "phase_reference", "phase_offset_deg")]
    return json.dumps(keep, sort_keys=True, default=str)


def _geo_key(raw: dict) -> str:
    """Everything that changes the geometry shown in the preview; materials do not."""
    keep = {k: raw.get(k) for k in ("coordinates", "sampling", "sources")}
    geo = dict(raw.get("geometry") or {})
    geo["boundaries"] = {n: {k: v for k, v in st.items() if k != "material"}
                         for n, st in (geo.get("boundaries") or {}).items()}
    geo["step"] = [{k: v for k, v in st.items() if k != "material"} for st in geo.get("step") or []]
    keep["geometry"] = geo
    return json.dumps(keep, sort_keys=True, default=str)


def _frame_key(raw: dict, data_key: str) -> str:
    """Everything that changes the surfaces of the frames; colours and materials do not."""
    look = ("colors", "alpha", "material")
    layers = [{k: v for k, v in ly.items() if k not in look} for ly in raw.get("isosurfaces", [])]
    return data_key + json.dumps([layers, raw.get("animation")], sort_keys=True, default=str)


def _size(items: list) -> int:
    arrays = [a for it in items if it.surface is not None
              for a in (it.surface.vertices, it.surface.faces, it.surface.normals) if a is not None]
    return sum(a.nbytes for a in arrays)


def scaled(raw: dict, factor: float) -> dict:
    raw = copy.deepcopy(raw)
    res = raw.setdefault("sampling", {}).get("resolution", [200, 100, 100])
    raw["sampling"]["resolution"] = [max(8, int(round(n * factor))) for n in res]
    return raw


class PreviewEngine:
    MAX_BYTES = 1_000_000_000          # of stored frames; the rest is computed when it is shown

    def __init__(self, log):
        self.log = log
        self.frames: dict[int, list] = {}
        self.frame_key: str | None = None
        self.n_frames = 0
        self.bytes = 0
        self.full = False              # MAX_BYTES reached
        self.stopped = False
        self._requests = 0             # compute() calls that wait; fill() lets them go first
        self.pipe: Pipeline | None = None
        self.key = None
        self.geo_key = None
        self.geometry: list = []
        self.lock = threading.Lock()

    def invalidate(self) -> None:
        self.key = self.geo_key = self.frame_key = None

    # --- all frames --------------------------------------------------------

    def _frame(self, i: int, t: float) -> list:
        """Frame i, computed if it is not stored yet (needs the lock)."""
        items = self.frames.get(i)
        if items is None:
            items = self.pipe.frame(t)
            size = _size(items)
            if self.bytes + size <= self.MAX_BYTES:
                self.frames[i] = items
                self.bytes += size
            else:
                self.full = True
        return self._styled(items)

    def _styled(self, items: list) -> list:
        """Stored items with the current colours, opacities and materials."""
        layers = self.pipe.config.isosurfaces
        colors = [iter(ly.surface_colors()) for ly in layers]
        return [replace(it, color=next(colors[it.layer_index]), alpha=layers[it.layer_index].alpha,
                        material=layers[it.layer_index].material) for it in items]

    def stored(self, i: int) -> list | None:
        """Frame i if it is ready; does not wait."""
        items = self.frames.get(i) if self.frame_key is not None else None
        return None if items is None else self._styled(items)

    def ready(self) -> tuple[int, int]:
        """(stored, all) frames; (0, 0) without data."""
        if self.frame_key is None:
            return 0, 0
        return len(self.frames), self.n_frames

    def fill(self, progress=None) -> None:
        """Compute all frames that are missing. Follows changed settings; stops when the data is replaced."""
        while not self.stopped:
            while self._requests:
                time.sleep(0.002)
            with self.lock:
                if self.frame_key is None:
                    return
                missing = next((i for i in range(self.n_frames) if i not in self.frames), None)
                if missing is None or self.full:
                    return
                self._frame(missing, self.pipe.times()[missing])
                if self.full:
                    self.log(f"[preview] {len(self.frames)} of {self.n_frames} frames are kept in memory; "
                             "the others are computed when shown")
                    return
            if progress:
                progress()
            time.sleep(0.001)          # lets the window redraw

    # --- one frame ---------------------------------------------------------

    def compute(self, raw: dict, base_dir, frame: int, factor: float) -> PreviewResult:
        self._requests += 1
        self.lock.acquire()
        self._requests -= 1
        try:
            raw = scaled(raw, factor)
            cfg = config_from_dict(raw, base_dir=base_dir)
            key = _data_key(raw)
            if self.pipe is None or key != self.key:
                self.log("[preview] loading data …")
                self.pipe = Pipeline(cfg, log=self.log).load()
                self.key = key
                self.geo_key = None
            else:
                # same data: take over levels, colours, animation length
                self.pipe.config = cfg
            pipe = self.pipe
            times = pipe.times()
            frame = int(min(max(frame, 0), len(times) - 1))
            fk = _frame_key(raw, key)
            if fk != self.frame_key:
                self.frames, self.bytes, self.full = {}, 0, False
                self.n_frames, self.frame_key = len(times), fk
            items = self._frame(frame, times[frame])
            gk = _geo_key(raw)
            if gk != self.geo_key:
                try:
                    self.geometry = build_geometry(cfg, pipe, log=self.log)
                except Exception as exc:  # noqa: BLE001 — show, keep the isosurfaces
                    self.log(f"[preview] geometry failed: {exc}")
                    self.geometry = []
                self.geo_key = gk
            lo, hi = pipe.bounds()
            norms = [float(ly.norm) for ly in pipe.layers]
            return PreviewResult(items, self.geometry, (np.asarray(lo), np.asarray(hi)), times, frame, norms,
                                 float(pipe.omega), pipe.summary())
        finally:
            self.lock.release()


    def surface_ranges(self, raw: dict, base_dir, frame: int, factor: float) -> dict | None:
        """Box around the isosurfaces of all frames, per crop direction (x, y, z or x, r).

        {} without a surface, None if the settings changed meanwhile.
        """
        n = len(self.compute(raw, base_dir, frame, factor).times)
        small = scaled(raw, factor)
        key = _frame_key(small, _data_key(small))
        cylindrical = small.get("coordinates", {}).get("system") == "cylindrical"
        lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
        for i in range(n):
            while self._requests:
                time.sleep(0.002)
            with self.lock:
                if self.stopped or self.frame_key != key:
                    return None
                items = self._frame(i, self.pipe.times()[i])
            for it in items:
                if it.surface is None or not len(it.surface.vertices):
                    continue
                v = np.asarray(it.surface.vertices)
                if cylindrical:
                    v = np.column_stack([v[:, 0], np.hypot(v[:, 1], v[:, 2])])
                d = v.shape[1]
                lo[:d], hi[:d] = np.minimum(lo[:d], v.min(axis=0)), np.maximum(hi[:d], v.max(axis=0))
        names = "xr" if cylindrical else "xyz"
        return {k: (float(a), float(b)) for k, a, b in zip(names, lo, hi, strict=False) if a <= b}


def warm_up() -> None:
    """Load the numerical libraries (about a second) before the first file is opened."""
    import h5py  # noqa: F401
    import scipy.interpolate  # noqa: F401
    import scipy.spatial  # noqa: F401
    import skimage.measure

    ramp = np.arange(27.0).reshape(3, 3, 3)
    skimage.measure.marching_cubes(ramp, 13.5)


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(str)


class Task(QRunnable):
    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args
        self.signals = _Signals()

    def run(self) -> None:
        try:
            result = self.fn(*self.args)
        except Exception as exc:  # noqa: BLE001 — reported in the GUI
            tb = traceback.format_exc(limit=6)
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}\n{tb}")
            return
        self.signals.done.emit(result)


_ALIVE: set[Task] = set()      # keep tasks (and their signal objects) alive until they report


def run_task(fn, *args, done=None, failed=None) -> Task:
    t = Task(fn, *args)
    t.setAutoDelete(False)
    _ALIVE.add(t)
    t.signals.done.connect(lambda *_: _ALIVE.discard(t))
    t.signals.failed.connect(lambda *_: _ALIVE.discard(t))
    if done:
        t.signals.done.connect(done)
    if failed:
        t.signals.failed.connect(failed)
    else:
        t.signals.failed.connect(lambda e: print(e, file=sys.stderr))
    QThreadPool.globalInstance().start(t)
    return t
