"""Host commands for MOLVIZ AI Studio."""

import argparse
import json
import subprocess
import sys

from molviz.paths import TAURI_CONFIG
from molviz.rendering.installation import blender_bin


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    # The worker and the MCP server own their arguments, including --help.
    if argv and argv[0] == "ai":
        from molviz.ai_studio.launch import main as ai

        return ai(argv[1:])
    if argv and argv[0] == "mcp":
        from molviz.external_agent.launch import main as mcp

        return mcp(argv[1:])

    parser = argparse.ArgumentParser(prog="molviz", description="MOLVIZ AI Studio")
    parser.add_argument("--version", action="version",
                        version="MOLVIZ " + json.loads(TAURI_CONFIG.read_bytes())["version"])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("studio", help="Open the AI Studio desktop")
    commands.add_parser("ai", help="Create, revise or export a Blender scene")
    commands.add_parser("mcp", help="Prepare a project or start the local MCP server")
    parser.parse_args(argv)
    from molviz.desktop.native import run as studio

    return studio()


def run():
    try:
        return main()
    except subprocess.CalledProcessError as err:
        # Arguments can contain user text and paths. Keep those out of logs.
        print(f"[MOLVIZ] A helper exited with status {err.returncode}.", file=sys.stderr, flush=True)
        raise SystemExit(err.returncode) from err
    except (ValueError, TypeError, OSError, RuntimeError, KeyError) as err:
        message = str(err)
        if isinstance(err, FileNotFoundError) and err.filename == blender_bin():
            message = ("Blender 5.3 was not found. Choose Blender in Settings, "
                       "set MOLVIZ_BLENDER or use the standalone AppImage.")
        sys.exit(f"[MOLVIZ] {message}")


if __name__ == "__main__":
    sys.exit(run())
