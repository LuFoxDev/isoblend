"""3D preview (PyVista) in physical coordinates, framed like the render camera."""

from __future__ import annotations

import math

import numpy as np
import pyvista as pv
from PySide6.QtCore import QTimer, Signal
from pyvistaqt import QtInteractor

from isoblend.config import CameraConfig
from isoblend.scene_math import from_blender

GEO_COLORS = {"solid": (0.72, 0.73, 0.76), "solid_grid": (0.72, 0.73, 0.76), "glass": (0.80, 0.90, 1.0)}


def _poly(v, f) -> pv.PolyData:
    faces = np.hstack([np.full((len(f), 1), 3), np.asarray(f)]).ravel()
    return pv.PolyData(np.asarray(v, float), faces)


def vertical_fov(fov_deg: float, width: int, height: int) -> float:
    """Blender's fov is along the larger image side; VTK's view angle is vertical."""
    if width >= height:
        return math.degrees(2 * math.atan(math.tan(math.radians(fov_deg) / 2) * height / width))
    return fov_deg


def blender_fov(view_angle: float, width: int, height: int) -> float:
    if width >= height:
        return math.degrees(2 * math.atan(math.tan(math.radians(view_angle) / 2) * width / height))
    return view_angle


class Preview(QtInteractor):
    view_moved = Signal()          # the camera changed (at most every 100 ms)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.set_background("#e9ecf1")
        self._axes = self.add_axes(interactive=False, line_width=2)
        self.enable_anti_aliasing("ssaa")
        self._has_view = False
        self._k = 1.0
        self._geometry = None
        self._names: list[str] = []
        self.render_size = (1920, 1080)
        self._moved = QTimer(self)
        self._moved.setSingleShot(True)
        self._moved.setInterval(100)
        self._moved.timeout.connect(self.view_moved)
        self.camera.AddObserver("ModifiedEvent", self._camera_modified)

    def _camera_modified(self, *_) -> None:
        if not self._moved.isActive():
            self._moved.start()

    def set_theme(self, dark: bool) -> None:
        self.set_background("#101216" if dark else "#e9ecf1")
        color = pv.Color("#e7e9ec" if dark else "#1b1e23").float_rgb
        for caption in (self._axes.GetXAxisCaptionActor2D(), self._axes.GetYAxisCaptionActor2D(),
                        self._axes.GetZAxisCaptionActor2D()):
            caption.GetCaptionTextProperty().SetColor(color)
        self.render()

    def show_result(self, res, grid_preview: bool = True) -> None:
        same_scene = res.geometry is self._geometry        # another frame: walls and box stay
        for n in self._names:
            if n.startswith("iso") or not same_scene:
                self.remove_actor(n, render=False)
        self._names = [n for n in self._names if same_scene and not n.startswith("iso")]
        self._geometry = res.geometry
        for i, it in enumerate(res.items):
            if it.surface is None or len(it.surface.faces) == 0:
                continue
            mesh = _poly(it.surface.vertices, it.surface.faces)
            if it.surface.normals is not None:
                mesh.point_data["Normals"] = np.asarray(it.surface.normals)
            name = f"iso{i}"
            self.add_mesh(mesh, color=tuple(it.color[:3]), opacity=float(it.alpha), smooth_shading=True,
                          specular=0.5, specular_power=30, name=name, render=False)
            self._names.append(name)
        if same_scene:
            self.render()
            return
        for i, g in enumerate(res.geometry):
            name = f"geo{i}"
            glass = g.display == "glass"
            self.add_mesh(_poly(g.vertices, g.faces), color=tuple(g.color[:3]) if not glass else GEO_COLORS["glass"],
                          opacity=0.25 if glass else float(g.alpha), smooth_shading=True, specular=0.3,
                          show_edges=False, name=name, render=False)
            self._names.append(name)
        lo, hi = res.bounds
        box = pv.Box(bounds=(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
        self.add_mesh(box.outline(), color="#8a93a3", line_width=1, name="box", render=False)
        self._names.append("box")
        self.render()

    # --- camera ----------------------------------------------------------

    def _widen(self) -> float:
        """Factor by which the view is taller than the rendered image, so that its full width fits."""
        w, h = self.render_size
        return max(1.0, (w / h) / (max(self.width(), 1) / max(self.height(), 1)))

    def apply_camera(self, cam: CameraConfig, view: dict) -> None:
        """Show the view of the render camera (view: from isoblend.render.camera_view)."""
        w, h = self.render_size
        up_axis = cam.up_axis
        self._k = self._widen()
        c = self.camera
        c.position = tuple(from_blender(view["location"], up_axis))
        c.focal_point = tuple(from_blender(view["target"], up_axis))
        c.up = tuple(from_blender(view["up"], up_axis))
        if view["ortho_scale"] is not None:
            c.parallel_projection = True
            c.parallel_scale = self._k * view["ortho_scale"] / 2 * (h / w if w >= h else 1.0)
        else:
            c.parallel_projection = False
            half = math.radians(vertical_fov(cam.fov_deg, w, h)) / 2
            c.view_angle = math.degrees(2 * math.atan(self._k * math.tan(half)))
        self.reset_camera_clipping_range()
        self._has_view = True
        self.render()

    def shown_view(self) -> dict:
        """The current view, in the form isoblend.scene_math.same_view compares."""
        cam = self.physical_camera()
        return {"ortho_scale": None, "fov_deg": None, **cam}

    def physical_camera(self) -> dict:
        c = self.camera
        w, h = self.render_size
        out = {"location": [round(float(v), 6) for v in c.position],
               "target": [round(float(v), 6) for v in c.focal_point],
               "up": [round(float(v), 6) for v in c.up],
               "orthographic": bool(c.parallel_projection)}
        if c.parallel_projection:
            out["ortho_scale"] = round(2 * c.parallel_scale / self._k * (w / h if w >= h else 1.0), 6)
        else:
            angle = math.degrees(2 * math.atan(math.tan(math.radians(c.view_angle) / 2) / self._k))
            out["fov_deg"] = round(blender_fov(angle, w, h), 3)
        return out

    @property
    def has_view(self) -> bool:
        return self._has_view
