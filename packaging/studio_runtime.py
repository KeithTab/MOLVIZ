"""Provision missing Linux webview libraries under .tools using the host's APT metadata."""

from concurrent.futures import ThreadPoolExecutor
from ctypes import CDLL
from hashlib import sha256
from pathlib import Path
import fcntl
import sysconfig
import shlex
import shutil
import subprocess
import tempfile
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".tools/studio-runtime"


def usable():
    try:
        CDLL("libwebkit2gtk-4.1.so.0")
    except OSError:
        return False
    return True


def provision():
    if usable():
        return
    tools = ROOT / ".tools"
    tools.mkdir(exist_ok=True)
    with (tools / "studio-runtime.lock").open("a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        if not (RUNTIME / "ready").is_file():
            install_runtime()


def install_runtime():
    helper_dir = (
        Path("usr/lib") / sysconfig.get_config_var("MULTIARCH") / "webkit2gtk-4.1"
    )
    with tempfile.TemporaryDirectory(dir=ROOT / ".tools") as scratch:
        tmp = Path(scratch)
        stage = tmp / "runtime"
        archives = tmp / "archives"
        (archives / "partial").mkdir(parents=True)
        output = subprocess.check_output(
            [
                "apt-get",
                "-o",
                f"Dir::Cache::archives={archives}",
                "--print-uris",
                "-y",
                "--no-install-recommends",
                "install",
                "libwebkit2gtk-4.1-0",
                "libayatana-appindicator3-1",
            ],
            text=True,
        )

        def fetch(line):
            uri, filename, _, _ = shlex.split(line)
            package = filename.split("_", 1)[0]
            records = subprocess.check_output(["apt-cache", "show", package], text=True)
            request_path = unquote(urlsplit(uri).path)
            for record in records.split("\n\n"):
                fields = dict(
                    line.split(": ", 1)
                    for line in record.splitlines()
                    if line.startswith(("Filename: ", "SHA256: "))
                )
                if fields.get("Filename") and request_path.endswith(
                    "/" + fields["Filename"]
                ):
                    digest = fields["SHA256"]
                    break
            else:
                raise RuntimeError(f"Missing signed package metadata for {filename}")
            path = tmp / filename
            cached = Path("/var/cache/apt/archives") / filename
            if cached.is_file() and sha256(cached.read_bytes()).hexdigest() == digest:
                return cached
            subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "--retry",
                    "3",
                    uri.replace("http://", "https://", 1),
                    "-o",
                    str(path),
                ],
                check=True,
            )
            if sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Package checksum mismatch for {package}")
            return path

        with ThreadPoolExecutor(max_workers=6) as pool:
            packages = list(
                pool.map(
                    fetch,
                    (line for line in output.splitlines() if line.startswith("'")),
                )
            )
        for package in packages:
            subprocess.run(["dpkg-deb", "-x", str(package), str(stage)], check=True)
        relocate(stage, helper_dir)
        RUNTIME.mkdir(exist_ok=True)

        shutil.copytree(stage, RUNTIME, dirs_exist_ok=True, symlinks=True)
        link = ROOT / ".tools/wk"
        if not link.exists():
            link.symlink_to(Path("studio-runtime") / helper_dir)
        (RUNTIME / "ready").touch()


def relocate(stage, helper_dir, *, library=None):
    # Ubuntu's release build has a compiled-in absolute helper directory.
    # Relocate its two string constants in the private copy, preserving ELF offsets.
    library = library or (stage / helper_dir.parent / "libwebkit2gtk-4.1.so.0").resolve()
    data = library.read_bytes()
    original = ("/" + str(helper_dir)).encode()
    target = b"/proc/self/cwd/.tools/wk"
    if target in data and original not in data:
        return
    if original not in data:
        raise RuntimeError(
            "Unrecognized WebKit helper layout. Install the distribution's WebKitGTK 4.1 runtime."
        )
    offset = data.find(original)
    while offset >= 0:
        end = data.index(b"\0", offset)
        replacement = target + data[offset + len(original) : end]
        data = data[:offset] + replacement.ljust(end - offset, b"\0") + data[end:]
        offset = data.find(original, end)
    library.write_bytes(data)


if __name__ == "__main__":
    provision()
