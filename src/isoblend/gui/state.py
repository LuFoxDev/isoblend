"""
The GUI edits one raw config dict (the JSON that is saved and rendered).
Helpers to read / write nested keys with schema defaults, and to build a first
config for a data file.
"""

from __future__ import annotations

import copy
import dataclasses
import json
import math
from pathlib import Path

import numpy as np

from isoblend.config import (
    AnimationConfig,
    CameraConfig,
    CoordinatesConfig,
    GeometryConfig,
    GeometryStyle,
    IsosurfaceLayer,
    LightingConfig,
    OutputConfig,
    RenderConfig,
    SamplingConfig,
    StepImport,
    SurfacesConfig,
)

SECTION_DEFAULTS = {
    "coordinates": CoordinatesConfig, "sampling": SamplingConfig, "animation": AnimationConfig,
    "surfaces": SurfacesConfig, "camera": CameraConfig, "lighting": LightingConfig, "render": RenderConfig,
    "output": OutputConfig, "geometry": GeometryConfig,
}
ITEM_DEFAULTS = {"isosurfaces": IsosurfaceLayer, "geometry.step": StepImport}
STYLE_DEFAULT = GeometryStyle


def _defaults(cls) -> dict:
    return json.loads(json.dumps(dataclasses.asdict(cls())))


def _split(path: str) -> list:
    return [int(p) if p.isdigit() else p for p in path.split(".")]


def default_for(path: str):
    parts = _split(path)
    if parts[0] in SECTION_DEFAULTS and len(parts) >= 2 and isinstance(parts[1], str):
        d = _defaults(SECTION_DEFAULTS[parts[0]])
        rest = parts[1:]
        if parts[0] == "geometry" and len(parts) >= 3 and parts[1] == "step" and isinstance(parts[2], int):
            d, rest = _defaults(StepImport), parts[3:]
        elif parts[0] == "geometry" and len(parts) >= 3 and parts[1] == "boundaries":
            d, rest = _defaults(GeometryStyle), parts[3:]
    elif parts[0] == "isosurfaces" and len(parts) >= 3:
        d, rest = _defaults(IsosurfaceLayer), parts[2:]
    elif parts[0] == "sources" and len(parts) >= 3:
        d, rest = {"path": "", "format": "auto", "omega": None, "symmetry": None}, parts[2:]
    else:
        return None
    for p in rest:
        if isinstance(d, dict) and p in d:
            d = d[p]
        elif isinstance(d, list) and isinstance(p, int) and p < len(d):
            d = d[p]
        else:
            return None
    return copy.deepcopy(d)


def get(raw: dict, path: str, default="__schema__"):
    node = raw
    for p in _split(path):
        try:
            node = node[p]
        except (KeyError, IndexError, TypeError):
            return default_for(path) if default == "__schema__" else default
    return node


def put(raw: dict, path: str, value) -> None:
    parts = _split(path)
    node = raw
    for i, (p, nxt) in enumerate(zip(parts[:-1], parts[1:], strict=True)):
        if isinstance(node, list):
            while len(node) <= p:
                node.append([] if isinstance(nxt, int) else {})
            node = node[p]
            continue
        if p not in node or node[p] is None:
            sub = ".".join(str(x) for x in parts[: i + 1])
            d = default_for(sub)
            node[p] = d if isinstance(d, (list, dict)) else ([] if isinstance(nxt, int) else {})
        node = node[p]
    last = parts[-1]
    if isinstance(node, list):
        while len(node) <= last:
            node.append(None)
    node[last] = value


def delete(raw: dict, path: str) -> None:
    parts = _split(path)
    node = raw
    for p in parts[:-1]:
        try:
            node = node[p]
        except (KeyError, IndexError, TypeError):
            return
    if isinstance(node, dict):
        node.pop(parts[-1], None)


# ---------------------------------------------------------------------------
# First config for a data file
# ---------------------------------------------------------------------------

def _default_level(field: str) -> float:
    return 0.2


