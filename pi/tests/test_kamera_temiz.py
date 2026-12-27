# -*- coding: utf-8 -*-
"""Kirli kamera (kamera_temiz.py): leke, bulanıklık, kapanma; karanlık, hareket, düz duvar ve donmuş akışta susma.
Sahneler sayılarla çizilir (Pillow gerekmez). Gerçek kamera ve gerçek lekeyle denenmedi."""
import random
import types
import unittest
from unittest import mock

from tests.ortak import zifyr

zifyr()
import goruntu  # noqa: E402
import kamera_temiz as kt  # noqa: E402
from goruntu import GEN, YUK  # noqa: E402


def sahne(no, isik=1.0, kir=None, duz=False):
    """160 × 120 gri sahne: üstte dikdörtgenler, altta düz zemin."""
    r = random.Random(no)
    g = [[90 + no % 7 * 8] * GEN for _ in range(YUK)]
    if not duz:
        for _ in range(60):
            x, y, w, h, p = r.randrange(GEN), r.randrange(80), r.randrange(4, 28), r.randrange(4, 28), r.randrange(20, 235)
            for j in range(y, min(y + h, 85)):
                for i in range(x, min(x + w, GEN)):
                    g[j][i] = p if (i - x) % 5 else 255 - p
    if kir == "leke":
        for j in range(25, 65):
            for i in range(90, 130):
                g[j][i] = 80 + g[j][i] * 0.05
    if kir == "bulanik":
        for _ in range(2):
            for s in (range(YUK), ):
                for j in s:
                    t, a = [0], g[j]
                    for v in a:
                        t.append(t[-1] + v)
                    g[j] = [(t[min(GEN, i + 7)] - t[max(0, i - 6)]) / (min(GEN, i + 7) - max(0, i - 6)) for i in range(GEN)]
            for i in range(GEN):
                t = [0]
                for j in range(YUK):
                    t.append(t[-1] + g[j][i])
                for j in range(YUK):
                    g[j][i] = (t[min(YUK, j + 7)] - t[max(0, j - 6)]) / (min(YUK, j + 7) - max(0, j - 6))
    return bytes(max(0, min(255, int(v * isik + r.gauss(0, 0.8)))) for s in g for v in s)


class Mercek(unittest.TestCase):
    def ver(self, m, bas, n, **k):
        for i in range(bas, bas + n):
            m.kare(sahne(i, **k))
        return m.durum

    def test_temiz_leke_bulanik(self):
        for kir, sonuc in ((None, "temiz"), ("leke", "leke"), ("bulanik", "bulanik")):
            for bas in (0, 100, 200):
                with self.subTest(kir=kir, bas=bas):
                    self.assertEqual(self.ver(kt.Mercek(), bas, 9, kir=kir), sonuc)

    def test_az_sahneyle_karar_yok(self):
        m = kt.Mercek()
        self.assertEqual(self.ver(m, 0, 7, kir="leke"), "bilinmiyor")
        for _ in range(30):
            m.kare(sahne(6, kir="leke"))                     # duran araç: sahne aynı, süre karar verdirmez
        self.assertEqual(m.durum, "bilinmiyor")

    def test_karanlikta_susar(self):
        self.assertEqual(self.ver(kt.Mercek(), 0, 20, kir="bulanik", isik=0.15), "bilinmiyor")
        self.assertEqual(self.ver(kt.Mercek(), 0, 20, kir="leke", isik=0.15), "bilinmiyor")

    def test_duz_duvar_leke_degildir(self):
        self.assertIn(self.ver(kt.Mercek(), 0, 20, duz=True), ("bilinmiyor",))

    def test_tek_net_kare_bulaniklik_kararini_bozar(self):
        m = kt.Mercek()
        self.ver(m, 0, 6, kir="bulanik")
        self.ver(m, 6, 1)
        self.assertNotEqual(self.ver(m, 7, 3, kir="bulanik"), "bulanik")

    def test_silinince_duzelir(self):
        m = kt.Mercek()
        self.ver(m, 0, 9, kir="leke")
        m.sifirla()
        self.assertEqual(m.durum, "bilinmiyor")
        self.assertEqual(self.ver(m, 20, 9), "temiz")
        self.assertEqual(self.ver(m, 40, 9, kir="leke"), "leke")
        self.assertEqual(self.ver(m, 60, 9), "temiz")        # düğmeye basılmasa da kendiliğinden kalkar


class Cevrim(unittest.TestCase):
    def setUp(self):
        self.p = types.SimpleNamespace(v=0.0, notice=None, esp=types.SimpleNamespace(fresh=True, d={"gz": 0.0}))
        self.kam = {"on": types.SimpleNamespace(frame=None), "arka": types.SimpleNamespace(frame=None)}
        with mock.patch.object(goruntu, "var_mi", return_value=True):
            self.t = kt.KameraTemiz(self.kam)
        y = mock.patch.object(goruntu, "gri", side_effect=lambda f: f)
        y.start(); self.addCleanup(y.stop)

    def bak(self, now, on, arka=None):
        self.kam["on"].frame, self.kam["arka"].frame = on, arka
        self.t.bak(now, self.p)

    def test_uyari_ve_kod(self):
        for i in range(9):
            self.bak(i * 3, sahne(i, kir="leke"), sahne(i + 50))
        self.assertEqual(self.t.kodlar(), ["C-055"])
        self.assertEqual(self.p.notice[0], "Ön kamera camında leke var: camını sil")
        self.assertIn("C-055", zifyr().DTC_TABLE)
        self.t.silindi("on")
        self.assertEqual(self.t.kodlar(), [])

    def test_hizli_ya_da_donerken_bakmaz(self):
        for v, gz in ((1.5, 0.0), (0.2, 60.0), (-1.0, 0.0)):
            self.p.v, self.p.esp.d["gz"] = v, gz
            for i in range(20):
                self.bak(i * 3, sahne(i, kir="bulanik"))
        self.assertEqual(self.t.m["on"].durum, "bilinmiyor")
        self.assertEqual(len(self.t.m["on"].sahne), 0)

    def test_kapali_mercek_ancak_oburu_aydinliksa(self):
        kara = bytes([4]) * (GEN * YUK)
        for i in range(20):
            self.bak(i * 3, kara + b"" if i % 2 else bytes([5]) * (GEN * YUK), kara if i % 2 else bytes([6]) * (GEN * YUK))
        self.assertEqual(self.t.kodlar(), [])                # gece: ikisi de karanlık
        for i in range(20):
            self.bak(100 + i * 3, bytes([4 + i % 2]) * (GEN * YUK), sahne(i))
        self.assertEqual(self.t.kodlar(), ["C-055"])
        self.bak(200, sahne(1), sahne(2))
        self.assertEqual(self.t.kodlar(), [])

    def test_donmus_akis_sayilmaz(self):
        f = sahne(1, kir="leke")
        for i in range(20):
            self.bak(i, f)
        self.assertEqual(len(self.t.m["on"].sahne), 1)

    def test_pillow_yoksa_kapali(self):
        with mock.patch.object(goruntu, "var_mi", return_value=False):
            t = kt.KameraTemiz(self.kam)
        self.assertIsNone(t.ozet()); self.assertEqual(t.kodlar(), [])

    def test_bozuk_jpeg(self):
        mock.patch.stopall()
        self.assertIsNone(goruntu.gri(b"\xff\xd8bozuk\xff\xd9"))


if __name__ == "__main__":
    unittest.main()
