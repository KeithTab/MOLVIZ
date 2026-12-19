"""Build the interactive molecular guide from the compiler's selected atoms."""

from dataclasses import dataclass

import numpy as np

from molviz.structures import load_structure
from molviz.structures.sources import file_version
from molviz.geometry import backbone_rings
from molviz.geometry.backend import sweep_arrays
from molviz.geometry.projects import adjacent

CHAIN_COLORS = [
    (80, 197, 186),
    (239, 163, 94),
    (149, 159, 236),
    (197, 207, 121),
    (212, 144, 183),
]
ELEMENT_COLORS = {
    "C": (233, 180, 102),
    "O": (230, 87, 82),
    "N": (103, 146, 245),
    "S": (235, 214, 73),
    "FE": (200, 117, 76),
    "P": (250, 163, 68),
}


@dataclass
class Mesh:
    vertices: np.ndarray
    normals: np.ndarray
    colors: np.ndarray
    indices: np.ndarray


def triangles(faces):
    return [
        (face[0], face[j], face[j + 1])
        for face in faces
        for j in range(1, len(face) - 1)
    ]


def guide_backbone(atoms, spec, palette_size, chain_index, sides):
    """Triangulate the shared ring buffers without a Python object per vertex."""
    path, profiles, bands = backbone_rings(atoms, spec, palette_size, chain_index, sides)
    vertices, quads = sweep_arrays(path, profiles)
    caps = [range(sides - 1, -1, -1), range(len(vertices) - sides, len(vertices))]
    indices = np.empty((2 * len(quads) + 2 * (sides - 2), 3), dtype=np.uint32)
    indices[:2 * len(quads):2] = quads[:, :3]
    indices[1:2 * len(quads):2] = quads[:, (0, 2, 3)]
    indices[2 * len(quads):] = triangles(caps)
    return vertices, indices, bands


def sphere():
    rings, sides = 6, 10
    theta, phi = np.meshgrid(
        np.linspace(0, np.pi, rings + 1),
        np.arange(sides) * 2 * np.pi / sides,
        indexing="ij",
    )
    unit = np.stack(
        (np.sin(theta) * np.cos(phi), np.sin(theta) * np.sin(phi), np.cos(theta)),
        axis=-1,
    )
    quads = [
        (
            i * sides + j,
            (i + 1) * sides + j,
            (i + 1) * sides + (j + 1) % sides,
            i * sides + (j + 1) % sides,
        )
        for i in range(rings)
        for j in range(sides)
    ]
    return unit.reshape(-1, 3), np.asarray(triangles(quads))


