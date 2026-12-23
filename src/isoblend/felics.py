"""
FELiCS case settings (the solver's input .json): coordinate system, wavenumber,
mesh and boundary names, and the result files of the case. Used to pre-fill a
config for a FELiCS output file and to open a settings file directly.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from isoblend.io.names import parse_mode_name

RESULT_SUFFIXES = (".xmf", ".xdmf")


@dataclass
class FelicsCase:
    settings: Path
    analysis: str | None           # "Modal" | "Resolvent" | ...
    system: str                    # isoblend coordinate system
    m: float                       # azimuthal (cylindrical) or spanwise (Cartesian 2D) wavenumber
    n_dim: int
    export_folder: Path | None
    mesh: Path | None
    boundary_names: Path | None


def read_settings(path: str | Path) -> FelicsCase:
    path = Path(path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    case = raw.get("Case")
    if not isinstance(case, dict):
        raise ValueError(f"{path.name} is not a FELiCS settings file (no 'Case' section)")
    base = path.parent

    def rel(p):
        return (base / p).resolve() if p else None

    n_dim = int(case.get("nDim", 2))
    coord = str(case.get("CoordinateSystem", "Cartesian")).lower()
    if n_dim == 3:
        system = "cartesian3d"
    elif coord.startswith("cyl"):
        system = "cylindrical"
    else:
        system = "cartesian2d"
    export = raw.get("Export", {}) or {}
    bcs = (raw.get("BoundaryCondition", {}) or {}).get("BCsFilePath") or raw.get("BCsFilePath")
    mesh = rel(case.get("MeshFilePath"))
    names = rel(bcs)
    return FelicsCase(path, case.get("AnalysisMode"), system, float(case.get("m", 0.0) or 0.0), n_dim,
                      rel(export.get("ExportFolder")), mesh if mesh and mesh.exists() else None,
                      names if names and names.exists() else None)


def is_settings(raw) -> bool:
    """True for the parsed content of a FELiCS settings file."""
    return isinstance(raw, dict) and isinstance(raw.get("Case"), dict) and "sources" not in raw


def _try_read(path: Path) -> FelicsCase | None:
    try:
        return read_settings(path)
    except (ValueError, OSError, TypeError, AttributeError):
        return None


def _cases_in(folder: Path) -> list[FelicsCase]:
    return [c for c in map(_try_read, sorted(folder.glob("*.json"))) if c is not None]


def _owns(case: FelicsCase, folder: Path, siblings: list[FelicsCase]) -> bool:
    """
    True if folder is a renamed copy of the case's export folder, e.g.
    OutModalCompare for OutModal. Of several cases next to each other the one
    with the longest matching name owns it (OutModalConsCompare → OutModalCons).
    """
    exp = case.export_folder
    if exp is None or folder.parent != exp.parent or not folder.name.startswith(exp.name):
        return False
    return not any(c.export_folder is not None and c.export_folder.parent == folder.parent
                   and folder.name.startswith(c.export_folder.name)
                   and len(c.export_folder.name) > len(exp.name) for c in siblings)


def find_settings(data_path: str | Path) -> FelicsCase | None:
    """
    The settings .json (searched one and two levels up) whose Export.ExportFolder
    contains data_path, or else whose export folder name data_path's folder
    starts with (renamed output folders).
    """
    data_path = Path(data_path).resolve()
    out = data_path.parent
    found = [_cases_in(folder) for folder in (out.parent, out)]
    for cases in found:
        for case in cases:
            if case.export_folder == out:
                return case
    for cases in found:
        for case in cases:
            if _owns(case, out, cases):
                return case
    return None


@dataclass
class ModeFile:
    path: Path
    analysis: str | None           # "modal" | "resolvent" | None
    kind: str | None               # "direct" | "adjoint" | "response" | "forcing" | None
    omega: complex | None
    gain_number: int | None

    @property
    def is_mode(self) -> bool:
        return self.kind is not None or self.omega is not None

    @property
    def label(self) -> str:
        if not self.is_mode:
            return self.path.stem
        parts = [f"{self.analysis or 'mode'} {self.kind or ''}".strip().capitalize()]
        if self.omega is not None:
            w = self.omega
            growth = f" {'+' if w.imag >= 0 else '−'} {abs(w.imag):g}i" if w.imag else ""
            parts.append(f"ω = {w.real:g}{growth}")
        if self.gain_number is not None:
            parts.append(f"gain {self.gain_number}")
        return ",  ".join(parts)


def result_folders(case: FelicsCase) -> list[Path]:
    """The export folder if it holds results, else its renamed copies next to it."""
    exp = case.export_folder
    if exp is None:
        return []

    def has_results(d: Path) -> bool:
        return d.is_dir() and any(f.suffix.lower() in RESULT_SUFFIXES for f in d.iterdir())

    if has_results(exp):
        return [exp]
    if not exp.parent.is_dir():
        return []
    siblings = _cases_in(case.settings.resolve().parent)
    return [d for d in sorted(exp.parent.iterdir())
            if d != exp and has_results(d) and _owns(case, d, siblings)]


def list_modes(case: FelicsCase) -> list[ModeFile]:
    """Result files of a case, main modes first, then forcing / adjoint, then other fields (mean flow)."""
    rank = {"direct": 0, "response": 0, "forcing": 1, "adjoint": 1}
    out = []
    for folder in result_folders(case):
        for f in folder.iterdir():
            if f.suffix.lower() in RESULT_SUFFIXES:
                meta = parse_mode_name(f)
                out.append(ModeFile(f, meta["analysis"], meta["kind"], meta["omega"], meta["gain_number"]))
    return sorted(out, key=lambda m: (not m.is_mode, m.path.parent.name, rank.get(m.kind, 0), m.path.name))
