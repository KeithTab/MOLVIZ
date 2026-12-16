"""Data-bound, deterministic mesh layers shared by Blender and the source audit."""

import math
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import groupby, product

from molviz.local_studio.compiler import SCHEMA
from molviz.structures import VDW
from molviz.geometry import add, backbone_mesh, catmull_rom, envelope, scale, sub, sweep
from molviz.geometry.backend import EnvelopeBudgetError


MAX_SPACING = next(rule["properties"]["spacing"]["maximum"]
                   for rule in SCHEMA["$defs"]["layer"]["oneOf"]
                   if "spacing" in rule["properties"])


@dataclass
class LayerMesh:
    vertices: list = field(default_factory=list)
    faces: list = field(default_factory=list)
    anchors: list = field(default_factory=list)
    serials: list = field(default_factory=list)
    guides: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    def extend(self, verts, faces):
        offset = len(self.vertices)
        self.vertices.extend(verts)
        self.faces.extend(tuple(offset + v for v in face) for face in faces)

    def report(self, layer):
        result = dict(kind=layer["kind"], atoms=len(self.serials),
                      vertices=len(self.vertices), faces=len(self.faces))
        if self.guides:
            result["distances_angstrom"] = self.guides
        if self.notes:
            result["notes"] = self.notes
        return result


def neighbors(atoms, anchors, radius):
    """Yield atom pairs within radius, without assuming any chemical interaction."""
    def cell(atom):
        return tuple(math.floor(n / radius) for n in atom.xyz)

    bins = defaultdict(list)
    for other in anchors:
        bins[cell(other)].append(other)
    for atom in atoms:
        around = ((i - 1, i, i + 1) for i in cell(atom))
        for key in product(*around):
            for other in bins.get(key, ()):
                distance = math.dist(atom.xyz, other.xyz)
                if distance <= radius:
                    yield atom, other, distance


def select_atoms(structure, sel, ligand, notes):
    """Use author residue numbers and keep every insertion code in the interval."""
    scope = sel["scope"]
    if scope == "ligand":
        atoms = ligand
    elif scope == "backbone":
        atoms = structure.residues.values()
    else:
        atoms = [a for a in structure.atoms if not a.hetero and a.residue in structure.residues]
    chosen = [
        a for a in atoms if sel.get("chain", "*") in ("*", a.chain)
        and sel.get("start", a.seq) <= a.seq <= sel.get("end", a.seq)
    ]
    if scope != "site" or not chosen:
        return chosen
    if not ligand:
        notes.append("Site centered on the central protein residue because no ligand is shown.")
    near = {a.residue for a, _, _ in neighbors(
        chosen, ligand or [structure.central_residue()], sel["radius"])}
    return [a for a in chosen if a.residue in near]


def circle(radius, sides=10):
    return [(radius * math.cos(math.tau * i / sides), radius * math.sin(math.tau * i / sides))
            for i in range(sides)]


def profile_sweep(points, subdivisions, layer):
    """Rotate a convex cross-section inside the transported frame of each ring."""
    path = catmull_rom(points, subdivisions)
    rings = []
    for i in range(len(path)):
        t = i / (len(path) - 1)
        size = (1 - t) * layer["start_scale"] + t * layer["end_scale"]
        angle = math.radians(layer["twist"]) * t
        u, v = math.cos(angle), math.sin(angle)
        ring = []
        for x, y in layer["section"]:
            x *= .5 * layer["width"] * size
            y *= .5 * layer["thickness"] * size
            ring.append((u * x - v * y, v * x + u * y))
        rings.append(ring)
    return sweep(path, rings)


def select_paths(mesh, atoms, structure, gap):
    residues = {a.residue for a in atoms}
    for segment in structure.segments(gap):
        # Split whenever an intervening residue was excluded by a spatial selection.
        for include, run in groupby(segment, key=lambda a: a.residue in residues):
            if not include:
                continue
            group = list(run)
            if len(group) < 2:
                continue
            mesh.serials.extend(a.serial for a in group)
            mesh.anchors.append([a.xyz for a in group])


def sweep_paths(mesh, layer):
    for points in mesh.anchors:
        if layer["kind"] == "trace":
            path = catmull_rom(points, layer["subdiv"])
            mesh.extend(*sweep(path, [circle(layer["radius"])] * len(path)))
        elif layer["kind"] == "profile":
            # Keep a full turn on a short span visible, even in the coarse guide.
            spans = len(points) - 1
            steps = max(layer["subdiv"], math.ceil(abs(layer["twist"]) / (30 * spans)))
            if len(mesh.vertices) + (spans * steps + 1) * len(layer["section"]) > 1_000_000:
                raise ValueError("Select fewer residues for the profile layer.")
            mesh.extend(*profile_sweep(points, steps, layer))
        else:
            spec = dict(style="ribbon", subdiv=layer["subdiv"], cutoff=0, loop_radius=.5,
                        width=layer["width"], thickness=layer["thickness"],
                        color={"scheme": "uniform"})
            vertices, faces, _ = backbone_mesh(points, spec, 1, 0)
            mesh.extend(vertices, faces)


def atom_glyphs(mesh, size):
    """A shared unit sphere tessellation, batched into one mesh per material."""
    rings, sides = 7, 12
    unit = [(0., 0., -1.)]
    faces = []
    for j in range(1, rings):
        phi = math.pi * j / rings
        unit.extend((x, y, -math.cos(phi)) for x, y in circle(math.sin(phi), sides))
    end = len(unit)
    unit.append((0., 0., 1.))
    for i in range(sides):
        a, b = 1 + i, 1 + (i + 1) % sides
        faces.append((0, b, a))
        for _ in range(rings - 2):
            faces.append((a, b, b + sides, a + sides))
            a, b = a + sides, b + sides
        faces.append((a, b, end))
    for point, radius in mesh.anchors:
        mesh.extend((add(point, scale(v, radius * size)) for v in unit), faces)


