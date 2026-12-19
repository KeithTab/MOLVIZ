"""Schematic nucleotide plates. Only complete, deposited base rings are drawn."""

from collections import defaultdict

import bpy
from mathutils import Vector

from primitives import add_bonds
from parts import tag

RING = ("N1", "C2", "N3", "C4", "C5", "C6")
PURINE = ("C4", "N9", "C8", "N7", "C5")


def nucleotide_plates(atoms, name, material, chain=None, thickness=.54):
    if not .05 <= thickness <= 1.5:
        raise ValueError("Choose base thickness between 0.05 and 1.5.")
    rows = defaultdict(dict)
    for atom in atoms:
        if not atom.hetero and (chain is None or atom.chain == chain):
            rows[atom.chain, atom.segment, atom.seq, atom.insertion][atom.name.replace("*", "'")] = atom.xyz
    vertices, faces, connectors = [], [], []
    for row in rows.values():
        if "C4'" not in row or not all(k in row for k in RING):
            continue
        outline = RING
        if all(k in row for k in PURINE):
            outline = RING[:3] + PURINE + RING[-1:]
        points = [row[k] for k in outline]
        normal = (row["N3"] - row["N1"]).cross(row["C5"] - row["N1"])
        if normal.length < .001:
            continue
        normal.normalize()
        start, n = len(vertices), len(points)
        center = sum(points, Vector()) / n
        for sign in (-1., 1.):
            for p in points:
                vertices.append(center + (p - center) * 1.12 + normal * (sign * thickness / 2))
        faces.append(tuple(reversed(range(start, start + n))))
        faces.append(tuple(range(start + n, start + 2 * n)))
        for i in range(n):
            j = (i + 1) % n
            faces.append((start + i, start + j, start + j + n, start + i + n))
        # One illustrative stem from the sugar to its own ring. No base pairs inferred.
        connectors.append((row["C4'"], row["N9"] if outline != RING else row["N1"]))
    if not faces:
        return []
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    bevel = obj.modifiers.new("Soft edge", "BEVEL")
    bevel.width = min(.1, .24 * thickness)
    bevel.segments = 3
    stems = add_bonds(name + " · schematic stems", connectors, thickness * .45, material)
    tag(obj, "bases", chain)
    tag(stems, "bases", chain)
    return [obj, stems] if stems else [obj]
