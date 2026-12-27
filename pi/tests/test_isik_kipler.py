# -*- coding: utf-8 -*-
"""Takip ve çizgi takibi sürerken "kendi gidiyor" ışığı (isik_merkez.py): gerçek Pilot ve tanıma, benzetim kamerası."""
import unittest

try:
    import cv2  # noqa: F401
except ImportError:
    raise unittest.SkipTest("OpenCV yok")

import isik_merkez
from tests.test_cizgi import Dunya, duz
from tests.test_takip import Kisi


class Kipler(unittest.TestCase):
    def bak(self, d):
        d.p.isik_merkez.adim(d.t0)
        return d.p.isik_merkez.kendi_acik

    def kur(self):
        d = Dunya()
        self.addCleanup(d.kapat)
        d.p.isik_merkez = isik_merkez.IsikMerkez(d.p, d.cfg, sim=True)
        self.assertFalse(self.bak(d))
        return d

    def kapanis(self, d):
        self.assertTrue(self.bak(d))
        d.p.locked = True                                    # STOP
        self.assertFalse(self.bak(d))

    def test_takip(self):
        d = self.kur()
        Kisi(d)
        self.assertTrue(d.takip_ac()["tamam"])
        self.kapanis(d)

    def test_cizgi(self):
        d = self.kur()
        d.zemin = duz()
        self.assertTrue(d.ac("cizgi")["tamam"])
        self.kapanis(d)


if __name__ == "__main__":
    unittest.main()
