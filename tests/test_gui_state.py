"""The GUI's config handling (no Qt needed)."""

from __future__ import annotations

import json

import numpy as np
from conftest import annulus_mesh, write_felics_xdmf

from isoblend import felics
from isoblend.config import config_from_dict
from isoblend.gui import state
from isoblend.io import read_source
from isoblend.io.mesh import MeshData


def test_get_put_with_schema_defaults():
    raw: dict = {}
    assert state.get(raw, "camera.fov_deg") == 30.0
    assert state.get(raw, "render.resolution.0") == 1920          # entry of a default list
    assert state.get(raw, "isosurfaces.0.levels") == [0.2]
    assert state.get(raw, "geometry.boundaries.wall.display") == "solid"
    state.put(raw, "sampling.resolution.1", 50)
    assert raw["sampling"]["resolution"] == [200, 50, 100]
    state.put(raw, "isosurfaces.0.field", "ux")
    assert raw["isosurfaces"] == [{"field": "ux"}]
    state.delete(raw, "isosurfaces.0.field")
    assert raw["isosurfaces"] == [{}]


def test_new_config_resolvent_pair_with_felics_settings(tmp_path):
    case = tmp_path / "case"
    out = case / "OutResolvent"
    pts, tri = annulus_mesh(n_r=8, n_t=32)
    ux = (np.exp(-pts[:, 0] ** 2) * (1 + 1j)).astype(complex)
    resp = write_felics_xdmf(out, "Mode_Resolvent_Response_Omega_0.700_GainNb_0", pts, {"ux": ux}, tri)
    write_felics_xdmf(out, "Mode_Resolvent_Forcing_Omega_0.700_GainNb_0", pts, {"ux": ux}, tri)
    (case / "mesh").mkdir()
    (case / "mesh" / "m.msh").write_text("")
    (case / "settings.json").write_text(json.dumps({
        "Case": {"AnalysisMode": "Resolvent", "CoordinateSystem": "Cartesian", "m": 2.5, "nDim": 2,
                 "MeshFilePath": "mesh/m.msh"},
        "Export": {"ExportFolder": "OutResolvent"}}))
    raw = state.new_config(resp, read_source(resp), log=lambda *a: None)
    assert set(raw["sources"]) == {"response", "forcing"}
    assert [ly["source"] for ly in raw["isosurfaces"]] == ["response", "forcing"]
    assert raw["coordinates"] == {"system": "cartesian2d", "wavenumber": 2.5, "wave": "travelling",
                                  "z_periods": 1}
    assert raw["geometry"]["mesh"].endswith("m.msh")
    config_from_dict(raw, base_dir=tmp_path)          # valid as it is


def test_new_config_plain_mode_without_settings(tmp_path):
    pts, tri = annulus_mesh(n_r=8, n_t=32)
    path = write_felics_xdmf(tmp_path, "Mode_Modal_Direct_Omega_1.0+0.1j", pts,
                             {"ux": np.ones(len(pts), complex), "ur": np.ones(len(pts), complex)}, tri)
    raw = state.new_config(path, read_source(path), log=lambda *a: None)
    assert list(raw["sources"]) == ["main"]
    assert raw["coordinates"]["system"] == "cylindrical"          # guessed from the ur field
    config_from_dict(raw, base_dir=tmp_path)


def _case(folder, name, export, **case):
    (folder / f"{name}.json").write_text(json.dumps({
        "Case": {"AnalysisMode": "Modal", "CoordinateSystem": "Cartesian", "m": 0.0, "nDim": 2, **case},
        "Export": {"ExportFolder": export}}))
    return folder / f"{name}.json"


def test_felics_case_with_renamed_output_folder(tmp_path):
    """The settings name OutModal, the results are in OutModalCompare; a second case owns OutModalCons*."""
    pts, tri = annulus_mesh(n_r=6, n_t=24)
    u = {"ux": np.ones(len(pts), complex)}
    out = tmp_path / "OutModalCompare"
    direct = write_felics_xdmf(out, "Mode_Modal_Direct_Omega_0.727+0.001j", pts, u, tri)
    write_felics_xdmf(out, "Mode_Modal_Adjoint_Omega_0.727-0.001j", pts, u, tri)
    write_felics_xdmf(out, "MeanFlow", pts, u, tri)
    cons = write_felics_xdmf(tmp_path / "OutModalConsCompare", "Mode_Modal_Direct_Omega_1.0+0.0j", pts, u,
                             tri)
    settings = _case(tmp_path, "modal", "OutModal", m=1.5)
    settings_cons = _case(tmp_path, "modal_cons", "OutModalCons")
    (tmp_path / "boundaries.json").write_text('{"300": {"name": "wall"}}')

    modes = felics.list_modes(felics.read_settings(settings))
    assert [m.kind for m in modes] == ["direct", "adjoint", None]
    assert modes[0].path == direct
    assert modes[0].label == "Modal direct,  ω = 0.727 + 0.001i"
    assert [m.path for m in felics.list_modes(felics.read_settings(settings_cons))] == [cons]
    assert felics.find_settings(direct).settings.name == "modal.json"
    assert felics.find_settings(cons).settings.name == "modal_cons.json"
    # the case given explicitly wins over the search
    raw = state.new_config(cons, read_source(cons), log=lambda *a: None, case=felics.read_settings(settings))
    assert raw["coordinates"]["wavenumber"] == 1.5
    config_from_dict(raw, base_dir=tmp_path)


def test_felics_case_without_results(tmp_path):
    case = felics.read_settings(_case(tmp_path, "modal", "Out"))
    assert felics.list_modes(case) == []
    assert felics.is_settings(json.loads((tmp_path / "modal.json").read_text()))
    assert not felics.is_settings({"sources": {}})


def test_data_ranges_with_symmetry_and_expansion():
    pts = np.array([[0.0, 0.0], [4.0, 0.0], [4.0, 1.0], [0.0, 1.0]])
    mesh = MeshData(points=pts, fields={"ux": np.zeros(4)}, cells={}, metadata={})
    raw = {"sources": {"main": {"path": "a", "symmetry": {"axis": "y", "position": "min"}}},
           "isosurfaces": [{"field": "ux"}],
           "coordinates": {"system": "cartesian2d", "wavenumber": np.pi, "z_periods": 1.5}}
    assert state.data_ranges(raw, lambda _: None) == {}
    found = state.data_ranges(raw, lambda _: mesh)
    assert found["x"] == (0, 4) and found["y"] == (-1, 1) and np.allclose(found["z"], (0, 3))
    raw["coordinates"] = {"system": "cylindrical"}
    del raw["sources"]["main"]["symmetry"]
    assert state.data_ranges(raw, lambda _: mesh) == {"x": (0, 4), "r": (0, 1)}


def test_crop_around():
    data = {"x": (-1.0, 10.0), "r": (0.0, 1.0)}
    crop = state.crop_around({"x": (1.23456, 3.23456), "r": (0.02, 0.5)}, data, 0.1)
    assert crop == {"x": [1.034, 3.435], "r": [None, 0.548]}
    assert state.crop_around({"x": (-1.0, 10.0)}, data, 0.0) == {}
