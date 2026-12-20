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
from mathutils import Matrix, Vector

sys.path.insert(0, "/")
from functools import partial
from devices import cycles_device
from audit import geometry_check
from cutaway import reveal_hetero, section
from parts import scene_parts
from picking import pick, recolor, recolor_parts
from ribbons import ribbons
from look import contour_mesh, atom_geometry, studio_lighting, studio_material, studio_background, linear_color
from framing import broadside_pose, fit_distance, fit_meshes
from bases import nucleotide_plates
from policy import STEP, execute_code
from primitives import add_bonds, add_spheres, add_surface, add_uv_sphere, mesh_for_modifier

SOURCE = "MOLVIZ · Source coordinates"
INPUT = Path("/input.blend")
OUTPUT = Path("/result")
Atom = namedtuple("Atom", "serial name resname chain seq insertion segment hetero element xyz")


def camera_matrix(spec, distance):
    view = spec.get("view", {})
    direction = Vector(spec.get("direction", (0.3, -1, .3))).normalized()
    up = Vector(view.get("up", (0, 0, 1)))
    right = up.cross(direction).normalized()
    rotation = Matrix((right, direction.cross(right), direction)).transposed()
    eye = Vector(view.get("target", (0, 0, 0))) + direction * distance
    return Matrix.Translation(eye) @ rotation.to_4x4()


def setup_camera(scene, spec, radius, aspect):
    camera = scene.camera
    if not camera or camera.type != "CAMERA" or camera.constraints or camera.parent or camera.animation_data:
        camera = bpy.data.objects.new("Studio camera", bpy.data.cameras.new("Studio lens"))
        scene.collection.objects.link(camera)
        scene.camera = camera
    lens = spec.get("lens", 52)
    distance = spec.get("view", {}).get("distance", 1.12 * radius * lens / 18 * max(1, aspect))
    camera.matrix_world = camera_matrix(spec, distance)
    camera["molviz_focus"] = distance
    data = camera.data
    data.animation_data_clear()
    data.type, data.lens = "PERSP", lens
    data.sensor_fit, data.sensor_width = "HORIZONTAL", 36
    data.shift_x = data.shift_y = 0
    data.clip_start, data.clip_end = 0.01, max(1000, distance + 10 * radius)
    return camera


def check_locked_camera(scene, spec):
    if not spec:
        return
    camera = scene.camera
    data = camera.data
    expected = camera_matrix(spec, spec["view"]["distance"])
    if (data.type != "PERSP" or data.sensor_fit != "HORIZONTAL" or data.sensor_width != 36
            or data.shift_x or data.shift_y or not math.isclose(data.lens, spec["lens"], rel_tol=1e-6)
            or any(not math.isclose(a, b, abs_tol=1e-5, rel_tol=1e-5)
                   for actual, target in zip(camera.matrix_world, expected) for a, b in zip(actual, target))):
        raise ValueError("The scene changed the locked 3D camera. Keep the user's view and lens fixed.")


