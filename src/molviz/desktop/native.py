"""Run the local Tauri 2 workbench with the project's Python interpreter."""

import os
import sys
import sysconfig
from pathlib import Path

from molviz.paths import TOOLS


def launch(*, setup=None):
    # WSLg's Mesa EGL cleanup can race WebKit's Skia paint threads on exit.
    # This affects page painting only. The 3D guide and Cycles keep their backends.
    if "microsoft" in os.uname().release.lower():
        os.environ.setdefault("WEBKIT_SKIA_ENABLE_CPU_RENDERING", "1")

    from anyio import to_thread
    from anyio.from_thread import start_blocking_portal
    from pytauri import Commands
    from pytauri.ipc import InvokeException
    from pytauri_plugins import clipboard_manager, dialog
    from pytauri_wheel.lib import builder_factory, context_factory
    from .workbench import Workbench

    service = Workbench()
    methods = {
        key: getattr(service, key)
        for key in (
            "bootstrap",
            "hardware",
            "favorite",
            "structure",
            "ai_guide",
            "reference",
            "compose",
            "preferences",
            "recipe",
            "model_config",
            "model_catalog",
            "mcp_setup",
            "start",
            "cancel",
            "status", "activity",
            "inspect",
        )
    }
    commands = Commands()

    @commands.command()
    async def workbench(body: dict) -> object:
        try:
            method = methods[body["method"]]
            return await to_thread.run_sync(lambda: method(**body.get("args", {})))
        except Exception as exc:
            raise InvokeException(str(exc)) from exc

    with start_blocking_portal("asyncio") as portal:
        options = dict(
            invoke_handler=commands.generate_handler(portal), plugins=[dialog.init(), clipboard_manager.init()]
        )
        if setup:
            options["setup"] = setup
        app = builder_factory().build(
            context_factory(Path(__file__).resolve().parent), **options
        )
        try:
            return app.run_return()
        finally:
            service.cancel()


def use_project_runtime(argv):
    local = (
        TOOLS / "studio-runtime/usr/lib" / sysconfig.get_config_var("MULTIARCH")
    )
    if not (TOOLS / "studio-runtime/ready").is_file():
        return
    os.chdir(TOOLS.parent)
    if str(local) not in os.environ.get("LD_LIBRARY_PATH", "").split(os.pathsep):
        env = dict(os.environ)
        env["LD_LIBRARY_PATH"] = os.pathsep.join(
            filter(None, [str(local), env.get("LD_LIBRARY_PATH")])
        )
        os.execve(sys.executable, [sys.executable, *argv], env)


def run():
    if not sys.platform.startswith("linux"):
        raise SystemExit("MOLVIZ Studio requires Linux or WSL with a graphical display.")
    use_project_runtime(["-m", "molviz.desktop.native"])
    try:
        return launch()
    except ModuleNotFoundError as error:
        if error.name in {"anyio", "numpy", "pytauri", "pytauri_plugins", "pytauri_wheel"}:
            raise SystemExit("Install the desktop dependencies with bash setup.sh.") from error
        raise


if __name__ == "__main__":
    raise SystemExit(run())
