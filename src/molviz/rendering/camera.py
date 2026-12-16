"""Build a perspective studio around the projected molecular bounds."""

import math
import bpy
from mathutils import Matrix, Quaternion, Vector
from .lighting import add_lights, setup_world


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


def build_stage(objects, recipe, structure=None):
    scene = bpy.context.scene
    setup_world(scene, recipe["stage"])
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
    add_lights(scene, recipe, structure, points, center, rotation)
    bpy.context.view_layer.update()
    return obj
