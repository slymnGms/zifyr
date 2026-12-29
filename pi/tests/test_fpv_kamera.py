# -*- coding: utf-8 -*-
"""FPV kaputu (fpv_kamera.py): CSI girişi, tanıtım ancak kare akarken, donan ve kopan kamera, eski istemci.
Çalıştır:  /usr/bin/python3 -m unittest tests.test_fpv_kamera"""
import argparse
import asyncio
import copy
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

PI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PI))
import zifyr as bm  # noqa: E402
import fpv_kamera as F  # noqa: E402
import konfor_sim  # noqa: E402
import ozellik  # noqa: E402
import yan_kamera as Y  # noqa: E402
from koruma import AYAR, Goruntu  # noqa: E402
from tests.ortak import ayar as temel  # noqa: E402

try:
    import aiohttp
    import misafir as ms
    from aiohttp.test_utils import TestServer
    HAZIR = True
except ImportError:
    HAZIR = False
NODE = shutil.which("node")
SOL = {"Num": 0, "Id": "/base/rp1/i2c@88000/imx708@1a"}
SAG = {"Num": 1, "Id": "/base/rp1/i2c@80000/imx708@1a"}


def ayar(fpv=True, yan=True, **k):
    c = copy.deepcopy(bm.DEFAULTS)
    c["opsiyon"].update(yan_kamera=yan, fpv_kaput=fpv)
    c.update(k)
    return c


class Giris(unittest.TestCase):
    def test_varsayilan_kapali(self):
        self.assertIs(bm.DEFAULTS["opsiyon"]["fpv_kaput"], False)
        self.assertIsNone(F.ac(copy.deepcopy(bm.DEFAULTS)))
        self.assertIsNone(F.sahte(copy.deepcopy(bm.DEFAULTS), None))
        self.assertFalse(ozellik.ozellikler(ayar(False))["koltuk_kamerasi"]["acik"])
        self.assertTrue(ozellik.ozellikler(ayar())["koltuk_kamerasi"]["acik"])

    def test_kartlara_bildirilmez(self):
        o = ayar(yan=False)["opsiyon"]
        self.assertEqual((bm.opsiyon_bit(o), bm.opsiyon_ek(o)), (0, []))

    def test_yan_aynalar_etkilenmez(self):
        with mock.patch.object(Y, "usb_portlari", lambda: {"/dev/video4": 1, "/dev/video6": 2}):
            for fpv in (False, True):
                self.assertEqual(set(Y.ac(ayar(fpv), None)), {"sol", "sag"})
            self.assertEqual(Y.ac(ayar(yan=False), None), {})
        self.assertEqual(set(Y.yerler(ayar())), {"yan_sol", "yan_sag"})

    def test_on_kamera_fpv_girisini_almaz(self):
        self.assertEqual(F.on_icin(ayar(), [SOL, SAG]), [0])
        self.assertEqual(F.on_icin(ayar(False), [SOL, SAG]), [0, 1])

    def test_kamera_girisinden_bulunur(self):
        """O girişte kamera yoksa öbür girişteki kamera koltuk görüntüsü diye açılmaz."""
        acilan = []
        with mock.patch.object(F, "csi_listesi", lambda: [SOL]), mock.patch.object(F, "CsiKamera", lambda no, a, ver: acilan.append(no)), self.assertLogs("zifyr", "WARNING"):
            k = F.ac(ayar())
            time.sleep(0.2)
            k.close()
        self.assertEqual(acilan, [])

    def test_yanlis_ayar_reddedilir(self):
        for k in ({"fps": 200}, {"giris": ""}, {"en": True}, {"yer": {"fov": 200}}, {"yer": {"x": 1}}, {"bilinmeyen": 1}):
            with self.assertRaises(ValueError, msg=k):
                F.ayar(ayar(fpv_kamera=k))


class Kaynak:
    def __init__(self, ver):
        self.ver, self.kapandi = ver, False

    def close(self):
        self.kapandi = True


