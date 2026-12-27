# -*- coding: utf-8 -*-
"""Blok dili ve yorumlayıcısı, sürüş dersleri, arıza oyunu: sunucusuz.   python3 -m unittest tests.test_blok"""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ariza_oyunu  # noqa: E402
import blok  # noqa: E402
import ders  # noqa: E402

I = lambda cm: {"b": "ileri", "cm": cm}                       # noqa: E731,E741


class Araba:
    """Basit araç: gaz → hız (gecikmeli), direksiyon → dönüş. duvar: önündeki engelin x'i."""

    def __init__(self, duvar=None, takili=False):
        self.x = self.y = self.aci = self.v = self.yol = self.t = 0.0
        self.duvar, self.takili, self.en_gaz = duvar, takili, 0.0

    def olc(self):
        on = None if self.duvar is None or abs(self.aci) > 0.8 else max(0.0, self.duvar - self.x)
        return {"hiz": self.v, "yol": round(self.yol / 0.047) * 0.047, "yon": math.degrees(self.aci), "on": on if on is not None and on < 1.5 else None, "arka": None, "asistan": "free"}

    def adim(self, t, s, dt=0.05):
        self.en_gaz = max(self.en_gaz, abs(t))
        h = 0.0 if self.takili else t * 1.2
        self.v += (max(-0.45 * dt, min(0.45 * dt, h - self.v)) if abs(h) < abs(self.v) else (h - self.v) * dt / 0.3)
        self.aci += self.v * dt * 1.353 * s
        self.x, self.y, self.yol, self.t = self.x + self.v * dt * math.cos(self.aci), self.y + self.v * dt * math.sin(self.aci), self.yol + abs(self.v) * dt, self.t + dt


def kos(bloklar, araba=None, sn=120, **k):
    a = araba or Araba()
    q = blok.Kosucu(blok.denetle({"bloklar": bloklar}), 1.2, **k)
    q.isiklar = []
    while not q.bitti and a.t < sn:
        t, s = q.adim(a.olc(), a.t)
        if q.isik and (not q.isiklar or q.isiklar[-1] is not q.isik):
            q.isiklar.append(q.isik)
        a.adim(t, s)
    return a, q


class Dil(unittest.TestCase):
    def test_gecerli(self):
        p = {"bloklar": [I(100), {"b": "tekrar", "kez": 3, "ic": [{"b": "eger", "cm": 60, "ic": [{"b": "dur"}], "degilse": [I(20)]}]}], "fazla": 1}
        self.assertEqual(blok.denetle(p)["bloklar"][0], I(100))
        self.assertNotIn("fazla", blok.denetle(p))
        self.assertEqual(blok.denetle({"bloklar": [{**I(50), "no": 9, "kod": "import os"}]}), {"bloklar": [I(50)]})

    def test_gecersiz(self):
        ic = lambda n: {"b": "tekrar", "kez": 2, "ic": [ic(n - 1)] if n else []}      # noqa: E731
        kotu = [None, [], {}, {"bloklar": []}, {"bloklar": "x"}, *({"bloklar": [b]} for b in (
            None, {"b": "ates"}, {"b": ["ileri"]}, I(0), I(501), I(True), I("10"), I(float("nan")), I(float("inf")), {"b": "don", "yon": "geri", "derece": 90}, {"b": "don", "yon": "sol", "derece": 720},
            {"b": "bekle", "sn": 0}, {"b": "isik", "renk": "#fff"}, {"b": "isik", "renk": []}, {"b": "hiz", "hiz": "turbo"}, {"b": "hiz", "hiz": {}}, {"b": "tekrar", "kez": 11, "ic": []}, {"b": "tekrar", "kez": 2, "ic": 5}, ic(4)))]
        for k in kotu:
            with self.assertRaises(blok.ProgramHatasi, msg=str(k)[:80]):
                blok.denetle(k)
        with self.assertRaises(blok.ProgramHatasi):
            blok.denetle({"bloklar": [{"b": "sondur"}] * 101})
        with self.assertRaises(blok.ProgramHatasi):           # 10 × 10 × 20: bitmek bilmeyen program
            blok.denetle({"bloklar": [{"b": "tekrar", "kez": 10, "ic": [{"b": "tekrar", "kez": 10, "ic": [{"b": "sondur"}] * 20}]}]})


