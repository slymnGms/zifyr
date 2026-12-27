# -*- coding: utf-8 -*-
"""Araç kurulumu (kurulum.py, kurulum_web.py; araclar/README.md): profil denetimi, sürüş kilidi, basılı tutma, durma sınamaları, uçlar.
Hepsi benzetimdir. Çalıştır:  python3 -m unittest tests.test_kurulum"""
import argparse
import asyncio
import contextlib
import copy
import io
import json
import logging
import os
import types
import unittest
from pathlib import Path
from unittest import mock

from tests.ortak import PI, zifyr
from tests.test_arac_profili import Klasor, Surus, oku

import arac
import kurulum as K
import kurulum_web
import ozellik
from bakim import Hata

bm = zifyr()
OTURUM, MISAFIR = object(), object()
OLCU = {"aks": 25.7, "on": 8.8, "arka": 8.5, "genislik": 19.0, "teker": 6.5}


def girdi(sinif="A", parca=None, **k):
    g = {"ad": "Deneme", "sinif": sinif, "olcek": "1:10", "parca": {**K.BOS_PARCA, **(parca or {})}, "olcu": dict(OLCU), "birim": "cm"}
    return {**g, **k}


def tamam(cfg, benzetim=True):
    """Bütün sınamaları geçmiş kayıt."""
    return {a: {"tarih": "2026-12-24", "kez": K.KEZ.get(a, 1), "imza": K.imza(cfg, a), "benzetim": benzetim} for a in K.ADIMLAR}


class Girdi(unittest.TestCase):
    def test_sayi(self):
        for v, birim, x in (("25,7", "cm", 25.7), ("25.7", "cm", 25.7), (" 257 ", "mm", 25.7), ("257 mm", "cm", 25.7), ("25,7CM", "mm", 25.7), ("1.250", "mm", 125.0),
                            (19, "cm", 19.0), ("", "cm", None), ("abc", "cm", None), ("1,2,3", "cm", None), ("nan", "cm", None), (True, "cm", None), ([], "cm", None), ("1e400", "cm", None)):
            with self.subTest(v):
                self.assertEqual(K.sayi(v, birim), x)

    def test_olcu_sinirlari(self):
        self.assertEqual(K.olcu_oku(OLCU, "cm", True), OLCU)
        self.assertNotIn("teker", K.olcu_oku({**OLCU, "teker": ""}, "cm", False))
        with self.assertRaises(K.AlanHatasi) as e:
            K.olcu_oku({**OLCU, "aks": "257", "on": "", "teker": "-3"}, "cm", True)
        self.assertEqual(set(e.exception.alanlar), {"aks", "on", "teker"})
        self.assertIn("mm’yi seç", e.exception.alanlar["aks"])
        with self.assertRaises(K.AlanHatasi) as e:
            K.olcu_oku({**OLCU, "aks": "8", "teker": "9"}, "cm", True)
        self.assertEqual(set(e.exception.alanlar), {"teker"})
        for d, b in (([], "cm"), (OLCU, "inç"), (None, None)):
            with self.assertRaises(Hata):
                K.olcu_oku(d, b, True)

    def test_parca(self):
        self.assertEqual(K.parca_oku({"gps": True, "isik": True, "arka_kamera": True}, True), K.BOS_PARCA)      # desteklenmeyen yazılmaz
        self.assertEqual(K.parca_oku({"on": 2, "teker": True}, False), K.BOS_PARCA)                             # yalnız kamera: gerisi yok
        for d in ({"on": 3}, {"on": True}, {"arka": -1}, {"kamera": "evet"}, {"teker": True, "miknatis": 0}, {"pil": True, "mah": "çok"}):
            with self.subTest(d), self.assertRaises(Hata):
                K.parca_oku(d, True)
        self.assertEqual(K.parca_oku({"pil": True, "mah": "5.000"}, True)["mah"], 5000)

    def test_lambalar(self):
        p = K.parca_oku({"far": True, "sinyal": True}, True)
        self.assertEqual(K.profil(girdi(parca=p))["donanim"]["isik"], ["far", "sinyal"])
        self.assertEqual(K.profil(girdi())["donanim"]["isik"], [])                                             # seçilmediyse ışık yok
        self.assertEqual(K.profil(girdi(parca={k: v for k, v in p.items() if k not in K.LAMBA}))["donanim"]["isik"], [])      # eski kayıt
        self.assertEqual(K.parca_oku({"far": True}, False), K.BOS_PARCA)                                       # yalnız kamera: kart yok, lamba yok
        for d in ({"far": 1}, {"geri": "evet"}, {"far": True, "on": 1}, {"sinyal": True, "arka": 2}):          # sensör ve lamba aynı uçları ister
            with self.subTest(d), self.assertRaises(Hata):
                K.parca_oku(d, True)
        eski = {"isik_cikis": {"_not": "elle", "far": {"pin": 9}, "geri": {"pin": 21}}}
        self.assertEqual(K.profil(girdi(parca=p), eski)["isik_cikis"], {"_not": "elle", "far": {"pin": 9}})    # sökülen lambanın pini kalmaz
        self.assertNotIn("isik_cikis", K.profil(girdi(), eski))

    def test_ad(self):
        self.assertEqual(K.girdi_oku({"ad": "  Kırmızı  Kamyon ", "sinif": "A", "olcek": "1:10"})[0], "kirmizi-kamyon")
        for ad in ("", "!!!", "zifyr", "ZİFYR", "Örnek kamera", "../config", "a" * 41, None, 5):
            with self.subTest(ad):
                try:
                    kod, _ = K.girdi_oku({"ad": ad, "sinif": "A", "olcek": "1:10"})
                    self.assertRegex(kod, r"^[a-z0-9][a-z0-9-]*$")                    # yol dışına çıkamaz
                    self.assertFalse(kod == "zifyr" or kod.startswith("ornek-"))
                except K.AlanHatasi as h:
                    self.assertEqual(set(h.alanlar), {"ad"})


