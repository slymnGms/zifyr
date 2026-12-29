# -*- coding: utf-8 -*-
"""Yetki kuralları (yetki.py) gerçek Pilot ile, elle ilerleyen saatle. Sunucu, aiohttp ve donanım gerekmez.
Çalıştır:  python3 -m unittest tests.test_yetki"""
import json
import logging
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.ortak import PI, Saat, ayar, zifyr

sys.path.insert(0, PI)
bm = zifyr()
import karekod  # noqa: E402
import yetki as yt  # noqa: E402


class Temel(unittest.TestCase):
    def setUp(self):
        self.k = tempfile.TemporaryDirectory()
        self.addCleanup(self.k.cleanup)
        self.dosya = Path(self.k.name) / "yetki.json"
        self.saat = Saat()
        ya = mock.patch.object(bm.time, "monotonic", self.saat)          # Pilot da aynı saati kullansın
        ya.start()
        self.addCleanup(ya.stop)
        _, cfg = ayar(opsiyon=False)
        cfg["leds"]["transport"] = "esp32"
        self.hw = bm.Hardware(cfg, True)
        self.p = bm.Pilot(cfg, self.hw.drive, self.hw.lights, self.hw.sonar, self.hw.battery, bm.Turbine(cfg, enabled=False), self.hw.esp)
        self.p.assist = False                                            # sanal duvar karışmasın
        self.p.mode_i = 2
        self.y = self.p.yetki = yt.Yetki(self.dosya, self.p, self.saat)
        self.saat.t += 5                                                 # ESC nötr beklemesi geçsin

    def sahip(self):
        self.y.kod_ac("123456")
        return self.y.esles("123456", "10.0.0.2", "iPhone")

    def misafir(self, tavan=0.15, dakika=5, kamera=False):
        return self.y.davet_kullan(self.y.davet_yarat(tavan, "Garaj", dakika, kamera), "10.0.0.3")

    def ilerle(self, sn, her=None):
        """Pilot.loop ile aynı sıra."""
        for _ in range(int(round(sn / 0.02))):
            self.saat.t += 0.02
            if her:
                her()
            self.y.tick()
            if self.p.source == "ws" and self.saat.t - self.p.last_ws > bm.WS_TIMEOUT:
                self.p.release("süre")
            self.p.tick(0.02)
            self.p.apply()

    def surucu(self, o):
        b = yt.Baglanti(o)
        self.y.sur(b, 0, 0)
        return b


class Eslesme(Temel):
    def test_kod_bir_kez(self):
        anahtar, o = self.sahip()
        self.assertIs(self.y.bul(anahtar), o)
        with self.assertRaises(yt.Hata) as h:
            self.y.esles("123456", "10.0.0.9")
        self.assertEqual(h.exception.ad, "kapali")

    def test_dugmesiz_eslesme_yok(self):
        for kod in ("", "000000", None):
            with self.assertRaises(yt.Hata):
                self.y.esles(kod, "x")

    def test_kaba_kuvvet_kodu_kapatir(self):
        self.y.kod_ac("123456")
        for i in range(yt.KOD_HAK):                                      # her deneme başka adresten
            with self.assertRaises(yt.Hata):
                self.y.esles(f"{i:06d}", f"10.0.1.{i}")
        with self.assertRaises(yt.Hata) as h:
            self.y.esles("123456", "10.0.0.2")                           # artık doğru kod da geçmez
        self.assertEqual(h.exception.ad, "kapali")

    def test_kod_suresi(self):
        self.y.kod_ac("123456")
        self.assertEqual(self.y.ekran()[1], "123 456")
        self.saat.t += yt.KOD_SN
        self.assertIsNone(self.y.ekran())
        with self.assertRaises(yt.Hata):
            self.y.esles("123456", "x")

    def test_kayit_kalici_ve_anahtarsiz(self):
        anahtar, _ = self.sahip()
        metin = self.dosya.read_text()
        self.assertNotIn(anahtar, metin)
        self.assertEqual(stat.S_IMODE(os.stat(self.dosya).st_mode), 0o600)
        y2 = yt.Yetki(self.dosya, self.p, self.saat)
        self.assertEqual(y2.bul(anahtar).rol, yt.SAHIP)
        self.assertEqual(y2.arac, self.y.arac)
        self.assertIsNone(y2.bul(next(iter(json.loads(metin)["sahipler"]))))   # dosyadaki özet anahtar yerine geçmez

    def test_iptal_kalici(self):
        anahtar, o = self.sahip()
        self.y.sahip_cikar(o.kimlik)
        self.assertIsNone(self.y.bul(anahtar))
        self.assertIsNone(yt.Yetki(self.dosya, self.p, self.saat).bul(anahtar))

    def test_bozuk_kayit_kapiyi_acmaz(self):
        anahtar, _ = self.sahip()
        for bozuk in ("{", "[]", '{"arac": "a", "sahipler": []}', '{"arac": "a", "sahipler": {"x": 1}}'):
            self.dosya.write_text(bozuk)
            y2 = yt.Yetki(self.dosya, self.p, self.saat)
            self.assertEqual(y2.sahipler(), [])
            self.assertIsNone(y2.bul(anahtar))

    def test_dugme_kodu_acar(self):
        class Bolge:                                                     # burun düğmesi, kilitliyken 2 sn
            board = None
            def __init__(s): s.ev = [{"input": "master", "value": 2}]; s.satir = None
            def pop_events(s): e, s.ev = s.ev, []; return e
            def drive_lock(s): return []
            def direksiyon_bak(s): return False
            def acil_bak(s): return False
            def drive_enabled(s): return True
            def set_state(s, **k): pass
            def feed_power(s, *a): pass
            def charge(s): return None
            def servo(s, *a): pass
            def display(s, x): s.satir = x
            def dtc_list(s): return []
        z = self.p.zones = Bolge()
        self.p.update_zones(self.saat.t)
        self.assertTrue(self.p.locked)                                   # ilk 2 sn: kilit
        self.assertFalse(self.y.kod_acik())
        z.ev, self.p._disp_at = [{"input": "master", "value": 2}], 0
        self.p.update_zones(self.saat.t)
        self.assertTrue(self.y.kod_acik() and self.p.locked)
        self.assertEqual(z.satir, self.y.ekran())


