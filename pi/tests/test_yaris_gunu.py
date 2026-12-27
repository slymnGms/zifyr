# -*- coding: utf-8 -*-
"""Yarış günü, tek araç (yaris_gunu.py): pit durağı, sanal pist, kayıtlı rakip ve bayrak ışığı. İşaretler yapay kameradan gerçekten
tanınır (cv2 ister); aracın fiziği Pilot’un modelinden ayrıdır. Gerçek araçta denenmedi."""
import json
import math
import tempfile
import types
import unittest

from tests.isaret_ortak import Dunya, S, bm
from tests.test_isik_merkez import Taban as IsikTaban, bolge, parlama
import pit             # noqa: E402
import tur_rakip       # noqa: E402
import yaris_gunu      # noqa: E402
import yaris_guc       # noqa: E402
import yaris_isik      # noqa: E402
import yetki as yt     # noqa: E402
from yaris import kayitli_tur as kt      # noqa: E402

BOY = 0.16


class Yetki:
    """Yetki'nin pitin kullandığı yüzü."""
    def __init__(self, p):
        self.p, self.surucu = p, None

    def birak(self, bag=None, neden=""):
        self.surucu = None
        self.p.release(neden)


class Taban(unittest.TestCase):
    def kur(self, levhalar=(), dizin=None, **kw):
        """levhalar: [(no, X, Y)] yüzü geriye bakan levhalar; araç x yönünde sürer."""
        d = Dunya(**kw)
        self.addCleanup(d.kapat)
        d.sabit = list(levhalar)

        def gorunen(d):
            u = []
            for no, X, Y in d.sabit:
                f, r = d.goreli(X, Y)
                if 0.05 < f < 5:
                    u.append(S.levha(no, f, r, 0.14, 180 - math.degrees(d.yon), BOY))
            return u
        d.levhalar = gorunen
        d.gun = yaris_gunu.Gun(d.p, d.cfg, d.m, dizin, saat=lambda: bm.time.t)
        d.cikis, ham = [], d.p.yardim.gaz

        def gaz(out, p):
            y = ham(out, p)
            d.cikis.append((out, y))
            return y
        d.p.yardim.gaz = gaz
        d.sur(0.5, (0.0, 0.0))
        return d

    def burun(self, d):
        return d.x + d.g["front_m"]


