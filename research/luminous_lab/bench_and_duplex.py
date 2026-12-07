"""Rebuild the test-tube rack and flexible schematic duplex using lesson-level controls."""

import json
import math
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from glassware import finish, lathe, render_pixels, run_background, cycles_device


def studio(target, size):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    cycles_device(scene, "auto")
    scene.cycles.samples = 24
    scene.cycles.seed = 41
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 320, 240
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    point = Vector(target)
    bpy.ops.object.camera_add(location=point + Vector((4, -9, 3.5)))
    scene.camera = cam = bpy.context.object
    cam.rotation_euler = (point - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.type, cam.data.ortho_scale = "ORTHO", size
    for offset, energy, span in [((-3, -5, 6), 650, 4), ((2, 3, 4), 880, 2)]:
        bpy.ops.object.light_add(type="AREA", location=point + Vector(offset))
        obj = bpy.context.object
        obj.rotation_euler = (point - obj.location).to_track_quat("-Z", "Y").to_euler()
        obj.data.energy, obj.data.size = energy, span
    return scene


def box(name, location, dimensions, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name, obj.dimensions = name, dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    return obj


def bench(tmp):
    scene = studio((0, 0, 1.2), 6)
    wood = finish("Rack", (0.40, 0.20, 0.09), 0.48)
    lid = box("Rack with four bores", (0, 0, 1.4), (4.1, 1.05, 0.22), wood)
    box("Support base", (0, 0, 0.12), (4.1, 1.05, 0.24), wood)
    for x in (-1.9, 1.9):
        box("End support", (x, 0, 0.8), (0.18, 0.91, 1.25), wood)
    glass = finish("Glass", (0.98, 0.99, 1), 0.055, 1, 1.47)
    for i, x in enumerate((-1.35, -0.45, 0.45, 1.35)):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=48, radius=0.31, depth=0.8, location=(x, 0, 1.4)
        )
        cutter = bpy.context.object
        op = lid.modifiers.new("Bore", "BOOLEAN")
        op.operation, op.object = "DIFFERENCE", cutter
        bpy.context.view_layer.objects.active = lid
        bpy.ops.object.modifier_apply(modifier=op.name)
        bpy.data.objects.remove(cutter, do_unlink=True)
        angles = np.linspace(0.02, math.pi / 2, 12)
        outer = [(0.26 * math.sin(t), 0.50 - 0.26 * math.cos(t)) for t in angles] + [
            (0.26, 2.35),
            (0.275, 2.39),
        ]
        inner = [(0.235 * math.sin(t), 0.50 - 0.235 * math.cos(t)) for t in angles] + [
            (0.235, 2.39)
        ]
        tube = lathe("Tube", outer + inner[::-1], glass, sides=48)
        tube.location.x = x
        height = (0.82, 1.06, 1.52, 1.85)[i]
        fluid = lathe(
            "Fill",
            inner[:-1]
            + [(0.233, height), (0.20, height - 0.012), (0.015, height - 0.012)],
            finish(
                "Solution", (0.065 + 0.13 * i, 0.55, 0.72 - 0.14 * i), 0.12, 0.83, 1.333
            ),
            sides=48,
        )
        fluid.location.x = x
    full = render_pixels(scene, tmp / "rack-full.png")
    for obj in scene.objects:
        if obj.name.startswith("Fill"):
            obj.hide_render = True
    empty = render_pixels(scene, tmp / "rack-empty.png")
    changed = int((np.max(abs(full - empty), axis=2) > 0.08).sum())
    assert changed > 250
    return {"bores": 4, "filled_tubes": 4, "changed_pixels": changed}


def duplex(tmp):
    scene = studio((0, 0, 2.8), 7.8)
    blue = finish("Strand A", (0.1, 0.48, 0.58), 0.30)
    amber = finish("Strand B", (0.88, 0.38, 0.10), 0.30)
    rung = finish("Pair", (0.52, 0.55, 0.62), 0.46)
    step = 0.32
    # The two rail segments span exactly one repeat length; the crossbar sits midway.
    module = [
        box("Rail", (-0.7, 0, 0), (0.14, 0.16, step), blue),
        box("Rail", (0.7, 0, 0), (0.14, 0.16, step), amber),
        box("Pair", (0, 0, 0), (1.4, 0.12, 0.085), rung),
    ]
    bpy.ops.object.select_all(action="DESELECT")
    for obj in module:
        obj.select_set(True)
    root = module[-1]
    bpy.context.view_layer.objects.active = root
    bpy.ops.object.join()
    array = root.modifiers.new("Repeated pairs", "ARRAY")
    array.use_relative_offset = False
    array.use_constant_offset = True
    array.constant_offset_displace = (0, 0, step)
    array.count = 18
    twist = root.modifiers.new("Helical twist", "SIMPLE_DEFORM")
    twist.deform_method, twist.deform_axis = "TWIST", "Z"
    twist.angle = 0
    flat = render_pixels(scene, tmp / "ladder.png")
    twist.angle = math.tau * 1.75
    twisted = render_pixels(scene, tmp / "duplex.png")
    evaluated = root.evaluated_get(bpy.context.evaluated_depsgraph_get())
    changed = int((np.max(abs(twisted - flat), axis=2) > 0.08).sum())
    assert changed > 300 and len(evaluated.data.vertices) == array.count * len(
        root.data.vertices
    )
    return {"schematic_pairs": array.count, "turns": 1.75, "changed_pixels": changed}


def main():
    with tempfile.TemporaryDirectory() as folder:
        record = {"rack": bench(Path(folder)), "duplex": duplex(Path(folder))}
    print(json.dumps(record), flush=True)


if __name__ == "__main__":
    run_background(main)
