# -*- coding: utf-8 -*-
"""Sürücü profilleri, kol ataması ve gecikme ölçümü (kumanda-ve-ekran.md).
Çalıştır:  python3 -m unittest tests.test_kumanda"""
import argparse
import asyncio
import collections
import json
import logging
import sys
import tempfile
import types
import unittest
from pathlib import Path

from tests.ortak import PI, Saat, ayar, zifyr

sys.path.insert(0, PI)
bm = zifyr()
import gecikme  # noqa: E402
import kol_atama as ka  # noqa: E402
import kumanda as km  # noqa: E402
import profil as pr  # noqa: E402
from tests.test_karakter import Arac, Taban  # noqa: E402

AYAR = {"karakter": "eco", "titresim": 1, "gaz": "yumusak", "dir": "orta"}
E = types.SimpleNamespace(**{k: i for i, k in enumerate((
    "EV_KEY EV_ABS EV_SYN ABS_HAT0X ABS_HAT0Y BTN_SOUTH BTN_EAST BTN_NORTH BTN_WEST BTN_TL BTN_TR BTN_SELECT BTN_START "
    "BTN_THUMBL BTN_THUMBR").split())})
Ev = collections.namedtuple("Ev", "type code value")


class Klasor(unittest.TestCase):
    def setUp(self):
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)
        self.k = Path(k.name)

    def boz(self, ad):
        for y in self.k.glob(f"{ad}.*.json"):
            y.write_text("{bozuk")


class Profil(Klasor):
    def ac(self):
        p = pr.Profiller()
        p.dosya_ac(self.k)
        self.addCleanup(p.dosya.kapat)
        return p

    def test_kaydedilir_ve_geri_okunur(self):
        p = self.ac()
        p.ekle("  Kerem ", AYAR)
        p.ekle("Deniz", {**AYAR, "duzen": "solak"})
        p.dosya.kapat()
        y = self.ac()
        self.assertEqual([x["ad"] for x in y.liste], ["Kerem", "Deniz"])
        self.assertEqual(y.aktif, y.liste[1]["id"])
        self.assertEqual(y.liste[1]["ayar"]["duzen"], "solak")

    def test_guvenlik_degeri_profile_yazilamaz(self):
        for ek in ({"mode": 2}, {"asistan": False}, {"tavan": 1.0}, {"kilit": False}, {"servis": True}):
            with self.assertRaises(ValueError, msg=ek):
                pr.ayar_denetle({**AYAR, **ek})
        for k, x in (("gaz", 0.5), ("gaz", "sert"), ("titresim", 4), ("titresim", True), ("karakter", "yaris"), ("duzen", "<b>")):
            with self.assertRaises(ValueError, msg=(k, x)):
                pr.ayar_denetle({**AYAR, k: x})

    def test_bozuk_dosya_varsayilana_doner(self):
        p = self.ac()
        p.gaz = "yumusak"
        p.ekle("Deniz", AYAR)
        p.dosya.kapat()
        self.boz("profil")
        y = self.ac()
        self.assertEqual((y.dosya.durum, y.gaz, y.dir, y.liste), ("bozuk", "tam", "tam", []))

    def test_tek_bozuk_profil_otekileri_goturmez(self):
        iyi = {"id": "0123abcd", "ad": "Deniz", "ayar": AYAR}
        v = pr.denetle({"gaz": "tam", "dir": "tam", "aktif": "ffffffff", "liste": [{"id": "ffffffff", "ad": "x", "ayar": {}}, iyi, 5]})
        self.assertEqual((v["liste"], v["aktif"]), ([iyi], None))

    def test_ad_kurallari_sil_geri_al(self):
        p = self.ac()
        ilk = p.ekle("Işıl", AYAR)
        for ad in ("", "  \n", None, "ışıl", "x" * 25):
            with self.assertRaises(pr.Hata, msg=ad):
                p.ekle(ad, AYAR)
        for i in range(pr.EN_COK - 1):
            p.ekle(f"p{i}", AYAR)
        with self.assertRaises(pr.Hata):
            p.ekle("fazla", AYAR)
        p.sil(ilk["id"])
        p.geri_al()
        self.assertEqual(p.liste[0], ilk)
        with self.assertRaises(pr.Hata):
            p.geri_al()

    def test_hassasiyet_komutu_hic_buyutmez(self):
        p = pr.Profiller()
        for g in pr.HASSASIYET:
            p.gaz = p.dir = g
            onceki = None
            for i in range(-100, 101):
                x = i / 100
                for fren in (True, False):
                    t, s = p.girdi(x, x, fren)
                    self.assertLessEqual(abs(t), abs(x) + 1e-12)
                    self.assertLessEqual(abs(s), abs(x) + 1e-12)
                    self.assertGreaterEqual(t * x, 0)
                    if fren and x < 0:
                        self.assertEqual(t, x)                     # fren olduğu gibi geçer
                self.assertTrue(onceki is None or t >= onceki)
                onceki = t
            self.assertEqual(p.girdi(1, -1, True), (1, -1))


