"""
Boundary lines / triangles → 3D triangle meshes in physical coordinates, and
clipping to the crop box (bpy-free).
"""

from __future__ import annotations

import math

import numpy as np


def _dedupe(points: np.ndarray, cells: np.ndarray, decimals: int = 9) -> tuple[np.ndarray, np.ndarray]:
    scale = max(float(np.ptp(points)) if len(points) else 1.0, 1e-30)
    key = np.round(points / scale, decimals)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    cells = inv.ravel()[cells]
    keep = np.all(cells[:, :1] != cells[:, 1:], axis=1)       # drop collapsed cells
    if cells.shape[1] == 3:
        keep &= cells[:, 1] != cells[:, 2]
    return points[first], cells[keep]


def clip_segments(points: np.ndarray, segs: np.ndarray, lo, hi) -> tuple[np.ndarray, np.ndarray]:
    """Liang–Barsky clipping of 2D segments to the box [lo, hi]."""
    p0, p1 = points[segs[:, 0]], points[segs[:, 1]]
    d = p1 - p0
    t0, t1 = np.zeros(len(segs)), np.ones(len(segs))
    ok = np.ones(len(segs), bool)
    for ax in range(2):
        for p, q in ((-d[:, ax], p0[:, ax] - lo[ax]), (d[:, ax], hi[ax] - p0[:, ax])):
            par = np.abs(p) < 1e-300
            ok &= ~(par & (q < 0))
            with np.errstate(divide="ignore", invalid="ignore"):
                r = np.where(par, 0.0, q / np.where(par, 1.0, p))
            t0 = np.where(~par & (p < 0), np.maximum(t0, r), t0)
            t1 = np.where(~par & (p > 0), np.minimum(t1, r), t1)
    ok &= t0 <= t1
    a = p0[ok] + t0[ok, None] * d[ok]
    b = p0[ok] + t1[ok, None] * d[ok]
    pts = np.vstack([a, b])
    n = len(a)
    return _dedupe(pts, np.column_stack([np.arange(n), np.arange(n) + n]))


def extrude(points2d: np.ndarray, segs: np.ndarray, z0: float, z1: float) -> tuple[np.ndarray, np.ndarray]:
    """Lines in (x, y) → wall surfaces from z0 to z1."""
    n = len(points2d)
    v = np.vstack([np.column_stack([points2d, np.full(n, z0)]), np.column_stack([points2d, np.full(n, z1)])])
    a, b = segs[:, 0], segs[:, 1]
    f = np.vstack([np.column_stack([a, b, b + n]), np.column_stack([a, b + n, a + n])])
    return v, f


def revolve(points2d: np.ndarray, segs: np.ndarray, theta_range_deg=(0.0, 360.0),
            step_deg: float = 2.5) -> tuple[np.ndarray, np.ndarray]:
    """Lines in (x, r) → surfaces of revolution (x, r cos θ, r sin θ) over the θ range."""
    t0, t1 = (math.radians(a) for a in theta_range_deg)
    full = math.isclose(abs(t1 - t0), 2 * math.pi, rel_tol=1e-9)
    n_t = max(2, int(math.ceil(abs(math.degrees(t1 - t0)) / step_deg)) + 1)
    theta = np.linspace(t0, t1, n_t)
    if full:
        theta = theta[:-1]
    m, n = len(theta), len(points2d)
    x, r = points2d[:, 0], np.maximum(points2d[:, 1], 0.0)
    v = np.column_stack([np.tile(x, m), np.outer(np.cos(theta), r).ravel(),
                         np.outer(np.sin(theta), r).ravel()])
    faces = []
    n_steps = m if full else m - 1
    for k in range(n_steps):
        k2 = (k + 1) % m
        a0, b0 = segs[:, 0] + k * n, segs[:, 1] + k * n
        a1, b1 = segs[:, 0] + k2 * n, segs[:, 1] + k2 * n
        faces += [np.column_stack([a0, b0, b1]), np.column_stack([a0, b1, a1])]
    f = np.vstack(faces)
    return _dedupe(v, f)                     # welds the axis (r = 0) points


def clip_triangles(v: np.ndarray, f: np.ndarray, lo, hi) -> tuple[np.ndarray, np.ndarray]:
    """Cut a triangle mesh to the box [lo, hi] (exact plane cuts; new vertices on the box faces)."""
    v = np.asarray(v, float)
    f = np.asarray(f, np.int64)
    for ax in range(3):
        for sign, bound in ((1.0, lo[ax]), (-1.0, hi[ax])):
            if bound is None or not np.isfinite(bound):
                continue
            v, f = _clip_plane(v, f, ax, sign, float(bound))
            if len(f) == 0:
                return v[:0], f
    used = np.unique(f)
    remap = np.full(len(v), -1, np.int64)
    remap[used] = np.arange(len(used))
    return v[used], remap[f]


def _clip_plane(v, f, ax, sign, bound):
    """Keep the side sign * (coord - bound) >= 0."""
    return _clip_signed(v, f, sign * (v[:, ax] - bound))


def _clip_signed(v, f, d):
    """Keep the part where d (one value per vertex, linear in between) is >= 0."""
    inside = d[f] >= 0
    n_in = inside.sum(axis=1)
    keep = f[n_in == 3]
    partial = np.flatnonzero((n_in > 0) & (n_in < 3))
    if len(partial) == 0:
        return v, keep
    new_v, new_f = [], []
    base = len(v)
    cache: dict[tuple[int, int], int] = {}

    def cut(i, j):
        key = (min(i, j), max(i, j))
        if key not in cache:
            t = d[i] / (d[i] - d[j])
            new_v.append(v[i] + t * (v[j] - v[i]))
            cache[key] = base + len(new_v) - 1
        return cache[key]

    for k in partial:
        tri = f[k]
        poly = []
        for e in range(3):
            i, j = int(tri[e]), int(tri[(e + 1) % 3])
            if d[i] >= 0:
                poly.append(i)
            if (d[i] >= 0) != (d[j] >= 0):
                poly.append(cut(i, j))
        for e in range(1, len(poly) - 1):
            new_f.append((poly[0], poly[e], poly[e + 1]))
    v2 = np.vstack([v, np.array(new_v)]) if new_v else v
    f2 = np.vstack([keep, np.array(new_f, np.int64)]) if new_f else keep
    return v2, f2


