# -*- coding: utf-8 -*-
"""Yan aynaların iki kamerası (../dikiz-ayna.md § Yan aynalar). opsiyon.yan_kamera kapalıysa hiçbiri açılmaz. YALNIZ GÖRÜNTÜ: sürüşe dokunmaz.

Pi 5'in iki CSI girişi (CAM0 sol, CAM1 sağ). Hangi kameranın hangi girişte olduğu sırasından değil i2c yolundan bulunur: biri sökülünce ya da
bozulunca öteki yer değiştirmez. Kamera yalnız bakan varken çalışır; son bakandan BOSTA_S sonra durur."""
import concurrent.futures
import copy
import logging
import math
import threading
import time

log = logging.getLogger("zifyr")
YANLAR = ("sol", "sag")
BOSTA_S = 10.0
IS = concurrent.futures.ThreadPoolExecutor(6, "yan-yayin")      # kare bekleyen yayınlar sunucunun ortak iş parçacıklarını tüketmesin
VARSAYILAN = {
    "sol": "i2c@88000", "sag": "i2c@80000",      # Pi 5: CAM0, CAM1. Görüntüler yer değiştirmişse ikisini değiştir
    "en": 480, "boy": 270, "fps": 15, "kalite": 60,
    "ham": [2304, 1296],                         # algılayıcının tam görüşlü kipi; küçük kip kenarları keser, ayna daralır
    "odak_m": 1.0,                               # odak sabit: motor aramaz, titremez
    # Merceğin yeri (3B model): y yerden, z aksların ortasından ileri, x yana (m); yon düz arkadan dışa, egim aşağı, fov yatay (derece)
    "yer": {"y": 0.098, "z": 0.066, "x": 0.140, "yon": 55.0, "egim": 12.0, "fov": 102.0},
}


def ayar(cfg):
    a = copy.deepcopy(VARSAYILAN)
    for k, v in (cfg.get("yan_kamera") or {}).items():
        if k not in a:
            raise ValueError(f"yan_kamera: {k} tanınmıyor")
        a[k] = {**a[k], **v} if k == "yer" else v
    sayi = lambda v, lo, hi: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and lo <= v <= hi      # noqa: E731
    if not (all(isinstance(a[y], str) and a[y] for y in YANLAR) and a["sol"] != a["sag"]):
        raise ValueError("yan_kamera: sol ve sag ayrı girişler olmalı")
    if not (sayi(a["en"], 160, 1280) and sayi(a["boy"], 90, 720) and sayi(a["fps"], 2, 30) and sayi(a["kalite"], 20, 90) and sayi(a["odak_m"], 0.1, 20)):
        raise ValueError("yan_kamera: en 160–1280, boy 90–720, fps 2–30, kalite 20–90, odak_m 0,1–20 olmalı")
    y = a["yer"]
    if set(y) != set(VARSAYILAN["yer"]) or not (sayi(y["y"], .02, .5) and sayi(y["z"], -1, 1) and sayi(y["x"], .02, .6) and sayi(y["yon"], 0, 90) and sayi(y["egim"], -10, 60) and sayi(y["fov"], 30, 170)):
        raise ValueError("yan_kamera.yer: y, z, x, yon, egim ya da fov aralık dışında")
    return a


def takili(cfg):
    return bool(cfg.get("opsiyon", {}).get("yan_kamera"))


def csi_listesi():
    try:
        from picamera2 import Picamera2
        return Picamera2.global_camera_info()
    except Exception:
        return []


def esle(a, liste):
    """{"sol": kamera no, ...}: yalnız bulunanlar."""
    return {y: q["Num"] for y in YANLAR for q in liste if a[y] in str(q.get("Id", ""))}


