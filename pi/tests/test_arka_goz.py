# -*- coding: utf-8 -*-
"""Dikiz aynasının gözü (arka_goz.py): yaklaşma, tür, uzaklık, sahte model. Gerçek model dosyası gerekmez."""
import importlib.util
import json
import subprocess
import sys
import time
import types
import unittest
from pathlib import Path

PI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PI))
import arka_goz as A  # noqa: E402
import nesne as N  # noqa: E402

CV = importlib.util.find_spec("cv2") is not None
CFG = {"geometry": {"wheelbase_m": 0.329, "max_steer_deg": 24}, "konfor": {}}


class Kam:
    """Kare yerine kaçıncı kare olduğunu verir; sahte model kutuyu ondan bilir."""
    gizli = False

    def __init__(self):
        self.i = 0

    def wait(self, _):
        time.sleep(0.02)
        self.i += 1
        return b"%d" % self.i


def kur(kamera=None, komut=None, **ayar):
    u = {i: {"id": i, "g": "rear", "r": r, "st": "clear", "d": None} for i, r in (("R1", -.13), ("R2", -.07), ("R3", .07), ("R4", .13))}
    p = types.SimpleNamespace(v=0.0, out_s=0.0, sonar=types.SimpleNamespace(units=u), saha=None)
    s = [100.0]
    g = A.ArkaGoz(p, {**CFG, "nesne": {"model": "", **ayar}}, kamera, saat=(lambda: s[0]) if komut is None else time.monotonic, komut=komut or ["yok"])
    return g, p, s


def yanki(p, **d):
    for k, x in d.items():
        p.sonar.units[k].update(d=x, st="clear" if x is None else "ok")


class Kutu(unittest.TestCase):
    def sur(self, boy, v=2.0, tur="arac", x=0.45, sn=1.5, alt=0.5, isr=None, hazir=None):
        """boy(t): kutunun yüksekliği. Aynada x'te."""
        g, p, s = kur()
        p.v = v
        if hazir:
            hazir(p)
        for i in range(int(sn * 8)):
            s[0] += 0.125
            h = boy(i * 0.125)
            g.gordu(s[0], [[tur, 1 - x - h, alt - h / 2, h, h, isr]])
            o = g.ozet()
        g.kapat()
        return o["n"]

    def test_yaklasan_arac(self):
        n = self.sur(lambda t: 0.1 / (1 - t / 5))[0]            # 5 sn sonra varır
        self.assertTrue(n["yak"])
        self.assertFalse(n["hizli"])
        self.assertEqual((n["tur"], n["yer"], n["d"]), ("arac", "arka", None))      # görüntüden metre uydurulmaz

    def test_hizla_yaklasan(self):
        self.assertTrue(self.sur(lambda t: 0.1 / (1 - t / 2.4))[0]["hizli"])

    def test_ayni_uzaklikta_ve_uzaklasan_soylenmez(self):
        for boy in (lambda t: 0.2, lambda t: 0.3 / (1 + t), lambda t: 0.2 + 0.006 * (int(t * 8) % 2)):
            self.assertFalse(self.sur(boy)[0]["yak"])

    def test_geri_giderken_yaklasan_aracin_kendisidir(self):
        self.assertFalse(self.sur(lambda t: 0.1 / (1 - t / 3), v=-0.5)[0]["yak"])

    def test_yan_aynada_gorundugu_gibidir(self):
        self.assertEqual(self.sur(lambda t: 0.1, x=0.1)[0]["yer"], "sol")
        self.assertEqual(self.sur(lambda t: 0.1, x=0.8)[0]["yer"], "sag")
        self.assertAlmostEqual(self.sur(lambda t: 0.1, x=0.8)[0]["k"][0], 0.8, places=2)

    def test_uzaklik_yalniz_sensorden(self):
        n = self.sur(lambda t: 0.3, alt=0.7, hazir=lambda p: yanki(p, R2=1.24))[0]
        self.assertEqual(n["d"], 1.2)
        self.assertIsNone(self.sur(lambda t: 0.05, alt=0.3, hazir=lambda p: yanki(p, R2=1.24))[0]["d"])      # ufuktaki kutunun uzaklığı o yankı değildir

    def test_isaretli_arac_hizini_soyluyorsa(self):
        def h(p):
            p.saha = types.SimpleNamespace(haber=types.SimpleNamespace(komsu={7: {"isaret": 3, "v": 4.0}}))
        n = self.sur(lambda t: 0.1 * (1 + 0.05 * t), isr=3, hazir=h)[0]
        self.assertTrue(n["yak"] and n["hizli"])

    def test_isaret_tasiyan_aracin_kutusuna_katilir(self):
        z = A.Izler()
        z.ver(1.0, [("arac", .45, .5, .05, .05, 3), ("arac", .4, .4, .2, .2, None), ("cisim", .41, .42, .1, .1, None)])
        self.assertEqual([(q["tur"], q["isaret"]) for q in z.iz], [("arac", 3)])

    def test_kutu_kaybolunca_silinir(self):
        g, _, s = kur()
        g.gordu(100.0, [["kisi", .4, .4, .2, .3, None]])
        s[0] += 0.2
        self.assertEqual(g.ozet()["n"][0]["tur"], "kisi")
        s[0] += 1
        self.assertEqual(g.ozet()["n"], [])

    def test_en_cok_uc_once_tehlikeli(self):
        g, _, s = kur()
        g.gordu(100.0, [["arac", .2 * i, .4, .1, .1, None] for i in range(5)])
        self.assertEqual(len(g.ozet()["n"]), 3)

    def test_gizlilikte_kare_istenmez(self):
        g, p, _ = kur(types.SimpleNamespace(gizli=True, wait=lambda t: None))
        self.assertEqual(g.istek(), 0)
        g.goz.kam["arka"].gizli = False
        self.assertEqual(g.istek(), A.ISARET | A.HAREKET)
        p.v = 1.0
        self.assertEqual(g.istek(), A.ISARET)                  # yürürken kare farkı bir şey söylemez
        g.izleyen = lambda: False
        self.assertEqual(g.istek(), 0)
        g.kapat()


