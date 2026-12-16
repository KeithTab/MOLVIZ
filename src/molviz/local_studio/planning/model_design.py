"""Reconcile model-proposed visual fields between schema and semantic checks."""

from copy import deepcopy

from molviz.local_studio.composition.contract import PORTS, graph_order, index_by_id, material_graph

from .style import subject_graph


def _repair(graph):
    nodes = index_by_id(graph["nodes"], "material node")
    # A mix with identical inputs has the same result at every factor. Bypass
    # it before checking the type of a redundant (often miswired) factor.
    for node in graph["nodes"]:
        if node["op"] not in ("mix", "mix_shader") or node["a"] != node["b"]:
            continue
        for other in graph["nodes"]:
            for port in PORTS[other["op"]][1]:
                if other[port] == node["id"]:
                    other[port] = node["a"]
        if graph["output"] == node["id"]:
            graph["output"] = node["a"]

    factors = [key for key, node in nodes.items() if PORTS[node["op"]][0] == "factor"]
    if len(factors) == 1:
        for node in graph["nodes"]:
            if "factor" in PORTS[node["op"]][1]:
                node["factor"] = factors[0]

    active = {node["id"] for node in graph_order(graph, require_all=False)}
    graph["nodes"] = [node for node in graph["nodes"] if node["id"] in active]
    graph_order(graph)


def _materials(proposed, previous, report):
    known = {graph["id"]: graph for graph in previous}
    for i, graph in enumerate(proposed):
        try:
            graph_order(graph)
            continue
        except ValueError:
            pass
        name = graph["id"]
        try:
            _repair(graph)
        except ValueError as error:
            # Never guess between ambiguous inputs or pass a cycle to Blender.
            if name in known:
                proposed[i] = deepcopy(known[name])
                action = "kept the previous material"
            else:
                proposed[i] = material_graph(name)
                action = "used the source colors with a basic finish"
            report(f"Rejected invalid material {name} and {action}. {error}")
        else:
            report(f"Repaired material {name} by simplifying links or removing unused nodes.")


def reconcile(result, original, changes, report):
    """Operate on a draft copy only. The caller fully validates the result afterwards."""
    design, previous = result["design"], original["design"]
    if "design.materials" in changes:
        _materials(design["materials"], previous["materials"], report)
    if "design.layers" in changes and design["layers"]:
        valid = []
        for layer in design["layers"]:
            if layer["selection"]["scope"] == "ligand" and layer["kind"] in (
                "trace", "ribbon", "profile", "distances",
            ):
                report(f"Skipped layer {layer['id']}. A {layer['kind']} needs a protein selection.")
                continue
            valid.append(layer)
        design["layers"] = valid or deepcopy(previous["layers"])

    rep = result["represent"]
    color = rep["color"]
    scheme = color["scheme"]
    if "distance_step" in color:
        if rep["style"] != "surface" or scheme != "site_distance":
            rep["style"], color["scheme"] = "surface", "site_distance"
            report("Kept the original site-distance surface and its anchor.")
    elif rep["style"] == "surface" and scheme != "element":
        # Element groups preserve the atom model. A constant shader color can
        # carry a uniform tint, just as in reference transfer onto a surface.
        color["scheme"] = "element"
        graph = subject_graph(design)
        if graph and scheme == "uniform":
            for node in graph["nodes"]:
                if node["op"] == "source":
                    node.update(op="color", color=color["palette"][0])
        report("Used element grouping and the subject material for the molecular surface.")
    elif rep["style"] != "surface" and scheme in ("element", "site_distance"):
        color["scheme"] = "uniform"
        report("Used uniform coloring for a representation without surface groups.")
