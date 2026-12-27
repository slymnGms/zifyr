# -*- coding: utf-8 -*-
"""ESP32 Pi'nin seri hattında (UART0); USB kablosu yok. Belge: bolge/beyin-bagi.md.

Araç profilinde "can": {"hat": "uart"} yazıyorsa kullanılır. Yazmıyorsa hat USB'dir ve bu dosyadaki hiçbir şey çalışmaz. Hangi kart olduğunu
donanim.kartlar söyler: ["M"] beyin kartı (tek kartlı araç), F M R Pi şeridi (ana araç; ../elektrik/pi-seridi-sema.md).
Yalnız standart kütüphane: arac.py ve install.sh da kullanır.

    python3 -B beyin_bagi.py --config-txt < config.txt     Pi 5 seri hattı ve besleme ayarı eklenmiş metni yazar
    python3 -B beyin_bagi.py --cmdline < cmdline.txt       seri konsol çıkarılmış metni yazar
    python3 -B beyin_bagi.py --tur                         seçili araçtaki seri hatlı kartın adı: Beyin kartı ya da Ana kart"""
import json
import os
import re
import sys
import time
from pathlib import Path

HATLAR = ("usb", "uart")
KAPI, HIZ = "/dev/ttyAMA0", 921600                           # Pi 5: UART0 = GPIO14 / 15 (pin 8 / 10); 3,3 V, akış denetimi yok
PIN_TX, PIN_RX, PIN_RESET, PIN_BOOT = 14, 15, 23, 24         # BCM. RESET ve BOOT Pi'de yüksekken ESP32'de düşüktür (MOSFET çevirir)
PINLER = {PIN_TX: "seri hat", PIN_RX: "seri hat", PIN_RESET: "kart sıfırlama", PIN_BOOT: "kart yükleme"}
DURUM = Path(os.environ.get("ZIFYR_BEYIN_DURUM") or "/dev/shm/zifyr-beyin.json")
KUR = "./install.sh çalıştır, Pi'yi yeniden başlat"
R7 = ("ESP32 modülünde R7 direnci sökülü mü? Sökülmediyse modülün USB yongası GPIO 44'ü tutar ve kart Pi'yi duyamaz "
      "(elektrik/pi-seridi-sema.md, 1. bölüm)")


class Kart:
    """sorun: hat neden kurulamadı → ekrandaki cümle (ZoneLink.error). ne: günlükte ve uçbirimde ne yapmalı. guc: motoru güçsüz bırakmanın yolu."""

    def __init__(self, tur, ad, ortam, damga, paket, guc, sorun, yer, sagir):
        self.tur, self.ad, self.ortam, self.damga, self.paket, self.guc, self.sorun = tur, ad, ortam, damga, paket, guc, sorun
        self.ne = {"yok": KUR, "izin": KUR, "konsol": KUR, "dolu": "sudo systemctl stop zifyr; sonra yeniden dene",
                   "sessiz": f"{yer}, 3,3 V ışığı yanıyor mu, kartta {ortam} yazılımı yüklü mü", "sagir": sagir,
                   "cozulmez": f"kartta {ortam} yazılımı yüklü mü; yazılım sürekli yeniden başlıyor olabilir", "uyumsuz": "kart_yukle.py ile kart yazılımını güncelle"}


# damga: bolge.ino HAT_DAMGA, yazılım dosyası bu kart için mi
BEYIN = Kart("beyin", "Beyin kartı", "zone_m_beyin", b"ZIFYR-BEYIN-UART0-921600", "zifyr-beyin", ("motor pilini çıkar", "motor pili çıkık"), {
    "yok": "Beyin kartı: Pi’nin seri hattı kapalı",
    "izin": "Beyin kartı: seri hatta izin yok",
    "dolu": "Beyin kartı: seri hattı başka program kullanıyor",
    "konsol": "Beyin kartı: seri hatta Pi’nin konsolu açık",
    "sessiz": "Beyin kartı yanıt vermiyor",
    "sagir": "Beyin kartı Pi’yi duymuyor",
    "cozulmez": "Beyin kartından anlaşılmayan veri geliyor",
    "uyumsuz": "Beyin kartı yazılımı uyumsuz"},
    "kart 40'lı uca tam oturuyor mu", "kart 40'lı uca tam oturuyor mu (Pi pin 8, kartta GPIO 44)")
