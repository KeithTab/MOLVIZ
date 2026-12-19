"""Inspect an evaluated camera ray and edit a single material slot in a child scene."""

import bpy
from mathutils import Vector

from audit import first_hit, ray
from cutaway import through_window
from look import INK_PIGMENT, linear_color, studio_material
from parts import identity, scene_parts


def display_hex(rgba):
    def display(x):
        x = max(0., min(1., x))
        return round(255 * (12.92 * x if x <= .0031308 else 1.055 * x**(1 / 2.4) - .055))
    return "#" + "".join(f"{display(c):02X}" for c in rgba[:3])


def _base(mat):
    if mat and mat.node_tree:
        return next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    return None


def _window(obj, face, deps, position, direction):
    if not obj.get("molviz_windows") or obj.type != "MESH":
        return False
    mesh = obj.evaluated_get(deps).data
    if not 0 <= face < len(mesh.polygons):
        return False
    index = mesh.polygons[face].material_index
    if index >= len(obj.material_slots):
        return False
    mat = obj.material_slots[index].material
    if not mat or not mat.get("molviz_cutaway") or not mat.node_tree:
        return False
    for node in mat.node_tree.nodes:
        if node.type == "GROUP" and node.node_tree and "molviz_apertures" in node.node_tree:
            group = node.node_tree
            return through_window(group["molviz_apertures"], group["molviz_opacity"], position, direction)
    return False


def pick(scene, atoms, point):
    deps = bpy.context.evaluated_depsgraph_get()
    origin, direction = ray(scene, *point)
    remaining = scene.camera.data.clip_end
    for _layer in range(16):
        hit = first_hit(scene, deps, origin, direction, remaining)
        if not hit:
            return dict(kind="background", color="#F3F6F7")
        obj, face, position = hit
        if not _window(obj, face, deps, position, direction):
            break
        remaining -= (position - origin).length + .0005
        origin = position + direction * .0005
    else:
        raise ValueError("Too many overlapping windows. Select another point.")
    source = obj.evaluated_get(deps)
    mesh = source.to_mesh()
    try:
        if not mesh or not 0 <= face < len(mesh.polygons):
            if len(obj.material_slots) > 1:
                raise ValueError("Could not resolve this evaluated material. Try another point.")
            slot = 0
        else:
            slot = mesh.polygons[face].material_index
        mat = obj.material_slots[slot].material if slot < len(obj.material_slots) else None
        bsdf = _base(mat)
        color = bsdf.inputs["Base Color"].default_value if bsdf else mat.diffuse_color if mat else (1.,) * 4
        result = dict(kind="material", through_window=bool(_layer), name=obj.name, slot=slot, material=mat.name if mat else "",
                      color=display_hex(color), procedural=not bsdf or bsdf.inputs["Base Color"].is_linked)
        if bsdf and not bsdf.inputs["Roughness"].is_linked:
            result["roughness"] = float(bsdf.inputs["Roughness"].default_value)
        kind, key = identity(obj)
        if kind != "custom" and key is not None:
            result.update(part=kind, chain=key, related=len(scene_parts(kind, key)))
        atom, method = None, "nearest"
        indexed = mesh.attributes.get("molviz_atom_index") if mesh else None
        if indexed and indexed.domain == "FACE" and indexed.data_type == "INT" and 0 <= face < len(indexed.data):
            i = indexed.data[face].value
            if 0 <= i < len(atoms) and (position - atoms[i].xyz).length <= 4.5:
                atom, method = atoms[i], "trace"
        if atom is None:
            atom = min((a for a in atoms if not a.hetero or a.resname not in {"HOH", "DOD", "WAT"}),
                       key=lambda a: (position - a.xyz).length_squared, default=None)
        if atom and (position - atom.xyz).length <= 4.5:
            result["source"] = dict(chain=atom.chain, residue=atom.resname, number=atom.seq,
                                    insertion=atom.insertion, method=method,
                                    distance=round((position - atom.xyz).length, 2))
        return result
    finally:
        source.to_mesh_clear()


def _background(scene, color):
    """Replace the camera ray only. Keep the world lighting and volume connected."""
    if not scene.world:
        scene.world = bpy.data.worlds.new("Studio background")
    if not scene.world.node_tree:
        scene.world.use_nodes = True
    tree = scene.world.node_tree
    outputs = [n for n in tree.nodes if n.type == "OUTPUT_WORLD" and n.is_active_output]
    out = outputs[0] if outputs else tree.nodes.new("ShaderNodeOutputWorld")
    socket = out.inputs["Surface"]
    original = socket.links[0].from_socket if socket.is_linked else None
    bg = tree.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = linear_color(color)
    light = tree.nodes.new("ShaderNodeLightPath")
    mix = tree.nodes.new("ShaderNodeMixShader")
    light.location = out.location + Vector((-480, 360))
    mix.location = out.location + Vector((-200, -160))
    bg.location = out.location + Vector((-480, -260))
    tree.links.new(light.outputs["Is Camera Ray"], mix.inputs[0])
    if original:
        tree.links.new(original, mix.inputs[1])
    tree.links.new(bg.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], socket)
    scene.render.film_transparent = False


def recolor(name, slot, color, roughness=None, whole_object=False):
    scene = bpy.context.scene
    if name is None:
        _background(scene, color)
        return
    obj = scene.objects.get(name)
    if not obj or obj.hide_render or obj.type not in {"MESH", "CURVE", "SURFACE", "META", "FONT", "CURVES"}:
        raise ValueError("Select a visible editable object in this version.")
    if not obj.material_slots:
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        obj.data.materials.append(studio_material("Local color", color, .38 if roughness is None else roughness))
        return
    if not 0 <= slot < len(obj.material_slots):
        raise ValueError("Select an existing material slot.")
    for index, entry in enumerate(obj.material_slots):
        if index != slot and not whole_object:
            continue
        original = entry.material
        if _base(original):
            mat = original.copy()
            bsdf = _base(mat)
            for key, value in (("Base Color", linear_color(color)), ("Roughness", roughness)):
                if value is None:
                    continue
                for link in list(bsdf.inputs[key].links):
                    mat.node_tree.links.remove(link)
                bsdf.inputs[key].default_value = value
            mat.diffuse_color = linear_color(color)
            if mat.get("molviz_fill"):
                bsdf.inputs["Emission Color"].default_value = mat.diffuse_color
            if mat.get("molviz_ink"):
                pigment = mat.node_tree.nodes.get(INK_PIGMENT)
                if pigment and pigment.type == "EMISSION":
                    pigment.inputs["Color"].default_value = mat.diffuse_color
        else:
            mat = studio_material("Local color", color, .38 if roughness is None else roughness)
        entry.link = "OBJECT"
        entry.material = mat


def recolor_parts(color, kind, chain=None, slot=None, roughness=None):
    """Isolate matching materials even when several chains share a Blender data block."""
    if (kind is None or slot is not None and (type(slot) is not int or slot < 0)
            or roughness is not None and not 0 <= roughness <= 1):
        raise ValueError("Choose a component, a nonnegative slot and roughness between zero and one.")
    linear_color(color)
    changed = 0
    for obj in scene_parts(kind, chain):
        if slot is not None and slot >= len(obj.material_slots):
            continue
        recolor(obj.name, slot or 0, color, roughness, whole_object=slot is None)
        changed += 1
    return changed
