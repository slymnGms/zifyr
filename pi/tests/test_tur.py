# -*- coding: utf-8 -*-
"""Tur sayacı: gerçek tanımayla sürülen yapay pist. Geçişin doğru anı bilinir, kestirilenle karşılaştırılır."""
import collections
import json
import math
import random
import tempfile
import unittest
from pathlib import Path

try:
    import cv2  # noqa: F401
except ImportError:
    raise unittest.SkipTest("OpenCV yok")

from tests.isaret_ortak import S, isaret
import tur

A = isaret.VARSAYILAN
GOREV = {int(n): q["gorev"] for n, q in A["isaretler"].items()}
B = isaret.Bulucu(A)
BURUN, R, DUZ = 0.455, 1.4, 6.5
UZUN = 2 * DUZ + 2 * math.pi * R
CIZGI = 3.4                                                    # ilk düzlükte başlangıç çizgisi


def pist(s):
    """Stadyum pistte arka aks: (x, y, yön). Sağa döner."""
    s %= UZUN
    if s < DUZ:
        return s, 0.0, 0.0
    s -= DUZ
    if s < math.pi * R:
        a = s / R
        return DUZ + R * math.sin(a), R * (1 - math.cos(a)), a
    s -= math.pi * R
    if s < DUZ:
        return DUZ - s, 2 * R, math.pi
    a = (s - DUZ) / R
    return -R * math.sin(a), 2 * R - R * (1 - math.cos(a)), math.pi + a


class Pist:
    def __init__(self, test, levhalar=("on", "ters"), yan=0.6, fps=24, olcek=1.05, ters=False, tohum=1, yuk=0.12):
        self.k = tempfile.TemporaryDirectory()
        test.addCleanup(self.k.cleanup)
        self.utc = 1766500000.0
        self.T = tur.TurSayaci({"klasor": self.k.name}, GOREV, saat=lambda: self.utc + self.t)
        self.t, self.s, self.levhalar, self.yan, self.fps, self.olcek, self.ters = 50.0, 0.3, levhalar, yan, fps, olcek, ters
        self.yuk = yuk
        self.rg, self.kuyruk, self.t_kare, self.dogru, self.i = random.Random(tohum), collections.deque(), 0, [], 0
        self.T.ac()

    def yer(self):
        x, y, a = pist(-self.s if self.ters else self.s)
        return x, y, a + math.pi if self.ters else a

    def burun(self):
        x, y, a = self.yer()
        return x + BURUN * math.cos(a), y

    def cizim(self):
        x, y, a = self.yer()
        L = []
        def ekle(no, X, Y, z, yuz, **kw):                       # noqa: E306
            f, r = S.goreli(x, y, a, BURUN, X, Y)
            if 0.05 < f < 6:
                L.append(S.levha(no, f, r, z, **kw, **({"ust_deg": math.degrees(yuz - a)} if kw.get("zemin") else {"bakis_deg": math.degrees(yuz - a)})))
        if "on" in self.levhalar:
            ekle(10, CIZGI, self.yan, self.yuk, math.pi)
        if "ters" in self.levhalar:
            ekle(11, CIZGI, self.yan, self.yuk, 0.0)
        if "zemin" in self.levhalar:
            ekle(12, CIZGI, 0.03, 0.0, 0.0, zemin=True)
        return S.ciz(L, A, gurultu=4, bulanik=0.7, tohum=self.i)

    def sur(self, yol, hiz):
        """yol metre ilerle (eksi: geri vites); hiz(t) m/sn."""
        hedef, isr = abs(yol), 1 if yol > 0 else -1
        while hedef > 0:
            v, once = hiz(self.t), self.burun()
            self.t += 0.02
            self.i += 1
            self.s += isr * v * 0.02
            hedef -= v * 0.02
            sonra = self.burun()
            if abs(once[1]) < 0.5 and (once[0] - CIZGI) * (sonra[0] - CIZGI) <= 0 and once[0] != sonra[0]:
                self.dogru.append(self.t - 0.02 * (sonra[0] - CIZGI) / (sonra[0] - once[0]))
            self.T.yol(self.t, isr * v * self.olcek * (1 + self.rg.gauss(0, 0.02)))
            if self.t - self.t_kare >= 1 / self.fps:
                self.t_kare = self.t
                self.kuyruk.append((self.t, self.cizim()))
            while self.kuyruk and self.t - self.kuyruk[0][0] >= 0.08:
                t, im = self.kuyruk.popleft()
                self.T.kare(t, B.bul(im), self.t)

    def satirlar(self):
        self.T.kuyruk.join()
        return [json.loads(x) for f in sorted(Path(self.k.name).glob("*.jsonl")) for x in f.read_text(encoding="utf-8").splitlines()]

    def gecisler(self):
        return [x for x in self.satirlar() if x["olay"] == "gecis"]


