"""Geometry layer: boundaries, expansion to 3D, clipping, STEP import."""

from __future__ import annotations

import numpy as np
import pytest
from conftest import annulus_mesh, write_felics_xdmf

from isoblend.config import config_from_dict
from isoblend.geometry import build_geometry, gmsh_available, list_boundaries, read_mesh_boundaries, style_of
from isoblend.geometry.boundaries import Boundary, data_outline, default_display
from isoblend.geometry.shapes import (
    clip_segments,
    clip_triangles,
    closed_loops,
    cut_sector,
    extrude_with_caps,
    mirror_mesh,
    nice_spacing,
    revolve,
)
from isoblend.materials import GEOMETRY_PRESETS


def _area(v, f):
    return 0.5 * np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1).sum()


def test_data_outline_finds_body_and_domain():
    pts, tri = annulus_mesh(r_in=0.5, r_out=3.0)
    parts = data_outline(pts, {"triangle": tri})
    names = {b.name: b for b in parts}
    assert set(names) == {"domain outline", "body 1"}
    body = names["body 1"]
    assert body.inner and default_display(body) == "solid"
    assert np.allclose(np.linalg.norm(body.points, axis=1), 0.5)
    assert default_display(names["domain outline"]) == "empty"


@pytest.mark.parametrize("name, expected", [("wall", "solid"), ("WALL_cylinder", "solid"), ("inlet", "empty"),
                                            ("zeroDirichlet", "empty"), ("farfield", "empty"),
                                            ("whatever", "empty")])
def test_default_display_by_name(name, expected):
    assert default_display(Boundary(name, "line", np.zeros((2, 2)), np.array([[0, 1]]))) == expected


def test_clip_segments_to_box():
    pts = np.array([[-1.0, 0.5], [2.0, 0.5], [0.5, -3.0], [0.5, -2.0]])
    p, s = clip_segments(pts, np.array([[0, 1], [2, 3]]), (0.0, 0.0), (1.0, 1.0))
    assert len(s) == 1
    assert np.allclose(np.sort(p[s[0], 0]), [0.0, 1.0]) and np.allclose(p[s[0], 1], 0.5)


def test_clip_triangles_exact_area():
    v = np.array([[0, 0, 0], [2, 0, 0], [2, 2, 0], [0, 2, 0]], float)
    f = np.array([[0, 1, 2], [0, 2, 3]])
    cv, cf = clip_triangles(v, f, (0.5, 0.5, -1), (1.5, 1.0, 1))
    assert np.isclose(_area(cv, cf), 1.0 * 0.5)
    assert cv[:, 0].min() >= 0.5 - 1e-12 and cv[:, 1].max() <= 1.0 + 1e-12


def test_extrude_caps_closed_inner_loop_only():
    t = np.linspace(0, 2 * np.pi, 33)[:-1]
    circle = np.column_stack([np.cos(t), np.sin(t)])
    segs = np.column_stack([np.arange(32), (np.arange(32) + 1) % 32])
    assert len(closed_loops(segs)) == 1
    v, f = extrude_with_caps(circle, segs, 0.0, 2.0, (-5, -5, 0), (5, 5, 2))
    assert len(f) == 2 * 32 + 2 * 30                # side quads + two caps of a 32-gon
    v2, f2 = extrude_with_caps(circle, segs, 0.0, 2.0, (-1, -5, 0), (5, 5, 2))   # touches the box
    assert len(f2) == 2 * 32


def test_revolve_welds_axis_and_covers_cutout():
    pts = np.array([[0.0, 0.0], [0.0, 1.0], [1.0, 1.0]])     # disc (on the axis) + cylinder wall
    segs = np.array([[0, 1], [1, 2]])
    v, f = revolve(pts, segs, (0, 360), 5.0)
    assert np.sum(np.linalg.norm(v[:, 1:], axis=1) < 1e-12) == 1          # one welded axis point
    assert np.isclose(_area(v, f), np.pi + 2 * np.pi, rtol=0.01)
    v, f = revolve(pts, segs, (0, 180), 5.0)
    assert np.isclose(_area(v, f), 0.5 * 3 * np.pi, rtol=0.01)
    assert v[:, 2].min() >= -1e-12                                         # θ ∈ [0, π] → z = r sin θ ≥ 0


def test_mirror_mesh_doubles_area():
    v = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], float)
    w, g = mirror_mesh(v, np.array([[0, 1, 2]]), 1, 1.5)
    assert len(g) == 2 and np.isclose(_area(w, g), 1.0) and np.isclose(w[:, 1].max(), 3.0)


def test_nice_spacing():
    assert nice_spacing(10.0) == 1.0 and nice_spacing(0.37) == 0.05 and nice_spacing(170) == 20.0


