# -*- coding: utf-8 -*-
"""Gizlilik, sürüş videosu, kendiliğinden çekim ve çekim hareketi gerçek sunucuda: HTTP, websocket, yayın. Sunucu yapay kamerayla açılır.
Panelin saf işlevleri (static/surus-maske.js) node ile. Çalıştır:  python3 -m unittest tests.test_cekim2_web"""
import argparse
import asyncio
import json
import logging
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.ortak import ayar

try:
    import aiohttp
    from aiohttp.test_utils import TestServer
    import PIL  # noqa: F401
    import misafir as ms
    HAZIR = True
except ImportError:
    HAZIR = False

PI = Path(__file__).resolve().parent.parent


@unittest.skipUnless(HAZIR, "aiohttp ya da Pillow yok")
class Web(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        logging.disable(logging.CRITICAL)
        self.k = tempfile.TemporaryDirectory()
        self.d = Path(self.k.name)
        self.y = [mock.patch.object(ms, "ISTEK", self.d / "eslestir.json"), mock.patch.dict(os.environ, {"ZIFYR_VERI": str(self.d / "veri")})]
        for y in self.y:
            y.start()
        bm, cfg = ayar(opsiyon=False)
        args = argparse.Namespace(sim=True, sim_kamera=True, no_camera=False, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x480", fps=24, flip=False,
                                  yetki_dosyasi=self.d / "yetki.json")
        self.app = bm.build_app(args, cfg)
        self.p = self.app["pilot"]
        self.srv = TestServer(self.app)
        await self.srv.start_server()
        self.kok = f"http://{self.srv.host}:{self.srv.port}"
        self.s = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))

    async def asyncTearDown(self):
        await self.s.close()
        await self.srv.close()
        for y in self.y:
            y.stop()
        self.k.cleanup()
        logging.disable(logging.NOTSET)

    async def iste(self, yol, govde=None, baslik="1"):
        h = {"Origin": self.kok, "X-Zifyr": baslik}
        async with (self.s.get(self.kok + yol, headers=h) if govde is None else self.s.post(self.kok + yol, headers=h, json=govde)) as r:
            return r.status, (await r.json() if r.content_type == "application/json" else await r.read())

    async def giris(self):
        self.app["kapi"].y.kod_ac("123456")
        async with self.s.post(self.kok + "/api/esles", json={"kod": "123456"}, headers={"Origin": self.kok}) as r:
            self.assertEqual(r.status, 200)

    async def bekle(self, f, sn=8):
        for _ in range(int(sn / 0.05)):
            if x := f():
                return x
            await asyncio.sleep(0.05)
        self.fail("süre doldu")

    async def yayin(self, n=3):
        """Yayının ilk kareleri; perde inince aynı kare yinelenmeyebilir, o yüzden süre de sınırlı."""
        l = []
        async with self.s.get(self.kok + "/stream.mjpg") as r:
            async def oku():
                b = b""
                async for p in r.content.iter_any():
                    b += p
                    while (i := b.find(b"\xff\xd8")) >= 0 and (j := b.find(b"\xff\xd9", i)) >= 0:
                        l.append(b[i:j + 2])
                        b = b[j + 2:]
                    if len(l) >= n:
                        return
            try:
                await asyncio.wait_for(oku(), 2)
            except asyncio.TimeoutError:
                pass
        return l

    async def test_girissiz_ve_basliksiz_kapali(self):
        for y in ("/gizlilik", "/cekim/video", "/cekim/yakala", "/cekim/takip"):
            self.assertEqual((await self.iste(y, {"acik": True}))[0], 401, y)
        await self.giris()
        for y in ("/gizlilik", "/cekim/video"):
            self.assertEqual((await self.iste(y, {"acik": True}, baslik="0"))[0], 403, y)
        self.assertEqual((await self.iste("/gizlilik", {"acik": 1}))[0], 400)

    async def test_gizlilikte_kare_aga_ve_diske_cikmaz(self):
        import gizlilik
        await self.giris()
        canli = await self.yayin()
        self.assertTrue(canli)
        self.assertNotIn(gizlilik.YER_TUTUCU, canli)
        self.assertEqual((await self.iste("/cekim/video", {}))[0], 200)
        await self.bekle(lambda: self.p.cekim.ozet()["akici"].get("kare", 0) > 5)
        self.assertEqual(await self.iste("/gizlilik", {"acik": True}), (200, {"acik": True}))
        await self.bekle(lambda: not self.p.cekim.ozet()["akici"]["acik"] and not self.p.cekim.ozet()["bekleyen"] and self.p.telemetry().get("gizli") is True)
        await asyncio.sleep(0.3)
        once = {f: f.stat().st_size for f in self.d.rglob("*") if f.suffix in (".jpg", ".mjpg", ".mp4", ".avi")}
        k = await self.yayin()
        self.assertTrue(k)
        self.assertEqual(set(k), {gizlilik.YER_TUTUCU})
        self.assertEqual((await self.iste("/cekim/kare"))[0], 503)
        for y in ("video", "park", "yol", "an"):
            kod, d = await self.iste("/cekim/" + y, {"kamera": "on", "sn": 15, "ara": 2})
            self.assertTrue(kod != 200 or d.get("hata"), (y, kod, d))
        with self.assertRaises(OSError):
            self.p.konfor.foto.cek()
        await asyncio.sleep(0.3)
        self.assertEqual({f: f.stat().st_size for f in self.d.rglob("*") if f.suffix in (".jpg", ".mjpg", ".mp4", ".avi")}, once)
        await self.iste("/gizlilik", {"acik": False})
        self.assertTrue(await self.bekle(lambda: self.p.telemetry().get("gizli") is False))
        self.assertNotIn(gizlilik.YER_TUTUCU, (await self.yayin())[-1:])

    async def test_surus_videosu_ve_olcumu(self):
        await self.giris()
        await self.iste("/cekim/video", {})
        await self.bekle(lambda: self.p.cekim.ozet()["akici"].get("kare", 0) > 12)
        await asyncio.sleep(0.6)
        await self.iste("/cekim/video-bitir", {})
        await self.bekle(lambda: not self.p.cekim.ozet()["bekleyen"] and not self.p.cekim.ozet()["akici"]["acik"])
        for _ in range(160):                                  # video ayrı iş parçacığında hazırlanır
            x = next((c for c in (await self.iste("/cekim/liste"))[1]["cekimler"] if c["tur"] == "video" and c["durum"] != "bekliyor" and "kare" in c), None)
            if x:
                break
            await asyncio.sleep(0.05)
        kod, o = await self.iste(f"/cekim/{x['id']}/olcum")
        self.assertEqual(kod, 200)
        self.assertEqual(len(o["t"]), len(o["v"]))
        kod, ham = await self.iste(f"/cekim/{x['id']}/olcum?ham")
        self.assertEqual((kod, ham.count(b"K,")), (200, x["kare"]))
        self.assertEqual((await self.iste("/cekim/yakala", {"acik": True}))[1]["yakala"]["acik"], True)

    async def test_hareket_websocket(self):
        """Düğme basılıyken gider, nabız kesilince kendiliğinden durur."""
        await self.giris()
        async with self.s.ws_connect(self.kok.replace("http", "ws") + "/ws", headers={"Origin": self.kok}) as ws:
            await ws.send_json({"type": "cekimHareket", "is": "bas", "hareket": "geri"})      # düşme algılama bu araçta yok
            y = None
            while y is None:
                m = json.loads((await ws.receive(timeout=5)).data)
                y = m if m.get("type") == "cekimHareketYanit" else None
            self.assertFalse(y["tamam"])
            await ws.send_json({"type": "lock", "on": False})
            await self.bekle(lambda: self.p.cekim.hareket.ozet()["engel"]["yaklas"] is None)      # ESC açılışı ve ilk sensör okumaları
            await ws.send_json({"type": "cekimHareket", "is": "bas", "hareket": "yaklas"})
            for _ in range(60):
                await ws.send_json({"type": "cekimHareket", "is": "tut"})
                await asyncio.sleep(0.05)
                if self.p.cekim.hareket.ozet()["durum"] == "gidiyor":
                    break
            o = self.p.cekim.hareket.ozet()
            self.assertEqual(o["durum"], "gidiyor", o)
            await self.bekle(lambda: self.p.cekim.hareket.ozet()["durum"] == "kapali", 3)
            self.assertFalse(self.p.cekim.hareket.ozet()["tamam"])


