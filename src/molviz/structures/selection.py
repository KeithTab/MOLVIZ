"""Source-bound atoms, residue selections and molecular frames."""

import math
from collections import defaultdict
from dataclasses import dataclass, field

from molviz.geometry import dot, unit

VDW = {"C": 1.7, "N": 1.55, "O": 1.52, "S": 1.8, "H": 1.2, "FE": 1.8, "P": 1.8}


@dataclass(frozen=True)
class Atom:
    serial: int
    name: str
    resname: str
    chain: str
    seq: int
    insertion: str
    segment: int | str
    hetero: bool
    element: str
    xyz: tuple
    modified: bool = False  # HETATM assigned to the polymer sequence in the deposit.

    @property
    def residue(self):
        return self.chain, self.segment, self.seq, self.insertion


@dataclass
class Structure:
    atoms: list
    residues: dict
    chains: tuple
    bonds: list
    bbox: tuple
    center: tuple
    unit: str = "angstrom"
    density: tuple | None = None
    conformers: dict | None = None
    secondary: dict = field(default_factory=dict)

    def segments(self, gap):
        segment = []
        for atom in self.residues.values():
            if segment:
                prev = segment[-1]
                distance = math.dist(prev.xyz, atom.xyz)
                if (prev.chain, prev.segment) != (
                    atom.chain,
                    atom.segment,
                ) or not 0.01 < distance <= gap:
                    yield segment
                    segment = []
            segment.append(atom)
        if segment:
            yield segment

    def primary_ligand(self):
        groups = defaultdict(list)
        for atom in self.atoms:
            if atom.hetero and atom.resname not in ("HOH", "WAT", "DOD") and atom.element not in ("H", "D"):
                groups[atom.resname, atom.residue].append(atom)
        candidates = [atoms for atoms in groups.values() if len(atoms) > 1]
        if not candidates:
            return None
        largest = min(candidates, key=lambda atoms: (-len(atoms), min(a.serial for a in atoms)))
        return min(largest, key=lambda a: a.serial)

    def ligand_atoms(self, name, serial=None):
        if not name:
            return []
        atoms = [a for a in self.atoms if a.hetero and a.resname == name]
        if serial is not None:
            residue = next((a.residue for a in atoms if a.serial == serial), None)
            return [a for a in atoms if a.residue == residue]
        return atoms

    def ligand_center(self, name, serial=None):
        atoms = self.ligand_atoms(name, serial)
        if len({a.residue for a in atoms}) != 1:
            raise ValueError(f"Select one {name} ligand instance for this site view. Check the input and chain.")
        return tuple(sum(axis) / len(atoms) for axis in zip(*(a.xyz for a in atoms)))

    def central_residue(self):
        # Selected coordinates are already relative to the protein C-alpha centroid.
        return min(self.residues.values(), key=lambda a: (dot(a.xyz, a.xyz), a.serial))

    def composition_center(self, representation):
        if representation.get("site_anchor") == "protein_center":
            return self.central_residue().xyz
        return self.ligand_center(representation["ligand"], representation.get("ligand_atom"))

    def label_residues(self, item):
        return [a for a in self.residues.values()
                if (a.chain, a.seq, a.insertion) == (item["chain"], item["residue"], item["insertion"])
                and a.serial == item.get("atom_serial", a.serial)]

    def protein_depth_range(self, normal):
        depths = [dot(normal, a.xyz) for a in self.atoms if not a.hetero]
        return min(depths), max(depths)

    def section_plane(self, item, recipe):
        if item.get("through_site") or item.get("through_fold"):
            normal = unit(recipe["camera"]["direction"])
            if item.get("through_site"):
                depth = dot(normal, self.composition_center(recipe["represent"]))
            else:
                projections = [dot(normal, a.xyz) for a in self.residues.values()]
                depth = (min(projections) + max(projections)) / 2
            return normal, depth + item["offset"]
        return unit(item["normal"]), item["offset"]
