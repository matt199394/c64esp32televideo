#!/usr/bin/env bash
# Genera pages_data.inc e assembla il PRG PETSCII.
# Uso:
#   ./build.sh                 # riscarica le pagine da RAI (con fallback cache)
#   ./build.sh --offline       # usa solo i PNG in pages/
set -euo pipefail
cd "$(dirname "$0")"
python3 make_petscii_pages.py "$@"
mkdir -p build
acme -f cbm -o build/televideo_petscii.prg \
     --vicelabels build/televideo_petscii.vs \
     -l build/televideo_petscii.lbl \
     -r build/televideo_petscii.rep \
     televideo_petscii.asm
echo "Creato build/televideo_petscii.prg"
