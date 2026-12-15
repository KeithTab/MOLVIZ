"""Build a perspective studio around the projected molecular bounds."""

import math
import bpy
from mathutils import Matrix, Quaternion, Vector
from represent import rgb


def view_rotation(camera):
    direction = Vector(camera["direction"]).normalized()
    if "view" in camera:
        right = Vector(camera["view"]["up"]).cross(direction).normalized()
        return (
            Matrix((right, direction.cross(right), direction))
            .transposed()
            .to_quaternion()
        )
    forward = (-direction).to_track_quat("-Z", "Y")
    return forward @ Quaternion((0, 0, 1), math.radians(camera.get("roll", 0)))


def geometry_points(objects):
    for obj in objects:
        coords = (
            (v.co for v in obj.data.vertices)
            if obj.type == "MESH"
            else map(Vector, obj.bound_box)
        )
        for pt in coords:
            yield obj.matrix_world @ pt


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


def build_stage(objects, recipe, structure=None):
    scene = bpy.context.scene
    spec = recipe["stage"]
    scene.world = bpy.data.worlds.new("Studio background")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = rgb(
        spec["background"]
    )
    if "background_top" in spec:
        camera_backdrop(scene.world, spec["background"], spec["background_top"])
    bpy.context.view_layer.update()
    points = list(geometry_points(objects))
    cam = recipe["camera"]
    direction = Vector(cam["direction"]).normalized()
    rotation = view_rotation(cam)
    local = [rotation.inverted() @ p for p in points]
    center_local = Vector(
        [(min(p[i] for p in local) + max(p[i] for p in local)) / 2 for i in range(3)]
    )
    center = rotation @ center_local
    w, h = recipe["render"]["resolution"]
    tan_x = 18 / cam["lens"]
    tan_y = tan_x * h / w
    # Fixed horizontal sensor fit makes framing independent of aspect ratio.
    if "view" in cam:
        target = Vector(cam["view"]["target"])
        distance = cam["view"]["distance"]
    elif "site_width" in cam:
        target = Vector(structure.composition_center(recipe["represent"]))
        distance = cam["site_width"] / (2 * tan_x)
    else:
        target = center
        margin = cam.get("headroom", 0)
        distance = max(
            p.z
            - center_local.z
            + max(
                abs(p.x - center_local.x) / tan_x,
                abs((p.y - center_local.y) / tan_y - margin * (p.z - center_local.z))
                / (1 - margin),
            )
            / cam["framing"]
            for p in local
        )
        if margin:
            target = center + rotation @ Vector((0, margin * distance * tan_y, 0))
    camera = bpy.data.cameras.new("Molecular camera")
    camera.lens, camera.sensor_fit = cam["lens"], "HORIZONTAL"
    camera.clip_start, camera.clip_end = 0.01, max(1000, distance * 4)
    camera.dof.use_dof, camera.dof.aperture_fstop, camera.dof.focus_distance = (
        cam["dof"],
        cam["fstop"],
        distance,
    )
    obj = bpy.data.objects.new("Camera", camera)
    scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler = (
        target + direction * distance,
        rotation.to_euler(),
    )
    scene.camera = obj
    if cam.get("focus_ligand"):
        glyphs = [o for o in objects if o.get("target") == cam["focus_ligand"] and o.get("element")]
        points_on_ligand = list(geometry_points(glyphs))
        if not points_on_ligand:
            raise ValueError("No ligand geometry for the requested camera focus.")
        focus = sum(points_on_ligand, Vector()) / len(points_on_ligand)
        camera.dof.focus_distance = max(camera.clip_start, (obj.location - focus).dot(direction))
    elif cam["dof"] and recipe["represent"].get("site_anchor"):
        focus = Vector(structure.composition_center(recipe["represent"]))
        camera.dof.focus_distance = max(camera.clip_start, (obj.location - focus).dot(direction))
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
    bpy.context.view_layer.update()
    return obj
