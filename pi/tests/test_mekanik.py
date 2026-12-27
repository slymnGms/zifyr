# -*- coding: utf-8 -*-
"""Titreşimden mekanik uyarı: sahte IMU, bilinen dengesizlik ve zemin. Gerçek araçta hiçbir titreşim ölçülmedi.
Çalıştır:  python3 -m unittest tests.test_mekanik"""
import json
import math
import random
import tempfile
import types
import unittest
from pathlib import Path

from tests.ortak import ayar

bm, _ = ayar()
import mekanik as mk                                         # noqa: E402

TUR = math.pi * 0.1


class Yol:
    """100 Hz IMU: zemin gürültüsü + teker turuyla (ve orta mil turuyla) yinelenen titreşim. Genlik 5 m/sn'deki g, hızın karesiyle artar."""

    def __init__(self, tohum=1):
        self.r, self.t, self.tur = random.Random(tohum), 0.0, 0.0
        self.zemin, self.teker, self.mil, self.karo_m, self.karo = 0.15, 0.02, 0.0, 0.0, 0.0

    def ornek(self, v):
        self.t += 0.01
        self.tur += v * 0.01 / TUR
        k, a = (v / 5) ** 2, 2 * math.pi * self.tur
        g = lambda: self.r.gauss(0, self.zemin * v / 5)      # noqa: E731
        s = {"ay": 0.4 * self.teker * k * math.sin(a) + g(),
             "az": 1 + self.teker * k * math.cos(a) + self.mil * math.cos(a * 43 / 13) + g()}
        if self.karo_m:                                      # derz: karo boyunda bir vuruş
            s["az"] += self.karo * math.cos(2 * math.pi * self.tur * TUR / self.karo_m)
        return self.t, s


class Mekanik(unittest.TestCase):
    def setUp(self):
        self.k = tempfile.TemporaryDirectory()
        self.addCleanup(self.k.cleanup)
        self.y = Yol()
        self.m = self.ac()

    def ac(self, **k):
        m = mk.Mekanik(Path(self.k.name), TUR, 43 / 13, saat=lambda: 1798205400, **k)
        self.addCleanup(m.kayit.kapat)
        return m

    def sur(self, sn, v=5.5, oynama=0.1, bitir=True):
        for i in range(int(sn * 100)):
            t, s = self.y.ornek(v + oynama * math.sin(i / 90))
            self.m.ornek(t, s, v + oynama * math.sin(i / 90))
        if bitir:
            self.m.surus_bitti()
        else:
            return self.m.d["uyari"]

    def ogren(self, v=5.5):
        for _ in range(mk.OGREN_SURUS):
            self.sur(20, v)
        self.assertFalse(self.m.ogreniyor())

    def test_genlik_dogru_olculur(self):
        """Bilinen genlik, zemin gürültüsünün altından ±%15 ile geri okunur."""
        self.y.teker = 0.10
        self.sur(40, 5.5, bitir=False)
        beklenen = 0.10 * 1.21 * math.hypot(1, 0.4)
        self.assertAlmostEqual(math.sqrt(self.m._guc_se(self.m.simdi["teker"][5])[0]), beklenen, delta=0.15 * beklenen)

    def test_saglam_aracta_uyari_yok(self):
        """Yirmi farklı gürültüyle öğrenme + 10 dakika sürüş: hiç yanlış uyarı yok."""
        for tohum in range(20):
            self.y = Yol(tohum)
            self.m.yeni_iz()
            self.ogren()
            for _ in range(5):
                self.assertIsNone(self.sur(24, bitir=False), tohum)
                self.m.surus_bitti()

    def test_dengesiz_teker(self):
        self.ogren()
        self.y.teker = 0.12
        u = self.sur(20, bitir=False)
        self.assertEqual((u["ad"], u["hiz"]), ("teker", 5))
        self.assertGreater(u["kat"], 2)
        self.assertEqual(self.m.karne()["durum"], "artti")

    def test_egik_orta_mil_dusuk_hizda(self):
        self.ogren(2.5)
        self.y.mil = 0.12
        self.assertEqual(self.sur(40, 2.5, 0.05, bitir=False)["ad"], "mil")

    def test_gevsek_teker(self):
        """Sallanan tekerin genliği turdan tura değişir."""
        self.ogren()
        for _ in range(60):
            self.y.teker = self.y.r.uniform(0.05, 0.3)
            self.sur(0.5, bitir=False)
        self.assertEqual(self.m.d["uyari"]["ad"], "teker")

    def test_bozuk_zemin_uyari_degil(self):
        """Halıda öğrenip üç kat bozuk asfaltta sürmek mekanik arıza sayılmaz."""
        for tohum in range(10):
            self.y = Yol(tohum)
            self.m.yeni_iz()
            self.ogren()
            self.y.zemin *= 3
            self.assertIsNone(self.sur(60, bitir=False), tohum)

    def test_karo_derzi_uyari_degil(self):
        """20 ve 60 cm'lik karo; teker çevresine (31 cm) denk boy ayırt edilemez, belgede yazılı."""
        self.ogren()
        for boy in (0.20, 0.60):
            self.y.karo_m, self.y.karo = boy, 0.2
            self.assertIsNone(self.sur(20, bitir=False), boy)

    def test_olculmeyen_hiz_karsilastirilmaz(self):
        self.ogren()
        self.y.teker = 0.2
        self.assertIsNone(self.sur(20, 3.5, bitir=False))
        s = [x for x in self.m.karne()["satir"] if x["hiz"] == 3 and x["ad"] == "teker"][0]
        self.assertEqual((s["temel"], s["kat"]), (False, None))

    def test_ogrenirken_uyari_yok_ve_iz_sonra_degismez(self):
        self.y.teker = 0.1
        self.assertIsNone(self.sur(20, bitir=False))
        self.assertEqual(self.m.karne()["durum"], "ogreniyor")
        self.m.surus_bitti()
        for _ in range(4):
            self.sur(20)
        once = json.dumps(self.m.d["temel"])
        for _ in range(3):
            self.sur(20)
        self.sur(20, 7.5)                                    # öğrenme bitti: yeni dilim de öğrenilmez
        self.assertEqual(json.dumps(self.m.d["temel"]), once)

    def test_hizlanma_viraj_ve_bosluk_sayilmaz(self):
        for i in range(3000):                                # 3 → 9 m/sn hızlanma, yeniden
            v = 3 + 0.05 * (i % 120)
            t, s = self.y.ornek(v)
            self.m.ornek(t, s, v, uygun=i % 120 != 0)
        self.assertEqual(self.m.n, 0)
        for i in range(3000):                                # pencere dolmadan viraj
            t, s = self.y.ornek(5.5)
            self.m.ornek(t, s, 5.5, uygun=i % 50 != 0)
        self.assertEqual(self.m.n, 0)
        for i in range(3000):                                # IMU her 0,6 sn'de bir kopuyor
            if i % 60 == 0:
                self.y.t += 0.4
            t, s = self.y.ornek(5.5)
            self.m.ornek(t, s, 5.5)
        self.assertEqual(self.m.n, 0)

    def test_toplu_gelen_ornekler(self):
        """USB örnekleri beşer beşer aynı anda gelir: ölçüm bozulmaz."""
        self.y.teker = 0.10
        for i in range(4000):
            t, s = self.y.ornek(5.5)
            self.m.ornek(math.ceil(t * 20) / 20, s, 5.5)
        self.assertGreater(self.m.n, 40)
        beklenen = 0.10 * 1.21 * math.hypot(1, 0.4)
        self.assertAlmostEqual(math.sqrt(self.m._guc_se(self.m.simdi["teker"][5])[0]), beklenen, delta=0.2 * beklenen)

    def test_kontrol_sikinca_duzelme_ve_yeni_iz(self):
        self.ogren()
        self.y.teker = 0.12
        self.sur(20)
        self.assertIsNotNone(self.m.d["uyari"])              # sürüş bitince uyarı durur
        self.m.kontrol()
        self.assertIsNone(self.m.d["uyari"])
        self.assertIsNotNone(self.sur(20, bitir=False))      # titreşim sürüyor: yeniden uyarır
        self.y.teker = 0.02
        self.assertIsNone(self.sur(45, bitir=False))         # bijon sıkıldı: kendiliğinden kalkar
        self.m.yeni_iz()
        self.assertEqual((self.m.d["surus"], self.m.karne()["durum"]), (0, "ogreniyor"))

    def test_kayit_kalir_ve_bozuk_dosya_acilisi_durdurmaz(self):
        self.ogren()
        self.y.teker = 0.12
        self.sur(20)
        self.m.kapat()
        m = self.ac()
        self.assertEqual((m.d["temel"], m.d["uyari"]["ad"]), (self.m.d["temel"], "teker"))
        for y in Path(self.k.name).glob("mekanik.*.json"):
            y.write_text("{")
        m = self.ac()
        self.assertEqual((m.d["surus"], m.karne()["kayit"]), (0, "bozuk"))

    def test_yavas_sensor_olculmez(self):
        self.assertEqual(self.ac(ts=0.05).karne()["durum"], "olculmez")


