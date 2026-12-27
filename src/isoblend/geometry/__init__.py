"""
Scene geometry (bpy-free): boundaries of the simulation mesh and CAD bodies,
expanded to 3D like the data and cut to the sampled box.

    list_boundaries(cfg)          → [Boundary]  (names for the GUI, no field data needed)
    build_geometry(cfg, pipeline) → [GeometryItem] ready to render
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from isoblend.config import Config, GeometryStyle
from isoblend.core.symmetry import data_side, plane_position
from isoblend.geometry.boundaries import (
    DISPLAYS,
    Boundary,
    data_outline,
    default_display,
    read_boundary_names,
    read_mesh_boundaries,
)
from isoblend.geometry.shapes import (
    clip_segments,
    clip_triangles,
    cut_sector,
    extrude_with_caps,
    mirror_mesh,
    mirror_points2d,
    nice_spacing,
    revolve,
)
from isoblend.geometry.step import gmsh_available, read_step
from isoblend.materials import geometry_material

__all__ = ["DISPLAYS", "Boundary", "GeometryItem", "build_geometry", "default_display", "gmsh_available",
           "list_boundaries", "read_boundary_names", "read_mesh_boundaries", "read_step", "style_of"]

SOLID_GREY = (0.78, 0.79, 0.81, 1.0)
GLASS_TINT = (0.92, 0.96, 1.0, 1.0)
_AXES = {"x": 0, "y": 1, "z": 2}


@dataclass
class GeometryItem:
    name: str
    display: str
    color: tuple
    alpha: float
    grid_spacing: float | None
    material: dict                   # all parameters of the display
    vertices: np.ndarray             # physical coordinates
    faces: np.ndarray


def geometry_source(cfg: Config) -> str:
    return cfg.geometry.source or (cfg.isosurfaces[0].source if cfg.isosurfaces else next(iter(cfg.sources)))


def list_boundaries(cfg: Config, log=None) -> list[Boundary]:
    """Boundaries of geometry.mesh, else (from_data) the outline of the data mesh."""
    g = cfg.geometry
    if g.mesh:
        return read_mesh_boundaries(g.mesh, g.boundary_names, log=log)
    if not g.from_data:
        return []
    from isoblend.io import read_source

    src = cfg.sources[geometry_source(cfg)]
    mesh = read_source(src.path, fields=[], fmt=src.format)
    symmetry = _symmetry_config(cfg)[1]
    drop = None
    if symmetry is not None:
        ax = _AXES[symmetry.axis]
        if ax < mesh.dim:
            drop = (ax, plane_position(mesh.points[:, ax], symmetry.position))
    return data_outline(mesh.points, mesh.cells, drop)


def style_of(cfg: Config, b: Boundary) -> GeometryStyle:
    st = cfg.geometry.boundaries.get(b.name)
    return st if st is not None else GeometryStyle(display=default_display(b))


def _symmetry_config(cfg: Config):
    """(source name, SymmetryConfig) that applies to the geometry; (…, None) without mirrored data."""
    first = geometry_source(cfg)
    for name in [first, *(ly.source for ly in cfg.isosurfaces)]:
        if cfg.sources[name].symmetry is not None:
            return name, cfg.sources[name].symmetry
    return first, None


def _symmetry(cfg: Config, pipeline) -> tuple[int, float, int] | None:
    """(axis, position, side of the original data) of the plane the data was mirrored across, or None."""
    name, sym = _symmetry_config(cfg)
    if sym is None:
        return None
    ax = _AXES[sym.axis]
    mesh = pipeline.meshes.get(name)
    if mesh is not None and mesh.metadata.get("mirrored"):
        m = mesh.metadata["mirrored"]
        return ax, float(m["position"]), m["side"]
    from isoblend.io import read_source

    src = cfg.sources[name]
    points = read_source(src.path, fields=[], fmt=src.format).points
    if ax >= points.shape[1]:
        return None
    pos = plane_position(points[:, ax], sym.position)
    return ax, pos, data_side(points[:, ax], pos)


def _mirrored(pts, cells, line: bool, sym) -> tuple[np.ndarray, np.ndarray]:
    """
    Geometry with its mirror image. Parts beyond the plane (e.g. a CAD file of the
    whole body with half-domain data) are cut off first, so nothing is drawn twice.
    """
    ax, pos, side = sym
    if ax >= pts.shape[1] or len(cells) == 0:
        return pts, cells
    beyond = side * (pts[:, ax] - pos)
    if side and beyond.min() < -1e-6 * max(float(np.ptp(pts)), 1e-30):
        lo, hi = np.full(pts.shape[1], -np.inf), np.full(pts.shape[1], np.inf)
        (lo if side > 0 else hi)[ax] = pos
        pts, cells = (clip_segments if line else clip_triangles)(pts, cells, lo, hi)
        if len(cells) == 0:
            return pts, cells
    return (mirror_points2d if line else mirror_mesh)(pts, cells, ax, pos)


def _expand(cfg: Config, b: Boundary, lo, hi, sym, log) -> tuple[np.ndarray, np.ndarray] | None:
    co, crop = cfg.coordinates, cfg.geometry.crop
    pts, cells = b.points, b.cells
    if b.kind != "line":
        return _finish_triangles(cfg, pts, cells, lo, hi, sym)
    if co.system == "cartesian3d":
        if log:
            log(f"[isoblend] geometry: 2D boundary {b.name!r} skipped for 3D data")
        return None
    if sym is not None:
        pts, cells = _mirrored(pts, cells, True, sym)
    if crop and len(cells):
        r = cfg.sampling.crop.get("r") or (None, None)
        r_lo, r_hi = (-np.inf if r[0] is None else r[0]), (np.inf if r[1] is None else r[1])
        flat = co.system == "cartesian2d"
        pts, cells = clip_segments(pts, cells, lo[:2] if flat else (lo[0], r_lo),
                                   hi[:2] if flat else (hi[0], r_hi))
    if len(cells) == 0:
        return None
    if co.system == "cartesian2d":
        return extrude_with_caps(pts, cells, lo[2], hi[2], lo, hi)
    return revolve(pts, cells, _sector(cfg), cfg.geometry.revolve_step_deg)


def _sector(cfg: Config) -> list[float]:
    """θ range of the geometry: its own, else that of the data."""
    return cfg.geometry.theta_range_deg or cfg.coordinates.theta_range_deg


def _finish_triangles(cfg: Config, v, f, lo, hi, sym) -> tuple[np.ndarray, np.ndarray] | None:
    """Mirror, crop and (cylindrical) cut the sector out of a 3D surface."""
    if sym is not None:
        v, f = _mirrored(v, f, False, sym)
    if cfg.geometry.crop and len(f):
        v, f = clip_triangles(v, f, lo, hi)
    if cfg.coordinates.system == "cylindrical" and len(f):
        v, f = cut_sector(v, f, _sector(cfg))
    return (v, f) if len(f) else None


def build_geometry(cfg: Config, pipeline, log=print) -> list[GeometryItem]:
    """Visible geometry in physical coordinates; pipeline (loaded) gives the sampled box."""
    g = cfg.geometry
    if not g.mesh and not g.from_data and not g.step:
        return []
    lo, hi = pipeline.bounds()
    spacing_auto = nice_spacing(float(np.max(hi - lo)))
    if cfg.coordinates.system == "cylindrical":
        # the box of the full revolution: the geometry may show another sector than the data
        r = max(float(vol.grid.r[-1]) for vol in pipeline.volumes.values())
        lo, hi = np.array([lo[0], -r, -r]), np.array([hi[0], r, r])
    items: list[GeometryItem] = []

    def add(name, style: GeometryStyle, v, f):
        if style.display == "empty" or len(f) == 0:
            return
        default = GLASS_TINT if style.display == "glass" else SOLID_GREY
        color = tuple(style.color) if style.color is not None else default
        if len(color) == 3:
            color = (*color, 1.0)
        spacing = style.grid_spacing or (spacing_auto if style.display == "solid_grid" else None)
        # clipping leaves unused vertices, which would widen the camera fit
        used, f = np.unique(np.asarray(f, np.int64), return_inverse=True)
        v, f = np.asarray(v, float)[used], f.reshape(-1, 3)
        material = geometry_material(style.display, style.material, style.roughness)
        items.append(GeometryItem(name, style.display, color, style.alpha, spacing, material, v, f))

    try:
        boundaries = list_boundaries(cfg, log=log)
    except (OSError, ValueError, KeyError) as exc:
        log(f"[isoblend] geometry: boundaries not available ({exc})")
        boundaries = []
    sym = _symmetry(cfg, pipeline)
    for b in boundaries:
        style = style_of(cfg, b)
        if style.display == "empty":
            continue
        mesh = _expand(cfg, b, lo, hi, sym, log)
        if mesh is not None:
            add(b.name, style, *mesh)

    for st in g.step:
        bodies = read_step(st.path, st.scale, st.offset, st.mesh_size)
        for name, v, f in bodies:
            style = st.bodies.get(name) or GeometryStyle(
                display=st.display, color=st.color, alpha=st.alpha, material=st.material)
            mesh = _finish_triangles(cfg, v, f, lo, hi, sym)
            if mesh is not None:
                add(name, style, *mesh)
    for it in items:
        log(f"[isoblend] geometry {it.name!r}: {it.display}, {len(it.faces)} triangles")
    return items
