"""Fast material approximations and source-aligned overlays for the interactive guide."""

from copy import deepcopy
import numpy as np

from molviz.local_studio.composition.contract import graph_order
from molviz.local_studio.composition.geometry import layer_meshes

from .molecule import mesh_arrays, triangles


def finish(graph, original):
    """Estimate a middle-facing swatch. Blender evaluates the actual shader DAG."""
    def rgb(hex_code):
        return np.array(list(bytes.fromhex(hex_code[1:])), dtype=float)

    if not graph:
        return tuple(rgb(original)), 1., .36
    values = {}
    for n in graph_order(graph):
        op = n["op"]
        if op == "source":
            value = rgb(original)
        elif op == "color":
            value = rgb(n["color"])
        elif op in ("noise", "facing"):
            value = .5 if op == "noise" else .19
        elif op == "ramp":
            value = rgb(n["low"]) + (rgb(n["high"]) - rgb(n["low"])) * values[n["factor"]]
        elif op in ("mix", "mix_shader"):
            a, b = values[n["a"]], values[n["b"]]
            value = a + (b - a) * values[n["factor"]]
        else:
            value = np.array([*values[n["color"]], n.get("opacity", 1), n.get("roughness", .3)])
        values[n["id"]] = value
    result = values[graph["output"]]
    return tuple(result[:3]), float(result[3]), float(result[4])


def design_guide(mol, recipe, notes):
    """Return (mesh, opacity, roughness) batches and keep a bounded IPC payload."""
    rep, design = recipe["represent"], recipe["design"]
    graphs = {g["id"]: g for g in design["materials"]}
    subject = graphs.get(design["bindings"].get("subject"))
    ligand = graphs.get(design["bindings"].get("ligand"))
    colors = rep["color"]["palette"]
    palette = [finish(subject, c)[0] for c in colors]
    _, opacity, roughness = finish(subject, colors[0])
    tint = finish(ligand, "#E9B466")[0] if ligand and not any(
        n["op"] == "source" for n in ligand["nodes"]) else None
    batches = [(mol.guide(rep, palette, tint), opacity, roughness)]
    guide = deepcopy(recipe)
    # Preserve physical locations and selections while reducing triangulation in the viewport.
    guide["represent"]["subdiv"] = min(rep["subdiv"], 3)
    for layer in guide["design"]["layers"]:
        if layer["kind"] == "envelope":
            layer["spacing"] = max(1.5, layer["spacing"])
    remaining = 150_000
    for layer, mesh in layer_meshes(mol.structure, guide, fit_envelopes=True):
        if not mesh.faces:
            notes.extend(f"{layer['id']}: {note}" for note in mesh.notes)
            continue
        notes.extend(f"{layer['id']}: {note}" for note in mesh.notes if note.startswith("Adjusted"))
        if len(mesh.vertices) > remaining:
            notes.append(f"{layer['id']} exceeds the guide budget. It will appear in Blender.")
            continue
        color, opacity, roughness = finish(graphs[layer["material"]], colors[0])
        array = mesh_arrays(mesh.vertices, triangles(mesh.faces),
                            np.broadcast_to(color, (len(mesh.vertices), 3)))
        batches.append((array, opacity, roughness))
        remaining -= len(mesh.vertices)
    return batches
