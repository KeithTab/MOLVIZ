"""Validate the design request and prepare consent-bound reference images."""

from pathlib import Path
import re

from molviz.reference.analysis import analyze
from .inputs import options, selection, sha256


def load_references(refs, out):
    if not isinstance(refs, list) or len(refs) > 3:
        raise ValueError("Select up to three reference images.")
    items, thumbs = [], []
    for i, item in enumerate(refs, 1):
        image = analyze(item["path"], accents=True)
        if item.get("sha256") and image.profile["sha256"] != item["sha256"]:
            raise ValueError("A reference changed. Select it again.")
        file = f"reference-{i}.png"
        (out / file).write_bytes(image.thumbnail)
        items.append(dict(file=file, name=Path(item["path"]).name[:180],
                          profile=image.profile, thumbnail_sha256=sha256(out / file)))
        thumbs.append(image)
    return items, thumbs


def public_profiles(items):
    return [{k: v for k, v in item["profile"].items() if k != "sha256"} for item in items]


def validate_request(request):
    action = request.get("action", "create")
    if action not in ("create", "refine", "reuse", "export", "recover"):
        raise ValueError("Choose a valid AI Studio action.")
    brief = request.get("brief", "")
    if not isinstance(brief, str) or len(brief) > 8000:
        raise ValueError("Use a brief of up to 8,000 characters.")
    refs = request.get("references", [])
    if not isinstance(refs, list) or len(refs) > 3:
        raise ValueError("Select up to three reference images.")
    if action in ("create", "refine") and not brief.strip() and not refs:
        raise ValueError("Describe a change or attach a reference.")
    if action in ("create", "reuse"):
        selection(request)
        if not request.get("input"):
            raise ValueError("Import a structure first.")
    if action != "create" and not request.get("origin"):
        raise ValueError("Select a previous scene version.")
    spec = options(request)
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
