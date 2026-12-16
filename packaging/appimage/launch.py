"""Configure the bundled Linux runtime before loading GTK or Blender."""

import json
import os
from pathlib import Path
import sys


def main():
    image = Path(__file__).resolve().parent
    package = image / "usr/lib/python3.12/site-packages/molviz"
    gui = image / "gui"
    args = sys.argv[1:]
    standalone = (image / "blender/blender").is_file()
    if args in (["--version"], ["--runtime-info"]):
        version = json.loads((package / "desktop/tauri.conf.json").read_bytes())["version"]
        if args == ["--version"]:
            print(f"MOLVIZ Studio{'' if standalone else ' Lite'} {version}")
            return
        from molviz.rendering.installation import blender_bin
        from molviz.geometry import backend_name
        print(json.dumps(dict(version=version, edition="standalone" if standalone else "lite",
                              geometry=backend_name(), default_blender=blender_bin()), indent=2))
        return

    env = os.environ.copy()
    for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
        env.pop(key, None)
    desktop_keys = ("LD_LIBRARY_PATH", "GIO_MODULE_DIR", "GSETTINGS_SCHEMA_DIR", "XDG_DATA_DIRS")
    env["MOLVIZ_HOST_DESKTOP_ENV"] = json.dumps({key: env.get(key) for key in desktop_keys})
    env.update(
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
        MOLVIZ_PYTHON=sys.executable,
        MOLVIZ_MAP_SITE=str(image / "map"),
        MOLVIZ_AI_LIBS=str(gui / "lib"),
        GIO_MODULE_DIR=str(gui / "gio"),
        GSETTINGS_SCHEMA_DIR=str(gui / "share/glib-2.0/schemas"),
        XDG_DATA_DIRS=str(gui / "share") + ":" + (env.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"),
    )
    system_ca = Path("/etc/ssl/certs/ca-certificates.crt")
    env.setdefault("SSL_CERT_FILE", str(system_ca if system_ca.is_file() else image / "usr/ssl/cacert.pem"))
    env.setdefault("MOLVIZ_CACHE", str(Path(env.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "MOLVIZ/Studio/structures"))
    env["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, [str(gui / "lib"), env.get("LD_LIBRARY_PATH")]))
    if args[:1] == ["--cli"]:
        command = [str(package / "cli.py"), *args[1:]]
    elif args[:1] == ["--verify-desktop"] and len(args) == 2:
        out = Path(args[1]).resolve()
        os.chdir(package)
        command = ["-m", "molviz.evaluation.tauri_smoke", "--out", str(out)]
    elif not args:
        os.chdir(package)
        command = ["-m", "molviz.desktop.native"]
    else:
        sys.exit("Usage: MOLVIZ-Studio.AppImage [--version | --runtime-info | --cli COMMAND ... | --verify-desktop DIRECTORY]")
    os.execve(sys.executable, [sys.executable, "-I", "-B", *command], env)


if __name__ == "__main__":
    main()
