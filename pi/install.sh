#!/usr/bin/env bash
# Zifyr kurulumu: Raspberry Pi 5, Raspberry Pi OS Lite (Bookworm, 64-bit) üzerinde çalıştır.
#   ./install.sh          paketler, I2C + I2S ses, açılışta başlayan servis
#   ./install.sh --https  ayrıca tarayıcıda oyun kolu için kendinden imzalı sertifika
#   ./install.sh --kart   ANA KART (ESP32-S3; USB ya da Pi şeridi): kapanınca gücü kesme betiği
#   ./install.sh --iki-surum  ~/zifyr altında iki sürüm yan yana; telefondan imzalı güncelleme (koruma.md § 4)
# Beyin kartı ya da Pi şeridi (araç profilinde can.hat "uart"; bolge/beyin-bagi.md): seri hat ve besleme ayarı kendiliğinden yapılır, başka araçta yapılmaz.
#   ./install.sh --goz    yalnız kamera (MN-78 denemesi, ../goz-denemesi.md): kart, I2C ve ses kurulmaz; evdeki Wi-Fi yoksa Pi kendi ağını açar
#   ./install.sh --kart-b yedek yol B: MCP2515 + PCA9685 Pi'nin 40 pininde (can_protokol.md § 13)
set -euo pipefail
cd "$(dirname "$0")"
DIR="$(pwd)"
USER_NAME="$(id -un)"
HTTPS=0; KART=0; KARTB=0; IKI=0; DISARI=0; GOZ=0
for a in "$@"; do
  case "$a" in
    --https) HTTPS=1 ;;
    --kart) KART=1 ;;
    --kart-b) KARTB=1 ;;
    --iki-surum) IKI=1 ;;
    --disari) DISARI=1 ;;
    --goz) GOZ=1 ;;
    *) echo "Bilinmeyen seçenek: $a" >&2; exit 2 ;;
  esac
done

if [[ $GOZ == 1 ]]; then
  if [[ $KART == 1 || $KARTB == 1 ]]; then echo "--goz ile --kart ya da --kart-b birlikte olmaz: Göz adımında kart yok." >&2; exit 2; fi
  echo "→ Araç: MN-78, yalnız kamera (config.json → arac)"
  sed -i 's/^\( *"arac": *\)"[^"]*"/\1"mn-78"/' config.json
  [[ "$(python3 -B -c 'import arac; print(arac.deger("drive"))')" == yok ]] || { echo "Araç seçilemedi: config.json içinde \"arac\": \"mn-78\" olmalı" >&2; exit 1; }
fi

HAT=$(python3 -B -c 'import arac; print(arac.deger("can.hat") or "usb")')
if [[ $HAT == uart && $KARTB == 1 ]]; then
  echo "Seri hatlı kart (can.hat uart) ile --kart-b birlikte olmaz: ikisi de GPIO14, 15 ve 24'ü kullanır." >&2; exit 2
fi

echo "→ Paketler"
sudo apt-get update -y
if [[ $GOZ == 1 ]]; then   # kart, ses ve oyun kolu paketleri yok: kurulum kısalır
sudo apt-get install -y python3-aiohttp python3-numpy python3-opencv python3-pil openssl ffmpeg v4l-utils avahi-utils \
  network-manager dnsmasq-base nftables iw
else
sudo apt-get install -y python3-aiohttp python3-gpiozero python3-lgpio python3-evdev python3-picamera2 \
  python3-smbus python3-serial python3-numpy python3-opencv python3-pil alsa-utils i2c-tools bluetooth bluez openssl ffmpeg v4l-utils avahi-utils
fi

if [[ $GOZ == 0 ]]; then
echo "→ I2C (yalnız yol B ve eski kurulum kullanır; zararsız)"
sudo raspi-config nonint do_i2c 0
fi

CFG=/boot/firmware/config.txt
[[ -f $CFG ]] || CFG=/boot/config.txt
SES=$(python3 -B -c 'import arac; print(int(bool(arac.deger("opsiyon.ses"))))')
if [[ $SES == 1 ]]; then
echo "→ I2S ses (MAX98357A; araç profili → opsiyon.ses)"
if ! grep -q "^dtoverlay=max98357a" "$CFG"; then
  sudo sed -i 's/^dtparam=audio=on/#dtparam=audio=on/' "$CFG"
  # sdmode-pin verilmezse sürücü GPIO 4'ü alır (elektrik/kartlar.md)
  echo "dtoverlay=max98357a,sdmode-pin=20" | sudo tee -a "$CFG" >/dev/null
