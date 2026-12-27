"""
Scene geometry without Blender: physical ↔ Blender axes, automatic camera
framing and the studio light rig. numpy only (also imported inside Blender).

Blender is z-up. camera.up_axis names the physical axis that should point up;
the mapping is a proper rotation (never a mirror), so the handedness of
helical structures is preserved:

    up_axis "z":  (x, y, z) → (x,  y, z)
    up_axis "y":  (x, y, z) → (x, -z, y)
    up_axis "x":  (x, y, z) → (y,  z, x)
"""

from __future__ import annotations

import math

import numpy as np

_ROT = {
    "z": np.eye(3),
    "y": np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]]),
    "x": np.array([[0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]]),
}
# Image axes of the unrotated view in Blender coordinates, as rows: right, up, towards the camera
_VIEW_AXES = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, -1.0, 0.0]])


def rotation(up_axis: str) -> np.ndarray:
    return _ROT[up_axis]


def to_blender(points, up_axis: str) -> np.ndarray:
    """Physical points (n, 3) or a single point (3,) → Blender coordinates."""
    p = np.asarray(points, dtype=float)
    return p @ _ROT[up_axis].T


def from_blender(points, up_axis: str) -> np.ndarray:
    p = np.asarray(points, dtype=float)
    return p @ _ROT[up_axis]


def box_corners(lo, hi) -> np.ndarray:
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    return np.array([[(hi if (k >> i) & 1 else lo)[i] for i in range(3)] for k in range(8)])


def _unit(v) -> np.ndarray:
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    if n == 0:
        raise ValueError("zero-length direction")
    return v / n


def camera_basis(location, target, up) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(right, true_up, back) of a camera looking from location to target (Blender: looks along -back)."""
    back = _unit(np.asarray(location, float) - np.asarray(target, float))
    right = np.cross(-back, _unit(up))
    if np.linalg.norm(right) < 1e-9:              # looking along the up hint
        right = np.cross(-back, np.array([0.0, 1.0, 0.0]))
    right = _unit(right)
    true_up = np.cross(right, -back)
    return right, true_up, back


def _rotation_xy(ax: float, ay: float) -> np.ndarray:
    ca, sa, cb, sb = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay)
    return np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]]) @ np.array([[cb, 0, sb], [0, 1, 0], [-sb, 0, cb]])


def _rotation_z(az: float) -> np.ndarray:
    c, s = math.cos(az), math.sin(az)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def view_from_rotation(rotation_deg) -> tuple[np.ndarray, np.ndarray]:
    """
    (back, up) in Blender coordinates for a scene turned by rotation_deg =
    [about x, about y, about z]. The axes are those of the image: x right, y up,
    z towards the camera (with up_axis "y" these are the axes of the data). The
    scene is turned about y first, then x, then z, each counter-clockwise when
    seen from the tip of the axis.
    """
    ax, ay, az = (math.radians(float(a)) for a in rotation_deg)
    m = _rotation_z(az) @ _rotation_xy(ax, ay) @ _VIEW_AXES
    return m[2], m[1]


def rotation_from_view(back, up) -> list[float]:
    """Inverse of view_from_rotation (up must be perpendicular to back)."""
    back, up = _unit(back), _unit(up)
    r = np.array([np.cross(up, back), up, back]) @ _VIEW_AXES.T
    ax = math.asin(min(max(r[2, 1], -1.0), 1.0))
    ay = math.atan2(-r[2, 0], r[2, 2]) if math.cos(ax) > 1e-6 else 0.0
    z = r @ _rotation_xy(ax, ay).T
    return [math.degrees(a) + 0.0 for a in (ax, ay, math.atan2(z[1, 0], z[0, 0]))]


def look_at_matrix(location, target, up) -> np.ndarray:
    """3×3 rotation whose columns are the camera's local x (right), y (up), z (back)."""
    r, u, b = camera_basis(location, target, up)
    return np.column_stack([r, u, b])


def _tangents(fov_deg: float, width: int, height: int) -> tuple[float, float]:
    """tan of the half angles; Blender's fov applies to the larger image side (sensor fit AUTO)."""
    t = math.tan(math.radians(fov_deg) / 2.0)
    if width >= height:
        return t, t * height / width
    return t * width / height, t


