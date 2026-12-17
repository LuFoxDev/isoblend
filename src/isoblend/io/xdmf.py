"""
XDMF (.xmf / .xdmf) reader for 2D and 3D point data, as written by FELiCS.

Handles
  * Geometry with 1 (interleaved XY / XYZ), 2 (X, Y) or 3 (X, Y, Z) DataItems;
    a constant z coordinate is dropped (2D data).
  * DataItems with Format="HDF" ("file.h5:/dataset", relative to the .xmf,
    Windows drive letters allowed) and Format="XML" (inline numbers).
  * ItemType="Function" wrappers, evaluated with a small safe expression
    evaluator: "$0", "$0 - 0", "$0*(cos($1))", "$0*(sin($1))", ... — so
    magnitude/angle storage yields the correct real and imaginary parts.
  * Node-centred attributes: complex "<name>_real" + "<name>_imag"/"_imaginary"
    pairs, real scalars, real vectors (AttributeType="Vector" or Dimensions "N k").
  * Topology (Triangle, Quadrilateral, Tetrahedron, Hexahedron, Wedge).
"""

from __future__ import annotations

import ast
import operator
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from isoblend.io.mesh import MeshData
from isoblend.io.names import parse_mode_name

_CELL_TYPES = {
    "triangle": ("triangle", 3),
    "quadrilateral": ("quad", 4),
    "tetrahedron": ("tetra", 4),
    "hexahedron": ("hexahedron", 8),
    "wedge": ("wedge", 6),
}
_IMAG_SUFFIXES = ("_imag", "_imaginary")
_REAL_SUFFIX = "_real"


def _tag(elem) -> str:
    return elem.tag.split("}")[-1]


def _children(elem, tag: str) -> list:
    return [c for c in elem if _tag(c) == tag]


def split_hdf_reference(text: str) -> tuple[str, str]:
    """'file.h5:/group/data' → ('file.h5', '/group/data'); a drive letter ('C:\\...') is kept."""
    text = text.strip()
    start = 2 if re.match(r"^[A-Za-z]:[\\/]", text) else 0
    sep = text.find(":", start)
    if sep == -1:
        raise ValueError(f"HDF DataItem without ':' separator: {text!r}")
    return text[:sep].strip(), text[sep + 1:].strip()


# ---------------------------------------------------------------------------
# Safe evaluation of XDMF Function expressions
# ---------------------------------------------------------------------------

_BINOPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
           ast.Div: operator.truediv, ast.Pow: operator.pow}
_UNARY = {ast.USub: operator.neg, ast.UAdd: operator.pos}
_FUNCS = {"cos": np.cos, "sin": np.sin, "exp": np.exp, "sqrt": np.sqrt, "abs": np.abs,
          "log": np.log, "tan": np.tan}


def evaluate_function(expr: str, operands: list[np.ndarray]) -> np.ndarray:
    """Evaluate an XDMF Function such as '$0*(cos($1))' on the operand arrays."""
    src = re.sub(r"\$(\d+)", r"_v\1", expr.strip())
    tree = ast.parse(src, mode="eval")

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
            return _BINOPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
            return _UNARY[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.Name) and re.fullmatch(r"_v\d+", node.id):
            idx = int(node.id[2:])
            if idx >= len(operands):
                raise ValueError(f"Function {expr!r} uses ${idx} but has {len(operands)} operands")
            return operands[idx]
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id.lower() in _FUNCS and len(node.args) == 1):
            return _FUNCS[node.func.id.lower()](ev(node.args[0]))
        raise ValueError(f"Unsupported XDMF Function expression: {expr!r}")

    return np.asarray(ev(tree))


# ---------------------------------------------------------------------------
# Reader
# ---------------------------------------------------------------------------

