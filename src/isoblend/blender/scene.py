"""Blender scene: render settings, colour management, world, camera, lights (bpy)."""

from __future__ import annotations

import math

import bpy
import mathutils
import numpy as np

from isoblend.scene_math import look_at_matrix


def log(msg: str) -> None:
    print(f"[isoblend] {msg}", flush=True)


def clear_scene() -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for block in list(coll):
            if block.users == 0:
                coll.remove(block)


def _try_set(obj, attr: str, value) -> bool:
    try:
        setattr(obj, attr, value)
        return True
    except (AttributeError, TypeError, ValueError):
        return False


# ---------------------------------------------------------------------------
# Render settings
# ---------------------------------------------------------------------------

_ENGINE_NAMES = {
    "CYCLES": ("CYCLES",),
    "EEVEE": ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"),
    "WORKBENCH": ("BLENDER_WORKBENCH",),
}


def configure_render(rc, fps: int, n_frames: int) -> None:
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = (int(v) for v in rc.resolution)
    scene.render.resolution_percentage = 100
    scene.render.fps = int(fps)
    scene.frame_start, scene.frame_end = 1, max(int(n_frames), 1)

    for name in _ENGINE_NAMES[rc.engine]:
        if _try_set(scene.render, "engine", name):
            break
    else:
        raise RuntimeError(f"render engine {rc.engine} is not available in this Blender")

    if rc.engine == "CYCLES":
        scene.cycles.samples = int(rc.samples)
        scene.cycles.use_denoising = bool(rc.denoise)
        for attr in ("max_bounces", "transmission_bounces", "transparent_max_bounces"):
            if getattr(rc, attr) is not None:
                setattr(scene.cycles, attr, int(getattr(rc, attr)))
        _cycles_device(rc.device)
    elif rc.engine == "EEVEE":
        _try_set(scene.eevee, "taa_render_samples", int(rc.samples))

    scene.render.film_transparent = bool(rc.transparent_background)
    img = scene.render.image_settings
    img.file_format = "PNG"
    img.color_mode = "RGBA" if rc.transparent_background else "RGB"
    img.color_depth = "8"

    vs = scene.view_settings
    if not _try_set(vs, "view_transform", rc.view_transform):
        log(f"view transform {rc.view_transform!r} not available; using Standard")
        vs.view_transform = "Standard"
    look = rc.look
    names = (look, f"{vs.view_transform} - {look}", look.split(" - ")[-1])
    if not any(_try_set(vs, "look", c) for c in names):
        log(f"look {look!r} not available for {vs.view_transform}; using None")
    vs.exposure = float(rc.exposure)


def _cycles_device(device: str) -> None:
    scene = bpy.context.scene
    if device == "CPU":
        scene.cycles.device = "CPU"
        log("Cycles: CPU")
        return
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.refresh_devices()
        for kind in ("OPTIX", "HIP", "CUDA", "METAL", "ONEAPI"):
            if not _try_set(prefs, "compute_device_type", kind):
                continue
            devices = [d for d in prefs.get_devices_for_type(kind) if d.type != "CPU"]
            if devices:
                for d in prefs.get_devices_for_type(kind):
                    d.use = d.type != "CPU"
                scene.cycles.device = "GPU"
                log(f"Cycles: GPU via {kind} ({', '.join(d.name for d in devices)})")
                return
    except Exception as exc:  # noqa: BLE001 — device probing differs per platform/driver
        log(f"GPU detection failed: {exc}")
    if device == "GPU":
        log("Cycles: no GPU found — rendering on the CPU")
    scene.cycles.device = "CPU"


# ---------------------------------------------------------------------------
# World
# ---------------------------------------------------------------------------

