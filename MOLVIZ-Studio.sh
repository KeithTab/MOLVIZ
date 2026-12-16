#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ ! -x .conda/molviz/bin/python ]] || ! .conda/molviz/bin/python -c 'import pytauri_wheel, molviz.desktop.native' 2>/dev/null; then
    bash ./setup.sh
fi
.conda/molviz/bin/python packaging/studio_runtime.py
exec .conda/molviz/bin/python -m molviz.desktop.native "$@"
