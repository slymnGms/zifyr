# -*- coding: utf-8 -*-
"""test_asistan_*.py'nin ortak dünyası: Oto + asistan.py, dünya çerçevesinde duvarlar, gürültülü jiroskop ve gerçek yerden sapan oda konumu."""
import collections
import math
import random
import unittest

import asistan
import konfor
from tests.otonom_ortak import KIM, Oto, bm
from tests.test_park_asistan import olc


class Ag:
    """İki aracın arasındaki Wi-Fi."""

    def __init__(self):
        self.hatlar, self.acik = [], True

    def hat(self):
        ag = self

        class H:
            def __init__(h):
                h.q = []
                ag.hatlar.append(h)

            def yolla(h, b):
                for o in ag.hatlar if ag.acik else ():
                    o.q.append(b)

            def al(h):
                q, h.q = h.q[:8], h.q[8:]
                return q

            def close(h):
                ag.hatlar.remove(h)
        return H()


class As(Oto):
    """duvar: dünya çerçevesinde ("d", x0, y0, x1, y1) ya da ("c", x, y, yarıçap); x ileri, y sağ."""

    def __init__(self, bas=(0.0, 0.0, 0.0), duvar=(), yer_hata=None, ag=None, tohum=1, **kw):
        super().__init__(bas, **kw)
        self.eski_k, konfor.time = konfor.time, bm.time
        self.duvar, self.r = duvar if callable(duvar) else list(duvar), random.Random(tohum)
        self.yer_hata, self.jiro_sifir = yer_hata, self.r.gauss(0, math.radians(0.4))
        self.a = self.p.asistan = asistan.Asistan(self.p, self.cfg, self.m, dizin=self.veri.name, saat=lambda: self.t0,
                                                  hat=(ag or Ag()).hat)
        if yer_hata is not None:
            self.a._yer_bul = lambda: (self.x + self.r.gauss(0, yer_hata / 2), self.y + self.r.gauss(0, yer_hata / 2), self.yon + self.r.gauss(0, 0.01), max(0.01, yer_hata))
        self.engeller = lambda d: [self.cevir(e) for e in (d.duvar(d) if callable(d.duvar) else d.duvar)] or [("c", 90.0, 0.0, 0.1)]
        self.tut_as, self.bak_as, self.jt, self.iz = False, None, 0.0, []
        h = self.p.yardim.h
        h.taze = lambda now: True
        ic = self.m.adim

        def adim(now, dt):
            self.jt = -self.yon + self.jiro_sifir * (now - self.bas_t0) + self.r.gauss(0, 0.002)
            h.donus_top = self.jt
            self.hiz.t = now
            self.hiz.d["odo"] = int(self.hiz.yol / 0.047) * 0.047      # gerçek kart yolu metreyle verir
            if self.bak_as:
                self.a.mesaj({"is": "izle", "ne": self.bak_as}, KIM)
            if self.tut_as:
                self.a.mesaj({"is": "tut"}, KIM)
            ic(now, dt)
            self.iz.append((self.x, self.y, self.yon))
        self.hiz.ornekler = collections.deque()              # surucu_yardim.py bozulmasın: dönüş aşağıda doğrudan yazılır
        self.bas_t0 = self.hiz.t = self.t0
        self.m.adim = adim
        o = self.o.adim
        self.o.adim = lambda now, dt: (o(now, dt), self.a.adim(now, dt))

    def cevir(self, e):
        c, s = math.cos(self.yon), math.sin(self.yon)
        q = lambda x, y: ((x - self.x) * c + (y - self.y) * s, -(x - self.x) * s + (y - self.y) * c)      # noqa: E731
        return ("c", *q(e[1], e[2]), e[3]) if e[0] == "c" else ("d", *q(e[1], e[2]), *q(e[3], e[4]))

    def koseler(self):
        g = self.g
        c, s = math.cos(self.yon), math.sin(self.yon)
        return [(self.x + f * c - r * s, self.y + f * s + r * c) for f in (-g["rear_m"], g["front_m"]) for r in (-g["body_half_m"], g["body_half_m"])]

    def pay(self):
        """Gövdenin duvarlara en yakın uzaklığı (m): gövde çevresi örneklenir."""
        g, en = self.g, 9.9
        for e in map(self.cevir, self.duvar(self) if callable(self.duvar) else self.duvar):
            n = 40
            L = [(e[1], e[2])] if e[0] == "c" else [(e[1] + (e[3] - e[1]) * i / n, e[2] + (e[4] - e[2]) * i / n) for i in range(n + 1)]
            for f, r in L:
                df, dr = max(-g["rear_m"] - f, 0.0, f - g["front_m"]), max(abs(r) - g["body_half_m"], 0.0)
                en = min(en, math.hypot(df, dr) - (e[3] if e[0] == "c" else 0.0))
        return en

    def bas(self, ad, onay=True, **ek):
        self.bak_as = ad
        self.sur(2.5)                                        # jiroskopun sıfırı dururken ölçülür
        self.tut_as = True
        return self.a.mesaj({"is": ad + "Bas", "onay": onay, **ek}, KIM)

    def kapat(self):
        self.a.close()
        konfor.time = self.eski_k
        super().kapat()


def kutu(x0, y0, x1, y1):
    return [("d", x0, y0, x1, y0), ("d", x1, y0, x1, y1), ("d", x1, y1, x0, y1), ("d", x0, y1, x0, y0)]


class Taban(unittest.TestCase):
    def kur(self, *a, **kw):
        d = As(*a, **kw)
        self.addCleanup(d.kapat)
        return d