class Surus(Taban):
    def test_profil_tavani_yukseltmez_ve_duz_ayar_eskisiyle_ayni(self):
        son = {}
        for g in pr.HASSASIYET:
            a = Arac(mod=1)
            a.p.kumanda.profil.gaz = g
            son[g] = [a.adim(t) for t in [0.5] * 150 + [1.0] * 150]
        self.assertTrue(all(y <= o + 1e-9 <= t + 2e-9 for y, o, t in zip(son["yumusak"], son["orta"], son["tam"])))
        self.assertAlmostEqual(son["yumusak"][-1], son["tam"][-1], places=6)

    def test_giderken_degismez_durunca_degisir(self):
        a = Arac(mod=1)
        k = a.p.kumanda
        kim = k.isle({"ne": "profil_ekle", "ad": "Deniz"})
        self.assertTrue(kim["tamam"])
        k.profil.liste[0]["ayar"].update(AYAR)
        kimlik = k.profil.liste[0]["id"]
        for _ in range(100):
            a.adim(0.6)
        for d in ({"ne": "profil_sec", "id": kimlik}, {"ne": "hassasiyet", "gaz": "yumusak"}, {"ne": "kol_ata", "tus": "a", "islev": "bos"},
                  {"ne": "kol_varsayilan"}):
            y = k.isle(d)
            self.assertEqual((y["tamam"], y["metin"]), (False, km.DUR), d)
        self.assertEqual((k.profil.gaz, a.p.karakter.secili, k.atama.tablo), ("tam", "normal", ka.VARSAYILAN))
        for _ in range(400):
            a.adim(0.0)
        once = (a.p.mode_i, a.p.assist, a.p.locked)
        self.assertTrue(k.isle({"ne": "profil_sec", "id": kimlik})["tamam"])
        self.assertEqual((k.profil.gaz, k.profil.dir, a.p.karakter.secili, a.p.titresim.siddet), ("yumusak", "orta", "eco", 1))
        self.assertEqual((a.p.mode_i, a.p.assist, a.p.locked), once)
        self.assertEqual(a.adim(0.0), 0.0)

    def test_karsilama_isigi_ve_duzen_profilde(self):
        p = Arac().p
        k = p.kumanda
        self.assertTrue(k.isle({"ne": "profil_ekle", "ad": "Deniz", "duzen": "solak"})["tamam"])
        ayar_ = k.profil.liste[0]["ayar"]
        self.assertEqual((ayar_["duzen"], ayar_["selam"]), ("solak", p.konfor.selam.acik))
        once = p.konfor.selam.acik
        p.konfor.selam_sec(not once)
        y = k.isle({"ne": "profil_sec", "id": k.profil.liste[0]["id"]})
        self.assertEqual((y["ayar"]["duzen"], p.konfor.selam.acik), ("solak", once))
        k.uygula(AYAR)                                             # eski profilde alan yoksa seçim olduğu gibi kalır
        self.assertEqual(p.konfor.selam.acik, once)

    def test_kayit_acikken_yalniz_stop(self):
        """Tarayıcı tarafı: kayıt penceresi açıkken sürüş girdisi sıfır, koldan yalnız STOP işlevi (hangi tuştaysa) geçer."""
        kok = Path(PI) / "static"
        surus, kum = (kok / "surus.js").read_text(encoding="utf-8"), (kok / "surus-kumanda.js").read_text(encoding="utf-8")
        self.assertIn("kapali = !!this.kayit.pencere ||", surus)
        self.assertIn("if (u.kayit.pencere && k !== 'Space') return;", surus)
        govde = kum[kum.index("  calistir(is, kisayol"):]
        self.assertLess(govde.index("if (u.kayit.pencere && is !== 'stop') return;"), govde.index("ISLEV[is]"))

    def test_ozerk_kipin_komutu_egriden_gecmez(self):
        p = Arac().p
        p.kumanda.profil.gaz = p.kumanda.profil.dir = "yumusak"
        for kaynak, ayni in (("takip", True), ("cizgi", True), ("ws", False), ("pad", False)):
            p.source = kaynak
            self.assertEqual(p.kumanda.girdi(0.5, 0.5) == (0.5, 0.5), ayni, kaynak)

    def test_basili_kol_degisikligi_engeller(self):
        a = Arac()
        a.p.inp["t"] = 0.4
        self.assertFalse(a.p.kumanda.isle({"ne": "hassasiyet", "gaz": "yumusak"})["tamam"])

    def test_bozuk_iletiler_surusu_dusurmez(self):
        k = Arac().p.kumanda
        for d in ({}, {"ne": None}, {"ne": ["x"]}, {"ne": "yok"}, {"ne": "hassasiyet", "gaz": []}, {"ne": "profil_sec"}, {"ne": "profil_ekle", "ad": 5},
                  {"ne": "profil_ekle", "ad": "a", "duzen": {}}, {"ne": "kol_ata", "tus": [], "islev": {}}, {"ne": "kol_ata"}, {"ne": "profil_kaydet", "id": 3}):
            y = k.isle(d)
            self.assertFalse(y["tamam"], d)
            json.dumps(y)