class _ItemReader:
    """Evaluates DataItems; keeps each referenced HDF5 file open once."""

    def __init__(self, xmf_path: Path):
        self.base = xmf_path.parent
        self._files: dict = {}

    def close(self) -> None:
        for f in self._files.values():
            f.close()
        self._files.clear()

    def _h5(self, name: str):
        import h5py

        path = Path(name) if os.path.isabs(name) else self.base / name
        key = str(path)
        if key not in self._files:
            self._files[key] = h5py.File(path, "r")
        return self._files[key]

    def evaluate(self, item) -> np.ndarray:
        fmt = (item.get("Format") or "").upper()
        if (item.get("ItemType") or "").lower() == "function":
            operands = [self.evaluate(c) for c in _children(item, "DataItem")]
            if not operands:
                raise ValueError("Function DataItem without operands")
            out = evaluate_function(item.get("Function") or "$0", operands)
        elif fmt == "HDF":
            fname, dset = split_hdf_reference(item.text or "")
            out = np.asarray(self._h5(fname)[dset])
        elif fmt in ("XML", ""):
            sub = _children(item, "DataItem")
            if sub:
                raise ValueError(f"Unsupported nested DataItem (ItemType={item.get('ItemType')!r})")
            out = np.array((item.text or "").split(), dtype=float)
        else:
            raise ValueError(f"Unsupported DataItem Format={fmt!r}")
        return _reshape(out, item.get("Dimensions"))


def _reshape(arr: np.ndarray, dims: str | None) -> np.ndarray:
    if not dims:
        return arr
    try:
        shape = tuple(int(d) for d in dims.split())
    except ValueError:
        return arr
    if int(np.prod(shape)) == arr.size:
        return arr.reshape(shape)
    return arr


def _find_grid(root):
    for grid in root.iter():
        if _tag(grid) == "Grid" and _children(grid, "Geometry"):
            return grid
    raise ValueError("No <Grid> with a <Geometry> found")


def _attribute_groups(grid) -> dict[str, dict]:
    """base name -> {"real": elem, "imag": elem, "plain": elem} (node-centred attributes only)."""
    groups: dict[str, dict] = {}
    for attr in _children(grid, "Attribute"):
        if (attr.get("Center") or "Node").lower() != "node":
            continue
        name = (attr.get("Name") or "").strip()
        if name.endswith(_IMAG_SUFFIXES):
            base, role = name[: name.rfind("_")], "imag"
        elif name.endswith(_REAL_SUFFIX):
            base, role = name[: -len(_REAL_SUFFIX)], "real"
        else:
            base, role = name, "plain"
        groups.setdefault(base, {})[role] = attr
    return groups


def list_xdmf_fields(path: str | Path) -> list[str]:
    """Field names of an XDMF file without reading any data."""
    grid = _find_grid(ET.parse(path).getroot())
    return list(_attribute_groups(grid))


def _omega_from_time(grid):
    for t in grid.iter():
        if _tag(t) == "Time" and t.get("Value"):
            try:
                return complex(t.get("Value").replace(" ", ""))
            except ValueError:
                return None
    return None


