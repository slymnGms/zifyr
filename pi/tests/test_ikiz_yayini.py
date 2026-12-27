# -*- coding: utf-8 -*-
"""Canlı ikizin araçtaki ucu (izle.py → /ws/ikiz) ve bilgisayardaki dinleyicisi (canli_ikiz.py) birlikte. aiohttp ister.
Çalıştır:  python3 -m unittest tests.test_ikiz_yayini"""
import asyncio
import json
import sys
import unittest
from pathlib import Path

import aiohttp

from tests import test_misafir_web as taban

SIM = Path(__file__).resolve().parents[2] / "simulasyon"
if not SIM.is_dir():                                          # açık kopyada masa simülasyonu yok
    raise unittest.SkipTest("simulasyon/ yok")
sys.path.append(str(SIM))
import ayarla  # noqa: E402
import canli_ikiz as ci  # noqa: E402


class Web(taban.Web):
    pass


for _ad in [a for a in dir(taban.Web) if a.startswith("test_")]:
    setattr(Web, _ad, None)


class IkizYayini(Web):
    async def davet(self):
        kod, d = await self.post(await self.sahip(), "/api/izle/davet", {})
        self.assertEqual(kod, 200)
        return d["davet"]["baglanti"]

    async def test_ikiz_davetle_baglanir_ve_yalniz_okur(self):
        i, dur = ci.Izleyen(ayarla.eski_degerler("duz", etkin=False)), asyncio.Event()
        kok, a = ci.davet_coz(await self.davet())
        g = asyncio.ensure_future(ci.bagla(self.kok, a, i, dur))
        await self.bekle(i.taze, 5)
        o = i.web()
        self.assertEqual((o["baglanti"], o["uyari"]), ("canli", None))
        self.assertIsNone(self.y.surucu)
        dur.set()
        g.cancel()
        with self.assertRaises(ci.Davet):                    # davet tek kullanımlıktır
            await ci.bagla(self.kok, a, ci.Izleyen(i.p), asyncio.Event())

    async def test_giden_veri_sinirli_gelen_okunmaz(self):
        s = await self.sahip()
        self.p.set_lock(True)
        async with s.ws_connect(self.kok.replace("http", "ws", 1) + "/ws/ikiz", headers={"Origin": self.kok}) as ws:
            selam, d = json.loads((await ws.receive()).data), json.loads((await ws.receive()).data)
            self.assertEqual((selam["type"], set(d)), ("selam", {"type", "t", "v", "donme", "gaz", "direksiyon", "kilitli"}))      # yer, görüntü, kayıt yok
            for x in ({"type": "drive", "t": 1, "s": 1}, {"type": "lock", "on": False}, {"type": "power", "on": True}):
                await ws.send_json(x)
            await asyncio.sleep(0.2)
            self.assertEqual((self.p.locked, self.p.inp["t"]), (True, 0.0))

    async def test_yabanci_giremez(self):
        with self.assertRaises(aiohttp.WSServerHandshakeError) as h:
            await self.telefon().ws_connect(self.kok.replace("http", "ws", 1) + "/ws/ikiz", headers={"Origin": self.kok})
        self.assertIn(h.exception.status, (401, 403))


if __name__ == "__main__":
    unittest.main()