class Pit(Taban):
    def test_cagrilmadan_durmaz(self):
        d = self.kur([(80, 6.0, 0.5)])
        d.sur(8, (0.8, 0.0))
        self.assertGreater(self.burun(d), 6.5)

    def test_yavaslar_cizgide_durur_sure_dolunca_birakir(self):
        for gaz in (0.4, 0.8):
            with self.subTest(gaz=gaz):
                d = self.kur([(80, 7.0, 0.5)])
                self.assertIsNone(d.gun.is_("pit", "cagir", {}))
                evre, t = [], {}

                def her(d):
                    e = d.gun.pit.ozet(d.t0)["evre"]
                    if not evre or evre[-1] != e:
                        evre.append(e)
                        t[e] = d.t0
                d.sur(20, (gaz, 0.0), her)                   # sürücü gazı hiç bırakmıyor
                self.assertEqual(evre, ["cagrildi", "yaklasiyor", "dolum", "tamam"])
                self.assertAlmostEqual(t["tamam"] - t["dolum"], 5.0, delta=0.1)
                self.assertTrue(-0.25 < 7.0 - self.burun(d) < 0.45, 7.0 - self.burun(d))
                self.assertAlmostEqual(d.v, 0.0, places=2)   # basılı kalan gaz aracı fırlatmaz
                d.sur(0.3, (0.0, 0.0))
                d.sur(4, (0.5, 0.0))
                self.assertGreater(self.burun(d), 8.0)
                self.assertEqual((d.gun.pit.acik, d.gun.pit.sayi), (False, 1))
                self.assertTrue(all(y <= x + 1e-9 for x, y in d.cikis))      # hiçbir an gazı artırmadı

    def test_vazgecince_ve_levha_yokken_surulur(self):
        d = self.kur([(80, 6.0, 0.5)])
        d.gun.is_("pit", "cagir", {})
        d.sur(9, (0.8, 0.0))
        self.assertEqual(d.gun.pit.durak.evre, "dolum")
        d.gun.is_("pit", "vazgec", {})
        d.sur(0.2, (0.0, 0.0))
        d.sur(2, (0.8, 0.0))
        self.assertGreater(d.v, 0.4)
        d = self.kur([])
        d.gun.is_("pit", "cagir", {})
        d.sur(6, (0.5, 0.0))
        self.assertGreater(d.v, 0.5)
        self.assertTrue(d.gun.pit.acik)                      # çağrı sonraki tura kalır
        d.gun.is_("pit", "vazgec", {})
        self.assertFalse(d.gun.pit.acik)

    def test_stop_ustte(self):
        d = self.kur([(80, 6.0, 0.5)])
        d.gun.is_("pit", "cagir", {})
        d.sur(1.5, (0.5, 0.0))
        d.p.set_lock(True) if hasattr(d.p, "set_lock") else d.p.toggle("lock")
        d.sur(2, (0.5, 0.0))
        self.assertAlmostEqual(d.v, 0.0, places=2)
        self.assertEqual(d.p.out_t, 0.0)

    def test_yarista_calismaz_ve_ayar_siniri(self):
        d = self.kur()
        d.p.yaris_ajan = types.SimpleNamespace(bagli=True)
        self.assertIn("Yarıştayken", d.gun.is_("pit", "cagir", {}))
        for s in (2, 31, None, True, float("nan"), "5"):
            self.assertTrue(d.gun.is_("pit", "ayar", {"sure": s}), s)
        self.assertIsNone(d.gun.is_("pit", "ayar", {"sure": 10}))
        self.assertEqual(d.gun.pit.ozet(0)["sure"], 10)
        self.assertTrue(d.gun.is_("pit", "yok", {}) and d.gun.is_("baska", "cagir", {}))

    def test_hata_suruse_dokunmaz(self):
        d = self.kur([(80, 6.0, 0.5)])
        d.gun.is_("pit", "cagir", {})
        d.gun.pit.gaz = lambda out, p: 1 / 0
        import logging
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        d.sur(6, (0.5, 0.0))
        self.assertGreater(d.v, 0.5)
        self.assertEqual(d.gun.ozet()["pit"], {"bozuk": True})


class Devir(Taban):
    def hazir(self):
        d = self.kur([(80, 5.0, 0.5)])
        a, b = (yt.Baglanti(yt.Oturum(yt.SAHIP, "x")) for _ in range(2))
        d.gun.pit.y, d.gun.pit.ekranlar = Yetki(d.p), lambda: [a, b]
        d.gun.pit.y.surucu = a
        return d, a, b

    def test_yalniz_durakta_gecer_ve_veren_suremez(self):
        d, a, b = self.hazir()
        self.assertIn("dururken", d.gun.is_("pit", "devret", {}))
        d.gun.is_("pit", "cagir", {})
        d.sur(2, (0.5, 0.0))
        self.assertIn("dururken", d.gun.is_("pit", "devret", {}))      # giderken geçmez
        d.sur(8, (0.5, 0.0))
        self.assertTrue(d.gun.pit.ozet(d.t0)["devredilir"])
        self.assertIsNone(d.gun.is_("pit", "devret", {}))
        self.assertIsNone(d.gun.pit.y.surucu)
        self.assertTrue(d.gun.pit.sur(a))
        self.assertFalse(d.gun.pit.sur(b))
        d.gun.pit.y.surucu = b
        d.sur(0.1)
        self.assertFalse(d.gun.pit.sur(a))
        self.assertIn("geçti", d.gun.pit.olay)

    def test_alan_olmazsa_geri_doner(self):
        d, a, b = self.hazir()
        d.gun.is_("pit", "cagir", {})
        d.sur(10, (0.5, 0.0))
        d.gun.is_("pit", "devret", {})
        d.sur(pit.DEVIR_S + 1)
        self.assertFalse(d.gun.pit.sur(a))
        d.gun.pit.y.surucu = a
        d.gun.pit.ekranlar = lambda: [a]
        self.assertIn("ikinci", d.gun.is_("pit", "devret", {}))


