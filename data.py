"""PDB selection and geometry in angstroms, independent of Blender."""

import math
import re
from collections import defaultdict
from dataclasses import dataclass, replace
from itertools import groupby
from pathlib import Path


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def scale(v, n):
    return tuple(x * n for x in v)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def unit(v):
    length = math.sqrt(dot(v, v))
    if length < 1e-9:
        raise ValueError("Degenerate backbone tangent; inspect coincident coordinates")
    return scale(v, 1 / length)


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


def _pdb_selection(path, spec):
    atoms = {}
    bonds = set()
    model, segment = 1, 0
    for i, line in enumerate(Path(path).read_text(encoding="ascii").splitlines(), 1):
        tag = line[:6].strip()
        try:
            if tag == "MODEL":
                model = int(line[10:14])
            elif tag == "ENDMDL":
                model = None
            elif tag == "CONECT" and model in (None, spec["model"]):
                ids = [
                    int(line[j : j + 5])
                    for j in range(6, len(line.rstrip()), 5)
                    if line[j : j + 5].strip()
                ]
                bonds.update(tuple(sorted((ids[0], n))) for n in ids[1:] if n != ids[0])
            elif model == spec["model"] and tag == "TER":
                segment += 1
            elif model == spec["model"] and tag in ("ATOM", "HETATM"):
                chain, alt = line[21], line[16]
                if spec["chain"] not in ("*", chain) or alt not in (
                    " ",
                    spec["altloc"],
                ):
                    continue
                xyz = tuple(float(line[k : k + 8]) for k in (30, 38, 46))
                if not all(map(math.isfinite, xyz)):
                    raise ValueError("nonfinite coordinates")
                name = line[12:16].strip()
                atom = Atom(
                    int(line[6:11]),
                    name,
                    line[17:20].strip(),
                    chain,
                    int(line[22:26]),
                    line[26].strip(),
                    segment,
                    tag == "HETATM",
                    line[76:78].strip() or name[0],
                    xyz,
                )
                key = atom.residue, atom.resname, atom.name
                if key not in atoms or alt != " ":
                    atoms[key] = atom
        except (ValueError, IndexError) as err:
            raise ValueError(f"{path}:{i}: check PDB columns ({err})") from err
    return atoms, bonds


def _cif_tokens(stream):
    """Yield (text, quoted) tokens. Quoted control words remain ordinary values."""
    quoted_token = re.compile(r"""'(.*?)'(?=\s|$)|"(.*?)"(?=\s|$)|(\S+)""")
    for line in stream:
        if line.startswith(";"):
            block = [line[1:].rstrip("\r\n")]
            for line in stream:
                if line.startswith(";"):
                    break
                block.append(line.rstrip("\r\n"))
            else:
                raise ValueError("Unterminated mmCIF text field")
            yield "\n".join(block), True
            continue
        for match in quoted_token.finditer(line):
            value = match.group(match.lastindex)
            if match.lastindex == 3 and value.startswith("#"):
                break
            yield value, match.lastindex != 3


def _cif_rows(stream):
    tokens = iter(_cif_tokens(stream))
    token = next(tokens, None)
    while token:
        if token != ("loop_", False):
            token = next(tokens, None)
            continue
        columns = []
        token = next(tokens, None)
        while token and not token[1] and token[0].startswith("_"):
            columns.append(token[0].lower())
            token = next(tokens, None)
        if not columns:
            raise ValueError("mmCIF loop has no columns")
        category = columns[0].split(".")[0]
        names = [key.partition(".")[2] for key in columns]
        row = []
        while token:
            word, quoted = token
            if not quoted and (
                word.startswith(("_", "data_", "save_"))
                or word in ("loop_", "stop_", "global_")
            ):
                break
            row.append(word)
            if len(row) == len(names):
                if category in ("_atom_site", "_chem_comp_bond"):
                    yield category, dict(zip(names, row))
                row.clear()
            token = next(tokens, None)
        if row:
            raise ValueError(f"Incomplete row in mmCIF {category}")


