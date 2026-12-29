#!/bin/sh
# Zifyr Tanı'nın hafif modelini üretir (pi/static/uc/model/tani.glb). Web modeli ya da tani-parca.js'teki düğümler değişince çalıştır.
set -e
cd "$(dirname "$0")/.."
TANI_PARCA=$(node --input-type=module -e 'import("'"$PWD"'/pi/static/tani-parca.js").then((m) => console.log(JSON.stringify(m.PARCALAR.flatMap((p) => p.dugum))))')
export TANI_PARCA
"${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" -b --factory-startup --python-exit-code 1 -P tools/tani_model.py > /tmp/tani_model.$$ 2>&1 || { tail -20 /tmp/tani_model.$$; rm -f /tmp/tani_model.$$; exit 1; }
grep "^TANI" /tmp/tani_model.$$; rm -f /tmp/tani_model.$$
