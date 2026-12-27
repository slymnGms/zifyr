# -*- coding: utf-8 -*-
"""Yol sarsıntı haritası (sarsinti.py) ve metre başına enerji (metre_enerji.py)."""
import math
import types
import unittest

from tests.dinamik_ortak import Taban, bm
import mekanik
import metre_enerji
import sarsinti
from konum_sim import SahteArac

TUR = math.pi * 0.1


class Yurut:
    """Haritanın gördüğü en küçük araç: gerçek Mekanik ve sahte IMU, sürüş döngüsü 50 Hz, IMU 100 Hz."""

    def __init__(self, dizin, puruz=None, dengesiz=0.0, titresim=0.05):
        self.s = SahteArac(0.329, titresim_g=titresim, jiro_kayma_dps=0.0, psi=0.0)
        self.s.puruz, self.s.dengesiz = puruz, dengesiz
        self.t, self.yol = 100.0, 0.0
        self.m = mekanik.Mekanik(dizin, TUR, 43 / 13)
        m = {"patinaj": types.SimpleNamespace(on=False), "savrulma": types.SimpleNamespace(on=False)}
        h = types.SimpleNamespace(wz=0.0, kesik=False, m=m)
        self.p = types.SimpleNamespace(v=0.0, speed_src="wheel", kayip=types.SimpleNamespace(kopuk=False), power=types.SimpleNamespace(state="on"), notice=None,
                                       yardim=types.SimpleNamespace(h=h, bozuk=False), esp=types.SimpleNamespace(d={}, fresh=True), battery=types.SimpleNamespace(v=None, a=None),
                                       olcumler=types.SimpleNamespace(mekanik=self.m))
        self.d = types.SimpleNamespace(p=self.p, dizin=dizin, duvar=lambda: 1798205400, guvenilir=lambda: self.p.speed_src == "wheel" and not self.p.kayip.kopuk)
        self.h = sarsinti.Sarsinti(self.d)

    def sur(self, sn, v, delta=0.0):
        for _ in range(int(sn * 50)):
            for _ in range(2):
                self.t += 0.01
                o = self.s.imu(v, delta)
                self.m.kuyruk.append((self.t, o))
            self.yol += v * 0.02
            self.p.v, self.p.esp.d = v, {"gz": o["gz"], "odo": self.yol}
            self.m.adim(self.t, self.p)
            self.h.adim(self.p, self.t, 0.02)

    def kapat(self):
        self.h.kapat()
        self.m.kapat()


