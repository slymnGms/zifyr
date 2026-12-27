# -*- coding: utf-8 -*-
"""İşaretle sürüş: işarete park, levhalar, oda konumu, kamera ayarı, çıkış oku (../isaretle-surus.md). Gerçek Pilot, asistan ve
tanıma; aracın fiziği ve kamera görüntüsü yapay (tests/isaret_ortak.py). Gerçek araçta denenmedi."""
import math
import random
import re
import tempfile
import types
import unittest

try:
    import cv2  # noqa: F401
    import numpy as np
except ImportError:
    raise unittest.SkipTest("OpenCV yok")

from tests.isaret_ortak import S, bm, isaret
from tests.otonom_ortak import ISARETLER, KIM, ParkTaban, Taban
from tests.test_cocuk import Yet
import cikis_oku
import cocuk as ck
import isik_merkez
import kamera_ayar
import levha
import oda
import ortak as ok
import otonom
import yanas
import yetki as yt


class Park(ParkTaban):
    def test_ortalayip_durur(self):
        for ad, k in (("karşıdan", dict(uzak=1.5)), ("solda", dict(uzak=1.4, yan=-0.10)), ("sağda ve dönük", dict(uzak=1.4, yan=0.10, aci=-6)),
                      ("dönük", dict(uzak=1.5, aci=8)), ("60 cm", dict(uzak=1.5, dur=0.60)), ("güçlü motor", dict(uzak=1.5, kazanc=1.4)), ("zayıf motor", dict(uzak=1.5, kazanc=0.8))):
            with self.subTest(ad):
                d = self.garaj(**k)
                self.assertEqual(d.o.telemetri()["otonom"]["park"]["engel"], [])
                self.assertTrue(self.bas(d)["tamam"])
                en = [0.0, 0.0]

                def her(d):
                    en[0], en[1] = max(en[0], d.v), min(en[1], d.v)
                d.sur(11.0, None, her)
                P = d.o.park
                self.assertEqual((P.tamam, P.neden), (True, "Yerine park etti"))
                uz, y, a = self.varis(d)
                self.assertLess(abs(uz), 0.05)
                self.assertLess(abs(y), 0.05)
                self.assertLess(abs(a), 6)
                self.assertLess(en[0], 0.60)
                self.assertGreaterEqual(en[1], 0.0)          # geri gitmez
                self.assertFalse(P.acik)
                q = d.o.telemetri()["otonom"]["park"]         # ekrandaki sonuç gerçeğe uyar
                self.assertAlmostEqual(q["kalan"], uz, delta=0.02)
                self.assertAlmostEqual(q["yan"], y, delta=0.02)

    def test_buradan_ortalanamaz(self):
        for k in (dict(uzak=0.9, yan=0.3), dict(uzak=0.8, yan=-0.25)):
            d = self.garaj(**k)
            y = self.bas(d)
            self.assertFalse(y["tamam"])
            self.assertIn("ortalanamaz", y["yazi"])
            d.sur(1.0)
            self.assertEqual(d.v, 0.0)

    def test_acilmama_nedenleri(self):
        d = self.garaj()
        for boz, geri, metin in ((lambda: setattr(d, "gizli", True), lambda: setattr(d, "gizli", False), "Park işareti görünmüyor"),
                                 (lambda: setattr(d.p, "locked", True), lambda: setattr(d.p, "locked", False), "Araç kilitli"),
                                 (lambda: setattr(d.p, "assist", False), lambda: setattr(d.p, "assist", True), "Sürüş asistanı kapalı"),
                                 (lambda: setattr(d, "sonar_bozuk", {"F1": "fault"}), lambda: setattr(d, "sonar_bozuk", None), "Ön park sensörü ölçmüyor"),
                                 (lambda: setattr(d.hiz, "var", False), lambda: setattr(d.hiz, "var", True), "Tekerlek hız sensörü ölçmüyor"),
                                 (lambda: setattr(d.p, "park", True), lambda: setattr(d.p, "park", False), "Park modu açık")):
            with self.subTest(metin):
                boz()
                d.sur(0.8)
                y = self.bas(d)
                self.assertFalse(y["tamam"])
                self.assertIn(metin, y["yazi"])
                geri()
                d.sur(0.8)
        self.assertTrue(self.bas(d)["tamam"])

    def test_birakinca_durur(self):
        d = self.yanasan()
        d.o.mesaj({"is": "parkBirak"}, 99)                   # başka telefon durduramaz ama yaşatamaz da
        self.assertTrue(d.o.park.acik)
        d.o.mesaj({"is": "parkBirak"}, KIM)
        self.durdu(d, "Düğmeyi bıraktın")

    def test_telefon_susarsa_durur(self):
        d = self.yanasan()
        d.tut = d.nabiz = False
        d.sur(0.3)
        self.assertTrue(d.o.park.acik)
        self.durdu(d, "Telefon bağlantısı koptu", 0.3)

    def test_surucu_devralir(self):
        for komut in ((0.0, 0.3), (0.1, 0.0)):
            d = self.yanasan()
            d.adim(komut)
            self.assertFalse(d.o.park.acik)
            self.assertEqual((d.o.park.neden, d.p.source), ("Sürücü devraldı", "ws"))

    def test_stop(self):
        d = self.yanasan()
        d.p.set_lock(True)
        self.assertLessEqual(d.p.out_t, 0.0)                 # kipin çevrimini beklemeden
        self.durdu(d, "Araç kilitli")
        d.p.set_lock(False)
        d.sur(1.0)
        self.assertEqual((d.o.park.acik, d.v), (False, 0.0))

    def test_araya_giren_engel(self):
        d = self.yanasan()
        duvar, x = d.engeller, d.x + d.g["front_m"] + 0.45
        d.engeller = lambda d: duvar(d) + [("d", x - d.x, -0.2 - d.y, x - d.x, 0.2 - d.y)]
        d.sur(3.0)
        self.assertEqual((d.o.park.acik, round(d.v, 2)), (False, 0.0))
        self.assertGreater(x - d.x - d.g["front_m"], 0.10)

    def test_isaret_kaybolursa_durur(self):
        d = self.yanasan()
        d.gizli = True
        self.durdu(d, "İşaret kayboldu", 0.9)

    def test_sensor_susarsa_kapanir(self):
        for ad, boz, metin in (("tek ön sensör", lambda d: setattr(d, "sonar_bozuk", {"F2": "lost"}), "Ön park sensörü ölçmüyor"),
                               ("bütün ön sensörler", lambda d: setattr(d, "sonar_bozuk", {f"F{i}": "fault" for i in range(1, 5)}), "Ön park sensörü ölçmüyor"),
                               ("teker", lambda d: setattr(d.hiz, "var", False), "Tekerlek hız sensörü ölçmüyor"),
                               ("asistan", lambda d: d.p.toggle("assist"), "Sürüş asistanı kapalı")):
            with self.subTest(ad):
                d = self.yanasan()
                boz(d)
                self.durdu(d, metin, 0.2)

    def test_yazilim_hatasi_surusu_durdurmaz(self):
        d = self.yanasan()
        d.o.park.kare = None
        d.sur(0.2)
        self.durdu(d, "yazılımı hata verdi")
        self.assertFalse(self.bas(d)["tamam"])
        d.tut = False
        d.x = -5.0
        d.sur(1.0, (0.5, 0.0))
        self.assertGreater(d.v, 0.2)

    def test_iki_kip_birlikte_acilmaz(self):
        d = self.yanasan()
        self.assertIn("Önce şunu bitir: İşarete park", d.m.engeller(d.t0, d.m.takip))

    def test_ayar_gevsetemez(self):
        P = yanas.Yanas({"hiz_mps": 3.0, "dur_m": 0.05}, bm.DEFAULTS["geometry"], bm.DEFAULTS["assist"])
        self.assertEqual((P.c["hiz_mps"], P.dur), (0.35, 0.35))
        d = self.kur()
        d.o.mesaj({"is": "parkDur", "m": 0.01}, KIM)
        self.assertEqual(d.o.park.dur, 0.35)
        for kotu in ("a", None, True, float("nan")):
            d.o.mesaj({"is": "parkDur", "m": kotu}, KIM)
        self.assertEqual(d.o.park.dur, 0.35)


