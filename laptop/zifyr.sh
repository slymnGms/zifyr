#!/usr/bin/env bash
# Masa bilgisayarında tek komut (laptop/README.md)
#   ./laptop/zifyr.sh masaustu           tam ekran denetim paneli (laptop/panel.py); --metin: yazılı sürümü
#   ./laptop/zifyr.sh sur [...]          kartsız: ekrandaki aracı sür (simulasyon/calistir.py)
#   ./laptop/zifyr.sh oyun               bu bilgisayar araç olur: kol ve telefon buraya, görüntü Mac'teki oyunda (oyun/linux-arac.sh)
#   ./laptop/zifyr.sh kartlar            takılı USB kartlarını göster
#   ./laptop/zifyr.sh yukle zone_m_ilk   takılı TEK karta yazılım yükle
#   ./laptop/zifyr.sh olc kopru [...]    kart ölçümleri (pi/tools/masa_olcum.py). "gecikme" burada olmaz: Pi 5 ister
#   ./laptop/zifyr.sh garaj              garaj bu bilgisayarda: yönetici, web ekranı ve yarış; Unity ve araçlar Mac'te (garaj/mac.sh)
#   ./laptop/zifyr.sh masa [...]         gerçek kartlarla ekrandaki aracı sür (simulasyon/masa.py)
set -euo pipefail
BEN=$(realpath "$0"); cd "$(dirname "$BEN")/.."
K=${1:-}; shift || true
portlar() { python3 -B pi/usb_kart.py; }                     # yalnız kart olabilecek kapılar; laptopun dahili modemi değil
# Uyku engeline izin yoksa (uzak oturum) iş engelsiz sürer
uyanik() {
  local E=(systemd-inhibit --what=sleep:idle:handle-lid-switch --who=Zifyr --why="masa denemesi")
  if command -v systemd-inhibit >/dev/null && [[ -d /run/systemd/system ]] && "${E[@]}" true 2>/dev/null; then exec "${E[@]}" "$@"; fi
  echo "Uyku engeli alınamadı: deneme sırasında bilgisayar uyuyabilir." >&2; exec "$@"
}
case "$K" in
  masaustu)
    # Ekran varsa grafik panel (laptop/panel.py); --metin, uzak terminal ya da tarayıcısız bilgisayar: yazılı panel (laptop/masaustu.py)
    if [[ ${1:-} == --metin ]]; then shift; elif [[ -n ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]]; then
      D=0; (uyanik python3 -B laptop/panel.py "$@") || D=$?
      [[ $D != 0 ]] || exit 0
      echo "Grafik panel açılamadı ($D), yazılı panel açılıyor." >&2
    fi
    # Terminaldeyse orada, masaüstü simgesinden geldiyse kendi tam ekran penceresinde
    if [[ -t 1 || -z ${DISPLAY:-} ]]; then uyanik python3 -B laptop/masaustu.py; fi
    command -v xterm >/dev/null || { echo "xterm yok: önce laptop/kur.sh" >&2; exit 1; }
    exec xterm -T Zifyr -fullscreen -fa "DejaVu Sans Mono" -fs "${ZIFYR_PUNTO:-13}" -bg "#121212" -fg "#d0d0d0" -b 12 +sb -xrm "XTerm*termName: xterm-256color" -e bash "$BEN" masaustu --metin ;;
  sur) cd simulasyon; uyanik python3 -B calistir.py "$@" ;;
  oyun) cd simulasyon; uyanik python3 -B calistir.py --ag --kol "$@" ;;
  masa) cd simulasyon; uyanik python3 -B masa.py "$@" ;;
  garaj) uyanik python3 -B garaj/baslat.py --uzak --veri "${XDG_CONFIG_HOME:-$HOME/.config}/zifyr/garaj" "$@" ;;      # kayıt paketin dışında: yeni paket açılınca bağlantı kodu değişmesin
  kartlar) P=$(portlar); [[ -n $P ]] && echo "$P" || { echo "USB kartı görünmüyor. Kablo veri kablosu mu, kartın ışığı yanıyor mu?"; exit 1; } ;;
  yukle)
    [[ ${1:-} == zone_* ]] || { echo "Hangi yazılım? zone_m_ilk, zone_r_ilk ya da zone_f_ilk" >&2; exit 2; }
    S=$(portlar | grep -c . || true); [[ $S == 1 ]] || { echo "Yükleme için yalnız o kart takılı olmalı; şu an $S kart görünüyor." >&2; portlar >&2; exit 1; }
    P=$(portlar); cd pi/bolge; exec "$HOME/.venvs/pio/bin/pio" run -j 2 -e "$1" -t upload --upload-port "$P" ;;
  olc)
    if [[ ${1:-} == gecikme ]]; then echo "Bu ölçüm Pi 5 ister: gaz darbesi Pi'nin GPIO 5 pininden okunur. Atlanmaz, Pi'de yapılır." >&2; exit 2; fi
    cd pi; exec python3 -B tools/masa_olcum.py "$@" ;;
  *) sed -n '3,10p' "$BEN" | sed 's/^# *//'; exit 2 ;;
esac
