# -*- coding: utf-8 -*-
"""Kamera modülünün yayın servisi (../kamera-modulu.md). Pi'de DEĞİL, dört kameranın takıldığı küçük Linux modülünde çalışır; tek dosyadır, yalnız standart
kütüphane ve ffmpeg ister.

  GET /kamera/<on|arka|sol|sag>   MJPEG. Her karede X-Sira (artar, atlanan kare boşluk bırakır) ve X-Zaman (modülün monotonik saati, sn)
  GET /saat                       modülün saati; Pi iki saati bununla eşler (ag_kamera.Saat)
  GET /durum                      kameraların hâli
X-Acilis servisin bu açılışının numarasıdır: servis yeniden başlayınca saat de sıra da baştan sayılır.

Modülle Pi arasındaki hat ayrı ve kapalıdır: servis yalnız ayardaki özel adreste dinler, yalnız "izinli" adresten geleni alır. Bütün adresleri dinlemez.
Kamera ilk bakanla açılır, son bakandan BOSTA_S sonra kapanır. Yavaş alıcıya kare biriktirilmez: her zaman en yenisi gider, arası atlanır.
Gerçek modülde DENENMEDİ.

  python3 kam_yayin.py modul.json        ayar örneği: python3 kam_yayin.py --ornek
"""
import argparse
import copy
import ipaddress
import json
import logging
import os
import select
import shutil
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

log = logging.getLogger("kam_yayin")
KAMERALAR = ("on", "arka", "sol", "sag")
BOSTA_S = 3.0
SUS_S = 2.0                                      # bu kadar kare vermeyen kamera yeniden açılır (T)
ACILIS_S = 5.0                                   # ilk kare için tanınan süre (T)
EN_COK_BAKAN = 3                                 # kamera başına yayın; fazlası 503 alır
EN_COK_BAGLANTI = 24
KARE_EN_COK = 4_000_000
ACILIS = f"{os.getpid():x}-{time.time_ns():x}"
SINIR = b"KARE"
ORNEK = {
    "adres": "192.168.77.2", "port": 8090, "izinli": ["192.168.77.1"],
    # giris: /dev/v4l/by-path/... yaz: kamera sırasından değil takıldığı yuvadan bulunur. cevir: ters takılı kamera (yeniden sıkıştırır, işlemci ister)
    "kameralar": {
        "on": {"giris": "/dev/v4l/by-path/ON", "en": 640, "boy": 480, "fps": 30, "cevir": False},
        "arka": {"giris": "/dev/v4l/by-path/ARKA", "en": 640, "boy": 480, "fps": 20, "cevir": False},
        "sol": {"giris": "/dev/v4l/by-path/SOL", "en": 640, "boy": 360, "fps": 15, "cevir": False},
        "sag": {"giris": "/dev/v4l/by-path/SAG", "en": 640, "boy": 360, "fps": 15, "cevir": False}},
}


def ozel_adres(a, ad="adres"):
    """Yalnız tek bir özel ya da yerel IPv4 adresi. 0.0.0.0 (bütün ağlar), genel adres ve ad çözümü kabul edilmez."""
    try:
        ip = ipaddress.IPv4Address(a)
    except ValueError:
        raise ValueError(f"{ad}: {a!r} bir IPv4 adresi değil") from None
    if ip.is_unspecified or ip.is_multicast or ip.is_reserved or not ip.is_private:
        raise ValueError(f"{ad}: {a} kapalı ağ adresi değil (ör. 192.168.77.2)")
    return str(ip)


