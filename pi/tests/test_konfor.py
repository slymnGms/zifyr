# -*- coding: utf-8 -*-
"""Sürüş konforu: hız sabitlemenin her bırakma koşulu, otomatik far, performans ölçümü, fotoğraf deposu, dönüş sinyali, karşılama ışığı,
kameradaki yol çizgisi, kumanda düzenleri ve panel bağlantısı.
Sunucu ve donanım gerekmez; saat elle ilerletilir. Çalıştır:  python3 -m unittest tests.test_konfor"""
import asyncio
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

from tests.ortak import PI, Saat, zifyr, surus

bm = zifyr()
import foto                                                  # noqa: E402  (zifyr.py pi/ klasörünü yola ekler)
import hiz_sabit                                             # noqa: E402
import isik_ek                                               # noqa: E402
import konfor                                                # noqa: E402
import konfor_sim                                            # noqa: E402
import oto_far                                               # noqa: E402

EKRAN = 7                                                    # sürüş ekranının kimliği


class Teker:
    """Gerçek araçtaki gibi ölçen teker sensörü (sim False): hız Pilot'un modelinden değil buradan okunur."""
    sim = False

    def __init__(self, saat):
        self.saat, self.t, self.d, self.sus, self.odo, self.track = saat, saat(), {}, False, 0.0, []
        self.egim, self.kayma, self.imu, self.v = 0.0, 0.0, True, 0.0

    def oku(self, v, dt):
        if self.sus:
            return
        a, self.v = (v - self.v) / dt, v
        w = v * (1 + self.kayma)
        self.odo += w * dt
        self.t = self.saat()
        self.d = {"ws": round(w, 2), "odo": round(self.odo, 1), **({"ax": a / 9.81, "pitch": self.egim, "roll": 0.0, "gz": 0.0} if self.imu else {})}

    fresh = property(lambda s: s.saat() - s.t < 1.0)
    wheel_speed = bm.Esp32Link.wheel_speed
    summary = bm.Esp32Link.summary


class Arac(unittest.TestCase):
    """Pilot + basit araç modeli. Gerçek hız self.v; Pilot onu yalnız teker sensöründen görür."""
    MOD = 1

    def setUp(self):
        self.saat = Saat(1000.0)
        y = mock.patch.object(bm.time, "monotonic", self.saat)
        y.start()
        self.addCleanup(y.stop)
        self.cfg = cfg = bm.load_config(None)
        cfg["leds"]["user_file"] = "/yok/leds.json"
        cfg["olculdu"] = {ad: "deneme" for ad in bm.OLCUM}   # ölçülmüş araç; ölçülmemiş hâli ayrıca sınanır
        self.esp = Teker(self.saat)
        self.sonar = bm.ParkArray(cfg, sim=True)
        self.sonar.sim_step = lambda v, dt: None
        self.sonar.set({k: None for k in self.sonar.units})
        self.cikis = (0.0, 0.0)
        suruc = types.SimpleNamespace(set=lambda t, s: setattr(self, "cikis", (t, s)))
        batarya = types.SimpleNamespace(state="ok", stop=False, sim=True, a_ham=None, ina=None, load=0.0, summary=lambda: {"pct": 80}, update=lambda n: None)
        ses = types.SimpleNamespace(set=lambda *a: None, beep=None, on=False, available=False)
        self.p = bm.Pilot(cfg, suruc, bm.NullLights(), self.sonar, batarya, ses, self.esp)
        self.p.mode_i = self.MOD
        self.v, self.yokus, self.t, self.s, self.boost, self.bagli = 0.0, 0.0, 0.0, 0.0, False, True
        self.sur(2.5)
        self.k, self.hs = self.p.konfor, self.p.konfor.sabit

    def sur(self, sn, t=None, s=None, her=None):
        """Çevrimi 50 Hz, ekran komutunu 20 Hz yürütür."""
        self.t, self.s = self.t if t is None else t, self.s if s is None else s
        p = self.p
        for i in range(round(sn * 50)):
            self.saat.t += 0.02
            if self.bagli and i % 3 == 0:
                p.command("ws", self.t, self.s, self.boost, kim=EKRAN)
            if p.source == "ws" and self.saat() - p.last_ws > bm.WS_TIMEOUT:
                p.release("tarayıcıdan komut gelmiyor")
            out = p.out_t
            if out < -0.02 and p.esc_fwd:
                self.v = max(0.0, self.v + out * 9.0 * 0.02)
            else:
                hedef = out * self.cfg["geometry"]["v_full_mps"]
                self.v += max(-3.5, min(4.5, (hedef - self.v) / 0.45 if abs(out) > 0.02 else -(0.6 + 0.35 * self.v) if self.v > 0 else 0)) * 0.02
                self.v = self.v if out < -0.02 else max(0.0, self.v)
            self.v += self.yokus * 0.02
            self.esp.oku(abs(self.v), 0.02)
            p.tick(0.02)
            p.apply()
            p.konfor.adim(self.saat())
            if her:
                her()

    def sabitle(self, gaz=0.8, sn=3.0, birak=True):
        self.sur(sn, t=gaz)
        self.k.sabitle(True, EKRAN)
        self.assertTrue(self.hs.acik, self.hs.neden)
        if birak:
            self.sur(0.2, t=0.0)
            self.assertTrue(self.hs.acik, self.hs.neden)

    def kapandi(self, neden):
        self.assertFalse(self.hs.acik)
        self.assertIn(neden, self.hs.neden)
        self.assertIn(neden, self.k.ozet()["mesaj"]["yazi"])


