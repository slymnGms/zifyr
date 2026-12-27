# -*- coding: utf-8 -*-
"""Viraj farı, karşılama ve uğurlama, çarpma sonrası kontrol, hayat defteri. Işık gerçek şeritte, çarpma gerçek araçta denenmedi.
Çalıştır:  python3 -m unittest tests.test_karakter_defter"""
import asyncio
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as N
from unittest import mock

from tests.ortak import PI, zifyr
from tests.test_isik_merkez import Taban, bolge, parlama

sys.path.insert(0, PI)
bm = zifyr()
import carpma_kontrol as ck  # noqa: E402
import hayat_defteri as hd   # noqa: E402
import isik_karakter as ik   # noqa: E402
import isik_merkez           # noqa: E402

try:
    from tests.test_misafir_web import Web
except unittest.SkipTest:
    Web = None


class VirajFari(Taban):
    def don(self, s, sn=1.0, **kw):
        for i in range(int(sn / 0.02)):
            self.t += 0.02
            temel, out = self.kare(s=s * self.p.dir_oran(), **kw)
        return temel, out

    def fark(self, a, b):
        return {(q[0], q[1]) for x, y, q in zip(a, b, self.show.px) if x != y}

    def test_yalniz_donulen_yan_ve_yalniz_parlar(self):
        for s, yan in ((0.3, 1), (-0.3, -1)):
            a, b = self.don(s)
            f = self.fark(a, b)
            self.assertTrue(f and {y for _, y in f} == {yan} and {z for z, _ in f} <= {"v", "gill"}, f)
            self.assertTrue(all(y >= x - 1e-9 for p, q in zip(a, b) for x, y in zip(p, q)))

    def test_kucuk_duzeltmede_yanmaz_ve_yumusak_acilir(self):
        a, b = self.don(0.05)
        self.assertEqual(a, b)
        d = []
        for _ in range(30):
            self.don(0.5, 0.02)
            d.append(self.m.viraj.duzey)
        self.assertLessEqual(max(y - x for x, y in zip(d, d[1:])), 0.02 / ik.VIRAJ_SN + 1e-6)
        self.assertEqual(d[-1], 1.0)

    def test_sinyal_fren_ariza_ve_dortlu_ezilmez(self):
        """Sinyalin ucu, stop bandı, burun altı ve kaput viraj farıyla hiç değişmez."""
        self.assertEqual(isik_merkez.V_PAH, bm.V_SPLIT)
        for kw in ({"sinyal": 1}, {"brake": True, "v": 1.0}, {"stage": "stop"}, {"battery": "low"}, {"sinyal": 1, "brake": True}):
            self.m.viraj.duzey = 1.0
            a, b = self.don(0.6, 0.3, **kw)
            for x, y, (z, side, i, t, u) in zip(a, b, self.show.px):
                if z in ("tail", "intake", "hood", "sill", "fin") or z == "v" and t > bm.V_SPLIT:
                    self.assertEqual(x, y, (kw, z))
        self.m.viraj.duzey = 1.0
        a, b = self.don(0.6, 1.0, dortlu=True)
        self.assertEqual(a, b)
        a, b = self.don(0.6, 1.0, locked=True)
        self.assertEqual(a, b)

    def test_kapatilir_ve_isik_ayarina_uyar(self):
        self.show.user["zones"]["gill"]["on"] = False
        a, b = self.don(0.4)
        self.assertNotIn("gill", {z for z, _ in self.fark(a, b)})
        self.assertTrue(self.m.mesaj({"is": "ayar", "ad": "viraj", "acik": False})["tamam"])
        a, b = self.don(0.4)
        self.assertEqual(a, b)
        self.assertFalse(isik_merkez.denetle(json.loads(json.dumps(self.m.v)))["ayar"]["viraj"])


