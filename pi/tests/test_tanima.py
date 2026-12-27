# -*- coding: utf-8 -*-
"""Telefondan sürücü tanıma: gerçek websocket üzerinden doğru profil, yetki vermediği ve başkasının ayarını bozmadığı.
Çalıştır:  python3 -m unittest tests.test_tanima"""
import asyncio
import json
import sys
import tempfile
import types
import unittest

from tests.ortak import PI

sys.path.insert(0, PI)
import tanima as tn  # noqa: E402
from kalici import Kalici  # noqa: E402

try:
    from tests.test_misafir_web import Web
except unittest.SkipTest:
    Web = None

E = types.SimpleNamespace(**{k: i for i, k in enumerate((
    "EV_KEY EV_ABS EV_SYN ABS_HAT0X ABS_HAT0Y BTN_SOUTH BTN_EAST BTN_NORTH BTN_WEST BTN_TL BTN_TR BTN_SELECT BTN_START BTN_THUMBL BTN_THUMBR").split())})


class Kol:
    def __init__(self, uniq, name="Deneme kolu"):
        self.uniq, self.name = uniq, name

    def capabilities(self, *a, **k):
        return {}


class Kayit(unittest.TestCase):
    def test_bozuk_satir_atilir(self):
        v = tn.denetle({"telefon": {"a": {"p": "0" * 8, "acik": True}, "b": {"p": "../x", "acik": True}, "c": {"p": "0" * 8, "acik": 1}, "d": 3},
                        "kol": {"f" * 16: "0" * 8, "aa:bb": "0" * 8, "e" * 16: None}})
        self.assertEqual(v, {"telefon": {"a": {"p": "0" * 8, "acik": True}}, "kol": {"f" * 16: "0" * 8}})

    def test_kolun_adresi_acik_yazilmaz(self):
        self.assertNotIn("aa:bb", tn.kol_kimlik(Kol("aa:bb:cc")))
        self.assertNotEqual(tn.kol_kimlik(Kol("aa:bb:cc")), tn.kol_kimlik(Kol("aa:bb:cd")))