def cut_sector(v: np.ndarray, f: np.ndarray, theta_range_deg) -> tuple[np.ndarray, np.ndarray]:
    """Keep the part of a triangle mesh with θ in the range (y = r cos θ, z = r sin θ)."""
    t0, t1 = (math.radians(a) for a in theta_range_deg)
    if t1 - t0 >= 2 * math.pi - 1e-9:
        return v, f

    def after(p):                              # θ in [t0, t0 + 180°]
        return p[:, 2] * math.cos(t0) - p[:, 1] * math.sin(t0)

    def before(p):                             # θ in [t1 - 180°, t1]
        return p[:, 1] * math.sin(t1) - p[:, 2] * math.cos(t1)

    va, fa = _clip_signed(v, f, after(v))
    if t1 - t0 <= math.pi:
        v, f = _clip_signed(va, fa, before(va))
    else:                                      # union of two half spaces, as two disjoint parts
        vb, fb = _clip_signed(v, f, -after(v))
        vb, fb = _clip_signed(vb, fb, before(vb))
        v, f = np.vstack([va, vb]), np.vstack([fa, fb + len(va)])
    return _dedupe(v, f) if len(f) else (v[:0], f)


def mirror_mesh(v: np.ndarray, f: np.ndarray, axis: int, position: float) -> tuple[np.ndarray, np.ndarray]:
    """Append the mirror image across the plane coord[axis] = position (winding flipped)."""
    w = v.copy()
    w[:, axis] = 2.0 * position - w[:, axis]
    return _dedupe(np.vstack([v, w]), np.vstack([f, f[:, ::-1] + len(v)]))


def mirror_points2d(points: np.ndarray, cells: np.ndarray, axis: int, position: float):
    w = points.copy()
    w[:, axis] = 2.0 * position - w[:, axis]
    return _dedupe(np.vstack([points, w]), np.vstack([cells, cells + len(points)]))


def nice_spacing(extent: float, n: float = 10.0) -> float:
    """1, 2 or 5 × 10^k close to extent / n."""
    raw = max(float(extent), 1e-30) / n
    k = math.floor(math.log10(raw))
    for m in (1.0, 2.0, 5.0, 10.0):
        if m * 10**k >= raw / 1.5:
            return m * 10**k
    return 10.0 ** (k + 1)


def closed_loops(segs: np.ndarray) -> list[np.ndarray]:
    """Point-index loops of a segment set in which every point has exactly two segments; [] otherwise."""
    if len(segs) == 0:
        return []
    deg = np.bincount(segs.ravel())
    if np.any(deg[np.unique(segs)] != 2):
        return []
    nbrs: dict[int, list[int]] = {}
    for a, b in segs:
        nbrs.setdefault(int(a), []).append(int(b))
        nbrs.setdefault(int(b), []).append(int(a))
    loops, seen = [], set()
    for start in nbrs:
        if start in seen:
            continue
        loop, prev, cur = [start], None, start
        seen.add(start)
        while True:
            nxt = nbrs[cur][0] if nbrs[cur][0] != prev else nbrs[cur][1]
            if nxt == start:
                break
            loop.append(nxt)
            seen.add(nxt)
            prev, cur = cur, nxt
        loops.append(np.array(loop))
    return loops


def _inside_polygon(p: np.ndarray, poly: np.ndarray) -> np.ndarray:
    x, y = p[:, 0][:, None], p[:, 1][:, None]
    x0, y0 = poly[:, 0][None, :], poly[:, 1][None, :]
    x1, y1 = np.roll(poly[:, 0], -1)[None, :], np.roll(poly[:, 1], -1)[None, :]
    with np.errstate(divide="ignore", invalid="ignore"):
        cross = ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return np.count_nonzero(cross, axis=1) % 2 == 1


def cap_polygon(points2d: np.ndarray, loop: np.ndarray) -> np.ndarray:
    """Triangles (indices into points2d) filling the closed loop."""
    from scipy.spatial import Delaunay

    poly = points2d[loop]
    if len(loop) < 3:
        return np.zeros((0, 3), np.int64)
    tri = Delaunay(poly).simplices
    centroids = poly[tri].mean(axis=1)
    return loop[tri[_inside_polygon(centroids, poly)]]


def extrude_with_caps(points2d, segs, z0, z1, box_lo, box_hi) -> tuple[np.ndarray, np.ndarray]:
    """extrude(), plus end caps on closed loops lying strictly inside the box (bodies, not the domain)."""
    v, f = extrude(points2d, segs, z0, z1)
    n = len(points2d)
    tol = 1e-9 * max(float(np.ptp(points2d)), 1e-30)
    caps = []
    for loop in closed_loops(segs):
        p = points2d[loop]
        touches_lo = np.any(p.min(axis=0) <= np.asarray(box_lo[:2]) + tol)
        if touches_lo or np.any(p.max(axis=0) >= np.asarray(box_hi[:2]) - tol):
            continue
        t = cap_polygon(points2d, loop)
        caps += [t[:, ::-1], t + n]
    if caps:
        f = np.vstack([f] + caps)
    return v, f
