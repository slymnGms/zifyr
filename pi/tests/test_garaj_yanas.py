# -*- coding: utf-8 -*-
"""Garaja geri geri yanaşma (garaj_yanas.py, garaj_hat.py): gerçek işaret tanıma, otomatik fren, izin, Garaj modu. cv2 ister.
Geniş ölçüm: ../tools/garaj_yanas_olc.py"""
import math

from tests.garaj_ortak import KIM, Taban, bm, garaj_hat, gy
from tests.isaret_ortak import S
import garaj_yol
import isaret
import kalici

BASKA = 8


class Olcum(Taban):
    def test_uzaktan_dondukluk(self):
        """1,1 m'de 34 piksellik işaret: kare çözümü burada iki yönlüdür, kenar farkı yanılmaz."""
        a = {"kenar_uydur": True, "kamera": dict(gy.KAMERA), "isaretler": {"103": {"gorev": "garaj", "olcu_m": 0.08}}}
        b = isaret.Bulucu(a, 0.0)
        for aci in (-12, 0, 8):
            L = []
            for i in range(12):
                L += [gy.olcum(q) for q in b.bul(S.ciz([S.levha(103, 1.17, 0.1, 0.07, 180 - aci, 0.08)], a, gurultu=4, bulanik=0.5, burun=0.0, tohum=i))]
            self.assertGreater(len(L), 10)
            self.assertAlmostEqual(math.degrees(sum(q[2] for q in L) / len(L)), -aci, delta=2.0)
            self.assertAlmostEqual(sum(q[1] for q in L) / len(L), -0.1, delta=0.01)      # arkaya bakanın sağı aracın soludur

    def test_on_kamera_ayni_kaldi(self):
        self.assertNotIn("kenar_uydur", isaret.VARSAYILAN)
        self.assertFalse(any(100 <= int(n) < 120 for n in isaret.VARSAYILAN["isaretler"]))


