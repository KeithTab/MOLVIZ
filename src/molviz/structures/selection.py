"""Source-bound atoms, residue selections and molecular frames."""

import math
from dataclasses import dataclass, field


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
    label_seq: int | None = None  # mmCIF polymer index, independent of author numbering.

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
    secondary: dict = field(default_factory=dict)
    chemistry: dict = field(default_factory=dict)


def _adjacent(previous, atom):
    if (atom.chain, atom.segment) != (previous.chain, previous.segment):
        return False
    if previous.label_seq is not None and atom.label_seq is not None:
        return atom.label_seq == previous.label_seq + 1
    return atom.seq == previous.seq + 1 or (atom.seq == previous.seq and atom.insertion != previous.insertion)


def trace_indices(atoms, *, include_singletons=False):
    """Keep chain breaks and distinguish proteins from nucleotide backbones."""
    minimum = 1 if include_singletons else 2
    for names, gap in (({"CA"}, 4.6), ({"C4'", "C4*"}, 9.0)):
        indices, previous = [], None
        for i, atom in enumerate(atoms):
            if atom.hetero or atom.name not in names:
                continue
            if previous and (not _adjacent(previous, atom)
                             or not .01 < math.dist(previous.xyz, atom.xyz) <= gap):
                if len(indices) >= minimum:
                    yield previous.chain, indices
                indices = []
            indices.append(i)
            previous = atom
        if len(indices) >= minimum:
            yield previous.chain, indices