class SelamVeVeda(Taban):
    def test_dalga_onden_arkaya_gider(self):
        def ilk(z):
            return min(x / 100 for x in range(160) for p in self.show.px if p[0] == z and ik.selam(x / 100, *([p[0]] + list(p[2:]))) > 0.2)
        t = [ilk(z) for z in ("v", "hood", "gill", "sill", "tail")]
        self.assertEqual(t, sorted(t))
        self.assertLess(t[0], 0.15)
        self.assertGreater(t[-1], 0.8)
        self.assertEqual({p[0] for p in self.show.px if ik.selam(0.95, *([p[0]] + list(p[2:]))) == 0} & {"intake"}, {"intake"})      # uyarı ışığı katılmaz
        self.assertTrue(all(ik.selam(ik.SELAM_SN, *([p[0]] + list(p[2:]))) == 0 for p in self.show.px))

    def kapat(self, sn=6.0, **kw):
        """Aracı kapatıp kareleri toplar: (saniye, ön bant toplamı, taban)."""
        self.p.power.state = "on"
        self.kare()
        self.p.power.state, t0, L = "shut", self.t, []
        while self.t - t0 < sn:
            if self.t - t0 > 2:
                self.p.power.state = "off"
            a, b = self.kare(locked=True, **kw)
            L.append((self.t - t0, sum(map(sum, bolge(self.show, b, "v", "sill", "tail"))), a == b))
            self.t += 0.02
        return L

    def test_kapaninca_yanik_kalir_sonra_soner(self):
        L = self.kapat()
        self.assertFalse(L[0][2])
        dur = [x for t, x, _ in L if t < ik.VEDA_DUR]
        self.assertLess(max(dur) - min(dur), 0.05 * max(dur))
        self.assertGreater(dur[0], 2 * L[int(3.6 / 0.02)][1])
        self.assertTrue(all(ayni for t, _, ayni in L if t > ik.VEDA_DUR + ik.VEDA_SON + 0.05))       # sonra kapalı aracın kendi ışığı
        self.assertLessEqual(parlama([(t, x / max(dur)) for t, x, _ in L]), 1)

    def test_stop_ariza_ve_kapali_ayarda_ugurlama_yok(self):
        for ad, kur, geri in (("STOP", lambda: setattr(self.p, "locked", True), lambda: setattr(self.p, "locked", False)),
                              ("arıza", lambda: setattr(self.p, "ariza", "x"), lambda: setattr(self.p, "ariza", None)),
                              ("dörtlü", lambda: self.p.yardim.dortlu.neden.update(carpma=1), lambda: self.p.yardim.dortlu.neden.clear()),
                              ("ayar", lambda: setattr(self.p.konfor.selam, "acik", False), lambda: setattr(self.p.konfor.selam, "acik", True))):
            kur()
            self.assertTrue(all(x[2] for x in self.kapat(1.0)), ad)
            geri()
        self.assertFalse(self.kapat(1.0)[5][2])

    def test_kapanmayi_geciktirmez(self):
        """Gücün sırası ışıktan habersizdir: aynı sürede kapanır; yeniden açınca uğurlama hemen biter."""
        c = {"boot_s": 3.2, "shut_s": 2.0}
        g, v = bm.PowerState(c, 0.0), ik.Veda()
        v.adim(0.0, g.state, False)
        g.press(1.0)
        self.assertEqual((g.state, v.adim(1.0, g.state, False)), ("shut", 0.0))
        self.assertIsNone(g.tick(2.98))
        self.assertEqual(g.tick(3.0), "off")
        self.assertIsNotNone(v.adim(3.0, g.state, False))
        g.press(3.1)
        self.assertIsNone(v.adim(3.1, g.state, False))
        self.assertIsNone(ik.Veda().adim(0.0, "off", False))          # kapalı açılan araç uğurlamaz


class SensorAdi(unittest.TestCase):
    def test_ad_yonden_cikar(self):
        d = {"a": {"a": 0, "r": -0.1}, "b": {"a": 10, "r": 0.1}, "c": {"a": 90, "r": 0.1}, "d": {"a": 180, "r": 0}, "e": {"a": -20, "r": -0.12}}
        self.assertEqual(ck.sensor_adlari(d), {"a": "Ön sol 1", "b": "Ön sağ", "c": "Yan sağ", "d": "Arka orta", "e": "Ön sol 2"})


