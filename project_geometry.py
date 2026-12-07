"""Geometry for the Johnston studies. Coordinates are in the selected model's frame."""

import math
import random
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import product

if __package__:
    from .data import add, catmull_rom, cross, dot, scale, sub, sweep, unit
else:
    from data import add, catmull_rom, cross, dot, scale, sub, sweep, unit

BASES = {"DA": "#D09146", "DC": "#387B9B", "DG": "#448E80", "DT": "#AC6684"}
RING = ("N1", "C2", "N3", "C4", "C5", "C6")
BACKBONE = {"CA", "C", "N", "O", "OXT"}


def nucleotides(atoms):
    residues = defaultdict(dict)
    for a in atoms:
        if not a.hetero and a.resname in BASES:
            residues[a.residue][a.name.replace("*", "'")] = a
    return [r for r in residues.values() if "C4'" in r]


def adjacent(a, b, gap):
    return (a.chain, a.segment) == (b.chain, b.segment) and 0.01 < math.dist(
        a.xyz, b.xyz
    ) <= gap


@dataclass
class Batch:
    role: str
    color: str
    verts: list = field(default_factory=list)
    faces: list = field(default_factory=list)

    def append(self, verts, faces):
        offset = len(self.verts)
        self.verts.extend(verts)
        self.faces.extend(tuple(offset + i for i in face) for face in faces)

    def tube(self, points, radius, sides=8):
        profile = [
            (
                radius * math.cos(math.tau * i / sides),
                radius * math.sin(math.tau * i / sides),
            )
            for i in range(sides)
        ]
        self.append(*sweep(points, [profile] * len(points)))

    def sphere(self, center, radius):
        sides, rings = 10, 6
        verts = [add(center, (0, 0, -radius))]
        faces = []
        for j in range(1, rings):
            phi = math.pi * j / rings
            for i in range(sides):
                angle = math.tau * i / sides
                verts.append(
                    add(
                        center,
                        scale(
                            (
                                math.sin(phi) * math.cos(angle),
                                math.sin(phi) * math.sin(angle),
                                -math.cos(phi),
                            ),
                            radius,
                        ),
                    )
                )
        top = len(verts)
        verts.append(add(center, (0, 0, radius)))
        for i in range(sides):
            a, b = 1 + i, 1 + (i + 1) % sides
            faces.append((0, b, a))
            for j in range(rings - 2):
                faces.append((a, b, b + sides, a + sides))
                a, b = a + sides, b + sides
            faces.append((a, b, top))
        self.append(verts, faces)


def neighborhood(structure, recipe):
    rep = recipe["represent"]
    lig = structure.ligand_atoms(rep["ligand"], rep.get("ligand_atom"))
    targets = [a for a in lig if a.element not in ("H", "D")] or [
        structure.central_residue()
    ]
    radius = rep["detail_radius"]

    def cell(p):
        return tuple(math.floor(x / radius) for x in p)

    grid = defaultdict(list)
    for a in targets:
        grid[cell(a.xyz)].append(a.xyz)
    heavy = [
        a
        for a in structure.atoms
        if a.residue in structure.residues
        and not a.hetero
        and a.element not in ("H", "D")
    ]
    selected = set()
    for a in heavy:
        if a.residue in selected:
            continue
        c = cell(a.xyz)
        if any(
            math.dist(a.xyz, p) <= radius
            for delta in product((-1, 0, 1), repeat=3)
            for p in grid.get(add(c, delta), ())
        ):
            selected.add(a.residue)
    colors = {"C": "#D29449", "N": "#557BBB", "O": "#BD5661", "S": "#E1BB55"}
    batches = {}
    ids = []
    for a in heavy:
        if a.residue in selected and a.name not in BACKBONE:
            name = "Side chains · " + a.element
            if name not in batches:
                batches[name] = Batch(
                    "selection_detail", colors.get(a.element, "#939498")
                )
            batches[name].sphere(a.xyz, 0.84)
            ids.append(a.serial)
    return batches, dict(
        detail_atom_ids=ids,
        selected_residues=len(selected),
        radius_angstrom=radius,
        reference="ligand" if lig else "central protein CA",
    )


def conformers(structure, recipe):
    batches = {}
    counts = {}
    colors = ["#C67448", "#6395B3", "#AC729B", "#8F9D58"]
    for i, (model, segments) in enumerate(structure.conformers.items()):
        batch = Batch("model_trace", colors[i % len(colors)])
        counts[str(model)] = sum(len(points) for points in segments)
        for points in segments:
            if len(points) == 1:
                batch.sphere(points[0], 0.34)
            else:
                batch.tube(catmull_rom(points, 3), 0.34)
        if batch.verts:
            batches[f"Deposited model {model}"] = batch
    return batches, dict(
        reference_model=recipe["data"]["model"],
        alternate_ca_counts=counts,
        alignment="deposited coordinate frame",
    )


