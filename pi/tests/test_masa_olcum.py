# -*- coding: utf-8 -*-
"""tools/masa_olcum.py: darbe hesabı ve yük ölçümü (donanımsız)."""
import importlib.util
import os
import unittest

from tests.ortak import PI, ayar, zifyr

bm = zifyr()
spec = importlib.util.spec_from_file_location("masa_olcum", os.path.join(PI, "tools", "masa_olcum.py"))
mo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mo)
MS = 1_000_000


def kart(komutlar, isleme_ms, son_ms):
    """50 Hz darbe üreten kart: her darbe, başlangıcından isleme_ms önce gelmiş son komutu taşır."""
    kenar = []
    for t in range(0, son_ms * MS, 20 * MS):
        us = next((u for k, u in reversed(komutlar) if k + isleme_ms * MS <= t), 1500)
        kenar += [(t, 1), (t + us * 1000, 0)]
    return kenar


class Gecikme(unittest.TestCase):
    def test_isleme_ve_toplam_ayrilir(self):
        for isleme in (3, 7):
            komut = [((100 + 67 * i) * MS, 1600 if i % 2 == 0 else 1400) for i in range(40)]
            toplam, kacan, kayip = mo.gecikme_hesap(komut, mo.darbeler(kart(komut, isleme, 3000)))
            self.assertEqual((len(toplam), kayip), (40, 0))
            self.assertLessEqual(max(toplam), 20 + isleme)
            self.assertTrue(isleme - 1 <= max(kacan) <= isleme, max(kacan))

    def test_kayip_komut(self):
        self.assertEqual(mo.gecikme_hesap([(MS, 1600)], [(20 * MS, 1500.0)])[2], 1)

    def test_yarim_darbe_sayilmaz(self):
        self.assertEqual(mo.darbeler([(5, 0), (1000, 1), (1_501_000, 0), (2_000_000, 1)]), [(1000, 1500.0)])


class YukOlcumu(unittest.TestCase):
    def test_iki_kartli_masa(self):
        """Ön kart yok, orta bölge USB'de kalır: hatta yalnız arka kartın pikselleri var."""
        _, cfg = ayar(False)
        harita = bm.ZoneMap(bm.CAN_SEGMENTS, 288)
        bus = bm.LoopBus([z for z in bm.LoopBus.with_zones(harita).zones if z.zone != "F"])
        bus.wire = bm.EspBridge.wire
        link = bm.ZoneLink(cfg, [len(c) for c in bm.led_layout(cfg["leds"]["counts"])], bus=bus)
        try:
            y = mo.yuk_olc(bm, link, 1.5)
        finally:
            link.close()
        self.assertGreater(y["fps"], 20)
        self.assertTrue(0.2 < y["yuk"] < 0.45, y)
        self.assertEqual(set(y["bozuk"]), {"M", "R"})
        self.assertFalse(any(y["bozuk"].values()))


if __name__ == "__main__":
    unittest.main()