class Kapi(Surus):
    """Pilot + benzetilmiş kart, elle yürüyen saat."""

    for _ad in [a for a in dir(Surus) if a.startswith("test_")]:                      # üst sınıfın sınamaları burada yinelenmesin
        locals()[_ad] = None

    def yaz_profil(self, g=None, **k):
        p = {**K.profil(g or girdi()), **k}
        (self.d / "araclar" / "deneme.json").write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
        return p

    def ac(self, adimlar=None, g=None, **degis):
        self.yaz_profil(g)
        if adimlar:
            c = self.yukle("deneme")
            c.update({k: v for k, v in degis.items() if k in c})
            tam = tamam(c)
            degis["kurulum"] = {**c["kurulum"], "adimlar": {a: tam[a] for a in adimlar}}
        p = self.kur("deneme", **degis)
        self.k = p.kurulum
        self.yurut(5.0)
        if self.k.eksik():
            self.k.hazirla(p, OTURUM, "havada", self.saat.t)
        return p

    def bas(self, ad, yon=0):
        self.k.bas(self.p, OTURUM, {"ad": ad, "yon": yon}, self.saat.t)
        return self.k.is_["token"]

    def tut(self, token, sn, t=0.0):
        """Basılı tutan sayfa: 0,1 sn'de bir istek. t: aynı anda sürüş ekranından gelen gaz."""
        en, n = [0.0, 0.0], getattr(self, "n", 0)
        for _ in range(int(round(sn / 0.1))):
            n += 1
            self.k.bas(self.p, OTURUM, {"token": token, "n": n}, self.saat.t)
            x = self.yurut(0.1, t)
            en = [min(en[0], x[0]), max(en[1], x[1])]
        self.n = n
        return en

    def ret(self, f, *a, parca=""):
        with self.assertRaises(Hata) as e:
            f(*a)
        self.assertIn(parca, e.exception.metin)

    # ---- sürüş kilidi ----
    def test_kurulum_bitmeden_surulmez(self):
        p = self.ac()
        self.assertEqual(self.yurut(2.0, 1.0, 0.5, True), [0.0, 0.0])
        self.assertEqual(self.yurut(2.0, -1.0), [0.0, 0.0])
        self.assertEqual({t for t, _ in self.yazilan}, {0.0})
        self.assertEqual(p.engel, "araç kurulumu bitmedi")
        self.assertIn("Araç kurulumu bitmedi: Bakım ekranından sürdür", p.telemetry()["missing"])

    def test_bir_sinama_bile_eksikse_surulmez(self):
        for eksik in K.ADIMLAR:
            with self.subTest(eksik):
                p = self.ac([a for a in K.ADIMLAR if a != eksik])
                self.assertEqual(p.kurulum.eksik(), (eksik,))
                self.assertEqual(self.yurut(0.6, 1.0)[1], 0.0)

    def test_iki_kez_isteyen_bir_kezle_gecmez(self):
        p = self.ac(K.ADIMLAR)
        self.assertIsNone(p.engel)
        p.kurulum.adimlar["usb"]["kez"] = 1
        p.kurulum.surum += 1
        self.assertEqual(p.kurulum.eksik(), ("usb",))

    def test_bitince_tavan_yine_12(self):
        p = self.ac(K.ADIMLAR)
        self.assertIsNone(p.engel)
        for i in range(len(self.cfg["modes"])):
            p.set_mode(index=i)
            self.assertEqual(self.yurut(1.5, 1.0, 0, True)[1], 0.12)
            self.yurut(2.0)

    def test_ayar_degisince_kayit_duser(self):
        for ayar, deger, dusen in (("steer_center_us", 1520, {"orta", "sol", "sag"}), ("steer_left_us", 200, {"sol"}), ("steer_right_us", 200, {"sag"}),
                                   ("steer_invert", True, {"donus", "sol", "sag"}), ("esc_invert", True, {"yon", *K.DURMA}), ("esc_neutral_us", 1510, {"yon", *K.DURMA}),
                                   ("esc_range_us", 400, {"yon", *K.DURMA}), ("esc_ac", "kart", {"yon", *K.DURMA})):
            with self.subTest(ayar):
                p = self.ac(K.ADIMLAR)
                self.assertGreater(self.yurut(0.6, 1.0)[1], 0.0)
                self.cfg[ayar] = deger
                self.yurut(0.04)
                self.assertEqual(set(p.kurulum.eksik()), dusen)
                self.assertEqual((p.out_t, self.yurut(0.6, 1.0)[1]), (0.0, 0.0))
        p = self.ac(K.ADIMLAR)
        self.cfg["donanim"] = {**self.cfg["donanim"], "kartlar": ["M", "F"]}
        self.assertEqual(set(p.kurulum.eksik()), set(K.ADIMLAR))

    def test_benzetim_kaydi_gercek_araci_acmaz(self):
        self.yaz_profil()
        c = self.yukle("deneme")
        c["kurulum"]["adimlar"] = tamam(c, True)
        self.assertEqual(K.olustur(c, True).eksik(), ())
        self.assertEqual(K.olustur(c, False).eksik(), K.ADIMLAR)
        c["kurulum"]["adimlar"] = tamam(c, False)
        self.assertEqual(K.olustur(c, False).eksik(), ())

    def test_bozuk_bolum_acik_sayilmaz(self):
        self.yaz_profil()
        for k in (None, True, [], {"adim": "sinama"}, {"adim": "sinama", "adimlar": {a: True for a in K.ADIMLAR}}, {"adim": "parca", "adimlar": {}}):
            c = self.yukle("deneme")
            c["kurulum"] = k
            self.assertTrue(K.olustur(c, True).eksik(), k)

    def test_zifyr_ve_eski_profil_degismez(self):
        for ad in ("zifyr", "ornek-kamera"):
            p = self.kur(ad)
            self.assertIsNone(p.kurulum, ad)
            self.yurut(5.0)
            self.assertNotEqual(p.engel, "araç kurulumu bitmedi")
        self.assertGreater(self.yurut(1.0, 1.0)[1], 0.1)
        self.assertIsNone(K.olustur({"arac": "zifyr", "kurulum": {}}, True))

    def test_yalniz_kamera(self):
        p = self.kur("deneme") if self.yaz_profil(girdi("B")) else None
        self.assertEqual((p.kurulum.eksik(), p.engel_nedeni(self.saat.t)), ((), "bu araçta sürüş yok"))
        self.ret(p.kurulum.bas, p, OTURUM, {"ad": "yon"}, self.saat.t)

    # ---- basılı tut ----
    def test_gaz_tavani_ve_duz_direksiyon(self):
        self.ac(K.ADIMLAR[:4])
        tok = self.bas("yon")
        self.yazilan.clear()
        en = self.tut(tok, 3.0, 1.0)                                                 # sürüş ekranı tam gaz bassa da
        self.assertEqual(en, [0.0, 0.12])
        self.assertEqual({s for _, s in self.yazilan}, {0.0})
        self.assertLessEqual(K.GAZ, 0.15)
        self.ac(K.ADIMLAR[:4], ilk_deneme={"ileri": 0.06})                            # ilk deneme tavanı daha düşükse o geçerli
        self.assertAlmostEqual(self.tut(self.bas("yon"), 2.0)[1], 0.06)

    def test_havada_onayi_olmadan_donmez(self):
        p = self.ac(K.ADIMLAR[:4])
        self.k.hazirla(p, OTURUM, "indi", self.saat.t)
        self.ret(self.bas, "yon", parca="havada")
        self.k.hazirla(p, OTURUM, "havada", self.saat.t)
        self.ret(self.k.bas, p, MISAFIR, {"ad": "yon"}, self.saat.t, parca="havada")     # onay başka telefona geçmez
        self.saat.t += K.HAVADA_S + 1
        self.ret(self.bas, "yon", parca="havada")

    def test_birakinca_notr(self):
        self.ac(K.ADIMLAR[:4])
        tok = self.bas("yon")
        self.assertGreater(self.tut(tok, 1.5)[1], 0.1)
        self.k.birak("baska", self.saat.t)
        self.assertIsNotNone(self.k.is_)
        self.k.birak(tok, self.saat.t)
        self.yurut(0.02)
        self.assertEqual(self.p.out_t, 0.0)
        self.k.bas(self.p, OTURUM, {"token": tok, "n": 9999}, self.saat.t)            # geç gelen istek yeniden döndürmez
        self.assertEqual(self.yurut(1.0), [0.0, 0.0])

    def test_istek_kesilince_notr(self):
        self.ac(K.ADIMLAR[:4])
        self.tut(self.bas("yon"), 1.5)
        self.yurut(K.SUS_S + 0.06)
        self.assertEqual((self.p.out_t, self.k.is_, self.k.son["neden"]), (0.0, None, "sessiz"))

    def test_eski_sirali_istek_canli_tutmaz(self):
        self.ac(K.ADIMLAR[:4])
        tok = self.bas("yon")
        self.tut(tok, 1.0)
        for _ in range(8):
            self.k.bas(self.p, OTURUM, {"token": tok, "n": 1}, self.saat.t)
            self.k.bas(self.p, MISAFIR, {"token": tok, "n": 99999}, self.saat.t)
            self.yurut(0.1)
        self.assertEqual((self.p.out_t, self.k.is_), (0.0, None))

    def test_sure_dolunca_notr(self):
        self.ac(K.ADIMLAR[:4])
        self.tut(self.bas("yon"), K.SURE_S["yon"] + 0.5)
        self.assertEqual((self.p.out_t, self.k.is_), (0.0, None))

    def test_stop_ve_kapatma_keser(self):
        for kes, neden in ((lambda p: p.set_lock(True), "stop"), (lambda p: p.set_power(False), "engel"), (lambda p: p.zones.bus.zones.clear(), "kart")):
            with self.subTest(neden):
                p = self.ac(K.ADIMLAR[:4])
                self.tut(self.bas("yon"), 1.5)
                self.assertGreater(p.out_t, 0.1)
                kes(p)
                self.yurut(0.02)
                if neden != "kart":
                    self.assertEqual(p.out_t, 0.0)
                self.tut(self.k.is_["token"], 1.5) if self.k.is_ else None
                self.assertEqual((p.out_t, self.k.is_, self.k.son["neden"]), (0.0, None, neden))
                self.ret(self.bas, "yon")

    def test_kart_yokken_baslamaz(self):
        p = self.ac(K.ADIMLAR[:4])
        p.zones.bus.zones.clear()
        self.yurut(1.5)
        self.ret(self.bas, "yon", parca="Ana kart bağlı değil")
        p.zones = None
        self.ret(self.bas, "yon")

    def test_bakim_modu_askida_birakmaz(self):
        p = self.ac(K.ADIMLAR[:4])
        self.tut(self.bas("yon"), 1.5)
        p.service = True
        self.yurut(0.04)
        self.assertEqual((p.out_t, self.k.is_, self.k.son["neden"]), (0.0, None, "engel"))

    def test_sira_atlanmaz(self):
        self.ac()
        for ad in K.ADIMLAR[1:]:
            self.ret(self.bas, ad, parca="sıradaki")
        self.ret(self.bas, "uydurma")
        self.ret(self.k.cevap, {"ad": "yon", "cevap": "ileri", "token": "x"}, self.saat.t)
        self.ret(self.k.cevap, {"ad": "orta", "cevap": "tamam"}, self.saat.t, parca="basılı tutup")      # gösterilmeden onaylanmaz

    # ---- direksiyon ----
    def test_direksiyon(self):
        self.ac()
        kayit = {}
        self.k.kaydet = kayit.update
        tok = self.bas("orta", 1)
        self.tut(tok, 1.0)
        self.assertEqual({t for t, _ in self.yazilan}, {0.0})
        self.assertGreater(self.cfg["steer_center_us"], 1520)
        self.k.birak(tok, self.saat.t)
        self.k.cevap({"ad": "orta", "cevap": "tamam"}, self.saat.t)
        self.assertEqual(kayit, {"direksiyon.orta": self.cfg["steer_center_us"]})
        tok = self.bas("donus")
        self.tut(tok, 0.6)
        self.assertLess(self.p.out_s, 0)
        self.k.birak(tok, self.saat.t)
        self.k.cevap({"ad": "donus", "cevap": "saga", "token": tok}, self.saat.t)
        self.assertTrue(self.cfg["steer_invert"])
        self.assertEqual(self.k.eksik()[0], "donus")                                 # çevirmek geçmek değildir, yeniden denenir
        tok = self.bas("donus")
        self.tut(tok, 0.6)
        self.k.birak(tok, self.saat.t)
        self.k.cevap({"ad": "donus", "cevap": "sola", "token": tok}, self.saat.t)
        tok = self.bas("sol", 1)
        self.tut(tok, 14.0)
        self.assertEqual(self.cfg["steer_left_us"], 400)                              # uç sınırı

    def test_yon(self):
        self.ac(K.ADIMLAR[:4])

        def dene(c):
            tok = self.bas("yon")
            self.tut(tok, 1.5)
            self.k.birak(tok, self.saat.t)
            self.k.cevap({"ad": "yon", "cevap": c, "token": tok}, self.saat.t)
        dene("geri")
        self.assertEqual((self.cfg["esc_invert"], self.k.eksik()[0]), (False, "yon"))
        dene("cevir")
        self.assertEqual((self.cfg["esc_invert"], self.k.eksik()[0]), (True, "yon"))
        dene("ileri")
        self.assertEqual(self.k.eksik()[0], "stop")

    # ---- durma ----
    def olay(self, ad):
        tok = self.bas(ad)
        self.tut(tok, 1.6)
        if ad == "stop":
            self.p.set_lock(True)
            self.yurut(0.04)
        elif ad == "telefon":
            self.yurut(0.7)
        elif ad in ("rst", "usb"):
            z, sakla = self.p.zones.bus.zones, list(self.p.zones.bus.zones)
            z.clear()
            self.tut(tok, 1.5)
            z.extend(sakla)
        else:
            self.tut(tok, 1.0)
            self.k.birak(tok, self.saat.t)
            self.yurut(0.02)
        self.assertEqual(self.p.out_t, 0.0)
        return tok

    def test_butun_sinamalar(self):
        p = self.ac(K.ADIMLAR[:5])
        for ad in K.DURMA:
            for i in range(K.KEZ.get(ad, 1)):
                with self.subTest(ad, kez=i):
                    self.assertEqual(self.k.eksik()[0], ad)
                    tok = self.olay(ad)
                    self.assertEqual(self.k.bekleyen["ad"], ad)
                    self.k.cevap({"ad": ad, "cevap": "durdu", "token": tok}, self.saat.t)
                    p.set_lock(False)
                    self.yurut(4.0)
            x = self.k.adimlar[ad]
            self.assertEqual((x["sistem"], x["motor"], x["kez"], x["benzetim"]), (K.TETIK.get(ad, "gosterdi"), "onay", K.KEZ.get(ad, 1), True))
        self.assertEqual(self.k.eksik(), ())
        self.assertGreater(self.yurut(1.0, 1.0)[1], 0.1)

    def test_tetik_gorulmeden_onaylanamaz(self):
        p = self.ac(K.ADIMLAR[:5])
        tok = self.bas("stop")
        self.tut(tok, 2.0)
        self.k.birak(tok, self.saat.t)                                               # STOP'a basılmadı
        self.assertEqual((self.k.bekleyen, self.k.son["neden"]), (None, "birak"))
        self.ret(self.k.cevap, {"ad": "stop", "cevap": "durdu", "token": tok}, self.saat.t)
        tok = self.bas("stop")
        self.tut(tok, 0.3)                                                           # tekerler dönmeden basıldı
        p.set_lock(True)
        self.yurut(0.04)
        self.assertEqual((self.k.bekleyen, self.k.son["neden"]), (None, "kisa"))

    def test_motor_durmadiysa_gecmez(self):
        self.ac(K.ADIMLAR[:5])
        tok = self.olay("stop")
        self.ret(self.k.cevap, {"ad": "stop", "cevap": "tamam", "token": tok}, self.saat.t)
        self.k.cevap({"ad": "stop", "cevap": "donuyor", "token": tok}, self.saat.t)
        self.assertTrue(self.k.adimlar["stop"]["olmadi"])
        self.assertEqual(self.k.eksik()[0], "stop")

    def test_olculen_durma(self):
        """Gerçek teker sensörü: motorun durduğunu kullanıcı değil sistem söyler. Benzetimin hızı ölçüm sayılmaz."""
        p = self.ac(K.ADIMLAR[:5], girdi(parca={"teker": True}))
        self.assertIsNone(self.k._hiz(p))
        hiz = [0.0]
        with mock.patch.object(self.k, "_hiz", lambda p: hiz[0]):
            tok = self.bas("stop")
            hiz[0] = 0.5
            self.tut(tok, 1.6)
            p.set_lock(True)
            self.yurut(0.1)
            self.assertEqual(self.k.eksik()[0], "stop")                              # daha dönüyor
            hiz[0] = 0.0
            self.yurut(0.1)
        self.assertEqual((self.k.adimlar["stop"]["motor"], self.k.eksik()[0]), ("olculdu", "telefon"))

    def test_yazilamayan_sonuc_sayilmaz(self):
        self.ac(K.ADIMLAR[:5])
        self.k.yaz = mock.Mock(side_effect=OSError)
        tok = self.olay("stop")
        with self.assertLogs("zifyr", logging.ERROR) if not logging.root.manager.disable else contextlib.nullcontext():
            self.ret(self.k.cevap, {"ad": "stop", "cevap": "durdu", "token": tok}, self.saat.t, parca="kaydedilemedi")
        self.assertEqual(self.k.eksik()[0], "stop")


