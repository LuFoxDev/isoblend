import json

import numpy as np
import pytest
from conftest import write_felics_xdmf

from isoblend.config import ConfigError, config_from_dict, load_config
from isoblend.core import quantity
from isoblend.pipeline import Pipeline
from isoblend.presets import resolvent_sources, response_forcing_layers


def _base(path):
    return {
        "source": {"path": str(path)},
        "coordinates": {"system": "cartesian2d", "wavenumber": 3.0},
        "sampling": {"resolution": [40, 40, 12]},
        "isosurfaces": [{"field": "ux", "levels": [0.3]}],
        "animation": {"frames": 8},
    }


def test_unknown_key_suggests(tmp_path):
    raw = _base(tmp_path / "x.xmf")
    raw["isosurfaces"][0]["levles"] = [0.1]
    with pytest.raises(ConfigError, match="did you mean 'levels'"):
        config_from_dict(raw)


def test_validation_errors(tmp_path):
    raw = _base(tmp_path / "x.xmf")
    raw["coordinates"]["system"] = "polar"
    with pytest.raises(ConfigError, match="coordinates.system"):
        config_from_dict(raw)
    raw = _base(tmp_path / "x.xmf")
    raw["isosurfaces"][0]["source"] = "nope"
    with pytest.raises(ConfigError, match="not one of"):
        config_from_dict(raw)


def test_load_config_resolves_relative_paths_and_env(tmp_path, monkeypatch):
    monkeypatch.setenv("MYDATA", "data")
    raw = _base("${MYDATA}/mode.xmf")
    (tmp_path / "cfg.json").write_text(json.dumps(raw))
    cfg = load_config(tmp_path / "cfg.json")
    assert cfg.sources["main"].path == str((tmp_path / "data" / "mode.xmf").resolve())
    assert cfg.coordinates.z_extent() == pytest.approx((0.0, 2 * np.pi / 3.0))


def _write_pair(folder, annulus):
    pts, tris = annulus
    x, y = pts[:, 0], pts[:, 1]
    resp = np.exp(-((x - 1.5) ** 2 + y**2)) * np.exp(1j * (2 * x + 0.7))
    forc = np.exp(-((x + 1.5) ** 2 + y**2)) * np.exp(1j * (x - 0.4))
    r = write_felics_xdmf(folder, "Mode_Resolvent_Response_Omega_0.500_GainNb_0", pts, {"ux": resp}, tris)
    write_felics_xdmf(folder, "Mode_Resolvent_Forcing_Omega_0.500_GainNb_0", pts, {"ux": forc}, tris)
    return r, resp, forc


def test_pipeline_response_forcing(tmp_path, annulus):
    resp_path, resp, forc = _write_pair(tmp_path, annulus)
    sources = resolvent_sources(resp_path)
    layers = response_forcing_layers("ux", level=0.3)
    raw = {
        "sources": {k: {"path": v.path} for k, v in sources.items()},
        "coordinates": {"system": "cartesian2d", "wavenumber": 2.0},
        "sampling": {"resolution": [50, 50, 16]},
        "isosurfaces": [{"source": lay.source, "field": lay.field, "levels": lay.levels,
                         "colors": lay.colors} for lay in layers],
        "animation": {"frames": 6},
    }
    pipe = Pipeline(config_from_dict(raw), log=lambda *_: None).load()
    assert pipe.omega == pytest.approx(0.5)
    times = pipe.times()
    assert len(times) == 6 and times[1] == pytest.approx(2 * np.pi / 0.5 / 6)

    # phase reference: the response peaks real and positive; the forcing keeps its relative phase
    rv = pipe.volumes[("response", "ux", None)].values
    fv = pipe.volumes[("forcing", "ux", None)].values
    i = quantity.reference_index(rv)
    assert rv[i].real > 0 and abs(rv[i].imag) < 1e-9 * abs(rv[i])
    r0, f0 = rv[:, :, 0], fv[:, :, 0]           # z = 0: no spanwise phase factor
    ri = np.unravel_index(np.argmax(np.abs(r0)), r0.shape)
    fj = np.unravel_index(np.argmax(np.abs(f0)), f0.shape)
    raw_ratio = np.angle(np.exp(1j * (-1.5 - 0.4)) / np.exp(1j * (2 * 1.5 + 0.7)))
    assert np.angle(f0[fj] / r0[ri]) == pytest.approx(raw_ratio, abs=0.15)

    items = pipe.frame(times[2])
    assert [it.sign for it in items] == [1, -1, 1, -1]
    assert all(it.surface is not None for it in items)
    assert items[2].color == (1.0, 0.8, 0.05, 1.0)


