# -*- coding: utf-8 -*-
"""Zifyr Yarış'ın araçtaki yarısı (yaris_bag.py): gerçek sürüş sunucusu (--sim donanımıyla) ve gerçek yarış sunucusu, ağ üzerinden.
Çalıştır:  python3 -m unittest tests.test_yaris"""
import argparse
import asyncio
import importlib.util
import json
import logging
import math
import sys
import tempfile
import time
import types
import unittest
from unittest import mock
from pathlib import Path

try:
    import aiohttp
    from aiohttp.test_utils import TestServer
except ImportError:
    raise unittest.SkipTest("aiohttp kurulu değil")

from tests.ortak import PI, ayar, zifyr

YARIS = Path(PI).resolve().parent / "yaris"
if not YARIS.is_dir():
    raise unittest.SkipTest("yaris klasörü bu kopyada yok")
sys.path.insert(0, PI)
sys.path.append(str(YARIS))                                  # sona: "arac" adı pi/arac.py'de kalır
bm = zifyr()
import guncelleme  # noqa: E402
import misafir as ms  # noqa: E402
import yaris_bag  # noqa: E402
import yetki as yt  # noqa: E402
from sunucu.etkinlik import SURUM, Etkinlik  # noqa: E402
from sunucu.pist import hazir_pist  # noqa: E402
from sunucu.sunucu import Sunucu  # noqa: E402


async def bekle(kosul, sure=10.0, ne=""):
    son = time.monotonic() + sure
    while not kosul():
        if time.monotonic() > son:
            raise AssertionError("beklenen olmadı: " + ne)
        await asyncio.sleep(0.02)


