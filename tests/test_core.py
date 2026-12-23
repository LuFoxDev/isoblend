import numpy as np
import pytest

from isoblend.core import quantity
from isoblend.core.contour import extract
from isoblend.core.grids import CartesianGrid, CylindricalGrid
from isoblend.core.interpolate import interpolate_2d, interpolate_3d
from isoblend.core.symmetry import mirror
from isoblend.core.volume import sample_cartesian2d, sample_cylindrical
from isoblend.io.mesh import MeshData


def test_interpolate_2d_exact_for_linear_and_masks_hole(annulus):
    pts, tris = annulus
    vals = (2 * pts[:, 0] - pts[:, 1] + 1) + 1j * pts[:, 1]
    targets = np.array([[1.5, 0.3], [-2.0, -1.0], [0.0, 0.0], [0.1, 0.2], [5.0, 0.0]])
    for tri in (tris, None):
        out, inside = interpolate_2d(pts, vals, targets, triangles=tri)
        assert list(inside) == [True, True, False, False, False]
        exp = (2 * targets[:2, 0] - targets[:2, 1] + 1) + 1j * targets[:2, 1]
        np.testing.assert_allclose(out[:2], exp, atol=1e-9)
        assert np.all(out[~inside] == 0)


def test_interpolate_structured_and_idw():
    x, y, z = np.linspace(0, 1, 6), np.linspace(0, 2, 5), np.linspace(-1, 1, 4)
    X, Y, Z = np.meshgrid(x, y, z, indexing="ij")
    pts = np.column_stack([X.ravel(), Y.ravel(), Z.ravel()])
    f = lambda p: p[:, 0] + 2 * p[:, 1] - p[:, 2]  # noqa: E731
    rng = np.random.default_rng(0)
    perm = rng.permutation(len(pts))
    targets = np.array([[0.33, 1.1, 0.2], [0.9, 0.1, -0.7]])
    out, inside = interpolate_3d(pts[perm], f(pts[perm]), targets)
    np.testing.assert_allclose(out, f(targets), atol=1e-12)
    assert inside.all()

    cloud = rng.random((4000, 3))
    out, inside = interpolate_3d(cloud, f(cloud), np.array([[0.5, 0.5, 0.5], [3.0, 3.0, 3.0]]))
    assert inside.tolist() == [True, False]
    assert out[0] == pytest.approx(1.0, abs=0.05) and out[1] == 0


def test_mirror_sym_and_antisym():
    pts = np.array([[0.0, 0.0, 0.1], [1.0, 0.0, 0.3]])
    U = np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])
    mesh = MeshData(pts, {"U": U, "p": np.array([7.0, 8.0]), "uz": np.array([3.0, 6.0])})
    m = mirror(mesh, "z", 0.3, "sym")
    assert m.n_points == 3                       # the point on the plane is not duplicated
    np.testing.assert_allclose(m.points[2], [0.0, 0.0, 0.5])
    np.testing.assert_allclose(m.fields["U"][2], [1.0, 2.0, -3.0])
    assert m.fields["p"][2] == 7.0 and m.fields["uz"][2] == -3.0
    a = mirror(mesh, "z", 0.3, "antisym")
    np.testing.assert_allclose(a.fields["U"][2], [-1.0, -2.0, 3.0])
    assert a.fields["p"][2] == -7.0 and a.fields["uz"][2] == 3.0


def _square(n=21):
    x = np.linspace(0, 1, n)
    X, Y = np.meshgrid(x, x, indexing="ij")
    return np.column_stack([X.ravel(), Y.ravel()])


def test_cartesian2d_conventions():
    pts = _square()
    q = np.full(len(pts), 2.0 * np.exp(0.3j))
    beta = 2 * np.pi
    trav = sample_cartesian2d(pts, q, (5, 5, 9), beta, "travelling", z_range=(0, 1))
    z = trav.grid.z
    np.testing.assert_allclose(trav.values[2, 2], 2 * np.exp(0.3j) * np.exp(1j * beta * z))
    st = sample_cartesian2d(pts, q, (5, 5, 9), beta, "standing", z_range=(0, 1))
    np.testing.assert_allclose(st.values[2, 2], 2 * np.exp(0.3j) * np.cos(beta * z), atol=1e-12)
    sp = sample_cartesian2d(pts, q, (5, 5, 9), beta, "standing", spanwise=True, z_range=(0, 1))
    np.testing.assert_allclose(sp.values[2, 2], 2j * np.exp(0.3j) * np.sin(beta * z), atol=1e-12)
    # peak over a period equals max|q̂| for every convention
    for vol in (trav, st, sp):
        assert quantity.normalization(vol.values, 1.0, "real") == pytest.approx(2.0, rel=1e-3)


