# -*- coding: utf-8 -*-
"""Yan aynaların kameraları (yan_kamera.py) ve arka gözün yan yanı. Kamera gerekmez."""
import copy
import json
import re
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

PI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PI))
import arka_goz as A  # noqa: E402
import zifyr as bm  # noqa: E402
import gizlilik  # noqa: E402
import ozellik  # noqa: E402
import yan_kamera as Y  # noqa: E402

PORT = {"/dev/video0": None, "/dev/video2": 3, "/dev/video4": 1, "/dev/video6": 2}      # ön doğrudan, arka, sağ, sol


def ayar(acik=True, **k):
    c = copy.deepcopy(bm.DEFAULTS)
    c["opsiyon"]["yan_kamera"] = acik
    c.update(k)
    return c


class Secim(unittest.TestCase):
    def test_yan_sirasindan_degil_portundan_bulunur(self):
        a = Y.ayar(ayar())
        self.assertEqual(Y.esle(a, PORT), {"sol": "/dev/video6", "sag": "/dev/video4"})
        self.assertEqual(Y.esle(a, {"/dev/video0": 1}), {"sag": "/dev/video0"})             # sol sökülünce sağ, sola geçmez
        self.assertEqual(Y.esle(a, {}), {})

    def test_port_by_path_adindan_okunur(self):
        with tempfile.TemporaryDirectory() as d:
            for ad, hedef in (("platform-xhci-hcd.0-usb-0:1:1.0-video-index0", "video0"), ("platform-xhci-hcd.0-usb-0:1:1.0-video-index1", "video1"),
                              ("platform-xhci-hcd.1-usb-0:2.3:1.0-video-index0", "video2"), ("platform-xhci-hcd.1-usbv2-0:2.1:1.0-video-index0", "video4"),
                              ("platform-1000880000.pisp_be-video-index0", "video20")):
                (Path(d) / hedef).touch()
                (Path(d) / ad).symlink_to(hedef)
            o = {Path(k).name: v for k, v in Y.usb_portlari(Path(d)).items()}
        self.assertEqual(o, {"video0": None, "video2": 3, "video4": 1})

    def test_on_ve_arka_kamera(self):
        uvc = sorted(PORT)
        self.assertEqual(Y.on_arka(ayar(), uvc, PORT), ("/dev/video0", "/dev/video2"))
        for acik in (True, False):                                               # ön kamera kopunca başka kamera ön görüntü diye açılmaz
            self.assertEqual(Y.on_arka(ayar(acik), ["/dev/video2"], {"/dev/video2": 3}), (None, "/dev/video2"))
        self.assertEqual(Y.on_arka(ayar(), uvc[1:], {k: PORT[k] for k in uvc[1:]}), (None, "/dev/video2"))
        self.assertEqual(Y.on_arka(ayar(), ["/dev/video0"], {"/dev/video0": None}), ("/dev/video0", None))
        self.assertEqual(Y.on_arka(ayar(), uvc, {}), ("/dev/video0", "/dev/video2"))      # kart yok, yol okunamıyor: eski sıra
        self.assertEqual(Y.on_arka(ayar(rear_camera=""), uvc, PORT), ("/dev/video0", None))
        self.assertEqual(Y.on_arka(ayar(usb_device="/dev/video4", yan_kamera={}), uvc, PORT)[0], "/dev/video4")

    def test_portlar_kamera_kartiyla_ayni(self):
        d = PI.parent / "elektrik" / "kamera" / "kamera_devre.py"
        if not d.is_file():
            self.skipTest("elektrik bu kopyada yok")
        m = dict(re.findall(r"'(SAG|SOL|ARKA)': \('\w+', (\d)", d.read_text(encoding="utf-8")))
        self.assertEqual({k: int(v) for k, v in m.items()}, {"SOL": Y.VARSAYILAN["sol"], "SAG": Y.VARSAYILAN["sag"], "ARKA": Y.ARKA_PORT})

    def test_takili_degilse_acilmaz(self):
        self.assertEqual(Y.ac(ayar(False), None), {})
        self.assertEqual(Y.yerler(ayar(False)), {})
        self.assertEqual(set(Y.yerler(ayar())), {"yan_sol", "yan_sag"})

    def test_yanlis_ayar_reddedilir(self):
        for k in ({"sol": 1}, {"sol": 3}, {"sag": "i2c@80000"}, {"sol": True}, {"fps": 90}, {"en": True}, {"yer": {"yon": 200}}, {"bilinmeyen": 1}):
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

    def test_usb_kamera_kopunca_kapanir(self):
        """Fişi çıkan USB kamera açık sayılmaz: kapatılır, bakan varsa yeniden denenir."""
        class Usb:
            kare_t, kapandi = 1.0, False

            def wait(self, t=1.0):
                time.sleep(0.01)
                return b"kare"

            def close(self):
                self.kapandi = True
        gelen, u = [], Usb()
        with mock.patch.object(Y, "KESIK_S", 0.1):
            k = Y.UsbYan(u, gelen.append)
            self.assertTrue(self.bekle(lambda: k.bitti))
            self.assertEqual(gelen, [b"kare"])                # aynı kare iki kez verilmez
            k.close()
            self.assertTrue(u.kapandi)
            y = Y.YanKamera("sag", lambda ver: Y.UsbYan(Usb(), ver))
            with self.assertLogs("zifyr", "WARNING"):
                y.wait(0.3)
                self.assertTrue(self.bekle(lambda: y.is_ is None))
            self.assertIsNone(y.frame)
            y.close()

    def test_gizlilik_yan_kamerayi_da_kapatir(self):
        yan = {"sol": types.SimpleNamespace(frame=b"k", wait=lambda t=1.0: b"k")}
        p = types.SimpleNamespace()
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


