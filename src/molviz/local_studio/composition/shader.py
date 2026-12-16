"""Translate typed shader nodes into a fixed set of editable Blender operations."""

from math import isclose


def rgba(code):
    def linear(x):
        c = x / 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4

    return (*map(linear, bytes.fromhex(code[1:])), 1.0)


def shader_specs(nodes, original):
    """Yield node definitions with literal inputs and links to earlier outputs."""
    for n in nodes:
        key, op = n["id"], n["op"]
        params, links, extras = {}, {}, {}
        if op in ("color", "source"):
            kind = "ShaderNodeRGB"
            extras["color"] = rgba(n["color"]) if op == "color" else original
        elif op == "facing":
            kind = "ShaderNodeLayerWeight"
            params["Blend"] = n["blend"]
            extras["output"] = "Facing"
        elif op == "noise":
            kind = "ShaderNodeTexNoise"
            params.update(Scale=n["scale"], Detail=n["detail"])
        elif op == "ramp":
            kind = "ShaderNodeValToRGB"
            links["Fac"] = n["factor"]
            extras["ramp"] = [rgba(n[k]) for k in ("low", "high")]
        elif op in ("mix", "mix_shader"):
            kind = "ShaderNodeMixRGB" if op == "mix" else "ShaderNodeMixShader"
            links = {0: n["factor"], 1: n["a"], 2: n["b"]}
        elif op == "principled":
            kind = "ShaderNodeBsdfPrincipled"
            links["Base Color"] = n["color"]
            params = {"Roughness": n["roughness"], "Metallic": n["metallic"],
                      "Coat Weight": n["coat"], "Alpha": n["opacity"]}
        elif op == "emission":
            kind = "ShaderNodeEmission"
            links["Color"] = n["color"]
            params["Strength"] = n["strength"]
        else:
            raise ValueError(f"Unsupported material operation {op}.")
        yield key, kind, params, links, extras
    yield "Material Output", "ShaderNodeOutputMaterial", {}, {"Surface": nodes[-1]["id"]}, {}


def apply_shader(mat, graph_id, nodes):
    """Build the material. Inputs are topologically ordered and type checked."""
    tree = mat.node_tree
    tree.nodes.clear()
    sockets, depth, rows = {}, {}, {}
    for key, kind, params, links, extra in shader_specs(nodes, tuple(mat.diffuse_color)):
        node = tree.nodes.new(kind)
        node.name = node.label = key
        column = max((depth[x] + 1 for x in links.values()), default=0)
        depth[key] = column
        node.location = (column * 340, -rows.get(column, 0))
        rows[column] = rows.get(column, 0) + (760 if kind == "ShaderNodeBsdfPrincipled" else 430)
        if "color" in extra:
            node.outputs[0].default_value = extra["color"]
        if "ramp" in extra:
            for point, color in zip(node.color_ramp.elements, extra["ramp"]):
                point.color = color
        for i, value in params.items():
            node.inputs[i].default_value = value
        for i, source in links.items():
            tree.links.new(sockets[source], node.inputs[i])
        if node.outputs:
            sockets[key] = node.outputs[extra.get("output", 0)]
    mat["molviz_graph"] = graph_id


def check_shader(mat, graph_id, nodes):
    """Check the compiled graph, including socket sources, after serialization."""
    def close(a, b):
        return isclose(a, b, rel_tol=1e-5, abs_tol=1e-6)

    def matches(values, expected):
        return len(values) == len(expected) and all(map(close, values, expected))

    tree = mat.node_tree
    if (mat.get("molviz_graph") != graph_id or not tree or
            len(tree.nodes) != len(nodes) + 1):
        raise ValueError(f"{mat.name}: unexpected material graph.")
    sockets = {}
    for key, kind, params, links, extra in shader_specs(nodes, tuple(mat.diffuse_color)):
        msg = f"{mat.name}: graph differs at {key}."
        node = tree.nodes.get(key)
        if not node or node.bl_idname != kind or node.mute:
            raise ValueError(msg)
        if "color" in extra and not matches(node.outputs[0].default_value, extra["color"]):
            raise ValueError(msg)
        if "ramp" in extra:
            points = node.color_ramp.elements
            if len(points) != 2 or any(not matches(p.color, c) or not close(p.position, i)
                                      for i, (p, c) in enumerate(zip(points, extra["ramp"]))):
                raise ValueError(msg)
        if sum(len(i.links) for i in node.inputs) != len(links):
            raise ValueError(msg)
        for i, source in links.items():
            edges = node.inputs[i].links
            if len(edges) != 1 or edges[0].from_socket != sockets[source]:
                raise ValueError(msg)
        if any(not close(node.inputs[i].default_value, v) for i, v in params.items()):
            raise ValueError(msg)
        if node.outputs:
            sockets[key] = node.outputs[extra.get("output", 0)]
