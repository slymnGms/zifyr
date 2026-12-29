# -*- coding: utf-8 -*-
"""Oyun kutuları, öbür araçlar ve kızılötesi düello: Pi tarafı (saha.py, ../kapisma.md). Radyo ve STOP düğmesi test_radyo.py'de.
Ana söz: buradaki hiçbir şey hızlandırmaz, fren eklemez, freni kısmaz, direksiyona dokunmaz; hata verirse kapanır, sürüş sürer.
Çalıştır:  python3 -m unittest tests.test_saha"""
import math
import os
import random
import shutil
import tempfile
import types
import unittest
from unittest import mock

from tests.gerial_ortak import Dunya, bm
from tests.test_can_cekirdek import CXX
from tests.test_radyo import ARAC, Kutu, SeriKutu
import isaret as saha_isaret
import radyo
import saha

FT = radyo.FT_RADYO | radyo.FT_IR_ALICI
OZ = ("kablosuz_stop", "arac_haberi", "trafik_isigi", "atis_talimi", "bitis_kapisi", "duello", "pist_gucleri", "yakalamaca")


def ms(no, t):
    return bytes([no]) + int(t).to_bytes(4, "little")


class Taban(unittest.TestCase):
    def kur(self, radyolu=True, kapali=()):
        d = Dunya()
        self.addCleanup(d.kapat)
        self.dizin = tempfile.mkdtemp(prefix="saha_")
        self.addCleanup(shutil.rmtree, self.dizin, ignore_errors=True)
        d.p.oz = {**getattr(d.p, "oz", {}), **{a: {"acik": a not in kapali} for a in OZ}}
        self.b = radyo.Baglanti(radyo.Anahtarlar(os.path.join(self.dizin, "radyo.json")), bm.crc16) if radyolu else None
        if self.b:                                           # kimlik kurulumda rastgeledir; atış kodu olayların koduyla çakışınca (250'de 1) sonuç değişirdi
            self.b.a.yaz(kimlik=1000)
        self.usb = []
        s = self.s = d.p.saha = saha.Saha(d.p, d.cfg, self.dizin, d.k.saat, self.b, lambda: (range(len(self.usb)), lambda i: self.usb[i]))
        self.addCleanup(lambda: s.kapat())
        s.gorev = {**{n: "arac" for n in range(3, 10)}, 54: "isik", 43: "guc"}
        self.d, self.p = d, d.p
        d.sur(8)
        self.assertFalse(d.p.engel, d.p.engel)
        return d

    def olay(self, tip, kim, y):
        self.b.olay.append((self.d.k.saat.t, tip, kim, y if isinstance(y, int) else bytes(y)))

    def gor(self, no, ileri, yan=0.0):
        self.s.kare(self.d.k.saat.t, [{"no": no, "x": ileri, "y": yan}], self.d.k.saat.t)

    def giden(self):
        o = list(self.b.giden)
        self.b.giden.clear()
        return o


