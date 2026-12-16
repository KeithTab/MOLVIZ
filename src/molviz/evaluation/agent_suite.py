"""Measure retrieval and preview compilation on the bundled bilingual briefs."""

import json
import subprocess
import sys
import tempfile

from molviz.local_studio.planning.planner import candidates, list_recipes
from molviz.structures import load_structure


def run_agent_suite(root, out):
    catalog = list_recipes()
    entries = json.loads((root / "evaluation/agent_briefs.json").read_bytes())
    records, structures = [], {}
    for row in entries:
        source = root / "resources/structures" / row["input"]
        if source not in structures:
            kind = "mmcif" if source.suffix == ".cif" else "pdb"
            spec = dict(catalog["hero_v1"]["data"], source=kind)
            structures[source] = load_structure(source, spec)
        chosen = candidates(row["brief"], catalog, structures[source])[0]
        with tempfile.TemporaryDirectory() as work:
            cmd = [
                sys.executable,
                str(root / "cli.py"),
                "render",
                "--recipe",
                chosen,
                "--pdb",
                str(source),
                "--device",
                "cpu",
                "--preview",
                "--out",
                work,
            ]
            status = subprocess.run(cmd).returncode
            records.append(
                dict(
                    **row,
                    selected=chosen,
                    matched=chosen == row["expected"],
                    compiled=status == 0,
                )
            )
    result = dict(
        cases=len(records),
        matched=sum(x["matched"] for x in records),
        compiled=sum(x["compiled"] for x in records),
        backend="local rules",
        results=records,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(f"[MOLVIZ] Bilingual retrieval and preview report {out}")
    if result["compiled"] != len(records) or result["matched"] != len(records):
        raise ValueError(f"Inspect failed agent cases in {out}")
