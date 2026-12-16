"""Map permanent preset IDs to their on-disk libraries."""

import json
from pathlib import Path
import re

from molviz.paths import PRESETS, legacy_resource

CATALOG = json.loads((PRESETS / "catalog.json").read_text(encoding="utf8"))
LUMINOUS_LAB = CATALOG["luminous_lab"]
LAB_IDS = {key for series in LUMINOUS_LAB.values() for key in series}
PROJECT_LIBRARIES = {"Luminous Lab": LUMINOUS_LAB, "Brady Johnston": CATALOG["brady_johnston"]}
PROJECT_IDS = {key for groups in PROJECT_LIBRARIES.values() for series in groups.values() for key in series}


_FOLDERS = {"groups": "basic", "luminous_lab": "luminous_lab", "brady_johnston": "brady_johnston"}
_BUILTINS = {
    key: PRESETS / folder / f"{key}.json"
    for library, folder in _FOLDERS.items()
    for group in CATALOG[library].values()
    for key in group
}


def preset_path(value):
    """An explicit user file wins over a bundled ID or a legacy example path."""
    path = Path(value)
    if path.is_file():
        return path
    if path.suffix == ".json" and legacy_resource(path, "recipes"):
        return _BUILTINS.get(path.stem, PRESETS / path.name)
    if re.fullmatch(r"[a-z][a-z0-9_]*", str(path)):
        return _BUILTINS.get(str(path), PRESETS / f"{path}.json")
    return path


def preset_groups():
    """Group built-in presets and include independently added recipe files."""
    groups = dict(CATALOG["groups"])
    known = {key for entries in groups.values() for key in entries}
    reserved = known | PROJECT_IDS | {"catalog", "schema"}
    local = {
        path.stem: path.stem
        for path in sorted(PRESETS.glob("*.json"))
        if path.stem not in reserved
    }
    if local:
        groups["Local recipes"] = local
    return groups
