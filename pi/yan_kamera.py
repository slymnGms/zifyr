# -*- coding: utf-8 -*-
"""Yan aynaların iki kamerası (../dikiz-ayna.md § Yan aynalar). opsiyon.yan_kamera kapalıysa hiçbiri açılmaz. YALNIZ GÖRÜNTÜ: sürüşe dokunmaz.

Bütün kameralar kamera kartındadır (../elektrik/kamera-karti-sema.md): arka, sol ve sağ karttaki çoklayıcıdan, ön kamera kendi hattından gelir.
Hangi kameranın hangisi olduğu sırasından değil çoklayıcının portundan bulunur: biri sökülünce ya da bozulunca öteki yer değiştirmez.
Kamera yalnız bakan varken çalışır; son bakandan BOSTA_S sonra durur. Kart henüz üretilmedi, araçta DENENMEDİ."""
import concurrent.futures
import copy
import logging
import math
import re
import threading
import time
from pathlib import Path

log = logging.getLogger("zifyr")
YANLAR = ("sol", "sag")
KABLO = {"sol": "K_SOL", "sag": "K_SAG"}
BOSTA_S = 10.0
NOBET_S = 6.0                                    # USB hattı iki yan kameraya yetmezse her ayna bu kadar açık kalır, sonra sıra öbüründe (T)
KESIK_S = 4.0                                    # bu kadar kare gelmezse kamera kopmuş sayılır (T)
IS = concurrent.futures.ThreadPoolExecutor(6, "yan-yayin")      # kare bekleyen yayınlar sunucunun ortak iş parçacıklarını tüketmesin
ARKA_PORT = 3                                    # park kamerasının çoklayıcı portu; üçü de elektrik/kamera/kamera_devre.py KAMERA'dan
YOL = Path("/dev/v4l/by-path")
VARSAYILAN = {
    "sol": 2, "sag": 1,                          # çoklayıcı portu ya da /dev/v4l/by-path/... yolu. Görüntüler yer değiştirmişse ikisini değiştir
    "en": 640, "boy": 360, "fps": 15,
    # Merceğin yeri (3B model): y yerden, z aksların ortasından ileri, x yana (m); yon düz arkadan dışa, egim aşağı, fov yatay (derece)
    "yer": {"y": 0.0892, "z": 0.0475, "x": 0.1348, "yon": 64.0, "egim": 8.0, "fov": 102.0},
}


def ayar(cfg):
    a = copy.deepcopy(VARSAYILAN)
    for k, v in (cfg.get("yan_kamera") or {}).items():
        if k not in a:
            raise ValueError(f"yan_kamera: {k} tanınmıyor")
        a[k] = {**a[k], **v} if k == "yer" else v
    sayi = lambda v, lo, hi: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and lo <= v <= hi      # noqa: E731
    port = lambda v: isinstance(v, str) and v.startswith("/dev/") or isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 4 and v != ARKA_PORT      # noqa: E731
    if not (all(port(a[y]) for y in YANLAR) and a["sol"] != a["sag"]):
        raise ValueError(f"yan_kamera: sol ve sag ayrı girişler olmalı ({ARKA_PORT} dışında port 1–4 ya da /dev/ yolu)")
    if not (sayi(a["en"], 160, 1280) and sayi(a["boy"], 90, 720) and sayi(a["fps"], 2, 30)):
        raise ValueError("yan_kamera: en 160–1280, boy 90–720, fps 2–30 olmalı")
    y = a["yer"]
    if set(y) != set(VARSAYILAN["yer"]) or not (sayi(y["y"], .02, .5) and sayi(y["z"], -1, 1) and sayi(y["x"], .02, .6) and sayi(y["yon"], 0, 90) and sayi(y["egim"], -10, 60) and sayi(y["fov"], 30, 170)):
        raise ValueError("yan_kamera.yer: y, z, x, yon, egim ya da fov aralık dışında")
    return a


def takili(cfg):
    return bool(cfg.get("opsiyon", {}).get("yan_kamera"))


def fpv_takili(cfg):
    """FPV kaputunun kamerası (fpv_kamera.py) Pi'nin CSI girişindedir; yan aynalarla girişi ortak değildir."""
    return bool(cfg.get("opsiyon", {}).get("fpv_kaput"))


def yanlar(cfg):
    """Bu araçta aynası olabilecek yanlar."""
    return YANLAR if takili(cfg) else ()


