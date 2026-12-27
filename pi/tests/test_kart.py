# -*- coding: utf-8 -*-
"""Komut kartları: yapay kamerada gerçek tanıma, aracın kendi fiziği. OpenCV ister (cv2).   python3 -m unittest tests.test_kart"""
import math
import unittest

try:
    import cv2                                               # noqa: F401
except ImportError:
    raise unittest.SkipTest("OpenCV kurulu değil")

from tests.isaret_ortak import Dunya, S, bm, isaret
import blok
import kart


class Kart(unittest.TestCase):
    def kos(self, kartlar, sn=60, engeller=None, **kw):
        """kartlar: [(no, dünyada x, y (sağa artı), kartın baktığı aracın yönü derece)]"""
        d = Dunya(**kw)
        self.addCleanup(d.kapat)
        d.p.tavan = d.cfg["modes"][0]["limit"]
        d.levhalar = lambda d: [S.levha(no, f, r, 0.14, 180 + a - math.degrees(d.yon), 0.16) for no, X, Y, a in kartlar for f, r in [d.goreli(X, Y)] if f > -0.3]
        if engeller:
            d.engeller = engeller
        k = kart.KartKosucu(d.p.tavan * d.g["v_full_mps"], d.g["front_m"])
        asil = d.m.kare
        d.m.gerekli = lambda: isaret.ISARET
        d.m.kare = lambda t, bul: (asil(t, bul), k.gor(t, bul))
        ist, n = (0.0, 0.0), 0
        while not k.bitti and n < sn * 50:
            if n % 3 == 0:
                ist = k.adim({"hiz": d.v, "yol": d.hiz.yol, "yon": math.degrees(d.yon), "on": d.p.clearance("front") if engeller else None, "asistan": d.p._shown}, bm.time.t)
            d.adim(ist)
            n += 1
        return d, k

    def test_ornek_program(self):
        """Sağa dön, 3 saniye bekle, ışığı yak, bitir."""
        d, k = self.kos([(90, 1.6, -0.45, 0), (92, 2.4, 2.4, 90), (93, 2.4, 3.4, 90), (97, 2.4, 4.4, 90)])
        self.assertEqual(k.yapilanlar, [90, 92, 93, 97])
        self.assertEqual(k.bitti, ("Bitir komutunda durdu", True))
        self.assertAlmostEqual(math.degrees(d.yon), 90, delta=8)
        self.assertEqual(k.isik["on"], {"renk": "#ffffff"})
        self.assertLess(abs(d.v), 0.05)

    def test_kart_numaralari(self):
        """Her kartın görevi ayarda “kart”; başka işaretle çakışmaz; en çok sekiz kart."""
        self.assertEqual(len(kart.KART), kart.EN_COK)
        for no, (_, b) in kart.KART.items():
            self.assertEqual(isaret.VARSAYILAN["isaretler"][str(no)]["gorev"], "kart")
            self.assertEqual(blok.denetle({"bloklar": [b]})["bloklar"][0], b)

    def test_kart_yoksa_durur(self):
        d, k = self.kos([])
        self.assertEqual(k.bitti, ("3 metre boyunca kart görülmedi", False))
        self.assertLess(d.x, 3.6)

    def test_bir_kart_bir_kez(self):
        """Yavaş geçilen kart ikinci kez yapılmaz; aynı komuttan iki ayrı kart iki kez yapılır."""
        d, k = self.kos([(94, 1.4, 0.4, 0), (94, 2.6, 0.4, 0), (97, 3.6, 0.4, 0)])
        self.assertEqual(k.yapilanlar, [94, 94, 97])

    def test_baska_isaret_komut_degil(self):
        d, k = self.kos([(50, 1.5, 0.4, 0), (1, 2.0, -0.4, 0)])
        self.assertEqual(k.yapilanlar, [])

    def test_en_cok_sekiz(self):
        d, k = self.kos([(95, 1.2 + i * 0.9, 0.4, 0) for i in range(9)], sn=90)
        self.assertEqual(len(k.yapilanlar), 8)
        self.assertEqual(k.bitti, ("Sekiz kart tamamlandı", True))


if __name__ == "__main__":
    unittest.main()