class HizSabitleme(Arac):
    def test_hizi_korur(self):
        self.sabitle()
        hedef = self.hs.hedef
        self.sur(5)
        self.assertAlmostEqual(self.v, hedef, delta=0.05)
        self.assertAlmostEqual(self.k.ozet()["sabit"]["hedef"], hedef * 3.6, delta=0.06)

    def test_yokusta_ve_zayif_motorda_korur(self):
        self.sabitle()
        self.yokus = -1.0
        self.sur(8)
        self.assertTrue(self.hs.acik, self.hs.neden)
        self.assertAlmostEqual(self.v, self.hs.hedef, delta=0.15)

    def test_cikis_siniri_asmaz_ve_fren_yapmaz(self):
        self.sabitle(gaz=1.0)
        en = []
        self.yokus = -1.5
        self.sur(6, her=lambda: en.append(self.cikis[0]))
        self.assertLessEqual(max(en), 0.30 + 1e-9)
        self.assertGreaterEqual(min(en), 0.0)

    # --- bırakma koşulları ---
    def test_birak_fren(self):
        self.sabitle()
        self.sur(0.1, t=-0.4)
        self.kapandi("Fren")
        self.assertLess(self.cikis[0], 0)

    def test_birak_stop(self):
        self.sabitle()
        self.p.toggle("lock")
        self.kapandi("STOP")
        self.assertLessEqual(self.cikis[0], 0.0)             # STOP hareket hâlinde fren yapar
        self.p.toggle("lock")
        self.sur(1)
        self.assertFalse(self.hs.acik)
        self.assertEqual(self.cikis[0], 0.0)

    def test_birak_tus(self):
        self.sabitle()
        self.k.sabitle(False, EKRAN)
        self.kapandi("Sen kapattın")
        self.sur(0.1)
        self.assertEqual(self.cikis[0], 0.0)

    def test_birak_gaza_dokununca(self):
        self.sabitle()
        self.sur(0.1, t=0.2)
        self.kapandi("Gazı sen aldın")
        self.sur(0.1, t=0.0)
        self.assertEqual(self.cikis[0], 0.0)

    def test_birak_baglanti_kopunca(self):
        self.sabitle()
        self.bagli = False
        self.sur(bm.WS_TIMEOUT + 0.06)
        self.kapandi("Bağlantı koptu")
        self.assertEqual(self.cikis[0], 0.0)
        self.bagli = True
        self.sur(1)
        self.assertFalse(self.hs.acik)

    def test_baska_acik_ekran_ayakta_tutamaz(self):
        self.sabitle()
        self.bagli = False
        self.sur(bm.WS_TIMEOUT + 0.06, her=lambda: self.p.command("ws", 0, 0, False, kim=99))
        self.kapandi("Bağlantı koptu")

    def test_birak_baska_kumanda(self):
        for kaynak, kim in (("ws", 99), ("pad", None)):
            with self.subTest(kaynak):
                self.v = 0.0
                self.sabitle()
                self.p.command(kaynak, 0.3, 0, False, kim=kim)
                self.kapandi("Başka bir kumanda")

    def test_stop_ile_birlikte_gelen_kapat_nedeni_ezmez(self):
        """Ekran STOP'ta önce kilidi, hemen ardından "sabitlemeyi kapat"ı yollar; ikisi aynı çevrime düşebilir."""
        self.sabitle()
        self.p.toggle("lock")
        self.p.konfor.sabitle(False, EKRAN)
        self.assertFalse(self.hs.acik)
        self.assertIn("STOP", self.hs.neden)

    # Pilot'un öteki gaz engelleri: sabitlemenin çıkışı onları delemez
    def test_birak_pilot_engelleri(self):
        for ad, kur, neden in (("ariza", lambda p: setattr(p, "ariza", "I2C yok"), "Donanım açılmadı"),
                               ("isi", lambda p: setattr(p, "isi_kilit", True), "Pil çok sıcak"),
                               ("pil", lambda p: setattr(p.battery, "stop", True), "Pil bitti"),
                               ("birak", lambda p: setattr(p, "birak", True), "Önce gazı bırak"),
                               ("ilk", lambda p: setattr(p, "ilk", True), "İlk deneme kipi"),
                               ("akim", lambda p: setattr(p.akim, "kisik", True), "Güç kartı akımı yüksek")):
            with self.subTest(ad):
                self.setUp()
                self.sabitle(birak=ad != "birak")            # "önce gazı bırak" yalnız parmak gazdayken sürer
                kur(self.p)
                self.p.apply()                               # bir sonraki çıkışta, komut beklemeden
                self.kapandi(neden)
                self.assertEqual(self.cikis[0], 0.0)
                self.k.sabitle(True, EKRAN)
                self.assertFalse(self.hs.acik)

    def test_sensorsuz_ve_garaj_nedeni(self):
        self.sabitle()
        with mock.patch.object(self.p, "engel_nedeni", lambda now: "park sensörleri ölçmüyor"):
            self.p.apply()
        self.kapandi("Park sensörleri ölçmüyor")
        self.assertEqual(self.cikis[0], 0.0)
        self.setUp()
        self.sabitle(gaz=1.0)                                # Sokak, Garaj sınırının üstünde
        self.p.pi_sicak = True
        self.sur(0.06)
        self.kapandi("Hız sınırı düştü")

    def test_basili_gazla_baglanan_baska_ekran(self):
        """main: basılı gazla bağlanan kumanda önce bırakmalı. Sabitleme de bırakır, araç gazsız kalır."""
        self.sabitle()
        self.p.notr.discard("ws")
        self.p.command("ws", 0.8, 0, False, kim=99)
        self.assertFalse(self.hs.acik)
        self.assertEqual(self.cikis[0], 0.0)

    def test_koruma_kisarsa_birakir(self):
        self.sabitle()
        self.p.koruma = mock.MagicMock(kilitler={}, sinir=lambda x: x, kisan=lambda: "motor sıcak", gaz=lambda o, *a, **k: o, dir=lambda s, *a, **k: s)
        self.k.denetle(self.saat())
        self.kapandi("Motor sıcak")

    def test_takip_acikken_acilmaz(self):
        self.sur(3, t=0.7)
        self.p.isaret = mock.MagicMock(aktif=True, limit=lambda x: x)
        self.k.sabitle(True, EKRAN)
        self.assertFalse(self.hs.acik)
        self.assertEqual(self.hs.neden, "Takip kipi açık")

    def test_birak_servis(self):
        self.sabitle()
        self.p.toggle("service")
        self.kapandi("Bakım modu")
        self.assertEqual(self.cikis[0], 0.0)

    def test_birak_asistan(self):
        self.sabitle(gaz=1.0)
        self.sonar.set({"F1": 0.9, "F2": 0.7, "F3": 0.7, "F4": 0.9})
        self.sur(0.06)
        self.kapandi("Asistan")
        self.sonar.set({k: None for k in self.sonar.units})
        self.sur(2)
        self.assertFalse(self.hs.acik)                       # yol açılınca kendiliğinden dönmez
        self.assertEqual(self.cikis[0], 0.0)

    def test_birak_asistan_kapatilinca(self):
        self.sabitle()
        self.p.toggle("assist")
        self.kapandi("Asistan kapalı")

    def test_birak_kor_sensor(self):
        self.sabitle()
        self.sonar.set({"F2": "fault"})
        self.sur(0.06)
        self.kapandi("Park sensörleri")

    def test_birak_buyuk_direksiyon(self):
        self.sabitle()
        self.sur(0.1, s=0.2)
        self.assertTrue(self.hs.acik, self.hs.neden)
        self.sur(0.1, s=0.9)
        self.kapandi("Direksiyon")
        self.sur(0.5, s=0.0)
        self.assertFalse(self.hs.acik)

    def test_hizliyken_direksiyon_siniri_daralir(self):
        def en_buyuk(v):
            self.p.v, self.p.out_t = v, v / 8
            return max(s / 100 for s in range(101) if not self.hs.direksiyon_buyuk(self.p, s / 100))
        self.assertLess(en_buyuk(3.3), en_buyuk(1.0) - 0.1)

    def test_birak_park_modu(self):
        self.sabitle()
        self.p.toggle("park")
        self.kapandi("Park modu")

    def test_birak_guc_dugmesi(self):
        self.sabitle()
        self.p.power_press()
        self.kapandi("Araç kapatıldı")

    def test_birak_bolge_kilidi_ve_batarya(self):
        for ad, neden in (("zone", "Sürüş kilitli"), ("pil", "Batarya")):
            with self.subTest(ad):
                self.setUp()
                self.sabitle()
                if ad == "zone":
                    self.p.zone_hold = ["ön kart yok"]
                else:
                    self.p.battery.state = "cutoff"
                self.sur(0.04)
                self.kapandi(neden)

    def test_birak_teker_verisi_susunca(self):
        self.sabitle()
        self.esp.sus = True
        self.sur(0.36)
        self.kapandi("Teker hızı ölçülemiyor")

    def test_birak_miknatis_dusunce_gazi_artirmaz(self):
        self.sabitle()
        gaz = self.cikis[0]
        self.esp.kayma = -1.0                                # veri geliyor ama hız hep 0
        en = []
        self.sur(0.5, her=lambda: en.append(self.cikis[0]))
        self.kapandi("birden düştü")
        self.assertLess(max(en), gaz + 0.03)

    def test_birak_yokus_asagi(self):
        self.sabitle()
        self.yokus = 4.0
        self.sur(3)
        self.kapandi("aştı")

    def test_birak_mod_dusunce(self):
        self.sabitle(gaz=1.0)
        self.p.set_mode(index=0)
        self.sur(0.04)
        self.kapandi("Hız sınırı düştü")

    # --- parmak hâlâ gazdayken bırakma ---
    def test_parmak_gazdayken_birakinca_sicramaz(self):
        self.sur(1.2, t=0.4)
        self.k.sabitle(True, EKRAN)
        self.assertTrue(self.hs.acik, self.hs.neden)
        self.sur(1.0, t=0.6)                                 # parmak kaydı, 0,25'ten az
        self.assertTrue(self.hs.acik, self.hs.neden)
        gaz = self.cikis[0]
        self.k.sabitle(False, EKRAN)
        self.sur(0.5)
        self.assertLessEqual(self.cikis[0], gaz + 1e-6)
        self.sur(0.1, t=0.0)
        self.sur(0.3, t=0.6)
        self.assertGreater(self.cikis[0], gaz)               # parmağı kaldırıp basınca gaz yeniden tam

    # --- açılmama nedenleri ---
    def test_acilmaz(self):
        def dene(neden, kur, geri):
            with self.subTest(neden):
                kur()
                self.k.sabitle(True, EKRAN)
                self.assertFalse(self.hs.acik)
                self.assertIn(neden, self.k.ozet()["mesaj"]["yazi"])
                geri()
        p, bos = self.p, lambda: None
        dene("En az 3 km/sa", bos, bos)
        self.sur(3, t=0.8)
        dene("Asistan kapalı", lambda: setattr(p, "assist", False), lambda: setattr(p, "assist", True))
        dene("Direksiyon", lambda: p.inp.update(s=1.0), lambda: p.inp.update(s=0.0))
        dene("Önce sür", lambda: setattr(p, "source", "pad"), lambda: setattr(p, "source", "ws"))
        self.esp.sus = True
        self.saat.t += 0.4
        dene("Teker hızı ölçülemiyor", bos, bos)
        p.esp = None
        dene("Teker hızı ölçülemiyor", bos, bos)

    def test_sinirin_ustunde_acilmaz(self):
        self.p.mode_i, self.boost = 2, True
        self.p.assist = False
        self.sur(4, t=1.0)
        self.p.assist = True
        self.p.pa.stage = "free"
        self.k.sabitle(True, EKRAN)
        self.assertFalse(self.hs.acik)
        self.assertIn("En çok 12 km/sa", self.hs.neden)

    def test_surus_karakterinin_hizina_uyar(self):
        self.p.karakter = mock.Mock(wraps=self.p.karakter, sinir=lambda x: min(x, 1.8 / 8))     # kaygan: en çok 1,8 m/sn
        self.sur(3, t=0.7)
        self.k.sabitle(True, EKRAN)
        self.assertTrue(self.hs.acik, self.hs.neden)
        self.assertLessEqual(self.hs.hedef, 1.8)
        self.p.karakter.sinir = lambda x: min(x, 1.0 / 8)
        self.sur(0.04)
        self.kapandi("Hız sınırı düştü")

    def test_ayar_gevsetilemez(self):
        for a in ({"en_yuksek_kmsa": 40}, {"en_dusuk_kmsa": 0.5}, {"tazelik_s": 5}, {"olmayan": 1}, {"kp": "x"}):
            with self.assertRaises(ValueError, msg=str(a)):
                konfor.Konfor(dict(self.cfg, konfor={"sabit": a}), self.p)


