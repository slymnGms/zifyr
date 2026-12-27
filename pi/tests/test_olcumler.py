# -*- coding: utf-8 -*-
"""Ölçümler araca bağlı: telemetri, döngüyü durdurmama ve yalnız sahibe açık web uçları. Sunucu benzetimle açılır.
Çalıştır:  python3 -m unittest tests.test_olcumler"""
import argparse
import asyncio
import gzip
import logging
import os
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from tests.ortak import ayar

try:
    import aiohttp
    from aiohttp.test_utils import TestServer
except ImportError:
    aiohttp = None
import misafir as ms  # noqa: E402
import olcum_kaydi as ok  # noqa: E402
import olcumler  # noqa: E402

ORNEK = Path(__file__).parent / "veri" / "olcum-ornek.jsonl.gz"


class Bagli(unittest.TestCase):
    def test_hata_surusu_durdurmaz(self):
        def patla(*a, **k):
            raise RuntimeError("deneme")
        k = types.SimpleNamespace(adim=patla, kapat=patla, durum=lambda: {})
        o = olcumler.Olcumler(k, types.SimpleNamespace(adim=patla, ozet=lambda: {}), types.SimpleNamespace(adim=patla, kapat=patla))
        p = types.SimpleNamespace(isaret=None, power=types.SimpleNamespace(state="on"))
        with self.assertLogs("zifyr", "ERROR") as g:
            for i in range(100):
                o.adim(i, p)
            o.kapat()
        self.assertEqual(len(g.records), 3)

    def test_tur_no(self):
        t = types.SimpleNamespace(acik=True, bas=None, turlar=[])
        p = types.SimpleNamespace(isaret=types.SimpleNamespace(tur=t))
        self.assertIsNone(olcumler.tur_no(p))
        t.bas = 5.0
        self.assertEqual(olcumler.tur_no(p), 1)
        t.turlar = [1000, 900]
        self.assertEqual(olcumler.tur_no(p), 3)
        t.acik = False
        self.assertIsNone(olcumler.tur_no(p))
        self.assertIsNone(olcumler.tur_no(types.SimpleNamespace(isaret=None)))

    def test_tablo(self):
        s = olcumler.tablo(ORNEK).decode("utf-8-sig").splitlines()
        self.assertEqual(s[0].split(";")[:2], ["saniye", "hiz_mps"])
        self.assertEqual(len(s) - 1, len(ok.oku(ORNEK)[1]))
        self.assertNotIn(".", s[5])


