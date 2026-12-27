"""
Material presets and their parameters (bpy-free: shared by the GUI and
isoblend.blender.materials / geometry, which build the shaders).

A layer's "material" is {"preset": name, <parameter>: value, ...}; parameters
not given take the value of the preset. For geometry the display ("solid",
"solid_grid", "glass") is the preset, and "material" holds parameters only.
"""

from __future__ import annotations

from dataclasses import dataclass

PRESETS: dict[str, dict] = {
    "default": {"roughness": 0.25, "metallic": 0.15, "specular": 0.6, "coat": 0.0, "coat_roughness": 0.05},
    "brushed_glass": {
        "roughness": 0.28, "transmission": 0.75, "ior": 1.45, "anisotropy": 0.65, "anisotropy_rotation": 0.0,
        "coat": 0.8, "coat_roughness": 0.03, "shadow_tint": 0.55, "shadow_density": 0.35,
    },
    "water": {
        "color": (0.80, 0.94, 1.0, 1.0), "roughness": 0.015, "transmission": 1.0, "ior": 1.33, "coat": 0.0,
        "coat_roughness": 0.0, "rim_color": (0.0, 0.42, 0.62, 1.0), "rim_strength": 0.55, "rim_falloff": 0.35,
        "thin_film_thickness": 0.0, "shadow_tint": 0.35, "shadow_density": 0.12,
    },
}

_METAL = {"roughness": 0.3, "metallic": 0.85, "specular": 0.5, "anisotropy": 0.5, "anisotropy_rotation": 0.0,
          "coat": 0.0, "coat_roughness": 0.05}
# by display of a boundary / CAD body
GEOMETRY_PRESETS: dict[str, dict] = {
    "solid": dict(_METAL),
    "solid_grid": {**_METAL, "line_width": 0.06, "line_brightness": 0.35},
    "glass": {"roughness": 0.02, "transmission": 1.0, "ior": 1.45, "coat": 0.0, "coat_roughness": 0.05,
              "shadow_tint": 0.15, "shadow_density": 0.0},
}
GEOMETRY_PARAMETERS = tuple(dict.fromkeys(k for p in GEOMETRY_PRESETS.values() for k in p))


def geometry_material(display: str, material: dict | None = None, roughness: float | None = None) -> dict:
    """All parameters of a display: its preset, then the "roughness" of the style, then its "material"."""
    out = dict(GEOMETRY_PRESETS[display])
    if roughness is not None:
        out["roughness"] = roughness
    out.update({k: v for k, v in (material or {}).items() if k in out})
    return out


@dataclass(frozen=True)
class Parameter:
    label: str
    kind: str = "float"            # "float" | "color"
    lo: float = 0.0
    hi: float = 1.0
    decimals: int = 2
    step: float = 0.05


PARAMETERS: dict[str, Parameter] = {
    "color": Parameter("Water colour", "color"),
    "roughness": Parameter("Roughness", decimals=3),
    "metallic": Parameter("Metallic"),
    "specular": Parameter("Specular"),
    "transmission": Parameter("Transmission"),
    "ior": Parameter("Refractive index", lo=1.0, hi=3.0, decimals=3),
    "anisotropy": Parameter("Brushing"),
    "anisotropy_rotation": Parameter("Brushing direction"),
    "coat": Parameter("Clear coat"),
    "coat_roughness": Parameter("Coat roughness", decimals=3),
    "rim_color": Parameter("Rim colour", "color"),
    "rim_strength": Parameter("Rim strength"),
    "rim_falloff": Parameter("Rim width"),
    "thin_film_thickness": Parameter("Thin film (nm)", hi=2000.0, decimals=0, step=50.0),
    "shadow_tint": Parameter("Shadow tint"),
    "shadow_density": Parameter("Shadow density"),
    "line_width": Parameter("Grid line width", lo=0.005, hi=0.5, decimals=3, step=0.01),
    "line_brightness": Parameter("Grid line brightness"),
}
