# -*- coding: utf-8 -*-
"""Kapı (misafir.py) gerçek HTTP ve websocket üzerinden, saldırı denemeleriyle. aiohttp ister; yoksa atlanır.
Çalıştır:  python3 -m unittest tests.test_misafir_web"""
import argparse
import asyncio
import json
import logging
import sys
import tempfile
import time
import unittest
from pathlib import Path

try:
    import aiohttp
    import aiohttp.web
    from aiohttp.test_utils import TestServer
except ImportError:
    raise unittest.SkipTest("aiohttp kurulu değil")

from tests.ortak import PI, ayar, zifyr

sys.path.insert(0, PI)
bm = zifyr()
import misafir as ms  # noqa: E402
import yetki as yt  # noqa: E402


class Kamera:
    """Sahte kamera: saniyede ~50 kare."""
    def wait(self, timeout=1.0):
        time.sleep(0.02)
        return b"\xff\xd8kare\xff\xd9"

    def close(self):
        pass


class Web(unittest.IsolatedAsyncioTestCase):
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
        self.app["camera"] = Kamera()
        self.srv = TestServer(self.app)
        await self.srv.start_server()
        self.p, self.kapi, self.y = self.app["pilot"], self.app["kapi"], self.app["kapi"].y
        self.p.armed_at = 0
        self.ist = []
        self.kok = f"http://{self.srv.host}:{self.srv.port}"

    async def asyncTearDown(self):
        for c in self.ist:
            await c.close()
        await self.srv.close()
        ms.ISTEK = self.istek
        self.k.cleanup()
        logging.disable(logging.NOTSET)

    def telefon(self):
        s = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))
        self.ist.append(s)
        return s

    async def post(self, s, yol, d=None, **h):
        async with s.post(self.kok + yol, json={} if d is None else d, headers={"Origin": self.kok, **h}) as r:
            return r.status, await r.json()

    async def get(self, s, yol, **k):
        async with s.get(self.kok + yol, allow_redirects=False, **k) as r:
            return r.status, await r.text()

    def ws(self, s, **h):
        return s.ws_connect(self.kok.replace("http", "ws", 1) + "/ws", headers={"Origin": self.kok, **h})

    async def sahip(self):
        s = self.telefon()
        self.y.kod_ac("123456")
        self.assertEqual((await self.post(s, "/api/esles", {"kod": "123 456"}))[0], 200)
        return s

    async def davet(self, s, **k):
        kod, d = await self.post(s, "/api/davet", {"mod": 0, "dakika": 5, "kamera": False, **k})
        self.assertEqual(kod, 200, d)
        return d["davet"]["baglanti"].split("#d=")[1]

    async def misafir(self, s, **k):
        m = self.telefon()
        self.assertEqual((await self.post(m, "/api/davet/kullan", {"davet": await self.davet(s, **k)}))[0], 200)
        return m

    async def bekle(self, kosul, sn=3):
        son = time.monotonic() + sn
        while not kosul():
            self.assertLess(time.monotonic(), son, "beklenen durum gelmedi")
            await asyncio.sleep(0.01)

    # ---- giriş ----
    async def test_girissiz_her_uc_kapali(self):
        s = self.telefon()
        acik = {"/", "/giris", "/api/oturum", "/api/dur", "/api/esles", "/api/program/esles", "/api/davet/kullan", "/api/cikis", "/api/sinif/katil"}      # program/esles: araçtaki kodu ister (test_program.py)
        for r in self.app.router.resources():
            yol = r.canonical
            if yol in acik or yol.startswith("/s"):
                continue
            for f in (self.get(s, yol), self.post(s, yol)):
                kod, _ = await f
                self.assertIn(kod, (401, 403, 302), yol)
        self.assertIn("eşleştir", (await self.get(s, "/"))[1])
        with self.assertRaises(aiohttp.WSServerHandshakeError) as h:
            await self.ws(s)
        self.assertEqual(h.exception.status, 401)

    async def test_dosya_kacagi(self):
        s = self.telefon()
        (Path(self.k.name) / "yetki.json").exists()
        for yol in ("/s/index.html", "/s/ayrintili.html", "/s/davet.js", "/s/%2e%2e/yetki.json", "/s/..%2fzifyr.py", "/s/giris.js/../index.html",
                    "/s/giris.js%2f..%2findex.html", "/S/index.html", "//s/index.html", "/s//index.html", "/api/misafir/", "/API/misafir"):
            async with s.get(aiohttp.client.URL(self.kok + yol, encoded=True), allow_redirects=False) as r:
                self.assertIn(r.status, (401, 403, 404), yol)
        self.assertEqual((await self.get(s, "/s/giris.js"))[0], 200)

    async def test_kod_kaba_kuvvet(self):
        s = self.telefon()
        self.y.kod_ac("999999")
        kodlar = [(await self.post(s, "/api/esles", {"kod": f"{i:06d}"}))[0] for i in range(8)]
        self.assertEqual(kodlar[:4], [403] * 4)
        self.assertNotIn(200, kodlar)
        self.assertEqual((await self.post(s, "/api/esles", {"kod": "999999"}))[0], 409)

    async def test_cerez_ozellikleri(self):
        s = self.telefon()
        self.y.kod_ac("123456")
        async with s.post(self.kok + "/api/esles", json={"kod": "123456"}, headers={"Origin": self.kok}) as r:
            c = r.headers["Set-Cookie"]
        self.assertIn("HttpOnly", c)
        self.assertIn("SameSite=Lax", c)
        for sahte in ("", "x", "a" * 5000, "é"):
            async with aiohttp.ClientSession() as t:
                async with t.get(self.kok + "/api/misafir", headers={"Cookie": f"zifyr_{self.y.arac}={sahte}"}) as r:
                    self.assertIn(r.status, (400, 401))

    async def test_bozuk_istek(self):
        s = await self.sahip()
        for govde, tur in ((b"{", "application/json"), (b"[1]", "application/json"), (b"[" * 4000, "application/json"), (b"{}", "text/plain"),
                           (b'{"a":"' + b"x" * 9000 + b'"}', "application/json"), (b"\xff\xfe", "application/json")):
            async with s.post(self.kok + "/api/davet", data=govde, headers={"Origin": self.kok, "Content-Type": tur}) as r:
                self.assertIn(r.status, (400, 413, 415), govde[:20])
        for d in ({"mod": 9}, {"mod": -1}, {"mod": True}, {"mod": "0"}, {"dakika": 999}, {"kamera": "evet"}):
            self.assertEqual((await self.post(s, "/api/davet", {"mod": 0, "dakika": 5, "kamera": False, **d}))[0], 400, d)

    async def test_eslestir_komutu(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()) as c:
            ms.kod_iste()
        s = self.telefon()
        self.assertEqual((await self.post(s, "/api/esles", {"kod": c.getvalue().split(":")[1].split("(")[0]}))[0], 200)
        self.assertFalse(ms.ISTEK.exists())
        ms.ISTEK.write_text('{"kod": "111111"}')
        ms.ISTEK.chmod(0o644)                                            # herkesin yazabildiği yerden gelen dosya sayılmaz
        self.assertEqual((await self.post(self.telefon(), "/api/esles", {"kod": "111111"}))[0], 409)

    # ---- başka site ----
    async def test_baska_siteden_komut(self):
        s = await self.sahip()
        for k in ("https://kotu.example", "null", self.kok + ".kotu.example", self.kok.replace("127.0.0.1", "127.0.0.2")):
            self.assertEqual((await self.post(s, "/api/davet", {"mod": 0, "dakika": 5, "kamera": False}, Origin=k))[0], 403)
            self.assertEqual((await self.post(s, "/api/dur", Origin=k))[0], 403)
            with self.assertRaises(aiohttp.WSServerHandshakeError):
                await self.ws(s, Origin=k)
        async with s.post(self.kok + "/api/davet", json={"mod": 0}) as r:   # Origin yok
            self.assertEqual(r.status, 403)
        self.assertIsNone(self.y.davet)

    # ---- davet ----
    async def test_sizan_baglanti(self):
        s = await self.sahip()
        d = await self.davet(s)
        a, b = self.telefon(), self.telefon()
        sonuc = await asyncio.gather(*(self.post(x, "/api/davet/kullan", {"davet": d}) for x in (a, b)))
        self.assertEqual(sorted(k for k, _ in sonuc), [200, 403])        # aynı anda denense de bir kişi girer
        # Önizleme robotu sayfayı açar, daveti harcamaz
        d2 = None
        await self.post(s, "/api/misafir/bitir")
        d2 = await self.davet(s)
        await self.get(self.telefon(), "/giris")
        self.assertEqual((await self.post(b, "/api/davet/kullan", {"davet": d2}))[0], 200)
        # Sızan davetle giren yetki yükseltemez ve sahip tek dokunuşla çıkarır
        self.assertEqual((await self.post(b, "/api/davet", {"mod": 2, "dakika": 60, "kamera": True}))[0], 403)
        await self.post(s, "/api/misafir/bitir")
        self.assertEqual((await self.get(b, "/stream.mjpg"))[0], 401)

    async def test_misafir_uc_yetkisi(self):
        s = await self.sahip()
        m = await self.misafir(s)
        acik = {"/", "/giris", "/api/oturum", "/api/dur", "/api/esles", "/api/davet/kullan", "/api/cikis", "/ws", "/sinif"}
        for r in self.app.router.resources():
            yol = r.canonical
            if yol in acik or yol.startswith("/s/"):
                continue
            self.assertIn((await self.get(m, yol))[0], (403, 302), yol)  # kamera izni verilmedi: /stream.mjpg de kapalı
            self.assertEqual((await self.post(m, yol))[0], 403, yol)
        self.assertIn("misafir.js", (await self.get(m, "/"))[1])
        self.assertEqual((await self.get(m, "/s/index.html"))[0], 403)
        self.assertEqual((await self.get(m, "/s/surus.js"))[0], 403)

    async def test_sahip_daveti_kendine_harcamaz(self):
        s = await self.sahip()
        d = await self.davet(s)
        self.assertEqual((await self.post(s, "/api/davet/kullan", {"davet": d}))[0], 409)
        self.assertEqual((await self.post(self.telefon(), "/api/davet/kullan", {"davet": d}))[0], 200)

    # ---- websocket ----
    async def test_misafir_mesajlari(self):
        s = await self.sahip()
        m = await self.misafir(s)
        async with self.ws(m) as w:
            ilk = await w.receive_json()
            self.assertEqual(ilk["type"], "durum")
            for gizli in ("nav", "zones", "sonars", "leds", "charge", "telefonlar", "track"):
                self.assertNotIn(gizli, ilk)
            once = (self.p.mode_i, self.p.assist, self.p.service, self.p.power.state, self.p.locked, self.p.head, self.p.park, json.dumps(self.p.show.user))
            for tur in ("lock", "power", "mode", "assist", "service", "head", "park", "chargeLimit", "chargeSim", "dtcClear", "estopClear", "track", "leds", "yok", None, [1], {"a": 1}):
                await w.send_json({"type": tur, "on": True, "index": 2, "delta": 1, "pct": 100, "state": {"power": False}})
            for ham in ("{", "[]", "1", "null", "[" * 900, '{"type":"drive","t":NaN,"s":Infinity}', '{"type":"drive","t":"1","s":[1]}', '{"type":"drive","t":1e999}'):
                await w.send_str(ham)
            await w.send_json({"type": "ping"})
            while (await w.receive_json())["type"] != "pong":
                pass
            self.assertEqual(once, (self.p.mode_i, self.p.assist, self.p.service, self.p.power.state, self.p.locked, self.p.head, self.p.park, json.dumps(self.p.show.user)))
            self.assertEqual((self.p.inp["t"], self.p.inp["s"]), (0.0, 0.0))
            self.assertFalse(w.closed)

    async def test_sinirin_ustunde_gaz(self):
        s = await self.sahip()
        m = await self.misafir(s)
        self.p.mode_i = 2
        async with self.ws(m) as w:
            await w.send_json({"type": "drive", "t": 0, "s": 0})
            for _ in range(20):
                await w.send_json({"type": "drive", "t": 99, "s": 0, "boost": True, "tavan": 1, "limit": 1})
                await asyncio.sleep(0.05)
            self.assertAlmostEqual(self.p.out_t, 0.15, places=2)

    async def test_mesaj_seli_stopu_engellemez(self):
        s = await self.sahip()
        m = await self.misafir(s)
        async with self.ws(m) as w:
            for _ in range(500):
                await w.send_json({"type": "drive", "t": 0, "s": 0})
            await w.send_json({"type": "stop"})
            await self.bekle(lambda: self.p.locked)
        async with self.ws(m) as w:                                      # büyük mesaj bağlantıyı düşürür, sunucu ayakta kalır
            await w.send_str("x" * 5000)
            while (await w.receive()).type not in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED):
                pass
        self.assertEqual((await self.get(s, "/api/misafir"))[0], 200)

    async def test_iki_surucu_ve_geri_alma(self):
        s = await self.sahip()
        m = await self.misafir(s)
        async with self.ws(s) as a, self.ws(m) as b:
            await b.send_json({"type": "drive", "t": 0, "s": 0})
            await b.send_json({"type": "drive", "t": 1, "s": 0})
            await self.bekle(lambda: self.p.inp["t"] == 1)
            await a.send_json({"type": "drive", "t": 0.5, "s": 0})
            while (d := await a.receive_json())["type"] != "uyari":
                pass
            self.assertIn("Misafir sürüyor", d["metin"])
            self.assertEqual(self.p.inp["t"], 1)
            await a.send_json({"type": "lock", "on": True})              # sahibin STOP'u
            await self.bekle(lambda: self.p.locked and self.y.misafir().beklemede)
            await b.send_json({"type": "start"})
            await b.send_json({"type": "ping"})
            while (await b.receive_json())["type"] != "pong":
                pass
            self.assertTrue(self.p.locked)
            await a.send_json({"type": "lock", "on": False})
            await a.send_json({"type": "drive", "t": 0.5, "s": 0})
            await self.bekle(lambda: self.p.inp["t"] == 0.5)
            await b.send_json({"type": "drive", "t": 0, "s": 0})
            await b.send_json({"type": "drive", "t": -1, "s": 0})
            await asyncio.sleep(0.05)
            self.assertEqual(self.p.inp["t"], 0.5)

    async def test_misafir_kopunca_durur(self):
        s = await self.sahip()
        m = await self.misafir(s)
        async with self.ws(m) as b:
            await b.send_json({"type": "drive", "t": 0, "s": 0})
            for _ in range(20):
                await b.send_json({"type": "drive", "t": 1, "s": 0})
                await asyncio.sleep(0.05)
            self.assertGreater(self.p.v, 0.4)
        await self.bekle(lambda: self.p.yumusak or self.p.v < 0.05)
        await self.bekle(lambda: self.p.v < 0.05)
        self.assertEqual(self.p.out_t, 0)

    async def test_izleyen_ekran_kapaninca_surus_surer(self):
        s = await self.sahip()
        async with self.ws(s) as a:
            izleyen = await self.ws(s)
            await a.send_json({"type": "drive", "t": 1, "s": 0})
            await self.bekle(lambda: self.p.inp["t"] == 1)
            await izleyen.close()
            await a.send_json({"type": "drive", "t": 1, "s": 0})
            self.assertEqual(self.p.inp["t"], 1)

    async def test_sure_bitince_her_sey_kesilir(self):
        s = await self.sahip()
        m = await self.misafir(s, kamera=True)
        async with self.ws(m) as w, m.get(self.kok + "/stream.mjpg") as kam:
            self.assertEqual(kam.status, 200)
            await kam.content.readany()
            self.y.misafir().bitis = time.monotonic() + 0.3
            son = None
            async for msg in w:
                d = json.loads(msg.data)
                son = d if d["type"] == "bitti" else son
            self.assertEqual((son["neden"], w.close_code), ("sure", 4401))

            async def bosalt():
                while await kam.content.readany():
                    pass
            try:
                await asyncio.wait_for(bosalt(), 3)                      # akış da biter
            except aiohttp.ClientError:
                pass
        self.assertEqual((await self.get(m, "/stream.mjpg"))[0], 401)
        with self.assertRaises(aiohttp.WSServerHandshakeError):
            await self.ws(m)
        self.assertEqual((await self.post(m, "/api/dur"))[0], 200)       # süresi bitenin STOP'u da çalışır
        self.assertTrue(self.p.locked)

    async def test_cikarilan_telefon_hemen_duser(self):
        s, t = await self.sahip(), await self.sahip()
        async with self.ws(t) as w:
            _, d = await self.get(s, "/api/misafir")
            hedef = next(x["kimlik"] for x in json.loads(d)["telefonlar"] if not x["ben"])
            await self.post(s, "/api/telefon/cikar", {"kimlik": hedef})
            async for _ in w:
                pass
            self.assertEqual(w.close_code, 4401)
        self.assertEqual((await self.get(t, "/api/misafir"))[0], 401)

    async def test_stop_giris_istemez(self):
        async with self.telefon().post(self.kok + "/api/dur") as r:      # Origin'siz ve gövdesiz de
            self.assertEqual(r.status, 200)
        self.assertTrue(self.p.locked)
        await self.post(self.telefon(), "/api/dur")
        self.assertTrue(self.p.locked)

    async def test_akis_sayisi_sinirli(self):
        m = await self.misafir(await self.sahip(), kamera=True)
        acik = [await m.get(self.kok + "/stream.mjpg") for _ in range(3)]
        self.assertEqual([r.status for r in acik], [200, 200, 429])
        for r in acik:
            r.close()

    async def test_https(self):
        """install.sh --https ile aynı tür sertifika: çerez Secure ve __Host-, davet bağlantısı https, wss çalışır."""
        import shutil
        import ssl
        import subprocess
        if not shutil.which("openssl"):
            self.skipTest("openssl yok")
        k, c = (str(Path(self.k.name) / x) for x in ("key.pem", "cert.pem"))
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-keyout", k, "-out", c, "-subj", "/CN=localhost",
                        "-addext", "subjectAltName=IP:127.0.0.1"], check=True, capture_output=True)
        ctx, ist = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH), ssl.create_default_context(cafile=c)
        ctx.load_cert_chain(c, k)
        site = aiohttp.web.TCPSite(self.srv.runner, "127.0.0.1", 0, ssl_context=ctx)
        await site.start()
        kok = f"https://127.0.0.1:{site._server.sockets[0].getsockname()[1]}"
        s = self.telefon()
        self.y.kod_ac("123456")
        async with s.post(kok + "/api/esles", json={"kod": "123456"}, headers={"Origin": kok}, ssl=ist) as r:
            cerez = r.headers["Set-Cookie"]
        self.assertTrue(cerez.startswith("__Host-zifyr_") and "Secure" in cerez and "Path=/" in cerez, cerez)
        async with s.get(kok + "/api/misafir", ssl=ist) as r:
            self.assertTrue((await r.json())["sifreli"])
        async with s.post(kok + "/api/davet", json={"mod": 0, "dakika": 5, "kamera": False}, headers={"Origin": kok}, ssl=ist) as r:
            self.assertTrue((await r.json())["davet"]["baglanti"].startswith(kok + "/giris#d="))
        async with s.ws_connect(kok + "/ws", headers={"Origin": kok}, ssl=ist) as w:
            self.assertEqual((await w.receive_json())["type"], "hello")

    async def test_adres_sahteciligi(self):
        s = await self.sahip()
        async with s.post(self.kok + "/api/davet", json={"mod": 0, "dakika": 5, "kamera": False},
                          headers={"Host": 'x"><script>', "Origin": 'http://x"><script>'}) as r:
            self.assertIn(r.status, (400, 401, 403))
        self.assertIsNone(self.y.davet)


if __name__ == "__main__":
    unittest.main()
