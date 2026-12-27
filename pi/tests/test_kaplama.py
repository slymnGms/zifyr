# -*- coding: utf-8 -*-
"""Kaplama şablonu: ağızlar kapanmaz, ölçü 1:1, renk ve marka sınırı, denetim çizgisi (../kaplama.py)."""
import copy
import math
import re
import sys
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duzlem as dz  # noqa: E402
import kaplama as kp  # noqa: E402

DOLU = {"zemin": "siyah", "katman": [
    {"desen": "serit", "renk": "gri", "x": 0, "en": 80, "ara": 80}, {"desen": "kusak", "renk": "acik", "ust": 90},
    {"desen": "egik", "renk": "kirmizi", "yer": "iki", "z": 60, "en": 40, "ara": 3}, {"desen": "numara", "renk": "gri", "yer": "iki", "z": 60, "boy": 90, "no": 88},
    {"desen": "yazi", "renk": "acik", "yer": "kaput", "z": 0, "boy": 60}]}


def ucgenler(t):
    """Folyoların uzaydaki üçgenleri, yüzeyin tam üstünde."""
    v = kp.veri()
    for f in kp.uygula(kp.oku(t)):
        for ad, i, parca in f["yuz"]:
            U = v["panel"][ad]["yuz"][i]["u"]
            for ti, c in parca:
                q = [U[ti].uzay(p) for p in c]
                for a, b in zip(q[1:], q[2:]):
                    yield f["renk"], q[0], a, b


def isin(o, d, a, b, c):
    """o + s·d doğrusunun üçgeni deldiği s (Möller–Trumbore) ya da None."""
    e, f = [y - x for x, y in zip(a, b)], [y - x for x, y in zip(a, c)]
    h = kp._carp(d, f)
    k = kp._nokta(e, h)
    if abs(k) < 1e-9:
        return None
    s = [x - y for x, y in zip(o, a)]
    u = kp._nokta(s, h) / k
    q = kp._carp(s, e)
    w = kp._nokta(d, q) / k
    return kp._nokta(f, q) / k if u >= 0 and w >= 0 and u + w <= 1 else None


