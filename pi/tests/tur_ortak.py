# -*- coding: utf-8 -*-
"""Bölüm testlerinin pisti (test değil)."""
import math

import bolum
from tests import test_tur as TT
from tests.isaret_ortak import S


class BolumluPist(TT.Pist):
    """test_tur'daki pist; ek olarak iki bölüm levhası (13: ilk düzlüğün sonu, 14: karşı düzlük)."""
    def __init__(self, test, yontem, gizle=lambda s: False, **kw):
        super().__init__(test, **kw)
        self.gizle = gizle
        isr = {**TT.A["isaretler"]}
        self.E = bolum.Bolumler(self.T, isr, 3)
        self.E.yontem = yontem
        yol, kare = self.T.yol, self.T.kare
        self.T.yol = lambda t, v: (yol(t, v), self.E.yol(t, v))
        self.T.kare = lambda t, bul, simdi: (self.E.kare(t, bul, simdi), kare(t, bul, simdi))

    def cizim(self):
        x, y, a = self.yer()
        L = []
        for no, X, Y, yuz in ((10, TT.CIZGI, 0.6, math.pi), (13, 6.3, -0.6, math.pi), (14, 3.0, 2 * TT.R + 0.6, 0.0)):
            f, r = S.goreli(x, y, a, TT.BURUN, X, Y)
            if 0.05 < f < 6 and not (no == 13 and self.gizle(self.s)):
                L.append(S.levha(no, f, r, 0.12, bakis_deg=math.degrees(yuz - a)))
        return S.ciz(L, TT.A, gurultu=4, bulanik=0.7, tohum=self.i)