def test_cylindrical_expansion_and_cutout():
    x = np.linspace(0, 1, 11)
    r = np.linspace(0, 1, 11)
    X, R = np.meshgrid(x, r, indexing="ij")
    pts = np.column_stack([X.ravel(), R.ravel()])
    vol = sample_cylindrical(pts, R.ravel() + 0j, (11, 11, 7), m=2, theta_range_deg=(0, 180))
    th = vol.grid.theta
    assert th[0] == 0 and th[-1] == pytest.approx(np.pi) and not vol.grid.full_turn
    np.testing.assert_allclose(vol.values[3, 5], 0.5 * np.exp(2j * th), atol=1e-12)


def test_quantity_parts_and_normalization():
    Q = np.array([[[1 + 1j, -2.0, 0.5j]]])
    assert quantity.normalization(Q, 1.0, "real") == pytest.approx(2.0)
    assert quantity.normalization(Q, 0.0, "real") == pytest.approx(2.0)
    assert quantity.normalization(Q, 0.0, "imag") == pytest.approx(1.0)
    # scanning a period reproduces max|Q|
    ts = np.linspace(0, 2 * np.pi, 400)
    scan = max(np.abs(quantity.evaluate(Q, 1.0, t, "real")).max() for t in ts)
    assert scan == pytest.approx(quantity.normalization(Q, 1.0, "real"), rel=1e-4)
    np.testing.assert_allclose(quantity.evaluate(Q, 1.0, np.pi / 2, "real"),
                               quantity.evaluate(Q, 1.0, 0.0, "imag"), atol=1e-12)
    phi = quantity.reference_phase(Q)
    peak = (Q * np.exp(-1j * phi)).ravel()[1]
    assert peak.real == pytest.approx(2.0) and abs(peak.imag) < 1e-12


def test_contour_sphere_cartesian():
    a = np.linspace(-1, 1, 41)
    grid = CartesianGrid(a, a, a)
    X, Y, Z = np.meshgrid(a, a, a, indexing="ij")
    f = 1 - np.sqrt(X**2 + Y**2 + Z**2)
    s = extract(f, 0.5, grid)
    radius = np.linalg.norm(s.vertices, axis=1)
    assert radius.mean() == pytest.approx(0.5, abs=0.01)
    # normals are parallel to the radius
    cos = np.abs(np.einsum("ij,ij->i", s.normals, s.vertices / radius[:, None]))
    assert cos.min() > 0.95
    assert extract(f, 2.0, grid) is None


def test_contour_cylindrical_grid_is_welded():
    x = np.linspace(0, 1, 11)
    r = np.linspace(0, 1, 21)
    th = np.linspace(0, 2 * np.pi, 33)
    grid = CylindricalGrid(x, r, th)
    f = np.broadcast_to((1 - r)[None, :, None], grid.shape).copy()
    s = extract(f, 0.5, grid)
    rad = np.hypot(s.vertices[:, 1], s.vertices[:, 2])
    np.testing.assert_allclose(rad, 0.5, atol=1e-9)
    # a closed tube: every edge is shared by exactly two faces except the two open ends
    edges = np.sort(np.vstack([s.faces[:, [0, 1]], s.faces[:, [1, 2]], s.faces[:, [2, 0]]]), axis=1)
    _, counts = np.unique(edges, axis=0, return_counts=True)
    assert (counts == 1).sum() == 2 * 32      # boundary edges only at x = 0 and x = 1


@pytest.mark.parametrize("axis, normal", [("x", "ux"), ("y", "uy"), ("z", "uz")])
def test_mirror_flips_the_component_normal_to_the_plane(axis, normal):
    i = "xyz".index(axis)
    pts = np.random.default_rng(0).random((50, 3)) + 1.0
    mesh = MeshData(points=pts, fields={n: np.ones(50) for n in ("ux", "uy", "uz", "p")})
    m = mirror(mesh, axis, "min", "sym")
    assert m.metadata["mirrored"]["position"] == pts[:, i].min()
    assert m.points[:, i].min() == pytest.approx(2 * pts[:, i].min() - pts[:, i].max())
    for name in mesh.fields:                      # the point on the plane is not duplicated
        assert np.all(m.fields[name][50:] == (-1 if name == normal else 1)), name
    a = mirror(mesh, axis, "max", "antisym")
    assert a.metadata["mirrored"]["position"] == pts[:, i].max()
    for name in mesh.fields:
        assert np.all(a.fields[name][50:] == (1 if name == normal else -1)), name


def test_fast_triangle_transforms_match_scipy(annulus):
    from scipy.spatial import Delaunay

    from isoblend.core.interpolate import _barycentric_transforms, _delaunay

    pts = annulus[0]
    ref = Delaunay(pts)
    ours = _barycentric_transforms(np.asarray(pts, float), ref.simplices)
    ok = np.isfinite(ref.transform).all(axis=(1, 2)) & np.isfinite(ours).all(axis=(1, 2))
    assert ok.mean() > 0.95
    assert np.allclose(ours[ok], ref.transform[ok], rtol=1e-6, atol=1e-6)
    assert _delaunay(np.asarray(pts, float)) is _delaunay(np.array(pts, float))      # shared between fields