class Davranis(Arac):
    def test_kapaliyken_surus_degismez(self):
        """Konfor hiç kullanılmıyorken çıkış, hook'suz Pilot'la birebir aynı."""
        a = []
        self.sur(2, t=0.7, s=0.3, her=lambda: a.append(self.cikis))
        self.setUp()
        self.p.konfor.gaz = lambda out, t, boost, limit, now: (out, t, boost)
        b = []
        self.sur(2, t=0.7, s=0.3, her=lambda: b.append(self.cikis))
        self.assertEqual(a, b)

    def test_adim_hatasi_surusu_durdurmaz(self):
        self.k.foto.adim = mock.Mock(side_effect=RuntimeError("bozuk"))
        self.sur(0.5, t=0.5)
        self.assertGreater(self.cikis[0], 0)


class Olcum(Arac):
    MOD = 2

    def setUp(self):
        super().setUp()
        self.o = self.k.olcum
        self.p.assist, self.boost = False, True              # 20 km/sa yalnız Zifiri + Turbo, asistan kapalıyken
        self.cfg["geometry"]["v_full_mps"] = 12.0            # hedefe rahat ulaşan motor
        self.sur(0.6)

    def test_sinir_hedefin_altindaysa_baslamaz(self):
        self.p.assist = True
        self.sur(0.1)
        n = self.o.basla("hizlanma", self.p, self.saat())
        self.assertIn("en az 20 km/sa", n)
        self.assertIn("asistan", n)
        self.assertEqual(self.o.durum, "bos")

    def test_kosullar(self):
        self.esp.egim = 4.0
        self.sur(1)
        self.assertIn("Düz zemin", self.o.basla("tepe", self.p, self.saat()))
        self.esp.egim = 0.0
        self.sur(1)
        self.sur(1, t=0.5)
        self.assertIn("Önce dur", self.o.basla("tepe", self.p, self.saat()))

    def olc(self, tur, *adimlar):
        self.assertIsNone(self.o.basla(tur, self.p, self.saat()))
        for sn, t in adimlar:
            self.sur(sn, t=t)
        return self.o.ozet()

    def test_hizlanma(self):
        t0 = self.saat()
        gercek = []
        self.assertIsNone(self.o.basla("hizlanma", self.p, self.saat()))
        self.sur(4, t=0.8, her=lambda: gercek.append((self.saat() - t0, self.v)))
        r = self.o.ozet()["sonuc"]
        t = next(a for a, v in gercek if v >= 20 / 3.6)
        self.assertEqual(self.o.durum, "bitti", self.o.yazi)
        self.assertLessEqual(abs(r["deger"] - t), r["belirsizlik"])
        self.assertGreaterEqual(r["belirsizlik"], 0.1)
        self.assertEqual(r["patinaj"], "gorulmedi")
        self.assertEqual(self.o.en_iyi("hizlanma")["no"], r["no"])

    def test_patinaj_en_iyi_sayilmaz(self):
        self.esp.kayma = 0.5
        self.assertEqual(self.olc("hizlanma", (4, 0.8))["sonuc"]["patinaj"], "olasi")
        self.assertIsNone(self.o.en_iyi("hizlanma"))

    def test_ivmeolcer_yoksa_bilinmiyor_ve_en_iyi_degil(self):
        self.esp.imu = False
        self.o.dinlenme.clear()
        self.sur(1)
        self.assertEqual(self.olc("hizlanma", (4, 0.8))["sonuc"]["patinaj"], "bilinmiyor")
        self.assertIsNone(self.o.en_iyi("hizlanma"))

    def test_gaz_kesilirse_gecersiz(self):
        self.assertEqual(self.olc("hizlanma", (0.5, 0.8), (0.1, 0.0))["durum"], "gecersiz")

    def test_stop_ve_kopma_iptal_eder(self):
        self.olc("hizlanma", (0.3, 0.8))
        self.p.toggle("lock")
        self.sur(0.04)
        self.assertEqual((self.o.durum, self.o.yazi), ("gecersiz", "STOP’a basıldı"))
        self.p.toggle("lock")
        self.sur(4, t=0.0)
        self.olc("tepe", (0.5, 0.5))
        self.p.release("koptu")
        self.assertEqual(self.o.durum, "gecersiz")

    def test_fren(self):
        self.assertIsNone(self.o.basla("fren", self.p, self.saat()))
        self.sur(3, t=0.5)
        yol, v0 = [0.0], self.v
        self.sur(2.5, t=-0.6, her=lambda: yol.__setitem__(0, yol[0] + max(0, self.v) * 0.02 * (self.p.esc_fwd)))
        r = self.o.ozet()["sonuc"]
        self.assertEqual(self.o.durum, "bitti", self.o.yazi)
        self.assertLessEqual(abs(r["deger"] - yol[0]), r["belirsizlik"])
        self.assertAlmostEqual(r["v0"], v0 * 3.6, delta=0.5)
        self.assertGreater(r["belirsizlik"], 0.25)           # tek darbe 15,7 cm: daha ince gösterilemez

    def test_yavasken_fren_sayilmaz(self):
        self.assertEqual(self.olc("fren", (0.35, 0.2), (0.2, -0.6))["durum"], "hazir")

    def test_tepe(self):
        r = self.olc("tepe", (4, 0.5), (8, 0.0))["sonuc"]
        self.assertAlmostEqual(r["deger"], 0.5 * 0.7 * 12 * 3.6, delta=r["belirsizlik"])

    def test_sinir_degismez(self):
        en = []
        self.o.basla("hizlanma", self.p, self.saat())
        self.sur(4, t=1.0, her=lambda: en.append(self.cikis[0]))
        self.assertLessEqual(max(en), 0.70 + 1e-9)

    def test_gecmis_dosyasi(self):
        with tempfile.TemporaryDirectory() as d:
            y = os.path.join(d, "a", "o.json")
            self.o.dosya_ac(y)
            self.olc("tepe", (2, 0.5), (8, 0.0))
            self._bekle(lambda: os.path.exists(y))
            q = type(self.o)(self.k.c["olcum"])
            q.dosya_ac(y)
            self.assertEqual(len(q.gecmis), 1)
            q.sil()
            q.geri_al()
            self.assertEqual(len(q.gecmis), 1)
            for i in threading.enumerate():
                if i is not threading.current_thread() and not i.daemon and not i.name.startswith("foto"):
                    i.join(2)

    @staticmethod
    def _bekle(f):
        for _ in range(200):
            if f():
                return
            threading.Event().wait(0.01)