class Tanitim(unittest.TestCase):
    """Tanıtım kararı: gerçek zaman beklenmez, saat elle ilerler."""

    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        self.t = [100.0]
        self.k = F.FpvKamera(F.ayar(ayar()), Kaynak, saat=lambda: self.t[0], sus_s=60)
        self.addCleanup(self.k.close)

    def gec(self, sn, akiyor=True, duruyor=True):
        d = False
        for _ in range(round(sn / 0.2)):
            self.t[0] += 0.2
            if akiyor:
                self.k.kare_t = self.t[0]
            d = self.k.adim(duruyor) or d
        return d

    def test_akmadan_tanitilmaz(self):
        self.assertFalse(self.gec(5, akiyor=False))
        self.assertIsNone(self.k.selam())
        self.assertFalse(self.gec(1.6))
        self.assertIsNone(self.k.selam())
        self.assertTrue(self.gec(1.0))
        s = self.k.selam()
        self.assertEqual((s["cam"], s["goz"]), ("fpv", "fpv"))
        self.assertEqual(set(s["mercek"]), {"y", "z", "egim", "fov", "oran"})
        for ad in ("cam", "goz"):                            # iPhone (Yol.swift FpvModulu.gecerli) yalnız kısa harf dizisini kabul eder
            self.assertRegex(s[ad], r"^[A-Za-z]{1,15}$")

    def test_kopunca_geri_alinir_surerken_yer_degistirmez(self):
        self.gec(3)
        self.assertTrue(self.gec(2, akiyor=False, duruyor=False))      # kopma sürerken de hemen bildirilir
        self.assertIsNone(self.k.selam())
        self.assertFalse(self.gec(10, duruyor=False))                  # geri geldi ama araç gidiyor
        self.assertIsNone(self.k.selam())
        self.assertTrue(self.gec(0.4))
        self.assertIsNotNone(self.k.selam())

    def test_tek_tuk_kare_tanitmaz(self):
        for _ in range(6):
            self.gec(1.0)
            self.gec(2.0, akiyor=False)
        self.assertIsNone(self.k.selam())

    def test_once_gaz_kesilir_sonra_kaynak_degisir(self):
        self.assertGreater(F.KOP_S, AYAR["goruntu"]["donuk_sn"])


class Yeniden(unittest.TestCase):
    def test_susan_kamera_kapatilip_yeniden_acilir(self):
        acilan = []

        def ac(ver):
            acilan.append(Kaynak(ver))
            return acilan[-1]
        with self.assertLogs("zifyr", "WARNING"):
            k = F.FpvKamera(F.ayar(ayar()), ac, sus_s=0.15, bekle_s=0.05)
            son = time.monotonic() + 5
            while len(acilan) < 2 and time.monotonic() < son:
                time.sleep(0.01)
            k.close()
        self.assertGreaterEqual(len(acilan), 2)
        self.assertTrue(all(q.kapandi for q in acilan))


class Donma(unittest.TestCase):
    """koruma.Goruntu: fpv gözü ön kamerayla aynı kurala uyar, ön kameranın kuralı değişmez."""

    def kos(self, goz):
        g = Goruntu(AYAR["goruntu"])
        t, kare, iz = 0.0, 0.0, []
        for i in range(200):
            t += 0.02
            if t < 2.0:
                kare = t
            g.bak(t, "tel", goz)
            g.tik(t, lambda kim, yon: kare if yon == goz else None, False)
            iz.append(g.donuk)
        return iz

    def test_ayni_kural(self):
        self.assertEqual(self.kos("fpv"), self.kos("on"))
        i = self.kos("fpv").index(True)
        self.assertAlmostEqual((i + 1) * 0.02, 2.5, delta=0.06)


class Kamera:
    """konfor_sim.YapayKamera'nın çizmeyen eşi (Pillow istemez): saniyede 20 küçük kare."""
    yerler = []

    def __init__(self, pilot, size=None, fps=20, arka=False, yer=None):
        Kamera.yerler.append(yer)
        self.frame, self.kare_t, self.cond, self.acik = None, None, threading.Condition(), True
        threading.Thread(target=self._kos, daemon=True).start()

    def _kos(self):
        while self.acik:
            with self.cond:
                self.frame, self.kare_t = b"\xff\xd8" + bytes(2000) + b"\xff\xd9", time.monotonic()
                self.cond.notify_all()
            time.sleep(0.05)

    def wait(self, timeout=1.0):
        with self.cond:
            self.cond.wait(timeout)
            return self.frame

    def close(self):
        self.acik = False