def connection_table(payload):
    """Map explicit CTfile IDs to Blender indices without reordering the atom table."""
    ids = [row[0] for row in payload["atoms"]]
    index = {i: n for n, i in enumerate(ids)}
    edges = [(index[i], index[j]) for i, j in payload["bonds"]]
    chemistry = payload["chemistry"]
    return edges, {"atom_id": ("POINT", ids), "formal_charge": ("POINT", chemistry.get("formal_charges", [])),
                   "bond_type": ("EDGE", chemistry["bond_orders"])}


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
        edges, attributes = connection_table(payload) if payload.get("chemistry") else ([], {})
        mesh.from_pydata(points, edges, [])
        for name, (domain, values) in attributes.items():
            if values:
                mesh.attributes.new(name, "INT", domain).data.foreach_set("value", values)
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
    base_geometry = partial(nucleotide_plates, atoms)
    waters = tuple(a for a in atoms if a.hetero and a.resname in {"HOH", "DOD", "WAT"})
    water_ids = {a.serial for a in waters}
    atoms = tuple(a for a in atoms if a.serial not in water_ids)
    ligands = [a for a in atoms if a.hetero]
    modified_ids = set(payload.get("modified_serials", ()))
    modified = tuple(a for a in atoms if a.serial in modified_ids)
    traced = {payload["atoms"][i][0] for _, ids in payload["traces"] for i in ids}
    orphan_anchors = tuple(a for a in atoms if not a.hetero and a.name in ("CA", "C4'", "C4*")
                           and a.serial not in traced)
    source_orders = payload.get("chemistry", {}).get("bond_orders", ())
    charges = tuple(payload.get("chemistry", {}).get("formal_charges", ()))
    bonds = [(i, j) for i, j in payload["bonds"] if i not in water_ids and j not in water_ids]
    orders = tuple(order for (i, j), order in zip(payload["bonds"], source_orders)
                   if i not in water_ids and j not in water_ids)
    by_serial = {a.serial: a for a in atoms}
    bond_pairs = [(by_serial[i].xyz, by_serial[j].xyz) for i, j in bonds if i in by_serial and j in by_serial]
    width, height = settings["resolution"]
    subject = [a.xyz for a in atoms] or points
    archive = scene.objects.get(SOURCE)

    def remove_scene_object(obj, *args, **kwargs):
        if obj != archive:
            bpy.data.objects.remove(obj, *args, **kwargs)

    def frame_view(name="overall"):
        if settings["camera"]:
            return scene.camera
        from views import LABELS, suggestions

        if name not in LABELS:
            raise ValueError("Choose an available framing suggestion.")
        requested = settings.get("output_size", settings["resolution"])
        framing = settings.get("framing")
        choices = payload.get("views")
        if not choices or requested != payload.get("resolution") or framing != payload.get("framing"):
            choices = suggestions(atoms, points, requested[0] / requested[1], framing)
        # A reusable design can move to structures without a site or a second chain.
        pose = choices.get(name, choices["overall"])
        setup_camera(scene, pose, payload["radius"], width / height)
        scene["molviz_view"] = name if name in choices else "overall"
        bpy.context.view_layer.update()
        return scene.camera

    def frame_geometry(objects=None, fill=.86):
        if not settings["camera"]:
            bpy.context.view_layer.update()
            rotation = scene.camera.matrix_world.to_quaternion().to_matrix()
            w, h = settings.get("output_size", settings["resolution"])
            pose = fit_meshes(scene.objects if objects is None else objects, rotation,
                              scene.camera.data.lens, w / h, fill)
            setup_camera(scene, pose, payload["radius"], w / h)
            bpy.context.view_layer.update()
        return scene.camera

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
            modified_atoms=modified, orphan_anchors=orphan_anchors,
            bond_orders=orders, formal_charges=charges,
            atoms=atoms, traces=traces, ligands=ligands, waters=waters, bonds=bonds, bond_pairs=bond_pairs,
            add_spheres=add_spheres, add_bonds=add_bonds, add_surface=add_surface, add_uv_sphere=add_uv_sphere,
            mesh_for_modifier=mesh_for_modifier, remove_scene_object=remove_scene_object,
            recolor=recolor, scene_parts=scene_parts, recolor_parts=recolor_parts,
            add_ribbon=partial(ribbons, payload, points), add_bases=base_geometry,
            frame_geometry=frame_geometry,
            add_section=section,
            add_ligand=partial(atom_geometry, ligands, bonds, orders=orders),
            add_atom_model=partial(atom_geometry, atoms, bonds, orders=orders, display="sticks", hetero=False),
            reveal_hetero=partial(reveal_hetero, ligands),
            add_contour=partial(contour_mesh, payload.get("density")),
            studio_material=studio_material, studio_lighting=studio_lighting, linear_color=linear_color,
            studio_background=studio_background,
            density=payload.get("density"), locked=bool(settings["camera"]),
            frame_broadside=frame_broadside, frame_subject=frame_subject, frame_view=frame_view,
            chain_ids=tuple(dict.fromkeys(a.chain for a in atoms if not a.hetero)),
            secondary=payload.get("secondary", []),
        )
        execute_code(code, variables)
        bpy.context.view_layer.update()
        if settings["camera"]:
            setup_camera(scene, settings["camera"], payload["radius"],
                         settings["resolution"][0] / settings["resolution"][1])
            bpy.context.view_layer.update()


def integrity(scene, points, payload):
    digest = payload["sha256"]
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
    if payload.get("chemistry"):
        edges, attributes = connection_table(payload)
        mesh = archive.data
        if len(mesh.edges) != len(edges) or any(set(e.vertices) != set(ids) for e, ids in zip(mesh.edges, edges)):
            raise ValueError("Preserve the original molecule bonds.")
        for name, (domain, values) in attributes.items():
            attr = mesh.attributes.get(name)
            if values and (not attr or attr.domain != domain or attr.data_type != "INT"
                           or [v.value for v in attr.data] != values):
                raise ValueError("Preserve the original molecule attributes.")
    if not scene.camera or scene.camera.type != "CAMERA":
        raise ValueError("The scene needs an active camera.")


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


def render(scene, settings, payload, points, atoms):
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
    check_locked_camera(scene, settings["camera"])
    if "border" in settings:
        x, y, w, h = settings["border"]
        width, height = settings["resolution"]
        r.use_border = r.use_crop_to_border = True
        # Cycles uses integer pixel edges measured from the lower left.
        r.border_min_x, r.border_max_x = x / width, (x + w) / width
        r.border_min_y, r.border_max_y = (height - y - h) / height, (height - y) / height
        r.filepath = "/result/detail.png"
        bpy.ops.render.render(write_still=True)
        check_locked_camera(scene, settings["camera"])
        return
    geometry = geometry_check(scene, payload, atoms, points, settings["verify"])
    matrix = [list(row) for row in scene.camera.matrix_world]
    summary = dict(
        geometry=geometry, backend=backend, devices=devices, blender=bpy.app.version_string,
        samples=scene.cycles.samples, resolution=list(settings["resolution"]),
        source_sha256=payload["sha256"], source_points=len(points), camera_matrix=matrix,
        camera_locked=bool(settings["camera"]), lens=scene.camera.data.lens,
        # A camera matrix alone cannot recover a user's off-center orbit pivot.
        camera_pose=settings["camera"] or perspective_pose(scene),
        illustrated_edges=any(m.users and m.get("molviz_ink") for m in bpy.data.materials),
        materials=[m.name[:70] for m in list(bpy.data.materials)[:40]],
        lights=[o.name[:70] for o in scene.objects if o.type == "LIGHT"][:24],
    )
    save()
    bpy.ops.render.render(write_still=True)
    check_locked_camera(scene, settings["camera"])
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
    integrity(scene, points, payload)
    if sys.argv[-1] == "pick":
        check_locked_camera(scene, settings["camera"])
        result = pick(scene, atoms, settings["point"])
        (OUTPUT / "pick.json").write_text(json.dumps(result, allow_nan=False))
    elif build:
        check_locked_camera(scene, settings["camera"])
        save()
    else:
        render(scene, settings, payload, points, atoms)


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
