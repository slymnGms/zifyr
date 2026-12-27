# -*- coding: utf-8 -*-
"""V8'in devir modeli (devir.py): rölanti, atalet, debriyaj, vites, ara gaz, devir kesici. numpy istemez."""
import unittest

from tests.motor_surus import VMAX, surus
from devir import MARS_S, Devir
from vites import PAKET

DT = 0.02
V8 = [a for a, p in PAKET.items() if "oranlar" in p]


class DevirTesti(unittest.TestCase):
    def kos(self, ad, gaz, hiz=lambda t: 0.0, sn=5.0, dt=DT, **ek):
        d, L = Devir(PAKET[ad]), []
        for i in range(int(sn / dt)):
            t = i * dt
            d.adim(dt, gaz(t), hiz(t), VMAX, True, **ek)
            L.append((t, d.devir, d.yuk, d.ates, d.no, d.gecti))
        return L

    def test_rolanti_gezinir_ama_kacmaz(self):
        for ad in V8:
            r, L = PAKET[ad]["rolanti"], [x[1] for x in self.kos(ad, lambda t: 0.0, sn=20) if x[0] > 3]
            self.assertLess(max(L), 1.06 * r, ad)
            self.assertGreater(min(L), 0.94 * r, ad)
            self.assertGreater(max(L) - min(L), 0.01 * r, ad)

    def test_mars_sonra_rolanti(self):
        L = self.kos("v8", lambda t: 1.0, sn=1.5)
        self.assertTrue(all(not x[3] and x[1] < 300 for x in L if x[0] < MARS_S - DT))      # gaz marşı hızlandırmaz
        self.assertTrue(all(x[3] for x in L if MARS_S + DT < x[0] < MARS_S + 0.2))

    def test_bosta_gaz_ataletli_yukselir_gaz_kesince_yavas_iner(self):
        for ad in V8:
            p, L = PAKET[ad], self.kos(ad, lambda t: 1.0 if 2 <= t < 4 else 0.0, sn=8, bosta=True)
            cik = next(t for t, d, *_ in L if t > 2 and d > 0.95 * p["sinir"]) - 2
            in_ = next(t for t, d, *_ in L if t > 4 and d < 1.3 * p["rolanti"]) - 4
            self.assertTrue(0.25 < cik < 1.2, (ad, cik))
            self.assertGreater(in_, 1.15 * cik, ad)
            self.assertTrue(all(b - a < 0.12 * p["sinir"] for (_, a, *_), (_, b, *_) in zip(L, L[1:])), ad)

    def test_devir_kesici_siniri_asmaz_ve_kesik_kesik(self):
        for ad in V8:
            L = [x for x in self.kos(ad, lambda t: 1.0 if t > 2 else 0.0, sn=6, bosta=True) if x[0] > 4]
            self.assertLessEqual(max(x[1] for x in L), PAKET[ad]["sinir"], ad)
            gecis = sum(a[3] != b[3] for a, b in zip(L, L[1:]))
            self.assertTrue(16 < gecis < 80, (ad, gecis))    # 2 saniyede 8…40 kesme

    def test_kalkista_debriyaj_kayar(self):
        L = self.kos("v8", lambda t: 1.0 if t > 2 else 0.0, lambda t: max(0.0, 2.0 * (t - 2)), sn=3)
        t, d = next((t, d) for t, d, *_ in L if t > 2.3)
        teker = PAKET["v8"]["sinir"] * 2.0 * (t - 2) / (1.1 * VMAX * PAKET["v8"]["oranlar"][0])
        self.assertGreater(d, teker + 300)                   # motor tekerden önde

    def test_surus_vitesleri_sirayla_ve_devir_duser(self):
        for ad in V8:
            n, d, L = len(PAKET[ad]["oranlar"]), Devir(PAKET[ad]), []
            for t, g, v, _, f in surus(DT):
                d.adim(DT, g, v, VMAX, True, fren=f)
                L.append((t, d.devir, d.yuk, d.ates, d.no, d.gecti))
            yuk = [i for i, x in enumerate(L) if x[5] > 0]
            self.assertEqual([L[i][4] for i in yuk][:n - 1], list(range(2, n + 1)), ad)
            s = int(PAKET[ad]["kesinti"] / DT)
            for i in yuk[:n - 1]:
                self.assertFalse(any(x[3] for x in L[i + 1:i + s - 1]), ad)      # ateşleme kesilir
                self.assertLess(L[i + s + 3][1], 0.93 * L[i - 1][1], ad)
            self.assertFalse(any(x[5] > 0 for x in L if 11.4 < x[0] < 14.5 or x[0] > 22.2), ad)      # gazı bırakınca vites büyümez
            asa = [i for i, x in enumerate(L) if x[5] < 0]
            self.assertEqual(L[-1][4], 1, ad)
            i = asa[0]
            self.assertGreater(max(x[1] for x in L[i:i + 12]), 1.1 * L[i - 1][1], ad)      # ara gaz
            self.assertTrue(all(b[0] - a[0] >= 0.28 for a, b in zip([L[j] for j in yuk + asa], [L[j] for j in (yuk + asa)[1:]]) if b[0] > a[0]), ad)

    def test_vites_arasinda_gidip_gelmez(self):
        for ad in V8:
            for g in (0.15, 0.4, 0.7, 1.0):
                for k in range(3, 40):
                    v = k * VMAX / 40
                    L = self.kos(ad, lambda t: g, lambda t: v, sn=12)
                    self.assertEqual(sum(x[5] != 0 for x in L if x[0] > 6), 0, (ad, g, v))

    def test_kapaninca_sifirlanir(self):
        d = Devir(PAKET["v8"])
        for _ in range(100):
            d.adim(DT, 1.0, 1.0, VMAX, True)
        d.adim(DT, 1.0, 1.0, VMAX, False)
        self.assertEqual((d.devir, d.yuk, d.ates, d.no, d.carpan), (0.0, 0.0, 0, 1, 1.0))

    def test_bozuk_girdi_ve_dongu_hizi(self):
        """Çevrimin hızı (10…100 ms) sonucu bozmaz, uç girdiler sınırı aşmaz."""
        for dt in (0.0116, 0.02, 0.1):
            d = Devir(PAKET["v8_yaris"])
            for i in range(int(20 / dt)):
                d.adim(dt, (5.0, -1.0, 0.5)[i // 20 % 3], (50.0, -3.0, 2.0)[i // 13 % 3], (0.0, 6.0)[i // 31 % 2], True)
                self.assertTrue(0 < d.devir <= 8800 and 0 <= d.yuk <= 1 and 0 <= d.carpan <= 1)


if __name__ == "__main__":
    unittest.main()