class ParkBirlikte(ParkTaban):
    """tests/test_birlikte.py'nin kuralları: çocuk modu ve yardımcı bu kipte de üstündür."""

    def test_cocuk_tavani(self):
        d = self.garaj(uzak=1.5)
        c = ck.Cocuk(d.p, Yet(), lambda: bm.time.t)
        c.basla(0, next(iter(ck.GAZ_SN)), 10, None)
        self.assertTrue(self.bas(d)["tamam"])
        g = []
        d.sur(3.0, None, lambda d: g.append(d.p.out_t))
        self.assertGreater(max(g), 0.0)
        self.assertLessEqual(max(g), ck.HIZ[0] + 1e-6)
        c.mod["kalan"] = 0
        c.kalan = lambda: 0
        d.sur(1.0)
        self.assertLessEqual(d.p.out_t, 0.0)

    def test_yardimci_durdurur_ve_kopunca_durur(self):
        d = self.garaj(uzak=1.5)
        o = ok.Ortak(d.p, Yet(), lambda: bm.time.t)
        b = types.SimpleNamespace(oturum=yt.Oturum(yt.SAHIP, "zfr"))
        o.al(b)
        self.assertTrue(self.bas(d)["tamam"])

        def surdur(sn, fren=0.0, yon=0.0):
            for _ in range(int(sn / 0.1)):
                o.komut(b, fren, yon)
                d.sur(0.1)
        surdur(1.5, yon=1.0)
        self.assertGreater(d.p.out_t, 0.0)
        self.assertEqual(o.duz, 0.0)                         # kendi giden kipte yardımcı direksiyonu itemez
        surdur(0.5, fren=1.0)
        self.assertLessEqual(d.p.out_t, 0.0)
        surdur(0.5)
        d.sur(ok.SUS_SN + 0.3)
        self.assertEqual(o.durum, "koptu")
        self.assertLessEqual(d.p.out_t, 0.0)