class Sensor(unittest.TestCase):
    def sur(self, d, v=0.0, dir_=0.0, sen="R2", sn=1.2):
        g, p, s = kur()
        p.v, p.out_s = v, dir_
        for i in range(int(sn / 0.2)):
            s[0] += 0.2
            yanki(p, **{sen: d(i * 0.2)})
            o = g.ozet()
        return o["n"]

    def test_duran_duvar_soylenmez(self):
        self.assertEqual(self.sur(lambda t: 0.6), [])

    def test_yaklasan_soylenir(self):
        n = self.sur(lambda t: 1.4 - 0.3 * t)
        self.assertEqual([(q["tur"], q["yer"], q["yak"], q["hizli"], q["k"]) for q in n], [("cisim", "sol", True, False, None)])
        self.assertTrue(self.sur(lambda t: 1.4 - 1.0 * t, sen="R4")[0]["hizli"])

    def test_geri_giderken_ve_donerken_soylenmez(self):
        self.assertEqual(self.sur(lambda t: 1.4 - 0.4 * t, v=-0.4), [])
        self.assertEqual(self.sur(lambda t: 1.4 - 0.4 * t, v=1.5, dir_=1.0), [])

    def test_yanindan_acili_gecilen_duvar_soylenmez(self):
        self.assertEqual(self.sur(lambda t: 1.4 - 0.2 * t, v=0.6), [])                 # sensörün gördüğü yaklaşma aracın kendi yolu
        self.assertEqual(len(self.sur(lambda t: 1.4 - 0.5 * t, v=0.6)), 1)

    def test_tek_sicrama_soylenmez(self):
        self.assertEqual(self.sur(lambda t: 1.3 if t < 0.5 else 0.7, sn=1.4), [])

    def test_iki_yan_birden_tek_seydir(self):
        g, p, s = kur()
        for i in range(6):
            s[0] += 0.2
            yanki(p, R2=1.3 - i * .08, R3=1.4 - i * .08)
            o = g.ozet()
        self.assertEqual([q["yer"] for q in o["n"]], ["arka"])
        self.assertEqual(o["n"][0]["d"], 0.9)