@unittest.skipUnless(shutil.which("node"), "node yok")
class Panel(unittest.TestCase):
    def test_kutular(self):
        """Dokunuş hazır boy kutu verir, kutu görüntüden taşmaz, büyütüp küçültme ortasını korur."""
        t = (PI / "static" / "surus-maske.js").read_text("utf-8")
        t = "\n".join(s for s in t[:t.index("function kapla(")].splitlines() if not s.startswith("import "))
        t += """
const yakin = (a, b) => Object.keys(b).every((k) => Math.abs(a[k] - b[k]) < 1e-9);
console.log(JSON.stringify([
  yakin(kutuYap(.5, .5, .5, .5), { x: .39, y: .39, w: .22, h: .22 }), yakin(kutuYap(.02, .99, .02, .99), { x: 0, y: .78, w: .22, h: .22 }),
  yakin(kutuYap(.8, .7, .2, .1), { x: .2, y: .1, w: .6, h: .6 }), yakin(boyla({ x: .4, y: .4, w: .2, h: .2 }, 2), { x: .3, y: .3, w: .4, h: .4 }),
  yakin(boyla({ x: 0, y: 0, w: .9, h: .9 }, 5), { x: 0, y: 0, w: 1, h: 1 }), bul([{ x: 0, y: 0, w: 1, h: 1 }, { x: .4, y: .4, w: .2, h: .2 }], .5, .5) === 1, bul([], .5, .5) === -1,
  olcumSutun({ t: [1], v: [0], g: [0] }) === null, olcumSutun({ t: [0, 1], v: [1, 2], g: [.1, .2] }).s.v[1] === 2]));"""
        c = subprocess.run(["node", "--input-type=module", "-"], input=t, capture_output=True, text=True, timeout=20)
        self.assertEqual(c.returncode, 0, c.stderr)
        self.assertEqual(json.loads(c.stdout), [True] * 9)


if __name__ == "__main__":
    unittest.main()
