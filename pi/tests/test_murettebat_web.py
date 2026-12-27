# -*- coding: utf-8 -*-
"""Mürettebat, sonar ve operasyon iletileri gerçek HTTP ve websocket üzerinden. aiohttp ister; yoksa atlanır."""
import json
import unittest

from tests.test_misafir_web import Web as _Web, yt

aiohttp = __import__("aiohttp")


class Web(_Web):
    async def sahip(self):
        k = self.y
        s = aiohttp.ClientSession(cookies={"zifyr_" + k.arac: k._ekle(yt.Oturum(yt.SAHIP, k.arac))}, cookie_jar=aiohttp.CookieJar(unsafe=True))
        self.ist.append(s)
        return s

    async def murettebat(self, s):
        kod, d = await self.post(s, "/api/murettebat/davet")
        self.assertEqual(kod, 200, d)
        t, anahtar = self.telefon(), d["davet"]["baglanti"].split("#m=")[1]
        kod, y = await self.post(t, "/api/murettebat/kullan", {"davet": anahtar})
        self.assertEqual(kod, 200, y)
        return t, anahtar

    def m(self, t):
        return t.ws_connect(self.kok.replace("http", "ws", 1) + "/ws/murettebat", headers={"Origin": self.kok})

    async def oku(self, ws, tur="murettebat"):
        while (d := await ws.receive_json(timeout=3))["type"] != tur:
            pass
        return d


for _ad in [a for a in dir(_Web) if a.startswith("test_")]:   # yalnız düzeni miras alınır
    setattr(Web, _ad, None)


class Murettebat(Web):
    async def test_yalniz_kendi_isini_yapar(self):
        s = await self.sahip()
        t, anahtar = await self.murettebat(s)
        for yol in ("/ws", "/ws/yardim", "/ws/izle", "/stream.mjpg", "/api/misafir", "/api/murettebat", "/murettebat", "/murettebat/ekran", "/s/surus.js", "/konum"):
            self.assertIn((await self.get(t, yol))[0], (403, 302), yol)
        for yol in ("/api/murettebat/davet", "/api/murettebat/bitir", "/api/davet"):
            self.assertEqual((await self.post(t, yol))[0], 403, yol)
        self.y.basla(self.y.sahipler()[0])
        async with self.m(t) as ws:
            self.assertTrue((await self.oku(ws))["ben"])
            for x in ({"type": "drive", "t": 1, "s": 1}, {"type": "power", "on": False}, {"type": "lock", "on": False}, {"type": "murettebat", "is": "drive", "t": 1}, "x", [1]):
                await ws.send_str(json.dumps(x))
            for _ in range(3):
                await self.oku(ws)
            self.assertEqual((self.p.inp["t"], self.y.surucu, self.p.locked), (0.0, None, False))
            await ws.send_json({"type": "murettebat", "is": "enerji", "enerji": {"surus": 1, "isik": 2, "radar": 3}})
            for _ in range(2):
                d = await self.oku(ws)
            self.assertEqual(d["enerji"]["surus"], 1)
            self.assertTrue(self.p.telemetry()["murettebat"]["bagli"])
            await ws.send_json({"type": "stop"})
            for _ in range(3):
                d = await self.oku(ws)
            self.assertTrue(d["kilitli"] and self.p.locked)
        self.assertEqual((await self.post(self.telefon(), "/api/murettebat/kullan", {"davet": anahtar}))[0], 403)      # davet bir kez kullanılır
        self.assertEqual((await self.post(self.telefon(), "/api/murettebat/davet"))[0], 401)

    async def test_sahip_cikarir(self):
        s = await self.sahip()
        t, _ = await self.murettebat(s)
        async with self.m(t) as ws:
            await self.oku(ws)
            self.assertFalse((await self.post(s, "/api/murettebat/bitir"))[1]["bagli"])
            while (m := await ws.receive(timeout=3)).type == aiohttp.WSMsgType.TEXT:
                pass
            self.assertEqual(ws.close_code, 4401, m)

    async def test_sahibin_iletileri(self):
        s = await self.sahip()
        async with self.ws(s) as w:
            await w.send_json({"type": "sonar", "is": "ac"})     # bu düzende asistan kapalı
            self.assertEqual((await self.oku(w, "sonar"))["hata"], "Sürüş asistanı kapalı")
            await w.send_json({"type": "operasyon", "is": "basla", "gorev": "yol"})
            self.assertTrue((await self.oku(w, "operasyon"))["hata"])      # bu düzende kamera yok
            t = self.p.telemetry()
            self.assertFalse(t["sonarGorus"]["acik"])
            self.assertEqual(len(t["operasyon"]["gorevler"]), 5)
            json.dumps(t)


if __name__ == "__main__":
    unittest.main()
