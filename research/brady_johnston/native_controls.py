"""Evaluate Brady Johnston's public v0.13 node groups inside Blender, without addon installation."""

import hashlib
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from molviz.paths import STRUCTURES
from molviz.structures import load_structure

DIGEST = "a9fbe11028a4f0a4fec689fd2eaead50d8bb2b9fd811a44e1f72511f70ad5868"


def mesh_object(name, coords, collection):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(coords, [], [])
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


class Graph:
    def __init__(self, name, coords=()):
        self.obj = mesh_object(name, coords, bpy.context.scene.collection)
        self.tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
        for direction in ("INPUT", "OUTPUT"):
            self.tree.interface.new_socket(
                name="Geometry", in_out=direction, socket_type="NodeSocketGeometry"
            )
        self.output = self.tree.nodes.new("NodeGroupOutput").inputs[0]
        self.input = self.tree.nodes.new("NodeGroupInput").outputs[0]
        self.obj.modifiers.new(name, "NODES").node_group = self.tree

    def node(self, kind):
        return self.tree.nodes.new(kind)

    def group(self, name):
        node = self.node("GeometryNodeGroup")
        node.node_tree = bpy.data.node_groups[name]
        return node

    def connect(self, output, input_socket):
        self.tree.links.new(output, input_socket)

    def positions(self):
        bpy.context.view_layer.update()
        obj = self.obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = obj.to_mesh()
        try:
            return np.array([tuple(v.co) for v in mesh.vertices])
        finally:
            obj.to_mesh_clear()


def duplex():
    graph = Graph("Duplex proof")
    line = graph.node("GeometryNodeCurvePrimitiveLine")
    line.inputs["End"].default_value = (0, 0, 3)
    helix = graph.group("MOL_DNA_helix_DS")
    graph.connect(line.outputs[0], helix.inputs["DNA Curve"])
    wire = graph.node("GeometryNodeCurveToMesh")
    graph.connect(wire.outputs[0], graph.output)
    graph.connect(helix.outputs["Curve_1"], wire.inputs["Curve"])
    first = graph.positions()
    graph.connect(helix.outputs["Curve_2"], wire.inputs["Curve"])
    second = graph.positions()
    helix.inputs["Unwind"].default_value = 0.5
    control = graph.positions()
    assert len(first) == len(second) == len(control) and len(first) > 4
    separation = np.linalg.norm(first - second, axis=1).mean()
    delta = np.linalg.norm(second - control, axis=1).max()
    assert separation > 0.001 and delta > 0.001
    return dict(
        points_per_strand=len(first),
        mean_strand_separation_blender_units=separation,
        maximum_displacement_at_half_unwind=delta,
    )


