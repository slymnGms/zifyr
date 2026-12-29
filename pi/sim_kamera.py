# -*- coding: utf-8 -*-
"""Yalnız benzetim (--sim --kir-sahne): çizilmiş sahne veren sahte kamera. Gerçek görüntü değildir; Nöbet ve kirli kamera ekranlarını denemek içindir.
Araç ilerledikçe sahne değişir. kir: temiz | leke | bulanik | kapali · gece: karanlık · hareket: önünden biri geçer. Pillow ister."""
import io
import random
import threading
import time


class SimKamera:
    def __init__(self, ad, hiz=lambda: 0.0, fps=5):
        from PIL import Image, ImageDraw, ImageFilter      # yoksa hemen hata: benzetim ne eksikse söylesin
        self._pil = (Image, ImageDraw, ImageFilter)
        self.ad, self.hiz, self.fps = ad, hiz, fps
        self.kir, self.gece, self.hareket = "temiz", False, 0.0
        self.yol, self.frame, self.kare_t, self.cond, self._dur = 0.0, None, None, threading.Condition(), False
        self.n = 0
        threading.Thread(target=self._dongu, daemon=True).start()

    def _dongu(self):
        while not self._dur:
            now, self.yol = time.monotonic(), self.yol + abs(self.hiz()) / self.fps
            f = self.ciz(int(self.yol / 0.8))
            with self.cond:
                self.frame, self.kare_t = f, now      # karenin zamanı; yoksa görüntü donmuş sayılır (koruma.Goruntu)
                self.cond.notify_all()
            time.sleep(1 / self.fps)

    def ciz(self, sahne):
        Image, Draw, Filter = self._pil
        r, self.n = random.Random(f"{self.ad}{sahne}"), self.n + 1
        im = Image.new("RGB", (640, 480), (120 + r.randrange(60),) * 3)
        d = Draw.Draw(im)
        d.rectangle((0, 300, 640, 480), fill=tuple(80 + r.randrange(50) for _ in range(3)))       # zemin: düz
        for _ in range(26):
            x, y, w, h = r.randrange(-40, 620), r.randrange(0, 290), r.randrange(20, 150), r.randrange(20, 150)
            d.rectangle((x, y, x + w, min(y + h, 330)), fill=tuple(r.randrange(20, 235) for _ in range(3)))
            for i in range(0, w, 11):
                d.line((x + i, y, x + i, min(y + h, 330)), fill=(r.randrange(30, 220),) * 3, width=3)
        if time.monotonic() < self.hareket:
            x = 60 + (self.n * 90) % 480
            d.ellipse((x, 90, x + 90, 180), fill=(200, 160, 130))
            d.rectangle((x - 20, 180, x + 110, 420), fill=(30, 40, 90))
        if self.kir == "bulanik":
            im = im.filter(Filter.GaussianBlur(14))
        elif self.kir == "leke":
            m = Image.new("L", im.size, 0)
            Draw.Draw(m).ellipse((330, 110, 520, 270), fill=235)
            im.paste(Image.new("RGB", im.size, (96, 88, 74)), mask=m.filter(Filter.GaussianBlur(9)))
        elif self.kir == "kapali":
            im = Image.new("RGB", im.size, (6, 6, 6))
        if self.gece:
            im = im.point(lambda v: v // 12)
        Draw.Draw(im).text((12, 456), f"BENZETIM {self.ad} {self.n}", fill=(230, 230, 230))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=70)
        return b.getvalue()

    def wait(self, timeout=1.0):
        with self.cond:
            self.cond.wait(timeout)
            return self.frame

    def close(self):
        self._dur = True
