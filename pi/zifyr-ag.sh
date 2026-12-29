#!/usr/bin/env bash
# Zifyr'in kendi Wi-Fi ağı: internet ve modem olmayan yerde telefon doğrudan Pi'ye bağlanır. install.sh --goz kurar.
#   sudo zifyr-ag kur      ağı hazırlar (açmaz); var olan parola değişmez
#   sudo zifyr-ag parola   ağın adını ve parolasını yazar
#   sudo zifyr-ag ac       ağı hemen açar (evdeki Wi-Fi'den ayrılır)
#   sudo zifyr-ag kapat    ağı kapatır, evdeki Wi-Fi'ye döner
#   zifyr-ag izle          servis: BEKLE saniye boyunca hiçbir ağa bağlanılamazsa ağı açar
# Ağ parolalıdır (WPA2); Pi'nin adresi hep 10.42.0.1. Kendi ağı açıkken evdeki ağa geri dönmez: kapat ya da yeniden başlat.
set -euo pipefail
export LC_ALL=C
AD=zifyr-arac; SSID=${ZIFYR_SSID:-Zifyr}; KART=${ZIFYR_WLAN:-wlan0}; BEKLE=${ZIFYR_BEKLE:-45}; ADIM=${ZIFYR_ADIM:-5}

parola_uret() {   # 14 harf ve rakam, karışan karakterler (0 o 1 l i) yok; en az bir rakam ve harf
  python3 -c '
import secrets
A = "abcdefghjkmnpqrstuvwxyz23456789"
while True:
    p = "".join(secrets.choice(A) for _ in range(14))
    if any(c.isdigit() for c in p) and any(c.isalpha() for c in p) and len(set(p)) > 6:
        print(p); break'
}

kur() {
  if ! nmcli -g connection.id connection show "$AD" >/dev/null 2>&1; then
    nmcli connection add type wifi ifname "$KART" con-name "$AD" autoconnect no ssid "$SSID" \
      wifi.mode ap wifi.band bg ipv4.method shared ipv4.addresses 10.42.0.1/24 ipv6.method disabled \
      wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$(parola_uret)" >/dev/null
  fi
  # pmf kapalı: Pi OS Trixie'de açık kalınca bazı telefonlar ağa giremiyor
  nmcli connection modify "$AD" wifi-sec.proto rsn wifi-sec.pairwise ccmp wifi-sec.group ccmp wifi-sec.pmf 1
}

izle() {
  local yok=0
  while true; do
    if [[ "$(nmcli -g GENERAL.STATE device show "$KART" 2>/dev/null || true)" == 100* ]]; then
      yok=0
    else
      yok=$((yok + ADIM))
      if ((yok >= BEKLE)); then
        echo "Bilinen Wi-Fi yok: $SSID ağı açılıyor (http://10.42.0.1:8080)"
        nmcli connection up "$AD" || echo "$SSID ağı açılamadı, yeniden denenecek" >&2
        yok=0
      fi
    fi
    sleep "$ADIM"
  done
}

case "${1:-}" in
  kur) kur ;;
  parola) echo "Wi-Fi ağı: $SSID"; echo "Parola:    $(nmcli -s -g 802-11-wireless-security.psk connection show "$AD")" ;;
  ac) nmcli connection up "$AD" ;;
  kapat) nmcli connection down "$AD" ;;
  izle) izle ;;
  *) sed -n '2,8s/^# \{0,1\}//p' "$0"; exit 2 ;;
esac