class Harita(Taban):
    def yurut(self, *a, **k):
        y = Yurut(k.pop("dizin", None) or self.dizin(), *a, **k)
        self.addCleanup(y.kapat)
        return y

    def test_bozuk_yer_dogru_yerde_gorunur(self):
        y = self.yurut(lambda X, Y: 3.0 if 10 < X < 14 else 0.0)
        y.sur(1.0, 0.0)
        y.sur(12.0, 2.5)
        n = y.h.n
        self.assertGreater(len(n), 30)
        kotu = [q[0] for q in n if q[2] >= sarsinti.ESIK_MM[1]]
        self.assertTrue(kotu)
        self.assertTrue(all(9.0 < x < 15.0 for x in kotu), kotu)
        self.assertGreaterEqual(max(kotu) - min(kotu), 2.0)
        self.assertTrue(all(q[2] < sarsinti.ESIK_MM[0] for q in n if q[0] < 8.5 or q[0] > 15.5))

    def test_ayni_yol_farkli_hizda_ayni_puruz(self):
        orta = []
        for v in (2.0, 4.0):
            y = self.yurut(lambda X, Y: 2.0)
            y.sur(10.0, v)
            orta.append(sorted(q[2] for q in y.h.n)[len(y.h.n) // 2])
        self.assertAlmostEqual(orta[0], orta[1], delta=0.35 * max(orta))
        self.assertGreater(min(orta), sarsinti.ESIK_MM[0])

    def test_dengesiz_teker_yol_sayilmaz(self):
        """Tekerin kendi titreşimi mekanik.py'nin işidir; haritada görünürse bütün yol bozuk çıkardı."""
        y = self.yurut(dengesiz=2.0)
        y.sur(8.0, 4.0)
        self.assertTrue(y.h.n)
        self.assertLess(max(q[2] for q in y.h.n), sarsinti.ESIK_MM[0])

    def test_viraj_bozuk_yol_sayilmaz(self):
        y = self.yurut()
        y.sur(10.0, 2.5, 0.25)
        self.assertTrue(y.h.n)
        self.assertLess(max(q[2] for q in y.h.n), sarsinti.ESIK_MM[0])

    def test_hiz_guvenilmezse_harita_durur(self):
        y = self.yurut(lambda X, Y: 3.0)
        y.sur(4.0, 2.5)
        n = len(y.h.n)
        y.p.kayip.kopuk = True
        y.sur(1.0, 2.5)
        y.p.kayip.kopuk = False                              # hız geri gelse de yer bilinmiyor
        y.sur(4.0, 2.5)
        self.assertEqual(len(y.h.n), n)
        self.assertTrue(y.h.ozet(0)["koptu"])

    def test_surus_bitince_saklanir_silinir_geri_gelir(self):
        yer = self.dizin()
        y = self.yurut(lambda X, Y: 2.0, dizin=yer)
        y.sur(6.0, 2.5)
        y.p.power.state = "off"
        y.sur(0.1, 0.0)
        self.assertEqual((len(y.h.surus), y.h.n), (1, []))
        y.h.emir("sil", {})
        self.assertEqual(y.h.detay(0)["surusler"], [])
        y.h.emir("geri", {})
        y.kapat()
        self.assertEqual(len(self.yurut(dizin=yer).h.surus), 1)

    def test_mekanik_olcumu_degismedi(self):
        """Harita aynı örnekleri dinler, titreşim izini etkilemez."""
        sonuc = []
        for dinle in (True, False):
            y = self.yurut(dengesiz=0.3)
            if not dinle:
                y.m.dinle = None
            y.sur(10.0, 4.0)
            sonuc.append({k: [list(l) for l in v.values()] for k, v in y.m.simdi.items()})
        self.assertEqual(*sonuc)


class Enerji(Taban):
    def sur(self, d, sn, gaz):
        for _ in range(int(sn / 0.02)):
            d.adim((gaz, 0.0))
            d.y.adim(d.p)

    def test_wh_metre_ve_elektronik_payi(self):
        d = self.kur(dizin=self.dizin(), mod=1)
        e = d.y.parca["enerji"]
        self.sur(d, 8.0, 0.0)
        v = d.p.battery.v
        self.assertAlmostEqual(e.bos_w, 0.9 * v, delta=0.5)      # benzetimdeki pil: elektronik 0,9 A
        self.sur(d, 10.0, 1.0)
        self.assertIsNone(d.y.ozet()["enerji"]["wh_km"])         # 200 m olmadan sonuç yok
        self.sur(d, 140.0, 1.0)
        s = d.y.detay()["enerji"]["satir"][0]
        hiz = 0.30 * d.g["v_full_mps"]
        bekle = (0.9 + 14 * 0.30 ** 1.5) * v / 3.6 / hiz
        self.assertAlmostEqual(s["wh_km"], bekle, delta=0.1 * bekle)
        self.assertAlmostEqual(s["elektronik"], 0.9 * v / 3.6 / hiz, delta=0.1 * s["elektronik"])
        self.assertEqual((s["mod"], s["karakter"], s["lastik"]), ("Hız 2", "normal", "yol"))
        d.y.kapat()

    def test_hiz_olculmezken_sayilmaz(self):
        d = self.kur(mod=1)
        self.sur(d, 8.0, 0.0)
        self.sur(d, 3.0, 1.0)
        self.teker_kopar(d)
        self.sur(d, 2.0, 1.0)
        self.assertTrue(d.p.kayip.kopuk)
        x = [list(q) for q in d.y.parca["enerji"].satir.values()]
        self.sur(d, 5.0, 1.0)
        self.assertEqual([list(q) for q in d.y.parca["enerji"].satir.values()], x)

    def test_lastik_ayri_sayilir_silinen_geri_gelir(self):
        d = self.kur(mod=1)
        e = d.y.parca["enerji"]
        e.satir = {"1|normal|yol": [2.0, 300.0, 0.5]}
        e.emir("sil", {})
        self.assertEqual(e.satir, {})
        e.satir = {"1|normal|yol": [1.0, 100.0, 0.5]}
        e.emir("geri", {})
        self.assertEqual(e.satir["1|normal|yol"], [3.0, 400.0, 1.0])
        self.assertIsNone(e.emir("lastik", {"lastik": "toprak"}))
        self.assertIsNone(d.y.ozet()["enerji"]["wh_km"])
        self.assertIsNotNone(e.emir("lastik", {"lastik": "../x"}))

    def test_menzil_yedegi_saymaz(self):
        d = self.kur(mod=1)
        d.p.pil.kalan, d.p.battery.v = d.p.pil.mah, 12.0
        e = d.y.parca["enerji"]
        self.assertAlmostEqual(e.menzil(20.0), 0.95 * d.p.pil.mah / 1000 * 12.0 / 20.0 * 1000, delta=10)
        d.p.pil.kalan = None
        self.assertIsNone(e.menzil(20.0))


if __name__ == "__main__":
    unittest.main()
