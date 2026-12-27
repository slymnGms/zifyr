# -*- coding: utf-8 -*-
"""Sürüş özeti: START'tan başlar, ölçülmeyeni uydurmaz, hatası sürüşü durdurmaz. Donanım gerekmez.
Çalıştır:  python3 -m unittest tests.test_surus_ozet"""
import json
import logging
import time
import types
import unittest

import olaylar
import surus_ozet as so
from tests.ortak import ayar


def arac(**k):
    y = {"yolKm": 0.0164, "yolSn": 20}
    p = types.SimpleNamespace(v=0.0, speed_src="hall", power=types.SimpleNamespace(state="on"), charge=None, cfg={"battery_mah": 5000}, kayit=None,
                              battery=types.SimpleNamespace(a=2.0, mah=100.0, pct=80),
                              bakim=types.SimpleNamespace(kullanim=types.SimpleNamespace(d={"yolculuk": {"m": 16.4}}, ozet=lambda: y)))
    for a, b in k.items():
        setattr(p, a, b)
    p.y = y
    return p


class Ozet(unittest.TestCase):
    def setUp(self):
        self.s, self.p, self.t = so.SurusOzet(), arac(), 100.0

    def sur(self, sn, **k):
        for a, b in k.items():
            setattr(self.p, a, b)
        for _ in range(round(sn * 50)):
            self.t += 0.02
            self.s.adim(self.t, self.p)

    def test_yol_ve_sure_sayactan(self):
        self.sur(1)
        o = self.s.ozet(self.p)
        self.assertAlmostEqual(o["km"], 0.0164)
        self.assertEqual(o["sn"], 20)
        self.p.y["yolKm"] = None                              # teker sensörü yok: yol yazılmaz
        self.assertIsNone(self.s.ozet(self.p)["km"])
        json.dumps(o)

    def test_en_yuksek_hiz_tek_darbeye_kanmaz(self):
        self.sur(1, v=2.0)
        self.sur(0.02, v=30.0)
        self.sur(1, v=-1.0)
        self.assertEqual(self.s.ozet(self.p)["hiz"], 2.0)
        self.sur(0.5, v=-3.0)
        self.assertEqual((self.s.ozet(self.p)["hiz"], self.s.ozet(self.p)["tahmin"]), (3.0, False))
        self.sur(0.5, v=4.0, speed_src="model")
        self.assertTrue(self.s.ozet(self.p)["tahmin"])
        self.sur(0.5, v=float("nan"))
        self.assertEqual(self.s.ozet(self.p)["hiz"], 4.0)

    def test_pil(self):
        self.sur(0.1)
        self.p.battery.mah = 150.0
        self.sur(0.1)
        o = self.s.ozet(self.p)
        self.assertEqual((o["mah"], o["yuzde"]), (50, 1.0))

    def test_pil_akimsiz(self):
        self.p.battery.a = None
        self.sur(0.1)
        self.p.battery.pct = 77
        self.sur(0.1)
        o = self.s.ozet(self.p)
        self.assertEqual((o["mah"], o["yuzde"]), (None, 3))
        self.sur(0.1, charge={"plugged": True})               # şarj olduysa fark harcanan değildir
        self.assertIsNone(self.s.ozet(self.p)["yuzde"])

    def test_pil_olculmuyor(self):
        self.p.battery.a = self.p.battery.pct = None
        self.sur(0.1)
        self.assertIsNone(self.s.ozet(self.p)["yuzde"])

    def test_start_sifirlar_kapat_korur(self):
        self.sur(1, v=2.0)
        self.s.olay(self.t, {"ad": "Çarpma", "metin": "3,1 g"})
        no = self.s.ozet(self.p)["no"]
        self.p.power.state = "off"
        self.sur(1, v=0.0)
        o = self.s.ozet(self.p)
        self.assertEqual((o["no"], o["hiz"], o["olaySayi"]), (no, 2.0, 1))
        self.p.power.state = "waking"
        self.sur(0.1)
        o = self.s.ozet(self.p)
        self.assertNotEqual(o["no"], no)
        self.assertEqual((o["hiz"], o["olaySayi"], o["olay"]), (0.0, 0, []))

    def test_olay_listesi_sinirli(self):
        self.sur(0.02)
        for i in range(30):
            self.s.olay(self.t + i, {"ad": "Yeni hata kodu", "kod": f"C-{i:03d}"})
        o = self.s.ozet(self.p)
        self.assertEqual((o["olaySayi"], len(o["olay"]), o["olay"][-1]["kod"], o["olay"][-1]["sn"]), (30, so.EN_COK_OLAY, "C-029", 29))

    def test_hata_surusu_durdurmaz(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        self.p.battery = None
        self.sur(0.1)
        self.assertEqual(self.s.ozet(self.p)["hiz"], 0.0)

    def test_kara_kutu_kapaliyken_olay_yolu(self):
        yol = olaylar.OlayYolu()
        s = so.kur(self.p, yol)
        self.assertIs(self.p.surus, s)
        for ad, evre in (("carpma", "an"), ("patinaj", "an"), ("devrilme", "basladi"), ("devrilme", "bitti")):
            s.yoldan({"ad": ad, "evre": evre, "t": 100.0})
        self.assertEqual([e["ad"] for e in s.olaylar], ["Çarpma", "Devrilme"])


class Pilotta(unittest.TestCase):
    def test_telemetri(self):
        bm, cfg = ayar(False)
        hw = bm.Hardware(cfg, True)
        self.addCleanup(hw.close)
        p = bm.Pilot(cfg, hw.drive, hw.lights, hw.sonar, hw.battery, bm.Turbine(cfg, False), hw.esp)
        self.assertIsNone(p.telemetry()["surusOzet"])         # takılmadıysa sürüş eskisi gibi
        p.surus = so.SurusOzet()
        for _ in range(5):
            p.surus.adim(time.monotonic(), p)
        self.assertFalse(p.surus._hata)
        json.dumps(p.telemetry()["surusOzet"])


if __name__ == "__main__":
    unittest.main()