class Molecule:
    def __init__(self, path, spec, *, studio=False):
        self.path = path
        self.version = file_version(path)
        s = load_structure(path, spec, allow_dna=True, allow_untraced=studio)
        if self.version != file_version(path):
            raise ValueError("The structure changed during import. Reload the file.")
        self._load(s)

    @classmethod
    def from_snapshot(cls, data):
        """View the original coordinate frame without reopening the input file."""
        from molviz.structures import Atom, Structure

        modified = set(data.get("modified_serials", ()))
        atoms = [Atom(*row, modified=row[0] in modified) for row in data["atoms"]]
        residues = {a.residue: a for a in atoms if not a.hetero and a.name == "CA"}
        chains = tuple(dict.fromkeys(a.chain for a in residues.values()))
        points = np.array([a.xyz for a in atoms])
        bounds = tuple(points.min(axis=0)), tuple(points.max(axis=0))
        obj = cls.__new__(cls)
        obj.path = obj.version = None
        obj._load(Structure(atoms, residues, chains, data["bonds"], bounds, tuple(data["center"])))
        return obj

    def _load(self, s):
        self.structure = s
        self.segments = list(s.segments(4.6))
        self.dna_segments = []
        self.dna = [a for a in s.atoms if not a.hetero and a.name in ("C4'", "C4*")]
        dna_segment = []
        for atom in self.dna:
            if not dna_segment or not adjacent(dna_segment[-1], atom, 8.5):
                dna_segment = []
                self.segments.append(dna_segment)
                self.dna_segments.append(dna_segment)
            dna_segment.append(atom)
        self.ligands = [
            a for a in s.atoms if a.hetero and a.resname not in ("HOH", "WAT", "DOD")
        ]
        traced = {a.chain for a in (*s.residues.values(), *self.dna)}
        self.untraced = [a for a in s.atoms if not a.hetero and a.chain not in traced]
        self.anchors = list(s.residues.values()) + self.dna + self.ligands + self.untraced
        self.points = np.array([a.xyz for a in self.anchors])

        self.mesh = self.guide()

    def guide(self, representation=None, palette=None, ligand_tint=None):
        s = self.structure
        chains = list(dict.fromkeys([*s.chains, *(a.chain for a in self.dna)]))
        vertices, indices, colors = [], [], []
        size = 0

        def add(verts, tris, color):
            nonlocal size
            vertices.append(np.asarray(verts))
            indices.append(np.asarray(tris) + size)
            colors.append(np.broadcast_to(color, (len(verts), 3)))
            size += len(verts)

        ball, faces = sphere()
        # Low-resolution companion to Blender's swept ribbon. The CA trace,
        # helix heuristic and ring frames are shared with the scene compiler.
        # Keep large assemblies light, and smooth the close-up guide for small structures.
        small = len(self.anchors) <= 900
        sides = 14 if small else 8
        guide = dict(
            cutoff=5.6,
            subdiv=6 if small else 3,
            style="cartoon",
            width=2.35,
            thickness=0.42,
            loop_radius=0.42,
            color={"scheme": "uniform"},
        )
        if representation and representation["style"] in ("cartoon", "ribbon"):
            guide = dict(representation, subdiv=min(representation["subdiv"], 6 if small else 4))
        segments = self.segments
        if representation:
            segments = list(s.segments(representation["gap"]))
            if representation.get("project") == "dna_rails" or representation["style"] == "surface":
                segments.extend(self.dna_segments)
        for segment in segments:
            tint = CHAIN_COLORS[chains.index(segment[0].chain) % len(CHAIN_COLORS)]
            if palette:
                tint = palette[0]
            if len(segment) == 1:
                add(ball * 0.5 + segment[0].xyz, faces, tint)
            else:
                style = guide if segment[0].name == "CA" else dict(
                    guide, style="cartoon", cutoff=0, loop_radius=.5
                )
                verts, tris, bands = guide_backbone(
                    [a.xyz for a in segment], style, len(palette) if palette else 1,
                    chains.index(segment[0].chain), sides=sides,
                )
                if palette:
                    tint = np.repeat([palette[i] for i in bands], sides, axis=0)
                add(verts, tris, tint)
        ligands = self.ligands + self.untraced
        if representation is not None:
            ligands = s.ligand_atoms(representation["ligand"], representation.get("ligand_atom"))
        positions = {a.serial: np.array(a.xyz) for a in ligands}
        for atom in ligands:
            add(
                ball * (0.65 if atom.element.upper() == "FE" else 0.50) + atom.xyz,
                faces,
                ligand_tint or ELEMENT_COLORS.get(atom.element.upper(), (180, 163, 198)),
            )
        for a, b in s.bonds:
            if a not in positions or b not in positions:
                continue
            start, end = positions[a], positions[b]
            delta = end - start
            if np.linalg.norm(delta) < 1e-6:
                continue
            axis = delta / np.linalg.norm(delta)
            side = np.cross(axis, np.eye(3)[np.argmin(abs(axis))])
            side /= np.linalg.norm(side)
            angle = np.arange(8) * 2 * np.pi / 8
            ring = 0.16 * (
                np.cos(angle)[:, None] * side
                + np.sin(angle)[:, None] * np.cross(axis, side)
            )
            add(
                np.vstack((start + ring, end + ring)),
                triangles([(j, (j + 1) % 8, (j + 1) % 8 + 8, j + 8) for j in range(8)]),
                ligand_tint or (186, 161, 127),
            )
        return mesh_arrays(np.concatenate(vertices), np.concatenate(indices), np.concatenate(colors))


def mesh_arrays(vertices, indices, colors):
    verts = np.ascontiguousarray(vertices, dtype=np.float32)
    idx = np.ascontiguousarray(indices, dtype=np.uint32)
    normals = np.zeros_like(verts)
    a, b, c = verts[idx].transpose(1, 0, 2)
    face_normals = np.cross(b - a, c - a)
    for column in idx.T:
        np.add.at(normals, column, face_normals)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
    return Mesh(
        verts,
        normals,
        np.ascontiguousarray(colors, dtype=np.uint8),
        idx,
    )
