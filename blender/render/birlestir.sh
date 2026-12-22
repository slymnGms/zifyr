#!/bin/sh
# Kareleri ve sesi videoya çevirir. sh birlestir.sh <kare klasörü> <ses.bin> <çıktı.mp4>
n=$(ls "$1" | grep -c '^f_[0-9]*\.png$'); [ "$n" -eq 1728 ] || { echo "eksik: $n / 1728 kare"; exit 1; }
ffmpeg -y -loglevel error -framerate 24 -i "$1/f_%04d.png" -f s16le -ar 48000 -ac 2 -i "$2" -af "volume=3dB,alimiter=limit=0.89:level=false" -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -vf "scale=out_color_matrix=bt709" -c:a aac -b:a 256k -movflags +faststart "$3" && ffprobe -v error -show_entries format=duration,size -of csv=p=0 "$3"