@unittest.skipUnless(HAZIR, "aiohttp yok")
class Web(unittest.IsolatedAsyncioTestCase):
    FPV = True

    async def asyncSetUp(self):
        logging.disable(logging.CRITICAL)
        self.k = tempfile.TemporaryDirectory()
        d = Path(self.k.name)
        self.y = [mock.patch.object(konfor_sim, "YapayKamera", Kamera), mock.patch.object(ms, "ISTEK", d / "e.json"), mock.patch.dict(os.environ, {"ZIFYR_VERI": str(d / "veri")})]
        for y in self.y:
            y.start()
        _, cfg = temel(opsiyon=False)
        cfg["opsiyon"].update(yan_kamera=True, fpv_kaput=self.FPV)
        args = argparse.Namespace(sim=True, sim_kamera=True, no_camera=False, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x480", fps=24, flip=False,
                                  yetki_dosyasi=d / "yetki.json")
        self.app = bm.build_app(args, cfg)
        self.p = self.app["pilot"]
        self.srv = TestServer(self.app)
        await self.srv.start_server()
        self.kok = f"http://{self.srv.host}:{self.srv.port}"
        self.s = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))
        self.app["kapi"].y.kod_ac("123456")
        async with self.s.post(self.kok + "/api/esles", json={"kod": "123456"}, headers={"Origin": self.kok}) as r:
            self.assertEqual(r.status, 200)
        self.ws = await self.s.ws_connect(self.kok + "/ws", headers={"Origin": self.kok})
        self.selamlar, self.tel, self.goz, self.gaz = [], {}, None, 0.0
        self.isler = [asyncio.ensure_future(self.oku()), asyncio.ensure_future(self.sur())]

    async def asyncTearDown(self):
        for i in self.isler:
            i.cancel()
        await self.ws.close()
        await self.s.close()
        await self.srv.close()
        for y in self.y:
            y.stop()
        self.k.cleanup()
        logging.disable(logging.NOTSET)

    async def oku(self):
        async for m in self.ws:
            d = json.loads(m.data)
            if d.get("type") == "hello":
                self.selamlar.append(d)
            elif d.get("type") == "telemetry":
                self.tel = d

    async def sur(self):
        while True:
            m = {"type": "drive", "t": self.gaz, "s": 0.0}
            await self.ws.send_json({**m, "goz": self.goz} if self.goz else m)
            await asyncio.sleep(0.05)

    async def bekle(self, f, sn=15):
        son = time.monotonic() + sn
        while time.monotonic() < son:
            if x := f():
                return x
            await asyncio.sleep(0.02)
        self.fail("süre doldu")

    async def izle(self, kam):
        async with self.s.get(f"{self.kok}/stream.mjpg?cam={kam}", timeout=aiohttp.ClientTimeout(total=None)) as r:
            self.assertEqual(r.status, 200)
            async for _ in r.content.iter_any():
                pass

    async def durum(self, kam):
        async with self.s.get(f"{self.kok}/stream.mjpg?cam={kam}") as r:
            return r.status


class Takili(Web):
    async def sim(self, durum):
        await self.ws.send_json({"type": "fpvSim", "durum": durum})

    async def tanit(self):
        return await self.bekle(lambda: self.selamlar and self.selamlar[-1].get("fpv") and self.selamlar[-1])

    async def test_akinca_tanitilir_sag_ayna_gorunmez(self):
        await self.bekle(lambda: self.selamlar)
        self.assertNotIn("fpv", self.selamlar[0])            # ilk karşılama: daha akmadı
        self.assertEqual(await self.durum("fpv"), 404)       # ön kameranın görüntüsü koltuk diye verilmez
        s = await self.tanit()
        self.assertEqual(s["fpv"]["mercek"]["fov"], 102.0)
        self.assertIs(s["yanKamera"]["sag"], False)
        self.assertEqual(await self.durum("sag"), 404)
        self.assertEqual(await self.durum("fpv"), 200)

    async def test_kopunca_on_kameraya_donus_eski_ekran_etkilenmez(self):
        await self.tanit()
        n = len(self.selamlar)
        await self.sim("kop")
        await self.bekle(lambda: len(self.selamlar) > n)
        self.assertNotIn("fpv", self.selamlar[-1])           # yeni karşılama: koltuk ön kameraya döner
        self.assertIs(self.selamlar[-1]["camera"], True)
        self.assertEqual((await self.durum("fpv"), await self.durum("on")), (404, 200))
        # Eski istemci: karşılamadaki fazlalığı okumaz, "on" der ve hiç kesilmez
        self.isler.append(asyncio.ensure_future(self.izle("on")))
        self.goz = "on"
        await asyncio.sleep(2.5)
        self.assertFalse(self.p.koruma.goruntu.donuk)
        await self.sim("iyi")
        await self.tanit()                                   # araç duruyor: geri gelir

    async def test_koltuk_surerken_donarsa_gaz_kesilir(self):
        await self.tanit()
        self.isler += [asyncio.ensure_future(self.izle("fpv")), asyncio.ensure_future(self.izle("on"))]
        self.goz, g = "fpv", self.p.koruma.goruntu
        await asyncio.sleep(2.0)
        self.assertFalse(g.donuk)
        self.assertTrue(self.app["fpv"].yayinda)
        await self.sim("don")
        await self.bekle(lambda: g.donuk, 5)
        self.assertEqual(self.p.koruma.sinir(1.0), 0.0)
        await self.bekle(lambda: "fpv" not in self.selamlar[-1], 5)
        self.assertTrue(g.donuk)                             # kaynak değişene kadar gaz kesik kalır
        self.goz = "on"                                      # telefon ön kameraya döndü, o akıyor
        await self.bekle(lambda: not g.donuk, 5)
        self.assertEqual(self.p.koruma.sinir(1.0) > 0, True)

    async def test_gizlilik_koltuk_kamerasini_da_kapatir(self):
        await self.tanit()
        self.p.gizlilik.ayarla(True)
        self.assertTrue(self.app["fpv"].gizli)
        self.assertIsNone(self.app["fpv"].frame)
        self.assertIsNone(await asyncio.get_running_loop().run_in_executor(None, self.app["fpv"].wait, 0.1))


