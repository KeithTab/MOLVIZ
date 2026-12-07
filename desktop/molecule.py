"""Build the interactive molecular guide from the compiler's selected atoms."""

from dataclasses import dataclass

import numpy as np

from molviz.data import backbone_mesh, load_structure
from molviz.project_geometry import adjacent, nucleotides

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
    def __init__(self, path, spec):
        self.path = path
        self.version = self.file_version()
        self.structure = s = load_structure(path, spec, allow_dna=True)
        if self.version != self.file_version():
            raise ValueError("The structure changed during import. Reload the file.")
        self.segments = list(s.segments(4.6))
        self.dna = [r["C4'"] for r in nucleotides(s.atoms)]
        dna_segment = []
        for atom in self.dna:
            if not dna_segment or not adjacent(dna_segment[-1], atom, 8.5):
                dna_segment = []
                self.segments.append(dna_segment)
            dna_segment.append(atom)
        chains = list(dict.fromkeys([*s.chains, *(a.chain for a in self.dna)]))
        self.ligands = [
            a for a in s.atoms if a.hetero and a.resname not in ("HOH", "WAT", "DOD")
        ]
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
        guide = dict(
            cutoff=5.6,
            subdiv=3,
            style="cartoon",
            width=2.35,
            thickness=0.42,
            loop_radius=0.42,
            color={"scheme": "uniform"},
        )
        for segment in self.segments:
            tint = CHAIN_COLORS[chains.index(segment[0].chain) % len(CHAIN_COLORS)]
            if len(segment) == 1:
                add(ball * 0.5 + segment[0].xyz, faces, tint)
            else:
                verts, polygons, _ = backbone_mesh(
                    [a.xyz for a in segment], guide if segment[0].name == "CA" else dict(guide, cutoff=0, loop_radius=.5), 1, 0, sides=8
                )
                add(verts, triangles(polygons), tint)
        positions = {a.serial: np.array(a.xyz) for a in self.ligands}
        for atom in self.ligands:
            add(
                ball * (0.65 if atom.element.upper() == "FE" else 0.50) + atom.xyz,
                faces,
                ELEMENT_COLORS.get(atom.element.upper(), (180, 163, 198)),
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
                (186, 161, 127),
            )
        verts = np.ascontiguousarray(np.concatenate(vertices), dtype=np.float32)
        idx = np.ascontiguousarray(np.concatenate(indices), dtype=np.uint32)
        normals = np.zeros_like(verts)
        a, b, c = verts[idx].transpose(1, 0, 2)
        face_normals = np.cross(b - a, c - a)
        for column in idx.T:
            np.add.at(normals, column, face_normals)
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
        self.mesh = Mesh(
            verts,
            normals,
            np.ascontiguousarray(np.concatenate(colors), dtype=np.uint8),
            idx,
        )
        self.anchors = list(s.residues.values()) + self.dna + self.ligands
        self.points = np.array([a.xyz for a in self.anchors])

    def file_version(self):
        stat = self.path.stat()
        return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns
