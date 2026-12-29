# -*- coding: utf-8 -*-
"""Yalnız benzetim (--sim --sim-kamera): yapay ön ve arka kamera. Ortam ışığı 40 sn'de bir gündüz ↔ gece değişir; farın kendi ışığı
görüntüyü aydınlatır. Otomatik farı ve fotoğrafı arayüzde denemek için. Pillow ister, araçta kullanılmaz."""
import io
import math
import threading
import time


def nokta(C, isr, x, y, z, w, h):
    """Yerdeki / havadaki nokta (x sağ, y yukarı, z ileri; m, tekerlek açıklığının ortasından) → piksel. Arkaysa None."""
    f, q = w / 2 / math.tan(math.radians(C["fov"] / 2)), math.radians(C["egim"])
    ile, alt = (z - C["z"]) * isr, C["y"] - y
    der, asa = ile * math.cos(q) + alt * math.sin(q), alt * math.cos(q) - ile * math.sin(q)
    return None if der < .03 else (w / 2 + f * x * isr / der, h / 2 + f * asa / der)     # arkaya bakınca aracın sağı görüntünün solu


class YapayKamera:
    def __init__(self, pilot, size=(1296, 972), fps=15, arka=False, yer=None):
        from PIL import Image, ImageDraw
        self.pilot, self.size, self.fps, self.frame, self.kare_t = pilot, size, fps, None, None
        self.cond, self.acik, self.t0 = threading.Condition(), True, time.monotonic()
        w, h = size
        C, isr = yer or pilot.konfor.c["cizgi"]["arka" if arka else "on"], -1 if arka else 1
        g = pilot.cfg["geometry"]
        self.geometri = {"y": C["y"], "egim": C["egim"], "fov": C["fov"], "burun": round(g["front_m"] - g["wheelbase_m"] / 2 - C["z"], 3)}      # çizilen kamera (altı bakış ölçeği)
        self.isr, self.yol, self._t = isr, 0.0, time.monotonic()
        self.imler = [self._sahne(Image, ImageDraw, C, i * .025) for i in range(10)]      # yer çizgileri gidilen yolla kayar
        threading.Thread(target=self._kos, daemon=True).start()

    def _sahne(self, Image, ImageDraw, C, kay):
        size, isr, pilot = self.size, self.isr, self.pilot
        w, h = size
        im = Image.new("L", size, 90)
        d = ImageDraw.Draw(im)
        ufuk = h / 2 - w / 2 / math.tan(math.radians(C["fov"] / 2)) * math.tan(math.radians(C["egim"]))
        d.rectangle((0, ufuk, w, h), fill=62)
        cizgi = lambda a, b, r, k: a and b and d.line((*a, *b), fill=r, width=k)      # noqa: E731
        yar = pilot.cfg["geometry"]["body_half_m"]
        for i in range(-12, 13):                             # araca paralel çizgiler: ±1 gövde kenarında, direksiyon düzken yol çizgisiyle çakışmalı
            u = [nokta(C, isr, i * yar, 0, C["z"] + isr * m, w, h) for m in (.05, .1, .2, .4, 1, 12)]
            for a, b in zip(u, u[1:]):
                cizgi(a, b, 125 if abs(i) == 1 else 95, 5 if abs(i) == 1 else 2)
        for k in range(1, 16):                               # 25 cm'de bir enine
            cizgi(*(nokta(C, isr, x, 0, C["z"] + isr * (k * .25 - kay), w, h) for x in (-6, 6)), 95, 2)
        for x, z in ((.45, 1.0), (.45, 1.8)):                # aracın sağındaki direkler
            a, b = (nokta(C, isr, x, y, C["z"] + isr * z, w, h) for y in (0, .3))
            cizgi(a, b, 185, int(26 / z))
        return im

    def ortam(self):
        """0 gece … 1 gündüz."""
        return .5 + .5 * math.tanh(3 * math.cos((time.monotonic() - self.t0) * 2 * math.pi / 80))

    def _kos(self):
        while self.acik:
            now = time.monotonic()
            self.yol, self._t = self.yol + self.pilot.v * self.isr * (now - self._t), now
            isik = .12 + 1.3 * self.ortam() + (.35 if self.pilot.head else 0)
            b = io.BytesIO()
            self.imler[int(self.yol / .025) % 10].point(lambda x: min(255, int(x * isik))).convert("RGB").save(b, "JPEG", quality=80)
            with self.cond:
                self.frame, self.kare_t = b.getvalue(), time.monotonic()      # donan görüntü koruması karenin yaşına bakar
                self.cond.notify_all()
            time.sleep(1 / self.fps)

    def wait(self, timeout=1.0):
        with self.cond:
            self.cond.wait(timeout)
            return self.frame

    def close(self):
        self.acik = False
