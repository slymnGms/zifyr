#!/bin/bash
# MODUL taban karti (bos modul yeri) ve kablosu, olagan modelin kopyasinda: out-ek-modul. Olagan out/ ve depodaki moduller.json degismez.
# Kopyanin ustune TAM derleme: govdenin bosaltmalari out/ icindeki onceki parcalardan hesaplanir, bos klasorde eksik kalir; yalniz kablolar kurulursa oteki kablolar da yer degistirir.
#   bash tools/ek_modul_kit.sh        kitin dort klipsi stl/modul/ altina yazilir
cd "$(dirname "$0")/.." || exit 1
PY=$(cd "$(git rev-parse --path-format=absolute --git-common-dir)/.." && pwd)/.venv/bin/python3
BL=/Applications/Blender.app/Contents/MacOS/Blender
d=${BAT_OUT:-$PWD/out-ek-modul}; mkdir -p "$d"
cp out/*.blend out/*.json "$d/"; rm -f "$d"/montaj_gercek.blend*
export BAT_OPSIYON=ses,dusme,isi,ir_alici,ek_modul BAT_OUT=$d BAT_PREVIEW=$d/onizleme
"$BL" -b -t 4 --python-exit-code 1 -P build.py -- --no-render > "$d/derleme.txt" 2>&1 || { tail -5 "$d/derleme.txt"; exit 1; }
grep -E "KLIPS EK_J|KABLO EK_J|BAGLANTI" "$d/derleme.txt"
export BAT_BAGLANTI=$d/moduller.json BAT_MONTAJ_JSON=$d/montaj.json BAT_MONTAJ_HTML=$d/montaj.html BAT_GLB=$d/zifyr_v3.glb BAT_TEST_OUT=$d/montaj_test.json
"$PY" -B ../../tools/montaj_kilavuz.py > "$d/kilavuz.txt" 2>&1 || { tail -5 "$d/kilavuz.txt"; exit 1; }
for s in montaj sozlesme ek_modul; do
  "$BL" -b "$d/montaj.blend" -t 4 -P tools/${s}_test.py > "$d/$s.txt" 2>&1; echo "$s cikis $?"; grep -E 'GECTI|GEÇTİ|KALDI|HATA' "$d/$s.txt" | tail -4 | cut -c1-200
done
BAT_BASKI=$d/baski "$BL" -b "$d/montaj.blend" -t 4 -P tools/baski.py -- . > "$d/baski.txt" 2>&1; grep "^modul\|UYARI\|AÇIK\|KOPUK\|DENETIMI" "$d/baski.txt" | cut -c1-200
mkdir -p stl/modul && cp "$d"/baski/modul/klips_ek_*.stl stl/modul/