class Davet(Temel):
    def test_tek_kullanim_ve_sure(self):
        a = self.y.davet_yarat(0.15, "Garaj", 5, False)
        self.y.davet_kullan(a, "a")
        with self.assertRaises(yt.Hata):
            self.y.davet_kullan(a, "b")
        self.y.bitir(self.y.misafir(), "test")
        a = self.y.davet_yarat(0.15, "Garaj", 5, False)
        self.saat.t += yt.DAVET_SN
        with self.assertRaises(yt.Hata):
            self.y.davet_kullan(a, "a")

    def test_yeni_davet_eskisini_gecersiz_kilar(self):
        a, b = (self.y.davet_yarat(0.15, "Garaj", 5, False) for _ in range(2))
        with self.assertRaises(yt.Hata):
            self.y.davet_kullan(a, "a")
        self.y.davet_kullan(b, "a")

    def test_sacma_istek(self):
        for dk in (0, -5, 61, 1e9, "5", True, None, float("nan")):
            with self.assertRaises(yt.Hata, msg=repr(dk)):
                self.y.davet_yarat(0.15, "Garaj", dk, False)
        for d in (None, 5, [], {}, "", "x" * 10 ** 6):
            with self.assertRaises(yt.Hata):
                self.y.davet_kullan(d, repr(d)[:9])

    def test_deneme_siniri(self):
        a = self.y.davet_yarat(0.15, "Garaj", 5, False)
        for _ in range(10):
            with self.assertRaises(yt.Hata):
                self.y.davet_kullan("yanlis", "kotu")
        with self.assertRaises(yt.Hata) as h:
            self.y.davet_kullan(a, "kotu")
        self.assertEqual(h.exception.kod, 429)
        self.y.davet_kullan(a, "iyi")                                    # başka telefon etkilenmez

    def test_sinirlayici_bellegi_sismez(self):
        for i in range(5000):
            self.y.sinir.yanlis(str(i))
        self.assertLessEqual(len(self.y.sinir.d), 512)


