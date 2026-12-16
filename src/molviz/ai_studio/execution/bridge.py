"""Blender-only entry point. First edit a scene, then render it in a fresh process."""

import json
import math
import os
from pathlib import Path
import resource
import sys
import traceback
from collections import namedtuple

import bmesh
import bpy
from mathutils import Matrix, Vector, kdtree

sys.path.insert(0, "/")
from devices import cycles_device
from framing import broadside_pose, fit_distance
from policy import STEP, execute_code
from primitives import add_bonds, add_spheres, add_surface, add_uv_sphere, mesh_for_modifier

SOURCE = "MOLVIZ · Source coordinates"
INPUT = Path("/input.blend")
OUTPUT = Path("/result")
Atom = namedtuple("Atom", "serial name resname chain seq insertion segment hetero element xyz")


def setup_camera(scene, spec, radius, aspect):
    camera = scene.camera
    if not camera or camera.constraints or camera.parent or camera.animation_data:
        camera = bpy.data.objects.new("Studio camera", bpy.data.cameras.new("Studio lens"))
        scene.collection.objects.link(camera)
        scene.camera = camera
    view = spec.get("view", {})
    direction = Vector(spec.get("direction", (0.3, -1, .3))).normalized()
    up = Vector(view.get("up", (0, 0, 1)))
    right = up.cross(direction).normalized()
    rotation = Matrix((right, direction.cross(right), direction)).transposed()
    lens = spec.get("lens", 52)
    distance = view.get("distance", 1.12 * radius * lens / 18 * max(1, aspect))
    camera.matrix_world = Matrix.Translation(Vector(view.get("target", (0, 0, 0))) + direction * distance) @ rotation.to_4x4()
    data = camera.data
    data.animation_data_clear()
    data.type, data.lens = "PERSP", lens
    data.sensor_fit, data.sensor_width = "HORIZONTAL", 36
    data.shift_x = data.shift_y = 0
    data.clip_start, data.clip_end = 0.01, max(1000, distance + 10 * radius)
    return camera


def init_scene(points, payload, settings):
    if INPUT.is_file():
        bpy.ops.wm.open_mainfile(filepath=str(INPUT), load_ui=False, use_scripts=False)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.world = bpy.data.worlds.new("World")
        if scene.world.node_tree is None:
            scene.world.use_nodes = True
        mesh = bpy.data.meshes.new(SOURCE)
        mesh.from_pydata(points, [], [])
        archive = bpy.data.objects.new(SOURCE, mesh)
        scene.collection.objects.link(archive)
        archive.hide_render = archive.hide_viewport = True
        archive["source_sha256"] = payload["sha256"]
        scene["angstrom_per_unit"] = 1.0
        scene.render.engine = "CYCLES"
    scene = bpy.context.scene
    w, h = settings["resolution"]
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.resolution_percentage = 100
    if settings["camera"] or not INPUT.is_file():
        setup_camera(scene, settings["camera"] or {}, payload["radius"], w / h)
    bpy.context.view_layer.update()
    return scene


def edit(scene, payload, atoms, points, settings):
    traces = [(key, [points[i].copy() for i in indices]) for key, indices in payload["traces"]]
    # Keep every coordinate in the archive. Water must be requested deliberately in scripts.
    waters = tuple(a for a in atoms if a.hetero and a.resname in {"HOH", "DOD", "WAT"})
    water_ids = {a.serial for a in waters}
    atoms = tuple(a for a in atoms if a.serial not in water_ids)
    ligands = [a for a in atoms if a.hetero]
    bonds = [(i, j) for i, j in payload["bonds"] if i not in water_ids and j not in water_ids]
    by_serial = {a.serial: a for a in atoms}
    bond_pairs = [(by_serial[i].xyz, by_serial[j].xyz) for i, j in bonds if i in by_serial and j in by_serial]
    width, height = settings["resolution"]
    subject = [a.xyz for a in atoms] or points
    archive = scene.objects.get(SOURCE)

    def remove_scene_object(obj, *args, **kwargs):
        if obj != archive:
            bpy.data.objects.remove(obj, *args, **kwargs)

    def frame_broadside():
        if not settings["camera"]:
            pose = broadside_pose(subject, width / height)
            if pose:
                setup_camera(scene, pose, payload["radius"], width / height)
                bpy.context.view_layer.update()
        return scene.camera

    def frame_subject(margin=.1):
        if not settings["camera"]:
            bpy.context.view_layer.update()
            camera = scene.camera
            rotation = camera.matrix_world.to_quaternion().to_matrix()
            distance = fit_distance(subject, rotation, camera.data.lens, width / height, margin)
            camera.data.type, camera.data.sensor_fit, camera.data.sensor_width = "PERSP", "HORIZONTAL", 36
            camera.data.shift_x = camera.data.shift_y = 0
            camera.location = rotation @ Vector((0, 0, distance))
            camera.data.clip_end = max(camera.data.clip_end, distance + 5 * payload["radius"])
            bpy.context.view_layer.update()
        return scene.camera

    for code in Path("/program.py").read_text().split(STEP):
        if not code.strip():
            raise ValueError("Empty Python revision.")
        variables = dict(
            bpy=bpy, bmesh=bmesh, math=math, Vector=Vector, Matrix=Matrix, scene=scene,
            world=scene.world, camera=scene.camera, radius=payload["radius"],
            atoms=atoms, traces=traces, ligands=ligands, waters=waters, bonds=bonds, bond_pairs=bond_pairs,
            add_spheres=add_spheres, add_bonds=add_bonds, add_surface=add_surface, add_uv_sphere=add_uv_sphere,
            mesh_for_modifier=mesh_for_modifier, remove_scene_object=remove_scene_object,
            density=payload.get("density"), locked=bool(settings["camera"]),
            frame_broadside=frame_broadside, frame_subject=frame_subject,
        )
        execute_code(code, variables)
        bpy.context.view_layer.update()
        if settings["camera"]:
            setup_camera(scene, settings["camera"], payload["radius"],
                         settings["resolution"][0] / settings["resolution"][1])


