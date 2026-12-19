"""MOLVIZ host commands and the Blender command-line entry point."""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

if not __package__:  # Blender calls this file with --python.
    package_root = Path(__file__).resolve().parents[1]
    # A bundled Blender uses its own CPython and NumPy ABI. Keep those ahead
    # of the host site-packages when looking up the shared molviz package.
    if package_root.name == "src":
        sys.path.insert(0, str(package_root))
    else:
        sys.path.append(str(package_root))

from molviz.paths import IN_CHECKOUT, PACKAGE, TAURI_CONFIG
from molviz.rendering.installation import blender_bin
from molviz.structures.sources import source, source_kind


def main(argv=None):
    embedded = importlib.util.find_spec("bpy") is not None and Path(
        sys.argv[0]
    ).stem.lower().startswith("blender")
    if argv is None:
        argv = (
            sys.argv[sys.argv.index("--") + 1 :]
            if embedded and "--" in sys.argv
            else sys.argv[1:]
        )
    if argv and argv[0] == "batch":
        if embedded:
            raise ValueError("Run a batch in the host environment.")
        from molviz.desktop.studies import main as batch_main
        return batch_main(argv[1:])
    if argv and argv[0] == "mcp":
        if embedded:
            raise ValueError("Start the MCP server outside Blender.")
        from molviz.external_agent.launch import main as mcp_main
        return mcp_main(argv[1:])
    if argv and argv[0] in ("agent", "mine", "compose", "ai"):
        if embedded:
            raise ValueError("Run planning and mining on the host.")
        module = {
            "ai": "molviz.ai_studio.launch",
            "agent": "molviz.local_studio.planning.loop",
            "compose": "molviz.local_studio.planning.draft",
            "mine": "molviz.mining.text",
        }[argv[0]]
        # Workers own their diagnostics. Do not echo arguments containing a private brief.
        command = [sys.executable, "-m", module, *argv[1:]]
        env = os.environ.copy()
        if IN_CHECKOUT:
            env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(PACKAGE.parent), env.get("PYTHONPATH"))))
        else:
            command.insert(1, "-I")
        worker = subprocess.run(command, env=env)
        if worker.returncode:
            raise SystemExit(worker.returncode)
        return
    parser = argparse.ArgumentParser(prog="molviz")
    parser.add_argument("--version", action="version",
                        version="MOLVIZ " + json.loads(TAURI_CONFIG.read_bytes())["version"])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("batch", help="Apply one local study to multiple structures, with independent framing")
    sub.add_parser("mcp", help="Prepare an external AI Studio project or start the local MCP server")
    render = sub.add_parser("render")
    render.add_argument("--recipe", required=True)
    render.add_argument("--pdb")
    render.add_argument(
        "--source",
        choices=["pdb", "mmcif", "map"],
        help="Accession format, or infer from a local filename",
    )
    render.add_argument(
        "--device",
        choices=["auto", "cpu", "cuda", "optix"],
        help="Cycles compute backend",
    )
    render.add_argument("--out", type=Path, default=Path("out"))
    render.add_argument("--preview", action="store_true")
    evaluation = sub.add_parser("eval")
    evaluation.add_argument(
        "--suite",
        choices=["briefs_v1", "composition_v2", "first_pass", "agent_briefs"],
        default="briefs_v1",
    )
    evaluation.add_argument("--out", type=Path, default=Path("out/eval_report.json"))
    evaluation.add_argument(
        "--reviews", type=Path, help="Image-keyed first-pass scorecards"
    )
    evaluation.add_argument(
        "--briefs", type=Path, help="Custom first-pass assignments (JSON)"
    )
    evaluation.add_argument(
        "--human-reviews", type=Path, help="Paired human scorecards for calibration"
    )
    for name in ("agent", "mine", "compose"):
        sub.add_parser(name)
    sub.add_parser("ai", help="Create or continue a Blender Python project with AI Studio")
    sub.add_parser("studio", help="Open the native desktop workbench")
    args = parser.parse_args(argv)
    if args.command == "studio":
        if embedded:
            raise ValueError("Launch Studio with the host Python environment.")
        from molviz.desktop.native import run as studio

        return studio()
    if args.command == "eval":
        if args.suite == "composition_v2":
            from molviz.evaluation.composition_suite import run_composition_suite

            run_composition_suite(PACKAGE, blender_bin(), args.out)
            return
        if args.suite == "agent_briefs":
            from molviz.evaluation.agent_suite import run_agent_suite

            run_agent_suite(PACKAGE, args.out)
            return
        if args.suite == "first_pass":
            from molviz.evaluation.review import run_first_pass

            run_first_pass(
                PACKAGE,
                blender_bin(),
                args.out,
                args.reviews,
                args.human_reviews,
                args.briefs,
            )
            return
        from molviz.evaluation.suite import run_suite

        run_suite(PACKAGE, blender_bin(), args.out)
        return
    if args.command != "render":
        parser.error(f"Unknown command {args.command}")
    from molviz.local_studio.compiler import Recipe, resolved

    authored = Recipe.load(args.recipe)
    recipe = resolved(authored)
    value = args.pdb or recipe["data"]["id"]
    kind = source_kind(value, args.source, recipe["data"]["source"])
    path = source(value, embedded, kind)
    if not embedded:
        command = [
            blender_bin(),
            "-b",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python",
            str(PACKAGE / "cli.py"),
            "--",
            *argv,
            "--pdb",
            str(path),
        ]
        env = dict(os.environ, MOLVIZ_PYTHON=sys.executable)
        if recipe["render"]["engine"] == "eevee":
            from molviz.desktop.blender_gl import graphics_command

            command, env = graphics_command(command, env)
        subprocess.run(command, check=True, env=env)
        return
    from molviz.local_studio.compiler.pipeline import compile_scene

    compile_scene(args, path, kind, authored, recipe)


def run():
    try:
        main()
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as err:
        message = str(err)
        if isinstance(err, FileNotFoundError) and err.filename == blender_bin():
            message = ("Blender 5.3 was not found. Choose Blender executable in Workspace settings, "
                       "set MOLVIZ_BLENDER or use the standalone AppImage.")
        print(f"[MOLVIZ] {message}", file=sys.stderr, flush=True)
        raise SystemExit(1) from err


def entrypoint():
    if "bpy" in sys.modules and sys.modules["bpy"].app.background:
        from molviz.rendering.renderer import run_background

        run_background(run)
    run()


if __name__ == "__main__":
    entrypoint()