class Atama(Klasor):
    def test_varsayilan_gecerli_ve_dosya_geri_okunur(self):
        self.assertEqual(ka.denetle(ka.VARSAYILAN), ka.VARSAYILAN)
        a = ka.KolAtama()
        a.dosya_ac(self.k)
        self.assertIsNone(a.ata("l3", "ses"))
        a.dosya.kapat()
        y = ka.KolAtama()
        self.assertEqual((y.dosya_ac(self.k), y.tablo["l3"]), ("tamam", "ses"))
        y.varsayilan()
        self.assertEqual(y.tablo, ka.VARSAYILAN)
        y.dosya.kapat()

    def test_bozuk_dosya_varsayilana_doner_ve_soylenir(self):
        k = km.Kumanda(None)
        k.dosya_ac(self.k)
        k.atama.ata("l3", "ses")
        k.profil.kaydet()
        k.kapat()
        self.boz("kol-atama")
        self.boz("profil")
        y = km.Kumanda(None)
        y.dosya_ac(self.k)
        self.assertEqual(y.atama.tablo, ka.VARSAYILAN)
        self.assertEqual(len(y.uyari), 2)

    def test_kurala_uymayan_tablo_reddedilir(self):
        v = ka.VARSAYILAN
        for d in ({**v, "b": "bos"}, {**v, "l3": "far"}, {**v, "l3": "uc"}, {**v, "z": "bos"}, {k: x for k, x in v.items() if k != "a"}, [], None, {**v, "a": []}):
            with self.assertRaises((ValueError, TypeError), msg=d):
                ka.denetle(d)

    def test_stop_hep_bir_tusta(self):
        a = ka.KolAtama()
        for islev in ka.ISLEVLER:
            if islev != "stop":
                with self.assertRaises(pr.Hata, msg=islev):
                    a.ata("b", islev, tasi=True)
        self.assertIsNone(a.ata("a", "stop"))
        self.assertIsNone(a.ata("b", "bos"))
        with self.assertRaises(pr.Hata):
            a.ata("a", "bos")

    def test_cakisma_gosterilir_tasinir(self):
        a = ka.KolAtama()
        self.assertEqual(a.ata("x", "far"), "a")
        self.assertEqual(a.tablo, ka.VARSAYILAN)
        self.assertIsNone(a.ata("x", "far", tasi=True))
        self.assertEqual((a.tablo["x"], a.tablo["a"]), ("far", "bos"))


