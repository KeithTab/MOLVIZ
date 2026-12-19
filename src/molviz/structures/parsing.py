"""Load PDB and mmCIF selections and their deposited conformers."""

import math
import re
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from molviz.geometry import sub
from .density import load_map
from .selection import Atom, Structure
from .secondary import Assignments


def _pdb_selection(path, spec, annotations=None):
    atoms = {}
    bonds = set()
    model, segment = 1, 0
    modifications = set()
    for i, line in enumerate(Path(path).read_text(encoding="ascii").splitlines(), 1):
        tag = line[:6].strip()
        try:
            if tag == "MODRES" and line[24:27].strip():
                modifications.add((line[12:15].strip(), line[16:17], line[18:22].strip(), line[22:23].strip()))
            elif annotations and tag in ("HELIX", "SHEET"):
                annotations.pdb(line, tag)
            elif tag == "MODEL":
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
                residue = line[17:20].strip()
                modified = tag == "HETATM" and (residue, chain, line[22:26].strip(), line[26].strip()) in modifications
                atom = Atom(
                    int(line[6:11]),
                    name,
                    residue,
                    chain,
                    int(line[22:26]),
                    line[26].strip(),
                    segment,
                    tag == "HETATM" and not modified,
                    line[76:78].strip() or name[0],
                    xyz, modified,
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


_RANGES = ("_struct_conf", "_struct_sheet_range")


def _cif_rows(stream, *, secondary=False):
    tokens = iter(_cif_tokens(stream))
    token = next(tokens, None)
    while token:
        if token != ("loop_", False):
            category = token[0].partition(".")[0].lower()
            if secondary and not token[1] and category in _RANGES:
                row = {}
                while token and not token[1] and token[0].lower().startswith(category + "."):
                    key = token[0].partition(".")[2].lower()
                    value = next(tokens, None)
                    if not value:
                        raise ValueError(f"Incomplete mmCIF field {key}")
                    row[key] = value[0]
                    token = next(tokens, None)
                if row:
                    yield category, row
                    continue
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
                if category in ("_atom_site", "_chem_comp_bond") or (secondary and category in _RANGES):
                    yield category, dict(zip(names, row))
                row.clear()
            token = next(tokens, None)
        if row:
            raise ValueError(f"Incomplete row in mmCIF {category}")


def _cif_selection(path, spec, annotations=None):
    atoms, templates = {}, defaultdict(list)

    def field(row, *keys, default=""):
        return next(
            (row[k] for k in keys if row.get(k) not in (None, ".", "?")), default
        )

    with Path(path).open(encoding="utf8") as stream:
        for category, row in _cif_rows(stream, secondary=annotations is not None):
            if category in _RANGES:
                annotations.cif(category, row)
                continue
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
                # label_seq_id points into the polymer sequence. Author numbers alone
                # are ambiguous because solvent and ions also have them.
                het = row["group_pdb"].upper() == "HETATM"
                seq = field(row, "label_seq_id")
                residue = field(row, "label_comp_id", "auth_comp_id")
                modified = (het and residue not in {"HOH", "DOD", "WAT"}
                            and seq.isdigit() and int(seq) > 0)
                atom = Atom(
                    int(row["id"]),
                    field(row, "label_atom_id", "auth_atom_id"),
                    residue,
                    chain,
                    int(field(row, "auth_seq_id", "label_seq_id")),
                    field(row, "pdbx_pdb_ins_code"),
                    field(row, "label_asym_id"),
                    het and not modified,
                    row["type_symbol"].upper(),
                    coords, modified,
                )
            except (KeyError, ValueError) as exc:
                raise ValueError(
                    f"Invalid mmCIF atom_site row {row.get('id')}: {exc}"
                ) from exc
            key = atom.residue, atom.resname, atom.name
            if key not in atoms or alt:
                atoms[key] = atom
                if annotations:
                    annotations.cif_atom(atom, row)
    groups = defaultdict(dict)
    for atom in atoms.values():
        if atom.hetero or atom.modified:
            groups[atom.residue, atom.resname][atom.name] = atom.serial
    bonds = set()
    for (_, resname), members in groups.items():
        for a, b in templates[resname]:
            if a in members and b in members and a != b:
                bonds.add(tuple(sorted((members[a], members[b]))))
    return atoms, bonds


def load_structure(path, spec, *, allow_dna=False, allow_untraced=False):
    if spec["source"] == "map":
        return load_map(path, spec)
    reader = _cif_selection if spec["source"] == "mmcif" else _pdb_selection
    annotations = Assignments()
    atoms, bonds = reader(path, spec, annotations)
    backbone = [a for a in atoms.values() if not a.hetero and a.name == "CA"]
    references = backbone
    if not references:
        sugars = [a for a in atoms.values() if not a.hetero and a.name in ("C4'", "C4*")
                      and (allow_dna or a.resname in ("DA", "DC", "DG", "DT"))]
        if sugars and not allow_dna:
            raise ValueError("DNA-only selection. Choose the DNA base rails recipe (bj_dna_v1) to render it.")
        references = sugars
    if not references and allow_untraced:
        # Studio can draw atom-only inputs. Recipes with backbone requirements stay strict.
        references = [a for a in atoms.values() if not (a.hetero and a.resname in {"HOH", "WAT", "DOD"})]
        if not references:
            raise ValueError("No non-water atoms in this selection. Check the model, chain and altloc.")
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
        secondary=annotations.resolve(backbone),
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
