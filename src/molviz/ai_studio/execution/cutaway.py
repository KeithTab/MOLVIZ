"""Optional, ray-dependent transparency for existing multi-atom groups inside a surface."""

from collections import defaultdict


def groups(ligands, resname=None, chain=None, limit=4):
    """Choose by deposited heavy-atom count only. This is no inference of biological relevance."""
    members = defaultdict(list)
    for atom in ligands:
        if (atom.resname in ("HOH", "WAT", "DOD") or atom.element.upper() in ("H", "D")
                or resname is not None and atom.resname != resname
                or chain is not None and atom.chain != chain):
            continue
        key = atom.chain, atom.segment, atom.seq, atom.insertion, atom.resname
        members[key].append(atom.xyz)
    return sorted((pts for pts in members.values() if len(pts) > 1), key=len, reverse=True)[:limit]


def _mask(targets, opacity, padding):
    """The perpendicular distance to each sightline follows camera edits in the saved blend."""
    import bpy
    from mathutils import Vector

    tree = bpy.data.node_groups.new("MOLVIZ · Surface windows", "ShaderNodeTree")
    tree.interface.new_socket(name="Transparency", in_out="OUTPUT", socket_type="NodeSocketFloat")

    def create(kind, x, y, operation=None):
        node = tree.nodes.new(kind)
        node.location = (x, y)
        if operation:
            node.operation = operation
        return node

    link = tree.links.new
    geometry = create("ShaderNodeNewGeometry", -1140, 100)
    strongest = None
    apertures = []
    for i, points in enumerate(targets):
        center = sum(points, Vector()) / len(points)
        radius = max((p - center).length for p in points) + padding
        apertures.extend((*center, radius))
        y = -560 * i
        relative = create("ShaderNodeVectorMath", -925, y, "SUBTRACT")
        link(geometry.outputs["Position"], relative.inputs[0])
        relative.inputs[1].default_value = center
        cross = create("ShaderNodeVectorMath", -705, y, "CROSS_PRODUCT")
        dot = create("ShaderNodeVectorMath", -705, y - 220, "DOT_PRODUCT")
        for operation in (cross, dot):
            link(relative.outputs[0], operation.inputs[0])
            link(geometry.outputs["Incoming"], operation.inputs[1])
        distance = create("ShaderNodeVectorMath", -490, y, "LENGTH")
        link(cross.outputs[0], distance.inputs[0])
        radial = create("ShaderNodeMapRange", -270, y)
        radial.interpolation_type = "SMOOTHSTEP"
        link(distance.outputs["Value"], radial.inputs["Value"])
        radial.inputs["From Min"].default_value = radius * .8
        radial.inputs["From Max"].default_value = radius * 1.2
        radial.inputs["To Min"].default_value = 1. - opacity
        radial.inputs["To Max"].default_value = 0.
        front = create("ShaderNodeMath", -490, y - 235, "GREATER_THAN")
        link(dot.outputs["Value"], front.inputs[0])
        front.inputs[1].default_value = 0.
        amount = create("ShaderNodeMath", -55, y, "MULTIPLY")
        link(front.outputs[0], amount.inputs[0])
        link(radial.outputs["Result"], amount.inputs[1])
        if strongest is not None:
            combined = create("ShaderNodeMath", 160, y, "MAXIMUM")
            link(strongest, combined.inputs[0])
            link(amount.outputs[0], combined.inputs[1])
            strongest = combined.outputs[0]
        else:
            strongest = amount.outputs[0]
    output = create("NodeGroupOutput", 410, 0)
    link(strongest, output.inputs[0])
    # Retain the actual world-space mask for picking in the saved scene.
    tree["molviz_apertures"] = apertures
    tree["molviz_opacity"] = opacity
    return tree


def through_window(apertures, opacity, position, direction):
    """Mirror the shader's smoothstep for camera rays. Pick through a majority-clear area."""
    if opacity >= .5 or len(apertures) % 4 or len(apertures) > 32:
        return False
    for i in range(0, len(apertures), 4):
        radius = apertures[i + 3]
        delta = [position[j] - apertures[i + j] for j in range(3)]
        depth = sum(v * d for v, d in zip(delta, direction))
        if depth >= 0 or radius <= 0:
            continue
        distance = max(0., sum(v * v for v in delta) - depth ** 2) ** .5
        t = min(1., max(0., (distance / radius - .8) / .4))
        if (1 - t * t * (3 - 2 * t)) * (1 - opacity) > .5:
            return True
    return False


