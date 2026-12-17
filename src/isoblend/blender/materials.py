"""
Isosurface materials (bpy).

Presets (layer "material": {"preset": ...}; every other key overrides a default):
  "default"       : Principled BSDF — roughness, metallic, specular, coat, coat_roughness
  "brushed_glass" : tinted frosted glass with brushed streaks and a clear coat
  "water"         : clear water skin with a coloured Fresnel rim
Glass and water cast light, tinted shadows instead of black ones. Any preset
takes the layer's alpha (< 1 mixes with a Transparent BSDF).
"""

from __future__ import annotations

import bpy

DEFAULT = {"roughness": 0.25, "metallic": 0.15, "specular": 0.6, "coat": 0.0, "coat_roughness": 0.05}
BRUSHED_GLASS = {
    "roughness": 0.28, "transmission": 0.75, "ior": 1.45, "anisotropy": 0.65, "anisotropy_rotation": 0.0,
    "coat": 0.8, "coat_roughness": 0.03, "shadow_tint": 0.55, "shadow_density": 0.35,
}
WATER = {
    "color": (0.80, 0.94, 1.0, 1.0), "roughness": 0.015, "transmission": 1.0, "ior": 1.33, "coat": 0.0,
    "coat_roughness": 0.0, "rim_color": (0.0, 0.42, 0.62, 1.0), "rim_strength": 0.55, "rim_falloff": 0.35,
    "thin_film_thickness": 0.0, "shadow_tint": 0.35, "shadow_density": 0.12,
}
PRESETS = {"default": DEFAULT, "brushed_glass": BRUSHED_GLASS, "water": WATER}


def _set(node, names, value) -> None:
    """Set the first existing input of names (input names differ between Blender versions)."""
    for n in names:
        if n in node.inputs:
            node.inputs[n].default_value = value
            return


def _hints(mat, alpha: float, refractive: bool) -> None:
    """EEVEE-only hints; Cycles ignores them."""
    for attr, value in (("blend_method", "HASHED" if alpha < 1.0 or refractive else "OPAQUE"),
                        ("surface_render_method", "DITHERED"), ("use_screen_refraction", refractive)):
        try:
            setattr(mat, attr, value)
        except (AttributeError, TypeError):
            pass


def make_material(name: str, color, alpha: float = 1.0, settings: dict | None = None) -> bpy.types.Material:
    settings = dict(settings or {})
    preset = settings.pop("preset", "default")
    if preset not in PRESETS:
        raise ValueError(f"unknown material preset {preset!r}; valid: {list(PRESETS)}")
    s = {**PRESETS[preset], **settings}
    color = tuple(s["color"]) if preset == "water" and "color" in s else tuple(color)
    if len(color) == 3:
        color = (*color, 1.0)

    mat = bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except AttributeError:
        pass
    refractive = preset != "default"
    _hints(mat, alpha, refractive)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes.get("Principled BSDF") or nodes.new("ShaderNodeBsdfPrincipled")
    output = nodes.get("Material Output") or nodes.new("ShaderNodeOutputMaterial")

    _set(bsdf, ("Base Color",), color)
    _set(bsdf, ("Roughness",), float(s["roughness"]))
    _set(bsdf, ("Coat Weight", "Clearcoat"), float(s.get("coat", 0.0)))
    _set(bsdf, ("Coat Roughness", "Clearcoat Roughness"), float(s.get("coat_roughness", 0.05)))
    if preset == "default":
        _set(bsdf, ("Metallic",), float(s["metallic"]))
        _set(bsdf, ("Specular IOR Level", "Specular"), float(s["specular"]))
        surface = bsdf.outputs["BSDF"]
    else:
        surface = _refractive(nodes, links, bsdf, color, s)

    if alpha < 1.0:
        transp = nodes.new("ShaderNodeBsdfTransparent")
        mix = nodes.new("ShaderNodeMixShader")
        mix.name = "IsoAlpha"
        mix.inputs[0].default_value = float(alpha)
        links.new(transp.outputs["BSDF"], mix.inputs[1])
        links.new(surface, mix.inputs[2])
        surface = mix.outputs["Shader"]
    links.new(surface, output.inputs["Surface"])
    return mat


def _refractive(nodes, links, bsdf, color, s):
    _set(bsdf, ("Metallic",), 0.0)
    _set(bsdf, ("IOR",), float(s["ior"]))
    _set(bsdf, ("Transmission Weight", "Transmission"), float(s["transmission"]))
    _set(bsdf, ("Specular IOR Level", "Specular"), 0.5)
    aniso = float(s.get("anisotropy", 0.0))
    if aniso > 0:
        _set(bsdf, ("Anisotropic",), aniso)
        _set(bsdf, ("Anisotropic Rotation",), float(s.get("anisotropy_rotation", 0.0)))
        tangent = nodes.new("ShaderNodeCombineXYZ")          # streaks along Blender x
        tangent.inputs["X"].default_value = 1.0
        if "Tangent" in bsdf.inputs:
            links.new(tangent.outputs["Vector"], bsdf.inputs["Tangent"])
    if float(s.get("thin_film_thickness", 0.0)) > 0:
        _set(bsdf, ("Thin Film Thickness",), float(s["thin_film_thickness"]))
        _set(bsdf, ("Thin Film IOR",), 1.33)
    surface = bsdf.outputs["BSDF"]

    rim = float(s.get("rim_strength", 0.0))
    if rim > 0:
        lw = nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = float(s.get("rim_falloff", 0.35))
        scale = nodes.new("ShaderNodeMath")
        scale.operation = "MULTIPLY"
        scale.inputs[1].default_value = rim
        links.new(lw.outputs["Facing"], scale.inputs[0])
        rim_bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        _set(rim_bsdf, ("Base Color",), tuple(s.get("rim_color", (0.0, 0.4, 0.6, 1.0))))
        _set(rim_bsdf, ("Roughness",), 0.25)
        _set(rim_bsdf, ("Coat Weight", "Clearcoat"), 0.6)
        mix = nodes.new("ShaderNodeMixShader")
        links.new(scale.outputs["Value"], mix.inputs[0])
        links.new(surface, mix.inputs[1])
        links.new(rim_bsdf.outputs["BSDF"], mix.inputs[2])
        surface = mix.outputs["Shader"]

    # shadow rays see a tinted Transparent BSDF: soft coloured shadows instead of black ones
    tint, density = float(s.get("shadow_tint", 0.5)), float(s.get("shadow_density", 0.3))
    shadow_col = tuple((1.0 - density) * ((1.0 - tint) + tint * c) for c in color[:3]) + (1.0,)
    transp = nodes.new("ShaderNodeBsdfTransparent")
    transp.inputs["Color"].default_value = shadow_col
    path = nodes.new("ShaderNodeLightPath")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(path.outputs["Is Shadow Ray"], mix.inputs[0])
    links.new(surface, mix.inputs[1])
    links.new(transp.outputs["BSDF"], mix.inputs[2])
    return mix.outputs["Shader"]
