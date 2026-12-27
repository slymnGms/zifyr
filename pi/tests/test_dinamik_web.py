# -*- coding: utf-8 -*-
"""Sürüş dinamiği web uçları (dinamik.py `/dinamik`): yetki, başka siteden istek, bozuk istek, ayarın araca işlemesi."""
import argparse
import asyncio
import copy
import os
import tempfile
import unittest
from unittest import mock

try:
    from aiohttp.test_utils import TestClient, TestServer
except ImportError:
    TestClient = None

from tests.ortak import zifyr
from yetki import Oturum

bm = zifyr()
Z = {"X-Zifyr": "1"}


@unittest.skipUnless(TestClient, "aiohttp yok")
class Web(unittest.TestCase):
    def calistir(self, is_):
        async def ana(dizin):
            cfg = copy.deepcopy(bm.DEFAULTS)
            cfg["leds"]["user_file"] = "/yok/yok.json"
            with mock.patch.dict(os.environ, {"ZIFYR_VERI": dizin}):
                app = bm.build_app(argparse.Namespace(sim=True, no_camera=True, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x480",
                                                      fps=24, flip=False, port=0, cert=None, key=None, yetkisiz=True), cfg)
                async with TestClient(TestServer(app)) as c:
                    Z["Origin"] = f"http://{c.server.host}:{c.server.port}"
                    await is_(c, app)
        with tempfile.TemporaryDirectory() as dizin:
            asyncio.run(ana(dizin))

    def test_yedi_parca_okunur_ayar_araca_isler(self):
        async def f(c, app):
            d = await (await c.get("/dinamik")).json()
            self.assertLessEqual({"viraj", "birakma", "butce", "denge", "slalom", "sarsinti", "enerji"}, set(d))
            r = await c.post("/dinamik/viraj/ayar", headers=Z, json={"seviye": "sakin"})
            d = await r.json()
            self.assertEqual((r.status, d["hata"], d["viraj"]["seviye"]), (200, None, "sakin"))
            self.assertEqual(app["pilot"].telemetry()["dinamik"]["viraj"]["seviye"], "sakin")
            d = await (await c.post("/dinamik/viraj/ayar", headers=Z, json={"seviye": "ucuyor"})).json()
            self.assertTrue(d["hata"])
            self.assertEqual(d["viraj"]["seviye"], "sakin")
        self.calistir(f)

    def test_baslik_yoksa_ve_istek_bozuksa_islemez(self):
        async def f(c, app):
            self.assertEqual((await c.post("/dinamik/viraj/ayar", headers={"Origin": Z["Origin"]}, json={"seviye": "sert"})).status, 403)
            self.assertEqual((await c.post("/dinamik/viraj/ayar", headers={**Z, "Origin": "http://kotu.example"}, json={"seviye": "sert"})).status, 403)
            for yol, veri in (("yok/ayar", b"{}"), ("viraj/ayar", b"[1]"), ("viraj/ayar", b"{bozuk"), ("viraj/uc", b"{}")):
                r = await c.post(f"/dinamik/{yol}", headers={**Z, "Content-Type": "application/json"}, data=veri)
                self.assertEqual(r.status, 400, (yol, veri))
            self.assertEqual((await (await c.get("/dinamik")).json())["viraj"]["seviye"], "kapali")
        self.calistir(f)

    def test_misafir_ve_girissiz_kullanamaz(self):
        async def f(c, app):
            k = app["kapi"]
            k.acik = Oturum("misafir", k.y.arac, tavan=0.15, sinir_ad="Garaj", kamera=False, bitis=k.y.saat() + 60)
            self.assertEqual((await c.get("/dinamik")).status, 403)
            self.assertEqual((await c.post("/dinamik/viraj/ayar", headers=Z, json={"seviye": "kapali"})).status, 403)
            k.acik = None
            self.assertEqual((await c.get("/dinamik")).status, 401)
        self.calistir(f)

    def test_kontrol_parcalari_ekrandan_yonetilir(self):
        """§ 8–14: karakter kaydı, Tut'un kısa yanıtı, kalkışın onayı ve yalnız kayıttan gelebilecek alanlar."""
        async def f(c, app):
            async def yolla(yol, **g):
                return await (await c.post(f"/dinamik/{yol}", headers=Z, json=g)).json()
            d = await (await c.get("/dinamik")).json()
            self.assertLessEqual({"gcember", "kaymapuani", "kalkis", "kayma", "kendi", "savrulma", "kit"}, set(d))
            d = await yolla("kendi/kaydet", ad="Sakin", hizlanma=40, direksiyon=60, savrulma=0, birakma=0)
            self.assertEqual((d["hata"], d["kendi"]["ad"]), (None, "Sakin"))
            self.assertEqual(await yolla("kalkis/tut"), {"hata": "Önce kalkışı hazırla"})
            self.assertEqual((await yolla("kalkis/hazirla"))["hata"], "Önce alanın boş olduğunu onayla")
            self.assertTrue((await yolla("kayma/ayar", abs=True))["hata"].startswith("Teker sensörü 4,7 cm"))
            for yol, g in (("kaymapuani/ayar", {"eniyi": 999999}), ("kalkis/ayar", {"zemin": "normal", "gecmis": [{"sn": 0.1, "zemin": "normal", "kaydi": False}]}),
                           ("kendi/ayar", {"liste": []}), ("kit/ayar", {"uygulanan": "hiz"})):
                self.assertEqual((await yolla(yol, **g))["hata"], "Ayar kabul edilmedi", yol)
            d = await (await c.get("/dinamik")).json()
            self.assertEqual((d["kaymapuani"]["eniyi"], d["kalkis"]["gecmis"], len(d["kendi"]["liste"])), (0, [], 1))
        self.calistir(f)

    def test_yumusak_hedef_yalniz_konukken_misafire_gider(self):
        async def f(c, app):
            q = app["pilot"].dinamik.parca["gcember"]
            self.assertIsNone(app["kapi"]._yumusak())
            q._konuk = True
            self.assertEqual(set(app["kapi"]._yumusak()), {"yol", "gerek", "puan", "durum"})
        self.calistir(f)


if __name__ == "__main__":
    unittest.main()