class Kopya(unittest.TestCase):
    def test_kopya_guncel(self):
        spec = importlib.util.spec_from_file_location("pi_kopya", YARIS / "arac" / "pi_kopya.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        self.assertEqual(m.eski(), [], "python3 -B yaris/arac/pi_kopya.py çalıştır")

    def test_guncelleme_paketi_tasir(self):
        self.assertTrue(guncelleme.kod_mu("yaris_bag.py"))
        self.assertTrue(guncelleme.kod_mu("yaris/ajan.py"))


class Telefon:
    """Yarış uygulaması kadar konuşan uç."""

    async def ac(self, oturum, url, **ilk):
        self.kutu, self.kimlik, self.anlik = [], None, None
        self.ws = await oturum.ws_connect(url)
        self.gorev = asyncio.ensure_future(self._oku())
        await self.yolla(tip="merhaba", surum=SURUM)
        await self.yolla(**ilk)
        await bekle(lambda: self.kimlik, ne="telefon katıldı")
        return self

    async def _oku(self):
        async for m in self.ws:
            d = json.loads(m.data)
            self.kutu.append(d)
            if d["tip"] == "hosgeldin" and d.get("kimlik"):
                self.kimlik = d["kimlik"]
            elif d["tip"] == "anlik":
                self.anlik = d

    async def yolla(self, **d):
        await self.ws.send_str(json.dumps(d))


class Bag(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        logging.disable(logging.CRITICAL)
        self.k = tempfile.TemporaryDirectory()
        self.istek, ms.ISTEK = ms.ISTEK, Path(self.k.name) / "eslestir.json"
        self.yaris = Sunucu(Etkinlik(kod="4821"))
        self.url = f"ws://127.0.0.1:{await self.yaris.ac('127.0.0.1', 0)}/ws"
        self.srv = None

    async def arac(self, degis=None, **ek):
        _, cfg = ayar(opsiyon=False)
        cfg["leds"]["transport"] = "esp32"
        if degis:
            degis(cfg)
        args = argparse.Namespace(sim=True, no_camera=True, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x480", fps=24, flip=False, port=8080,
                                  yetki_dosyasi=Path(self.k.name) / "yetki.json", **ek)
        self.app = bm.build_app(args, cfg)
        self.srv = TestServer(self.app)
        await self.srv.start_server()
        self.p, self.kok = self.app["pilot"], f"http://{self.srv.host}:{self.srv.port}"
        self.p.armed_at = 0
        self.y = self.app.get("yaris")
        if self.y:
            self.y.ajan.adaylar = lambda: [self.url]         # ağ araması yerine
        self.herkes = aiohttp.ClientSession()
        k = self.app["kapi"].y
        anahtar, _ = k._ekle(yt.Oturum(yt.SAHIP, k.arac)), None
        self.sahip = aiohttp.ClientSession(cookies={"zifyr_" + k.arac: anahtar}, cookie_jar=aiohttp.CookieJar(unsafe=True))
        self.bas = {"Origin": self.kok}

    async def asyncTearDown(self):
        for a in ("sahip", "herkes"):
            if getattr(self, a, None):
                await getattr(self, a).close()
        if self.srv:
            await self.srv.close()
        await self.yaris.kapat()
        ms.ISTEK = self.istek
        self.k.cleanup()
        logging.disable(logging.NOTSET)

    async def yolla(self, uc, d=None, o=None):
        async with (o or self.sahip).post(self.kok + "/api/yaris/" + uc, json=d or {}, headers=self.bas) as r:
            return r.status, await r.json()

    async def test_yalniz_sahip(self):
        await self.arac()
        for uc in ("katil", "ayril", "onay"):
            self.assertEqual((await self.yolla(uc, {"kod": "4821", "kim": "x", "tamam": True}, self.herkes))[0], 401)
        async with self.herkes.get(self.kok + "/api/yaris") as r:
            self.assertEqual(r.status, 401)
        self.assertIsNone(self.y.ajan.kod)

    async def test_sensorsuz_ve_sifreli_arac_nedenini_soyler(self):
        await self.arac(lambda c: c["donanim"].update(imu=False))
        kod, d = await self.yolla("katil", {"kod": "4821"})
        self.assertEqual(kod, 400)
        self.assertIn("sensör", d["metin"])
        self.assertIsNone(self.y.ajan.kod)
        self.assertIn("şifreli", yaris_bag.Yaris(self.p, self.app["cfg"], True, 1, sifreli=True).eksik)

    async def test_garaj_etkinlige_sokar_ama_surus_hakki_vermez(self):
        """garaj-sozlesme.md § 9"""
        await self.arac()
        org = await Telefon().ac(self.herkes, self.url, tip="kur", ad="Garaj", etkinlik="Deneme")
        kapi, ad = self.url.split(":")[2].split("/")[0], self.y.ajan.ad
        for kotu in ({"kod": "12", "sunucu": f"127.0.0.1:{kapi}"}, {"kod": "4821", "sunucu": f"8.8.8.8:{kapi}"}, {"kod": "4821", "sunucu": "127.0.0.1:x"}, {"kod": "4821"}, {}):
            self.p.yaris_garaj({"is": "katil", **kotu})
            self.assertIsNone(self.y.ajan.kod)
        self.p.yaris_garaj({"is": "katil", "kod": "4821", "sunucu": f"127.0.0.1:{kapi}", "ad": "Zifyr 1"})
        await bekle(lambda: org.anlik and org.anlik["araclar"] and org.anlik["araclar"][0]["bagli"], ne="yarışa bağlandı")
        self.assertEqual((self.y.ajan.ad, self.y.ajan.sabit), ("Zifyr 1", self.url))
        self.assertEqual(org.anlik["araclar"][0]["ad"], "Zifyr 1")
        once = dict(self.app["kapi"].y.oturumlar)
        self.p.yaris_garaj({"is": "surucu", "kim": "s1"})
        self.assertEqual(self.app["kapi"].y.oturumlar, once)             # yeni sürücü oturumu açılmadı
        self.p.yaris_garaj({"is": "ayril"})
        self.assertIsNone(self.y.ajan.kod)
        self.assertEqual(self.y.ajan.ad, ad)

    async def test_garaj_sahibin_girdigi_etkinlige_dokunmaz(self):
        await self.arac()
        self.y.ajan.katil("4821")
        self.p.yaris_garaj({"is": "katil", "kod": "1111", "sunucu": "127.0.0.1:9"})
        self.p.yaris_garaj({"is": "ayril"})
        self.assertEqual(self.y.ajan.kod, "4821")

    async def test_kapaliysa_uc_yok(self):
        await self.arac(lambda c: c.update(yaris={"acik": False}))
        self.assertIsNone(self.y)
        async with self.sahip.get(self.kok + "/api/yaris") as r:
            self.assertEqual(r.status, 404)

    async def test_yaris_yokken_surus_ayni(self):
        await self.arac()
        self.assertIsNone(self.p.tavan)
        self.p.tavan = 0.1                                   # misafir tavanı yerinde durur
        self.assertEqual(self.p._limit(False), 0.1)
        self.p.tavan = None
        self.assertEqual(self.p._limit(False), self.p.cfg["modes"][self.p.mode_i]["limit"])
        self.assertFalse(self.y.ajan.bagli)

    async def test_benzetimde_araci_yerine_koy(self):
        await self.arac()
        y = {"x": 1.0, "y": 2.0, "yon": 0.5}
        await bekle(lambda: self.y.konumcu.duruyor, ne="araç duruyor")

        async def koy(g):
            async with self.sahip.post(self.kok + "/benzetim/koy", json=g, headers=self.bas) as r:
                return r.status
        self.assertEqual(await koy(y), 400)                  # pist yok
        self.y.ajan.pist = hazir_pist("oval", 1.0)
        self.assertEqual(await koy({"x": "a"}), 400)
        self.assertEqual(await koy(y), 200)
        q = self.app["kapi"].y
        for yarisci in (True, False):                        # yarış sürücüsü koyabilir, davetle gelen misafir koyamaz
            with mock.patch.object(q, "gecerli", return_value=True):
                self.assertEqual(q.uc_izinli(types.SimpleNamespace(rol="misafir", kamera=True, yaris=yarisci), "POST", "/benzetim/koy"), yarisci)
        k = self.y.konumcu
        self.assertEqual((round(k.x, 2), round(k.y, 2), round(k.yon, 2), k.guvenilir), (1.0, 2.0, 0.5, True))

    async def test_konum_hatasi_surusu_durdurmaz(self):
        await self.arac()

        def boz(*a, **k):
            raise RuntimeError("deneme")
        self.y.konumcu.adim = boz
        await asyncio.sleep(0.2)
        self.assertIsNone(self.p.ariza)
        self.assertIsNone(self.y.secici.poz)

    async def test_katil_izin_kalkis_yeri_ve_yaris(self):
        await self.arac()
        self.y.ajan.profil.update(gercek=True, benzetim=False)
        self.p.assist = False
        org = await Telefon().ac(self.herkes, self.url, tip="kur", ad="Ada", etkinlik="Bahçe")
        ece = await Telefon().ac(self.herkes, self.url, tip="katil", kod="4821", ad="Ece", rol="surucu")
        await org.yolla(tip="pist", pist=hazir_pist("oval", 1.0), otomatik=False)
        self.assertEqual((await self.yolla("katil", {"kod": "48x"}))[0], 400)
        self.assertEqual((await self.yolla("katil", {"kod": "4821"}))[0], 200)
        self.assertTrue(self.p.assist)                       # yarışa katılınca çarpışma koruması açılır
        await bekle(lambda: org.anlik and org.anlik["araclar"] and org.anlik["araclar"][0]["bagli"], ne="araç lobide")
        a = org.anlik["araclar"][0]
        self.assertEqual((a["gercek"], a["surus"]), (True, "127.0.0.1:8080"))
        self.assertTrue(org.anlik["etkinlik"]["ayar"]["dusuk_mod"])      # ilk gerçek araç: en düşük hız modu

        # İzin sorusu telemetride: sahibin telefonu hangi ekranda olursa olsun görür
        ws = await self.sahip.ws_connect(self.kok + "/ws", headers=self.bas)
        tel = {}

        async def oku():
            async for m in ws:
                d = json.loads(m.data)
                if d["type"] == "telemetry":
                    tel.update(d)
        okur = asyncio.ensure_future(oku())
        await ece.yolla(tip="arac_sec", arac=a["kimlik"])
        await bekle(lambda: tel.get("yaris", {}).get("istek"), ne="istek telemetride")
        self.assertEqual(tel["yaris"]["istek"], [{"kim": ece.kimlik, "ad": "Ece"}])
        self.assertIsNone(org.anlik["araclar"][0]["surucu"])
        self.assertEqual((await self.yolla("onay", {"kim": ece.kimlik, "tamam": True}))[0], 200)
        await bekle(lambda: org.anlik["araclar"][0]["surucu"] == ece.kimlik, ne="Ece sürücü")
        await bekle(lambda: tel["yaris"]["istek"] == [], ne="istek kalktı")

        # Kalkış yeri: "Hazırım" demeden araç yerinde sayılmaz, deyince yerini oradan alır
        await org.yolla(tip="izgaraya")
        await bekle(lambda: org.anlik["etkinlik"]["durum"] == "izgara" and org.anlik["izgara"], ne="ızgara")
        g = org.anlik["izgara"][0]
        await asyncio.sleep(0.8)
        self.assertFalse(self.y.konumcu.guvenilir)
        await ece.yolla(tip="hazir", on=True)
        await bekle(lambda: self.y.konumcu.guvenilir and org.anlik["araclar"][0]["yerinde"], ne="araç kalkış yerini aldı")
        self.assertLess(math.hypot(self.y.konumcu.x - g["x"], self.y.konumcu.y - g["y"]), 0.01)

        # Geri sayımda gaz sıfır, yarışta en düşük modun payından çok değil
        async def gaz():
            while True:
                await ws.send_str(json.dumps({"type": "drive", "t": 1.0, "s": 0.0}))
                await asyncio.sleep(0.05)
        surer = asyncio.ensure_future(gaz())
        await org.yolla(tip="basla")
        await bekle(lambda: self.y.sinir.evre == "gerisayim", ne="geri sayım")
        self.p.inp["t"] = 0.0
        await asyncio.sleep(0.3)
        self.assertEqual(self.p.out_t, 0.0)
        surer.cancel()
        await asyncio.sleep(0.6)                             # geri sayımda basılı kalan gaz bırakılsın
        await bekle(lambda: self.y.sinir.evre == "yaris", 12, "yarış")
        for _ in range(4):                                   # komut akışı kesilmişti: araç, gaz bir kez bırakılmadan yürümez (Pilot.birak)
            await ws.send_str(json.dumps({"type": "drive", "t": 0.0, "s": 0.0}))
            await asyncio.sleep(0.05)
        surer = asyncio.ensure_future(gaz())
        x0, y0, enb = self.y.konumcu.x, self.y.konumcu.y, 0.0
        for _ in range(60):
            await asyncio.sleep(0.02)
            enb = max(enb, self.p.out_t)
        self.assertGreater(enb, 0.01)
        self.assertLessEqual(enb, self.p.cfg["modes"][0]["limit"] + 1e-6)
        self.assertGreater(math.hypot(self.y.konumcu.x - x0, self.y.konumcu.y - y0), 0.05)

        # Kırmızı bayrak durdurur; STOP her zaman üstte; ayrılınca sınır kalkar
        await org.yolla(tip="bayrak", renk="kirmizi")
        await bekle(lambda: self.p.out_t <= 0.0, 2, "kırmızı bayrakta gaz yok")
        self.assertFalse(self.y.konumcu.guvenilir)
        surer.cancel()
        async with self.herkes.post(self.kok + "/api/dur") as r:
            self.assertEqual(r.status, 200)
        self.assertTrue(self.p.locked)
        self.assertEqual((await self.yolla("ayril"))[1]["kod"], None)
        self.assertFalse(self.y.sinir.acik)
        self.assertIsNone(self.p.tavan)
        okur.cancel()
        await ws.close()

    async def _izinli(self, sir="s" * 43):
        """Etkinlik, araç ve sürmek isteyen Ece; sahip izin verdi."""
        await self.arac()
        org = await Telefon().ac(self.herkes, self.url, tip="kur", ad="Ada", etkinlik="Bahçe")
        ece = await Telefon().ac(self.herkes, self.url, tip="katil", kod="4821", ad="Ece", rol="surucu")
        await self.yolla("katil", {"kod": "4821"})
        await bekle(lambda: org.anlik and org.anlik["araclar"] and org.anlik["araclar"][0]["bagli"], ne="araç lobide")
        await ece.yolla(tip="arac_sec", arac=org.anlik["araclar"][0]["kimlik"], ozet=yt.ozet(sir))
        await bekle(lambda: self.y.katilim.durum()["istek"], ne="istek araçta")
        self.telefon = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))
        self.addAsyncCleanup(self.telefon.close)
        self.assertEqual((await self.yolla("giris", {"sir": sir}, self.telefon))[0], 403)       # izinden önce sır işe yaramaz
        self.assertEqual((await self.yolla("onay", {"kim": ece.kimlik, "tamam": True}))[0], 200)
        await bekle(lambda: org.anlik["araclar"][0]["surucu"] == ece.kimlik, ne="Ece sürücü")
        return org, ece, sir

    async def _ekran(self):
        ws, l = await self.telefon.ws_connect(self.kok + "/ws", headers=self.bas), []

        async def oku():
            async for m in ws:
                l.append(json.loads(m.data))
        self.addCleanup(asyncio.ensure_future(oku()).cancel)
        await bekle(lambda: any(x["type"] == "telemetry" for x in l), ne="telemetri")
        return ws, l

    async def test_izinli_surucu_misafir_olarak_surer(self):
        org, ece, sir = await self._izinli()
        self.assertNotIn(yt.ozet(sir), json.dumps(org.kutu))                                    # özet öbür telefonlara gitmez
        self.assertEqual((await self.yolla("giris", {"sir": "y" * 43}, self.telefon))[0], 403)
        self.assertEqual((await self.yolla("giris", {"sir": 5}, self.telefon))[0], 403)
        async with self.telefon.post(self.kok + "/api/yaris/giris", json={"sir": sir}, headers={"Origin": "http://baska.site"}) as r:
            self.assertEqual(r.status, 403)
        self.assertEqual((await self.yolla("giris", {"sir": sir}, self.telefon))[0], 200)
        y = self.app["kapi"].y
        self.assertEqual(len(y.sahipler()), 1)                                                  # sahip olmadı, diske yazılmadı
        self.assertNotIn("misafir", (Path(self.k.name) / "yetki.json").read_text())
        async with self.telefon.get(self.kok + "/api/oturum") as r:
            d = await r.json()
            self.assertEqual((d["rol"], d["yaris"]), ("misafir", True))
        for uc in ("katil", "ayril", "onay", "izin"):                                           # sahibin işleri kapalı
            self.assertEqual((await self.yolla(uc, {"ne": "geri-ver"}, self.telefon))[0], 403)
        ws, l = await self._ekran()
        self.assertEqual(l[0]["type"], "hello")
        t = next(x for x in l if x["type"] == "telemetry")
        self.assertFalse({"nav", "kayit", "nobet", "zones", "surusOzet", "misafir", "bakim"} & set(t))
        self.assertNotIn("istek", t["yaris"])
        # Kip, asistan ve kapatma işlemez; sürüş işler
        kip, asistan, guc = self.p.mode_i, self.p.assist, self.p.power.state
        for d in ({"type": "mode", "index": 2}, {"type": "assist"}, {"type": "power", "on": False}, {"type": "head"}, {"type": "service", "on": True}):
            await ws.send_json(d)
        await ws.send_json({"type": "drive", "t": 0.0, "s": 0.0})
        await ws.send_json({"type": "drive", "t": 0.6, "s": 0.0, "boost": True})
        await bekle(lambda: self.p.inp["t"] > 0.5, 1, "gaz araca geçti")
        self.assertEqual((self.p.mode_i, self.p.assist, self.p.power.state, self.p.inp["boost"]), (kip, asistan, guc, False))
        self.assertEqual(self.y.misafir(), {"ad": "Ece", "beklemede": False})
        # Kendi STOP'unu kaldırır, sahibininkini kaldıramaz; sahip geri verince sürer
        await ws.send_json({"type": "lock", "on": True})
        await bekle(lambda: self.p.locked, ne="STOP")
        await ws.send_json({"type": "lock", "on": False})
        await bekle(lambda: not self.p.locked, ne="START")
        async with self.sahip.post(self.kok + "/api/dur") as r:
            self.assertEqual(r.status, 200)
        await ws.send_json({"type": "lock", "on": False})
        await bekle(lambda: any(x["type"] == "uyari" for x in l), ne="neden söylendi")
        self.assertTrue(self.p.locked)
        self.assertTrue(self.y.misafir()["beklemede"])
        self.assertEqual((await self.yolla("izin", {"ne": "geri-ver"}))[1]["misafir"], {"ad": "Ece", "beklemede": False})
        self.assertFalse(self.p.locked)

    async def test_sahip_izni_geri_alir(self):
        org, ece, sir = await self._izinli()
        await self.yolla("giris", {"sir": sir}, self.telefon)
        ws, l = await self._ekran()
        self.assertEqual((await self.yolla("izin", {"ne": "bitir"}))[0], 200)
        await bekle(lambda: ws.closed, ne="bağlantı kesildi")
        self.assertEqual(ws.close_code, 4401)
        await bekle(lambda: org.anlik["araclar"][0]["surucu"] is None, ne="sunucuda da sürücü değil")
        self.assertTrue([x for x in ece.kutu if x["tip"] == "hata" and x["kod"] == "izin"])
        self.assertEqual((await self.yolla("giris", {"sir": sir}, self.telefon))[0], 403)       # eski sır geçmez

    async def test_birakinca_ve_ayrilinca_izin_biter(self):
        org, ece, sir = await self._izinli()
        await self.yolla("giris", {"sir": sir}, self.telefon)
        ws, _ = await self._ekran()
        self.assertEqual((await self.yolla("giris", {"sir": sir}, self.telefon))[0], 200)       # uygulama yeniden bağlandı: tek oturum kalır
        await bekle(lambda: ws.closed, ne="eski oturum kapandı")
        await asyncio.sleep(0.5)
        self.assertIsNotNone(self.y.misafir())
        await ece.yolla(tip="arac_birak")
        await bekle(lambda: self.app["kapi"].y.misafir() is None, ne="bırakınca bitti")
        async with self.telefon.get(self.kok + "/api/oturum") as r:
            self.assertIsNone((await r.json())["rol"])
        self.assertIsNone(self.y.izin)

        await ece.yolla(tip="arac_sec", arac=org.anlik["araclar"][0]["kimlik"], ozet=yt.ozet(sir))
        await bekle(lambda: self.y.katilim.durum()["istek"], ne="yeniden istedi")
        await self.yolla("onay", {"kim": ece.kimlik, "tamam": True})
        await self.yolla("giris", {"sir": sir}, self.telefon)
        self.assertIsNotNone(self.app["kapi"].y.misafir())
        await self.yolla("ayril")
        self.assertIsNone(self.app["kapi"].y.misafir())

    async def test_davetli_misafir_varken_izin_verilmez(self):
        await self.arac()
        y = self.app["kapi"].y
        y.davet_kullan(y.davet_yarat(0.2, "Hız 1", 5, False), "1.1.1.1")
        self.y.katilim.istekler["k1"] = {"ad": "Ece", "t": time.monotonic(), "ozet": "a" * 64}
        kod, d = await self.yolla("onay", {"kim": "k1", "tamam": True})
        self.assertEqual(kod, 409)
        self.assertIn("misafir", d["metin"])
        self.assertTrue(self.y.katilim.durum()["istek"])
        self.assertEqual((await self.yolla("onay", {"kim": "k1", "tamam": True, "benim": True}))[0], 200)      # sahip kendi aracına her zaman geçer
        self.assertIsNone(self.y.izin)

    async def test_sunucu_susarsa_izin_sonsuza_kalmaz(self):
        org, ece, sir = await self._izinli()
        await self.yolla("giris", {"sir": sir}, self.telefon)
        await self.yaris.kapat()
        o = self.y.izin["oturum"]
        self.assertLessEqual(o.bitis - self.app["kapi"].y.saat(), yt.YARISCI_SN)
        o.bitis = 0
        await bekle(lambda: self.app["kapi"].y.misafir() is None, ne="süre doldu")
        self.assertIsNone(self.y.misafir())
        self.assertEqual(self.y.cikan, ece.kimlik)

    async def test_etkinlikten_cikarilan_aracin_siniri_kalkar(self):
        await self.arac()
        org = await Telefon().ac(self.herkes, self.url, tip="kur", ad="Ada", etkinlik="Bahçe")
        await self.yolla("katil", {"kod": "4821"})
        await bekle(lambda: org.anlik and org.anlik["araclar"], ne="araç lobide")
        await bekle(lambda: self.y.sinir.acik, ne="ilk komut")
        await org.yolla(tip="cikar", kim=org.anlik["araclar"][0]["kimlik"])
        await bekle(lambda: self.y.ajan.kod is None, ne="çıkarıldı")
        self.assertFalse(self.y.sinir.acik)


