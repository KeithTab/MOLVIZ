"""First-pass review of preassigned briefs. Match ratings to exact PNG image data."""

import hashlib
import json
import re
import struct
import subprocess
import zlib
from pathlib import Path
from statistics import correlation

from molviz.evaluation.rubric import score


def image_key(path):
    # PNG ancillary chunks can carry creation times. Hash the pixel stream and header.
    payload = Path(path).read_bytes()
    if payload[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Expected a rendered PNG at {path}")
    parts = bytearray()
    header = None
    offset = 8
    while offset + 12 <= len(payload):
        length = struct.unpack_from(">I", payload, offset)[0]
        kind = payload[offset + 4 : offset + 8]
        chunk = payload[offset + 8 : offset + 8 + length]
        if kind == b"IHDR":
            header = chunk
        elif kind == b"IDAT":
            parts.extend(chunk)
        offset += length + 12
    if not header or not parts:
        raise ValueError(f"Incomplete PNG {path}")
    return hashlib.sha256(header + zlib.decompress(parts)).hexdigest()


def summarize(cases, review):
    items = review["ratings"]
    cases_by_id = {row["id"]: row for row in cases}
    if set(items) != set(cases_by_id):
        raise ValueError(
            "Provide one scorecard per assigned brief, including failed renders"
        )
    points = []
    for key, row in cases_by_id.items():
        rating = items[key]
        if row["passed"]:
            if rating["image_key"] != row["image_key"]:
                raise ValueError(f"{key}: ratings refer to a different image")
            row["score"] = score(rating["dimensions"])
        else:
            row["score"] = 0
        row["usable"] = row["passed"] and row["score"] >= 4
        points.append(row["score"])
    return dict(
        reviewer=review["reviewer"],
        accepted=sum(row["usable"] for row in cases),
        total=len(cases),
        rate=sum(row["usable"] for row in cases) / len(cases),
    )


def run_first_pass(root, blender, out, reviews=None, human=None, assignments=None):
    cases = json.loads((assignments or root / "evaluation/briefs.json").read_bytes())
    ids = [c["id"] for c in cases]
    if (
        not ids
        or len(ids) != len(set(ids))
        or not all(re.fullmatch(r"[a-zA-Z0-9_-]+", k) for k in ids)
    ):
        raise ValueError(
            "Supply a nonempty brief list with unique filename-safe case IDs."
        )
    base = [blender, "-b", "--factory-startup", "--python-exit-code", "1"]
    for case in cases:
        folder = out.parent / (out.stem + "-images") / case["id"]
        source = root / "resources/structures" / case["input"]
        try:
            subprocess.run(
                [
                    *base,
                    "--python",
                    str(root / "cli.py"),
                    "--",
                    "render",
                    "--recipe",
                    case["recipe"],
                    "--pdb",
                    str(source),
                    "--device",
                    "cpu",
                    "--preview",
                    "--out",
                    str(folder),
                ],
                check=True,
            )
            subprocess.run(
                [
                    *base,
                    str(folder / "scene.blend"),
                    "--python",
                    str(root / "evaluation/check_blend.py"),
                    "--",
                    "--verify",
                    str(source),
                ],
                check=True,
            )
            manifest = json.loads((folder / "scene.json").read_text())
            case.update(
                passed=manifest["render_seconds"] <= 180,
                image_key=image_key(folder / "preview.png"),
                checks=manifest["checks"],
            )
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            case.update(passed=False, error=str(error))
    report = {"cases": cases}
    if reviews:
        report["review"] = summarize(cases, json.loads(reviews.read_bytes()))
    if human:
        if not reviews:
            raise ValueError("Calibration requires both --reviews and --human-reviews")
        rated = [dict(case) for case in cases]
        report["human_review"] = summarize(rated, json.loads(human.read_bytes()))
        pairs = [(a["score"], b["score"]) for a, b in zip(cases, rated) if a["passed"]]
        x, y = zip(*pairs) if pairs else ((), ())
        report["calibration"] = {
            "pairs": len(pairs),
            "target": 100,
            "pearson_r": (
                correlation(x, y) if len(set(x)) > 1 and len(set(y)) > 1 else None
            ),
        }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(f"[MOLVIZ] Wrote first-pass evidence to {out}")
    if not all(case["passed"] for case in cases):
        raise ValueError(f"A first-pass render failed validation. Inspect {out}")