class Agizlar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.uc = list(ucgenler(DOLU))

    def kapali(self, uc):
        """Üstü örtülen ağızlar. Işın ağzın her sınama noktasından, bakış yönünde iki tarafa 6 mm gider."""
        izgara = {}
        for _, *t in uc:
            lo, hi = [int(min(p[k] for p in t) // 25) for k in range(3)], [int(max(p[k] for p in t) // 25) for k in range(3)]
            for x in range(lo[0], hi[0] + 1):
                for y in range(lo[1], hi[1] + 1):
                    for z in range(lo[2], hi[2] + 1):
                        izgara.setdefault((x, y, z), []).append(t)
        out = set()
        for a in kp.veri()["agiz"]:
            for n in a["n"]:
                hucre = {tuple(int((q + s * d) // 25) for q, d in zip(n, a["d"])) for s in (-6, 0, 6)}
                for t in (t for h in hucre for t in izgara.get(h, ())):
                    s = isin(n, a["d"], *t)
                    if s is not None and abs(s) <= 6:
                        out.add((a["tur"], a["ad"]))
        return out

    def test_en_dolu_tasarim_hicbir_agzi_kapatmaz(self):
        self.assertEqual(self.kapali(self.uc), set())

    def test_butun_agizlar_listede(self):
        say = {}
        for a in kp.veri()["agiz"]:
            say[a["tur"]] = say.get(a["tur"], 0) + 1
            self.assertGreaterEqual(len(a["n"]), 1)
            self.assertAlmostEqual(math.hypot(*a["d"]), 1, places=2)
        self.assertEqual(say["sensor"], 12)
        self.assertEqual(say["kamera"], 2)
        self.assertEqual(say["dugme"], 1)
        self.assertGreaterEqual(say["isik"], 30)
        self.assertGreaterEqual(say["hava"], 15)

    def test_sinama_gercekten_yakalar(self):
        """Ağzın üstüne elle konan folyo yakalanmalı: ışın testi kör değil."""
        for tur in ("sensor", "kamera", "isik", "hava"):
            a = next(x for x in kp.veri()["agiz"] if x["tur"] == tur)
            n, d = a["n"][0], a["d"]
            e = kp._carp(d, (0, 1, 0) if abs(d[1]) < .9 else (1, 0, 0))
            f = kp._carp(d, e)
            uc = [("siyah", *[tuple(x + 9 * (c * p + s * q) for x, p, q in zip(n, e, f)) for c, s in ((1, 0), (-.5, .8), (-.5, -.8))])]
            self.assertIn((tur, a["ad"]), self.kapali(uc))

    def test_kirmizi_stopa_yaklasmaz(self):
        s = kp.veri()["stop"]
        t = {"zemin": "siyah", "katman": [{"desen": "serit", "renk": "kirmizi", "x": 0, "en": 80, "ara": 0}]}
        for renk, *u in ucgenler(t):
            if renk == "kirmizi":
                m = [sum(p[k] for p in u) / 3 for k in range(3)]
                f = [x - y for x, y in zip(m, s["yer"])]
                boy = kp._nokta(f, s["yon"])
                if abs(boy) < 30:
                    self.assertGreater(math.sqrt(max(0, kp._nokta(f, f) - boy ** 2)), s["kirmizi_mm"] * .97)


class Olcu(unittest.TestCase):
    def test_yuzler_bire_bir(self):
        """Her üçgenin düzlemdeki kenarı uzaydaki kenarıyla aynı boyda (dosyada yazan kaymadan çok değil)."""
        import json
        v = json.loads(kp.VERI.read_text(encoding="utf-8"))
        self.assertLessEqual(v["en_cok_kayma_mm"], 1.2)
        for p in v["panel"].values():
            for y in p["yuz"]:
                for u in y["u"]:
                    for i in range(3):
                        a, b = u[i], u[(i + 1) % 3]
                        self.assertAlmostEqual(math.dist(a[:2], b[:2]), math.dist(a[2:], b[2:]), delta=v["en_cok_kayma_mm"] + .05)

    def test_yuz_aynalanmaz(self):
        for p in kp.veri()["panel"].values():
            for y in p["yuz"]:
                self.assertTrue(all(dz.alan(c) > 0 for _, c in y["p"]))

    def test_sayfadaki_alan_folyo_alani(self):
        t = kp.oku({"zemin": "gri", "katman": []})
        cevre = sum(-dz.alan(q[1]) if q[0] == "kes" else 0 for s in kp.sayfalar(t) for q in s["cizim"]) / 100      # y aşağı: işaret ters
        asil = kp.alan_cm2(kp.uygula(t)[0])
        self.assertGreaterEqual(cevre, asil * .998)
        self.assertLess(cevre, asil * 1.03)                  # fark: bölünen yüzlerin bindirmesi

    def test_kesim_sayfadan_tasmaz_denetime_degmez(self):
        for s in kp.sayfalar(kp.oku(DOLU)):
            for q in s["cizim"]:
                if q[0] in ("kes", "kilavuz"):
                    x0, y0, x1, y1 = dz._kutu(q[1])
                    self.assertTrue(x0 >= 9 and x1 <= 201 and y0 >= 20 and y1 <= 297 - 30, (s["baslik"], x0, y0, x1, y1))

    def test_parcalar_ust_uste_binmez(self):
        for s in kp.sayfalar(kp.oku({"zemin": "siyah", "katman": []})):
            dis = [q[1] for q in s["cizim"] if q[0] == "kes" and dz.alan(q[1]) < -400]
            for i, a in enumerate(dis):
                for b in dis[:i] + dis[i + 1:]:
                    orta = [(sum(p[k] for p in a) / len(a)) for k in (0, 1)]
                    if dz.icinde(orta, a) and dz.icinde(orta, b):      # ancak başka bir parçanın deliğindeyse olur
                        self.assertTrue(any(dz.icinde(orta, q[1]) for q in s["cizim"] if q[0] == "kes" and dz.alan(q[1]) > 0), s["baslik"])

    def test_yuz_mm_cizgisi(self):
        sayfa = kp.sayfalar(kp.oku(kp.ORNEK))
        K = 72 / 25.4
        ham = kp.pdf(sayfa)
        self.assertIn(b"/PrintScaling /None", ham)
        akis = [zlib.decompress(x).decode() for x in re.findall(rb"/FlateDecode >>\nstream\n(.*?)\nendstream", ham, re.S)]
        self.assertEqual(len(akis), len(sayfa))
        for ic, s in zip(akis, sayfa):
            boy = [(abs(c - a) / K, abs(d - b) / K) for a, b, c, d in (map(float, m) for m in re.findall(r"w ([\d.]+) ([\d.]+) m ([\d.]+) ([\d.]+) l S", ic))]
            self.assertTrue(any(abs(x - 100) < .001 and y < .001 for x, y in boy) and any(abs(y - 100) < .001 and x < .001 for x, y in boy))
            v = kp.svg(s)
            self.assertIn('width="210mm" height="297mm" viewBox="0 0 210 297"', v)
            ciz = [tuple(map(float, m)) for m in re.findall(r'<line x1="([\d.]+)" y1="([\d.]+)" x2="([\d.]+)" y2="([\d.]+)"', v)]
            self.assertTrue(any(abs(c - a) == 100 for a, _, c, _ in ciz) and any(abs(d - b) == 100 for _, b, _, d in ciz))
        self.assertEqual(ham.count(b"/MediaBox [0 0 595.2756 841.8898]"), len(sayfa))


class Tasarim(unittest.TestCase):
    def bozuk(self, **k):
        t = copy.deepcopy(kp.ORNEK)
        t.update(k)
        with self.assertRaises(ValueError):
            kp.oku(t)

    def test_sinirlar(self):
        self.bozuk(zemin="kirmizi")                          # araç kırmızıya boyanmaz
        self.bozuk(zemin="mavi")
        self.bozuk(katman=[{"desen": "ejderha", "renk": "gri"}])
        self.bozuk(katman=[{"desen": "kusak", "renk": "siyah"}])
        self.bozuk(katman=[{"desen": "kusak", "renk": "kirmizi"}, {"desen": "serit", "renk": "kirmizi"}])
        self.bozuk(katman=[{"desen": "kusak", "renk": "gri", "ust": 500}])
        self.bozuk(katman=[{"desen": "kusak", "renk": "gri", "ust": float("nan")}])
        self.bozuk(katman=[{"desen": "kusak", "renk": "gri"}] * 6)
        self.bozuk(katman=[{"desen": ["kusak"], "renk": "gri"}])
        self.bozuk(zemin="yok", katman=[])
        for d in (None, [], "x", {}):
            with self.assertRaises(ValueError):
                kp.oku(d)

    def test_yazi_yalniz_zifyr(self):
        self.assertEqual({c for c in kp.HARF if c.isalpha()}, set("ZIFYR"))

    def test_her_desen_her_yerde_folyo_verir(self):
        for d, (_, yerler, _a) in kp.DESEN.items():
            for y in yerler or (None,):
                k = {"desen": d, "renk": "acik", **({"yer": y} if y else {}), **({"z": -195} if y == "kuyruk" else {})}
                f = kp.uygula(kp.oku({"zemin": "yok", "katman": [k]}))[0]
                self.assertGreater(kp.alan_cm2(f), 1, (d, y))

    def test_yazi_iki_yandan_duz_okunur(self):
        """Z harfi (yazının başı) sol yanda öne, sağ yanda arkaya düşer: iki yandan da soldan sağa okunur."""
        for yer, isaret in (("sol", 1), ("sag", -1)):
            P = [H for _, H in kp.prizmalar(kp.oku({"zemin": "siyah", "katman": [{"desen": "yazi", "renk": "acik", "yer": yer, "z": 0, "boy": 40}]})["katman"][0])]
            bas, son = ([sum(c * n[2] for n, c in H) / 2 for H in (P[0], P[-1])])      # ilk harfin ve son harfin z yönündeki yeri
            self.assertGreater((bas - son) * isaret, 20)

    def test_bos_desen_soylenir(self):
        o = kp.onizleme(kp.oku({"zemin": "siyah", "katman": [{"desen": "numara", "renk": "acik", "yer": "kuyruk", "z": 200}]}))
        self.assertTrue(o[1]["bos"])
        self.assertFalse(o[0]["bos"])


if __name__ == "__main__":
    unittest.main()
