# -*- coding: utf-8 -*-
"""Müzikli ışık gösterisi: çakma sınırı çizilen karelerde ölçülür, eş zaman, uyarıların önceliği ve telefondaki dizi hazırlayıcı."""
import json
import random
import shutil
import subprocess
import unittest
from pathlib import Path

import isik_gosteri as G
from tests.test_isik_merkez import Taban, bolge

STATIC = Path(__file__).resolve().parent.parent / "static"
KIM = "sinama-telefonu"


def cakma(seri):
    """Herhangi bir saniyeye sığan tam çakma (%10'dan büyük artış ve ardından düşüş) sayısının en çoğu."""
    yon, dip, tepe, L, bas = 0, seri[0][1], seri[0][1], [], seri[0][0]
    for t, x in seri:
        if yon <= 0:
            if x < dip:
                dip, bas = x, t
            elif x > dip + 0.1:
                yon, tepe = 1, x
        if yon > 0:
            if x > tepe:
                tepe = x
            elif x < tepe - 0.1:
                yon, dip = -1, x
                L.append((bas, t))
                bas = t
    return max((sum(a <= p and q < a + 1 for p, q in L) for a, _ in L), default=0)


class Temizle(unittest.TestCase):
    def test_bozuk_dizi_reddedilir(self):
        for d in (None, {}, {"sure": 5000}, {"sure": "5", "olay": []}, {"sure": float("nan"), "olay": []}, {"sure": 700_000, "olay": []},
                  {"sure": 5000, "olay": [[0, 200, 9, "vur", 50]]}, {"sure": 5000, "olay": [[0, 200, 0, "yok", 50]]},
                  {"sure": 5000, "olay": [[0, 200, 0, "vur"]]}, {"sure": 5000, "olay": [[True, 200, 0, "vur", 50]]}):
            with self.assertRaises(ValueError):
                G.temizle(d)

    def test_sik_ve_ust_uste_atilir(self):
        o, _, n = G.temizle({"sure": 5000, "olay": [[0, 200, 0, "vur", 90], [50, 200, 2, "vur", 90], [200, 200, 4, "vur", 90], [100, 300, 0, "vur", 90], [400, 200, 0, "vur", 500]]})
        self.assertEqual([(x[0], x[2], x[4]) for x in o], [(0, 0, 0.9), (50, 2, 0.9), (400, 0, 1.0)])
        self.assertEqual(n, 2)