class Yorum(unittest.TestCase):
    def test_mesafe_ve_donus(self):
        a, q = kos([I(200)])
        self.assertAlmostEqual(a.x, 2.0, delta=0.12)
        self.assertEqual(q.bitti, ("Program bitti", True))
        for derece in (45, 90, 180):
            a, q = kos([{"b": "don", "yon": "sol", "derece": derece}])
            self.assertAlmostEqual(math.degrees(a.aci), -derece, delta=8)
        a, q = kos([{"b": "geri", "cm": 60}])
        self.assertAlmostEqual(a.x, -0.6, delta=0.12)
        self.assertAlmostEqual(q.x, a.x, delta=0.08)          # ekrandaki iz geri gidişi de bilir

    def test_kullanicinin_ornegi(self):
        """1 metre git, engel varsa dur, ışığı yak."""
        p = [I(100), {"b": "eger", "cm": 80, "ic": [{"b": "dur"}], "degilse": []}, {"b": "isik", "renk": "beyaz"}]
        a, q = kos(p)
        self.assertEqual((q.bitti[1], len(q.isiklar)), (True, 1))
        a, q = kos(p, Araba(duvar=1.6))
        self.assertEqual(len(q.isiklar), 0)
        self.assertIn("dur", q.bitti[0])

    def test_engele_carpmaz(self):
        for hiz in ("yavas", "orta"):
            a, q = kos([{"b": "hiz", "hiz": hiz}, I(500)], Araba(duvar=1.4))
            self.assertGreater(1.4 - a.x, 0.25, hiz)
            self.assertEqual(q.not_, "Önü kapalı, durdu")
        a, q = kos([{"b": "engele", "cm": 60}], Araba(duvar=2.5))
        self.assertAlmostEqual(2.5 - a.x, 0.6, delta=0.08)

    def test_hiz_siniri(self):
        a, _ = kos([{"b": "hiz", "hiz": "orta"}, I(300)], hiz_ust="yavas")
        self.assertLess(a.en_gaz, 0.45)
        a, _ = kos([{"b": "hiz", "hiz": "orta"}, I(300)])
        self.assertLessEqual(a.en_gaz, 0.6)

    def test_takilan_arac_ve_eksik_olcum(self):
        a, q = kos([I(100)], Araba(takili=True))
        self.assertEqual(q.bitti, ("Araç ilerlemiyor", False))
        q = blok.Kosucu(blok.denetle({"bloklar": [{"b": "don", "yon": "sag", "derece": 90}]}), 1.2)
        for i in range(100):
            g, _ = q.adim({"hiz": 0.0, "yol": 0.0, "yon": None}, i * 0.05)
            self.assertEqual(g, 0.0)
        self.assertEqual(q.bitti, ("Araç dönüşünü ölçemiyor", False))

    def test_calisan_blogun_sirasi(self):
        a = Araba()
        q = blok.Kosucu(blok.denetle({"bloklar": [{"b": "tekrar", "kez": 2, "ic": [{"b": "sondur"}, {"b": "bekle", "sn": 1}]}, {"b": "bekle", "sn": 1}]}), 1.2)
        no = []
        while not q.bitti:
            a.adim(*q.adim(a.olc(), a.t))
            if q.no is not None and (not no or no[-1] != q.no):
                no.append(q.no)
        self.assertEqual(no, [1, 2, 1, 2, 3])      # içi olan blok hemen ilk içtekine geçer