class Web(Klasor):
    """Asıl sunucu, geçici config.json ve araclar/."""

    def setUp(self):
        super().setUp()
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        yama = mock.patch.dict(os.environ, {"ZIFYR_VERI": str(self.d / "veri")})
        yama.start()
        self.addCleanup(yama.stop)
        os.environ.pop("INVOCATION_ID", None)

    def kos(self, f, yerel=True, arac=None):
        from aiohttp.test_utils import TestClient, TestServer

        async def git():
            if arac:
                self.config(arac=arac)
            cfg = self.yukle()
            cfg["bakim"] = {**copy.deepcopy(cfg["bakim"]), "dizin": str(self.d / "bakim")}
            cfg["leds"]["user_file"], cfg["kayit"]["acik"] = str(self.d / "yok.json"), False
            args = argparse.Namespace(sim=True, no_camera=True, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x480", fps=24, flip=False,
                                      yetkisiz=yerel, yetki_dosyasi=self.d / "yetki.json", config=str(self.cfg_yol), port=8080)
            app = bm.build_app(args, cfg)
            srv = TestServer(app)
            await srv.start_server()
            async with TestClient(srv, headers={"Origin": str(srv.make_url("")).rstrip("/")}) as c:
                await f(c, app)
        with contextlib.redirect_stderr(io.StringIO()):
            asyncio.run(git())

    async def yolla(self, c, yol, kod=200, **d):
        y = await c.post("/api/kurulum/" + yol, json=d)
        v = await y.json()
        self.assertEqual(y.status, kod, v)
        return v

    async def tanit(self, c, ad="Kırmızı Kamyon", sinif="A"):
        i = (await self.yolla(c, "arac", ad=ad, sinif=sinif, olcek="1:10"))["id"]
        await self.yolla(c, "parca", arac=i, parca={})
        await self.yolla(c, "olcu", arac=i, birim="cm", olcu={**OLCU, "aks": "25,7"})
        return i

    def test_yeni_arac_ve_secim(self):
        zifyr = (self.d / "araclar" / "zifyr.json").read_bytes()
        config = self.cfg_yol.read_text(encoding="utf-8")

        async def f(c, app):
            self.assertEqual((await c.get("/kurulum")).status, 200)
            i = await self.tanit(c)
            self.assertEqual(i, "kirmizi-kamyon")
            await self.yolla(c, "arac", 400, ad="kirmizi kamyon", sinif="B", olcek="1:8")     # üzerine yazmaz
            for ad in ("Zifyr", "Örnek göz"):
                await self.yolla(c, "arac", 400, ad=ad, sinif="A", olcek="1:10")
            for a in ("zifyr", "ornek-kamera", "../config", 3):
                await self.yolla(c, "arac", 404, arac=a, ad="Başka", sinif="A", olcek="1:10")
                await self.yolla(c, "parca", 404, arac=a, parca={})
                await self.yolla(c, "olcu", 404, arac=a, birim="cm", olcu=OLCU)
            d = await self.yolla(c, "gec", arac=i)
            self.assertFalse(d["yeniden"])                                            # elle başlatılmış: sayfa söyler
            self.assertEqual((d["secili"], d["arac"]), (i, "zifyr"))
        self.kos(f)
        self.assertEqual((self.d / "araclar" / "zifyr.json").read_bytes(), zifyr)
        yeni = self.cfg_yol.read_text(encoding="utf-8")
        self.assertEqual({**json.loads(config), "arac": "kirmizi-kamyon"}, json.loads(yeni))
        self.assertLessEqual(sum(a not in config.split("\n") for a in yeni.split("\n")), 1)      # yalnız o satır
        c = self.yukle()
        self.assertEqual((c["arac"], c["geometry"]["wheelbase_m"], c["donanim"]["kartlar"]), ("kirmizi-kamyon", 0.257, ["M"]))

    def test_ayni_anda_iki_istek(self):
        yol = self.d / "araclar" / "bir.json"
        kurulum_web.yeni_dosya(yol, {"a": 1})
        with self.assertRaises(FileExistsError):
            kurulum_web.yeni_dosya(yol, {"a": 2})
        self.assertEqual(oku(yol), {"a": 1})
        self.assertEqual([p.name for p in yol.parent.iterdir() if p.name.startswith(".")], [])

    def test_taslaga_gecilmez_yarim_surer(self):
        async def ilk(c, app):
            i = (await self.yolla(c, "arac", ad="Yarım", sinif="A", olcek="1:10"))["id"]
            await self.yolla(c, "olcu", 409, arac=i, birim="cm", olcu=OLCU)
            await self.yolla(c, "parca", arac=i, parca={"teker": True, "miknatis": 4})
            await self.yolla(c, "gec", 409, arac=i)
        self.kos(ilk)

        async def sonra(c, app):                                                     # sunucu yeniden açıldı
            a = next(x for x in (await (await c.get("/api/kurulum")).json())["araclar"] if x["id"] == "yarim")
            self.assertEqual((a["durum"], a["adim"], a["girdi"]["parca"]["teker"]), ("taslak", "olcu", True))
        self.kos(sonra)

    def test_kayit_yeniden_acilinca_durur(self):
        self.kos(lambda c, app: self.tanit(c))

        async def ilk(c, app):
            p, k = app["pilot"], app["pilot"].kurulum
            for _ in range(80):
                await asyncio.sleep(0.05)
                if (await self.yolla(c, "hazir", ne="havada"))["sinama"]["engel"] is None:
                    break
            tok = (await self.yolla(c, "bas", ad="orta", yon=0))["sinama"]["aktif"]
            await asyncio.sleep(0.1)
            await self.yolla(c, "birak", token=tok)
            d = await self.yolla(c, "cevap", ad="orta", cevap="tamam")
            self.assertEqual((d["sinama"]["siradaki"], k.is_, p.out_t), ("donus", None, 0.0))
        self.kos(ilk, arac="kirmizi-kamyon")

        async def sonra(c, app):
            self.assertEqual((await (await c.get("/api/kurulum")).json())["sinama"]["siradaki"], "donus")
            await self.yolla(c, "sifirla")
            self.assertEqual((await (await c.get("/api/kurulum")).json())["sinama"]["siradaki"], "orta")
        self.kos(sonra, arac="kirmizi-kamyon")

    def test_kayit_istekle_yazilamaz(self):
        """Hiçbir uç "tamam" kabul etmez: gelen fazladan alan profile girmez."""
        dolu = {"adim": "sinama", "adimlar": {a: {"kez": 9} for a in K.ADIMLAR}}

        async def f(c, app):
            i = (await self.yolla(c, "arac", ad="Kaçak", sinif="A", olcek="1:10", kurulum=dolu, adimlar=dolu["adimlar"]))["id"]
            await self.yolla(c, "parca", arac=i, parca={"kurulum": dolu, "adimlar": dolu}, kurulum=dolu)
            await self.yolla(c, "olcu", arac=i, birim="cm", olcu={**OLCU, "kurulum": dolu}, kurulum=dolu)
        self.kos(f)
        d = oku(self.d / "araclar" / "kacak.json")
        self.assertEqual(d["kurulum"]["adimlar"], {})
        self.assertNotIn("9", json.dumps(d["kurulum"]["girdi"]["parca"]))

        async def g(c, app):
            k = app["pilot"].kurulum
            for a in K.ADIMLAR:
                for cv in ("tamam", "durdu", "ileri", "sola", True):
                    await c.post("/api/kurulum/cevap", json={"ad": a, "cevap": cv, "token": None, "tamam": True, "kez": 9})
            async with c.ws_connect("/ws") as ws:
                for m in ({"type": "kurulum", "adimlar": dolu["adimlar"]}, {"type": "drive", "t": 1, "s": 0, "boost": True}, {"type": "arac", "kurulum": dolu}):
                    await ws.send_json(m)
                await asyncio.sleep(0.4)
            self.assertEqual((k.adimlar, k.eksik(), app["pilot"].out_t), ({}, K.ADIMLAR, 0.0))
        self.kos(g, arac="kacak")

    def test_misafir_giremez(self):
        """Eşleşmemiş telefon ve sahip olmayan oturum."""
        async def f(c, app):
            uclar = [r.resource.canonical for r in app.router.routes() if r.method == "POST" and r.resource.canonical.startswith("/api/kurulum/")]
            self.assertGreaterEqual(len(uclar), 11)
            for yol in uclar:
                self.assertIn((await c.post(yol, json={"ad": "yon"})).status, (401, 403), yol)
            self.assertIn((await c.get("/api/kurulum")).status, (401, 403))
            self.assertIn((await c.get("/kurulum", allow_redirects=False)).status, (302, 401, 403))
        self.kos(f, yerel=False)

        async def g(c, app):                                                         # uçların kendi denetimi, kapıdan bağımsız
            with mock.patch.object(kurulum_web, "sahip_mi", lambda r: False):
                for yol in ("arac", "bas", "cevap", "hazir", "gec", "sifirla"):
                    self.assertEqual((await c.post("/api/kurulum/" + yol, json={"ad": "yon"})).status, 403)
                self.assertEqual(((await c.get("/api/kurulum")).status, (await c.get("/kurulum")).status), (403, 403))
        self.kos(g)

    def test_istek_bicimi(self):
        async def f(c, app):
            self.assertEqual((await c.post("/api/kurulum/arac", data="ad=x")).status, 403)
            self.assertEqual((await c.post("/api/kurulum/arac", json={"ad": "x"}, headers={"Origin": "http://kotu.example"})).status, 403)
            self.assertEqual((await c.post("/api/kurulum/arac", json={"ad": "x" * 9000})).status, 413)
            self.assertEqual((await c.post("/api/kurulum/arac", data="[1]", headers={"Content-Type": "application/json"})).status, 400)
            await self.yolla(c, "bas", 409, ad="yon")                                 # Zifyr'de yapılacak sınama yok
        self.kos(f)

    def test_calisan_aracin_dosyasi_degisince_yeniden_acilir(self):
        self.kos(lambda c, app: self.tanit(c))

        async def f(c, app):
            i = "kirmizi-kamyon"
            self.assertFalse((await (await c.get("/api/kurulum")).json())["degisti"])
            d = await self.yolla(c, "olcu", arac=i, birim="cm", olcu={**OLCU, "aks": "30"})
            self.assertTrue(d["degisti"])
            with mock.patch.dict(os.environ, {"INVOCATION_ID": "x"}), mock.patch.object(kurulum_web.Web, "_yeniden") as y:
                for _ in range(2):
                    d = await self.yolla(c, "gec", arac=i)
                    self.assertTrue(d["yeniden"] and d["bekliyor"])
                await asyncio.sleep(0.8)
                y.assert_called_once()                                               # iki basışta bir kez
        self.kos(f, arac="kirmizi-kamyon")

    def test_gecis_engelleri(self):
        async def f(c, app):
            i = await self.tanit(c)
            app["pilot"].v = 1.0
            await self.yolla(c, "gec", 409, arac=i)
            app["pilot"].v = 0.0
            self.config(steer_center_us=1500)                                        # config.json'da Zifyr'e ait satır
            self.assertIn("steer_center_us", (await self.yolla(c, "gec", 409, arac=i))["metin"])
        self.kos(f)

    def test_yalniz_kamera(self):
        self.kos(lambda c, app: self.tanit(c, "Göz", "B"))

        async def f(c, app):
            d = await (await c.get("/api/kurulum")).json()
            self.assertEqual((d["sinama"]["bitti"], d["sonuc"]["surus"], d["sonuc"]["kamera"]), (True, False, True))
            await self.yolla(c, "bas", 409, ad="yon")
        self.kos(f, arac="goz")

    def test_onizleme_ozellik_listesiyle_ayni(self):
        async def f(c, app):
            i = await self.tanit(c)
            once = (self.d / "araclar" / f"{i}.json").read_bytes()
            d = await self.yolla(c, "onizle", arac=i, parca={"on": 1, "teker": True})
            self.assertTrue(d["ozellik"]["otomatik_fren"]["acik"])
            self.assertEqual((self.d / "araclar" / f"{i}.json").read_bytes(), once)
            await self.yolla(c, "parca", arac=i, parca={"on": 1, "teker": True})
            self.assertEqual(ozellik.ozellikler(self.yukle(i)), d["ozellik"])
        self.kos(f)


del Klasor, Surus                                                                    # sınamaları kendi dosyasında çalışır

if __name__ == "__main__":
    unittest.main()