def integrity(scene, points, digest):
    if len(bpy.data.scenes) != 1 or bpy.context.scene != scene:
        raise ValueError("Use one scene and keep the active scene.")
    if bpy.data.libraries or bpy.data.texts or bpy.data.sounds or bpy.data.movieclips:
        raise ValueError("The scene must be self-contained, without scripts or linked files.")
    if any(i.source not in ("GENERATED", "VIEWER") for i in bpy.data.images):
        raise ValueError("Use procedural shaders without external images.")
    for ids in (bpy.data.objects, bpy.data.scenes, bpy.data.meshes, bpy.data.materials,
                bpy.data.worlds, bpy.data.cameras, bpy.data.node_groups, bpy.data.curves,
                bpy.data.lights, bpy.data.shape_keys):
        for item in ids:
            if item.animation_data and item.animation_data.drivers:
                raise ValueError("Scripted drivers are disabled.")
    for group in bpy.data.node_groups:
        if any(n.bl_idname in {"CompositorNodeOutputFile", "ShaderNodeScript"} for n in group.nodes):
            raise ValueError("File output and script nodes are disabled.")
    archive = scene.objects.get(SOURCE)
    if (not archive or archive.type != "MESH" or archive.get("source_sha256") != digest
            or archive.matrix_world != Matrix.Identity(4) or archive.modifiers
            or len(archive.data.vertices) != len(points) or not archive.hide_render
            or any((a.co - b).length > 1e-4 for a, b in zip(archive.data.vertices, points))):
        raise ValueError("Preserve the hidden MOLVIZ source object unchanged. Never clear the scene.")
    if not scene.camera or scene.camera.type != "CAMERA":
        raise ValueError("The scene needs an active camera.")


