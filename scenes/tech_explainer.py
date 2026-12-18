r"""Technology explainer: data travels from a sensor, through a CPU chip, to a display.

Run (PowerShell, from the repository root):
    .\scripts\render.ps1 scenes\tech_explainer.py
    .\scripts\render.ps1 scenes\tech_explainer.py -SceneArgs --quality,draft,--seconds,4
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bpy  # noqa: E402

from ruke_blender.template import (  # noqa: E402
    add_box, add_camera, add_cylinder, add_fill, add_link, add_plane, add_sphere, add_sun,
    add_text, animate, make_material, pop_in, run, set_world, spin, travel,
)


def build(cfg):
    F = cfg.frame_at
    set_world()

    floor = make_material("Floor", (0.04, 0.05, 0.07), roughness=0.8)
    body = make_material("Body", (0.12, 0.14, 0.18), metallic=0.6, roughness=0.35)
    chip = make_material("Chip", (0.05, 0.06, 0.08), metallic=0.8, roughness=0.25,
                         emission=(0.1, 0.5, 1.0), emission_strength=0.6)
    glow = make_material("Glow", (0.2, 0.9, 1.0), emission=(0.2, 0.9, 1.0), emission_strength=6.0)
    wire = make_material("Wire", (0.1, 0.3, 0.4), emission=(0.1, 0.5, 0.7), emission_strength=1.0)
    title = make_material("Title", (0.95, 0.95, 0.97), roughness=0.4)
    accent = make_material("Accent", (1.0, 0.55, 0.15), emission=(1.0, 0.55, 0.15), emission_strength=1.5)

    cam, aim = add_camera(location=(0, -12, 5), target=(0, 0, 1.2))
    add_sun()
    add_fill()
    add_plane("Floor", size=120, material=floor)  # large enough that its edge stays out of shot

    # Three stages of the pipeline
    sensor = add_sphere("Sensor", radius=0.55, location=(-3.5, 0, 0.7), material=body, segments=20, rings=10)
    cpu = add_box("CPU", size=(1.4, 1.4, 0.35), location=(0, 0, 0.6), material=chip, bevel=0.04)
    screen = add_box("Screen", size=(1.6, 0.12, 1.0), location=(3.5, 0, 1.0), material=body, bevel=0.03)
    stand = add_cylinder("ScreenStand", radius=0.06, depth=0.5, location=(3.5, 0, 0.25), material=body, vertices=8)

    wires = [add_link("WireA", (-2.9, 0, 0.7), (-0.75, 0, 0.6), material=wire),
             add_link("WireB", (0.75, 0, 0.6), (2.7, 0, 0.9), material=wire)]

    labels = [add_text(t, (x, 0, 2.0), size=0.32, material=title, face=cam)
              for t, x in (("Sensor", -3.5), ("CPU", 0.0), ("Display", 3.5))]
    heading = add_text("HOW DATA FLOWS", (0, 0, 3.3), size=0.6, extrude=0.06, material=accent, face=cam)

    # Timeline (fractions of the duration, so --seconds rescales everything)
    pop_in(heading, F(0.0), 10)
    for i, obj in enumerate((sensor, cpu, screen)):
        pop_in(obj, F(0.08 + 0.08 * i), 8)
        pop_in(labels[i], F(0.12 + 0.08 * i), 8)
    pop_in(stand, F(0.24), 6)
    for w in wires:
        pop_in(w, F(0.32), 6)

    spin(cpu, F(0.3), F(1.0), turns=0.25)
    path = [(-2.9, 0, 0.7), (0, 0, 0.95), (2.7, 0, 0.9)]
    for i in range(4):
        pulse = add_sphere(f"Pulse{i}", radius=0.12, location=path[0], material=glow, segments=10, rings=6)
        start = F(0.38 + 0.1 * i)
        travel(pulse, path, start, start + F(0.3) - 1)

    # End framing keeps the heading (z=3.3) in shot
    animate(cam, "location", [(1, (0, -12, 5)), (F(0.45), (-1.5, -9.5, 3.8)), (cfg.frames, (1.5, -9.5, 3.8))])
    animate(aim, "location", [(1, (0, 0, 1.6)), (cfg.frames, (0.4, 0, 1.6))])

    scene = bpy.context.scene
    assert scene.camera is cam and scene.frame_end == cfg.frames
    assert len(scene.objects) == 20, len(scene.objects)


if __name__ == "__main__":
    run(build, "tech_explainer")
