# -*- coding: utf-8 -*-
"""Titreşimli kumanda: hangi olay hangi deseni çalar, desteklemeyen kol, kapatma, öncelik, sürüş çevrimini bekletmeme.
evdev bu bilgisayarda yoktur: yerine çağrıları kaydeden sahte modül konur. Çalıştır:  python3 -m unittest tests.test_titresim"""
import asyncio
import collections
import json
import os
import tempfile
import threading
import time
import types
import unittest

from tests.ortak import zifyr

bm = zifyr()
tt = bm.titresim


class SahteYol:
    """olaylar.OlayYolu yerine: abone + yayın."""

    def __init__(self):
        self.fn = []

    def abone(self, f):
        self.fn.append(f)

    def yay(self, ad, evre="an"):
        for f in self.fn:
            f({"ad": ad, "evre": evre, "siddet": 0.5})


class E:
    EV_FF, FF_RUMBLE = 21, 80


def sahte_evdev(kayit, hata=None, takil=None):
    class Aygit:
        path, name = "/dev/input/event9", "Sahte kol"

        def __init__(self, yol=None):
            if hata == "ac":
                raise OSError("izin yok")

        def capabilities(self):
            return {21: [80]}

        def upload_effect(self, etki):
            if hata == "yaz":
                raise OSError("desteklenmiyor")
            if takil:
                takil.wait(3)
            kayit.append(etki)
            return 7

        def write(self, *a):
            kayit.append(a)

        def erase_effect(self, no):
            kayit.append(("sil", no))

        def close(self):
            kayit.append("kapandı")
    paket = lambda ad: lambda *a, **k: (ad, a, k)      # noqa: E731
    return types.SimpleNamespace(InputDevice=Aygit, ecodes=E, ff=types.SimpleNamespace(
        Effect=paket("Effect"), Trigger=paket("Trigger"), Replay=paket("Replay"), EffectType=paket("EffectType"), Rumble=paket("Rumble")))


def pilot(**kw):
    p = types.SimpleNamespace(source="pad", zone_hold=[], zones=object(), v=0.0, locked=False,
                              pa=types.SimpleNamespace(stage="free", d=None), pil=types.SimpleNamespace(i=0))
    for k, x in kw.items():
        setattr(p, k, x)
    return p


def bekle(kosul, sn=2.0):
    t = time.monotonic()
    while not kosul() and time.monotonic() - t < sn:
        time.sleep(0.005)
    return kosul()


