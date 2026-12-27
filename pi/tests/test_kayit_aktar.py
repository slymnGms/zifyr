# -*- coding: utf-8 -*-
"""Kayıtları bilgisayara aktarma: yetki, bilet, duran araç şartı, kesilme, zip bütünlüğü, hiç silmeme. Web kısmı aiohttp ister.
Çalıştır:  python3 -m unittest tests.test_kayit_aktar"""
import asyncio
import io
import logging
import types
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import kara_kutu_bag as bag
import kayit_aktar as ka
from tests.ortak import Saat
from tests.test_kara_kutu import JPG, Ortam

try:
    import tests.test_misafir_web as mw                      # modül olarak: oradaki testler burada bir daha koşmasın
except unittest.SkipTest:
    mw = None


class Ag(unittest.TestCase):
    def test_yerel_mi(self):
        for a in ("192.168.1.20", "10.42.0.7", "172.16.3.1", "127.0.0.1", "169.254.3.4", "::1", "fe80::1%wlan0", "fd12::5", "::ffff:192.168.1.9"):
            self.assertTrue(ka.yerel_mi(a), a)
        for a in ("8.8.8.8", "::ffff:8.8.8.8", "2a00:1450::5", "", "ev", None):
            self.assertFalse(ka.yerel_mi(a), a)
        self.assertTrue(ka.yerel_mi("2a02:ff0:1:2::9", "2a02:ff0:1:2::1"))      # aynı /64 ev ağı
        self.assertFalse(ka.yerel_mi("2a02:ff0:1:3::9", "2a02:ff0:1:2::1"))
        self.assertFalse(ka.yerel_mi("8.8.8.8", "2a02:ff0:1:2::1"))


class Bilet(unittest.TestCase):
    def setUp(self):
        self.saat = Saat(10.0)
        self.a = ka.Aktar(types.SimpleNamespace(aktarma=None), types.SimpleNamespace(v=0.0, out_t=0.0, inp={"t": 0.0}), self.saat)

    def test_tek_kullanim_sure_oturum(self):
        ben, baska = object(), object()
        ad = self.a.bilet_ac(ben, [1])
        self.assertIsNone(self.a.bilet_al(ad, baska))
        self.assertIsNone(self.a.bilet_al("çalıntı", ben))
        self.assertEqual(self.a.bilet_al(ad, ben), [1])
        self.assertIsNone(self.a.bilet_al(ad, ben))
        ad = self.a.bilet_ac(ben, [1])
        self.saat.t += ka.BILET_SN
        self.assertIsNone(self.a.bilet_al(ad, ben))

    def test_duruyor(self):
        self.assertTrue(self.a.duruyor())
        for k in ({"v": 0.3}, {"v": -0.3}, {"out_t": 0.1}, {"inp": {"t": -0.2}}):
            with mock.patch.multiple(self.a.pilot, **k):
                self.assertFalse(self.a.duruyor(), k)


