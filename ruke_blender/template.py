"""Reusable helpers for procedural Blender 4.5 LTS scenes (Eevee, low-spec friendly).

Tuned for integrated GPUs (tested on Intel UHD 620 / 16 GB RAM): Eevee, no
raytracing, one shadowed sun, low-poly primitives, 640x360 @ 24 fps by default.

A scene script defines build(cfg) using these helpers and calls run(build, "<name>").
See scenes/tech_explainer.py.

Outputs (folders created automatically, relative to the repository root):
    renders/<name>.mp4            rendered H.264 video
    renders/<name>_result.txt     Blender version, GPU, frames, render time
    renders/<name>_error.txt      traceback, only when the run fails
    projects/<name>.blend         saved Blender project

Warning: setup_scene() resets the open file. Run in background (-b), not in a GUI session with unsaved work.
"""
import argparse
import glob
import math
import os
import sys
import time
import traceback
from dataclasses import dataclass, field

import bpy
from mathutils import Vector

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Render quality presets. Raytracing stays off: too heavy for integrated GPUs.
QUALITY = {
    "draft": {"samples": 8, "shadow_scale": 0.5, "crf": "MEDIUM"},
    "preview": {"samples": 16, "shadow_scale": 0.75, "crf": "HIGH"},
    "final": {"samples": 64, "shadow_scale": 1.0, "crf": "PERC_LOSSLESS"},
}


# --------------------------------------------------------------------------- config

@dataclass
class Config:
    name: str = "scene"
    width: int = 640
    height: int = 360
    fps: int = 24
    seconds: float = 6.0
    quality: str = "preview"
    output_dir: str = field(default_factory=lambda: os.path.join(REPO_ROOT, "renders"))
    project_dir: str = field(default_factory=lambda: os.path.join(REPO_ROOT, "projects"))

    def __post_init__(self):
        for option in ("width", "height", "fps", "seconds"):
            value = getattr(self, option)
            if not (math.isfinite(value) and value > 0):
                raise ValueError(f"{option} must be a positive number, got {value}")
        for option in ("width", "height"):
            value = getattr(self, option)
            if value % 2:
                raise ValueError(f"{option} must be even for H.264 output, got {value}. Use {value + 1}, for example.")

    @property
    def frames(self):
        return max(1, round(self.fps * self.seconds))

    def frame_at(self, fraction):
        """Timeline position as a fraction (0..1) of the duration -> frame number."""
        return 1 + round((self.frames - 1) * fraction)


def _scene_args(argv):
    return argv[argv.index("--") + 1:] if "--" in argv else []


def _raise_value_error(message):
    raise ValueError(message)


def parse_config(default_name="scene", argv=None):
    """Read options passed after "--" on the Blender command line. Raises ValueError for bad options."""
    args = _scene_args(sys.argv if argv is None else argv)
    d = Config(name=default_name)
    p = argparse.ArgumentParser(prog=default_name)
    p.error = _raise_value_error  # the default prints to stderr, which the Store launcher drops
    p.add_argument("--name", default=d.name)
    p.add_argument("--width", type=int, default=d.width)
    p.add_argument("--height", type=int, default=d.height)
    p.add_argument("--fps", type=int, default=d.fps)
    p.add_argument("--seconds", type=float, default=d.seconds)
    p.add_argument("--quality", choices=sorted(QUALITY), default=d.quality)
    return Config(**vars(p.parse_args(args)))


# --------------------------------------------------------------------------- scene

def _set(obj, attr, value):
    """Set a setting only if this Blender version has it (Eevee settings change between releases)."""
    if hasattr(obj, attr):
        setattr(obj, attr, value)


