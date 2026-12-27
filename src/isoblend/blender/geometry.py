"""
Geometry objects and their materials (bpy).

  solid       brushed light metal
  solid_grid  the same with etched grid lines (spacing in data units, lines on
              the two axes in the surface's plane, anchored at 0)
  glass       clear refractive glass with tinted shadows

The parameters of each are in isoblend.materials.GEOMETRY_PRESETS.
"""

from __future__ import annotations

import math

import bpy
import numpy as np

from isoblend.blender.materials import _set
from isoblend.blender.meshes import set_mesh


def _new_material(name: str, alpha: float, refractive: bool):
    mat = bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except AttributeError:
        pass
    for attr, value in (("blend_method", "HASHED" if alpha < 1.0 or refractive else "OPAQUE"),
                        ("surface_render_method", "DITHERED"), ("use_screen_refraction", refractive)):
        try:
            setattr(mat, attr, value)
        except (AttributeError, TypeError):
            pass
    nodes = mat.node_tree.nodes
    nodes.clear()
    return mat, nodes, mat.node_tree.links, nodes.new("ShaderNodeOutputMaterial")


def _coat(bsdf, s):
    _set(bsdf, ("Coat Weight", "Clearcoat"), float(s["coat"]))
    _set(bsdf, ("Coat Roughness", "Clearcoat Roughness"), float(s["coat_roughness"]))


def _metal(nodes, links, color, s):
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    _set(bsdf, ("Base Color",), tuple(color))
    _set(bsdf, ("Metallic",), float(s["metallic"]))
    _set(bsdf, ("Roughness",), float(s["roughness"]))
    _set(bsdf, ("Specular IOR Level", "Specular"), float(s["specular"]))
    _set(bsdf, ("Anisotropic",), float(s["anisotropy"]))
    _set(bsdf, ("Anisotropic Rotation",), float(s["anisotropy_rotation"]))
    _coat(bsdf, s)
    tangent = nodes.new("ShaderNodeCombineXYZ")           # brushed along Blender x
    tangent.inputs["X"].default_value = 1.0
    if "Tangent" in bsdf.inputs:
        links.new(tangent.outputs["Vector"], bsdf.inputs["Tangent"])
    return bsdf.outputs["BSDF"]


def _math(nodes, links, op, a, b=None):
    n = nodes.new("ShaderNodeMath")
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = float(v)
        else:
            links.new(v, n.inputs[i])
    return n.outputs["Value"]


def _grid_mask(nodes, links, spacing: float, width: float):
    """
    1 on grid lines of the two axes lying in the surface (triplanar by the normal), else 0.
    width: line width / spacing.
    """
    coord = nodes.new("ShaderNodeTexCoord")
    geo = nodes.new("ShaderNodeNewGeometry")
    sep_p = nodes.new("ShaderNodeSeparateXYZ")
    sep_n = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Object"], sep_p.inputs["Vector"])
    links.new(geo.outputs["Normal"], sep_n.inputs["Vector"])
    mask = None
    for axis in ("X", "Y", "Z"):
        # distance to the nearest line (lines at multiples of spacing), in cell units:
        # |fract(c/s + 0.5) - 0.5|
        scaled = _math(nodes, links, "DIVIDE", sep_p.outputs[axis], spacing)
        f = _math(nodes, links, "FRACT", _math(nodes, links, "ADD", scaled, 0.5))
        dist = _math(nodes, links, "ABSOLUTE", _math(nodes, links, "SUBTRACT", f, 0.5))
        on_line = _math(nodes, links, "LESS_THAN", dist, width / 2.0)
        # lines of this axis only where the surface extends along it
        along = _math(nodes, links, "LESS_THAN", _math(nodes, links, "ABSOLUTE", sep_n.outputs[axis]), 0.9)
        m = _math(nodes, links, "MULTIPLY", on_line, along)
        mask = m if mask is None else _math(nodes, links, "MAXIMUM", mask, m)
    return mask


def make_geometry_material(spec: dict):
    display, color, alpha = spec["display"], tuple(spec["color"]), float(spec["alpha"])
    s = spec["material"]
    mat, nodes, links, out = _new_material(f"{spec['name']}Mat", alpha, display == "glass")
    if display == "glass":
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        _set(bsdf, ("Base Color",), color)
        _set(bsdf, ("Roughness",), float(s["roughness"]))
        _set(bsdf, ("IOR",), float(s["ior"]))
        _set(bsdf, ("Transmission Weight", "Transmission"), float(s["transmission"]))
        _coat(bsdf, s)
        surface = bsdf.outputs["BSDF"]
        # shadow rays pass through, slightly tinted: no black shadow under glass walls
        transp = nodes.new("ShaderNodeBsdfTransparent")
        tint, density = float(s["shadow_tint"]), float(s["shadow_density"])
        transp.inputs["Color"].default_value = tuple(
            (1.0 - density) * ((1.0 - tint) + tint * c) for c in color[:3]) + (1.0,)
        path = nodes.new("ShaderNodeLightPath")
        mix = nodes.new("ShaderNodeMixShader")
        links.new(path.outputs["Is Shadow Ray"], mix.inputs[0])
        links.new(surface, mix.inputs[1])
        links.new(transp.outputs["BSDF"], mix.inputs[2])
        surface = mix.outputs["Shader"]
    else:
        surface = _metal(nodes, links, color, s)
        if display == "solid_grid":
            line_color = tuple(float(s["line_brightness"]) * c for c in color[:3]) + (1.0,)
            line = _metal(nodes, links, line_color, s)
            mix = nodes.new("ShaderNodeMixShader")
            mask = _grid_mask(nodes, links, float(spec["grid_spacing"]), float(s["line_width"]))
            links.new(mask, mix.inputs[0])
            links.new(surface, mix.inputs[1])
            links.new(line, mix.inputs[2])
            surface = mix.outputs["Shader"]
    if alpha < 1.0:
        transp = nodes.new("ShaderNodeBsdfTransparent")
        mix = nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = alpha
        links.new(transp.outputs["BSDF"], mix.inputs[1])
        links.new(surface, mix.inputs[2])
        surface = mix.outputs["Shader"]
    links.new(surface, out.inputs["Surface"])
    return mat


def create_geometry(spec: dict, vertices: np.ndarray, faces: np.ndarray):
    mesh = bpy.data.meshes.new(f"{spec['name']}Mesh")
    obj = bpy.data.objects.new(spec["name"], mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(make_geometry_material(spec))
    set_mesh(obj, vertices, faces)
    # sharp edges at corners (> 35°), smooth across curved walls
    try:
        mesh.set_sharp_from_angle(angle=math.radians(35.0))       # Blender >= 4.1
    except (AttributeError, TypeError):
        try:
            mesh.use_auto_smooth = True
            mesh.auto_smooth_angle = math.radians(35.0)
        except AttributeError:
            pass
    return obj
