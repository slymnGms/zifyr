# -*- coding: utf-8 -*-
"""Grafik panelin sunucu sınaması: python3 -B laptop/test_panel.py"""
import asyncio
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import panel      # noqa: E402

CANLI = {"locked": False, "speed": 1.2, "sonars": [{"id": "F1", "d": 0.4, "st": "near"}], "battery": {"pct": 80, "state": "ok"}}


def masa(ad=None):
    with mock.patch.object(panel.m, "Baglanti"):
        k = panel.Masa()
    k.bag.canli, k.bag.son = None, ""
    if ad:
        k.isi.p, k.isi.ad = mock.Mock(**{"poll.return_value": None}), ad
    return k


class Kurallar(unittest.TestCase):
    def test_bilinmeyen_ve_kapali_is_yapilmaz(self):
        k = masa()
        with mock.patch.object(k.isi, "basla") as b:
            for d in ({"is": "calistir", "sekme": 9, "oge": 0}, {"is": "calistir", "sekme": 0, "oge": -1}, {"is": "calistir", "sekme": "0", "oge": 0}, {"is": "rm"}, {},
                      {"is": "calistir", "sekme": 0, "oge": 3}):      # sonuncusu: kart yokken "Gerçek kartlarla sür"
                k.islem(d)
            b.assert_not_called()

    def test_bekleten_neden_gorunur(self):
        k = masa("Mac’teki oyun")
        k.bag.canli = dict(CANLI, zones={"lock": ["motor sürücüsü açılıyor"]})
        self.assertEqual(k.durum()["tel"]["bekle"], "motor sürücüsü açılıyor")
        k.bag.canli = dict(CANLI, zones={"lock": ["ANA KART / CAN bağlantısı yok"]})
        self.assertEqual(k.durum()["tel"]["bekle"], "oyun bekleniyor")
        k.bag.canli = dict(CANLI, zones={"lock": []})
        self.assertIsNone(k.durum()["tel"]["bekle"])

    def test_surus_yalniz_canli_aracta(self):
        k = masa()
        k.islem({"is": "sur", "t": 0.5, "s": 0})
        self.assertIsNone(k.surus)
        k = masa("Köprü")
        k.bag.canli = CANLI
        k.islem({"is": "sur", "t": 0.5, "s": 0})
        self.assertIsNone(k.surus)
        k = masa("Benzetim")
        k.bag.canli = CANLI
        for t, s in ((2, 0), (0, -1.01), (None, 0), ("1", 0), (True, 0), (float("nan"), 0)):
            k.islem({"is": "sur", "t": t, "s": s})
            self.assertIsNone(k.surus)
        k.islem({"is": "sur", "t": 0.5, "s": -1})
        self.assertEqual(k.surus, (0.5, -1))

    def test_stop_surusu_siler_ve_her_an_gider(self):
        k = masa("Benzetim")
        k.bag.canli, k.surus, k.pencere = CANLI, (1, 0), ("sor", "?", mock.Mock())
        k.islem({"is": "stop"})
        self.assertIsNone(k.surus)
        k.bag.stop.assert_called()

    def test_kilit_yalniz_kapaliyken_acilir(self):
        k = masa("Benzetim")
        k.bag.canli = CANLI
        k.islem({"is": "basla-surus"})
        k.bag.yolla.assert_not_called()                      # "lock" değiştirir: açık aracı kilitlemesin
        k.bag.canli = dict(CANLI, locked=True)
        k.islem({"is": "basla-surus"})
        k.bag.yolla.assert_called_once_with({"type": "lock"})

    def test_bilinmeyen_deger_uydurulmaz(self):
        self.assertIsNone(masa().durum()["tel"])
        k = masa("Benzetim")
        k.bag.canli = {"locked": True}
        t = k.durum()["tel"]
        self.assertEqual((t["hiz"], t["pil"]["yuzde"], t["park"]), (None, None, {}))


class Sunucu(unittest.TestCase):
    def kos(self, f):
        from aiohttp.test_utils import TestClient, TestServer

        async def g():
            k = masa("Benzetim")
            k.bag.canli = CANLI
            async with TestClient(TestServer(panel.uygulama(k, "dogru"), host="127.0.0.1")) as c:
                await f(k, c, f"http://127.0.0.1:{c.port}")
        asyncio.run(g())

    def test_yabanci_giremez(self):
        async def f(k, c, kok):
            for yol, b in (("/ws?k=dogru", {}), ("/ws?k=dogru", {"Origin": "http://evil.test"}), ("/ws?k=yanlis", {"Origin": kok}), ("/ws", {"Origin": kok}), ("/", {"Host": "evil.test"})):
                self.assertEqual((await c.get(yol, headers=b)).status, 403, (yol, b))
            self.assertEqual((await c.get("/uc/%2e%2e/%2e%2e/arac.py")).status, 404)
        self.kos(f)

    def test_sayfanin_dosyalari_var(self):
        async def f(k, c, kok):
            for yol in ("/", "/p/panel.js", "/p/sahne.js", "/p/panel.css", "/uc/three.module.min.js", "/uc/model/zifyr_v3.glb"):
                self.assertEqual((await c.get(yol)).status, 200, yol)
        self.kos(f)

    def test_komut_kesilince_araca_gitmez(self):
        async def f(k, c, kok):
            w = await c.ws_connect("/ws?k=dogru", headers={"Origin": kok})
            await w.send_json({"is": "sur", "t": 0.5, "s": 0})
            await asyncio.sleep(0.15)
            self.assertTrue(k.bag.yolla.called)
            await asyncio.sleep(0.3)
            n = k.bag.yolla.call_count
            await asyncio.sleep(0.2)
            self.assertEqual(k.bag.yolla.call_count, n)
            await w.send_json({"is": "sur", "t": 0.5, "s": 0})
            await asyncio.sleep(0.05)
            await w.close()
            await asyncio.sleep(0.1)
            self.assertIsNone(k.surus)                       # sayfa kapandı
        self.kos(f)

    def test_stop_baska_istegi_beklemez(self):
        async def f(k, c, kok):
            k.isi.dur = lambda *a: time.sleep(0.8)
            w = await c.ws_connect("/ws?k=dogru", headers={"Origin": kok})
            await w.send_json({"is": "dur"})
            await asyncio.sleep(0.1)
            k.bag.stop.reset_mock()
            await w.send_json({"is": "stop"})
            await asyncio.sleep(0.2)
            k.bag.stop.assert_called()
            await w.close()
            await asyncio.sleep(0.8)
        self.kos(f)


if __name__ == "__main__":
    unittest.main()
