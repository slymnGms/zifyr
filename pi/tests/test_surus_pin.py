# -*- coding: utf-8 -*-
"""Sürüş PIN'i: kural (sahte saat) ve gerçek HTTP / websocket üzerinden yetki atlama denemeleri.
Çalıştır:  python3 -m unittest tests.test_surus_pin"""
import asyncio
import contextlib
import json
import logging
import secrets
import sys
import tempfile
import unittest
from pathlib import Path

from tests.ortak import PI, Saat, zifyr

sys.path.insert(0, PI)
bm = zifyr()
import cocuk as ck  # noqa: E402
import surus_pin as sp  # noqa: E402

try:
    from tests.test_misafir_web import Web
except unittest.SkipTest:
    Web = None


def pinler(n=2):
    """Her koşuda başka, kolay sayılmayan, birbirinden farklı PIN'ler."""
    s = set()
    while len(s) < n:
        x = f"{secrets.randbelow(10000):04d}"
        if x not in ck.KOLAY:
            s.add(x)
    return list(s)


class Kayit(unittest.TestCase):
    def test_denetle(self):
        p = {"tuz": "00", "ozet": "00"}
        t = {"pin": p, "mod": None, "yanlis": 0}
        self.assertIsNone(ck.denetle(t)["surus"])                        # özellikten önceki kayıt
        self.assertEqual(ck.denetle({**t, "surus": 15})["surus"], 15)
        for kotu in ({"surus": 0}, {"surus": True}, {"surus": "15"}, {"surus": 1e9}, {"surus": 15, "pin": None}):
            with self.assertRaises(ValueError):
                ck.denetle({**t, **kotu})


