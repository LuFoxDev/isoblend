"""
Hand-over of computed isosurfaces from the isoblend process to Blender.

The isoblend process (any Python with the scientific stack) runs the pipeline
and writes one ``frame_NNNN.npz`` per frame into a work folder; the Blender
process (only its bundled numpy needed) reads, renders and deletes them. So
nothing has to be installed into Blender's Python, and contouring of the next
frames overlaps with rendering.

Files in the work folder:
    manifest.json      scene description: surfaces (one Blender object each),
                       physical bounds, frames to render
    geometry.npz       v<k>, f<k> per geometry object k (static)
    frame_NNNN.npz     v<k>, f<k>[, n<k>] per surface k that exists this frame
    done / abort       written by the producer at the end / on failure
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

MANIFEST = "manifest.json"
GEOMETRY = "geometry.npz"
ABORT = "abort"


def frame_file(work_dir: str | Path, frame: int) -> Path:
    return Path(work_dir) / f"frame_{frame:04d}.npz"


def write_manifest(work_dir: str | Path, manifest: dict) -> None:
    Path(work_dir).mkdir(parents=True, exist_ok=True)
    _atomic_text(Path(work_dir) / MANIFEST, json.dumps(manifest, indent=2, default=_jsonable))


def read_manifest(work_dir: str | Path) -> dict:
    return json.loads((Path(work_dir) / MANIFEST).read_text(encoding="utf-8"))


def write_frame(work_dir: str | Path, frame: int, surfaces: list) -> Path:
    """surfaces: list (same order as the manifest) of isoblend.core.contour.Surface or None."""
    arrays = {}
    for k, s in enumerate(surfaces):
        if s is None:
            continue
        arrays[f"v{k}"] = np.asarray(s.vertices, dtype=np.float32)
        arrays[f"f{k}"] = np.asarray(s.faces, dtype=np.int32)
        if s.normals is not None:
            arrays[f"n{k}"] = np.asarray(s.normals, dtype=np.float32)
    target = frame_file(work_dir, frame)
    tmp = target.with_name(target.stem + ".tmp.npz")
    np.savez(tmp, **arrays)
    os.replace(tmp, target)
    return target


def write_geometry(work_dir: str | Path, meshes: list[tuple]) -> None:
    """meshes: [(vertices, faces)] in manifest order."""
    arrays = {}
    for k, (v, f) in enumerate(meshes):
        arrays[f"v{k}"] = np.asarray(v, dtype=np.float32)
        arrays[f"f{k}"] = np.asarray(f, dtype=np.int32)
    np.savez(Path(work_dir) / GEOMETRY, **arrays)


def read_geometry(work_dir: str | Path, n: int) -> list[tuple]:
    if n == 0:
        return []
    with np.load(Path(work_dir) / GEOMETRY) as data:
        return [(data[f"v{k}"], data[f"f{k}"]) for k in range(n)]


def read_frame(path: str | Path, n_surfaces: int) -> list[tuple | None]:
    """[(vertices, faces, normals|None) or None] per surface."""
    with np.load(path) as data:
        out = []
        for k in range(n_surfaces):
            if f"v{k}" not in data:
                out.append(None)
                continue
            out.append((data[f"v{k}"], data[f"f{k}"], data[f"n{k}"] if f"n{k}" in data else None))
    return out


def signal(work_dir: str | Path, name: str, text: str = "") -> None:
    _atomic_text(Path(work_dir) / name, text)


def _atomic_text(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _jsonable(obj):
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (np.floating, np.integer)):
        return obj.item()
    if isinstance(obj, tuple):
        return list(obj)
    raise TypeError(f"not JSON serialisable: {type(obj).__name__}")
