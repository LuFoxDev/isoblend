"""Isosurface extraction (marching cubes) on Cartesian and cylindrical grids."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from isoblend.core.grids import CartesianGrid, CylindricalGrid


@dataclass
class Surface:
    vertices: np.ndarray            # float (n, 3), physical coordinates
    faces: np.ndarray               # int (m, 3)
    normals: np.ndarray | None = None   # float (n, 3), unit, physical (Cartesian grids only)

    @property
    def n_faces(self) -> int:
        return int(len(self.faces))


def smooth(values: np.ndarray, grid, sigma: float) -> np.ndarray:
    """Gaussian pre-filter (sigma in voxels); periodic along θ for a full cylindrical turn."""
    from scipy.ndimage import gaussian_filter

    if sigma <= 0:
        return values
    if isinstance(grid, CylindricalGrid) and grid.full_turn:
        # the last θ sample duplicates the first: filter one period, then re-append it
        core = gaussian_filter(values[:, :, :-1], sigma=sigma, mode=("nearest", "nearest", "wrap"))
        return np.concatenate([core, core[:, :, :1]], axis=2)
    return gaussian_filter(values, sigma=sigma, mode="nearest")


def extract(values: np.ndarray, level: float, grid: CartesianGrid | CylindricalGrid,
            sigma: float = 0.0) -> Surface | None:
    """
    Surface values == level, oriented towards increasing values. Returns None
    when the field does not reach the level. For a dual (±) pair call
    ``extract(-values, level, ...)`` for the negative surface.
    """
    from skimage.measure import marching_cubes

    v = np.where(np.isfinite(values), values, 0.0)
    v = smooth(v, grid, sigma)
    if not (v.min() < level < v.max()):
        return None
    try:
        verts_idx, faces, normals_idx, _ = marching_cubes(v, level=level, allow_degenerate=False)
    except (ValueError, RuntimeError):
        return None
    if len(verts_idx) == 0:
        return None

    verts = grid.to_world(verts_idx)
    normals = None
    if isinstance(grid, CartesianGrid):
        spacing = grid.spacing.copy()
        spacing[spacing == 0] = 1.0
        n = normals_idx / spacing
        normals = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-300)
    surf = Surface(verts, faces.astype(np.int64), normals)
    if isinstance(grid, CylindricalGrid):
        surf = weld(surf, tol=1e-9 * max(float(np.ptp(verts)), 1e-30))
    return surf if surf.n_faces else None


def weld(surface: Surface, tol: float) -> Surface:
    """
    Merge vertices closer than ``tol`` and drop faces that become degenerate —
    closes the θ seam and the r = 0 axis of surfaces from a cylindrical grid.
    """
    keys = np.round(surface.vertices / tol).astype(np.int64)
    _, first, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    inverse = inverse.ravel()
    faces = inverse[surface.faces]
    ok = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 2] != faces[:, 0])
    normals = surface.normals[first] if surface.normals is not None else None
    return Surface(surface.vertices[first], faces[ok], normals)
