"""Shared nucleotide plates. Only complete, deposited base rings are drawn."""

from collections import defaultdict

import numpy as np

RING = ("N1", "C2", "N3", "C4", "C5", "C6")
PURINE = ("C4", "N9", "C8", "N7", "C5")


def base_plates(atoms, chain=None, thickness=.54):
    """Yield one local solid and its schematic sugar stem per supported base."""
    if not .05 <= thickness <= 1.5:
        raise ValueError("Choose base thickness between 0.05 and 1.5.")
    rows, anchors = defaultdict(dict), {}
    for index, atom in enumerate(atoms):
        if atom.hetero or (chain is not None and atom.chain != chain):
            continue
        name = atom.name.replace("*", "'")
        if name not in RING + PURINE + ("C4'",):
            continue
        key = atom.chain, atom.segment, atom.seq, atom.insertion, atom.resname
        rows[key][name] = atom.xyz
        if name == "C4'":
            anchors[key] = index
    for key, index in anchors.items():
        row = rows[key]
        six = all(k in row for k in RING)
        five = all(k in row for k in PURINE)
        if not (six or five):
            continue
        # Join two intact rings around the shared edge. A lone complete ring is usable too.
        outline = RING[:3] + PURINE + RING[-1:] if six and five else RING if six else PURINE
        points = np.array([tuple(row[k]) for k in outline], dtype=float)
        center = points.mean(axis=0)
        offsets = points - center
        normal = np.cross(offsets, np.roll(offsets, -1, axis=0)).sum(axis=0)
        length = np.linalg.norm(normal)
        if length < .001:
            continue
        half = normal * (.5 * thickness / length)
        plane = center + 1.12 * offsets
        vertices = np.vstack((plane - half, plane + half))
        n = len(points)
        faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
        for i in range(n):
            j = (i + 1) % n
            faces.append((i, j, j + n, i + n))
        label = key[-1].upper()
        if label in ("DA", "DC", "DG", "DT", "DU"):
            label = label[1:]
        # A display stem connects each plate to its own anchor, never across strands.
        stem = row["C4'"], row["N9"] if five else row["N1"]
        yield index, label, vertices, faces, stem


def nucleotide_plates(atoms, name, material, chain=None, thickness=.54, materials=None):
    import bpy
    from primitives import add_bonds
    from parts import tag

    vertices, faces, connectors = [], [], []
    palette, slots, owners = {}, [], []
    for index, label, points, polygons, stem in base_plates(atoms, chain, thickness):
        start = len(vertices)
        vertices.extend(points.tolist())
        faces.extend(tuple(i + start for i in poly) for poly in polygons)
        pigment = (materials or {}).get(label, material)
        slots.extend([palette.setdefault(pigment, len(palette))] * len(polygons))
        owners.extend([index] * len(polygons))
        connectors.append(stem)
    if not faces:
        return []
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    for pigment in palette:
        mesh.materials.append(pigment)
    mesh.polygons.foreach_set("material_index", slots)
    mesh.attributes.new("molviz_atom_index", "INT", "FACE").data.foreach_set("value", owners)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj["molviz_base_count"] = len(connectors)
    bevel = obj.modifiers.new("Soft edge", "BEVEL")
    bevel.width = min(.1, .24 * thickness)
    bevel.segments = 3
    stems = add_bonds(name + " · schematic stems", connectors, thickness * .45, material)
    tag(obj, "bases", chain)
    tag(stems, "bases", chain)
    return [obj, stems] if stems else [obj]
