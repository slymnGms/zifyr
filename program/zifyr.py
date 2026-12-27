#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zifyr Python kumandası: kısa bir programla aracı sür, sensörlerini oku, ışığını boya. Kurulum istemez (Python 3.9+).

    python3 zifyr.py esles localhost:8104 123456        araçtaki (benzetimde günlükteki) kodla bir kez bağlan, 60 dakika geçerli

    from zifyr import Arac
    with Arac() as arac:
        while arac.on is None or arac.on > 0.60:        # önü 60 cm'den açıkken
            arac.sur(0.4)                               # gaz 0…1, direksiyon −1 sol … 1 sağ
        arac.dur()

Bilerek böyle: gazı arka planda yineleyen bir iş yoktur. Programın takılırsa komut kesilir ve araç 0,5 saniyede kendi durur."""
import base64
import json
import math
import os
import socket
import struct
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

DOSYA = Path.home() / ".zifyr-program.json"
ADIM_SN = 0.05


class ZifyrHatasi(Exception):
    """Neyin olduğunu ve ne yapılacağını söyler."""


class Durduruldu(ZifyrHatasi):
    """Sahip STOP'a bastı, kontrolü geri aldı ya da süre doldu. Yakalayıp sürmeye çalışma: araç zaten izin vermez."""


# ---- giriş ----
def _adres(a):
    a = (a or "").strip()
    if a.startswith("https://"):
        raise ZifyrHatasi("Bu kütüphane yalnız http ile bağlanır; aracın https adresi desteklenmiyor.")
    a = a[7:] if a.startswith("http://") else a
    a = a.split("/")[0]
    if not a:
        raise ZifyrHatasi("Araç adresi yok. Örnek: localhost:8104")
    return a if ":" in a else a + ":8080"