def usb_portlari(yol=None):
    """{"/dev/video0": çoklayıcı portu ya da None (doğrudan Pi'ye takılı)}. Yol örneği: platform-xhci-hcd.1-usb-0:2.3:1.0-video-index0 → 3"""
    o = {}
    for p in sorted((yol or YOL).glob("*-video-index0")):
        m = re.search(r"-usb(?:v2)?-\d+:(\d+)((?:\.\d+)*):1\.0-video-index0$", p.name)
        if m:
            o.setdefault(str(p.resolve()), int(m[2].rsplit(".", 1)[1]) if m[2] else None)
    return o


def esle(a, port):
    """{"sol": "/dev/videoN", ...}: yalnız bulunanlar."""
    return {y: d for y in YANLAR for d in ([d for d, n in port.items() if n == a[y]] if isinstance(a[y], int) else [a[y]] if Path(a[y]).exists() else [])[:1]}


def on_arka(cfg, uvc, port=None):
    """(ön, arka) kamera yolu. Ayarda yazan önce gelir; yoksa ön, doğrudan takılı ilk kamera, arka, çoklayıcının ARKA_PORT'undaki. Kart yoksa eski sıra:
    ilk kamera ön, ikincisi arka. Yan aynaların kamerası ikisine de verilmez."""
    port = usb_portlari() if port is None else port
    yan = {str(Path(d).resolve()) for d in esle(ayar(cfg), port).values()} if takili(cfg) else set()
    bos = [d for d in uvc if str(Path(d).resolve()) not in yan]
    on = cfg["usb_device"] or next((d for d in bos if d in port and port[d] is None), None)
    if on is None:                                   # çoklayıcıdaki park kamerası tek başınaysa ön görüntü diye açılmaz
        kart = any(port.get(d) == ARKA_PORT for d in bos)
        on = next((d for d in bos if not (kart and port.get(d) == ARKA_PORT)), None)
    arka = cfg["rear_camera"]
    if arka == "auto":
        kalan = [d for d in bos if on is None or Path(d).resolve() != Path(on).resolve()]
        arka = next((d for d in kalan if port.get(d) == ARKA_PORT), kalan[0] if kalan else None)
    return on, arka or None


class UsbYan:
    """Yan aynanın USB kamerası. usb: zifyr.UsbCamera ile aynı yüz (wait, kare_t, close)."""

    def __init__(self, usb, ver):
        self.usb, self.ver, self.acik, self.bitti, self.hic = usb, ver, True, False, False
        self.is_ = threading.Thread(target=self._oku, name="yan-usb", daemon=True)
        self.is_.start()

    def _oku(self):
        bas = son = time.monotonic()
        t = 0.0
        while self.acik:
            f = self.usb.wait(0.5)
            if f is not None and self.usb.kare_t != t:
                t, son = self.usb.kare_t, time.monotonic()
                if getattr(self.usb, "cekim_t", None) is None:
                    self.ver(f)
                else:                                # ağ kamerası: karenin çekildiği an korunur, geldiği an sayılmaz
                    self.ver(f, t)
            elif time.monotonic() - max(bas, son) > KESIK_S or (not t and _bitti_mi(self.usb)):
                self.hic = not t                     # hiç kare gelmedi: hat dolu olabilir (ENOSPC), Hat karar verir
                self.bitti = True                    # fişi çıkan kamera: kapatılır, bakan varsa yeniden denenir
                return

    def close(self):
        self.acik = False
        self.usb.close()
        self.is_.join(1.0)
        p = getattr(self.usb, "proc", None)
        if p is not None:                            # ayırdığı USB payı süreç bitince boşalır; öbür kamera ondan önce açılmasın
            try:
                p.wait(2.0)
            except Exception:
                p.kill()


def _bitti_mi(usb):
    p = getattr(usb, "proc", None)
    return p is not None and p.poll() is not None


class HicKare(OSError):
    pass


class Hat:
    """Çoklayıcının tek USB hattı üç kameraya yetmeyebilir (../elektrik/kamera-karti-sema.md § 4): kamera açılır ama hiç kare vermez. Park kamerası hattı
    önce alır ve bırakmaz. Bir yan kamera, öbürü yayındayken hiç kare vermezse ikisi NOBET_S arayla sırayla açılır. Tek başınayken de kare vermeyen
    kamera bozuktur: sıra kalkar, sağlam ayna kesilmez."""

    def __init__(self):
        self.k, self.dar, self.sahip, self.alis = [], False, None, 0.0
        self.kilit = threading.Lock()

    def izin(self, k, t):
        with self.kilit:
            if self.dar and self.sahip is not k:
                if self.sahip is not None and self.sahip.is_ is not None:
                    return False
                self.sahip, self.alis = k, t
            return True

    def birak(self, k, t):
        with self.kilit:
            return self.dar and self.sahip is k and t - self.alis >= NOBET_S and any(o is not k and not o.bozuk and t - o.istek_t < 2.0 for o in self.k)

    def acilmadi(self, k, t):
        """k hiç kare vermedi. Dönüş: hat dolu sayıldı mı."""
        with self.kilit:
            o = next((o for o in self.k if o is not k and o.frame is not None), None)
            if o is None or k.bozuk:
                k.bozuk = True
                self.dar, self.sahip = False, None
                return False
            if not self.dar:
                log.warning("USB hattı iki yan kameraya yetmedi: aynalar %g saniye arayla sırayla açılacak", NOBET_S)
            self.dar, self.sahip, self.alis = True, o, t
            return True