class Kol(Taban):
    def setUp(self):
        super().setUp()
        self.a = Arac()
        self.p, self.k, self.giden = self.a.p, self.a.p.kumanda, []
        self.k.saat = self.saat = Saat()
        self.k.panele = self.giden.append
        self.tus = self.k.kol(None, E)

    def bas(self, kod, v=1):
        return self.tus.olay(Ev(E.EV_KEY, kod, v))

    def test_varsayilan_tuslar(self):
        far, asistan = self.p.head, self.p.assist
        self.bas(E.BTN_SOUTH)
        self.bas(E.BTN_SOUTH, 2)                                   # tuş yinelemesi ikinci basış değildir
        self.bas(E.BTN_SOUTH, 0)                                   # far bırakınca değişir: basılı tutmak selektördür
        self.bas(E.BTN_NORTH)
        self.assertEqual((self.p.head, self.p.assist), (not far, not asistan))
        self.bas(E.BTN_EAST)
        self.assertTrue(self.p.locked)
        self.bas(E.BTN_TR)
        self.assertTrue(self.tus.turbo)
        self.bas(E.BTN_TR, 0)
        self.assertFalse(self.tus.turbo)
        self.bas(E.BTN_WEST)
        self.assertEqual(self.giden, [{"type": "kol", "islev": "kamera"}])
        self.assertFalse(self.tus.olay(Ev(E.EV_SYN, 0, 0)))

    def test_hiz_sabitleme_lb_de(self):
        istek = []
        self.p.konfor.sabitle = lambda acik, kim: istek.append((acik, kim))
        self.bas(E.BTN_TL)
        self.assertEqual(istek, [(None, "pad")])

    def test_atanan_tus_calisir_yon_tusu_dahil(self):
        self.k.atama.ata("sag", "stop")
        self.tus.olay(Ev(E.EV_ABS, E.ABS_HAT0X, 1))
        self.assertTrue(self.p.locked)

    def test_iki_stop_birden_kilidi_acmaz(self):
        self.k.atama.ata("a", "stop")
        self.bas(E.BTN_EAST)
        self.bas(E.BTN_SOUTH)
        self.assertTrue(self.p.locked)

    def test_atama_ekraninda_yalniz_stop_calisir(self):
        far = self.p.head
        self.k.isle({"ne": "yakala", "on": True})
        self.bas(E.BTN_SOUTH)
        self.assertEqual((self.p.head, self.giden), (far, [{"type": "kol", "tus": "a"}]))
        self.bas(E.BTN_EAST)
        self.assertTrue(self.p.locked)
        self.saat.t += km.YAKALA_SN + 0.1                          # telefon koptu: tuşlar kendiliğinden döner
        self.bas(E.BTN_SOUTH, 0)
        self.assertEqual(self.p.head, far)                         # atama ekranında basılan tuşun bırakılması da iş yapmaz
        self.bas(E.BTN_SOUTH)
        self.bas(E.BTN_SOUTH, 0)
        self.assertEqual(self.p.head, not far)

    def test_atama_ekrani_giden_aracta_tuslari_kesmez(self):
        self.k.isle({"ne": "yakala", "on": True})
        self.p.v, far = 1.0, self.p.head
        self.bas(E.BTN_SOUTH)
        self.bas(E.BTN_SOUTH, 0)
        self.assertEqual(self.p.head, not far)

    def test_xbox_surucusunde_x_y_yer_degistirir(self):
        xbox = types.SimpleNamespace(info=types.SimpleNamespace(vendor=ka.MICROSOFT))
        self.assertEqual([ka.evdev_tuslari(d, E)[E.BTN_NORTH] for d in (None, xbox)], ["y", "x"])