class SusanSensor(ParkTaban):
    """duyu_kaybi.py bir sensörün sustuğuna karar verince kendi giden bütün kipler kapanır (koruma.md § 9)."""

    def test_teker_darbesi_kesilince(self):
        d = self.yanasan()
        d.p.kayip.teker = lambda *a: False                   # duyu_kaybi: "darbe gelmiyor"
        d.p.kayip.kopuk, d.p.kayip.v = True, d.v
        self.durdu(d, "Tekerlek hız sensörü ölçmüyor")

    def test_kopan_tel_araci_hizlandirmaz(self):
        """Tel yaklaşırken kopar: okunan hız ya hemen sıfırlanır ya da karttaki gibi söner. Hız denetimi bunu "yavaşladım" sanıp gaz açmamalı."""
        for sonen in (False, True):
            for sn in (1.2, 2.0, 3.0):
                with self.subTest(sonen=sonen, sn=sn):
                    d = self.garaj(uzak=1.5)
                    self.assertTrue(self.bas(d)["tamam"])
                    d.sur(sn)
                    t, v, x = d.t0, d.v, d.x
                    d.hiz.ilerle = lambda v, dt: None
                    d.hiz.wheel_speed = lambda: min(v, 0.047 / max(1e-3, bm.time.t - t)) if sonen else 0.0
                    en = []
                    d.sur(3.0, None, lambda d: en.append(d.v))
                    self.assertFalse(d.o.park.acik)
                    self.assertIn("Teker hızı kesildi", d.o.park.neden)
                    self.assertLess(max(en), 0.50)
                    self.assertLess(d.x - x, 0.45)
                    self.assertAlmostEqual(d.v, 0.0, places=2)

    def test_takip_ve_cizgi_de_kapanir(self):
        d = self.kur()
        d.p.kayip.kopuk = True
        for K in (d.m.takip, d.m.cizgi, d.o.park):
            self.assertIn("Tekerlek hız sensörü ölçmüyor", d.m.engeller(d.t0, K, acarken=False))

    def test_kor_kalan_yon(self):
        """Kip kapanır; duyu_kaybi'nin yumuşak duruşu da ayrıca işler."""
        d = self.yanasan()
        d.sonar_bozuk = {f"F{i}": "lost" for i in range(1, 5)}
        self.durdu(d, "Ön park sensörü ölçmüyor", 0.3)


