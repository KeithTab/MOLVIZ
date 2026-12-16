"""Compile the optional geometry module for CPython 3.12+ and Blender."""

import os
from pathlib import Path
import shutil
import subprocess
import sysconfig
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src/molviz/geometry/cpp"
BINARY = "_mesh.abi3.so"


def build_native(dest=SOURCE.parent):
    compiler = shutil.which(os.getenv("CXX", "c++"))
    if not compiler:
        raise SystemExit("Install a C++17 compiler or set CXX before building the geometry extension.")
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        output = Path(tmp) / BINARY
        subprocess.run([
            compiler, "-std=c++17", "-O3", "-fPIC", "-shared", "-fvisibility=hidden",
            "-fvisibility-inlines-hidden", "-ffp-contract=off", "-fno-builtin-pow",
            "-Wall", "-Wextra", "-Werror", "-s", "-I", sysconfig.get_path("include"),
            *sorted(SOURCE.glob("*.cpp")), "-o", output,
        ], check=True)
        os.replace(output, dest / BINARY)
    return dest / BINARY


if __name__ == "__main__":
    print(build_native())
