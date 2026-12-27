# -*- coding: utf-8 -*-
"""Pil karnesi: bilinen iç dirençli sahte pil, gerçek Battery sınıfı. Az ya da tutarsız ölçümde sayı verilmez.
Çalıştır:  python3 -m unittest tests.test_pil_saglik"""
import json
import random
import tempfile
import types
import unittest
from pathlib import Path

from tests.ortak import ayar

bm, _ = ayar()
import pil_saglik as ps                                      # noqa: E402


class Ina:
    """3 hücreli pil: OCV doluluktan (Battery.CURVE), V = OCV − A × R."""

    def __init__(self, r=0.040, mah=5000):
        self.r, self.mah, self.har, self.a, self.gurultu, self.rnd = r, mah, 0.0, 0.8, 0.004, random.Random(5)
        self.c, self.h = 25.0, [0.0, 0.0, 0.0]
        self.koptu = False

    def ocv(self):
        y = max(0.0, 100 - 100 * self.har / self.mah)
        for (v0, p0), (v1, p1) in zip(bm.Battery.CURVE, bm.Battery.CURVE[1:]):
            if p0 <= y <= p1:
                return v0 + (v1 - v0) * (y - p0) / (p1 - p0)

    def volts(self):
        if self.koptu:
            raise OSError("ina")
        return 3 * self.ocv() - self.a * self.r + self.rnd.gauss(0, self.gurultu)

    def amps(self):
        return self.a

    def cells(self):
        return [self.ocv() - self.a * self.r / 3 + x for x in self.h]

    def batt_temp(self):
        return self.c


