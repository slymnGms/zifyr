#!/bin/bash
# FPV kaput modulunu (src/fpv.py) olagan modelin kopyasina takar: out-fpv-pi ve out-fpv-takim. Olagan out/ ve depodaki moduller.json degismez.
#   bash tools/fpv_kit.sh [pi|takim] ...
cd "$(dirname "$0")/.." || exit 1
PY=$(cd "$(git rev-parse --path-format=absolute --git-common-dir)/.." && pwd)/.venv/bin/python3
BL=/Applications/Blender.app/Contents/MacOS/Blender
for t in ${*:-pi takim}; do
  d=$PWD/out-fpv-$t; rm -rf "$d"; mkdir "$d"
  cp -c out/*.blend out/*.json "$d/" 2>/dev/null || cp out/*.blend out/*.json "$d/"
  rm -f "$d/montaj_gercek.blend"
  BAT_FPV=$t BAT_OUT=$d BAT_PREVIEW=$d/onizleme "$BL" -b -t 4 --python-exit-code 1 -P build.py -- --only yan_kamera,fpv --no-render || exit 1
  # kitin kendi montaj verisi (depodaki assets/montaj.json degismez), sonra testler
  export BAT_FPV=$t BAT_OUT=$d BAT_BAGLANTI=$d/moduller.json BAT_MONTAJ_JSON=$d/montaj.json BAT_MONTAJ_HTML=$d/montaj.html BAT_GLB=$d/zifyr_v3.glb BAT_TEST_OUT=$d/montaj_test.json
  "$PY" -B ../../tools/montaj_kilavuz.py > "$d/kilavuz.txt" 2>&1 || { tail -5 "$d/kilavuz.txt"; exit 1; }
  for s in fpv montaj sozlesme kit_yuva; do
    f=$d/montaj.blend; [ $s = fpv ] && f=
    "$BL" -b $f -t 4 -P tools/${s}_test.py > "$d/$s.txt" 2>&1; echo "$t $s cikis $?"
  done
  "$BL" -b -t 4 -P tools/kamera_gorus.py 2>&1 | grep KAMERA
  BAT_BASKI=$d/baski "$BL" -b "$d/montaj.blend" -t 4 -P tools/baski.py -- . > "$d/baski.txt" 2>&1; grep "^fpv\|UYARI\|AÇIK\|KOPUK\|HATA" "$d/baski.txt" | cut -c1-200
  unset BAT_FPV BAT_OUT BAT_BAGLANTI BAT_MONTAJ_JSON BAT_MONTAJ_HTML BAT_GLB BAT_TEST_OUT
done
