# -*- coding: utf-8 -*-
"""Çocuk modu ve ortak sürüş: çıkış kuralı (sahte saat) ve gerçek HTTP / websocket üzerinden yetki atlama denemeleri.
Çalıştır:  python3 -m unittest tests.test_cocuk"""
import asyncio
import json
import sys
import tempfile
import time
import types
import unittest

from tests.ortak import PI, Saat, ayar, zifyr

sys.path.insert(0, PI)
bm = zifyr()
import cocuk as ck  # noqa: E402
import ortak as ok  # noqa: E402
import yetki as yt  # noqa: E402

try:
    from tests.test_misafir_web import Web
    from aiohttp import WSMsgType as TUR
except unittest.SkipTest:
    Web = None


def pilot():
    """Çıkış kancasının gördüğü kadarı."""
    p = types.SimpleNamespace(esc_fwd=True, v=0.0, ariza=None, olculmemis=[], locked=False, engel=None, source="ws", birak=False, yumusak=0.0, notice=None,
                              assist=True, oz={"otomatik_fren": {"acik": True}}, koruma=types.SimpleNamespace(kilitler={}), dir_oran=lambda: 0.8,
                              yardim=types.SimpleNamespace(gaz=lambda out, p: out, direksiyon=lambda s: s, adim=lambda *a: None))
    p.release = lambda *a, **k: setattr(p, "source", None)
    return p


class Yet:
    def __init__(self):
        self.arac, self.oturumlar, self.surucu, self.saat = "zfr", {}, None, None

    def misafir(self):
        return None

    def birak(self, *a, **k):
        return False

    def bitir(self, o, neden):
        o.bitti = neden

    def gecerli(self, o):
        return o.bitti is None

    def sahipler(self):
        return [o for o in self.oturumlar.values() if o.rol == yt.SAHIP]


class CocukCikis(unittest.TestCase):
    def setUp(self):
        self.p, self.y, self.s = pilot(), Yet(), Saat()
        self.c = ck.Cocuk(self.p, self.y, self.s)

    def sur(self, t, sn, v=0.0):
        self.p.v, x = v, []
        for _ in range(int(round(sn / 0.02))):
            self.s.t += 0.02
            x.append(self.p.yardim.gaz(t, self.p))
        return x

    def test_kapaliyken_hicbir_sey_degismez(self):
        for t in (1.0, 0.4, -0.45, 0.0):
            self.assertEqual(self.sur(t, 0.1)[-1], t)

    def test_tavan_iki_yonde_ve_yumusak(self):
        for hiz, gaz in ((0, "yumusak"), (2, "cok")):
            self.c.mod = None
            self.sur(0, 0.1)
            self.c.basla(hiz, gaz, 5, None)
            x = self.sur(1.0, 3)
            self.assertAlmostEqual(max(x), ck.HIZ[hiz])
            self.assertLess(max(b - a for a, b in zip([0] + x, x)), ck.HIZ[hiz] * 0.021 / ck.GAZ_SN[gaz])
            self.assertAlmostEqual(self.sur(-1.0, 3)[-1], -ck.HIZ[hiz])
            self.assertEqual(self.sur(0.0, 0.02)[-1], 0.0)               # bırakınca hemen kesilir

    def test_hicbir_komutu_buyutmez(self):
        self.c.basla(2, "yumusak", 5, None)
        for t in (0.0, 0.03, 0.1, -0.05, 0.22, 1.0, -1.0):
            for v in (0.0, 1.0):
                for x in self.sur(t, 1.5, v):
                    self.assertLessEqual(abs(x), abs(t) + 1e-9)

    def test_fren_kisilmaz(self):
        self.c.basla(0, "cok", 5, None)
        self.sur(1.0, 3)
        self.assertEqual(self.sur(-0.6, 0.02, v=1.0), [-0.6])

    def test_sure_bitince_kilit_ve_uzatma(self):
        self.c.basla(1, "yumusak", 5, None)
        self.s.t += 301
        self.p.yardim.adim(0, 0, self.p)
        self.assertTrue(self.c.doldu)
        self.assertEqual(self.p.koruma.kilitler, {"cocuk": ck.METIN})
        self.assertEqual(self.sur(1.0, 1)[-1], 0.0)
        self.assertGreater(self.p.yumusak, 0)
        self.c.uzat(5)
        self.assertEqual((self.p.koruma.kilitler, self.p.birak, self.c.kalan()), ({}, True, 300))

    def test_kapatip_acmak_cikarmaz(self):
        with tempfile.TemporaryDirectory() as k:
            self.c.dosya_ac(k)
            self.c.basla(1, "cok", 10, "abcd")
            self.s.t += 200
            self.p.yardim.adim(0, 0, self.p)
            self.c.dosya.kapat()
            y = Yet()
            y.oturumlar["h"] = o = yt.Oturum(yt.SAHIP, "zfr", "abcd")
            d = ck.Cocuk(pilot(), y, self.s)
            d.dosya_ac(k)
            self.assertLessEqual(d.kalan(), 400)
            self.assertGreater(d.kalan(), 300)
            self.assertEqual(d.kim(o).rol, yt.MISAFIR)
            d.dosya.kapat()
            for f in d.dosya.yuva:                                       # iki yuva da bozuk: açık kapı yok
                f.write_text("{")
            e = ck.Cocuk(pilot(), Yet(), self.s)
            e.dosya_ac(k)
            e.adim()
            self.assertTrue(e.mod and e.doldu)
            e.dosya.kapat()                                              # yazan iş parçacığı klasör silinirken çalışmasın


