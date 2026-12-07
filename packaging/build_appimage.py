"""Build the offline Linux x86_64 release from a configured MOLVIZ checkout."""

import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from zipfile import ZipFile

from build_bundle import ROOT, sources
from studio_runtime import relocate

ASSETS = ROOT / "packaging/appimage"
LOCKS = ROOT / "packaging/locks"
BLENDER = ROOT / ".tools/blender-5.3.0-linux-x64"
MULTIARCH = "x86_64-linux-gnu"
WK = "webkit2gtk-4.1"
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


def copy(src, dst):
    """Stage an unmodified file without duplicating large binaries on one disk."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(Path(src).resolve(strict=True), dst)
    except OSError:
        shutil.copy2(src, dst)
    return dst


def tree(src, dst, ignore=None):
    shutil.copytree(src, dst, symlinks=True, copy_function=copy, ignore=ignore)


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


def conda_notices(prefix, usr):
    cache_dirs = [prefix.parent / "pkgs"]
    conda = shutil.which("conda") or os.environ.get("CONDA_EXE")
    if conda:
        info = json.loads(subprocess.check_output([conda, "info", "--json"]))
        cache_dirs.extend(Path(p) for p in info["pkgs_dirs"])
        cache_dirs.append(Path(info["root_prefix"]) / "pkgs")
    dest = usr / "share/doc/molviz/runtime-packages"
    copy(LOCKS / "conda-linux-64.lock", dest / "conda-linux-64.lock")
    copy(LOCKS / "studio-linux-py312.lock", dest / "studio-linux-py312.lock")
    for file in (prefix / "conda-meta").glob("*.json"):
        record = json.loads(file.read_bytes())
        if not any((usr / name).is_file() for name in record["files"]):
            continue
        candidates = [Path(record["link"]["source"]), *(cache / file.stem for cache in cache_dirs)]
        for candidate in candidates:
            licenses = candidate / "info/licenses"
            if licenses.is_dir():
                for license_file in licenses.rglob("*"):
                    if license_file.is_file():
                        copy(license_file, dest / file.stem / license_file.relative_to(licenses))
                break


def bundle_python(app, wheel):
    prefix = Path(sys.prefix)
    lib = prefix / "lib"
    stdlib = Path("lib/python3.12")
    usr = app / "usr"
    site = usr / stdlib / "site-packages"
    copy(prefix / "bin/python3.12", usr / "bin/python3.12")
    tree(prefix / stdlib, usr / stdlib, shutil.ignore_patterns(
        "__pycache__", "*.pyc", "site-packages", "test", "tests", "ensurepip", "idlelib",
    ))
    for path in lib.glob("*.so*"):
        dst = usr / "lib" / path.name
        if path.is_symlink():
            dst.symlink_to(path.readlink())
        else:
            copy(path, dst)
    copy(prefix / "ssl/cacert.pem", usr / "ssl/cacert.pem")
    for license_dir in ("share/licenses", "share/doc"):
        if (prefix / license_dir).is_dir():
            tree(prefix / license_dir, usr / license_dir)
    # Select installed package files from their manifests, excluding entry-point
    # scripts with build-prefix shebangs and unrelated development packages.
    requirements = ["numpy==2.4.3"] + [
        line.split()[0] for line in (LOCKS / "studio-linux-py312.lock").read_text().splitlines()
        if line and not line.startswith("#")
    ]
    for requirement in requirements:
        name, version = requirement.split("==")
        dist = metadata.distribution(name)
        if dist.version != version or not dist.files:
            raise RuntimeError(f"Run setup.sh to install {requirement}")
        for entry in dist.files:
            path = Path(entry)
            if path.is_absolute() or ".." in path.parts or "__pycache__" in path.parts or path.suffix == ".pyc":
                continue
            copy(dist.locate_file(entry), site / path)
    with ZipFile(wheel) as archive:
        archive.extractall(site)
    conda_notices(prefix, usr)
    return site


def bundle_gui(app, site):
    system = Path("/usr/lib") / MULTIARCH
    private = ROOT / ".tools/studio-runtime/usr/lib" / MULTIARCH
    webkit = private if (private / WK / "WebKitWebProcess").is_file() else system
    gui = app / "gui"
    libs = gui / "lib"
    libs.mkdir(parents=True)
    tree(webkit / WK, libs / WK, shutil.ignore_patterns("MiniBrowser"))
    tree(system / "gio/modules", gui / "gio")
    copy("/usr/share/glib-2.0/schemas/gschemas.compiled",
         gui / "share/glib-2.0/schemas/gschemas.compiled")
    tree("/usr/share/icons/Adwaita", gui / "share/icons/Adwaita")
    copy("/usr/share/icons/hicolor/index.theme", gui / "share/icons/hicolor/index.theme")
    extension = next((site / "pytauri_wheel").glob("ext_mod*.so"))
    binaries = [extension, BLENDER / "blender", *(webkit / WK).glob("*Process"),
                *(webkit / WK / "injected-bundle").glob("*.so"), *(system / "gio/modules").glob("*.so")]
    indicator = webkit / "libayatana-appindicator3.so.1"
    if not indicator.exists():
        indicator = system / indicator.name
    binaries.append(indicator)
    env = dict(os.environ, LC_ALL="C", LD_LIBRARY_PATH=str(webkit))
    output = subprocess.check_output(["ldd", *map(str, binaries)], env=env, text=True)
    missing = [line.strip() for line in output.splitlines() if "=> not found" in line]
    if missing:
        raise RuntimeError("Unresolved desktop dependencies: " + ", ".join(missing))

    libraries = {name: Path(path) for name, path in re.findall(r"^\s*(\S+) => (/\S+) ", output, re.M)}
    libraries[indicator.name] = indicator
    host_libs = []
    for name, path in libraries.items():
        if re.fullmatch(r"lib(c|pthread|rt|dl|m|mvec|util|resolv|anl)\.so\.[0-9]+", name):
            continue  # Use the host glibc and its matching dynamic loader.
        if path.is_relative_to(BLENDER):
            continue  # Blender uses its private libraries via its own RUNPATH.
        if name in ("libgcc_s.so.1", "libstdc++.so.6"):
            (libs / name).symlink_to(Path("../../usr/lib") / name)
        elif name == "libwebkit2gtk-4.1.so.0":
            # Relocation edits bytes, so this copy must never be a hard link.
            shutil.copy2(path, libs / name)
        else:
            copy(path, libs / name)
        if not path.is_relative_to(private):
            host_libs.append(str(system / path.name))
            host_libs.append(str(system / path.resolve().name))
    helper_dir = Path("usr/lib") / MULTIARCH / WK
    relocate(gui, helper_dir, library=libs / "libwebkit2gtk-4.1.so.0")
    tools = site / "molviz/.tools"
    tools.mkdir()
    (tools / "wk").symlink_to(os.path.relpath(libs / WK, tools))
    (tools / BLENDER.name).symlink_to(os.path.relpath(app / "blender", tools))

    # Include the distribution notices of the system libraries used by the image.
    result = subprocess.run(["dpkg-query", "-S", *sorted(set(host_libs))], text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    packages = {line.split(":", 1)[0] for line in result.stdout.splitlines()}
    packages.update(["adwaita-icon-theme", "hicolor-icon-theme", "gsettings-desktop-schemas", "glib-networking"])
    notices = gui / "share/doc"
    for name in sorted(packages):
        path = Path("/usr/share/doc") / name / "copyright"
        if path.is_file():
            copy(path, notices / name / "copyright")
    private_docs = private.parents[1] / "share/doc"
    for path in private_docs.glob("*/copyright"):
        dest = notices / path.parent.name / "copyright"
        if not dest.exists():
            copy(path, dest)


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


def build():
    if sys.platform != "linux" or platform.machine() != "x86_64" or sys.version_info[:2] != (3, 12):
        raise SystemExit("Build with the Linux x86_64 project Python 3.12 interpreter.")
    subprocess.run([str(BLENDER / "5.3/python/bin/python3.13"), "-c",
                    "import mrcfile; assert mrcfile.__version__ == '1.4.3'"], check=True)
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    if json.loads((ROOT / "desktop/tauri.conf.json").read_text())["version"] != version:
        raise ValueError("Tauri and Python package versions must match.")
    runtime = fetch_runtime()
    release = ROOT / "dist"
    release.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=release, prefix=".appimage-") as work:
        tmp = Path(work)
        app = tmp / "AppDir"
        app.mkdir()
        wheel = build_wheel(tmp)
        site = bundle_python(app, wheel)
        bundle_gui(app, site)
        tree(BLENDER, app / "blender", shutil.ignore_patterns("__pycache__", "*.pyc"))
        copy(runtime / "LICENSE", app / "usr/share/doc/uruntime/LICENSE")
        for name in ("launch.py", "org.molviz.studio.desktop", "org.molviz.studio.svg"):
            copy(ASSETS / name, app / name)
        (app / ".DirIcon").symlink_to("org.molviz.studio.svg")
        subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-s",
                        "-o", str(app / "AppRun"), str(ASSETS / "AppRun.c")], check=True)
        # Fail at build time on dangling or host-dependent absolute symlinks.
        for p in app.rglob("*"):
            if p.is_symlink() and (p.readlink().is_absolute() or not p.exists() or not p.resolve().is_relative_to(app)):
                raise ValueError(f"Non-portable link: {p.relative_to(app)} -> {p.readlink()}")

        image = tmp / f"MOLVIZ-Studio-{version}-linux-x86_64.AppImage"
        stub = (runtime / "uruntime").read_bytes()
        for old, new in [(b"URUNTIME_EXTRACT=3", b"URUNTIME_EXTRACT=2"),
                         (b"URUNTIME_CLEANUP=1", b"URUNTIME_CLEANUP=0")]:
            if stub.count(old) != 1:
                raise ValueError("Unexpected AppImage runtime policy layout")
            stub = stub.replace(old, new)
        image.write_bytes(stub)
        subprocess.run(["mksquashfs", str(app), str(tmp / "payload"), "-noappend", "-no-xattrs",
                        "-all-root", "-no-progress", "-comp", "zstd", "-Xcompression-level", "8",
                        "-b", "1M", "-processors", "4"], check=True)
        with image.open("ab") as dest, (tmp / "payload").open("rb") as payload:
            shutil.copyfileobj(payload, dest, 4 * 1024 * 1024)
        image.chmod(0o755)
        os.replace(wheel, release / wheel.name)
        os.replace(image, release / image.name)
        print(release / image.name, flush=True)


if __name__ == "__main__":
    build()
