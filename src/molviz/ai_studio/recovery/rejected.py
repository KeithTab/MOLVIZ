"""Select a complete, unchanged proposal for model-free recovery."""

import hashlib
from pathlib import Path
import re

from ..projects.archive import read_session


def rejected_text(folder, name):
    """Read a failed first design only. The caller pins the exact text the user selected."""
    folder = Path(folder).resolve()
    if not isinstance(name, str) or not (match := re.fullmatch(r"rejected-(0[1-9]|1[0-2])\.txt", name)):
        raise ValueError("Choose a rejected design in the original project.")
    source = read_session(folder)
    if (source.get("action") != "create" or source.get("stage") != "failed"
            or source.get("versions") or int(match[1]) > source.get("calls", 0)):
        raise ValueError("Only a failed first design can be retried locally.")
    path = folder / name
    if path.is_symlink() or not path.is_file() or path.stat().st_size >= 60000:
        raise ValueError("The original script is missing or may be truncated.")
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    # Older projects have no initial digest. Still require the selected bytes to
    # match the preview in the desktop or the argument read by the CLI.
    if source.get("rejected", {}).get(name, digest) != digest:
        raise ValueError("The archived script changed after generation.")
    return source, data.decode("utf-8"), digest