@unittest.skipIf(Web is None, "aiohttp kurulu değil")
class Canli(Web or unittest.TestCase):
    """Gerçek sunucu ve sürüş döngüsü (benzetim)."""

    async def asyncSetUp(self):
        self.dizin = tempfile.TemporaryDirectory()
        self.yama = mock.patch("olcum_kaydi.klasor", lambda sim: Path(self.dizin.name) / "olcum")
        self.yama.start()
        await super().asyncSetUp()
        self.ck, self.h = self.p.carpma, self.p.defter
        await self.bekle(lambda: self.p.yardim.h.taze(time.monotonic()) and not self.ck.bozuklar(), 8)

    async def asyncTearDown(self):
        await super().asyncTearDown()
        self.yama.stop()
        self.dizin.cleanup()

    async def bekle(self, f, sn=5.0):
        t = time.monotonic()
        while not f():
            if time.monotonic() - t > sn:
                self.fail("beklenen olmadı")
            await asyncio.sleep(0.02)

    def carp(self, hiz=1.6, yon="on"):
        self.p.yardim.olaylar.yayinla("carpma", hiz / 3, yon=yon, hiz_degisimi_mps=hiz, tepe_g=3.0, gaz_kesildi=True)

    async def uc(self, s, **d):
        return await self.post(s, "/api/carpma", d)

    async def temizle(self, s):
        """Üç adımı temiz geçer."""
        await self.bekle(lambda: abs(self.p.v) < 0.05)
        for ne in ("direksiyon", "teker", "sensor"):
            self.assertEqual(self.ck.sira(), ne)
            kod, d = await self.uc(s, **{"is": "basla"})
            self.assertEqual(kod, 200, d)
            if ne == "teker":
                await asyncio.sleep(0.1)
                self.assertEqual((await self.uc(s, **{"is": "it"}))[0], 200)
            if ne != "sensor":
                await self.bekle(lambda: self.ck.asama["evre"] == "soru")
                await self.bekle(lambda: abs(self.p.v) < 0.05)
                self.assertEqual((await self.uc(s, **{"is": "cevap", "tamam": True}))[0], 200)
        await self.bekle(lambda: not self.ck.bekliyor)


