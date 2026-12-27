# -*- coding: utf-8 -*-
"""Siri ve kestirmelerin kapısı (kisayol.py) ve ağda tanıtma (duyuru.py). Çalıştır:  python3 -m unittest tests.test_kisayol"""
import argparse
import logging
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import aiohttp
from aiohttp.test_utils import TestServer

from tests.ortak import ayar, zifyr

bm = zifyr()
import duyuru  # noqa: E402
import kisayol  # noqa: E402
import misafir as ms  # noqa: E402


class Kapi(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        logging.disable(logging.CRITICAL)
        self.k = tempfile.TemporaryDirectory()
        self.istek, ms.ISTEK = ms.ISTEK, Path(self.k.name) / "eslestir.json"
        _, cfg = ayar(opsiyon=False)
        cfg["leds"]["transport"] = "esp32"
        cfg["assist"]["enabled"] = False
        args = argparse.Namespace(sim=True, no_camera=True, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x480", fps=24, flip=False,
                                  yetki_dosyasi=Path(self.k.name) / "yetki.json")
        self.app = bm.build_app(args, cfg)
        self.srv = TestServer(self.app)
        await self.srv.start_server()
        self.p, self.y = self.app["pilot"], self.app["kapi"].y
        self.kok = f"http://{self.srv.host}:{self.srv.port}"
        self.s = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))

    async def asyncTearDown(self):
        await self.s.close()
        await self.srv.close()
        ms.ISTEK = self.istek
        self.k.cleanup()
        logging.disable(logging.NOTSET)

    async def post(self, d, yol="/api/kisayol", **h):
        async with self.s.post(self.kok + yol, json=d, headers={"Origin": self.kok, **h}) as r:
            return r.status, await r.json()

    async def sahip(self):
        self.y.kod_ac("123456")
        self.assertEqual((await self.post({"kod": "123456"}, "/api/esles"))[0], 200)

    async def test_girissiz_kapali(self):
        async with self.s.get(self.kok + "/api/kisayol") as r:
            self.assertIn(r.status, (401, 403))
        self.assertIn((await self.post({"is": "bul"}))[0], (401, 403))

    async def test_durum(self):
        await self.sahip()
        async with self.s.get(self.kok + "/api/kisayol") as r:
            d = await r.json()
        self.assertEqual(set(d), {"ad", "pil", "dk", "kademe", "sarjda", "acik", "kilitli", "nobet"})

    async def test_surus_ve_kilit_yok(self):
        """Listede olmayan iş reddedilir ve aracın durumu değişmez."""
        await self.sahip()
        self.p.set_lock(True)
        once = (self.p.locked, self.p.power.state)
        for is_ in ("baslat", "lock", "kilit", "power", "drive", "nobet_kapat", "kapat", "", None, ["nobet"], {"a": 1}):
            kod, d = await self.post({"is": is_, "on": False, "t": 1})
            self.assertEqual(kod, 400, is_)
        self.assertEqual((self.p.locked, self.p.power.state), once)
        self.assertEqual(set(kisayol.ISLER), {"nobet", "bul"})

    async def test_isler_kilidi_acmaz(self):
        await self.sahip()
        self.p.set_lock(True)
        kod, d = await self.post({"is": "bul"})
        self.assertEqual(kod, 200, d)
        with mock.patch.object(self.p.nobet, "engel", return_value=None):
            kod, d = await self.post({"is": "nobet"})
        self.assertEqual((kod, d["nobet"]), (200, True))
        self.assertTrue(self.p.locked)
        self.p.nobet.kapat(self.p)

    async def test_ret_nedeni_soylenir(self):
        await self.sahip()
        with mock.patch.object(self.p.nobet, "engel", return_value="Önce aracı durdur"):
            self.assertEqual(await self.post({"is": "nobet"}), (409, {"hata": "ret", "metin": "Önce aracı durdur"}))
        self.p.v = 1.0
        self.assertEqual((await self.post({"is": "bul"}))[1]["metin"], "Araç hareket ediyor")

    async def test_baska_siteden_istek(self):
        await self.sahip()
        self.assertIn((await self.post({"is": "bul"}, Origin="http://kotu.example"))[0], (400, 403))


class Surec:
    def __init__(self, k):
        self.k, self.olu = k, False

    def poll(self):
        return 0 if self.olu else None

    def terminate(self):
        self.olu = True

    def wait(self, _):
        return 0


class Duyuru(unittest.TestCase):
    def setUp(self):
        self.ad, self.ip, self.acilan = "Deniz", "192.168.1.20", []

        def ac(k):
            self.acilan.append(Surec(k))
            return self.acilan[-1]
        y = mock.patch.object(duyuru.shutil, "which", lambda x: "/usr/bin/" + x if x.startswith("avahi") else None)
        y.start()
        self.addCleanup(y.stop)
        self.d = duyuru.Duyuru(lambda: self.ad, 8080, lambda: self.ip, ac)

    def test_bir_kez_duyurur(self):
        for _ in range(3):
            self.d.bak()
        self.assertEqual([s.k for s in self.acilan], [["/usr/bin/avahi-publish-service", "Deniz", "_zifyr._tcp", "8080", "adres=192.168.1.20:8080"]])

    def test_ad_ya_da_adres_degisince_yeniler(self):
        self.d.bak()
        self.ad = "Kara"
        self.d.bak()
        self.ip = "10.0.0.5"
        self.d.bak()
        self.assertEqual([s.olu for s in self.acilan], [True, True, False])
        self.assertEqual(self.acilan[-1].k[1:], ["Kara", "_zifyr._tcp", "8080", "adres=10.0.0.5:8080"])

    def test_surec_olurse_yeniden(self):
        self.d.bak()
        self.acilan[0].olu = True
        self.d.bak()
        self.assertEqual(len(self.acilan), 2)

    def test_ag_yoksa_susar_ve_kapaninca_yeniden_acmaz(self):
        self.ip = None
        self.d.bak()
        self.assertEqual(self.acilan, [])
        self.ip = "192.168.1.20"
        self.d.bak()
        self.d.kapat()
        self.d.bak()
        self.assertEqual([s.olu for s in self.acilan], [True])

    def test_ad_secenek_sanilmaz(self):
        self.assertEqual(duyuru.komut("--help", "10.0.0.1", 80)[1], "Zifyr --help")

    def test_yalniz_yerel_adres(self):
        self.assertTrue(all(map(duyuru.yerel_mi, ("192.168.1.2", "10.1.2.3", "172.20.0.1", "169.254.3.4"))))
        self.assertFalse(any(map(duyuru.yerel_mi, ("8.8.8.8", "127.0.0.1", "fe80::1", "172.32.0.1", "", "a"))))

    def test_benzetimde_https_te_ve_kapatilinca_kurulmaz(self):
        a = lambda **k: argparse.Namespace(**{"sim": False, "cert": None, "port": 8080, **k})      # noqa: E731
        app = mock.MagicMock()
        cfg = {"kimlik": {"ad": "Zifyr"}}
        self.assertIsNone(duyuru.kur(app, cfg, a(sim=True)))
        self.assertIsNone(duyuru.kur(app, cfg, a(cert="x")))
        self.assertIsNone(duyuru.kur(app, {**cfg, "duyuru": {"acik": False}}, a()))
        self.assertIsNotNone(duyuru.kur(app, cfg, a()))


if __name__ == "__main__":
    unittest.main()