def on_icin(cfg, liste=None):
    """Ön kameranın kullanabileceği CSI kamera numaraları: yan aynalarınki ona verilmez, yoksa 'auto' ön görüntü diye yanı açardı."""
    liste = csi_listesi() if liste is None else liste
    ayrik = set(esle(ayar(cfg), liste).values()) if takili(cfg) else set()
    return [q.get("Num", i) for i, q in enumerate(liste) if q.get("Num", i) not in ayrik]


class CsiYan:
    """Tek CSI kamera, küçük MJPEG. picamera2 yalnız burada yüklenir."""

    def __init__(self, no, a, ver):
        from picamera2 import Picamera2
        from picamera2.encoders import JpegEncoder
        from picamera2.outputs import FileOutput
        self.cam = Picamera2(no)
        try:
            self.cam.configure(self.cam.create_video_configuration(main={"size": (a["en"], a["boy"])}, raw={"size": tuple(a["ham"])}, controls={"FrameRate": a["fps"]}))
            if "LensPosition" in self.cam.camera_controls:
                self.cam.set_controls({"AfMode": 0, "LensPosition": 1 / a["odak_m"]})
            self.cam.start_recording(JpegEncoder(q=a["kalite"]), FileOutput(_Yazar(ver)))
        except Exception:
            self.cam.close()                                 # yarım açık kalan kamera bir daha açılmaz
            raise

    def close(self):
        self.cam.stop_recording()
        self.cam.close()


class _Yazar:
    def __init__(self, ver):
        self.ver = ver

    def write(self, buf):
        self.ver(bytes(buf))
        return len(buf)

    def flush(self):
        pass


class YanKamera:
    """zifyr.Camera ile aynı arayüz (frame, wait, close); ilk bakanla açılır. ac(ver) → close()'u olan kaynak."""

    def __init__(self, yan, ac, saat=time.monotonic):
        self.yan, self._ac, self.saat = yan, ac, saat
        self.frame, self.kare_t, self.kaynak = None, None, None
        self.cond, self.is_ = threading.Condition(), None
        self.istek_t, self.sonra, self.bekle, self.kapandi = -1e9, -1e9, 2.0, False

    def ver(self, jpeg):
        with self.cond:
            self.frame, self.kare_t = jpeg, time.monotonic()
            self.cond.notify_all()

    def wait(self, timeout=1.0):
        with self.cond:
            self.istek_t = self.saat()
            if self.is_ is None and not self.kapandi and self.istek_t >= self.sonra:
                self.is_ = threading.Thread(target=self._calis, name=f"yan-{self.yan}", daemon=True)
                self.is_.start()
            return self.frame if self.cond.wait(timeout) else None      # donmuş kare yeni diye verilmez

    def _calis(self):
        k = None
        try:
            k = self.kaynak = self._ac(self.ver)
            self.bekle = 2.0
            while not self.kapandi and self.saat() - self.istek_t < BOSTA_S:
                time.sleep(0.05)
        except Exception as exc:                             # kablosu gevşek kamera sürüşü ve öteki aynayı durdurmaz
            log.warning("Yan kamera açılamadı (%s): %s", self.yan, exc)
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


def ac(cfg):
    """Takılı ve bulunan yan kameralar: {"sol": YanKamera, "sag": YanKamera}. Bulunmayan yanın aynası ekranda hiç çıkmaz."""
    if not takili(cfg):
        return {}
    a = ayar(cfg)
    no = esle(a, csi_listesi())
    for y in YANLAR:
        if y not in no:
            log.warning("Yan kamera bulunamadı: %s (%s). Kablonun yönünü ve kilidini kontrol et", "sol" if y == "sol" else "sağ", a[y])
    return {y: YanKamera(y, lambda ver, n=n: CsiYan(n, a, ver)) for y, n in no.items()}


def yerler(cfg):
    """Benzetim ve ekranlar için: {"yan_sol": {...}, "yan_sag": {...}}"""
    if not takili(cfg):
        return {}
    y = ayar(cfg)["yer"]
    return {"yan_sol": dict(y), "yan_sag": dict(y)}
