# -*- coding: utf-8 -*-
"""Sürerken susan sensör (duyu_kaybi.py): kör kalan araç durur, darbesiz teker "duruyor" sayılmaz. Benzetim."""
import types
import unittest

from tests.ortak import zifyr
from tests.test_guvenlik import Temel

bm = zifyr()
import duyu_kaybi  # noqa: E402


class SahteTeker:
    """Hall sayacı gibi: darbe arası ADIM, tel kopunca son darbeden sonra hız kendiliğinden söner."""
    sim, fresh, teker_var, imu_var, port, darbe_s = False, True, True, False, "sahte", 0.4

    def __init__(self, saat):
        self.saat, self.sayac, self.yol, self.kopuk, self.n, self.d = saat, bm.HallCounter(0.0995, 6.62), 0.0, False, 0, {}
        self.ornekler = []

    def yuru(self, v, dt):
        basi, self.yol = self.yol, self.yol + abs(v) * dt
        while self.yol > (self.n + 1) * self.sayac.step:
            self.n += 1
            if not self.kopuk:
                self.sayac.pulse(int((self.saat.t - dt + dt * (self.n * self.sayac.step - basi) / (self.yol - basi)) * 1e9))
        self.d = {"ws": round(self.sayac.speed(int(self.saat.t * 1e9), self.darbe_s), 2), "odo": round(self.sayac.odo, 1)}

    def wheel_speed(self):
        return self.d.get("ws")


class Teker(unittest.TestCase):
    def kos(self, sn, gaz, gercek, kopma=None, vf=13.2):
        """gercek(t): aracın gerçek hızı. Dönüş: (kopuk anı ya da None, o andaki kestirim)."""
        saat = types.SimpleNamespace(t=10.0)
        t, k, dt = SahteTeker(saat), duyu_kaybi.DuyuKaybi(), 0.02
        ilk = None
        for i in range(int(sn / dt)):
            an = i * dt
            saat.t += dt
            t.kopuk = kopma is not None and an >= kopma
            t.darbe_s = 1.5
            t.yuru(gercek(an), dt)
            k.teker(dt, t.wheel_speed(), t.d["odo"], lambda v: v + max(-3.5, min(4.5, (gaz * vf - v) / 0.45)) * dt, gaz, False)
            if k.kopuk and ilk is None:
                ilk = (an, k.v)
        self.k = k
        return ilk

    def test_saglam_teker_yanlis_alarm_vermez(self):
        for ad, gaz, f in (("olağan kalkış", 0.15, lambda t: min(1.9, 3 * t)), ("ağır kalkış", 0.15, lambda t: min(1.5, 1.0 * t)),
                           ("yokuş, yarı hız", 0.15, lambda t: min(1.0, 1.0 * t)), ("tam gaz", 1.0, lambda t: min(12.0, 4.5 * t))):
            with self.subTest(ad):
                self.assertIsNone(self.kos(6, gaz, f))

    def test_kopan_tel_yarim_saniyede_anlasilir(self):
        for v, gaz in ((1.2, 0.091), (2.0, 0.15), (6.0, 0.4545)):
            with self.subTest(v):
                an, kestirim = self.kos(4, gaz, lambda t: v * min(1.0, t), kopma=2.0)
                self.assertLess(an - 2.0, 0.7)
                self.assertGreater(kestirim, 0.7 * v)
                self.assertEqual(self.k.kodlar(), ["P-031"])

    def test_frende_ve_bosta_darbesizlik_ariza_degil(self):
        k = duyu_kaybi.DuyuKaybi()
        k.teker(0.02, 2.0, 1.0, lambda v: v, 0.2, False)
        for _ in range(200):
            self.assertTrue(k.teker(0.02, 0.0, 1.0, lambda v: v, -0.5, False))
            self.assertTrue(k.teker(0.02, 0.0, 1.0, lambda v: v, 0.0, False))

    def test_darbe_gelince_kalkar(self):
        self.kos(4, 0.15, lambda t: 1.5, kopma=2.0)
        self.assertTrue(self.k.kopuk)
        self.assertTrue(self.k.teker(0.02, 1.5, 99.0, lambda v: v, 0.15, False))
        self.assertEqual(self.k.v, 1.5)


class Pilot(Temel):
    def test_surerken_kor_kalan_arac_durur(self):
        p = self.hazir()
        p.set_mode(index=2)
        self.yurut(1.0, (1.0, 0.0))
        self.assertGreater(p.v, 0.5)
        gercek = p.sonar.update

        def on_sustu():
            gercek()
            for u in p.sonar.units.values():
                if u["g"] == "front":
                    u["st"], u["d"] = "fault", None
        p.sonar.update = on_sustu
        self.yurut(4.5)
        self.assertEqual((p.out_t, round(p.v, 2)), (0.0, 0.0))                 # gaz hâlâ basılı
        self.assertTrue(p.telemetry()["release"])
        self.yurut(0.1, (0.0, 0.0))
        self.yurut(2.0, (1.0, 0.0))                                            # bilerek yeniden bastı: Garaj hızı
        self.assertAlmostEqual(p.out_t, p.cfg["modes"][0]["limit"], places=3)

    def test_yon_degisince_kayip_sayilmaz(self):
        k = duyu_kaybi.DuyuKaybi()
        for _ in range(50):
            self.assertFalse(k.kor(0.02, 1, False, True))
        for _ in range(50):
            self.assertFalse(k.kor(0.02, -1, True, True))                      # arka baştan kör: kayıp değil
        for _ in range(50):
            self.assertFalse(k.kor(0.02, 1, False, True))
        self.assertEqual(sum(k.kor(0.02, 1, True, True) for _ in range(50)), 1)      # kayıp başına bir kez

    def test_teker_teli_kopunca_hiz_sifir_sayilmaz(self):
        p = self.hazir()
        t = SahteTeker(self.k.saat)
        gercek = [0.0]
        p.esp = t
        for i in range(250):
            t.kopuk = i > 100
            gercek[0] += max(-3.5, min(4.5, (max(0.0, p.out_t) * 13.2 - gercek[0]) / 0.45)) * 0.02
            t.yuru(gercek[0], 0.02)
            self.yurut(0.02, (1.0, 0.0))
        self.assertEqual(p.speed_src, "model")
        self.assertGreater(p.v, 0.6 * gercek[0])
        self.assertIn("P-031", p.kodlar())
        self.assertLessEqual(p.out_t, p.cfg["modes"][0]["limit"] + 1e-6)


if __name__ == "__main__":
    unittest.main()
