#!/bin/sh
# Montaj kılavuzu görselleri: previews/montaj/adim_XX.jpg (beyaz zemin, çizgi çizim, ok ve numara).
# out/ içine yazmaz. Önce: python3 ../../tools/montaj_kilavuz.py (assets/montaj.json)
set -e
cd "$(dirname "$0")/.."
BL=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
TMP=$(mktemp -d)
"$BL" -b -P tools/montaj_adimlari.py -- "$TMP" "$@" 2>&1 | grep -E "^ADIM|UYARI|Error|Traceback" || true
python3 tools/montaj_gorsel.py "$TMP" previews/montaj
rm -r "$TMP"
