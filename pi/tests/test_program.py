# -*- coding: utf-8 -*-
"""Python kumandası (program.py + ../program/zifyr.py) gerçek HTTP ve websocket üzerinden: yetki, tek sürücü, STOP, kopma, ışık.
aiohttp ister; yoksa atlanır.   python3 -m unittest tests.test_program"""
import asyncio
import importlib.util
import json
import time
import unittest
from pathlib import Path

try:
    import aiohttp
except ImportError:
    raise unittest.SkipTest("aiohttp kurulu değil")

from tests import test_misafir_web as taban

KOK = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("zifyr", KOK / "program" / "zifyr.py")
zifyr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(zifyr)


class Program(taban.Web):
    for _ad in [a for a in dir(taban.Web) if a.startswith("test_")]:      # yalnız kurulum ortak; onun testleri burada yinelenmez
        locals()[_ad] = None
    del _ad

    async def is_(self, f, *a, **k):
        return await asyncio.get_running_loop().run_in_executor(None, lambda: f(*a, **k))

    async def cerez(self):
        self.y.kod_ac("123456")
        return await self.is_(zifyr.esles, self.kok, "123 456", kaydet=False)

    async def arac(self):
        a = await self.is_(zifyr.Arac, self.kok, await self.cerez())
        self.araclar = [*getattr(self, "araclar", ()), a]
        return a

    async def asyncTearDown(self):
        for a in getattr(self, "araclar", ()):                # açık bağlantı sunucunun kapanışını bekletir
            a.kapat()
        await super().asyncTearDown()

    def oturum(self):
        return self.y.misafir()

    async def ham(self, cerez):
        """Kütüphaneyi atlayan istemci: aracın kuralı kütüphaneye güvenmemeli."""
        s = self.telefon()
        return s, await s.ws_connect(self.kok.replace("http", "ws", 1) + "/ws", headers={"Origin": self.kok, "Cookie": cerez})

    async def test_kod_ister(self):
        s, self.y.kod = self.telefon(), None                  # benzetim açılışta kod açar: kapat
        self.assertEqual((await self.post(s, "/api/program/esles", {"kod": "123456"}))[0], 409)
        self.y.kod_ac("123456")
        for i in range(4):
            self.assertEqual((await self.post(s, "/api/program/esles", {"kod": f"{i:06d}"}))[0], 403)
        self.assertEqual((await self.post(s, "/api/program/esles", {"kod": "000009"}))[0], 409)      # beşinci yanlış kodu kapatır
        self.assertEqual((await self.post(s, "/api/program/esles", {"kod": "123456"}))[0], 409)
        self.assertIsNone(self.oturum())
        self.assertEqual((await self.post(s, "/api/program/esles", {"kod": "1"}, Origin="http://kotu.example"))[0], 403)

    async def test_sahip_degildir(self):
        c = await self.cerez()
        self.assertEqual(self.y.sahipler(), [])
        self.assertIsNone(self.y.kod)                          # kod harcandı
        s = self.telefon()
        for r in self.app.router.resources():
            yol = r.canonical
            if yol in {"/", "/giris", "/api/oturum", "/api/dur", "/api/cikis", "/api/esles", "/ws", "/sinif"} or yol.startswith("/s/"):
                continue
            async with s.get(self.kok + yol, headers={"Cookie": c}, allow_redirects=False) as y:
                self.assertIn(y.status, (403, 302, 405), yol)
            async with s.post(self.kok + yol, json={}, headers={"Cookie": c, "Origin": self.kok}) as y:
                self.assertEqual(y.status, 403, yol)

    async def test_sahip_iletileri_islemez(self):
        c = await self.cerez()
        s, ws = await self.ham(c)
        self.p.assist = True
        once = (self.p.mode_i, self.p.assist, self.p.head, self.p.park, self.p.power.state, json.dumps(self.p.show.user))
        for d in ({"type": "mode", "index": 2}, {"type": "assist"}, {"type": "head"}, {"type": "park"}, {"type": "power", "on": False}, {"type": "lock", "on": False}, {"type": "lock"},
                  {"type": "leds", "state": {"power": False}}, {"type": "service", "on": True}, {"type": "karakter", "ad": "kaygan"}, {"type": "geriIz", "is": "bas"},
                  {"type": ["drive"]}, {"type": None}, [], 5, {"type": "isaret", "is": "takipBas"}):
            await ws.send_json(d)
        await ws.send_str("{" * 1000)
        await asyncio.sleep(0.3)
        self.assertEqual(once, (self.p.mode_i, self.p.assist, self.p.head, self.p.park, self.p.power.state, json.dumps(self.p.show.user)))
        self.assertFalse(self.p.locked)

    async def test_en_dusuk_hiz(self):
        c = await self.cerez()
        s, ws = await self.ham(c)
        self.p.set_mode(index=2)                              # sahip en hızlı kipi seçmiş olsa da
        en = []
        await ws.send_json({"type": "drive", "t": 0, "s": 0})
        for _ in range(40):
            await ws.send_json({"type": "drive", "t": 1.0, "s": 0, "boost": True})
            await asyncio.sleep(0.05)
            en.append(self.p.out_t)
        self.assertGreater(max(en), 0.05)
        self.assertLessEqual(max(en), self.p.cfg["modes"][0]["limit"] + 1e-6)

    async def test_kutuphane_surer_ve_durur(self):
        a = await self.arac()
        self.assertGreater(a.bilgi["tavan_mps"], 0.5)
        await self.is_(a.sur, 0.5, 0.3, 1.0)
        await self.bekle(lambda: self.p.v > 0.1)
        await self.is_(a.dur)
        self.assertLess(abs(self.p.v), 0.05)
        self.assertIsNotNone(a.sensor_durumu("F1"))
        with self.assertRaises(zifyr.ZifyrHatasi):
            a.sensor("F9")
        for kotu in (2, -1.1, float("nan"), "1", True):
            with self.assertRaises(zifyr.ZifyrHatasi):
                a.sur(kotu)

    async def test_takilan_program_araci_surdurmez(self):
        a = await self.arac()
        await self.is_(a.sur, 0.5, 0, 0.5)
        a._ws.yolla({"type": "drive", "t": 0.5, "s": 0})      # sonra program takıldı: kütüphane kendiliğinden yinelemez
        t0 = time.monotonic()
        await self.bekle(lambda: self.y.surucu is None, 1.0)      # gazın 0 olmasını beklemek yetmez: sur() biterken de bir an 0'dır
        self.assertLess(time.monotonic() - t0, 0.7)
        self.assertLessEqual(self.p.out_t, 0)

    async def test_stop_ustundur(self):
        a = await self.arac()
        await self.is_(a.sur, 0.5, 0, 0.3)
        s = self.telefon()
        self.assertEqual((await self.post(s, "/api/dur"))[0], 200)           # girişsiz STOP
        with self.assertRaises(zifyr.Durduruldu):
            await self.is_(a.sur, 0.5, 0, 1.0)
        a._ws.yolla({"type": "start"})                        # başkasının STOP'unu kaldıramaz
        a._ws.yolla({"type": "drive", "t": 0, "s": 0})
        a._ws.yolla({"type": "drive", "t": 0.5, "s": 0})
        await asyncio.sleep(0.3)
        self.assertTrue(self.p.locked)
        self.assertEqual(self.p.out_t, 0)

    async def test_kendi_stopunu_kaldirir(self):
        a = await self.arac()
        await self.is_(a.stop)
        await self.bekle(lambda: self.p.locked)
        await self.is_(a.basla)
        self.assertFalse(self.p.locked)

    async def test_tek_surucu(self):
        a = await self.arac()
        s = await self.sahip()
        tel = await self.ws(s)
        await tel.send_json({"type": "drive", "t": 0, "s": 0})
        await tel.send_json({"type": "drive", "t": 0.3, "s": 0})
        await self.bekle(lambda: self.y.surucu is not None)
        with self.assertRaises(zifyr.Durduruldu):
            for _ in range(20):
                await tel.send_json({"type": "drive", "t": 0.3, "s": 0})
                await self.is_(a.sur, 0.5)
        self.assertEqual(self.y.surucu.oturum.rol, "sahip")
        # ikinci program ve misafir giremez
        self.y.kod_ac("222222")
        self.assertEqual((await self.post(self.telefon(), "/api/program/esles", {"kod": "222222"}))[0], 409)
        self.assertIsNotNone(self.y.kod)                       # yer yokken kod harcanmaz
        self.assertEqual((await self.post(s, "/api/davet", {"mod": 0, "dakika": 5, "kamera": False}))[0], 409)

    async def test_sahip_cikarir(self):
        a = await self.arac()
        s = await self.sahip()
        self.assertEqual((await self.post(s, "/api/misafir/bitir"))[0], 200)
        with self.assertRaises(zifyr.Durduruldu):
            await self.is_(a.sur, 0.5, 0, 1.0)

    async def test_sure_dolar(self):
        a = await self.arac()
        await self.is_(a.sur, 0.5, 0, 0.3)
        self.oturum().bitis = self.y.saat()
        with self.assertRaises(zifyr.Durduruldu) as h:
            await self.is_(a.sur, 0.5, 0, 1.0)
        self.assertIn("süresi doldu", str(h.exception))

    async def test_cocuk_modunda_baglanamaz(self):
        self.app["cocuk"].dosya = None                         # diske yazma: klasör öbür testlerle ortak
        self.app["cocuk"].basla(0, "yumusak", 5, None)
        self.y.kod_ac("123456")
        self.assertEqual((await self.post(self.telefon(), "/api/program/esles", {"kod": "123456"}))[0], 409)
        self.app["cocuk"].bitir()

    async def test_isik_gecicidir(self):
        a, show = await self.arac(), self.p.show
        self.assertTrue(taban.bm.disk.bosalt())               # önceki testin arkada süren yazması karışmasın
        once, dosya = json.dumps(show.user), show.user_path.read_bytes() if show.user_path.exists() else None
        await self.is_(a.isik, on="#0000ff", arka=("#00ff00", "sabit", 1.0))
        p = {"v": 0.0, "t": 0.0, "s": 0.0, "boost": False, "head": False, "locked": False, "stage": "free", "battery": "ok", "park": False, "brake": False,
             "rear_dist": None, "beep": None, "vmax": 1.0}
        renk = lambda zone, an=0.0, **k: {c for x, c in zip(show.px, show.frame(show.wake_at + 60 + an, {**p, **k})) if x[0] == zone}      # noqa: E731
        self.assertEqual(renk("v"), {(0.0, 0.0, 1.0)})
        self.assertEqual(renk("tail"), {(0.0, 1.0, 0.0)})
        self.assertTrue(all(c[0] > 0.9 and c[1] < 0.2 for c in renk("tail", brake=True)))            # fren ışığı üstte
        self.assertIn(taban.bm.AMBER, {c for i in range(8) for c in renk("v", an=i / 10, sinyal=1)})                                         # sinyal üstte
        self.assertEqual(once, json.dumps(show.user))
        self.assertTrue(taban.bm.disk.bosalt())
        self.assertEqual(dosya, show.user_path.read_bytes() if show.user_path.exists() else None)
        show.user["zones"]["v"]["on"] = False                 # sahibin kapattığı bölge yanmaz
        self.assertEqual(renk("v"), {(0.0, 0.0, 0.0)})
        show.user["zones"]["v"]["on"], show.user["bright"] = True, 0.5
        self.assertEqual(renk("v"), {(0.0, 0.0, 0.5)})
        show.user["bright"] = 1.0
        for kotu in ({"tavan": "#ffffff"}, {"on": "kirmizi"}, {"on": ("#ffffff", "patla")}, {"on": ("#ffffff", "sabit", 9)}):
            with self.assertRaises(zifyr.ZifyrHatasi):
                await self.is_(lambda: a.isik(**kotu))
        a.kapat()
        await self.bekle(lambda: not self.app["kapi"].program.isik.renk)
        self.assertNotEqual(renk("v"), {(0.0, 0.0, 1.0)})

    async def test_ileti_seli(self):
        c = await self.cerez()
        s, ws = await self.ham(c)
        await ws.send_json({"type": "drive", "t": 0, "s": 0})
        for _ in range(500):
            await ws.send_json({"type": "drive", "t": 0.5, "s": 0})
        await ws.send_json({"type": "stop"})                  # sel altında da STOP geçer
        await self.bekle(lambda: self.p.locked)

    async def test_iki_baglanti_olmaz(self):
        c = await self.cerez()
        s, ws = await self.ham(c)
        await ws.receive_json()
        with self.assertRaises(aiohttp.WSServerHandshakeError) as h:
            await self.ham(c)
        self.assertEqual(h.exception.status, 429)

    async def test_olcumde_konum_yok(self):
        a = await self.arac()
        self.assertFalse({"lat", "lon", "nav", "kayit", "zones"} & set(json.dumps(a.olcum).replace('"', " ").split()))


if __name__ == "__main__":
    unittest.main()