def test_msh_boundaries_with_felics_names(tmp_path):
    meshio = pytest.importorskip("meshio")
    pts = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)
    lines = np.array([[0, 1], [1, 2], [2, 3], [3, 0]])
    mesh = meshio.Mesh(pts, [("line", lines), ("triangle", np.array([[0, 1, 2], [0, 2, 3]]))],
                       cell_data={"gmsh:physical": [np.array([7, 8, 8, 9]), np.array([1, 1])],
                                  "gmsh:geometrical": [np.array([1, 2, 2, 3]), np.array([1, 1])]},
                       field_data={"bottom": np.array([7, 1]), "sides": np.array([8, 1]),
                                   "top": np.array([9, 1])})
    path = tmp_path / "m.msh"
    meshio.write(path, mesh, file_format="gmsh22", binary=False)
    (tmp_path / "boundaries.json").write_text('{"8": {"name": "wall"}}')
    bs = {b.name: b for b in read_mesh_boundaries(path, tmp_path / "boundaries.json")}
    assert set(bs) == {"bottom", "wall", "top"}
    assert bs["wall"].n_cells == 2 and bs["wall"].kind == "line"


def test_build_geometry_cartesian2d_from_data_outline(tmp_path):
    from isoblend.pipeline import Pipeline

    pts, tri = annulus_mesh(r_in=0.5, r_out=3.0, n_r=12, n_t=48)
    ux = np.exp(-((pts[:, 0] - 1.5) ** 2 + pts[:, 1] ** 2)) * (1 + 0.5j)
    path = write_felics_xdmf(tmp_path, "Mode_Resolvent_Response_Omega_0.700_GainNb_0", pts, {"ux": ux}, tri)
    raw = {"source": {"path": str(path)}, "coordinates": {"system": "cartesian2d", "wavenumber": 2.0},
           "sampling": {"resolution": [30, 30, 10], "crop": {"x": [-2.0, 2.5]}},
           "isosurfaces": [{"field": "ux", "levels": [0.3], "mode": "dual"}], "animation": {"frames": 1},
           "geometry": {"boundaries": {"body 1": {"display": "solid_grid", "roughness": 0.6,
                                                    "material": {"metallic": 0.1, "ior": 2.0}}}}}
    cfg = config_from_dict(raw, base_dir=tmp_path)
    assert [style_of(cfg, b).display for b in list_boundaries(cfg)] == ["empty", "solid_grid"]
    pipe = Pipeline(cfg, log=lambda *a: None).load()
    (item,) = build_geometry(cfg, pipe, log=lambda *a: None)
    assert item.display == "solid_grid" and item.grid_spacing > 0
    # preset < roughness < material; parameters of other displays are left out
    assert item.material == {**GEOMETRY_PRESETS["solid_grid"], "roughness": 0.6, "metallic": 0.1}
    lo, hi = pipe.bounds()
    assert np.allclose(item.vertices[:, 2].min(), lo[2]) and np.allclose(item.vertices[:, 2].max(), hi[2])
    assert np.allclose(np.linalg.norm(item.vertices[:, :2], axis=1).max(), 0.5)


@pytest.mark.skipif(not gmsh_available(), reason="gmsh not installed")
def test_step_import(tmp_path):
    import gmsh

    from isoblend.geometry import read_step

    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.occ.addBox(0, 0, 0, 10, 20, 30)
    gmsh.model.occ.addSphere(50, 0, 0, 5)
    gmsh.model.occ.synchronize()
    gmsh.write(str(tmp_path / "parts.step"))
    gmsh.finalize()
    bodies = read_step(tmp_path / "parts.step", scale=0.001, offset=(1, 0, 0))
    assert len(bodies) == 2
    (_, vb, fb), (_, vs, fs) = sorted(bodies, key=lambda b: len(b[2]))
    box = vb if np.ptp(vb[:, 2]) > 0.02 else vs
    assert np.allclose(box.min(axis=0), [1, 0, 0], atol=1e-9)
    assert np.allclose(box.max(axis=0), [1.01, 0.02, 0.03])


def test_mirrored_geometry_uses_the_plane_of_the_data(tmp_path):
    """A body that does not touch the symmetry plane is mirrored across the data's plane, not its own edge."""
    x, y = np.meshgrid(np.linspace(0, 4, 41), np.linspace(0, 2, 21), indexing="ij")
    pts = np.column_stack([x.ravel(), y.ravel()])
    idx = np.arange(41 * 21).reshape(41, 21)
    tris = []
    for i in range(40):
        for j in range(20):
            if 15 <= i < 20 and 8 <= j < 12:          # hole: a body at y = 0.8 ... 1.2
                continue
            a, b, c, d = idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]
            tris += [[a, b, c], [a, c, d]]
    path = write_felics_xdmf(tmp_path, "Mode_Modal_Direct_Omega_1.0+0.0j", pts, {"ux": pts[:, 0] + 0j},
                             np.array(tris))
    for position, expected in (("min", (-1.2, 1.2)), ("max", (0.8, 3.2))):
        cfg = config_from_dict({
            "source": {"path": str(path), "symmetry": {"axis": "y", "position": position}},
            "coordinates": {"system": "cartesian2d", "z_range": [0, 1]},
            "sampling": {"resolution": [20, 20, 4]}, "isosurfaces": [{"field": "ux"}]})
        from isoblend.pipeline import Pipeline

        pipe = Pipeline(cfg, log=lambda *_: None).load()
        body = [g for g in build_geometry(cfg, pipe, log=lambda *_: None) if g.display == "solid"]
        ys = np.concatenate([g.vertices[:, 1] for g in body])
        assert (ys.min(), ys.max()) == pytest.approx(expected)


