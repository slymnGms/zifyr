# -*- coding: utf-8 -*-
"""Zemin tutuşu: gerçek Pilot + kayan lastikli basit araç. Ölçüm araca komut vermez, STOP keser, karakteri kendisi değiştirmez.
Çalıştır:  python3 -m unittest tests.test_zemin"""
import json
import os
import random
import tempfile
import types
import unittest
from unittest import mock

from tests import test_konfor as tk

bm = tk.bm
import zemin as zm                                           # noqa: E402


class Kaygan(tk.Arac):
    """Gövde ve teker ayrı: fren isteği zeminin sınırını aşınca teker kilitlenir, gövde mu·g ile yavaşlar.
    İvmeölçer 20 Hz, sıfır kayması, gürültü ve burun dalışıyla okunur."""
    MOD, MU = 2, 0.2

    def setUp(self):
        super().setUp()
        self.p.kayit = None
        self.rnd, self.ws, self.n, self.gurultu, self.olcek = random.Random(3), 0.0, 0, 0.02, 1.0
        self.yazilan = []
        self.z = zm.Zemin(self.p.cfg, bm.SurusOlcer, lambda ad, v: self.yazilan.append((ad, v)) or True, duvar=lambda: 1798205400)
        self.sur(1.5)

    def sur(self, sn, t=None, s=None, her=None):
        if not hasattr(self, "z"):
            return super().sur(sn, t, s, her)
        self.t = self.t if t is None else t
        p = self.p
        for i in range(round(sn * 50)):
            self.saat.t += 0.02
            if i % 3 == 0:
                p.command("ws", self.t, 0.0, False, kim=tk.EKRAN)
            out, once = p.out_t, self.v
            if out < -0.02 and p.esc_fwd or (self.ws < 0.05 < self.v):
                istek = -out * 9.0 if out < 0 else 0.0
                if istek > self.MU * 9.81 or self.ws < self.v - 0.05:
                    self.ws = max(0.0, self.ws - 15 * 0.02) if out < -0.02 else self.v
                    self.v = max(0.0, self.v - self.MU * 9.81 * 0.02)
                else:
                    self.v = self.ws = max(0.0, self.v - istek * 0.02)
            else:
                self.v += max(-3.5, min(4.5, (out * 8 - self.v) / 0.45 if abs(out) > 0.02 else -(0.6 + 0.35 * self.v) if self.v > 0 else 0)) * 0.02
                self.v = self.ws = self.v if out < -0.02 else max(0.0, self.v)
            self.a = (self.v - once) / 0.02
            self.n += 1
            if self.n % 3 == 0:
                e = self.esp
                e.odo += abs(self.ws) * 0.06
                e.t = self.saat()
                e.d = {"ws": round(abs(self.ws), 2), "odo": round(e.odo, 1), "pitch": e.egim, "roll": 0.0, "gz": 0.0,
                       "ax": self.olcek * self.a / 9.81 + 0.03 + self.rnd.gauss(0, self.gurultu)}
            p.tick(0.02)
            p.apply()
            self.z.adim(self.saat(), p)
            if her:
                her()

    def basla(self, tur="fren", onay=True):
        return self.z.basla(tur, onay, self.p, self.saat())

    def frenle(self, gaz=1.0, sn=1.5):
        self.sur(sn, t=gaz)
        self.sur(0.02, t=-1.0)
        for _ in range(200):
            self.sur(0.02)
            if self.v < 0.02 and self.z.fren is None:
                break
        self.sur(2.0, t=0.0)

    def olc(self):
        self.assertIsNone(self.basla())
        for _ in range(zm.N):
            self.frenle()
        self.assertEqual(self.z.durum, "bitti", self.z.yazi)
        return self.z.sonuc