class Carpma(Canli):
    async def test_gercek_darbe_araci_durdurur_ve_temiz_cikinca_acilir(self):
        """Konum benzetiminin darbesi: hareket algılama, olay yolu, kilit, dörtlü, kontrol, sürüş."""
        s = await self.sahip()
        async with self.ws(s) as ws:
            async def sur(sn, t=0.5):
                son = time.monotonic() + sn
                while time.monotonic() < son:
                    await ws.send_json({"type": "drive", "t": t, "s": 0, "boost": False})
                    await asyncio.sleep(0.04)
            await ws.send_json({"type": "lock", "on": False})
            await sur(0.2, 0)
            await sur(1.0)
            self.assertGreater(self.p.v, 0.3)
            self.p.yardim.komut({"ne": "dene", "olay": "carp"})
            await sur(0.6)
            self.assertTrue(self.ck.bekliyor)
            self.assertIn("carpma", self.p.yardim.dortlu.neden)
            await sur(2.5)
            self.assertEqual(self.p.out_t, 0.0)
            self.assertLess(abs(self.p.v), 0.05)
            self.assertEqual(self.p.engel_nedeni(time.monotonic()), ck.NEDEN)
            await self.temizle(s)
            self.assertNotIn("carpma", self.p.yardim.dortlu.neden)
            await sur(0.4)
            self.assertEqual(self.p.out_t, 0.0)                       # basılı duran gazla fırlamaz
            await sur(0.2, 0)
            await sur(0.6)
            self.assertGreater(self.p.out_t, 0.0)
        g = self.ck.v["gecmis"][-1]
        self.assertEqual((g["onarilan"], g["sayi"]), ([], 1))

    async def test_kilit_atlatilamaz(self):
        s = await self.sahip()
        self.carp()
        self.p.set_power(False)
        await self.bekle(lambda: self.p.power.state == "off")
        self.p.set_power(True)
        await self.bekle(lambda: self.p.power.state == "on")
        self.p.set_lock(True)
        self.p.set_lock(False)
        self.assertEqual(self.p.engel_nedeni(time.monotonic()), ck.NEDEN)
        self.assertEqual((await self.uc(s, **{"is": "cevap", "tamam": True}))[0], 409)
        self.assertEqual((await self.uc(s, **{"is": "bitir"}))[0], 409)
        self.assertTrue(self.ck.kayit.bosalt())
        y = ck.Kalici(Path(self.dizin.name), "carpma_kontrol", ck._denetle)             # yeniden başlayan araç
        self.assertIsNotNone(y.veri["bekleyen"])
        async with self.telefon().get(self.kok + "/api/carpma") as r:                    # girişsiz telefon
            self.assertEqual(r.status, 401)

    async def test_kusur_kilidi_tutar_onarim_kayda_gecer(self):
        s = await self.sahip()
        self.carp()
        self.assertEqual((await self.uc(s, **{"is": "basla"}))[0], 200)
        await self.bekle(lambda: self.ck.asama["evre"] == "soru", 6)
        await self.uc(s, **{"is": "cevap", "tamam": False})
        kod, d = await self.uc(s, **{"is": "iptal"})
        self.assertEqual((d["sira"], d["adimlar"][0]["durum"]), ("direksiyon", "kusur"))
        self.assertIn("carpma", self.p.koruma.kilitler)
        await self.temizle(s)
        self.assertEqual(self.ck.v["gecmis"][-1]["onarilan"], ["direksiyon"])
        self.assertEqual(self.h.v["toplam"]["onarim"], 1)
        self.assertEqual(self.h.v["toplam"]["carpma"], 1)

    async def test_direksiyon_yalniz_acik_ve_stopsuz_aracta_oynar(self):
        s = await self.sahip()
        self.carp()
        self.p.set_lock(True)
        kod, d = await self.uc(s, **{"is": "basla"})
        self.assertEqual(kod, 409)
        self.assertIn("STOP", d["metin"])
        self.p.set_lock(False)
        self.carp()
        await self.uc(s, **{"is": "basla"})
        uc = []
        t = time.monotonic()
        while time.monotonic() - t < 2.6:
            uc.append(self.p.out_s)
            self.assertEqual(self.p.out_t, 0.0)
            await asyncio.sleep(0.05)
        self.assertGreater(max(uc), 0.3)
        self.assertLess(min(uc), -0.3)
        self.ck.iptal()
        await self.uc(s, **{"is": "basla"})
        await asyncio.sleep(0.8)
        self.p.set_lock(True)                                         # STOP hareketi keser
        await self.bekle(lambda: self.ck.asama is None)
        self.assertEqual(self.p.out_s, 0.0)
        self.assertIn("STOP", self.ck.notu)

    async def test_yeni_bozulan_sensor_dusurur_eskisi_dusurmez(self):
        self.carp()
        self.ck.v["adim"] = {a: {"durum": "temiz", "metin": "", "kusurlu": False} for a in ("direksiyon", "teker")}
        gercek = self.ck.bozuklar
        for onceki, durum in (([], "kusur"), (["Park sensörü, ön sol 1"], None)):
            self.ck.bozuklar = lambda: {"Park sensörü, ön sol 1": "Yanıt vermiyor"}
            self.ck.v["bekleyen"]["onceki"] = onceki
            self.assertIsNone(self.ck.basla())
            await self.bekle(lambda: self.ck.asama is None, 5)
            self.assertEqual((self.ck.v["adim"].get("sensor") or {}).get("durum"), durum)
            self.assertEqual(self.ck.bekliyor, durum == "kusur")
        self.ck.bozuklar = gercek

    async def test_itilmeyen_arac_gecmez(self):
        self.carp()
        self.ck.v["adim"] = {"direksiyon": {"durum": "temiz", "metin": "", "kusurlu": False}}
        self.assertIsNone(self.ck.basla())
        self.ck.asama["t"] -= ck.IT_SN
        await self.bekle(lambda: self.ck.asama is None)
        self.assertEqual(self.ck.v["adim"]["teker"]["durum"], "kusur")

    async def test_unutma_korumasi_calisir(self):
        self.carp()
        self.assertIsNone(self.p.koruma._engel())
        self.p.koruma.kilitler["guncelleme"] = "güncelleniyor"
        self.assertEqual(self.p.koruma._engel(), "güncelleniyor")

    async def test_kapali_araca_degen_darbe_sayilmaz(self):
        self.p.power.state = "off"
        self.carp()
        self.assertFalse(self.ck.bekliyor)

    async def test_yeniden_carparsa_bastan(self):
        self.carp(1.2)
        self.ck.v["adim"] = {"direksiyon": {"durum": "temiz", "metin": "", "kusurlu": True}}
        self.carp(2.0, "sol")
        b = self.ck.v["bekleyen"]
        self.assertEqual((b["sayi"], b["hiz"], b["yon"], self.ck.sira()), (2, 2.0, "sol", "direksiyon"))
        self.assertTrue(self.ck.v["adim"]["direksiyon"]["kusurlu"])      # bulunmuş kusur unutulmaz

    async def test_sayfa_ve_telemetri(self):
        s = await self.sahip()
        for yol in ("/carpma", "/defter"):
            kod, m = await self.get(s, yol)
            self.assertEqual((kod, "<main" in m), (200, True))
        self.assertIsNone(self.p.telemetry()["carpma"])
        self.carp()
        self.assertEqual(self.p.telemetry()["carpma"], {"adim": "direksiyon", "ad": "Direksiyon", "biten": 0, "toplam": 3})


