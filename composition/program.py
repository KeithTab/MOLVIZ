"""Export a readable standalone program assembled from trusted compiler functions."""

from hashlib import sha256
import inspect
import json
from pprint import pformat

if __package__.startswith("molviz."):
    from ..geometry import backbone_mesh, backbone_rings, reference
else:
    from geometry import backbone_mesh, backbone_rings, reference

from . import geometry
from .contract import graph_order
from .geometry import LayerMesh, shape_mesh
from .shader import apply_shader, rgba, shader_specs


def rebuild_layers(scene, layers, sources):
    """Rebuild the optional layer meshes on the original selected points."""
    import bpy

    pending = []
    for name, shape in layers.items():
        obj = scene.objects[name]
        source = obj["molviz_points"]
        if obj.get("role") != "molecular_layer" or sha256(source.encode()).hexdigest() != sources[name]:
            raise ValueError(f"{name}: expected the original molecular anchors.")
        layer = LayerMesh(anchors=json.loads(source))
        shape_mesh(layer, shape)
        if not layer.faces:
            raise ValueError(f"{name}: no visible geometry at this setting.")
        pending.append((obj, layer))
    for obj, layer in pending:
        previous = obj.data
        mesh = bpy.data.meshes.new(previous.name + " edit")
        mesh.from_pydata(layer.vertices, [], layer.faces)
        if mesh.validate():
            bpy.data.meshes.remove(mesh)
            raise ValueError(f"Invalid layer geometry for {obj.name}.")
        mesh.materials.append(previous.materials[0])
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        mesh.update()
        obj.data = mesh
        if not previous.users:
            name = previous.name
            bpy.data.meshes.remove(previous)
            mesh.name = name


def definitions(layers):
    """Share the very same numerical and shader operations with Blender's Text Editor."""
    functions = [rgba, shader_specs, apply_shader]
    extra = ""
    if layers:
        functions.extend([
            reference.add, reference.sub, reference.scale, reference.dot, reference.cross, reference.unit,
            reference.catmull_rom, reference.helix_runs, reference.sweep, backbone_rings, backbone_mesh,
            geometry.LayerMesh, geometry.circle, geometry.profile_sweep,
            geometry.sweep_paths, geometry.atom_glyphs, geometry.distance_guides,
        ])
        if any(layer["kind"] == "envelope" for layer in layers.values()):
            functions.extend([reference.contour_cells, reference.Field, reference.crossing_cells, reference.envelope])
            extra = f"CELL_CORNERS = {reference.CELL_CORNERS!r}\n\n"
        functions.extend([geometry.shape_mesh, rebuild_layers])
    return extra + "\n\n".join(inspect.getsource(f) for f in functions)


def program(design, assignments, lights, signature, layers, sources):
    """Only validated literals, scene identifiers and trusted definitions enter the script."""
    graphs = {g["id"]: graph_order(g) for g in design["materials"]
              if g["id"] in assignments.values()}
    return f'''"""MOLVIZ Studio • design program for the accompanying scene.blend.

Open scene.blend, review this text in Blender and choose Run Script to reapply
the design. Edit LAYERS, GRAPHS or LIGHTS below. The base structure, selected
points, camera and files are left alone. For a new selection use recipe.json.
"""

import bpy
from dataclasses import dataclass, field
from hashlib import sha256
from itertools import groupby, product
import json
import math

SIGNATURE = {signature!r}
LAYERS = {pformat(layers, sort_dicts=False, width=96)}
SOURCES = {pformat(sources, width=96)}
GRAPHS = {pformat(graphs, sort_dicts=False, width=96)}
ASSIGNMENTS = {pformat(assignments, width=96)}
LIGHTS = {pformat(lights, width=96)}


{definitions(layers)}

def restyle():
    scene = bpy.context.scene
    if scene.get("molviz_design") != SIGNATURE:
        raise ValueError("Open the matching MOLVIZ scene first.")
    {"rebuild_layers(scene, LAYERS, SOURCES)" if layers else "# No extra coordinate layers in this scene."}
    for name, graph in ASSIGNMENTS.items():
        apply_shader(bpy.data.materials[name], graph, GRAPHS[graph])
    for name, settings in LIGHTS.items():
        lamp = scene.objects[name]
        lamp.location = settings["location"]
        lamp.rotation_euler = settings["rotation"]
        lamp.data.energy = settings["energy"]
        lamp.data.color = settings["color"]
        if lamp.data.type == "AREA":
            lamp.data.size = settings["size"]
    bpy.context.view_layer.update()


if __name__ == "__main__":
    restyle()
'''


def export_program(out, scene, recipe, assignments, input_hash):
    import bpy

    lights = {
        o.name: dict(location=list(o.location), rotation=list(o.rotation_euler),
                     energy=o.data.energy, color=list(o.data.color), size=getattr(o.data, "size", None))
        for o in scene.objects if o.type == "LIGHT"
    }
    shapes = {layer["id"]: geometry.shape_settings(layer, recipe["represent"])
              for layer in recipe["design"]["layers"]}
    layers, sources = {}, {}
    for obj in scene.objects:
        if obj.get("role") == "molecular_layer":
            layers[obj.name] = shapes[obj["layer_id"]]
            sources[obj.name] = sha256(obj["molviz_points"].encode()).hexdigest()
    fingerprint = json.dumps([recipe, input_hash], sort_keys=True, allow_nan=False).encode()
    scene["molviz_design"] = sha256(fingerprint).hexdigest()
    text = program(recipe["design"], assignments, lights, scene["molviz_design"], layers, sources)
    script = bpy.data.texts.new("design.py")
    script.use_module = False
    script.write(text)
    payload = text.encode("utf8")
    (out / "design.py").write_bytes(payload)
    return dict(filename="design.py", sha256=sha256(payload).hexdigest(), auto_run=False)
