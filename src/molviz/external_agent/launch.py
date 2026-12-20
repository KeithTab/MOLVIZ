"""Launch a local stdio server, or prepare and close projects outside the desktop."""

import argparse
from contextlib import redirect_stdout
import json
import os
from pathlib import Path
import sys

from molviz.ai_studio.projects.archive import previous, read
from molviz.ai_studio.projects.requests import cli_references, reference_flags
from molviz.structures.sources import source, source_kind

from .projects import approve, handoff, revoke


def workspace_path(value):
    if value is None:
        config = Path(os.getenv("XDG_CONFIG_HOME", Path.home() / ".config")) / "MOLVIZ/workbench.json"
        if config.is_file():
            value = read(config).get("workspace")
    return Path(value or Path.home() / "Documents/MOLVIZ").expanduser().resolve()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="molviz mcp", description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    serve = modes.add_parser("serve", help="Run the MCP server over stdio")
    prepare = modes.add_parser("prepare", help="Snapshot a structure and print its external project ID")
    close = modes.add_parser("revoke", help="Disable external access without deleting the project")
    approval = modes.add_parser("approve", help="Allow export of one reviewed preview")
    approval.add_argument("project_id")
    approval.add_argument("version")
    serve.add_argument("--project-id", help="Restrict this server to one prepared project")
    for mode in (serve, prepare, close, approval):
        mode.add_argument("--workspace", type=Path, help="Use this directory instead of the Studio workspace")
    close.add_argument("project_id")
    start = prepare.add_mutually_exclusive_group(required=True)
    start.add_argument("--input", help="Local coordinates, bundled example or accession")
    start.add_argument("--from-scene", type=Path, help="Allow local edits to a saved AI Studio version")
    prepare.add_argument("--version-id", default="v01", help="Saved version for --from-scene")
    prepare.add_argument("--brief", default="")
    prepare.add_argument("--auto-export", action="store_true", help="Permit agent export without local review")
    prepare.add_argument("--chain", default="*")
    prepare.add_argument("--model", "--record", type=int, default=1)
    prepare.add_argument("--altloc", default="A")
    prepare.add_argument("--stride", type=int, default=1)
    prepare.add_argument("--isovalue", type=float, default=.65)
    prepare.add_argument("--camera", type=Path, help="Lock a Studio perspective pose JSON")
    reference_flags(prepare)
    prepare.add_argument("--share-references", action="store_true", help="Allow reduced, metadata-free references")
    prepare.add_argument("--share-previews", action="store_true", help="Allow the agent to fetch reduced previews")
    prepare.add_argument("--resolution", nargs=2, type=int, default=[1920, 1080])
    prepare.add_argument("--device", default="auto", choices=["auto", "cuda", "optix", "cpu"])
    prepare.add_argument("--samples", type=int, default=16)
    prepare.add_argument("--attempts", type=int, default=6)
    prepare.add_argument("--rounds", type=int, default=3, help="Requested preview review rounds")
    prepare.add_argument("--minutes", type=int, default=15, help="Local time limit per submitted task")
    args = parser.parse_args(argv)
    workspace = workspace_path(args.workspace)
    if args.mode == "serve":
        from .server import serve
        serve(workspace, args.project_id)
    elif args.mode == "approve":
        approve(workspace, args.project_id, args.version)
    elif args.mode == "revoke":
        revoke(workspace, args.project_id)
    else:
        with redirect_stdout(sys.stderr):
            request = dict(brief=args.brief, resolution=args.resolution, rounds=args.rounds,
                           samples=args.samples, device=args.device, calls=args.attempts, minutes=args.minutes,
                           camera=read(args.camera) if args.camera else None,
                           references=cli_references(args),
                           share=args.share_references, review=args.share_previews, preview_only=not args.auto_export)
            if args.from_scene:
                prior, _, _ = previous(args.from_scene, args.version_id)
                request.update(action="refine", use_scene=True,
                               origin=dict(output=str(args.from_scene.resolve()), version=args.version_id))
                if not args.camera:
                    request["camera"] = prior["settings"]["camera"]
            else:
                kind = source_kind(args.input, None, "pdb")
                request.update(action="create", input=str(source(args.input, kind)), source=kind,
                               chain=args.chain, model=args.model, altloc=args.altloc,
                               stride=args.stride, isovalue=args.isovalue)
            project_id = handoff(workspace, request)
        print(json.dumps(dict(project_id=project_id, workspace=str(workspace))))