class Paket(Ortam):
    def kayitlar(self, n=2):
        k = self.kutu(once_s=1, sonra_s=1)
        for _ in range(n):
            self.sur(k, 2)
            k.olay("elle", self.saat.t)
            self.sur(k, 3)
        k.kapat()
        return self.zkk()

    def test_zip_saglam_ve_bozuk_kayit_otekileri_durdurmaz(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        ds = self.kayitlar()
        self.assertGreaterEqual(len(ds), 2)
        once = [(d.name, d.read_bytes()) for d in ds]
        sayac = []
        b = b"".join(ka.paket([("a", ds[0]), ("yok", self.kok / "yok.zkk"), ("b", ds[1])], bag.zip_doldur, sayac.append))
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            self.assertIsNone(z.testzip())
            ad = z.namelist()
            for k in ("a", "b"):
                self.assertIn(f"{k}/olcum.csv", ad)
                self.assertIn(f"{k}/olaylar.txt", ad)
            kare = next(x for x in ad if x.startswith("a/goruntu/"))
            self.assertEqual(z.read(kare), JPG)
            self.assertIn("yok", z.read("oku.txt").decode("utf-8-sig"))
        self.assertEqual(sayac, [1, 2, 3])
        self.assertEqual([(d.name, d.read_bytes()) for d in self.zkk()], once)      # araçta hiçbir şey değişmedi


if mw:
    class Uclar(unittest.IsolatedAsyncioTestCase):
        for _ad in ("telefon", "post", "get", "sahip", "davet", "misafir", "bekle"):
            locals()[_ad] = getattr(mw.Web, _ad)

        async def asyncSetUp(self):
            await mw.Web.asyncSetUp(self)
            self.akt = self.app["aktar"]
            self.kutu = self.akt.kutu
            self.kl = Path(self.k.name) / "kl"
            self.kl.mkdir()
            self.dosya = self.kl / "000001-elle.zkk"
            self.dosya.write_bytes(b"kayit")
            for h in (mock.patch.object(self.kutu.sd, "dosyalar", lambda *a, **k: [(1, "elle", self.dosya, 5)]), mock.patch.object(self.p, "v", 0.0)):
                h.start()
                self.addCleanup(h.stop)
            self.parca = 4
            self.eski, ka.PARCA = ka.PARCA, 1 << 16
            self.doldur = lambda zp, yol, on="": self._doldur(zp, on)

        async def asyncTearDown(self):
            ka.PARCA = self.eski
            await mw.Web.asyncTearDown(self)

        def _doldur(self, zp, on):
            for i in range(self.parca):
                zp.writestr(f"{on}goruntu/{i}.jpg", b"x" * 100_000)
                yield

        async def iste(self, s, idler=("sd-000001",), **h):
            return await self.post(s, "/kayit/aktar", {"idler": list(idler)}, **{"X-Zifyr": "1", **h})

        def sahte(self):
            """paket() içeriği denetlenebilir büyüklükte olsun."""
            asil = ka.paket
            h = mock.patch.object(ka, "paket", lambda ds, _d, il=lambda n: None: asil(ds, self.doldur, il))
            h.start()
            self.addCleanup(h.stop)

        async def test_yalniz_sahip(self):
            self.sahte()
            s = await self.sahip()
            m = await self.misafir(s)
            for kim in (self.telefon(), m):
                self.assertIn((await self.iste(kim))[0], (401, 403))
                self.assertIn((await self.get(kim, "/kayit/aktar/x"))[0], (401, 403, 302))
                self.assertIn((await self.post(kim, "/kayit/aktar/iptal", **{"X-Zifyr": "1"}))[0], (401, 403))
                self.assertIn((await self.get(kim, "/s/uc/model/zifyr_v3.json"))[0], (401, 403, 302))
            kod, d = await self.iste(s)
            self.assertEqual(kod, 200, d)
            self.assertIn((await self.get(m, d["adres"]))[0], (401, 403))       # sahibin bileti misafirde işlemez

        async def test_indirme_ve_tek_kullanim(self):
            self.sahte()
            s = await self.sahip()
            _, d = await self.iste(s)
            async with s.get(self.kok + d["adres"]) as r:
                self.assertEqual(r.status, 200)
                self.assertRegex(r.headers["Content-Disposition"], r'^attachment; filename="zifyr-kayitlar-[\d-]+\.zip"$')
                self.assertEqual(r.headers["Cache-Control"], "no-store")
                with zipfile.ZipFile(io.BytesIO(await r.read())) as z:
                    self.assertIsNone(z.testzip())
                    self.assertIn("zifyr-sd-000001-elle/goruntu/3.jpg", z.namelist())
            self.assertEqual((self.kutu.aktarma["durum"], self.kutu.aktarma["n"]), ("bitti", 1))
            self.assertEqual((await self.get(s, d["adres"]))[0], 410)
            self.assertEqual(self.dosya.read_bytes(), b"kayit")

        async def test_istek_denetimi(self):
            s = await self.sahip()
            self.assertEqual((await self.iste(s, **{"X-Zifyr": "0"}))[0], 403)
            self.assertEqual((await self.iste(s, **{"Origin": "http://kotu.example"}))[0], 403)
            self.assertEqual((await self.iste(s, []))[0], 400)
            self.assertEqual((await self.post(s, "/kayit/aktar", {"idler": "sd-000001"}, **{"X-Zifyr": "1"}))[0], 400)
            self.assertEqual((await self.iste(s, ["sd-000009", "../yetki.json", "sd-000001/../../x"]))[0], 404)

        async def test_ev_agi_disindan_ret(self):
            s = await self.sahip()
            with mock.patch.object(ka, "yerel_mi", lambda *a: False):
                self.assertEqual((await self.iste(s))[0], 403)

        async def test_yururken_baslamaz(self):
            s = await self.sahip()
            _, d = await self.iste(s)
            with mock.patch.object(self.akt, "duruyor", lambda: False):
                self.assertEqual((await self.iste(s))[0], 409)
                self.assertEqual((await self.get(s, d["adres"]))[0], 409)

        async def yarida(self, eylem, durum):
            """Bilgisayar okumayı bırakmışken aktarma kesilebiliyor mu, dosya yarım mı görünüyor?"""
            self.parca = 600
            self.sahte()
            s = await self.sahip()
            _, d = await self.iste(s)
            async with s.get(self.kok + d["adres"]) as r:
                await r.content.readexactly(1000)
                await self.bekle(lambda: self.akt.suruyor)
                await asyncio.sleep(0.3)
                self.assertEqual((await self.iste(s))[0], 409)                    # aynı anda tek aktarma
                await eylem(s)
                await self.bekle(lambda: not self.akt.suruyor)
                self.assertEqual(self.kutu.aktarma["durum"], durum)
                with self.assertRaises(Exception):
                    await r.read()
            self.assertEqual((await self.iste(s))[0], 200)                        # yeniden başlatılabilir

        async def test_iptal_keser(self):
            async def f(s):
                self.assertEqual((await self.post(s, "/kayit/aktar/iptal", **{"X-Zifyr": "1"}))[0], 200)
            await self.yarida(f, "iptal")

        async def test_surus_keser(self):
            async def f(_s):
                h = mock.patch.object(self.akt, "duruyor", lambda: False)
                h.start()
                await self.bekle(lambda: not self.akt.suruyor)
                h.stop()
            await self.yarida(f, "suruldu")

        async def test_uyuyan_bilgisayar_kilitlemez(self):
            async def f(_s):
                pass
            with mock.patch.object(ka, "TAKILMA_SN", 1.0):
                await self.yarida(f, "koptu")


if __name__ == "__main__":
    unittest.main()
