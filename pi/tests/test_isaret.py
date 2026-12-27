# -*- coding: utf-8 -*-
"""İşaret tanıma: sentetik görüntülerle okuma oranı ve yer hatası, basılı sayfalar, ayrı süreç ve zaman aşımı.
Gerçek kamerayla denenmedi. Tablo: python3 -m tests.test_isaret"""
import json
import math
import os
import re
import sys
import threading
import time
import unittest
from pathlib import Path

try:
    import cv2
    import numpy as np
except ImportError:
    raise unittest.SkipTest("OpenCV yok")

from tests.isaret_ortak import PI, S, isaret

A = isaret.VARSAYILAN
B = isaret.Bulucu(A)
BASILI = os.path.join(os.path.dirname(PI), "isaretler")


def dene(levha, n=25, yan=0.15, **kw):
    """levha(i, y) → levha. n görüntü, JPEG'den geçirilir. Dönüş: okuma oranı, ortalama yer hatası (m)."""
    rg, iyi, hata = np.random.default_rng(3), 0, []
    no = None
    for i in range(n):
        y = float(rg.uniform(-yan, yan))
        L = levha(y)
        no = L[0]
        g = cv2.imdecode(np.frombuffer(S.jpeg(S.ciz([L], A, tohum=i, **{"gurultu": 4, "bulanik": 0.6, **kw}), 70), np.uint8), 0)
        q = B.bul(g)
        if [a["no"] for a in q] == [no]:
            iyi += 1
            m = L[1].mean(0)
            hata.append(math.hypot(q[0]["x"] - m[0], q[0]["y"] - m[1]))
    return iyi / n, sum(hata) / len(hata) if hata else None


def takip_l(d, z=0.33, **kw):
    return lambda y: S.levha(1, d, y, z, **kw)


class Dogruluk(unittest.TestCase):
    def test_uzaklik(self):
        for d in (1.0, 1.5, 2.0, 2.5, 3.0):
            oran, hata = dene(takip_l(d))
            self.assertGreaterEqual(oran, 0.95, d)
            self.assertLess(hata, 0.03 * d + 0.01, d)

    def test_aci(self):
        for a in (20, 40, 55):
            for yon in (-1, 1):
                oran, hata = dene(takip_l(1.5, bakis_deg=180 + yon * a))
                self.assertGreaterEqual(oran, 0.95, a)
                self.assertLess(hata, 0.08)

    def test_yana_yatik(self):
        for a in (-25, 15, 25):
            self.assertGreaterEqual(dene(takip_l(1.5, yatik_deg=a))[0], 0.95, a)

    def test_bulaniklik(self):
        self.assertGreaterEqual(dene(takip_l(1.5), bulanik=1.6)[0], 0.95)
        self.assertGreaterEqual(dene(takip_l(1.5), hareket=(5, 0))[0], 0.9)

    def test_isik(self):
        for isik in (0.15, 0.3, 1.35):
            self.assertGreaterEqual(dene(takip_l(1.5), isik=isik)[0], 0.95, isik)
        self.assertGreaterEqual(dene(takip_l(1.5), gurultu=14)[0], 0.95)

    def test_kismi_kapanma(self):
        """Çerçevenin kenarı kapanınca işaret OKUNMAZ (yanlış da okunmaz): takip bunu kayıp sayar. Yalnız iç kare küçük lekeye dayanır."""
        def kap(oran):
            return dene(takip_l(1.5), yan=0.0, kapali=[(290, 0, 290 + 60 * oran, 480)])[0]
        self.assertEqual(kap(0.5), 0.0)
        # İç kısımda tek birimlik leke: hata düzeltme kurtarır (en çok 2 bit)
        L = S.levha(1, 1.5, 0, 0.33)
        c = B.ara(S.ciz([L], A, gurultu=4))[0][0][0]
        (x, y), b = c.min(0), float((c.max(0) - c.min(0))[0]) / 8
        okunan = [B.bul(S.ciz([L], A, gurultu=4, kapali=[(round(x + i * b), round(y + j * b), round(x + (i + 1) * b), round(y + (j + 1) * b))]))
                  for i in range(1, 7) for j in range(1, 7)]
        self.assertTrue(all([q["no"] for q in r] in ([1], []) for r in okunan))
        self.assertGreaterEqual(sum(bool(r) for r in okunan), 32)

    def test_yanlis_okuma_yok(self):
        """Rastgele dokuda ve kapalı işarette 300 görüntüde hiç yanlış işaret bulunmaz."""
        rg = np.random.default_rng(5)
        for i in range(300):
            g = cv2.resize(rg.integers(0, 255, (int(rg.integers(12, 90)), int(rg.integers(16, 120))), np.uint8).astype(np.uint8), (640, 480),
                           interpolation=cv2.INTER_NEAREST)
            self.assertEqual(B.bul(g), [])

    def test_levhanin_iki_yuzu_ve_yerdeki(self):
        for a in (150, 180, 205):                             # levhanın baktığı yön okunur: geçiş yönü buradan
            L = S.levha(10, 1.2, 0.3, 0.14, bakis_deg=a)
            n = B.bul(S.ciz([L], A, gurultu=4, bulanik=0.6))[0]["n"]
            self.assertAlmostEqual(math.degrees(math.atan2(n[1], n[0])) % 360, a, delta=9)
        for u in (-15, 0, 165, 180):
            q = B.bul(S.ciz([S.levha(12, 0.30, 0.02, 0, zemin=True, ust_deg=u)], A, gurultu=4, bulanik=0.4))[0]
            self.assertAlmostEqual((math.degrees(math.atan2(q["u"][1], q["u"][0])) - u + 180) % 360, 180, delta=4)
            self.assertAlmostEqual(q["x"], 0.30, delta=0.01)


