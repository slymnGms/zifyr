# -*- coding: utf-8 -*-
"""Bölümler, kalkış ışığı ve işaret avı gerçek Pilot ve gerçek tanımayla (yapay kamera). Araçta denenmedi."""
import math
import unittest

try:
    import cv2  # noqa: F401
except ImportError:
    raise unittest.SkipTest("OpenCV yok")

from tests.isaret_ortak import Dunya, S
import tur
from tests import test_tur as TT
from tests.tur_ortak import BolumluPist


class Bolum(unittest.TestCase):
    def test_es_yol_toplami_tur_suresi(self):
        p = BolumluPist(self, "yol")
        p.sur(TT.UZUN * 2 + TT.CIZGI, lambda t: 2.5 + 0.8 * math.sin(t))
        o = p.E.ozet()
        self.assertEqual(len(p.T.turlar), 2)
        for ms, b in zip(p.T.turlar, p.E.sureler()):
            self.assertAlmostEqual(sum(b) * 1000, ms, delta=2)
        self.assertLessEqual(o["olasi"], min(p.T.turlar) + 2)
        self.assertEqual(o["olasi"], sum(o["en_iyi"]) if abs(o["olasi"] - sum(o["en_iyi"])) > 2 else o["olasi"])
        s = [x for x in p.satirlar() if x["olay"] == "bolum"]
        self.assertEqual([len(x["sure_ms"]) for x in s], [3, 3])

    def test_levhayla(self):
        p = BolumluPist(self, "isaret")
        p.sur(TT.UZUN * 2 + TT.CIZGI, lambda t: 2.0)
        s = p.E.sureler()
        self.assertEqual([len(x) for x in s], [3, 3])
        dogru = [(6.3 - TT.CIZGI) / 2.0, None, None]
        for b in s:
            self.assertNotIn(None, b)
            self.assertAlmostEqual(b[0], dogru[0], delta=0.06)
        self.assertIsNotNone(p.E.ozet()["olasi"])

    def test_kacan_levhada_toplam_yok(self):
        """13 numara ilk turda görünmez: o turun iki bölümü eksik. Sonraki turda görülünce toplam tamamlanır."""
        p = BolumluPist(self, "isaret", gizle=lambda s: s < TT.UZUN)
        p.sur(TT.UZUN + TT.CIZGI, lambda t: 2.0)
        self.assertEqual(len(p.E.turlar), 1)
        p.E.turlar.append((0.0, 10.0, {13: 1.0}, None))      # 13'ü gören ama 14'ü kaçıran başka bir tur
        b = p.E.sureler()
        self.assertEqual([x is None for x in b[0]], [True, True, False])
        self.assertIsNone(p.E.ozet()["olasi"])


