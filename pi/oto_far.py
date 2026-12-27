# -*- coding: utf-8 -*-
"""Otomatik far (surus-konforu.md § 3). Ek sensör yok: ortam ışığı ön kameradan kestirilir.

İki ölçü, ikisinde de büyük = aydınlık:
  poz  CSI kamera: −log2(pozlama süresi sn × kazanç), durak. Otomatik pozlama ışık azaldıkça ikisini de artırır.
  ort  USB kamera: karenin ortalama parlaklığı (0–255). Kameranın kendi pozlaması bunu dengelediği için yalnız
       gerçek karanlıkta düşer; daha kaba bir ölçüdür.
Farın kendi ışığı ölçümü yükseltir. Yanıp sönmeyi üç şey önler: (1) far yandıktan sonra ölçülen düzey "farın payı"
sayılır, sönmek için onun da üstü gerekir; (2) yanma ve sönme gecikmeleri, en az yanık kalma süresi; (3) far söndükten hemen sonra yine
karanlık ölçülürse sönme yanlıştı: eşik o düzeyin üstüne çıkar, bekleme her seferinde iki katına uzar."""
import io
import logging
import math
import threading
import time

log = logging.getLogger("zifyr")


def poz_isik(meta):
    """libcamera kare bilgisinden ışık düzeyi (durak); alanlar yoksa None."""
    t, k = meta.get("ExposureTime"), meta.get("AnalogueGain")
    if not isinstance(t, (int, float)) or not isinstance(k, (int, float)) or t <= 0 or k <= 0:
        return None
    return -math.log2(t / 1e6 * k * max(1.0, meta.get("DigitalGain") or 1.0))


def ort_isik(jpeg):
    """JPEG'in ortalama parlaklığı. draft: 1/8 ölçekte açar, 640×480 için yaklaşık 1 ms."""
    from PIL import Image, ImageStat
    im = Image.open(io.BytesIO(jpeg))
    im.draft("L", (max(1, im.width // 8), max(1, im.height // 8)))
    return ImageStat.Stat(im.convert("L")).mean[0]


def pil_var():
    try:
        import PIL.Image  # noqa: F401
        return True
    except ImportError:
        return False


class IsikOlcer:
    """Ölçümü kendi iş parçacığında yapar; sürüş çevrimi yalnız son değeri okur."""

    def __init__(self, cam, aralik=0.5):
        self.cam, self.aralik = cam, aralik
        self.deger, self.tur, self.t = None, None, -1e9
        self.acik, self._is = False, None

    @property
    def neden(self):
        if self.cam is None:
            return "Otomatik far için ön kamera gerekir"
        if not getattr(self.cam, "pozlama_var", False) and not pil_var():
            return "Kamera parlaklığı okunamıyor (python3-pil kurulu değil)"
        return None

    def ac(self, acik):
        self.acik = acik and self.neden is None
        if self.acik and (self._is is None or not self._is.is_alive()):
            self.deger, self.t = None, time.monotonic()      # ilk ölçüm için süre tanı
            self._is = threading.Thread(target=self._kos, daemon=True)
            self._is.start()

    def _kos(self):
        son = None
        while self.acik:
            meta = getattr(self.cam, "meta", None)
            try:
                if meta is not None:
                    if meta is not son and (x := poz_isik(meta)) is not None:
                        self.deger, self.tur, self.t, son = x, "poz", time.monotonic(), meta
                else:
                    kare = self.cam.frame
                    if kare is not None and kare is not son:
                        self.deger, self.tur, self.t, son = ort_isik(kare), "ort", time.monotonic(), kare
            except Exception as exc:                         # bozuk kare: bu ölçümü atla
                log.debug("ışık ölçülemedi: %s", exc)
            time.sleep(self.aralik)


class OtoFar:
    def __init__(self, c):
        for k in ("poz", "ort"):
            if not c[k]["karanlik"] < c[k]["aydinlik"]:
                raise ValueError(f"config.json → konfor.far.{k}: karanlik < aydinlik olmalı")
        self.c, self.acik = c, False
        self._sifirla()

    def _sifirla(self):
        self.far, self.t_bas = None, None                    # t_bas: eşiğin öbür yanına geçiş anı
        self.t_deg = -1e9                                    # son yanma / sönme
        self.payi, self.taban, self.kat, self.en_az = None, None, 1, None

    def sec(self, acik, far):
        self._sifirla()
        self.acik, self.far = acik, far

    def adim(self, now, deger, tur):
        """Dönüş: farın olması gereken durumu."""
        c, k = self.c, self.c[tur]
        gecen = now - self.t_deg
        if self.taban is not None and gecen > c["unut_s"]:
            self.taban, self.kat = None, 1
        if not self.far:
            if deger >= k["karanlik"]:
                self.t_bas = None
            elif self.t_bas is None:
                self.t_bas = now
            elif now - self.t_bas >= c["yanma_s"]:
                if self.en_az is not None and gecen < c["yanlis_s"]:         # az önce sönmüştü: ışık farınmış
                    self.taban = max(self.taban or -1e9, self.en_az + k["pay"])
                    self.kat = min(16, self.kat * 2)
                self.far, self.t_deg, self.t_bas, self.payi, self.en_az = True, now, None, None, None
            return self.far
        if gecen < c["oturma_s"]:                            # kameranın pozlaması yeni ışığa alışıyor
            return True
        if gecen < c["oturma_s"] + 2.0:
            self.payi = deger if self.payi is None else min(self.payi, deger)     # en az: o sırada aydınlığa çıkılmış olabilir
            return True
        esik = max(k["aydinlik"], (self.payi if self.payi is not None else -1e9) + k["pay"], self.taban or -1e9)
        esik = min(esik, k["tavan"])                         # farın payı ne olursa olsun gün ışığında sönebilsin
        if deger <= esik:
            self.t_bas = self.en_az = None
            return True
        self.t_bas = now if self.t_bas is None else self.t_bas
        self.en_az = deger if self.en_az is None else min(self.en_az, deger)
        if now - self.t_bas >= c["sonme_s"] * self.kat and gecen >= c["en_az_yanik_s"]:
            self.far, self.t_deg, self.t_bas = False, now, None
        return self.far
