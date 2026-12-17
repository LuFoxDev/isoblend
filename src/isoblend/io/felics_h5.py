"""
Legacy FELiCS HDF5 layout (one file with coordinates and fields):

    /coordinates/x, /coordinates/y[, /coordinates/z]
    /fluctuation/0/pointData/<field>/magnitude   and   .../angle
    /meanflow/<field>/magnitude                       (real mean flow)

Newer FELiCS mode .h5 files hold only the field values; their coordinates are
referenced by the .xmf next to them, so :func:`read_felics_h5` reads that .xmf
instead when the .h5 has no /coordinates group.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from isoblend.io.mesh import MeshData
from isoblend.io.names import parse_mode_name

_MODE_GROUP = "/fluctuation/0/pointData"


def has_coordinates(path: str | Path) -> bool:
    import h5py

    with h5py.File(path, "r") as f:
        return "coordinates" in f


def list_felics_h5_fields(path: str | Path) -> list[str]:
    import h5py

    with h5py.File(path, "r") as f:
        if _MODE_GROUP in f:
            return list(f[_MODE_GROUP].keys())
        if "meanflow" in f:
            return list(f["meanflow"].keys())
    return []


def read_felics_h5(path: str | Path, fields: list[str] | None = None) -> MeshData:
    import h5py

    path = Path(path)
    if not has_coordinates(path):
        xmf = path.with_suffix(".xmf")
        if xmf.exists():
            from isoblend.io.xdmf import read_xdmf

            return read_xdmf(xmf, fields)
        raise ValueError(f"{path.name} has no /coordinates and there is no {xmf.name} next to it")

    with h5py.File(path, "r") as f:
        coords = [np.asarray(f[f"/coordinates/{c}"], dtype=float).ravel()
                  for c in ("x", "y", "z") if f"/coordinates/{c}" in f]
        points = np.column_stack(coords)
        data: dict[str, np.ndarray] = {}
        if _MODE_GROUP in f:
            group, available = f[_MODE_GROUP], list(f[_MODE_GROUP].keys())
            for name in _wanted(fields, available, path):
                mag = np.asarray(group[name]["magnitude"], dtype=float).ravel()
                ang = np.asarray(group[name]["angle"], dtype=float).ravel()
                data[name] = mag * np.exp(1j * ang)
        elif "meanflow" in f:
            group, available = f["meanflow"], list(f["meanflow"].keys())
            for name in _wanted(fields, available, path):
                data[name] = np.asarray(group[name]["magnitude"], dtype=float).ravel()
        else:
            raise ValueError(f"{path.name}: neither {_MODE_GROUP} nor /meanflow found")

    meta = {"format": "felics_h5", "path": str(path), "warnings": []}
    meta.update(parse_mode_name(path))
    return MeshData(points=points, fields=data, metadata=meta)


def _wanted(fields, available, path) -> list[str]:
    if fields is None:
        return available
    missing = [f for f in fields if f not in available]
    if missing:
        raise KeyError(f"Field(s) {missing} not in {Path(path).name}. Available: {available}")
    return list(fields)
