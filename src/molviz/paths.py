"""Locations shared by the checkout, installed wheel and read-only AppImages."""

from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
# A source checkout keeps development tools outside the installable Python
# package. The standalone build stages its private tools inside that package.
_CHECKOUT = PACKAGE.parent.parent
IN_CHECKOUT = PACKAGE.parent.name == "src" and (_CHECKOUT / "pyproject.toml").is_file()
TOOLS = (_CHECKOUT if IN_CHECKOUT else PACKAGE) / ".tools"
BLENDER_HOME = TOOLS / "blender-5.3.0-linux-x64"
RESOURCES = PACKAGE / "resources"
STRUCTURES = RESOURCES / "structures"
PRESETS = RESOURCES / "presets"
SCHEMAS = RESOURCES / "schemas"
TEMPLATES = RESOURCES / "templates"
EVALUATION = PACKAGE / "evaluation"
TAURI_CONFIG = PACKAGE / "desktop" / "tauri.conf.json"


def legacy_resource(path, directory):
    """Recognize previous bundled paths without redirecting unrelated user files."""
    path = Path(path)
    if path.is_file():
        return False
    return path.parent == Path(directory) or (IN_CHECKOUT and path.parent == _CHECKOUT / directory)
