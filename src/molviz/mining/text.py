"""Extract supported recipe operations from a local method note and render a candidate."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import mkdtemp
from urllib.parse import urlsplit, parse_qs

from molviz.paths import EVALUATION, PACKAGE, TEMPLATES, legacy_resource
from molviz.local_studio.compiler import Recipe
from molviz.rendering.installation import blender_bin
from molviz.structures.sources import source as find_source

VIDEO_IDS = {
    "snGM6pFXCRc",
    "CvmFaRVmZRU",
    "ruzrQ6uKvDQ",
    "zn4tOARuoMA",
    "dqdwS-TvsnM",
    "FqV74NGyv-8",
    "Vb9bitKVpv0",
    "0W27KXKhjqQ",
}
FIELDS = {
    "camera.lens",
    "camera.framing",
    "camera.fstop",
    "stage.key_energy",
    "stage.fill_energy",
    "stage.rim_energy",
    "stage.background",
    "represent.width",
    "represent.thickness",
    "represent.loop_radius",
    "represent.color.scheme",
    "render.samples",
}
STYLES = {"cartoon", "ribbon", "surface"}


def method_source(url):
    parts = urlsplit(url)
    if (
        parts.scheme == "https"
        and parts.hostname in ("www.youtube.com", "youtube.com")
        and parts.path == "/watch"
        and parse_qs(parts.query).get("v", [""])[0] in VIDEO_IDS
    ):
        return
    if (
        parts.scheme == "https"
        and parts.hostname == "bradyajohnston.github.io"
        and parts.path.startswith("/MolecularNodes/tutorials/")
    ):
        return
    raise ValueError(
        "Use a registered section 4.6 video or the author's Molecular Nodes tutorial notes."
    )


def extract(text):
    steps = []
    section, fence = "Method", False
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith(("```", "~~~")):
            fence = not fence
            continue
        if line.startswith("#") and not fence:
            section = line.lstrip("# ").strip()
            continue
        # Accept Markdown step text, fenced assignments and two-column parameter tables.
        body = re.sub(r"^(?:[-*]|\d+[.)])\s+", "", line).strip("` |")
        match = re.fullmatch(r"([a-z]+\.[a-z_.]+)\s*(?:=|\||:)\s*(.+?)\s*", body)
        if match and match[1] in FIELDS:
            value = match[2].strip("` |")
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                pass
            steps.append(
                dict(
                    line=number,
                    section=section,
                    operation="parameter",
                    field=match[1],
                    value=value,
                )
            )
            continue
        if not fence:
            style = re.search(
                r"\b(?:use|choose|apply|switch to)\s+(?:the |a )?(cartoon|ribbon|surface)\b",
                body,
                re.I,
            )
            if style:
                steps.append(
                    dict(
                        line=number,
                        section=section,
                        operation="representation",
                        field="represent.style",
                        value=style[1].lower(),
                    )
                )
    if not steps:
        raise ValueError(
            "No supported method found. Supply a style instruction or an explicit recipe parameter."
        )
    return steps


def read_method_note(text_file):
    """Support the original example path while preferring a user's local note."""
    text_file = Path(text_file)
    if text_file.name == "IMPORT_METHOD.md" and legacy_resource(text_file, "docs/tutorials"):
        text_file = TEMPLATES / text_file.name
    return text_file.read_text(encoding="utf8")


def mine(text_file, source_url, template, out, pdb=None):
    method_source(source_url)
    text = read_method_note(text_file)
    steps = extract(text)
    recipe = Recipe.load(template)
    original = recipe["id"]
    for step in steps:
        field = recipe
        keys = step["field"].split(".")
        for key in keys[:-1]:
            field = field[key]
        previous = field[keys[-1]]
        value = step["value"]
        if isinstance(previous, dict) and "value" in previous:
            previous["value"] = value
        else:
            field[keys[-1]] = value
        if step["field"] == "represent.style":
            roles = recipe["constraints"]["allowed_objects"]
            recipe["constraints"]["allowed_objects"] = list(
                dict.fromkeys(value if r in STYLES else r for r in roles)
            )
            if value == "surface":
                recipe["represent"]["color"]["scheme"] = "element"
            elif recipe["represent"]["color"]["scheme"] == "element":
                recipe["represent"]["color"]["scheme"] = "uniform"
    digest = hashlib.sha256(text.encode()).hexdigest()
    recipe["id"] = original[:40] + "_candidate_" + digest[:8]
    recipe["provenance"].update(
        source=source_url, author="MOLVIZ method extraction", confidence="low"
    )
    recipe.validate()
    out.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix="candidate-", dir=out))
    candidate = folder / "recipe.json"
    recipe.save(candidate)
    command = [
        sys.executable,
        str(PACKAGE / "cli.py"),
        "render",
        "--recipe",
        str(candidate),
        "--preview",
        "--out",
        str(folder),
    ]
    if pdb:
        command.extend(["--pdb", pdb])
    subprocess.run(command, check=True)
    scene = json.loads((folder / "scene.json").read_text())
    source = Path(pdb or "")
    if not source.is_file():
        source = find_source(
            pdb or recipe["data"]["id"], False, scene["recipe"]["data"]["source"]
        )
    subprocess.run(
        [
            blender_bin(),
            "-b",
            str(folder / "scene.blend"),
            "--python-exit-code",
            "1",
            "--python",
            str(EVALUATION / "check_blend.py"),
            "--",
            "--verify",
            str(source),
        ],
        check=True,
    )
    audit = dict(
        source=source_url,
        note_sha256=digest,
        template=original,
        steps=steps,
        checks=scene["checks"],
        status="awaiting human review",
    )
    (folder / "method.json").write_text(json.dumps(audit, indent=2) + "\n")
    print(f"[MOLVIZ] Candidate and preview {folder}", flush=True)
    return folder


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="molviz mine")
    parser.add_argument("--text", type=Path, required=True)
    parser.add_argument("--source-url", required=True)
    parser.add_argument("--template", required=True)
    parser.add_argument("--pdb")
    parser.add_argument("--out", type=Path, default=Path("out/mining"))
    args = parser.parse_args()
    try:
        mine(args.text, args.source_url, args.template, args.out, args.pdb)
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"[MOLVIZ] {exc}")
