"""Studio world, key and fill lights, and shadow receivers."""

import math
import bpy
from mathutils import Matrix, Vector

from .materials import rgb


def camera_backdrop(world, bottom, top):
    """Grade the visible background vertically while keeping studio illumination constant."""
    nodes, links = world.node_tree.nodes, world.node_tree.links
    coords = nodes.new("ShaderNodeTexCoord")
    separate = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coords.outputs["Window"], separate.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = rgb(bottom)
    ramp.color_ramp.elements[1].color = rgb(top)
    links.new(separate.outputs["Y"], ramp.inputs["Fac"])
    backdrop = nodes.new("ShaderNodeBackground")
    links.new(ramp.outputs["Color"], backdrop.inputs["Color"])
    mix = nodes.new("ShaderNodeMixShader")
    links.new(nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"], mix.inputs[0])
    links.new(nodes.get("Background").outputs[0], mix.inputs[1])
    links.new(backdrop.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes.get("World Output").inputs["Surface"])


def setup_world(scene, spec):
    scene.world = bpy.data.worlds.new("Studio background")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = rgb(
        spec["background"]
    )
    if "background_top" in spec:
        camera_backdrop(scene.world, spec["background"], spec["background_top"])


def add_lights(scene, recipe, structure, points, center, rotation):
    spec = recipe["stage"]
    radius = max((p - center).length for p in points)
    presets = {
        "dark_studio": ((1, 0.85, 0.70), (0.58, 0.78, 1), (0.55, 1, 1)),
        "journal_clean": ((1, 1, 1), (1, 1, 1), (0.83, 0.91, 1)),
        "cryo_dark": ((0.69, 0.84, 1), (0.72, 1, 0.96), (0.83, 0.70, 1)),
        "site_studio": ((0.72, 1, 0.97), (1, 0.42, 0.27), (0.72, 0.96, 1)),
    }
    for (name, offset), tint in zip(
        [("key", (-1, 1.4, 1.8)), ("fill", (1, -0.3, 1.2)), ("rim", (0.4, 0.9, -1.3))],
        presets[spec["preset"]],
    ):
        if name == "key" and "design" in recipe:
            design = recipe["design"]
            if "key_angle" in design:
                offset = Matrix.Rotation(math.radians(design["key_angle"]), 3, "Z") @ Vector(offset)
            if "key_tint" in design:
                tint = rgb(design["key_tint"])[:3]
        light = bpy.data.lights.new(name, "AREA")
        light.energy = spec[name + "_energy"] * radius**2
        light.size, light.color = spec["light_size"] * radius, tint
        lamp = bpy.data.objects.new(name, light)
        scene.collection.objects.link(lamp)
        lamp.location = center + rotation @ (Vector(offset) * radius)
        lamp.rotation_euler = (
            (center - lamp.location).to_track_quat("-Z", "Y").to_euler()
        )
    if "site_light_energy" in spec:
        site = Vector(structure.composition_center(recipe["represent"]))
        light = bpy.data.lights.new("Site light", "POINT")
        light.energy = spec["site_light_energy"]
        light.color = (0.70, 1.0, 0.96)
        light.shadow_soft_size = 1.5
        lamp = bpy.data.objects.new("Site light", light)
        scene.collection.objects.link(lamp)
        lamp.location = site + rotation @ Vector((3, 3, 5))
    if recipe["render"].get("contact_shadow"):
        normal = rotation @ Vector((0, 1, 0.55)).normalized()
        clearance = min((pt - center).dot(normal) for pt in points)
        bpy.ops.mesh.primitive_plane_add(size=radius * 8, location=center + normal * clearance)
        floor = bpy.context.object
        floor.name = "Contact shadow receiver"
        floor.rotation_euler = normal.to_track_quat("Z", "Y").to_euler()
        floor.is_shadow_catcher = True
        floor["role"] = "shadow_receiver"