def geometry_check(scene, points, verify):
    """Check visible geometry and sampled proximity. This is not a chemistry validator."""
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    tree = kdtree.KDTree(len(points))
    if verify:
        for index, point in enumerate(points):
            tree.insert(point, index)
        tree.balance()
    total = sampled = near = 0
    names = []
    if len(scene.objects) > 40000:
        raise ValueError("Batch geometry into fewer than 40,000 objects.")
    for obj in scene.objects:
        if obj.hide_render or obj.type not in {"MESH", "CURVE", "SURFACE", "META", "FONT", "CURVES"}:
            continue
        evaluated = obj.evaluated_get(deps)
        mesh = evaluated.to_mesh()
        try:
            if not mesh or not mesh.polygons:
                continue
            count = len(mesh.vertices)
            total += count
            if total > 8000000:
                raise ValueError("Reduce generated geometry below eight million evaluated vertices.")
            if len(names) < 40:
                names.append(obj.name[:70])
            transform = evaluated.matrix_world
            for i in range(0, count, max(1, count // 2048)):
                point = transform @ mesh.vertices[i].co
                if not all(math.isfinite(c) for c in point):
                    raise ValueError("Nonfinite geometry.")
                sampled += 1
                if verify and tree.find(point)[2] <= 4.0:
                    near += 1
        finally:
            evaluated.to_mesh_clear()
    if not total:
        raise ValueError("No visible faces. Give curves thickness and realize Geometry Nodes instances.")
    if verify and near < min(3, sampled):
        raise ValueError("Visible geometry does not overlap the input. Use the centered coordinates.")
    return dict(vertices=total, samples=sampled, near_source=near if verify else None, objects=names)


def perspective_pose(scene):
    """Represent a centered perspective camera in the interactive viewer's coordinates."""
    camera = scene.camera
    data = camera.data
    if data.type != "PERSP" or data.shift_x or data.shift_y:
        return None
    frame = data.view_frame(scene=scene)
    lens = 36 * abs(frame[0].z) / (max(p.x for p in frame) - min(p.x for p in frame))
    if not 1 <= lens <= 1500:
        return None
    orientation = camera.matrix_world.to_quaternion()
    direction = orientation @ Vector((0, 0, 1))
    up = orientation @ Vector((0, 1, 0))
    eye = camera.matrix_world.translation
    distance = max(1., eye.dot(direction))
    return dict(lens=lens, direction=list(direction), view=dict(
        up=list(up), distance=distance, target=list(eye - distance * direction),
    ))


def render(scene, settings, payload, points):
    r = scene.render
    scene.render.engine = "CYCLES"
    scene.cycles.samples = settings["samples"]
    scene.cycles.use_denoising = True
    scene.cycles.time_limit = 0
    scene.cycles.seed = 41
    r.use_border = r.use_crop_to_border = r.use_multiview = False
    r.pixel_aspect_x = r.pixel_aspect_y = 1
    r.image_settings.file_format = "PNG"
    r.image_settings.color_depth = "8"
    r.image_settings.color_mode = "RGBA" if r.film_transparent else "RGB"
    r.filepath = "//render.png"
    if hasattr(r, "compositor_device"):
        r.compositor_device = "CPU"
    backend, devices = cycles_device(scene, settings["device"])
    print(f"[MOLVIZ] Cycles device: {backend} ({', '.join(devices)})", flush=True)
    geometry = geometry_check(scene, points, settings["verify"])
    matrix = [list(row) for row in scene.camera.matrix_world]
    summary = dict(
        geometry=geometry, backend=backend, devices=devices, blender=bpy.app.version_string,
        samples=scene.cycles.samples, resolution=list(settings["resolution"]),
        source_sha256=payload["sha256"], source_points=len(points), camera_matrix=matrix,
        camera_locked=bool(settings["camera"]), lens=scene.camera.data.lens, camera_pose=perspective_pose(scene),
        materials=[m.name[:70] for m in list(bpy.data.materials)[:40]],
        lights=[o.name[:70] for o in scene.objects if o.type == "LIGHT"][:24],
    )
    save()
    bpy.ops.render.render(write_still=True)
    (OUTPUT / "scene.json").write_text(json.dumps(summary, allow_nan=False))


def save():
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT / "scene.blend"), compress=False)


def main():
    if bpy.app.version[:2] != (5, 3):
        raise ValueError("Choose Blender 5.3 in Workspace settings.")
    if sys.argv[-2] == "probe":
        backend, _ = cycles_device(bpy.context.scene, sys.argv[-1])
        print(f"AI_DEVICE: {backend}", flush=True)
        return
    build = sys.argv[-1] == "build"
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (512 * 1024**2,) * 2)
    settings = json.loads(Path("/settings.json").read_bytes())
    if build:
        cpu = min(300, max(1, int(settings.get("build_cpu", 120))))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 5))
        print(f"[MOLVIZ] Scene construction limit: {cpu} CPU seconds", flush=True)
        resource.setrlimit(resource.RLIMIT_AS, (12 * 1024**3,) * 2)
    payload = json.loads(Path("/data.json").read_bytes())
    atoms = tuple(Atom(*a[:-1], Vector(a[-1])) for a in payload["atoms"])
    points = ([a.xyz.copy() for a in atoms] if atoms else
              [Vector(co) for co in payload["density"]["vertices"]])
    scene = init_scene(points, payload, settings)
    if build:
        edit(scene, payload, atoms, points, settings)
    integrity(scene, points, payload["sha256"])
    if build:
        save()
    else:
        render(scene, settings, payload, points)


try:
    main()
except BaseException as exc:
    trace = traceback.extract_tb(exc.__traceback__)
    number = next((row.lineno for row in reversed(trace) if row.filename == "program.py"), None)
    where = f" on line {number}" if number else ""
    print(f"AI_ERROR: {type(exc).__name__}{where}. {str(exc).splitlines()[0][:360] if str(exc) else 'Worker failed.'}",
          flush=True)
    os._exit(1)
sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
