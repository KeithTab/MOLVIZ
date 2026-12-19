"""Resolve user files, bundled examples and cached remote accessions."""

import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from molviz.paths import STRUCTURES, legacy_resource

SOURCE_FORMATS = {
    ".pdb": "pdb", ".ent": "pdb", ".cif": "mmcif", ".mmcif": "mmcif",
    ".map": "map", ".mrc": "map",
}


def file_version(path):
    """Keep the guide and render tied to the same coordinate or map file."""
    if path.parent == STRUCTURES:
        # FUSE may assign a new inode to an unchanged bundled example between
        # guide refreshes. These small files can be identified by content.
        with path.open("rb") as stream:
            return "sha256", hashlib.file_digest(stream, "sha256").hexdigest()
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def source_kind(value, override, default):
    if override:
        return override
    path = Path(value)
    if path.suffix.lower() in SOURCE_FORMATS:
        return SOURCE_FORMATS[path.suffix.lower()]
    if re.fullmatch(r"EMD-[0-9]{4,8}", str(value).upper()):
        return "map"
    return "pdb" if path.is_file() else default


def source(value, embedded, kind, cache=None):
    path = Path(value)
    if path.is_file():
        return path.resolve()
    if ((path.name == str(value) or legacy_resource(path, "assets"))
            and SOURCE_FORMATS.get(path.suffix.lower()) == kind):
        cached = STRUCTURES / path.name
        if cached.is_file():
            return cached
    if kind == "map":
        if not re.fullmatch(r"EMD-[0-9]{4,8}", value.upper()):
            raise ValueError(
                f"Supply an existing .mrc/.map file or an EMDB accession (received {value})."
            )
    elif not re.fullmatch("[0-9][A-Za-z0-9]{3}", value):
        raise ValueError(
            f"Missing PDB {value}; provide an existing file or a four-character ID"
        )
    suffix = {"map": ".mrc", "mmcif": ".cif", "pdb": ".pdb"}[kind]
    path = STRUCTURES / (value.upper() + suffix)
    if not path.exists():
        cache_home = Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache")
        path = Path(cache or os.getenv("MOLVIZ_CACHE") or cache_home / "MOLVIZ" / "Studio" / "structures") / path.name
    if not path.exists():
        python = os.environ.get("MOLVIZ_PYTHON") or (
            (shutil.which("python3") or shutil.which("python"))
            if embedded
            else sys.executable
        )
        subprocess.run(
            [python, str(Path(__file__).with_name("acquisition.py")), value, str(path.parent), kind],
            check=True,
        )
    return path
