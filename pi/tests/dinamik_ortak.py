# -*- coding: utf-8 -*-
"""Sürüş dinamiği testlerinin aracı: gerçek Pilot, ayrı fizik (gerial_ortak.Dunya) ve üstüne takılı dinamik.Dinamik."""
import math
import tempfile
import types
import unittest

from tests.gerial_ortak import Dunya, bm
import dinamik


class Taban(unittest.TestCase):
    def kur(self, mod=2, dizin=None, hazir=True, app=None, **kw):
        d = Dunya(**kw)
        self.addCleanup(d.kapat)
        self.tak(d, dizin, app)
        if hazir:
            d.sur(8)
            d.p.set_mode(index=mod)
            self.assertFalse(d.p.engel, d.p.engel)
        return d

    def tak(self, d, dizin=None, app=None):
        d.app = app if app is not None else {}
        d.y = dinamik.Dinamik(d.p, dizin, saat=d.k.saat, app=d.app)
        d.cikis = []
        ham = d.p.yardim.gaz

        def gaz(out, p):                                     # (istenen, verilen)
            y = ham(out, p)
            d.cikis.append((out, y))
            return y
        d.p.yardim.gaz = gaz

    def ayarla(self, d, ad, **a):
        self.assertIsNone(d.y.sec(ad, a))

    def dizin(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        return t.name

    def teker_kopar(self, d):
        """Kablo koptu: kart yaşıyor ama darbe gelmiyor (duyu_kaybi.py bunu gazdan anlar)."""
        e = d.esp
        e.don = lambda ds: None
        e.wheel_speed = lambda: round(e.hall.speed(int(e.saat() * 1e9), e.darbe_s), 2)      # gerçek kart iki haneye yuvarlar, duyu_kaybi buna göre

    def zemin(self, d, deger, kaydi=True, bel=0.0):
        d.p.olcumler = types.SimpleNamespace(zemin=types.SimpleNamespace(gecmis=[{"tur": "fren", "deger": deger, "bel": bel, "kaydi": kaydi}], durum="bos"))


def yanal(d):
    """Aracın gerçek yanal ivmesi (m/sn²)."""
    return d.v ** 2 * math.tan(abs(d.dir)) / d.g["wheelbase_m"]
