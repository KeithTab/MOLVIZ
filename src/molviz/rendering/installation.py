"""Resolve the Blender executable without importing the Blender runtime."""

import os
from pathlib import Path
import shutil

from molviz.paths import BLENDER_HOME


def blender_bin():
    override = os.environ.get("MOLVIZ_BLENDER")
    if override:
        return override
    data_home = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    for candidate in (
        BLENDER_HOME / "blender",
        data_home / "MOLVIZ/blender-5.3/blender",
        Path("/opt/blender-5.3.0-linux-x64/blender"),
    ):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return shutil.which("blender-5.3") or shutil.which("blender") or "blender"
