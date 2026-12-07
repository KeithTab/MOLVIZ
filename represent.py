"""Generate molecular meshes in the source coordinate system."""

import json
import math
import bpy
from mathutils import Vector
from data import backbone_mesh, sweep


def rgb(hex_code):
    def linear(byte):
        value = int(byte, 16) / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    return tuple(linear(hex_code[i : i + 2]) for i in (1, 3, 5)) + (1,)


def material(name, color, gradient=False):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = rgb(color)
    mat.use_nodes = True
    tree = mat.node_tree
    shader = tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = mat.diffuse_color
    shader.inputs["Roughness"].default_value = 0.34
    if gradient:
        facing = tree.nodes.new("ShaderNodeLayerWeight")
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = mat.diffuse_color
        ramp.color_ramp.elements[1].color = tuple(
            0.55 * v + 0.08 for v in mat.diffuse_color[:3]
        ) + (1,)
        tree.links.new(facing.outputs["Facing"], ramp.inputs[0])
        tree.links.new(ramp.outputs[0], shader.inputs["Base Color"])
    return mat


def mesh_object(name, verts, faces, role, materials):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    if mesh.validate():
        raise ValueError(f"{name}: invalid mesh; check input geometry")
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj["role"] = role
    for mat in materials:
        mesh.materials.append(mat)
    for face in mesh.polygons:
        face.use_smooth = True
    return obj


def spheres(atoms, radii, role, mat):
    """Batch spheres of one element into one mesh."""
    verts, faces = [], []
    rings, sides = 9, 16
    for atom, radius in zip(atoms, radii):
        base = len(verts)
        center = Vector(atom.xyz)
        verts.append(center + Vector((0, 0, -radius)))
        for j in range(1, rings):
            phi = math.pi * j / rings
            for i in range(sides):
                t = math.tau * i / sides
                verts.append(
                    center
                    + radius
                    * Vector(
                        (
                            math.sin(phi) * math.cos(t),
                            math.sin(phi) * math.sin(t),
                            -math.cos(phi),
                        )
                    )
                )
        top = len(verts)
        verts.append(center + Vector((0, 0, radius)))
        for i in range(sides):
            h = (i + 1) % sides
            a, b = base + 1 + i, base + 1 + h
            faces.append((base, b, a))
            for j in range(rings - 2):
                faces.append((a, b, b + sides, a + sides))
                a, b = a + sides, b + sides
            faces.append((a, b, top))
    obj = mesh_object(mat.name, verts, faces, role, [mat])
    obj["atom_ids"] = json.dumps([a.serial for a in atoms])
    return obj


def rod(name, start, end, radius, mat, role):
    profile = [
        (radius * math.cos(math.tau * i / 10), radius * math.sin(math.tau * i / 10))
        for i in range(10)
    ]
    verts, faces = sweep([start, end], [profile, profile])
    return mesh_object(name, verts, faces, role, [mat])


def backbone(structure, spec):
    palette = [
        material(f"Protein {i}", c, True)
        for i, c in enumerate(spec["color"]["palette"])
    ]
    objects = []
    for segment in structure.segments(spec["gap"]):
        atoms = [a.xyz for a in segment]
        if len(atoms) == 1:
            obj = spheres(segment, [spec["loop_radius"]], spec["style"], palette[0])
        else:
            sides = 12
            verts, faces, colors = backbone_mesh(atoms, spec, len(palette), structure.chains.index(segment[0].chain))
            obj = mesh_object(
                f"Chain {segment[0].chain} · {segment[0].seq}",
                verts,
                faces,
                spec["style"],
                palette,
            )
            for f in obj.data.polygons:
                f.material_index = colors[min(f.index // sides, len(colors) - 1)]
        obj["ca_ids"] = json.dumps([a.serial for a in segment])
        objects.append(obj)
    return objects


CPK = {
    "C": "#758998",
    "N": "#386BDC",
    "O": "#E74842",
    "FE": "#D18135",
    "S": "#EAC645",
    "P": "#E18E38",
    "H": "#EEEEEE",
}
VDW = {"C": 1.7, "N": 1.55, "O": 1.52, "S": 1.8, "H": 1.2, "FE": 1.8, "P": 1.8}


def build_structure(structure, recipe):
    spec = recipe["represent"]
    if spec["style"] == "density":
        vertices, triangles, _ = structure.density
        color = material("Density contour", spec["color"]["palette"][0], True)
        return [
            mesh_object("Density isosurface", vertices, triangles, "density", [color])
        ]
    objects = []
    if spec["style"] == "surface":
        color = spec["color"]
        site = structure.composition_center(spec) if color["scheme"] == "site_distance" else None
        groups = {}
        for atom in structure.atoms:
            if not atom.hetero:
                group = atom.element if site is None else min(
                    int(math.dist(atom.xyz, site) / color["distance_step"]), len(color["palette"]) - 1
                )
                groups.setdefault(group, []).append(atom)
        for group, atoms in groups.items():
            mat = (material(group, CPK.get(group, "#BA91BF")) if site is None else
                   material(f"Site distance band {group + 1}", color["palette"][group]))
            obj = spheres(
                atoms,
                [VDW.get(a.element, 1.7) for a in atoms],
                "surface",
                mat,
            )
            objects.append(obj)
        if "inner_cartoon" in spec:
            inside = dict(spec, style="cartoon", color={"scheme": "uniform", "palette": [spec["inner_cartoon"]]})
            objects.extend(backbone(structure, inside))
    else:
        objects = backbone(structure, spec)
    target = spec["ligand"]
    if target:
        selected = {
            a.serial: a for a in structure.ligand_atoms(target, spec.get("ligand_atom"))
        }
        if not selected:
            raise ValueError(
                f"No {target} in this selection; select another ligand or a protein-only recipe"
            )
        for el in sorted({a.element for a in selected.values()}):
            atoms = [a for a in selected.values() if a.element == el]
            mat = material(f"{target} {el}", CPK.get(el, "#AA88CC"))
            obj = spheres(
                atoms, [VDW.get(el, 1.7) * 0.30] * len(atoms), "ball_stick", mat
            )
            obj["element"], obj["target"] = el, target
            objects.append(obj)
        bond_mat = material(f"{target} bonds", "#A79883")
        for a, b in structure.bonds:
            if a in selected and b in selected:
                obj = rod(
                    f"Bond {a}-{b}",
                    selected[a].xyz,
                    selected[b].xyz,
                    0.14,
                    bond_mat,
                    "ball_stick",
                )
                obj["bond"] = [a, b]
                objects.append(obj)
    if "project" in spec:
        from project_geometry import project_parts
        batches, _ = project_parts(structure, recipe)
        for name, batch in batches.items():
            obj = mesh_object(name, batch.verts, batch.faces, batch.role, [material(name, batch.color)])
            obj["project_part"] = name
            objects.append(obj)
    return objects