def _wrap(original, group):
    material = original.copy()
    tree = material.node_tree
    output = next((node for node in tree.nodes if node.type == "OUTPUT_MATERIAL" and node.is_active_output), None)
    if not output or not output.inputs["Surface"].is_linked:
        raise ValueError("Reveal requires a material with a connected surface shader.")
    surface = output.inputs["Surface"]
    shader = surface.links[0].from_socket
    window = tree.nodes.new("ShaderNodeGroup")
    window.node_tree = group
    clear = tree.nodes.new("ShaderNodeBsdfTransparent")
    mix = tree.nodes.new("ShaderNodeMixShader")
    x, y = output.location
    window.location = (x - 150, y + 310)
    clear.location = (x - 150, y - 190)
    mix.location = (x + 80, y)
    output.location = (x + 295, y)
    tree.links.new(window.outputs[0], mix.inputs[0])
    tree.links.new(shader, mix.inputs[1])
    tree.links.new(clear.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], surface)
    material["molviz_cutaway"] = True
    return material


def reveal_hetero(ligands, objects=None, resname=None, chain=None, opacity=.12, padding=1.6, limit=4):
    """Reveal nearby groups through front-facing occluders. Geometry and source records stay intact."""
    from parts import scene_parts

    if (not 0 <= opacity <= 1 or not .1 <= padding <= 12 or type(limit) is not int or not 1 <= limit <= 8):
        raise ValueError("Choose opacity 0–1, padding 0.1–12 and a group limit of 1–8.")
    targets = groups(ligands, resname, chain, limit)
    if not targets or opacity == 1:
        return 0
    mask, copies = None, {}
    for obj in scene_parts("surface") if objects is None else objects:
        if obj is None:
            continue
        for slot in obj.material_slots:
            mat = slot.material
            if not mat or not mat.node_tree or mat.get("molviz_cutaway"):
                continue
            if mat not in copies:
                if mask is None:
                    mask = _mask(targets, opacity, padding)
                copies[mat] = _wrap(mat, mask)
            slot.link = "OBJECT"
            slot.material = copies[mat]
            obj["molviz_windows"] = len(targets)
    return len(targets) if copies else 0


def section(name, centers, material, rim_material=None, spacing=.75, relief=0.):
    """Bisect a new display envelope relative to the active camera, as in BioFig slice_shell."""
    import bmesh
    import bpy
    from mathutils import Vector
    from parts import single_chain, tag
    from primitives import add_bonds, add_surface

    centers = list(centers)
    if not centers:
        return []
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    normal = scene.camera.matrix_world.to_quaternion() @ Vector((0, 0, 1))
    # One common plane for all chains. Use an actual interior point to avoid slicing empty space.
    anchors = [a.xyz for a in centers if getattr(a, "name", None) in ("CA", "C4'", "C4*")]
    points = anchors or [Vector(getattr(a, "xyz", a)) for a in centers]
    focus = sorted(points, key=lambda p: p.dot(normal))[int(.42 * len(points))]
    shell = add_surface(name, centers, material, spacing, None, .48, relief=relief)
    bm = bmesh.new()
    try:
        bm.from_mesh(shell.data)
        cut = bmesh.ops.bisect_plane(
            bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=focus, plane_no=normal,
            dist=1e-5, clear_outer=True,
        )
        spans = [tuple(v.co.copy() for v in edge.verts) for edge in cut["geom_cut"]
                 if isinstance(edge, bmesh.types.BMEdge) and edge.is_valid
                 and edge.is_boundary and edge.calc_length() > 1e-5]
        if not spans or not bm.faces:
            bpy.data.meshes.remove(shell.data, do_unlink=True)
            return []
        bm.normal_update()
        bm.to_mesh(shell.data)
        shell.data.update()
    finally:
        bm.free()
    shell["molviz_section_edges"] = len(spans)
    shell["molviz_section_focus"] = list(focus)
    shell["molviz_section_normal"] = list(normal)
    if rim_material is None:
        return [shell]
    rim = add_bonds(name + " · section edge", spans, .145, rim_material, segments=10)
    rim["molviz_section_rim"] = True
    return [shell, tag(rim, "surface", single_chain(centers))]
