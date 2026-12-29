# -*- coding: utf-8 -*-
"""FPV kaputu, "pi" seçeneği (../fpv.md): ön kaputun yerine giren modülün koltuk kamerası. opsiyon.fpv_kaput; varsayılan kapalı.

Kamera Pi'nin CSI girişine takılır (CAM/DISP 1); aracın öbür kameraları USB'dir, o girişi kullanan yoktur. Görüntüsü yalnız "fpv" gözüdür:
ön kamera o girişi almaz. Yan aynadan farkı: hep çalışır, çünkü araç kendini ancak kare gerçekten akarken tanıtır (karşılama iletisi "fpv").
Akış kesilince tanıtım geri alınır, telefon ön kameraya döner; araç durmadan yeniden tanıtılmaz ki sürerken görüntü yer değiştirmesin.
Donan görüntüde gazı kesen koruma.Goruntu'dur, buradaki süre ondan uzundur: önce gaz kesilir, sonra kaynak değişir.
Yalnız benzetimde denendi."""
import copy
import logging
import math
import threading
import time

import yan_kamera

log = logging.getLogger("zifyr")
AD = "fpv"                               # yayın adı ve koruma.Goruntu'daki göz adı
AKMALI_S, KOP_S, SUS_S = 2.0, 1.5, 4.0   # tanıtmadan önce kesintisiz akış; tanıtımı geri alan boşluk (koruma en geç 1 sn'de keser); kamerayı yeniden açtıran boşluk (T)
BEKLE_S, BEKLE_EN_COK_S = 1.0, 15.0
VARSAYILAN = {
    "giris": "i2c@80000",                # Pi 5: CAM/DISP 1. Sırasından değil i2c yolundan bulunur
    "en": 1280, "boy": 720, "fps": 30, "kalite": 70, "ham": [2304, 1296], "odak_m": 2.0,      # (T): araçta ölçülecek
    # Merceğin yeri (3B model, blender/v3/src/fpv.py GOZ): y yerden, z aksların ortasından ileri (m); egim aşağı, fov yatay (derece)
    "yer": {"y": 0.1195, "z": 0.190, "egim": 0.0, "fov": 102.0},
}


def takili(cfg):
    return yan_kamera.fpv_takili(cfg)


def ayar(cfg):
    a = copy.deepcopy(VARSAYILAN)
    for k, v in (cfg.get("fpv_kamera") or {}).items():
        if k not in a:
            raise ValueError(f"fpv_kamera: {k} tanınmıyor")
        a[k] = {**a[k], **v} if k == "yer" else v
    sayi = lambda v, lo, hi: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and lo <= v <= hi      # noqa: E731
    if not (sayi(a["en"], 320, 1920) and sayi(a["boy"], 180, 1080) and sayi(a["fps"], 10, 60) and sayi(a["kalite"], 20, 90) and sayi(a["odak_m"], 0.1, 20)):
        raise ValueError("fpv_kamera: en 320–1920, boy 180–1080, fps 10–60, kalite 20–90, odak_m 0,1–20 olmalı")
    if not (isinstance(a["giris"], str) and a["giris"]):
        raise ValueError("fpv_kamera: giris boş olamaz")
    y = a["yer"]
    if set(y) != set(VARSAYILAN["yer"]) or not (sayi(y["y"], .02, .5) and sayi(y["z"], -1, 1) and sayi(y["egim"], -30, 60) and sayi(y["fov"], 30, 170)):
        raise ValueError("fpv_kamera.yer: y, z, egim ya da fov aralık dışında")
    return a


def csi_listesi():
    try:
        from picamera2 import Picamera2
        return Picamera2.global_camera_info()
    except Exception:
        return []


def bul(a, liste):
    """FPV kamerasının numarası ya da None."""
    return next((q["Num"] for q in liste if a["giris"] in str(q.get("Id", ""))), None)


def on_icin(cfg, liste=None):
    """Ön kameranın kullanabileceği CSI kamera numaraları: FPV kaputununki ona verilmez."""
    liste = csi_listesi() if liste is None else liste
    n = bul(ayar(cfg), liste) if takili(cfg) else None
    return [q.get("Num", i) for i, q in enumerate(liste) if n is None or q.get("Num", i) != n]


class _Yazar:
    def __init__(self, ver):
        self.ver = ver

    def write(self, buf):
        self.ver(bytes(buf))
        return len(buf)

    def flush(self):
        pass


class CsiKamera:
    """Tek CSI kamera, MJPEG. picamera2 yalnız burada yüklenir."""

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


