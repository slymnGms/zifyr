# -*- coding: utf-8 -*-
"""Direksiyon tutma sınırı, soğuk pil, saklama uyarısı. Saat elle ilerler; donanım yok."""
import copy
import unittest

import koruma
import koruma_pil as kp
from tests.ortak import Saat
from tests.test_koruma import pilot

A = koruma.AYAR


class AyarTesti(unittest.TestCase):
    def test_bozuk_ayar_reddedilir(self):
        for b, d in (("soguk", {"kademe": [[5, 0.3], [10, 0.2]]}), ("soguk", {"kademe": [[10, 0.2], [5, 0.3]]}), ("soguk", {"kademe": []}),
                     ("soguk", {"cokme_v": 7.4}), ("soguk", {"rampa": 0}), ("saklama", {"dolu_v": 3.7}), ("direksiyon", {"tut_sn": 0})):
            a = copy.deepcopy(A)
            a[b].update(d)
            with self.subTest(b=b, d=d), self.assertRaises(ValueError):
                kp.denetle(a)
        kp.denetle(A)


class DireksiyonTesti(unittest.TestCase):
    def setUp(self):
        self.d, self.t = kp.Direksiyon(A["direksiyon"]), 10.0

    def sur(self, sn, s, gaz=0.0, v=0.0):
        for _ in range(int(sn * 50)):
            self.t += 0.02
            x = self.d.uygula(self.t, s, gaz, v)
        return x

    def test_duran_aracta_uzun_tutma_birakilir(self):
        self.assertEqual(1.0, self.sur(2.9, 1.0))
        self.assertEqual(0.0, self.sur(1.0, 1.0))

    def test_kipirti_o_anda_tam_aciyi_verir(self):
        self.sur(5, 1.0)
        self.assertEqual(-1.0, self.d.uygula(self.t + 0.02, -1.0, 0.0, 0.0))
        self.sur(5, -1.0)
        self.assertEqual(-1.0, self.d.uygula(self.t + 0.02, -1.0, 0.3, 0.0), "gaz")
        self.sur(5, -1.0)
        self.assertEqual(-1.0, self.d.uygula(self.t + 0.02, -1.0, 0.0, 0.5), "hareket")

    def test_giderken_hic_karismaz(self):
        for s in (1.0, -1.0, 0.4):
            self.assertEqual(s, self.sur(30, s, 0.0, 1.0))
            self.assertEqual(s, self.sur(30, s, 0.3, 0.0))


class SogukTesti(unittest.TestCase):
    def setUp(self):
        self.s, self.t = kp.Soguk(A["soguk"]), 10.0

    def sur(self, sn, derece, volt=11.5, limit=0.55, duruyor=False):
        g = []
        for _ in range(int(sn * 50)):
            self.t += 0.02
            self.s.tik(self.t, derece, volt, limit, duruyor)
            g.append(self.s.sinir(limit))
        return g

    def test_kademeler(self):
        for derece, tavan, durum in ((20, 0.55, "iyi"), (14, 0.45, "soguk"), (9, 0.30, "soguk"), (4, 0.15, "isit"), (-8, 0.15, "isit")):
            self.setUp()
            self.assertAlmostEqual(tavan, self.sur(6, derece)[-1])
            self.assertEqual(durum, self.s.ozet()["durum"])

    def test_iniste_atlama_yok_ve_histerezis(self):
        g = self.sur(4, 4)
        self.assertTrue(all(0 <= a - b <= 0.2 * 0.02 + 1e-9 for a, b in zip([0.55] + g, g)))
        self.assertAlmostEqual(0.15, self.sur(5, 6.5)[-1], msg="5 + 2 °C'nin altında kademe değişmez")
        self.assertAlmostEqual(0.30, self.sur(5, 7.5)[-1])
        self.assertAlmostEqual(0.55, self.sur(9, 25)[-1])
        self.assertIsNone(self.s.tavan)

    def test_dururken_soguk_pil_beklemeden_sinirlanir(self):
        self.assertAlmostEqual(0.15, self.sur(0.02, 3, duruyor=True)[-1])

    def test_olculmeyen_sicaklik_uydurulmaz(self):
        self.assertEqual(0.55, self.sur(5, None)[-1])
        self.assertEqual(("yok", None), (self.s.ozet()["durum"], self.s.ozet()["c"]))

    def test_olcum_kesilince_son_kademe_kalir(self):
        self.sur(5, 8)
        self.assertAlmostEqual(0.30, self.sur(20, None)[-1])
        self.assertEqual("kopuk", self.s.ozet()["durum"])

    def test_yuksek_sinir_dusuk_modu_yukseltmez(self):
        self.assertEqual(0.15, self.sur(5, 14, limit=0.15)[-1])

    def test_gerilim_cokunce_hizla_kisilir_toparlaninca_yavas_acilir(self):
        self.s.rampa(self.t, 0.5)
        g = self.sur(0.3, 20, 8.8)
        self.assertLess(g[-1], 0.05)
        self.assertLess(self.sur(2, 20, 9.5)[-1], 0.05, "acil_v altında açılmaz")
        g = self.sur(2, 20, 11.0)
        self.assertAlmostEqual(0.2, g[-1], delta=0.06)
        self.assertEqual(0.55, self.sur(6, 20, 11.0)[-1])

    def test_kalkis_soguk_pilde_yavas_sicakta_ayni(self):
        self.sur(1, 20)
        self.assertEqual(0.5, self.s.rampa(self.t, 0.5))
        self.setUp()
        self.sur(1, 8)
        g = []
        for _ in range(50):
            self.t += 0.02
            g.append(self.s.rampa(self.t, 0.3))
        self.assertLessEqual(g[0], 0.11)
        self.assertTrue(all(b - a <= 0.4 * 0.02 + 1e-9 for a, b in zip(g, g[1:])))
        self.assertAlmostEqual(0.3, g[-1])
        self.assertEqual(0.05, self.s.rampa(self.t + 0.02, 0.05), "azaltma beklemez")


