# Üretilmiş dosya: yaris/arac/bul.py değişince python3 -B yaris/arac/pi_kopya.py. Elle düzenleme.
"""Aynı ağdaki yarış sunucularını bulur (sorular.md 8. madde): araç sunucunun adresini bilmez, sürücü yalnız etkinlik kodunu girer.
Sunucu kendini "_zifyryaris._tcp" adıyla duyurur (sunucu.py --ag); kayıttaki "adres=IP:kapı" alanı okunur.
macOS'ta dns-sd, Raspberry Pi OS'ta avahi-browse (avahi-utils paketi, pi/install.sh kurar) kullanılır. Bulunan adres güven vermez: katılmak yine kod ister.
Pi'de (avahi) sahada denenmedi; çıktı çözümü tests/test_katilim.py'de örnek metinle sınanır."""
import re
import shutil
import subprocess
import time

TUR = "_zifyryaris._tcp"
_ADRES = re.compile(r"adres=((?:\d{1,3}\.){3}\d{1,3}:\d{2,5})\b")


def coz_liste(metin):
    """dns-sd -B çıktısı → sunucu adları."""
    adlar = []
    for satir in metin.splitlines():
        p = satir.split(None, 6)
        if len(p) == 7 and p[1] == "Add" and p[5].startswith(TUR) and p[6].strip() not in adlar:
            adlar.append(p[6].strip())
    return adlar


def coz_adres(metin):
    """dns-sd -L ya da avahi-browse -rpt çıktısı → ["ws://IP:kapı/ws", …]"""
    l = []
    for a in _ADRES.findall(metin):
        if f"ws://{a}/ws" not in l:
            l.append(f"ws://{a}/ws")
    return l


def _kos(komut, sure):
    """dns-sd kendiliğinden bitmez: bir süre dinlenir, sonra kapatılır."""
    try:
        p = subprocess.Popen(komut, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except OSError:
        return ""
    try:
        return p.communicate(timeout=sure)[0].decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        p.terminate()
        try:
            return p.communicate(timeout=1)[0].decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            p.kill()
            return ""


def bul(sure=1.5):
    """Ağdaki yarış sunucularının adresleri. Engeller (≈ sure × sunucu sayısı): iş parçacığında çağrılır."""
    if shutil.which("dns-sd"):
        l = []
        for ad in coz_liste(_kos(["dns-sd", "-B", TUR, "local"], sure))[:6]:
            l += [a for a in coz_adres(_kos(["dns-sd", "-L", ad, TUR, "local"], sure)) if a not in l]
        return l
    if shutil.which("avahi-browse"):
        return coz_adres(_kos(["avahi-browse", "-rptk", TUR], sure + 2))
    return []


if __name__ == "__main__":
    t = time.monotonic()
    print(bul(), f"{time.monotonic() - t:.1f} sn")
