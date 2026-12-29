# -*- coding: utf-8 -*-
"""Gerçek sürüş kipi (../../gercek-surus.md): elle sinyal kuralı, kipin araçtaki yeri, kolun tuşu, sürüş özeti."""
import asyncio
import os
import tempfile
import types
import unittest
from unittest import mock

import isik_ek
import isik_sade
import konfor
import kol_atama
import kor_nokta
import kumanda
from tests.test_konfor import EKRAN, Arac


class Kural(unittest.TestCase):
    def setUp(self):
        self.S = isik_ek.ElleSinyal()

    def test_kisa_dokunus_tam_uc_cakis(self):
        for yon in (-1, 1):
            self.S.bas(10.0, yon)
            self.S.birak(10.1)
            n = [self.S.adim(10 + i / 100, 0.0) for i in range(400)]
            sure = n.count(yon) / 100
            self.assertAlmostEqual(sure, 3 / 1.4, delta=0.02)
            yanik = [isik_ek.evre(10 + i / 100, 10.0) < 0.5 for i in range(n.count(yon))]
            self.assertTrue(yanik[0])                       # basıldığı anda yanar
            self.assertEqual(sum(a and not b for a, b in zip(yanik, yanik[1:])), 3)

    def test_basili_tutunca_donus_bitene_dek(self):
        self.S.bas(0.0, 1)
        self.S.birak(0.5)
        self.assertEqual(self.S.adim(30.0, 0.0), 1)          # dönüş başlamadan sönmez
        self.assertEqual(self.S.adim(30.1, -0.8), 1)         # öteki yana kırmak dönüş sayılmaz
        for t, s in ((31.0, 0.6), (31.2, 0.6), (32.0, 0.25)):
            self.assertEqual(self.S.adim(t, s), 1)
        self.assertEqual(self.S.adim(32.1, 0.1), 0)          # direksiyon toplandı

    def test_kisa_dokunustan_sonra_donerse_acik_kalir(self):
        self.S.bas(0.0, -1)
        self.S.birak(0.1)
        self.S.adim(1.0, -0.5)
        self.S.adim(1.2, -0.5)
        self.assertEqual(self.S.adim(9.0, -0.5), -1)
        self.assertEqual(self.S.adim(9.1, 0.0), 0)

    def test_yeniden_basmak_sondurur_oteki_yan_gecer(self):
        self.S.bas(0.0, 1)
        self.S.birak(0.5)
        self.S.bas(1.0, 1)
        self.S.birak(1.1)
        self.assertEqual(self.S.adim(1.2, 0.0), 0)
        self.S.bas(2.0, 1)
        self.S.birak(2.5)
        self.S.bas(3.0, -1)
        self.assertEqual(self.S.adim(3.0, 0.0), -1)

    def test_birakma_iletisi_kaybolursa(self):
        self.S.bas(0.0, 1)
        self.assertEqual(self.S.adim(0.5, 0.0), 1)
        self.S.birak(0.5)
        self.assertEqual(self.S.adim(20.0, 0.0), 1)


