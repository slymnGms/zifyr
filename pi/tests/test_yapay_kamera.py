# -*- coding: utf-8 -*-
"""Yapay kameralar her kareye zaman yazar: yazmazsa koruma.Goruntu görüntüyü donmuş sayar, benzetimde kamerayla sürülemez.
Çalıştır:  python3 -m unittest tests.test_yapay_kamera"""
import time
import types
import unittest

from tests.ortak import zifyr

bm = zifyr()
import konfor_sim                                            # noqa: E402
import sim_kamera                                            # noqa: E402

try:
    import PIL                                               # noqa: F401
except ImportError:
    PIL = None


@unittest.skipUnless(PIL, "Pillow yok")
class Zaman(unittest.TestCase):
    def bak(self, k, kapat):
        try:
            once = time.monotonic()
            self.assertIsNotNone(k.wait(5.0))
            a = k.kare_t
            self.assertLess(abs(a - once), 5.0)
            k.wait(5.0); k.wait(5.0)                         # noqa: E702
            self.assertGreater(k.kare_t, a)                  # yeni kare, yeni zaman
        finally:
            kapat()

    def test_yapay(self):
        g = {"front_m": 0.29, "wheelbase_m": 0.33, "body_half_m": 0.16}
        C = {y: {"y": 0.1, "egim": 8, "fov": 100, "z": 0.2 if y == "on" else -0.2} for y in ("on", "arka")}
        p = types.SimpleNamespace(cfg={"geometry": g}, konfor=types.SimpleNamespace(c={"cizgi": C}), v=0.0, head=False)
        k = konfor_sim.YapayKamera(p, size=(160, 120))
        self.bak(k, k.close)

    def test_sahne(self):
        k = sim_kamera.SimKamera("on", fps=15)
        self.bak(k, lambda: setattr(k, "_dur", True))


if __name__ == "__main__":
    unittest.main()
