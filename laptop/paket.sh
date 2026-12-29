#!/bin/bash
# Mac'te: masa bilgisayarına gidecek paketi yapar (yalnız depoya girmiş dosyalar). Kullanım: bash zifyr/laptop/paket.sh [çıktı.tar.gz]
set -euo pipefail
C=${1:-$HOME/Desktop/zifyr-laptop.tar.gz}
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
git archive --format=tar.gz --prefix=zifyr/ -o "$C" "HEAD:zifyr" -- laptop pi simulasyon garaj yaris assets/model/zifyr_v3.json ':(exclude)simulasyon/unity' ':(exclude)simulasyon/uygulama' ':(exclude)pi/tests' ':(exclude)pi/tasarim' ':(exclude)garaj/tests' ':(exclude)garaj/kart' \
  ':(exclude)yaris/ekran' ':(exclude)yaris/uygulama' ':(exclude)yaris/arastirma' ':(exclude)yaris/tests' ':(exclude)yaris/benzetim' ':(exclude,glob)yaris/*.md'
ls -lh "$C" | awk '{print $5, $NF}'
