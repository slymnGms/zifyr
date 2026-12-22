#!/bin/bash
# Bütün film: planlar, kapanış yazısı, parıltı, ses, video. Yarıda kesilirse aynı komutla sürer. VERI=<veri> sh film.sh <genişlik> <örnek> <kare klasörü> <çıktı.mp4>
D=$(cd "$(dirname "$0")" && pwd); VERI=${VERI:-.}; export VERI; set -e
sh "$D/cekim.sh" $1 $2 "$3"
caffeinate -is /Applications/Blender.app/Contents/MacOS/Blender -b -P "$D/ad_film.py" -- $1 $(($2*2)) "$3" 2>&1 | grep -E "SURE|Error"
P=$3/parlak; mkdir -p "$P"; ls "$3"/f_[0-9][0-9][0-9][0-9].png | HEDEF=$P xargs -P 4 -n 48 python3 "$D/parla.py"
# Yamalar: yama/<ad>_<ilk>_<son>.mp4 (yarı hızda, her kare iki kez) o karelerin yerine geçer
for y in "$D"/yama/*_[0-9][0-9][0-9][0-9]_[0-9][0-9][0-9][0-9].mp4; do
  [ -f "$y" ] || continue
  b=$(basename "$y" .mp4); son=${b##*_}; b=${b%_*}; ilk=${b##*_}; H=$(python3 -c "print(round($1/2.39/2)*2)")
  ffmpeg -y -loglevel error -i "$y" -vf "select='not(mod(n,2))',scale=$1:$H:flags=lanczos,setsar=1" -fps_mode vfr -frames:v $((10#$son-10#$ilk+1)) -start_number $((10#$ilk)) "$P/f_%04d.png"
  echo "YAMA $(basename "$y")"
done
sh "$D/birlestir.sh" "$P" "$VERI/ses.bin" "$4" && rm -r "$P"
