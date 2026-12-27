# -*- coding: utf-8 -*-
"""Kalkış ışığı ve işaret avının kuralları: saat ve kare elle verilir. Gerçek ışıkla ve telefonla denenmedi."""
import random
import tempfile
import unittest
from pathlib import Path

from tests.ortak import ayar, surus
import av
import kalici
import kalkis


class Kalkis(unittest.TestCase):
    def setUp(self):
        self.ileti = []
        self.k = kalkis.Kalkis(rastgele=lambda a, b: 1.0, yolla=self.ileti.append)
        self.k.baslat(10.0)
        self.t = 10.0

    def ilerle(self, t, v=0.0, neden=None):
        while self.t < t - 1e-9:
            self.t += 0.02
            self.k.adim(self.t, v, neden)

    def test_lambalar_sirayla(self):
        self.assertEqual([self.k.yanan(10.6 + 0.8 * i + 0.01) for i in range(-1, 5)], [0, 1, 2, 3, 4, 5])
        self.assertAlmostEqual(self.k.sonme, 10.6 + 3.2 + 1.0)
        self.assertEqual(self.k.yanan(self.k.sonme), 0)

    def test_sonme_rastgele_ve_sinirli(self):
        k = kalkis.Kalkis()
        d = set()
        for _ in range(300):
            k.baslat(0.0)
            d.add(round(k.sonme - k.bas - 3.2, 3))
        self.assertGreater(len(d), 200)
        self.assertGreaterEqual(min(d), 0.6)
        self.assertLessEqual(max(d), 3.0)

    def test_tepki_gecikme_dusulur(self):
        s = self.k.sonme
        self.ilerle(s + 0.02)
        self.k.gaz(s + 0.30, 0.6, "ws", 80)
        self.assertTrue(self.k.acik)                         # tekerin dönmesini bekler
        self.ilerle(s + 0.5, v=0.4)
        o = self.k.ozet(self.t)
        self.assertEqual((o["durum"], o["sonuc"]["tur"], o["sonuc"]["tepki_ms"], o["sonuc"]["ham_ms"], o["sonuc"]["pay_ms"]), ("bitti", "tamam", 260, 300, 40))
        self.assertEqual(o["en_iyi"], 260)
        self.assertEqual([x["evre"] for x in self.ileti], ["isik", "sonecek", "bitti"])
        self.assertAlmostEqual(self.ileti[1]["kalan_ms"], 250, delta=21)

    def test_gecikme_olculmediyse_dusulmez_ve_soylenir(self):
        s = self.k.sonme
        self.ilerle(s + 0.02)
        self.k.gaz(s + 0.30, 0.6, "ws", None)
        self.ilerle(s + 3, v=None)
        self.assertEqual((self.k.sonuc["tepki_ms"], self.k.sonuc["pay_ms"], self.k.sonuc["teker_ms"]), (300, None, None))

    def test_erken_kalkis(self):
        self.k.gaz(self.k.sonme - 0.42, 0.3, "ws", 40)
        self.assertEqual(self.k.sonuc, {"tur": "erken", "once_ms": 420})
        self.assertEqual(self.k.durum, "bitti")
        self.assertIsNone(self.k.en_iyi)

    def test_insandan_hizli_tepki_erken_sayilir(self):
        s = self.k.sonme
        self.ilerle(s + 0.02)
        self.k.gaz(s + 0.09, 0.3, "ws", 40)
        self.assertEqual((self.k.sonuc["tur"], self.k.sonuc["once_ms"]), ("erken", None))
        self.assertIsNone(self.k.en_iyi)

    def test_gaz_gelmezse_biter(self):
        self.ilerle(self.k.sonme + 3.1)
        self.assertEqual(self.k.sonuc, {"tur": "yok"})

    def test_fren_ve_geri_gaz_sayilmaz(self):
        self.k.gaz(12.0, -0.8, "ws")
        self.k.gaz(12.0, 0.04, "ws")
        self.assertTrue(self.k.acik)

    def test_engel_iptal_eder(self):
        self.ilerle(11.0, neden="Kilitli")
        self.assertEqual((self.k.durum, self.k.neden, self.k.yanan(11.0)), ("kapali", "Kilitli", 0))

    def test_isik_yalniz_on_bantta(self):
        bm, cfg = ayar()
        show = bm.LightShow(cfg)
        temel = surus(bm, show, 12.0, brake=True)
        t = 10.6 + 1.7                                       # üç lamba
        out = self.k.isik(temel, show.px, t, False)
        dolu = [q[4] for q, c in zip(show.px, out) if q[0] == "v" and c == kalkis.KIRMIZI]
        bos = [q[4] for q, c in zip(show.px, out) if q[0] == "v" and c == (0.0, 0.0, 0.0)]
        self.assertTrue(dolu and bos)
        self.assertLess(max(dolu), min(bos))
        for q, a, b in zip(show.px, temel, out):
            if q[0] != "v":
                self.assertEqual(a, b, q)                    # stop bandındaki fren ışığı aynen kalır
        self.assertIs(self.k.isik(temel, show.px, t, True), temel)
        sinyal = self.k.isik(temel, show.px, t, False, yon=-1)
        for q, a, b in zip(show.px, temel, sinyal):
            if q[0] == "v" and q[1] == -1:
                self.assertEqual(a, b)