def test_pipeline_static_real_field_single_frame(tmp_path, annulus):
    pts, tris = annulus
    path = write_felics_xdmf(tmp_path, "MeanFlow", pts, {"ux": pts[:, 0] + 0j}, tris)
    raw = _base(path)
    raw["isosurfaces"][0].update({"mode": "single", "scale": "absolute", "levels": [-1.0], "part": "real"})
    pipe = Pipeline(config_from_dict(raw), log=lambda *_: None).load()
    assert pipe.times() == [0.0]
    (item,) = pipe.frame(0.0)
    assert item.surface is not None and item.level_abs == -1.0


def test_felics_tests_resolvent(felics_tests_dir):
    """Integration test against the real FELiCS compressible-cylinder resolvent case."""
    out = felics_tests_dir / "COMPRESSIBLE_CYL_LSA_RA" / "OutResolvent"
    if not out.is_dir():
        out = out.with_name("OutResolventCompare")
    resp = out / "Mode_Resolvent_Response_Omega_0.700_GainNb_0.xmf"
    raw = {
        "sources": {k: {"path": v.path} for k, v in resolvent_sources(resp).items()},
        "coordinates": {"system": "cylindrical", "m": 1, "theta_range_deg": [0, 270]},
        "sampling": {"resolution": [120, 40, 48], "crop": {"x": [-2, 10], "r": [0, 3]}},
        "isosurfaces": [{"source": "response", "field": "ux"}, {"source": "forcing", "field": "ux"}],
    }
    pipe = Pipeline(config_from_dict(raw), log=lambda *_: None).load()
    items = pipe.frame(pipe.times()[0])
    assert all(it.surface is not None for it in items)


def test_retired_and_symmetry_keys():
    base = {"source": {"path": "a.vtu", "symmetry": {"axis": "y", "position": "min"}},
            "isosurfaces": [{"field": "u"}]}
    cfg = config_from_dict({**base, "camera": {"zoom_percent": 10, "zoom_frames": 5, "fov_deg": 20}})
    assert cfg.camera.fov_deg == 20 and not hasattr(cfg.camera, "zoom_percent")      # ignored in old configs
    assert cfg.sources["main"].symmetry.position == "min"
    base["source"]["symmetry"]["position"] = "middle"
    with pytest.raises(ConfigError, match="position"):
        config_from_dict(base)


@pytest.mark.parametrize("folder, settings", [("CYLINDER_WAKE_MODAL_RA", "cylinder_wake_modal.json"),
                                              ("PVC_FUEL_INJECTOR", "pvc_fuel_injector.json")])
def test_felics_tests_open_settings(felics_tests_dir, folder, settings):
    from isoblend import felics
    from isoblend.gui import state
    from isoblend.io import read_source

    case = felics.read_settings(felics_tests_dir / folder / settings)
    modes = felics.list_modes(case)
    assert modes and modes[0].kind == "direct"
    raw = state.new_config(modes[0].path, read_source(modes[0].path), log=lambda *_: None, case=case)
    raw["sampling"]["resolution"] = [40, 20, 20]
    pipe = Pipeline(config_from_dict(raw), log=lambda *_: None).load()
    assert any(it.surface is not None for it in pipe.frame(0.0))
