"""Keep versioned Linux builds and switch the stable launcher paths together."""

import fcntl
import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory


def _hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def publish(root, version, artifacts):
    """Install a build on its own filesystem, then update the current release link."""
    location = root / "archive" / f"v{version}"
    location.mkdir(parents=True, exist_ok=True)
    current = root / "current"
    # The source and AppImage builders can finish at the same time.
    lock = os.open(root, os.O_DIRECTORY | os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if current.exists() and not current.is_symlink():
            raise FileExistsError(f"Expected a release symlink at {current}")
        names = {artifact.name for artifact in artifacts}
        if any(not path.is_file() or version not in path.name for path in artifacts):
            raise ValueError("Expected versioned build artifacts.")
        links = {
            "MOLVIZ-Studio.AppImage": f"MOLVIZ-Studio-{version}-linux-x86_64.AppImage",
            "MOLVIZ-Studio-Lite.AppImage": f"MOLVIZ-Studio-Lite-{version}-linux-x86_64.AppImage",
        }
        with TemporaryDirectory(dir=root) as temp:
            stage = Path(temp)
            for name, target in links.items():
                if target in names:
                    if (location / name).exists() and not (location / name).is_symlink():
                        raise FileExistsError(f"Refusing to replace a regular file at {location / name}")
                    (stage / name).symlink_to(target)
            for artifact in artifacts:
                os.replace(artifact, location / artifact.name)
            for name in links:
                if (stage / name).is_symlink():
                    os.replace(stage / name, location / name)
            files = sorted(p for p in location.iterdir() if p.is_file() and not p.is_symlink()
                           and p.suffix in (".whl", ".zip", ".AppImage") and version in p.name)
            (stage / "SHA256SUMS").write_text("".join(f"{_hash(p)}  {p.name}\n" for p in files))
            os.replace(stage / "SHA256SUMS", location / "SHA256SUMS")
            # Building only a source ZIP must not hide a working application.
            if not current.exists() or any(name.endswith(".AppImage") for name in names):
                (stage / "current").symlink_to(location.relative_to(root))
                os.replace(stage / "current", current)
    finally:
        os.close(lock)