class Giris(Taban):
    def durdu(self, d, kod, yol=0.15):
        """Kip kapandı, araç kısa yolda durdu ve kendiliğinden kalkmıyor."""
        x = d.x
        d.sur(2.0)
        self.assertEqual((d.G.K.acik, d.G.durum()["kod"], d.G.gorev), (False, kod, None))
        self.assertLess(abs(d.x - x), yol)
        x = d.x
        d.sur(1.5)
        self.assertEqual((d.x, d.v), (x, 0.0))

    def yanasan(self, tip="tek", bas=(0.9, 0.0, 0.0), **kw):
        d = self.kur(tip, bas, **kw)
        self.assertTrue(d.gorev()["tamam"])
        d.sur(2.4)
        self.assertGreater(-d.v, 0.1)
        self.assertEqual(d.G.durum()["durum"], "yanasiyor")
        return d

    def test_yan_sapmayi_ileri_cikip_duzeltir(self):
        d = self.kur("tek", (0.5, 0.15, math.radians(10)))
        d.gorev()
        durum = set()
        d.bitir(her=lambda d: durum.add(d.G.durum()["durum"]))
        self.assertIn("hizalaniyor", durum)
        self.assertLess(abs(d.y), gy.SINIR_M)

    def test_en_cok_uc_yeniden_hizalanma(self):
        d = self.kur("tek", (0.6, 0.0, 0.0))
        d.gorev()
        K = d.G.K
        K._sigar = lambda y, th: False                       # ölçülen hata hep sınırın dışında
        K._en_iyi = lambda yer: (0.2, 0.35, False)
        d.bitir()
        self.assertEqual(K.kod, "hizalanamadi")
        self.assertLessEqual(K.deneme, 1 + gy.HIZALA)

    def test_pitten_donerek_cikar(self):
        for yon, isa in (("sol", -1), ("sag", 1)):
            d = self.kur("pit", (-0.45, 0.004, 0.01))
            self.assertTrue(d.gorev("cik", yon=yon)["tamam"])
            en = [9.0]
            s = d.bitir(her=lambda d: en.__setitem__(0, min(en[0], d.pay())))
            self.assertEqual(s["kod"], "cikti", s)
            self.assertAlmostEqual(math.degrees(d.yon), 90 * isa, delta=8)
            self.assertGreater(en[0], 0.05)

    # ---- izin ----
    def test_goz_izni_gelmeden_huniye_girmez(self):
        d = self.kur("tek", (0.75, 0.0, 0.0))
        d.goz_izin = False
        d.gorev()
        d.sur(8.0)
        s = d.G.durum()
        self.assertEqual((s["durum"], s["bekliyor"], d.v), ("yanasiyor", "goz", 0.0))
        self.assertGreater(d.x, 0.32 + 0.0)                  # arka aks bordürün önünde
        d.sur(31.0)
        self.assertEqual((d.G.durum()["durum"], d.G.durum()["kod"]), ("durdu", "izin_gelmedi"))

    def test_yol_izni_gelmeden_kipirdamaz(self):
        d = self.kur()
        d.yol_izin = False
        d.gorev()
        d.sur(5.0)
        self.assertEqual((d.G.durum()["durum"], d.G.durum()["bekliyor"], d.x), ("sirada", "izin", 0.8))
        d.yol_izin = True
        d.sur(2.0)
        self.assertLess(d.x, 0.78)

    def test_yol_izni_kesilince_durur(self):
        d = self.yanasan()
        d.yol_izin = False
        d.sur(0.14)
        self.assertFalse(d.G.K.acik)
        self.durdu(d, "izin_kesildi")
        d.yol_izin = True
        d.sur(1.0)
        self.assertEqual(d.v, 0.0)

    def test_atis_susunca_durur(self):
        d = self.yanasan()
        d.izin_var = False
        d.sur(0.6)
        self.assertFalse(d.G.K.acik)
        self.durdu(d, "izin_bayat")

    def test_baglanti_kopunca_durur(self):
        d = self.yanasan()
        d.G.koptu(d.G.hat)
        d.izin_var = False
        d.sur(0.04)
        self.durdu(d, "izin_bayat")

    def test_baska_gozun_ya_da_gorevin_izni_gecmez(self):
        d = self.yanasan()
        d.no = 101
        d.sur(0.6)
        self.assertEqual(d.G.durum()["kod"], "izin_bayat")

    def test_hunide_goz_izni_kesilince_durur(self):
        d = self.kur("tek", (0.7, 0.0, 0.0))
        d.engeller = lambda d: [("c", 90.0, 0.0, 0.1)]
        d.gorev()
        while d.G.K.evre != "huni" or d.x > 0.2:
            d.adim()
            self.assertTrue(d.G.K.acik, d.G.durum())
        d.goz_izin = False
        d.sur(0.14)
        self.durdu(d, "izin_kesildi")

    # ---- sürücü ----
    def test_surucu_dokununca_ve_her_ekrandan_dur(self):
        d = self.yanasan()
        d.sur(0.1, (0.0, 0.5))
        self.assertEqual(d.G.durum()["kod"], "surucu")
        d = self.yanasan()
        d.G.mesaj({"is": "dur"}, BASKA)
        self.durdu(d, "surucu")

    def test_stop_ustundur(self):
        d = self.yanasan()
        d.p.toggle("lock")
        self.assertTrue(d.p.locked)
        d.sur(0.02)
        self.assertEqual(d.p.out_t, 0.0)
        self.durdu(d, "dur")

    def test_isaret_kaybolunca_durur(self):
        d = self.yanasan()
        d.isaret_var = False
        d.sur(0.8)
        self.durdu(d, "isaret_yok")

    def test_engel_onunde_durur(self):
        d = self.kur("tek", (1.0, 0.0, 0.0), engel=[("c", 0.35, 0.0, 0.03)])      # kapının önünde ayak
        d.gorev()
        d.bitir()
        self.assertEqual(d.G.K.kod, "engel")
        self.assertGreater(d.x - 0.121 - 0.38, 0.15)

    # ---- başlangıç, biten görev ----
    def test_isaret_hic_gorunmezse_uc_saniyede_vazgecer(self):
        d = self.kur("tek", (0.8, 0.0, 0.0))
        d.isaret_var = False
        self.assertTrue(d.gorev()["tamam"])
        d.sur(2.6)
        self.assertTrue(d.G.K.acik)
        d.sur(0.6)
        s = d.G.durum()
        self.assertEqual((s["durum"], s["kod"], s["biten"], s["gorev"], d.x), ("durdu", "isaret_yok", "g-1", None, 0.8))

    def test_kapi_acilirken_isareti_bekler(self):
        """İşaret kapının arkasındadır: göz izni yokken 3 sn işlemez, kapı açılınca işler. Kapı hiç açılmazsa 30 sn."""
        d = self.kur("tek", (0.8, 0.0, 0.0))
        d.isaret_var = d.goz_izin = False
        d.gorev()
        d.sur(12.0)
        self.assertEqual((d.G.K.acik, d.x), (True, 0.8))
        d.isaret_var = d.goz_izin = True
        d.sur(3.0)
        self.assertNotEqual(d.G.durum()["kod"], "isaret_yok")
        d = self.kur("tek", (0.8, 0.0, 0.0))
        d.isaret_var = d.goz_izin = False
        d.gorev()
        d.sur(30.6)
        self.assertEqual((d.G.durum()["kod"], d.x), ("izin_gelmedi", 0.8))

    def test_biten_gorevin_adi_durumda_kalir(self):
        d = self.yanasan()
        self.assertIsNone(d.G.durum()["biten"])
        d.G.mesaj({"is": "dur"}, KIM)
        d.sur(0.1)
        self.assertEqual((d.G.durum()["gorev"], d.G.durum()["biten"]), (None, "g-1"))
        d.gorev(ad="g-2")
        self.assertEqual((d.G.durum()["gorev"], d.G.durum()["biten"]), ("g-2", None))

    # ---- ret ----
    def test_kor_kitte_gorev_reddedilir(self):
        for kit in ("hiz", "gizlilik"):
            d = self.kur()
            d.p.kit = kit
            d.park.kit_ayarla(bm.KIT_KAPALI[kit])
            y = d.G.hat_mesaj({"tur": "gorev", "gorev": "g-1", "is": "gir", "no": 100, "tip": "tek"}, d.t0)
            self.assertEqual((y["tamam"], y["kod"]), (False, "kit"))
            self.assertIn("panelin arkasında", y["yazi"])
            self.assertIsNone(d.G.gorev)

    def test_bozuk_gorev_reddedilir(self):
        d = self.kur()
        d.sur(1.0)
        iyi = {"tur": "gorev", "gorev": "g-1", "is": "gir", "no": 100, "tip": "tek"}
        for k, v in (("gorev", ""), ("gorev", "a b"), ("gorev", "x" * 25), ("gorev", None), ("is", "sur"), ("no", 99), ("no", 120), ("no", True), ("no", "100"), ("tip", "ev"), ("tip", []), ("yon", "geri")):
            self.assertEqual(d.G.hat_mesaj({**iyi, k: v}, d.t0)["kod"], "istek", (k, v))
        self.assertTrue(d.G.hat_mesaj(iyi, d.t0)["tamam"])
        self.assertEqual(d.G.hat_mesaj({**iyi, "gorev": "g-2"}, d.t0)["kod"], "mesgul")
        self.assertIsNone(d.G.hat_mesaj({"tur": "iptal", "gorev": "g-1"}, d.t0))
        self.assertEqual(d.G.durum()["kod"], "iptal")
        self.assertEqual(d.G.hat_mesaj(iyi, d.t0)["kod"], "istek")      # aynı ad ikinci kez geçmez

    # ---- araç panelinden ----
    def test_panelden_tek_dokunus(self):
        d = self.kur("tek", (0.9, 0.0, 0.0))
        for _ in range(4):
            d.G.mesaj({"is": "izle", "no": 100, "tip": "tek"}, KIM)
            d.sur(0.6)
        hat, d.G.hat = d.G.hat, None
        self.assertIn("bağlı değil", d.G.mesaj({"is": "girBas", "no": 100, "tip": "tek"}, KIM)["yazi"])
        d.G.hat, d.G.kenar = hat, False
        self.assertTrue(d.G.mesaj({"is": "girBas", "no": 100, "tip": "tek"}, KIM)["onay"])      # düşme sensörü yok, kenar sözü verilmemiş
        y = d.G.mesaj({"is": "girBas", "no": 100, "tip": "tek", "kenar": True}, KIM)
        self.assertTrue(y["tamam"], y)
        self.assertEqual((d.G.durum()["istek"], d.G.durum()["mod"], d.G.kenar), ({"is": "gir", "no": 100, "tip": "tek"}, True, True))
        d.sur(1.6)                                           # ekran bir daha hiçbir şey yollamaz
        self.assertGreater(-d.v, 0.1)
        self.assertFalse(d.G.mesaj({"is": "girBas", "no": 101, "tip": "tek"}, BASKA)["tamam"])
        d.G.mesaj({"is": "dur"}, BASKA)
        self.durdu(d, "surucu")

    def test_hata_kapatir(self):
        d = self.yanasan()
        d.G.K._geri = lambda *a: 1 / 0
        with self.assertLogs("zifyr", "ERROR"):
            d.G.K.yol = lambda *a: 1 / 0
            d.sur(0.04)
        self.durdu(d, "hata")
        self.assertEqual(d.G.telemetri()["garaj"]["kod"], "hata")


