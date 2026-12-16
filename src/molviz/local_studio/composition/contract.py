"""Pure recipe transformations and type checking for the scene compiler."""

from copy import deepcopy

# Shader operations expose named inputs. Graph identifiers never become bpy names
# to look up, Python symbols to evaluate, file paths or arbitrary socket names.
PORTS = {
    "source": ("color", {}),
    "color": ("color", {}),
    "noise": ("factor", {}),
    "facing": ("factor", {}),
    "ramp": ("color", {"factor": "factor"}),
    "mix": ("color", {"a": "color", "b": "color", "factor": "factor"}),
    "principled": ("shader", {"color": "color"}),
    "emission": ("shader", {"color": "color"}),
    "mix_shader": ("shader", {"a": "shader", "b": "shader", "factor": "factor"}),
}
PRIMARY_ROLES = {"cartoon", "ribbon", "surface", "density"}
DETAIL_ROLES = {"selection_detail", "model_trace", "schematic_lipid", "dna_detail"}


def binding_slot(role):
    if role in PRIMARY_ROLES:
        return "subject"
    if role == "ball_stick":
        return "ligand"
    if role in DETAIL_ROLES:
        return "details"
    return None


def index_by_id(items, label):
    result = {item["id"]: item for item in items}
    if len(result) != len(items):
        raise ValueError(f"Use unique {label} IDs.")
    return result


def graph_order(graph, *, require_all=True):
    """Link by type and return a deterministic topological order."""
    label = graph["id"]
    nodes = index_by_id(graph["nodes"], f"{label} node")
    active, done, order = set(), set(), []

    def visit(key, expected):
        if key in active:
            raise ValueError(f"{label}: cycle through {key}.")
        if key not in nodes:
            raise ValueError(f"{label}: missing node {key}.")
        node = nodes[key]
        kind, ports = PORTS[node["op"]]
        if kind != expected:
            raise ValueError(f"{label}.{key}: expected {expected}, got {kind}.")
        if key in done:
            return
        active.add(key)
        for port, required in ports.items():
            visit(node[port], required)
        active.remove(key)
        done.add(key)
        order.append(node)

    visit(graph["output"], "shader")
    if require_all and set(nodes) - done:
        raise ValueError(f"{label}: disconnected nodes {sorted(set(nodes) - done)}.")
    return order


def validate_design(recipe):
    design = recipe["design"]
    materials = index_by_id(design["materials"], "material")
    index_by_id(design["layers"], "layer")
    for graph in materials.values():
        graph_order(graph)
    bindings = set(design["bindings"].values())
    if design["layers"]:
        if recipe["data"]["source"] == "map":
            raise ValueError("Coordinate layers require a PDB or mmCIF structure.")
        if "molecular_layer" not in recipe["constraints"]["allowed_objects"]:
            raise ValueError("Allow molecular_layer in constraints before adding layers.")
    for layer in design["layers"]:
        bindings.add(layer["material"])
        sel = layer["selection"]
        if ("radius" in sel) != (sel["scope"] == "site"):
            raise ValueError("Only a site selection requires radius in angstroms.")
        if sel.get("start", -2147483648) > sel.get("end", 2147483647):
            raise ValueError("Layer residue start must not exceed end.")
        if layer["kind"] in ("trace", "ribbon", "profile", "distances") and sel["scope"] == "ligand":
            raise ValueError("Select protein residues for traces, ribbons and distance guides.")
        if layer["kind"] == "profile":
            # Every other point and the molecular axis must be strictly left
            # of each edge. This rejects intersections and degenerate caps.
            section = layer["section"]
            for i, (x, y) in enumerate(section):
                j = (i + 1) % len(section)
                u, v = section[j]
                if x * v - y * u < .001 or any(
                    (u - x) * (b - y) - (v - y) * (a - x) <= 1e-6
                    for h, (a, b) in enumerate(section) if h not in (i, j)
                ):
                    raise ValueError("Use a convex counterclockwise section enclosing the backbone axis.")
    missing = bindings - set(materials)
    if missing:
        raise ValueError(f"Unknown material binding {sorted(missing)}.")


def upgrade(recipe):
    """Lossless v1 -> v2. Empty bindings leave existing shader trees untouched."""
    result = deepcopy(recipe)
    if result["meta"]["version"] == 1:
        result["meta"]["version"] = 2
        result["design"] = {"materials": [], "bindings": {}, "layers": []}
    return result


def material_graph(name, color=None, *, rim=None, roughness=.36, coat=.12,
                   metallic=0, opacity=1, grain=None):
    """Construct an editable graph, preserving source colors when color is None."""
    nodes = [dict(id="base", op="color", color=color) if color
             else dict(id="base", op="source")]
    color_id = "base"
    if grain:
        nodes.extend([
            dict(id="noise", op="noise", scale=grain, detail=3),
            dict(id="tint", op="color", color="#e4eee9"),
            dict(id="texture", op="mix", factor="noise", a=color_id, b="tint"),
        ])
        color_id = "texture"
    if rim:
        nodes.extend([
            dict(id="angle", op="facing", blend=.32),
            dict(id="edge", op="color", color=rim),
            dict(id="shade", op="mix", factor="angle", a=color_id, b="edge"),
        ])
        color_id = "shade"
    nodes.append(dict(id="finish", op="principled", color=color_id, roughness=roughness,
                      metallic=metallic, coat=coat, opacity=opacity))
    return dict(id=name, nodes=nodes, output="finish")


def blank_recipe(data=None):
    """New coordinate or volume scene. No template retrieval is involved."""
    selection = dict(source="pdb", id="1MBO", chain="*", model=1, altloc="A")
    selection.update(data or {})
    is_map = selection["source"] == "map"
    if is_map:
        selection.setdefault("isovalue", .65)
        selection.setdefault("stride", 1)
    style = "density" if is_map else "cartoon"
    return dict(
        id="composition_v2", meta=dict(kind="still", version=2, tags=["composition"], seed=41),
        data=selection,
        represent=dict(style=style, color=dict(scheme="uniform", palette=["#247E87"]),
                       ligand="", width=2.35, thickness=.42, loop_radius=.42,
                       cutoff=5.6, subdiv=6, gap=4.6),
        annotate=[], animation=None,
        stage=dict(preset="journal_clean", background="#E8EDEB", background_top="#FAFBF9",
                   key_energy=32, fill_energy=13, rim_energy=38, light_size=1.6),
        camera=dict(lens=70, framing=.86, direction=[-.28, -1, .25],
                    dof=False, fstop=8),
        render=dict(engine="cycles", samples=16, resolution=[1920, 1080], view_transform="AgX"),
        constraints=dict(no_clipping=True, allowed_objects=[style]),
        provenance=dict(source="Local composition", author="MOLVIZ Studio", license="Unspecified",
                        confidence="low", verified=None),
        design=dict(materials=[material_graph("subject", rim="#85C5C4")],
                    bindings=dict(subject="subject"), layers=[]),
    )
