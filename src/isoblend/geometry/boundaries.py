"""
Named boundaries of a simulation mesh (bpy-free).

A 2D mesh gives boundary *lines* (later extruded or revolved), a 3D mesh gives
boundary *triangles*. Sources, in order of preference:

* a gmsh ``.msh`` file with physical groups, names from the FELiCS
  ``boundaries.json`` (tag → {"name": ...}) or else the gmsh physical names;
* the outline of the data mesh itself (edges / faces used by one cell only),
  split into connected pieces: the piece touching the outer bounding box is the
  domain outline, the others are bodies inside the domain.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

DISPLAYS = ("solid", "solid_grid", "glass", "empty")
_SOLID_NAMES = re.compile(r"wall|body|solid|cyl|sphere|obstacle|blade|airfoil|wing|bluff|nozzle|lip|"
                          r"centerbody|injector|swirler|plate|step|cavity|ramp|bump|object", re.I)
_EMPTY_NAMES = re.compile(r"inlet|inflow|outlet|outflow|far|free|dirichlet|neumann|open|sym|axis|periodic|"
                          r"top|bottom|outer|domain|outline|interior|all", re.I)


@dataclass
class Boundary:
    name: str
    kind: str                      # "line" (2D: points (n, 2), cells (k, 2)) or "tri" (3D: (n, 3), (k, 3))
    points: np.ndarray
    cells: np.ndarray
    tags: tuple = ()               # mesh tags merged into this boundary
    inner: bool | None = None      # data outline only: True for bodies inside the domain

    @property
    def n_cells(self) -> int:
        return len(self.cells)


def default_display(b: Boundary) -> str:
    """Walls and bodies solid, in- / outflow and far-field boundaries hidden."""
    if b.inner is not None:
        return "solid" if b.inner else "empty"
    if _EMPTY_NAMES.search(b.name) and not _SOLID_NAMES.search(b.name):
        return "empty"
    if _SOLID_NAMES.search(b.name):
        return "solid"
    return "empty"


# ---------------------------------------------------------------------------
# gmsh / meshio files
# ---------------------------------------------------------------------------

def read_boundary_names(path: str | Path) -> dict[int, str]:
    """FELiCS boundaries.json: {"300": {"name": "wall"}, ...} → {300: "wall"}."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {}
    for tag, entry in raw.items():
        try:
            name = entry["name"] if isinstance(entry, dict) else str(entry)
            out[int(tag)] = str(name)
        except (KeyError, ValueError, TypeError):
            continue
    return out


def planar_columns(points: np.ndarray) -> tuple[np.ndarray, int | None]:
    """(points, None) for 3D point sets; (points in the 2 non-flat columns, flat column) for planar ones."""
    p = np.asarray(points, float)
    if p.shape[1] == 2:
        return p, 2
    ext = np.ptp(p, axis=0)
    scale = max(float(ext.max()), 1e-30)
    flat = [i for i in range(3) if ext[i] <= 1e-12 * scale]
    if not flat:
        return p, None
    keep = [i for i in range(3) if i != (2 if 2 in flat else flat[0])]
    return p[:, keep].copy(), (2 if 2 in flat else flat[0])


def read_mesh_boundaries(path: str | Path, names: dict[int, str] | str | Path | None = None,
                         log=None) -> list[Boundary]:
    """Boundaries of a gmsh (or other meshio) mesh, grouped by name."""
    import meshio

    if names is not None and not isinstance(names, dict):
        names = read_boundary_names(names)
    names = names or {}
    mesh = meshio.read(str(path))
    phys_names = {int(v[0]): k for k, v in (mesh.field_data or {}).items()}
    tags_per_block = mesh.cell_data.get("gmsh:physical")
    if tags_per_block is None:
        for key in mesh.cell_data:
            if "physical" in key.lower() or key.lower() in ("tags", "markers", "facet_tags"):
                tags_per_block = mesh.cell_data[key]
                break
    if tags_per_block is None:
        raise ValueError(f"{Path(path).name}: no physical groups / cell tags found")

    volume = any(b.type.startswith(("tetra", "hexahedron", "wedge", "pyramid")) for b in mesh.cells)
    pts2, flat = planar_columns(mesh.points)
    pts = mesh.points if volume or flat is None else pts2
    if not volume and flat is not None and flat != 2 and log:
        log(f"[isoblend] {Path(path).name}: mesh lies in a plane normal to {'xyz'[flat]}; "
            f"using columns {[c for c in 'xyz' if c != 'xyz'[flat]]}")

    groups: dict[str, dict] = {}
    for block, tags in zip(mesh.cells, tags_per_block, strict=True):
        t, data = block.type, np.asarray(block.data)
        if not volume and t.startswith("line"):
            cells, kind = data[:, :2], "line"
        elif volume and t.startswith("triangle"):
            cells, kind = data[:, :3], "tri"
        elif volume and t.startswith("quad"):
            cells, kind = np.vstack([data[:, [0, 1, 2]], data[:, [0, 2, 3]]]), "tri"
            tags = np.concatenate([tags, tags])
        else:
            continue
        for tag in np.unique(tags):
            tag = int(tag)
            name = names.get(tag) or phys_names.get(tag) or f"tag {tag}"
            g = groups.setdefault(name, {"kind": kind, "cells": [], "tags": set()})
            g["cells"].append(cells[np.asarray(tags) == tag])
            g["tags"].add(tag)

    # Some meshes carry every boundary twice under different tags (e.g. FELiCS
    # tags and gmsh tags); keep one copy, preferring the boundaries.json name.
    order = sorted(groups, key=lambda n: n not in names.values())
    out, seen = [], set()
    for name in order:
        g = groups[name]
        cells = np.concatenate(g["cells"])
        signature = np.sort(np.sort(cells, axis=1), axis=0).tobytes()
        if signature in seen:
            continue
        seen.add(signature)
        used = np.unique(cells)
        remap = np.full(len(pts), -1, dtype=np.int64)
        remap[used] = np.arange(len(used))
        out.append(Boundary(name, g["kind"], np.asarray(pts[used], float), remap[cells],
                            tuple(sorted(g["tags"]))))
    if not out:
        raise ValueError(f"{Path(path).name}: no tagged boundary {'faces' if volume else 'lines'} found")
    return out