SERIT = Kart("serit", "Ana kart", "zone_m_serit", b"ZIFYR-SERIT-UART0-921600", "zifyr-serit",
             ("motor sürücüsünün güç fişini (J_ESC) ayır", "motor sürücüsünün güç fişi (J_ESC) ayrık"), {      # pil çıkarsa Pi de kapanır
    "yok": "Ana kart: Pi’nin seri hattı kapalı",
    "izin": "Ana kart: seri hatta izin yok",
    "dolu": "Ana kart: seri hattı başka program kullanıyor",
    "konsol": "Ana kart: seri hatta Pi’nin konsolu açık",
    "sessiz": "Ana kart yanıt vermiyor",
    "sagir": "Ana kart Pi’yi duymuyor",
    "cozulmez": "Ana karttan anlaşılmayan veri geliyor",
    "uyumsuz": "Ana kart yazılımı uyumsuz"},
    "K_BEYIN kablosu iki uçta da oturuyor mu", f"{R7}. Söküldüyse K_BEYIN kablosunun 2. teline bak")
SERIT.ne["sessiz"] += f". {R7}"
KARTLAR = (BEYIN, SERIT)


def hat(cfg):
    return (cfg.get("can") or {}).get("hat", "usb")


def tur(kartlar):
    """donanim.kartlar → hangi seri hatlı kart; ikisi de değilse None."""
    return {("M",): BEYIN, ("F", "M", "R"): SERIT}.get(tuple(sorted(kartlar)))


def kart(cfg):
    return tur(cfg["donanim"]["kartlar"]) or BEYIN


def kapi(cfg):
    want = cfg["can"].get("bridge_port") or "auto"
    return KAPI if want == "auto" else want


def _ayni(a, b):
    return isinstance(a, str) and isinstance(b, str) and os.path.realpath(a) == os.path.realpath(b)


def denetle(cfg, ret):
    """arac.denetle çağırır. ret(bölüm, cümle) hata verir."""
    h, c = hat(cfg), cfg["can"]
    if h not in HATLAR:
        ret("can", "hat usb ya da uart")
    if h != "uart":
        return
    t = tur(cfg["donanim"]["kartlar"])
    if t is None or cfg["drive"] != "car" or cfg["leds"]["transport"] != "can" or c["interface"] != "kopru":
        ret("can", "hat uart yalnız beyin kartında (donanim.kartlar [\"M\"]) ya da Pi şeritli ana araçta ([\"F\", \"M\", \"R\"]); "
                   "drive car, leds.transport can, can.interface kopru olmalı")
    if not isinstance(c.get("bridge_port", "auto"), str) or not re.fullmatch(r"auto|/dev/[\w./-]+", c.get("bridge_port") or "auto"):
        ret("can", "bridge_port auto ya da /dev/... olmalı")
    if t is BEYIN and cfg["sonars"]:
        ret("sonars", f"beyin kartının yazılımı ({t.ortam}) mesafe sensörü okumaz; [] yaz")
    k, nav, cihaz = kapi(cfg), cfg["nav"], cfg["esp32"]
    if nav.get("source") == "kart" and _ayni(nav.get("gnss_port"), k):
        ret("nav", f"gnss_port ile ESP32 kartı aynı seri hattı ({k}) kullanamaz; nav.source auto yaz, GPS karta bağlanır")
    if nav.get("source") == "usb" and _ayni(cihaz.get("port"), k):
        ret("esp32", f"port ile ESP32 kartı aynı seri hattı ({k}) kullanamaz")
    for bolum, ad, pin in (("nav", "hall_pin", nav.get("hall_pin") if nav.get("source") == "kart" else None),
                           ("can", "charge.present_pin", (c.get("charge") or {}).get("present_pin"))):
        if pin in PINLER:
            ret(bolum, f"{ad} GPIO{pin} olamaz: hat uart iken o pin {PINLER[pin]} için")


