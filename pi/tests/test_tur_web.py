# -*- coding: utf-8 -*-
"""Tur araçları sunucuda: karşılaştırma adresleri yalnız sahibe ve duran araca açık, kalkış iletisi ekranlara hemen gider."""
import asyncio
import sys
import unittest
from unittest import mock

from tests import olcum_ornek as O
from tests.test_algi_web import Web as Taban
import yerler


class TurWeb(Taban):
    async def asyncSetUp(self):
        from pathlib import Path
        self.kl = Path(yerler.yol("~/.config/zifyr/olcum"))
        self.kl.mkdir(parents=True, exist_ok=True)
        O.yaz(self.kl / "s1.jsonl.gz", (lambda u: 2.0, lambda u: 1.5))
        self.addCleanup(lambda: (self.kl / "s1.jsonl.gz").unlink(missing_ok=True))
        await super().asyncSetUp()

    async def test_girissiz_kapali(self):
        for u in ("/tur/liste", "/tur/kiyas?a=s1:0&b=s1:1"):
            self.assertEqual((await self.iste("GET", u))[0], 401, u)

    async def test_liste_ve_kiyas(self):
        await self.giris()
        s, d = await self.iste("GET", "/tur/liste")
        self.assertEqual((s, len(d["surusler"][0]["turlar"])), (200, 2))
        s, d = await self.iste("GET", "/tur/kiyas?a=s1:0&b=s1:1")
        self.assertEqual(s, 200)
        self.assertGreater(d["fark"][-1], 1)
        s, d = await self.iste("GET", "/tur/kiyas?a=s1:0&b=../../x:1")
        self.assertEqual((s, d["hata"]), (422, "Kayıt bulunamadı"))
        self.p.v = 1.0
        self.assertEqual((await self.iste("GET", "/tur/liste"))[0], 409)

    async def test_olcum_modulu_yoksa_soylenir(self):
        yama = mock.patch.dict(sys.modules, {"olcum_kaydi": None})      # sonraki testlere kalmasın
        yama.start()
        self.addCleanup(yama.stop)
        await self.giris()
        s, d = await self.iste("GET", "/tur/liste")
        self.assertEqual((s, d["hata"]), (503, "Bu araçta sürüş ölçüm kaydı yok"))

    async def test_kalkis_iletisi(self):
        await self.giris()
        async with self.s.ws_connect(self.kok + "/ws", headers={"Origin": self.kok}) as ws:
            self.p.armed_at, self.p.locked = 0.0, False
            self.p.engel_nedeni = lambda *a, **k: None
            await ws.send_json({"type": "isaret", "is": "kalkisBasla"})
            evre = []

            async def dinle():
                while "sonecek" not in evre:
                    d = await ws.receive_json()
                    if d["type"] == "kalkis":
                        evre.append(d["evre"])
                    elif d["type"] == "isaretYanit":
                        self.fail(d)
            await asyncio.wait_for(dinle(), 10)
            self.assertEqual(evre, ["isik", "sonecek"])


for _ad in [a for a in dir(Taban) if a.startswith("test_") and a not in TurWeb.__dict__]:
    setattr(TurWeb, _ad, None)                               # yalnız kurulumu alınır
del Taban

if __name__ == "__main__":
    unittest.main()
