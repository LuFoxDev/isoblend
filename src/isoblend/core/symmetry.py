"""Reconstruct a full domain from half-domain data by mirroring across a symmetry plane."""

from __future__ import annotations

import numpy as np

from isoblend.io.mesh import MeshData

AXES = {"x": 0, "y": 1, "z": 2}
MODES = ("sym", "antisym")
# names of the scalar fields holding the velocity component normal to a plane <axis> = const
NORMAL_COMPONENTS = {"x": ("ux", "u"), "y": ("uy", "ur", "v"), "z": ("uz", "w")}


def plane_position(coord: np.ndarray, position: float | str | None) -> float:
    """Position of the plane: a number, "min" or "max" of the data (None = "max")."""
    if position is None or position == "max":
        return float(np.max(coord))
    if position == "min":
        return float(np.min(coord))
    return float(position)


def data_side(coord: np.ndarray, position: float) -> int:
    """+1 / -1: all data lies above / below the plane; 0: the plane cuts through the data."""
    tol = 1e-9 * max(float(np.ptp(coord)), 1e-30)
    if coord.min() >= position - tol:
        return 1
    return -1 if coord.max() <= position + tol else 0


def mirror(
    mesh: MeshData,
    axis: str = "z",
    position: float | str | None = None,
    mode: str = "sym",
    normal_components: tuple[str, ...] | list[str] | None = None,
) -> MeshData:
    """
    Mirror every point across the plane ``<axis> = position`` (a number, "min"
    or "max" of the data along that axis; default "max") and append the mirror
    image.

    mode "sym"     : the velocity component normal to the plane changes sign,
                     everything else is copied (symmetric mode / mean flow).
    mode "antisym" : the opposite — the normal component is copied, everything
                     else changes sign (antisymmetric mode).

    The normal component is column ``axis`` of a vector field, or a scalar field
    whose name is in ``normal_components`` (default: the usual names for this
    axis, NORMAL_COMPONENTS). Mirrored points that lie on the
    plane are dropped (they would duplicate the originals).
    """
    if mode not in MODES:
        raise ValueError(f"symmetry mode must be one of {MODES}, got {mode!r}")
    a = AXES[axis]
    if a >= mesh.dim:
        raise ValueError(f"Cannot mirror {mesh.dim}D data across a plane normal to {axis!r}")

    coord = mesh.points[:, a]
    pos = plane_position(coord, position)
    if normal_components is None:
        normal_components = NORMAL_COMPONENTS[axis]
    scale = max(float(np.ptp(mesh.points)), 1e-30)
    keep = np.abs(coord - pos) > 1e-9 * scale

    pts_m = mesh.points[keep].copy()
    pts_m[:, a] = 2.0 * pos - pts_m[:, a]

    flip_all = mode == "antisym"
    fields = {}
    for name, arr in mesh.fields.items():
        m = arr[keep].copy()
        if arr.ndim == 1:
            normal = name in normal_components
            if normal != flip_all:
                m = -m
        else:
            if flip_all:
                m = -m
            if a < arr.shape[1]:
                m[:, a] = -m[:, a]
        fields[name] = np.concatenate([arr, m], axis=0)

    meta = dict(mesh.metadata)
    meta["mirrored"] = {"axis": axis, "position": pos, "mode": mode, "side": data_side(coord, pos)}
    return MeshData(points=np.vstack([mesh.points, pts_m]), fields=fields, cells={}, metadata=meta)