def native_width_images(graph, width_socket):
    """Render the original lipid graph at two widths with the same camera and lighting."""
    from molviz.evaluation.compare import pixels

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 8
    scene.cycles.seed = 41
    scene.render.film_transparent = True
    scene.render.resolution_x, scene.render.resolution_y = 240, 180
    scene.render.resolution_percentage = 100
    for obj in scene.objects:
        obj.hide_render = obj != graph.obj
    bpy.ops.object.camera_add(location=(9, -12, 6))
    camera = bpy.context.object
    camera.rotation_euler = (-camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type, camera.data.ortho_scale = "ORTHO", 15
    scene.camera = camera
    bpy.ops.object.light_add(type="AREA", location=(3, -6, 9))
    light = bpy.context.object
    light.rotation_euler = (-light.location).to_track_quat("-Z", "Y").to_euler()
    light.data.energy, light.data.size = 1500, 6
    original = width_socket.default_value
    with TemporaryDirectory() as folder:
        images = []
        for factor in (1, 2):
            width_socket.default_value = original * factor
            path = Path(folder) / f"leaflets-{factor}.png"
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            images.append(pixels(path))
        changed = int((np.abs(images[1][:, :, 3] - images[0][:, :, 3]) > 0.15).sum())
    width_socket.default_value = original
    assert changed > 100
    return changed


def membrane():
    graph = Graph("Lipid proof")
    grid = graph.node("GeometryNodeMeshGrid")
    for axis in ("X", "Y"):
        grid.inputs["Size " + axis].default_value = 6
    lipids = graph.group("MOL_memb_prim_lipids")
    bilayer = graph.group("MOL_memb_bilayer")
    graph.connect(grid.outputs[0], bilayer.inputs["Membrane"])
    graph.connect(lipids.outputs[0], bilayer.inputs["Lipids"])
    real = graph.node("GeometryNodeRealizeInstances")
    graph.connect(bilayer.outputs[0], real.inputs[0])
    graph.connect(real.outputs[0], graph.output)
    full = graph.positions()
    bilayer.inputs["Width"].default_value *= 2
    wider = graph.positions()
    assert len(full) == len(wider) and len(full) > 0
    spans = [np.ptp(p[:, 2]) for p in (full, wider)]
    assert spans[1] > spans[0] + 0.01
    bilayer.inputs["Width"].default_value /= 2
    return dict(
        vertices=len(full),
        original_and_double_width_z_span=spans,
        silhouette_pixels_changed=native_width_images(graph, bilayer.inputs["Width"]),
    )


def trajectory():
    models = []
    options = dict(source="pdb", chain="A", altloc="A")
    for model in (1, 2):
        s = load_structure(STRUCTURES / "1D3Z.pdb", dict(options, model=model))
        models.append(np.array([a.xyz for a in s.residues.values()]) + s.center)
    graph = Graph("Frame proof", models[0].tolist())
    collection = bpy.data.collections.new("Frame inputs")
    for i, xyz in enumerate(models):
        mesh_object(f"Frame {i}", xyz.tolist(), collection)
    anim = graph.group("MOL_animate_frames")
    graph.connect(graph.input, anim.inputs["Atoms"])
    anim.inputs["Frames Collection"].default_value = collection
    anim.inputs["Wrap Frames"].default_value = False
    graph.connect(anim.outputs["Atoms"], graph.output)
    errors = []
    for t in (0.0, 0.5, 0.99):
        anim.inputs["Animate 0...1"].default_value = t
        measured = graph.positions()
        errors.append(
            float(np.max(np.abs(measured - ((1 - t) * models[0] + t * models[1]))))
        )
    assert max(errors) < 0.002, errors
    return dict(
        ca_per_frame=len(models[0]),
        frame_parameters=[0, 0.5, 0.99],
        interpolation_errors_angstrom=errors,
    )


def assembly():
    # Reconstruct the peptide assembly from the deposited BIOMT operators.
    path = STRUCTURES / "5WKD.pdb"
    rows = {}
    for line in path.read_text().splitlines():
        match = re.match(r"REMARK 350\s+BIOMT([123])\s+(\d+)\s+(.+)", line)
        if match:
            rows.setdefault(int(match[2]), {})[int(match[1])] = list(
                map(float, match[3].split())
            )
    s = load_structure(path, dict(source="pdb", model=1, chain="A", altloc="A"))
    points = [Vector(a.xyz) + Vector(s.center) for a in s.residues.values()]
    obj = mesh_object("Assembly unit", points, bpy.context.scene.collection)
    copies = []
    for key, op in sorted(rows.items()):
        inst = obj.copy()
        bpy.context.scene.collection.objects.link(inst)
        inst.matrix_world = Matrix([op[1], op[2], op[3], [0, 0, 0, 1]])
        copies.append(inst)
    bpy.context.view_layer.update()
    centers = [(o.matrix_world @ points[0]).y for o in copies]
    assert len(set(round(y, 3) for y in centers)) == len(rows) and len(rows) > 1
    return dict(
        operators=len(copies),
        unique_ca_sites=len(points) * len(rows),
        source="5WKD chain A",
    )


path = Path(sys.argv[-1])
assert hashlib.sha256(path.read_bytes()).hexdigest() == DIGEST
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(str(path), link=False) as (source, dest):
    dest.node_groups = [
        "MOL_DNA_helix_DS",
        "MOL_memb_bilayer",
        "MOL_memb_prim_lipids",
        "MOL_animate_frames",
    ]
result = {}
for case in (duplex, membrane, trajectory, assembly):
    result[case.__name__] = case()
    print(case.__name__, result[case.__name__], flush=True)
print(json.dumps(result, indent=2))