def _kayit():
    try:
        d = json.loads(DOSYA.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def esles(adres, kod, ad="Python programı", kaydet=True):
    """Koddan giriş alır. Dönüş: çerez (gizli tut). Kod bir kez kullanılır."""
    adres = _adres(adres)
    r = urllib.request.Request(f"http://{adres}/api/program/esles", json.dumps({"kod": str(kod), "ad": ad}).encode(),
                               {"Content-Type": "application/json", "Origin": "http://" + adres})
    try:
        with urllib.request.urlopen(r, timeout=5) as y:
            cerez = (y.headers.get("Set-Cookie") or "").split(";")[0]
    except urllib.error.HTTPError as h:
        try:
            raise ZifyrHatasi(json.loads(h.read())["metin"]) from None
        except (ValueError, KeyError):
            raise ZifyrHatasi(f"Araç yanıtı anlaşılmadı ({h.code}). Araçtaki yazılım eski olabilir.") from None
    except (OSError, ValueError) as h:
        raise ZifyrHatasi(f"Araca ulaşılamadı: {adres} ({h})") from None
    if kaydet:
        d = {**_kayit(), adres: cerez, "son": adres}
        fd = os.open(DOSYA, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(d, f)
    return cerez


# ---- websocket (yalnız gereken kadarı: RFC 6455) ----
class _Ws:
    def __init__(self, adres, cerez):
        ev, _, kapi = adres.rpartition(":")
        try:
            self.s = socket.create_connection((ev.strip("[]"), int(kapi)), 5)
        except (OSError, ValueError) as h:
            raise ZifyrHatasi(f"Araca ulaşılamadı: {adres} ({h})") from None
        self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.kilit = threading.Lock()
        self.s.sendall((f"GET /ws HTTP/1.1\r\nHost: {adres}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\n"
                        f"Sec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nOrigin: http://{adres}\r\nCookie: {cerez}\r\n\r\n").encode())
        bas = b""
        while b"\r\n\r\n" not in bas:
            b = self.s.recv(4096)
            if not b or len(bas) > 65536:
                break
            bas += b
        bas, _, self.buf = bas.partition(b"\r\n\r\n")
        kod = bas.split(b" ")[1:2]
        if kod != [b"101"]:
            self.s.close()
            if kod == [b"401"]:
                raise ZifyrHatasi("Giriş yok ya da süresi dolmuş. Araçtan yeni kod aç: python3 zifyr.py esles ADRES KOD")
            raise ZifyrHatasi("Bu giriş zaten kullanılıyor: öbür programı kapat." if kod == [b"429"] else "Araç bağlantıyı kabul etmedi: " + bas[:60].decode("latin-1"))
        self.s.settimeout(3)                                 # araç saniyede 20 ölçüm yollar; 3 sn sessizlik kopmadır

    def yolla(self, veri, tur=1):
        b = veri if isinstance(veri, bytes) else json.dumps(veri).encode()
        m = os.urandom(4)
        n = len(b)
        bas = bytes([0x80 | tur]) + (bytes([0x80 | n]) if n < 126 else bytes([0xFE]) + struct.pack(">H", n))
        with self.kilit:
            self.s.sendall(bas + m + bytes(x ^ m[i & 3] for i, x in enumerate(b)))

    def _al(self, n):
        while len(self.buf) < n:
            b = self.s.recv(65536)
            if not b:
                raise ConnectionError("bağlantı kapandı")
            self.buf += b
        b, self.buf = self.buf[:n], self.buf[n:]
        return b

    def oku(self):
        """Sonraki metin iletisi (dict). Kapanınca ConnectionError."""
        metin = b""
        while True:
            a, b = self._al(2)
            n = b & 0x7F
            if n > 125:
                n = struct.unpack(">H" if n == 126 else ">Q", self._al(2 if n == 126 else 8))[0]
            g, tur = self._al(n), a & 15
            if tur == 8:
                raise ConnectionError("araç bağlantıyı kapattı")
            if tur == 9:
                self.yolla(g, 10)
            elif tur in (0, 1):
                metin += g
                if a & 0x80:
                    return json.loads(metin)

    def kapat(self):
        try:
            self.yolla(struct.pack(">H", 1000), 8)
        except OSError:
            pass
        self.s.close()


# ---- araç ----
class Arac:
    """adres ve cerez verilmezse son eşleşilen araç kullanılır. Açılınca araç hazır olana dek bekler (en çok `bekle` sn)."""

    def __init__(self, adres=None, cerez=None, bekle=15):
        k = _kayit()
        adres = _adres(adres or os.environ.get("ZIFYR_ADRES") or k.get("son"))
        cerez = cerez or os.environ.get("ZIFYR_CEREZ") or k.get(adres)
        if not cerez:
            raise ZifyrHatasi(f"{adres} ile eşleşilmemiş. Önce: python3 zifyr.py esles {adres} KOD")
        self.uyari, self.olcum, self.bilgi = None, {}, None  # son uyarı metni, son ölçüm, aracın tanıtımı
        self._koptu, self._no, self._yeni = None, 0, threading.Condition()
        self._birak_t = self._isik = None
        self._ws = _Ws(adres, cerez)
        threading.Thread(target=self._oku, daemon=True).start()
        try:
            self._hazirlan(bekle)
        except BaseException:
            self.kapat()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.kapat()

    def _oku(self):
        neden = "bağlantı koptu"
        try:
            while True:
                d = self._ws.oku()
                with self._yeni:
                    if d.get("type") == "olcum":
                        self.olcum, self._no = d, self._no + 1
                    elif d.get("type") == "selam":
                        self.bilgi = d
                    elif d.get("type") == "uyari":
                        self.uyari = d.get("metin")
                    elif d.get("type") == "isik":
                        self._isik = d
                    elif d.get("type") == "bitti":
                        neden = {"sure": "programın süresi doldu", "sahip": "sahip programı çıkardı"}.get(d.get("neden"), "giriş kapandı")
                    self._yeni.notify_all()
        except (OSError, ValueError, ConnectionError) as h:
            with self._yeni:
                self._koptu = neden if neden != "bağlantı koptu" else f"bağlantı koptu ({h})"
                self._yeni.notify_all()

    def _bak(self):
        if self._koptu:
            raise Durduruldu("Araçla bağ bitti: " + self._koptu)

    def _sonraki(self, sn=ADIM_SN):
        """Yeni ölçüm gelene dek bekler: döngüler hem taze ölçümle döner hem işlemciyi yakmaz."""
        with self._yeni:
            n = self._no
            self._yeni.wait_for(lambda: self._no != n or self._koptu, sn)

    def _yolla(self, d):
        self._bak()
        try:
            self._ws.yolla(d)
        except OSError as h:
            raise Durduruldu(f"Araçla bağ bitti: {self._koptu or h}") from None

    def _hazirlan(self, sn):
        son, iyi = time.monotonic() + sn, 0
        while iyi < 4:                                       # dört ölçüm üst üste hazır, bu sırada gaz bırakık görülür
            self._yolla({"type": "drive", "t": 0, "s": 0})
            self._sonraki(0.2)
            self._bak()
            o = self.olcum
            iyi = iyi + 1 if o.get("durum") == "hazir" and not o.get("engel") else 0
            if time.monotonic() > son:
                raise ZifyrHatasi("Araç sürüşe hazır değil: " + self.neden())

    DURUM = {"kapali": "araç kapalı, sahibi Başlat’a basmalı", "beklemede": "sahip kontrolü geri aldı", "durdum": "program STOP verdi; arac.basla() ile sürer",
             "durduruldu": "STOP’a basıldı, sahibi START vermeli", "engel": "araç bakım modunda ya da kartlar hazır değil", "mesgul": "aracı başka biri sürüyor",
             "doldu": "çocuk sürüşünün süresi doldu", "yardimsiz": "yardımcının bağlantısı koptu"}

    def neden(self):
        """Araç şu an neden gitmiyor; engel yoksa boş metin."""
        o = self.olcum
        return o.get("engel") or self.DURUM.get(o.get("durum"), "") or ("ölçüm gelmedi" if not o else "")

    # ---- komutlar ----
    def sur(self, gaz, direksiyon=0.0, sure=None):
        """gaz −1…1 (1 = programa açık en yüksek hız, ≈ bilgi["tavan_mps"]), direksiyon −1 sol … 1 sağ.
        sure verilmezse bir adımdır (≈ 0,05 sn): döngü içinde çağır. Verilirse o kadar saniye sürer, sonra gaz kesilir."""
        for ad, x in (("gaz", gaz), ("direksiyon", direksiyon)):
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or not -1 <= x <= 1:
                raise ZifyrHatasi(f"{ad} −1 ile 1 arasında sayı olmalı, gelen: {x!r}")
        son = None if sure is None else time.monotonic() + sure
        while True:
            self._yolla({"type": "drive", "t": gaz, "s": direksiyon})
            self._sonraki()
            self._bak()
            self._denetle(gaz)
            if son is None:
                return
            if time.monotonic() >= son:
                self._yolla({"type": "drive", "t": 0, "s": direksiyon})
                return

    def _denetle(self, gaz):
        o = self.olcum
        if o.get("durum") not in ("hazir", None):
            raise Durduruldu("Araç durdu: " + self.neden())
        if abs(gaz) > 0.02 and o.get("gazi_birak"):
            self._birak_t = self._birak_t or time.monotonic()
            if time.monotonic() - self._birak_t > 0.4:
                raise ZifyrHatasi("Araç önce gazın bırakılmasını istiyor. Program 0,5 saniyeden uzun sustuysa araç kendi durur; arac.dur() çağırıp yeniden sür.")
        else:
            self._birak_t = None

    def dur(self, sn=5):
        """Gazı bırakır, araç durana dek bekler."""
        son, n = time.monotonic() + sn, 0
        while n < 3:
            self._yolla({"type": "drive", "t": 0, "s": 0})
            self._sonraki()
            self._bak()
            n = n + 1 if abs(self.hiz or 0) < 0.03 else 0
            if time.monotonic() > son:
                raise ZifyrHatasi("Araç durmadı: yokuşta olabilir. STOP için arac.stop()")
        self._birak_t = None

    def bekle(self, sn):
        """Gaz bırakıkken bekler (time.sleep yerine: bağ canlı kalır)."""
        self.sur(0, 0, sn)

    def stop(self):
        """STOP: motoru kilitler. Sahibin telefonundaki STOP ile aynı."""
        self._yolla({"type": "stop"})

    def basla(self):
        """Yalnız bu programın verdiği STOP'u kaldırır."""
        self._yolla({"type": "start"})
        self._hazirlan(5)

    def isik(self, **bolge):
        """arac.isik(on="#ffffff", arka=("#ff0000", "nefes"), kaput=None). Bölge ve efekt adları: bilgi["bolgeler"], bilgi["efektler"].
        None o bölgeyi aracın kendi ışığına bırakır. Fren, sinyal ve uyarılar her zaman üsttedir; program bitince renkler geri döner."""
        d = {}
        for ad, x in bolge.items():
            x = (x,) if isinstance(x, str) else x
            d[ad] = None if x is None else dict(zip(("renk", "efekt", "parlaklik"), x))
        self._isik = None
        self._yolla({"type": "isik", "bolge": d})
        with self._yeni:                                     # yanlış ad sessizce geçmesin: araç her isteği yanıtlar
            self._yeni.wait_for(lambda: self._isik or self._koptu, 2)
        self._bak()
        if not self._isik:
            raise ZifyrHatasi("Araç ışık isteğine yanıt vermedi.")
        if self._isik.get("metin"):
            raise ZifyrHatasi(self._isik["metin"])

    # ---- ölçümler (son gelen; ölçülemiyorsa None) ----
    hiz = property(lambda s: s.olcum.get("hiz"), doc="m/sn, geri giderken eksi")
    yol = property(lambda s: s.olcum.get("yol"), doc="araç açılalı gidilen yol, m (geri de sayılır)")
    yon = property(lambda s: s.olcum.get("yon"), doc="program bağlanalı dönülen toplam açı, derece, + sağa")
    egim = property(lambda s: s.olcum.get("egim"), doc="burnun eğimi, derece")
    on = property(lambda s: s.olcum.get("on"), doc="önde, yolun üstündeki en yakın engel, m; None: 1,5 m içinde görünen yok")
    arka = property(lambda s: s.olcum.get("arka"), doc="arkadaki en yakın engel, m")
    pil = property(lambda s: s.olcum.get("pil"), doc="yüzde")

    def sensor(self, ad):
        """Tek park sensörü: F1…F4 ön, SFL SRL sol, SFR SRR sağ, R1…R4 arka. Metre ya da None (yankı yok)."""
        s = self.olcum.get("sensor", {})
        if ad not in s:
            raise ZifyrHatasi(f"{ad} adlı sensör yok. Olanlar: " + ", ".join(s))
        return s[ad][1]

    def sensor_durumu(self, ad):
        """ok, clear (önü boş), near (çok yakın); ötekiler (fault, lost, absent, skip, kit) “bilinmiyor” demektir, boş demek değildir."""
        self.sensor(ad)
        return self.olcum["sensor"][ad][0]

    def kapat(self):
        try:
            self._ws.yolla({"type": "drive", "t": 0, "s": 0})
        except OSError:
            pass
        self._ws.kapat()


def main(a):
    try:
        if len(a) == 3 and a[0] == "esles":
            esles(a[1], a[2])
            print("Bağlandı. Giriş 60 dakika geçerli. Dene: python3 ornekler/ilk_surus.py")
        elif a == ["bak"]:
            with Arac() as x:
                print(json.dumps({**x.bilgi, "olcum": x.olcum}, ensure_ascii=False, indent=1))
        else:
            print(__doc__)
            return 2
    except ZifyrHatasi as h:
        print(h, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
