"""Host CLI for writing a reusable v2 recipe without starting Blender."""

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.compose import compose
from agent.provider import load_models
from agent.reference import analyze
from cli import source, source_kind
from composition.contract import blank_recipe
from config import Recipe
from data import load_structure


def main(argv=None):
    parser = argparse.ArgumentParser(prog="molviz compose", description=__doc__)
    parser.add_argument("--brief", default="")
    parser.add_argument("--pdb", help="Optional structure ID or local file")
    parser.add_argument("--source", choices=("pdb", "mmcif", "map"))
    parser.add_argument("--base", help="Optional preset or current JSON recipe to restyle")
    parser.add_argument("--reference", type=Path, help="Local PNG, JPEG or WebP")
    parser.add_argument("--strength", type=float, default=1.0)
    parser.add_argument("--model-config", type=Path, help="Optional planner service")
    parser.add_argument("--send-reference", action="store_true",
                        help="Send a sanitized thumbnail to the planner")
    parser.add_argument("--out", type=Path, required=True, help="Destination JSON recipe")
    args = parser.parse_args(argv)
    if args.out.suffix.lower() != ".json":
        parser.error("--out must name a JSON file.")
    base = Recipe.load(args.base) if args.base else None
    data = dict((base or blank_recipe())["data"])
    structure = None
    if args.pdb:
        kind = source_kind(args.pdb, args.source, data["source"])
        path = source(args.pdb, False, kind)
        data.update(id=path.name if kind == "map" else path.stem, source=kind)
        if kind != "map":
            structure = load_structure(path, data, allow_dna=True)
        if base:
            base["data"] = data
    elif args.source:
        parser.error("--source requires --pdb.")
    provider = load_models(args.model_config)[0] if args.model_config else None
    if args.model_config and not provider:
        parser.error("The model config needs a planner role.")
    recipe = compose(
        args.brief, base=base, data=data, structure=structure, provider=provider,
        reference=analyze(args.reference) if args.reference else None,
        strength=args.strength, send_reference=args.send_reference,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    recipe.save(args.out)
    print(f"[MOLVIZ] Saved {args.out} ({len(recipe['design']['layers'])} extra layers)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"[MOLVIZ] {exc}") from exc