def _cif_selection(path, spec):
    atoms, templates = {}, defaultdict(list)

    def field(row, *keys, default=""):
        return next(
            (row[k] for k in keys if row.get(k) not in (None, ".", "?")), default
        )

    with Path(path).open(encoding="utf8") as stream:
        for category, row in _cif_rows(stream):
            if category == "_chem_comp_bond":
                templates[row["comp_id"]].append((row["atom_id_1"], row["atom_id_2"]))
                continue
            chain = field(row, "auth_asym_id", "label_asym_id")
            alt = field(row, "label_alt_id")
            if (
                int(field(row, "pdbx_pdb_model_num", default="1")) != spec["model"]
                or spec["chain"] not in ("*", chain)
                or alt not in ("", spec["altloc"])
            ):
                continue
            try:
                coords = tuple(float(row["cartn_" + axis]) for axis in "xyz")
                if not all(map(math.isfinite, coords)):
                    raise ValueError("nonfinite coordinates")
                atom = Atom(
                    int(row["id"]),
                    field(row, "label_atom_id", "auth_atom_id"),
                    field(row, "label_comp_id", "auth_comp_id"),
                    chain,
                    int(field(row, "auth_seq_id", "label_seq_id")),
                    field(row, "pdbx_pdb_ins_code"),
                    field(row, "label_asym_id"),
                    row["group_pdb"] == "HETATM",
                    row["type_symbol"].upper(),
                    coords,
                )
            except (KeyError, ValueError) as exc:
                raise ValueError(
                    f"Invalid mmCIF atom_site row {row.get('id')}: {exc}"
                ) from exc
            key = atom.residue, atom.resname, atom.name
            if key not in atoms or alt:
                atoms[key] = atom
    groups = defaultdict(dict)
    for atom in atoms.values():
        if atom.hetero:
            groups[atom.residue, atom.resname][atom.name] = atom.serial
    bonds = set()
    for (_, resname), members in groups.items():
        for a, b in templates[resname]:
            if a in members and b in members and a != b:
                bonds.add(tuple(sorted((members[a], members[b]))))
    return atoms, bonds


def load_structure(path, spec, *, allow_dna=False):
    if spec["source"] == "map":
        return load_map(path, spec)
    reader = _cif_selection if spec["source"] == "mmcif" else _pdb_selection
    atoms, bonds = reader(path, spec)
    backbone = [a for a in atoms.values() if not a.hetero and a.name == "CA"]
    references = backbone
    if not references:
        sugars = [a for a in atoms.values() if not a.hetero and a.name in ("C4'", "C4*")
                      and a.resname in ("DA", "DC", "DG", "DT")]
        if sugars and not allow_dna:
            raise ValueError("DNA-only selection. Choose the DNA base rails recipe (bj_dna_v1) to render it.")
        references = sugars
    if not references:
        raise ValueError("No protein CA atoms; check the PDB, model, chain and altloc")
    center = tuple(
        sum(axis) / len(references) for axis in zip(*(a.xyz for a in references))
    )
    selected = [replace(a, xyz=sub(a.xyz, center)) for a in atoms.values()]
    ids = {a.serial for a in selected}
    if len(ids) != len(selected):
        raise ValueError("Duplicate atom serials in selected PDB model")
    residues = {a.residue: a for a in selected if not a.hetero and a.name == "CA"}
    axes = list(zip(*(a.xyz for a in selected)))
    return Structure(
        selected,
        residues,
        tuple(dict.fromkeys(a.chain for a in references)),
        sorted(b for b in bonds if set(b) <= ids),
        (tuple(map(min, axes)), tuple(map(max, axes))),
        center,
    )


def load_recipe_structure(path, recipe):
    spec = recipe["data"]
    rep = recipe["represent"]
    structure = load_structure(path, spec, allow_dna=rep.get("project") == "dna_rails")
    if rep.get("project") != "deposited_ensemble":
        return structure
    structure.conformers = {}
    with Path(path).open(encoding="utf8") as stream:
        if spec["source"] == "mmcif":
            models = set()
            for category, row in _cif_rows(stream):
                if category == "_atom_site":
                    value = row.get("pdbx_pdb_model_num")
                    models.add(1 if value in (None, ".", "?") else int(value))
        else:
            models = {int(line[10:14]) for line in stream if line.startswith("MODEL ")}
    reader = _cif_selection if spec["source"] == "mmcif" else _pdb_selection
    for model in sorted(models - {spec["model"]}):
        selected, _ = reader(path, dict(spec, model=model))
        cas = {a.residue: a for a in selected.values() if not a.hetero and a.name == "CA"}
        segments = []
        for original in structure.segments(rep["gap"]):
            points = []
            for ref in original:
                atom = cas.get(ref.residue)
                if not atom or atom.resname != ref.resname:
                    points = []
                    continue
                point = sub(atom.xyz, structure.center)
                if not points or not .01 < math.dist(point, points[-1]) <= rep["gap"]:
                    points = []
                    segments.append(points)
                points.append(point)
        if segments:
            structure.conformers[model] = segments
        if len(structure.conformers) == rep["alternate_models"]:
            break
    return structure


def helix_runs(points, cutoff):
    """Inclusive runs inferred from consecutive short i to i+3 CA distances."""
    hits = [
        i
        for i in range(len(points) - 3)
        if math.dist(points[i], points[i + 3]) < cutoff
    ]
    runs = []
    for _, group in groupby(enumerate(hits), key=lambda pair: pair[1] - pair[0]):
        span = [idx for _, idx in group]
        if len(span) >= 3:
            start, end = span[0], span[-1] + 3
            if runs and start <= runs[-1][1]:
                runs[-1] = runs[-1][0], end
            else:
                runs.append((start, end))
    return runs