class Gaz(Taban):
    def test_yalniz_kisar(self):
        """Rastgele olay yağmurunda gazın çarpanı 0…1'de kalır, işaret değişmez, fren ve geri gaz büyümez."""
        d = self.kur()
        s, r = self.s, random.Random(11)
        s.duello.ac(True)
        gaz = []
        s.p.yardim.gaz, asil = (lambda out, p: gaz.append((out, asil(out, p), p.esc_fwd)) or gaz[-1][1]), s.p.yardim.gaz
        for i in range(600):
            if r.random() < 0.5:
                self.olay(r.randrange(1, 9), r.randrange(1, 6), bytes(r.randrange(256) for _ in range(5)))
            if r.random() < 0.2:
                self.olay("ir", 1, r.randrange(256))
            if r.random() < 0.3:
                self.gor(r.choice((3, 4, 54, 43, 99)), r.uniform(-1, 6), r.uniform(-2, 2))
            d.adim((0.6 if i % 100 < 70 else -0.5, 0.2))
        self.assertEqual(s._hata, set())
        self.assertGreater(len(gaz), 500)
        self.assertTrue(any(c < 0 and f for g, c, f in gaz) and any(0 < c < g for g, c, f in gaz))
        for g, c, ileri in gaz:
            self.assertTrue(abs(c) <= abs(g) + 1e-9 and c * g >= 0, (g, c))
            if g < 0 and ileri:
                self.assertEqual(g, c)

    def test_yumusak_iner_yumusak_doner(self):
        self.kur()
        s, t = self.s, self.d.k.saat
        k, p = [], types.SimpleNamespace(esc_fwd=True, v=1.0)
        s.carpan = lambda now: 0.0 if len(k) < 40 else 1.0
        for _ in range(140):
            t.t += 0.05
            k.append(s._gaz(1.0, p))
        fark = [b - a for a, b in zip(k, k[1:])]
        self.assertGreaterEqual(min(fark), -saha.INIS * 0.05 - 1e-9)
        self.assertLessEqual(max(fark), saha.CIKIS * 0.05 + 1e-9)
        self.assertEqual((min(k), k[-1]), (0.0, 1.0))

    def test_hata_verirse_kapanir_surus_surer(self):
        d = self.kur()
        for ne in ("adim", "carpan"):
            with mock.patch.object(saha.log, "exception"):
                setattr(self.s, ne, mock.Mock(side_effect=RuntimeError("deneme")))
                d.sur(1.5, (0.5, 0.0))
        self.assertEqual(self.s._hata, {"adim", "gaz"})
        self.assertGreater(d.v, 0.15)
        self.assertEqual(self.s.k, 1.0)
        for x in (float("nan"), float("inf"), -3, 7):
            self.kur()
            self.s.carpan = lambda now: x
            self.assertTrue(0 <= self.s._gaz(0.5, self.p) <= 0.5)

    def test_radyosuz_arac(self):
        d = self.kur(radyolu=False)
        d.sur(1.0, (0.5, 0.0))
        self.assertEqual((self.s.k, self.s.ozet()["radyo"], self.s.kod), (1.0, None, 1))
        self.assertEqual(self.s.mesaj({"is": "duello", "on": True})["hata"], "Ön kartta oyun yazılımı yok")
        self.assertIsNone(self.s.mesaj({"is": "arka", "no": 5})["hata"])


class Haber(Taban):
    def komsu(self, b=0, v=20, isaret=4, kod=9, kim=50):
        self.olay(radyo.RT_ARAC, kim, [v, b, 40, isaret, kod])

    def test_sert_fren_yalniz_gorulen_ondeki_icin(self):
        for gor, yavas in (((4, 2.0), True), ((4, 2.0, 1.6), False), ((4, 6.0), False), ((5, 2.0), False), (None, False)):
            with self.subTest(gor=gor):
                d = self.kur()
                d.sur(2.0, (0.6, 0.0))
                self.komsu()
                if gor:
                    self.gor(*gor)
                d.adim((0.6, 0.0))
                self.komsu(b=radyo.RA_SERT)
                d.sur(0.6, (0.6, 0.0))
                self.assertEqual(self.s.k < 0.9, yavas)
                self.assertEqual(self.s.ozet()["uyari"], {"onde": yavas})
                d.sur(3.5, (0.6, 0.0))
                self.assertAlmostEqual(self.s.k, 1.0)
                self.assertIsNone(self.s.ozet()["uyari"])

    def test_kapatilinca_yavaslatmaz(self):
        d = self.kur()
        self.assertIsNone(self.s.mesaj({"is": "haber", "on": False})["hata"])
        d.sur(2.0, (0.6, 0.0))
        self.gor(4, 2.0)
        self.komsu(b=radyo.RA_SERT)
        d.sur(0.6, (0.6, 0.0))
        self.assertEqual(self.s.k, 1.0)

    def test_kendi_haberi(self):
        d = self.kur()
        self.s.mesaj({"is": "arka", "no": 6})
        self.giden()
        for _ in range(100):
            d.adim((0.6, 0.0))
        y = self.giden()[-1]
        self.assertEqual((y[0], y[4], y[5]), (radyo.RT_ARAC, 6, self.s.kod))
        self.assertAlmostEqual(y[1] * 0.05, self.p.v, delta=0.06)
        self.assertFalse(y[2] & (radyo.RA_SERT | radyo.RA_STOP))
        self.p.lock("deneme") if hasattr(self.p, "lock") and callable(self.p.lock) else setattr(self.p, "locked", True)
        d.sur(0.3)
        self.assertTrue(self.giden()[-1][2] & radyo.RA_STOP)

    def test_susan_arac_listeden_duser(self):
        d = self.kur()
        self.komsu()
        d.sur(0.1)
        self.assertEqual([k["no"] for k in self.s.ozet()["komsu"]], [50])
        d.sur(1.2)
        self.assertEqual(self.s.ozet()["komsu"], [])


