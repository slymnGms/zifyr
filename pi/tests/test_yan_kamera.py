# -*- coding: utf-8 -*-
"""Yan aynaların kameraları (yan_kamera.py) ve arka gözün yan yanı. Kamera ve picamera2 gerekmez."""
import copy
import json
import re
import sys
import time
import types
import unittest
from pathlib import Path

PI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PI))
import arka_goz as A  # noqa: E402
import zifyr as bm  # noqa: E402
import gizlilik  # noqa: E402
import ozellik  # noqa: E402
import yan_kamera as Y  # noqa: E402

SOL = {"Num": 0, "Model": "imx708_wide", "Id": "/base/axi/pcie@120000/rp1/i2c@88000/imx708@1a"}
SAG = {"Num": 1, "Model": "imx708_wide", "Id": "/base/axi/pcie@120000/rp1/i2c@80000/imx708@1a"}


def ayar(acik=True, **k):
    c = copy.deepcopy(bm.DEFAULTS)
    c["opsiyon"]["yan_kamera"] = acik
    c.update(k)
    return c


class Secim(unittest.TestCase):
    def test_yan_sirasindan_degil_girisinden_bulunur(self):
        a = Y.ayar(ayar())
        self.assertEqual(Y.esle(a, [SOL, SAG]), {"sol": 0, "sag": 1})
        self.assertEqual(Y.esle(a, [{**SAG, "Num": 0}]), {"sag": 0})             # sol sökülünce sağ, sola geçmez
        self.assertEqual(Y.esle(a, []), {})

    def test_on_kamera_yan_kamerayi_almaz(self):
        self.assertEqual(Y.on_icin(ayar(), [SOL, SAG]), [])
        self.assertEqual(Y.on_icin(ayar(), [{**SAG, "Num": 0}, {"Num": 1, "Id": "baska"}]), [1])
        self.assertEqual(Y.on_icin(ayar(False), [SOL, SAG]), [0, 1])              # yan ayna yoksa eski davranış

    def test_takili_degilse_acilmaz(self):
        self.assertEqual(Y.ac(ayar(False)), {})
        self.assertEqual(Y.yerler(ayar(False)), {})
        self.assertEqual(set(Y.yerler(ayar())), {"yan_sol", "yan_sag"})

    def test_yanlis_ayar_reddedilir(self):
        for k in ({"sol": "i2c@80000"}, {"fps": 90}, {"en": True}, {"yer": {"yon": 200}}, {"bilinmeyen": 1}):
            with self.assertRaises(ValueError, msg=k):
                Y.ayar(ayar(yan_kamera=k))

    def test_ozellik_yalniz_opsiyonla(self):
        for acik in (False, True):
            o = ozellik.liste(ayar(acik)) if hasattr(ozellik, "liste") else None
            if o is not None:
                self.assertEqual(o["yan_ayna"]["acik"], acik)
        self.assertEqual(ozellik.GEREK["yan_ayna"], ("yan_kamera",))

    def test_kartlara_bildirilmez(self):
        self.assertEqual(bm.opsiyon_bit(ayar()["opsiyon"]), 0)
        self.assertEqual(bm.opsiyon_ek(ayar()["opsiyon"]), [])


class Kaynak:
    def __init__(self, ver):
        self.kapandi = False
        ver(b"\xff\xd8kare")

    def close(self):
        self.kapandi = True


class Acilis(unittest.TestCase):
    def bekle(self, f, sn=2.0):
        son = time.monotonic() + sn
        while time.monotonic() < son:
            if f():
                return True
            time.sleep(0.01)
        return False

    def test_yalniz_bakan_varken_calisir(self):
        t, acilan = [0.0], []

        def ac(ver):
            acilan.append(Kaynak(ver))
            return acilan[-1]
        k = Y.YanKamera("sol", ac, saat=lambda: t[0])
        self.assertEqual(acilan, [])                          # bakan yokken kamera kapalı
        k.wait(0.3)
        self.assertTrue(self.bekle(lambda: k.kaynak))
        t[0] = Y.BOSTA_S - 1
        time.sleep(0.12)
        self.assertFalse(acilan[0].kapandi)
        t[0] = Y.BOSTA_S + 1
        self.assertTrue(self.bekle(lambda: acilan[0].kapandi and k.is_ is None))
        self.assertIsNone(k.frame)                            # eski görüntü canlı diye verilmez
        k.wait(0.3)
        self.assertTrue(self.bekle(lambda: len(acilan) == 2))
        k.close()
        self.assertTrue(acilan[1].kapandi)

    def test_bozuk_kamera_durmadan_denenmez(self):
        t, n = [0.0], []

        def ac(ver):
            n.append(1)
            raise OSError("kablo")
        k = Y.YanKamera("sag", ac, saat=lambda: t[0])
        with self.assertLogs("zifyr", "WARNING"):
            for _ in range(5):
                self.assertIsNone(k.wait(0.03))
        self.assertEqual(len(n), 1)
        t[0] = 2.5
        with self.assertLogs("zifyr", "WARNING"):
            k.wait(0.05)
            self.assertTrue(self.bekle(lambda: k.is_ is None))
        self.assertEqual(len(n), 2)
        k.close()

    def test_gizlilik_yan_kamerayi_da_kapatir(self):
        yan = {"sol": types.SimpleNamespace(frame=b"k", wait=lambda t=1.0: b"k")}
        p = types.SimpleNamespace()
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(gizlilik.kur(p, None, None, d, yan), (None, None))
            self.assertEqual(yan["sol"].wait(0.01), b"k")
            with self.assertLogs("zifyr", "WARNING"):
                p.gizlilik.ayarla(True)
            self.assertIsNone(yan["sol"].wait(0.01))
            self.assertIsNone(yan["sol"].frame)