class Olaylar(unittest.TestCase):
    def setUp(self):
        self.yol = SahteYol()
        self.t = tt.Titresim({}, self.yol)
        self.calan = []
        self.t._cal = self.calan.append

    def test_kayma_ve_carpma_olay_yolundan(self):
        p = pilot()
        self.yol.yay("patinaj", "basladi")
        self.yol.yay("patinaj", "bitti")
        self.yol.yay("savrulma", "basladi")                          # 1,5 sn içinde ikinci kayma: yinelenmez
        self.yol.yay("dik_yokus", "basladi")
        self.t.adim(10.0, p)
        self.assertEqual(self.calan, ["kayma"])
        self.yol.yay("carpma")
        self.t.adim(10.1, p)
        self.assertEqual(self.calan, ["kayma", "carpma"])
        self.assertEqual(self.t.ozet()["olay"], {"sira": 2, "ad": "carpma", "yazi": "Çarpma", "dene": False})

    def test_modul_yoksa_kapali(self):
        t = tt.Titresim({}, None)
        t._cal = self.calan.append
        p = pilot()
        del p.pil
        for i in range(50):
            t.adim(i * 0.1, p)
        self.assertEqual((self.calan, t.olay, t.olay_var), ([], None, False))

    def test_pil_kademesi(self):
        p = pilot()
        for i, k in enumerate((None, 0, 1, 1, 0, 1, 2, 2)):          # don → normal → don: 60 sn dolmadan yinelenmez; dur hemen
            p.pil.i = k
            self.t.adim(i, p)
        self.assertEqual(self.calan, ["pil", "pil"])
        self.assertEqual(self.t.olay["yazi"], tt.PIL_YAZI[2])

    def test_baglanti(self):
        p = pilot(zone_hold=["ön bölge kartı yok"])
        self.t.adim(0, p)                                            # açılışta kartlar henüz bağlanmadı
        p.zone_hold = []
        self.t.adim(1, p)
        self.t.adim(4, p)
        p.zone_hold = ["şarj kablosu takılı", "acil durdurma"]
        self.t.adim(5, p)
        self.assertEqual(self.calan, [])
        p.zone_hold = ["ANA KART / CAN bağlantısı yok"]
        self.t.adim(6, p)
        self.t.adim(7, p)
        self.assertEqual(self.calan, ["koptu"])

    def test_engel_yaklastikca_siklasir(self):
        self.assertGreater(tt.aralik(1.2), tt.aralik(0.6))
        self.assertGreater(tt.aralik(0.6), tt.aralik(0.1))
        say = {}
        for d in (0.2, 1.0):
            self.calan.clear()
            for i in range(100):
                self.t.adim(100 * d + i * 0.05, pilot(v=1.0, pa=types.SimpleNamespace(stage="slow", d=d)))
            say[d] = len(self.calan)
        self.assertGreater(say[0.2], 1.8 * say[1.0])
        self.assertEqual(self.t.ozet()["engelCm"], 100)
        self.calan.clear()
        for p in (pilot(v=0.0, pa=types.SimpleNamespace(stage="stop", d=0.2)), pilot(v=1.0, pa=types.SimpleNamespace(stage="warn", d=0.2)),
                  pilot(v=1.0, locked=True, pa=types.SimpleNamespace(stage="stop", d=0.2))):
            self.t.adim(900.0, p)
            self.assertIsNone(self.t.engel)
        self.assertEqual(self.calan, [])

    def test_telefon_surerken_pi_kolu_titremez(self):
        self.yol.yay("carpma")
        self.t.adim(1.0, pilot(source="ws"))
        self.assertEqual(self.calan, [])
        self.assertEqual(self.t.ozet()["olay"]["ad"], "carpma")      # telefona gider

    def test_her_desenin_ekranda_karsiligi_var_ve_ayirt_edilir(self):
        self.assertTrue(all(d["yazi"] for d in tt.DESEN.values()))
        self.assertEqual(len({json.dumps(d["vurus"]) for d in tt.DESEN.values()}), len(tt.DESEN))
        self.assertEqual(len({d["once"] for d in tt.DESEN.values()}), len(tt.DESEN))

    def test_siddet_ayari(self):
        with tempfile.TemporaryDirectory() as d:
            self.t.dosya_ac(os.path.join(d, "t.json"))
            for x in (None, True, 4, -1, 1.0, "2"):
                self.assertFalse(self.t.ayarla(x))
            self.assertEqual(self.t.siddet, 2)
            self.assertTrue(self.t.ayarla(0))
            self.t.dosya.bekle()
            t = tt.Titresim({}, None)
            t.dosya_ac(os.path.join(d, "t.json"))
            self.assertEqual(t.siddet, 0)


