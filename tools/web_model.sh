#!/bin/sh
# Blender v3 modelinden 3d.html varlıklarını üretir. out/ dosyalarına yazmaz: montaj.blend geçici kopyada açılır.
set -e
cd "$(dirname "$0")/.."
BL=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
TMP=$(mktemp -d)
cp blender/v3/out/montaj.blend "$TMP/"
"$BL" -b "$TMP/montaj.blend" -P tools/web_model.py -- "$PWD/assets/model" 2>&1 | grep -E "^WEB|Error|Traceback|assert" || true
rm -r "$TMP"