class GarajModu(Taban):
    """Garaj modu kendi geçer, kendi biter (garaj-sozlesme.md § 8)."""

    def test_girer_oturur_ve_cikar(self):
        for tip, bas in (("tek", (0.7, 0.10, 0.1)), ("pit", (0.45, 0.02, 0.05))):
            d = self.kur(tip, bas)
            self.assertTrue(d.gorev()["tamam"])
            self.assertTrue(d.G.durum()["garajModu"])
            var = set()
            s = d.bitir(her=lambda d: var.add(d.p.pa.haric is not None))
            self.assertEqual((s["durum"], s["oturdu"], s["mod"], var), ("iceride", True, False, {True, False}), (tip, s))
            self.assertAlmostEqual(d.x, -gy.TIP[tip].dayanak, delta=0.02)
            self.assertIsNone(d.p.pa.haric)
            self.assertTrue(d.gorev("cik", "g-2", **({"yon": "sag"} if tip == "pit" else {}))["tamam"])
            en = [9.0]
            s = d.bitir(her=lambda d: en.__setitem__(0, min(en[0], d.pay() if d.x > -0.4 else 9.0)))      # dipte kuyruk şarj koluna değer, öyle olmalı
            self.assertEqual(s["kod"], "cikti", (tip, s))
            self.assertGreater(en[0], 0.03)
            self.assertIsNone(d.p.pa.haric)

    def agizda(self, **kw):
        """Fren istisnası çalışırken, burnu dışarıda, kuyruğu gözde."""
        d = self.kur("tek", (0.7, 0.0, 0.0), **kw)
        self.assertTrue(d.gorev()["tamam"])
        while d.x > 0.0:
            d.adim()
            self.assertTrue(d.G.K.acik, d.G.durum())
        self.assertIsNotNone(d.p.pa.haric)
        return d

    def test_her_cikista_fren_ve_asistan_geri_gelir(self):
        def stop(d): d.p.toggle("lock")
        def iptal(d): d.G.hat_mesaj({"tur": "iptal", "gorev": "g-1"}, d.t0)
        def garaj_stop(d): d.G.hat_mesaj({"tur": "izin", "gorev": "g-1", "no": 100, "yol": False, "goz": False, "durum_n": None, "dur": True}, d.t0)
        def dur(d): d.G.mesaj({"is": "dur"}, BASKA)
        def kopar(d): d.izin_var = False; d.G.koptu(d.G.hat)
        def sus(d): d.izin_var = False
        def yol(d): d.yol_izin = False
        def goz(d): d.goz_izin = False
        def dip(d): d.dip_var = False
        def eski_dip(d): d.dip_yas = 501
        def sure(d): d.G.K.ac_t -= gy.SURE_S
        def hata(d): d.G.K._huni = lambda *a: 1 / 0
        def suzgec(d): d.G.K._cisim = lambda *a: 1 / 0
        for f, kod in ((stop, "dur"), (garaj_stop, "dur"), (iptal, "iptal"), (dur, "surucu"), (kopar, "izin_bayat"), (sus, "izin_bayat"), (yol, "izin_kesildi"), (goz, "izin_kesildi"),
                       (dip, "dip_yok"), (eski_dip, "dip_yok"), (sure, "sure"), (hata, "hata"), (suzgec, "hata"), (None, "surucu")):
            with self.subTest(f.__name__ if f else "surucu"):
                d = self.kur("tek", (0.7, 0.0, 0.0))
                d.p.toggle("assist")
                self.assertFalse(d.p.assist)
                self.assertTrue(d.gorev()["tamam"])
                self.assertTrue(d.p.assist)                  # mod kendisi açtı
                while d.x > 0.0:
                    d.adim()
                    self.assertTrue(d.G.K.acik, d.G.durum())
                self.assertIsNotNone(d.p.pa.haric)
                x = d.x
                if f:
                    f(d)
                    d.sur(0.8)
                else:
                    d.sur(0.1, (0.0, 0.5))
                self.assertEqual((d.G.K.acik, d.G.durum()["kod"], d.p.pa.haric), (False, kod, None))
                d.sur(1.5)
                self.assertFalse(d.p.assist)                 # sürücünün ayarı
                self.assertLess(abs(d.x - x), 0.25)
                self.assertEqual(d.v, 0.0)

    def test_asistan_arac_durana_kadar_acik_kalir(self):
        d = self.kur("tek", (0.9, 0.0, 0.0))
        d.p.toggle("assist")
        d.gorev()
        d.sur(2.4)
        self.assertGreater(-d.v, 0.1)
        d.G.mesaj({"is": "dur"}, KIM)
        d.adim()
        self.assertEqual((d.G.K.acik, d.p.assist), (False, True))
        d.sur(1.5)
        self.assertFalse(d.p.assist)

    def test_acik_asistan_ve_elle_park_modu(self):
        d = self.kur("tek", (0.7, 0.0, 0.0))
        d.p.toggle("park")
        self.assertTrue(d.gorev()["tamam"])
        s = d.bitir()
        self.assertEqual((s["oturdu"], d.p.assist, d.p.park), (True, True, True), s)

    def test_fren_kesen_yerden_yine_geri_denemez(self):
        """Ağza yakın ve eğri: fren geri gidişi hemen keser. Yerinde planlayıp durmaz, ileri çıkıp hizalanır."""
        d = self.kur("pit", (0.347, 0.011, 0.182))
        d.gorev()
        t = d.t0
        s = d.bitir()
        self.assertEqual((s["kod"], s["oturdu"]), ("iceride", True), s)
        self.assertLess(d.t0 - t, 40)

    def egri(self, tip="tek", aci=8.0, **kw):
        """Huniye sınır içinde girdi, içeride 6°'yi aştı: süzgeç kapanır, genel fren gözün kendi ağzında keser."""
        d = self.kur(tip, (0.7 if tip == "tek" else 0.45, 0.0, 0.0), **kw)
        self.assertTrue(d.gorev()["tamam"])
        while d.G.K.evre != "huni" or d.x > gy.TIP[tip].huni - 0.12:
            d.adim()
            self.assertTrue(d.G.K.acik, d.G.durum())
        d.yon += math.radians(aci)
        return d

    def test_sinir_iceride_asilinca_ayni_gorevde_yeniden_hizalanir(self):
        for tip in ("tek", "pit"):
            for aci in (8.0, -8.0):
                with self.subTest((tip, aci)):
                    d = self.egri(tip, aci)
                    en, L, once = [9.0], [], d.G.K.deneme
                    s = d.bitir(her=lambda d: (en.__setitem__(0, min(en[0], d.pay() if d.x > -0.4 else 9.0)), L.append((d.G.durum()["durum"], d.G.K.deneme, d.G.K.huniden, d.G.gorev and d.G.gorev["gorev"], d.p.pa.haric is None))))
                    self.assertEqual((s["kod"], s["oturdu"], s["biten"]), ("iceride", True, "g-1"), s)
                    self.assertTrue(any(q[0] == "hizalaniyor" and q[2] for q in L))
                    self.assertTrue(all(q[4] for q in L if q[2]))      # ileri çıkarken süzgeç yok, genel fren olduğu gibi
                    self.assertGreater(max(q[1] for q in L), once)      # sayaca girdi
                    self.assertLessEqual(max(q[1] for q in L), 1 + gy.HIZALA)
                    self.assertGreater(en[0], 0.02)

    def yeniden_denemez(self, d, kod="engel"):
        x = [d.x]

        def her(d):
            self.assertNotEqual(d.G.K.evre, "ileri")
            self.assertLess(d.x, x[0] + 0.005)               # hiç ileri çıkmadı
            x[0] = min(x[0], d.x)
        s = d.bitir(her=her)
        self.assertEqual((s["kod"], s["oturdu"]), (kod, False), s)
        son = d.x
        d.sur(3.0)
        self.assertEqual((d.x, d.v, d.G.K.acik), (son, 0.0, False))
        return s

    def test_agizda_gercek_engel_varken_yeniden_denemez(self):
        """Aynı eğrilik, bu kez ağızda ya da hemen içinde bir cisim var. Dip algılayıcısı görse de görmese de görev biter."""
        for tip in ("tek", "pit"):
            for aci in (8.0, -8.0):
                for y in (-0.12, 0.0, 0.12):
                    for gorur in (True, False):
                        with self.subTest((tip, aci, y, gorur)):
                            d = self.egri(tip, aci)
                            x = min(-0.04, d.x - 0.121 - 0.20)
                            d.duvar = d.duvar + [("c", x, y, 0.035)]
                            d.dip_kes = gy.TIP[tip].dip + x - 0.035 if gorur else None
                            self.yeniden_denemez(d)
                            self.assertGreater(d.pay(), 0.0)

    def test_onu_doluysa_ve_sayac_bittiyse_yeniden_denemez(self):
        d = self.egri()
        d.duvar = d.duvar + [("d", d.x + 0.80, -0.5, d.x + 0.80, 0.5)]
        self.yeniden_denemez(d)
        d = self.egri()
        d.G.K.deneme = 1 + gy.HIZALA
        self.yeniden_denemez(d)

    def test_huniden_cikarken_bitiren_nedenler(self):
        def stop(d): d.p.toggle("lock")
        def goz(d): d.goz_izin = False                       # tek garajda kapı ya da ışın
        def yol(d): d.yol_izin = False
        def sus(d): d.izin_var = False
        def dip(d): d.dip_var = False
        def dur(d): d.G.mesaj({"is": "dur"}, BASKA)
        def on(d): d.duvar = d.duvar + [("d", d.x + 0.455 + 0.24, -0.5, d.x + 0.455 + 0.24, 0.5)]
        for f, kod in ((stop, "dur"), (goz, "izin_kesildi"), (yol, "izin_kesildi"), (sus, "izin_bayat"), (dip, "dip_yok"), (dur, "surucu"), (on, "engel"), (None, "surucu")):
            with self.subTest(f.__name__ if f else "surucu"):
                d = self.egri()
                while not (d.G.K.huniden and d.v > 0.05):
                    d.adim()
                    self.assertTrue(d.G.K.acik, d.G.durum())
                x = d.x
                if f:
                    f(d)
                    d.sur(2.5)
                else:
                    d.sur(0.1, (0.0, 0.5))
                self.assertEqual((d.G.K.acik, d.G.durum()["kod"]), (False, kod), d.G.durum())
                d.sur(1.5)
                self.assertLess(d.x - x, 0.15)
                self.assertEqual(d.v, 0.0)

    def test_dip_olcumu_yoksa_mod_yurumez(self):
        d = self.kur("tek", (0.7, 0.0, 0.0), dip_var=False)
        d.gorev()
        s = d.bitir()
        self.assertEqual((s["kod"], d.x), ("dip_yok", 0.7), s)

    def test_essiz_garaj_mod_acamaz(self):
        d = self.kur("tek", (0.7, 0.0, 0.0))
        d.G.mesaj({"is": "eslesmeSil"}, KIM)
        self.assertEqual((d.G.hat, d.G.durum()["garajModu"]), (None, False))
        d.sur(1.0)
        self.assertFalse(d.G.mesaj({"is": "girBas", "no": 100, "tip": "tek"}, KIM)["tamam"])
        self.assertFalse(d.G.K.acik)

    def test_kenar_sozu_yoksa_gorev_alinmaz(self):
        d = self.kur("tek", (0.7, 0.0, 0.0))
        d.G.kenar = False
        self.assertEqual(d.gorev()["kod"], "kenar")
        d.G.mesaj({"is": "kenar", "kenar": True}, KIM)
        self.assertTrue(d.gorev()["tamam"])

    def test_sensor_sokulunce_kenar_yeniden_sorulur(self):
        """Düşme sensörü takılıyken soru sorulmaz; ekran yine de söz yollarsa saklanmaz. Sensör sökülünce mod açılmaz, soru sorulur."""
        d = self.kur("tek", (0.7, 0.0, 0.0))
        hat, gir = d.G.hat, {"is": "girBas", "no": 100, "tip": "tek"}
        d.p.dusme.acik = True
        self.assertIn("kod", d.G.mesaj({"is": "esles", "kenar": True}, KIM))
        d.G.mesaj({"is": "kenar", "kenar": True}, KIM)
        self.assertFalse(d.G.kenar)
        self.assertFalse(d.G.telemetri()["garaj"]["dusmeYok"])
        d.p.dusme.acik = False                               # söküldü
        d.G.baglan(hat)
        self.assertEqual(d.gorev()["kod"], "kenar")          # garajın görevi de girmez
        y = d.G.mesaj(gir, KIM)
        self.assertEqual((y["tamam"], y.get("onay")), (False, True))
        G = d.G.telemetri()["garaj"]
        self.assertEqual((G["dusmeYok"], G["kenar"], G["mod"]), (True, False, False))      # panel bununla soruyu açar
        self.assertTrue(d.G.mesaj({**gir, "kenar": True}, KIM)["tamam"])

    def test_sensor_takilinca_eski_soz_silinir(self):
        d = self.kur("tek", (0.7, 0.0, 0.0))
        for takili, once, sonra in ((False, True, True), (True, True, False)):
            k = kalici.Kalici(d.veri.name, "garaj", garaj_hat.denetle)
            k.yaz({"kod": "ABCDEFGHJKLM", "kenar": once})
            k.bosalt()
            d.p.dusme.acik = takili
            G = garaj_hat.Garaj(d.p, d.cfg, d.m, d.a, dizin=d.veri.name, saat=lambda: d.t0, goz=d.sgoz)      # araç yeniden açıldı
            self.assertEqual((G.kod, G.kenar), ("ABCDEFGHJKLM", sonra))
            G.kayit.bosalt()
        d.p.dusme.acik = False
        self.assertFalse(garaj_hat.Garaj(d.p, d.cfg, d.m, d.a, dizin=d.veri.name, saat=lambda: d.t0, goz=d.sgoz).kenar)

    def test_gozun_onundeki_ayakta_durur(self):
        d = self.kur("tek", (1.0, 0.0, 0.0), engel=[("c", 0.35, 0.0, 0.03)])
        d.gorev()
        d.bitir()
        self.assertEqual(d.G.K.kod, "engel")
        self.assertGreater(d.x - 0.121 - 0.38, 0.15)

    def test_gozun_icindeki_cisimde_durur(self):
        """Dip algılayıcısı görse de görmese de: ikincisinde yankı gözün duvarından yakındır."""
        for tip, bas, x, y in (("tek", 0.7, -0.35, 0.0), ("tek", 0.7, -0.30, 0.12), ("pit", 0.5, -0.35, 0.0), ("pit", 0.5, -0.30, -0.13)):
            for gorur in (True, False):
                with self.subTest((tip, x, y, gorur)):
                    d = self.kur(tip, (bas, 0.0, 0.0), engel=[("c", x, y, 0.035)])
                    d.dip_kes = gy.TIP[tip].dip + x - 0.035 if gorur else None
                    d.gorev()
                    s = d.bitir()
                    self.assertEqual((s["kod"], s["oturdu"]), ("engel", False), s)
                    self.assertGreater(d.x - 0.121 - (x + 0.035), 0.03)      # değmedi

    def test_dip_olcumu_uymuyorsa_durur(self):
        """Garaj aracı görmüyor: başka gözün algılayıcısı."""
        d = self.kur("tek", (0.7, 0.0, 0.0))
        d.dip_m = lambda: 1.8
        d.gorev()
        s = d.bitir()
        self.assertEqual((s["durum"], s["oturdu"]), ("durdu", False), s)

    # ---- ağda geciken izin ----
    def test_yigilan_izin_taze_sayilmaz(self):
        """TCP iletileri biriktirip birden verir: geliş anı yeni, içi eskidir. Yankılanan durum sayacı yakalar."""
        d = self.agizda()
        d.yigin = []
        d.sur(0.44)                                          # geliş anına göre daha bayat değil
        self.assertTrue(d.G.K.acik)
        eski = d.yigin[:3]
        d.izin_var, hic = False, True
        for i in range(60):                                  # hattın gecikmesi 0,44 sn'den büyüyor: her çevrimde "yeni" bir ileti gelir
            d.G.hat_mesaj(eski[min(2, i // 20)], d.t0)
            d.adim()
            hic = hic and d.G.K.acik
        self.assertFalse(hic)
        self.assertEqual(d.G.durum()["kod"], "izin_bayat")
        self.assertIsNone(d.p.pa.haric)

    def test_yankisiz_ya_da_uydurma_sayac_gecmez(self):
        d = self.agizda()
        iyi = {"tur": "izin", "gorev": "g-1", "no": 100, "yol": True, "goz": True, "dip_m": 0.5, "dip_yas_ms": 10}
        for n in (None, True, "3", 10 ** 6, -1, d.yanki - 30):
            d.G.hat_mesaj({**iyi, "durum_n": n}, d.t0)
            self.assertIsNone(d.G.izin(d.t0), n)
        d.G.hat_mesaj({**iyi, "durum_n": d.yanki}, d.t0)
        self.assertEqual(d.G.izin(d.t0)["dip"], 0.5)
        for ek in ({"dip_yas_ms": None}, {"dip_yas_ms": 501}, {"dip_yas_ms": -1}, {"dip_yas_ms": "5"}, {"dip_m": None}, {"dip_m": -0.1}, {"dip_m": float("nan")}):
            d.G.hat_mesaj({**iyi, "durum_n": d.yanki, **ek}, d.t0)
            self.assertIsNone(d.G.izin(d.t0)["dip"], ek)
        d.G.hat_mesaj({**iyi, "durum_n": d.yanki, "dip_yas_ms": 400}, d.t0)      # yaş = yollanırken 400 + geleli geçen
        self.assertEqual((d.G.izin(d.t0 + 0.09)["dip"], d.G.izin(d.t0 + 0.11)["dip"]), (0.5, None))


class ElleCikis(Taban):
    """Garaj modu bittikten sonra sürücü gözden kendisi çıkar: gözün duvarları aracı tutmaz, başka her şey tutar."""
    BAS = {"tek": (0.7, 0.0, 0.0), "pit": (0.45, 0.0, 0.0)}

    def iceride(self, tip, **kw):
        d = self.kur(tip, self.BAS[tip], **kw)
        self.assertTrue(d.gorev()["tamam"])
        self.assertEqual(d.bitir()["durum"], "iceride")
        return d

    def test_duvarlar_tutmaz_hiz_sinirli(self):
        for tip in ("tek", "pit"):
            with self.subTest(tip):
                d = self.iceride(tip)
                en, hiz, geri = [9.0], [0.0], []

                def her(d):
                    if d.x < 0.0:
                        hiz[0] = max(hiz[0], d.v)
                    if d.x > -0.45:
                        en[0] = min(en[0], d.pay())
                    if d.x > 0.2:
                        geri.append(d.p.pa.haric)
                d.sur(6.0, (1.0, 0.0), her)
                self.assertGreater(d.x, 0.4)
                self.assertLess(hiz[0], 0.40)
                self.assertGreater(en[0], 0.03)
                self.assertEqual(set(geri), {None})          # ağızdan çıkınca fren olduğu gibi

    def test_kapali_kapi_ve_cisim_tutar(self):
        for tip, e in (("tek", ("d", 0.02, -0.3, 0.02, 0.3)), ("tek", ("d", 0.25, -0.3, 0.25, 0.3)), ("tek", ("c", 0.10, 0.13, 0.03)), ("pit", ("d", 0.02, -0.3, 0.02, 0.3)),
                       ("pit", ("c", 0.10, -0.13, 0.03)), ("pit", ("d", 0.35, -0.2, 0.35, 0.2))):
            with self.subTest((tip, e)):
                d = self.iceride(tip)
                d.duvar.append(e)
                en = [9.0]
                d.sur(4.0, (1.0, 0.0), lambda d: en.__setitem__(0, min(en[0], d.pay() if d.x > -0.45 else 9.0)))
                self.assertLess(d.x + d.g["front_m"], min(e[1], e[3] if e[0] == "d" else e[1]) - 0.05)
                self.assertGreater(en[0], 0.03)
                self.assertEqual(d.v, 0.0)

    def test_suzgec_yalniz_ileri_gazda_ve_bilinen_yerde(self):
        d = self.iceride("tek")
        d.sur(0.5, (0.0, 0.0))
        self.assertIsNone(d.p.pa.haric)                      # gaz yok
        d.sur(0.1, (0.5, 0.0))
        self.assertIsNotNone(d.p.pa.haric)
        d.sur(1.0, (-0.5, 0.0))
        self.assertIsNone(d.p.pa.haric)                      # geri: arkadaki duvar engeldir
        d.G.K.konum = None
        x = d.x
        d.sur(1.0, (0.5, 0.0))
        self.assertIsNone(d.p.pa.haric)
        self.assertAlmostEqual(d.x, x, delta=0.05)

    def test_duvara_donen_govde(self):
        K = self.iceride("pit").G.K
        self.assertTrue(K._govde_sigar(-0.3, 0.0, 0.0, 0.0))
        self.assertFalse(K._govde_sigar(-0.3, 0.06, math.radians(6), 1.0))

    def test_gozde_kapatilip_acilan_arac_yerini_dogrular(self):
        for bozan in (None, "dip", "cisim", "yurudu"):
            with self.subTest(bozan):
                d = self.iceride("tek")
                self.assertEqual(d.G.goz_no, [100, "tek"])
                self.assertEqual(garaj_hat.denetle({"kod": "ABCDEFGHJKLM", "goz": [100, "tek"]})["goz"], [100, "tek"])
                self.assertIsNone(garaj_hat.denetle({"kod": "ABCDEFGHJKLM", "goz": [7, "tek"]})["goz"])
                K = d.G.K
                K.konum = K.k = None                         # yazılım yeniden açıldı
                d.a.olcer.toplam = 0.2 if bozan == "yurudu" else 0.0
                if bozan == "dip":
                    d.dip_var = False
                elif bozan == "cisim":
                    d.duvar.append(("c", 0.0, 0.0, 0.03))
                d.sur(2.0)
                self.assertEqual(K.konum is not None, bozan is None)
                x = d.x
                d.sur(3.0, (0.5, 0.0))
                self.assertEqual(d.x > x + 0.3, bozan is None)


class Yol(Taban):
    """Sürüm 2: göz ile yarış alanı arası (garaj_yol.py). Pit ekseni: ağız (0, 0), gözden çıkış +x; garaj y'yi sola sayar."""
    CIK = {"bas": [-0.574, 0, 0], "parca": [[0.594, 0], [1.279, -90], [1.2, 0], [0.8, 50], [0.8, -50], [0.6, 0]]}
    GIR = {"bas": [0.834, -3.0, 90], "parca": [[3.814, 0], [-1.279, -90], [-0.594, 0]]}
    ISARET = [[60, 1.3, 0.5], [61, 1.3, -3.0], [62, 3.0, -4.5]]

    def dunya(self, bas, hata=0.04, **kw):
        d = self.kur("pit", bas, yer_hata=hata, **kw)
        # Pitte komşu gözler ve karşı sıra kısa; yarış alanı yanı açık. Oda haritası pit eksenine göre dönük ve kaymış
        d.duvar = [e for e in d.duvar if not (e[0] == "d" and e[1] == e[3] == 1.30)] + [("d", 1.30, -1.5, 1.30, 0.9)]
        f = math.radians(37)
        self.e = e = (0.8, -1.1, f)
        don = garaj_yol.uygula
        d.p.otonom.oda.harita = {"isaret": {str(n): list(don(e, (x, -y, 0.0))) for n, x, y in self.ISARET}, "hata": 0.01}
        d.yer_hata = hata
        d.a._yer_bul = lambda: None if d.yer_hata is None else (*don(e, (d.x + d.r.gauss(0, d.yer_hata / 2), d.y + d.r.gauss(0, d.yer_hata / 2), d.yon + d.r.gauss(0, 0.01))), d.yer_hata)
        d.G.hat_mesaj({"tur": "harita", "isaret": self.ISARET}, d.t0)
        d.ilerle = 99.0
        return d

    def test_yol_surer_yalniz_hazirken(self):
        d = self.dunya((-0.45, 0, 0))
        self.assertTrue(d.G.durum()["yolSurer"])
        d.sur(0.1)
        x, y, a = d.G.durum()["poz"]
        self.assertAlmostEqual(x, d.x, delta=0.15)
        self.assertAlmostEqual(y, -d.y, delta=0.15)
        self.assertAlmostEqual(a, -math.degrees(d.yon), delta=4)
        for L in (None, [], [[60, 1.3, 0.5]], [[60, 1.3, 0.5], [61, 1.3, -2.8]], [[60, 1.3, float("nan")], [61, 1, 1]], [["60", 1, 1]], "x"):
            d.G.hat_mesaj({"tur": "harita", "isaret": L}, d.t0)
            self.assertFalse(d.G.durum()["yolSurer"], L)
            y = d.G.hat_mesaj({"tur": "gorev", "gorev": "g-9", "is": "cik", "no": 100, "tip": "pit", "yer": 1, "rota": self.CIK}, d.t0)
            self.assertEqual((y["tamam"], y["kod"]), (False, "konum"))
        d.G.hat_mesaj({"tur": "harita", "isaret": self.ISARET}, d.t0)
        d.p.otonom.oda.harita = None
        self.assertFalse(d.G.durum()["yolSurer"])

    def test_bozuk_hat_reddedilir(self):
        d = self.dunya((-0.45, 0, 0))
        for R in (None, "cik-3-1", {}, {"bas": [0, 0, 0], "parca": []}, {"bas": [0, 0], "parca": [[1, 0]]}, {"bas": [0, 0, 0], "parca": [[1, 0], [0.5, 90]]},
                  {"bas": [0, 0, 0], "parca": [[1, 0], [-1, 0]]}, {"bas": [0, 0, 0], "parca": [[0, 0]]}, {"bas": [0, 0, 0], "parca": [[19, 0]] * 5}, {"bas": [0, 0, float("inf")], "parca": [[1, 0]]}):
            y = d.G.hat_mesaj({"tur": "gorev", "gorev": "g-9", "is": "cik", "no": 100, "tip": "pit", "yer": 1, "rota": R}, d.t0)
            self.assertEqual(y.get("kod"), "istek", R)

    def test_alana_gider_vardi_der(self):
        d = self.dunya((-0.45, 0.004, 0.01))
        self.assertTrue(d.gorev("cik", yer=1, rota=self.CIK)["tamam"])
        h, en, v, s = d.G.K.hat, [0.0, 9.0], [0.0], []
        son = h.son

        def her(d):
            en[0], en[1] = max(en[0], min(math.dist((d.x, d.y), n[:2]) for n in h.nokta)), min(en[1], d.pay())
            v[0] = max(v[0], d.v)
            s.append(d.G.durum()["konum_m"] or 0.0)
        r = d.bitir(her=her)
        self.assertEqual((r["durum"], r["kod"], r["biten"]), ("bosta", "vardi", "g-1"), r)
        self.assertLess(math.dist((d.x, d.y), son[:2]), 0.15)
        self.assertLess(en[0], 0.12)
        self.assertGreater(en[1], 0.05)
        self.assertLess(v[0], 0.5)
        self.assertEqual(s, sorted(s))
        self.assertAlmostEqual(s[-1], h.boy, delta=0.15)

    def test_izin_verilen_metrede_bekler_sonra_surer(self):
        d = self.dunya((-0.45, 0, 0))
        d.ilerle = 1.6
        d.gorev("cik", yer=1, rota=self.CIK)
        d.sur(14)
        q = d.G.durum()
        self.assertEqual((q["bekliyor"], d.v, d.G.K.acik), ("yol", 0.0, True), q)
        self.assertLess(q["konum_m"], 1.65)
        d.ilerle = 99.0
        self.assertEqual(d.bitir()["kod"], "vardi")

    def ortada(self):
        d = self.dunya((-0.45, 0, 0))
        d.gorev("cik", yer=1, rota=self.CIK)
        d.sur(14)
        self.assertEqual(d.G.K.evre, "yol")
        self.assertGreater(d.v, 0.1)
        return d

    def test_yolda_durma_nedenleri(self):
        for ne, kod in (("yer", "konum"), ("belirsiz", "konum"), ("sus", "izin_bayat"), ("kapat", "izin_kesildi"), ("kay", "yoldan"), ("kilit", "dur")):
            with self.subTest(ne):
                d = self.ortada()
                if ne == "yer":
                    d.yer_hata = None
                elif ne == "belirsiz":
                    d.yer_hata = 0.2
                elif ne == "sus":
                    d.izin_var = False
                elif ne == "kapat":
                    d.yol_izin = False
                elif ne == "kay":
                    d.x += 0.25
                    d.y += 0.25
                else:
                    d.p.toggle("lock")
                d.sur(2.2)
                self.assertEqual((d.G.K.acik, d.G.durum()["kod"], d.G.durum()["biten"]), (False, kod, "g-1"))
                d.sur(1.0)
                self.assertEqual(d.v, 0.0)

    def test_yolda_engelde_durur(self):
        d = self.dunya((-0.45, 0, 0))
        d.gorev("cik", yer=1, rota=self.CIK)
        while d.G.K.evre != "yol" or d.G.K.hat.s < 2.0:
            d.adim()
            self.assertTrue(d.G.K.acik, d.G.durum())
        n = d.G.K.hat.nokta[min(len(d.G.K.hat.nokta) - 1, int((d.G.K.hat.s + 1.3) / 0.02))]
        d.duvar = d.duvar + [("c", n[0], n[1], 0.05)]
        self.assertEqual(d.bitir()["kod"], "engel")
        self.assertGreater(d.pay(), 0.1)

    def test_alandan_goze_doner(self):
        d = self.dunya((0.834, 3.0, math.radians(-90)))
        self.assertTrue(d.gorev(yer=1, rota=self.GIR)["tamam"])
        en, hal = [9.0], set()
        s = d.bitir(her=lambda d: (en.__setitem__(0, min(en[0], d.pay())), hal.add(d.G.durum()["durum"])))
        self.assertEqual((s["kod"], s["oturdu"]), ("iceride", True), s)
        self.assertTrue({"gidiyor", "yanasiyor"} <= hal, hal)
        self.assertLess(abs(d.y), gy.SINIR_M)
        self.assertGreater(en[0], 0.03)

    def kalan(self, d):
        """Garajın yapacağı: aracın `poz`'undan aynı hattın sonuna yeni hat."""
        h = d.G.K.hat
        x, y, a = d.G.durum()["poz"]
        R, once = [], 0.0
        for boy, don in self.CIK["parca"]:
            k = min(boy, max(0.0, once + boy - h.s))
            if k > 0.02:
                R.append([round(k, 3), round(don * k / boy, 1)])
            once += boy
        return {"bas": [x, y, a], "parca": R}

    def test_yolda_duran_arac_surdurur(self):
        """Hem kalan yoldan kurulan yeni hatla hem baştaki hattın aynısıyla. Göz işareti görünmese de."""
        for dur_m in (0.75, 1.3, 2.6):
            for ayni in (False, True) if dur_m > 1 else (True,):      # dönüşün başında yeni hat 25 cm'lik fren payını da hesaplamalı
                with self.subTest((dur_m, ayni)):
                    d = self.dunya((-0.45, 0, 0))
                    d.gorev("cik", yer=1, rota=self.CIK)
                    while (d.G.durum()["konum_m"] or 0) < dur_m:
                        d.adim()
                        self.assertTrue(d.G.K.acik, d.G.durum())
                    son = d.G.K.hat.son
                    d.yol_izin = False
                    d.sur(2.5)
                    self.assertEqual(d.G.durum()["kod"], "izin_kesildi")
                    d.yol_izin = True
                    rota = self.CIK if ayni else self.kalan(d)
                    y = d.gorev("cik", "g-2", yer=1, rota=rota)
                    self.assertTrue(y["tamam"], y)
                    en = [9.0]
                    r = d.bitir(her=lambda d: en.__setitem__(0, min(en[0], d.pay())))
                    self.assertEqual((r["kod"], r["biten"]), ("vardi", "g-2"), r)
                    self.assertLess(math.dist((d.x, d.y), son[:2]), 0.25)
                    self.assertGreater(en[0], 0.05)

    def test_yeri_bilinmeyen_arac_nedenini_soyler(self):
        d = self.ortada()
        d.yol_izin = False
        d.sur(2.5)
        rota, x = self.kalan(d), d.x
        d.yol_izin, d.yer_hata, d.isaret_var = True, None, False
        self.assertTrue(d.gorev("cik", "g-2", yer=1, rota=rota)["tamam"])
        r = d.bitir()
        self.assertEqual((r["kod"], d.x), ("konum", x), r)
        self.assertIn("yeri belirsiz", r["yazi"])

    def test_yerini_gec_bulan_arac_kipirdamadan_bekler_sonra_surer(self):
        """Yarıştan ya da elle taşınmadan sonra araç yerini birkaç saniyede bulur; görev o sırada gelirse düşmez."""
        d = self.ortada()
        d.yol_izin = False
        d.sur(2.5)
        rota, x, hata = self.kalan(d), d.x, d.yer_hata
        d.yol_izin, d.yer_hata, d.isaret_var = True, None, False
        self.assertTrue(d.gorev("cik", "g-2", yer=1, rota=rota)["tamam"])
        d.sur(6.0)
        self.assertEqual((d.G.K.acik, d.x), (True, x), d.G.durum())
        d.yer_hata = hata
        r = d.bitir()
        self.assertEqual((r["kod"], r["biten"]), ("vardi", "g-2"), r)

    def test_gozde_isaretsiz_kalkmaz(self):
        d = self.dunya((-0.45, 0, 0))
        d.isaret_var = False
        d.gorev("cik", yer=1, rota=self.CIK)
        r = d.bitir()
        self.assertEqual((r["kod"], d.x), ("isaret_yok", -0.45), r)

    def test_alanda_yanlis_yerden_kalkmaz(self):
        d = self.dunya((2.5, 3.0, 0.0))
        self.assertTrue(d.gorev(yer=1, rota=self.GIR)["tamam"])
        r = d.bitir()
        self.assertEqual((r["kod"], d.x), ("yoldan", 2.5), r)
        self.assertIn("hattın üstünde değil", r["yazi"])