def ayar(d):
    if not isinstance(d, dict) or set(d) - set(ORNEK):
        raise ValueError(f"tanınmayan ayar: {sorted(set(d) - set(ORNEK)) if isinstance(d, dict) else d!r}")
    a = {**copy.deepcopy(ORNEK), **d}
    a["adres"] = ozel_adres(a["adres"])
    tam = lambda v, lo, hi: isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi      # noqa: E731
    if not tam(a["port"], 0, 65535):
        raise ValueError("port 0–65535 olmalı")
    if not isinstance(a["izinli"], list) or not a["izinli"]:
        raise ValueError("izinli: en az bir adres olmalı")
    a["izinli"] = [ozel_adres(x, "izinli") for x in a["izinli"]]
    k = a["kameralar"]
    if not isinstance(k, dict) or not k or set(k) - set(KAMERALAR):
        raise ValueError(f"kameralar: yalnız {', '.join(KAMERALAR)}")
    for ad, q in k.items():
        if not isinstance(q, dict) or set(q) - set(ORNEK["kameralar"]["on"]):
            raise ValueError(f"kameralar.{ad}: tanınmayan ayar")
        q = k[ad] = {**ORNEK["kameralar"][ad], **q}
        if not (isinstance(q["giris"], str) and q["giris"] and tam(q["en"], 160, 1920) and tam(q["boy"], 90, 1080) and tam(q["fps"], 2, 60) and isinstance(q["cevir"], bool)):
            raise ValueError(f"kameralar.{ad}: giris, en 160–1920, boy 90–1080, fps 2–60 ya da cevir hatalı")
    if len({q["giris"] for q in k.values() if q["giris"] != "sahte"}) != sum(q["giris"] != "sahte" for q in k.values()):
        raise ValueError("kameralar: iki kamera aynı girişi gösteriyor")
    return a


def ffmpeg_komut(q):
    """Kameranın kendi sıkıştırdığı kare olduğu gibi geçer (yalnız eksik Huffman tablosu eklenir). lavfi: masa denemesi için çizilmiş görüntü."""
    lavfi = q["giris"].startswith("lavfi:")
    gir = ["-re", "-f", "lavfi", "-i", q["giris"][6:]] if lavfi else \
          ["-f", "v4l2", "-input_format", "mjpeg", "-video_size", f"{q['en']}x{q['boy']}", "-framerate", str(q["fps"]), "-i", q["giris"]]
    cik = ["-vf", "hflip,vflip"] if q["cevir"] else []
    cik += ["-c:v", "mjpeg", "-q:v", "5"] if q["cevir"] or lavfi else ["-c:v", "copy", "-bsf:v", "mjpeg2jpeg"]
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-fflags", "nobuffer", *gir, *cik, "-flush_packets", "1", "-f", "mjpeg", "pipe:1"]