class Sanal(Taban):
    def test_tur_sirayla_gecince_sayilir_ve_araca_dokunmaz(self):
        d = self.kur([(81, 3.0, 0.6), (82, 7.0, 0.6), (81, 11.0, 0.6), (82, 15.0, 0.6), (81, 19.0, 0.6)])
        d.gun.is_("sanal", "ayar", {"engel": False})
        self.assertIsNone(d.gun.is_("sanal", "ac", {}))
        gorulen = []
        d.sur(20, (0.9, 0.0), lambda d: gorulen.append(d.gun.ozet()["sanal"]["kapi"]))
        o = d.gun.ozet()["sanal"]
        self.assertGreater(self.burun(d), 19.2)
        self.assertEqual((o["tur"], o["ceza"]), (2, 0.0))
        self.assertAlmostEqual(o["son"] / 1000, 8.0 / d.v, delta=0.4)
        self.assertTrue(any(gorulen) and all(k[1] > -1.1 for l in gorulen for k in l))
        self.assertTrue(all(x == y for x, y in d.cikis))

    def test_cizilen_yer_gercek_yerle_tutar(self):
        d = self.kur([(81, 5.0, 0.6)])
        d.gun.is_("sanal", "ac", {})
        hata = []

        def her(d):
            for i, x, y, a in d.gun.ozet()["sanal"]["kapi"]:
                f, r = d.goreli(5.0, 0.6)
                hata.append(math.hypot(x - f, y - r))
        d.sur(6, lambda d: (0.4, 0.12 * math.sin(d.t0)), her)
        self.assertGreater(len(hata), 50)
        self.assertLess(sorted(hata)[int(0.9 * len(hata))], 0.2)

    def test_kapinin_disi_ve_atlanan_kapi_turu_bozar(self):
        d = self.kur([(81, 3.0, 0.6), (82, 7.0, -0.4), (81, 11.0, 0.6)])      # ikinci kapı solda kalır
        d.gun.is_("sanal", "ac", {})
        d.sur(14, (0.9, 0.0))
        self.assertGreater(self.burun(d), 11.2)
        self.assertEqual(d.gun.ozet()["sanal"]["tur"], 0)
        self.assertIsNotNone(d.gun.ozet()["sanal"]["sure"])

    def test_sanal_engel_ceza_yazar_gercek_engelde_cizilmez(self):
        d = self.kur([(81, 4.0, 0.6)])
        s = d.gun.parca["sanal"]
        d.gun.is_("sanal", "ac", {})
        d.sur(1.6, (0.4, 0.0))
        self.assertEqual(len(d.gun.ozet()["sanal"]["engeller"]), 1)
        d.engeller = lambda d: [("d", 1.6, -1.0, 1.6, 1.0)]  # gerçek duvar 1,1 m önde
        d.sur(0.3, (0.0, 0.0))
        o = d.gun.ozet()["sanal"]
        self.assertEqual((o["engeller"], o["gercek"]), ([], True))
        d.engeller = lambda d: []
        s.bas, s.engeller = d.t0, [{"X": self.burun(d) + 0.6, "Y": d.y, "a": 0.0}]
        d.sur(2.5, (0.4, 0.0))
        self.assertGreaterEqual(s.sira, 1)

    def test_gorulmeyen_kapi_ekrandan_kalkar(self):
        d = self.kur([(81, 4.0, 0.6)])
        d.gun.is_("sanal", "ac", {})
        d.sur(1.2, (0.3, 0.0))
        self.assertTrue(d.gun.ozet()["sanal"]["kapi"])
        d.sabit = []
        d.sur(1.2, (0.0, 0.0))
        self.assertEqual(d.gun.ozet()["sanal"]["kapi"], [])


def kayit(sure=8.0, boy=8.0, ad="Can"):
    return kt.kur(ad, [(0.0, 0.0), (1.0, sure)], boy, [[i * boy / kt.NOKTA, 0.0] for i in range(kt.NOKTA + 1)])