def kare(*nolar, x=1.0):
    return [{"no": 20 + n, "x": x} for n in nolar]


class Av(unittest.TestCase):
    def setUp(self):
        self.a = av.Av(rastgele=random.Random(1))
        self.a.ayarla(adet=3, karisik=False)
        self.t = 100.0
        self.a.baslat(self.t)

    def goster(self, *nolar, n=4, x=1.0):
        for _ in range(n):
            self.t += 0.05
            self.a.kare(self.t, kare(*nolar, x=x))

    def test_sirayla_okut_bitir(self):
        for no in (1, 2, 3):
            self.goster(no)
        o = self.a.ozet(self.t + 60)
        self.assertEqual((o["durum"], o["bulunan"], o["yanlis"], [x["no"] for x in o["ara"]]), ("bitti", 3, 0, [1, 2, 3]))
        self.assertEqual(sum(x["ms"] for x in o["ara"]), o["sure"])
        self.assertLess(o["sure"], 1000)                     # süre bitince durur
        self.assertEqual(o["rekor"], o["sure"])

    def test_yanlis_isaret_bir_kez_sayilir(self):
        self.goster(2, n=30)
        self.assertEqual((self.a.yanlis, self.a.olay["tur"], self.a.olay["no"], self.a.hedef), (1, "yanlis", 2, 1))
        self.t += 4
        self.goster(2)
        self.assertEqual(self.a.yanlis, 2)

    def test_okutulmus_isaret_yanlis_sayilmaz(self):
        self.goster(1, n=60)
        self.t += 10
        self.goster(1)
        self.assertEqual((self.a.yanlis, self.a.hedef), (0, 2))

    def test_uzaktan_ve_goz_ucuyla_sayilmaz(self):
        self.goster(1, x=2.4, n=20)
        self.assertEqual((self.a.hedef, self.a.ozet(self.t)["uzak"]), (1, 2.4))
        self.goster(1, n=2)
        self.assertEqual(self.a.hedef, 1)

    def test_ayni_karede_iki_isaret(self):
        """1 ve 2 birlikte görünürken önce 1 okutulur; 2 hemen ardından kendi karelerini ister."""
        self.goster(1, 2, n=3)
        self.assertEqual((self.a.hedef, self.a.yanlis), (2, 0))
        self.goster(1, 2, n=3)
        self.assertEqual((self.a.hedef, self.a.yanlis), (3, 0))

    def test_avda_olmayan_isaret_yok_sayilir(self):
        self.a.kare(self.t, [{"no": n, "x": 0.5} for n in (1, 10, 13, 27)] * 5)
        self.assertEqual((self.a.yanlis, self.a.hedef), (0, 1))

    def test_ipucu_ve_son_gorulme(self):
        self.a.birak()
        self.a.ayarla(ipucu={"1": "  koltuğun \n arkası ", "99": "x", "2": 5, "3": "y" * 100})
        self.assertEqual(self.a.ipucu, {1: "koltuğun arkası", 3: "y" * 60})
        self.a.baslat(self.t)
        self.goster(1, x=2.0)
        o = self.a.ozet(self.t + 12)
        self.assertEqual((o["hedef"], o["ipucuYazi"], o["uzak"], o["gorulduS"]), (1, "koltuğun arkası", None, 12))

    def test_ayar_oyunda_degismez_sinirlanir(self):
        self.a.ayarla(adet=9)
        self.assertEqual(self.a.adet, 3)
        self.a.birak()
        for girdi, beklenen in ((99, 10), (0, 3), (True, 3), ("5", 3)):
            self.a.ayarla(adet=girdi)
            self.assertEqual(self.a.adet, beklenen, girdi)

    def test_unutulan_av_kendiliginden_biter(self):
        self.a.adim(self.t + 901)
        self.assertEqual((self.a.durum, self.a.neden), ("kapali", "15 dakika doldu"))

    def test_rekor_ve_ayar_saklanir(self):
        with tempfile.TemporaryDirectory() as k:
            a = av.Av(kayit=kalici.Kalici(Path(k), "av"))
            a.ayarla(adet=3, karisik=True, ipucu={"2": "masa"})
            a.baslat(0.0)
            t = 5.0
            for no in list(a.sira):
                for _ in range(3):
                    t += 0.05
                    a.kare(t, kare(no))
            self.assertEqual(a.durum, "bitti")
            a.kayit.kapat()
            b = av.Av(kayit=kalici.Kalici(Path(k), "av"))
            self.assertEqual((b.adet, b.karisik, b.ipucu, b.rekor), (3, True, {2: "masa"}, a.rekor))


if __name__ == "__main__":
    unittest.main()