class KayganZemin(Kaygan):
    def test_kayma_sinirini_bulur_kaygan_onerir(self):
        s = self.olc()
        self.assertTrue(s["kaydi"])
        self.assertAlmostEqual(s["deger"], 0.2 * 9.81, delta=0.4)
        self.assertEqual((s["oneri"], s["araca"], s["cok_kaygan"]), ("kaygan", None, False))
        self.assertEqual(self.p.karakter.secili, "normal")    # yalnız önerir
        self.assertEqual(self.z.araca_yaz(), "Yazılacak ölçüm yok")
        self.assertIsNone(self.p.olcucu)
        json.dumps(self.z.liste("fren", self.p, self.saat()))


class CokKaygan(Kaygan):
    MU = 0.1

    def test_uyarir(self):
        s = self.olc()
        self.assertEqual((s["oneri"], s["cok_kaygan"]), ("kaygan", True))


class Asfalt(Kaygan):
    MU = 0.9

    def test_kayma_yoksa_en_az_der_oneri_yok_deger_araca_yazilabilir(self):
        s = self.olc()
        self.assertFalse(s["kaydi"])
        self.assertIsNone(s["oneri"])
        self.assertAlmostEqual(s["deger"], 4.05, delta=0.6)
        self.assertEqual(self.yazilan, [])                    # istenmeden yazılmaz
        self.assertIsNone(self.z.araca_yaz())
        (ad, v), = self.yazilan
        self.assertEqual(ad, "esc_brake_mps2")
        self.assertAlmostEqual(v, 9.0, delta=1.2)

    def test_onay_ve_kosullar(self):
        self.assertIn("onayla", self.basla(onay=False))
        self.assertIn("onayla", self.basla(onay=1))
        self.assertEqual(self.basla("ucus"), "Bilinmeyen ölçüm")
        self.p.set_lock(True)
        self.assertIn("STOP açık", self.basla())
        self.p.set_lock(False)
        self.sur(0.2)
        self.sur(1, t=0.5)
        self.assertIn("Önce dur", self.basla())
        self.sur(4, t=0.0)
        self.esp.egim = 5.0
        self.sur(2)
        self.assertIn("en çok 3°", self.basla())
        self.esp.egim = 0.0
        self.sur(2)
        self.assertIsNone(self.basla())
        self.assertIn("Başka", self.basla())

    def test_kendi_acilan_park_modu_engel_degil(self):
        """Fren basılı kalınca Pilot geriye geçer ve park modu kendiliğinden açılır: sonraki ölçüm yine başlayabilmeli."""
        self.p.park, self.p._park_auto = True, False
        self.assertIn("Park modu açık", self.basla())
        self.p.park, self.p._park_auto = True, True
        self.assertIsNone(self.basla())

    def test_stop_her_an_keser(self):
        self.assertIsNone(self.basla())
        self.sur(1.2, t=1.0)
        self.p.set_lock(True)
        self.sur(0.04)
        self.assertEqual((self.z.durum, self.z.yazi, self.p.olcucu), ("gecersiz", "STOP’a basıldı", None))
        self.assertLessEqual(self.p.out_t, 0.0)

    def test_fren_ortasinda_stop(self):
        self.assertIsNone(self.basla())
        self.sur(1.5, t=1.0)
        self.sur(0.1, t=-1.0)
        self.p.set_lock(True)
        self.sur(1)
        self.assertEqual(self.z.durum, "gecersiz")
        self.assertEqual(self.z.gecmis, [])

    def test_komut_ve_sinir_degismez(self):
        """Aynı sürüş, ölçüm açık ve kapalı: araca giden gaz birebir aynı."""
        def kos(olc):
            self.setUp()
            iz = []
            if olc:
                self.assertIsNone(self.basla())
            self.sur(1.5, t=1.0, her=lambda: iz.append(self.p.out_t))
            self.sur(1.0, t=-1.0, her=lambda: iz.append(self.p.out_t))
            return iz
        self.assertEqual(kos(True), kos(False))

    def test_erken_birakilan_fren_sayilmaz(self):
        self.assertIsNone(self.basla())
        self.sur(1.5, t=1.0)
        self.sur(0.14, t=-1.0)
        self.sur(3, t=0.0)
        self.assertEqual(self.z.ornek, [])
        self.assertIn("yeniden dene", self.z.yazi)

    def test_uyusmayan_ivmeolcer_sayilmaz(self):
        self.assertIsNone(self.basla())
        self.olcek = 0.3
        self.frenle()
        self.assertEqual(self.z.ornek, [])
        self.assertIn("uyuşmadı", self.z.yazi)
        self.olcek = 1.0
        for _ in range(3):
            self.frenle()
        self.assertIsNone(self.z.sonuc["araca"])

    def test_sure_dolar_ve_sensor_susar(self):
        self.assertIsNone(self.basla())
        self.sur(121)
        self.assertEqual(self.z.yazi, "Süre doldu")
        self.assertIsNone(self.basla())
        self.esp.d = {k: v for k, v in self.esp.d.items() if k != "ws"}
        self.saat.t += 1
        self.z.adim(self.saat(), self.p)
        self.assertEqual(self.z.yazi, "Teker hızı ölçülemiyor")

    def test_yavaslama_olcumu(self):
        self.assertIsNone(self.basla("yavaslama"))
        for _ in range(3):
            self.sur(2, t=1.0)
            self.sur(4, t=0.0)
        self.assertEqual(self.z.durum, "bitti")
        self.assertAlmostEqual(self.z.sonuc["araca"], 1.2, delta=0.4)

    def test_benzetimde_araca_yazilmaz(self):
        self.z.kaydet = None
        self.olc()
        self.assertIn("Benzetimde", self.z.araca_yaz())


