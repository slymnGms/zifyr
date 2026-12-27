# -*- coding: utf-8 -*-
"""Kalan pil süresi ve uyarı kademesi: yumuşatma, histerezis, veri yokken susma, gerilim korumasına bağlılık."""
import math
import types
import unittest

from pil_sure import PilSure
from tests.ortak import ayar, zifyr

bm = zifyr()


class Pil(unittest.TestCase):
    def setUp(self):
        self.cfg = ayar()[1]
        self.p = PilSure(self.cfg, bm.cell_percent)
        self.b = types.SimpleNamespace(v=None, a=None, pct=None, cells=None, state="unknown", _t_prev=0.0)
        self.t = 100.0

    def hucre(self, yuzde):
        return next(3.3 + i / 1000 for i in range(901) if bm.cell_percent(3.3 + i / 1000) >= yuzde)

    def ver(self, sn, yuzde, a, state="ok", dalga=0.0, yeni=True, hareket=True):
        out = []
        for i in range(int(sn * 4)):
            self.t += 0.25
            x = None if a is None else a * (1 + dalga * math.sin(i))
            h = self.hucre(yuzde) - (x or 0) * 0.02 / 3 if yuzde is not None else None
            if yeni:
                self.b._t_prev = self.t
                self.b.v, self.b.a, self.b.state = (None if h is None else h * 3), x, state
                self.b.pct = None if h is None else round(bm.cell_percent(h))
            self.p.adim(self.t, self.b, hareket)
            out.append(self.p.ozet())
        return out

    def test_veri_yoksa_tahmin_yok(self):
        self.assertEqual(self.p.ozet(), {"minLeft": None, "kademe": None})
        self.assertEqual(self.ver(30, None, None)[-1], {"minLeft": None, "kademe": None})

    def test_akim_yoksa_sure_yok_yuzde_uyarir(self):
        self.assertEqual(self.ver(30, 60, None)[-1], {"minLeft": None, "kademe": "normal"})
        self.assertEqual(self.ver(120, 15, None)[-1], {"minLeft": None, "kademe": "don"})

    def test_ilk_saniyelerde_tahmin_yok_sonra_dogru(self):
        o = self.ver(60, 60, 10.0)
        self.assertTrue(all(x["minLeft"] is None for x in o[:70]))
        self.assertAlmostEqual(o[-1]["minLeft"], 0.55 * 5000 / 1000 / 10 * 60, delta=2)

    def test_park_halinde_sure_sismez(self):
        self.assertTrue(all(x["minLeft"] is None for x in self.ver(60, 60, 0.9, hareket=False)))      # hiç sürülmedi
        dk = self.ver(60, 60, 10.0)[-1]["minLeft"]
        self.assertAlmostEqual(self.ver(300, 60, 0.9, hareket=False)[-1]["minLeft"], dk, delta=4)

    def test_olcum_kesilince_silinir(self):
        self.ver(60, 60, 10.0)
        o = self.ver(5, 60, 10.0, yeni=False)
        self.assertEqual(o[-1], {"minLeft": None, "kademe": None})

    def test_dalgali_akimda_titremez(self):
        dk = [x["minLeft"] for x in self.ver(180, 60, 8.0, dalga=0.9)[-240:]]
        self.assertLessEqual(max(dk) - min(dk), 3)

    def test_kademeler_tek_yonde_ilerler(self):
        o = [x["kademe"] for y in range(60, 3, -1) for x in self.ver(6, y, 8.0, dalga=0.8)]
        gecis = [a for a, b in zip(o, [None] + o) if a != b]
        self.assertEqual(gecis, ["normal", "don", "dur"])

    def test_esikte_gidip_gelme_titretmez(self):
        self.ver(120, 26, 2.0)
        o = [x["kademe"] for i in range(20) for x in self.ver(8, 24 if i % 2 else 27, 2.0)]
        self.assertLessEqual(sum(a != b for a, b in zip(o, o[1:])), 1)

    def test_gerilim_korumasi_beklemez(self):
        self.assertEqual(self.ver(30, 60, 5.0)[-1]["kademe"], "normal")
        self.assertEqual(self.ver(0.25, 60, 5.0, state="cutoff")[-1]["kademe"], "dur")
        self.assertIn(self.p.ozet()["minLeft"], (0, None))
        self.assertEqual(self.ver(5, 60, 5.0)[-1]["kademe"], "dur")      # hemen geri dönmez
        self.assertEqual(self.ver(60, 60, 5.0)[-1]["kademe"], "normal")
        self.assertEqual(self.ver(6, 60, 5.0, state="low")[-1]["kademe"], "don")

    def test_sarjda_uyari_yok(self):
        self.ver(30, 8, 5.0)
        self.assertEqual(self.ver(1, 8, -2.0)[-1], {"minLeft": None, "kademe": "normal"})

    def test_esikler_ayardan(self):
        self.cfg["pil_sure"] = {"don_yuzde": 70}
        self.p = PilSure(self.cfg, bm.cell_percent)
        self.assertEqual(self.ver(10, 60, 1.0)[-1]["kademe"], "don")

    def test_koruma_esikleri_degismedi(self):
        self.assertEqual((self.cfg["low_cell_v"], self.cfg["cutoff_cell_v"]), (3.5, 3.3))


if __name__ == "__main__":
    unittest.main()