class Oynat(Taban):
    def setUp(self):
        super().setUp()
        p = self.p
        p.locked, p.power.state, p.battery.pct, p.battery.state = False, "on", 80, "ok"

    def ver(self, is_, **k):
        return self.m.mesaj({"is": is_, "kim": KIM, **k})

    def baslat(self, olay, sure=20_000, bas=None):
        y = self.ver("gosteriYukle", dizi={"sure": sure, "olay": olay})
        self.assertTrue(y["tamam"], y)
        y = self.ver("gosteriBasla", bas=(self.t if bas is None else bas) * 1000)
        self.assertTrue(y["tamam"], y)

    def oynat(self, sn, her=None):
        out = []
        for i in range(int(round(sn * 50))):
            self.t += 0.02
            if her:
                her(i)
            self.m.adim(self.t)
            out.append((self.t, self.kare()[1]))
        return out

    def olc(self, kareler):
        n = len(self.show.px)
        for i in range(0, n, 3):
            self.assertLessEqual(cakma([(t, max(k[i])) for t, k in kareler]), 3, self.show.px[i])
        self.assertLessEqual(cakma([(t, sum(max(c) for c in k) / n) for t, k in kareler]), 3)

    def test_en_kotu_dizide_de_saniyede_uc(self):
        r = random.Random(4)
        olay = [[r.randrange(0, 12_000), r.randrange(120, 500), r.randrange(5), r.choice(G.TIP), 100] for _ in range(900)]
        self.baslat(olay, 12_000)
        k = self.oynat(12)
        self.assertGreater(max(max(c) for _, f in k for c in f), 0.8)
        self.olc(k)

    def test_saat_sicrasa_ve_yeniden_baslasa_da(self):
        olay = [[t, 150, b, "vur", 100] for t in range(0, 19_000, 400) for b in range(5)]
        self.baslat(olay)
        r = random.Random(2)

        def boz(i):
            if i % 9 == 0:
                self.ver("gosteriZaman", bas=(self.t - r.uniform(0, 15)) * 1000)
            if i % 31 == 0:
                self.ver("gosteriDur")
                self.ver("gosteriBasla", bas=(self.t - r.uniform(0, 15)) * 1000)
        k = self.oynat(8, boz)
        n = len(self.show.px)
        self.assertLessEqual(cakma([(t, sum(max(c) for c, q in zip(f, self.show.px) if q[0] == "sill") / n) for t, f in k]), 3)

    def test_vurus_tam_zamaninda(self):
        self.baslat([[1000, 300, 2, "vur", 100]])
        k = self.oynat(2)
        t0 = k[0][0] - 0.02
        L = [(t - t0, max(max(c) for c in bolge(self.show, f, "sill"))) for t, f in k][30:]          # ilk 0,5 sn sürüş ışığından geçiş
        self.assertAlmostEqual(max(L, key=lambda x: x[1])[0], 1.02, delta=0.03)
        self.assertTrue(all(x < 0.1 for t, x in L if not 0.98 < t < 1.32))

    def test_kucuk_kayma_yavas_kapanir(self):
        self.baslat([[1000, 300, 2, "vur", 100]])
        b = self.m.gosteri._bas
        self.ver("gosteriZaman", bas=(b + 0.1) * 1000)
        self.oynat(0.2)
        self.assertLess(self.m.gosteri._bas - b, 0.03)
        self.oynat(1.5)
        self.assertAlmostEqual(self.m.gosteri._bas, b + 0.1, delta=0.03)
        self.m.mesaj({"is": "gosteriZaman", "kim": "baska-telefon", "bas": 0})
        self.assertAlmostEqual(self.m.gosteri._hedef, b + 0.1)

    def test_telefon_giderse_ve_parca_bitince_soner(self):
        self.baslat([[0, 300, 2, "vur", 100]])
        self.oynat(4.9)
        self.assertTrue(self.m.gosteri.acik)
        self.oynat(0.3)
        self.assertEqual((self.m.gosteri.acik, self.m.gosteri.neden), (False, "telefon bağlantısı kesildi"))
        self.baslat([[0, 300, 2, "vur", 100]], 2000)
        self.oynat(2.1)
        self.assertEqual((self.m.gosteri.acik, self.m.gosteri.neden), (False, None))

    def test_surus_ve_uyari_bitirir(self):
        for ad, v, eski in (("v", 1.0, 0.0), ("ariza", "x", None), ("locked", True, False), ("_shown", "stop", "free"), ("service", True, False)):
            self.baslat([[0, 5000, b, "sabit", 100] for b in range(5)])
            self.oynat(0.1)
            setattr(self.p, ad, v)
            self.oynat(0.02)
            self.assertFalse(self.m.gosteri.acik, ad)
            self.assertFalse(self.ver("gosteriBasla", bas=self.t * 1000)["tamam"], ad)
            setattr(self.p, ad, eski)
        self.p.yardim.dortlu.neden.update(elle=1)
        self.assertFalse(self.ver("gosteriBasla", bas=self.t * 1000)["tamam"])

    def test_uyarilar_ayni_karede_ustun_burun_altina_dokunmaz(self):
        self.baslat([[0, 5000, b, "sabit", 100] for b in range(5)])
        self.oynat(1)
        for d in ({"brake": True}, {"dortlu": True}, {"sinyal": 1}, {"stage": "stop"}, {"stage": "brake"}):
            a, b = self.kare(**d)
            self.assertTrue(a == b, d)
        a, b = self.kare()
        self.assertFalse(a == b)
        self.assertTrue(bolge(self.show, a, "intake") == bolge(self.show, b, "intake"))
        self.show.encode(b)
        self.assertTrue(all(h["amps"] <= h["max"] + 0.01 for h in self.show.line_amps))

    def test_baska_telefon_karismaz(self):
        self.baslat([[0, 300, 2, "vur", 100]])
        y = self.m.mesaj({"is": "gosteriBasla", "kim": "baska-telefon", "bas": self.t * 1000})
        self.assertIn("Başka bir telefon", y["yazi"])
        self.m.mesaj({"is": "gosteriDur", "kim": "baska-telefon"})
        self.assertTrue(self.m.gosteri.acik)

    def test_saat_yaniti(self):
        self.assertEqual(self.m.mesaj({"is": "saat", "i": 7}), {"type": "isikSaat", "i": 7, "saat": self.t * 1000})


