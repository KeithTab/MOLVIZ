"""Repeatable, local, cross-input AI Studio checks. Run with python -m molviz.evaluation.studio_matrix."""

import argparse
from collections import defaultdict
from pathlib import Path
from statistics import median

from molviz.ai_studio.generation.session import run_project
from molviz.ai_studio.projects.archive import previous, read
from molviz.ai_studio.projects.inputs import sha256, write
from molviz.paths import EVALUATION, STRUCTURES, TAURI_CONFIG
from molviz.rendering.installation import blender_bin
from molviz.structures.sources import SOURCE_FORMATS, file_version

SIZES = ((576, 360), (464, 464), (360, 576))
INPUTS = [STRUCTURES / name for name in ("1MBO.pdb", "1LMB.pdb", "1AKI.cif", "1LZH.pdb", "myoglobin_model.mrc")]
REFERENCES = [EVALUATION / "golden" / name for name in ("hero_v1.png", "figure_vdw_v1.png", "figure_chains_v1.png")]


def trials(inputs, references):
    """Cross all pairs. Rotate aspect by both indices so no reference owns one format."""
    for i, path in enumerate(inputs):
        for j, ref in enumerate(references):
            yield f"s{i+1:02}-r{j+1:02}", path, ref, list(SIZES[(i+j) % len(SIZES)])


def measure(folder, expected, resolution):
    """Test output invariants separately from visual cues for human review."""
    state, version, _ = previous(folder, "v01")
    if state["calls"] or state.get("final") or len(state["versions"]) != 1:
        raise ValueError("Expected one local preview and zero service requests.")
    details = version["details"]
    if details["source_sha256"] != expected or details["resolution"] != resolution:
        raise ValueError("Unexpected source identity or resolution.")
    evidence, geometry = version["quality"], details["geometry"]
    support = evidence["support"]
    if not (support and support["tested"] and geometry["vertices"] and evidence["parts"]["groups"]):
        raise ValueError("A local study is missing its evaluated mesh or source checks.")
    if support["trace_points"] != support["aligned_trace_points"]:
        raise ValueError("A ribbon center drifted away from its source.")
    return dict(
        parts=sorted({row["kind"] for row in evidence["parts"]["groups"]}),
        vertices=geometry["vertices"], trace_samples=support["trace_points"],
        proximity=round(support["nearby"] / support["tested"], 5),
        deltas=evidence["comparisons"][0]["deltas"] if evidence["comparisons"] else {},
        span=evidence.get("appearance", {}).get("span"), notes=evidence["notes"],
    )


def summarize(records):
    """Report coverage, median and worst discrepancy per cue. Missing values never score as zero."""
    samples = defaultdict(list)
    complete = 0
    for record in records:
        if "error" in record:
            continue
        complete += 1
        for metric, value in record["deltas"].items():
            samples[metric].append(value)
    return dict(trials=len(records), complete=complete, failed=len(records) - complete,
                cues={k: dict(count=len(vals), median=round(median(vals), 5), worst=max(vals))
                      for k, vals in sorted(samples.items())})


def evaluate(out, inputs, references, *, samples=3, device="cpu", reveal=False, ink=False):
    inputs = [Path(path).resolve(strict=True) for path in inputs]
    references = [Path(path).resolve(strict=True) for path in references]
    if (not inputs or not references or len(set(inputs)) != len(inputs)
            or len(set(references)) != len(references)):
        raise ValueError("Choose distinct local inputs and references for the matrix.")
    if any(p.suffix.lower() not in SOURCE_FORMATS or not p.is_file() for p in inputs):
        raise ValueError("Use PDB, mmCIF or density map files.")
    versions = {p: list(map(str, file_version(p))) for p in inputs}
    fingerprints = {p: sha256(p) for p in inputs + references}
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    records = []
    report = dict(version=read(TAURI_CONFIG)["version"], records=records, samples=samples,
                  device=device, reveal=reveal, ink=ink, planned=len(inputs) * len(references))
    for name, path, ref, resolution in trials(inputs, references):
        request = dict(action="quick", preview_only=True, input=str(path), source=SOURCE_FORMATS[path.suffix.lower()],
                       version=versions[path], references=[dict(path=str(ref), sha256=fingerprints[ref])],
                       samples=samples, device=device, resolution=resolution, reveal=reveal, ink=ink)
        row = dict(case=name, structure=path.name, reference=ref.name, resolution=resolution)
        try:
            run_project(out / name, request, blender_bin())
            row.update(measure(out / name, fingerprints[path], resolution))
        except (ValueError, RuntimeError, OSError) as exc:
            row.update(error=str(exc)[:400] or type(exc).__name__)
        records.append(row)
        report["summary"] = summarize(records)
        write(out / "matrix.json", report)
        print(name, path.name, ref.name, row.get("error", "OK"), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description="Cross local files and references. Keep previews for visual review.")
    parser.add_argument("--out", type=Path, required=True, help="New directory for the report and scenes")
    parser.add_argument("--input", nargs="+", type=Path, default=INPUTS)
    parser.add_argument("--reference", nargs="+", type=Path, default=REFERENCES)
    parser.add_argument("--samples", type=int, default=3, choices=range(1, 513), metavar="1-512")
    parser.add_argument("--device", choices=("auto", "cpu", "cuda", "optix"), default="cpu")
    parser.add_argument("--ink", action="store_true", help="Use illustrated edges for every study")
    parser.add_argument("--reveal-hetero", action="store_true")
    args = parser.parse_args()
    try:
        result = evaluate(args.out, args.input, args.reference, samples=args.samples, device=args.device,
                          reveal=args.reveal_hetero, ink=args.ink)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(result["summary"])
    if result["summary"]["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
