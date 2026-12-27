# -*- coding: utf-8 -*-
"""Eğitim sayfasının sunucusu gerçek HTTP ve websocket üzerinden: basılı onay, STOP, yetki, sınıf, dersler, arıza oyunu.
aiohttp ister; yoksa atlanır.   python3 -m unittest tests.test_egitim"""
import asyncio
import json
import time
import unittest

try:
    import aiohttp
except ImportError:
    raise unittest.SkipTest("aiohttp kurulu değil")

from tests import test_misafir_web as taban
import kosu

UZUN = {"bloklar": [{"b": "isik", "renk": "mavi"}, {"b": "ileri", "cm": 500}, {"b": "geri", "cm": 300}]}
KISA = {"bloklar": [{"b": "isik", "renk": "beyaz"}, {"b": "bekle", "sn": 1}]}


class Egitim(taban.Web):
    for _ad in [a for a in dir(taban.Web) if a.startswith("test_")]:
        locals()[_ad] = None
    del _ad

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.e, self.isler = self.app["egitim"], []
        self.p.assist = True
        await self.bekle(lambda: self.p.esp is not None and self.p.esp.wheel_speed() is not None)

    async def asyncTearDown(self):
        for g in self.isler:
            g.cancel()
        await super().asyncTearDown()

    async def bekle(self, kosul, sn=10):                       # yüklü makinede de sonucu beklesin; durma süreleri (dursun) ayrıca sınırlıdır
        await super().bekle(kosul, sn)

    async def bag(self, s):
        w = await s.ws_connect(self.kok.replace("http", "ws", 1) + "/ws/egitim", headers={"Origin": self.kok})
        w.son, w.yanit = {}, asyncio.Queue()

        async def oku():
            async for m in w:
                d = json.loads(m.data)
                if d["type"] == "egitim":
                    w.son = d
                else:
                    w.yanit.put_nowait(d)
        self.isler.append(asyncio.ensure_future(oku()))
        return w

    async def iste(self, w, **d):
        await w.send_json(d)
        return (await asyncio.wait_for(w.yanit.get(), 3))["neden"]

    def tut(self, w):
        async def f():
            while True:
                await w.send_json({"is": "nabiz"})
                await asyncio.sleep(0.1)
        g = asyncio.ensure_future(f())
        self.isler.append(g)
        return g

    async def yuru(self, w, **d):
        self.assertIsNone(await self.iste(w, **{"is": "bas", "tur": "blok", "program": UZUN, **d}))
        g = self.tut(w)
        await self.bekle(lambda: self.p.v > 0.15, 5)
        return g

    async def dursun(self, neden):
        await self.bekle(lambda: self.e.kosu is None, 2)
        self.assertIn(neden, self.e.son["sonuc"]["neden"])
        await self.bekle(lambda: self.p.out_t <= 0 and abs(self.p.v) < 0.05, 5)
        self.assertIsNone(self.y.misafir())
        self.assertIsNone(self.y.surucu)

    # ---- koşu ----
    async def test_program_biter_isik_kalir(self):
        s = await self.sahip()
        w = await self.bag(s)
        self.assertIsNone(await self.iste(w, **{"is": "bas", "tur": "blok", "program": KISA}))
        self.tut(w)
        o = self.y.misafir()
        self.assertTrue(o.program and not o.kamera)
        self.assertLessEqual(o.tavan, self.p.cfg["modes"][0]["limit"])
        await self.bekle(lambda: self.e.kosu is None, 5)
        self.assertEqual(self.e.son["sonuc"]["neden"], "Program bitti")
        isik = self.app["kapi"].program.isik
        self.assertEqual(set(isik.renk), {"v", "hood"})
        self.e.isik_son = time.monotonic()
        await self.bekle(lambda: not isik.renk)

    async def test_dugme_birakilinca_durur(self):
        s = await self.sahip()
        w = await self.bag(s)
        await self.yuru(w)
        self.assertLessEqual(self.p.out_t, self.p.cfg["modes"][0]["limit"] + 1e-6)
        await w.send_json({"is": "birak"})
        await self.dursun("Düğme bırakıldı")
        self.assertEqual(self.app["kapi"].program.isik.renk, {})

    async def test_nabiz_susunca_durur(self):
        w = await self.bag(await self.sahip())
        g = await self.yuru(w)
        g.cancel()
        t0 = time.monotonic()
        await self.dursun("Düğme bırakıldı")
        self.assertLess(self.e.son["gecen"], 60)
        self.assertLess(time.monotonic() - t0, 6)

    async def test_baskasinin_nabzi_sayilmaz(self):
        s = await self.sahip()
        w, w2 = await self.bag(s), await self.bag(s)
        g = await self.yuru(w)
        g.cancel()
        self.tut(w2)
        await self.dursun("Düğme bırakıldı")

    async def test_kopunca_durur(self):
        w = await self.bag(await self.sahip())
        g = await self.yuru(w)
        g.cancel()
        await w.close()
        await self.dursun("koptu")

    async def test_stop_ustundur(self):
        w = await self.bag(await self.sahip())
        await self.yuru(w)
        self.assertEqual((await self.post(self.telefon(), "/api/dur"))[0], 200)      # girişsiz STOP
        await self.dursun("STOP")
        self.assertTrue(self.p.locked)
        n = await self.iste(w, **{"is": "bas", "tur": "blok", "program": UZUN})
        self.assertIn("START", n[0])
        self.assertTrue(self.p.locked)                        # program kilidi açamaz

    async def test_sayfadaki_stop(self):
        w = await self.bag(await self.sahip())
        await self.yuru(w)
        await w.send_json({"is": "stop"})
        await self.bekle(lambda: self.p.locked)
        await self.dursun("STOP")

    async def test_asistan_ve_sure(self):
        w = await self.bag(await self.sahip())
        self.p.assist = False
        self.assertIn("asistanı kapalı", (await self.iste(w, **{"is": "bas", "tur": "blok", "program": UZUN}))[0])
        self.p.assist = True
        await self.yuru(w)
        self.p.assist = False
        await self.dursun("asistanı kapandı")
        self.p.assist = True
        await self.bekle(lambda: abs(self.p.v) < 0.02, 5)
        await self.yuru(w)
        self.e.kosu.sure = 0
        await self.dursun("Süre doldu")

    async def test_bozuk_istek_araci_oynatmaz(self):
        w = await self.bag(await self.sahip())
        for d in ({"tur": "blok"}, {"tur": "blok", "program": {"bloklar": [{"b": "ateş"}]}}, {"tur": "yaris"}, {"tur": ["blok"]}, {"tur": "sinif"}, {"tur": "sinif", "id": 5}, {"tur": "kart"}):
            self.assertTrue(await self.iste(w, **{"is": "bas", **d}), d)
        for d in ({"is": None}, {"is": ["x"]}, {"is": "ders", "id": []}, {"is": "sinifAyar", "sure": 9999}, {"is": "sinifAyar", "hiz": "turbo"}, {"is": "sinifCikar", "id": {}}, {"is": "kamera", "on": 1}):
            self.assertTrue(await self.iste(w, **d), d)
        await w.send_str("{" * 500)
        await w.send_str("[]")
        self.assertIsNone(self.y.misafir())
        self.assertEqual(self.p.out_t, 0)

    async def test_baskasi_varken_baslamaz(self):
        s = await self.sahip()
        w = await self.bag(s)
        await self.misafir(s)
        self.assertIn("misafir", (await self.iste(w, **{"is": "bas", "tur": "blok", "program": KISA}))[0])
        self.y.bitir(self.y.misafir(), "sahip")
        tel = await self.ws(s)
        await tel.send_json({"type": "drive", "t": 0, "s": 0})
        await tel.send_json({"type": "drive", "t": 0.3, "s": 0})
        await self.bekle(lambda: self.y.surucu is not None)
        self.assertIn("sürülüyor", (await self.iste(w, **{"is": "bas", "tur": "blok", "program": KISA}))[0])

    # ---- yetki ----
    async def test_yalniz_sahip(self):
        s = await self.sahip()
        m = await self.misafir(s)
        for t in (m, self.telefon()):
            self.assertIn((await self.get(t, "/egitim"))[0], (302, 403))
            self.assertIn((await self.get(t, "/api/egitim"))[0], (401, 403))
            with self.assertRaises(aiohttp.WSServerHandshakeError):
                await self.bag(t)
        with self.assertRaises(aiohttp.WSServerHandshakeError):       # başka sitenin sayfası
            await s.ws_connect(self.kok.replace("http", "ws", 1) + "/ws/egitim", headers={"Origin": "http://kotu.example"})
        self.assertEqual((await self.get(s, "/egitim"))[0], 200)
        self.assertEqual((await self.get(s, "/api/egitim"))[0], 200)

    async def test_program_kamerasi_kapali_baslar(self):
        w = await self.bag(await self.sahip())
        pr = self.app["kapi"].program
        self.y.kod_ac("123456")
        s = self.telefon()
        self.assertEqual((await self.post(s, "/api/program/esles", {"kod": "123456"}))[0], 200)
        self.assertEqual((await self.get(s, "/stream.mjpg"))[0], 403)
        self.assertIsNone(await self.iste(w, **{"is": "kamera", "on": True}))
        r = await s.get(self.kok + "/stream.mjpg")
        self.assertEqual(r.status, 200)
        self.assertIsNone(await self.iste(w, **{"is": "kamera", "on": False}))
        await asyncio.wait_for(r.content.read(), 3)           # açık görüntü de kesilir
        self.assertEqual((await self.get(s, "/stream.mjpg"))[0], 403)
        self.assertFalse(pr.kamera)

    # ---- sınıf ----
    async def ogrenci(self, kod):
        t = self.telefon()
        d = (await self.post(t, "/api/sinif/katil", {"kod": kod}))
        self.assertEqual(d[0], 200, d)
        return t, d[1]

    async def test_sinif(self):
        s = await self.sahip()
        w = await self.bag(s)
        self.assertEqual((await self.post(self.telefon(), "/api/sinif/katil", {"kod": "000000"}))[0], 403)      # sınıf kapalı
        self.assertIsNone(await self.iste(w, **{"is": "sinifAc"}))
        kod = self.e.sinif.kod
        a, da = await self.ogrenci(kod)
        b, db = await self.ogrenci(kod)
        self.assertNotEqual(da["ad"], db["ad"])
        self.assertEqual((await self.post(s, "/api/sinif/katil", {"kod": kod}))[0], 403)      # sahip öğrenci olamaz
        self.assertEqual((await self.post(a, "/api/sinif/gonder", {"bloklar": [{"b": "x"}]}))[0], 400)
        self.assertEqual((await self.post(a, "/api/sinif/gonder", KISA))[1]["yer"], 1)
        self.assertEqual((await self.post(b, "/api/sinif/gonder", UZUN))[1]["yer"], 2)
        self.assertEqual((await self.post(a, "/api/sinif/gonder", KISA))[1]["yer"], 1)      # yenisi eskisinin yerini alır
        self.assertIsNone(self.e.kosu)                        # göndermek aracı oynatmaz
        self.assertIsNone(await self.iste(w, **{"is": "sinifAyar", "sure": 15, "hiz": "orta"}))
        self.assertIsNone(await self.iste(w, **{"is": "bas", "tur": "sinif"}))
        self.tut(w)
        self.assertEqual((self.e.kosu.sure, self.e.kosu.tur), (15, "sinif"))
        self.assertEqual((await self.post(a, "/api/sinif/gonder", KISA))[0], 409)
        self.assertIsNotNone(await self.iste(w, **{"is": "sinifCikar", "id": self.e.kosu.bilgi.kimlik}))
        await self.bekle(lambda: self.e.kosu is None, 5)
        self.assertEqual(json.loads((await self.get(a, "/api/sinif/ben"))[1])["sonuc"]["tamam"], True)
        self.assertEqual(json.loads((await self.get(b, "/api/sinif/ben"))[1])["yer"], 1)
        self.assertIsNone(await self.iste(w, **{"is": "bas", "tur": "sinif"}))
        await self.bekle(lambda: self.p.v > 0.15, 5)
        self.assertEqual((await self.post(self.telefon(), "/api/dur"))[0], 200)
        await self.dursun("STOP")
        self.assertIsNone(await self.iste(w, **{"is": "sinifKapat"}))
        self.assertEqual((await self.get(a, "/api/sinif/ben"))[0], 401)
        self.assertEqual([o for o in self.y.oturumlar.values() if o.rol == "ogrenci"], [])
        self.assertNotIn(da["ad"], self.y.dosya.read_text())  # diske yazılmaz

    async def test_ogrenci_yalniz_kendi_ucunu_gorur(self):
        await self.sahip()
        self.e.sinif.ac()
        a, _ = await self.ogrenci(self.e.sinif.kod)
        serbest = {"/", "/giris", "/api/oturum", "/api/dur", "/api/esles", "/api/davet/kullan", "/api/cikis", "/sinif", "/api/sinif/katil", "/api/sinif/ben", "/api/sinif/gonder", "/api/sinif/geri-cek", "/api/program/esles"}
        for r in self.app.router.resources():
            yol = r.canonical
            if yol in serbest or yol.startswith("/s/"):
                continue
            self.assertIn((await self.get(a, yol))[0], (403, 302), yol)
            self.assertEqual((await self.post(a, yol))[0], 403, yol)
        self.assertIn("ogrenci.js", (await self.get(a, "/"))[1])
        o = next(o for o in self.y.oturumlar.values() if o.rol == "ogrenci")
        self.assertEqual(self.y.sur(taban.yt.Baglanti(o), 1, 0), "yetki")
        self.assertFalse(self.y.mesaj_izinli(o, "drive"))
        await self.post(self.telefon(), "/api/dur")
        self.assertFalse(self.y.basla(o))                     # START veremez
        self.assertTrue(self.p.locked)
        import guvenlik_gunlugu
        self.assertEqual(guvenlik_gunlugu.ad(o), "Öğrenci")   # takma ad günlüğe geçmez

    async def test_sinif_kodu_denenerek_bulunmaz(self):
        self.e.sinif.ac()
        s = self.telefon()
        yanlis = "111111" if self.e.sinif.kod != "111111" else "222222"
        kodlar = [(await self.post(s, "/api/sinif/katil", {"kod": yanlis}))[0] for _ in range(12)]
        self.assertEqual((kodlar[0], kodlar[-1]), (403, 429))

    async def test_sinif_dolu(self):
        import sinif
        self.e.sinif.ac()
        for i in range(sinif.EN_COK):
            self.e.sinif.katil(self.e.sinif.kod, "1")
        self.assertEqual(len({d["ad"] for d in self.e.sinif.ogrenci.values()}), sinif.EN_COK)
        self.assertEqual((await self.post(self.telefon(), "/api/sinif/katil", {"kod": self.e.sinif.kod}))[0], 409)

    # ---- ders ve oyun ----
    async def test_ders_suruse_dokunmaz(self):
        w = await self.bag(await self.sahip())
        self.assertIsNone(await self.iste(w, **{"is": "ders", "id": "fren"}))
        await asyncio.sleep(0.3)
        self.assertEqual((self.p.out_t, self.y.misafir(), self.e.ozet()["ders"]["adim"]), (0, None, 0))
        self.assertIsNone(await self.iste(w, **{"is": "dersBirak"}))
        self.assertIsNone(self.e.ders)

    async def test_ariza_oyunu_arabaya_yazmaz(self):
        w = await self.bag(await self.sahip())
        z = self.p.zones
        oku = lambda: json.dumps([self.p.eksikler(), self.p.telemetry()["missing"], [z.dtc_list(), z.dtc_past()] if z else None], default=str)      # noqa: E731
        once, ayar = oku(), json.dumps(self.p.cfg, sort_keys=True, default=str)
        self.assertIsNone(await self.iste(w, **{"is": "arizaBasla"}))
        await self.bekle(lambda: w.son.get("oyun", {}).get("acik"))
        self.assertNotIn("gizli", w.son["oyun"])
        self.assertIsNone(w.son["oyun"]["sonuc"])
        self.assertIsNone(await self.iste(w, **{"is": "arizaOlc", "id": "can"}))
        self.assertIsNone(await self.iste(w, **{"is": "arizaTahmin", "id": self.e.oyun.gizli}))
        self.assertEqual((oku(), json.dumps(self.p.cfg, sort_keys=True, default=str)), (once, ayar))
        self.assertIsNone(await self.iste(w, **{"is": "arizaBasla"}))
        await self.yuru(w)                                    # araç yürüyünce oyun kapanır
        await self.bekle(lambda: not self.e.oyun.acik)
        self.assertIsNotNone(await self.iste(w, **{"is": "arizaBasla"}))

    async def test_ariza_oyunu_gercek_aracta_acilmaz(self):
        w = await self.bag(await self.sahip())
        self.app._state["sim"] = False
        try:
            self.assertIn("benzetimde", await self.iste(w, **{"is": "arizaBasla"}))
            self.assertFalse(self.e.oyun.acik or self.e.ozet()["oyun"]["var"])
        finally:
            self.app._state["sim"] = True

    async def test_hata_araci_durdurur(self):
        w = await self.bag(await self.sahip())
        await self.yuru(w)
        self.e.kosu.k.adim = lambda o, t: 1 / 0
        await self.dursun("hata oldu")


class Engel(unittest.TestCase):
    def test_durum_metinleri_tam(self):
        self.assertEqual(set(kosu.DURUM), {"kapali", "beklemede", "durdum", "durduruldu", "engel", "mesgul", "doldu", "yardimsiz"})


if __name__ == "__main__":
    unittest.main()
