# -*- coding: utf-8 -*-
"""Pist mimarı (pist_mimari.py): oda taslağından çizilen pist duvara değmez, araç dönebilir, levhalar sanal pistin kurallarına uyar.
Çalıştır:  python3 -m unittest tests.test_pist_mimari"""
import json
import math
import time
import types
import unittest
from pathlib import Path

from tests.asistan_ortak import KIM, Taban, kutu
import isaret          # noqa: E402
import oda_izi         # noqa: E402
import ozellik         # noqa: E402
import pist_mimari as pm      # noqa: E402
import sanal_pist      # noqa: E402
import yaris_yer       # noqa: E402

G = json.loads((Path(pm.__file__).parent / "araclar/zifyr.json").read_text(encoding="utf-8"))["geometry"]
K = isaret.VARSAYILAN["kamera"]


def oda(en, boy, esya=()):
    """en × boy metrelik oda; esya: [(x0, y0, x1, y1)]. Her yer görülmüş sayılır."""
    a, b = round(en * 20), round(boy * 20)
    D = {(x, y) for x in range(a + 1) for y in range(b + 1) if x in (0, a) or y in (0, b)
         or any(x0 <= x / 20 <= x1 and y0 <= y / 20 <= y1 for x0, y0, x1, y1 in esya)}
    return {"nokta": [list(q) for q in D], "bos": oda_izi.satirlar({(x, y) for x in range(a + 1) for y in range(b + 1)} - D), "g": G, "kamera": K}


def yol(p):
    """Planın çizgisi 2 cm aralıkla: (x, y, yön)."""
    c, out = p["cizgi"], []
    for i, a in enumerate(c):
        b = c[(i + 1) % len(c)]
        n = max(1, round(math.dist(a, b) / 0.02))
        t = math.atan2(b[1] - a[1], b[0] - a[0])
        out += [(a[0] + (b[0] - a[0]) * j / n, a[1] + (b[1] - a[1]) * j / n, t) for j in range(n)]
    n, k = len(out), 8
    return [(*out[i][:2], math.atan2(sum(math.sin(out[(i + j) % n][2]) for j in range(-k, k + 1)), sum(math.cos(out[(i + j) % n][2]) for j in range(-k, k + 1)))) for i in range(n)]


