# -*- coding: utf-8 -*-
"""program/video_duzelt.py: bilinen sarsıntıyla çizilmiş videoda kaymayı bulur, titremeyi alır, yeri kapatır. OpenCV yoksa atlanır.
Yüz tanıyıcının doğruluğu burada sınanmaz: depoda yüz fotoğrafı yok."""
import argparse
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "program"))
import video_duzelt as V  # noqa: E402

FPS, N, W, H, KAYMA = 30, 120, 480, 270, 0.034


@unittest.skipUnless(V.cv2, "OpenCV yok")
class Duzelt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import numpy as np
        cls.np, cls.d = np, tempfile.TemporaryDirectory()
        cls.k = Path(cls.d.name)
        r = np.random.default_rng(4)
        doku = V.cv2.GaussianBlur((r.random((H * 3, W * 3, 3)) * 255).astype("uint8"), (0, 0), 3)
        doku = V.cv2.normalize(doku, None, 0, 255, V.cv2.NORM_MINMAX)
        t = np.arange(0, N / FPS + 1, 0.005)

        def aci(z):                      # araç ekseni: yatma, yunuslama, sapma (rad); yavaş dönüş + 5–9 Hz titreme
            return np.stack([0.006 * np.sin(2 * math.pi * 5 * z), 0.010 * np.sin(2 * math.pi * 7 * z + 1), 0.05 * np.sin(0.8 * z) + 0.008 * np.sin(2 * math.pi * 9 * z)], -1)
        f = V.odak(W, V.FOV)
        K = np.array([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1]])
        B = np.array([[f, 0, W * 1.5], [0, f, H * 1.5], [0, 0, 1]])
        yaz = V.cv2.VideoWriter(str(cls.k / "a.mp4"), V.cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
        an = 10 + np.arange(N) / FPS
        for z in an:
            R = V.cv2.Rodrigues(np.array(V.EKSEN) @ aci(z - 10 + KAYMA))[0]       # duran dünya kameraya göre ters döner
            yaz.write(V.cv2.warpPerspective(doku, K @ R.T @ np.linalg.inv(B), (W, H)))
        yaz.release()
        hiz = np.degrees(np.gradient(aci(t), t, axis=0)) + r.normal(0, 0.05, (len(t), 3))
        imu = "".join("I,%.4f,0.0,0.0,1.0,%.2f,%.2f,%.2f\n" % (10 + z, *h) for z, h in zip(t, hiz))
        cls.kare = "".join(f"K,{z:.4f}\n" for z in an)
        (cls.k / "a.olcum").write_text(cls.kare + imu + "I,14.9,0.1")                 # son satır yarım kalmış

    @classmethod
    def tearDownClass(cls):
        cls.d.cleanup()

    def test_titreme_azalir_kayma_bulunur(self):
        c = self.k / "c.mp4"
        s = V.duzelt(self.k / "a.mp4", c, self.k / "a.olcum", soyle=lambda m: None)
        self.assertAlmostEqual(s["gecikme_ms"], KAYMA * 1000, delta=6)
        self.assertGreater(s["uyum"], 0.9)
        self.assertLess(s["sonra"], s["once"] * 0.5)
        self.assertEqual(sum(1 for _ in V.kareler(c)), N)

    def test_uyusmayan_kayit_video_yazmaz(self):
        np, r = self.np, self.np.random.default_rng(1)
        (self.k / "yanlis.olcum").write_text(self.kare + "".join("I,%.4f,0,0,1,%.2f,%.2f,%.2f\n" % (10 + i * 0.005, *r.normal(0, 30, 3)) for i in range(1000)))
        c = self.k / "olmaz.mp4"
        for ad, n in (("yanlis", "uyuşmadı"), ("eksik", "eksik")):
            if ad == "eksik":
                (self.k / "eksik.olcum").write_text("K,1.0\nK,1.1\n")
            with self.assertRaisesRegex(V.Olmadi, n):
                V.duzelt(self.k / "a.mp4", c, self.k / f"{ad}.olcum", soyle=lambda m: None)
        self.assertEqual(list(self.k.glob("*olmaz*")), [])
        self.assertTrue(np.isfinite(V.titreme(np.zeros((1, 3)))))

    def test_kutu_yalniz_kendi_yerini_ve_suresini_kapatir(self):
        np, k = self.np, [self.np.random.default_rng(i).integers(0, 255, (90, 160, 3), "uint8") for i in range(10)]
        c = list(V.kapat(iter(k), [V.kutu_oku("50,0,50,100@0.2-0.4")], None, 10))
        for i, (a, b) in enumerate(zip(k, c)):
            np.testing.assert_array_equal(a[:, :80], b[:, :80])
            icerde = 2 <= i <= 4
            self.assertEqual(len(np.unique(b[:, 80:].reshape(-1, 3), axis=0)) <= V.HUCRE ** 2, icerde)

    def test_bulunan_yer_once_ve_sonra_da_kapali(self):
        """Tanıyıcı yalnız 10. karede görüyor; yarım saniye öncesi ve sonrası da kapalı."""
        np, k = self.np, [self.np.random.default_rng(i).integers(0, 255, (90, 160, 3), "uint8") for i in range(20)]
        i = iter(range(20))
        c = list(V.kapat(iter(k), [], lambda _: [(40, 20, 30, 30)] if next(i) == 10 else [], 10))
        self.assertEqual(len(c), 20)
        self.assertEqual([j for j in range(20) if not np.array_equal(k[j], c[j])], list(range(5, 16)))

    def test_komut_satiri(self):
        for m in ("a", "1,2,3", "120,0,10,10", "10,10,10,10@8-3"):
            with self.assertRaises(argparse.ArgumentTypeError):
                V.kutu_oku(m)
        with mock.patch("sys.stderr"), mock.patch("builtins.print"):
            self.assertEqual(V.main([str(self.k / "yok.mp4")]), 1)
            self.assertEqual(V.main([str(self.k / "a.mp4"), "--cikti", str(self.k / "a.mp4")]), 1)
            self.assertEqual(V.main([str(self.k / "a.mp4"), "--yalniz-kapat", "--yuz", "--plaka", "--cikti", str(self.k / "y.mp4")]), 0)
        self.assertTrue((self.k / "y.mp4").stat().st_size > 1000)


if __name__ == "__main__":
    unittest.main()