fi
sudo sed -i 's/^dtoverlay=max98357a$/dtoverlay=max98357a,sdmode-pin=20/' "$CFG"
fi

if [[ $GOZ == 0 ]]; then   # powerbank 5 A vermez: USB sınırı 600 mA'de kalır, kamera onun altında çalışır
echo "→ 5 A besleme (düşürücü PD konuşmaz; Pi 5 USB çıkışlarını 600 mA'de tutmasın)"
grep -q "^usb_max_current_enable=1" "$CFG" || echo "usb_max_current_enable=1" | sudo tee -a "$CFG" >/dev/null
fi

if [[ $HAT == uart ]]; then
  TUR=$(python3 -B beyin_bagi.py --tur)
  echo "→ $TUR: Pi'nin seri hattı (GPIO14 / 15) karta, seri konsol kapalı"
  sudo apt-get install -y esptool
  CMD="${CFG%/*}/cmdline.txt"
  uygula() {   # $1: dosya, $2: beyin_bagi.py seçeneği. Değişiklik yoksa dosyaya dokunmaz; ilk hâli .zifyr-yedek adıyla saklanır.
    local yeni; yeni=$(mktemp)
    python3 -B beyin_bagi.py "$2" <"$1" >"$yeni"
    if [[ -s $yeni ]] && ! cmp -s "$1" "$yeni"; then
      [[ -f $1.zifyr-yedek ]] || sudo cp "$1" "$1.zifyr-yedek"
      sudo cp "$yeni" "$1"
    fi
    rm -f "$yeni"
  }
  uygula "$CFG" --config-txt
  uygula "$CMD" --cmdline
  sudo systemctl disable --now serial-getty@ttyAMA0.service 2>/dev/null || true
  echo "  Pi beslemeyi pinlerden alıyor. Bir kez elle: sudo rpi-eeprom-config --edit  →  PSU_MAX_CURRENT=5000 satırını ekle."
  if [[ $TUR == "Ana kart" ]]; then
    echo "  Pi şeridi: K_BEYIN takılıyken K_PI, K_USBC ve K_USB takılmaz. ESP32 modülünün R7 direnci sökülmeden hat çalışmaz (elektrik/pi-seridi-sema.md)."
  fi
fi

CALIS="$DIR"; ACAN="$DIR/zifyr.py"
if [[ $IKI == 1 ]]; then
  echo "→ İki sürüm yan yana: $HOME/zifyr"
  python3 -B guncelleme.py --kok "$HOME/zifyr" --yerel "$DIR"
  # Kayıt tekrarının 3D modeli iki sürümün ortak malıdır: kayit_aktar.MODEL sürüm klasörünün yanındaki assets/model'e bakar
  if [[ -f "$DIR/../assets/model/zifyr_v3.glb" ]]; then
    mkdir -p "$HOME/zifyr/assets/model"
    cp "$DIR/../assets/model/zifyr_v3."{glb,json} "$HOME/zifyr/assets/model/"
  else
    echo "  ! 3D model bulunamadı: kayıt tekrarında araç görünmez"
  fi
  CALIS="$HOME/zifyr"; ACAN="$HOME/zifyr/baslat.py"
fi

echo "→ Unutma koruması: Pi'yi parola sormadan kapatma izni (yalnız bu komut)"
echo "$USER_NAME ALL=(root) NOPASSWD: /usr/bin/systemctl poweroff" | sudo tee /etc/sudoers.d/zifyr-kapat >/dev/null
sudo chmod 440 /etc/sudoers.d/zifyr-kapat

if [[ $DISARI == 1 ]]; then
  echo "→ Dışarıdan nöbet izleme: WireGuard ve tünel yardımcısı (../ev.md). Tüneli açmaz; açmak panelden, sahibin onayıyla"
  sudo apt-get install -y wireguard-tools nftables
  sudo install -o root -g root -m 755 "$DIR/tunel.py" /usr/local/sbin/zifyr-tunel
  # Sunucu yalnız bu dört işi yönetici olarak çalıştırabilir; dosyayı değiştiremez
  echo "$USER_NAME ALL=(root) NOPASSWD: /usr/local/sbin/zifyr-tunel kur, /usr/local/sbin/zifyr-tunel ac, /usr/local/sbin/zifyr-tunel kapat, /usr/local/sbin/zifyr-tunel sil" | sudo tee /etc/sudoers.d/zifyr-tunel >/dev/null
  sudo chmod 440 /etc/sudoers.d/zifyr-tunel
  sudo visudo -cf /etc/sudoers.d/zifyr-tunel >/dev/null || { sudo rm -f /etc/sudoers.d/zifyr-tunel; echo "Yetki dosyası geçersiz, silindi" >&2; exit 1; }