class FfmpegKaynak:
    def __init__(self, q, ver):
        if not shutil.which("ffmpeg"):
            raise OSError("ffmpeg yok")
        self.ver, self.acik = ver, True
        self.proc = subprocess.Popen(ffmpeg_komut(q), stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
        self.is_ = threading.Thread(target=self._oku, daemon=True)
        self.is_.start()

    @property
    def bitti(self):
        return not self.is_.is_alive()

    def _oku(self):
        tampon = b""
        while self.acik:
            parca = self.proc.stdout.read1(65536)
            t = time.monotonic()                             # karenin zamanı: son baytının geldiği an (kameranın kendi gecikmesi içinde değildir)
            if not parca:
                return
            tampon += parca
            while True:
                a = tampon.find(b"\xff\xd8")
                b = tampon.find(b"\xff\xd9", a + 2) if a >= 0 else -1
                if b < 0:
                    tampon = tampon[a:] if a > 0 else tampon
                    if len(tampon) > KARE_EN_COK:
                        tampon = b""
                    break
                if self.acik:
                    self.ver(tampon[a:b + 2], t)
                tampon = tampon[b + 2:]

    def close(self):
        """Aynı kamera hemen yeniden açılabilsin diye sürecin bitmesi beklenir."""
        self.acik = False
        self.proc.terminate()
        try:
            self.proc.wait(1.5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(1.5)
        self.is_.join(1.0)


class SahteKaynak:
    """Kamerasız deneme (giris "sahte"). hal: ak | don (kare gelmez) | tekrar (hep aynı kare) | kop (kamera yok) | gecik (kare gec_s geç yollanır)."""
    hal, gec_s = {}, {}

    def __init__(self, ad, q, ver):
        if self.hal.get(ad) == "kop":
            raise OSError("sahte kamera sökük")
        self.ad, self.q, self.ver, self.acik, self.bitti = ad, q, ver, True, False
        self.is_ = threading.Thread(target=self._kos, daemon=True)
        self.is_.start()

    def _kos(self):
        n, son, bekleyen = 0, b"", []
        while self.acik:
            time.sleep(1.0 / self.q["fps"])
            hal, n, now = self.hal.get(self.ad, "ak"), n + 1, time.monotonic()
            if hal == "kop":
                self.bitti = True
                return
            if hal == "don":
                bekleyen.clear()
                continue
            if hal != "tekrar" or not son:
                son = b"\xff\xd8\xff\xfe\x20\x02" + f"{self.ad} {n} ".encode().ljust(0x2000, b".") + b"\xff\xd9"
            bekleyen.append((now, son))
            gec = self.gec_s.get(self.ad, 0.0) if hal == "gecik" else 0.0
            while bekleyen and now - bekleyen[0][0] >= gec:
                t, f = bekleyen.pop(0)
                self.ver(f, t)

    def close(self):
        self.acik = False
        if self.is_ is not threading.current_thread():
            self.is_.join(1.0)


class Kamera:
    """Bir kamera ve ona bakanlar. Kare sırası servis kapanana kadar artar."""

    def __init__(self, ad, q, ac=None):
        self.ad, self.q = ad, q
        self._ac = ac or (lambda ver: SahteKaynak(ad, q, ver) if q["giris"] == "sahte" else FfmpegKaynak(q, ver))
        self.cond = threading.Condition()
        self.sira, self.t, self.jpeg = 0, None, None
        self.bakan, self.bos_t, self.is_, self.hata, self.acilis = 0, 0.0, None, None, 0

    def ver(self, jpeg, t):
        with self.cond:
            self.sira, self.t, self.jpeg = self.sira + 1, t, jpeg
            self.cond.notify_all()

    def gir(self):
        with self.cond:
            if self.bakan >= EN_COK_BAKAN:
                return False
            self.bakan += 1
            if self.is_ is None:
                self.is_ = threading.Thread(target=self._calis, name=f"kam-{self.ad}", daemon=True)
                self.is_.start()
            return True

    def cik(self):
        with self.cond:
            self.bakan, self.bos_t = self.bakan - 1, time.monotonic()

    def bekle(self, sira, sure):
        """sira'dan yeni kare: (sıra, zaman, jpeg) ya da None."""
        with self.cond:
            self.cond.wait_for(lambda: self.sira > sira, sure)
            return (self.sira, self.t, self.jpeg) if self.sira > sira else None

    def _calis(self):
        bekle = 0.5
        while True:
            k, bas = None, time.monotonic()
            try:
                k, ilk = self._ac(self.ver), self.sira
                self.acilis += 1
                while True:
                    time.sleep(0.05)
                    now = time.monotonic()
                    if self._bos(now):
                        return
                    if k.bitti:
                        raise OSError("kamera koptu")
                    if self.sira > ilk:
                        self.hata, bekle = None, 0.5
                    if now - (self.t if self.sira > ilk else bas) > (SUS_S if self.sira > ilk else ACILIS_S):
                        raise OSError("kamera kare vermiyor")
            except Exception as exc:                         # bir kameranın arızası öbürlerini durdurmaz
                if str(exc) != self.hata:
                    log.warning("%s: %s, yeniden denenecek", self.ad, exc)
                self.hata = str(exc)
            finally:
                if k is not None:
                    try:
                        k.close()
                    except Exception:
                        log.warning("%s kapanmadı", self.ad, exc_info=True)
            son = time.monotonic() + bekle
            bekle = min(5.0, bekle * 2)
            while time.monotonic() < son:
                time.sleep(0.05)
                if self._bos(time.monotonic()):
                    return

    def _bos(self, now):
        with self.cond:
            if self.bakan or now - self.bos_t < BOSTA_S:
                return False
            self.is_ = None                                  # kilit içinde: aynı anda gelen bakan yeni iş parçacığı açar
            return True

    def ozet(self):
        now = time.monotonic()
        return {"acik": self.is_ is not None, "bakan": self.bakan, "sira": self.sira, "yas_ms": None if self.t is None else round(1000 * (now - self.t)), "hata": self.hata}


class Istek(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 5.0
    server_version, sys_version = "Zifyr", ""

    def log_message(self, *a):
        pass

    def _json(self, d, kod=200):
        b = json.dumps(d, ensure_ascii=False).encode()
        self.send_response(kod)
        for k, v in (("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"), ("X-Acilis", ACILIS)):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        yol = self.path.split("?")[0]
        if yol == "/saat":
            return self._json({"t": time.monotonic(), "acilis": ACILIS})
        if yol == "/durum":
            return self._json({"acilis": ACILIS, "kameralar": {a: k.ozet() for a, k in self.server.kameralar.items()}})
        k = self.server.kameralar.get(yol[8:]) if yol.startswith("/kamera/") else None
        self.close_connection = True
        if k is None:
            return self._json({"hata": "yok"}, 404)
        if not k.gir():
            return self._json({"hata": "çok bakan var"}, 503)
        try:
            self._yayin(k)
        except OSError:                                      # bakan gitti ya da çok yavaş
            pass
        finally:
            k.cik()

    def _yayin(self, k):
        s = self.connection
        s.settimeout(2.0)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.send_response(200)
        for a, v in (("Content-Type", f"multipart/x-mixed-replace; boundary={SINIR.decode()}"), ("Cache-Control", "no-store"), ("Connection", "close"), ("X-Acilis", ACILIS)):
            self.send_header(a, v)
        self.end_headers()
        sira = k.sira                                        # bağlanmadan önceki kare yeni diye verilmez
        while True:
            q = k.bekle(sira, 0.5)
            if q is None:                                    # yazacak kare yokken giden bakan buradan anlaşılır
                if select.select([s], [], [], 0)[0] and not s.recv(1024):
                    return
                continue
            sira, t, jpeg = q
            s.sendall(b"--%s\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\nX-Sira: %d\r\nX-Zaman: %.6f\r\n\r\n" % (SINIR, len(jpeg), sira, t) + jpeg + b"\r\n")


class Sunucu(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 16

    def __init__(self, a, kameralar=None):
        self.izinli = frozenset(a["izinli"])
        self.kameralar = kameralar or {ad: Kamera(ad, q) for ad, q in a["kameralar"].items()}
        self.yer = threading.BoundedSemaphore(EN_COK_BAGLANTI)
        super().__init__((ozel_adres(a["adres"]), a["port"]), Istek)

    def server_bind(self):                                   # HTTPServer ad çözümü yapar: kapalı hatta DNS yoktur, açılış beklerdi
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 131072)      # yavaş hatta çekirdekte eski kare birikmesin
        self.socket.bind(self.server_address)
        self.server_address = self.socket.getsockname()
        self.server_name, self.server_port = self.server_address[:2]

    def verify_request(self, request, client_address):
        return client_address[0] in self.izinli

    def process_request(self, request, client_address):
        if not self.yer.acquire(blocking=False):
            return self.shutdown_request(request)
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.yer.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.yer.release()

    def handle_error(self, request, client_address):
        log.debug("istek yarıda kaldı", exc_info=True)


def sahte_komut(satir):
    """--sahte ile standart girdiden: "don on", "gecik arka 0.8", "ak on"."""
    p = satir.split()
    if len(p) >= 2 and p[1] in KAMERALAR and p[0] in ("ak", "don", "tekrar", "kop", "gecik"):
        SahteKaynak.gec_s[p[1]] = float(p[2]) if len(p) > 2 else 0.8
        SahteKaynak.hal[p[1]] = p[0]


def main():
    ap = argparse.ArgumentParser(description="Zifyr kamera modülü: yayın servisi")
    ap.add_argument("ayar", nargs="?", help="ayar dosyası (json)")
    ap.add_argument("--ornek", action="store_true", help="örnek ayarı yaz ve çık")
    ap.add_argument("--sahte", action="store_true", help="kamerasız deneme: dört çizilmiş kamera, yalnız 127.0.0.1")
    ap.add_argument("--port", type=int, help="ayardaki port yerine")
    p = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if p.ornek:
        print(json.dumps(ORNEK, ensure_ascii=False, indent=2))
        return 0
    if not p.ayar and not p.sahte:
        ap.error("ayar dosyası gerekli")
    try:
        d = {}
        if p.ayar:
            with open(p.ayar, encoding="utf-8") as f:
                d = json.load(f)
        if p.sahte:
            d.update(adres="127.0.0.1", izinli=["127.0.0.1"])
            d.setdefault("kameralar", {ad: {"giris": "sahte"} for ad in KAMERALAR})
        a = ayar(d)
        if p.port is not None:
            a["port"] = p.port
        s = Sunucu(a)
    except (OSError, ValueError) as exc:
        print(f"Yayın açılamadı: {exc}", file=sys.stderr)
        return 1
    print(f"yayın {s.server_address[0]}:{s.server_address[1]}", flush=True)
    if p.sahte:
        threading.Thread(target=lambda: [sahte_komut(x) for x in sys.stdin], daemon=True).start()
    try:
        s.serve_forever(0.2)
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
