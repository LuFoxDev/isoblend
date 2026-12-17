"""Reconstruct a full domain from half-domain data by mirroring across a symmetry plane."""

from __future__ import annotations

import numpy as np

from isoblend.io.mesh import MeshData

AXES = {"x": 0, "y": 1, "z": 2}
MODES = ("sym", "antisym")


def mirror(
    mesh: MeshData,
    axis: str = "z",
    position: float | None = None,
    mode: str = "sym",
    normal_components: tuple[str, ...] | list[str] = ("uz", "w"),
) -> MeshData:
    """
    Mirror every point across the plane ``<axis> = position`` (default: the
    data's own maximum along that axis) and append the mirror image.

    mode "sym"     : the velocity component normal to the plane changes sign,
                     everything else is copied (symmetric mode / mean flow).
    mode "antisym" : the opposite — the normal component is copied, everything
                     else changes sign (antisymmetric mode).

    The normal component is column ``axis`` of a vector field, or a scalar field
    whose name is in ``normal_components``. Mirrored points that lie on the
    plane are dropped (they would duplicate the originals).
    """
    if mode not in MODES:
        raise ValueError(f"symmetry mode must be one of {MODES}, got {mode!r}")
    a = AXES[axis]
    if a >= mesh.dim:
        raise ValueError(f"Cannot mirror {mesh.dim}D data across a plane normal to {axis!r}")

    coord = mesh.points[:, a]
    pos = float(coord.max()) if position is None else float(position)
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
    meta["mirrored"] = {"axis": axis, "position": pos, "mode": mode}
    return MeshData(points=np.vstack([mesh.points, pts_m]), fields=fields, cells={}, metadata=meta)