class Cizim(unittest.TestCase):
    ODALAR = {"boş oda": oda(5, 4), "köşesi dolu": oda(4.5, 3.5, [(0, 0, 1.2, 1)]), "ortada masa": oda(8, 6, [(3, 2, 4.5, 3.5)]), "dar": oda(6, 2.8)}

    @classmethod
    def setUpClass(cls):
        cls.plan = {ad: pm.ciz(d, 2500) for ad, d in cls.ODALAR.items()}

    def her(self):
        for ad, L in self.plan.items():
            self.assertTrue(L, ad)
            for p in L:
                with self.subTest(oda=ad, zorluk=p["zorluk"]):
                    yield self.ODALAR[ad], p

    def test_govde_duvara_ve_esyaya_degmez(self):
        for d, p in self.her():
            en = 9.9
            for x, y, t in yol(p)[::3]:
                c, s = math.cos(t), math.sin(t)
                for a, b in d["nokta"]:
                    dx, dy = a * 0.05 - x, b * 0.05 - y
                    if abs(dx) + abs(dy) < 1.2:
                        f, r = dx * c + dy * s, -dx * s + dy * c
                        en = min(en, math.hypot(max(-G["rear_m"] - f, 0, f - G["front_m"]), max(abs(r) - G["body_half_m"], 0)))
            self.assertGreater(en, 0.08)

    def test_arac_donebilir(self):
        for _, p in self.her():
            self.assertGreaterEqual(p["dar"], 1.14 * pm.yaricap(G))

    def test_kapali_kendini_kesmez(self):
        for _, p in self.her():
            c = p["cizgi"]
            self.assertLess(math.dist(c[0], c[-1]), 0.35)
            u = [0.0]
            for a, b in zip(c, c[1:]):
                u.append(u[-1] + math.dist(a, b))
            self.assertGreater(min(math.dist(a, b) for i, a in enumerate(c) for j, b in enumerate(c) if 1.7 < u[j] - u[i] < p["boy"] - 1.7), 0.4)

    def test_kolaydan_zora_ve_masanin_cevresinden(self):
        for L in self.plan.values():
            self.assertEqual([p["zorluk"] for p in L], sorted(p["zorluk"] for p in L))
            self.assertTrue(all(1 <= p["zorluk"] <= 10 and p["duzey"] in (1, 2, 3) for p in L))
        self.assertGreater(max(p["boy"] for p in self.plan["ortada masa"]), 18)
        self.assertGreater(max(p["degisim"] for p in self.plan["ortada masa"]), 0)

    def test_isaretler_tablodan_ve_sirayla(self):
        self.assertEqual(pm.NO, sanal_pist.NO)
        for d, p in self.her():
            self.assertEqual([q[0] for q in p["isaret"]], list(pm.NO[:len(p["isaret"])]))
            for _, x, y, _, u in p["isaret"]:
                self.assertGreater(min(math.hypot(a * 0.05 - x, b * 0.05 - y) for a, b in d["nokta"]), 0.08)
                self.assertGreater(min(math.hypot(a - x, b - y) for a, b, _ in yol(p)), 0.25)
        self.assertTrue(any(len(p["isaret"]) == 4 for p in self.plan["boş oda"]))

    def test_sanal_pist_kapilari_gorur_ve_turu_sayar(self):
        """Planı, aracın gerçek tur sayan modülünden geçir: ideal kamera, çizgiyi izleyen araç."""
        for _, p in self.her():
            if not p["isaret"]:
                continue
            y = yaris_yer.Yer(G["front_m"])
            s = sanal_pist.SanalPist(types.SimpleNamespace(), y)
            s.engel = False
            s.ac()
            L, son, t = yol(p), None, 0.0
            bas = round(0.6 * len(L))                        # birinci kapının uzağından
            for q in (L[bas:] + L[:bas]) * 3:
                if son:
                    y.yol(t, math.dist(q[:2], son[:2]), math.remainder(q[2] - son[2], math.tau))
                son, t = q, t + 0.02
                c, si, bul = math.cos(q[2]), math.sin(q[2]), []
                for no, X, Y, a, _ in p["isaret"]:
                    f, r = (X - q[0]) * c + (Y - q[1]) * si - G["front_m"], -(X - q[0]) * si + (Y - q[1]) * c
                    z = f + G["front_m"] - K["ileri_m"]
                    b = math.radians(a) - q[2]
                    if z > 0.15 and abs(r / z) < 320 / K["fx"] and 0.16 * K["fx"] / math.hypot(z, r) > 17:
                        bul.append({"no": no, "x": f, "y": r, "n": [math.cos(b), math.sin(b), 0], "px": 0.16 * K["fx"] / math.hypot(z, r)})
                s.kare(t, bul, t)
                s.adim(t, 0.02)
            self.assertGreaterEqual(s.turlar, 1, s.olay)
            self.assertFalse(s.gecersiz)
            self.assertEqual(s.sayi, len(p["isaret"]))

    def test_gorulmeyen_yer_dolu_sayilir(self):
        d = oda(6, 5)
        d["bos"] = [s for s in d["bos"] if s[0] < 62]         # odanın y > 3,1 m tarafına hiç bakılmadı
        for p in pm.ciz(d, 800):
            self.assertLess(max(y for _, y in p["cizgi"]), 3.2)

    def test_yasak_bolgeye_girmez(self):
        d = oda(6, 5)
        d["bolge"] = [{"tur": "alan", "nokta": [[0, 0], [2.5, 0], [2.5, 5], [0, 5]]}]
        for p in pm.ciz(d, 800):
            self.assertGreater(min(x for x, _ in p["cizgi"]), 2.6)

    def test_sigmayan_oda_ve_eski_taslak(self):
        with self.assertRaisesRegex(ValueError, "Pist sığmadı: en az 2,5 × 2,5 m"):
            pm.ciz(oda(2.2, 4), 200)
        with self.assertRaisesRegex(ValueError, "yeniden çiz"):
            pm.ciz({**oda(4, 4), "bos": []}, 200)
        with self.assertRaisesRegex(ValueError, "çok büyük"):
            pm.ciz({**oda(4, 4), "bos": [[0, 0, 600]]}, 200)

    def test_genis_donen_arac_daha_ferah_pist_ister(self):
        d = oda(3.2, 3.2)
        self.assertTrue(pm.ciz(d, 200))
        with self.assertRaises(ValueError):
            pm.ciz({**d, "g": {**G, "max_steer_deg": 15}}, 200)


class Taslak(unittest.TestCase):
    def test_bos_yer_saklanir_eski_taslak_okunur(self):
        self.assertEqual(oda_izi.satirlar({(1, 0), (2, 0), (4, 0), (1, 1)}), [[0, 1, 2], [0, 4, 4], [1, 1, 1]])
        self.assertEqual(oda_izi.denetle({"nokta": [[1, 2]], "oda": True})["bos"], [])
        with self.assertRaises(ValueError):
            oda_izi.denetle({"nokta": [[1, 2]], "bos": [[0, 5, 2]]})