class Matris(Temel):
    def test_tablo(self):
        s, m, k = self.sahip()[1], self.misafir()[1], None
        t = {("GET", "/"): (1, 1, 1), ("POST", "/api/dur"): (1, 1, 1), ("GET", "/s/giris.js"): (1, 1, 1), ("GET", "/ws"): (1, 1, 0),
             ("GET", "/stream.mjpg"): (1, 0, 0), ("GET", "/misafir"): (1, 0, 0), ("GET", "/ayrintili"): (1, 0, 0),
             ("GET", "/s/index.html"): (1, 0, 0), ("GET", "/s/ayrintili.html"): (1, 0, 0), ("GET", "/s/davet.html"): (1, 0, 0),
             ("GET", "/api/misafir"): (1, 0, 0), ("POST", "/api/davet"): (1, 0, 0), ("POST", "/api/telefon/cikar"): (1, 0, 0),
             ("GET", "/yeni-uc"): (1, 0, 0), ("POST", "/ws"): (1, 0, 0), ("GET", "/s/../yetki.json"): (1, 0, 0)}
        for uc, bek in t.items():
            self.assertEqual(tuple(int(self.y.uc_izinli(o, *uc)) for o in (s, m, k)), bek, uc)
        for tur in ("lock", "power", "mode", "assist", "service", "leds", "track", "chargeLimit", "dtcClear", "estopClear", "head", "park",
                    "sound", "chargeFlap", "chargeSim", "yeni", None, [], {}, 5):
            self.assertFalse(self.y.mesaj_izinli(m, tur), tur)
        for tur in ("drive", "stop", "start"):
            self.assertTrue(self.y.mesaj_izinli(m, tur))

    def test_kamera_izni(self):
        self.assertTrue(self.y.uc_izinli(self.misafir(kamera=True)[1], "GET", "/stream.mjpg"))

    def test_baska_aracin_oturumu(self):
        o = yt.Oturum(yt.SAHIP, "zfr-baska")
        self.assertFalse(self.y.uc_izinli(o, "GET", "/ws"))