def catmull_rom(points, subdiv):
    out = []
    for i in range(len(points) - 1):
        p, a, b, q = (
            points[max(0, min(len(points) - 1, j))] for j in (i - 1, i, i + 1, i + 2)
        )
        for j in range(subdiv):
            t = j / subdiv
            out.append(
                tuple(
                    0.5
                    * (
                        2 * y
                        + (-x + z) * t
                        + (2 * x - 5 * y + 4 * z - w) * t * t
                        + (-x + 3 * y - 3 * z + w) * t**3
                    )
                    for x, y, z, w in zip(p, a, b, q)
                )
            )
    return out + [points[-1]]


def sweep(points, profiles):
    """Parallel transport with discrete minimal rotation between adjacent tangents."""
    verts, faces = [], []
    sides = len(profiles[0])
    old = None
    for i, (point, profile) in enumerate(zip(points, profiles)):
        tangent = unit(sub(points[min(i + 1, len(points) - 1)], points[max(0, i - 1)]))
        if old is None:
            axis = min(
                ((1, 0, 0), (0, 1, 0), (0, 0, 1)), key=lambda v: abs(dot(v, tangent))
            )
            u = unit(cross(tangent, axis))
        else:
            k = cross(old, tangent)
            d = dot(old, tangent)
            if d > -0.99999:
                u = add(add(u, cross(k, u)), scale(cross(k, cross(k, u)), 1 / (1 + d)))
            u = unit(sub(u, scale(tangent, dot(u, tangent))))
        old = tangent
        v = cross(tangent, u)
        verts.extend(add(point, add(scale(u, x), scale(v, y))) for x, y in profile)
        if i:
            base = i * sides
            for j in range(sides):
                h = (j + 1) % sides
                faces.append((base - sides + j, base - sides + h, base + h, base + j))
    faces.extend(
        [tuple(reversed(range(sides))), tuple(range(len(verts) - sides, len(verts)))]
    )
    return verts, faces