class KendiIsigi(ParkTaban):
    def test_park_ederken_yanar(self):
        d = self.yanasan()
        with tempfile.TemporaryDirectory() as k:
            m = isik_merkez.IsikMerkez(d.p, d.cfg, dizin=k)
            self.assertTrue(m.kendi_mi())
            d.o.mesaj({"is": "parkBirak"}, KIM)
            d.sur(0.1)
            self.assertFalse(m.kendi_mi())


class Levha(Taban):
    def pist(self, *L, mod=0, bas=0.0, **kw):
        """L: (no, x, yan) levhalar; yüzleri gelen araca dönük."""
        d = self.kur(mod=mod, **kw)
        d.x = bas
        d.levhalar = lambda d: [S.levha(no, f, r, 0.14, bakis - math.degrees(d.yon)) for no, x, y, bakis in ((*q, 180)[:4] for q in L) for f, r in [d.goreli(x, y)] if 0.1 < f < 5]
        d.o.mesaj({"is": "levha", "acik": True}, KIM)
        d.sur(0.2)
        return d

    def test_dur_cizgisinde_durur(self):
        for mod, gaz in ((0, 1.0), (1, 0.7), (1, 1.0)):
            with self.subTest(mod=mod, gaz=gaz):
                d = self.pist((50, 7.0, 0.5), mod=mod)
                d.sur(9.0, (gaz, 0.0))
                burun = d.x + d.g["front_m"]
                self.assertAlmostEqual(d.v, 0.0, places=2)
                self.assertLess(burun, 7.02)
                self.assertGreater(burun, 6.70)
                self.assertTrue(d.p.birak)                   # gaz hâlâ basılı: gitmez ve ekran nedenini söyler
                self.assertTrue(d.o.levha.ozet()["durus"])
                d.sur(0.3, (0.0, 0.0))
                d.sur(2.0, (gaz, 0.0))
                self.assertGreater(d.x + d.g["front_m"], 7.5)      # bırakıp basınca geçer, aynı levhada yeniden durmaz

    def test_hiz_levhasi_ve_bitisi(self):
        d = self.pist((51, 5.0, 0.5), (53, 9.0, 0.5), mod=1)
        L = []
        d.sur(16.0, (0.8, 0.0), lambda d: L.append((d.x + d.g["front_m"], d.v)))
        ara = [v for x, v in L if 5.1 < x < 8.9]
        self.assertLess(max(ara), 3 / 3.6 * 1.15)
        self.assertGreater(min(ara), 0.4)
        self.assertGreater(max(v for x, v in L if x < 4), 1.2)
        self.assertGreater(max(v for x, v in L if x > 9.5), 1.2)

    def test_gazi_hicbir_zaman_artirmaz(self):
        r = random.Random(4)
        g = types.SimpleNamespace(esc_fwd=True, v=0.0, ariza=None, olculmemis=[], cfg={"geometry": {"v_full_mps": 8.0}})
        for _ in range(3000):
            Y = levha.Levhalar(True)
            Y.tavan = r.choice([None, *levha.HIZ.values()])
            Y.aday = [{"no": r.randint(50, 53), "D": r.uniform(-0.5, 4), "n": r.randint(1, 5), "px": 40} for _ in range(r.randint(0, 3))]
            g.v, g.esc_fwd = r.uniform(-1, 6), r.random() < 0.7
            out = r.uniform(-1, 1)
            y = Y.gaz(out, g)
            self.assertLessEqual(y, out)
            if not g.esc_fwd:
                self.assertEqual(y, out)

    def test_bitti_levhasi_kipi_yukseltmez(self):
        d = self.pist((53, 3.0, 0.5))
        d.sur(6.0, (1.0, 0.0))
        self.assertIsNone(d.o.levha.tavan)
        self.assertLessEqual(d.p.out_t, d.cfg["modes"][0]["limit"] + 1e-9)

    def test_arkasi_ve_uzaktaki_levha_sayilmaz(self):
        d = self.pist((50, 4.0, 0.5, 0), (50, 4.0, 2.2))
        d.sur(6.0, (1.0, 0.0))
        self.assertGreater(d.x, 5.0)

    def test_kapaliyken_islemez_ve_ayar_saklanir(self):
        d = self.pist((50, 4.0, 0.5))
        self.assertTrue(d.o.kayit.bosalt())
        self.assertTrue(otonom.Otonom(d.p, d.cfg, d.m, dizin=d.veri.name).levha.acik)
        d.o.mesaj({"is": "levha", "acik": False}, KIM)
        d.sur(6.0, (1.0, 0.0))
        self.assertGreater(d.x, 5.0)

    def test_kamera_susarsa_sinir_kalkmaz(self):
        d = self.pist((51, 3.0, 0.5), mod=1)
        d.sur(5.0, (0.8, 0.0))
        d.kamera_var = False
        d.sur(3.0, (0.8, 0.0))
        self.assertLess(d.v, 1.0)
        d.o.mesaj({"is": "levhaKaldir"}, KIM)                # sürücü kendi eliyle kaldırır
        d.sur(2.0, (0.8, 0.0))
        self.assertGreater(d.v, 1.2)

    def test_geri_vites_serbest(self):
        d = self.pist((50, 3.0, 0.5))
        d.sur(6.0, (1.0, 0.0))
        x = d.x
        d.sur(0.5, (0.0, 0.0))
        d.sur(3.0, (-0.5, 0.0))
        self.assertLess(d.x, x - 0.2)

    def test_kendi_giden_kip_bekleyip_gecer(self):
        Y = levha.Levhalar(True)
        Y.aday = [{"no": 50, "D": 0.1, "n": 5, "px": 60}]
        t = 0.0
        while Y.aday and t < 10:
            self.assertFalse(Y.adim(t, 0.0, False))
            t += 0.02
        self.assertAlmostEqual(t, levha.BEKLE_S, delta=0.1)