class Kip(Arac):
    def isikla(self, sn, **kw):
        """Sür ve ışık karesini de iste: kural orada ilerler."""
        for _ in range(round(sn * 25)):
            self.sur(0.04, **kw)
            self.k.isik(self.saat())

    def yolla(self, **d):
        async def bos(x):
            pass
        asyncio.run(self.k.mesaj(d, EKRAN, bos))

    def ac(self):
        self.yolla(ne="gercek", **{"is": "acik"}, on=True)

    def test_varsayilan_kapali_eski_kural(self):
        self.assertFalse(self.k.ozet()["gercek"]["acik"])
        self.yolla(ne="sinyal", yon=1, on=True)
        self.assertEqual(self.k.isik(self.saat())["sinyal"], 0)      # kip kapalıyken düğme etkisiz
        self.isikla(0.6, t=0.4, s=1.0)
        self.assertEqual(self.k.ozet()["sinyal"], 1)         # direksiyondan yanar

    def test_kipte_yalniz_elle(self):
        self.ac()
        self.isikla(0.6, t=0.4, s=1.0)
        self.assertEqual(self.k.ozet()["sinyal"], 0)
        self.isikla(0.6, t=0.4, s=0.0)
        self.yolla(ne="sinyal", yon=-1, on=True)
        self.assertEqual(self.k.isik(self.saat())["sinyal"], -1)
        self.yolla(ne="gercek", **{"is": "sinyal"}, on=False)        # yalnız bu madde kapandı
        self.assertEqual(self.k.isik(self.saat())["sinyal"], 0)
        self.isikla(0.6, t=0.4, s=1.0)
        self.assertEqual(self.k.ozet()["sinyal"], 1)

    def test_stop_ve_kopma_sondurur(self):
        self.ac()
        self.yolla(ne="sinyal", yon=1, on=True)
        self.p.set_lock(True)
        self.assertEqual(self.k.isik(self.saat())["sinyal"], 0)
        self.yolla(ne="sinyal", yon=1, on=True)
        self.assertEqual(self.k.elle.yon, 0)                 # kilitliyken yanmaz
        self.p.set_lock(False)
        self.yolla(ne="sinyal", yon=1, on=True)
        self.k.koptu()
        self.assertEqual(self.k.elle.yon, 0)

    def test_misafir_ve_kendi_giderken_arac_verir(self):
        self.ac()
        self.p.yetki = types.SimpleNamespace(misafir_durum=lambda: "suruyor")
        self.assertFalse(self.k.gercek_etkin())
        self.p.yetki = types.SimpleNamespace(misafir_durum=lambda: "bagli")
        self.assertTrue(self.k.gercek_etkin())
        with mock.patch.object(self.p, "isik_merkez", types.SimpleNamespace(kendi_mi=lambda: True)):
            self.assertFalse(self.k.gercek_etkin())
        self.p.yetki = None

    def test_saklanir_ve_selami_bozmaz(self):
        with tempfile.TemporaryDirectory() as d:
            yol = os.path.join(d, "konfor.json")
            self.k.dosya_ac(yol)
            self.ac()
            self.yolla(ne="gercek", **{"is": "ses"}, on=False)
            self.yolla(ne="selam", on=False)
            self.assertTrue(konfor.disk.bosalt())                # arkada yazılır
            yeni = konfor.Konfor(self.cfg, self.p)
            yeni.dosya_ac(yol)
            self.assertEqual(yeni.gercek, {"acik": True, "sinyal": True, "ses": False, "ayna": True, "kor": True})
            self.assertFalse(yeni.selam.acik)

    def test_bozuk_iletiler(self):
        for d in ({"ne": "gercek"}, {"ne": "gercek", "is": [], "on": True}, {"ne": "gercek", "is": "x", "on": True}, {"ne": "gercek", "is": "acik", "on": 1},
                  {"ne": "sinyal"}, {"ne": "sinyal", "yon": 2, "on": True}, {"ne": "sinyal", "yon": True, "on": True}, {"ne": "sinyal", "yon": 1, "on": "x"}):
            self.yolla(**d)
        self.assertFalse(self.k.gercek["acik"])
        self.assertEqual(self.k.elle.yon, 0)

    def test_ozete_sinyalsiz_donus(self):
        self.ac()
        sayi = []
        self.p.surus = types.SimpleNamespace(donus=sayi.append, adim=lambda *a: None)
        self.isikla(1.5, t=0.5)
        self.isikla(0.6, t=0.5, s=1.0)
        self.isikla(1.2, t=0.5, s=0.0)
        self.yolla(ne="sinyal", yon=1, on=True)
        self.isikla(0.6, t=0.5, s=1.0)
        self.p.surus = None
        self.assertEqual(sayi, [False, True])

    def test_kol_tusu(self):
        self.ac()
        tablo = dict(kol_atama.VARSAYILAN, l3="sinyal_sol", r3="sinyal_sag")
        self.assertEqual(kol_atama.denetle(tablo), tablo)
        k = types.SimpleNamespace(atama=types.SimpleNamespace(tablo=tablo), p=self.p, yakaliyor=lambda: False)
        with mock.patch.object(kol_atama, "evdev_tuslari", lambda *a: {}):
            T = kumanda.KolTus(k, None, None)
        T._yaz("l3", True)
        self.assertEqual(self.k.elle.yon, -1)
        T._yaz("l3", False)
        self.assertIsNone(self.k.elle._bas)


