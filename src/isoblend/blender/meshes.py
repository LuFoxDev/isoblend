"""Isosurface objects: creation, per-frame mesh replacement, normals, modifiers (bpy)."""

from __future__ import annotations

import bpy
import numpy as np


def create_surface_object(name: str, material, surfaces_cfg) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    sc = surfaces_cfg
    if sc.smooth_iterations > 0:
        if sc.smooth_type == "smooth":
            mod = obj.modifiers.new("IsoSmooth", "SMOOTH")
            mod.iterations, mod.factor = sc.smooth_iterations, sc.smooth_factor
        else:
            mod = obj.modifiers.new("IsoSmooth", "LAPLACIANSMOOTH")
            mod.iterations, mod.lambda_factor = sc.smooth_iterations, sc.smooth_factor
            mod.lambda_border = 0.0            # keep edges cut by the domain boundary in place
            mod.use_normalized = True
            mod.use_volume_preserve = True
    if sc.subdivision_levels > 0:
        mod = obj.modifiers.new("IsoSubdiv", "SUBSURF")
        mod.levels = mod.render_levels = sc.subdivision_levels
    return obj


def clear_mesh(obj) -> None:
    obj.data.clear_geometry()
    obj.data.update()


def set_mesh(obj, vertices: np.ndarray, faces: np.ndarray, normals: np.ndarray | None = None) -> None:
    """Replace the mesh with triangles (vertices in Blender coordinates)."""
    mesh = obj.data
    mesh.clear_geometry()
    v = np.ascontiguousarray(vertices, dtype=np.float32)
    f = np.ascontiguousarray(faces, dtype=np.int32)
    n_v, n_f = len(v), len(f)
    mesh.vertices.add(n_v)
    mesh.vertices.foreach_set("co", v.ravel())
    mesh.loops.add(3 * n_f)
    mesh.loops.foreach_set("vertex_index", f.ravel())
    mesh.polygons.add(n_f)
    mesh.polygons.foreach_set("loop_start", np.arange(0, 3 * n_f, 3, dtype=np.int32))
    try:
        mesh.polygons.foreach_set("loop_total", np.full(n_f, 3, dtype=np.int32))
    except (AttributeError, TypeError, RuntimeError):
        pass                                  # read-only (derived) since Blender 4.0
    mesh.update(calc_edges=True)
    try:
        mesh.shade_smooth()
    except AttributeError:
        mesh.polygons.foreach_set("use_smooth", np.ones(n_f, dtype=bool))
    if normals is not None and len(normals) == n_v:
        _set_custom_normals(mesh, v.astype(float), f, np.asarray(normals, float))
    mesh.update()


def _set_custom_normals(mesh, verts, faces, normals) -> None:
    """Custom split normals, flipped where they disagree with the face winding."""
    v0, v1, v2 = verts[faces[:, 0]], verts[faces[:, 1]], verts[faces[:, 2]]
    face_n = np.cross(v1 - v0, v2 - v0)
    acc = np.zeros_like(verts)
    for k in range(3):
        np.add.at(acc, faces[:, k], face_n)
    n = normals.copy()
    n[np.einsum("ij,ij->i", n, acc) < 0] *= -1.0
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    try:
        mesh.use_auto_smooth = True           # needed before Blender 4.1
    except AttributeError:
        pass
    mesh.normals_split_custom_set_from_vertices(n.tolist())