SAHTE = '''
import json, struct, sys
B = struct.Struct("<dIB"); g = sys.stdin.buffer
print(json.dumps({"hazir": "sahte"}), flush=True)
while True:
    h = g.read(B.size)
    if len(h) < B.size: break
    t, n, ne = B.unpack(h); i = int(g.read(n))
    if %d and i == 30: sys.exit(1)
    b = 0.1 * 1.05 ** min(i, 40)
    print(json.dumps({"t": t, "ms": 1.0, "bul": [["arac", 0.4, 0.4, b, b, None]]}), flush=True)
'''


class SahteModel(unittest.TestCase):
    """Tanıma katmanı değiştirilebilir: aynı dili konuşan herhangi bir süreç model yerine geçer."""

    def kos(self, cok):
        g, p, _ = kur(Kam(), [sys.executable, "-c", SAHTE % cok], en_cok_hz=30)
        p.v, son = 2.0, time.monotonic() + 8
        try:
            while time.monotonic() < son:
                o = g.ozet()
                if o["n"] and o["n"][0]["yak"] and (not cok or g.tanici.yeniden and g.tanici.taze(time.monotonic())):
                    return o["n"][0]
                time.sleep(0.05)
        finally:
            g.kapat()
        self.fail("sahte modelin aracı görülmedi")

    def test_model_kutusu_aynaya_gelir(self):
        n = self.kos(0)
        self.assertEqual(n["tur"], "arac")

    def test_model_cokerse_yeniden_acilir(self):
        self.kos(1)

    def test_dosya_yoksa_nedeni_yazar_ve_surer(self):
        g, _, _ = kur()
        g2 = A.ArkaGoz(g.p, {**CFG, "nesne": {"model": "yok.onnx"}}, None)
        self.assertFalse(g2.model)
        self.assertTrue(g2.ozet()["neden"])


@unittest.skipUnless(CV, "OpenCV yok")
class Isci(unittest.TestCase):
    def test_nanodet_cikisi_cozulur(self):
        import numpy as np
        cikis = []
        for adim in (8, 16, 32):
            n = (416 // adim) ** 2
            cikis += [np.zeros((1, n, 80), np.float32), np.zeros((1, n, 32), np.float32)]
        i = 10 * 26 + 5                                         # 16'lık adımda 5. sütun, 10. satır
        cikis[2][0, i, 2] = 0.9
        for k, d in enumerate((1, 2, 3, 4)):
            cikis[3][0, i, k * 8 + d] = 50.0
        (no, g, x0, y0, x1, y1), = N.coz_nanodet(cikis, np)
        self.assertEqual((no, round(g, 1)), (2, 0.9))
        for a, b in zip((x0, y0, x1, y1), (87.5 - 16, 167.5 - 32, 87.5 + 48, 167.5 + 64)):
            self.assertAlmostEqual(a, b, delta=0.1)

    def test_kimildayan_bolge(self):
        import cv2
        import numpy as np
        h = N.Hareket(cv2, np)
        bul = []
        for i in range(6):
            g = np.full((240, 320), 90 + i * 3, np.uint8)       # ışık da yavaşça değişiyor
            g[80:180, 40 + i * 14:100 + i * 14] = 220
            bul = h.bul(1 + i * 0.12, g)
        tur, x, y, w, b = bul[0]
        self.assertEqual(tur, "cisim")
        self.assertTrue(0.2 < x + w / 2 < 0.55 and 0.25 < y < 0.45, bul)
        self.assertEqual(h.bul(9.0, g), [])

    def test_surec_isareti_bulur(self):
        import cv2
        import numpy as np
        im = np.full((480, 640), 200, np.uint8)
        im[200:300, 60:160] = cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11), 4, 100)
        j = cv2.imencode(".jpg", im)[1].tobytes()
        ayar = json.dumps({"model": "", "esik": .45, "isaret": __import__("isaret").VARSAYILAN})
        r = subprocess.run([sys.executable, str(PI / "nesne.py"), "--isci", ayar], input=N.BAS.pack(1.0, len(j), N.ISARET) + j, capture_output=True, timeout=60)
        (tur, x, y, w, h, no), = json.loads(r.stdout.splitlines()[1])["bul"]
        self.assertEqual((tur, no), ("arac", 4))
        self.assertAlmostEqual(x, 60 / 640, delta=0.01)


if __name__ == "__main__":
    unittest.main()