class Arac(Taban):
    def bekle(self, d):
        son = time.monotonic() + 60
        while d.a.pist.durum == "hesapliyor" and time.monotonic() < son:
            time.sleep(0.05)
        return d.a.telemetri()["asistan"]["pist"]

    def test_taslaktan_piste(self):
        """Aracı benzetimde odada sür, taslağı çiz, pist iste: pist gerçek duvarların içinde kalır."""
        d = self.kur((0.6, 0.55, 0.0), duvar=kutu(0, 0, 4.6, 3.8), yer_hata=0.03)
        is_ = lambda n: d.a.mesaj({"is": n}, KIM)              # noqa: E731
        self.assertEqual(is_("pistCiz")["yazi"], "Önce oda taslağını çiz")
        d.sur(0.5)
        is_("izBasla")
        self.assertEqual(is_("pistCiz")["yazi"], "Önce oda taslağını bitir")
        d.sur(0.2, (0, 0))
        for hx, hy in ((2.3, 0.75), (3.7, 1.9), (2.3, 3.0), (0.9, 1.9), (2.3, 0.75), (3.7, 1.9)):      # odanın çevresinde bir tur
            for _ in range(80):
                if math.hypot(hx - d.x, hy - d.y) < 0.6:
                    break
                a = math.remainder(math.atan2(hy - d.y, hx - d.x) - d.yon, math.tau)
                d.sur(0.1, (0.45, max(-1.0, min(1.0, 2.5 * a))))
            else:
                self.fail(f"araç {hx}, {hy} noktasına varamadı: {d.x:.2f}, {d.y:.2f}")
        self.assertEqual(is_("pistCiz")["tamam"], False)
        d.sur(2.0, (0, 0))
        self.assertTrue(is_("izBitir")["tamam"])
        self.assertGreater(len(d.a.iz.v["bos"]), 20)
        komut = (d.p.out_t, d.p.out_s, d.p.mode_i)
        d.bak_as = "pist"
        self.assertTrue(is_("pistCiz")["tamam"])
        o = self.bekle(d)
        d.sur(0.1)
        o = d.a.telemetri()["asistan"]["pist"]
        self.assertEqual(o["durum"], "hazir", o)
        for p in o["plan"]:
            for x, y in p["cizgi"]:
                self.assertGreater(min(x, y, 4.6 - x, 3.8 - y), G["body_half_m"] + 0.05)
        self.assertEqual((d.p.out_t, d.p.out_s, d.p.mode_i), komut)      # yalnız öneri
        self.assertIn("nokta", d.a.telemetri()["asistan"]["iz"])
        is_("izSil")
        self.assertEqual(d.a.telemetri()["asistan"]["pist"]["durum"], "bos")

    def test_yalniz_ekrani_acikken_yollanir(self):
        d = self.kur()
        d.a.pist.durum, d.a.pist.plan = "hazir", [{"boy": 9}]
        self.assertNotIn("plan", d.a.telemetri()["asistan"]["pist"])
        d.a.mesaj({"is": "izle", "ne": "pist"}, KIM)
        self.assertIn("plan", d.a.telemetri()["asistan"]["pist"])

    def test_silinen_hesabin_sonucu_gelmez_hata_yazilir(self):
        cfg = {"geometry": G}
        t = {**{k: oda(5, 4)[k] for k in ("nokta", "bos")}, "oda": False}
        m = pm.PistMimari(cfg, K)
        self.assertEqual(m.basla({**t, "bos": []}), "Bu taslak eski, odayı yeniden çiz")
        self.assertIsNone(m.basla(t))
        m.sil()
        time.sleep(0.5)
        self.assertEqual((m.durum, m.plan), ("bos", []))
        kucuk = oda(2, 2)
        m.basla({"nokta": kucuk["nokta"], "bos": kucuk["bos"], "oda": False})
        son = time.monotonic() + 30
        while m.durum == "hesapliyor" and time.monotonic() < son:
            time.sleep(0.05)
        self.assertEqual(m.durum, "olmadi")
        self.assertIn("Pist sığmadı", m.neden)

    def test_kapali_ozellikte_istek_reddedilir(self):
        self.assertEqual(ozellik.istek("asistan", {"is": "pistCiz"}), "pist_mimari")


if __name__ == "__main__":
    unittest.main()