@unittest.skipUnless(aiohttp, "aiohttp yok")
class Web(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        logging.disable(logging.CRITICAL)
        self.k = tempfile.TemporaryDirectory()
        self.istek, ms.ISTEK = ms.ISTEK, Path(self.k.name) / "eslestir.json"
        self.yama = mock.patch.object(ok, "klasor", lambda sim: Path(self.k.name) / "olcum" / "kayit")
        self.yama.start()
        self.bm, cfg = ayar(opsiyon=False)
        cfg["leds"]["transport"] = "esp32"
        args = argparse.Namespace(sim=True, no_camera=True, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x480", fps=24, flip=False,
                                  config=str(Path(self.k.name) / "config.json"), yetki_dosyasi=Path(self.k.name) / "yetki.json")
        self.app = self.bm.build_app(args, cfg)
        self.p = self.app["pilot"]
        self.srv = TestServer(self.app)
        await self.srv.start_server()
        self.kok = f"http://{self.srv.host}:{self.srv.port}"
        self.s = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))

    async def asyncTearDown(self):
        await self.s.close()
        await self.srv.close()
        self.yama.stop()
        ms.ISTEK = self.istek
        self.k.cleanup()
        logging.disable(logging.NOTSET)

    async def iste(self, yontem, yol, govde=None, **h):
        async with self.s.request(yontem, self.kok + yol, json=govde, headers={"Origin": self.kok, "X-Zifyr": "1", **h}) as r:
            return r.status, (await r.json() if r.content_type == "application/json" else await r.read())

    async def giris(self):
        self.app["kapi"].y.kod_ac("123456")
        async with self.s.post(self.kok + "/api/esles", json={"kod": "123456"}, headers={"Origin": self.kok}) as r:
            self.assertEqual(r.status, 200)

    async def test_girissiz_ve_basliksiz_kapali(self):
        uclar = [("GET", f"/olcumler/{a}") for a in ("kayit", "zemin", "pil", "titresim", "kayit/x/indir")] + \
                [("POST", f"/olcumler/{a}") for a in ("kayit/sil", "kayit/ayar", "zemin/basla", "zemin/araca-yaz", "pil/sil", "titresim/yeni")]
        for y, u in uclar:
            self.assertEqual((await self.iste(y, u))[0], 401, u)
        await self.giris()
        for y, u in uclar[5:]:
            self.assertEqual((await self.iste(y, u, {}, **{"X-Zifyr": "0"}))[0], 403, u)

    async def test_misafire_kapali(self):
        y = self.app["kapi"].y
        with mock.patch.object(y, "gecerli", lambda o: True):
            for u in ("/olcumler/kayit", "/olcumler/zemin/basla", "/olcumler/pil", "/olcumler/titresim"):
                for m in ("GET", "POST"):
                    self.assertFalse(y.uc_izinli(types.SimpleNamespace(rol="misafir", kamera=True), m, u), u)

    async def test_kayitlar(self):
        await self.giris()
        d = (await self.iste("GET", "/olcumler/kayit"))[1]
        self.assertEqual((d["kayitlar"], d["acik"]), ([], True))
        kl = Path(self.k.name) / "olcum" / "kayit"
        kl.mkdir(parents=True, exist_ok=True)
        ad = ok.oku(ORNEK)[0]["kimlik"]
        for a in (ad, "000002" + ad[6:]):
            (kl / f"{a}.jsonl.gz").write_bytes(ORNEK.read_bytes())
        d = (await self.iste("GET", "/olcumler/kayit"))[1]
        self.assertEqual(len(d["kayitlar"]), 2, d)
        self.assertGreater(d["kota"], d["boy"])
        k, v = await self.iste("GET", f"/olcumler/kayit/{ad}/indir")
        self.assertEqual((k, v[:3]), (200, b"\xef\xbb\xbf"))
        k, v = await self.iste("GET", f"/olcumler/kayit/{ad}/indir?bicim=ham")
        self.assertIn(b"zifyr", gzip.decompress(v)[:200])
        for u in ("..%2f..%2fyetki", "yok"):
            self.assertEqual((await self.iste("GET", f"/olcumler/kayit/{u}/indir"))[0], 404, u)
        d = (await self.iste("POST", "/olcumler/kayit/sil", {"id": ad}))[1]
        self.assertEqual((d["silinen"], len(d["kayitlar"])), (1, 1))
        d = (await self.iste("POST", "/olcumler/kayit/sil", {"hepsi": True}))[1]
        self.assertEqual(d["kayitlar"], [])
        for g in ({}, {"hepsi": 1}, {"id": 5}, [1], "x"):
            self.assertEqual((await self.iste("POST", "/olcumler/kayit/sil", g))[0], 400, g)

    async def test_kayit_kapanir_ve_hatirlanir(self):
        await self.giris()
        self.assertFalse((await self.iste("POST", "/olcumler/kayit/ayar", {"acik": False}))[1]["acik"])
        self.assertFalse(self.p.telemetry()["olcumler"]["kayit"]["acik"])
        o = self.p.olcumler
        o.secim.bekle()
        self.assertEqual(o.secim.oku(), {"acik": False})
        self.assertEqual((await self.iste("POST", "/olcumler/kayit/ayar", {"acik": "evet"}))[0], 400)

    async def test_zemin(self):
        await self.giris()
        await asyncio.sleep(0.3)
        d = (await self.iste("GET", "/olcumler/zemin"))[1]
        self.assertTrue(d["kosul"])
        d = (await self.iste("POST", "/olcumler/zemin/basla", {"tur": "fren"}))[1]
        self.assertIn("onayla", d["hata"])
        self.assertIsNone(self.p.olcucu)
        self.assertEqual((await self.iste("POST", "/olcumler/zemin/iptal", {}))[0], 200)
        self.assertTrue((await self.iste("POST", "/olcumler/zemin/araca-yaz", {}))[1]["hata"])
        self.assertEqual((await self.iste("POST", "/olcumler/zemin/uydurma", {}))[0], 400)

    async def test_pil(self):
        await self.giris()
        d = (await self.iste("GET", "/olcumler/pil"))[1]
        self.assertEqual((d["direnc"], d["surus"], d["no"]), (None, 0, 1))
        self.assertTrue((await self.iste("POST", "/olcumler/pil/sec", {"no": 7}))[1]["hata"])
        self.assertIsNone((await self.iste("POST", "/olcumler/pil/yeni", {}))[1]["hata"])

    async def test_titresim(self):
        await self.giris()
        d = (await self.iste("GET", "/olcumler/titresim"))[1]
        self.assertEqual((d["surus"], d["uyari"]), (0, None))
        self.p.olcumler.mekanik.d["uyari"] = {"ad": "teker", "hiz": 5, "kat": 3.0, "guc": 0.02, "saat": None, "yeni": False}
        self.assertTrue(self.p.telemetry()["olcumler"]["titresim"])
        d = (await self.iste("POST", "/olcumler/titresim/kontrol", {}))[1]
        self.assertEqual((d["uyari"], d["hata"]), (None, None))
        self.assertIsNone((await self.iste("POST", "/olcumler/titresim/yeni", {}))[1]["hata"])
        self.assertEqual((await self.iste("POST", "/olcumler/titresim/uydurma", {}))[0], 400)

    async def test_telemetri_ve_kapanis(self):
        self.assertEqual(set(self.p.telemetry()["olcumler"]), {"kayit", "zemin", "titresim"})


if __name__ == "__main__":
    unittest.main()