@unittest.skipIf(Web is None, "aiohttp kurulu değil")
class PinWeb(Web or unittest.TestCase):
    """Web'in kendi sınamaları yeniden koşmaz (load_tests)."""

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.c, self.s = self.app["cocuk"], self.app["surus_pin"]
        self.c.dosya_ac(self.k.name)
        self.pin, self.kotu = pinler()

    async def kur(self, dk=5, kilitli=True):
        s = await self.sahip()
        self.assertEqual((await self.post(s, "/api/cocuk/pin", {"pin": self.pin}))[0], 200)
        kod, d = await self.post(s, "/api/surus-pin/ayar", {"pin": self.pin, "dk": dk})
        self.assertEqual((kod, d.get("acik"), d.get("gerek")), (200, True, False), d)
        if kilitli:
            self.assertEqual((await self.post(s, "/api/surus-pin/kilitle"))[1]["gerek"], True)
        return s

    @contextlib.asynccontextmanager
    async def bas(self, w, t=1.0):
        """Gazı basılı tutan ekran."""
        async def f():
            while True:
                await w.send_json({"type": "drive", "t": t, "s": 0, "boost": True})
                await asyncio.sleep(0.03)
        g = asyncio.ensure_future(f())
        try:
            yield
        finally:
            g.cancel()

    async def durur(self, sn=0.4):
        """Bu süre boyunca gaz hiç çıkmaz."""
        for _ in range(int(sn / 0.02)):
            await asyncio.sleep(0.02)
            self.assertEqual(self.p.out_t, 0.0)

    async def test_pin_girilene_kadar_yurumez(self):
        s = await self.kur()
        async with self.ws(s) as w:
            async with self.bas(w):
                await self.durur()
                self.assertEqual(self.p.engel, sp.NEDEN)
                self.assertEqual((await self.post(s, "/api/surus-pin/ac", {"pin": self.kotu}))[0], 403)
                await self.durur(0.2)
                kod, d = await self.post(s, "/api/surus-pin/ac", {"pin": self.pin})
                self.assertEqual((kod, d["gerek"]), (200, False))
                await self.durur(0.3)                                    # basılı duran gaz aracı yürütmez
            async with self.bas(w, 0):
                await self.bekle(lambda: not self.p.birak)
            async with self.bas(w):
                await self.bekle(lambda: self.p.out_t > 0.03)

    async def test_start_acilmaz_stop_hep_calisir(self):
        s = await self.kur()
        async with self.ws(s) as w:
            await w.send_json({"type": "lock", "on": True})
            await self.bekle(lambda: self.p.locked)
            for m in ({"type": "lock", "on": False}, {"type": "lock"}, {"type": "power", "on": True}):
                await w.send_json(m)
            await asyncio.sleep(0.1)
            self.assertTrue(self.p.locked)
            self.p.toggle("lock")                                        # oyun kolu
            self.p.set_lock(False)                                       # kurulum sihirbazı
            self.assertTrue(self.p.locked)
            await self.post(s, "/api/surus-pin/ac", {"pin": self.pin})
            await w.send_json({"type": "lock", "on": False})
            await self.bekle(lambda: not self.p.locked)
            await self.post(s, "/api/surus-pin/kilitle")
            self.p.toggle("lock")
            self.assertTrue(self.p.locked)                               # kilitlemek PIN istemez
        await self.post(s, "/api/surus-pin/ac", {"pin": self.pin})
        self.y.basla(next(iter(self.y.sahipler())))
        self.assertFalse(self.p.locked)
        await self.post(s, "/api/surus-pin/kilitle")
        self.assertEqual((await self.post(self.telefon(), "/api/dur"))[0], 200)      # girişsiz STOP
        self.assertTrue(self.p.locked)

    async def test_stop_pin_beklemesinde_de_calisir(self):
        s = await self.kur()
        for _ in range(ck.HAK):
            await self.post(s, "/api/surus-pin/ac", {"pin": self.kotu})
        self.assertGreater(self.c.kilit_sn(), 0)
        await self.post(s, "/api/dur")
        self.assertTrue(self.p.locked)

    async def test_baska_yollardan_gaz_gitmez(self):
        """Oyun kolu, kendi giden kipler, misafir ve ikinci sahip telefonu aynı kapıdan geçer."""
        s = await self.kur()
        for kaynak in ("pad", "takip", "cizgi", "geri"):
            for t in (0.0, 0.0, 0.8, 0.8):
                self.p.command(kaynak, t, 0, True)
                await asyncio.sleep(0.03)
                self.assertEqual(self.p.out_t, 0.0, kaynak)
            self.p.release("deneme")
        for tel in (await self.sahip(), await self.misafir(s)):
            async with self.ws(tel) as w:
                async with self.bas(w, 0):
                    await asyncio.sleep(0.1)
                async with self.bas(w):
                    await self.durur()
            await asyncio.sleep(0.05)
        self.assertTrue(self.s.gerek())

    async def test_misafir_ve_cocuk_pin_ucuna_ulasamaz(self):
        s = await self.kur()
        m = await self.misafir(s)
        for tel in (m, self.telefon()):
            for yol, d in (("ac", {"pin": self.pin}), ("ayar", {"pin": self.pin, "dk": None}), ("kilitle", {})):
                self.assertIn((await self.post(tel, "/api/surus-pin/" + yol, d))[0], (401, 403))
            self.assertIn((await self.get(tel, "/api/surus-pin"))[0], (401, 403))
            self.assertEqual((await self.get(tel, "/surus-pin"))[0], 302)
        self.assertTrue(self.s.gerek())
        await self.post(s, "/api/misafir/bitir")
        self.assertEqual((await self.post(s, "/api/cocuk/basla", {"pin": self.pin, "hiz": 0, "gaz": "cok", "dakika": 5, "yer": "bu"}))[0], 200)
        self.assertFalse(self.s.gerek())                                 # çocuk modu kendi sınırıyla sürer
        self.assertEqual((await self.post(s, "/api/surus-pin/ayar", {"pin": self.pin, "dk": None}))[0], 403)
        self.assertEqual(self.c.surus, 5)

    async def test_misafirin_starti_ve_geri_ver(self):
        s = await self.kur(kilitli=False)
        m = await self.misafir(s)
        async with self.ws(m) as w:
            await w.send_json({"type": "stop"})
            await self.bekle(lambda: self.p.locked)
            await self.post(s, "/api/surus-pin/kilitle")
            await w.send_json({"type": "start"})
            await asyncio.sleep(0.1)
            self.assertTrue(self.p.locked)
            kod, d = await self.post(s, "/api/misafir/geri-ver")
            self.assertEqual((kod, d["hata"]), (409, "surus_pin"))
            self.assertTrue(self.p.locked)

    async def test_kaba_kuvvet_ortak_sayac(self):
        """İki uca aynı anda yağan denemeler tek hakkı paylaşır; bekleme her turda uzar, doğru PIN de bekler."""
        s = await self.kur()
        yol = ("/api/surus-pin/ac", "/api/surus-pin/ayar", "/api/cocuk/pin", "/api/cocuk/basla")
        g = [{"pin": self.kotu}, {"pin": self.kotu, "dk": None}, {"pin": "8264", "eski": self.kotu}, {"pin": self.kotu}]
        kodlar = [k for k, _ in await asyncio.gather(*[self.post(s, yol[i % 4], g[i % 4]) for i in range(16)])]
        self.assertLessEqual(set(kodlar), {403, 429})
        self.assertEqual(self.c.yanlis, ck.HAK)
        self.assertEqual((await self.post(s, "/api/surus-pin/ac", {"pin": self.pin}))[0], 429)
        once = self.c.kilit_sn()
        self.c.kilit = 0
        for _ in range(ck.HAK):
            await self.post(s, "/api/surus-pin/ac", {"pin": self.kotu})
        self.assertGreater(self.c.kilit_sn(), once)
        self.assertTrue(self.s.gerek())
        for d in ({}, {"pin": None}, {"pin": int(self.pin)}, {"pin": [self.pin]}, {"pin": self.pin + "0"}):
            self.c.kilit = self.c.yanlis = 0
            self.assertEqual((await self.post(s, "/api/surus-pin/ac", d))[0], 403)
        self.assertTrue(self.s.gerek())

    async def test_ayar_pinsiz_degismez(self):
        s = await self.sahip()
        self.assertEqual((await self.post(s, "/api/surus-pin/ayar", {"dk": 5}))[0], 409)       # önce PIN belirlenir
        self.assertEqual((await self.post(s, "/api/surus-pin/kilitle"))[0], 409)
        s = await self.kur()
        for d in ({"dk": None}, {"dk": None, "pin": self.kotu}):
            self.assertEqual((await self.post(s, "/api/surus-pin/ayar", d))[0], 403)
        for dk in (0, 1, True, "5", 5.0, 999, []):
            self.assertEqual((await self.post(s, "/api/surus-pin/ayar", {"pin": self.pin, "dk": dk}))[0], 400, dk)
        self.assertEqual((await self.post(s, "/api/surus-pin/ayar", {"pin": self.pin}))[0], 400)      # eksik alan "kapat" sayılmaz
        self.assertEqual(self.c.surus, 5)
        self.assertEqual((await self.post(s, "/api/surus-pin/ayar", {"pin": self.pin, "dk": None}))[1]["acik"], False)
        self.assertIsNone(self.p.telemetry()["surusPin"])
        self.assertNotIn("surus_pin", self.p.koruma.kilitler)

    async def test_ne_zaman_yeniden_sorar(self):
        s = await self.kur(kilitli=False)
        saat = self.s.saat = Saat(1000.0)
        self.s.son = saat.t
        saat.t += 299
        self.s.adim()
        self.assertFalse(self.s.gerek())
        self.p.v = 1.0
        saat.t += 400
        self.s.adim()
        self.assertFalse(self.s.gerek())                                 # hareket hâlinde kilitlenmez
        self.assertEqual((await self.post(s, "/api/surus-pin/kilitle"))[1].get("hata"), "hareket")
        self.p.v = 0.0
        self.p.out_t = 0.0
        saat.t += 299
        self.s.adim()
        self.assertFalse(self.s.gerek())                                 # süre son hareketten sayılır
        saat.t += 2
        self.s.adim()
        self.assertTrue(self.s.gerek())
        await self.post(s, "/api/surus-pin/ac", {"pin": self.pin})
        self.p.set_power(False)
        await self.bekle(self.s.gerek)                                   # araç kapandı
        await self.post(s, "/api/surus-pin/ac", {"pin": self.pin})       # kapalıyken girilir, açılışta yeniden sorulmaz
        self.p.set_power(True)
        await asyncio.sleep(0.1)
        self.assertFalse(self.s.gerek())

    async def test_yeniden_baslayinca_kilitli(self):
        s = await self.kur(kilitli=False)
        for _ in range(3):
            await self.post(s, "/api/surus-pin/ac", {"pin": self.kotu})
        self.c.diske()
        c = ck.Cocuk(self.p, self.y)
        c.dosya_ac(self.k.name)
        self.assertEqual((c.surus, c.yanlis), (5, 3))                    # yeniden başlatmak denemeleri sıfırlamaz
        self.assertTrue(sp.SurusPin(self.p, self.y, c).gerek())
        c.dosya.kapat()

    async def test_kayit_bozulursa_acik_kalmaz(self):
        await self.kur()
        self.c.diske()
        self.c.dosya.kapat()
        for y in self.c.dosya.yuva:
            y.write_text("{")
        c = ck.Cocuk(self.p, self.y)
        c.dosya_ac(self.k.name)
        c.adim()
        self.assertTrue(c.doldu)
        self.assertIn("cocuk", self.p.koruma.kilitler)
        c.dosya.kapat()

    async def test_unutulan_pin_yalniz_aractaki_kodla(self):
        s = await self.kur()
        self.assertEqual((await self.post(s, "/api/cocuk/sifirla", {"kod": "123456"}))[0], 409)
        self.y.kod_ac("654321")
        self.assertEqual((await self.post(s, "/api/cocuk/sifirla", {"kod": "111111"}))[0], 403)
        self.assertTrue(self.s.gerek())
        self.assertEqual((await self.post(s, "/api/cocuk/sifirla", {"kod": "654321"}))[0], 200)
        await asyncio.sleep(0.05)
        d = json.loads((await self.get(s, "/api/surus-pin"))[1])
        self.assertEqual((d["acik"], d["gerek"], d["pinVar"]), (False, False, False))
        self.assertNotIn("surus_pin", self.p.koruma.kilitler)

    async def test_pin_hicbir_yere_yazilmaz(self):
        satir = []
        h = logging.Handler()
        h.emit = lambda r: satir.append(r.getMessage())
        logging.disable(logging.NOTSET)
        kok = logging.getLogger()
        duzey = kok.level, logging.getLogger("zifyr").level
        kok.addHandler(h)
        kok.setLevel(logging.DEBUG)
        logging.getLogger("zifyr").setLevel(logging.DEBUG)
        try:
            s = await self.kur()
            await self.post(s, "/api/surus-pin/ac", {"pin": self.kotu})
            await self.post(s, "/api/surus-pin/ac", {"pin": self.pin})
        finally:
            kok.removeHandler(h)
            kok.setLevel(duzey[0])
            logging.getLogger("zifyr").setLevel(duzey[1])
            logging.disable(logging.CRITICAL)
        self.c.diske()
        kayit = json.dumps(self.app["cocuk"].dosya and json.loads(max(self.c.dosya.yuva, key=lambda y: y.stat().st_mtime if y.exists() else 0).read_text())["veri"])
        self.assertEqual(set(json.loads(kayit)["pin"]), {"tuz", "ozet"})
        for y in Path(self.k.name).glob("cocuk.?.json"):
            self.assertEqual(y.stat().st_mode & 0o077, 0)
        for x in (self.pin, self.kotu):
            for m in satir:
                self.assertNotIn(f"'{x}'", m)
                self.assertNotIn(f'"{x}"', m)
                self.assertNotIn(f" {x}", m)
            self.assertNotIn(f'"{x}"', kayit)
        self.assertEqual(set(self.p.telemetry()["surusPin"]), {"gerek", "bekle"})
        olay = self.app["teshis"].gunluk.olaylar
        self.assertIn("yanlis_pin", [o["ne"] for o in olay])
        self.assertNotIn(self.pin, json.dumps([o["kim"] for o in olay]))


def load_tests(loader, _, __):
    t = unittest.TestSuite([loader.loadTestsFromTestCase(Kayit)])
    if Web:
        t.addTests(PinWeb(ad) for ad in sorted(vars(PinWeb)) if ad.startswith("test_"))
    return t


if __name__ == "__main__":
    unittest.main()
