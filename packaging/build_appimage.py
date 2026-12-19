"""Build the offline Linux x86_64 release from a configured MOLVIZ checkout."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import tomllib

from build_bundle import ROOT, sources
from releases import publish
from build_native import build_native
from appimage.runtime import bundle_blender, bundle_gui, bundle_map_reader, bundle_python, copy

ASSETS = ROOT / "packaging/appimage"
RUNTIME_VERSION = "v0.8.5"
RUNTIME_FILES = {
    "uruntime": (
        f"https://github.com/VHSgunzo/uruntime/releases/download/{RUNTIME_VERSION}/uruntime-appimage-squashfs-lite-x86_64",
        "95fcae18298788ee08e8fc29c4e33ac85dcd2b01fb631dda33d60b8ab8e5b4a5",
    ),
    "LICENSE": (
        f"https://raw.githubusercontent.com/VHSgunzo/uruntime/{RUNTIME_VERSION}/LICENSE",
        "c4b670b0607ef626e670733093c9e4304b3bacc5076742de826d45f83e12e9d3",
    ),
}


def build_wheel(tmp):
    source = tmp / "source"
    for path in sources():
        # setuptools may write into its input tree.
        dest = source / path.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)
    subprocess.run([sys.executable, "-m", "pip", "wheel", "--disable-pip-version-check",
                    "--no-index", "--no-build-isolation", "--no-deps", "-w", str(tmp), str(source)], check=True)
    return next(tmp.glob("molviz-*.whl"))


def fetch_runtime():
    folder = ROOT / ".tools/appimage-runtime"
    folder.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in RUNTIME_FILES.items():
        path = folder / name
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
            continue
        with tempfile.NamedTemporaryFile(dir=folder) as f:
            subprocess.run(["curl", "-fLsS", "--retry", "2", "-o", f.name, url], check=True)
            if hashlib.sha256(Path(f.name).read_bytes()).hexdigest() != digest:
                raise RuntimeError(f"Checksum mismatch for {name}")
            shutil.copyfile(f.name, path)
    return folder


def stage_host(app, wheel, runtime):
    site = bundle_python(app, wheel)
    build_native(site / "molviz/geometry")
    bundle_map_reader(app)
    copy(runtime / "LICENSE", app / "usr/share/doc/uruntime/LICENSE")
    for name in ("launch.py", "org.molviz.studio.desktop", "org.molviz.studio.svg"):
        copy(ASSETS / name, app / name)
    (app / ".DirIcon").symlink_to("org.molviz.studio.svg")
    subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-s",
                    "-o", app / "AppRun", ASSETS / "AppRun.c"], check=True)
    return site


def verify_interpreter(python, site, *, desktop):
    """Check the compiled extension and the runtime imports before compression."""
    check = """
import sys
sys.path.append(sys.argv[1])
from molviz.geometry import backend_name, envelope
assert backend_name() == "native" and envelope([(0., 0., 0.)], 1., 1., .55)[1]
import numpy
assert numpy.arange(4).sum() == 6
"""
    if desktop:
        check += "from PIL import Image, ImageOps, _webp\nfrom mcp.server import MCPServer\n"
    else:
        check += "import mrcfile\nassert mrcfile.__version__ == '1.4.3'\n"
    subprocess.run([python, "-I", "-B", "-c", check, site],
                   env=dict(os.environ, MOLVIZ_GEOMETRY="native"), check=True)


def make_image(app, runtime, version, *, lite):
    for path in app.rglob("*"):
        if path.is_symlink() and (path.readlink().is_absolute() or not path.exists()
                                  or not path.resolve().is_relative_to(app)):
            raise ValueError(f"Non-portable link: {path.relative_to(app)} -> {path.readlink()}")
    suffix = "-Lite" if lite else ""
    image = app.parent / f"MOLVIZ-Studio{suffix}-{version}-linux-x86_64.AppImage"
    stub = (runtime / "uruntime").read_bytes()
    for old, new in [(b"URUNTIME_EXTRACT=3", b"URUNTIME_EXTRACT=2"),
                     (b"URUNTIME_CLEANUP=1", b"URUNTIME_CLEANUP=0")]:
        if stub.count(old) != 1:
            raise ValueError("Unexpected AppImage runtime policy layout")
        stub = stub.replace(old, new)

    # Reserve the header in place so the compressed payload only hits disk once.
    # XZ saves download space on Lite. Zstandard keeps random access to
    # Blender's large executables and libraries responsive on a FUSE mount.
    compression = ["xz", "-Xbcj", "x86"] if lite else ["zstd", "-Xcompression-level", "21"]
    subprocess.run(["mksquashfs", app, image, "-offset", str(len(stub)), "-noappend",
                    "-no-xattrs", "-all-root", "-no-progress", "-comp", *compression,
                    "-b", "1M", "-processors", "5"], check=True)
    with image.open("r+b") as stream:
        if stream.read(len(stub) + 4)[-4:] != b"hsqs":
            raise ValueError("Unexpected SquashFS offset.")
        stream.seek(0)
        stream.write(stub)
    image.chmod(0o755)
    return image


def build(variant):
    if sys.platform != "linux" or platform.machine() != "x86_64" or sys.version_info[:2] != (3, 12):
        raise SystemExit("Build with the Linux x86_64 project Python 3.12 interpreter.")
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    if json.loads((ROOT / "src/molviz/desktop/tauri.conf.json").read_text())["version"] != version:
        raise ValueError("Tauri and Python package versions must match.")
    runtime = fetch_runtime()
    release = ROOT / "dist"
    release.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=release, prefix=".appimage-") as work:
        tmp = Path(work)
        app = tmp / "AppDir"
        app.mkdir()
        wheel = build_wheel(tmp)
        site = stage_host(app, wheel, runtime)
        verify_interpreter(app / "usr/bin/python3.12", site, desktop=True)
        standalone = variant != "lite"
        bundle_gui(app, site, standalone=standalone)
        outputs = [wheel]
        if variant in {"lite", "both"}:
            outputs.append(make_image(app, runtime, version, lite=True))
        if standalone:
            bundle_blender(app, site)
            verify_interpreter(app / "blender/5.3/python/bin/python3.13", site, desktop=False)
            outputs.append(make_image(app, runtime, version, lite=False))
        for artifact in outputs:
            print(f"{artifact.name}  {artifact.stat().st_size / 2**20:.2f} MiB", flush=True)
        publish(release, version, outputs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=("standalone", "lite", "both"), default="standalone",
                        help="Lite uses an external Blender 5.3. Standalone includes it.")
    build(parser.parse_args().variant)
