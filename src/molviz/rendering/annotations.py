"""Source-bound ligand highlighting and residue callouts."""

import math
import bpy
from mathutils import Vector
from .materials import material
from .representations import rod
from .camera import view_rotation


def ligand_halo(objects, atoms, item, camera):
    if len({a.residue for a in atoms}) != 1:
        raise ValueError(
            "Select a single ligand instance for the halo (narrow data.chain)."
        )
    center = sum((Vector(a.xyz) for a in atoms), Vector()) / len(atoms)
    normal = Vector(camera["direction"]).normalized()
    u = normal.orthogonal().normalized()
    v = normal.cross(u)
    vertices, faces = [], []
    for i in range(64):
        angle = math.tau * i / 64
        radial = math.cos(angle) * u + math.sin(angle) * v
        for j in range(8):
            theta = math.tau * j / 8
            vertices.append(
                center
                + (item["radius"] + item["thickness"] * math.cos(theta)) * radial
                + item["thickness"] * math.sin(theta) * normal
            )
            a, b = i * 8 + j, ((i + 1) % 64) * 8 + j
            faces.append((a, b, ((i + 1) % 64) * 8 + (j + 1) % 8, i * 8 + (j + 1) % 8))
    from .representations import mesh_object

    ring = mesh_object(
        "Ligand halo", vertices, faces, "halo", [material("Halo", item["color"])]
    )
    ring["target"] = item["target"]
    objects.append(ring)


def section_surface(objects, structure, item, recipe):
    direction, offset = structure.section_plane(item, recipe)
    normal = Vector(direction)
    low, high = structure.protein_depth_range(direction)
    if not low < offset < high:
        raise ValueError("Place the section within the selected protein.")
    surfaces = [o for o in objects if o.get("role") == "surface"]
    if not surfaces:
        raise ValueError("A cutaway requires a space-filling protein surface.")
    import bmesh

    cap_material = material("Section face", item["cap_color"]) if "cap_color" in item else None
    for obj in surfaces:
        if "source_geometry" in obj:
            raise ValueError("Use one protein cut plane per recipe.")
        # Retain the deposited atom glyphs as a data block for independent validation.
        source = obj.data
        section = source.copy()
        section.name = source.name + " section"
        if cap_material:
            section.materials.append(cap_material)
        bm = bmesh.new()
        try:
            bm.from_mesh(section)
            cut = bmesh.ops.bisect_plane(
                bm,
                geom=[*bm.verts, *bm.edges, *bm.faces],
                dist=1e-6,
                plane_co=normal * offset,
                plane_no=normal,
                clear_outer=True,
            )
            edges = [
                e
                for e in cut["geom_cut"]
                if isinstance(e, bmesh.types.BMEdge) and e.is_valid and e.is_boundary
            ]
            if edges:
                caps = bmesh.ops.holes_fill(bm, edges=edges)["faces"]
                bm.normal_update()
                for face in caps:
                    if face.normal.dot(normal) < 0:
                        face.normal_flip()
                    face.smooth = False
                    if cap_material:
                        face.material_index = len(section.materials) - 1
            bm.to_mesh(section)
        finally:
            bm.free()
        obj["source_geometry"] = source
        obj.data = section
        obj.data.update()


def apply_annotations(objects, structure, recipe):
    for item in recipe["annotate"]:
        if item["type"] == "halo":
            if (
                item["target"] != recipe["represent"]["ligand"]
                or item["thickness"] >= item["radius"]
            ):
                raise ValueError(
                    "A halo needs a represented ligand and a radius larger than its tube thickness."
                )
            atoms = structure.ligand_atoms(item["target"], recipe["represent"].get("ligand_atom"))
            ligand_halo(objects, atoms, item, recipe["camera"])
        elif item["type"] == "cutaway":
            section_surface(objects, structure, item, recipe)
        elif item["type"] == "ligand_highlight":
            targets = [
                o
                for o in objects
                if o.get("target") == item["target"] and o.get("element") == "C"
            ]
            if not targets:
                raise ValueError(
                    "ligand_highlight requires a represented ligand containing carbon"
                )
            mat = material(f"Highlight {item['target']}", item["color"])
            for obj in targets:
                obj.data.materials[0] = mat
        else:
            atoms = structure.label_residues(item)
            if len(atoms) != 1:
                raise ValueError(
                    "callout_label requires one identifiable residue in the selected chain"
                )
            atom = atoms[0]
            if "resname" in item and atom.resname != item["resname"]:
                raise ValueError(
                    f"Residue {atom.seq} is {atom.resname}. Correct the requested residue identity."
                )
            orientation = view_rotation(recipe["camera"])
            right = orientation @ Vector((1, 0, 0))
            up = orientation @ Vector((0, 1, 0))
            width = max(Vector(a.xyz).dot(right) for a in structure.residues.values())
            end = (
                Vector(atom.xyz)
                + right * (width - Vector(atom.xyz).dot(right) + 2)
                + up * 2
            )
            mat = material(item["text"], item["color"])
            line = rod("Callout leader", atom.xyz, end, 0.11, mat, "callout")
            curve = bpy.data.curves.new("Residue label", "FONT")
            curve.body, curve.size = item["text"], 1.7
            label = bpy.data.objects.new(item["text"], curve)
            bpy.context.collection.objects.link(label)
            label.location = end + right * 0.6
            label.rotation_euler = orientation.to_euler()
            label.data.materials.append(mat)
            for obj in (label, line):
                obj["role"], obj["residue_atom"] = "callout", atom.serial
            objects.extend([line, label])
    return objects
