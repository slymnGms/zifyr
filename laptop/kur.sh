#!/usr/bin/env bash
# Zifyr masa bilgisayarı: Ubuntu / Lubuntu 24.04 laptop, masa denemesinde Pi 5'in yerine durur (laptop/README.md).
#   ./laptop/kur.sh           paketler, USB izni, ESP32 yükleme aracı
#   ./laptop/kur.sh --hafif   ESP32 yükleme aracı olmadan
# Araçta kullanılmaz: orada Pi 5 ve pi/install.sh vardır. Sistem ayarından yalnız USB kuralı ve grup üyeliği değişir.
set -euo pipefail
HAFIF=0
for a in "$@"; do case "$a" in --hafif) HAFIF=1 ;; *) echo "Bilinmeyen seçenek: $a" >&2; exit 2 ;; esac; done
[[ $(id -u) != 0 ]] || { echo "sudo ile çalıştırma: betik gerektiğinde kendisi parola ister." >&2; exit 2; }
command -v apt-get >/dev/null || { echo "Bu betik Ubuntu / Lubuntu içindir." >&2; exit 2; }
BOS=$(df --output=avail -BM "$HOME" | tail -1 | tr -dc 0-9)
[[ $BOS -ge 4000 ]] || { echo "Diskte $BOS MB boş; en az 4000 MB gerekir." >&2; exit 1; }

echo "→ Paketler"
sudo apt-get update -y
sudo apt-get install -y --no-install-recommends python3 python3-venv python3-aiohttp python3-evdev python3-serial python3-numpy \
  python3-opencv python3-pil openssl ffmpeg v4l-utils usbutils curl g++ xterm fonts-dejavu-core fonts-roboto
command -v firefox >/dev/null || command -v chromium >/dev/null || command -v google-chrome >/dev/null || echo "Tarayıcı yok: denetim paneli yazılı açılır. Grafik panel için: sudo snap install firefox"

echo "→ USB kartlarına erişim"
sudo usermod -aG dialout "$(id -un)"
# ModemManager yeni takılan seri kartı modem sanıp yoklar: yalnız ESP32 ve seri çevirici yongalarında kapatılır
sudo tee /etc/udev/rules.d/60-zifyr.rules >/dev/null <<'K'
ATTRS{idVendor}=="303a", ENV{ID_MM_DEVICE_IGNORE}="1"
ATTRS{idVendor}=="10c4", ENV{ID_MM_DEVICE_IGNORE}="1"
ATTRS{idVendor}=="1a86", ENV{ID_MM_DEVICE_IGNORE}="1"
K
sudo udevadm control --reload-rules 2>/dev/null || true

echo "→ Denetim paneli: menüye ve masaüstüne simge"
BETIK="$(cd "$(dirname "$0")" && pwd)/zifyr.sh"
MASA=$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")
mkdir -p "$HOME/.local/share/applications"
printf '[Desktop Entry]\nType=Application\nName=Zifyr\nComment=Masa denetim paneli\nExec=bash "%s" masaustu\nIcon=utilities-terminal\nCategories=Development;\n' "$BETIK" > "$HOME/.local/share/applications/zifyr.desktop"
if [[ -d $MASA && $MASA != "$HOME" ]]; then install -m 755 "$HOME/.local/share/applications/zifyr.desktop" "$MASA/zifyr.desktop"; fi

if [[ $HAFIF == 0 ]]; then
  echo "→ ESP32 yükleme aracı (ilk derlemede ≈ 1,2 GB daha iner)"
  [[ -x $HOME/.venvs/pio/bin/pio ]] || { python3 -m venv "$HOME/.venvs/pio"; "$HOME/.venvs/pio/bin/pip" install -q "platformio==6.2.0"; }
fi
echo "Bitti. Oturumu kapatıp aç (USB izni için), sonra masaüstündeki Zifyr simgesini aç (terminalden: ./laptop/zifyr.sh masaustu)"