class Isik(Taban):
    def yay(self, renk, isaret=54, kim=70):
        self.olay(radyo.RT_ISIK, kim, [renk, 50, radyo.IR_YESIL, isaret, 0])

    def surus(self, sn, renk, uzak):
        """uzak: işarete kalan; araç ilerledikçe azalır."""
        x0 = self.d.yer[0]
        for i in range(int(sn / 0.02)):
            if i % 10 == 0:
                self.yay(renk)
            kalan = uzak - (self.d.yer[0] - x0)
            if i % 5 == 0 and kalan > 0.1:
                self.gor(54, kalan)
            self.d.adim((1.0, 0.0))
        return uzak - (self.d.yer[0] - x0)

    def test_kirmizida_gazi_birakir_yesilde_geri_verir(self):
        d = self.kur()
        d.p.set_mode(index=1)
        d.sur(2.0, (1.0, 0.0))
        self.assertGreater(d.v, 0.6)
        self.assertGreater(self.surus(7.0, radyo.IR_KIRMIZI, 3.0), 0.0)      # frensiz, işaretin önünde durur
        self.assertEqual(self.s.k, 0.0)
        self.assertLess(d.v, 0.05)
        self.assertTrue(self.s.ozet()["isik"]["yavas"])
        self.surus(2.5, radyo.IR_YESIL, 1.0)
        self.assertAlmostEqual(self.s.k, 1.0)
        self.assertGreater(d.v, 0.3)

    def test_yavaslatmayan_haller(self):
        for ad, renk, gor in (("yeşil", radyo.IR_YESIL, True), ("sarı", radyo.IR_SARI, True), ("görülmüyor", radyo.IR_KIRMIZI, False)):
            with self.subTest(ad):
                d = self.kur()
                d.sur(1.0, (0.5, 0.0))
                for _ in range(20):
                    self.yay(renk)
                    if gor:
                        self.gor(54, 1.0)
                    d.sur(0.1, (0.5, 0.0))
                self.assertEqual(self.s.k, 1.0)

    def test_isik_susarsa_arac_takilmaz(self):
        d = self.kur()
        d.sur(2.0, (0.5, 0.0))
        self.surus(4.0, radyo.IR_KIRMIZI, 2.0)
        self.assertLess(self.s.k, 0.1)
        d.sur(3.5, (0.5, 0.0))                               # pili bitti
        self.assertAlmostEqual(self.s.k, 1.0)

    def test_iki_isik_belirsiz(self):
        d = self.kur()
        self.yay(radyo.IR_KIRMIZI, 54, 70)
        self.yay(radyo.IR_YESIL, 55, 71)
        d.sur(0.1)
        self.assertEqual(self.s.ozet()["isik"], {"belirsiz": True, "sayi": 2})
        self.gor(54, 2.0)
        self.assertEqual((self.s.ozet()["isik"]["renk"], self.s.ozet()["isik"]["onde"]), ("kirmizi", True))

    @unittest.skipUnless(CXX, "C++ derleyicisi yok")
    def test_gercek_kutu_yazilimiyla(self):
        """Işık kutusu → ön kart eşi → Baglanti → Saha."""
        d = self.kur()
        kart = radyo.SimKart(5)
        for y in radyo.ayar_kareleri(self.b.a, bm.crc16)[0]:
            kart.ayar(y, bm.crc16)
        k = Kutu("isik", self.b.a.saha, 70)
        self.addCleanup(k.kapat)
        k("S 40 10 60 54")
        gorulen = set()
        for _ in range(600):
            kart.adim(d.k.saat.t)
            for p in k.adim(20):
                kart.havadan(p)
            while kart.olay:
                self.b.kare(radyo.Baglanti.KIMLIK["RADYO"], "F", kart.olay.pop(0), d.k.saat.t)
            d.adim()
            i = self.s.ozet()["isik"]
            if i:
                gorulen.add((i["renk"], i["sonra"]))
        self.assertEqual(gorulen, {("kirmizi", "yesil"), ("yesil", "sari"), ("sari", "kirmizi")})
        self.assertEqual([q["tur"] for q in self.s.ozet()["kutular"]], ["isik"])


