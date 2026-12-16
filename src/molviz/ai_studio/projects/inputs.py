"""Prepare verified local coordinates and bounded model-visible summaries."""

import hashlib
import json
import math
import os
import sys

from molviz.paths import BLENDER_HOME
from molviz.structures import load_structure


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, value):
    temp = path.with_name("." + path.name + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf8")
    temp.replace(path)


def number(value, low, high):
    return type(value) in (int, float) and low <= value <= high and math.isfinite(value)


def check_pose(camera):
    if camera is None:
        return
    try:
        v = camera["view"]
        direction, up = camera["direction"], v["up"]
        if (not number(camera["lens"], 1, 1500) or not number(v["distance"], .001, 1e6)
                or any(len(vec) != 3 or any(not number(x, -1e6, 1e6) for x in vec)
                       for vec in [direction, up, v["target"]])
                or any(not .99 < math.hypot(*vec) < 1.01 for vec in (direction, up))
                or abs(sum(a * b for a, b in zip(direction, up))) > .01):
            raise ValueError
    except (TypeError, ValueError, KeyError, OverflowError):
        raise ValueError("Align the structure in the 3D view before locking the camera.") from None


DEFAULTS = dict(
    resolution=[1920, 1080], device="auto", samples=16, verify=True,
    rounds=3, calls=6, minutes=15, camera=None, share=False, review=False,
)


def options(fields):
    spec = {k: fields.get(k, v) for k, v in DEFAULTS.items()}
    for name, hi in [("samples", 512), ("rounds", 5), ("calls", 12), ("minutes", 90)]:
        if type(spec[name]) is not int or not 1 <= spec[name] <= hi:
            raise ValueError(f"Choose {name} between 1 and {hi}.")
    for key in ("verify", "share", "review"):
        if not isinstance(spec[key], bool):
            raise ValueError(f"Invalid {key} option.")
    size = spec["resolution"]
    if (not isinstance(size, list) or len(size) != 2
            or not all(type(x) is int and 64 <= x <= 4096 for x in size)):
        raise ValueError("Choose an output size from 64 to 4096 pixels per side.")
    if spec["device"] not in ("auto", "cpu", "cuda", "optix"):
        raise ValueError("Choose a valid Cycles device.")
    check_pose(spec["camera"])
    return spec


def selection(fields):
    spec = dict(source=fields["source"], chain=fields.get("chain", "*"),
                altloc=fields.get("altloc", "A"), model=fields.get("model", 1))
    if spec["source"] not in ("pdb", "mmcif", "map"):
        raise ValueError("Choose a PDB, mmCIF or MRC input.")
    if (not isinstance(spec["chain"], str) or not 1 <= len(spec["chain"]) <= 128
            or not isinstance(spec["altloc"], str) or len(spec["altloc"]) > 1
            or type(spec["model"]) is not int or spec["model"] < 1):
        raise ValueError("Invalid atom selection.")
    if spec["source"] == "map":
        spec.update(isovalue=fields.get("isovalue", .65), stride=fields.get("stride", 1))
        if (not number(spec["isovalue"], -1e12, 1e12) or type(spec["stride"]) is not int
                or not 1 <= spec["stride"] <= 64):
            raise ValueError("Check the density level and grid stride.")
    return spec


def trace_indices(atoms):
    """Keep chain breaks and distinguish proteins from nucleotide backbones."""
    for names, gap in (({"CA"}, 4.6), ({"C4'", "C4*"}, 9.0)):
        indices, previous = [], None
        for i, atom in enumerate(atoms):
            if atom.hetero or atom.name not in names:
                continue
            if previous and ((atom.chain, atom.segment) != (previous.chain, previous.segment)
                             or math.dist(previous.xyz, atom.xyz) > gap):
                if len(indices) >= 2:
                    yield previous.chain, indices
                indices = []
            indices.append(i)
            previous = atom
        if len(indices) >= 2:
            yield previous.chain, indices


def load_selected(path, spec):
    site = BLENDER_HOME / "5.3/python/lib/python3.13/site-packages"
    # Search the source checkout last. The pure Python map reader works on
    # both interpreters. Binary libraries must come from the host interpreter.
    extra = spec["source"] == "map" and not os.environ.get("MOLVIZ_MAP_SITE") and (site / "mrcfile").is_dir()
    if extra:
        sys.path.append(str(site))
    try:
        return load_structure(path, spec, allow_dna=True)
    finally:
        if extra:
            sys.path.remove(str(site))


def snapshot(path, spec, dest):
    before = path.stat()
    digest = sha256(path)
    mol = load_selected(path, spec)
    after = path.stat()
    if (before.st_ino, before.st_mtime_ns, before.st_size) != (after.st_ino, after.st_mtime_ns, after.st_size):
        raise ValueError("The input changed while it was being read. Import it again.")
    traces = list(trace_indices(mol.atoms))
    density = None
    if mol.density:
        vertices, faces, info = mol.density
        density = dict(vertices=vertices, faces=faces, info=info)
    radius = max([math.hypot(*a.xyz) for a in mol.atoms] or
                 [math.hypot(*p) for p in mol.density[0]])
    if not number(radius, .0001, 1e6):
        raise ValueError("Check the size of the selected input.")
    atoms = [[a.serial, a.name, a.resname, a.chain, a.seq, a.insertion, a.segment,
              a.hetero, a.element, a.xyz] for a in mol.atoms]
    write(dest, dict(sha256=digest, radius=radius, atoms=atoms, bonds=mol.bonds, traces=traces,
                     center=mol.center, density=density))
    return dict(
        name=path.name, sha256=digest, selection=spec, data_sha256=sha256(dest),
        summary=dict(source=spec["source"], atoms=len(atoms), radius=round(radius, 3),
                     chain_count=len(mol.chains), residues=len(mol.residues),
                     trace_lengths=[len(ids) for _, ids in traces[:64]],
                     water_atoms=sum(a.hetero and a.resname in {"HOH", "DOD", "WAT"} for a in mol.atoms),
                     ligand_atoms=sum(a.hetero and a.resname not in {"HOH", "DOD", "WAT"} for a in mol.atoms),
                     explicit_bonds=len(mol.bonds),
                     contour_faces=len(mol.density[1]) if mol.density else 0),
    )
