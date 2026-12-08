"""Bounded planning, preview, scientific validation, critique and final export."""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import mkdtemp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.planner import EDITABLE, candidates, fill_recipe, list_recipes, requested_subjects, select_input
from agent.provider import ModelClient, PROVIDERS, load_models
from cli import source
from data import load_structure
from config import Recipe, adapt_to_structure, resolved
from eval.rubric import WEIGHTS, score


def compile_image(recipe, path, folder, preview):
    recipe.save(folder / "recipe.json")
    cmd = [
        sys.executable,
        str(ROOT / "cli.py"),
        "render",
        "--recipe",
        str(folder / "recipe.json"),
        "--pdb",
        str(path),
        "--out",
        str(folder),
    ]
    if preview:
        cmd.append("--preview")
    subprocess.run(cmd, check=True)
    return json.loads((folder / "scene.json").read_text())


# Omitting the critic preserves the original shared-model Python API. Passing
# None explicitly selects the preview-and-export path without model scoring.
_SHARED_MODEL = object()


def run_agent(
    brief,
    given,
    out,
    max_rounds,
    provider=None,
    source_kind="pdb",
    *,
    critic_provider=_SHARED_MODEL,
):
    if critic_provider is _SHARED_MODEL:
        critic_provider = provider
    if not 1 <= max_rounds <= 3:
        raise ValueError("--max-rounds must be between 1 and 3")
    value = select_input(brief, given)
    if Path(value).suffix.lower() in (".cif", ".mmcif"):
        source_kind = "mmcif"
    if Path(value).suffix.lower() in (".mrc", ".map") or value.upper().startswith(
        "EMD-"
    ):
        source_kind = "map"
    path = source(value, False, source_kind)
    recipes = list_recipes()
    template = recipes["density_model_v1" if source_kind == "map" else "hero_v1"]
    selection = dict(
        template["data"],
        source=source_kind,
        id=path.name if source_kind == "map" else path.stem,
    )
    structure = None
    if source_kind == "map":
        keys = ["density_model_v1"]
    else:
        structure = load_structure(path, selection, allow_dna=True)
        keys = candidates(brief, recipes, structure)
    templates = {k: requested_subjects(brief, recipes[k], structure) for k in keys}
    out.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(prefix="run-", dir=out))

    def record(tool, **facts):
        with (work / "events.jsonl").open("a", encoding="utf8") as handle:
            event = dict(
                time=datetime.now(timezone.utc).isoformat(), tool=tool, **facts
            )
            handle.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n")

    models = {
        role: (
            {
                "provider": getattr(client, "provider", "custom"),
                "model": getattr(client, "model", None),
            }
            if client is not None
            else None
        )
        for role, client in (("planner", provider), ("critic", critic_provider))
    }
    record("list_recipes", candidates=keys, brief=brief, input=path.name, models=models)
    key, changes = keys[0], {}
    if provider:
        adaptations = {}
        if source_kind != "map":
            for name, template in templates.items():
                _, notes = adapt_to_structure(resolved(template), structure)
                if notes:
                    adaptations[name] = notes
        answer = provider.ask(
            "Select a listed recipe. Return JSON with recipe_id and changes. Changes must be "
            "a dictionary of allowed path to replacement value. Use an empty dict when appropriate.",
            dict(
                brief=brief,
                templates=templates,
                adaptations=adaptations,
                allowed=sorted(EDITABLE),
            ),
        )
        key, changes = answer.get("recipe_id"), answer.get("changes", {})
        if key not in keys:
            raise ValueError("Planner must select a retrieved recipe ID")
    if not provider:
        if source_kind == "map":
            level = re.search(
                r"(?:isovalue|threshold|等值|阈值)\s*[=:为]?\s*(-?\d+(?:\.\d+)?)",
                brief,
                re.I,
            )
            if level:
                changes["data.isovalue"] = float(level[1])
    base = Recipe(dict(templates[key], data=selection))
    recipe = fill_recipe(base, changes)
    best, best_score, winning_round = None, None, None
    for index in range(1, max_rounds + 1):
        stage = work / f"round-{index}"
        stage.mkdir()
        record("fill_recipe", round=index, recipe=key, changes=changes)
        try:
            manifest = compile_image(recipe, path, stage, True)
        except subprocess.CalledProcessError as error:
            record("validate", round=index, passed=False, error=str(error))
            if best is None:
                raise
            break
        record("compile", round=index, scene=str(stage.name + "/scene.blend"))
        record("preview", round=index, image=str(stage.name + "/preview.png"))
        record("validate", round=index, passed=True, checks=manifest["checks"],
               adaptations=manifest.get("adaptations", []))
        if critic_provider is None:
            best, winning_round = recipe, index
            record("critique", round=index, status="awaiting visual review")
            break
        try:
            review = critic_provider.ask(
                "Review this actual preview against the brief. Return JSON with dimensions "
                "(one score 1-5 and reason per named dimension) and changes (allowed parameter "
                "paths and replacement values). Return no code.",
                dict(
                    brief=brief,
                    recipe=manifest.get("recipe", recipe),
                    adaptations=manifest.get("adaptations", []),
                    weights=WEIGHTS,
                    allowed=sorted(EDITABLE),
                ),
                stage / "preview.png",
            )
            rating = score(review.get("dimensions", {}))
        except (ValueError, OSError) as error:
            record("critique", round=index, error=str(error))
            if best is None:
                raise
            break
        changes = review.get("changes", {})
        record(
            "critique",
            round=index,
            score=rating,
            dimensions=review["dimensions"],
            changes=changes,
        )
        if best_score is None or rating > best_score:
            best, best_score, winning_round = recipe, rating, index
        if rating >= 4 or not changes or index == max_rounds:
            break
        try:
            recipe = fill_recipe(recipe, changes)
        except ValueError as error:
            record("fill_recipe", round=index + 1, rejected=str(error))
            break
    final = work / "final"
    final.mkdir()
    compile_image(best, path, final, False)
    record("export", best_round=winning_round, score=best_score, path="final")
    summary = dict(
        brief=brief,
        recipe=key,
        backend=(
            "model"
            if provider is not None or critic_provider is not None
            else "local rules"
        ),
        models=models,
        best_round=winning_round,
        score=best_score,
        final="final",
        human_review=None,
    )
    (work / "run.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(f"[MOLVIZ] Agent output {final}", flush=True)
    return work


def main():
    parser = argparse.ArgumentParser(prog="molviz agent")
    parser.add_argument("--brief", required=True)
    parser.add_argument("--pdb")
    parser.add_argument("--source", choices=["pdb", "mmcif", "map"], default="pdb")
    parser.add_argument("--out", type=Path, default=Path("out/agent"))
    parser.add_argument("--max-rounds", type=int, choices=[1, 2, 3], default=3)
    parser.add_argument(
        "--provider",
        choices=sorted(PROVIDERS),
        help="Shared model service (default: compatible)",
    )
    parser.add_argument("--endpoint", help="API base URL for the shared service")
    parser.add_argument("--model", help="Shared model ID; defaults to MOLVIZ_MODEL")
    parser.add_argument(
        "--api-key-env",
        help="Environment variable containing the shared service credential",
    )
    parser.add_argument(
        "--planner-only",
        action="store_true",
        help="Use a text model for planning and skip vision scoring",
    )
    parser.add_argument(
        "--model-config",
        type=Path,
        help="JSON file with independent planner and critic roles",
    )
    parser.add_argument(
        "--model-keys-stdin", action="store_true",
        help="Read a JSON object of role API keys from stdin with --model-config",
    )
    args = parser.parse_args()
    if args.model_keys_stdin and not args.model_config:
        parser.error("--model-keys-stdin requires --model-config.")
    if args.model_config:
        if any(
            (
                args.provider,
                args.endpoint,
                args.model,
                args.api_key_env,
                args.planner_only,
            )
        ):
            parser.error(
                "--model-config supplies both roles. Use shared model options separately."
            )
        keys = json.load(sys.stdin) if args.model_keys_stdin else None
        planner, critic = load_models(args.model_config, api_keys=keys)
    else:
        provider = args.provider or "compatible"
        model_id = args.model or os.getenv("MOLVIZ_MODEL")
        endpoint = args.endpoint
        if endpoint is None and provider == "compatible":
            endpoint = os.getenv("MOLVIZ_ENDPOINT")
        if not model_id and (args.provider or args.api_key_env or args.planner_only):
            parser.error("Select a model ID with --model or MOLVIZ_MODEL.")
        planner = (
            ModelClient(
                endpoint, model_id, provider=provider, api_key_env=args.api_key_env
            )
            if model_id
            else None
        )
        critic = None if args.planner_only else planner
    run_agent(
        args.brief,
        args.pdb,
        args.out,
        args.max_rounds,
        planner,
        args.source,
        critic_provider=critic,
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"[MOLVIZ] {exc}")