class Sayfalar(unittest.TestCase):
    def test_svg_olcusu_ve_deseni(self):
        """Sayfadaki dikdörtgenler çizilip tanıtılır: no doğru, siyah kenar 160 mm (bahçe 80), sayfa A4."""
        for ad, no in (("takip-1", 1), ("baslangic-10", 10), ("baslangic-ters-11", 11), ("zemin-12", 12), *((f"bolum-{n}", n) for n in range(13, 18)), *((f"av-{n - 20}", n) for n in range(21, 31)), *((f"bahce-{n}", n) for n in range(31, 43))):
            s = Path(BASILI, ad + ".svg").read_text(encoding="utf-8")
            self.assertIn('width="210mm" height="297mm" viewBox="0 0 210 297"', s)
            g = np.full((297 * 4, 210 * 4), 255, np.uint8)
            for x, y, w, h in re.findall(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', s):
                x, y, w, h = (round(float(q) * 4) for q in (x, y, w, h))
                g[y:y + h, x:x + w] = 0
            k, n, _ = B.ara(g)
            self.assertEqual(n.ravel().tolist(), [no])
            self.assertAlmostEqual(float(np.linalg.norm(k[0][0][1] - k[0][0][0])) / 4, 1000 * A["isaretler"][str(no)]["olcu_m"], delta=0.6)
            pdf = Path(BASILI, ad + ".pdf").read_bytes()
            self.assertIn(b"/MediaBox [0 0 595.2756 841.8898]", pdf)


class Kamera:
    """Tanici için kare kaynağı."""

    def __init__(self, hz=40):
        self.f, self.c, self.dur, self.i, self.hz = None, threading.Condition(), False, 0, hz
        self.kareler = [S.jpeg(S.ciz([S.levha(1, 1.5, 0.1, 0.33)], A, gurultu=3, tohum=i)) for i in range(4)]
        self.son = False
        threading.Thread(target=self._ver, daemon=True).start()

    def _ver(self):
        while not self.son:
            time.sleep(1 / self.hz)
            if not self.dur:
                self.i += 1
                with self.c:
                    self.f = bytes(bytearray(self.kareler[self.i % 4]))
                    self.c.notify_all()

    def wait(self, timeout=1.0):
        with self.c:
            self.c.wait(timeout)
            return self.f


class AyriSurec(unittest.TestCase):
    def kur(self, komut=None, **a):
        self.gelen, self.kam = [], Kamera()
        t = isaret.Tanici({**A, **a}, self.kam, lambda: True, lambda t, b: self.gelen.append((t, b)), komut)
        self.addCleanup(lambda: (setattr(self.kam, "son", True), t.close()))
        return t

    def bekle(self, kosul, sn=15):
        son = time.monotonic() + sn
        while time.monotonic() < son:
            if kosul():
                return True
            time.sleep(0.01)
        return False

    def test_surec_tanir_ve_donan_kamera_fark_edilir(self):
        t = self.kur()
        self.assertTrue(self.bekle(lambda: any(b for _, b in self.gelen)))
        self.assertEqual(next(b for _, b in self.gelen if b)[0]["no"], 1)
        self.assertIsNone(t.neden(time.monotonic()))
        self.kam.dur = True                                   # kamera donar: wait() eski kareyi vermeyi sürdürür
        self.assertTrue(self.bekle(lambda: t.neden(time.monotonic()) == "Kameradan yeni görüntü gelmiyor", 3))
        self.assertIsNone(self.gelen[-1][1])

    def test_olen_surec_yeniden_acilir(self):
        t = self.kur()
        self.assertTrue(self.bekle(lambda: any(b for _, b in self.gelen)))
        t.proc.kill()
        self.assertTrue(self.bekle(lambda: t.yeniden >= 1))
        n = len(self.gelen)
        self.assertTrue(self.bekle(lambda: any(b for _, b in self.gelen[n:])))

    def test_takilan_surec_surus_dongusunu_bekletmez(self):
        """Tanıma süreci yanıt vermez olur: süre dolunca öldürülür; bu sırada 50 Hz'lik döngü aksamaz."""
        takilan = [sys.executable, "-c", "import time;print('{\"hazir\":\"x\"}',flush=True);time.sleep(60)"]
        t = self.kur(takilan, zaman_asimi_s=0.2)
        ara, son = [], time.perf_counter()
        for _ in range(75):
            time.sleep(0.02)
            t.neden(time.monotonic())
            ara.append(time.perf_counter() - son)
            son = time.perf_counter()
        self.assertTrue(self.bekle(lambda: t.yeniden >= 1, 5))
        self.assertLess(sorted(ara)[-4], 0.045)
        self.assertIsNotNone(t.neden(time.monotonic()))

    def test_acilmayan_surec_nedenini_soyler(self):
        t = self.kur([sys.executable, "-c", "print('{\"hata\":\"aruco yok\"}')"])
        self.assertTrue(self.bekle(lambda: t.hata, 12))
        self.assertIn("aruco yok", t.neden(time.monotonic()))

    def test_kamera_yoksa(self):
        t = isaret.Tanici(A, None, lambda: True, lambda *a: None)
        self.assertEqual(t.neden(0), "Ön kamera yok")
        t.close()

    def test_kamera_sonradan_takilir(self):
        """Benzetimde dünyanın kamerası sunucu kurulduktan sonra gelir: tanıma o an başlar, ikinci takma yeni iş parçacığı açmaz."""
        t, self.gelen, self.kam = isaret.Tanici(A, None, lambda: True, lambda t, b: self.gelen.append((t, b))), [], Kamera()
        self.addCleanup(lambda: (setattr(self.kam, "son", True), t.close()))
        t.tak(self.kam)
        ilk = t.is_
        self.assertTrue(self.bekle(lambda: any(b for _, b in self.gelen)))
        t.tak(self.kam)
        self.assertIs(t.is_, ilk)


def tablo():
    y = lambda r: f"%{r[0]*100:.0f} / {'—' if r[1] is None else f'{r[1]*100:.1f} cm'}"        # noqa: E731
    print("uzaklık", {d: (round(A["kamera"]["fx"] * .16 / d), y(dene(takip_l(d))), y(dene(takip_l(d), bulanik=1.3))) for d in (1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5)})
    print("açı 1,5 m", {a: y(dene(takip_l(1.5, bakis_deg=180 + a))) for a in (0, 20, 40, 55, 65, 75)})
    print("odak bulanıklığı σ px, 1,5 m", {b: y(dene(takip_l(1.5), bulanik=b)) for b in (0.6, 1.3, 1.6, 2, 2.5, 3)})
    print("hareket px, 1,5 m", {b: y(dene(takip_l(1.5), hareket=(b, 0))) for b in (3, 5, 7, 9, 12)})
    print("ışık", {b: y(dene(takip_l(1.5), isik=b)) for b in (.05, .1, .15, .3, 1, 1.35, 1.8, 2.5)})
    print("gürültü", {b: y(dene(takip_l(1.5), gurultu=b)) for b in (4, 14, 20, 30)})
    print("parlama", {b: y(dene(takip_l(1.5), parlak=b)) for b in (60, 120, 200)})
    print("zemin", {d: y(dene(lambda q: S.levha(12, d, q, 0, zemin=True), yan=.05)) for d in (.15, .2, .25, .3, .35, .4, .45, .5, .6)})
    print("levha 0,6 m yan", {d: y(dene(lambda q: S.levha(10, d, .6 + q, .14), yan=.05)) for d in (.8, .9, 1, 1.5, 2, 3, 4)})
    print(json.dumps({"ms": B and round(_sure(), 2)}))


def _sure():
    g = S.ciz([S.levha(1, 1.5, 0, .33)], A, gurultu=4)
    t = time.perf_counter()
    for _ in range(100):
        B.bul(g)
    return (time.perf_counter() - t) * 10


if __name__ == "__main__":
    tablo()
