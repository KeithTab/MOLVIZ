"""Portable release layout and Blender lookup behavior."""

import importlib
from pathlib import Path
import sys

from molviz import cli
from molviz.data import _map_reader


def test_lite_prefers_its_own_map_reader_without_changing_blender_paths(tmp_path, monkeypatch):
    user, pinned = tmp_path / "external", tmp_path / "bundled"
    for folder, version in ((user, "1.5.0"), (pinned, "1.4.3")):
        folder.mkdir()
        (folder / "mrcfile.py").write_text(f"__version__ = {version!r}\n")
    monkeypatch.syspath_prepend(str(user))
    monkeypatch.setenv("MOLVIZ_MAP_SITE", str(pinned))
    before = sys.path.copy()
    previous = sys.modules.pop("mrcfile", None)
    try:
        assert Path(_map_reader().__file__).parent == pinned
        assert sys.path == before
    finally:
        sys.modules.pop("mrcfile", None)
        if previous is not None:
            sys.modules["mrcfile"] = previous


def test_blender_selection_prefers_override_then_embedded_and_local(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "ROOT", tmp_path / "application")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "user"))
    monkeypatch.setenv("MOLVIZ_BLENDER", "/chosen/blender")
    embedded = cli.ROOT / ".tools/blender-5.3.0-linux-x64/blender"
    installed = tmp_path / "user/MOLVIZ/blender-5.3/blender"
    for file in (installed, embedded):
        file.parent.mkdir(parents=True)
        file.touch(mode=0o755)
    assert cli.blender_bin() == "/chosen/blender"
    monkeypatch.delenv("MOLVIZ_BLENDER")
    assert cli.blender_bin() == str(embedded)
    embedded.chmod(0o644)
    assert cli.blender_bin() == str(installed)


def test_source_distribution_carries_cpp_sources_and_no_local_products(monkeypatch):
    monkeypatch.syspath_prepend(str(cli.ROOT / "packaging"))
    bundle = importlib.import_module("build_bundle")
    sources = {file.relative_to(cli.ROOT).as_posix() for file in bundle.sources()}
    assert {
        "geometry/projects.py", "geometry/reference.py", "geometry/backend.py",
        "geometry/cpp/module.cpp", "geometry/cpp/mesh.hpp", "geometry/cpp/surface.hpp",
        "packaging/build_native.py", "packaging/appimage/runtime.py", "eval/bench_geometry.py",
    } <= sources
    assert not any(p.endswith((".so", ".AppImage", ".pyc")) or
                   p.startswith((".", "dist/", "out/", "studio/node_modules/")) for p in sources)


def test_staging_cannot_strip_the_installed_runtime(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(cli.ROOT / "packaging"))
    runtime = importlib.import_module("appimage.runtime")
    source = tmp_path / "source"
    data = b"\x7fELF" + bytes(65536)
    source.write_bytes(data)
    source.chmod(0o755)
    staged = runtime.copy(source, tmp_path / "stage/python")
    assert source.samefile(staged)

    def strip(command, *, check):
        assert check and command[0] == "strip" and command[-1] == staged
        Path(command[command.index("-o") + 1]).write_bytes(b"\x7fELF")

    monkeypatch.setattr(runtime.subprocess, "run", strip)
    runtime.strip_python(staged.parent)
    assert source.read_bytes() == data and not source.samefile(staged)
    assert staged.read_bytes() == b"\x7fELF" and staged.stat().st_mode & 0o111


def test_blender_filter_keeps_supported_render_kernels(monkeypatch):
    monkeypatch.syspath_prepend(str(cli.ROOT / "packaging"))
    runtime = importlib.import_module("appimage.runtime")
    folder = runtime.BLENDER / "5.3/scripts/addons_core/cycles/lib"
    keep = {"kernel_sm_86.cubin.zst", "kernel_sm_120.cubin.zst", "kernel_optix.ptx.zst"}
    omit = {"kernel_gfx1100.fatbin.zst", "kernel_rt_gfx1100.hipfb.zst"}
    assert runtime.blender_excludes(folder, list(keep | omit)) == omit
    assert runtime.PYTHON_EXCLUDES("", ["libpython3.13.a", "license.txt"]) == {"libpython3.13.a"}
