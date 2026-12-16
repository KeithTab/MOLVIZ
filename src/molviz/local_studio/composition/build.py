"""Scene assembly for v2. Blender imports stay on the rendering side."""

import json

from .contract import binding_slot, graph_order
from .geometry import layer_meshes
from .shader import apply_shader, check_shader


def targets(objects, design):
    layers = {layer["id"]: layer["material"] for layer in design["layers"]}
    for obj in objects:
        role = obj.get("role")
        graph = (layers.get(obj.get("layer_id")) if role == "molecular_layer"
                 else design["bindings"].get(binding_slot(role)))
        if graph:
            for mat in obj.data.materials:
                # The exposed cross-section is an annotation with its own color.
                if mat.name != "Section face":
                    yield mat, graph


def materials(objects, design, *, verify=False):
    graphs = {graph["id"]: graph_order(graph) for graph in design["materials"]}
    assigned = {}
    for mat, graph in targets(objects, design):
        if mat.name in assigned:
            if graph != assigned[mat.name]:
                raise ValueError(f"{mat.name}: conflicting material bindings.")
            continue
        (check_shader if verify else apply_shader)(mat, graph, graphs[graph])
        assigned[mat.name] = graph
    return assigned


def source_points(mesh):
    return json.dumps(mesh.anchors, separators=(",", ":"), allow_nan=False)


def build_design(objects, structure, recipe):
    from molviz.rendering.materials import material
    from molviz.rendering.representations import mesh_object

    design = recipe["design"]
    notes = []
    for layer, mesh in layer_meshes(structure, recipe, fit_envelopes=True):
        name = layer["id"]
        notes.extend(f"{name}: {note}" for note in mesh.notes)
        if not mesh.faces:
            continue
        mat = material(f"Layer · {name}", recipe["represent"]["color"]["palette"][0])
        obj = mesh_object(f"{name} · {layer['kind']}", mesh.vertices, mesh.faces,
                          "molecular_layer", [mat])
        obj["layer_id"] = name
        obj["source_serials"] = json.dumps(mesh.serials)
        obj["molviz_points"] = source_points(mesh)
        objects.append(obj)
    materials(objects, design)
    return notes


def validate_layers(objects, structure, recipe):
    """Reconstruct from the deposited selection. Reject hidden or substituted meshes."""
    from mathutils import Vector

    pending = {}
    for obj in objects:
        if obj.get("role") == "molecular_layer":
            key = obj.get("layer_id")
            if key in pending:
                raise ValueError(f"Duplicated layer {key}.")
            pending[key] = obj
    reports = {}
    for layer, mesh in layer_meshes(structure, recipe):
        key = layer["id"]
        reports[key] = mesh.report(layer)
        if not mesh.faces:
            continue
        obj = pending.pop(key, None)
        if (obj is None or len(obj.data.materials) != 1 or
                obj.get("source_serials") != json.dumps(mesh.serials) or
                obj.get("molviz_points") != source_points(mesh) or
                len(obj.data.vertices) != len(mesh.vertices) or
                len(obj.data.polygons) != len(mesh.faces) or
                any((obj.matrix_world @ v.co - Vector(xyz)).length > .001
                    for v, xyz in zip(obj.data.vertices, mesh.vertices)) or
                any(tuple(poly.vertices) != face for poly, face in zip(obj.data.polygons, mesh.faces))):
            raise ValueError(f"Layer {key} differs from its molecular selection.")
    if pending:
        raise ValueError("Unexpected molecular layer geometry.")
    return reports
