"""CLI entry point for the independent AI Studio worker."""

import argparse
import json
from pathlib import Path
import sys

from molviz.models import EFFORTS, model_clients, with_efforts
from molviz.ai_studio.projects.archive import read
from molviz.ai_studio.projects.requests import cli_references, reference_flags, validate_request
from molviz.ai_studio.recovery.rejected import rejected_text
from molviz.ai_studio.execution.runner import isolation_tool
from molviz.ai_studio.generation.quick import FORMS
from molviz.ai_studio.generation.session import run_project
from molviz.rendering.installation import blender_bin
from molviz.structures.sources import source, source_kind


def main(argv=None):
    parser = argparse.ArgumentParser(prog="molviz ai", description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New or empty project directory")
    parser.add_argument("--model-config", type=Path)
    parser.add_argument("--effort", choices=EFFORTS, help="Override the DeepSeek planner for this run")
    parser.add_argument("--critic-effort", choices=EFFORTS, help="Override a configured DeepSeek image critic")
    parser.add_argument("--model-keys-stdin", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--request", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--pdb", "--input", dest="input", default="")
    parser.add_argument("--source", choices=["map", "mmcif", "pdb", "mol"])
    parser.add_argument("--model", "--record", type=int, default=1, help="Structure model or 1-based SDF record")
    parser.add_argument("--chain", default="*", help="Single chain ID or * for all chains")
    parser.add_argument("--altloc", default="A", help="Alternate location to include")
    parser.add_argument("--brief", default="")
    reference_flags(parser)
    parser.add_argument("--send-references", action="store_true", help="Share thumbnails with active models")
    parser.add_argument("--preview-only", action="store_true", help="Stop at a local preview for approval")
    parser.add_argument("--form", choices=FORMS, default="auto",
                        help="Representation for a quick study")
    parser.add_argument("--ink", action="store_true", help="Use illustrated edges for --quick or --restyle")
    parser.add_argument("--reveal-hetero", action="store_true", help="Reveal groups through a local study surface")
    parser.add_argument("--review", action="store_true", help="Send previews to the image critic")
    parser.add_argument("--detail-review", action="store_true", help="Include one native-size crop in the last planned review")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--calls", type=int, default=6)
    parser.add_argument("--minutes", type=int, default=15)
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--resolution", nargs=2, type=int, default=[1920, 1080])
    parser.add_argument("--device", choices=["auto", "cpu", "cuda", "optix"], default="auto")
    parser.add_argument("--camera", type=Path, help="Lock an exported Studio camera pose")
    parser.add_argument("--isovalue", type=float, default=.65)
    parser.add_argument("--stride", type=int, default=1)
    parser.add_argument("--version-id", default="v01", help="Selected version for a previous project")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--quick", action="store_true", help="Create an offline Blender study without a model")
    actions.add_argument("--restyle", type=Path, help="Make another local study from archived coordinates")
    actions.add_argument("--refine", type=Path, help="Continue an existing AI Studio output directory")
    actions.add_argument("--reuse", type=Path, help="Apply a saved program locally to --input")
    actions.add_argument("--export", type=Path, help="Render the selected version locally")
    actions.add_argument("--recover", type=Path, metavar="REJECTED_FILE",
                         help="Revalidate a failed first design against its archived coordinates locally")
    args = parser.parse_args(argv)
    if args.request:
        req = read(args.request)
    else:
        action = next((name for name in ("refine", "reuse", "export", "recover", "quick", "restyle") if getattr(args, name)), "create")
        req = dict(action=action, preview_only=args.preview_only, form=args.form, reveal=args.reveal_hetero, ink=args.ink,
                   input=args.input, source=source_kind(args.input, args.source, "pdb"),
                   camera=read(args.camera) if args.camera else None, brief=args.brief,
                   references=cli_references(args),
                   share=args.send_references, review=args.review, detail_review=args.detail_review, calls=args.calls,
                   rounds=args.rounds, minutes=args.minutes, samples=args.samples,
                   device=args.device, resolution=args.resolution, isovalue=args.isovalue,
                   stride=args.stride, model=args.model, chain=args.chain, altloc=args.altloc)
        if action == "recover":
            folder, name = args.recover.parent.resolve(), args.recover.name
            _, _, digest = rejected_text(folder, name)
            req["origin"] = dict(output=str(folder), file=name, sha256=digest)
        elif action not in ("create", "quick"):
            req["origin"] = dict(output=str(getattr(args, action).resolve()), version=args.version_id)
    settings = validate_request(req)
    if args.critic_effort and not settings["review"]:
        parser.error("--critic-effort requires --review.")
    if (args.effort or args.critic_effort) and req.get("action") in ("export", "reuse", "recover", "quick", "restyle"):
        parser.error("Local actions do not call a model.")
    isolation_tool()
    if req.get("action", "create") in ("create", "reuse", "quick"):
        req["input"] = str(source(req["input"], req["source"]))
    resolver = None
    keys = json.load(sys.stdin) if args.model_keys_stdin else {}
    if req.get("action", "create") in ("create", "refine"):
        if not args.model_config:
            parser.error("AI Studio requires a planner. Use --model-config or configure Model services.")
        roles = with_efforts(read(args.model_config), args.effort, args.critic_effort)
        if not isinstance(roles, dict) or not roles.get("planner"):
            raise ValueError("Choose a planner for AI Studio.")
        if not settings["review"]:
            roles["critic"] = None
        def resolver(charge):
            planner, critic = model_clients(roles, api_keys=keys, before_send=charge)
            if settings["review"] and critic is None:
                critic = planner
            if settings["share"]:
                planner.require_images()
            if settings["review"]:
                critic.require_images()
            return planner, critic

    run_project(args.out, req, blender_bin(), resolve_models=resolver)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, RuntimeError, OSError, KeyError) as exc:
        sys.exit(f"[MOLVIZ] {exc}")