def new_config(path: str | Path, mesh, log=print, case=None) -> dict:
    """
    A config for one data file: coordinates from a FELiCS settings .json next
    to it (if found; or the given FelicsCase), resolvent response + forcing as a pair, a ± isosurface of
    the first field.
    """
    from isoblend.felics import find_settings
    from isoblend.io.names import parse_mode_name, partner_path

    path = Path(path)
    names = [n for n in mesh.fields]
    complex_names = [n for n in names if mesh.is_complex(n)]
    prefer = [n for n in ("ux", "u", "p", "T", "rho") if n in names]
    first = (prefer or complex_names or names or [""])[0]

    raw: dict = {"schema_version": 1}
    meta = parse_mode_name(path)
    forcing = partner_path(path, "forcing") if meta.get("kind") == "response" else None
    if forcing is not None and forcing.exists():
        raw["sources"] = {"response": {"path": str(path)}, "forcing": {"path": str(forcing)}}
        raw["isosurfaces"] = [
            {"source": "response", "field": first, "mode": "dual", "levels": [0.2]},
            {"source": "forcing", "field": first, "mode": "dual", "levels": [0.3],
             "colors": [[1.0, 0.8, 0.05, 1.0], [0.05, 0.65, 1.0, 1.0]]},
        ]
        log(f"[gui] resolvent pair: forcing {forcing.name}")
    else:
        raw["sources"] = {"main": {"path": str(path)}}
        raw["isosurfaces"] = [{"source": "main", "field": first, "mode": "dual", "levels": [_default_level(first)]}]
    if first and not mesh.is_complex(first) and mesh.fields[first].ndim == 1:
        raw["isosurfaces"][0]["mode"] = "single"
        vals = mesh.fields[first]
        raw["isosurfaces"][0]["levels"] = [float(np.nanmedian(vals))]
        raw["isosurfaces"][0]["scale"] = "absolute"
    for layer in raw["isosurfaces"]:
        arr = mesh.fields.get(layer["field"])
        if arr is not None and arr.ndim == 2:
            layer["component"] = 0

    # coordinates
    case = case or find_settings(path)
    extent = float(np.max(np.ptp(mesh.points, axis=0))) if mesh.n_points else 1.0
    if mesh.dim == 3:
        coords = {"system": "cartesian3d"}
    elif case is not None and case.system == "cylindrical":
        coords = {"system": "cylindrical", "m": case.m, "theta_range_deg": [0.0, 360.0]}
    elif case is not None and case.m != 0:
        coords = {"system": "cartesian2d", "wavenumber": case.m, "wave": "travelling", "z_periods": 1}
    elif case is not None:
        coords = {"system": "cartesian2d", "wavenumber": 0.0, "z_range": [0.0, round(0.5 * extent, 6)]}
    elif "ur" in names or "ut" in names:
        coords = {"system": "cylindrical", "m": 1.0, "theta_range_deg": [0.0, 360.0]}
    else:
        coords = {"system": "cartesian2d", "wavenumber": round(2 * math.pi / max(extent, 1e-12), 6),
                  "wave": "travelling", "z_periods": 1}
    raw["coordinates"] = coords
    if case is not None:
        log(f"[gui] FELiCS settings {case.settings.name}: {case.system}, m = {case.m:g}")
        geo = {}
        if case.mesh is not None:
            geo["mesh"] = str(case.mesh)
        if case.boundary_names is not None:
            geo["boundary_names"] = str(case.boundary_names)
        if geo:
            raw["geometry"] = geo
    elif mesh.dim == 2:
        log("[gui] no FELiCS settings found: check the coordinate system and wavenumber")

    if coords["system"] == "cylindrical":
        # full modes inside opened walls; the cut-out (θ = 0 … 90°) faces the standard camera
        raw.setdefault("geometry", {})["theta_range_deg"] = [90.0, 360.0]

    n = 160 if mesh.dim == 2 else 120
    raw["sampling"] = {"resolution": [n, n // 2, n // 2]}
    raw["animation"] = {"frames": 60, "periods": 1}
    raw["camera"] = {"up_axis": "y"}
    raw["output"] = {"dir": str(path.parent / "isoblend_renders"), "name": path.stem.replace("+", "p")}
    return raw


# --- extent and crop -------------------------------------------------------

def data_ranges(raw: dict, mesh_of) -> dict[str, tuple[float, float]]:
    """
    Extent of the data in the directions that can be cropped (x, y, z or x, r),
    including mirrored halves and the spanwise expansion. mesh_of(source) gives
    the MeshData or None if it is not read yet; {} if nothing is known.
    """
    system = get(raw, "coordinates.system")
    names = ("x", "r") if system == "cylindrical" else ("x", "y", "z")
    sources = {ly.get("source", "main") for ly in raw.get("isosurfaces", [])} or set(raw.get("sources", {}))
    found: dict[str, tuple[float, float]] = {}
    for source in sources:
        mesh = mesh_of(source)
        if mesh is None:
            continue
        bounds = [list(b) for b in mesh.bounds()]
        sym = raw.get("sources", {}).get(source, {}).get("symmetry")
        axis = "xyz".index((sym or {}).get("axis", "z"))
        if sym and axis < len(bounds):
            lo, hi = bounds[axis]
            pos = sym.get("position")
            pos = {None: hi, "max": hi, "min": lo}[pos] if pos is None or isinstance(pos, str) else float(pos)
            bounds[axis] = [min(lo, 2 * pos - hi), max(hi, 2 * pos - lo)]
        for name, (lo, hi) in zip(names, bounds, strict=False):
            lo = max(lo, 0.0) if name == "r" else lo
            old = found.get(name, (lo, hi))
            found[name] = (min(old[0], lo), max(old[1], hi))
    if found and system == "cartesian2d":
        try:
            found["z"] = tuple(sorted(CoordinatesConfig(**raw.get("coordinates", {})).z_extent()))
        except (TypeError, ValueError, ZeroDivisionError):
            found.pop("z", None)
    return found


def crop_around(box: dict, data: dict, margin: float) -> dict[str, list]:
    """
    sampling.crop for a box {direction: (min, max)}, enlarged on every side by
    margin × its size. Limits are rounded outwards; one that reaches the end of
    the data becomes None.
    """
    crop = {}
    for key, (lo, hi) in box.items():
        size = hi - lo
        lo, hi = lo - margin * size, hi + margin * size
        if size > 0:
            digits = 3 - math.floor(math.log10(size))
            step = 10.0 ** -digits
            lo, hi = round(math.floor(lo / step) * step, digits), round(math.ceil(hi / step) * step, digits)
        end = data.get(key, (-math.inf, math.inf))
        limits = [lo if lo > end[0] else None, hi if hi < end[1] else None]
        if limits != [None, None]:
            crop[key] = limits
    return crop