class YukTesti(unittest.TestCase):
    """Model: iç direnç soğukta büyür. Değerler (T): 3S, dolu değil, 60 A tam gaz."""

    def en_dusuk(self, koruma_var, r=0.075, ocv=11.4):
        s, t, en, v, gaz = kp.Soguk(A["soguk"]), 0.0, 99.0, ocv, 0.0
        for _ in range(400):
            t += 0.02
            s.tik(t, 3.0, v, 0.55, False) if koruma_var else None
            gaz = s.rampa(t, min(0.55, s.sinir(0.55))) if koruma_var else 0.55
            v = ocv - 100 * gaz * r
            en = min(en, v)
        return en

    def test_soguk_pilde_donanim_kesme_esigine_inilmez(self):
        self.assertLess(self.en_dusuk(False), 7.8, "koruma olmasa kesme aralığına iner (7,1–7,8 V)")
        self.assertGreater(self.en_dusuk(True), 8.5)


class PilotTesti(unittest.TestCase):
    def setUp(self):
        self.saat = Saat()
        self.p, self.k = pilot(self.saat)

    def yuru(self, sn, adim=None):
        for _ in range(int(sn * 50)):
            self.saat.t += 0.02
            if adim:
                adim()
            self.p.tick(0.02)
            self.k.tik(self.saat())

    def test_soguk_pil_gazi_keser_freni_kesmez(self):
        self.p.mode_i = 2
        self.k.sim_isi["pil"] = 3.0
        self.p.command("ws", 0.0, 0.0, False)
        self.yuru(1)
        self.yuru(3, lambda: self.p.command("ws", 1.0, 0.0, False))
        self.assertLessEqual(self.p.out_t, 0.151)
        self.assertGreater(self.p.out_t, 0.1)
        self.assertEqual("pil soğuk", self.k.kisan())
        self.p.v, self.p.esc_fwd = 2.0, True
        self.p.command("ws", -1.0, 0.0, False)
        self.p.apply()
        fren = self.p.out_t
        q, _ = pilot(Saat())
        q.mode_i, q.v, q.esc_fwd = 2, 2.0, True
        q.command("ws", 0.0, 0.0, False)
        q.command("ws", -1.0, 0.0, False)
        q.apply()
        self.assertLess(fren, -0.1)
        self.assertAlmostEqual(q.out_t, fren, msg="soğuk pil freni azaltmaz")

    def test_donusu_kesmez_dururken_birakir(self):
        self.p.command("ws", 0.0, 1.0, False)
        self.yuru(5, lambda: self.p.command("ws", 0.0, 1.0, False))
        self.assertAlmostEqual(0.0, self.p.out_s)
        self.p.command("ws", 0.0, -1.0, False)
        self.yuru(0.02)
        self.assertLess(self.p.out_s, -0.9)

    def kapat(self, v, **ek):
        self.p.power.state = "on"
        self.k.saklama.tik(self.p)
        self.p.battery.v, self.p.battery.state = v, ek.get("state", "ok")
        self.p.battery.cells = ek.get("cells")
        for s in ("shut", "off", "off"):
            self.p.power.state = s
            self.k.saklama.tik(self.p)
        return self.k.saklama.ozet()

    def test_saklama(self):
        self.assertEqual({"no": 1, "durum": "dolu", "hucre": 4.1}, self.kapat(12.3))
        self.assertIsNone(self.kapat(11.4)["durum"])
        self.assertEqual("bos", self.kapat(10.6)["durum"])
        self.assertEqual("bos", self.kapat(11.4, cells=[3.55, 3.9, 3.95])["durum"], "en zayıf hücre")
        self.assertIsNone(self.kapat(12.3, state="unknown")["durum"], "ölçüm yoksa söz yok")
        self.assertEqual(3, self.k.saklama.no)

    def test_acilista_kapali_arac_uyarmaz(self):
        s = kp.Saklama(A["saklama"])
        self.p.power.state, self.p.battery.v, self.p.battery.state = "off", 12.5, "ok"
        s.tik(self.p)
        self.assertEqual(0, s.no)


class TakvimTesti(unittest.TestCase):
    def test_ics(self):
        for ne in ("dolu", "bos"):
            m = kp.takvim(ne, 1798100000)
            self.assertTrue(m.startswith("BEGIN:VCALENDAR\r\n") and m.endswith("END:VCALENDAR\r\n"))
            self.assertTrue(all(len(x.encode()) <= 75 for x in m.split("\r\n")))
            self.assertIn("DTSTART:20261224T", m)
            self.assertIn("3\\,8", m.replace("\r\n ", ""))


if __name__ == "__main__":
    unittest.main()
