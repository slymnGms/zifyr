# -*- coding: utf-8 -*-
"""Kenardaki pit ekranı (izle.py) ve yarış günü yolları (yaris_gunu.py), gerçek HTTP ve websocket üzerinden. aiohttp ister; yoksa atlanır."""
import json
import unittest

from tests.test_misafir_web import Web as _Web, bm, yt

aiohttp = __import__("aiohttp")
YASAK = ("lat", "lon", "nav", "kayit", "nobet", "bakim", "olcumler", "cekim", "sonars", "misafir", "telefon")


class Web(_Web):
    async def sahip(self):
        k = self.y
        s = aiohttp.ClientSession(cookies={"zifyr_" + k.arac: k._ekle(yt.Oturum(yt.SAHIP, k.arac))}, cookie_jar=aiohttp.CookieJar(unsafe=True))
        self.ist.append(s)
        return s

    async def izleyici(self, s):
        kod, d = await self.post(s, "/api/izle/davet")
        self.assertEqual(kod, 200, d)
        t = self.telefon()
        kod, y = await self.post(t, "/api/izle/kullan", {"davet": d["davet"]["baglanti"].split("#i=")[1]})
        self.assertEqual(kod, 200, y)
        return t, d["davet"]["baglanti"].split("#i=")[1]

    def izle(self, t):
        return t.ws_connect(self.kok.replace("http", "ws", 1) + "/ws/izle", headers={"Origin": self.kok})

    async def oku(self, ws):
        while (d := await ws.receive_json(timeout=3))["type"] != "izle":
            pass
        return d


for _ad in [a for a in dir(_Web) if a.startswith("test_")]:   # yalnız düzeni miras alınır
    setattr(Web, _ad, None)


class PitEkrani(Web):
    async def test_izler_ama_hicbir_sey_yapamaz(self):
        s = await self.sahip()
        t, anahtar = await self.izleyici(s)
        self.assertIn("pit ekranı", (await self.get(t, "/"))[1])
        for yol in ("/ws", "/ws/yardim", "/stream.mjpg", "/api/misafir", "/api/izle", "/api/yaris", "/tur/liste", "/dinamik", "/s/surus.js", "/konum", "/api/yaris-gunu/tur"):
            self.assertIn((await self.get(t, yol))[0], (403, 302), yol)
        for yol in ("/api/izle/davet", "/api/izle/konum", "/api/izle/bitir", "/api/yaris-gunu/pit/cagir", "/api/davet", "/api/misafir/geri-ver"):
            self.assertEqual((await self.post(t, yol, {"acik": True}))[0], 403, yol)
        self.y.basla(self.y.sahipler()[0])
        async with self.izle(t) as ws:
            d = await self.oku(ws)
            self.assertFalse(d["kilitli"])
            for m in ({"type": "drive", "t": 1, "s": 1}, {"type": "power", "on": False}, {"type": "lock", "on": False}, {"type": "start"}, "x", [1]):
                await ws.send_str(json.dumps(m))
            for _ in range(3):
                await self.oku(ws)
            self.assertEqual((self.p.inp["t"], self.y.surucu, self.p.locked), (0.0, None, False))
            await ws.send_json({"type": "stop"})
            for _ in range(3):
                d = await self.oku(ws)
            self.assertTrue(d["kilitli"] and self.p.locked)
            o = next(o for o in self.y.oturumlar.values() if o.rol == yt.IZLEYICI)
            self.assertFalse(self.y.basla(o))                # kendi STOP'unu da kaldıramaz
            b = yt.Baglanti(o)
            self.assertEqual(self.y.sur(b, 1.0, 0.0), "yetki")
            self.assertTrue(self.y.basla(self.y.sahipler()[0]))
        self.assertEqual((await self.post(self.telefon(), "/api/izle/kullan", {"davet": anahtar}))[0], 403)      # davet bir kez kullanılır

    async def test_suzulen_veri_ve_konum_izni(self):
        s = await self.sahip()
        t, _ = await self.izleyici(s)
        k = self.app["izle"]
        nav = {"ok": True, "fix": True, "lat": 41.0123456, "lon": 28.9876543}
        self.p.esp = type("E", (), {"summary": lambda s: dict(nav), "wheel_speed": lambda s: 0.0, "track": [], "fresh": False, "sim": False, "d": {}, "v": 0})()
        d = k.veri()
        self.assertIsNone(d["konum"])
        self.assertNotIn("41.01", json.dumps(d))
        self.assertFalse(set(YASAK) & set(d))
        self.assertEqual((await self.post(s, "/api/izle/konum", {"acik": "evet"}))[0], 400)
        self.assertTrue((await self.post(s, "/api/izle/konum", {"acik": True}))[1]["konum"])
        self.assertEqual(k.veri()["konum"], {"x": 0.0, "y": 0.0})
        nav["lat"] += 0.0001
        d = k.veri()
        self.assertAlmostEqual(d["konum"]["y"], 11.1, delta=0.1)
        self.assertNotIn("41.01", json.dumps(d))             # izinliyken de dünya üzerindeki yer gitmez
        await self.post(s, "/api/izle/konum", {"acik": False})
        self.assertIsNone(k.veri()["konum"])

    async def test_uc_izleyici_sinir_ve_cikarma(self):
        s = await self.sahip()
        t = [(await self.izleyici(s))[0] for _ in range(3)]
        self.assertEqual((await self.post(s, "/api/izle/davet"))[0], 409)
        async with self.izle(t[0]) as ws:
            await self.oku(ws)
            self.assertEqual((await self.post(s, "/api/izle/bitir"))[1]["izleyen"], 0)
            while (m := await ws.receive(timeout=3)).type == aiohttp.WSMsgType.TEXT:
                pass
            self.assertEqual(ws.close_code, 4401, m)
        self.assertNotEqual((await self.get(t[0], "/ws/izle"))[0], 101)
        self.assertEqual((await self.post(self.telefon(), "/api/izle/davet"))[0], 401)

    async def test_surucu_varken_izleyici_ayrilinca_arac_etkilenmez(self):
        s = await self.sahip()
        t, _ = await self.izleyici(s)
        self.y.basla(self.y.sahipler()[0])
        async with self.ws(s) as w:
            async with self.izle(t) as ws:
                await self.oku(ws)
                for _ in range(3):
                    await w.send_json({"type": "drive", "t": 0.3, "s": 0})
                    await self.oku(ws)
                self.assertIsNotNone(self.y.surucu)
            await w.send_json({"type": "drive", "t": 0.3, "s": 0})
            await w.send_json({"type": "ping"})
            while (await w.receive_json(timeout=3)).get("type") != "pong":
                pass
            self.assertEqual((self.y.surucu.oturum.rol, self.p.locked), (yt.SAHIP, False))