class DarHat(unittest.TestCase):
    """USB hattı tek yan kameraya yetiyor: ikincisi açılır ama kare vermez."""

    def kur(self, bozuk=()):
        self.acik, self.saat, self.cok = [], 0.0, 0
        hat_kilidi = threading.Lock()                        # yer alma ve ilk kare tek adımdır: araya giren öbür kamera ilk kareyi görmeden bozuk sayılmasın

        class K:
            def __init__(s, y, ver):
                s.y, s.bitti, s.hic, s.ver = y, False, False, ver
                with hat_kilidi:
                    if self.acik or y in bozuk:
                        s.bitti = s.hic = True
                    else:
                        self.acik.append(s)
                        self.cok = max(self.cok, len(self.acik))
                        ver(b"x")

            def close(s):
                if s in self.acik:
                    self.acik.remove(s)
        h = Y.Hat()
        return h, {y: Y.YanKamera(y, lambda ver, y=y: K(y, ver), saat=lambda: self.saat, hat=h) for y in Y.YANLAR}

    def yurut(self, k, saniye):
        """Sahte saatle iki aynaya birden bakılır; hangi yanın açık olduğu saniye saniye döner."""
        o = []
        for _ in range(saniye * 2):
            self.saat += 0.5
            for q in k.values():
                q.wait(0.0)
            time.sleep(0.12)
            o.append(self.acik[0].y if self.acik else None)
        return o

    def test_sirayla_acilir(self):
        h, k = self.kur()
        with self.assertLogs("zifyr", "WARNING"):
            o = self.yurut(k, 30)
        [q.close() for q in k.values()]
        self.assertTrue(h.dar)
        self.assertEqual(self.cok, 1)
        self.assertGreater(o.count("sol"), 15)
        self.assertGreater(o.count("sag"), 15)

    def test_bozuk_kamera_saglam_aynayi_surekli_kesmez(self):
        h, k = self.kur(bozuk=("sag",))
        with self.assertLogs("zifyr", "WARNING"):
            o = self.yurut(k, 40)
        [q.close() for q in k.values()]
        self.assertFalse(h.dar)
        self.assertTrue(k["sag"].bozuk)
        self.assertEqual(set(o[-30:]), {"sol"})

    def test_hat_yetiyorsa_ikisi_de_acik(self):
        h = Y.Hat()
        k = {y: Y.YanKamera(y, lambda ver: (ver(b"x"), types.SimpleNamespace(close=lambda: None))[1], hat=h) for y in Y.YANLAR}
        [q.wait(0.3) for q in k.values()]
        time.sleep(0.2)
        self.assertTrue(all(q.is_ is not None for q in k.values()))
        self.assertFalse(h.dar)
        [q.close() for q in k.values()]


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