class OrtakKural(unittest.TestCase):
    """gaz = sürücü × (1 − fren); direksiyon = sürücü + en çok beşte bir."""

    def setUp(self):
        self.p, self.y, self.s = pilot(), Yet(), Saat()
        self.o = ok.Ortak(self.p, self.y, self.s)
        self.y.sinir = None
        self.sahip, self.yar = [types.SimpleNamespace(oturum=yt.Oturum(r, "zfr")) for r in (yt.SAHIP, yt.YARDIMCI)]

    def komut(self, fren=0.0, yon=0.0, bag=None):
        return self.o.komut(bag or self.yar, fren, yon)

    def test_yardimci_yokken_degismez(self):
        self.assertEqual((self.p.yardim.gaz(0.5, self.p), self.p.yardim.direksiyon(0.3)), (0.5, 0.3))

    def test_gaz_yalniz_azalir(self):
        self.o.al(self.yar)
        for v, esc in ((0.0, True), (2.0, True), (-1.0, False)):
            self.p.v, self.p.esc_fwd = v, esc
            for t in (1.0, 0.3, 0.0, -0.2, -0.45):
                once = None
                for f in (0.0, 0.3, 0.6, 0.94, 1.0):
                    self.assertTrue(self.komut(f))
                    x = self.p.yardim.gaz(t, self.p)
                    if esc and v > 0.05:
                        self.assertLessEqual(x, t + 1e-9)                # ileri: çıkış yalnız frene doğru gider
                    else:
                        self.assertLessEqual(abs(x), abs(t) + 1e-9)
                        self.assertGreaterEqual(x * t, 0)                # duran ya da geri giden araca ters yönde güç yok
                    self.assertTrue(once is None or x <= once + 1e-9 or t < 0 and not (esc and v > 0.05))
                    once = x

    def test_formul_ve_tam_fren(self):
        self.o.al(self.yar)
        self.komut(0.5)
        self.assertAlmostEqual(self.p.yardim.gaz(0.4, self.p), 0.2)
        self.komut(1.0)
        self.assertEqual(self.p.yardim.gaz(0.4, self.p), 0.0)
        self.p.v = 1.0
        self.assertEqual(self.p.yardim.gaz(0.4, self.p), -ok.FREN)
        self.assertEqual(self.p.yardim.gaz(-0.7, self.p), -0.7)          # sürücünün ya da asistanın sert freni zayıflamaz

    def test_gecersiz_komut_gelmemis_sayilir(self):
        self.o.al(self.yar)
        self.komut(0.5)
        for f, y in ((-1, 0), (1.5, 0), (None, 0), ("1", 0), (True, 0), (float("nan"), 0), (0, 5), (0, None), (0, float("inf"))):
            self.assertFalse(self.komut(f, y), (f, y))
        self.assertEqual(self.o.fren, 0.5)
        self.s.t += 0.6
        self.p.yardim.gaz(0.4, self.p)
        self.assertEqual(self.o.durum, "koptu")

    def don(self, s, sn=1.0, yon=0.0):
        for _ in range(int(sn / 0.02)):
            self.s.t += 0.02
            self.komut(0, yon)
            x = self.p.yardim.direksiyon(s)
        return x

    def test_direksiyon_kucuk_ve_sinirli(self):
        self.o.al(self.yar)
        self.p.yardim.direksiyon(0)
        self.s.t += 0.02
        self.komut(0, 1.0)
        self.assertLess(self.p.yardim.direksiyon(0.0), 0.03)             # sıçramaz
        self.assertAlmostEqual(self.don(0.0, yon=1.0), ok.DUZELT)
        self.assertLess(self.don(-0.5, yon=1.0), 0)                      # sürücü her zaman daha güçlü
        self.assertAlmostEqual(self.don(0.75, yon=1.0), 0.8)             # hıza göre kısılan açı aşılmaz
        self.assertAlmostEqual(self.don(0.1, yon=0.0), 0.1)
        self.p.source = None                                             # süren yok: düzeltme de yok
        self.assertAlmostEqual(self.don(0.0, yon=1.0), 0.0)
        self.p.source, self.p.locked = "ws", True
        self.assertEqual(self.don(0.0, yon=1.0), 0.0)

    def test_kopunca_durur_birak_bas_ister(self):
        self.o.al(self.yar)
        self.p.v = 1.0
        self.s.t += 0.51
        self.assertEqual(self.p.yardim.gaz(0.4, self.p), -ok.FREN)
        self.assertEqual((self.o.ozet()["durum"], self.p.birak), ("koptu", True))
        self.assertFalse(self.komut(0.0))
        self.p.birak = False
        self.o.al(self.yar)
        self.assertTrue(self.p.birak)

    def test_sahip_her_an_alir_davetli_alamaz(self):
        self.o.al(self.yar)
        self.o.al(self.sahip)
        self.assertFalse(self.komut(1.0))
        self.komut(0.0, bag=self.sahip)
        with self.assertRaises(yt.Hata):
            self.o.al(self.yar)
        self.o.bitir()
        self.assertEqual((self.p.yardim.gaz(0.4, self.p), self.o.ozet()), (0.4, None))


