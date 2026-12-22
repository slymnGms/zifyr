#!/bin/sh
# Filmin tamamını çizer; yarıda kesilirse aynı komutla kaldığı yerden sürer. VERI=<veri klasörü> sh cekim.sh <genişlik> <örnek> <kare klasörü> [plan nolari]
W=$1; SPP=$2; OUT=$3; shift 3; D=$(cd "$(dirname "$0")" && pwd); [ $# -eq 0 ] && set -- $(seq 0 53)
mkdir -p "$OUT"; VERI=${VERI:-.}; export VERI
for p in "$@"; do
  [ $(df -m "$OUT" | awk 'NR==2{print $4}') -lt 4000 ] && { echo "DISK DOLUYOR, durdum"; exit 1; }
  caffeinate -is nice -n 5 /Applications/Blender.app/Contents/MacOS/Blender -b -P "$D/film.py" -- $p 0-999 $W $SPP "$OUT" 2>&1 | grep -E "SURE|TAMAM|Error"
done
echo "KARE $(ls "$OUT" | grep -c '^f_[0-9]*\.png$')"