class YanGoz(unittest.TestCase):
    def kur(self, yan=("sol", "sag"), arka=True):
        u = {i: {"id": i, "g": g, "r": r, "st": "clear", "d": None} for i, g, r in (("R2", "rear", -.07), ("R3", "rear", .07), ("SRL", "left", -.15), ("SRR", "right", .15))}
        p = types.SimpleNamespace(v=1.5, out_s=0.0, sonar=types.SimpleNamespace(units=u), saha=None)
        s, k = [100.0], types.SimpleNamespace(gizli=False, wait=lambda t: b"%f" % time.monotonic())
        g = A.ArkaGoz(p, {"geometry": {"wheelbase_m": .329, "max_steer_deg": 24}, "konfor": {}}, k if arka else None, saat=lambda: s[0], komut=["yok"], yan={y: k for y in yan})
        self.addCleanup(g.kapat)
        g.izleyen = lambda: False                             # iş parçacığı karışmasın, sıra elle sorulur
        return g, p, s

    def sira(self, g, n=8):
        g.izleyen = lambda: True
        o = []
        for _ in range(n):
            o.append(g._sira())
        g.izleyen = lambda: False
        return o[-1]

    def test_kareler_paylasilir(self):
        g, p, s = self.kur()
        self.assertEqual(self.sira(g), ["arka", "sol", "arka", "sag"])
        p.out_s = 0.6
        self.assertEqual(self.sira(g), ["arka", "sag"])       # dönerken öteki yana kare harcanmaz
        p.out_s, p.v = 0.0, 0.0
        s[0] += 11
        self.assertEqual(self.sira(g), ["arka"])              # duran araçta yan kameralar uyur
        g, p, _ = self.kur(arka=False)
        self.assertEqual(self.sira(g), ["sol", "sag"])

    def yaklas(self, g, s, ayna, x=0.4, sn=3.0, once=None):
        for i in range(int(sn * 4)):
            s[0] += 0.25
            h = 0.1 / (1 - i * 0.25 / 5)
            if once:
                once(h)
            g.ver([["arac", x, 0.5 - h / 2, h, h]], ayna)
            o = g.ozet()
        return o["n"]

    def test_yaklasan_dogru_aynada(self):
        for y in ("sol", "sag"):
            g, _, s = self.kur()
            n, = self.yaklas(g, s, y)
            self.assertEqual((n["ayna"], n["yer"], n["yak"], n["d"]), (y, y, True, None))
        g, _, s = self.kur()
        n, = self.yaklas(g, s, "arka", x=.4)
        self.assertEqual((n["ayna"], n["yer"]), ("arka", "arka"))

    def test_iki_aynada_gorunen_bir_kez_soylenir(self):
        g, _, s = self.kur()
        n = self.yaklas(g, s, "sol", once=lambda h: g.ver([["arac", 0.05, 0.4, h, h]], "arka"))
        self.assertEqual([(q["ayna"], q["yak"]) for q in n], [("sol", True), ("arka", False)])

    def sensor(self, g, p, s, d, sn=1.6):
        for i in range(int(sn / 0.2)):
            s[0] += 0.2
            p.sonar.units["SRL"].update(d=d(i * 0.2), st="ok")
            o = g.ozet()
        return o["n"]

    def test_yan_sensor(self):
        g, p, s = self.kur()
        n, = self.sensor(g, p, s, lambda t: 1.6 - 0.95 * t, sn=1.4)
        self.assertEqual((n["yer"], n["ayna"], n["tur"], n["k"]), ("sol", "sol", "cisim", None))
        g, p, s = self.kur()
        self.assertEqual(self.sensor(g, p, s, lambda t: 1.6 - 0.5 * t), [])      # açıyla yanaşılan duvar
        g, p, s = self.kur(yan=("sag",))
        self.assertEqual(self.sensor(g, p, s, lambda t: 1.6 - 0.95 * t, sn=1.4), [])      # o yanda ayna yoksa eskisi gibi

    def test_ozet_json(self):
        g, _, s = self.kur()
        json.dumps({"n": self.yaklas(g, s, "sag")})


class Model(unittest.TestCase):
    def test_3d_modelde_ayni_yerde(self):
        y = PI.parent / "blender" / "v3" / "src" / "yan_kamera.py"
        if not y.is_file():
            self.skipTest("model bu kopyada yok")
        m = {k: float(v) for k, v in re.findall(r"(\w+)=([\d.]+)", re.search(r"^YER = dict\((.*?)\)", y.read_text(encoding="utf-8"), re.M).group(1))}
        y = Y.VARSAYILAN["yer"]
        for k in ("x", "y", "z"):
            self.assertAlmostEqual(m[k] / 100, y[k])
        for k in ("yon", "egim", "fov"):
            self.assertEqual(m[k], y[k])


if __name__ == "__main__":
    unittest.main()
