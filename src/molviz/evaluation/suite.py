"""Rebuild the named recipe suite, reopen each blend and evaluate paired images."""

import json
import subprocess
import tempfile
from pathlib import Path


def run_suite(root, blender, out):
    from molviz.local_studio.compiler import Recipe, PROJECT_IDS, preset_groups

    results = []
    presets = [key for entries in preset_groups().values() for key in entries]
    for key in sorted([*presets, *PROJECT_IDS]):
        try:
            recipe = Recipe.load(key)
            with tempfile.TemporaryDirectory() as d:
                work = Path(d)
                base = [blender, "-b", "--factory-startup", "--python-exit-code", "1"]
                subprocess.run(
                    [
                        *base,
                        "--python",
                        str(root / "cli.py"),
                        "--",
                        "render",
                        "--recipe",
                        key,
                        "--preview",
                        "--out",
                        d,
                    ],
                    check=True,
                )
                subprocess.run(
                    [
                        *base,
                        str(work / "scene.blend"),
                        "--python",
                        str(root / "evaluation/compare.py"),
                        "--",
                        str(root / "evaluation/golden" / (key + ".png")),
                        str(work / "result.json"),
                    ],
                    check=True,
                )
                results.append(
                    dict(
                        recipe=recipe["id"],
                        **json.loads((work / "result.json").read_text()),
                    )
                )
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            results.append(dict(recipe=key, passed=False, error=str(error)))
    passed = bool(results) and all(item["passed"] for item in results)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(passed=passed, results=results), indent=2) + "\n")
    if not passed:
        raise ValueError(f"Scene regression failed. Inspect {out}")
    print(f"[MOLVIZ] Passed {len(results)} scene regressions. Report {out}")