def konsol_acik(yol="/proc/cmdline"):
    """Çekirdek konsolu bu hatta mı? Açıksa günlük satırları paketlerin arasına girer."""
    try:
        return bool(re.search(r"\bconsole=(ttyAMA0|serial0)\b", Path(yol).read_text()))
    except OSError:
        return False


def acma_sorunu(exc, kapi_):
    """Port açılamadı: Kart.sorun anahtarı."""
    if not os.path.exists(kapi_):
        return "yok"
    if isinstance(exc, PermissionError) or getattr(exc, "errno", None) == 13:
        return "izin"
    return "dolu"


# ---------- sunucunun bıraktığı durum (kart_yukle.py okur) ----------
def durum_yaz(d):
    """Bellekteki dosya (/dev/shm): SD karta yazılmaz. Yazılamazsa yükleyici "bilinmiyor" görür ve yüklemez."""
    try:
        gecici = DURUM.with_name(f".{DURUM.name}.{os.getpid()}")
        fd = os.open(gecici, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump({**d, "t": time.monotonic(), "pid": os.getpid()}, f)
        os.replace(gecici, DURUM)
    except OSError:
        pass


def durum_oku(en_eski=3.0):
    """Taze ve bu kullanıcıya ait durum; yoksa None."""
    try:
        with open(DURUM) as f:
            if os.fstat(f.fileno()).st_uid not in (0, os.getuid()):
                return None
            d = json.load(f)
        return d if 0 <= time.monotonic() - d["t"] <= en_eski else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


# ---------- Pi açılış ayarı (install.sh) ----------
BAS, SON = "# >>> Zifyr beyin kartı (install.sh yazar)", "# <<< Zifyr beyin kartı"
SATIRLAR = ("[all]", "dtparam=uart0=on", "usb_max_current_enable=1")
CAKISAN = re.compile(r"\s*(enable_uart\s*=\s*1|enable_rp1_uart\s*=\s*1|dtparam=uart0_console(=\S*)?)\s*(#.*)?$")


def config_txt(metin):
    """Kendi bölümünü sona koyar; hattı konsola veren satırları açıklamaya çevirir. İki kez çalıştırmak bir kez çalıştırmakla aynıdır."""
    metin = re.sub(rf"\n*{re.escape(BAS)}\n.*?{re.escape(SON)}\n?", "\n", metin, flags=re.S)
    out = [f"#{s}  # beyin kartı: hat ESP32'nin" if CAKISAN.match(s) else s for s in metin.rstrip("\n").split("\n")]
    return "\n".join([*out, "", BAS, *SATIRLAR, SON]).lstrip("\n") + "\n"


def cmdline(metin):
    """Seri konsolu çıkarır, ekran konsolu (tty1) ve kalan her şey durur. Dosya tek satırdır."""
    return " ".join(k for k in metin.split() if not re.match(r"console=(ttyAMA0|serial0)(,|$)", k)) + "\n"


if __name__ == "__main__":
    IS = {"--config-txt": config_txt, "--cmdline": cmdline}
    if sys.argv[1:] == ["--tur"]:
        import arac
        print((tur(arac.deger("donanim.kartlar") or []) or BEYIN).ad)
        sys.exit()
    if len(sys.argv) != 2 or sys.argv[1] not in IS:
        sys.exit(__doc__)
    sys.stdout.write(IS[sys.argv[1]](sys.stdin.read()))