class Oyunlar(Taban):
    def hedef(self, no, kod, kim=60):
        self.olay(radyo.RT_HEDEF, kim, [no, kod, 0, 0, 0])

    def test_atis_oyunu(self):
        d = self.kur()
        self.assertIn("Hedef kutusu duyulmuyor", self.s.mesaj({"is": "talimBasla"})["hata"])
        self.olay(radyo.RT_KUTU, 60, ms(radyo.KT_HEDEF | radyo.KB_PIL << 4, 5))
        d.sur(0.1)
        self.assertEqual(self.s.ozet()["kutular"], [{"no": 60, "tur": "hedef", "pil": True, "engel": False}])
        self.assertIsNone(self.s.mesaj({"is": "talimBasla"})["hata"])
        with mock.patch.object(self.p.zones, "ir") as ir:
            self.assertTrue(self.s.ates())
            self.assertFalse(self.s.ates())                  # çok sık
            d.sur(0.3)
            self.assertTrue(self.s.ates())
            self.assertEqual(ir.call_args_list, [mock.call(self.s.kod)] * 2)
        for no, kod in ((1, self.s.kod), (1, self.s.kod), (2, self.s.kod % 250 + 1), (3, self.s.kod)):     # yineleme ve başkasının vuruşu sayılmaz
            self.hedef(no, kod)
        d.sur(0.1)
        o = self.s.ozet()["talim"]
        self.assertEqual((o["durum"], o["atis"], o["isabet"]), ("suruyor", 2, 2))
        d.sur(60)
        o = self.s.ozet()["talim"]
        self.assertEqual((o["durum"], o["isabet"], o["eniyi"], o["rekor"]), ("bitti", 2, 2, True))

    def test_kilitliyken_atis_yok(self):
        self.kur()
        self.p.locked = True
        with mock.patch.object(self.p.zones, "ir") as ir:
            self.assertFalse(self.s.ates())
        ir.assert_not_called()

    def test_kapi_kendi_saatiyle_olcer(self):
        d = self.kur()
        d.sur(1.5, (0.5, 0.0))

        def gec(no, t, sn=0.3):
            for _ in range(3):
                self.olay(radyo.RT_KAPI, 80, ms(no, t))
            d.sur(sn, (0.5, 0.0))
        gec(1, 10_000)
        gec(2, 17_345)
        gec(3, 18_000)                                       # 2 sn'den kısa: aynı geçişin yankısı
        gec(4, 23_345)
        self.assertEqual(self.s.ozet()["kapi"]["turlar"], [7345, 6000])
        self.assertEqual((self.s.ozet()["kapi"]["eniyi"], self.s.olay["metin"]), (6000, "Kapı: 6,000 sn"))
        gec(5, 500)                                          # kapı kapanıp açıldı: saat geri gitti
        gec(6, 8_500)
        self.assertEqual(self.s.ozet()["kapi"]["turlar"], [7345, 6000, 8000])
        self.assertIsNone(self.s.mesaj({"is": "kapiSil"})["hata"])
        self.assertEqual(self.s.ozet()["kapi"]["turlar"], [])

    def test_kapi_baskasinin_gecisini_yazmaz(self):
        d = self.kur()
        d.sur(1.5, (0.5, 0.0))
        for no, t in ((1, 10_000), (2, 16_000)):
            self.olay(radyo.RT_ARAC, 50, [30, 0, 0, 4, 9])
            d.adim((0.5, 0.0))
            self.olay(radyo.RT_KAPI, 80, ms(no, t))
            d.sur(1.3, (0.5, 0.0))
        self.assertEqual((self.s.ozet()["kapi"]["turlar"], self.s.ozet()["kapi"]["belirsiz"]), ([], 2))

    def test_atis_numarasi_cakisinca_kimligi_buyuk_olan_degisir(self):
        d = self.kur()                                       # kimliğimiz 1000 → numara 1
        for kim, benim in ((2000, 1), (50, 3)):              # büyük kimlikli yerimizi almaz; küçük kimlikli için biz çekiliriz (2 de dolu)
            self.olay(radyo.RT_ARAC, 60, [0, 0, 0, 0, 2])
            self.olay(radyo.RT_ARAC, kim, [0, saha.RA_DUELLO, 0, 4, 1])
            d.sur(0.1)
            self.assertEqual(self.s.kod, benim)
        self.s.mesaj({"is": "duello", "on": True})
        self.olay("ir", "F", 1)
        d.sur(0.1)
        self.assertEqual(self.s.duello.can, saha.CAN - 1)    # eskiden "kendi yansıması" sanılıyordu
        self.assertEqual({x[5] for x in self.giden() if x[0] == radyo.RT_ARAC} - {1}, {3})

    def test_duello(self):
        d = self.kur()
        benim, rakip = self.s.kod, self.s.kod % 250 + 1

        def vur(kod, sn=0.1):
            self.olay(radyo.RT_ARAC, 50, [0, saha.RA_DUELLO, 0, 4, rakip])
            self.olay("ir", "F", kod)
            d.sur(sn)
        vur(rakip)
        self.assertEqual(self.s.duello.can, saha.CAN)        # düelloda değiliz
        self.s.mesaj({"is": "duello", "on": True})
        self.giden()
        vur(benim)                                           # kendi atışının yansıması
        vur(rakip % 250 + 1)                                 # düelloda olmayan biri
        self.assertEqual(self.s.duello.can, saha.CAN)
        vur(rakip)
        self.assertEqual(self.s.duello.can, saha.CAN - 1)
        self.assertIn(bytes([radyo.RT_VURUS, 1, rakip, saha.CAN - 1, 0, 0]), self.giden())
        self.assertEqual(self.s.carpan(d.k.saat.t), saha.VURUS_GAZ)
        vur(rakip)                                           # koruma süresi
        self.assertEqual(self.s.duello.can, saha.CAN - 1)
        for _ in range(6):
            d.sur(3.0)
            vur(rakip)
        self.assertEqual((self.s.duello.can, self.s.olay["metin"]), (0, "Vuruldun, canın bitti"))
        for _ in range(3):
            self.olay(radyo.RT_VURUS, 50, [9, benim, 3, 0, 0])
        d.sur(0.1)
        self.assertEqual((self.s.duello.puan, self.s.olay["metin"]), (1, "Rakibi vurdun"))
        self.s.mesaj({"is": "duello", "on": False})
        self.assertEqual(self.s.carpan(d.k.saat.t), 1.0)