# ---------------------------------------------------------------------------
# Outline of the data mesh
# ---------------------------------------------------------------------------

_FACES = {"tetra": ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3))}


def _components(n_points: int, cells: np.ndarray) -> list[np.ndarray]:
    """Connected components of cells sharing points; returns cell index arrays."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    k = cells.shape[1]
    rows = np.repeat(cells[:, 0], k - 1)
    cols = cells[:, 1:].ravel()
    adj = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n_points, n_points))
    _, label = connected_components(adj, directed=False)
    lab = label[cells[:, 0]]
    return [np.flatnonzero(lab == u) for u in np.unique(lab)]


def data_outline(points: np.ndarray, cells: dict,
                 drop_plane: tuple[int, float] | None = None) -> list[Boundary]:
    """
    Boundary of the data mesh: edges of 2D triangles / faces of tetrahedra used
    by one cell only, split into connected pieces. drop_plane = (axis, position)
    removes the pieces lying on a symmetry plane (mirrored data).
    """
    points = np.asarray(points, float)
    if "tetra" in cells:
        tet = cells["tetra"]
        faces = np.vstack([tet[:, f] for f in _FACES["tetra"]])
        kind = "tri"
    elif "triangle" in cells and points.shape[1] == 2:
        tri = cells["triangle"]
        faces = np.vstack([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
        kind = "line"
    else:
        return []
    key = np.sort(faces, axis=1)
    _, idx, count = np.unique(key, axis=0, return_index=True, return_counts=True)
    outer = faces[idx[count == 1]]
    if drop_plane is not None:
        ax, pos = drop_plane
        if ax < points.shape[1]:
            scale = max(float(np.ptp(points)), 1e-30)
            on = np.all(np.abs(points[outer, ax] - pos) <= 1e-9 * scale, axis=1)
            outer = outer[~on]
    if len(outer) == 0:
        return []

    lo, hi = points.min(axis=0), points.max(axis=0)
    tol = 1e-6 * max(float(np.ptp(points)), 1e-30)
    pieces = []
    for comp in _components(len(points), outer):
        c = outer[comp]
        used = np.unique(c)
        p = points[used]
        touches = bool(np.any(np.abs(p - lo) <= tol) or np.any(np.abs(p - hi) <= tol))
        remap = np.full(len(points), -1, dtype=np.int64)
        remap[used] = np.arange(len(used))
        pieces.append(Boundary("", kind, p, remap[c], inner=not touches))
    pieces.sort(key=lambda b: (b.inner, -b.n_cells))
    n_body = 0
    for b in pieces:
        if b.inner:
            n_body += 1
            b.name = f"body {n_body}"
        else:
            b.name = "domain outline"
    # merge all outer pieces into one
    outer_pieces = [b for b in pieces if not b.inner]
    if len(outer_pieces) > 1:
        merged = merge(outer_pieces, "domain outline")
        merged.inner = False
        pieces = [merged] + [b for b in pieces if b.inner]
    return pieces


def merge(bs: list[Boundary], name: str) -> Boundary:
    pts, cells, off = [], [], 0
    for b in bs:
        pts.append(b.points)
        cells.append(b.cells + off)
        off += len(b.points)
    return Boundary(name, bs[0].kind, np.vstack(pts), np.vstack(cells), tuple(t for b in bs for t in b.tags))