class Rakip(Taban):
    def tur(self, d, sn, gaz=0.9):
        d.m.mesaj({"is": "turAc"}, 7)
        d.sur(sn, (gaz, 0.0))
        return d.gun.ozet()["rakip"]

    def test_fark_olculur(self):
        d = self.kur([(10, 2.0, 0.55), (10, 10.0, 0.55), (10, 18.0, 0.55)])
        self.assertIsNone(d.gun.is_("rakip", "yukle", {"kayit": kayit(sure=16.0)}))
        self.assertIsNone(d.gun.ozet()["rakip"]["fark"])
        o = self.tur(d, 7)
        t, boy = d.t0 - d.m.tur.bas, self.burun(d) - 2.0
        self.assertAlmostEqual(o["fark"], t - 2 * boy, delta=0.45)      # rakip metre başına 2 sn gidiyor
        self.assertLess(o["fark"], -1.0)
        d.sur(6, (0.9, 0.0))
        o = d.gun.ozet()["rakip"]
        self.assertGreater(len(d.m.tur.turlar), 0)
        self.assertEqual(o["son"], d.m.tur.turlar[-1] - 16000)
        self.assertFalse(o["baska"])

    def test_baska_pist_soylenir(self):
        d = self.kur([(10, 2.0, 0.55), (10, 10.0, 0.55)])
        d.gun.is_("rakip", "yukle", {"kayit": kayit(boy=30.0, sure=30.0)})
        o = self.tur(d, 13)
        self.assertEqual((o["baska"], o["son"], o["fark"]), (True, None, None))

    def test_dosyada_konum_yok_bozuk_dosya_alinmaz_kalici(self):
        T = {"sure_ms": 9000, "yol_m": 12.3, "an": [i * 0.045 for i in range(201)], "iz": [[i * 0.05, 0.0] for i in range(201)], "lat": 41.0}
        k = tur_rakip.paketle("Deniz’in turu", T)
        self.assertEqual(set(k), {"surum", "tur", "ad", "sure_ms", "yol_m", "an", "iz"})
        self.assertLess(len(json.dumps({"kayit": k}, separators=(",", ":"))), 4096)
        with tempfile.TemporaryDirectory() as z:
            d = self.kur(dizin=z)
            for kotu in (None, {}, {"kayit": 3}, {**k, "an": []}):
                self.assertTrue(d.gun.is_("rakip", "yukle", {"kayit": kotu}))
            d.gun.is_("rakip", "yukle", {"kayit": {**k, "lat": 41.0, "tarih": "2026-12-25"}})
            d.gun.is_("pit", "ayar", {"sure": 12})
            d.gun.kayit.kapat()
            y = yaris_gunu.Gun(d.p, d.cfg, d.m, z, saat=lambda: bm.time.t)
            self.assertEqual((y.parca["rakip"].kayit, y.pit.sure), (k, 12))
            y.is_("rakip", "birak", {})
            self.assertIsNone(y.ozet()["rakip"])
            y.kayit.kapat()


