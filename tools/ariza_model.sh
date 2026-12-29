#!/bin/sh
# Tanılama'nın parça modelini üretir (pi/static/ariza-model.bin). Model ya da ariza-cozum.json'daki parçalar değişince çalıştır.
set -e
cd "$(dirname "$0")/.."
BL=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
"$BL" -b --factory-startup -P tools/ariza_model.py 2>&1 | grep -E "^ARIZA|HATA|Error|Traceback" &
"$BL" -b --factory-startup -P tools/ariza_model.py -- parca 2>&1 | grep -E "^ARIZA|HATA|Error|Traceback"      # uygulamanın parça ve montaj modeli
wait