class FpvKamera(yan_kamera.YanKamera):
    """ac(ver) → close()'u olan kaynak. Hep açık tutulur; susan ya da açılmayan kamera aralıklarla yeniden denenir."""

    def __init__(self, a, ac, saat=time.monotonic, sus_s=SUS_S, bekle_s=BEKLE_S):
        super().__init__(AD, ac, saat)
        self.a, self.sus_s, self.ilk_bekle = a, sus_s, bekle_s
        self.yayinda, self.akis_bas, self._dur = False, None, threading.Event()
        self.is_ = threading.Thread(target=self._calis, name="fpv", daemon=True)
        self.is_.start()

    def wait(self, timeout=1.0):
        with self.cond:
            return self.frame if self.cond.wait(timeout) and not self.kapandi else None      # donmuş kare yeni diye verilmez

    def _calis(self):
        bekle, uyardi = self.ilk_bekle, False
        while not self.kapandi:
            k, bas = None, time.monotonic()
            try:
                k = self.kaynak = self._ac(self.ver)
                bas = time.monotonic()
                while not self.kapandi and time.monotonic() - max(bas, self.kare_t or 0.0) < self.sus_s:
                    self._dur.wait(0.05)
                neden = "kare gelmiyor"
            except Exception as exc:                         # kablosu gevşek kamera sürüşü durdurmaz: ön kamera sürer
                neden = exc
            finally:
                if k is not None:
                    try:
                        k.close()
                    except Exception:
                        log.warning("FPV kamerası kapanmadı", exc_info=True)
                self.kaynak = None
            if self.kapandi:
                break
            if self.kare_t is not None and self.kare_t > bas + 5:      # bir süre akmıştı: yeni arıza sayılır
                bekle, uyardi = self.ilk_bekle, False
            if not uyardi:
                log.warning("FPV kamerası çalışmıyor (%s), yeniden denenecek", neden)
                uyardi = True
            self._dur.wait(bekle)
            bekle = min(BEKLE_EN_COK_S, bekle * 2)

    def adim(self, duruyor):
        """Sunucu saniyede beş kez sorar. Dönüş: tanıtım değişti mi (karşılama iletisi yeniden yollanır)."""
        now, once = self.saat(), self.yayinda
        if self.kapandi or self.kare_t is None or now - self.kare_t > KOP_S:
            self.yayinda, self.akis_bas = False, None
        else:
            self.akis_bas = now if self.akis_bas is None else self.akis_bas
            if duruyor and now - self.akis_bas >= AKMALI_S:
                self.yayinda = True
        if once != self.yayinda:
            log.warning("Koltuk görüntüsü: %s", "FPV kaputu" if self.yayinda else "FPV kamerası kesildi, ön kamera")
        return once != self.yayinda

    def selam(self):
        """Karşılama iletisindeki "fpv" ya da None."""
        return {"cam": AD, "goz": AD, "mercek": {**self.a["yer"], "oran": round(self.a["en"] / self.a["boy"], 4)}} if self.yayinda else None

    def close(self):
        self.yayinda = False
        self.kapandi = True
        self._dur.set()
        self.is_.join(2.0)


def ac(cfg):
    """Takılıysa FpvKamera, değilse None. Kamera sonradan da bulunabilir: her denemede girişe yeniden bakılır."""
    if not takili(cfg):
        return None
    a = ayar(cfg)

    def kaynak(ver):
        no = bul(a, csi_listesi())
        if no is None:
            raise OSError(f"{a['giris']} girişinde kamera yok, kablonun yönünü ve kilidini kontrol et")
        return CsiKamera(no, a, ver)
    return FpvKamera(a, kaynak)


class SahteKaynak:
    """Yalnız benzetim (--sim --sim-kamera): modülün göz hizasından çizilmiş yol. hal: iyi | don (kare durur) | kop (kamera kaybolur)."""
    hal = "iyi"

    def __init__(self, pilot, a, ver):
        if SahteKaynak.hal == "kop":
            raise OSError("benzetim: kamera sökük")
        import konfor_sim
        self.k, self.ver, self.acik = konfor_sim.YapayKamera(pilot, size=(a["en"], a["boy"]), fps=a["fps"], yer=a["yer"]), ver, True
        self.is_ = threading.Thread(target=self._kos, name="fpv-sahte", daemon=True)
        self.is_.start()

    def _kos(self):
        while self.acik:
            f = self.k.wait(0.5)
            if f and self.acik and SahteKaynak.hal == "iyi":
                self.ver(f)

    def close(self):
        self.acik = False
        self.k.close()


def sahte(cfg, pilot):
    if not takili(cfg):
        return None
    a = ayar(cfg)
    SahteKaynak.hal = "iyi"
    return FpvKamera(a, lambda ver: SahteKaynak(pilot, a, ver))


def sim_mesaj(d):
    """{"type": "fpvSim", "durum": "iyi" | "don" | "kop"}: yalnız benzetim."""
    if d.get("durum") in ("iyi", "don", "kop"):
        SahteKaynak.hal = d["durum"]