class ElleDortlu(Arac):
    def ne(self):
        return set(self.p.yardim.dortlu.neden)

    def yolla(self, **d):
        asyncio.run(self.k.mesaj({"type": "konfor", **d}, EKRAN, None))

    def test_ac_kapat_kip_kapaliyken_de(self):
        self.yolla(ne="dortlu", on=True)
        self.yolla(ne="dortlu", on=True)
        self.assertEqual(self.ne(), {"elle"})
        self.yolla(ne="dortlu", on=False)
        self.assertEqual(self.ne(), set())
        self.yolla(ne="dortlu", on="x")
        self.assertEqual(self.ne(), set())

    def test_kendiliginden_yanani_sondurmez(self):
        self.p.yardim.dortlu.neden["carpma"] = 1.0
        self.yolla(ne="dortlu", on=True)
        self.yolla(ne="dortlu", on=False)
        self.assertEqual(self.ne(), {"carpma"})

    def test_kilit_acilinca_elle_yanan_kalir_kapatinca_soner(self):
        d = self.p.yardim.dortlu
        d.neden.update(elle=1.0, carpma=1.0)
        d._kilit, self.p.locked = True, False
        d.adim(self.saat(), self.p, None)
        self.assertEqual(self.ne(), {"elle"})
        with mock.patch.object(type(self.p.power), "dark", True, create=True):
            d.adim(self.saat(), self.p, None)
        self.assertEqual(self.ne(), set())

    def test_sondur_dugmesi_elle_yananda_gazi_beklemez(self):
        h = types.SimpleNamespace(m={"devrilme": types.SimpleNamespace(on=False)}, kesik=True)
        d = self.p.yardim.dortlu
        d.neden["elle"] = 1.0
        self.assertIsNone(d.onay(h))
        d.neden.update(elle=1.0, carpma=1.0)
        self.assertEqual(d.onay(h), "Önce gazı bırak")
        self.assertEqual(self.ne(), {"elle", "carpma"})

    def test_iki_sinyal_birden(self):
        self.k.gercek["acik"] = True
        self.yolla(ne="sinyal", yon=-1, on=True)
        self.yolla(ne="sinyal", yon=1, on=True)
        self.assertEqual((self.ne(), self.k.elle.yon), ({"elle"}, 0))
        self.yolla(ne="sinyal", yon=-1, on=False)
        self.yolla(ne="sinyal", yon=1, on=False)
        self.yolla(ne="sinyal", yon=1, on=True)
        self.yolla(ne="sinyal", yon=-1, on=True)
        self.assertEqual(self.ne(), set())

    def test_acik_kalan_sinyalde_de_iki_yan(self):
        self.k.gercek["acik"] = True
        self.k.elle.bas(self.saat(), -1)
        self.k.elle._kal = True
        self.k.elle.birak(self.saat())
        self.yolla(ne="sinyal", yon=-1, on=True)             # açık sinyali söndürür
        self.yolla(ne="sinyal", yon=1, on=True)
        self.assertEqual((self.ne(), self.k.elle.yon), ({"elle"}, 0))


class Selektor(Arac):
    def bas(self, on):
        asyncio.run(self.k.mesaj({"type": "konfor", "ne": "selektor", "on": on}, EKRAN, None))

    def far(self):
        return self.k.isik(self.saat())["head"]

    def test_kapali_farda_basildikca_yanar(self):
        self.bas(True)
        self.assertTrue(self.far())
        self.assertFalse(self.p.head)
        self.bas(False)
        self.assertFalse(self.far())

    def test_acik_farda_bir_an_kisilir(self):
        self.p.head = True
        self.bas(True)
        self.assertFalse(self.far())
        self.saat.t += 0.2
        self.assertTrue(self.far())
        self.bas(False)
        self.assertTrue(self.far() and self.p.head)

    def test_birakma_kaybolursa_soner_ve_yeniden_calisir(self):
        self.bas(True)
        self.saat.t += 3.1
        self.assertFalse(self.far())
        self.bas(True)
        self.assertTrue(self.far())
        self.k.koptu()
        self.assertFalse(self.far())