class Gucler(Bag):
    """Yarış güçleri uçtan uca: iki gerçek araç yazılımı, gerçek yarış sunucusu, iki sürücü telefonu."""
    test_yalniz_sahip = test_sensorsuz_ve_sifreli_arac_nedenini_soyler = test_kapaliysa_uc_yok = test_yaris_yokken_surus_ayni = None
    test_konum_hatasi_surusu_durdurmaz = test_katil_izin_kalkis_yeri_ve_yaris = test_izinli_surucu_misafir_olarak_surer = test_sahip_izni_geri_alir = None

    async def iki_arac(self, **ayar):
        """Yarış sürüyor, iki araç da tam gazda. araclar: [Yaris]; telefonlar: [Telefon]"""
        self.org = org = await Telefon().ac(self.herkes_ac(), self.url, tip="kur", ad="Ada", etkinlik="Güç")
        self.l, self.tel = [], []
        for i, ad in enumerate(("Bir", "İki")):
            if i:
                self.addAsyncCleanup(self.srv.close)
                self.addAsyncCleanup(self.sahip.close)
                self.addAsyncCleanup(self.herkes.close)
            await self.arac()
            self.p.saha.var["pist_gucleri"] = True           # kamerasız denemede özellik kapalıdır; levhayı gören göz yerine kare() çağrılır
            self.assertEqual((await self.yolla("katil", {"kod": "4821"}))[0], 200)
            await bekle(lambda: org.anlik and sum(a["bagli"] for a in org.anlik["araclar"]) == i + 1, ne="araç lobide")
            t = await Telefon().ac(self.oturum, self.url, tip="katil", kod="4821", ad=ad, rol="surucu")
            await t.yolla(tip="arac_sec", arac=self.y.ajan.kimlik)
            await bekle(lambda: self.y.katilim.durum()["istek"] or t.anlik and t.anlik["sen"]["arac"], ne="istek")
            if self.y.katilim.durum()["istek"]:
                await self.yolla("onay", {"kim": t.kimlik, "tamam": True})
            await bekle(lambda: next(a for a in org.anlik["araclar"] if a["kimlik"] == self.y.ajan.kimlik)["surucu"] == t.kimlik, ne="sürücü")
            self.l.append(self.y)
            self.tel.append(t)
        await org.yolla(tip="pist", pist=hazir_pist("oval", 1.0), otomatik=False)
        await org.yolla(tip="ayar", hazir="guc", ayar={"tur_sayisi": 30, **ayar})
        await org.yolla(tip="izgaraya")
        await bekle(lambda: org.anlik["etkinlik"]["durum"] == "izgara" and org.anlik["izgara"], ne="ızgara")
        for t in self.tel:
            await t.yolla(tip="hazir", on=True)
        await bekle(lambda: all(a["yerinde"] for a in org.anlik["araclar"]), ne="araçlar yerinde")
        for y in self.l:
            y.pilot.assist = False                           # katılınca açıldı; masada sahte sensörler engel gösterir, burada denenen yarış sınırıdır
        await org.yolla(tip="basla")
        await bekle(lambda: all(y.sinir.evre == "yaris" for y in self.l), 14, "yarış")
        self.gaz, self.kayit = 0.0, [[], []]
        self.surer = asyncio.ensure_future(self._sur())
        self.addCleanup(self.surer.cancel)
        await asyncio.sleep(0.3)
        self.gaz = 1.0
        await bekle(lambda: all(y.pilot.out_t > 0.97 * self.tam(y) for y in self.l), 6, "iki araç da yarış payının tamamında")
        if org.anlik["yaris"]["sira"][0]["arac"] == self.l[0].ajan.kimlik:      # l[0] hep arkadaki: Yavaşlat önündekini vurur
            for x in (self.l, self.tel, self.kayit):
                x.reverse()

    @staticmethod
    def tam(y):
        """Güçsüz yarışta tam gazın çıkışı: yarış payı × en düşük kipin sınırı."""
        return y.sinir.taban * min(m["limit"] for m in y.pilot.cfg["modes"])

    def herkes_ac(self):
        self.oturum = aiohttp.ClientSession()
        self.addAsyncCleanup(self.oturum.close)
        return self.oturum

    async def _sur(self):
        while True:
            for i, y in enumerate(self.l):
                p = y.pilot
                p.inp.update(t=self.gaz, s=0.2)              # telefonun sürüş iletisinin yaptığı
                p.source, p.last_ws = "ws", time.monotonic()
                self.kayit[i].append((time.monotonic(), y.pilot.out_t, y.pilot.inp["s"], y.sinir.tavan))
            await asyncio.sleep(0.02)

    def levha(self, i, no):
        s, t = self.l[i].pilot.saha, time.monotonic()
        s.kare(t, [{"no": no, "x": 1.2, "y": 0.1}], t)

    def yuva(self, i):
        return next(z for z in self.org.anlik["yaris"]["sira"] if z["arac"] == self.l[i].ajan.kimlik)["yuva"]

    async def test_levha_guc_vurus_ve_yumusak_donus(self):
        await self.iki_arac()
        bir, iki = self.l
        once = self.tam(iki)
        self.levha(0, 43)
        await bekle(lambda: self.yuva(0) == ["yavas"], 3, "levhayı gören araç gücü aldı")
        t0 = time.monotonic()
        await self.tel[0].yolla(tip="guc", yuva=0, ad="yavas")
        await bekle(lambda: iki.sinir.guc.etki, 1, f"güç vurulan araca ulaştı; {[k.get('metin') for k in self.tel[0].kutu if k['tip'] == 'hata']} {self.org.anlik['etkinlik']['bayrak']}")
        self.assertLess(time.monotonic() - t0, 0.4)
        o = iki.sinir.guc.ozet(time.monotonic())
        self.assertEqual([x["ad"] for x in o], ["yavas"])
        self.assertEqual(iki.sinir.isik, "vuruldu")
        self.assertFalse(bir.sinir.guc.etki)
        await bekle(lambda: iki.pilot.out_t < once * 0.7, 2, "vurulan araç yavaşladı")
        await bekle(lambda: not iki.sinir.guc.etki, 4, "etki kendiliğinden bitti")
        await bekle(lambda: iki.pilot.out_t > once * 0.97, 3, "gaz geri açıldı")
        k = [x for x in self.kayit[1] if x[0] > t0]
        self.assertTrue(all(x[1] >= 0 for x in k), "güç frene dokunmaz")
        self.assertTrue(all(x[2] == 0.2 for x in k), "güç direksiyona dokunmaz")
        self.assertTrue(all(b[3] - a[3] <= 0.5 * (b[0] - a[0]) + 0.06 for a, b in zip(k, k[1:])), "tavan sıçramaz")
        sinir = iki.pilot.cfg["modes"][iki.pilot.mode_i]["limit"]
        self.assertTrue(all(x[1] <= sinir + 1e-6 for l in self.kayit for x in l))

    async def test_itki_hicbir_sinirin_ustune_cikmaz(self):
        await self.iki_arac()
        bir = self.l[0]
        bir.pilot.tavan = 0.05                               # misafir / çocuk tavanı
        await asyncio.sleep(0.3)
        self.levha(0, 44)
        await bekle(lambda: self.yuva(0) == ["it"], 3, "itki alındı")
        t0 = time.monotonic()
        await self.tel[0].yolla(tip="guc", yuva=0, ad="it")
        await bekle(lambda: "it" in bir.sinir.guc.etki, 1, "itki sürüyor")
        await asyncio.sleep(1.0)
        self.assertLessEqual(max(x[1] for x in self.kayit[0] if x[0] > t0), 0.05 + 1e-6)

    async def test_stop_kopma_ve_yinelenen_ileti(self):
        await self.iki_arac()
        bir, iki = self.l
        gelen, asil = [], iki.ajan._al

        async def al(d):
            gelen.append(json.loads(json.dumps(d)))
            await asil(d)
        iki.ajan._al = al
        self.levha(0, 43)
        await bekle(lambda: self.yuva(0) == ["yavas"], 3, "güç alındı")
        await self.tel[0].yolla(tip="guc", yuva=0)
        await bekle(lambda: iki.sinir.guc.etki, 1, "vuruldu")
        eski = next(d for d in reversed(gelen) if d["tip"] == "komut" and (d.get("guc") or {}).get("etki"))
        iki.pilot.locked = True
        await asyncio.sleep(0.15)
        self.assertFalse(iki.sinir.guc.etki, "STOP süren gücü keser")
        await asil(json.loads(json.dumps(eski)))             # aynı ileti yeniden
        self.assertFalse(iki.sinir.guc.etki, "yinelenen ileti etkisiz")
        sahte = json.loads(json.dumps(eski))
        sahte["guc"]["etki"][0]["no"] += 5000
        await asil(sahte)
        self.assertFalse(iki.sinir.guc.etki, "imzası tutmayan ileti etkisiz")
        await self.yaris.kapat()                             # sunucu gitti: birinci aracın sınırı kendi payında kalır, güç başlamaz
        await bekle(lambda: not bir.ajan.bagli, 3, "bağ koptu")
        await asyncio.sleep(1.6)
        self.assertEqual((bir.sinir.isik, bir.sinir.guc.etki), ("", {}))
        self.assertLessEqual(bir.sinir.tavan, bir.sinir.taban + 1e-6)


if __name__ == "__main__":
    unittest.main()