class Kurallar(unittest.TestCase):
    FIRM = {"normal": 6.0, "hali": 5.0, "kaygan": 1.5}

    def test_oneri(self):
        for a, k, b in ((6.5, True, "normal"), (5.5, True, "hali"), (4.9, True, "kaygan"), (0.5, True, "kaygan"), (9.0, False, None), (1.0, False, None)):
            self.assertEqual(zm.oner(a, k, self.FIRM), b, a)

    def test_gecmis_saklanir_silinir_geri_gelir(self):
        cfg = {"assist": {"firm_mps2": 6.0}}
        with tempfile.TemporaryDirectory() as d:
            y = os.path.join(d, "zemin.json")
            with open(y, "w") as f:
                json.dump({"gecmis": [{"no": 1, "tur": "fren", "deger": 2.0}, {"tur": "x"}, 5, {"tur": "fren", "deger": None}]}, f)
            z = zm.Zemin(cfg, None, dosya=y)
            self.assertEqual(len(z.gecmis), 1)
            z.sil()
            z.dosya.bekle()
            self.assertEqual(zm.Zemin(cfg, None, dosya=y).gecmis, [])
            z.geri_al()
            z.dosya.bekle()
            self.assertEqual(len(zm.Zemin(cfg, None, dosya=y).gecmis), 1)

    def test_benzetim_zemini_yalniz_benzetimde(self):
        with mock.patch.dict(os.environ, {"ZIFYR_SIM_TUTUS": "0.2"}):
            self.assertIsNone(zm.Zemin({}, None).simt)
            z = zm.Zemin({}, None, sim=True).simt
        p, t, a = types.SimpleNamespace(v=2.0, out_t=0.3, esc_fwd=True, cfg={"assist": {"esc_brake_mps2": 9.0}}), 0.0, []
        z.oku(t, p, {})
        p.out_t = -0.45
        for _ in range(100):
            t, p.v = t + 0.02, max(0.0, p.v - 0.081)
            a.append(z.oku(t, p, {"ax": 0.0, "ws": p.v}))
        self.assertAlmostEqual(-a[10]["ax"], 0.2)
        self.assertLess(a[10]["ws"], z.v + 1.7)
        self.assertEqual(z.v, 0.0)


if __name__ == "__main__":
    unittest.main()
