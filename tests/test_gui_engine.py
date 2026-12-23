"""Preview engine: first frame on request, all others in the background."""

import numpy as np
import pytest

pytest.importorskip("PySide6")

from conftest import write_felics_xdmf  # noqa: E402

from isoblend.gui.engine import PreviewEngine  # noqa: E402


@pytest.fixture
def raw(tmp_path):
    x, y = np.meshgrid(np.linspace(0, 4, 21), np.linspace(0, 1, 11), indexing="ij")
    pts = np.column_stack([x.ravel(), y.ravel()])
    path = write_felics_xdmf(tmp_path, "Mode_Modal_Direct_Omega_1.0+0.0j", pts,
                             {"ux": np.exp(2j * pts[:, 0]) * np.sin(np.pi * pts[:, 1])})
    return {"sources": {"main": {"path": str(path)}}, "isosurfaces": [{"field": "ux", "levels": [0.4]}],
            "coordinates": {"system": "cartesian2d", "wavenumber": 1.0},
            "sampling": {"resolution": [16, 10, 8]}, "animation": {"frames": 6}}


def test_fill_computes_the_other_frames(raw):
    e = PreviewEngine(lambda *_: None)
    first = e.compute(raw, None, 0, 1.0)
    assert e.ready() == (1, 6) and first.frame == 0
    ticks = []
    e.fill(lambda: ticks.append(1))
    assert e.ready() == (6, 6) and len(ticks) == 5
    direct = e.pipe.frame(e.pipe.times()[3])
    assert np.array_equal(e.stored(3)[0].surface.vertices, direct[0].surface.vertices)


def test_colours_keep_the_frames_but_levels_do_not(raw):
    e = PreviewEngine(lambda *_: None)
    e.compute(raw, None, 0, 1.0)
    e.fill()
    raw["isosurfaces"][0].update(colors=[[0, 1, 0, 1], [0, 0, 1, 1]], alpha=0.5)
    e.compute(raw, None, 0, 1.0)
    assert e.ready() == (6, 6)
    assert [it.color for it in e.stored(4)] == [(0, 1, 0, 1), (0, 0, 1, 1)] and e.stored(4)[0].alpha == 0.5
    raw["isosurfaces"][0]["levels"] = [0.2]
    e.compute(raw, None, 2, 1.0)
    assert e.ready() == (1, 6) and e.stored(0) is None


def test_memory_limit_and_new_data(raw):
    e = PreviewEngine(lambda *_: None)
    e.compute(raw, None, 0, 1.0)
    e.MAX_BYTES = int(2.5 * e.bytes)
    e.fill()                                            # returns although frames are missing
    assert 1 <= e.ready()[0] < 6
    assert e.compute(raw, None, 5, 1.0).items           # still computed on request
    e.invalidate()
    assert e.stored(0) is None
    e.fill()                                            # nothing to do until the new data is there


def test_surface_ranges_cover_all_frames(raw):
    e = PreviewEngine(lambda *_: None)
    box = e.surface_ranges(raw, None, 0, 1.0)
    every = np.vstack([it.surface.vertices for i in range(6) for it in e.stored(i) if it.surface is not None])
    assert np.allclose([box[k] for k in "xyz"], np.column_stack([every.min(0), every.max(0)]))
    raw["isosurfaces"][0].update(levels=[50.0], scale="absolute")
    assert e.surface_ranges(raw, None, 0, 1.0) == {}


def test_surface_ranges_cylindrical(raw):
    raw["coordinates"] = {"system": "cylindrical", "m": 1}
    box = PreviewEngine(lambda *_: None).surface_ranges(raw, None, 0, 1.0)
    assert set(box) == {"x", "r"} and 0 <= box["r"][0] < box["r"][1] <= 1.0 + 1e-9