class Bayrak(IsikTaban):
    def seri(self, ad, sn=4.0, **kw):
        """Bayrak ad iken kareler: [(t, temel, çizilen)]"""
        s = types.SimpleNamespace(acik=True, bayrak=ad, bayat=lambda t: False, isik="")
        self.p.yaris_ajan = types.SimpleNamespace(bagli=True, sinir=types.SimpleNamespace(sinir=s))
        u = []
        for i in range(int(sn * 30)):
            self.t += 1 / 30
            u.append((self.t, *self.kare(**kw)))
        return u

    def test_yalniz_marspiyel_ve_uc_cakmadan_az(self):
        for ad in yaris_isik.RENK:
            with self.subTest(ad=ad):
                u = self.seri(ad)
                self.assertNotEqual(bolge(self.show, u[-1][2], "sill"), bolge(self.show, u[-1][1], "sill"))
                for t, temel, cik in u:
                    for q, a, b in zip(self.show.px, temel, cik):
                        if q[0] != "sill":
                            self.assertEqual(a, b, q[0])
                sill = [i for i, q in enumerate(self.show.px) if q[0] == "sill"]
                for i in sill[::5]:
                    self.assertLessEqual(parlama([(t, max(c[i])) for t, _, c in u]), 2 if ad in ("sari", "damali") else 0)

    def test_kirmizi_ve_mavi_birlikte_yanmaz(self):
        self.seri("kirmizi", 1.5)
        for t, _, cik in self.seri("mavi", 1.5):
            c = bolge(self.show, cik, "sill")
            kirmizi, mavi = any(r > 0.2 and b < 0.1 for r, g, b in c), any(b > 0.2 and r < 0.1 for r, g, b in c)
            self.assertFalse(kirmizi and mavi)

    def guc(self, ad, sn, sure=2.0, bayrak="", kalan=None, **kw):
        """Güç sürerken kareler; kalan verilmezse süre gerçekten işler."""
        etki = {{"vuruldu": "yavas"}.get(ad, ad): [7, 0.0, sure]}
        s = types.SimpleNamespace(acik=True, bayrak=bayrak, bayat=lambda t: False, isik=ad, guc=types.SimpleNamespace(etki=etki))
        self.p.yaris_ajan = types.SimpleNamespace(bagli=True, sinir=types.SimpleNamespace(sinir=s))
        u, asil = [], yaris_guc.time.monotonic
        self.addCleanup(setattr, yaris_guc.time, "monotonic", asil)
        for i in range(int(sn * 30)):
            self.t += 1 / 30
            yaris_guc.time.monotonic = lambda g=i / 30: sure * (1 - kalan) if kalan is not None else g
            u.append((self.t, *self.kare(**kw)))
        yaris_guc.time.monotonic = asil
        return u

    def test_guc_isigi_yalniz_marspiyelde_ve_bayraktan_ayri(self):
        yanan = {}
        for ad in yaris_isik.GUC_RENK:
            u = self.guc(ad, 1.5, sure=3.0)
            for _, temel, cik in u:
                for q, a, b in zip(self.show.px, temel, cik):
                    if q[0] != "sill":
                        self.assertEqual(a, b, q[0])
            sill = [i for i, q in enumerate(self.show.px) if q[0] == "sill"]
            for i in sill[::5]:                              # hiçbiri saniyede üçten çok parlamaz
                self.assertLessEqual(parlama([(t, max(c[i])) for t, _, c in u]), 2)
            yanan[ad] = [max(c) > 0.2 for c in bolge(self.show, u[-1][2], "sill")]
            self.assertTrue(any(yanan[ad]), ad)
            self.assertFalse(all(yanan[ad]), ad + ": dolu bant bayrağındır")
        self.assertNotEqual(yanan["kalkan"], yanan["it"])

    def test_vurulma_cizgisi_sureyle_kisalir(self):
        n = [sum(max(c) > 0.2 for c in bolge(self.show, self.guc("vuruldu", 1.0, kalan=k)[-1][2], "sill")) for k in (0.9, 0.5, 0.2)]
        self.assertGreater(n[0], n[1])
        self.assertGreater(n[1], n[2])
        self.assertGreater(n[2], 0)

    def test_bayrak_gucten_ustundur_stop_ikisini_de_keser(self):
        self.guc("it", 1.0, bayrak="sari")
        self.assertEqual(self.m.yaris_isik.ad, "sari")
        for _, temel, cik in self.guc("vuruldu", 0.5, locked=True)[-3:]:
            self.assertEqual(bolge(self.show, temel, "sill"), bolge(self.show, cik, "sill"))

    def test_dortlu_kilit_ve_yaris_disinda_cizilmez(self):
        for kw in ({"dortlu": True}, {"locked": True}):
            for _, temel, cik in self.seri("sari", 0.5, **kw)[-3:]:
                self.assertEqual(bolge(self.show, temel, "sill"), bolge(self.show, cik, "sill"))
        self.seri("sari", 1)
        self.p.yaris_ajan.bagli = False
        self.assertEqual(yaris_isik.bayrak(self.p), "")


if __name__ == "__main__":
    unittest.main()
