# -*- coding: utf-8 -*-
"""Jiroskoplu savrulma düzeltmesi (../surus-dinamigi.md § 13): karttaki C++ ile benzetimdeki eşi aynı hesabı yapar; kapalı çevrim ve köprü.
C++ tarafının kapalı çevrim ve bozuk sensör denetimleri: bolge/masaustu/test_cekirdek.cpp → testSavrulma."""
import math
import os
import re
import types
import unittest

import savrulma
from tests import test_dinamik_kontrol, test_kopru
from tests.ortak import BOLGE

bm, CXX = test_kopru.bm, test_kopru.CXX


def dusmesiz(c):
    """Düşme sensörü seçeneği Hız 1'i ayrıca kısar (0,6 m/sn); onsuz Hız 1 ≈ 1,2 m/sn'dir, düzeltme 0,8 üstünde çalışır."""
    c["opsiyon"]["dusme"] = False


class Benzetim(test_dinamik_kontrol.Taban):
    def kur(self, **k):
        return super().kur(degis=dusmesiz, **k)

    def ac(self, d, **a):
        self.ayarla(d, "savrulma", seviye="dusuk")
        if a:
            self.ayarla(d, "savrulma", **a)
        return d.y.parca["savrulma"]

    def savrul(self, seviye, sur=(1.0, 0.0), kay=2.5, mod=0, **a):
        """Hız 1'de (tam gaz ≈ 1 m/sn) arka 0,6 sn kayar. Dönüş: (araç, burnun fazladan döndüğü açı °, verilen düzeltmeler)."""
        d = self.kur(app={"sim": True}, mod=mod)
        if seviye != "kapali":
            self.ac(d, seviye=seviye, gaz_kes=a.pop("gaz_kes", False), her_hiz=mod > 0, **a)
        d.sur(3, sur)
        ek, psi = [], d.s.psi
        d.s.kayma_wz = kay
        d.sur(0.6, sur, her=lambda w: ek.append(w.p.out_s))
        d.s.kayma_wz = 0.0
        d.sur(0.5, sur, her=lambda w: ek.append(w.p.out_s))
        return d, math.degrees(d.s.psi - psi), ek

    def test_savrulmayi_azaltir_sinirda_kalir_soner(self):
        _, yok, e0 = self.savrul("kapali")
        d, orta, e1 = self.savrul("orta")
        _, yuksek, e2 = self.savrul("yuksek")
        self.assertGreater(abs(yok), abs(orta) + 3)
        self.assertGreater(abs(orta), abs(yuksek))
        self.assertEqual(max(map(abs, e0)), 0.0)
        self.assertGreater(max(e1), 0.05)                     # burun sola kayıyor, direksiyon sağa
        self.assertLessEqual(max(map(abs, e1)), 0.10 + 1e-6)
        self.assertGreater(min(e1), -0.02)                    # salınmadı
        self.assertLess(abs(d.p.out_s), 0.01)
        self.assertGreaterEqual(d.y.ozet()["savrulma"]["say"], 1)

    def test_hizli_kipte_de(self):
        for sur in ((0.8, 0.0), (0.8, -0.3)):
            yok, var = (self.savrul(x, sur, mod=2)[1] for x in ("kapali", "yuksek"))
            self.assertLess(var, yok - 5)

    def test_virajda_da_calisir(self):
        kapali = self.savrul("kapali", (1.0, -0.4))[1]
        acik = self.savrul("yuksek", (1.0, -0.4))[1]
        self.assertLess(acik, kapali - 3)

    def test_normal_surusu_degistirmez(self):
        iz = []
        for s in ("kapali", "yuksek"):
            iz.append(self.savrul(s, (1.0, 0.7), kay=0.0)[2])
        for a, b in zip(*iz):
            self.assertAlmostEqual(a, b, places=6)

    def test_gaz_kesme_istege_bagli(self):
        d, _, _ = self.savrul("orta", kay=4.0, gaz_kes=True)
        self.assertTrue(any(0.02 < y < 0.7 * o for o, y in d.cikis[-60:]))
        d, _, _ = self.savrul("orta", kay=4.0)
        self.assertFalse(any(0.02 < y < 0.7 * o for o, y in d.cikis[-60:]))

    def test_once_dusuk_ve_hiz_1(self):
        d = self.kur(app={"sim": True}, mod=2)
        q = d.y.parca["savrulma"]
        self.assertEqual(q.ayar["seviye"], "kapali")
        self.assertEqual(d.y.sec("savrulma", {"seviye": "orta"}), "Önce Düşük ile dene")
        self.ac(d)
        self.assertIn("Sakin", d.y.ozet()["savrulma"]["neden"])
        d.sur(2, (0.6, 0.0))
        d.s.kayma_wz = 3.0
        d.sur(0.5, (0.6, 0.0))
        self.assertEqual(d.p.out_s, 0.0)

    def test_stop_sensor_ve_kilit_sifirlar(self):
        for ne in ("kilit", "imu"):
            d = self.kur(app={"sim": True}, mod=0)
            q = self.ac(d)
            d.sur(3, (1.0, 0.0))
            d.s.kayma_wz = 3.0
            d.sur(0.4, (1.0, 0.0))
            self.assertGreater(q.h.ek, 0.03)
            if ne == "kilit":
                d.p.set_lock(True)
            else:
                d.esp.imu = False
            d.sur(0.5, (1.0, 0.0))
            self.assertEqual((q.h.ek, d.p.out_s), (0.0, 0.0), ne)

    def test_iki_duzeltici_birlikte_calismaz(self):
        d = self.kur(app={"sim": True}, mod=0)
        d.p.yardim.h.duz_gitme = True
        self.assertIn("düz gitme", d.y.sec("savrulma", {"seviye": "dusuk"}))

    def test_kartsiz_aracta_acilmaz(self):
        d = self.kur(mod=0)
        self.assertIn("kart bağlı değil", d.y.sec("savrulma", {"seviye": "dusuk"}))

    def test_kendi_karakterinin_kaydiricisi(self):
        d = self.kur(app={"sim": True}, mod=0)
        q = d.y.parca["savrulma"]
        for x, guc in ((0, 0.0), (40, 0.06), (100, 0.15)):
            d.y.parca["kendi"].emir("kaydet", {"ad": f"K{x}", "hizlanma": 100, "direksiyon": 100, "savrulma": x, "birakma": 0})
            self.assertAlmostEqual(q.guc(), guc)

    def test_gercek_aracta_pi_karismaz_paket_gonderir(self):
        d = self.kur(mod=0)
        q = d.y.parca["savrulma"]
        giden = []
        q.kart = types.SimpleNamespace(savrulma=giden.append, sav_durum=lambda now: None)
        self.ac(d)
        d.sur(2, (1.0, 0.0))
        d.s.kayma_wz = 3.0
        d.sur(0.5, (1.0, 0.0))
        self.assertEqual(d.p.out_s, 0.0)
        self.assertEqual((len(giden[-1]), giden[-1][0] & 3, giden[-1][1]), (11, 3, 6))
        d.p.set_lock(True)
        n = len(giden)
        d.sur(0.04)
        self.assertEqual((len(giden) > n, giden[-1][0] & 1), (True, 0))      # STOP yayın sırasını beklemez
        self.assertIn("yanıt vermiyor", d.y.ozet()["savrulma"]["neden"])


