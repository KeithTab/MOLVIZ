"""Project actions and source previews for AI Studio."""

import base64
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import re
import shutil
import subprocess

from molviz.models import with_efforts
from molviz.ai_studio.projects.inputs import write
from molviz.ai_studio.projects.archive import read
from molviz.ai_studio.projects.requests import validate_request
from molviz.ai_studio.execution.runner import isolation_tool
from .jobs import read_job


def find_job(workspace, job):
    if isinstance(job, str) and job and Path(job).name == job and job != "..":
        match = read_job(workspace / job)
        if match:
            return match
    raise ValueError("Choose a job from this workspace.")


def ai_fields(workspace, fields, version, models, *, external=False):
    request = {k: fields[k] for k in (
        "preview_only", "detail_review", "form", "reveal", "ink", "brief", "input", "source", "chain", "altloc", "model", "stride", "isovalue", "rounds",
        "calls", "minutes", "samples", "device", "resolution", "camera", "verify", "share", "review",
    ) if k in fields}
    action = request["action"] = fields.get("action", "create")
    source_name = Path(request.get("input") or "").name
    request["version"] = version
    if external and action == "refine" and fields.get("use_scene") is True:
        request["use_scene"] = True
    if action == "adjust":
        request["change"] = fields.get("change")
    if action not in ("create", "quick"):
        old = find_job(workspace, fields.get("parent"))
        source_name = source_name or old.record.get("structure", "")
        selected = fields.get("selected")
        if action == "recover":
            request["origin"] = dict(output=str(old.outputs), job=old.folder.name,
                                     file=fields.get("file"), sha256=fields.get("sha256"))
        elif not re.fullmatch(r"v\d{2}", selected or ""):
            raise ValueError("Select a version first.")
        else:
            request["origin"] = dict(output=str(old.outputs), job=old.folder.name, version=selected)
    references = request["references"] = []
    if action in ("create", "refine", "quick", "restyle"):
        if action in ("quick", "restyle"):
            request.update(share=False, review=False, detail_review=False)
            models = None
        elif not external:
            if not models.get("planner"):
                raise ValueError("Set a planner in Model services before starting AI Studio.")
            models = with_efforts(models, fields.get("planner_effort"),
                                  fields.get("critic_effort") if request.get("review") else None)
        for ref in fields.get("references", []):
            if not isinstance(ref, dict) or not re.fullmatch(r"[a-f0-9]{64}", ref.get("sha256", "")):
                raise ValueError("Review each reference before sending the request.")
            references.append({k: ref[k] for k in ("path", "sha256", "roles", "region", "target_chain") if k in ref})
    else:
        request.update(share=False, review=False, detail_review=False)
        models = None
    validate_request(request)
    isolation_tool()
    return dict(request=request, models=models, structure=source_name)


def stars(job):
    try:
        data = read(job.folder / "stars.json")
        if not isinstance(data, list):
            return []
        return [value for value in data if isinstance(value, str) and re.fullmatch(r"project|v\d{2}", value)]
    except (OSError, ValueError):
        return []


def star(job, item, enabled):
    if item != "project":
        if item not in {
            row["id"] for row in read(job.outputs / "session.json")["versions"]
        }:
            raise ValueError("Select a saved version.")
    saved = set(stars(job))
    (saved.add if enabled else saved.discard)(item)
    write(job.folder / "stars.json", sorted(saved))
    return sorted(saved)


def thumbnail(job):
    from PIL import Image
    root = job.outputs
    try:
        selected = read(root / "session.json").get("selected")
    except (ValueError, OSError, AttributeError):
        selected = None
    choices = [root / "final/render.png"]
    if isinstance(selected, str) and re.fullmatch(r"v\d{2}", selected):
        choices.append(root / selected / "render.png")
    choices.extend(sorted(root.glob("v*/render.png"), reverse=True))
    for path in dict.fromkeys(choices):
        if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
            continue
        try:
            with Image.open(path, formats=("PNG",)) as image:
                image.thumbnail((320, 200))
                stream = BytesIO()
                image.save(stream, format="PNG")
                return "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode()
        except (ValueError, OSError, Image.DecompressionBombError):
            continue
    return None


def export_file(path, destination):
    dest = Path(destination).expanduser()
    if (path.suffix not in (".blend", ".png", ".py", ".json")
            or not dest.is_absolute() or dest.suffix.lower() != path.suffix):
        raise ValueError("Choose a destination with the original file extension.")
    if dest.exists() or dest.is_symlink():
        raise ValueError("Choose a new filename. Existing files are preserved.")
    with path.open("rb") as src, dest.open("xb") as dst:
        shutil.copyfileobj(src, dst)
    return str(dest)


