#!/bin/sh
# Tanılama'nın parça modelini (pi/static/ariza-model.bin) ve iPhone uygulamasının parça ve gövde modellerini üretir. Model ya da ariza-cozum.json'daki parçalar değişince çalıştır.
set -e
cd "$(dirname "$0")/.."
BL=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
"$BL" -b --factory-startup -P tools/ariza_model.py 2>&1 | grep -E "^ARIZA|HATA|Error|Traceback" &
G=simulasyon/uygulama; [ ! -f $G/govde.py ] || "$BL" -b --factory-startup --python-exit-code 1 -P $G/govde.py -- assets/model/zifyr_v3.glb $G/ios/Zifyr/Gorsel/govde.bin 2>&1 | grep -E "Error|Traceback" &      # uygulamanın ve benzetimin saydam gövdesi
"$BL" -b --factory-startup -P tools/ariza_model.py -- parca 2>&1 | grep -E "^ARIZA|HATA|Error|Traceback"      # uygulamanın parça ve montaj modeli
wait
tools/tani_model.sh      # Zifyr Tanı'nın hafif modeli