def setup_scene(cfg):
    """Empty scene with Eevee, resolution, FPS, duration, quality and MP4 output configured."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    r = scene.render
    r.engine = "BLENDER_EEVEE_NEXT"
    r.resolution_x, r.resolution_y, r.resolution_percentage = cfg.width, cfg.height, 100
    r.fps = cfg.fps
    scene.frame_start, scene.frame_end = 1, cfg.frames

    q = QUALITY[cfg.quality]
    ee = scene.eevee
    ee.taa_render_samples = q["samples"]
    _set(ee, "use_shadows", True)
    _set(ee, "shadow_resolution_scale", q["shadow_scale"])
    _set(ee, "use_raytracing", False)

    os.makedirs(cfg.output_dir, exist_ok=True)
    os.makedirs(cfg.project_dir, exist_ok=True)
    r.image_settings.file_format = "FFMPEG"
    r.ffmpeg.format = "MPEG4"
    r.ffmpeg.codec = "H264"
    r.ffmpeg.constant_rate_factor = q["crf"]
    r.ffmpeg.ffmpeg_preset = "GOOD"
    r.ffmpeg.audio_codec = "NONE"
    r.filepath = os.path.join(cfg.output_dir, cfg.name + "_")
    return scene


def set_world(color=(0.02, 0.025, 0.04), strength=1.0):
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*color, 1)
    bg.inputs["Strength"].default_value = strength
    bpy.context.scene.world = world
    return world


def _link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


# --------------------------------------------------------------------------- materials

def make_material(name, color, metallic=0.0, roughness=0.5, emission=None, emission_strength=0.0):
    """Principled material. emission=(r, g, b) makes it glow (no bloom in Eevee 4.2+)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def apply_material(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


# --------------------------------------------------------------------------- objects

def _from_op(op, name, material=None, smooth=False, **kwargs):
    op(**kwargs)
    obj = bpy.context.active_object
    obj.name = name
    if smooth:
        obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    if material:
        apply_material(obj, material)
    return obj


def add_box(name, size=(1, 1, 1), location=(0, 0, 0), material=None, bevel=0.0):
    obj = _from_op(bpy.ops.mesh.primitive_cube_add, name, material, size=1, location=location)
    obj.scale = size
    if bevel:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width, mod.segments = bevel, 2
    return obj


def add_sphere(name, radius=0.5, location=(0, 0, 0), material=None, segments=16, rings=8):
    return _from_op(bpy.ops.mesh.primitive_uv_sphere_add, name, material, smooth=True,
                    radius=radius, location=location, segments=segments, ring_count=rings)


def add_cylinder(name, radius=0.5, depth=1.0, location=(0, 0, 0), rotation=(0, 0, 0), material=None, vertices=16):
    return _from_op(bpy.ops.mesh.primitive_cylinder_add, name, material, smooth=True,
                    radius=radius, depth=depth, location=location, rotation=rotation, vertices=vertices)


def add_plane(name, size=20, location=(0, 0, 0), material=None):
    return _from_op(bpy.ops.mesh.primitive_plane_add, name, material, size=size, location=location)


def add_link(name, start, end, radius=0.04, material=None):
    """Thin cylinder from start to end (a wire, pipe or connection line)."""
    a, b = Vector(start), Vector(end)
    obj = add_cylinder(name, radius=radius, depth=(b - a).length, location=(a + b) / 2, material=material, vertices=8)
    obj.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    return obj


def add_text(body, location=(0, 0, 0), size=0.5, extrude=0.03, material=None, face=None, name=None):
    """Upright, centered 3D text. face=<object> keeps it turned toward that object (e.g. the camera)."""
    curve = bpy.data.curves.new(name or f"Text_{body}", "FONT")
    curve.body = body
    curve.size = size
    curve.extrude = extrude
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    obj = _link(bpy.data.objects.new(curve.name, curve))
    obj.location = location
    obj.rotation_euler = (math.radians(90), 0, 0)
    if material:
        apply_material(obj, material)
    if face:
        c = obj.constraints.new("LOCKED_TRACK")
        c.target, c.track_axis, c.lock_axis = face, "TRACK_Z", "LOCK_Y"
    return obj


# --------------------------------------------------------------------------- camera and lights

def add_camera(location=(0, -10, 4), target=(0, 0, 1), lens=35):
    """Camera that always aims at an empty; animate either one to move the shot."""
    cam = _link(bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")))
    cam.data.lens = lens
    cam.location = location
    aim = _link(bpy.data.objects.new("CameraTarget", None))
    aim.location = target
    c = cam.constraints.new("TRACK_TO")
    c.target, c.track_axis, c.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
    bpy.context.scene.camera = cam
    return cam, aim


def add_sun(rotation_deg=(55, 0, 35), energy=3.0, angle_deg=3.0, shadow=True):
    """Key light. A sun is the cheapest shadowed light in Eevee."""
    sun = _link(bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")))
    sun.rotation_euler = [math.radians(a) for a in rotation_deg]
    sun.data.energy = energy
    sun.data.angle = math.radians(angle_deg)
    sun.data.use_shadow = shadow
    return sun


def add_fill(location=(-4, -5, 5), energy=150.0, size=4.0, color=(0.6, 0.75, 1.0)):
    """Soft fill light without shadows (cheap)."""
    light = _link(bpy.data.objects.new("Fill", bpy.data.lights.new("Fill", "AREA")))
    light.location = location
    light.data.energy, light.data.size, light.data.color = energy, size, color
    light.data.use_shadow = False
    c = light.constraints.new("TRACK_TO")
    c.target, c.track_axis, c.up_axis = _link(bpy.data.objects.new("FillTarget", None)), "TRACK_NEGATIVE_Z", "UP_Y"
    return light


# --------------------------------------------------------------------------- animation

def _fcurves(obj):
    ad = obj.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    try:  # slotted actions (Blender 4.4+)
        bag = act.layers[0].strips[0].channelbag(ad.action_slot)
        return bag.fcurves if bag else []
    except (AttributeError, IndexError, TypeError):
        return act.fcurves


def animate(obj, prop, keys, interpolation="BEZIER", easing="AUTO"):
    """Keyframe obj.<prop> (location, rotation_euler, scale, ...). keys: [(frame, value), ...]."""
    for frame, value in keys:
        setattr(obj, prop, value)
        obj.keyframe_insert(prop, frame=frame)
    for fc in _fcurves(obj):
        if fc.data_path == prop:
            for kp in fc.keyframe_points:
                kp.interpolation, kp.easing = interpolation, easing
    return obj


def pop_in(obj, frame, length=8):
    """Grow from nothing to its current scale with a small overshoot."""
    full = tuple(obj.scale)
    return animate(obj, "scale", [(frame, (0, 0, 0)), (frame + length, full)], "BACK", "EASE_OUT")


def spin(obj, start, end, turns=1.0, axis=2):
    rot = list(obj.rotation_euler)
    rot_end = rot.copy()
    rot_end[axis] += 2 * math.pi * turns
    return animate(obj, "rotation_euler", [(start, rot), (end, rot_end)], "LINEAR")


def travel(obj, points, start, end, appear=3):
    """Move along points between frames start..end; hidden (scale 0) before and after."""
    step = (end - start) / (len(points) - 1)
    animate(obj, "location", [(round(start + i * step), p) for i, p in enumerate(points)], "LINEAR")
    full = tuple(obj.scale)
    animate(obj, "scale", [(start - 1, (0, 0, 0)), (start + appear, full),
                           (end - appear, full), (end + 1, (0, 0, 0))], "LINEAR")
    return obj


# --------------------------------------------------------------------------- output

def save_project(cfg):
    path = os.path.join(cfg.project_dir, cfg.name + ".blend")
    if os.path.exists(path):
        os.remove(path)  # regenerated every run; avoids Blender's .blend1 backup
    bpy.ops.wm.save_as_mainfile(filepath=path)
    return path


def render_mp4(cfg):
    """Render the animation to renders/<name>.mp4 and write a result report."""
    for old in glob.glob(os.path.join(cfg.output_dir, cfg.name + "_*.mp4")):
        os.remove(old)
    t0 = time.perf_counter()
    bpy.ops.render.render(animation=True)
    elapsed = time.perf_counter() - t0

    # Blender appends the frame range (name_0001-0144.mp4); give it a stable name.
    produced = glob.glob(os.path.join(cfg.output_dir, cfg.name + "_*.mp4"))
    assert len(produced) == 1, f"expected one rendered MP4, found {produced}"
    final = os.path.join(cfg.output_dir, cfg.name + ".mp4")
    os.replace(produced[0], final)

    import gpu
    with open(os.path.join(cfg.output_dir, cfg.name + "_result.txt"), "w") as f:
        f.write(f"blender={bpy.app.version_string}\n")
        f.write(f"gpu={gpu.platform.renderer_get()} | {gpu.platform.version_get()}\n")
        f.write(f"resolution={cfg.width}x{cfg.height} fps={cfg.fps} frames={cfg.frames} quality={cfg.quality}\n")
        f.write(f"render_time_seconds={elapsed:.2f}\n")
        f.write(f"seconds_per_frame={elapsed / cfg.frames:.2f}\n")
        f.write(f"video={final}\n")
    return final


# --------------------------------------------------------------------------- entry point

def run(build, default_name):
    """Parse options, build the scene with build(cfg), save the .blend and render the MP4.

    Failures are written to renders/<name>_error.txt, because the Store launcher drops console output.
    """
    bad_options = None
    try:
        cfg = parse_config(default_name)
    except ValueError as exc:
        # Report under the name render.ps1 waits for: the --name value, else the default.
        args = _scene_args(sys.argv)
        name = args[args.index("--name") + 1] if "--name" in args[:-1] else default_name
        bad_options, cfg = exc, Config(name=name)
    os.makedirs(cfg.output_dir, exist_ok=True)
    error_path = os.path.join(cfg.output_dir, cfg.name + "_error.txt")
    for stale in (error_path, os.path.join(cfg.output_dir, cfg.name + "_result.txt")):
        if os.path.exists(stale):
            os.remove(stale)
    try:
        if bad_options:
            raise bad_options
        setup_scene(cfg)
        build(cfg)
        save_project(cfg)
        return render_mp4(cfg)
    except Exception:
        with open(error_path, "w") as f:
            f.write(traceback.format_exc())
        raise
