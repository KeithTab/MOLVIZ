"""Prepare verified local coordinates and bounded model-visible summaries."""

import hashlib
import json
import math

from molviz.structures import load_structure, trace_indices
from molviz.structures.sources import file_version
from molviz.structures.secondary import summary as secondary_summary, trace_annotations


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
    preview_only=False, form="auto", detail_review=False, reveal=False, ink=False,
)


def options(fields):
    spec = {k: fields.get(k, v) for k, v in DEFAULTS.items()}
    for name, hi in [("samples", 512), ("rounds", 5), ("calls", 12), ("minutes", 90)]:
        if type(spec[name]) is not int or not 1 <= spec[name] <= hi:
            raise ValueError(f"Choose {name} between 1 and {hi}.")
    from ..generation.quick import FORMS
    if spec["form"] not in FORMS:
        raise ValueError("Choose an available representation.")
    for key in ("verify", "share", "review", "preview_only", "detail_review", "reveal", "ink"):
        if not isinstance(spec[key], bool):
            raise ValueError(f"Invalid {key} option.")
    if spec["detail_review"] and not spec["review"]:
        raise ValueError("Sending a detail requires visual review.")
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
    if spec["source"] not in ("pdb", "mmcif", "map", "mol"):
        raise ValueError("Choose a PDB, mmCIF, 3D MOL/SDF or MRC input.")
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


def load_selected(path, spec):
    return load_structure(path, spec, allow_untraced=True)


def revision_views(source, data_path, resolution, framing):
    """A new reference can add or remove a camera choice without changing the saved coordinates."""
    from ..execution.views import LABELS, describe, suggestions

    available = source["summary"].get("views")
    if available:
        # Only the reference view is conditional on the style. Poses are fitted at render time.
        ids = {entry["id"] for entry in available} - {"reference"}
        if framing and .001 < framing["aspect"] < 1000:
            ids.add("reference")
        return describe(key for key in LABELS if key in ids)

    # Archives from before the camera tools contain no pose catalog.
    from molviz.structures import Atom
    data = json.loads(data_path.read_bytes())
    atoms = [Atom(*row) for row in data["atoms"]]
    contour = (data.get("density") or {}).get("vertices", ())
    return describe(suggestions(atoms, contour, resolution[0] / resolution[1], framing))


def snapshot(path, spec, dest, *, expected=None, resolution=(1920, 1080), framing=None):
    from ..execution.views import describe, suggestions
    from ..execution.cutaway import groups

    before = file_version(path)
    if expected is not None and list(map(str, before)) != expected:
        raise ValueError("The structure changed. Import it again.")
    digest = before[1] if before[0] == "sha256" else sha256(path)
    mol = load_selected(path, spec)
    if file_version(path) != before:
        raise ValueError("The input changed while it was being read. Import it again.")
    traces = list(trace_indices(mol.atoms))
    annotations = trace_annotations(mol, traces)
    density = None
    if mol.density:
        vertices, faces, info = mol.density
        density = dict(vertices=vertices, faces=faces, info=info)
    radius = max([math.hypot(*a.xyz) for a in mol.atoms] or
                 [math.hypot(*p) for p in mol.density[0]])
    if len(mol.atoms) == 1 and radius == 0:
        radius = 1.  # A point has no spatial extent. Use one scene unit for framing.
    if not number(radius, .0001, 1e6):
        raise ValueError("Check the size of the selected input.")
    atoms = [[a.serial, a.name, a.resname, a.chain, a.seq, a.insertion, a.segment,
              a.hetero, a.element, a.xyz] for a in mol.atoms]
    anchors = [a for a in mol.atoms if not a.hetero and a.name in ("CA", "C4'", "C4*")]
    views = suggestions(mol.atoms, density["vertices"] if density else (), resolution[0] / resolution[1], framing)
    chains = list(dict.fromkeys(a.chain for a in mol.atoms if not a.hetero))
    modified = [a for a in mol.atoms if a.modified]
    conformer = {}
    if "record" in mol.chemistry:
        conformer["conformer"] = {k: mol.chemistry[k] for k in ("record", "records")}
    labels = [[a.serial, a.label_seq] for a in anchors if a.label_seq is not None]
    write(dest, dict(chemistry=mol.chemistry, modified_serials=[a.serial for a in modified],
                     label_sequences=labels, sha256=digest, radius=radius, atoms=atoms, bonds=mol.bonds, traces=traces,
                     center=mol.center, density=density, secondary=annotations, views=views,
                     resolution=resolution, framing=framing))
    return dict(
        name=path.name, sha256=digest, selection=spec, data_sha256=sha256(dest), chains=chains,
        summary=dict(**conformer, source=spec["source"], atoms=len(atoms), radius=round(radius, 3),
                     views=describe(views), chain_count=len(chains), residues=len({a.residue for a in anchors}),
                     trace_lengths=[len(ids) for _, ids in traces[:64]],
                     secondary=secondary_summary(annotations), trace_count=len(traces),
                     modified_residues=len({a.residue for a in modified}),
                     water_atoms=sum(a.hetero and a.resname in {"HOH", "DOD", "WAT"} for a in mol.atoms),
                     ligand_atoms=sum(a.hetero and a.resname not in {"HOH", "DOD", "WAT"} for a in mol.atoms),
                     has_hetero_groups=bool(groups((a for a in mol.atoms if a.hetero), limit=1)),
                     explicit_bonds=len(mol.bonds),
                     contour_faces=len(mol.density[1]) if mol.density else 0),
    )