def _half_disc_case(tmp_path, **raw):
    x, r = np.meshgrid(np.linspace(0, 4, 21), np.linspace(0, 1, 11), indexing="ij")
    pts = np.column_stack([x.ravel(), r.ravel()])
    path = write_felics_xdmf(tmp_path, "Mode_Modal_Direct_Omega_1.0+0.0j", pts, {"ux": pts[:, 0] + 0j})
    return {"source": {"path": str(path)}, "isosurfaces": [{"field": "ux"}],
            "sampling": {"resolution": [10, 6, 9]}, **raw}


@pytest.mark.skipif(not gmsh_available(), reason="gmsh not installed")
def test_step_body_is_mirrored_and_cut_to_its_own_sector(tmp_path):
    import gmsh

    from isoblend.pipeline import Pipeline

    gmsh.initialize()
    try:
        gmsh.model.occ.addBox(1, -0.5, -0.5, 1, 1, 1)
        gmsh.model.occ.synchronize()
        gmsh.write(str(tmp_path / "box.step"))
    finally:
        gmsh.finalize()
    step = [{"path": str(tmp_path / "box.step"), "scale": 1.0, "display": "solid"}]

    def body(raw):
        cfg = config_from_dict(raw)
        items = build_geometry(cfg, Pipeline(cfg, log=lambda *_: None).load(), log=lambda *_: None)
        return next(g for g in items if g.vertices[:, 0].min() > 0.5)

    raw = _half_disc_case(tmp_path, geometry={"step": step, "from_data": False, "theta_range_deg": [90, 360]},
                          coordinates={"system": "cylindrical", "theta_range_deg": [0, 90]})
    v = body(raw).vertices                       # independent of the 0 ... 90° sector of the data
    assert v[:, 1].min() == pytest.approx(-0.5) and v[:, 2].min() == pytest.approx(-0.5)
    assert not np.any((v[:, 1] > 1e-6) & (v[:, 2] > 1e-6))

    raw["coordinates"]["theta_range_deg"] = [0, 360]
    raw["geometry"]["theta_range_deg"] = None
    raw["source"]["symmetry"] = {"axis": "x", "position": "min"}
    v = build_all(raw)
    assert (v[:, 0].min(), v[:, 0].max()) == pytest.approx((-2, 2))


def build_all(raw):
    from isoblend.pipeline import Pipeline

    cfg = config_from_dict(raw)
    items = build_geometry(cfg, Pipeline(cfg, log=lambda *_: None).load(), log=lambda *_: None)
    return np.vstack([g.vertices for g in items])


def test_geometry_is_mirrored_when_only_a_later_layer_has_symmetry(tmp_path):
    raw = _half_disc_case(tmp_path, coordinates={"system": "cylindrical"})
    src = raw.pop("source")
    raw["sources"] = {"a": src, "b": {**src, "symmetry": {"axis": "x", "position": "min"}}}
    raw["isosurfaces"] = [{"source": "a", "field": "ux"}, {"source": "b", "field": "ux"}]
    (tmp_path / "m.msh").write_text(
        "$MeshFormat\n2.2 0 8\n$EndMeshFormat\n$Nodes\n4\n1 1 0.5 0\n2 3 0.5 0\n3 0 0 0\n4 0 1 0\n$EndNodes\n"
        "$Elements\n2\n1 1 2 1 1 1 2\n2 2 2 2 2 1 2 4\n$EndElements\n")
    raw["geometry"] = {"mesh": str(tmp_path / "m.msh"), "boundaries": {"tag 1": {"display": "solid"}}}
    v = build_all(raw)
    assert (v[:, 0].min(), v[:, 0].max()) == pytest.approx((-3, 3))


@pytest.mark.parametrize("sector", [(90, 360), (0, 90), (30, 210), (-45, 45)])
def test_cut_sector(sector):
    t = np.radians(np.arange(0, 360, 10.0))
    v = np.vstack([np.column_stack([np.full(36, x), np.cos(t), np.sin(t)]) for x in (0.0, 1.0)])
    i, j = np.arange(36), np.roll(np.arange(36), -1)
    f = np.vstack([np.column_stack([i, j, j + 36]), np.column_stack([i, j + 36, i + 36])])

    def area(v, f):
        return 0.5 * np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1).sum()

    w, g = cut_sector(v, f, sector)
    c = w[g].mean(axis=1)
    rel = (np.degrees(np.arctan2(c[:, 2], c[:, 1])) - sector[0]) % 360
    assert np.all(rel <= sector[1] - sector[0] + 1e-6)
    assert area(w, g) == pytest.approx(area(v, f) * (sector[1] - sector[0]) / 360, rel=1e-2)