class OtoFar(unittest.TestCase):
    def setUp(self):
        self.c = konfor.ayar({})["far"]
        self.f = oto_far.OtoFar(self.c)
        self.f.sec(True, False)
        self.t = 100.0

    def kos(self, sn, olc, tur="poz"):
        """olc(far) → ölçüm. Dönüş: değişim sayısı."""
        n, once = 0, self.f.far
        for _ in range(round(sn * 10)):
            self.t += 0.1
            y = self.f.adim(self.t, olc(self.f.far), tur)
            n, once = n + (y != once), y
        return n

    def test_yanar_soner(self):
        self.assertEqual(self.kos(10, lambda f: 6), 0)
        self.assertEqual(self.kos(5, lambda f: 0.5), 1)
        self.assertTrue(self.f.far)
        self.kos(20, lambda f: 7)
        self.assertFalse(self.f.far)

    def test_kisa_golge_yakmaz(self):
        self.assertEqual(self.kos(1.0, lambda f: 0.0) + self.kos(1, lambda f: 6), 0)

    def test_iki_esik_arasi_degistirmez(self):
        self.assertEqual(self.kos(60, lambda f: 2.8), 0)

    def test_farin_kendi_isigi_yanip_sondurmez(self):
        """Karanlık garajda duvara bakarken far ölçümü gündüz eşiğinin üstüne çıkarır."""
        self.assertEqual(self.kos(600, lambda f: 5.0 if f else 0.5), 1)
        self.f.sec(True, False)
        self.assertEqual(self.kos(600, lambda f: 130 if f else 20, "ort"), 1)

    def test_duvara_yaklasirken_yanlis_sonme_azalir(self):
        """En kötü durum: karanlıkta far, uzakta 2, duvara yaklaşınca 7 ölçtürür (10 sn'de bir)."""
        n = self.kos(600, lambda f: 0.5 if not f else 7 if (self.t - self.f.t_deg) > 8 else 2)
        self.assertLessEqual(n, 12)

    def test_gun_isiginda_her_zaman_sonebilir(self):
        self.kos(10, lambda f: 7.5 if f else 0.5)
        self.kos(200, lambda f: 10)
        self.assertFalse(self.f.far)

    def test_pozlama(self):
        gun, gece = oto_far.poz_isik({"ExposureTime": 500, "AnalogueGain": 1.0}), oto_far.poz_isik({"ExposureTime": 41000, "AnalogueGain": 16.0})
        self.assertGreater(gun, 10)
        self.assertLess(gece, 1)
        self.assertIsNone(oto_far.poz_isik({}))


class FarSecimi(Arac):
    def kamera(self, isik):
        cam = types.SimpleNamespace(pozlama_var=True, meta={"ExposureTime": 1e6 / 2 ** isik, "AnalogueGain": 1.0}, frame=None)
        self.k.olcer = oto_far.IsikOlcer(cam)
        return self.k.olcer

    def test_kamera_yoksa_secilemez(self):
        self.k._far_oto(True)
        self.assertFalse(self.k.far.acik)
        self.assertIn("kamera", self.k.ozet()["mesaj"]["yazi"])

    def test_elle_secim_ustun(self):
        o = self.kamera(0.5)
        self.k._far_oto(True)
        o.acik = False                                       # ölçümü elle ver
        o.deger, o.tur = 0.5, "poz"
        self.sur(3, her=lambda: setattr(o, "t", self.saat()))
        self.assertTrue(self.p.head)
        self.p.toggle("head")
        self.assertFalse(self.p.head)
        self.assertFalse(self.k.ozet()["far"]["oto"])
        self.sur(5, her=lambda: setattr(o, "t", self.saat()))
        self.assertFalse(self.p.head)

    def test_kamera_durursa_far_oldugu_gibi_kalir(self):
        o = self.kamera(0.5)
        self.k._far_oto(True)
        o.acik = False
        o.deger, o.tur = 0.5, "poz"
        self.sur(3, her=lambda: setattr(o, "t", self.saat()))
        self.sur(5)
        self.assertFalse(self.k.far.acik)
        self.assertTrue(self.p.head)


def jpeg(ek=b"", en=640, boy=480):
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 17, 8, boy, en, 3) + b"\x01\x22\x00\x02\x11\x01\x03\x11\x01"
    return b"\xff\xd8" + ek + sof + b"\xff\xda\x00\x0c\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00" + b"\x12\xff\x00\x34" + b"\xff\xd9"


def bolum(m, veri):
    return bytes((0xFF, m)) + struct.pack(">H", len(veri) + 2) + veri


class YalanciKamera:
    def __init__(self):
        self.frame, self.olu = jpeg(), False

    def wait(self, timeout=1.0):
        if self.olu:
            threading.Event().wait(0.01)
            return self.frame
        self.frame = jpeg(bolum(0xE1, b"Exif\0\0GPSLatitude 41.0") + bolum(0xFE, b"yorum"))
        return self.frame


