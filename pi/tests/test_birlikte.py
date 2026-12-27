# -*- coding: utf-8 -*-
"""Ayrı yazılan özellikler aynı araçta: geri çıkma sürerken çocuk modunun ve yardımcının sınırları da geçer."""
import types
import unittest

from tests.test_cocuk import Yet
from tests.test_geri_iz import Taban
import cocuk as ck
import ortak as ok
import yetki as yt


class Birlikte(Taban):
    def takili(self, cocuk=False):
        d = self.kur()
        y, saat = Yet(), lambda: d.k.saat.t
        c = ck.Cocuk(d.p, y, saat)
        o = ok.Ortak(d.p, y, saat)
        if cocuk:
            c.basla(0, next(iter(ck.GAZ_SN)), 10, None)
        return d, c, o

    def bagla(self, o):
        b = types.SimpleNamespace(oturum=yt.Oturum(yt.SAHIP, "zfr"))
        o.al(b)
        return b

    def surdur(self, d, o, b, sn, fren=0.0, yon=0.0):
        cikis = []
        for _ in range(int(sn / 0.1)):
            o.komut(b, fren, yon)
            d.sur(0.1, None, her=lambda d: cikis.append((d.p.out_t, d.p.out_s)))
        return cikis

    def test_cocuk_tavani_geri_cikmada_da_gecer(self):
        d, _, _ = self.takili(cocuk=True)
        self.assertTrue(d.bas()["tamam"])
        g = []
        d.sur(3.0, None, her=lambda d: g.append(d.p.out_t))
        self.assertLess(min(g), 0)                            # geri gitti
        self.assertGreaterEqual(min(g), -ck.HIZ[0] - 1e-6)

    def test_sure_dolunca_geri_cikma_da_durur(self):
        d, c, _ = self.takili(cocuk=True)
        self.assertTrue(d.bas()["tamam"])
        d.sur(1.5, None)
        c.mod["kalan"] = 0
        c.kalan = lambda: 0
        d.sur(1.0, None)
        self.assertEqual(d.p.out_t, 0.0)

    def test_yardimci_geri_cikmayi_durdurur_ama_direksiyonu_itemez(self):
        d, _, o = self.takili()
        b = self.bagla(o)
        self.assertTrue(d.bas()["tamam"])
        c = self.surdur(d, o, b, 2.0, yon=1.0)
        self.assertLess(min(t for t, _ in c), -0.02)
        self.assertLess(max(abs(s) for _, s in c), 0.05)      # düz yol: direksiyon ortada kalır
        c = self.surdur(d, o, b, 0.5, fren=1.0)
        self.assertEqual(c[-1][0], 0.0)

    def test_yardimci_kopunca_geri_cikma_da_durur(self):
        d, _, o = self.takili()
        b = self.bagla(o)
        self.assertTrue(d.bas()["tamam"])
        self.surdur(d, o, b, 1.5)
        d.sur(ok.SUS_SN + 0.3, None)                          # yardımcıdan ses yok
        self.assertEqual((o.durum, d.p.out_t), ("koptu", 0.0))


del Taban                                                     # taban sınıfın kendisi burada koşmasın
if __name__ == "__main__":
    unittest.main()