@unittest.skipIf(Web is None, "aiohttp kurulu değil")
class TanimaWeb(Web or unittest.TestCase):
    """Web'in kendi sınamaları yeniden koşmaz (load_tests)."""

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.t, self.km = self.app["tanima"], self.app["pilot"].kumanda
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)
        self.yer = k.name
        for x in (self.t.dosya, self.km.profil.dosya):
            if x:
                x.kapat()
        self.km.profil.dosya, self.t.dosya = None, Kalici(k.name, "tanima", tn.denetle)
        self.t.telefon, self.t.kollar, self.km.profil.liste, self.km.profil.aktif = {}, {}, [], None

    async def al(self, w, tur, kosul=lambda d: True):
        while True:
            d = await asyncio.wait_for(w.receive_json(), 3)
            if d["type"] == tur and kosul(d):
                return d

    async def iste(self, w, ne, **k):
        await w.send_json({"type": "kumanda", "ne": ne, **k})
        return await self.al(w, "kumanda", lambda d: d.get("ne") == ne)

    async def ac(self, s):
        """Panelin açılışı. Dönüş: (websocket, durum, bu telefonun özeti)."""
        w = await self.ws(s)
        self.addAsyncCleanup(w.close)
        d = await self.iste(w, "oku")
        return w, d["durum"], await self.al(w, "tani")

    async def ikisi(self):
        """İki telefon, her birinin kendi profili var; bağlantılar kapalı, araçta Ece seçili."""
        a, b = await self.sahip(), await self.sahip()
        for s, ad, kr in ((a, "Deniz", "eco"), (b, "Ece", "normal")):
            w, _, _ = await self.ac(s)
            self.p.karakter.sec(kr, 0)
            self.assertTrue((await self.iste(w, "profil_ekle", ad=ad))["tamam"])
            await w.close()
        await self.bekle(lambda: not self.kapi.baglar)
        self.id = {p["ad"]: p["id"] for p in self.km.profil.liste}
        self.assertEqual(self.km.profil.aktif, self.id["Ece"])
        return a, b

    async def test_baglanan_telefon_kendi_profilini_secer(self):
        a, b = await self.ikisi()
        w, d, t = await self.ac(a)
        self.assertEqual((d["aktif"], t["profil"], t["haber"]), (self.id["Deniz"], self.id["Deniz"], "Telefonun tanındı. Profil: Deniz"))
        self.assertEqual(self.p.karakter.secili, "eco")
        await w.close()
        await self.bekle(lambda: not self.kapi.baglar)
        _, d, t = await self.ac(a)                                       # zaten seçili: yinelenmez
        self.assertNotIn("haber", t)
        self.assertEqual((await self.ac(b))[1]["aktif"], self.id["Ece"])
        self.t.dosya.kapat()
        self.assertEqual(Kalici(self.yer, "tanima", tn.denetle).veri["telefon"], self.t.telefon)

    async def test_yetki_vermez(self):
        a, b = await self.ikisi()
        once = {k: (o.rol, o.tavan, o.bitis) for k, o in self.y.oturumlar.items()}
        self.p.set_lock(True)
        def kip():
            t = self.p.telemetry()
            return t["mode"], t["assist"], t["locked"], t["power"]["state"]
        ilk = kip()
        await self.ac(a)
        self.assertEqual({k: (o.rol, o.tavan, o.bitis) for k, o in self.y.oturumlar.items()}, once)
        self.assertTrue(self.p.locked)                                   # tanınmak START yerine geçmez
        self.assertEqual(kip(), ilk)

    async def test_esleme_baska_telefona_sizmaz(self):
        a, b = await self.ikisi()
        wa, _, ta = await self.ac(a)
        wb, db, tb = await self.ac(b)
        self.assertEqual((ta["profil"], tb["profil"]), (self.id["Deniz"], self.id["Ece"]))
        metin = json.dumps([db, tb])
        for o in self.y.sahipler():
            self.assertNotIn(o.kimlik, metin)
        await wa.send_json({"type": "kumanda", "ne": "tani", "on": False})
        self.assertFalse((await self.al(wa, "tani", lambda d: not d["acik"]))["acik"])
        self.assertTrue((await self.al(wb, "tani"))["acik"])             # öbürünün anahtarı yerinde

    async def test_kapatilan_telefon_secmez(self):
        a, _ = await self.ikisi()
        w, _, _ = await self.ac(a)
        self.assertTrue((await self.iste(w, "tani", on=False))["tamam"])
        self.assertFalse((await self.iste(w, "tani", on="evet"))["tamam"])
        self.km.profil.aktif = self.id["Ece"]
        await w.close()
        self.assertEqual((await self.ac(a))[1]["aktif"], self.id["Ece"])

    async def test_silinip_yeniden_eslesen_telefon_yenidir(self):
        a, b = await self.ikisi()
        eski = next(k for k, x in self.t.telefon.items() if x["p"] == self.id["Deniz"])
        self.assertEqual((await self.post(b, "/api/telefon/cikar", {"kimlik": eski}))[0], 200)
        yeni = await self.sahip()
        w, d, t = await self.ac(yeni)
        self.assertEqual((d["aktif"], t["profil"]), (self.id["Ece"], None))
        self.assertFalse((await self.iste(w, "tani", on=True))["tamam"])
        await self.iste(w, "profil_sec", id=self.id["Ece"])
        self.assertNotIn(eski, self.t.telefon)                           # artık olmayan telefon kayıttan düşer

    async def test_silinen_profil_secilmez(self):
        a, b = await self.ikisi()
        self.km.profil.sil(self.id["Deniz"])
        _, d, t = await self.ac(a)
        self.assertEqual((d["aktif"], t["profil"]), (self.id["Ece"], None))

    async def test_surenin_ayari_degismez_direksiyonu_alanin_profili_gelir(self):
        a, b = await self.ikisi()
        wb, _, _ = await self.ac(b)
        await wb.send_json({"type": "drive", "t": 0, "s": 0.5})
        await self.bekle(lambda: self.y.surucu is not None)
        wa, d, t = await self.ac(a)                                      # Ece'nin telefonu sürerken Deniz bağlandı
        self.assertEqual((d["aktif"], "haber" in t), (self.id["Ece"], False))
        self.y.son_hareket = -1e9
        await wb.send_json({"type": "drive", "t": 0, "s": 0})
        await self.bekle(lambda: self.p.inp["s"] == 0)
        self.y.son_hareket = -1e9
        await wa.send_json({"type": "drive", "t": 0, "s": 0.5})
        self.assertIn("Deniz", (await self.al(wa, "tani", lambda d: "haber" in d))["haber"])
        self.assertEqual(self.km.profil.aktif, self.id["Deniz"])
        self.assertEqual((await self.al(wb, "kumanda", lambda d: "ne" not in d and d["durum"]["aktif"] == self.id["Deniz"]))["type"], "kumanda")

    async def test_hareketliyken_misafir_ve_cocukla_degismez(self):
        a, b = await self.ikisi()
        o = next(o for o in self.y.sahipler() if self.t.telefon[o.kimlik]["p"] == self.id["Deniz"])
        self.p.inp["t"] = 0.5
        self.assertIsNone(self.t.telefon_sec(o))
        self.p.inp["t"] = 0.0
        c, c.mod = self.app["cocuk"], {"hiz": 0}
        self.assertIsNone(self.t.telefon_sec(o))
        c.mod = None
        await self.misafir(b)
        self.assertIsNone(self.t.telefon_sec(o))
        self.y.bitir(self.y.misafir(), "sahip")
        self.assertIsNotNone(self.t.telefon_sec(o))

    async def test_misafir_tanima_isteyemez(self):
        a, b = await self.ikisi()
        once = json.dumps(self.t.telefon)
        async with self.ws(await self.misafir(a)) as w:
            for ne in ("tani", "tani_kol", "profil_sec", "oku"):
                await w.send_json({"type": "kumanda", "ne": ne, "on": True, "id": self.id["Deniz"]})
            await asyncio.sleep(0.3)
        self.assertEqual((json.dumps(self.t.telefon), self.km.profil.aktif, self.t.kollar), (once, self.id["Ece"], {}))

    async def test_oyun_kolu(self):
        a, b = await self.ikisi()
        w, _, t = await self.ac(b)
        self.assertIsNone(t["kol"])
        self.assertFalse((await self.iste(w, "tani_kol", id=self.id["Deniz"]))["tamam"])
        self.p.kol = "Deneme kolu"
        self.km.kol(Kol("aa:bb:cc"), E)
        self.assertEqual((await self.al(w, "tani", lambda d: d["kol"]))["kol"], {"ad": "Deneme kolu", "profil": None})
        self.assertTrue((await self.iste(w, "tani_kol", id=self.id["Deniz"]))["tamam"])
        self.assertFalse((await self.iste(w, "tani_kol", id="ffffffff"))["tamam"])
        self.assertTrue((await self.iste(w, "tani_kol", id=self.id["Deniz"]))["tamam"])
        self.km.kol(Kol("aa:bb:cc"), E)
        self.assertEqual((await self.al(w, "tani", lambda d: "haber" in d))["haber"], "Oyun kolu tanındı. Profil: Deniz")
        self.assertEqual(self.km.profil.aktif, self.id["Deniz"])
        self.km.profil.aktif = self.id["Ece"]
        self.km.kol(Kol("aa:bb:dd"), E)                                  # başka kol: tanınmaz
        self.assertEqual(self.km.profil.aktif, self.id["Ece"])


def load_tests(loader, _, __):
    t = unittest.TestSuite([loader.loadTestsFromTestCase(Kayit)])
    if Web:
        t.addTests(TanimaWeb(ad) for ad in sorted(vars(TanimaWeb)) if ad.startswith("test_"))
    return t


if __name__ == "__main__":
    unittest.main()
