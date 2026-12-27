# -*- coding: utf-8 -*-
"""Yanıma gel (../kendi-surus.md): telefon ekranında 18 numaralı işaret açılır, araç ona doğru yavaşça gelir, bir metre kala durur.

Yalnız düğme basılıyken ve yalnız işareti gördükçe gider; geri vites kullanmaz. İşaretin boyu telefondan telefona biraz değişir
(ekran ölçüsünü tarayıcı bilmez): uzaklık o oranda şaşar. Asistanın 25 cm'lik duruşu bundan bağımsızdır."""
import collections
import math

from kip_ortak import Kip, kis, yol_bak

ISARET = 18
DUR_M = 1.0                                                  # burundan işarete
YAKIN_M = 0.50                                               # yolda bundan yakın bir şey varsa durur (bacak, sehpa)
KAYIP_S = 0.5
SICRA_M = 0.4


class Gel(Kip):
    kaynak, ad = "gel", "Yanıma gel"
    kamerasiz = False
    HIZ = 0.35

    def __init__(self, cfg, dizi):
        super().__init__(cfg, dizi)
        self.iz = collections.deque(maxlen=60)               # (t, x, y, yön): kare geç gelir, çekildiği andaki yer gerekir
        self.son_t = self.gor_t = self.izle_t = -1e9
        self.yer, self.aykiri, self.s, self.bas = None, 0, 0.0, 1.0      # yer: işaretin Olcer çerçevesindeki yeri

    # ---- işaret ----
    def izle(self, now):
        """Sürüş döngüsünden, her çevrimde (asistan.adim)."""
        if not self.acik and now - self.izle_t > 3.0:
            self.yer = None
            self.iz.clear()
            return
        m, o = self.a.m, self.a.olcer
        m.izle_t = now                                       # tanıma çalışsın
        self.iz.append((now, o.x, o.y, o.th))
        t, bul = m.son
        if t <= self.son_t:
            return
        self.son_t = t
        q = [b for b in bul if b["no"] == ISARET]
        if not q or now - t > KAYIP_S:
            return
        b = min(q, key=lambda b: b["x"])
        _, x, y, th = min(self.iz, key=lambda n: abs(n[0] - t))
        f, r = b["x"] + self.g["front_m"], b["y"]
        yeni = x + f * math.cos(th) - r * math.sin(th), y + f * math.sin(th) + r * math.cos(th)
        if self.yer and now - self.gor_t < 1.0 and math.dist(self.yer, yeni) > SICRA_M and self.aykiri < 3:      # tek karelik yanlış ölçüm
            self.aykiri += 1
            return
        k = 0.4 if self.yer and not self.aykiri and now - self.gor_t < 1.0 else 1.0
        self.yer = yeni if k == 1.0 else tuple(a + k * (c - a) for a, c in zip(self.yer, yeni))
        self.aykiri, self.gor_t = 0, t

    def goreli(self):
        """İşaretin şimdiki yeri, arka aksa göre (ileri, sağ) ya da None."""
        if self.yer is None:
            return None
        o = self.a.olcer
        dx, dy, c, s = self.yer[0] - o.x, self.yer[1] - o.y, math.cos(o.th), math.sin(o.th)
        return dx * c + dy * s, -dx * s + dy * c

    def kalan(self):
        q = self.goreli()
        return None if q is None else math.hypot(q[0] - self.g["front_m"], q[1]) - DUR_M

    def _gorunuyor(self, now):
        return self.yer is not None and now - self.gor_t < KAYIP_S

    def engel(self, now, p):
        if not self._gorunuyor(now):
            return "Telefondaki işaret görünmüyor"
        if self.kalan() < 0.05:
            return "Araç zaten yanında"
        d = yol_bak(p, 0.0, 1)
        return "Önde engel var" if d is not None and d < YAKIN_M else None

    def ac(self, now):
        super().ac(now)
        self.s, self.bas = 0.0, max(0.1, self.kalan() or 0.1)

    def sur(self, now, dt, v, engel):
        if not self._gorunuyor(now):
            return self.kapat("İşaret kayboldu")
        (x, y), kalan, p = self.goreli(), self.kalan(), self.a.p
        if kalan <= 0.01 + v * 0.1 + v * v / (2 * p.pa.a["coast_mps2"]):
            return self.kapat("Yanına geldi", tamam=True)
        d = yol_bak(p, self.s, 1)
        if engel or d is not None and d < YAKIN_M:
            return self.kapat("Önde engel var")
        ist = math.atan(self.L * 3.2 * y / max(0.36, x * x + y * y)) / self.maks      # işareti görüşün ortasında tut (takip.py ile aynı yay)
        self.s += kis(kis(ist, -1.0, 1.0) - self.s, -3.0 * dt, 3.0 * dt)
        return kis(math.sqrt(0.5 * kalan), 0.15, self.HIZ), self.s

    def ozet(self, now, engel):
        gor = self._gorunuyor(now)
        k = self.kalan() if gor else None
        return {**super().ozet(now, engel), "goruyor": gor, "kalan": None if k is None else round(max(0.0, k), 2), "bas": round(self.bas, 2)}