class Takisiz(Web):
    FPV = False

    async def test_takili_degilse_hicbir_yerde_yok(self):
        await self.bekle(lambda: self.selamlar)
        await asyncio.sleep(3)
        self.assertEqual(len(self.selamlar), 1)
        self.assertNotIn("fpv", self.selamlar[0])
        self.assertIsNone(self.app["fpv"])
        self.assertEqual(await self.durum("fpv"), 404)


del Web                                                      # ortak kurulum, kendi testi yok


class Cizim(unittest.TestCase):
    def test_yapay_goruntu_modulun_gozunden_cizilir(self):
        """Pillow'lu ortamda (/usr/bin/python3): kare gerçekten çıkar, ölçüleri modülünkidir."""
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("Pillow yok")
        c = ayar()
        p = types.SimpleNamespace(cfg=c, v=0.0, head=False, konfor=None)
        k = F.sahte(c, p)
        self.addCleanup(k.close)
        self.assertEqual(k.wait(10)[:2], b"\xff\xd8")
        self.assertEqual(k.kaynak.k.geometri["fov"], 102.0)


@unittest.skipUnless(NODE, "node yok")
class Tani(unittest.TestCase):
    def test_fpv_yan_aynalari_etkilemez(self):
        js = (PI / "static/surus-tani.js").read_text(encoding="utf-8")
        govde = re.search(r"  const yk = hello\?\.yanKamera.*?\n(?=  // Düşme)", js, re.S).group(0)
        kod = ("const satir = (ad, de, alt = '', uy = false) => ({ ad, de, alt, uy });\nconst f = (hello) => {" + govde + "return [...yanKam, ...koltukKam]; };\n"
               "const o = { fpv_kaput: true }, yk = { sol: true, sag: true };\n"
               "console.log(JSON.stringify([f({ yanKamera: yk, opsiyon: o, fpv: { cam: 'fpv' } }), f({ yanKamera: yk, opsiyon: o }), f({ yanKamera: { sol: true, sag: false }, opsiyon: {} }), f({ yanKamera: null, opsiyon: {} }), f(null)]))")
        r = subprocess.run([NODE, "-e", kod], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        akan, susan, fpvsiz, yok, selamsiz = json.loads(r.stdout)
        self.assertEqual([(x["ad"], x["de"], x["uy"]) for x in akan], [("Yan kameralar", "Tamam", False), ("Koltuk kamerası", "Tamam", False)])
        self.assertEqual((susan[1]["de"], susan[1]["uy"]), ("Görüntü yok", True))
        self.assertEqual([(x["de"], x["uy"]) for x in fpvsiz], [("Sağ yok", True)])
        self.assertEqual((yok, selamsiz), ([], []))

    def test_listenin_her_satirina_yer_var(self):
        """Panelde satır yeri sayılıdır: GPS, eğim, teker, ön, park, iki yan, koltuk ve düşme birlikte takılıyken sonuncusu düşmesin."""
        t = (PI / "static/index.html").read_text(encoding="utf-8")
        self.assertGreaterEqual(len(set(re.findall(r"{{ (cz\.\d+)\.ad }}", t))), 9)


if __name__ == "__main__":
    unittest.main()
