r"""Smoke test: Blender starts, Eevee renders and FFmpeg export works.

Standalone on purpose (no ruke_blender import), so it isolates Blender/GPU problems
from library problems. Renders a 48-frame spinning cube at 640x360.

Run (PowerShell, from the repository root):
    .\scripts\render.ps1 tests\spin_cube.py
Writes renders/spin_cube.mp4 and renders/spin_cube_result.txt (or spin_cube_error.txt).
"""
import glob
import math
import os
import time
import traceback

import bpy

NAME = "spin_cube"
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "renders")
FRAMES, FPS = 48, 24


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    bpy.ops.mesh.primitive_cube_add(size=2)
    cube = bpy.context.active_object
    mat = bpy.data.materials.new("CubeMat")
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.9, 0.35, 0.1, 1)
    cube.data.materials.append(mat)

    bpy.ops.object.light_add(type="SUN", location=(4, -4, 6))
    bpy.context.active_object.data.energy = 4
    bpy.ops.object.camera_add(location=(5, -5, 4))
    cam = bpy.context.active_object
    cam.rotation_euler = (math.radians(63), 0, math.radians(45))
    scene.camera = cam

    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.05, 0.05, 0.08, 1)
    scene.world = world

    scene.frame_start, scene.frame_end = 1, FRAMES
    scene.render.fps = FPS
    cube.rotation_euler = (0, 0, 0)
    cube.keyframe_insert("rotation_euler", frame=1)
    cube.rotation_euler = (math.radians(30), 0, math.radians(360))
    cube.keyframe_insert("rotation_euler", frame=FRAMES)
    for fc in cube.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"

    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16
    scene.render.resolution_x, scene.render.resolution_y = 640, 360
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.filepath = os.path.join(OUT_DIR, NAME + "_")

    assert len(scene.objects) == 3 and scene.camera is cam


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    error_path = os.path.join(OUT_DIR, NAME + "_error.txt")
    stale = [error_path, os.path.join(OUT_DIR, NAME + "_result.txt")] + glob.glob(os.path.join(OUT_DIR, NAME + "_*.mp4"))
    for path in stale:
        if os.path.exists(path):
            os.remove(path)
    try:
        build()
        t0 = time.perf_counter()
        bpy.ops.render.render(animation=True)
        elapsed = time.perf_counter() - t0

        produced = glob.glob(os.path.join(OUT_DIR, NAME + "_*.mp4"))
        assert len(produced) == 1, f"expected one rendered MP4, found {produced}"
        final = os.path.join(OUT_DIR, NAME + ".mp4")
        os.replace(produced[0], final)

        import gpu
        with open(os.path.join(OUT_DIR, NAME + "_result.txt"), "w") as f:
            f.write(f"blender={bpy.app.version_string}\n")
            f.write(f"gpu={gpu.platform.renderer_get()} | {gpu.platform.version_get()}\n")
            f.write(f"resolution=640x360 fps={FPS} frames={FRAMES} quality=smoke\n")
            f.write(f"render_time_seconds={elapsed:.2f}\n")
            f.write(f"seconds_per_frame={elapsed / FRAMES:.2f}\n")
            f.write(f"video={final}\n")
    except Exception:
        with open(error_path, "w") as f:
            f.write(traceback.format_exc())
        raise


if __name__ == "__main__":
    main()