fi

if [[ $KART == 1 ]]; then
  echo "→ ANA KART: Pi kapanınca gücü kes"
  # Bu klasördeki betikler, dosya sistemleri salt okunur olduktan sonra, en son çalışır. Kart 15 sn sonra PWR_KILL_N'i çeker.
  # Araçta DENENMEDİ: ilk kurulumda Pi'nin yeşil ışığının güç kesilmeden önce söndüğünü gözle doğrula.
  sudo tee /usr/lib/systemd/system-shutdown/zifyr-guc >/dev/null <<KAPAT
#!/bin/sh
[ "\$1" = poweroff ] && exec /usr/bin/python3 -B $ACAN --guc-kes 15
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
GRUP=input,gpio,i2c,video,audio,dialout   # dialout: ESP32 seri portu
[[ $GOZ == 1 ]] && GRUP=video
sudo usermod -aG "$GRUP" "$USER_NAME"

if [[ $GOZ == 0 ]]; then
echo "→ Kara kutu: ZIFYR adlı USB bellek (exFAT ya da FAT32)"
# user: servis kullanıcısı parola istemeden bağlar ve çıkarır; nofail + noauto: bellek yokken açılış beklemez
sudo mkdir -p /mnt/zifyr-kayit
if ! grep -q "/mnt/zifyr-kayit" /etc/fstab; then
  echo "LABEL=ZIFYR /mnt/zifyr-kayit exfat,vfat noauto,user,nofail,noatime,uid=$(id -u),gid=$(id -g),umask=0077 0 0" | sudo tee -a /etc/fstab >/dev/null
  sudo systemctl daemon-reload
fi
fi

if [[ $GOZ == 1 ]]; then
  echo "→ Aracın kendi Wi-Fi ağı: bilinen ağ bulunmazsa Pi kendisi açar"
  sudo raspi-config nonint do_wifi_country TR   # ülke seçilmeden Wi-Fi yayını kapalıdır
  sudo install -o root -g root -m 755 "$DIR/zifyr-ag.sh" /usr/local/sbin/zifyr-ag
  sudo /usr/local/sbin/zifyr-ag kur
  sudo tee /etc/systemd/system/zifyr-ag.service >/dev/null <<UNIT
[Unit]
Description=Zifyr: bilinen Wi-Fi yoksa aracın kendi ağı
After=NetworkManager.service
Wants=NetworkManager.service

[Service]
ExecStart=/usr/local/sbin/zifyr-ag izle
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
  sudo systemctl daemon-reload
  sudo systemctl enable zifyr-ag
fi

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
WorkingDirectory=$CALIS
ExecStart=/usr/bin/python3 -B $ACAN $ARGS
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
if [[ $GOZ == 1 ]]; then
  echo "Hazır. Şunu bir yere yaz:"
  sudo /usr/local/sbin/zifyr-ag parola
  echo "Evde:      $SCHEME://$(hostname).local:$PORT"
  echo "Dışarıda:  $SCHEME://10.42.0.1:$PORT   (telefon Zifyr ağındayken)"
  echo "Şimdi: sudo reboot"
  echo "Sonra denetim:   python3 goz_denetim.py"
  echo "Giriş kodu:      python3 zifyr.py --eslestir"
  exit 0
fi
echo "Hazır. Şimdi: sudo reboot  (I2C, I2S ve grup izinleri açılışta devreye girer)"
echo "Sonra:  python3 zifyr.py --check   (önce: sudo systemctl stop zifyr)"
echo "Sürüş ekranı: $SCHEME://$(hostname).local:$PORT"
echo "İlk açılışta telefonunu eşleştir: kod burun kaputunun altındaki ekranda çıkar (misafir.md) ya da: python3 zifyr.py --eslestir"
echo "Günlük: journalctl -u zifyr -f"