class YarisGunu(Web):
    async def test_yollar(self):
        s, y = await self.sahip(), self.telefon()
        for yol in ("/api/yaris-gunu/pit/cagir", "/api/yaris-gunu/rakip/yukle"):
            self.assertEqual((await self.post(y, yol))[0], 401)
        self.assertEqual((await self.post(s, "/api/yaris-gunu/baska/x"))[0], 404)
        self.assertEqual((await self.post(s, "/api/yaris-gunu/pit/ayar", {"sure": 99}))[0], 409)
        kod, d = await self.post(s, "/api/yaris-gunu/pit/cagir")
        self.assertEqual((kod, d["pit"]["evre"]), (200, "cagrildi"))
        self.assertEqual(self.p.telemetry()["gun"]["pit"]["evre"], "cagrildi")
        self.assertEqual((await self.post(s, "/api/yaris-gunu/pit/vazgec"))[1]["pit"]["evre"], "kapali")
        for q in ("", "?tur=../../etc/passwd:0", "?tur=x:²"):
            self.assertEqual((await self.get(s, "/api/yaris-gunu/tur" + q))[0], 404, q)

    async def test_kumanda_ikinci_telefona_gecer(self):
        a, b = await self.sahip(), await self.sahip()
        g = self.app["yaris_gunu"].pit
        self.y.basla(self.y.sahipler()[0])
        async with self.ws(a) as wa, self.ws(b) as wb:
            for w in (wa, wb):
                await w.receive_json(timeout=3)

            async def sur(w, t):
                await w.send_json({"type": "drive", "t": t, "s": 0})
                await w.send_json({"type": "ping"})
                while (await w.receive_json(timeout=3)).get("type") != "pong":
                    pass
            await sur(wa, 0.2)
            veren = self.y.surucu
            self.assertEqual((await self.post(a, "/api/yaris-gunu/pit/devret"))[0], 409)
            await self.post(a, "/api/yaris-gunu/pit/cagir")
            g.durak.evre, g.adim = "dolum", lambda now, dt: g._devir_bak(now)
            self.p.v = 0.0
            self.assertEqual((await self.post(a, "/api/yaris-gunu/pit/devret"))[0], 200)
            await sur(wa, 0.5)
            self.assertIsNone(self.y.surucu)                 # veren süremez
            await sur(wb, 0.5)
            self.assertTrue(self.y.surucu and self.y.surucu is not veren)


if __name__ == "__main__":
    unittest.main()
