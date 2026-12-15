"""PDB selection and geometry in angstroms, independent of Blender."""

import math
import re
from collections import defaultdict
from dataclasses import dataclass, replace
from pathlib import Path

if __package__:
    from .geometry import (
        add, backbone_mesh, catmull_rom, contour_cells, contour_map, cross, dot,
        helix_runs, scale, sub, sweep, unit,
    )
else:
    from geometry import (
        add, backbone_mesh, catmull_rom, contour_cells, contour_map, cross, dot,
        helix_runs, scale, sub, sweep, unit,
    )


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


def _map_reader():
    """Prefer Studio's locked reader even if a separate Blender ships another version."""
    import os
    import sys

    site = os.environ.get("MOLVIZ_MAP_SITE")
    if site:
        sys.path.insert(0, site)
    try:
        import mrcfile
    except ModuleNotFoundError as exc:
        if exc.name != "mrcfile":
            raise
        raise ValueError("Install the Blender map reader with bash setup.sh.") from exc
    finally:
        if site:
            sys.path.remove(site)
    if mrcfile.__version__ != "1.4.3":
        raise ValueError("Install mrcfile 1.4.3 using the Blender map lock.")
    return mrcfile


def load_map(path, spec):
    """Contour an orthogonal MRC grid in its deposited physical coordinate system."""
    mrcfile = _map_reader()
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
        verts, faces = contour_map(grid, level, origin, space, order, stride)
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
