"""Validate the design request and prepare consent-bound reference images."""

import json
from pathlib import Path
import re

from molviz.reference.analysis import analyze
from molviz.reference.transfer import assignment, measurements
from .inputs import options, selection, sha256


def reference_flags(parser):
    parser.add_argument("--reference", type=Path, action="append", default=[], help="Reference image, up to three")
    parser.add_argument("--reference-spec", type=Path, help="JSON array of reference paths, regions and roles")


def cli_references(args):
    refs = [dict(path=str(p.expanduser().resolve())) for p in args.reference]
    if args.reference_spec:
        path = args.reference_spec.expanduser().resolve(strict=True)
        items = json.loads(path.read_bytes())
        if not isinstance(items, list) or not items:
            raise ValueError("A reference spec must list one to three samples.")
        for sample in items:
            if (not isinstance(sample, dict) or not isinstance(sample.get("path"), str) or not sample["path"]
                    or set(sample) - {"path", "region", "roles", "target_chain"}):
                raise ValueError("Each sample needs a path. Optional fields are region, roles and target_chain.")
            image = (path.parent / Path(sample["path"]).expanduser()).resolve()
            refs.append(dict(path=str(image), region=sample.get("region"), **assignment(sample)))
    if len(refs) > 3:
        raise ValueError("Select up to three reference images or regions in total.")
    return refs


def load_references(refs, out):
    if not isinstance(refs, list) or len(refs) > 3:
        raise ValueError("Select up to three reference images.")
    items, thumbs = [], []
    for i, item in enumerate(refs, 1):
        intent = assignment(item)
        region = item.get("region")
        image = analyze(item["path"], accents=True, region=region)
        if item.get("sha256") and image.profile["sha256"] != item["sha256"]:
            raise ValueError("A reference changed. Select it again.")
        file = f"reference-{i}.png"
        (out / file).write_bytes(image.thumbnail)
        items.append(dict(file=file, name=Path(item["path"]).name[:180],
                          profile=image.profile, region=region, **intent, thumbnail_sha256=sha256(out / file)))
        thumbs.append(image)
    return items, thumbs


def public_profiles(items):
    return [measurements(item) for item in items]


def validate_request(request):
    action = request.get("action", "create")
    if action not in ("create", "refine", "reuse", "export", "recover", "quick", "restyle", "adjust"):
        raise ValueError("Choose a valid AI Studio action.")
    brief = request.get("brief", "")
    if not isinstance(brief, str) or len(brief) > 8000:
        raise ValueError("Use a brief of up to 8,000 characters.")
    refs = request.get("references", [])
    if not isinstance(refs, list) or len(refs) > 3:
        raise ValueError("Select up to three reference images.")
    if action in ("create", "refine") and not brief.strip() and not refs:
        raise ValueError("Describe a change or attach a reference.")
    if action in ("create", "reuse", "quick"):
        selection(request)
        if not request.get("input"):
            raise ValueError("Import a structure first.")
    if action not in ("create", "quick") and not request.get("origin"):
        raise ValueError("Select a previous scene version.")
    spec = options(request)
    if spec["ink"] and action not in ("quick", "restyle"):
        raise ValueError("Use illustrated edges with a Quick study or a restyle.")
    if action == "adjust":
        from .review import adjustment
        adjustment(request.get("change"))
        if spec["share"] or spec["review"] or refs or request.get("input") or brief:
            raise ValueError("Local material edits only use the selected scene.")
    if action == "restyle" and request.get("input"):
        raise ValueError("Restyling uses the saved project coordinates.")
    if action in ("quick", "restyle") and (spec["share"] or spec["review"]):
        raise ValueError("Quick studies use local measurements only. Turn off model image sharing.")
    if action == "recover":
        origin = request.get("origin")
        if (not isinstance(origin, dict) or not isinstance(origin.get("file"), str)
                or not re.fullmatch(r"[a-f0-9]{64}", str(origin.get("sha256", "")))):
            raise ValueError("Review the rejected script before retrying it locally.")
        if spec["share"] or spec["review"] or refs or request.get("brief") or request.get("input"):
            raise ValueError("Local recovery uses the original project only. No model or new input is used.")
    if spec["share"] and not refs:
        raise ValueError("Select a reference before enabling thumbnail sharing.")
    return spec