class Oda(Taban):
    M = {60: (4.0, 0.3, 180), 61: (3.0, 1.5, -90), 63: (-1.0, 0.4, 0), 64: (1.0, -1.5, 90)}

    def oda(self, **kw):
        d = self.kur(**kw)
        d.levhalar = lambda d: [S.levha(no, f, r, 0.2, a - math.degrees(d.yon)) for no, (x, y, a) in self.M.items() for f, r in [d.goreli(x, y)] if 0.1 < f < 4.5]
        return d

    def test_ogrenir_saklar_ve_yerini_bulur(self):
        d = self.oda()
        d.sur(0.5)
        self.assertTrue(d.o.mesaj({"is": "odaOgren"}, KIM)["tamam"])
        self.assertFalse(d.o.mesaj({"is": "odaBitir"}, KIM)["tamam"])      # daha işaret yok
        d.sur(1.0)
        d.sur(21.0, (0.30, 0.75))
        self.assertTrue(d.o.mesaj({"is": "odaBitir"}, KIM)["tamam"])
        q = d.o.oda.harita["isaret"]
        self.assertGreaterEqual(len(q), 3)
        for no, (x, y, a) in q.items():
            X, Y, A = self.M[int(no)]
            self.assertLess(math.hypot(x - X, y - Y), 0.15, no)
            self.assertLess(abs(math.degrees(oda.aci(a - math.radians(A)))), 5, no)
        d.o.oda.kayit.bosalt()
        yeni = otonom.Otonom(d.p, d.cfg, d.m, dizin=d.veri.name, saat=lambda: bm.time.t)
        self.assertEqual(yeni.oda.harita, d.o.oda.harita)

    def test_bilinen_odada_yerini_bulur(self):
        d = self.oda()
        d.o.oda.harita = {"isaret": {str(n): [x, y, math.radians(a)] for n, (x, y, a) in self.M.items()}, "hata": 0.0}
        d.x, d.y, d.yon, d.bak = 0.4, -0.3, 0.3, "oda"
        d.sur(1.0)
        H = []

        def her(d):
            o = d.o.oda.ozet(d.t0)
            if o["durum"] == "biliyor":
                H.append((math.hypot(o["x"] - d.x, o["y"] - d.y), abs(math.degrees(oda.aci(math.radians(o["yon"]) - d.yon)))))
        d.sur(8.0, (0.35, 0.6), her)
        self.assertGreater(len(H), 200)
        self.assertLess(sorted(q[0] for q in H)[len(H) // 2], 0.08)
        self.assertLess(max(q[0] for q in H), 0.25)
        self.assertLess(max(q[1] for q in H), 10)
        # Elle başka yere konan araç eski yerinde sayılmaz
        d.sur(1.0, (0.0, 0.0))
        d.x, d.y, d.yon = 1.5, 0.2, 0.0
        d.sur(3.0, (0.0, 0.0))
        o = d.o.oda.ozet(d.t0)
        self.assertEqual(o["gorunen"], [60])                  # tek ve uzak işaret: yer kaba, ama söylenen hata bunu kapsar
        self.assertLess(math.hypot(o["x"] - d.x, o["y"] - d.y), min(0.40, o["hata"]))

    def test_gaza_dokunmaz_ve_vazgecilir(self):
        d = self.oda()
        d.o.mesaj({"is": "odaOgren"}, KIM)
        d.sur(1.0, (0.0, 0.0))
        self.assertEqual(d.p.out_t, 0.0)
        d.o.mesaj({"is": "odaVazgec"}, KIM)
        self.assertEqual(d.o.oda.ozet(d.t0)["durum"], "bos")
        d.sur(1.0, (0.5, 0.0))
        self.assertEqual(d.o.mesaj({"is": "odaOgren"}, KIM)["yazi"], "Önce aracı durdur")

    def test_bozuk_kayit_reddedilir(self):
        for kotu in ({"isaret": {}}, {"isaret": {"5": [0, 0, 0]}}, {"isaret": {"60": [0, 0]}}, {"isaret": {"60": [0, 0, float("nan")]}}):
            with self.assertRaises(ValueError):
                oda.denetle(kotu)


class Kamera(Taban):
    def olc(self, gercek, uzaklik=(1.0, 0.5), **kw):
        d = self.kur()
        d.gercek = {"kamera": {**isaret.VARSAYILAN["kamera"], **gercek}}
        d.bak = "kamera"
        for u in uzaklik:
            d.levhalar = lambda d, u=u: [S.levha(2, u, kw.get("yan", 0.0), 0.10, 180 + kw.get("don", 0), 0.10)]
            d.sur(0.5)
            y = d.o.mesaj({"is": "kameraOlc"}, KIM)
            self.assertTrue(y["tamam"], y)
            d.sur(2.0)
        return d

    def test_odak_yukseklik_ve_egimi_bulur(self):
        for g, k in (({"fx": 520.0, "fy": 520.0, "yukseklik_m": 0.060, "egim_deg": 3.0}, {}), ({"fx": 430.0, "fy": 430.0, "yukseklik_m": 0.045, "egim_deg": 7.5}, {"yan": 0.05, "don": 6})):
            with self.subTest(g):
                d = self.olc(g, **k)
                s = d.o.kamera.sonuc
                self.assertIsNotNone(s, d.o.kamera.hata)
                self.assertAlmostEqual(s["fx"], g["fx"], delta=0.02 * g["fx"])
                self.assertAlmostEqual(s["yukseklik_m"], g["yukseklik_m"], delta=0.004)
                self.assertAlmostEqual(s["egim_deg"], g["egim_deg"], delta=0.5)
                self.assertTrue(d.o.mesaj({"is": "kameraKaydet"}, KIM)["tamam"])
                self.assertEqual(d.m.ayar["kamera"]["fx"], s["fx"])
                c = d.p.konfor.hello()["cizgi"]["on"]                      # yol çizgisi de yeni değerle çizilir
                self.assertEqual((c["y"], c["egim"], c["kalibre"]), (s["yukseklik_m"], s["egim_deg"], True))
                self.assertAlmostEqual(c["fov"], 2 * math.degrees(math.atan(320 / g["fx"])), delta=1.5)
                d.o.kamera.kayit.bosalt()
                self.assertEqual(otonom.Otonom(d.p, d.cfg, d.m, dizin=d.veri.name).m.ayar["kamera"]["fx"], s["fx"])
                d.o.mesaj({"is": "kameraFabrika"}, KIM)
                self.assertEqual(d.m.ayar["kamera"]["fx"], 471.0)
                self.assertNotIn("kalibre", d.p.konfor.hello()["cizgi"]["on"])

    def test_yanlis_uzaklik_kabul_edilmez(self):
        d = self.olc({}, uzaklik=(1.0, 0.65))
        self.assertIsNone(d.o.kamera.sonuc)
        self.assertIn("uyuşmuyor", d.o.kamera.hata)
        self.assertFalse(d.o.mesaj({"is": "kameraKaydet"}, KIM)["tamam"])

    def test_isaret_yoksa_ve_arac_kipirdarsa(self):
        d = self.kur()
        d.bak = "kamera"
        d.sur(0.5)
        self.assertEqual(d.o.mesaj({"is": "kameraOlc"}, KIM)["yazi"], "Park işareti görünmüyor")
        d.levhalar = lambda d: [S.levha(2, 1.0 - d.x, 0.0, 0.10, 180, 0.10)]
        d.sur(0.5)
        self.assertTrue(d.o.mesaj({"is": "kameraOlc"}, KIM)["tamam"])
        d.sur(0.8, (0.5, 0.0))
        self.assertIn("kıpırdadı", d.o.kamera.hata)

    def test_kayitli_deger_denetlenir(self):
        for kotu in ({"fx": 5, "fy": 5, "yukseklik_m": 0.05, "egim_deg": 5}, {"fx": 470, "fy": 470, "yukseklik_m": 3, "egim_deg": 5}, {"fx": 470}):
            with self.assertRaises((ValueError, KeyError)):
                kamera_ayar.denetle(kotu)


class Cikis(Taban):
    def takil(self, engeller, **kw):
        d = self.kur(**kw)
        d.engeller = engeller
        d.sur(3.0, (0.5, 0.0))
        self.assertAlmostEqual(d.v, 0.0, places=2)
        return d, d.o.cikis.ozet()

    @staticmethod
    def kutu(x0, y0, x1, y1):
        """Dünyada duran dört kenar → araç çerçevesi."""
        def f(d):
            K, o = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], []
            for a, b in zip(K, K[1:] + K[:1]):
                (fa, ra), (fb, rb) = d.goreli(*a), d.goreli(*b)
                o.append(("d", fa + d.g["front_m"], ra, fb + d.g["front_m"], rb))
            return o
        return f

    def test_onde_duvar_geri_gosterir(self):
        d, o = self.takil(self.kutu(1.2, -2, 1.3, 2))
        self.assertEqual((o["ok"]["yon"], o["ok"]["dir"]), (-1, 0.0))
        d.sur(1.0, (0.0, 0.0))
        d.sur(3.0, (-0.6, 0.0))
        self.assertIsNone(d.o.cikis.ozet())                   # çıkınca ok kalkar

    def test_bosken_ok_yok(self):
        d = self.kur()
        d.sur(2.0, (0.5, 0.0))
        self.assertIsNone(d.o.cikis.ozet())

    def test_her_yan_kapali(self):
        on = self.kutu(1.2, -2, 1.3, 2)                      # arkadaki hep 30 cm geride
        _, o = self.takil(lambda d: on(d) + [("d", -d.g["rear_m"] - 0.3, -1, -d.g["rear_m"] - 0.3, 1)])
        self.assertIsNone(o["ok"])
        self.assertIn("Açık yön görünmüyor", o["neden"])

    def test_olcmeyen_yon_onerilmez(self):
        d, _ = self.takil(self.kutu(1.2, -2, 1.3, 2))
        for u in d.p.sonar.units.values():
            if u["g"] == "rear":
                u["st"], u["d"] = "fault", None
        ok_, neden = d.o.cikis.hesapla(d.p)
        self.assertIsNone(ok_)
        self.assertIn("Açık yön görünmüyor", neden)

    def test_asistanin_durumunu_degistirmez(self):
        d, _ = self.takil(self.kutu(1.2, -2, 1.3, 2))
        once = d.p.pa.near, list(d.p.pa.hits), list(d.p.pa.points)
        cikis_oku.CikisOku().hesapla(d.p)
        self.assertEqual((d.p.pa.near, d.p.pa.hits, d.p.pa.points), once)


class Gorus(ParkTaban):
    def test_isaret_nokta_ve_karar(self):
        d = self.garaj(uzak=0.9)
        d.bak = "gorus"
        d.sur(0.5)
        g = d.o.telemetri()["otonom"]["gorus"]
        self.assertEqual([q[0] for q in g["isaret"]], [2])
        self.assertTrue(g["nokta"])
        self.assertEqual(d.o.karar()[0], g["durum"])
        d.p.set_lock(True)
        self.assertEqual(d.o.karar(), ("dur", "Gaz kapalı: kilitli"))
        d.p.set_lock(False)
        d.p.assist = False
        self.assertIn("asistanı kapalı", d.o.karar()[1])
        d.bak = None
        d.sur(3.2)
        self.assertNotIn("gorus", d.o.telemetri()["otonom"])  # bakılmıyorsa gönderilmez


class Basili(unittest.TestCase):
    """isaretler/ sayfaları: numara, boy ve park işaretinin yerden yüksekliği (kamera ayarı 100 mm sayar)."""

    def test_sayfalar(self):
        b = isaret.Bulucu(isaret.VARSAYILAN)
        for no, ad, boy in [(2, "park-2", 100.0), *((n, f"levha-{n}", 160.0) for n in range(50, 54)), *((60 + i, f"oda-{i + 1}", 160.0) for i in range(12))]:
            s = (ISARETLER / f"{ad}.svg").read_text(encoding="utf-8")
            g = np.full((297 * 4, 210 * 4), 255, np.uint8)
            for q in re.findall(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', s):
                x, y, w, h = (round(float(v) * 4) for v in q)
                g[y:y + h, x:x + w] = 0
            k, n, _ = b.ara(g)
            self.assertEqual(n.ravel().tolist(), [no])
            self.assertAlmostEqual(float(np.linalg.norm(k[0][0][1] - k[0][0][0])) / 4, boy, delta=0.6)
            self.assertAlmostEqual(isaret.VARSAYILAN["isaretler"][str(no)]["olcu_m"] * 1000, boy)
            if no == 2:
                self.assertAlmostEqual(297 - float(k[0][0][:, 1].mean()) / 4, 100.0, delta=0.6)
            self.assertIn(b"/MediaBox [0 0 595.2756 841.8898]", (ISARETLER / f"{ad}.pdf").read_bytes())

if __name__ == "__main__":
    unittest.main()