@unittest.skipUnless(CXX, "C++ derleyicisi yok")
class Kart(unittest.TestCase):
    _k = test_kopru.Kopru
    setUpClass, tearDownClass = classmethod(_k.setUpClass.__func__), classmethod(_k.tearDownClass.__func__)
    kur, ilerle = _k.kur, _k.ilerle

    def hazir(self):
        self.kur()
        self.gaz = 1500
        self.kart.cmd("E 1 6c")
        self.b.esc_ac = True
        self.ilerle(4.0)
        self.assertEqual(self.kart.s[0], 2)

    def ornek(self, gz, periyot_us, n=0):
        """4 ms ilerler ve jiroskop örneği verir. gz rad/sn."""
        self.t = getattr(self, "t", round((self.saat.t - self.kart.t0) * 1000)) + 4
        self.saat.t = self.kart.t0 + self.t / 1000
        if self.t % 20 == 0:
            self.b.pulse_us(self.cfg["pca_channels"]["steer"], self.dir_us)
            self.b.pulse_us(self.cfg["pca_channels"]["esc"], 1500)
            self.link.step(self.saat.t)
        if self.yuk and self.t % 100 == 0:
            self.b.savrulma(self.yuk)
        self.kart.cmd(f"T {self.t}")
        ham = round(max(-32767, min(32767, math.degrees(gz) * 65.5)))
        self.kart.cmd(f"J 1 {self.t % 7} 0 8192 0 0 {ham} {periyot_us} {periyot_us // 2 if periyot_us < 900000 else 2000000}")
        self.b.feed(self.kart.usb)
        self.kart.usb = b""
        return math.radians(ham / 65.5)

    def test_iki_dil_ayni_hesap(self):
        self.hazir()
        yol, L, maks = 0.04746, 0.329, math.radians(24)
        self.dir_us, self.yuk = 1500, bytes([3, 12]) + b"".join(x.to_bytes(2, "little") for x in (4746, 329)) + bytes([24]) + b"".join(x.to_bytes(2, "little") for x in (1500, 400))
        for _ in range(900):                                 # durur: jiroskobun sıfırı oturur
            self.ornek(0.0, 900000)
        q, fark, en = savrulma.Duzeltme(), 0.0, 0.0
        for i in range(1500):
            t = i * 0.004
            v = 1.5 + math.sin(t)
            per = round(yol / v * 1e6)
            self.dir_us = 1500 + round(160 * math.sin(1.7 * t))
            gz = self.ornek(3.0 * math.sin(2.3 * t) * (1 if int(t) % 2 else 0.2), per)
            istenen = (self.b.steer_us - 1500) / 400
            q.adim(0.004, gz, yol / (per * 1e-6), istenen * maks, L, maks, 0.12)
            bek = max(min(1100, self.b.steer_us), min(max(1900, self.b.steer_us), self.b.steer_us + q.ek * 400))
            fark, en = max(fark, abs(self.kart.s[2] - bek)), max(en, abs(q.ek))
        self.assertGreater(en, 0.08)
        self.assertLessEqual(fark, 2.0)                      # µs
        self.assertIn(self.b.sav_durum(self.saat.t)[0], (2, 3, 5))

    def test_ayar_susunca_ve_stopta_sifir(self):
        self.hazir()
        self.dir_us, self.yuk = 1500, bytes([3, 15, 0x8A, 0x12, 0x49, 0x01, 24, 0xDC, 0x05, 0x90, 0x01])
        for _ in range(900):
            self.ornek(0.0, 900000)
        for _ in range(60):
            self.ornek(3.0, 19000)
        self.assertGreater(self.kart.s[2], 1530)
        self.yuk = None                                      # Pi'nin savrulma parçası sustu, sürüş paketi sürüyor
        for _ in range(100):
            self.ornek(3.0, 19000)
        self.assertEqual(self.kart.s[2], 1500)
        self.b.off_all()                                     # STOP / kapanış: darbe yok
        self.ornek(3.0, 19000)
        self.assertEqual(self.kart.s[1:4], (0, 0, 0))

    def test_tipler_ve_sabitler_ayni(self):
        def oku(ad):
            with open(os.path.join(BOLGE, "src", ad), encoding="utf-8") as f:
                return f.read()
        k, s = oku("kopru.h"), oku("savrulma.h")
        self.assertEqual(int(re.search(r"KP_SAVRULMA = 0x(\w+)", k)[1], 16), bm.KP_SAVRULMA)
        self.assertEqual(int(re.search(r"KP_SAV_DURUM = 0x(\w+)", k)[1], 16), bm.KP_SAV_DURUM)
        for c, py in (("TAVAN", savrulma.TAVAN), ("KAZANC", savrulma.KAZANC), ("OLU", savrulma.OLU), ("EN_AZ_MPS", savrulma.EN_AZ_MPS), ("HIZ", savrulma.HIZ),
                      ("SUZ_S", savrulma.SUZ_S), ("SERVO_S", savrulma.SERVO_S), ("UZUN_S", savrulma.UZUN_S)):
            self.assertAlmostEqual(float(re.search(rf"SAV_{c} = ([\d.]+)f", s)[1]), py, msg=c)