class Dersler(unittest.TestCase):
    def kos(self, ad, izle):
        """izle: [(sn, hız, dönüş hızı °/sn)]; arka: duvar x = 0'da, araç 1,5 m önünde."""
        d, t, yol, yon, x = ders.Ders(ad), 0.0, 0.0, 0.0, 1.5
        v = 0.0
        for sn, hedef, w in izle:
            v0 = v
            for i in range(int(sn / 0.05)):
                v = v0 + (hedef - v0) * (i + 1) / int(sn / 0.05)
                t, yol, yon, x = t + 0.05, yol + abs(v) * 0.05, yon + w * 0.05, x + v * 0.05
                if not d.adim({"v": v, "yol": yol, "yon": yon, "arka": x if x < 1.5 else None, "asistan": self.asistan}, t):
                    return d.sonuc
        return d.sonuc

    asistan = "free"

    def test_fren(self):
        s = self.kos("fren", [(1, 1.1, 0), (1, 1.1, 0), (1.5, 0, 0), (1, 0, 0)])
        self.assertTrue(s["gecti"], s)
        s = self.kos("fren", [(1, 1.1, 0), (1, 1.1, 0), (0.35, 0, 0), (1, 0, 0)])
        self.assertFalse(s["gecti"])
        self.assertGreater(s["olculen"][0]["deger"], ders.FREN_SERT)
        self.asistan = "brake"
        self.assertIn("asistan", self.kos("fren", [(1, 1.1, 0), (1, 1.1, 0), (1.5, 0, 0), (1, 0, 0)])["neden"])

    def test_slalom(self):
        s = self.kos("slalom", [(1, 0.6, 0), (1, 0.6, 20), (1.6, 0.6, -25), (1.6, 0.6, 25), (1.6, 0.6, -25), (1, 0.6, 20), (1, 0, 0), (2, 0, 0)])
        self.assertTrue(s["gecti"], s)
        s = self.kos("slalom", [(1, 0.6, 0), (3, 0.6, 0), (1, 0, 0), (2, 0, 0)])
        self.assertEqual((s["gecti"], s["olculen"][0]["deger"]), (False, 0))

    def test_park(self):
        s = self.kos("park", [(0.5, -0.4, 0), (2.25, -0.4, 0), (0.5, 0, 0), (3, 0, 0)])
        self.assertTrue(s["gecti"], s)
        s = self.kos("park", [(0.5, -0.4, 0), (1.5, -0.4, 0), (0.5, 0, 0), (3, 0, 0)])
        self.assertIn("Uzakta", s["neden"])

    def test_sure_ve_kopma(self):
        d = ders.Ders("fren")
        d.adim({"v": 0, "yol": 0, "yon": 0}, 0)
        self.assertFalse(d.adim({"v": 0, "yol": 0, "yon": 0}, 181))
        d = ders.Ders("park")
        self.assertFalse(d.adim({"v": None, "yol": 0, "yon": 0}, 0))


class Oyun(unittest.TestCase):
    DTC = {k: ("metin", "U") for a in ariza_oyunu.ARIZA.values() for k in a[1]}

    def test_her_ariza_bulunabilir(self):
        """Aynı kodu veren iki arıza en az bir ölçümde ayrılır: şans gerekmez."""
        a = ariza_oyunu.ARIZA
        for k in a:
            self.assertLessEqual(set(a[k][2]), set(ariza_oyunu.OLC))
            for j in a:
                if k < j:
                    self.assertTrue(a[k][1] != a[j][1] or a[k][2] != a[j][2], (k, j))

    def test_puan(self):
        o = ariza_oyunu.ArizaOyunu(self.DTC, sec=lambda l: "servo")
        self.assertIsNotNone(o.tahmin("servo"))
        o.basla()
        self.assertNotIn("servo_guc", str([x for x in o.ozet()["olcumler"] if "deger" in x]))
        for n in ("servo6", "servo_sinyal", "servo6", "pil"):
            o.olc(n)
        self.assertEqual(o.puan(), 92)
        o.tahmin("servo_guc")
        self.assertEqual((o.puan(), o.sonuc), (67, None))
        self.assertIsNone(o.ozet()["sonuc"])                  # yanıt bitmeden sızmaz
        o.tahmin("servo")
        self.assertEqual(o.ozet()["sonuc"]["id"], "servo")
        self.assertIsNotNone(o.olc("can"))
        for kotu in (None, [], "yok"):
            self.assertIsNotNone(o.tahmin(kotu))

    def test_ayni_ariza_ust_uste_gelmez(self):
        o = ariza_oyunu.ArizaOyunu(self.DTC)
        once = None
        for _ in range(40):
            o.basla()
            self.assertNotEqual(o.gizli, once)
            once = o.gizli

    def test_kodlar_gercek_tabloda(self):
        metin = (Path(__file__).resolve().parent.parent / "zifyr.py").read_text(encoding="utf-8")
        for k in self.DTC:
            self.assertIn(f'"{k}": (', metin)


if __name__ == "__main__":
    unittest.main()
