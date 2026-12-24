#!/bin/sh
# Sama seperti ms.cmd, untuk Mac atau Linux.
SINI=$(cd "$(dirname "$0")" && pwd)
B=${BLENDER_EXE:-$(command -v blender || echo /Applications/Blender.app/Contents/MacOS/Blender)}
[ -x "$B" ] || { echo "Blender tidak ditemukan. Isi BLENDER_EXE."; exit 2; }
exec "$B" -b --factory-startup --python-exit-code 1 -P "$SINI/mstock.py" -- "$@"
