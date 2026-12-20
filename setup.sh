#!/usr/bin/env bash
# Rebuild the host environment and pinned Linux Blender side by side.
set -euo pipefail
cd "$(dirname "$0")"
if type module >/dev/null 2>&1; then
    module add Miniforge3/25.3.0-3
fi
command -v conda >/dev/null || { echo "Load Miniforge3/25.3.0-3 first." >&2; exit 1; }
prefix="$PWD/.conda/molviz"
export CONDA_PKGS_DIRS="$PWD/.conda/pkgs"
mkdir -p "$CONDA_PKGS_DIRS" "$PWD/.tools"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
# Use the exact cached archives where available. Keep the canonical lock portable.
"$(conda info --base)/bin/python" - "$(conda info --base)/pkgs" "$scratch/lock" <<'PY'
import sys
from pathlib import Path
from urllib.parse import urlparse
cache = Path(sys.argv[1])
lines = []
for line in Path("packaging/locks/conda-linux-64.lock").read_text().splitlines():
    if line.startswith("https://"):
        url = urlparse(line)
        local = cache/Path(url.path).name
        if local.is_file():
            line = local.as_uri()+"#"+url.fragment
    lines.append(line)
Path(sys.argv[2]).write_text("\n".join(lines)+"\n")
PY
if [[ -x "$prefix/bin/python" ]]; then
    conda install -y --prefix "$prefix" --file "$scratch/lock"
else
    conda create -y --prefix "$prefix" --file "$scratch/lock"
fi
wheelhouse="$PWD/.tools/studio-wheels"
mkdir -p "$wheelhouse"
requirements=(-r packaging/locks/studio-linux-py312.lock)
if ! "$prefix/bin/python" -m pip install --disable-pip-version-check --no-index --find-links "$wheelhouse" --require-hashes "${requirements[@]}"; then
    "$prefix/bin/python" -m pip download --no-deps --only-binary=:all: --require-hashes "${requirements[@]}" -d "$wheelhouse"
    "$prefix/bin/python" -m pip install --no-index --find-links "$wheelhouse" --require-hashes "${requirements[@]}"
fi
"$prefix/bin/python" packaging/studio_runtime.py
"$prefix/bin/python" -m pip install --no-index --no-build-isolation -e ".[desktop,mcp,test]"
if command -v "${CXX:-c++}" >/dev/null 2>&1; then
    "$prefix/bin/python" packaging/build_native.py
else
    echo "C++17 compiler unavailable. Using the Python geometry implementation."
fi
release=blender-5.3.0-linux-x64
if [[ ! -x ".tools/$release/blender" ]]; then
    archive=${MOLVIZ_BLENDER_ARCHIVE:-"$scratch/$release.tar.xz"}
    if [[ -z "${MOLVIZ_BLENDER_ARCHIVE:-}" ]]; then
        curl --fail --location --retry 2 -o "$archive" "https://download.blender.org/release/Blender5.3/$release.tar.xz"
    fi
    echo "dacb8264197a3f7fda6001285a5a506fc97ee943881261c2c3bd63c882f22e05  $archive" | sha256sum --check
    tar -xJf "$archive" -C "$scratch"
    mv "$scratch/$release" .tools/
fi
".tools/$release/blender" --version | sed -n '1p'
"$prefix/bin/molviz" --help
