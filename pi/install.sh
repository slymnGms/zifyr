#!/usr/bin/env bash
# Zifyr kurulumu: Raspberry Pi 5, Raspberry Pi OS Lite (Bookworm, 64-bit) üzerinde çalıştır.
#   ./install.sh          paketler, I2C + I2S ses, açılışta başlayan servis
#   ./install.sh --https  ayrıca tarayıcıda oyun kolu için kendinden imzalı sertifika
#   ./install.sh --kart   ANA KART (ESP32-S3, USB): kapanınca gücü kesme betiği
#   ./install.sh --kart-b yedek yol B: MCP2515 + PCA9685 Pi'nin 40 pininde (can_protokol.md § 13)
set -euo pipefail
cd "$(dirname "$0")"
DIR="$(pwd)"
USER_NAME="$(id -un)"
HTTPS=0; KART=0; KARTB=0
for a in "$@"; do
  case "$a" in
    --https) HTTPS=1 ;;
    --kart) KART=1 ;;
    --kart-b) KARTB=1 ;;
    *) echo "Bilinmeyen seçenek: $a" >&2; exit 2 ;;
  esac
done

echo "→ Paketler"
sudo apt-get update -y
sudo apt-get install -y python3-aiohttp python3-gpiozero python3-lgpio python3-evdev python3-picamera2 \
  python3-smbus python3-serial python3-numpy alsa-utils i2c-tools bluetooth bluez openssl ffmpeg v4l-utils

echo "→ I2C (yalnız yol B ve eski kurulum kullanır; zararsız)"
sudo raspi-config nonint do_i2c 0

CFG=/boot/firmware/config.txt
[[ -f $CFG ]] || CFG=/boot/config.txt
SES=$(python3 -c 'import json; print(int(bool(json.load(open("config.json")).get("opsiyon", {}).get("ses"))))')
if [[ $SES == 1 ]]; then
echo "→ I2S ses (MAX98357A; config.json → opsiyon.ses)"
if ! grep -q "^dtoverlay=max98357a" "$CFG"; then
  sudo sed -i 's/^dtparam=audio=on/#dtparam=audio=on/' "$CFG"
  # sdmode-pin verilmezse sürücü GPIO 4'ü alır (elektrik/kartlar.md)
  echo "dtoverlay=max98357a,sdmode-pin=20" | sudo tee -a "$CFG" >/dev/null
fi
sudo sed -i 's/^dtoverlay=max98357a$/dtoverlay=max98357a,sdmode-pin=20/' "$CFG"
fi

echo "→ 5 A besleme (düşürücü PD konuşmaz; Pi 5 USB çıkışlarını 600 mA'de tutmasın)"
grep -q "^usb_max_current_enable=1" "$CFG" || echo "usb_max_current_enable=1" | sudo tee -a "$CFG" >/dev/null

if [[ $KART == 1 ]]; then
  echo "→ ANA KART: Pi kapanınca gücü kes"
  # Bu klasördeki betikler, dosya sistemleri salt okunur olduktan sonra, en son çalışır. Kart 15 sn sonra PWR_KILL_N'i çeker.
  # Araçta DENENMEDİ: ilk kurulumda Pi'nin yeşil ışığının güç kesilmeden önce söndüğünü gözle doğrula.
  sudo tee /usr/lib/systemd/system-shutdown/zifyr-guc >/dev/null <<KAPAT
#!/bin/sh
[ "\$1" = poweroff ] && exec /usr/bin/python3 -B $DIR/zifyr.py --guc-kes 15
exit 0
KAPAT
  sudo chmod 755 /usr/lib/systemd/system-shutdown/zifyr-guc
fi
if [[ $KARTB == 1 ]]; then
  echo "→ Yol B: CAN (MCP2515), GNSS UART'ı, kapanınca gücü kesme"
  for line in "dtparam=spi=on" "dtoverlay=mcp2515-can0,oscillator=16000000,interrupt=25" "dtoverlay=uart0-pi5" \
              "dtoverlay=gpio-poweroff,gpiopin=24" "dtparam=i2c_arm_baudrate=400000"; do
    grep -qxF "$line" "$CFG" || echo "$line" | sudo tee -a "$CFG" >/dev/null
  done
fi

if [[ "$(tr -d '\0' </proc/device-tree/model 2>/dev/null)" != *"Pi 5"* ]]; then
  echo "  ! Bu kart Pi 5 değil. Kod Pi 4'te de çalışır; usb_max_current_enable satırı zararsızdır."
fi

echo "→ Erişim grupları (oyun kolu, GPIO, I2C, kamera, ses)"
sudo usermod -aG input,gpio,i2c,video,audio,dialout "$USER_NAME"   # dialout: ESP32 seri portu

ARGS="--port 8080"
if [[ $HTTPS == 1 ]]; then
  echo "→ https sertifikası (10 yıl, zifyr.local)"
  mkdir -p "$DIR/certs"
  openssl req -x509 -newkey rsa:2048 -nodes -days 3650 \
    -keyout "$DIR/certs/key.pem" -out "$DIR/certs/cert.pem" \
    -subj "/CN=zifyr.local" -addext "subjectAltName=DNS:zifyr.local,DNS:localhost"
  ARGS="--port 8443 --cert $DIR/certs/cert.pem --key $DIR/certs/key.pem"
fi

echo "→ Servis: zifyr.service"
sudo tee /etc/systemd/system/zifyr.service >/dev/null <<UNIT
[Unit]
Description=Zifyr kumanda sunucusu
After=network-online.target bluetooth.target sound.target
Wants=network-online.target

[Service]
User=$USER_NAME
WorkingDirectory=$DIR
ExecStart=/usr/bin/python3 $DIR/zifyr.py $ARGS
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable zifyr

PORT=8080; SCHEME=http
[[ $HTTPS == 1 ]] && PORT=8443 && SCHEME=https
echo
echo "Hazır. Şimdi: sudo reboot  (I2C, I2S ve grup izinleri açılışta devreye girer)"
echo "Sonra:  python3 zifyr.py --check   (önce: sudo systemctl stop zifyr)"
echo "Sürüş ekranı: $SCHEME://$(hostname).local:$PORT"
echo "Günlük: journalctl -u zifyr -f"
