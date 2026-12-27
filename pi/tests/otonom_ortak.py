# -*- coding: utf-8 -*-
"""test_otonom.py'nin ortak dünyası: Dunya + otonom.py, garaj duvarı ve park kipini sürdüren yardımcılar."""
import math
import tempfile
import unittest
from pathlib import Path

from tests.isaret_ortak import Dunya, S, bm
import otonom

KIM = 7
ISARETLER = Path(__file__).resolve().parents[2] / "isaretler"


class Oto(Dunya):
    """Dunya + otonom.py; sürüş döngüsündeki sıra zifyr._loop ile aynıdır."""

    def __init__(self, bas=(0.0, 0.0, 0.0), **kw):
        super().__init__(**kw)
        self.x, self.y, self.yon = bas
        self.veri = tempfile.TemporaryDirectory()
        self.o = self.p.otonom = otonom.Otonom(self.p, self.cfg, self.m, dizin=self.veri.name, saat=lambda: bm.time.t)
        self.bak, self.tut = None, False
        ic = self.m.adim

        def adim(now, dt):
            if self.bak:
                self.o.mesaj({"is": "izle", "ne": self.bak}, KIM)
            if self.tut:
                self.o.mesaj({"is": "parkTut"}, KIM)
            self.o.adim(now, dt)
            ic(now, dt)
        self.m.adim = adim

    def sur(self, sn, surucu=None, her=None):
        if isinstance(surucu, tuple) and surucu[0] and self.p.source != "ws":
            super().sur(0.06, (0.0, 0.0))                    # Pilot sürüşe boştan başlatır
        super().sur(sn, surucu, her)

    def kapat(self):
        self.o.close()
        super().kapat()
        self.veri.cleanup()


class Taban(unittest.TestCase):
    def kur(self, *a, **kw):
        d = Oto(*a, **kw)
        self.addCleanup(d.kapat)
        return d


class ParkTaban(Taban):
    DUVAR = 2.0                                              # duvarın x'i (arka aks 0'da başlar)

    def garaj(self, uzak=1.2, yan=0.0, aci=0.0, dur=None, **kw):
        """uzak: burundan duvara; yan: aracın işaretin ekseninden sağa kayması; aci: derece, + sağa bakıyor."""
        d = self.kur(**kw)
        if dur:
            d.o.mesaj({"is": "parkDur", "m": dur}, KIM)
        d.x, d.y, d.yon = self.DUVAR - d.g["front_m"] - uzak, yan, math.radians(aci)
        d.gizli = False

        def levhalar(d):
            f, r = d.goreli(self.DUVAR, 0.0)
            return [] if d.gizli or f < 0.05 else [S.levha(2, f, r, 0.10, 180 - math.degrees(d.yon), 0.10)]

        def duvar(d):
            u = []
            for y in (-1.5, 1.5):
                f, r = d.goreli(self.DUVAR, y)
                u += [f + d.g["front_m"], r]
            return [("d", *u)]
        d.levhalar, d.engeller, d.bak = levhalar, duvar, "park"
        d.sur(1.0)
        return d

    def bas(self, d):
        d.tut = True
        return d.o.mesaj({"is": "parkBas"}, KIM)

    def yanasan(self, **kw):
        d = self.garaj(uzak=1.5, **kw)
        self.assertEqual(self.bas(d)["tamam"], True, d.m.engeller(d.t0, d.o.park))
        d.sur(2.0)
        self.assertEqual((d.o.park.durum, d.p.source), ("yanasiyor", "yanas"))
        self.assertGreater(d.v, 0.1)
        return d

    def durdu(self, d, neden, sn=0.1):
        d.sur(sn)
        self.assertFalse(d.o.park.acik)
        self.assertIn(neden, d.o.park.neden)
        self.assertLessEqual(d.p.out_t, 0.0)
        self.assertNotEqual(d.p.source, "yanas")
        x = d.x
        d.sur(2.0)                                           # parmak hâlâ basılı: kendiliğinden başlamaz
        self.assertFalse(d.o.park.acik)
        self.assertLess(d.x - x, 0.15)
        self.assertAlmostEqual(d.v, 0.0, places=2)

    def varis(self, d):
        """(uzaklık hatası [+ erken durdu], yan sapma, açı derece)"""
        return self.DUVAR - d.g["front_m"] - d.x - d.o.park.dur, d.y, math.degrees(d.yon)
