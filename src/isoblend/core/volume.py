"""
Sample one field of a source onto a 3D grid as the complex amplitude Q.

Expansion conventions (see docs/CONVENTIONS.md):
    cartesian3d               Q = q̂(x, y, z)
    cartesian2d, travelling   Q = q̂(x, y) e^{iβz}
    cartesian2d, standing     Q = q̂ cos(βz)        (spanwise component: i q̂ sin(βz))
    cylindrical               Q = q̂(x, r) e^{imθ}  on an (x, r, θ) grid
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from isoblend.core.grids import CartesianGrid, CylindricalGrid
from isoblend.core.interpolate import interpolate_2d, interpolate_3d

SYSTEMS = ("cartesian3d", "cartesian2d", "cylindrical")
WAVES = ("travelling", "standing")


@dataclass
class Volume:
    grid: CartesianGrid | CylindricalGrid
    values: np.ndarray            # complex, grid.shape
    inside: np.ndarray            # bool, grid.shape — False where there is no data
    label: str = ""

    def rotate_phase(self, phi: float) -> None:
        self.values = self.values * np.exp(-1j * phi)


def _range(bounds: tuple[float, float], crop: dict, key: str) -> tuple[float, float]:
    lo, hi = bounds
    if key in crop and crop[key] is not None:
        c_lo, c_hi = crop[key]
        lo = lo if c_lo is None else max(lo, float(c_lo))
        hi = hi if c_hi is None else min(hi, float(c_hi))
    if not hi > lo:
        raise ValueError(f"Empty range for {key!r} after cropping: [{lo}, {hi}]")
    return lo, hi


def _triangles(cells: dict):
    return cells.get("triangle")


def sample_cartesian3d(points, values, resolution, crop=None, hole_factor=2.0, label="") -> Volume:
    if points.shape[1] != 3:
        raise ValueError("coordinates 'cartesian3d' needs 3D data; for 2D data use 'cartesian2d' or "
                         "'cylindrical'")
    crop = crop or {}
    axes = [np.linspace(*_range((points[:, i].min(), points[:, i].max()), crop, k), n)
            for i, (k, n) in enumerate(zip("xyz", resolution, strict=True))]
    grid = CartesianGrid(*axes)
    vals, inside = interpolate_3d(points, values, grid.points(), hole_factor=hole_factor)
    return Volume(grid, vals.reshape(grid.shape).astype(complex), inside.reshape(grid.shape), label)


def sample_cartesian2d(points, values, resolution, wavenumber: float, wave: str = "travelling",
                       spanwise: bool = False, z_range=(0.0, 1.0), crop=None, triangles=None,
                       hole_factor=2.0, label="") -> Volume:
    if points.shape[1] != 2:
        raise ValueError("coordinates 'cartesian2d' needs 2D (x, y) data")
    if wave not in WAVES:
        raise ValueError(f"wave must be one of {WAVES}, got {wave!r}")
    crop = crop or {}
    nx, ny, nz = resolution
    x = np.linspace(*_range((points[:, 0].min(), points[:, 0].max()), crop, "x"), nx)
    y = np.linspace(*_range((points[:, 1].min(), points[:, 1].max()), crop, "y"), ny)
    z = np.linspace(*_range(tuple(z_range), crop, "z"), nz)
    X, Y = np.meshgrid(x, y, indexing="ij")
    q2, inside2 = interpolate_2d(points, values, np.column_stack([X.ravel(), Y.ravel()]),
                                 triangles=triangles, hole_factor=hole_factor)
    q2 = q2.reshape(nx, ny)[:, :, None].astype(complex)
    bz = wavenumber * z[None, None, :]
    if wave == "travelling":
        Q = q2 * np.exp(1j * bz)
    elif spanwise:
        Q = 1j * q2 * np.sin(bz)
    else:
        Q = q2 * np.cos(bz)
    inside = np.broadcast_to(inside2.reshape(nx, ny)[:, :, None], Q.shape).copy()
    return Volume(CartesianGrid(x, y, z), Q, inside, label)


def sample_cylindrical(points, values, resolution, m: float, theta_range_deg=(0.0, 360.0), crop=None,
                       triangles=None, hole_factor=2.0, label="") -> Volume:
    """Data on the meridional plane (x, r = y). θ runs over theta_range_deg (endpoint included)."""
    if points.shape[1] != 2:
        raise ValueError("coordinates 'cylindrical' needs 2D meridional (x, r) data")
    crop = crop or {}
    nx, nr, nth = resolution
    x = np.linspace(*_range((points[:, 0].min(), points[:, 0].max()), crop, "x"), nx)
    r = np.linspace(*_range((max(points[:, 1].min(), 0.0), points[:, 1].max()), crop, "r"), nr)
    t0, t1 = (np.radians(float(a)) for a in theta_range_deg)
    if not t1 > t0:
        raise ValueError(f"theta_range_deg must be increasing, got {theta_range_deg}")
    theta = np.linspace(t0, t1, nth)
    X, R = np.meshgrid(x, r, indexing="ij")
    q2, inside2 = interpolate_2d(points, values, np.column_stack([X.ravel(), R.ravel()]),
                                 triangles=triangles, hole_factor=hole_factor)
    Q = q2.reshape(nx, nr)[:, :, None].astype(complex) * np.exp(1j * m * theta)[None, None, :]
    inside = np.broadcast_to(inside2.reshape(nx, nr)[:, :, None], Q.shape).copy()
    return Volume(CylindricalGrid(x, r, theta), Q, inside, label)