class GucLevhasi(Taban):
    def ajan(self):
        self.p.yaris_ajan = types.SimpleNamespace(bagli=True, bekleyen=[], sinir=None)
        return self.p.yaris_ajan.bekleyen

    def test_pist_kenarindaki_levha_menzilde_gorunur(self):
        """2,4 m enli pistin ortasından giden araç, kenardaki levhayı kamera açısından çıkmadan bildirir."""
        self.kur()
        l, yan = self.ajan(), 2.4 / 2
        k = saha_isaret.VARSAYILAN["kamera"]
        en_yakin = yan / (k["en"] / 2 / k["fx"]) + 0.05      # bundan yakında levha görüntünün dışındadır
        self.assertGreater(math.sqrt(saha.GUC_M ** 2 - yan ** 2) - en_yakin, 0.8)      # 3 m/sn'de en az 0,25 sn
        self.gor(43, en_yakin + 0.1, yan)
        self.assertEqual([(x["tip"], x["no"]) for x in l], [("gordum", 43)])

    def test_uzak_levha_ve_kapali_ozellik(self):
        self.kur()
        l = self.ajan()
        self.gor(43, 3.2)
        self.assertEqual(l, [])
        self.kur(kapali=("pist_gucleri",))
        l = self.ajan()
        self.gor(43, 1.0)
        self.assertEqual(l, [])


