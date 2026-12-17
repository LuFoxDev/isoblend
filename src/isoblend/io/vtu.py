"""
VTU (and any other meshio-readable) point data.

Complex fields are recognised as pairs of point arrays named
<name>_real/<name>_imag, <name>_re/<name>_im (any case) and returned as one
complex array <name>. Vector arrays keep their (N, k) shape. A constant z
coordinate makes the data 2D.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np

from isoblend.io.mesh import MeshData
from isoblend.io.xdmf import _drop_flat_z

_PAIRS = (("_real", "_imag"), ("_real", "_imaginary"), ("_re", "_im"))


def long_path(path: str | Path) -> str:
    r"""Prefix with \\?\ on Windows so paths over MAX_PATH (260 chars) open."""
    p = os.path.abspath(str(path))
    if os.name != "nt" or len(p) < 260 or p.startswith("\\\\?\\"):
        return p
    if p.startswith("\\\\"):
        return "\\\\?\\UNC\\" + p[2:]
    return "\\\\?\\" + p


def pair_complex(arrays: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Merge real/imag pairs into complex arrays; other arrays are passed through."""
    out: dict[str, np.ndarray] = {}
    used: set[str] = set()
    lower = {k.lower(): k for k in arrays}
    for name in arrays:
        for re_suf, im_suf in _PAIRS:
            if name.lower().endswith(re_suf):
                base = name[: -len(re_suf)]
                im_name = lower.get((base + im_suf).lower())
                if im_name is not None and arrays[name].shape == arrays[im_name].shape:
                    out[base] = np.asarray(arrays[name], float) + 1j * np.asarray(arrays[im_name], float)
                    used.update((name, im_name))
                    break
    for name, arr in arrays.items():
        if name not in used:
            out[name] = np.asarray(arr)
    return out


def list_vtu_fields(path: str | Path) -> list[str]:
    import meshio

    return list(pair_complex(dict(meshio.read(long_path(path)).point_data)))


def read_vtu(path: str | Path, fields: list[str] | None = None) -> MeshData:
    import meshio

    mesh = meshio.read(long_path(path))
    data = pair_complex(dict(mesh.point_data))
    if fields is not None:
        missing = [f for f in fields if f not in data]
        if missing:
            raise KeyError(f"Field(s) {missing} not in {Path(path).name}. Available: {list(data)}")
        data = {f: data[f] for f in fields}
    for k, v in data.items():
        if v.ndim == 2 and v.shape[1] == 1:
            data[k] = v[:, 0]

    points, flat = _drop_flat_z(np.asarray(mesh.points, dtype=float))
    cells = {}
    for block in mesh.cells:
        cells.setdefault(block.type, []).append(np.asarray(block.data))
    cells = {k: np.concatenate(v) for k, v in cells.items()}
    meta = {"format": "vtu", "path": str(path), "warnings": [], "omega": None}
    if flat is not None:
        meta["flat_z"] = flat
    return MeshData(points=points, fields=data, cells=cells, metadata=meta)