def backbone_mesh(atoms, spec, palette_size, chain_index, sides=12):
    """Sweep one continuous backbone with one material index per ring."""
    runs = helix_runs(atoms, spec["cutoff"])
    helix = {i for a, b in runs for i in range(a, b + 1)}
    subdiv = spec["subdiv"]
    path = catmull_rom(atoms, subdiv)
    profiles, colors = [], []
    for k in range(len(path)):
        i = min(len(atoms) - 1, (k + subdiv // 2) // subdiv)
        wide = spec["style"] == "ribbon" or i in helix
        radius = spec["loop_radius"]
        w, h = (
            (spec["width"] / 2, spec["thickness"] / 2)
            if wide
            else (radius, radius)
        )
        exp = 0.52 if wide else 1
        profile = []
        for j in range(sides):
            x, y = math.cos(math.tau * j / sides), math.sin(
                math.tau * j / sides
            )
            profile.append(
                (
                    w * math.copysign(abs(x) ** exp, x),
                    h * math.copysign(abs(y) ** exp, y),
                )
            )
        profiles.append(profile)
        scheme = spec["color"]["scheme"]
        index = {
            "chain": chain_index,
            "uniform": 0,
            "sequence": i * palette_size // len(atoms),
            "secondary": int(i in helix),
        }[scheme]
        colors.append(index % palette_size)
    verts, faces = sweep(path, profiles)
    return verts, faces, colors


def load_map(path, spec):
    """Contour an orthogonal MRC grid in its deposited physical coordinate system."""
    try:
        import mrcfile
    except ModuleNotFoundError as exc:
        if exc.name != "mrcfile":
            raise
        import os
        import sys

        site = os.environ.get("MOLVIZ_MAP_SITE")
        if not site:
            raise ValueError("Install the Blender map reader with bash setup.sh.") from exc
        sys.path.append(site)
        try:
            import mrcfile
        finally:
            sys.path.pop()
    if mrcfile.__version__ != "1.4.3":
        raise ValueError("Install mrcfile 1.4.3 using the Blender map lock.")
    level = spec["isovalue"]
    stride = spec["stride"]
    with mrcfile.mmap(str(path), mode="r") as handle:
        h = handle.header
        order = tuple(int(i) - 1 for i in (h.mapc, h.mapr, h.maps))
        space = tuple(float(handle.voxel_size[k]) for k in "xyz")
        angles = [float(h.cellb[k]) for k in ("alpha", "beta", "gamma")]
        if (
            sorted(order) != [0, 1, 2]
            or not all(math.isfinite(n) and n > 0 for n in space)
            or not all(abs(a - 90) < 1e-3 for a in angles)
        ):
            raise ValueError(
                "Supply an orthogonal MRC grid with positive voxel spacing and distinct mapped axes."
            )
        origin = list(map(float, (h.origin.x, h.origin.y, h.origin.z)))
        if any(not math.isfinite(x) for x in origin):
            raise ValueError("Nonfinite MRC origin.")
        if not any(origin):
            for storage_axis, start in enumerate((h.nxstart, h.nystart, h.nzstart)):
                axis = order[storage_axis]
                origin[axis] = int(start) * space[axis]
        if handle.data.ndim != 3 or handle.data.dtype.kind not in "fiu":
            raise ValueError("Supply one scalar 3D MRC volume.")
        grid = handle.data[::stride, ::stride, ::stride]
        if any(n < 2 for n in grid.shape) or grid.size > 256**3:
            raise ValueError(
                "Adjust data.stride so the sampled grid has 2 or more points per axis and at most 256³ points."
            )
        low, high = float(grid.min()), float(grid.max())
        if not math.isfinite(low) or not math.isfinite(high) or not low < level < high:
            raise ValueError(
                f"Choose an isovalue strictly inside the finite sampled data range [{low}, {high}]."
            )
        inside = grid >= level
        corners = (
            (0, 0, 0),
            (0, 0, 1),
            (0, 1, 0),
            (0, 1, 1),
            (1, 0, 0),
            (1, 0, 1),
            (1, 1, 0),
            (1, 1, 1),
        )
        # Compare each cell's corners with its first corner, then visit only crossing cells.
        mask = inside[:-1, :-1, :-1].copy()
        mask.fill(False)
        for z, y, x in corners[1:]:
            mask |= (
                inside[
                    z : z + grid.shape[0] - 1,
                    y : y + grid.shape[1] - 1,
                    x : x + grid.shape[2] - 1,
                ]
                != inside[:-1, :-1, :-1]
            )
        if int(mask.sum()) > 1_000_000:
            raise ValueError(
                "The contour exceeds the mesh budget. Increase data.stride or change the isovalue."
            )
        verts, faces, edges = [], [], {}
        tetrahedra = (
            (0, 1, 3, 7),
            (0, 3, 2, 7),
            (0, 2, 6, 7),
            (0, 6, 4, 7),
            (0, 4, 5, 7),
            (0, 5, 1, 7),
        )
        for cell in zip(*mask.nonzero()):
            indices = [
                tuple(int(a + b) for a, b in zip(cell, delta)) for delta in corners
            ]
            values = [float(grid[idx]) for idx in indices]
            coords = []
            for idx in indices:
                xyz = origin.copy()
                for storage_axis, n in enumerate(reversed(idx)):
                    axis = order[storage_axis]
                    xyz[axis] += n * stride * space[axis]
                coords.append(tuple(xyz))

            def vertex(i, j):
                key = tuple(sorted((indices[i], indices[j])))
                if values[i] == level:
                    key = (indices[i], indices[i])
                elif values[j] == level:
                    key = (indices[j], indices[j])
                if key not in edges:
                    factor = (level - values[i]) / (values[j] - values[i])
                    edges[key] = len(verts)
                    verts.append(
                        add(coords[i], scale(sub(coords[j], coords[i]), factor))
                    )
                return edges[key]

            for tet in tetrahedra:
                upper = [i for i in tet if values[i] >= level]
                lower = [i for i in tet if values[i] < level]
                if not upper or not lower:
                    continue
                if len(upper) == 2:
                    a, b = upper
                    c, d = lower
                    poly = [vertex(a, c), vertex(a, d), vertex(b, d), vertex(b, c)]
                else:
                    one, three = (upper, lower) if len(upper) == 1 else (lower, upper)
                    poly = [vertex(one[0], j) for j in three]
                outward = sub(coords[lower[0]], coords[upper[0]])
                for j in range(1, len(poly) - 1):
                    a, b, c = poly[0], poly[j], poly[j + 1]
                    n = cross(sub(verts[b], verts[a]), sub(verts[c], verts[a]))
                    if dot(n, n) > 1e-20:
                        faces.append((a, b, c) if dot(n, outward) > 0 else (a, c, b))
        if not faces:
            raise ValueError(
                "This contour has no non-degenerate triangles. Adjust the level."
            )
        axes = list(zip(*verts))
        center = tuple((min(a) + max(a)) / 2 for a in axes)
        bounds = (
            sub(tuple(map(min, axes)), center),
            sub(tuple(map(max, axes)), center),
        )
        info = dict(
            shape_zyx=list(grid.shape),
            axes_crs=list(order),
            voxel_size=space,
            origin_xyz=origin,
            range=[low, high],
            isovalue=level,
            stride=stride,
        )
    return Structure(
        [],
        {},
        (),
        [],
        bounds,
        center,
        density=([sub(v, center) for v in verts], faces, info),
    )