class YanKamera:
    """zifyr.Camera ile aynı arayüz (frame, wait, close); ilk bakanla açılır. ac(ver) → close()'u olan kaynak."""

    def __init__(self, yan, ac, saat=time.monotonic, hat=None):
        self.yan, self._ac, self.saat, self.hat, self.bozuk = yan, ac, saat, hat, False
        if hat is not None:
            hat.k.append(self)
        self.frame, self.kare_t, self.kaynak = None, None, None
        self.cond, self.is_ = threading.Condition(), None
        self.istek_t, self.sonra, self.bekle, self.kapandi = -1e9, -1e9, 2.0, False

    def ver(self, jpeg, t=None):
        with self.cond:
            self.frame, self.kare_t = jpeg, time.monotonic() if t is None else t
            self.cond.notify_all()

    def wait(self, timeout=1.0):
        with self.cond:
            self.istek_t = self.saat()
            if self.is_ is None and not self.kapandi and self.istek_t >= self.sonra and (self.hat is None or self.hat.izin(self, self.istek_t)):
                self.is_ = threading.Thread(target=self._calis, name=f"yan-{self.yan}", daemon=True)
                self.is_.start()
            return self.frame if self.cond.wait(timeout) else None      # donmuş kare yeni diye verilmez

    def _calis(self):
        k = None
        try:
            k = self.kaynak = self._ac(self.ver)
            self.bekle = 2.0
            while not self.kapandi and self.saat() - self.istek_t < BOSTA_S:
                if getattr(k, "bitti", False):
                    raise HicKare("hiç kare gelmedi") if getattr(k, "hic", False) else OSError("görüntü kesildi")
                if self.hat is not None:
                    if self.frame is not None:
                        self.bozuk = False
                    if self.hat.birak(self, self.saat()):
                        self.sonra = self.saat() + 1.5       # sıra öbür aynada
                        break
                time.sleep(0.05)
        except Exception as exc:                             # kablosu gevşek kamera sürüşü ve öteki aynayı durdurmaz
            log.warning("Yan kamera açılamadı (%s): %s", self.yan, exc)
            if isinstance(exc, HicKare) and self.hat is not None and self.hat.acilmadi(self, self.saat()):
                self.sonra = self.saat()                         # sırası gelince hemen denenir
            else:
                self.sonra, self.bekle = self.saat() + self.bekle, min(60.0, self.bekle * 2)
        finally:
            if k is not None:
                try:
                    k.close()
                except Exception:
                    log.warning("Yan kamera kapanmadı (%s)", self.yan, exc_info=True)
            with self.cond:
                self.frame = self.kaynak = self.is_ = None

    def close(self):
        self.kapandi = True
        i = self.is_
        if i and i is not threading.current_thread():
            i.join(2.0)


def ac(cfg, usb):
    """Takılı ve bulunan yan kameralar: {"sol": YanKamera, "sag": YanKamera}. Bulunmayan yanın aynası ekranda hiç çıkmaz. usb(yol, (en, boy), fps) → kamera."""
    if not takili(cfg):
        return {}
    a = ayar(cfg)
    yol = esle(a, usb_portlari())
    for y in YANLAR:
        if y not in yol:
            log.warning("Yan kamera bulunamadı: %s (%s). %s kablosunun iki ucuna bak", "sol" if y == "sol" else "sağ", a[y], KABLO[y])

    def ac_(y, ver):
        d = esle(a, usb_portlari()).get(y)           # yeniden takılan kameranın numarası değişmiş olabilir
        if d is None:
            raise OSError(f"{KABLO[y]} girişinde kamera yok")
        return UsbYan(usb(d, (a["en"], a["boy"]), a["fps"]), ver)
    hat = Hat()
    return {y: YanKamera(y, lambda ver, y=y: ac_(y, ver), hat=hat) for y in yol}


def yerler(cfg):
    """Benzetim ve ekranlar için: {"yan_sol": {...}, "yan_sag": {...}}"""
    if not takili(cfg):
        return {}
    y = ayar(cfg)["yer"]
    return {"yan_" + k: dict(y) for k in yanlar(cfg)}
