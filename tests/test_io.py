import numpy as np
import pytest
from conftest import write_felics_xdmf

from isoblend.io import list_fields, read_source
from isoblend.io.names import parse_mode_name, partner_path
from isoblend.io.xdmf import evaluate_function, split_hdf_reference


def test_xdmf_2d_real_imag_and_topology(tmp_path, annulus):
    pts, tris = annulus
    ux = (pts[:, 0] + 1j * pts[:, 1]) ** 2
    path = write_felics_xdmf(tmp_path, "Mode_Resolvent_Response_Omega_0.700_GainNb_3", pts, {"ux": ux}, tris)
    mesh = read_source(path)
    assert mesh.dim == 2 and mesh.n_points == len(pts)
    np.testing.assert_allclose(mesh.fields["ux"], ux)
    np.testing.assert_array_equal(mesh.cells["triangle"], tris)
    assert mesh.metadata["kind"] == "response"
    assert mesh.metadata["gain_number"] == 3
    assert mesh.metadata["omega"] == pytest.approx(0.7)
    assert list_fields(path) == ["ux"]


def test_xdmf_magnitude_angle_functions(tmp_path, annulus):
    pts, _ = annulus
    p = np.exp(1j * pts[:, 0]) * (1 + pts[:, 1] ** 2)
    path = write_felics_xdmf(tmp_path, "mode", pts, {"p": p}, mag_angle=True)
    np.testing.assert_allclose(read_source(path).fields["p"], p, atol=1e-12)


def test_xdmf_3d_and_flat_z_dropped(tmp_path):
    rng = np.random.default_rng(0)
    pts3 = rng.random((50, 3))
    path = write_felics_xdmf(tmp_path / "a", "m", pts3, {"u": rng.random(50) + 0j})
    assert read_source(path).dim == 3
    flat = np.column_stack([pts3[:, :2], np.full(50, 0.25)])
    mesh = read_source(write_felics_xdmf(tmp_path / "b", "m", flat, {"u": rng.random(50) + 0j}))
    assert mesh.dim == 2 and mesh.metadata["flat_z"] == 0.25


def test_unknown_field_lists_available(tmp_path, annulus):
    pts, _ = annulus
    path = write_felics_xdmf(tmp_path, "m", pts, {"ux": pts[:, 0] + 0j})
    with pytest.raises(KeyError, match="Available"):
        read_source(path, fields=["uy"])


def test_function_evaluator_is_safe():
    a, b = np.array([2.0]), np.array([0.0])
    assert evaluate_function("$0*(cos($1))", [a, b])[0] == pytest.approx(2.0)
    assert evaluate_function("$0 - 0", [a])[0] == 2.0
    with pytest.raises(ValueError):
        evaluate_function("__import__('os')", [a])


def test_hdf_reference_with_drive_letter():
    assert split_hdf_reference(r"C:\data\m.h5:/coordinates/x") == (r"C:\data\m.h5", "/coordinates/x")
    assert split_hdf_reference(" mesh.h5:ux_real ") == ("mesh.h5", "ux_real")


@pytest.mark.parametrize("name, expected", [
    ("Mode_Modal_Direct_Omega_0.731+0.005j.xmf", ("modal", "direct", 0.731 + 0.005j, None)),
    ("Mode_Resolvent_Forcing_Omega_0.700_GainNb_0.xmf", ("resolvent", "forcing", 0.7, 0)),
    ("ModalSolution_Omega_Direct_(0.727+0.001j).xmf", ("modal", "direct", 0.727 + 0.001j, None)),
    ("Resolvent_Omega0.7_Forcing_gain1.xmf", ("resolvent", "forcing", 0.7, 1)),
    ("Mode_Modal_Adjoint_Omega_1.2-0.04j.xmf", ("modal", "adjoint", 1.2 - 0.04j, None)),
])
def test_parse_mode_name(name, expected):
    m = parse_mode_name(name)
    assert (m["analysis"], m["kind"], m["gain_number"]) == (expected[0], expected[1], expected[3])
    assert m["omega"] == pytest.approx(expected[2])


def test_partner_path():
    p = partner_path("out/Mode_Resolvent_Response_Omega_0.700_GainNb_0.xmf", "forcing")
    assert p.name == "Mode_Resolvent_Forcing_Omega_0.700_GainNb_0.xmf"


def test_vtu_complex_pairs_and_vectors(tmp_path):
    import meshio

    rng = np.random.default_rng(1)
    pts = rng.random((40, 3))
    data = {"p_real": rng.random(40), "p_imag": rng.random(40), "U": rng.random((40, 3)), "T": rng.random(40)}
    path = tmp_path / "f.vtu"
    meshio.write(path, meshio.Mesh(pts, [("vertex", np.arange(40)[:, None])], point_data=data))
    mesh = read_source(path)
    assert set(mesh.fields) == {"p", "U", "T"}
    np.testing.assert_allclose(mesh.fields["p"], data["p_real"] + 1j * data["p_imag"])
    np.testing.assert_allclose(mesh.select("U", 1), data["U"][:, 1])
    np.testing.assert_allclose(mesh.select("U", "magnitude"), np.linalg.norm(data["U"], axis=1))
    with pytest.raises(ValueError):
        mesh.select("U")


def test_legacy_felics_h5(tmp_path):
    import h5py

    rng = np.random.default_rng(2)
    x, y = rng.random(30), rng.random(30)
    q = rng.random(30) * np.exp(1j * rng.random(30))
    path = tmp_path / "Resolvent_Omega6.283_Response_gain0.h5"
    with h5py.File(path, "w") as f:
        f["/coordinates/x"], f["/coordinates/y"] = x, y
        f["/fluctuation/0/pointData/ux/magnitude"] = np.abs(q)
        f["/fluctuation/0/pointData/ux/angle"] = np.angle(q)
    mesh = read_source(path)
    np.testing.assert_allclose(mesh.fields["ux"], q)
    assert mesh.metadata["omega"] == pytest.approx(6.283)