def membrane_layout(structure):
    atoms = list(structure.residues.values())
    axes = list(zip(*(a.xyz for a in atoms)))
    midx, midy = [(min(axis) + max(axis)) / 2 for axis in axes[:2]]
    spacing = min(5.0, max(2.4, (max(axes[0]) - min(axes[0])) / 8))
    z = min(axes[2]) - spacing * 1.5
    return midx, midy, z, spacing


def bilayer(structure, recipe):
    x0, y0, z, spacing = membrane_layout(structure)
    heads = Batch("schematic_lipid", "#438B9D")
    tails = Batch("schematic_lipid", "#D3A565")
    rng = random.Random(recipe["meta"]["seed"])
    for row in range(4):
        for col in range(8):
            x = x0 + (col - 3.5 + 0.5 * (row % 2) - 0.25) * spacing
            y = y0 + (row - 1.5) * spacing * 0.87
            x += rng.uniform(-0.08, 0.08) * spacing
            y += rng.uniform(-0.08, 0.08) * spacing
            for sign in (-1, 1):
                head = (x, y, z - (1 - sign) * 1.25 * spacing)
                heads.sphere(head, 0.34 * spacing)
                for side in (-1, 1):
                    tails.tube(
                        [
                            head,
                            add(
                                head, scale((side * 0.22, 0.02, -sign * 0.39), spacing)
                            ),
                            add(
                                head, scale((side * 0.17, 0.12, -sign * 0.76), spacing)
                            ),
                            add(
                                head, scale((side * 0.23, 0.04, -sign * 1.10), spacing)
                            ),
                        ],
                        0.095 * spacing,
                    )
    return {"Schematic lipid heads": heads, "Schematic lipid tails": tails}, dict(
        leaflets=2,
        lipids_per_leaflet=32,
        tails_per_lipid=2,
        placement="illustrative patch below protein; no membrane pose inferred",
    )


def dna_rails(structure, recipe):
    batches = {}
    rails = Batch("dna_detail", "#59818B")
    previous = None
    plates = 0
    residues = nucleotides(structure.atoms)
    for r in residues:
        sugar = r["C4'"]
        rails.sphere(sugar.xyz, 0.54)
        if previous and adjacent(previous, sugar, 8.5):
            rails.tube([previous.xyz, sugar.xyz], 0.43)
        previous = sugar
        if not all(k in r for k in RING):
            continue
        ring = [r[k].xyz for k in RING]
        normal = cross(sub(ring[1], ring[0]), sub(ring[2], ring[0]))
        if dot(normal, normal) < 1e-8:
            continue
        off = scale(unit(normal), 0.20)
        if sugar.resname not in batches:
            batches[sugar.resname] = Batch("dna_detail", BASES[sugar.resname])
        batch = batches[sugar.resname]
        batch.append(
            [sub(p, off) for p in ring] + [add(p, off) for p in ring],
            [(5, 4, 3, 2, 1, 0), (6, 7, 8, 9, 10, 11)]
            + [(i, (i + 1) % 6, (i + 1) % 6 + 6, i + 6) for i in range(6)],
        )
        if sugar.resname in ("DA", "DG") and all(k in r for k in ("N7", "C8", "N9")):
            pentagon = [r[k].xyz for k in ("C4", "C5", "N7", "C8", "N9")]
            batch.append(
                [sub(p, off) for p in pentagon] + [add(p, off) for p in pentagon],
                [(4, 3, 2, 1, 0), (5, 6, 7, 8, 9)]
                + [(i, (i + 1) % 5, (i + 1) % 5 + 5, i + 5) for i in range(5)],
            )
        anchor = r.get("N9" if sugar.resname in ("DA", "DG") else "N1")
        if anchor and math.dist(sugar.xyz, anchor.xyz) > 0.01:
            batch.tube([sugar.xyz, anchor.xyz], 0.27)
        plates += 1
    if rails.verts:
        batches["Deposited DNA sugar rails"] = rails
    return batches, dict(
        dna_sugars=len(residues),
        base_plates=plates,
        strands=sorted({r["C4'"].chain for r in residues}),
    )


BUILDERS = {
    "residue_neighborhood": neighborhood,
    "deposited_ensemble": conformers,
    "schematic_bilayer": bilayer,
    "dna_rails": dna_rails,
}


def project_parts(structure, recipe):
    return BUILDERS[recipe["represent"]["project"]](structure, recipe)
