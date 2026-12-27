# -*- coding: utf-8 -*-
"""Üretilen ses (ses_uretim.py): sınır, öncelik, perde, kesinti. numpy ister; cv2'li python3 ile koşar (pitest)."""
import sys
import unittest

try:
    import numpy as np
    import ses_uretim as su
except ImportError:
    np = None
from vites import PAKET


# Borudan okuduğunu ALSA gibi 36 ms biriktirir, sonra gerçek hızda çalar; her parçanın çalındığı anı ve gücünü yazar.
SAHTE_APLAY = """#!PY
import array, os, time
T, B, bas, n = 198, 0.036, None, 0
with open("CIKTI", "w") as f:
    while True:
        b = b""
        while len(b) < 2 * T:
            p = os.read(0, 2 * T - len(b))
            if not p:
                raise SystemExit
            b += p
        an = time.time()
        if bas is None or bas + n / 22050 < an:
            bas, n = an + B, 0
        cal = bas + n / 22050
        n += T
        x = array.array("h", b)
        f.write(f"{cal} {(sum(v * v for v in x) / T) ** 0.5 / 32768}\\n")
        f.flush()
        time.sleep(max(0, cal - B - time.time()))
"""


def guc(x):
    return float(np.sqrt(np.mean(x ** 2)))


def bant(x, a, b):
    """x'in a…b Hz arasındaki gücü."""
    X, f = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2, np.fft.rfftfreq(len(x), 1 / su.HZ)
    return float(np.sum(X[(f >= a) & (f < b)]))