def frame_camera(cam, bounds_lo, bounds_hi, width: int, height: int) -> dict:
    """
    Resolve the camera config into Blender coordinates.

    Returns {"location", "target", "up", "ortho_scale"}; ortho_scale is None
    for a perspective camera. bounds_* are the physical data bounds.
    """
    up_axis = cam.up_axis
    corners = to_blender(box_corners(bounds_lo, bounds_hi), up_axis)
    center = corners.mean(axis=0)
    target = to_blender(cam.target, up_axis) if cam.target is not None else center
    up = to_blender(cam.up, up_axis) if cam.up is not None else np.array([0.0, 0.0, 1.0])

    if cam.location is not None:
        location = to_blender(cam.location, up_axis)
        right, true_up, back = camera_basis(location, target, up)
        rel = corners - target
        a, b = np.abs(rel @ right), np.abs(rel @ true_up)
    else:
        if cam.view_direction is not None:
            back = _unit(to_blender(cam.view_direction, up_axis))
        else:
            back, up = view_from_rotation(cam.rotation_deg)
        right, true_up, back = camera_basis(target + back, target, up)
        rel = corners - target
        a, b, s = np.abs(rel @ right) * cam.margin, np.abs(rel @ true_up) * cam.margin, rel @ back
        if cam.orthographic:
            dist = float(s.max() + np.linalg.norm(rel, axis=1).max() + 1e-6)
        else:
            th, tv = _tangents(cam.fov_deg, width, height)
            dist = float(np.max(s + np.maximum(a / th, b / tv)))
        location = target + dist * back
        a, b = a / cam.margin, b / cam.margin

    ortho = None
    if cam.orthographic:
        if cam.ortho_scale is not None:
            ortho = float(cam.ortho_scale)
        elif width >= height:
            ortho = float(2.0 * cam.margin * max(a.max(), b.max() * width / height))
        else:
            ortho = float(2.0 * cam.margin * max(b.max(), a.max() * height / width))
    return {"location": location, "target": target, "up": true_up, "ortho_scale": ortho}


def same_view(a: dict, b: dict, tol: float = 1e-3) -> bool:
    """
    Whether two cameras show the same image. Cameras are {"location", "target",
    "up", "ortho_scale" (None: perspective), "fov_deg"} in the same coordinates;
    lengths are compared relative to the distance or the visible width.
    """
    if (a["ortho_scale"] is None) != (b["ortho_scale"] is None):
        return False
    _, ua, ba = camera_basis(a["location"], a["target"], a["up"])
    rb, ub, bb = camera_basis(b["location"], b["target"], b["up"])
    if max(np.linalg.norm(ba - bb), np.linalg.norm(ua - ub)) > tol:
        return False
    shift = np.asarray(a["location"], float) - np.asarray(b["location"], float)
    if a["ortho_scale"] is not None:              # moving along the view does not change the image
        size = float(b["ortho_scale"])
        moved = np.hypot(shift @ rb, shift @ ub)
        return bool(abs(a["ortho_scale"] - size) <= tol * size and moved <= tol * size)
    dist = np.linalg.norm(np.asarray(b["location"], float) - np.asarray(b["target"], float))
    same_fov = abs(a["fov_deg"] - b["fov_deg"]) <= tol * b["fov_deg"]
    return bool(same_fov and np.linalg.norm(shift) <= tol * dist)


def studio_lights(location, target, radius: float, intensity: float = 1.0) -> list[dict]:
    """
    Key / fill / rim area lights (Blender coordinates) placed around the view
    direction, at a distance proportional to the scene size. Energies scale
    with distance², so the lighting looks the same at any scene scale.
    """
    location, target = np.asarray(location, float), np.asarray(target, float)
    view = location - target
    az = math.atan2(view[1], view[0])
    radius = max(float(radius), 1e-9)
    dist = 3.0 * radius

    def place(d_az_deg, elev_deg):
        a, e = az + math.radians(d_az_deg), math.radians(elev_deg)
        return target + dist * np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])

    base = 14.0 * dist**2 * intensity
    return [
        {"name": "Key", "type": "AREA", "location": place(45, 40), "target": target,
         "energy": base, "size": 1.2 * radius},
        {"name": "Fill", "type": "AREA", "location": place(-70, 15), "target": target,
         "energy": 0.35 * base, "size": 2.5 * radius},
        {"name": "Rim", "type": "AREA", "location": place(170, 55), "target": target,
         "energy": 0.6 * base, "size": 1.0 * radius},
    ]