class Pilotlu(unittest.TestCase):
    def setUp(self):
        self.d = Dunya()
        self.addCleanup(self.d.kapat)
        self.p, self.m, self.ek = self.d.p, self.d.m, self.d.m.ek
        self.ek.kalkis.rg = lambda a, b: 1.0

    def iste(self, is_, **ek):
        return self.m.mesaj({"is": is_, **ek}, 7)

    def test_kalkis_gazi_kendiliginden_acmaz(self):
        self.d.sur(0.3)
        self.assertIsNone(self.iste("kalkisBasla"))
        self.d.sur(9, (0.0, 0.0), her=lambda d: self.assertEqual(d.p.out_t, 0.0))
        self.assertEqual(self.ek.kalkis.sonuc, {"tur": "yok"})
        self.assertEqual(self.d.x, 0.0)

    def test_kalkis_tepki(self):
        self.d.sur(0.3)
        self.iste("kalkisBasla")
        s = self.ek.kalkis.sonme
        self.d.sur(9, lambda d: (0.5 if d.t0 >= s + 0.25 else 0.0, 0.0))
        r = self.ek.kalkis.sonuc
        self.assertEqual(r["tur"], "tamam")
        self.assertAlmostEqual(r["ham_ms"], 270, delta=21)          # deneme sürücüsü bir adım (20 ms) geç basar
        self.assertIsNotNone(r["teker_ms"])

    def test_erken_gaz_yalniz_yazilir(self):
        self.d.sur(0.3)
        self.iste("kalkisBasla")
        self.d.sur(2, (0.0, 0.0))
        self.d.sur(0.5, (0.5, 0.0))
        self.assertEqual(self.ek.kalkis.sonuc["tur"], "erken")
        self.assertGreater(self.p.out_t, 0.0)                # sürücünün gazı kesilmez

    def test_gaz_haberi_olcer_ama_gaz_vermez(self):
        self.d.sur(0.3)
        self.iste("kalkisBasla")
        s = self.ek.kalkis.sonme
        self.d.sur(s + 0.3 - self.d.t0, (0.0, 0.0))
        self.iste("kalkisGaz")
        self.assertEqual(self.ek.kalkis.sonuc["tur"], "tamam")
        self.d.sur(0.5, (0.0, 0.0), her=lambda d: self.assertEqual(d.p.out_t, 0.0))
        self.iste("kalkisBasla")
        self.p.locked = True
        self.iste("kalkisGaz")                               # STOP üstün: ölçüm değil iptal
        self.assertEqual(self.ek.kalkis.durum, "kapali")

    def test_stop_kalkisi_bitirir(self):
        self.d.sur(0.3)
        self.iste("kalkisBasla")
        self.d.sur(2, (0.0, 0.0))
        self.p.locked = True
        self.d.sur(0.1, (0.6, 0.0))
        self.assertEqual((self.ek.kalkis.durum, self.ek.kalkis.neden, self.p.out_t), ("kapali", "Kilitli", 0.0))

    def test_kalkis_engelleri(self):
        self.d.sur(0.3)
        self.p.locked = True
        self.assertEqual(self.iste("kalkisBasla")["yazi"], "Kilitli")
        self.p.locked = False
        self.d.sur(0.1, (0.5, 0.0))
        self.assertIn(self.iste("kalkisBasla")["yazi"], ("Araç hareket ediyor", "Önce gazı bırak"))

    def test_dortlu_ve_pil_isigi_ustun(self):
        self.d.sur(0.3)
        self.iste("kalkisBasla")
        self.d.sur(1.5, (0.0, 0.0))
        show, now = self.p.show, self.d.t0
        kirmizi = lambda: [c for c, q in zip(son, show.px) if q[0] == "v" and c[0] > 0.5 and c[1] < 0.1 * c[0]]      # noqa: E731
        temel = [(0.2, 0.2, 0.2)] * len(show.px)
        son = self.ek.isik(temel, show, {"locked": False}, now)
        self.assertTrue(kirmizi())
        for p in ({"locked": True}, {"locked": False, "dortlu": True}):
            son = self.ek.isik(temel, show, p, now)
            self.assertIs(son, temel)
        self.p._shown = "stop"
        self.assertIs(self.ek.isik(temel, show, {"locked": False}, now), temel)
        self.p._shown = "free"
        self.p.yardim.dortlu.neden["carpma"] = now
        self.d.sur(0.04, (0.0, 0.0))
        self.assertEqual((self.ek.kalkis.durum, self.ek.kalkis.neden), ("kapali", "Önce dörtlüyü söndür"))

    def test_av_gercek_tanimayla(self):
        d = self.d
        self.iste("avAyar", adet=3, karisik=False, ipucu={"1": "kapının yanı"})
        self.m.mesaj({"is": "izle"}, 7)
        d.sur(0.5)
        self.assertIsNone(self.iste("avBasla"))
        for no in (2, 1, 2, 3):                              # ilki yanlış
            d.levhalar = lambda _, n=no: [S.levha(20 + n, 1.2, 0.1, 0.14)]
            d.sur(0.6, (0.0, 0.0), her=lambda d: self.assertEqual(d.p.out_t, 0.0))
        a = self.m.telemetri()["isaret"]["av"]
        self.assertEqual((a["durum"], a["yanlis"], a["bulunan"]), ("bitti", 1, 3))

    def test_av_birakinca_hazirliga_doner(self):
        self.iste("avBasla")
        self.iste("avBirak")
        self.assertEqual(self.m.telemetri()["isaret"]["av"]["durum"], "kapali")

    def test_av_engelleri_ve_kendi_giden_arac(self):
        d = self.d
        d.sur(0.2)
        self.assertIn("görüntü", self.iste("avBasla")["yazi"])      # kamera taze kare vermiyor
        self.m.mesaj({"is": "izle"}, 7)
        d.sur(0.5)
        self.p.assist = False
        self.assertEqual(self.iste("avBasla")["yazi"], "Önce sürüş asistanını aç")
        self.p.assist = True
        self.assertIsNone(self.iste("avBasla"))
        self.iste("turAc")
        self.assertEqual((self.ek.av.durum, self.ek.av.neden), ("kapali", "Tur oturumu açıldı"))

    def test_bolum_ayari_oturumda_degismez(self):
        self.assertIsNone(self.iste("bolumAyar", yontem="isaret", sayi=4))
        self.assertEqual((self.ek.bolum.yontem, self.ek.bolum.sayi), ("isaret", 4))
        self.d.t.son_ok = self.d.t0
        self.iste("turAc")
        self.assertEqual(self.iste("bolumAyar", yontem="yol")["yazi"], "Önce tur oturumunu bitir")
        for k in ({"yontem": 5}, {"sayi": 99}, {"sayi": True}):
            self.iste("turKapat")
            self.iste("bolumAyar", **k)
            self.assertEqual((self.ek.bolum.yontem, self.ek.bolum.sayi), ("isaret", 4))

    def test_hata_surusu_durdurmaz(self):
        import logging
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        self.ek.bolum.yol = self.ek.av.kare = lambda *a: 1 / 0
        self.d.sur(1.0, (0.3, 0.0))
        self.assertGreater(self.p.out_t, 0)

    def test_tur_no(self):
        T = tur.TurSayaci({"klasor": self.d.klasor.name}, {})
        self.assertIsNone(T.tur_no())
        T.ac()
        self.assertIsNone(T.tur_no())
        T.bas = 1.0
        self.assertEqual(T.tur_no(), 1)


if __name__ == "__main__":
    unittest.main()
