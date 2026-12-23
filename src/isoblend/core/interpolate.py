"""
Interpolation of point data onto sample points, with masking of everything
outside the data (holes such as an airfoil or cylinder interior, and the region
beyond the domain).

* Structured tensor-product sources → exact linear interpolation.
* 2D unstructured → linear (barycentric) on a Delaunay triangulation. Delaunay
  also triangulates across holes; a simplex is discarded when its longest edge
  exceeds ``hole_factor`` × the local mesh spacing at its vertices (taken from
  the mesh's own triangles if given, else from nearest neighbours).
* 3D unstructured → inverse-distance weighting of the k nearest points; a sample
  is outside when its nearest point is farther than ``hole_factor`` × the local
  spacing there.

All functions return ``(values, inside)``; values outside are 0.
"""

from __future__ import annotations

import hashlib

import numpy as np


def _structured_axes(points: np.ndarray):
    """(axes, order) if the points form a full tensor-product grid, else None."""
    axes = [np.unique(points[:, i]) for i in range(points.shape[1])]
    if int(np.prod([len(a) for a in axes])) != points.shape[0] or min(len(a) for a in axes) < 2:
        return None
    order = np.lexsort(points.T[::-1])   # sort by first axis, then second, ...
    return axes, order


def _regular(axes, order, values, targets):
    from scipy.interpolate import RegularGridInterpolator

    shape = tuple(len(a) for a in axes)
    vals = values[order].reshape(shape)
    out = np.zeros(len(targets), dtype=np.result_type(values, float))
    parts = [("real", 1.0), ("imag", 1j)] if np.iscomplexobj(values) else [("real", 1.0)]
    for part, factor in parts:
        interp = RegularGridInterpolator(axes, getattr(vals, part), bounds_error=False, fill_value=0.0)
        out = out + factor * interp(targets)
    inside = np.all([(targets[:, i] >= a[0]) & (targets[:, i] <= a[-1]) for i, a in enumerate(axes)], axis=0)
    return out, inside


def _knn_spacing(points: np.ndarray, k: int) -> np.ndarray:
    from scipy.spatial import cKDTree

    k = min(k, len(points))
    d, _ = cKDTree(points).query(points, k=k, workers=-1)
    return d[:, -1] if d.ndim == 2 else d


def _triangle_spacing(points: np.ndarray, triangles: np.ndarray) -> np.ndarray:
    h = np.zeros(len(points))
    for a, b in ((0, 1), (1, 2), (2, 0)):
        L = np.linalg.norm(points[triangles[:, a]] - points[triangles[:, b]], axis=1)
        np.maximum.at(h, triangles[:, a], L)
        np.maximum.at(h, triangles[:, b], L)
    return h


def _barycentric_transforms(points: np.ndarray, simplices: np.ndarray) -> np.ndarray:
    """scipy's Delaunay.transform for 2D (it computes this one triangle at a time, which is slow)."""
    r = points[simplices[:, 2]]
    a, b = points[simplices[:, 0]] - r, points[simplices[:, 1]] - r
    det = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    size = np.maximum((a**2).sum(axis=1), (b**2).sum(axis=1))
    det[np.abs(det) <= 1000 * np.finfo(float).eps * size] = np.nan      # degenerate: never contains a point
    out = np.empty((len(simplices), 3, 2))
    out[:, 0] = np.column_stack([b[:, 1], -b[:, 0]]) / det[:, None]
    out[:, 1] = np.column_stack([-a[:, 1], a[:, 0]]) / det[:, None]
    out[:, 2] = r
    return out


_TRIANGULATIONS: dict[bytes, object] = {}      # the last few; fields of one mesh share theirs


def _delaunay(points: np.ndarray):
    from scipy.spatial import Delaunay

    key = hashlib.sha1(np.ascontiguousarray(points).tobytes()).digest()
    tri = _TRIANGULATIONS.get(key)
    if tri is None:
        tri = Delaunay(points)
        # private attribute; if scipy ever renames it, this has no effect and scipy computes its own
        tri._transform = _barycentric_transforms(points, tri.simplices)
        while len(_TRIANGULATIONS) >= 4:
            _TRIANGULATIONS.pop(next(iter(_TRIANGULATIONS)), None)
        _TRIANGULATIONS[key] = tri
    return tri


def interpolate_2d(points, values, targets, triangles=None, hole_factor: float = 2.0):
    """Interpolate (N,) values at (N, 2) points onto (M, 2) targets."""
    points = np.asarray(points, float)
    targets = np.asarray(targets, float)
    values = np.asarray(values)
    structured = _structured_axes(points)
    if structured is not None:
        return _regular(*structured, values, targets)

    tri = _delaunay(points)
    simplices = tri.simplices
    if triangles is not None and len(triangles):
        h = _triangle_spacing(points, np.asarray(triangles))
        missing = h == 0
        if missing.any():
            h[missing] = _knn_spacing(points, 7)[missing]
    else:
        h = _knn_spacing(points, 7)
    corners = points[simplices]
    longest = np.max([np.linalg.norm(corners[:, a] - corners[:, b], axis=1)
                      for a, b in ((0, 1), (1, 2), (2, 0))], axis=0)
    bad = longest > hole_factor * h[simplices].max(axis=1)

    s = tri.find_simplex(targets)
    inside = s >= 0
    inside[inside] &= ~bad[s[inside]]
    out = np.zeros(len(targets), dtype=np.result_type(values, float))
    si = s[inside]
    T = tri.transform[si, :2]
    b = np.einsum("nij,nj->ni", T, targets[inside] - tri.transform[si, 2])
    w = np.column_stack([b, 1.0 - b.sum(axis=1)])
    out[inside] = (values[simplices[si]] * w).sum(axis=1)
    return out, inside


def interpolate_3d(points, values, targets, k: int = 8, hole_factor: float = 2.0, chunk: int = 400_000):
    """Interpolate (N,) values at (N, 3) points onto (M, 3) targets."""
    from scipy.spatial import cKDTree

    points = np.asarray(points, float)
    targets = np.asarray(targets, float)
    values = np.asarray(values)
    structured = _structured_axes(points)
    if structured is not None:
        return _regular(*structured, values, targets)

    k = min(k, len(points))
    tree = cKDTree(points)
    h = _knn_spacing(points, 9)
    out = np.zeros(len(targets), dtype=np.result_type(values, float))
    inside = np.zeros(len(targets), dtype=bool)
    for start in range(0, len(targets), chunk):
        sl = slice(start, start + chunk)
        d, idx = tree.query(targets[sl], k=k, workers=-1)
        if d.ndim == 1:
            d, idx = d[:, None], idx[:, None]
        ok = d[:, 0] <= hole_factor * h[idx[:, 0]]
        w = 1.0 / np.maximum(d, 1e-300) ** 2
        exact = d[:, 0] == 0.0
        w[exact] = 0.0
        w[exact, 0] = 1.0
        vals = (values[idx] * w).sum(axis=1) / w.sum(axis=1)
        vals[~ok] = 0.0
        out[sl] = vals
        inside[sl] = ok
    return out, inside