class Foto(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.F = foto.Fotograf(dict(konfor.VARSAYILAN["foto"], klasor=os.path.join(d.name, "f"), en_cok=3, bos_mb=0), YalanciKamera())
        self.addCleanup(self.F.kapat)
        self.F.hazir.wait(5)

    def test_konum_ve_ustveri_silinir(self):
        ham = jpeg(bolum(0xE0, b"JFIF\0") + bolum(0xE1, b"Exif\0\0GPS") + bolum(0xE2, b"MPF\0x") + bolum(0xE2, b"ICC_PROFILE\0\1\1r")
                   + bolum(0xED, b"IPTC") + bolum(0xEE, b"Adobe") + bolum(0xFE, b"41.0082"))
        t, boyut = foto.temizle(ham + b"artik")
        self.assertEqual(boyut, (640, 480))
        for x in (b"Exif", b"GPS", b"MPF", b"IPTC", b"41.0082", b"artik"):
            self.assertNotIn(x, t)
        for x in (b"JFIF", b"ICC_PROFILE", b"Adobe"):
            self.assertIn(x, t)
        for x in (b"", b"PNG", ham[:60], ham[:-2]):
            with self.assertRaises(ValueError):
                foto.temizle(x)

    def test_cek_listele_sil_geri(self):
        k = self.F.cek()
        self.assertNotIn(b"GPS", self.F.yol(k["ad"]).read_bytes())
        self.assertEqual((k["en"], k["boy"]), (640, 480))
        self.assertTrue(self.F.sil(k["ad"]))
        self.assertEqual(self.F.liste()["sayi"], 0)
        self.assertTrue(self.F.geri_al(k["ad"]))
        self.assertEqual(self.F.liste()["foto"][0]["ad"], k["ad"])
        self.F.sil(k["ad"])
        self.F.cop_bosalt(time.monotonic() + 60)
        self.assertFalse(self.F.geri_al(k["ad"]))

    def test_kota_eskiyi_silmez(self):
        adlar = {self.F.cek()["ad"] for _ in range(3)}
        self.assertEqual(len(adlar), 3)                      # aynı saniyede de ayrı ad
        with self.assertRaisesRegex(OSError, "dolu"):
            self.F.cek()
        self.assertEqual({x["ad"] for x in self.F.liste()["foto"]}, adlar)

    def test_yol_disari_cikamaz(self):
        for ad in ("../zifyr.py", "/etc/passwd", "zifyr-20261223-101010.jpg/../x", None, 5, "a.jpg"):
            self.assertIsNone(self.F.yol(ad))
            self.assertFalse(self.F.sil(ad))
            self.assertFalse(self.F.geri_al(ad))

    def test_olu_kamera(self):
        self.F.cam.olu = True
        with self.assertRaisesRegex(OSError, "yanıt vermiyor"):
            self.F.cek()

    def test_csi_boyutu(self):
        imx708 = [{"size": (1536, 864), "fps": 120}, {"size": (2304, 1296), "fps": 56}, {"size": (4608, 2592), "fps": 14}]
        self.assertEqual(foto.foto_boyutu(imx708, (640, 480), 24), (1728, 1296))
        self.assertEqual(foto.foto_boyutu(imx708, (640, 360), 24), (2304, 1296))
        self.assertIsNone(foto.foto_boyutu([{"format": "MJPEG"}], (640, 480), 24))


class CekimBekletmez(Arac):
    def test_yavas_kamera_dongu_ve_komutu_bekletmez(self):
        """Kamera 0,4 sn sürse de mesaj() hemen döner, çevrim ve komutlar akar."""
        with tempfile.TemporaryDirectory() as d:
            dur = threading.Event()
            cam = types.SimpleNamespace(foto=lambda: (dur.wait(5), jpeg())[1])
            self.k.foto = foto.Fotograf(dict(self.k.c["foto"], klasor=d, bos_mb=0), cam)
            gelen = []

            async def kos():
                async def yolla(x):
                    gelen.append(x)
                await self.k.mesaj({"ne": "foto", "is": "cek"}, EKRAN, yolla)
                await asyncio.sleep(0)
                self.assertTrue(self.k.ozet()["foto"]["cekiyor"])
                self.sur(0.5, t=0.5)
                self.assertGreater(self.cikis[0], 0)
                self.assertEqual(gelen, [])
                dur.set()
                await asyncio.gather(*self.k._isler)
            asyncio.run(kos())
            self.k.foto.kapat()
            self.assertIsNone(gelen[0]["hata"])
            self.assertIn("yeni", gelen[0])

    def test_bozuk_mesajlar(self):
        async def kos():
            async def yolla(x):
                pass
            for d in ({}, {"ne": 5}, {"ne": "sabit"}, {"ne": "sabit", "on": "x"}, {"ne": "far", "oto": 1}, {"ne": "olcum", "tur": []},
                      {"ne": "foto", "is": "sil", "ad": {"a": 1}}, {"ne": "foto", "is": []}, {"ne": "olcum", "is": {}}):
                await self.k.mesaj(d, EKRAN, yolla)
            await asyncio.gather(*self.k._isler)
        asyncio.run(kos())
        self.assertFalse(self.hs.acik)


@unittest.skipUnless(shutil.which("node"), "node yok")
class Egerek(unittest.TestCase):
    """static/surus-konfor.js: telefonun açısından direksiyon."""

    def js(self, kod):
        m = os.path.join(PI, "static", "surus-konfor.js")
        kod = f"globalThis.window={{}};globalThis.isSecureContext=true;const m=await import({json.dumps('file://' + m)});{kod}"
        return json.loads(subprocess.run(["node", "--input-type=module", "-e", kod], capture_output=True, text=True, timeout=30, check=True).stdout)

    def test_dort_ekran_yonunde_ve_her_tutusta_ayni(self):
        # Yatık telefon, sağ kenarı 20° aşağıda. Dikey: gamma 20. Yatay (90°): beta +20 … ekranın sağı aygıtın altıdır
        r = self.js("console.log(JSON.stringify([m.sagaEgim(0,20,0),m.sagaEgim(20,0,90),m.sagaEgim(-20,0,270),m.sagaEgim(0,-20,180),"
                    "m.sagaEgim(0,-20,0),m.sagaEgim(89.9,0,0),m.sagaEgim(90,0,0),m.sagaEgim(90.1,0,0)]))")
        for x in r[:4]:
            self.assertAlmostEqual(x, 20, places=3)
        self.assertAlmostEqual(r[4], -20, places=3)
        for x in r[5:]:
            self.assertAlmostEqual(x, 0, places=3)           # dik tutuşta sıçrama yok

    def test_olu_bolge_ve_sinir(self):
        self.assertEqual(self.js("console.log(JSON.stringify([0,2.9,-2.9,3.5,26,80,-80].map(m.direksiyon).map((x)=>+x.toFixed(2)+0)))"),
                         [0, 0, 0, 0.02, 1, 1, -1])

    def test_merkez_yumusatma_bayat(self):
        """Olaylar kesilince eğim direksiyondan çekilir; ekran dönünce merkez yeniden alınır; ortalama o anki tutuştan."""
        r = self.js("""let t=0;performance.now=()=>t;let a=0;globalThis.screen={orientation:{get angle(){return a}}};
          const E=new m.Egim();E.durum='acik';const o=[];const ver=(g,n=40)=>{for(let i=0;i<n;i++){t+=16;E.olay({beta:0,gamma:g})}};
          ver(10);o.push(E.deger());ver(10+26);o.push(E.deger());ver(10);const once=E.deger();t+=16;E.olay({beta:0,gamma:40});o.push(E.deger()<0.5&&once===0);
          t+=500;o.push(E.deger());a=90;ver(10);o.push(E.deger());console.log(JSON.stringify(o))""")
        self.assertEqual(r[0], 0)
        self.assertGreater(r[1], 0.98)
        self.assertEqual(r[2:], [True, None, 0])

    def test_gazdayken_ikinci_parmak(self):
        """Telefonda ikinci parmak click üretmez: kalkınca basılmış sayılır, ardından click gelirse iki kez sayılmaz."""
        r = self.js("""let t=1000;performance.now=()=>t;let n=0;const f=m.ikinciParmak(()=>n++),o=[];
          const d={getBoundingClientRect:()=>({left:0,top:0,right:50,bottom:50})};
          const up=(p,x)=>f({type:'pointerup',isPrimary:p,clientX:x,clientY:20,currentTarget:d}),click=()=>f({type:'click'});
          up(true,20);o.push(n);click();o.push(n);t+=1000;up(false,20);o.push(n);t+=20;click();o.push(n);t+=1000;up(false,90);o.push(n);click();o.push(n);
          t+=1000;d.disabled=true;up(false,20);o.push(n);console.log(JSON.stringify(o))""")
        self.assertEqual(r, [0, 1, 2, 2, 2, 3, 3])


class DonusSinyali(Arac):
    def yon(self):
        return self.k.isik(self.saat())["sinyal"]

    def ver(self, sn, s, t=0.0):
        self.sur(sn, t=t, s=s, her=self.yon)
        return self.yon()

    def test_her_modda_ve_hizda(self):
        for mod in range(len(self.cfg["modes"])):
            for gaz in (0.0, 0.5, 1.0):
                self.p.mode_i = mod
                self.assertEqual(self.ver(2.5, 0.0, gaz), 0, (mod, gaz))
                self.assertEqual(self.ver(0.5, 0.8, gaz), 1, (mod, gaz))
                self.assertEqual(self.ver(1.2, -0.8, gaz), -1, (mod, gaz))
        self.assertGreater(self.v, 1.2)                      # eski kural bu hızda sinyal vermezdi

    def test_ekrana_isiktaki_yon_gider(self):
        """Sürüş ekranındaki araç çizimi, araçta yanan yanı gösterir."""
        for s in (0.8, -0.8, 0.0):
            self.assertEqual(self.ver(1.2, s), self.k.ozet()["sinyal"])
        self.assertEqual(self.k.ozet()["sinyal"], 0)

    def test_kucuk_duzeltme_yakmaz(self):
        self.assertEqual(self.ver(1.0, 0.4), 0)
        S = isik_ek.Sinyal()
        self.assertEqual([S.adim(t, 0.5) for t in (0, 0.1)], [0, 0])
        self.assertEqual(S.adim(0.12, 0.0), 0)

    def test_titremez_ve_en_az_bir_akis(self):
        S = isik_ek.Sinyal()
        S.adim(0, 0.5)
        self.assertEqual(S.adim(0.2, 0.5), 1)
        self.assertEqual(S.adim(0.3, 0.0), 1)                # en az EN_AZ_S görünür
        self.assertEqual(S.adim(1.0, 0.0), 0)
        S.adim(2.0, 0.5)
        S.adim(2.2, 0.5)
        self.assertEqual({S.adim(3 + i / 50, 0.34 if i % 2 else 0.25) for i in range(50)}, {1})
        S.adim(5.0, -0.6)
        self.assertEqual(S.adim(5.2, -0.6), -1)              # karşı yöne hemen geçer


class IsikOnceligi(unittest.TestCase):
    """LightShow.frame: sinyalin stop, acil fren çakışı, geri vites ve kullanıcı ayarıyla ilişkisi."""

    def setUp(self):
        self.cfg = bm.load_config(None)
        self.cfg["leds"]["user_file"], self.cfg["lights"]["wake"] = "/yok/leds.json", False
        self.show = bm.LightShow(self.cfg)
        self.now = time.monotonic() + 100

    def kare(self, now=None, **kw):
        return surus(bm, self.show, now or self.now, **kw)

    def sec(self, out, zone, side, k=lambda t, u: True):
        return [c for c, (z, s, i, t, u) in zip(out, self.show.px) if z == zone and s == side and k(t, u)]

    def renkler(self, zone, side, **kw):
        """Bir sinyal turu boyunca görülen bütün renkler."""
        return {c for j in range(20) for c in self.sec(self.kare(self.now + j / 28, **kw), zone, side)}

    @staticmethod
    def amber(c):
        return c[0] > 0.3 and 0.1 < c[1] / c[0] < 0.8 and c[2] < 0.3 * c[0]

    def test_yalniz_donulen_taraf(self):
        for zone in ("v", "tail"):
            for yon in (1, -1):
                self.assertTrue(any(map(self.amber, self.renkler(zone, yon, sinyal=yon))), (zone, yon))
                self.assertFalse(any(map(self.amber, self.renkler(zone, -yon, sinyal=yon))), (zone, yon))

    def test_stop_isigi_iki_yanda_da_kalir(self):
        for j in range(20):
            out = self.kare(self.now + j / 28, sinyal=1, brake=True)
            kir = [c for c in self.sec(out, "tail", 1) if not self.amber(c) and c[0] > 0]
            self.assertTrue(kir and all(c[0] > 0.9 for c in kir))             # dönülen yanda amber dışındaki her piksel tam stop
            self.assertTrue(all(c[0] > 0.9 for c in self.sec(out, "tail", -1)))

    def test_acil_fren_cakisi_sinyalden_ustun(self):
        self.kare(self.now)
        for j in range(12):
            out = self.kare(self.now + 0.01 + j / 28, sinyal=1, stage="brake", v=1.0)
            self.assertFalse(any(map(self.amber, self.sec(out, "tail", 1))))

    def test_kapali_bolge_sinyali_ortmez_ama_isiklar_kapaliysa_yanmaz(self):
        self.show.user["zones"]["v"]["on"] = False
        self.assertTrue(any(map(self.amber, self.renkler("v", 1, sinyal=1))))
        self.show.user["power"] = False
        self.assertFalse(any(any(c) for c in self.renkler("v", 1, sinyal=1)))

    def test_kilitliyken_sinyal_yok(self):
        self.assertEqual(self.kare(sinyal=1, locked=True), self.kare(sinyal=0, locked=True))

    def test_selam_hicbir_isigi_kismaz_uyari_isigina_girmez(self):
        for kilit in (False, True):
            a, b = self.kare(locked=kilit), self.kare(locked=kilit, selam=0.7)
            fark = {z for x, y, (z, *_) in zip(a, b, self.show.px) if x != y}
            self.assertTrue(fark and "intake" not in fark, (kilit, fark))
            self.assertTrue(all(y >= x - 1e-9 for p, q in zip(a, b) for x, y in zip(p, q)))      # hiçbir ışığı kısmaz
        self.assertEqual(self.kare(), self.kare(selam=0.0))
        self.show.user["power"] = False
        self.assertFalse(any(any(c) for c in self.kare(selam=0.7)))

    def test_selam_stop_isigini_degistirmez(self):
        self.assertEqual(self.sec(self.kare(brake=True), "tail", 1), self.sec(self.kare(brake=True, selam=0.7), "tail", 1))


    def test_bul_on_ve_arka_bandi_uc_kez_yakar(self):
        a = self.kare()
        yanik = [self.kare(bul=x) != a for x in (0.05, 0.25, 0.45, 0.6, 0.8, 0.95, 1.1)]
        self.assertEqual(yanik, [False, True, False, True, False, True, True])
        b = self.kare(bul=0.25)
        self.assertEqual({z for x, y, (z, *_) in zip(a, b, self.show.px) if x != y}, {"v", "tail"})
        self.assertTrue(all(y >= x - 1e-9 for p, q in zip(a, b) for x, y in zip(p, q)))          # hiçbir ışığı kısmaz
        self.assertEqual(self.sec(self.kare(brake=True), "tail", 1), self.sec(self.kare(brake=True, bul=0.25), "tail", 1))
        self.show.user["power"] = False
        self.assertFalse(any(any(c) for c in self.kare(bul=0.25)))


class AraciBul(Arac):
    def bas(self):
        asyncio.run(self.k.mesaj({"type": "konfor", "ne": "bul"}, EKRAN, None))
        return self.k.isik(self.saat())["bul"] is not None

    def test_duran_aracta_yanar_ve_biter(self):
        self.assertIsNone(self.k.isik(self.saat())["bul"])
        self.assertTrue(self.bas())
        self.sur(isik_ek.Bul.SURE + 0.1)
        self.assertIsNone(self.k.isik(self.saat())["bul"])
        self.p.locked = True                                 # kilitli araç da bulunur
        self.assertTrue(self.bas())

    def test_yururken_baslamaz_ve_kesilir(self):
        self.sur(1.5, t=0.6)
        self.assertFalse(self.bas())
        self.sur(4.0, t=0.0)
        self.assertTrue(self.bas())
        self.sur(0.2, t=0.6)
        self.assertIsNone(self.k.isik(self.saat())["bul"])


class DireksiyonHizla(Arac):
    """Hızlanınca direksiyon kısılır: gaz bırakılınca da, araç yavaşlayana dek."""
    MOD = 2

    def test_gaz_birakilinca_hizliyken_tam_acilmaz(self):
        c = self.cfg
        self.sur(4.0, t=1.0, s=1.0)
        gazda = self.cikis[1]
        self.assertLess(gazda, 0.999)
        self.sur(0.1, t=0.0)                                 # gaz bırakıldı, araç hâlâ hızlı
        self.assertGreater(self.p.v, 1.0)
        self.assertAlmostEqual(self.cikis[1], 1 - c["steer_speed_reduction"] * self.p.v / c["geometry"]["v_full_mps"], delta=0.02)
        self.assertLess(self.cikis[1], 0.99)
        self.sur(12.0)                                       # durunca tam açı
        self.assertAlmostEqual(self.cikis[1], 1.0, delta=0.01)

    def test_hicbir_zaman_eskisinden_fazla_acmaz(self):
        p = self.p
        for v in (0.0, 1.0, 4.0, 20.0):
            for gaz in (0.0, 0.3, 1.0):
                p.v = v
                self.assertLessEqual(p.dir_oran(gaz), 1 - self.cfg["steer_speed_reduction"] * gaz + 1e-9)
                self.assertGreaterEqual(p.dir_oran(gaz), 1 - self.cfg["steer_speed_reduction"] - 1e-9)

    def test_eski_hale_donulebilir(self):
        self.p.cfg["steer_speed_kaynak"] = "gaz"
        self.sur(4.0, t=1.0, s=1.0)
        self.assertGreater(self.p.v, 1.0)
        self.assertEqual(self.p.dir_oran(0.0), 1.0)
        self.assertAlmostEqual(self.p.dir_oran(), 1 - self.cfg["steer_speed_reduction"] * abs(self.p.out_t))


class Karsilama(Arac):
    def selam(self):
        self.k.baglandi()
        return self.k.isik(self.saat())["selam"] is not None

    def bekle(self, sn):
        self.k.ekranlar, self.bagli = (), False
        self.sur(sn, t=0.0)
        self.bagli = True

    def test_bir_kez_ve_kisa(self):
        self.assertTrue(self.selam())
        self.sur(isik_ek.Selam.SURE + 0.1)
        self.assertIsNone(self.k.isik(self.saat())["selam"])
        for ara in (0.5, 5, 60):                             # Wi-Fi kopup dönüyor
            self.bekle(ara)
            self.assertFalse(self.selam(), ara)

    def test_uzun_sure_acik_ekran_yenilenince_yinelenmez(self):
        self.k.c["selam"]["bekleme_s"] = self.k.selam.bekleme_s = 20.0
        self.assertTrue(self.selam())
        self.k.ekranlar = {1}
        self.sur(30)
        self.assertFalse(self.selam())
        self.bekle(21)
        self.assertTrue(self.selam())

    def test_suruste_ve_uyarida_yok(self):
        p = self.p
        def kur(ad, v):
            eski = getattr(p, ad)
            setattr(p, ad, v)
            return lambda: setattr(p, ad, eski)
        pil = lambda v: (setattr(p.battery, "state", v), lambda: setattr(p.battery, "state", "ok"))[1]
        for ad, yap in {"kilit": lambda: kur("locked", True), "servis": lambda: kur("service", True), "park": lambda: kur("park", True),
                        "asistan": lambda: kur("_shown", "brake"), "hareket": lambda: kur("v", 1.0), "ısı": lambda: kur("isi_kilit", True),
                        "sensörsüz": lambda: kur("sensorsuz", True), "pil": lambda: pil("low")}.items():
            self.k.selam = isik_ek.Selam()
            geri = yap()
            self.assertFalse(self.selam(), ad)
            geri()
            self.assertIsNone(self.k.isik(self.saat())["selam"], ad)        # uyarı geçince sonradan da yanmaz
        self.k.selam = isik_ek.Selam()
        self.assertTrue(self.selam())

    def test_surus_baslayinca_kesilir(self):
        self.assertTrue(self.selam())
        self.sur(0.2, t=0.6)
        self.assertIsNone(self.k.isik(self.saat())["selam"])

    def test_kapatilir_ve_saklanir(self):
        with tempfile.TemporaryDirectory() as d:
            yol = os.path.join(d, "a", "konfor.json")
            self.k.dosya_ac(yol)
            self.assertTrue(self.k.ozet()["selam"])

            async def yolla(x):
                pass
            asyncio.run(self.k.mesaj({"ne": "selam", "on": False}, EKRAN, yolla))
            self.assertFalse(self.selam())
            self.assertTrue(konfor.disk.bosalt())                # arkada yazılır
            yeni = konfor.Konfor(self.cfg, self.p)
            yeni.dosya_ac(yol)
            self.assertFalse(yeni.ozet()["selam"])
            with open(yol, "w") as f:
                f.write("[1")
            konfor.Konfor(self.cfg, self.p).dosya_ac(yol)    # bozuk dosya aracı durdurmaz

    def test_misafire_selam_yok(self):
        self.k.baglandi(sahip=False)
        self.assertIsNone(self.k.isik(self.saat())["selam"])

    def test_ayar_denetimi(self):
        for bozuk in ({"selam": {"acik": 1}}, {"selam": {"bekleme_s": True}}, {"cizgi": {"kalibre": "evet"}}, {"cizgi": {"arka": {"fov": 200.0}}}):
            with self.assertRaises(ValueError, msg=bozuk):
                konfor.ayar({"konfor": bozuk})
        self.assertTrue(konfor.ayar({"konfor": {"cizgi": {"kalibre": True}}})["cizgi"]["kalibre"])


def js(modul, kod):
    m = "file://" + os.path.join(PI, "static", modul)
    kod = f"const m=await import({json.dumps(m)});console.log(JSON.stringify(await (async()=>{{{kod}}})()))"
    return json.loads(subprocess.run(["node", "--input-type=module", "-e", kod], capture_output=True, text=True, timeout=30, check=True).stdout)


@unittest.skipUnless(shutil.which("node"), "node yok")
class YolCizgisi(Arac):
    """static/surus-yol.js, Pilot'un gerçek direksiyonuyla yürütülen aracın izine karşı."""

    def test_kamera_karesi_yandan_ve_alttan_kirpilmaz(self):
        """Köşedeki engel görüntü dışında kalmasın: kare hep tam enine, alt kenarı hep ekranda."""
        for yatay, w, h, kare in [(0, 390, 462, 16 / 9), (0, 390, 293, 16 / 9), (0, 390, 462, 4 / 3), (1, 844, 390, 16 / 9), (1, 844, 633, 16 / 9), (1, 844, 390, 4 / 3)]:
            r = js("surus-yol.js", f"return m.kareYeri({'true' if yatay else 'false'},{w},{h},{kare})")
            self.assertAlmostEqual(r["h"] * kare, r["w"])                    # karenin oranı bozulmaz
            self.assertGreaterEqual(r["x"], -0.01)
            self.assertLessEqual(r["x"] + r["w"], w + 0.01)
            self.assertLessEqual(r["y"] + r["h"], h + 0.01)
            self.assertGreaterEqual(r["y"], -r["h"] / 5 - 0.01)              # ufuk (karenin 0,39'u) görünür kalır

    def test_aracin_gercek_iziyle_ayni(self):
        G, C = self.cfg["geometry"], self.k.c["cizgi"]
        w, h = 1600, 900
        for kam, isr in (("on", 1), ("arka", -1)):
            for d in (-1.0, -0.6, 0.0, 0.3, 0.9):
                self.sur(0.4, t=0.0, s=d)                    # dururken: hız kısması yok
                r = js("surus-yol.js", f"return m.izler('{kam}',{d},16/9,{{K:{json.dumps(C)},G:{json.dumps(G)},expo:{self.cfg['steer_expo']}}})")
                cizgi = [[float(x) for x in n.split()] for p in r for n in p.replace("M", " L").split("L") if n.strip()]
                delta = bm.math.radians(G["max_steer_deg"]) * self.p.out_s
                x = z = yaw = 0.0                            # arka aksın ortası; z ileri, x sağ
                en = {}
                for _ in range(int(2.2 / 0.001)):
                    for y in (-1, 1):
                        b = y * G["body_half_m"]
                        n = konfor_sim.nokta(C[kam], isr, x + b * bm.math.cos(yaw), 0.0, z - b * bm.math.sin(yaw) - G["wheelbase_m"] / 2, w, h)
                        if n:
                            en.setdefault(y, []).append((100 * (n[0] / w if isr > 0 else 1 - n[0] / w), 100 * n[1] / h))      # arka ekranda ayna
                    yaw += isr * 0.001 * bm.math.tan(delta) / G["wheelbase_m"]
                    x, z = x + isr * 0.001 * bm.math.sin(yaw), z + isr * 0.001 * bm.math.cos(yaw)
                self.assertGreater(len(cizgi), 30)
                for px, py in cizgi:
                    if -20 < px < 120 and py < 130:
                        uz = min((px - a) ** 2 + (py - b) ** 2 for y in en.values() for a, b in y) ** 0.5
                        self.assertLess(uz, 0.8, (kam, d, px, py))

    def test_yon_ve_olculer(self):
        orta = "const x=(y)=>y.match(/-?[\\d.]+ -?[\\d.]+/g).map((n)=>+n.split(' ')[0]);const u=(k,d,o)=>{const q=x(m.izler(k,d,1.6,o)[2]);return q.reduce((a,b)=>a+b)/q.length};"
        r = js("surus-yol.js", orta + "return [u('on',.6),u('arka',.6),u('on',-.6),u('arka',0)]")
        self.assertGreater(r[0], 55)                         # sağa çevirince iki kamerada da sağa
        self.assertGreater(r[1], 55)
        self.assertLess(r[2], 45)
        self.assertAlmostEqual(r[3], 50, places=1)
        a, b = js("surus-yol.js", orta + "return [u('on',.6),u('on',.6,{G:{...m.OLCU,wheelbase_m:.6}})]")
        self.assertGreater(a, b)                             # uzun aks daha geniş döner
        a, b = js("surus-yol.js", orta + "return [u('on',.6),u('on',.6,{azalt:.3,gaz:1})]")
        self.assertGreater(a, b)                             # hızlıyken direksiyon kısılır, çizgi düzleşir

    def test_tanitim_sayfasi_ile_arac_ayni_olculerde(self):
        K, G = js("surus-yol.js", "return [m.KAM,m.OLCU]")
        for ad in ("on", "arka"):
            self.assertEqual(K[ad], {k: self.k.c["cizgi"][ad][k] for k in K[ad]})
        self.assertEqual(G, {k: self.cfg["geometry"][k] for k in G})
        self.assertFalse(self.k.hello()["cizgi"]["kalibre"])


@unittest.skipUnless(shutil.which("node"), "node yok")
class Duzenler(unittest.TestCase):
    """static/surus-duzen.js: dört düzen, dikey ve yatay."""

    def test_stop_acikta_hedefler_buyuk(self):
        T = js("surus-duzen.js", "return m.DUZENLER.flatMap(([a])=>[false,true].map((y)=>[a,y,m.yerler(y,a)]))")
        self.assertEqual(len(T), 8)
        for ad, yatay, Y in T:
            en, boy = (844, 390) if yatay else (390, 844)
            K = {k: (x if y == "sol" else en - x - w, u, w, h) for k, (y, x, u, w, h) in Y.items() if k != "egim"}
            self.assertIn("motor", K)
            for k, (x, y, w, h) in K.items():
                self.assertTrue(min(w, h) >= 44 and x >= 0 and y >= 0 and x + w <= en and y + h <= boy, (ad, yatay, k))
            adlar = sorted(K)
            for i, a in enumerate(adlar):
                for b in adlar[i + 1:]:
                    if {a, b} == {"daha", "foto"}:           # biri Sürüş, öteki Kamera ekranında
                        continue
                    (ax, ay, aw, ah), (bx, by, bw, bh) = K[a], K[b]
                    ara = max(bx - ax - aw, ax - bx - bw, by - ay - ah, ay - by - bh)
                    self.assertGreaterEqual(ara, 8 if "motor" in (a, b) else 0, (ad, yatay, a, b))

    def test_sinyal_kendi_gitsinin_ustunde_degil(self):
        """Dikeyde sinyal okları ile “Kendi gitsin” düğmesi (iPhone ve web, aynı sayılar) hiçbir düzende çakışmaz."""
        swift = open(os.path.join(PI, "../simulasyon/uygulama/ios/Zifyr/Kumandalar.swift"), encoding="utf-8").read()
        for ad in ("dikeyIki", "dikeyTek"):
            satir = re.search(r"static let %s: .*" % ad, swift).group(0)
            Y = {k: (y == "true", *map(int, v.split(","))) for k, y, v in re.findall(r"\.(\w+): \((true|false), ([\d, ]+)\)", satir)}
            K = {k: (x if sol else 390 - x - w, u, w, h) for k, (sol, x, u, w, h) in Y.items()}
            js_ad = "iki" if ad == "dikeyIki" else "sag"
            self.assertEqual(js("surus-duzen.js", "return m.yerler(false,'%s').sinyal" % js_ad), ["sol" if Y["sinyal"][0] else "sag", *Y["sinyal"][1:]])
            ax, ay, aw, ah = K["sinyal"]
            for b in set(K) - {"sinyal", "egim"}:
                bx, by, bw, bh = K[b]
                self.assertGreaterEqual(max(bx - ax - aw, ax - bx - bw, by - ay - ah, ay - by - bh), 0, (ad, b))

    def test_tek_kumanda_orta_bolge(self):
        self.assertEqual(js("surus-duzen.js", "return [0,.1,-.1,1,-1,.5].map(m.cubuk).map((x)=>+x.toFixed(2)+0)"), [0, 0, 0, 1, -1, 0.59])

    def test_secim_saklanir(self):
        r = js("surus-duzen.js", "const o=[m.oku()];const D={};globalThis.localStorage={getItem:(k)=>D[k]??null,setItem:(k,v)=>{D[k]=v}};o.push(m.oku());m.yaz('sol');o.push(m.oku());"
               "D['zifyr-duzen']='bozuk';o.push(m.oku());return o")
        self.assertEqual(r, ["iki", "iki", "sol", "iki"])


class HizModuSayisi(unittest.TestCase):
    """Hız modu düğmesindeki km/sa (zifyr.mod_kmh)."""
    def test_olculmemis_hiz_sayi_gostermez(self):
        import zifyr
        from types import SimpleNamespace as N
        p = N(cfg=zifyr.DEFAULTS, olculmemis=["v_full_mps"])
        self.assertIsNone(zifyr.mod_kmh(p, sim=False))
        self.assertEqual(zifyr.mod_kmh(p, sim=True), [4, 9, 16])
        p.olculmemis = []
        self.assertEqual(zifyr.mod_kmh(p, sim=False), [4, 9, 16])
        self.assertEqual(zifyr.mod_kmh(p, sim=False, turbo=True), [9, 13, 20])


if __name__ == "__main__":
    unittest.main()
