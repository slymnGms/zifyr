#!/bin/sh
# Blender v3 modelinden 3d.html varlıklarını üretir. out/ dosyalarına yazmaz: montaj.blend geçici kopyada açılır.
set -e
cd "$(dirname "$0")/.."
BL=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
python3 -B blender/v3/src/gercek/hafif_jpg.py
TMP=$(mktemp -d)
cp blender/v3/out/montaj.blend "$TMP/"
trap 'rm -r "$TMP"' EXIT
D=0
"$BL" -b "$TMP/montaj.blend" --python-exit-code 1 -P tools/web_model.py -- "$PWD/assets/model" > "$TMP/log" 2>&1 || D=$?
grep -E "^WEB|Error|Traceback|assert" "$TMP/log" || true
exit $D
