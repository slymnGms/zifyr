# -*- coding: utf-8 -*-
"""İki turu üst üste koyma ve bölüm hesabı: örnek ölçüm kayıtlarıyla. Gerçek araç kaydıyla denenmedi."""
import json
import math
import tempfile
import unittest
from pathlib import Path

import tests.ortak  # noqa: F401  (yol ve veri klasörü)
import bolum
import tur_kiyas
from tests import olcum_ornek as O

HIZLI, YAVAS = (lambda u: 2.0), (lambda u: 1.0 if 1 / 3 <= u < 2 / 3 else 2.0)
L = 2 * math.pi * O.R


class Kiyas(unittest.TestCase):
    def setUp(self):
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)
        self.k = Path(k.name)
        (self.k / "tur").mkdir()
        self.D = tur_kiyas.Depo(self.k / "tur", self.k, O.oku)

    def yaz(self, ad="a", turlar=(HIZLI, YAVAS), gecis_yaz=True, **kw):
        g = O.yaz(self.k / f"{ad}.jsonl.gz", turlar, **kw)
        if gecis_yaz:
            import tur
            with open(self.k / "tur" / f"{ad}.jsonl", "w") as f:
                for t in g:
                    f.write(json.dumps({"olay": "gecis", "yon": "dogru", "zaman": tur.simdi_utc(kw.get("basla", 1766500000.0) + t)}) + "\n")
                f.write('{"olay": "gec')
        return g

    def test_turlar_ve_sureleri(self):
        g = self.yaz()
        d = self.D.liste()
        self.assertEqual(d["bozuk"], 0)
        T = d["surusler"][0]["turlar"]
        self.assertEqual([x["no"] for x in T], [1, 2])       # sonu kayıtta olmayan 3. tur listede yok
        for x, a, b in zip(T, g, g[1:]):
            self.assertAlmostEqual(x["sure_ms"], (b - a) * 1000, delta=3)

    def test_gecis_dosyasi_yoksa_kaba_sinir(self):
        g = self.yaz(gecis_yaz=False)
        K = self.D.ac(self.k / "a.jsonl.gz")
        self.assertFalse(K.turlar[0]["kesin"])
        self.assertAlmostEqual(K.turlar[0]["t1"] - K.turlar[0]["t0"], g[1] - g[0], delta=0.11)      # iki uçta en çok birer örnek

    def test_fark_yavas_bolumde_buyur(self):
        self.yaz()
        d = self.D.karsilastir("a:0", "a:1")
        n = tur_kiyas.NOKTA
        kayip = L / 3 * (1 / 1.0 - 1 / 2.0)
        self.assertEqual(len(d["fark"]), n + 1)
        self.assertAlmostEqual(d["fark"][n // 3 - 3], 0, delta=0.05)
        self.assertAlmostEqual(d["fark"][n // 2], kayip / 2, delta=0.08)
        self.assertAlmostEqual(d["fark"][-1], kayip, delta=0.02)
        self.assertAlmostEqual(d["fark"][-1] * 1000, d["b"]["sure_ms"] - d["a"]["sure_ms"], delta=2)
        self.assertAlmostEqual(d["bolum"][1]["b"] - d["bolum"][1]["a"], kayip * 1000, delta=80)
        self.assertEqual(d["b"]["v"][n // 2], 1.0)
        self.assertEqual(sum(x["a"] for x in d["bolum"]), d["a"]["sure_ms"])

    def test_iki_ayri_surus_ve_ters_sira(self):
        self.yaz("a", (HIZLI,))
        self.yaz("b", (YAVAS,), basla=1766600000.0)
        x, y = self.D.karsilastir("a:0", "b:0"), self.D.karsilastir("b:0", "a:0")
        self.assertGreater(x["fark"][-1], 1)
        self.assertEqual(x["fark"][-1], -y["fark"][-1])

    def test_patinaj_yolu_uzatir_olcek_duzeltir(self):
        """Tekerin %10 fazla ölçtüğü tur kendi uzunluğuna ölçeklenir: aynı sürülen iki turda fark sıfır kalır."""
        self.yaz(turlar=(HIZLI, HIZLI), olcek=(1.0, 1.1))
        d = self.D.karsilastir("a:0", "a:1")
        self.assertEqual(d["boyFarki"], 9)
        self.assertLess(max(map(abs, d["fark"])), 0.06)

    def test_iz_konumdan_ve_donusten(self):
        """Daire pist: iki yoldan da aynı biçim çıkar; sağa dönüş ikisinde de sağa çizilir."""
        self.yaz("a", (HIZLI,))
        self.yaz("b", (HIZLI,), konum=False, basla=1766600000.0)
        d = self.D.karsilastir("a:0", "b:0")
        for T in (d["a"], d["b"]):
            p = T["iz"][tur_kiyas.NOKTA // 2]
            self.assertAlmostEqual(math.hypot(*p), 2 * O.R, delta=0.15)
            self.assertGreater(p[1], 3.5)                    # sağa dönen pist sağda kalır

    def test_bozuk_ve_eksik_kayit(self):
        g = self.yaz()
        (self.k / "bozuk.jsonl.gz").write_bytes(b"gzip degil")
        self.yaz("c", (HIZLI, HIZLI), basla=1766600000.0, bosluk=(g[0] + 1, g[0] + 3))
        d = self.D.liste()
        self.assertEqual(d["bozuk"], 1)
        self.assertEqual(len(d["surusler"]), 2)
        with self.assertRaisesRegex(tur_kiyas.Hata, "boşluk"):
            self.D.karsilastir("a:0", "c:0")
        for q in ("yok:0", "a:9", "a:x", "../a:0", ""):
            with self.assertRaises(tur_kiyas.Hata, msg=q):
                self.D.karsilastir("a:0", q)

    def test_olculmeyen_yol_uydurulmaz(self):
        self.yaz()
        bas, S = O.oku(self.k / "a.jsonl.gz")
        for s in S:
            s[O.ALAN.index("yol")] = None
        with self.assertRaisesRegex(tur_kiyas.Hata, "yol ölçülmemiş"):
            tur_kiyas.Kayit(bas, S).ornekle(0)

    def test_tur_yoksa_bos(self):
        self.assertEqual(self.D.liste(), {"surusler": [], "bozuk": 0})


class BolumHesabi(unittest.TestCase):
    def test_es_yol(self):
        T = [i * 0.1 for i in range(101)]
        Y = [t if t < 5 else 5 + 2 * (t - 5) for t in T]     # 5 sn 1 m/sn, 5 sn 2 m/sn: 15 m
        self.assertEqual([round(x, 2) for x in bolum.es_yol(T, Y, 0, 10, 3)], [5.0, 2.5, 2.5])

    def test_geri_kayma_bolumu_bozmaz(self):
        T, Y = [0, 1, 2, 3, 4, 5], [0, 2, 1.5, 3, 4.5, 6]
        b = bolum.es_yol(T, Y, 0, 5, 3)
        self.assertAlmostEqual(sum(b), 5)
        self.assertTrue(all(x > 0 for x in b))

    def test_yol_yoksa_none(self):
        self.assertEqual(bolum.es_yol([0, 1], [0, 0], 0, 1, 3), [None] * 3)
        self.assertEqual(bolum.es_yol([], [], 0, 1, 3), [None] * 3)

    def test_olasi_en_iyi(self):
        self.assertEqual(bolum.ozetle([[3, 5, 4], [4, 4, 4]]), ([3, 4, 4], 11))
        self.assertEqual(bolum.ozetle([[3, None, 4], [2, None, 5]]), ([2, None, 4], None))      # hiç ölçülmeyen bölüm: toplam yok
        self.assertEqual(bolum.ozetle([[3, None, 4], [4, 5, 5]]), ([3, 5, 4], 12))
        self.assertEqual(bolum.ozetle([]), ([], None))

    def test_isaret_sirasi_ve_kacan_levha(self):
        turlar = [(0, 10, {13: 3.0, 14: 7.0}), (10, 20, {14: 16.5})]
        sira = bolum.isaret_sirasi(turlar)
        self.assertEqual(sira, [13, 14])
        self.assertEqual(bolum.isaretten(10, 20, turlar[1][2], sira), [None, None, 3.5])


if __name__ == "__main__":
    unittest.main()
