"""Rebuild the flask, fill and cork support from Chemistry L7 and measure a controlled render."""

import json
import math
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from molviz.rendering.renderer import cycles_device, run_background


def finish(name, tint, roughness, transmission=0, ior=1.5):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    for socket, value in {"Base Color": (*tint, 1), "Roughness": roughness,
                          "Transmission Weight": transmission, "IOR": ior}.items():
        shader.inputs[socket].default_value = value
    return mat


def lathe(name, profile, mat, close_profile=False, sides=96):
    vertices, faces = [], []
    for radius, z in profile:
        for i in range(sides):
            theta = math.tau * i / sides
            vertices.append((radius * math.cos(theta), radius * math.sin(theta), z))
    for j in range(len(profile) if close_profile else len(profile) - 1):
        k = (j + 1) % len(profile)
        for i in range(sides):
            n = (i + 1) % sides
            faces.append((j*sides+i, j*sides+n, k*sides+n, k*sides+i))
    if not close_profile:
        faces.append(tuple(reversed(range(sides))))
        faces.append(tuple(range(len(vertices)-sides, len(vertices))))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    mesh.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = len(p.vertices) == 4
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def bulb(radius, end_angle, segments):
    return [(radius * math.sin(a), 1.05 - radius * math.cos(a))
            for a in np.linspace(0.035, end_angle, segments)]


def render_pixels(scene, path):
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(str(path))
    rgba = np.empty((image.size[1], image.size[0], 4), dtype=np.float32)
    image.pixels.foreach_get(rgba.ravel())
    bpy.data.images.remove(image)
    # Blender loads straight-alpha PNGs. Composite both images on the same white page.
    return rgba[:, :, :3] * rgba[:, :, 3:4] + (1 - rgba[:, :, 3:4])


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    backend, _ = cycles_device(scene, "auto")
    scene.cycles.samples = 48
    scene.cycles.seed = 41
    scene.cycles.use_denoising = True
    scene.cycles.transmission_bounces = 12
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x, scene.render.resolution_y = 240, 300
    scene.render.resolution_percentage = 100
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get("Background").inputs[0].default_value = (0.66, 0.72, 0.8, 1)
    shoulder = math.pi - math.asin(0.27)
    outer = bulb(1.0, shoulder, 48) + [(0.265, 2.08), (0.265, 2.77),
                                       (0.29, 2.79), (0.29, 2.84)]
    inner = bulb(0.966, shoulder, 48) + [(0.231, 2.08), (0.231, 2.77), (0.244, 2.84)]
    lathe("Open flask with finite wall", outer + inner[::-1],
          finish("Glass", (0.97, 0.99, 1), 0.055, 1, 1.47))
    fill_angle = 1.49
    fill = bulb(0.961, fill_angle, 36)
    edge, level = fill[-1]
    fill += [(edge*0.98, level-0.014), (edge*0.9, level-0.018), (0.04, level-0.018)]
    liquid = lathe("Liquid with meniscus", fill, finish("Liquid", (0.08, 0.68, 0.84), 0.09, 0.88, 1.333))
    lathe("Cork support", [(0.58, 0.05), (0.58, 0.22), (0.55, 0.24),
                           (0.40, 0.16), (0.40, 0.05)],
          finish("Cork", (0.35, 0.16, 0.055), 0.84), close_profile=True)

    target = Vector((0, 0, 1.43))
    bpy.ops.object.camera_add(location=(3.2, -6.5, 2.9))
    camera = bpy.context.object
    camera.rotation_euler = (target-camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 3.7
    scene.camera = camera
    for position, power, width in [((-3, -4, 4), 430, 2.5), ((3, 1, 4), 650, 1.0)]:
        bpy.ops.object.light_add(type="AREA", location=position)
        light = bpy.context.object
        light.rotation_euler = (target-light.location).to_track_quat("-Z", "Y").to_euler()
        light.data.energy, light.data.shape = power, "RECTANGLE"
        light.data.size, light.data.size_y = width, 5
    with tempfile.TemporaryDirectory() as tmp:
        liquid.hide_render = True
        empty = render_pixels(scene, Path(tmp) / "empty.png")
        liquid.hide_render = False
        filled = render_pixels(scene, Path(tmp) / "filled.png")
    changed = (np.abs(filled - empty).max(axis=2) > 0.08)
    lower = int(changed[:150].sum())
    upper = int(changed[150:].sum())
    result = {"blender": bpy.app.version_string, "backend": backend,
              "width": 240, "height": 300, "lower_changed_pixels": lower,
              "upper_changed_pixels": upper, "passed": lower > 500 and lower > 3 * upper}
    print(json.dumps(result), flush=True)
    if not result["passed"]:
        raise ValueError("Liquid did not produce a localized change in the lower bulb")


if __name__ == "__main__":
    run_background(run)
