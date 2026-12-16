"""Stage the Python, webview and optional Blender runtimes in an AppDir."""

from hashlib import sha256
from importlib import metadata
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from build_bundle import ROOT
from studio_runtime import relocate

LOCKS = ROOT / "packaging/locks"
BLENDER = ROOT / ".tools/blender-5.3.0-linux-x64"
BLENDER_SITE = Path("5.3/python/lib/python3.13/site-packages")
MULTIARCH = "x86_64-linux-gnu"
WK = "webkit2gtk-4.1"
PYTHON_EXCLUDES = shutil.ignore_patterns(
    "__pycache__", "*.pyc", "*.pyi", "*.a", "config-3.*", "test", "tests",
    "_test*.so", "idlelib", "turtledemo", "direct_url.json",
)
HOST_EXCLUDES = shutil.ignore_patterns(
    "site-packages", "ensurepip", "tkinter", "_tkinter*.so", "_imagingtk*.so", "turtle.py",
    # The reference reader accepts PNG, JPEG and WebP. The host uses GTK for text.
    "_avif*.so", "libavif-*.so*", "_imagingft*.so", "libfreetype-*.so*",
    "libharfbuzz-*.so*", "libbrotli*-*.so*", "libpng16-*.so*",
)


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


def strip_python(root):
    """Strip only staged ELF copies. Files may be hard links into the development environment."""
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        output = Path(tmp) / "stripped"
        for path in root.rglob("*"):
            if path.is_symlink() or not path.is_file() or path.stat().st_size < 65536:
                continue
            with path.open("rb") as stream:
                if stream.read(4) != b"\x7fELF":
                    continue
            subprocess.run(["strip", "--strip-unneeded", "-o", output, path], check=True)
            if output.stat().st_size < path.stat().st_size:
                shutil.copymode(path, output)
                os.replace(output, path)


def bundle_map_reader(app):
    """Make the locked pure Python reader available to an unmodified external Blender."""
    site = Path(os.getenv("MOLVIZ_MRC_SITE") or BLENDER / BLENDER_SITE)
    package = site / "mrcfile"
    digest = sha256()
    for path in sorted(package.rglob("*.py")):
        digest.update(path.relative_to(package).as_posix().encode() + b"\0" + path.read_bytes() + b"\0")
    if digest.hexdigest() != "54d38e34542ac422cd85593853950a0db2b93bfc163e069567dbe07ca7abb12a":
        raise ValueError("Run setup.sh or set MOLVIZ_MRC_SITE to the pinned mrcfile 1.4.3 package.")
    for name in ("mrcfile", "mrcfile-1.4.3.dist-info"):
        tree(site / name, app / "map" / name, PYTHON_EXCLUDES)
    copy(LOCKS / "blender-map.lock", app / "usr/share/doc/molviz/runtime-packages/blender-map.lock")


def blender_excludes(folder, names):
    relative = Path(folder).relative_to(BLENDER)
    ignored = PYTHON_EXCLUDES(folder, names)
    if relative == BLENDER_SITE:
        # Keep Blender's linked libraries. Studio does not use the separate
        # development and interchange bindings for Cython, USD and MaterialX.
        ignored.update({"Cython", "cython.py", "pxr", "MaterialX", "mrcfile", "mrcfile-1.4.3.dist-info"})
        ignored.update(n for n in names if n.startswith("Cython-") and n.endswith(".egg-info"))
    if relative == Path("lib"):
        ignored.update(n for n in names if n.startswith("libOpenImageDenoise_device_hip.so"))
    if relative == Path("5.3/scripts/addons_core/cycles/lib"):
        # Studio exposes Cycles CPU, CUDA and OptiX. Keep every NVIDIA architecture.
        ignored.update(shutil.ignore_patterns("kernel_gfx*.fatbin.zst", "kernel_rt_gfx*.hipfb.zst")(folder, names))
    return ignored


def bundle_blender(app, site):
    root = app / "blender"
    tree(BLENDER, root, blender_excludes)
    for name in ("mrcfile", "mrcfile-1.4.3.dist-info"):
        parent = root / BLENDER_SITE
        (parent / name).symlink_to(os.path.relpath(app / "map" / name, parent))
    strip_python(root / "5.3/python")
    tools = site / "molviz/.tools"
    (tools / BLENDER.name).symlink_to(os.path.relpath(root, tools))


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
    tree(prefix / stdlib, usr / stdlib, lambda folder, names:
         PYTHON_EXCLUDES(folder, names) | HOST_EXCLUDES(folder, names))
    for path in lib.glob("*.so*"):
        # The pinned Conda executable exports CPython itself. No extension links libpython.
        if path.name.startswith(("libpython", "libtcl", "libtk")):
            continue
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
            if (path.is_absolute() or ".." in path.parts or PYTHON_EXCLUDES("", path.parts)
                    or HOST_EXCLUDES("", path.parts)):
                continue
            copy(dist.locate_file(entry), site / path)
    with ZipFile(wheel) as archive:
        archive.extractall(site)
    strip_python(usr)
    conda_notices(prefix, usr)
    return site


def bundle_gui(app, site, *, standalone):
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
    bwrap = Path("/usr/bin/bwrap")
    if not bwrap.is_file() or bwrap.stat().st_mode & 0o6000:
        raise RuntimeError("Install an unprivileged bubblewrap package before building AI Studio.")
    binaries = [extension, bwrap, *(webkit / WK).glob("*Process"),
                *(webkit / WK / "injected-bundle").glob("*.so"), *(system / "gio/modules").glob("*.so")]
    indicator = webkit / "libayatana-appindicator3.so.1"
    if not indicator.exists():
        indicator = system / indicator.name
    binaries.append(indicator)
    if standalone:
        binaries.append(BLENDER / "blender")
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
    copy(bwrap, tools / "bwrap")
    copy("/usr/share/doc/bubblewrap/copyright", app / "usr/share/doc/bubblewrap/copyright")
    (tools / "wk").symlink_to(os.path.relpath(libs / WK, tools))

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
