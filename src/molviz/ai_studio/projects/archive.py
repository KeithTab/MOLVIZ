"""Verify the immutable sources, versions and artifacts of existing projects."""

from datetime import datetime, timezone
import json
from pathlib import Path
import re

from .inputs import sha256


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read(path):
    return json.loads(path.read_bytes())


def checked(root, name, digest):
    path = root / name
    if (not path.is_file() or not path.resolve().is_relative_to(root.resolve())
            or path.is_symlink() or sha256(path) != digest):
        raise ValueError("The stored project changed. Choose an intact version from Projects.")
    return path


def read_session(folder):
    if (folder / "session.json").is_symlink():
        raise ValueError("Choose the original project directory.")
    state = read(folder / "session.json")
    if state.get("schema") != 1 or state.get("engine") != "blender-python":
        raise ValueError("Choose an AI Studio project.")
    return state


def previous(folder, version):
    folder = Path(folder).resolve()
    if not isinstance(version, str) or not re.fullmatch(r"v\d{2}", version):
        raise ValueError("Select an AI Studio version.")
    state = read_session(folder)
    old = next((v for v in state["versions"] if v["id"] == version), None)
    if not old:
        raise ValueError("The selected Blender version is unavailable.")
    base = folder / version
    if base.is_symlink():
        raise ValueError("Choose a project directory in this workspace.")
    for name, key in [("program.py", "program_sha256"), ("scene.blend", "scene_sha256")]:
        checked(base, name, old[key])
    for name, key in [("scene.json", "details_sha256"), ("render.png", "image_sha256")]:
        if old.get(key):
            checked(base, name, old[key])
        elif not (base / name).is_file() or (base / name).is_symlink():
            raise ValueError("The selected version is missing its original preview or details.")
    if read(base / "scene.json") != old["details"]:
        raise ValueError("The stored scene details changed. Select an intact version.")
    return state, old, base
