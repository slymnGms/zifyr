# -*- coding: utf-8 -*-
"""Viraj koçu: sahte pistte, frene ve gaza bastığı yer değişen bir sürücü. Çalıştır:  python3 -m unittest tests.test_viraj_koc"""
import math
import types
import unittest

import viraj_koc as vk

DT, DAR = 0.02, 0.5                                          # DAR: viraj eğriliği (1/m), 2 m yarıçap
VIRAJ_M = math.pi / 2 / DAR                                  # 90 derece
SINIR = 3.0                                                  # m/sn: virajın kaldırdığı hız; aşan araç kayar, 2,5 sn boyunca hızlanamaz


class Pist:
    """Dört köşe: aralarında düz. Tur çizgisi ilk düzün ortasında. Sürücü: köşeden `fren` m önce gazı bırakır, köşenin başından `gaz` m sonra açar."""

    def __init__(self, duz=(10.0, 10.0, 10.0, 10.0), yon=(1, 1, 1, 1)):
        self.kose, s = [], duz[0] / 2
        for i, y in enumerate(yon):
            self.kose.append((s, s + VIRAJ_M, y))
            s += VIRAJ_M + (duz[(i + 1) % len(duz)] if i + 1 < len(yon) else duz[0] / 2)
        self.boy, self.koc, self.t, self.v, self.oneri, self.icerde = s, vk.VirajKoc(), 50.0, 2.0, [], 0
        self.sayac = types.SimpleNamespace(acik=True, bas=self.t, turlar=[])
        self.p = types.SimpleNamespace(isaret=types.SimpleNamespace(tur=self.sayac), speed_src="wheel", v=2.0, out_t=0.0,
                                       yardim=types.SimpleNamespace(bozuk=None, h=types.SimpleNamespace(wz=0.0)))

    def tur(self, fren=0.7, gaz=2.0, degis=None, olcek=1.0):
        """degis: {köşe no: (fren, gaz)}. olcek: tekerin ölçme hatası. Dönüş: bu turun önerileri."""
        bas, s, once = len(self.oneri), 0.0, self.koc.sayi
        ayar = {i: (degis or {}).get(i + 1, (fren, gaz)) for i in range(len(self.kose))}
        t0, kaydi = self.t, -9.0
        while s < self.boy:
            g, k = 0.6, 0.0
            for i, (a, z, y) in enumerate(self.kose):
                f, h = ayar[i]
                if a - f <= s < a + h:
                    g = -0.6
                if a <= s < z:
                    k = y * DAR
                    if self.v > SINIR:
                        kaydi = self.t
            ivme = 3.0 if g > 0 else (-4.0 if self.v > 1.2 else 0.0)
            if self.t - kaydi < 2.5:
                ivme = -6.0 if self.v > 0.9 else 0.0
            self.v = min(3.5, max(0.7, self.v + ivme * DT))
            s += self.v * DT
            self.t += DT
            self.p.v, self.p.out_t, self.p.yardim.h.wz = self.v * olcek, g, k * self.v
            self.koc.adim(self.t, self.p)
            if self.koc.sayi > once:
                once = self.koc.sayi
                self.oneri.append(self.koc.son)
                self.icerde += k != 0 or self.koc.ozet()["viraj"]
        self.sayac.turlar.append(round((self.t - t0) * 1000))
        self.sayac.bas = self.t
        self.koc.adim(self.t, self.p)
        return self.oneri[bas:]

    def surekli(self, n, **k):
        for _ in range(n):
            self.tur(**k)


class Koc(unittest.TestCase):
    def test_ayni_surus_susar(self):
        p = Pist()
        p.surekli(6)
        self.assertEqual(p.oneri, [])
        self.assertEqual(p.koc.ozet()["sayi"], 4)

    def test_ilk_tur_susar(self):
        self.assertEqual(Pist().tur(degis={2: (0.0, 3.0)}), [], "karşılaştıracak tur yokken söz yok")

    def dene(self, ayar, beklenen, **k):
        p = Pist(**k)
        p.surekli(3)
        self.assertEqual(p.tur(degis={2: ayar}), [(beklenen, 2)])
        self.assertEqual(p.icerde, 0, "virajın içinde söz çıkmaz")

    def test_gec_fren(self):
        self.dene((0.0, 2.0), "fren_erken")

    def test_erken_fren(self):
        self.dene((3.5, 2.0), "fren_gec")

    def test_gec_gaz(self):
        self.dene((0.7, 3.6), "gaz_erken")

    def test_saga_donus_ve_iki_yon(self):
        self.dene((3.5, 2.0), "fren_gec", yon=(-1, 1, -1, -1))

    def test_yakin_viraj_varken_susar(self):
        p = Pist(duz=(10.0, 10.0, 4.0, 10.0))
        p.surekli(3)
        self.assertEqual(p.tur(degis={2: (3.5, 2.0)}), [], "2. virajdan 4 m sonra 3. viraj var")
        self.assertEqual(p.koc.ozet()["liste"][0]["viraj"], 2, "ama tur ekranında görünür")

    def test_teker_kaymasi_hizayi_bozmaz(self):
        p = Pist()
        p.surekli(3)
        self.assertEqual(p.tur(olcek=1.02), [])
        self.assertEqual(p.tur(degis={4: (3.5, 2.0)}, olcek=1.02), [("fren_gec", 4)])

    def test_en_iyi_tur_degisir(self):
        p = Pist()
        p.surekli(2, degis={3: (3.5, 2.0)})
        p.tur()                                              # daha iyi tur: artık bununla karşılaştırılır
        self.assertEqual(p.tur(degis={3: (3.5, 2.0)}), [("fren_gec", 3)])

    def test_olculmeyen_hizda_ve_kapaliyken_susar(self):
        p = Pist()
        p.p.speed_src = "model"
        p.surekli(3)
        self.assertEqual(p.tur(degis={2: (3.5, 2.0)}), [])
        p.sayac.acik = False
        p.koc.adim(p.t, p.p)
        self.assertIsNone(p.koc.ozet())

    def test_ozet_en_cok_kaybedilen_once(self):
        p = Pist()
        p.surekli(3)
        p.surekli(2, degis={2: (3.5, 2.0), 4: (0.7, 3.6)})
        l = p.koc.ozet()["liste"]
        self.assertEqual({x["viraj"] for x in l}, {2, 4})
        self.assertGreaterEqual(l[0]["kayip"], l[1]["kayip"])
        self.assertEqual({x["yon"] for x in l}, {"sol"})

    def test_oturum_kapaninca_unutulur(self):
        p = Pist()
        p.surekli(3)
        p.sayac.acik = False
        p.koc.adim(p.t, p.p)
        p.sayac.acik, p.sayac.turlar, p.sayac.bas = True, [], p.t
        self.assertEqual(p.tur(degis={2: (3.5, 2.0)}), [])

    def test_gec_anlasilan_gecis(self):
        """Çizgi geçişi yarım saniye sonra anlaşılır: örnekler geçiş anından bölünür."""
        a = vk.Tur()
        for i in range(100):
            a.ekle(i * 0.2, i * 0.1, 2.0, 0.5, 0.0)
        y, s0 = a.kes(7.95)
        self.assertAlmostEqual(s0, 16.0)
        self.assertEqual((len(a.s), y.s[0], round(y.s[-1], 1)), (80, 0.0, 3.8))


if __name__ == "__main__":
    unittest.main()
