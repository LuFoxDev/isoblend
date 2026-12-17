"""Readers: every format returns a :class:`MeshData`."""

from __future__ import annotations

from pathlib import Path

from isoblend.io.mesh import MeshData
from isoblend.io.names import parse_mode_name, partner_path

FORMATS = ("auto", "xdmf", "felics_h5", "vtu")

__all__ = ["FORMATS", "MeshData", "detect_format", "list_fields", "parse_mode_name", "partner_path",
           "read_source"]


def detect_format(path: str | Path) -> str:
    ext = Path(path).suffix.lower()
    if ext in (".xmf", ".xdmf"):
        return "xdmf"
    if ext in (".h5", ".hdf5"):
        return "felics_h5"
    if ext in (".vtu", ".vtk", ".pvtu"):
        return "vtu"
    raise ValueError(f"Cannot tell the format of {Path(path).name}; set 'format' explicitly")


def read_source(path: str | Path, fields: list[str] | None = None, fmt: str = "auto") -> MeshData:
    fmt = detect_format(path) if fmt == "auto" else fmt
    if fmt == "xdmf":
        from isoblend.io.xdmf import read_xdmf

        return read_xdmf(path, fields)
    if fmt == "felics_h5":
        from isoblend.io.felics_h5 import read_felics_h5

        return read_felics_h5(path, fields)
    if fmt == "vtu":
        from isoblend.io.vtu import read_vtu

        return read_vtu(path, fields)
    raise ValueError(f"Unknown format {fmt!r}; expected one of {FORMATS}")


def list_fields(path: str | Path, fmt: str = "auto") -> list[str]:
    fmt = detect_format(path) if fmt == "auto" else fmt
    if fmt == "xdmf":
        from isoblend.io.xdmf import list_xdmf_fields

        return list_xdmf_fields(path)
    if fmt == "felics_h5":
        from isoblend.io.felics_h5 import has_coordinates, list_felics_h5_fields

        if not has_coordinates(path) and Path(path).with_suffix(".xmf").exists():
            return list_fields(Path(path).with_suffix(".xmf"), "xdmf")
        return list_felics_h5_fields(path)
    if fmt == "vtu":
        from isoblend.io.vtu import list_vtu_fields

        return list_vtu_fields(path)
    raise ValueError(f"Unknown format {fmt!r}")
