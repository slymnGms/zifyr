# -*- coding: utf-8 -*-
"""Erişim iletileri gerçek sunucuda: yalnız sahip, STOP aynı yoldan, rutin kestirmeden. Çalıştır:  python3 -m unittest tests.test_erisim_web"""
import unittest

from tests.test_kisayol import Kapi as _Kapi
import yetki


class Erisim(_Kapi):
    async def _sor(self, ws, d):
        await ws.send_json({"type": "erisim", **d})
        while (r := await ws.receive_json(timeout=5))["type"] != "erisimYanit":
            pass
        return r

    async def test_sahip_ws(self):
        await self.sahip()
        async with self.s.ws_connect(self.kok + "/ws", headers={"Origin": self.kok}) as ws:
            r = await self._sor(ws, {"is": "oku"})
            self.assertEqual(len(r["kademeler"]), 4)
            self.assertIn("far_ac", [k["id"] for k in r["komutlar"]])
            r = await self._sor(ws, {"is": "komut", "metin": "ileri git"})
            self.assertFalse(r["tamam"])
            r = await self._sor(ws, {"is": "komut", "metin": "dur"})
            self.assertTrue(r["tamam"] and self.p.locked)
            self.assertEqual(self.y.duran, {"sahip"})        # STOP düğmesiyle aynı: misafir kaldıramaz
            while (t := await ws.receive_json(timeout=5))["type"] != "telemetry":
                pass
            self.assertEqual(t["erisim"]["tepki"], 0)

    async def test_sayfa(self):
        async with self.s.get(self.kok + "/erisim", allow_redirects=False) as r:
            self.assertIn(r.status, (302, 401, 403))
        await self.sahip()
        async with self.s.get(self.kok + "/erisim") as r:
            self.assertEqual(r.status, 200)
            self.assertIn("erisim.js", await r.text())
        async with self.s.head(self.kok + "/erisim") as r:   # sayfa bağlantı kopunca yetkisini böyle sorar
            self.assertEqual(r.status, 200)
        for f in ("erisim.js", "erisim-cekirdek.js", "erisim.css"):
            async with self.s.get(self.kok + "/s/" + f) as r:
                self.assertEqual(r.status, 200, f)

    async def test_misafire_kapali(self):
        o = yetki.Oturum(yetki.MISAFIR, self.y.arac, tavan=0.2)
        self.assertFalse(self.y.mesaj_izinli(o, "erisim"))

    async def test_rutin_kestirmeden(self):
        self.assertIn((await self.post({"is": "rutin", "ad": "aksam"}))[0], (401, 403))
        await self.sahip()
        self.p.set_lock(True)
        kod, d = await self.post({"is": "rutin", "ad": "aksam"})
        self.assertEqual(kod, 200, d)
        self.assertTrue(self.p.head and self.p.locked)
        for ad in ("kapanis", "sarj", "x", None, ["aksam"]):
            self.assertEqual((await self.post({"is": "rutin", "ad": ad}))[0], 400)


del _Kapi
if __name__ == "__main__":
    unittest.main()