@lru_cache(maxsize=6)
def blender_label(path, timestamp):
    """Read the selected executable once, refreshing when it changes."""
    try:
        result = subprocess.run([path, "--version"], capture_output=True, timeout=5, check=True)
        match = re.search(rb"(?m)^Blender (\d+\.\d+(?:\.\d+)?)", result.stdout)
        if match:
            return "Blender " + match[1].decode()
    except (OSError, subprocess.SubprocessError):
        pass
    return "Check Blender"


def device_status(blender):
    path = shutil.which(blender)
    info = {"blender": blender_label(path, Path(path).stat().st_mtime_ns) if path else "Select Blender"}
    try:
        result = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total",
                                 "--format=csv,noheader,nounits"], capture_output=True,
                                text=True, timeout=3, check=True)
        name, used, total = (s.strip() for s in result.stdout.splitlines()[0].split(","))
        info.update(gpu=name, memory_used=int(used), memory_total=int(total))
    except (IndexError, ValueError, OSError, subprocess.SubprocessError):
        pass
    return info


def source_guide(resolution, *, molecule=None, density=None, pose=None, framing=None, form=None):
    """Frame the selected coordinates or contour in an interactive perspective view."""
    import numpy as np

    from molviz.ai_studio.execution.cutaway import groups
    from molviz.ai_studio.execution.framing import broadside_pose
    from molviz.ai_studio.execution.views import describe, suggestions
    from .molecule import mesh_arrays, triangles
    from .view_camera import Camera

    if framing is not None:
        from molviz.ai_studio.projects.inputs import number
        if (not isinstance(framing, dict) or not number(framing.get("aspect"), .001, 1000)
                or not number(framing.get("fill"), .3, .99)):
            raise ValueError("Invalid reference framing.")
    guide = "auto"
    if density:
        points = np.asarray(density[0])
        mesh = mesh_arrays(points, triangles(density[1]), np.broadcast_to((80, 197, 186), points.shape))
        anchors = []
    else:
        if form == "trace" and (molecule.structure.residues or molecule.dna):
            guide = "trace"
        if form == "atoms" and not molecule.structure.residues and not molecule.dna:
            guide = "atoms"
        mesh = molecule.mesh if guide == "auto" else molecule.guide(guide)
        anchors = molecule.anchors
        points = [atom.xyz for atom in molecule.structure.atoms]
    w, h = resolution
    views = suggestions(molecule.structure.atoms if molecule else (), points, w / h, framing)
    chemistry = molecule.structure.chemistry if molecule else {}
    conformer = {k: chemistry[k] for k in ("record", "records")} if "record" in chemistry else None
    spec = pose or dict(lens=52, framing=.82, direction=[.3, -1, .3])
    if conformer and not pose:
        # Fit the actual ball or filled mesh, not a protein-sized margin around the atom centers.
        overall = views["overall"]
        spec = dict(lens=overall["lens"], framing=.8, direction=overall["direction"], up=overall["view"]["up"])
    camera = Camera(spec, mesh.vertices, w / h)
    return mesh, dict(
        views=[dict(item, pose=views[item["id"]]) for item in describe(views)],
        map=bool(density), guideForm=guide, resolution=resolution, camera=camera.pose(),
        broadside=broadside_pose(points, w / h),
        chains=list(dict.fromkeys(a.chain for a in molecule.structure.atoms if not a.hetero)) if molecule else [],
        atoms=len(molecule.structure.atoms) if molecule else 0,
        residues=len(molecule.structure.residues) if molecule else 0,
        sugars=len(molecule.dna) if molecule else 0,
        bonds=len(molecule.structure.bonds) if molecule else 0, conformer=conformer,
        hasHeteroGroups=bool(molecule and not conformer and groups(molecule.ligands, limit=1)),
        anchors=[a.xyz for a in anchors],
        anchorNames=[a.name if conformer else f"{a.resname} {a.seq}{a.insertion} · {a.chain}" for a in anchors],
    )


def project_guide(job, version=None, resolution=None, framing=None, form=None):
    """Use the original inputs, with the selected version's perspective if available."""
    from molviz.ai_studio.projects.archive import checked
    from .molecule import Molecule

    session = read(job.outputs / "session.json")
    source = session["input"]
    data = read(checked(job.outputs, ".coordinates.json", source["data_sha256"]))
    pose = session["settings"]["camera"]
    if not pose and version:
        details = next((v["details"] for v in session["versions"] if v["id"] == version), {})
        pose = details.get("camera_pose")
    if density := data.get("density"):
        kwargs = dict(density=(density["vertices"], density["faces"]))
    else:
        kwargs = dict(molecule=Molecule.from_snapshot(data))
    mesh, info = source_guide(resolution or session["settings"]["resolution"], pose=pose, framing=framing, form=form, **kwargs)
    info.update(name=source["name"], title="Saved structure", kind=source["selection"]["source"])
    return mesh, info