def select_distances(mesh, atoms, ligand, layer):
    """One nearest heavy-atom pair per residue. Never label a guide as a bond."""
    closest = {}
    def heavy(group):
        return [a for a in group if a.element.upper() not in ("H", "D")]
    for a, b, dist in neighbors(heavy(atoms), heavy(ligand), layer["cutoff"]):
        if dist <= .01:
            continue
        key = dist, a.serial, b.serial
        if a.residue not in closest or key < closest[a.residue][0]:
            closest[a.residue] = key, a, b
    for (dist, _, _), a, b in sorted(closest.values())[:layer["limit"]]:
        mesh.guides.append(dict(protein=a.serial, ligand=b.serial, distance=round(dist, 5)))
        mesh.serials.extend([a.serial, b.serial])
        mesh.anchors.append((a.xyz, b.xyz))


def distance_guides(mesh, radius):
    profile = circle(radius, 8)
    for a, b in mesh.anchors:
        dist = math.dist(a, b)
        step = scale(sub(b, a), 1 / dist)
        count = max(3, round(dist / .53))
        for i in range(count):
            points = [add(a, scale(step, dist * (i + t) / count)) for t in (.18, .82)]
            mesh.extend(*sweep(points, [profile, profile]))


def shape_settings(layer, rep):
    """Only appearance varies on replay. The chosen atoms and pairs stay fixed."""
    shape = {key: value for key, value in layer.items()
             if key not in ("id", "selection", "material", "limit", "cutoff")}
    if layer["kind"] in ("trace", "profile", "ribbon"):
        shape["subdiv"] = rep["subdiv"]
    return shape


def shape_mesh(mesh, shape):
    """Build from selected points. Shared verbatim by the compiler and Blender export."""
    kind = shape["kind"]
    if kind in ("trace", "ribbon", "profile"):
        sweep_paths(mesh, shape)
    elif kind == "atoms":
        atom_glyphs(mesh, shape["scale"])
    elif kind == "distances":
        distance_guides(mesh, shape["radius"])
    elif kind == "envelope":
        mesh.vertices, mesh.faces = envelope(
            mesh.anchors, shape["spacing"], shape["sigma"], shape["level"]
        )
    else:
        raise ValueError(f"Unknown layer type {kind}.")


def _fit_envelope(mesh, layer, remaining):
    """Try the requested grid first. Only update the working layer on success."""
    original = spacing = layer["spacing"]
    while True:
        try:
            vertices, faces = envelope(mesh.anchors, spacing, layer["sigma"], layer["level"])
            if len(vertices) > remaining:
                raise EnvelopeBudgetError("The combined layer vertex budget was exceeded.")
        except EnvelopeBudgetError as error:
            if spacing >= MAX_SPACING:
                raise EnvelopeBudgetError(
                    f"Layer {layer['id']} exceeds the mesh budget even at {MAX_SPACING:g} Å. "
                    "Narrow its selection or remove a layer."
                ) from error
            spacing = min(MAX_SPACING, math.ceil(spacing * 130) / 100)
            continue
        if spacing != original:
            if not faces:
                raise ValueError(f"Layer {layer['id']} has no surface on a coarser grid. Narrow its selection.")
            layer["spacing"] = spacing
            mesh.notes.append(f"Adjusted envelope spacing from {original:g} to {spacing:g} Å "
                              "to fit the mesh budget. Atom selection unchanged.")
        mesh.vertices, mesh.faces = vertices, faces
        return


def layer_meshes(structure, recipe, *, fit_envelopes=False):
    """Only assembly and the viewport may adapt a working copy. Audits are strict."""
    rep = recipe["represent"]
    ligand = structure.ligand_atoms(rep["ligand"], rep.get("ligand_atom"))
    total = 0
    for layer in recipe["design"]["layers"]:
        mesh = LayerMesh()
        atoms = select_atoms(structure, layer["selection"], ligand, mesh.notes)
        kind = layer["kind"]
        if kind in ("ribbon", "trace", "profile"):
            sides = len(layer["section"]) if kind == "profile" else 12
            if len({a.residue for a in atoms}) * rep["subdiv"] * sides > 1_000_000:
                raise ValueError("Select fewer residues for the backbone layer.")
            select_paths(mesh, atoms, structure, rep["gap"])
        elif kind == "distances":
            if not ligand:
                mesh.notes.append("Distance guides require a represented ligand.")
            else:
                select_distances(mesh, atoms, ligand, layer)
        elif atoms:
            mesh.serials = [a.serial for a in atoms]
            if kind == "atoms":
                if len(atoms) > 12_000:
                    raise ValueError("Select at most 12,000 atoms for a glyph layer.")
                mesh.anchors = [(a.xyz, VDW.get(a.element.upper(), 1.7)) for a in atoms]
            elif kind == "envelope":
                mesh.anchors = [a.xyz for a in atoms]
                mesh.notes.append("Illustrative Gaussian envelope from atom coordinates.")
        if mesh.anchors and kind == "envelope" and fit_envelopes:
            _fit_envelope(mesh, layer, 1_000_000 - total)
        elif mesh.anchors:
            shape_mesh(mesh, shape_settings(layer, rep))
        if not mesh.faces:
            if not mesh.notes or atoms:
                mesh.notes.append("No matching geometry. Layer skipped.")
        total += len(mesh.vertices)
        if total > 1_000_000:
            raise ValueError("Layers exceed one million vertices. Narrow the selection or increase spacing.")
        yield layer, mesh
