# -*- coding: utf-8 -*-
"""Koruma web uçları: yetki, koşullar, yükleme, kurma, sağlık sınaması. Sunucu süreç içinde; yeniden başlatma sahtedir."""
import argparse
import asyncio
import copy
import itertools
import os
import shutil
import unittest
from unittest import mock

try:
    from aiohttp.test_utils import TestClient, TestServer
except ImportError:
    TestClient = None

import baslat
from tests.ortak import zifyr
from tests.test_guncelleme import Temel
from yetki import Oturum

bm = zifyr()


@unittest.skipUnless(TestClient, "aiohttp yok")
class Web(Temel):
    def calistir(self, is_, sim=True, kok=True, env=None):
        async def ana():
            cfg = copy.deepcopy(bm.DEFAULTS)
            cfg["leds"]["user_file"] = "/yok/yok.json"
            ortam = {"ZIFYR_KOK": str(self.kok) if kok else "", **(env or {})}
            with mock.patch.dict(os.environ, ortam):
                app = bm.build_app(argparse.Namespace(sim=True, no_camera=True, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x480",
                                                      fps=24, flip=False, port=0, cert=None, key=None, yetkisiz=True), cfg)
                kw = app["koruma"]
                app["sim"] = sim
                self.yeniden = []
                kw.yeniden = lambda: self.yeniden.append(1)
                async with TestClient(TestServer(app)) as c:
                    kw.port = c.server.port
                    self.c, self.kw, self.p, self.app = c, kw, app["pilot"], app
                    self.basim = {"Origin": f"http://{c.server.host}:{c.server.port}"}
                    await is_()
        asyncio.run(ana())

    async def pil(self, yuzde=80):
        """Benzetim pilini sabitler (döngü üstüne yazmasın)."""
        b = self.p.battery
        self.p.battery = type("Pil", (), {**{k: getattr(b, k) for k in dir(b) if not k.startswith("__")}, "pct": yuzde})()

    def dongu_hizli(self):
        """Sürüş döngüsünün hızı bu testin konusu değil: yoğun makinede 1 sn'de 20 çevrim dönmeyince aranan arızanın yerine "döngü yavaş" yazılıyordu.
        Sayaç her okunuşta ilerler. Gerçek sayaçlı sınama: test_saglik_sinamasi ve test_saglik_surus_dongusu_durursa_kalir."""
        k, n = self.kw.k, itertools.count(0, 100)
        k.__class__ = type("HizliKoruma", (type(k),), {"sayac": property(lambda s: next(n), lambda s, v: None)})

    async def yukle(self, yol, **bas):
        r = await self.c.put("/api/guncelleme/paket", data=yol.read_bytes(), headers={**self.basim, **bas})
        return r.status, await r.json()

    async def yolla(self, ne, **bas):
        r = await self.c.post("/api/guncelleme/" + ne, headers={**self.basim, **bas})
        return r.status, await r.json()

    def test_saklama_takvimi(self):
        async def f():
            r = await self.c.get("/saklama.ics?ne=dolu&t=1798100000")
            self.assertEqual((200, "text/calendar"), (r.status, r.content_type))
            self.assertIn("DTSTART:20261224T", await r.text())
            for q in ("", "?ne=dolu", "?ne=x&t=1798100000", "?ne=bos&t=-1", "?ne=bos&t=1798100000%0AX", "?ne=dolu&t=99999999999"):
                self.assertEqual(400, (await self.c.get("/saklama.ics" + q)).status, q)
        self.calistir(f)

    def test_yukle_ve_kur(self):
        async def f():
            await self.pil()
            self.assertEqual((await self.yolla("kur"))[0], 409)
            s, d = await self.yukle(self.paket())
            self.assertEqual((s, d["is"]["adim"], d["is"]["surum"]), (200, "hazir", "0.5.0"))
            s, d = await self.yolla("kur")
            self.assertEqual((s, d["is"]["adim"]), (200, "yeniden"), d)
            self.p.command("ws", 1.0, 0, False)
            self.assertEqual(self.p.out_t, 0.0)
            self.assertEqual((await self.yolla("kur"))[0], 409)
            await asyncio.sleep(1.2)
            self.assertEqual(self.yeniden, [1])
        self.calistir(f)
        self.assertEqual(self.durum()["deneme"]["surum"], "0.5.0")
        self.assertFalse((self.kok / "gelen.zfr").exists())

    def test_bozuk_imza_yuklenmez(self):
        async def f():
            await self.pil()
            s, d = await self.yukle(self.paket(anahtar="baska"))
            self.assertEqual((s, d["is"]["adim"]), (409, "bos"))
            self.assertIn("İmza doğrulanamadı", d["metin"])
            self.assertEqual([x.name for x in self.kok.iterdir() if x.name.startswith("gelen")], [])
        self.calistir(f)

    def test_yetki_varsayilan_ret(self):
        async def hepsi(kod):
            for ne in ("bak", "kur", "don", "vazgec"):
                self.assertEqual((await self.yolla(ne))[0], kod, ne)
            self.assertEqual((await self.yukle(self.paket()))[0], kod)
            self.assertEqual((await self.c.get("/api/guncelleme")).status, kod)
            self.assertEqual((await self.c.get("/guncelleme", allow_redirects=False)).status, 302)

        async def oturumsuz():                                # giriş yapılmamış
            self.app["kapi"].acik = None
            await hepsi(401)
        self.calistir(oturumsuz)

        async def misafir():
            self.app["kapi"].acik = Oturum("misafir", self.app["kapi"].y.arac, tavan=0.15, sinir_ad="Garaj", kamera=False, bitis=self.app["kapi"].y.saat() + 60)
            for ne in ("bak", "kur", "don", "vazgec"):
                self.assertEqual((await self.yolla(ne))[0], 403, ne)
            self.assertEqual((await self.c.get("/api/guncelleme")).status, 403)
        self.calistir(misafir)

        from koruma_web import KorumaWeb                      # kapı hiç takılı değilse gerçek araçta kapalı
        kw = KorumaWeb.__new__(KorumaWeb)
        kw.app = {"sim": False}
        self.assertIsNone(kw._rol(argparse.Namespace(remote="127.0.0.1")))

    def test_misafir_giremez_sahip_girer(self):
        from koruma_web import KorumaWeb

        class Istek(dict):
            remote = "192.168.4.7"
        kw = KorumaWeb.__new__(KorumaWeb)
        kw.app = {"kapi": 1, "sim": True}
        rol = lambda r: kw._rol(Istek(oturum=argparse.Namespace(rol=r)))   # noqa: E731
        self.assertEqual((rol("sahip"), rol("misafir"), kw._rol(Istek())), ("sahip", "misafir", None))

    def test_baska_sayfadan_istek(self):
        async def f():
            for o in ("http://kotu.example", ""):
                self.assertEqual((await self.yolla("kur", Origin=o))[0], 403)
                self.assertEqual((await self.yukle(self.paket(), Origin=o))[0], 403)
        self.calistir(f)

    def test_kosullar(self):
        async def f():
            await self.pil(80)
            await self.yukle(self.paket())
            for hazirla, parca in ((lambda: setattr(self.p.battery, "pct", 39), "En az %40"), (lambda: setattr(self.p.battery, "pct", None), "ölçülmüyor")):
                hazirla()
                s, d = await self.yolla("kur")
                self.assertEqual(s, 409)
                self.assertIn(parca, d["metin"])
            self.p.battery.pct = 80
            self.p.command("ws", 0.5, 0, False)
            s, d = await self.yolla("kur")
            self.assertEqual(s, 409)
            self.assertIn("hareket", d["metin"])
            self.assertEqual(self.yeniden, [])
            self.assertIsNone(self.durum()["deneme"])
        self.calistir(f)

    def test_kart_yazilimi_eskiyse_kurulmaz(self):
        async def f():
            self.kw._kartlar = lambda: [{"ad": "Ön kart", "surum": "0.1.0", "uyumsuz": False}]
            s, d = await self.yukle(self.paket())
            self.assertEqual((s, d["is"]["adim"]), (409, "bos"))
            self.assertIn("ön kart", d["metin"].lower())
        self.calistir(f)

    def test_tek_surumlu_kurulum_soyler(self):
        async def f():
            s, d = await self.yukle(self.paket())
            self.assertEqual((s, d["destek"]), (409, False))
            self.assertIn("--iki-surum", d["metin"])
        self.calistir(f, kok=False)

    def test_internet_adresi_yalniz_https(self):
        async def f():
            for a in ("", "http://ornek.test/x.zfr", "file:///etc/passwd"):
                self.kw.a["adres"] = a
                with mock.patch("urllib.request.urlopen") as ac:
                    self.assertEqual((await self.yolla("bak"))[0], 409)
                    ac.assert_not_called()
            self.kw.a["adres"] = "https://ornek.test/x.zfr"
            with mock.patch("urllib.request.urlopen", side_effect=OSError):
                s, d = await self.yolla("bak")
            self.assertEqual(s, 409)
            self.assertIn("internete ulaşamadı", d["metin"])
        self.calistir(f)

    def test_saglik_sinamasi(self):
        async def f():
            self.assertIn("deneme", self.kw.k.kilitler)
            self.p.command("ws", 1.0, 0, False)
            self.assertEqual(self.p.out_t, 0.0)
            await self.kw._saglik(sn=20, ust_uste=2)
            self.assertEqual(baslat.oku(self.kok / "saglik.json"), {"no": "n1", "tamam": True, "neden": None})
            self.assertNotIn("deneme", self.kw.k.kilitler)
        self.calistir(f, env={"ZIFYR_DENEME": "n1"})

    def test_saglik_surus_dongusu_durursa_kalir(self):
        async def f():
            self.app["tasks"][0].cancel()
            await self.kw._saglik(sn=2.5, ust_uste=2)
            d = baslat.oku(self.kok / "saglik.json")
            self.assertFalse(d["tamam"])
            self.assertIn("sürüş döngüsü", d["neden"])
            self.assertIn("deneme", self.kw.k.kilitler)
        self.calistir(f, env={"ZIFYR_DENEME": "n2"})

    def test_saglik_kart_baglanmazsa_kalir(self):
        async def f():
            self.dongu_hizli()
            self.kw._kart_iyi = lambda: False
            await self.kw._saglik(sn=1.5, ust_uste=2)
            self.assertIn("kartlarla", baslat.oku(self.kok / "saglik.json")["neden"])
        self.calistir(f, env={"ZIFYR_DENEME": "n3", "ZIFYR_KART": "1"})

    def test_kart_denetimi_yalniz_beklenen_kartlar(self):
        async def f():
            kart = lambda **k: {"online": True, "reject": None, **k}   # noqa: E731
            z = {"F": kart(online=False), "M": kart(), "R": kart()}
            self.kw.p = argparse.Namespace(zones=argparse.Namespace(error=None, z=z, beklenen=["F", "M", "R"]))
            self.assertFalse(self.kw._kart_iyi())
            self.kw.p.zones.beklenen = ["M", "R"]             # ilk deneme: ön kart takılı değil
            self.assertTrue(self.kw._kart_iyi())
            z["R"]["reject"] = "version"
            self.assertFalse(self.kw._kart_iyi())
            self.kw.p = self.p
        self.calistir(f)

    def test_saglik_donanim_acilmazsa_kalir(self):
        async def f():
            self.dongu_hizli()
            self.p.ariza = "pwm yok"
            await self.kw._saglik(sn=1.5, ust_uste=2)
            self.assertEqual(baslat.oku(self.kok / "saglik.json")["neden"], "donanım açılmadı")
        self.calistir(f, env={"ZIFYR_DENEME": "n4"})

    def test_websocket_yoklama_ve_erteleme(self):
        async def f():
            async def topla(ws, sn, kosul=None):
                """sn boyunca, kosul verildiyse onu sağlayan telemetri gelene kadar (en çok sn) okur. Son telemetriyi döndürür."""
                son, tel = asyncio.get_running_loop().time() + sn, None
                while (k := son - asyncio.get_running_loop().time()) > 0:
                    try:
                        d = await ws.receive_json(timeout=k)
                    except asyncio.TimeoutError:
                        break
                    if d.get("type") == "olc":
                        await ws.send_json({"type": "yanki", "id": d["id"]})
                    elif "koruma" in d:
                        tel = d["koruma"]
                        if kosul and kosul(tel):
                            break
                    await ws.send_json({"type": "drive", "t": 0, "s": 0})
                return tel
            async with self.c.ws_connect("/ws", headers=self.basim) as ws:
                tel = await topla(ws, 2)
                self.assertTrue(tel["bag"]["olculdu"])
                self.assertEqual((tel["bag"]["kademe"], tel["isi"]["motor"]["durum"], tel["isi"]["motor"]["c"]), ("iyi", "yok", None))
                self.p.battery.a = 0.5
                self.p.charge = None
                await ws.send_json({"type": "korumaSim", "unutuldu": True})
                tel = await topla(ws, 10, lambda k: k["unutma"]["durum"] == "uyari")
                self.assertEqual(tel["unutma"]["durum"], "uyari")
                self.assertTrue(tel["unutma"]["pilFisi"])
                await ws.send_json({"type": "unutmaErtele"})
                # Süre değil koşul: makine 0,8 sn'nin çoğunda süreci durdurunca okunan son telemetri ertelemeden öncekiydi
                tel = await topla(ws, 10, lambda k: k["unutma"]["durum"] != "uyari")
                self.assertEqual(tel["unutma"]["durum"], "bekliyor")
                self.assertGreater(self.kw.k.unutma.erteli, 0.0, "uyarı kendiliğinden değil, ertelendiği için kalktı")
            for _ in range(200):                             # kapanışı sunucu bir sonraki turda görür
                if self.kw.k.olcer is None:
                    break
                await asyncio.sleep(0.05)
            self.assertIsNone(self.kw.k.olcer)
        self.calistir(f)


del Temel                                                    # içe aktarılan taban burada yeniden koşmasın
if __name__ == "__main__":
    unittest.main()
