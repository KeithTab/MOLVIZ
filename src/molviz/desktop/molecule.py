"""Build the interactive molecular guide from the same atoms and traces used for rendering."""

from dataclasses import dataclass
from functools import cached_property

import numpy as np

from molviz.ai_studio.execution.bases import base_plates
from molviz.ai_studio.execution.molecular import BASE, ELEMENT, ROD_RADIUS, SINGLE_RADIUS, ball_sticks
from molviz.ai_studio.projects.inputs import load_selected
from molviz.structures import trace_indices
from molviz.structures.sources import file_version
from molviz.geometry import backbone_rings
from molviz.geometry.backend import sweep_arrays

CHAIN_COLORS = [
    (80, 197, 186),
    (239, 163, 94),
    (149, 159, 236),
    (197, 207, 121),
    (212, 144, 183),
]
ELEMENT_COLORS = {key: tuple(bytes.fromhex(rgb[1:])) for key, rgb in ELEMENT.items()}
BASE_COLORS = {key: tuple(bytes.fromhex(rgb[1:])) for key, rgb in BASE.items()}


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


def sphere(rings=6, sides=10):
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
        self.version = file_version(path)
        s = load_selected(path, spec)
        if self.version != file_version(path):
            raise ValueError("The structure changed during import. Reload the file.")
        self._load(s)

    @classmethod
    def from_snapshot(cls, data):
        """View the original coordinate frame without reopening the input file."""
        from molviz.structures import Atom, Structure

        modified = set(data.get("modified_serials", ()))
        labels = dict(data.get("label_sequences", ()))
        atoms = [Atom(*row, modified=row[0] in modified, label_seq=labels.get(row[0])) for row in data["atoms"]]
        residues = {a.residue: a for a in atoms if not a.hetero and a.name == "CA"}
        chains = tuple(dict.fromkeys(a.chain for a in residues.values()))
        points = np.array([a.xyz for a in atoms])
        bounds = tuple(points.min(axis=0)), tuple(points.max(axis=0))
        obj = cls.__new__(cls)
        obj.path = obj.version = None
        obj._load(Structure(atoms, residues, chains, data["bonds"], bounds, tuple(data["center"]),
                            chemistry=data.get("chemistry", {})))
        return obj

    def _load(self, s):
        self.structure = s
        self.dna = [a for a in s.atoms if not a.hetero and a.name in ("C4'", "C4*")]
        self.ligands = [
            a for a in s.atoms if a.hetero and a.resname not in ("HOH", "WAT", "DOD")
        ]
        traced = {a.chain for a in (*s.residues.values(), *self.dna)}
        self.untraced = [a for a in s.atoms if not a.hetero and a.chain not in traced]
        self.anchors = list(s.residues.values()) + self.dna + self.ligands + self.untraced

    @cached_property
    def mesh(self):
        return self.guide()

    def guide(self, form="auto"):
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

        ball, faces = sphere(12, 18) if len(self.anchors) <= 100 else sphere()
        angle = np.arange(8) * 2 * np.pi / 8
        tube = triangles([(j, (j + 1) % 8, (j + 1) % 8 + 8, j + 8) for j in range(8)])

        def rod(start, end, radius, color):
            start, end = np.asarray(start), np.asarray(end)
            length = np.linalg.norm(end - start)
            if length < 1e-6:
                return
            axis = (end - start) / length
            side = np.cross(axis, np.eye(3)[np.argmin(abs(axis))])
            side /= np.linalg.norm(side)
            ring = radius * (np.cos(angle)[:, None] * side + np.sin(angle)[:, None] * np.cross(axis, side))
            add(np.vstack((start + ring, end + ring)), tube, color)

        # Reduce tessellation on large assemblies while preserving the trace breaks.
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
        for chain, indices_in_trace in trace_indices(s.atoms, include_singletons=True):
            segment = [s.atoms[i] for i in indices_in_trace]
            tint = CHAIN_COLORS[chains.index(chain) % len(CHAIN_COLORS)]
            sugar = segment[0].name != "CA"
            if form == "trace" or sugar or len(segment) == 1:
                radius = .61 if form == "trace" else .58 if sugar else .5
                for site in segment:
                    add(ball * radius + site.xyz, faces, tint)
            if len(segment) > 1:
                style = guide
                if form == "trace":
                    style = dict(guide, cutoff=0, loop_radius=.28 * (1.36 if sugar else 1.))
                elif sugar:
                    style = dict(guide, cutoff=0, loop_radius=.48)
                verts, tris, _ = guide_backbone(
                    [a.xyz for a in segment], style, 1, chains.index(chain), sides=sides,
                )
                add(verts, tris, tint)
        if self.dna:
            for _, label, points, polygons, stem in base_plates(s.atoms):
                tint = BASE_COLORS.get(label, (164, 184, 197))
                add(points, triangles(polygons), tint)
                rod(*stem, .24, tint)
        ligands = self.ligands + self.untraced
        balls, rods = ball_sticks(ligands, s.bonds, s.chemistry.get("bond_orders"),
                                  space_fill=form == "atoms")
        for element, group in balls.items():
            color = ELEMENT_COLORS.get(element, (180, 163, 198))
            for atom, radius in group:
                add(ball * radius + atom.xyz, faces, color)
        for (element, order), spans in rods.items():
            radius = SINGLE_RADIUS if order == 1 else ROD_RADIUS
            color = ELEMENT_COLORS.get(element, (180, 163, 198))
            for start, end in spans:
                rod(start, end, radius, color)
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