@unittest.skipUnless(shutil.which("node"), "node yok")
class Hazirlayici(unittest.TestCase):
    def js(self, kod):
        kaynak = f"import * as C from {json.dumps((STATIC / 'gosteri-cekirdek.js').as_uri())};\n{kod}"
        y = subprocess.run(["node", "--input-type=module", "-e", kaynak], capture_output=True, text=True, timeout=60)
        self.assertEqual(y.returncode, 0, y.stderr[-600:])
        return json.loads(y.stdout)

    def test_ornek_parcanin_vuruslari_bulunur(self):
        d = self.js("const p = C.ornekParca(); console.log(JSON.stringify(C.hazirla(p.ses, p.hz)));")
        self.assertEqual(d["sure"], 16_000)
        bas = [x[0] for x in d["olay"] if x[2] == 2]
        self.assertGreaterEqual(len(bas), 24)                # 28 davul vuruşu var, yarım saniyede bir
        self.assertTrue(all(min(t % 500, 500 - t % 500) <= 60 for t in bas), bas)
        self.assertEqual(G.temizle(d)[2], 0)                 # araç hiçbirini atmaz: iki taraf aynı kuralı uygular
        self.assertLess(max(len(json.dumps(d)), 1), 200_000)

    def test_hizli_gurultu_ve_sessizlik(self):
        for kod in ("const s = new Float32Array(441000); for (let i = 0; i < s.length; i++) s[i] = (i % 2205 < 300 ? 1 : 0) * Math.sin(i * 0.02 + i * i);",
                    "const s = new Float32Array(441000);", "const s = Float32Array.from({length: 441000}, (_, i) => 0.3 * Math.sin(i / 40));"):
            d = self.js(kod + "console.log(JSON.stringify(C.hazirla(s, 22050)));")
            self.assertTrue(d["olay"])
            self.assertEqual(G.temizle(d)[2], 0)

    def test_ekle(self):
        d = self.js("""let o = []; const y = []; for (const x of [[1000, 250, 0, 'vur', 90], [1050, 250, 2, 'vur', 90], [1200, 250, 4, 'vur', 90], [1100, 250, 0, 'vur', 90], [600, 1500, 0, 'nefes', 90]]) {
          const r = C.ekle(o, x, 5000); if (r.olay) o = r.olay; y.push(r.hata || 'tamam'); } console.log(JSON.stringify([y, o]));""")
        self.assertEqual(d[0], ["tamam", "tamam", "sik", "dolu", "tamam"])
        self.assertEqual([x[:3] for x in d[1]], [[600, 400, 0], [1000, 250, 0], [1000, 250, 2]])

    def test_saat_farki_en_kisa_yola_guvenir(self):
        self.assertEqual(self.js("console.log(JSON.stringify(C.saatFarki([[0, 200, 5150], [300, 320, 5310], [400, 500, 5490]])));"), {"fark": 5000, "yol": 20})


if __name__ == "__main__":
    unittest.main()