def setup_world(lc) -> None:
    scene = bpy.context.scene
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    _try_set(world, "use_nodes", True)
    nodes, links = world.node_tree.nodes, world.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputWorld")
    bg = nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = tuple(lc.world_color)
    bg.inputs["Strength"].default_value = float(lc.world_strength)

    if lc.world_gradient:
        # ray direction z ∈ [-1, 1] → ground / horizon / zenith
        coord = nodes.new("ShaderNodeTexCoord")
        sep = nodes.new("ShaderNodeSeparateXYZ")
        remap = nodes.new("ShaderNodeMapRange")
        remap.inputs["From Min"].default_value = -1.0
        remap.inputs["From Max"].default_value = 1.0
        ramp = nodes.new("ShaderNodeValToRGB")
        cr = ramp.color_ramp
        cr.interpolation = "EASE"
        cr.elements[0].position, cr.elements[0].color = 0.35, tuple(lc.ground_color)
        cr.elements[1].position, cr.elements[1].color = 1.0, tuple(lc.zenith_color)
        cr.elements.new(0.52).color = tuple(lc.horizon_color)
        links.new(coord.outputs["Generated"], sep.inputs["Vector"])
        links.new(sep.outputs["Z"], remap.inputs["Value"])
        links.new(remap.outputs["Result"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bg.inputs["Color"])

    surface = bg.outputs["Background"]
    if lc.background is not None:
        cam_bg = nodes.new("ShaderNodeBackground")
        cam_bg.inputs["Color"].default_value = tuple(lc.background)
        cam_bg.inputs["Strength"].default_value = 1.0
        path = nodes.new("ShaderNodeLightPath")
        mix = nodes.new("ShaderNodeMixShader")
        links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
        links.new(surface, mix.inputs[1])
        links.new(cam_bg.outputs["Background"], mix.inputs[2])
        surface = mix.outputs["Shader"]
    links.new(surface, out.inputs["Surface"])


# ---------------------------------------------------------------------------
# Camera and lights (all positions already in Blender coordinates)
# ---------------------------------------------------------------------------

def setup_camera(view: dict, cam_cfg) -> bpy.types.Object:
    data = bpy.data.cameras.new("Camera")
    if view.get("ortho_scale") is not None:
        data.type = "ORTHO"
        data.ortho_scale = float(view["ortho_scale"])
    else:
        data.type = "PERSP"
        data.lens_unit = "FOV"
        data.angle = math.radians(cam_cfg.fov_deg)
    loc = np.asarray(view["location"], float)
    dist = float(np.linalg.norm(loc - np.asarray(view["target"], float)))
    data.clip_start = max(dist * 1e-4, 1e-5)
    data.clip_end = dist * 100.0

    obj = bpy.data.objects.new("Camera", data)
    bpy.context.collection.objects.link(obj)
    bpy.context.scene.camera = obj
    obj.location = tuple(loc)
    if cam_cfg.rotation_euler_deg is not None:
        obj.rotation_euler = mathutils.Euler([math.radians(a) for a in cam_cfg.rotation_euler_deg], "XYZ")
    else:
        rot = look_at_matrix(loc, view["target"], view["up"])
        obj.rotation_euler = mathutils.Matrix(rot.tolist()).to_euler("XYZ")
    return obj


def apply_zoom(frame_idx: int, cam_cfg, view: dict) -> None:
    """Cosine-eased zoom-in by zoom_percent over the first zoom_frames frames."""
    if not cam_cfg.zoom_percent:
        return
    cam = bpy.context.scene.camera
    if view.get("ortho_scale") is not None:
        attr, initial = "ortho_scale", float(view["ortho_scale"])
    else:
        attr, initial = "angle", math.radians(cam_cfg.fov_deg)
    final = initial * (1.0 - cam_cfg.zoom_percent / 100.0)
    n = int(cam_cfg.zoom_frames)
    t = 1.0 if n <= 0 or frame_idx >= n else frame_idx / n
    setattr(cam.data, attr, initial + 0.5 * (1.0 - math.cos(math.pi * t)) * (final - initial))


def add_light(spec: dict, default_name: str) -> bpy.types.Object:
    name = spec.get("name", default_name)
    kind = str(spec.get("type", "AREA")).upper()
    data = bpy.data.lights.new(name=name, type=kind)
    data.energy = float(spec.get("energy", 100.0))
    data.color = tuple(spec.get("color", (1.0, 1.0, 1.0)))[:3]
    _try_set(data, "use_shadow", bool(spec.get("shadow", True)))
    size = spec.get("size")
    if kind == "AREA":
        data.shape = spec.get("shape", "DISK")
        data.size = float(size if size is not None else 1.0)
    elif kind == "SUN":
        data.angle = math.radians(float(size if size is not None else 2.0))
    else:
        data.shadow_soft_size = float(size if size is not None else 0.05)
        if kind == "SPOT":
            data.spot_size = math.radians(float(spec.get("spot_angle_deg", 45.0)))
            data.spot_blend = float(spec.get("spot_blend", 0.5))
    obj = bpy.data.objects.new(name, data)
    obj.location = tuple(spec["location"])
    if spec.get("target") is not None and kind != "POINT":
        direction = mathutils.Vector(spec["target"]) - obj.location
        obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(obj)
    return obj