class KolTuslari(Arac):
    def setUp(self):
        super().setUp()
        self.calan = []
        self.p.arac_sesi = types.SimpleNamespace(korna=lambda kim, rol, on, now: self.calan.append(on))
        tablo = dict(kol_atama.VARSAYILAN, l3="korna", r3="dortlu")
        k = types.SimpleNamespace(atama=types.SimpleNamespace(tablo=tablo), p=self.p, yakaliyor=lambda: False)
        with mock.patch.object(kol_atama, "evdev_tuslari", lambda *a: {}):
            self.T = kumanda.KolTus(k, None, None)
        y = mock.patch.object(self.p, "yok", lambda *a: None)
        y.start()
        self.addCleanup(y.stop)

    def test_far_kisa_cevirir_uzun_selektor(self):
        self.T._yaz("a", True)
        self.saat.t += 0.1
        self.T._yaz("a", False)
        self.assertTrue(self.p.head)
        self.T._yaz("a", True)
        self.saat.t += 0.4
        self.k.adim(self.saat())
        self.assertTrue(self.k.selektor.acik(self.saat()))
        self.T._yaz("a", False)
        self.assertTrue(self.p.head)                          # basılı tutmak farı kapatmadı
        self.assertFalse(self.k.selektor.acik(self.saat()))

    def test_korna_basili_tutulur(self):
        self.T._yaz("l3", True)
        for _ in range(3):
            self.saat.t += 0.2
            self.k.adim(self.saat())
        self.T._yaz("l3", False)
        self.k.adim(self.saat())
        self.assertEqual(self.calan, [True] * 4 + [False])

    def test_kopan_kol_kornayi_ve_fari_birakir(self):
        self.T._yaz("l3", True)
        self.T._yaz("a", True)
        self.k.koptu()
        self.saat.t += 1
        self.k.adim(self.saat())
        self.assertEqual(self.calan, [True, False])
        self.assertFalse(self.k.selektor.acik(self.saat()) or self.p.head)

    def test_dortlu_tusu(self):
        self.T._yaz("r3", True)
        self.assertEqual(set(self.p.yardim.dortlu.neden), {"elle"})


class KorNokta(Arac):
    def olc(self, **u):
        self.p.clearance = lambda g: u.get(g)
        self.saat.t += 0.05
        self.k.isik(self.saat())
        self.k.adim(self.saat())
        return self.k.kor_son

    def setUp(self):
        super().setUp()
        self.k.gercek["acik"] = True

    def test_yalniz_sinyal_verilen_yan(self):
        self.assertIsNone(self.olc(right=0.2))
        self.k.sinyal_elle(1, True)
        self.olc(left=0.2)
        self.assertIsNone(self.olc(left=0.2))
        self.assertEqual(self.olc(right=0.2), {"yon": 1, "d": 0.2})
        self.assertEqual(self.p.titresim.olay["yazi"], "Sağda bir şey var")
        self.assertEqual(self.k.ozet()["kor"], {"yon": 1, "d": 0.2})

    def test_olcmeyen_sensor_bos_demek_degil(self):
        self.k.sinyal_elle(1, True)
        self.assertIsNone(self.olc())                         # None: "bilinmiyor"; ekranda "boş" yazısı yoktur

    def test_sinirda_titremez(self):
        k = kor_nokta.KorNokta()
        self.assertIsNone(k.adim(0, 1, lambda g: 0.5))
        self.assertTrue(k.adim(0.1, 1, lambda g: 0.44))
        self.assertTrue(k.adim(0.2, 1, lambda g: 0.5))
        self.assertTrue(k.adim(0.4, 1, lambda g: None))
        self.assertIsNone(k.adim(0.9, 1, lambda g: None))

    def test_yan_kameranin_gordugu(self):
        k, g = kor_nokta.KorNokta(), [{"yak": True, "ayna": "sol", "yer": "sol"}]
        self.assertEqual(k.adim(0, -1, lambda g: None, g), {"yon": -1, "d": None})
        self.assertIsNone(k.adim(0, 1, lambda g: None, g))
        self.assertIsNone(k.adim(9, -1, lambda g: None, [{"yak": False, "ayna": "sol", "yer": "sol"}]))

    def test_kapali_kip_kilit_ve_dortlu(self):
        for kapa in (lambda: self.k.gercek.update(kor=False), lambda: self.k.gercek.update(acik=False), lambda: self.p.yardim.dortlu.neden.update(elle=1)):
            self.k.gercek.update(acik=True, kor=True)
            self.p.yardim.dortlu.neden.clear()
            self.k.elle.sondur()
            self.k.sinyal_elle(1, True)
            self.olc(right=0.2)
            self.assertTrue(self.olc(right=0.2))
            kapa()
            self.olc(right=0.2)
            self.assertIsNone(self.olc(right=0.2))

    def test_surusu_degistirmez(self):
        once = (self.p.out_t, self.p.out_s, self.p.locked)
        self.k.sinyal_elle(1, True)
        self.olc(right=0.1)
        self.olc(right=0.1)
        self.assertEqual((self.p.out_t, self.p.out_s, self.p.locked), once)


class SadeIsik(unittest.TestCase):
    def test_tek_kartta_da_basildigi_anda_yanar(self):
        self.assertIs(isik_sade.evre, isik_ek.evre)
        self.assertEqual(isik_ek.evre(7.3, 7.3), 0.0)


if __name__ == "__main__":
    unittest.main()