class Kol(unittest.TestCase):
    def kur(self, **kw):
        self.kayit = []
        t = tt.Titresim({}, None)
        t._evdev = sahte_evdev(self.kayit, **kw)
        t.kaynak = "pad"
        self.addCleanup(t.cikti)
        return t, t._evdev

    def test_destekleyen_kol_calar_ve_siler(self):
        t, ev = self.kur()
        t.takildi(ev.InputDevice(), E)
        self.assertEqual(t.kol, "var")
        t.bildir("carpma", 1.0)
        self.assertTrue(bekle(lambda: ("sil", 7) in self.kayit))
        self.assertIn((21, 7, 1), self.kayit)
        rumble = self.kayit[0][1][5][2]["ff_rumble_effect"][2]
        self.assertEqual(rumble["strong_magnitude"], int(0.7 * 0xFFFF))   # Orta
        t.cikti()
        self.assertTrue(bekle(lambda: "kapandı" in self.kayit))
        self.assertEqual(t.kol, "yok")

    def test_kapaliyken_calmaz(self):
        t, ev = self.kur()
        t.takildi(ev.InputDevice(), E)
        t.ayarla(0)
        t.bildir("carpma", 1.0)
        time.sleep(0.1)
        self.assertEqual(self.kayit, [])

    def test_desteklemeyen_kol_sessiz(self):
        t, _ = self.kur()
        t.takildi(types.SimpleNamespace(path="x", capabilities=lambda: {1: [304]}), E)
        self.assertEqual(t.kol, "desteksiz")
        t.bildir("carpma", 1.0)
        for hata in ("ac", "yaz"):
            t, ev = self.kur(hata=hata)
            t.takildi(types.SimpleNamespace(path="x", capabilities=lambda: {21: [80]}), E)
            t.bildir("carpma", 1.0)
            self.assertTrue(bekle(lambda: t.kol == "desteksiz"), hata)

    def test_onemli_olan_keser(self):
        t, ev = self.kur()
        t.takildi(ev.InputDevice(), E)
        t.bildir("pil", 1.0)
        self.assertTrue(bekle(lambda: len(self.kayit) >= 2))
        t.bildir("kayma", 1.0)                                       # daha az önemli: düşer
        b = time.monotonic()
        t.bildir("carpma", 1.0)
        self.assertTrue(bekle(lambda: any(isinstance(k, tuple) and k[0] == "Effect" and k[1][4][1][0] == 500 for k in self.kayit)))
        self.assertLess(time.monotonic() - b, 0.2)

    def test_takilan_kol_cevrimi_bekletmez(self):
        """Kola yazma 3 sn takılsa bile bildir() ve adim() hemen döner."""
        takil = threading.Event()
        self.addCleanup(takil.set)
        t, ev = self.kur(takil=takil)
        t.takildi(ev.InputDevice(), E)
        b = time.monotonic()
        for i in range(500):
            t.bildir("carpma", i * 2.0)
            t.adim(i * 2.0, pilot(v=1.0, pa=types.SimpleNamespace(stage="slow", d=0.3)))
        self.assertLess(time.monotonic() - b, 0.3)

    def test_hata_gorevi_bitirir_pilotu_degil(self):
        t = tt.Titresim({}, None)

        async def kos():
            await asyncio.wait_for(t.dongu(types.SimpleNamespace(source=None)), 1.0)      # eksik alan: AttributeError
        asyncio.run(kos())
        self.assertIsNone(t.engel)


class KolDongusu(unittest.TestCase):
    def test_dpad_karakter_degistirir_kopunca_titresim_birakir(self):
        """gamepad_loop: D-pad sağ / sol karakteri, yukarı / aşağı modu değiştirir."""
        import sys
        from unittest import mock
        from tests.test_karakter import Arac
        p = Arac().p
        e = types.SimpleNamespace(**{k: i for i, k in enumerate((
            "EV_KEY EV_ABS EV_SYN EV_FF FF_RUMBLE ABS_X ABS_Y ABS_RX ABS_Z ABS_RZ ABS_GAS ABS_BRAKE ABS_HAT0X ABS_HAT0Y "
            "BTN_SOUTH BTN_EAST BTN_NORTH BTN_WEST BTN_SELECT BTN_START BTN_TL BTN_TR").split())})
        Ev = collections.namedtuple("Ev", "type code value")

        class Dev:
            path, name = "x", "kol"

            def capabilities(self):
                return {e.EV_ABS: [], e.EV_KEY: [e.BTN_SOUTH]}

            def absinfo(self, _):
                raise OSError

            def close(self):
                pass

            async def async_read_loop(self):
                for v in (1, 0, 1, 0, -1):
                    yield Ev(e.EV_ABS, e.ABS_HAT0X, v)
                gorulen.append((p.karakter.secili, p.titresim.kol))
                raise OSError("koptu")
        gorulen = []
        sahte = types.SimpleNamespace(ecodes=e, list_devices=lambda: ["x"], InputDevice=lambda _: Dev())

        async def kos():
            g = asyncio.ensure_future(bm.gamepad_loop(p))
            await asyncio.sleep(0.1)
            g.cancel()
        with mock.patch.dict(sys.modules, evdev=sahte):
            asyncio.run(kos())
        self.assertEqual(gorulen, [("eco", "desteksiz")])
        self.assertEqual(p.titresim.kol, "yok")
        self.assertEqual(p.notice[0], "Sürüş karakteri: Eco")


if __name__ == "__main__":
    unittest.main()