class Pilotla(unittest.TestCase):
    """Aynı yol araçtaki gibi: SahteArac → Yardim → kuyruk → Mekanik."""

    def test_benzetimde_uctan_uca(self):
        with tempfile.TemporaryDirectory() as k:
            _, cfg = ayar()
            esp = types.SimpleNamespace(sim=True, fresh=False, d={}, ornekler=[])
            y = bm.surucu_yardim.Yardim(cfg, esp)
            m = mk.Mekanik(Path(k), TUR, 43 / 13, y.h.ts)
            self.addCleanup(m.kayit.kapat)
            y.titresim = m.kuyruk
            p = types.SimpleNamespace(yardim=y, v=0.0, speed_src="hall", power=types.SimpleNamespace(state="on", dark=False, drive_ok=True), notice=None,
                                      inp={"t": 0.0, "s": 0.0}, out_s=0.0, out_t=0.0, locked=False, service=False)
            t = 0.0

            def sur(sn):
                nonlocal t
                p.power.state = "on"
                for _ in range(int(sn * 50)):
                    t += 0.02
                    p.v = min(5.5, p.v + 0.06)
                    y._adim(t, 0.02, p)
                    m.adim(t, p)

            def dur():
                p.power.state = "off"
                m.adim(t, p)
            for _ in range(mk.OGREN_SURUS):
                sur(20)
                dur()
            self.assertEqual(m.karne()["durum"], "izliyor")
            sur(20)
            self.assertNotIn("Titreşim", (p.notice or ("",))[0])
            y.sahte.dengesiz = 0.15
            sur(40)                                          # sürüş ortasında başladı: eski ölçümler listeden çıkana dek bekler
            self.assertEqual(m.karne()["durum"], "artti")
            self.assertIn("tekerleri kontrol et", p.notice[0])
            p.notice = None
            sur(5)
            self.assertIsNone(p.notice)                      # bir kez söylenir


if __name__ == "__main__":
    unittest.main()