class Pil(unittest.TestCase):
    def setUp(self):
        self.k = tempfile.TemporaryDirectory()
        self.addCleanup(self.k.cleanup)
        _, self.cfg = ayar()
        self.cfg["battery_cells"], self.cfg["battery_mah"] = 3, 5000
        self.saat = 1798205400
        self.t = 100.0
        self.ina = Ina()
        self.s = self.ac()
        self.takili()

    def ac(self):
        s = ps.PilSaglik(Path(self.k.name), bm.cell_percent, 3, 5000, lambda: self.saat)
        self.addCleanup(s.kayit.kapat)
        return s

    def takili(self):
        b = bm.Battery(self.ina, self.cfg, False)
        b._t0 = b._t_prev = self.t
        self.p = types.SimpleNamespace(battery=b, out_t=0.0)

    def sur(self, sn, a=None):
        """a: sabit akım; None: gaz verip bırakan sürüş."""
        for i in range(round(sn * 10)):
            self.t += 0.1
            self.ina.a = a if a is not None else (0.8, 12.0, 22.0, 6.0)[(i // 12) % 4]
            self.p.out_t = 0.0 if self.ina.a < 1.5 else 0.4
            self.ina.har += max(0.0, self.ina.a) * 0.1 / 3.6
            self.p.battery.update(self.t)
            self.s.adim(self.t, self.p)

    def surus(self, n=1, sn=60):
        for _ in range(n):
            self.sur(sn)
            self.saat += 86400
            self.s.surus_bitti()

    def test_ic_direnc_bulunur_ucuncu_surusten_once_sayi_yok(self):
        self.surus(2)
        self.assertIsNone(self.s.karne()["direnc"])
        self.assertEqual(self.s.karne()["surus"], 2)
        self.surus()
        d = self.s.karne()["direnc"]
        self.assertAlmostEqual(d["r"], 40.0, delta=2.0)
        self.assertGreaterEqual(d["bel"], 1.0)
        json.dumps(self.s.karne())

    def test_benzetim_pili(self):
        self.p.battery.sim = True
        for i in range(600):
            self.t += 0.1
            self.p.battery.load = self.p.out_t = (0.0, 0.8, 0.5, 1.0)[(i // 12) % 4]
            self.p.battery.update(self.t)
            self.s.adim(self.t, self.p)
        r, iyi = ps.direnc(self.s.r)
        self.assertTrue(iyi)
        self.assertAlmostEqual(1000 * r, 18.0, delta=0.5)

    def test_az_ya_da_dagimik_olcum_sayilmaz(self):
        self.sur(5)
        self.assertFalse(self.s.surus_bitti())
        self.ina.gurultu = 0.8
        self.sur(60)
        self.assertFalse(self.s.surus_bitti())
        self.assertEqual(self.s.karne()["surus"], 0)
        self.assertIsNone(self.s.karne()["direnc"])

    def test_duz_akim_bos_pil_ve_sarj_sayilmaz(self):
        self.sur(30, a=8.0)
        self.assertEqual(len(self.s.r), 0)
        self.ina.har = 0.9 * self.ina.mah
        self.takili()
        self.sur(30)
        self.assertEqual(len(self.s.r), 0)
        self.ina.har = 1000
        self.takili()
        for a in (-2.0, 8.0) * 10:
            self.sur(0.5, a=a)
        self.assertEqual(len(self.s.r), 0)

    def test_olcum_kesilince_sicrama_uydurulmaz(self):
        self.sur(3, a=0.8)
        self.ina.koptu = True
        self.sur(0.3, a=0.8)
        self.ina.koptu, n = False, len(self.s.r)
        self.sur(0.3, a=20.0)
        self.assertEqual(len(self.s.r), n)

    def test_egilim(self):
        self.surus(5)
        self.assertEqual(self.s.karne()["egilim"], {"durum": "az", "kalan": 1})
        self.surus()
        self.assertEqual(self.s.karne()["egilim"]["durum"], "sabit")
        self.ina.r = 0.056
        self.ina.har = 0
        self.takili()
        self.surus(3)
        e = self.s.karne()["egilim"]
        self.assertEqual(e["durum"], "artiyor")
        self.assertAlmostEqual(e["oran"], 40, delta=6)
        self.ina.r, self.ina.har = 0.070, 0
        self.takili()
        self.surus(3)
        self.assertEqual(self.s.karne()["egilim"]["durum"], "cok")

    def test_soguk_surus_yaslanma_sayilmaz(self):
        self.surus(4)
        self.ina.c, self.ina.r, self.ina.har = 5.0, 0.065, 0
        self.takili()
        self.surus(3)
        self.assertEqual(self.s.karne()["egilim"], {"durum": "sicaklik"})

    def test_kapasite_iki_olcumden_sonra(self):
        self.ina.mah = 4000                                  # yazan 5000, gerçekte 4000
        for i in range(2):
            self.ina.har = 0
            self.takili()
            self.sur(40, a=0.8)
            self.sur(620, a=14.0)                            # ≈ 2400 mAh
            self.sur(40, a=0.8)
            self.assertTrue(self.s.surus_bitti())
            self.s._sifirla()
            if not i:
                self.assertIsNone(self.s.karne()["kapasite"])
        k = self.s.karne()["kapasite"]
        self.assertAlmostEqual(k["mah"], 4000, delta=500)

    def test_arac_kapanip_acilinca_ayni_pilin_dolulugu_surer(self):
        self.sur(40, a=0.8)
        self.sur(300, a=14.0)
        self.s.surus_bitti()
        self.assertIsNotNone(self.s.dolu)
        self.sur(320, a=14.0)
        self.sur(40, a=0.8)
        self.assertIsNotNone(self.s.kap_mah)

    def test_hucre_farki_yalniz_dinlenmede(self):
        self.ina.h = [0.0, 0.0, -0.05]
        self.surus()
        self.assertIsNone(self.s.karne()["fark"])
        self.sur(40, a=0.8)
        self.assertAlmostEqual(self.s.karne()["fark"], 50, delta=2)

    def test_piller_ayri_tutulur(self):
        self.surus(3)
        self.assertIsNone(self.s.yeni())
        self.assertEqual((self.s.karne()["no"], self.s.karne()["surus"]), (2, 0))
        self.assertIsNone(self.s.yeni())                     # boş pil varken yenisi açılmaz
        self.assertEqual(len(self.s.d["piller"]), 2)
        self.assertIsNone(self.s.sec(1))
        self.assertEqual(self.s.karne()["surus"], 3)
        for x in (9, None, "1", True, [1]):
            self.assertIsNotNone(self.s.sec(x))
            self.assertIsNotNone(self.s.sil(x))
        self.assertIsNone(self.s.sil(1))
        self.assertEqual(self.s.karne()["no"], 2)
        self.assertIsNone(self.s.sil(2))
        self.assertEqual(len(self.s.karne()["piller"]), 1)

    def test_en_cok_on_pil(self):
        for _ in range(9):
            self.s.pil["surus"].append({"saat": None, "r": 40.0, "n": 20, "fark": None, "c": None})
            self.assertIsNone(self.s.yeni())
        self.s.pil["surus"].append({"saat": None, "r": 40.0, "n": 20, "fark": None, "c": None})
        self.assertIn("En çok 10", self.s.yeni())

    def test_kalici_ve_bozuk_dosya(self):
        self.surus(3)
        self.s.kayit.kapat()
        self.assertEqual(self.ac().karne()["surus"], 3)
        for y in Path(self.k.name).glob("pil_saglik.*.json"):
            y.write_text('{"veri": 5}')
        s = self.ac()
        self.assertEqual((s.karne()["surus"], s.karne()["kayit"]), (0, "bozuk"))

    def test_koruma_degerleri_degismez(self):
        once = json.dumps(self.cfg, sort_keys=True, default=str)
        self.surus(6)
        self.assertEqual(json.dumps(self.cfg, sort_keys=True, default=str), once)


if __name__ == "__main__":
    unittest.main()