@unittest.skipIf(Web is None, "aiohttp kurulu değil")
class CocukWeb(Web or unittest.TestCase):
    """Web'in kendi sınamaları yeniden koşmaz (load_tests)."""

    async def kur(self, yer="bu", **k):
        s = await self.sahip()
        self.assertEqual((await self.post(s, "/api/cocuk/pin", {"pin": "7391"}))[0], 200)
        kod, d = await self.post(s, "/api/cocuk/basla", {"pin": "7391", "hiz": 0, "gaz": "yumusak", "dakika": 5, "yer": yer, **k})
        self.assertEqual(kod, 200, d)
        return s

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.app["cocuk"].dosya_ac(self.k.name)

    async def test_cocugun_telefonu_sahip_degil(self):
        s = await self.kur()
        self.assertIn("cocuk.js", (await self.get(s, "/"))[1])
        for r in self.app.router.resources():
            yol = r.canonical
            if yol.startswith("/s") or yol in {"/", "/giris", "/api/oturum", "/api/dur", "/api/esles", "/api/davet/kullan", "/api/ortak/kullan", "/api/yaris/giris", "/api/cikis",
                                              "/ws", "/api/cocuk", "/api/cocuk/bitir", "/api/cocuk/uzat", "/api/cocuk/sifirla"}:
                continue
            for kod, _ in (await self.get(s, yol), await self.post(s, yol)):
                self.assertIn(kod, (302, 401, 403), yol)
        self.assertEqual((await self.post(s, "/api/cikis"))[0], 403)
        self.assertIn('"cocuk": true', (await self.get(s, "/api/oturum"))[1].replace('":true', '": true'))
        self.assertIsNotNone(self.app["cocuk"].mod)
        async with self.ws(s) as w:
            for d in ({"type": "mode", "index": 2}, {"type": "assist"}, {"type": "power", "on": False}, {"type": "service"}, {"type": "kumanda", "ne": "oku"}, {"type": "cocuk"}):
                await w.send_json(d)
            await w.send_json({"type": "drive", "t": 0, "s": 0})
            await self.bekle(lambda: any(b.notr for b in self.kapi.baglar))
            self.assertEqual((self.p.mode_i, self.p.service, self.p.assist), (0, False, True))
            async def bas():
                while True:
                    await w.send_json({"type": "drive", "t": 1, "s": 0, "boost": True})
                    await asyncio.sleep(0.05)
            g = asyncio.ensure_future(bas())
            await self.bekle(lambda: self.p.out_t > 0.03)
            en = 0
            for _ in range(80):
                await asyncio.sleep(0.02)
                en = max(en, self.p.out_t)
            g.cancel()
            self.assertLessEqual(en, ck.HIZ[0] + 1e-9)
            self.assertEqual(self.app["ortak"].suren(), "cocuk")

    async def test_acik_baglanti_yetkisini_kaybeder(self):
        s = await self.sahip()
        await self.post(s, "/api/cocuk/pin", {"pin": "7391"})
        async with self.ws(s) as w:
            await self.bekle(lambda: self.kapi.baglar)
            bag = next(iter(self.kapi.baglar))
            await self.post(s, "/api/cocuk/basla", {"pin": "7391", "hiz": 0, "gaz": "cok", "dakika": 5, "yer": "bu"})
            self.assertTrue(await self.kapi.sahip_mesaj(bag, "mode", {"type": "mode", "index": 2}))
            while True:                                                  # w.close_code'a bakılmaz: karşı uç hemen kapanınca aiohttp onu 1006 yapıyor
                m = await w.receive()
                if m.type in (TUR.CLOSE, TUR.CLOSED, TUR.ERROR):
                    break
            self.assertEqual((m.type, m.data), (TUR.CLOSE, 4401))

    async def test_pin_kaba_kuvvet_ve_cikis(self):
        s = await self.kur()
        kodlar = await asyncio.gather(*[self.post(s, "/api/cocuk/bitir", {"pin": f"{i:04d}"}) for i in range(12)])
        self.assertLessEqual({k for k, _ in kodlar}, {403, 429})
        self.assertEqual(self.app["cocuk"].yanlis, ck.HAK)                # aynı anda gelenler de hakkı aşamaz
        self.assertEqual((await self.post(s, "/api/cocuk/bitir", {"pin": "7391"}))[0], 429)      # doğru PIN de bekler
        for d in ({}, {"pin": None}, {"pin": 7391}, {"pin": ["7391"]}):
            self.assertNotEqual((await self.post(s, "/api/cocuk/bitir", d))[0], 200)
        self.app["cocuk"].kilit = 0
        self.assertEqual((await self.post(s, "/api/cocuk/bitir", {"pin": "7391"}))[0], 200)
        self.assertNotIn("cocuk.js", (await self.get(s, "/"))[1])

    async def test_pin_kurallari(self):
        s = await self.sahip()
        for p in ("1234", "0000", "12", "12345", "12a4", 7391, None):
            self.assertEqual((await self.post(s, "/api/cocuk/pin", {"pin": p}))[0], 400, p)
        self.assertEqual((await self.post(s, "/api/cocuk/basla", {"hiz": 0, "gaz": "cok", "dakika": 5, "yer": "bu"}))[0], 409)
        self.assertEqual((await self.post(s, "/api/cocuk/pin", {"pin": "7391"}))[0], 200)
        self.assertEqual((await self.post(s, "/api/cocuk/pin", {"pin": "8462"}))[0], 403)        # eski PIN'siz değişmez
        self.assertEqual((await self.post(s, "/api/cocuk/pin", {"pin": "8462", "eski": "7391"}))[0], 200)
        for d in ({"hiz": 1.0}, {"hiz": 9}, {"hiz": -1}, {"gaz": []}, {"gaz": "tam"}, {"dakika": 500}, {"dakika": 5.0}, {"yer": "x"}):
            self.assertEqual((await self.post(s, "/api/cocuk/basla", {"pin": "8462", "hiz": 0, "gaz": "cok", "dakika": 5, "yer": "bu", **d}))[0], 400, d)
        self.assertNotIn("8462", json.dumps(self.app["cocuk"].pin))

    async def test_unutulan_pin_yalniz_aractaki_kodla(self):
        s = await self.kur()
        self.assertEqual((await self.post(s, "/api/cocuk/sifirla", {"kod": "123456"}))[0], 409)
        self.y.kod_ac("654321")
        self.assertEqual((await self.post(s, "/api/cocuk/sifirla", {"kod": "111111"}))[0], 403)
        self.assertEqual((await self.post(s, "/api/cocuk/sifirla", {"kod": "654321"}))[0], 200)
        self.assertIsNone(self.app["cocuk"].mod)

    async def test_cocuk_sahibin_stopunu_kaldiramaz(self):
        s = await self.kur()
        s2 = await self.sahip()
        async with self.ws(s) as w:
            await self.post(s2, "/api/dur")
            await w.send_json({"type": "start"})
            await asyncio.sleep(0.15)
            self.assertTrue(self.p.locked)
        await self.post(s2, "/api/misafir/bitir")                         # oturum kapansa da telefon sahip olmaz
        self.assertIn("cocuk.js", (await self.get(s, "/"))[1])
        self.assertEqual((await self.get(s, "/api/misafir"))[0], 403)

    async def test_misafir_cocuk_ekrani_gorur(self):
        s = await self.kur("misafir")
        m = await self.misafir(s, mod=2)
        self.assertIn("cocuk.js", (await self.get(m, "/"))[1])
        self.assertEqual((await self.get(m, "/api/cocuk"))[0], 403)
        self.assertIn('"cocuk": false', (await self.get(m, "/api/oturum"))[1].replace('":false', '": false'))      # PIN kutusu yalnız verilen telefonda
        async with self.ws(m) as w:
            for i in range(60):
                await w.send_json({"type": "drive", "t": 0.5 if i > 3 else 0, "s": 0})       # önce boş gaz: basılı gelen gaz sürdürmez
                await asyncio.sleep(0.05)
                if self.app["ortak"].suren():
                    break
            self.assertEqual(self.app["ortak"].suren(), "cocuk")
        self.assertEqual((await self.post(m, "/api/cocuk/uzat", {"pin": "7391", "dakika": 20}))[0], 403)

    # ---- ortak sürüş ----
    async def yardimci(self, s):
        d = (await self.post(s, "/api/ortak/davet"))[1]["davet"]["baglanti"]
        y = self.telefon()
        self.assertEqual((await self.post(y, "/api/ortak/kullan", {"davet": d.split("#y=")[1]}))[0], 200)
        z = self.telefon()
        self.assertEqual((await self.post(z, "/api/ortak/kullan", {"davet": d.split("#y=")[1]}))[0], 403)      # tek kullanım
        return y

    def yws(self, s):
        return s.ws_connect(self.kok.replace("http", "ws", 1) + "/ws/yardim", headers={"Origin": self.kok})

    async def test_yardimci_yalniz_yardim_eder(self):
        s = await self.sahip()
        y = await self.yardimci(s)
        self.assertIn("yardim.js", (await self.get(y, "/"))[1])
        for yol in ("/api/ortak", "/api/misafir", "/api/cocuk", "/stream.mjpg", "/ayrintili", "/ortak", "/ws"):
            self.assertIn((await self.get(y, yol))[0], (302, 403), yol)
        for yol in ("/api/ortak/bitir", "/api/ortak/davet", "/api/misafir/geri-ver", "/api/cocuk/bitir"):
            self.assertEqual((await self.post(y, yol))[0], 403, yol)
        o = self.app["ortak"]
        async with self.yws(y) as w:
            await w.send_json({"type": "al"})
            await self.bekle(lambda: o.durum == "bagli")
            for d in ({"type": "drive", "t": 1, "s": 1}, {"type": "start"}, {"type": "geriAl"}, {"type": "mode", "index": 2}, {"type": "yardim", "fren": -5, "yon": 0}, [1], "x"):
                await w.send_json(d)
            await w.send_json({"type": "yardim", "fren": 0, "yon": 0})
            await asyncio.sleep(0.1)
            self.assertEqual((self.p.source, self.p.out_t, self.p.mode_i, o.fren), (None, 0.0, 0, 0.0))
            self.assertEqual(self.y.sur(next(iter(self.kapi.baglar)), 1, 0), "yetki")
            await w.send_json({"type": "stop"})
            await self.bekle(lambda: self.p.locked)
            await w.send_json({"type": "start"})
            await asyncio.sleep(0.1)
            self.assertTrue(self.p.locked)
        await self.bekle(lambda: o.durum == "koptu")
        self.assertEqual((await self.post(s, "/api/ortak/bitir"))[0], 200)
        with self.assertRaises(Exception) as h:                           # davetlinin girişi de biter
            await self.yws(y)
        self.assertEqual(h.exception.status, 401)

    async def test_baska_siteden_yardim_baglantisi(self):
        s = await self.sahip()
        import aiohttp
        with self.assertRaises(aiohttp.WSServerHandshakeError) as h:
            await s.ws_connect(self.kok.replace("http", "ws", 1) + "/ws/yardim", headers={"Origin": "http://kotu.example"})
        self.assertEqual(h.exception.status, 403)

    async def test_surerken_yavaslatma_ve_kopma(self):
        s, o = await self.sahip(), self.app["ortak"]
        y, fren = await self.yardimci(s), 0.0
        async with self.ws(s) as w, self.yws(y) as h:
            await h.send_json({"type": "al"})
            await w.send_json({"type": "drive", "t": 0, "s": 0})
            sussun = False

            async def bas():
                while True:
                    await w.send_json({"type": "drive", "t": 1, "s": 0})
                    if not sussun:
                        await h.send_json({"type": "yardim", "fren": fren, "yon": 0})
                    await asyncio.sleep(0.05)
            g = asyncio.ensure_future(bas())
            try:
                tam = self.p.cfg["modes"][0]["limit"]
                await self.bekle(lambda: self.p.out_t > tam * 0.95)
                fren = 0.5
                await self.bekle(lambda: abs(self.p.out_t - tam / 2) < 0.01)
                self.assertEqual(o.ozet()["surucu"], "sahip")
                sussun = True
                await self.bekle(lambda: o.durum == "koptu" and self.p.out_t <= 0)
                await self.post(s, "/api/ortak/bitir")
                await asyncio.sleep(0.2)
                self.assertLessEqual(self.p.out_t, 0)                     # gaz basılıyken kendiliğinden kalkmaz
            finally:
                g.cancel()


def load_tests(loader, _, __):
    t = unittest.TestSuite(loader.loadTestsFromTestCase(x) for x in (CocukCikis, OrtakKural))
    if Web:
        t.addTests(CocukWeb(ad) for ad in sorted(vars(CocukWeb)) if ad.startswith("test_"))
    return t


if __name__ == "__main__":
    unittest.main()