class Surus(Temel):
    def test_hiz_siniri_aracta(self):
        b = self.surucu(self.misafir(tavan=0.15)[1])
        self.ilerle(6, lambda: self.y.sur(b, 1.0, 0, True))              # tam gaz + turbo
        self.assertLessEqual(self.p.out_t, 0.15)
        self.assertLessEqual(self.p.v, 0.15 * 8 + 0.01)
        self.ilerle(8, lambda: self.y.sur(b, -1.0, 0))
        self.assertGreaterEqual(self.p.out_t, -0.15)                     # geri viteste de

    def test_tavan_mod_sinirini_yukseltmez(self):
        self.p.mode_i = 0
        b = self.surucu(self.misafir(tavan=0.55)[1])
        self.ilerle(2, lambda: self.y.sur(b, 1.0, 0))
        self.assertLessEqual(self.p.out_t, 0.15)

    def test_sahibe_tavan_kalmaz(self):
        s, m = self.sahip()[1], self.misafir()[1]
        b, c = self.surucu(m), self.surucu(s)
        self.ilerle(1, lambda: self.y.sur(b, 1, 0))
        self.y.geri_al()
        self.ilerle(3)
        self.ilerle(2, lambda: self.y.sur(c, 1, 0))
        self.assertGreater(self.p.out_t, 0.3)

    def test_tek_surucu(self):
        s, m = self.sahip()[1], self.misafir()[1]
        a, b = self.surucu(s), self.surucu(m)
        self.assertIsNone(self.y.sur(b, 0.5, 0))
        self.assertEqual(self.y.sur(a, 1, 1), "mesgul")
        self.assertEqual(self.p.inp["t"], 0.5)
        self.y.sur(a, 0, 0)                                              # sahibin boş ekranı misafiri durdurmaz
        self.assertEqual(self.p.inp["t"], 0.5)
        ikinci = self.surucu(m)                                          # aynı misafirin ikinci sekmesi
        self.assertEqual(self.y.sur(ikinci, 1, 0), "mesgul")

    def _yumusak(self, olay, bitir=True):
        s, (_, m) = self.sahip()[1], self.misafir(tavan=0.55, dakika=1)
        b = self.surucu(m)
        self.ilerle(3, lambda: self.y.sur(b, 1, 0.4))
        v0, s0 = self.p.v, self.p.inp["s"]
        self.assertGreater(v0, 2)
        olay(b, m, s)
        hiz, yon = [v0], []
        for _ in range(250):
            self.ilerle(0.02, lambda: self.y.sur(b, 1, -1) if bitir else None)   # misafir göndermeyi sürdürse de
            hiz.append(self.p.v)
            yon.append(self.p.inp["s"])
        self.assertAlmostEqual(self.p.v, 0, places=1)
        self.assertLess(max(x - y for x, y in zip(hiz, hiz[1:])) / 0.02, 5)      # yavaşlama 5 m/s²'yi geçmez
        self.assertLess(next(i for i, v in enumerate(hiz) if v < 0.05) * 0.02, 3.2)
        return s0, yon

    def test_sure_bitince_yumusak(self):
        def olay(b, m, s):
            m.bitis = self.saat.t + 0.01
        s0, yon = self._yumusak(olay)
        self.assertEqual(yon[5], s0)                                     # dururken direksiyon savrulmaz
        self.assertIsNone(self.y.misafir())

    def test_kopunca_yumusak(self):
        self._yumusak(lambda b, m, s: self.y.birak(bag=b), bitir=False)      # kapanan bağlantıdan komut gelmez

    def test_susunca_yumusak(self):
        self._yumusak(lambda b, m, s: None, bitir=False)

    def test_geri_alinca_yumusak(self):
        self._yumusak(lambda b, m, s: self.y.geri_al())

    def test_stop_herkeste(self):
        s, m = self.sahip()[1], self.misafir()[1]
        for kim in (s, m, None):
            self.p.locked, m.beklemede = False, False
            self.y.tick()
            for _ in range(3):                                           # tekrar basmak kilidi açmaz
                self.y.dur(kim)
                self.assertTrue(self.p.locked)
        self.assertTrue(self.p.power.drive_ok)                           # STOP aracı kapatmaz

    def test_stop_yarisi(self):
        s, m = self.sahip()[1], self.misafir()[1]
        self.y.dur(m)
        self.y.dur(s)
        self.assertTrue(self.p.locked)
        self.assertFalse(self.y.basla(m))
        self.assertTrue(self.p.locked)

    def test_misafir_yalniz_kendi_stopunu_acar(self):
        s, m = self.sahip()[1], self.misafir()[1]
        self.y.dur(m)
        self.ilerle(0.1)
        self.assertTrue(self.y.basla(m))
        self.assertFalse(self.p.locked)
        for baska in (lambda: self.y.dur(s), lambda: self.y.dur(None), lambda: self.p.toggle("lock")):
            m.beklemede = False
            baska()
            self.y.dur(m)                                                # üstüne kendi STOP'unu bassa da
            self.ilerle(0.1)
            self.assertFalse(self.y.basla(m))
            self.assertTrue(self.p.locked)
            self.y.basla(s)
            self.ilerle(0.04)

    def test_ikinci_ekran_basili_gazla_devralamaz(self):
        """Bir ekran nötrü gösterdi diye, gazı basılı gelen öteki ekran aracı fırlatamaz."""
        s = self.sahip()[1]
        a, b = yt.Baglanti(s), yt.Baglanti(s)
        self.y.sur(a, 0, 0)
        self.ilerle(1, lambda: self.y.sur(a, 1, 0))
        self.assertGreater(self.p.out_t, 0)
        self.y.birak(bag=a)
        self.ilerle(4)
        self.ilerle(1, lambda: self.y.sur(b, 1, 0))
        self.assertEqual(self.p.out_t, 0)
        self.y.sur(b, 0, 0)
        self.ilerle(1, lambda: self.y.sur(b, 1, 0))
        self.assertGreater(self.p.out_t, 0)

    def test_basili_gaz_firlatmaz(self):
        s, m = self.sahip()[1], self.misafir()[1]
        b = self.surucu(m)
        self.y.sur(b, 1, 0)
        self.y.dur(s)
        self.ilerle(1, lambda: self.y.sur(b, 1, 0))
        self.y.geri_ver(s)
        self.ilerle(1, lambda: self.y.sur(b, 1, 0))
        self.assertEqual(self.p.out_t, 0)
        self.y.sur(b, 0, 0)
        self.ilerle(1, lambda: self.y.sur(b, 1, 0))
        self.assertGreater(self.p.out_t, 0)

    def test_oyun_kolu_misafirden_alir(self):
        m = self.misafir()[1]
        b = self.surucu(m)
        self.y.sur(b, 1, 0)
        self.p.command("pad", 0.4, 0, False)
        self.assertTrue(m.beklemede)
        self.assertEqual((self.p.source, self.p.tavan), ("pad", None))
        self.assertEqual(self.y.sur(b, 1, 0), "beklemede")
        self.assertEqual(self.p.inp["t"], 0.4)

    def test_asistan_freni_yumusak_durusta_da_gecer(self):
        self.p.assist, self.p.v = True, 3.0
        self.p.release("x", yumusak=True)
        self.p.pa.stage, self.p.pa.brake = "brake", 0.8
        self.p.apply()
        self.assertLessEqual(self.p.out_t, -0.8)


class KareKod(unittest.TestCase):
    def test_bicim(self):
        for n in (5, 60, 120, 213):
            m = karekod.kare("a" * n)
            self.assertTrue(all(len(r) == len(m) and None not in r for r in m))
        with self.assertRaises(ValueError):
            karekod.kare("a" * 214)


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    unittest.main()
