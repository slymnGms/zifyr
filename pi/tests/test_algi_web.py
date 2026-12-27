# -*- coding: utf-8 -*-
"""Nöbet ve kirli kamera uçları: yalnız sahip, X-Zifyr başlığı, telemetri. Sunucu benzetimle açılır."""
import argparse
import asyncio
import logging
import tempfile
import unittest
from pathlib import Path

from tests.ortak import ayar

try:
    import aiohttp
    from aiohttp.test_utils import TestServer
except ImportError:
    aiohttp = None
import misafir as ms  # noqa: E402


@unittest.skipUnless(aiohttp, "aiohttp yok")
class Web(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        logging.disable(logging.CRITICAL)
        self.k = tempfile.TemporaryDirectory()
        self.istek, ms.ISTEK = ms.ISTEK, Path(self.k.name) / "eslestir.json"
        self.bm, cfg = ayar(opsiyon=False)
        cfg["leds"]["transport"] = "esp32"
        args = argparse.Namespace(sim=True, no_camera=True, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x480", fps=24, flip=False,
                                  yetki_dosyasi=Path(self.k.name) / "yetki.json")
        self.app = self.bm.build_app(args, cfg)
        self.p = self.app["pilot"]
        self.p.nobet.depo = self.bm.nobet.Depo(Path(self.k.name) / "nobet", self.p.nobet.c)
        self.srv = TestServer(self.app)
        await self.srv.start_server()
        self.kok = f"http://{self.srv.host}:{self.srv.port}"
        self.s = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))

    async def asyncTearDown(self):
        await self.s.close()
        await self.srv.close()
        ms.ISTEK = self.istek
        self.k.cleanup()
        logging.disable(logging.NOTSET)

    async def iste(self, yontem, yol, **h):
        async with self.s.request(yontem, self.kok + yol, headers={"Origin": self.kok, "X-Zifyr": "1", **h}) as r:
            return r.status, (await r.json() if r.content_type == "application/json" else await r.read())

    async def giris(self):
        self.app["kapi"].y.kod_ac("123456")
        async with self.s.post(self.kok + "/api/esles", json={"kod": "123456"}, headers={"Origin": self.kok}) as r:
            self.assertEqual(r.status, 200)

    async def test_girissiz_kapali(self):
        for y, u in (("GET", "/nobet/liste"), ("POST", "/nobet/ac"), ("POST", "/nobet/kapat"), ("POST", "/nobet/sil"), ("GET", "/nobet/1/on-1.jpg"), ("POST", "/kamera/on/silindi")):
            self.assertEqual((await self.iste(y, u))[0], 401, u)

    async def test_ac_kapat_liste_foto_sil(self):
        await self.giris()
        self.assertEqual((await self.iste("POST", "/nobet/ac", **{"X-Zifyr": "0"}))[0], 403)
        for _ in range(100):                                 # benzetim sensörü ilk ölçümünü sürüş döngüsünde verir
            if self.p.esp.fresh:
                break
            await asyncio.sleep(0.02)
        self.assertTrue(self.p.esp.fresh)
        self.p.v = 1.0
        self.p.battery.state, self.p.battery.pct = "ok", 90
        kod, d = await self.iste("POST", "/nobet/ac")
        self.assertEqual(kod, 409); self.assertEqual(d.decode(), "Önce aracı durdur")
        self.p.v = 0.0
        kod, d = await self.iste("POST", "/nobet/ac")
        self.assertEqual(kod, 200, d)
        self.assertEqual((kod, d["durum"]["acik"]), (200, True))
        self.assertTrue(self.p.telemetry()["nobet"]["acik"])
        self.assertFalse((await self.iste("POST", "/nobet/kapat"))[1]["durum"]["acik"])
        no = self.p.nobet.depo.yaz(None, "Araç sarsıldı", [("on-1.jpg", b"\xff\xd8x")])
        d = (await self.iste("GET", "/nobet/liste"))[1]
        self.assertEqual((d["olaylar"][0]["no"], d["durum"]["yeni"]), (no, 1))
        self.assertEqual(await self.iste("GET", f"/nobet/{no}/on-1.jpg"), (200, b"\xff\xd8x"))
        self.assertEqual((await self.iste("GET", f"/nobet/{no}/olay.json"))[0], 404)
        self.assertEqual((await self.iste("POST", f"/nobet/{no}/goruldu"))[1]["durum"]["yeni"], 0)
        self.assertEqual((await self.iste("POST", f"/nobet/{no}/sil"))[1]["olaylar"], [])
        self.assertEqual((await self.iste("POST", "/kamera/on/silindi"))[0], 404)      # kamera takılı değil


if __name__ == "__main__":
    unittest.main()