class Ayar(Taban):
    def test_stop_kipi(self):
        d = self.kur()
        self.assertEqual(self.s.mesaj({"is": "stopKip", "kip": 1})["hata"], "Önce düğmeyi eşleştir")
        self.b.a.yaz(arac=ARAC.hex())
        for k in (3, -1, True, "1", None, 1.5):
            self.assertEqual(self.s.mesaj({"is": "stopKip", "kip": k})["hata"], "Ayar kabul edilmedi", k)
        d.sur(1.5, (0.5, 0.0))
        for m in ({"is": "stopKip", "kip": 0}, {"is": "kodYeni"}, {"is": "kodYaz", "kod": "A" * 16}, {"is": "esle"}):
            self.assertEqual(self.s.mesaj(m)["hata"], saha.DUR, m)       # yürürken güvenlik ayarı değişmez
        d.sur(4.0)
        self.assertIsNone(self.s.mesaj({"is": "stopKip", "kip": 2})["hata"])
        self.assertEqual(radyo.Anahtarlar(self.b.a.yol).v["kip"], 2)

    def test_kod(self):
        self.kur()
        eski = self.b.a.v["saha"]
        self.assertIn("16 harf", self.s.mesaj({"is": "kodYaz", "kod": "kısa"})["hata"])
        self.assertEqual(self.b.a.v["saha"], eski)
        y = self.s.mesaj({"is": "kodYaz", "kod": "abcd efgh-jkmn pqrs"})
        self.assertEqual((y["hata"], y["kod"]), (None, "ABCDEFGHJKMNPQRS"))
        self.assertNotEqual(self.s.mesaj({"is": "kodYeni"})["kod"], y["kod"])
        self.assertIsNone(self.s.mesaj({"is": "haber", "on": True})["kod"])
        self.assertEqual(self.s.mesaj({"is": "baska"})["hata"], "İstek anlaşılmadı")
        self.assertNotIn("arac", str(self.s.mesaj({"is": "kod"})))

    def test_esleme(self):
        self.kur()
        eski = self.b.a.v["arac"]
        self.s._esle()
        self.assertEqual(self.s.esle["durum"], "hata")
        self.assertEqual(self.b.a.v["arac"], eski)
        self.usb = [SeriKutu(b"ZIFYR-KUTU hedef 5 bos\r\n")]
        self.s._esle()
        self.assertEqual((self.s.esle, self.b.a.v["arac"], self.b.a.v["kip"]), ({"durum": "tamam", "tur": "hedef"}, eski, 0))
        self.usb = [SeriKutu(b"ZIFYR-KUTU stop 6 bos\r\n")]
        self.s._esle()
        self.assertEqual((self.s.esle["durum"], self.b.a.v["kip"]), ("tamam", radyo.SK_DUGME))
        self.assertEqual(self.usb[0].gelen[-1], radyo.esle_satiri(self.b.a.arac))
        self.assertNotIn(self.b.a.v["arac"], str(self.s.ozet()))         # araç anahtarı ekrana çıkmaz

    def test_yazilamayan_kayit(self):
        self.kur()
        with mock.patch.object(radyo.Anahtarlar, "yaz", side_effect=OSError("dolu")), mock.patch.object(saha.log, "error"):
            self.assertIn("kaydedilemedi", self.s.mesaj({"is": "kodYeni"})["hata"])

    def test_sure_yaz(self):
        self.assertEqual([saha.sure_yaz(x) for x in (6000, 59999, 61234)], ["6,000 sn", "59,999 sn", "1:01,234"])
        self.assertTrue(math.isfinite(saha.INIS))


if __name__ == "__main__":
    unittest.main()