class Sahte:
    """Hayat defterinin okuduğu kadar araç."""

    def __init__(self):
        self.k = N(d={"yol_m": 0.0, "surus_sn": 0.0})
        self.bakim = N(kullanim=self.k, takip=N(gecmis=[]))
        self.surus = N(n=1, hiz=0.0, tahmin=False)
        self.tur = N(turlar=[], oturum="a")
        self.isaret, self.carpma, self.v = N(tur=self.tur), None, 1.0
        self.cfg, self.oz = {"donanim": {"teker_hizi": True}}, {"tur_sayaci": {"acik": True}}


class Defter(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dizin, self.p, self.now = Path(d.name), Sahte(), 0.0
        self.saat = time.mktime((2026, 11, 20, 12, 0, 0, 0, 0, -1))
        self.h = self.ac()

    def ac(self):
        h = hd.HayatDefteri(self.p, self.dizin, lambda: self.saat)
        self.addCleanup(h.kayit.kapat)
        h.adim(self.now)
        return h

    def sur(self, m, hiz=3.0, n=None):
        if n:
            self.p.surus = N(n=n, hiz=0.0, tahmin=False)
            self.tik()
        for _ in range(4):
            self.p.k.d["yol_m"] += m / 4
            self.p.k.d["surus_sn"] += m / 4 / hiz
            self.p.surus.hiz = hiz
            self.tik()

    def tik(self):
        self.now += 1.01
        self.h.adim(self.now)

    def test_yol_ilkler_ve_ay_karti(self):
        self.sur(400)
        self.sur(700, 6.0, n=2)
        o = self.h.ozet()
        self.assertAlmostEqual(o["km"], 1.1)
        self.assertEqual({x["id"] for x in o["ilk"] if x["oldu"]}, {"surus", "km1", "hiz20"})
        self.assertEqual((o["aylar"][0]["ay"], o["aylar"][0]["surus"], round(o["aylar"][0]["km"], 2)), ("2026-11", 2, 1.1))
        self.assertAlmostEqual(o["hiz"], 21.6)
        self.assertIsNone(o["yeni"])                                  # ay bitmeden kart çıkmaz
        self.saat += 15 * 86400
        self.sur(50)
        o = self.h.ozet()
        self.assertEqual([x["ay"] for x in o["aylar"]], ["2026-12", "2026-11"])
        self.assertEqual((o["yeni"], self.h.telemetri()), ("2026-11", {"kart": "2026-11"}))
        self.h.goruldu("2026-11")
        self.assertIsNone(self.h.yeni_kart())

    def test_tahmin_edilen_hiz_ve_kisa_kipirti_sayilmaz(self):
        self.p.surus.tahmin = True
        self.sur(4, 9.0)
        o = self.h.ozet()
        self.assertEqual((o["hiz"], o["toplam"]["surus"], [x for x in o["ilk"] if x["oldu"]]), (None, 0, []))

    def test_en_iyi_tur_bir_kez_sayilir(self):
        self.p.tur.turlar = [21000, 19500]
        self.tik()
        self.tik()
        self.p.tur.turlar = [21000, 19500, 20000]
        self.tik()
        self.p.tur.oturum, self.p.tur.turlar = "b", [18000]
        self.tik()
        o = self.h.ozet()
        self.assertEqual((o["toplam"]["tur"], o["tur"]["ms"], o["aylar"][0]["enIyi"]), (4, 18000, 18000))

    def test_bakim_onarim_sayilir_geri_alinan_sayilmaz(self):
        self.p.bakim.takip.gecmis = [{"no": 1, "ad": "Teker", "zaman": self.saat, "geri": None}, {"no": 2, "ad": "Kayış", "zaman": self.saat, "geri": 5.0}]
        self.tik()
        self.tik()
        self.assertEqual(self.h.v["toplam"]["onarim"], 1)
        self.assertEqual([x["ad"] for x in self.h.ozet()["olaylar"]], ["Teker"])

    def test_saatsiz_gecen_yol_saat_ogrenilince_aya_yazilir(self):
        t, self.saat = self.saat, None
        self.sur(100)
        self.assertEqual((self.h.v["ay"], round(self.h.ozet()["km"], 2)), ({}, 0.1))
        self.saat = t
        self.sur(20)
        a = self.h.v["ay"]["2026-11"]
        self.assertEqual((round(a["m"]), a["surus"]), (120, 1))

    def test_silince_sifirdan_baslar_sayaca_dokunmaz(self):
        self.sur(1500)
        self.h.sil()
        o = self.h.ozet()
        self.assertEqual((o["km"], o["aylar"], [x for x in o["ilk"] if x["oldu"]], o["toplam"]["surus"]), (0.0, [], [], 0))
        self.assertEqual(self.p.k.d["yol_m"], 1500)
        self.h.kayit.bosalt()
        self.h = self.ac()
        self.assertEqual(self.h.ozet()["km"], 0.0)

    def test_yeniden_acilinca_surer_bozuk_kayitta_calisir(self):
        self.sur(1200)
        self.h.yaz()
        self.h.kayit.bosalt()
        self.h = self.ac()
        self.assertIn("km1", self.h.v["ilk"])
        self.assertEqual(self.h.v["toplam"]["surus"], 1)
        self.h.kayit.kapat()
        for y in self.dizin.glob("hayat_defteri.*.json"):
            y.write_text("{", encoding="utf-8")
        self.h = self.ac()
        self.assertTrue(self.h.ozet()["bozuk"])

    def test_once_surulmus_arac_gunsuz_ilk_yazar(self):
        self.p.k.d["yol_m"] = 12_000
        (self.dizin / "x").mkdir()
        h = hd.HayatDefteri(self.p, self.dizin / "x", lambda: self.saat)
        self.addCleanup(h.kayit.kapat)
        self.assertEqual({k: v for k, v in h.v["ilk"].items()}, {"surus": None, "km1": None, "km10": None})
        self.assertEqual(h.ozet()["km"], 12.0)


class DefterWeb(Canli):
    async def test_silme_onay_ister_ve_yalniz_sahip(self):
        s = await self.sahip()
        self.assertEqual((await self.post(s, "/api/defter", {"is": "sil"}))[0], 409)
        self.assertEqual((await self.post(s, "/api/defter", {"is": "sil", "onay": True}))[0], 200)
        async with self.telefon().get(self.kok + "/api/defter") as r:
            self.assertEqual(r.status, 401)


def load_tests(loader, tests, _):
    s = unittest.TestSuite()
    for c in (VirajFari, SelamVeVeda, SensorAdi, Carpma, Defter, DefterWeb):
        s.addTests(c(n) for n in loader.getTestCaseNames(c) if not (Web and hasattr(Web, n)))
    return s


if __name__ == "__main__":
    unittest.main()