@unittest.skipUnless(np is not None, "numpy yok")
class Ses(unittest.TestCase):
    def setUp(self):
        self.k = su.Komut()
        self.k.duzey = 1.0
        self.kar = su.Karistirici(self.k)

    def cal(self, sn):
        return np.concatenate([self.kar.blok() for _ in range(max(1, int(sn * su.HZ / su.BLOK)))])

    def motor(self, ad, oran=0.5, yuk=0.6):
        p = PAKET[ad]
        self.k.motor, self.k.paket, self.k.devir, self.k.yuk = True, ad, p["rolanti"] + oran * (p["sinir"] - p["rolanti"]), yuk

    def test_her_sey_birden_calsa_da_tavani_gecmez(self):
        k = self.k
        for ad in PAKET:
            self.motor(ad, 1.0, 1.0)
            k.turbo = k.korna = True
            k.yavas, k.bip, k.alarm = (1.0, True, 1.0), 0, 1.0
            k.uyari.append("engel")
            k.kisa.append("nese")
            k.motor_tek.append("vites:" + ad)
            k.konusma.ekle(b"\xff\x7f" * 6000)
            x = self.cal(0.8)
            self.assertLessEqual(np.max(np.abs(x)), su.TAVAN + 1e-9, ad)
            self.assertTrue(np.all(np.isfinite(x)))

    def test_uyari_ses_sifirken_de_duyulur_ve_otekileri_bastirir(self):
        self.k.duzey = 0.0
        self.motor("v8")
        self.assertLess(guc(self.cal(0.5)), 1e-6)
        self.k.bip = 0
        self.assertGreater(guc(self.cal(0.5)), 0.05)
        self.k.duzey, self.k.korna = 1.0, True
        self.cal(0.3)
        x = self.cal(1.0)
        self.assertGreater(bant(x, 1850, 1950), 3 * bant(x, 100, 1700))      # korna ve motor bipin altında kalır

    def test_korna_yavas_gidis_sesini_kesmez(self):
        self.k.yavas = (0.0, False, 1.0)
        self.cal(0.3)
        a = bant(self.cal(1.0), 370, 390)
        self.k.korna = True
        self.cal(0.3)
        self.assertGreater(bant(self.cal(1.0), 370, 390), 0.3 * a)

    def test_stop_bir_blokta_susturur(self):
        self.motor("v8")
        self.k.korna = True
        self.k.konusma.ekle(b"\xff\x3f" * 6000)
        self.k.kisa.append("nese")
        self.cal(0.3)
        self.k.motor = self.k.korna = False
        self.k.kes += 1
        self.kar.blok()
        self.assertLess(guc(self.cal(0.3)), 1e-3)

    def test_motor_devri_perdeyi_belirler(self):
        for ad, kat in (("v8", 4), ("dizel", 2)):            # dört zamanlıda devir başına silindir/2 ateşleme
            orta = []
            for oran in (0.1, 0.5, 0.9):
                self.motor(ad, oran)
                self.cal(0.6)
                x = self.cal(1.0)
                f = self.k.devir / 60 * kat
                self.assertGreater(sum(bant(x, n * f - 6, n * f + 6) for n in range(1, 20)), 0.3 * bant(x, 60, 9000) * 0.5, (ad, oran))
                X, fr = np.abs(np.fft.rfft(x)), np.fft.rfftfreq(len(x), 1 / su.HZ)
                orta.append(float(np.sum(X * fr) / np.sum(X)))
            self.assertLess(orta[0], orta[2])

    def test_paketler_ayri_duyulur_ve_kesintisiz(self):
        iz = {}
        for ad in PAKET:
            self.setUp()
            self.motor(ad)
            self.cal(0.6)
            x = self.cal(1.0)
            self.assertGreater(guc(x), 0.04, ad)
            self.assertLess(np.max(np.abs(np.diff(x))), 0.75, ad)            # blok sınırında çıt yok
            sinir = np.abs(np.diff(x))[su.BLOK - 1::su.BLOK]
            self.assertLess(np.mean(sinir), 2.5 * np.mean(np.abs(np.diff(x))), ad)
            iz[ad] = np.array([bant(x, a, a * 1.6) for a in (120, 192, 307, 491, 786, 1258, 2013, 3221)])
            iz[ad] /= np.linalg.norm(iz[ad])
        L = list(iz)
        for i, a in enumerate(L):
            for b in L[i + 1:]:
                self.assertLess(float(iz[a] @ iz[b]), 0.97, (a, b))

    def test_kucuk_hoparlor_icin_pes_ses_az(self):
        for ad in ("v8", "dizel"):
            self.motor(ad, 0.0)
            self.cal(0.5)
            x = self.cal(1.0)
            self.assertLess(bant(x, 0, 120), 0.1 * bant(x, 120, 8000), ad)

    def test_yavas_ses_hizla_incelir(self):
        def tepe(v):
            self.k.yavas = (v, False, 1.0)
            self.cal(0.6)
            x = self.cal(1.0)
            return np.argmax(np.abs(np.fft.rfft(x))) * su.HZ / len(x)
        L = [tepe(v) for v in (0.1, 1.0, 2.5)]
        self.assertLess(L[0] + 40, L[1])
        self.assertLess(L[1] + 40, L[2])

    def test_konusma_gelir_biter_ve_silinir(self):
        ham = (np.sin(2 * np.pi * 440 * np.arange(16000) / 16000) * 12000).astype("<i2").tobytes()
        q, out = self.k.konusma, []
        for i in range(25):
            q.ekle(ham[i * 1280:(i + 1) * 1280])
            out.append(self.kar.blok(882))
        x = np.concatenate(out[8:])
        self.assertAlmostEqual(np.argmax(np.abs(np.fft.rfft(x))) * su.HZ / len(x), 440, delta=3)
        self.cal(0.6)
        self.assertEqual(len(q.d), 0)
        q.ekle(b"\0\0" * 40000)
        self.assertLessEqual(len(q.d), su.KONUS_EN_COK * su.KONUS_HZ * 2)

    def test_alarm_perdesi_gezmez(self):
        """Resmî araç sireni gibi inip çıkan ton yok: sabit perdeli, aralıklı."""
        x = su._alarm()
        n = int(0.16 * su.HZ)
        tepe = [np.argmax(np.abs(np.fft.rfft(x[i:i + n]))) * su.HZ / n for i in (0, int(0.25 * su.HZ), int(0.5 * su.HZ))]
        self.assertLess(max(tepe) - min(tepe), 15)

    def test_ayar_degisince_v8ler_arasinda_cit_yok(self):
        self.k.yol = (1.0, 0.8, 0.8)
        self.motor("v8", 0.5, 1.0)
        self.cal(0.8)
        adim, once = lambda x: float(np.max(np.abs(np.diff(x)))), 0.0
        for ad in ("v8", "v8_yaris", "v8_sokak", "v8"):
            self.motor(ad, 0.5, 1.0)
            gecis, sonra = adim(self.cal(0.6)), adim(self.cal(1.0))
            self.assertLess(gecis, 1.35 * max(once or gecis, sonra), ad)      # geçişteki en büyük adım, sesin kendi adımlarından büyük değil
            once = sonra

    def test_v8_vites_gecisinde_bosluk_ve_stopta_sessizlik(self):
        self.motor("v8", 0.8, 1.0)
        self.cal(0.8)
        dolu = guc(self.cal(0.3))
        self.k.ates, self.k.yuk = 0, 0.0
        self.cal(0.09)
        self.assertLess(guc(self.cal(0.05)), 0.6 * dolu)     # kesinti duyulur
        self.k.ates, self.k.yuk = 1, 1.0
        self.cal(0.3)
        self.k.motor, self.k.kes = False, self.k.kes + 1
        self.assertLess(guc(self.kar.blok()), 1e-6)          # STOP: aynı blokta

    def test_cikis_gecikmesi(self):
        """aplay'in yerine aynı tamponu tutan bir betik: gazdan ve STOP'tan duyulana kadar geçen süre."""
        import os
        import pathlib
        import tempfile
        import time
        from unittest import mock
        with tempfile.TemporaryDirectory() as y:
            a = pathlib.Path(y, "aplay")
            a.write_text(SAHTE_APLAY.replace("PY", sys.executable).replace("CIKTI", y + "/iz"))
            a.chmod(0o755)
            with mock.patch.dict(os.environ, {"PATH": y + ":" + os.environ["PATH"]}):
                self.motor("v8", 0.6, 0.0)
                c = su.Cikis(self.k)
                try:
                    time.sleep(1.2)
                    t1 = time.time()
                    self.k.yuk = 1.0
                    time.sleep(0.6)
                    t2 = time.time()
                    self.k.motor, self.k.kes = False, self.k.kes + 1
                    time.sleep(0.4)
                finally:
                    c.kapat()
                c.proc.wait(5)
            iz = [[float(v) for v in s.split()] for s in pathlib.Path(y, "iz").read_text().split("\n")[:-1]]
        once = np.mean([g for t, g in iz if t1 - 0.4 < t < t1])
        gaz = next(t for t, g in iz if t > t1 and g > 1.8 * once) - t1
        stop = next(t for t, g in iz if t > t2 and g < 1e-3) - t2
        print(f"araç hoparlörü: gaz → ses {1000 * gaz:.0f} ms, STOP → sessizlik {1000 * stop:.0f} ms")
        self.assertLess(gaz, 0.12)
        self.assertLess(stop, 0.12)

    def test_hizli_hesaplanir(self):
        import time
        self.motor("v8")
        self.k.korna, self.k.yavas = True, (1.0, False, 1.0)
        self.cal(0.2)
        t = time.process_time()
        self.cal(5.0)
        self.assertLess(time.process_time() - t, 1.0)        # gerçek zamanın beşte biri; Pi 5 bundan yavaştır


if __name__ == "__main__":
    unittest.main()
