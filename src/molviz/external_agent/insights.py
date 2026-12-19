"""Read-only design aids for a single prepared snapshot. No paths or raw coordinates."""

from collections import Counter

from molviz.ai_studio.execution.views import ANCHORS, WATER
from molviz.ai_studio.generation.session import safe_diagnostic
from molviz.ai_studio.projects.archive import checked, previous, read
from molviz.ai_studio.projects.inputs import write
from molviz.ai_studio.projects.review import inspect_scene
from molviz.ai_studio.recovery.compatibility import adapt_script, prepare_code
from molviz.ai_studio.validation.policy import extract
from molviz.rendering.installation import blender_bin

from .projects import exclusive


def inventory(job, state, offset=0):
    data = read(checked(job.outputs, ".coordinates.json", state["input"]["data_sha256"]))
    lengths, protein, sugars, groups = Counter(), Counter(), Counter(), Counter()
    for key, _ in data["traces"]:
        lengths[key] += 1
    for _, name, resname, chain, seq, insertion, segment, hetero, element, _ in data["atoms"]:
        if not hetero and name in ANCHORS:
            (protein if name == "CA" else sugars)[chain] += 1
        elif hetero and resname not in WATER and element.upper() not in ("H", "D"):
            groups[chain, segment, seq, insertion, resname] += 1
    ids = list(dict.fromkeys(row[3] for row in data["atoms"] if not row[7]))
    if type(offset) is not int or offset < 0 or offset and offset >= len(ids):
        raise ValueError("Choose a zero-based chain offset within the selected structure.")
    end = min(offset + 64, len(ids))
    return dict(
        kind="density" if data.get("density") else "atomic", chain_count=len(ids),
        chains=[dict(index=i, protein_anchors=protein[key], sugar_anchors=sugars[key], segments=lengths[key])
                for i, key in enumerate(ids[offset:end], start=offset)],
        offset=offset, next_offset=end if end < len(ids) else None,
        truncated=offset > 0 or end < len(ids), secondary=state["input"]["summary"].get("secondary"),
        hetero_groups=sum(n > 1 for n in groups.values()), single_heavy_atom_groups=sum(n == 1 for n in groups.values()),
        explicit_bonds=len(data["bonds"]), contour_faces=state["input"]["summary"].get("contour_faces", 0),
        guidance="Use chain_ids[index] for a listed chain. Non-water hetero groups can include additives. "
                 "Do not infer biological function or chemical bonds from proximity.")


def preflight(state, script):
    try:
        code, notes = adapt_script(extract(script))
        code, batches = prepare_code(code, state["input"]["summary"]["atoms"])
    except ValueError as error:
        return dict(valid=False, diagnostic=safe_diagnostic(error, script))
    return dict(valid=True, adaptations=notes, batch_sites=batches, bytes=len(code.encode()),
                note="Static policy and syntax checks only. Blender has not run. No attempt consumed.")


def detail(tasks, project_id, version, x, y):
    tasks.authorize(project_id)
    with exclusive(tasks.workspace, project_id) as (job, state, _):
        if not state["settings"]["review"]:
            raise ValueError("Preview images are local. Ask the user to inspect the detail in AI Studio.")
        if job.record["status"] == "Running" or tasks.active and tasks.active[1].poll() is None:
            raise ValueError("A render is in progress. Poll molviz_status before requesting a detail.")
        count = state["external"].get("details", 0)
        if count >= 3:
            raise ValueError("This project has used its three detail renders. Use molviz_view.")
        previous(job.outputs, version)
        state["external"]["details"] = count + 1
        write(job.outputs / "session.json", state)
        try:
            box, png = inspect_scene(job.outputs, version, tasks.blender or blender_bin(), [x, y], detail=True)
        except (RuntimeError, TimeoutError, ValueError):
            raise ValueError("Could not render the detail. Use the full preview or inspect it locally.") from None
        return dict(version=version, border=box, details_left=2 - count), png
