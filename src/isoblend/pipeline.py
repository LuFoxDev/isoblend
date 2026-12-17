"""
bpy-free pipeline: config → sources → sampled volumes → isosurfaces per frame.

The Blender layer (and the GUI preview) only turn the returned surfaces into
meshes; everything that decides *what* is drawn happens here.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from isoblend.config.schema import Config, IsosurfaceLayer, SourceConfig
from isoblend.core import quantity
from isoblend.core.contour import Surface, extract
from isoblend.core.symmetry import mirror
from isoblend.core.volume import Volume, sample_cartesian2d, sample_cartesian3d, sample_cylindrical
from isoblend.io import MeshData, read_source


@dataclass
class FrameItem:
    """One isosurface of one frame."""

    layer_index: int
    label: str
    sign: int                     # +1, or -1 for the negative surface of a dual pair
    level: float                  # as configured (relative or absolute)
    level_abs: float              # in field units
    color: tuple
    alpha: float
    material: dict
    surface: Surface | None       # None: the field does not reach the level


@dataclass
class LayerState:
    volume: Volume
    norm: float
    animated: bool


def source_omega(src: SourceConfig, mesh: MeshData) -> float:
    """Real angular frequency of a source: config, else file metadata, else 0."""
    if src.omega is not None:
        return float(src.omega)
    if src.frequency_hz is not None:
        return 2.0 * math.pi * float(src.frequency_hz)
    om = mesh.metadata.get("omega")
    return float(om.real) if om is not None else 0.0


class Pipeline:
    def __init__(self, config: Config, log=print):
        self.config = config
        self.log = log
        self.meshes: dict[str, MeshData] = {}
        self.omegas: dict[str, float] = {}
        self.volumes: dict[tuple, Volume] = {}
        self.layers: list[LayerState] = []
        self.omega = 0.0
        self.phase = 0.0
        self.loaded = False

    # ------------------------------------------------------------------ load
    def load(self) -> Pipeline:
        cfg = self.config
        needed: dict[str, list[str]] = {}
        for layer in cfg.isosurfaces:
            names = needed.setdefault(layer.source, [])
            if layer.field not in names:
                names.append(layer.field)

        for name, fields in needed.items():
            src = cfg.sources[name]
            self.log(f"[isoblend] source {name!r}: {src.path}")
            mesh = read_source(src.path, fields=fields, fmt=src.format)
            for w in mesh.metadata.get("warnings", []):
                self.log(f"[isoblend]   warning: {w}")
            if src.symmetry is not None:
                s = src.symmetry
                mesh = mirror(mesh, s.axis, s.position, s.mode, s.normal_components)
                self.log(f"[isoblend]   mirrored ({s.mode}) across {s.axis} = "
                         f"{mesh.metadata['mirrored']['position']:.6g}")
            self.meshes[name] = mesh
            self.omegas[name] = source_omega(src, mesh)
            self.log(f"[isoblend]   {mesh.dim}D, {mesh.n_points} points, omega = {self.omegas[name]:.6g}")

        ref = cfg.isosurfaces[0]
        anim_omega = cfg.animation.omega
        self.omega = float(anim_omega) if anim_omega is not None else self.omegas[ref.source]
        other = {n: w for n, w in self.omegas.items() if not math.isclose(w, self.omega, rel_tol=1e-6)}
        if other:
            self.log(f"[isoblend] note: sources with a different omega {other} are animated at "
                     f"omega = {self.omega:.6g}")

        for layer in cfg.isosurfaces:
            key = (layer.source, layer.field, layer.component)
            if key not in self.volumes:
                self.volumes[key] = self._sample(layer)

        self._apply_phase_reference(ref)

        self.layers = []
        for layer in cfg.isosurfaces:
            vol = self.volumes[(layer.source, layer.field, layer.component)]
            norm = quantity.normalization(vol.values, self.omega, layer.part, layer.normalization, vol.inside)
            self.layers.append(LayerState(vol, norm, quantity.is_animated(layer.part, self.omega)))
        self.loaded = True
        return self

    def _sample(self, layer: IsosurfaceLayer) -> Volume:
        co, sa = self.config.coordinates, self.config.sampling
        mesh = self.meshes[layer.source]
        values = mesh.select(layer.field, layer.component)
        label = f"{layer.source}.{layer.field}"
        tri = mesh.cells.get("triangle")
        if mesh.metadata.get("mirrored"):
            tri = None
        self.log(f"[isoblend] sampling {label} on a {co.system} grid {tuple(sa.resolution)}")
        if co.system == "cartesian3d":
            return sample_cartesian3d(mesh.points, values, sa.resolution, sa.crop, sa.hole_factor, label)
        if co.system == "cartesian2d":
            return sample_cartesian2d(mesh.points, values, sa.resolution, co.wavenumber, co.wave,
                                      spanwise=layer.field in co.spanwise_components,
                                      z_range=co.z_extent(), crop=sa.crop, triangles=tri,
                                      hole_factor=sa.hole_factor, label=label)
        if co.system == "cylindrical":
            return sample_cylindrical(mesh.points, values, sa.resolution, co.m, co.theta_range_deg,
                                      crop=sa.crop, triangles=tri, hole_factor=sa.hole_factor, label=label)
        raise ValueError(f"unknown coordinate system {co.system!r}")

    def _apply_phase_reference(self, ref: IsosurfaceLayer) -> None:
        anim = self.config.animation
        ref_vol = self.volumes[(ref.source, ref.field, ref.component)]
        phi = 0.0
        if anim.phase_reference == "auto" and np.iscomplexobj(self.meshes[ref.source].fields[ref.field]):
            phi = quantity.reference_phase(ref_vol.values)
        phi += math.radians(anim.phase_offset_deg)
        self.phase = phi
        if phi == 0.0:
            return
        self.log(f"[isoblend] phase reference: rotating all complex fields by {math.degrees(phi):.2f} deg")
        for (src, fld, _comp), vol in self.volumes.items():
            if np.iscomplexobj(self.meshes[src].fields[fld]):
                vol.rotate_phase(phi)

    # ---------------------------------------------------------------- frames
    def times(self) -> list[float]:
        anim = self.config.animation
        if not self.omega or not any(state.animated for state in self.layers):
            return [0.0]
        period = 2.0 * math.pi / abs(self.omega)
        return list(np.linspace(0.0, anim.periods * period, anim.frames, endpoint=False))

    def frame(self, t: float) -> list[FrameItem]:
        if not self.loaded:
            raise RuntimeError("call load() first")
        sigma = self.config.sampling.smoothing_sigma
        items: list[FrameItem] = []
        for i, (layer, state) in enumerate(zip(self.config.isosurfaces, self.layers, strict=True)):
            vals = quantity.evaluate(state.volume.values, self.omega, t, layer.part)
            colors = layer.surface_colors()
            scale = state.norm if layer.scale == "relative" else 1.0
            label = layer.label(i)
            k = 0
            for lv in layer.levels:
                signs = (1, -1) if layer.mode == "dual" else (1,)
                for sign in signs:
                    lv_abs = float(lv) * scale
                    surf = extract(vals if sign > 0 else -vals, lv_abs, state.volume.grid, sigma)
                    items.append(FrameItem(i, f"{label} {sign * lv:+g}", sign, float(lv),
                                           sign * lv_abs, colors[k], layer.alpha, layer.material, surf))
                    k += 1
        return items

    def bounds(self) -> tuple[np.ndarray, np.ndarray]:
        """Physical bounding box (lo, hi) of all sampled volumes."""
        pts = []
        for vol in self.volumes.values():
            n0, n1, n2 = vol.grid.shape
            third = np.linspace(0, n2 - 1, 65) if vol.grid.kind == "cylindrical" else np.array([0, n2 - 1])
            idx = np.array([[i, j, k] for i in (0, n0 - 1) for j in (0, n1 - 1) for k in third], float)
            pts.append(vol.grid.to_world(idx))
        allp = np.vstack(pts)
        return allp.min(axis=0), allp.max(axis=0)

    def summary(self) -> str:
        lines = [f"omega = {self.omega:.6g}  frames = {len(self.times())}  "
                 f"phase reference = {math.degrees(self.phase):.2f} deg"]
        for i, (layer, st) in enumerate(zip(self.config.isosurfaces, self.layers, strict=True)):
            g = st.volume.grid
            lines.append(f"  layer {i} {layer.label(i)}: {layer.mode} {layer.levels} ({layer.scale}), "
                         f"norm = {st.norm:.4g}, grid {g.kind} {g.shape}, "
                         f"inside {100.0 * st.volume.inside.mean():.1f}%")
        return "\n".join(lines)


def surfaces_of(items: list[FrameItem]) -> list[FrameItem]:
    """Only the items that produced a surface."""
    return [it for it in items if it.surface is not None]


__all__ = ["FrameItem", "LayerState", "Pipeline", "source_omega", "surfaces_of"]
