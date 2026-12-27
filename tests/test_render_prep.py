"""bpy-free parts of the render layer: axis mapping, camera framing, exchange files, config sections."""

from __future__ import annotations

import numpy as np
import pytest

from isoblend import exchange
from isoblend.config import CameraConfig, ConfigError, config_from_dict, config_to_dict
from isoblend.core.contour import Surface
from isoblend.render import quick_settings
from isoblend.scene_math import (
    box_corners,
    camera_basis,
    frame_camera,
    from_blender,
    rotation,
    rotation_from_view,
    same_view,
    to_blender,
    view_from_rotation,
)


@pytest.mark.parametrize("up", ["x", "y", "z"])
def test_axis_mapping_is_a_rotation_and_puts_up_axis_on_blender_z(up):
    r = rotation(up)
    assert np.allclose(r @ r.T, np.eye(3))
    assert np.isclose(np.linalg.det(r), 1.0)          # no mirroring: handedness preserved
    e = np.zeros(3)
    e["xyz".index(up)] = 1.0
    assert np.allclose(to_blender(e, up), [0, 0, 1])
    p = np.random.default_rng(0).normal(size=(5, 3))
    assert np.allclose(from_blender(to_blender(p, up), up), p)


def _projected(view, corners, fov_deg, w, h):
    right, up, back = camera_basis(view["location"], view["target"], view["up"])
    rel = corners - view["location"]
    depth = -(rel @ back)
    assert np.all(depth > 0)
    t = np.tan(np.radians(fov_deg) / 2)
    th, tv = (t, t * h / w) if w >= h else (t * w / h, t)
    return (rel @ right) / depth / th, (rel @ up) / depth / tv


def test_auto_camera_fits_the_box():
    cam = CameraConfig(up_axis="y", margin=1.0)
    lo, hi = np.array([-1.0, -2.0, 0.0]), np.array([10.0, 2.0, 6.0])
    view = frame_camera(cam, lo, hi, 1920, 1080)
    u, v = _projected(view, to_blender(box_corners(lo, hi), "y"), cam.fov_deg, 1920, 1080)
    extent = max(np.abs(u).max(), np.abs(v).max())
    assert 0.95 < extent <= 1.0 + 1e-9                 # touches the image border, nothing outside


def test_explicit_camera_location_and_orthographic_scale():
    cam = CameraConfig(up_axis="z", location=[0, -10, 0], target=[0, 0, 0], orthographic=True, margin=1.0)
    view = frame_camera(cam, [-2, -1, -1], [2, 1, 1], 1000, 500)
    assert np.allclose(view["location"], [0, -10, 0])
    assert np.isclose(view["ortho_scale"], 4.0)        # width 4 limits (height 2 · 2 aspect = 4)


def test_exchange_roundtrip(tmp_path):
    s = Surface(np.random.rand(4, 3), np.array([[0, 1, 2], [1, 2, 3]]), np.random.rand(4, 3))
    exchange.write_manifest(tmp_path, {"frames": [0], "camera": {"location": np.ones(3)}})
    assert exchange.read_manifest(tmp_path)["camera"]["location"] == [1.0, 1.0, 1.0]
    path = exchange.write_frame(tmp_path, 7, [s, None])
    assert path.name == "frame_0007.npz"
    (v, f, n), missing = exchange.read_frame(path, 2)
    assert missing is None
    assert np.allclose(v, s.vertices, atol=1e-6) and np.array_equal(f, s.faces) and n.shape == (4, 3)


def test_render_sections_roundtrip_and_validation(tmp_path):
    raw = {"source": {"path": "a.xmf"}, "isosurfaces": [{"field": "ux"}],
           "camera": {"up_axis": "z", "fov_deg": 40}, "render": {"samples": 8, "resolution": [640, 360]},
           "output": {"dir": "renders"}}
    cfg = config_from_dict(raw, base_dir=tmp_path)
    assert cfg.camera.up_axis == "z" and cfg.render.samples == 8
    assert cfg.output.dir == str((tmp_path / "renders").resolve())
    again = config_from_dict(config_to_dict(cfg))
    assert again.render.resolution == [640, 360] and again.camera.fov_deg == 40
    q = quick_settings(cfg)
    assert q.render.samples == 8 and q.render.resolution == [320, 180] and cfg.render.resolution == [640, 360]
    for bad in ({"render": {"engine": "LUXCORE"}}, {"camera": {"up_axis": "w"}},
                {"camera": {"fov": 30}}, {"isosurfaces": [{"field": "ux", "material": {"preset": "gold"}}]}):
        with pytest.raises(ConfigError):
            config_from_dict({**raw, **bad}, base_dir=tmp_path)


def _view(**kw):
    return frame_camera(CameraConfig(up_axis="y", **kw), [-1, -1, -1], [1, 1, 1], 1000, 1000)


def test_camera_rotation_convention():
    """[0, 0, 0]: x right, y up, z towards the camera. +15° about y then x: seen from the left and above."""
    v = _view(rotation_deg=[0, 0, 0])
    back = from_blender(v["location"] - v["target"], "y")
    assert np.allclose(back / np.linalg.norm(back), [0, 0, 1])
    assert np.allclose(from_blender(v["up"], "y"), [0, 1, 0])
    v = _view()                                            # the default
    back = from_blender(v["location"] - v["target"], "y")
    s, c = np.sin(np.radians(15)), np.cos(np.radians(15))
    assert np.allclose(back / np.linalg.norm(back), [-c * s, s, c * c])
    right, up, _ = camera_basis(v["location"], v["target"], v["up"])
    assert np.isclose(from_blender(right, "y")[1], 0) and np.allclose(up, v["up"])      # no roll


@pytest.mark.parametrize("rot", [(15, 15, 0), (-40, 120, 30), (0, 180, 0), (90, 0, 0), (-90, 0, 25)])
def test_rotation_roundtrip(rot):
    back, up = view_from_rotation(rot)
    again = rotation_from_view(back, up)
    assert np.allclose(view_from_rotation(again), (back, up))
    assert np.allclose([(a - b + 180) % 360 for a, b in zip(again, rot, strict=True)], 180)


def test_same_view():
    a = {"location": [0, 0, 10.0], "target": [0, 0, 0], "up": [0, 1, 0], "ortho_scale": None, "fov_deg": 30.0}
    assert same_view(a, {**a, "target": [0, 0, 5], "up": [0, 1, 0.5]})          # same image
    for change in ({"location": [0.5, 0, 10]}, {"location": [0, 0, 11]}, {"target": [0.5, 0, 0]},
                   {"up": [0.1, 1, 0]}, {"fov_deg": 31.0}, {"ortho_scale": 5.0}):
        assert not same_view(a, {**a, **change}), change
    o = {**a, "ortho_scale": 5.0}
    assert same_view(o, {**o, "location": [0, 0, 20], "fov_deg": None})          # distance has no effect
    assert not same_view(o, {**o, "ortho_scale": 5.1})
    assert not same_view(o, {**o, "location": [1, 0, 10], "target": [1, 0, 0]})


@pytest.mark.parametrize("material, message", [
    ({"rougness": 0.1}, "rougness"), ({"roughness": "a"}, "number"), ([1], "object")])
def test_geometry_material_validation(material, message):
    base = {"source": {"path": "a.vtu"}, "isosurfaces": [{"field": "u"}]}
    for geo in ({"boundaries": {"wall": {"material": material}}},
                {"step": [{"path": "a.step", "material": material}]}):
        with pytest.raises(ConfigError, match=message):
            config_from_dict({**base, "geometry": geo})