class GoruntuGecikmesi(unittest.TestCase):
    def setUp(self):
        self.s, self.kalan = Saat(), 0
        self.a = gecikme.Akis("1.2.3.4", "on", lambda: self.kalan, self.s)

    def test_kare_kuyruktan_cikinca_alinmis_sayilir(self):
        self.a.yazildi(1000, self.s.t)
        self.kalan = 1000
        self.s.t += 0.3
        self.a.adim()
        self.assertEqual(self.a.ozet(), {"ms": 300, "kare": 0})    # hâlâ yolda: yaşı sayılır
        self.a.yazildi(1000, self.s.t)
        self.kalan = 1000                                          # ilki çıktı, ikincisi duruyor
        self.a.adim()
        self.assertEqual(len(self.a.yolda), 1)
        self.kalan = 0
        self.s.t += 0.05
        self.a.adim()
        self.assertEqual(sorted(round(x, 3) for _, x in self.a.ornek), [0.05, 0.3])

    def test_telefonun_aldigi_son_kare(self):
        g = gecikme.Gecikme()
        g.akislar.append(self.a)
        t0 = self.s.t
        self.a.yazildi(1000, t0)
        self.kalan = 1000
        self.a.adim()
        self.assertIsNone(g.son_kare("1.2.3.4", "on"))       # yazıldı ama telefona varmadı
        self.kalan = 0
        self.s.t += 0.1
        self.a.adim()
        self.assertEqual([g.son_kare("1.2.3.4", "on"), g.son_kare("1.2.3.4", "arka"), g.son_kare("9.9.9.9", "on")], [t0, None, None])

    def test_takilan_kamera_ve_okunamayan_kuyruk(self):
        self.assertIsNone(self.a.ozet())
        self.a.yazildi(1000, self.s.t)
        self.kalan = None
        self.a.adim()
        self.assertIsNone(self.a.ozet())                           # ölçülemiyorsa sayı uydurulmaz


try:
    import aiohttp
    from aiohttp.test_utils import TestServer
except ImportError:
    aiohttp = None


@unittest.skipIf(aiohttp is None, "aiohttp kurulu değil")
class Web(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        logging.disable(logging.CRITICAL)
        self.k = tempfile.TemporaryDirectory()
        _, cfg = ayar(opsiyon=False)
        cfg["leds"]["transport"], cfg["assist"]["enabled"], cfg["kumanda"]["dizin"] = "esp32", False, self.k.name
        args = argparse.Namespace(sim=True, no_camera=True, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x480", fps=24, flip=False,
                                  yetkisiz=True, yetki_dosyasi=Path(self.k.name) / "yetki.json")
        self.app = bm.build_app(args, cfg)
        self.srv = TestServer(self.app)
        await self.srv.start_server()
        self.s = aiohttp.ClientSession()

    async def asyncTearDown(self):
        await self.s.close()
        await self.srv.close()
        self.k.cleanup()
        logging.disable(logging.NOTSET)

    async def al(self, ws, tur):
        while True:
            d = await asyncio.wait_for(ws.receive_json(), 3)
            if d["type"] == tur:
                return d

    async def test_ping_ve_iki_telefonda_profil(self):
        kok = f"http://{self.srv.host}:{self.srv.port}"
        bag = lambda: self.s.ws_connect(kok + "/ws", headers={"Origin": kok})
        async with bag() as a, bag() as b:
            await a.send_json({"type": "ping", "id": 7})
            self.assertEqual(await self.al(a, "pong"), {"type": "pong", "id": 7, "goruntu": {}})
            await a.send_json({"type": "kumanda", "ne": "profil_ekle", "ad": "Deniz"})
            self.assertTrue((await self.al(a, "kumanda"))["tamam"])
            self.assertEqual((await self.al(b, "kumanda"))["durum"]["profiller"][0]["ad"], "Deniz")


class Yetki(unittest.TestCase):
    def test_kumanda_iletisi_misafire_kapali(self):
        import yetki
        oturum = lambda rol, yaris=False: types.SimpleNamespace(rol=rol, bitti=False, yaris=yaris)
        y = types.SimpleNamespace(gecerli=lambda o: True)
        self.assertFalse(yetki.Yetki.mesaj_izinli(y, oturum(yetki.MISAFIR), "kumanda"))
        self.assertFalse(yetki.Yetki.mesaj_izinli(y, oturum(yetki.MISAFIR, True), "kumanda"))
        self.assertTrue(yetki.Yetki.mesaj_izinli(y, oturum(yetki.SAHIP), "kumanda"))


if __name__ == "__main__":
    unittest.main()
