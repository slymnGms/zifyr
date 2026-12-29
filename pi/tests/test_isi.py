# -*- coding: utf-8 -*-
"""Motor ve ESC sıcaklığı uçtan uca: sahte ölçüm yongası → gerçek C++ kart çekirdeği (bolge/src/isi.h, anakart.h) → köprü baytları →
EspBridge → Koruma → Pilot → kartın gaz darbesi. Donanım gerekmez; hiçbir sıcaklık gerçek araçta ölçülmedi."""
import math
import os
import re
import unittest

import koruma
from tests import test_kopru as tk
from tests.ortak import BOLGE

bm = tk.bm
KOPUK, KISA = 26400, 0                                       # NTC ucu 3,3 V'ta / toprakta


def ham(c):
    """°C → ADS1115 ham değeri (10 kΩ B3950 toprağa, 10 kΩ yukarı, 3,3 V = 26400)."""
    r = math.exp(3950 * (1 / (c + 273.15) - 1 / 298.15))
    return round(26400 * r / (1 + r))


@unittest.skipUnless(tk.CXX, "C++ derleyicisi yok")
class Zincir(unittest.TestCase):
    setUpClass, tearDownClass = classmethod(tk.Kopru.setUpClass.__func__), classmethod(tk.Kopru.tearDownClass.__func__)
    kur, ilerle, guc_karti, denetim = tk.Kopru.kur, tk.Kopru.ilerle, tk.Kopru.guc_karti, tk.Kopru.denetim

    def sensor(self, motor, esc, var=1, donuk=0):
        self.kart.cmd(f"I {var} {motor} {esc} {donuk}")

    def basla(self, motor=25, esc=25, takili=("motor", "esc")):
        self.kur()
        self.cfg["koruma"] = {**(self.cfg.get("koruma") or {}), "isi": {k: {"takili": k in takili} for k in ("motor", "esc")}}
        nav = bm.BridgeNav(self.cfg, self.b)
        self.p = bm.Pilot(self.cfg, bm.CarDrive(self.b, self.cfg), self.link, bm.ParkArray(self.cfg, sim=True), bm.Battery(self.b, self.cfg, False),
                          bm.Turbine(self.cfg, enabled=False), nav)
        self.p.armed_at, self.p.assist = 0.0, False
        self.k = koruma.Koruma(self.p, self.cfg, sim=False, kapat=lambda: True, saat=self.saat)
        self.k.bag._sinyal = lambda: None
        self.guc_karti(acik=True)
        self.kart.cmd("G 1 1 400 9120 15200 15200 18240 13200")      # pil 11,4 V, 25 °C
        self.sensor(ham(motor), ham(esc))
        self.b.esc_ac = True
        self.sur(3.5, 0.0)                                           # ESC açılışı: kart en az 3 sn boş gaz ister (escac.h)
        self.sur(1.0, 1.0)
        self.tam = self.darbe()
        self.assertGreater(self.tam, 50)

    def sur(self, sn, t):
        for _ in range(int(round(sn / 0.02))):
            self.p.command("pad", t, 0.0, False)
            self.k.tik()
            self.ilerle(0.02)

    def darbe(self):
        """Kartın ürettiği gaz darbesinin nötrden farkı (µs): zincirin son halkası."""
        return self.kart.s[3] - 1500

    def isi(self, ad):
        return self.k.ozet()["isi"][ad]

    def test_oda_sicakliginda_guc_tam(self):
        self.basla()
        self.assertAlmostEqual(self.b.motor_isi("motor"), 25, delta=0.2)
        self.assertEqual((self.isi("motor"), self.isi("esc")), ({"durum": "iyi", "c": 25, "guc": 100},) * 2)

    def test_isinma_once_kisar_sonra_keser(self):
        """Motor 80 → 95 °C, ESC 70 → 85 °C: ortada güç yarı, sınırda sıfır; soğuyunca basılı gazla fırlamaz."""
        for ad, kis, dur, ac in (("motor", 80, 95, 75), ("esc", 70, 85, 65)):
            with self.subTest(ad):
                self.basla()
                ver = lambda c: self.sensor(*(ham(c if a == ad else 25) for a in ("motor", "esc")))     # noqa: B023,E731
                ver(kis - 2)
                self.sur(5, 1.0)
                self.assertEqual(self.darbe(), self.tam)
                ver((kis + dur) / 2)
                self.sur(6, 1.0)
                self.assertEqual(self.isi(ad)["durum"], "kisik")
                self.assertTrue(0 < self.darbe() < self.tam, self.darbe())
                self.assertAlmostEqual(self.isi(ad)["guc"], 50, delta=3)
                ver(dur + 2)
                self.sur(6, 1.0)
                self.assertEqual((self.isi(ad)["durum"], self.darbe()), ("durdu", 0))
                ver(ac + 2)
                self.sur(6, 1.0)
                self.assertEqual(self.darbe(), 0)              # açılma sınırına inmedi
                ver(ac - 5)
                self.sur(12, 1.0)
                self.assertEqual(self.darbe(), 0)              # soğudu ama gaz basılı: önce bırakılmalı
                self.sur(0.2, 0.0)
                self.sur(1.0, 1.0)
                self.assertGreater(self.darbe(), 0.9 * self.tam)

    def bozuk(self, motor, esc, **k):
        """Sürerken bozulan sensör: 'soğuk' sayılmaz, güç %30'a iner; öbür sensör ölçmeye devam eder."""
        self.basla(motor=60, esc=50)
        self.sensor(motor, esc, **k)
        self.sur(6, 1.0)
        self.assertTrue(0 < self.darbe() < 0.5 * self.tam, self.darbe())

    def test_kopma(self):
        self.bozuk(KOPUK, ham(50))
        self.assertEqual(self.isi("motor"), {"durum": "kopuk", "c": None, "guc": 30})
        self.assertEqual((self.isi("esc")["durum"], self.isi("esc")["c"]), ("iyi", 50))

    def test_kisa_devre(self):
        self.bozuk(ham(60), KISA)
        self.assertEqual(self.isi("esc"), {"durum": "kopuk", "c": None, "guc": 30})
        self.assertEqual((self.isi("motor")["durum"], self.isi("motor")["c"]), ("iyi", 60))

    def test_eski_veri_yonga_sustu(self):
        self.bozuk(0, 0, var=0)
        self.assertEqual([self.isi(a)["durum"] for a in ("motor", "esc")], ["kopuk"] * 2)
        self.assertIsNotNone(self.b.batt_temp())             # güç paketi sürüyor: yalnız bu iki ölçüm düştü

    def test_eski_veri_yonga_dondu(self):
        self.bozuk(ham(60), ham(50), donuk=1)
        self.assertEqual([self.isi(a)["durum"] for a in ("motor", "esc")], ["kopuk"] * 2)

    def test_eski_veri_kart_sustu(self):
        """Paket kesilirse (kart → Pi) 1 sn'den eski ölçüm okunmaz."""
        self.basla(motor=60)
        self.saat.t += 1.1
        self.assertIsNone(self.b.motor_isi("motor"))

    def test_sicakken_bozulan_sensor_gucu_acmaz(self):
        for ad, m in (("kopuk", KOPUK), ("kısa", KISA)):
            with self.subTest(ad):
                self.basla()
                self.sensor(ham(98), ham(25))
                self.sur(6, 1.0)
                self.assertEqual(self.darbe(), 0)
                self.sensor(m, ham(25))
                self.sur(20, 1.0)
                self.sur(0.2, 0.0)
                self.sur(2, 1.0)
                self.assertEqual((self.isi("motor")["durum"], self.darbe()), ("durdu", 0))

    def test_duzelen_sensor_gucu_geri_verir(self):
        self.bozuk(KOPUK, ham(50))
        self.sensor(ham(60), ham(50))
        self.sur(12, 1.0)
        self.assertGreater(self.darbe(), 0.95 * self.tam)

    def test_acilista_hic_gelmeyen_sensor(self):
        """takili true ama modül yok (ya da eski kart yazılımı): güç %30'da kalır."""
        self.basla()
        tam = self.tam
        self.kur()
        self.basla(takili=())
        self.k.isi["motor"].c["takili"] = True
        self.sensor(0, 0, var=0)
        self.sur(8, 1.0)
        self.assertEqual(self.isi("motor")["durum"], "kopuk")
        self.assertLess(self.darbe(), 0.5 * tam)

    def test_takili_degilken_guc_kisilmaz(self):
        """Varsayılan ayar değişmedi: takili false iken ölçüm gelse de karışmaz, 'yok' der."""
        self.basla(takili=())
        self.sensor(ham(120), ham(120))
        self.sur(6, 1.0)
        self.assertEqual((self.isi("motor")["durum"], self.darbe()), ("yok", self.tam))

    def test_fren_kisilmaz(self):
        self.basla()
        self.sensor(ham(99), ham(99))
        self.sur(6, 1.0)
        self.assertEqual(self.k.sinir(0.5), 0.0)
        self.p.v, self.p.esc_fwd = 2.0, True
        self.p.command("pad", -1.0, 0.0, False)
        self.assertLess(self.p.out_t, -0.1)

    def test_guc_karti_olmadan_da_olcer(self):
        """İlk deneme kurulumu: yalnız bu modül takılı. Pil 'ölçülmüyor' kalır, uydurulmaz."""
        self.kur()
        self.kart.cmd("G 0 0 0 0 0 0 0 0")
        self.sensor(ham(40), ham(30))
        self.ilerle(1.0)
        self.assertAlmostEqual(self.b.motor_isi("motor"), 40, delta=0.3)
        self.assertEqual((self.b.cells(), self.b.batt_temp()), (None, None))
        with self.assertRaises(OSError):
            self.b.volts()

    def test_denetim_satirlari(self):
        self.kur()
        self.guc_karti()
        self.sensor(ham(40), KOPUK)
        self.cfg["koruma"] = {**(self.cfg.get("koruma") or {}), "isi": {"esc": {"takili": True}}}
        m = self.denetim(False, "absent")
        self.assertIn("Motor sıcaklığı 40 °C ölçülüyor ama ayarı kapalı", m)
        self.assertIn("✗ Motor sürücüsü sıcaklığı okunmuyor", m)

    def test_sabitler_iki_dilde_ayni(self):
        with open(os.path.join(BOLGE, "src", "isi.h"), encoding="utf-8") as f:
            yok = int(re.search(r"ISI_YOK = (0x\w+)", f.read()).group(1), 16)
        self.assertIsNone(bm.ntc_c(yok / 26400))


if __name__ == "__main__":
    unittest.main()