def read_xdmf(path: str | Path, fields: list[str] | None = None, topology: bool = True) -> MeshData:
    """
    Read an XDMF file. ``fields``: base names to load (default: all).
    Complex pairs are returned as complex arrays under their base name ("ux").
    """
    path = Path(path)
    grid = _find_grid(ET.parse(path).getroot())
    reader = _ItemReader(path)
    warnings: list[str] = []
    try:
        points = _read_geometry(reader, _children(grid, "Geometry")[0])
        n = points.shape[0]

        cells = {}
        if topology:
            for topo in _children(grid, "Topology"):
                kind = (topo.get("TopologyType") or topo.get("Type") or "").lower()
                if kind not in _CELL_TYPES or not _children(topo, "DataItem"):
                    continue
                name, nodes = _CELL_TYPES[kind]
                conn = reader.evaluate(_children(topo, "DataItem")[0])
                cells[name] = np.asarray(conn, dtype=np.int64).reshape(-1, nodes)

        groups = _attribute_groups(grid)
        wanted = list(groups) if fields is None else list(fields)
        missing = [f for f in wanted if f not in groups]
        if missing:
            raise KeyError(f"Field(s) {missing} not in {path.name}. Available: {list(groups)}")

        data: dict[str, np.ndarray] = {}
        for base in wanted:
            g = groups[base]
            if "real" in g and "imag" in g:
                re_ = _attr_values(reader, g["real"], n)
                im_ = _attr_values(reader, g["imag"], n)
                data[base] = re_.astype(float) + 1j * im_.astype(float)
            elif "plain" in g:
                arr = _attr_values(reader, g["plain"], n)
                if arr.ndim == 1 and arr.size == 2 * n:
                    col = arr.reshape(n, 2)
                    warnings.append(f"{base}: interleaved pairs; guessing real/imag vs magnitude/angle")
                    if np.any(col[:, 0] < 0):
                        data[base] = col[:, 0] + 1j * col[:, 1]
                    else:
                        data[base] = col[:, 0] * np.exp(1j * col[:, 1])
                else:
                    data[base] = arr.astype(float)
            else:
                role = next(iter(g))
                warnings.append(f"{base}: only the {role} part is stored")
                vals = _attr_values(reader, g[role], n).astype(float)
                data[base] = vals.astype(complex) if role == "real" else 1j * vals
    finally:
        reader.close()

    points, flat = _drop_flat_z(points)
    meta = {"format": "xdmf", "path": str(path), "warnings": warnings}
    if flat is not None:
        meta["flat_z"] = flat
    meta.update(parse_mode_name(path))
    omega = _omega_from_time(grid)
    if omega is not None:
        meta["omega"] = omega
    meta.update(_sidecar_metadata(path))
    return MeshData(points=points, fields=data, cells=cells, metadata=meta)


def _read_geometry(reader: _ItemReader, geom) -> np.ndarray:
    items = _children(geom, "DataItem")
    gtype = (geom.get("GeometryType") or geom.get("Type") or "").upper()
    arrays = [np.asarray(reader.evaluate(i), dtype=float) for i in items]
    if len(arrays) == 1:
        arr = arrays[0]
        if arr.ndim == 2 and arr.shape[1] in (2, 3):
            return arr
        ncomp = 2 if gtype == "XY" else 3 if gtype == "XYZ" else (3 if arr.size % 3 == 0 else 2)
        return arr.reshape(-1, ncomp)
    if len(arrays) in (2, 3):
        return np.column_stack([a.ravel() for a in arrays])
    raise ValueError(f"<Geometry> with {len(arrays)} DataItems is not supported")


def _attr_values(reader: _ItemReader, attr, n: int) -> np.ndarray:
    items = _children(attr, "DataItem")
    if not items:
        raise ValueError(f"Attribute {attr.get('Name')!r} has no DataItem")
    arr = np.asarray(reader.evaluate(items[0]))
    atype = (attr.get("AttributeType") or "Scalar").lower()
    if arr.ndim == 2 and arr.shape[0] == n:
        return arr if arr.shape[1] > 1 else arr[:, 0]
    if atype in ("vector", "tensor") and arr.size % n == 0 and arr.size > n:
        return arr.reshape(n, -1)
    return arr.ravel()


def _drop_flat_z(points: np.ndarray):
    if points.shape[1] == 3:
        z = points[:, 2]
        scale = max(float(np.ptp(points[:, :2])), 1e-30)
        if float(np.ptp(z)) <= 1e-12 * scale:
            return points[:, :2].copy(), float(z[0])
    return points, None


def _sidecar_metadata(path: Path) -> dict:
    """omega / gain stored in the mode's own .h5 (FELiCS), if present."""
    h5 = path.with_suffix(".h5")
    out: dict = {}
    if not h5.exists():
        return out
    try:
        import h5py

        with h5py.File(h5, "r") as f:
            if "omega" in f:
                out["omega"] = complex(np.asarray(f["omega"][()]).ravel()[0])
            if "gain" in f:
                out["gain"] = float(np.asarray(f["gain"][()]).ravel()[0])
    except (OSError, KeyError, TypeError, ValueError):
        pass
    return out