class Turlar(unittest.TestCase):
    def dogru_sayar(self, p, tur_sayisi, hiz, hata_ms):
        p.sur(UZUN * tur_sayisi + CIZGI, hiz)
        g = p.gecisler()
        self.assertEqual(len(p.dogru), tur_sayisi + 1)
        self.assertEqual(len(g), len(p.dogru))
        self.assertEqual({x["yon"] for x in g}, {"dogru"})
        fark = [abs(x["mono_ms"] - d * 1000) for x, d in zip(g, p.dogru)]
        self.assertLess(max(fark), hata_ms, fark)
        T = p.T.turlar
        self.assertEqual(len(T), tur_sayisi)
        for ms, a, b in zip(T, p.dogru, p.dogru[1:]):
            self.assertAlmostEqual(ms, (b - a) * 1000, delta=hata_ms)
        return max(fark)

    def test_yuruyus_hizi(self):
        self.dogru_sayar(Pist(self), 1, lambda t: 1.2, 60)

    def test_orta_hiz(self):
        self.dogru_sayar(Pist(self), 2, lambda t: 2.5, 40)

    def test_hizli_ve_degisken(self):
        self.dogru_sayar(Pist(self, tohum=4), 3, lambda t: 4.0 + 1.0 * math.sin(t * 1.7), 40)

    def test_dusuk_kare_hizi(self):
        self.dogru_sayar(Pist(self, fps=12), 2, lambda t: 3.0, 40)

    def test_kapinin_ustundeki_isaret(self):
        """Kapıya asılan işaret araç ≈ 1 m kala görüntünün üstünden çıkar: çubuğun altında (34,5 cm) ve üstünde (52 cm) sayılır."""
        for yuk, hiz, sinir in ((0.345, 1.2, 80), (0.345, 4.0, 60), (0.52, 2.5, 80)):
            with self.subTest(yuk=yuk, hiz=hiz):
                self.dogru_sayar(Pist(self, yan=0.0, yuk=yuk), 1, lambda t: hiz, sinir)

    def test_kapiya_yaklasip_geri_donmek_gecis_degil(self):
        """İşaret üstten kaybolduktan sonra çizgiye varmadan geri dönen araç çizgiyi geçmemiştir."""
        p = Pist(self, yan=0.0, yuk=0.345)
        p.sur(CIZGI - BURUN - 0.3 - 0.3, lambda t: 1.5)
        p.sur(-1.8, lambda t: 1.0)
        self.assertEqual((p.gecisler(), p.dogru), ([], []))

    def test_uzakta_kaybolan_alcak_isaret_sayilmaz(self):
        """Alçak duran işaret 1,2 m'de kaybolduysa (kaldırıldı, önü kapandı) geçiş sayılmaz; asılı işarette bu uzaklık olağandır."""
        for z, beklenen in ((0.12, 0), (0.345, 1)):
            g, t, out = tur.Gecis(dict(tur.VARSAYILAN), GOREV), 0.0, []
            while t < 2.0:
                g.yol(t, 2.0)
                s = 2.6 - 2.0 * t
                bul = [{"no": 10, "x": s, "y": 0.0, "z": z, "n": [-1.0, 0, 0], "u": [0, 0, 1.0], "px": 75 / s}] if s > 1.2 else []
                out += g.kare(t, bul, t + 0.03)
                t += 0.02
            self.assertEqual(len(out), beklenen, z)

    def test_zemin_isareti_yavasta(self):
        self.dogru_sayar(Pist(self, levhalar=("zemin",)), 1, lambda t: 1.0, 40)

    def test_zemin_isareti_hizlida_kacar(self):
        """Yerdeki işaret 5,2 cm yükseklikteki kameradan ≈ 20 cm'lik bir aralıkta okunur: 3 m/sn'de sayılmaz (belgedeki uyarı)."""
        p = Pist(self, levhalar=("zemin",))
        p.sur(UZUN + CIZGI, lambda t: 3.0)
        self.assertEqual(p.gecisler(), [])

    def test_ters_yon_sayilmaz(self):
        p = Pist(self, ters=True)
        p.sur(UZUN * 1.6, lambda t: 2.5)
        g = p.gecisler()
        self.assertEqual({x["yon"] for x in g}, {"ters"})
        self.assertEqual({x["isaret"] for x in g}, {11})
        self.assertEqual(len(g), len(p.dogru))
        self.assertEqual(p.T.turlar, [])
        self.assertIsNone(p.T.bas)

    def test_cizgide_durup_kalkmak_tek_gecis(self):
        p = Pist(self)
        p.sur(CIZGI - BURUN - 0.3 - 0.25, lambda t: 1.5)          # çizgiye 25 cm kala dur (levha görüşten çıkmış)
        for _ in range(500):
            p.t += 0.02
            p.T.yol(p.t, 0.0)
            p.T.kare(p.t - 0.08, [], p.t)
        self.assertEqual(p.gecisler(), [])
        p.sur(0.6, lambda t: 1.0)
        self.assertEqual(len(p.gecisler()), 1)
        self.assertLess(abs(p.gecisler()[0]["mono_ms"] - p.dogru[0] * 1000), 80)

    def test_gecip_geri_gelmek_tur_saymaz(self):
        """Çizgiyi geç, geri vitesle geri dön, yeniden geç: tur sayılmaz; tam tur sonra sayılır ve süresi ilk geçişten başlar."""
        p = Pist(self)
        p.sur(CIZGI - BURUN - 0.3 + 0.5, lambda t: 1.5)
        p.sur(-2.2, lambda t: 1.0)
        p.sur(2.2, lambda t: 1.5)
        self.assertEqual([x["yon"] for x in p.gecisler()], ["dogru", "ters", "dogru"])
        self.assertEqual(p.T.turlar, [])
        p.sur(UZUN, lambda t: 2.5)
        self.assertEqual(len(p.T.turlar), 1)
        self.assertAlmostEqual(p.T.turlar[0], (p.dogru[-1] - p.dogru[0]) * 1000, delta=60)

    def test_yaklasip_geri_donmek_gecis_degil(self):
        p = Pist(self)
        p.sur(CIZGI - BURUN - 0.3 - 0.9, lambda t: 1.5)
        p.sur(-1.5, lambda t: 1.0)
        self.assertEqual(p.gecisler(), [])

    def test_uzaktaki_levha_sayilmaz(self):
        p = Pist(self, yan=-2.4)                                  # pistin dışında, 2,4 m yandaki levha
        p.sur(UZUN, lambda t: 2.5)
        self.assertEqual(p.gecisler(), [])

    def test_son_en_iyi_fark_ve_gecmis(self):
        p = Pist(self)
        hizlar = iter([2.5, 2.0, 3.0])
        for _ in range(3):
            v = next(hizlar)
            p.sur(UZUN, lambda t: v)
        p.sur(CIZGI, lambda t: 3.0)
        o = p.T.ozet(p.t)
        self.assertEqual(o["sayi"], 3)
        self.assertEqual(o["en_iyi"], min(p.T.turlar))
        self.assertEqual(o["son"], p.T.turlar[-1])
        self.assertEqual(o["fark"], p.T.turlar[2] - min(p.T.turlar[:2]))
        self.assertLess(o["fark"], 0)
        p.T.kapat()
        self.assertEqual(p.T.gecmis[0]["tur"], 3)
        # Yeniden açılan sunucu aynı kimliği ve geçmişi okur; yarım kalmış son satır bozmaz
        p.T.kuyruk.join()
        dosya = next(Path(p.k.name).glob("*.jsonl"))
        with open(dosya, "a", encoding="utf-8") as f:
            f.write('{"v": 1, "olay": "tu')
        T2 = tur.TurSayaci({"klasor": p.k.name}, GOREV)
        self.assertEqual((T2.arac, T2.gecmis), (p.T.arac, p.T.gecmis))

    def test_kayit_bicimi(self):
        p = Pist(self)
        p.sur(UZUN + CIZGI, lambda t: 3.0)
        s = p.satirlar()
        self.assertEqual([x["olay"] for x in s], ["oturum", "gecis", "gecis", "tur"])
        for x in s:
            self.assertEqual((x["v"], x["arac"], x["oturum"]), (1, p.T.arac, p.T.oturum))
            self.assertRegex(x["zaman"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")
        g = s[1]
        self.assertEqual(set(g), {"v", "olay", "id", "arac", "oturum", "sira", "isaret", "yon", "geri_vites", "zaman", "mono_ms", "belirsizlik_ms"})
        self.assertRegex(p.T.arac, r"^zifyr-[0-9a-f]{8}$")
        self.assertEqual((s[1]["sira"], s[2]["sira"], s[3]["gecis"]), (1, 2, 2))


if __name__ == "__main__":
    unittest.main()
