# -*- coding: utf-8 -*-
"""Geldiği yoldan geri çıkma (geri_iz.py): her durma nedeni, izi geçersiz kılan her olay, açılmama koşulları, sınırlar ve ölçülen
doğruluk. Gerçek Pilot ve bölge kartı zinciri, ayrı fizik (tests/gerial_ortak.py). Gerçek araçta denenmedi."""
import math
import unittest

from tests.gerial_ortak import KIM, Dunya, Hata, bm, dar_l, duz, geri_iz, s_viraj


class Taban(unittest.TestCase):
    def kur(self, yol=2.0, sekil=duz, hata=None, **kw):
        """Aracı hazırlar, yol kadar ileri sürüp durdurur."""
        d = Dunya(hata, **kw)
        self.addCleanup(d.kapat)
        d.sur(10)
        if yol:
            d.ileri(sekil, yol)
        return d

    def yuruyen(self, **kw):
        """Geri çıkmanın ortasında bir araç."""
        d = self.kur(**kw)
        self.assertEqual(d.bas(), {"type": "geriIzYanit", "tamam": True})
        d.sur(3.0, None)
        self.assertEqual((d.m.durum, d.p.source), ("geri", "geri_iz"))
        self.assertLess(d.p.out_t, -0.02)
        self.assertLess(d.v, -0.1)
        return d

    def durdu(self, d, neden, sn=0.02):
        """Neden yazıldı, gaz kesildi, araç durdu; parmak düğmede kalsa da yeniden başlamadı."""
        d.sur(sn, None)
        self.assertFalse(d.m.acik, d.m.durum)
        self.assertIn(neden, d.m.neden)
        self.assertGreaterEqual(d.p.out_t, 0.0)
        self.assertNotEqual(d.p.source, "geri_iz")
        self.assertTrue(d.tut)
        d.sur(2.5, None)
        self.assertFalse(d.m.acik)
        self.assertGreaterEqual(d.p.out_t, 0.0)
        self.assertAlmostEqual(d.v, 0.0, places=2)

    def engel(self, d, metin):
        n = d.m.engeller(d.k.saat.t)
        self.assertTrue(any(metin in x for x in n), n)
        y = d.bas()
        self.assertFalse(y["tamam"])
        d.sur(1.0, None)
        self.assertFalse(d.m.acik)
        self.assertGreaterEqual(d.p.out_t, 0.0)
        d.tut = False


class Durma(Taban):
    def test_yolun_basi(self):
        d = self.kur()
        en = [0.0, 0.0, 0.0]

        def her(d):
            en[0], en[1], en[2] = min(en[0], d.p.out_t), max(en[1], d.p.out_t), min(en[2], d.v)
        self.assertTrue(d.geri(her=her)["tamam"])
        self.assertEqual((d.m.neden, d.m.tamam), ("Yolun başına gelindi", True))
        self.assertLess(math.hypot(*d.yer[:2]), 0.10)
        self.assertGreaterEqual(en[0], -d.cfg["park"]["reverse_limit"])
        self.assertEqual(en[1], 0.0)                             # hiç ileri gaz yok
        self.assertGreater(en[2], -0.45)
        self.assertTrue(d.p.park)                                # park modu: düşük güç, bip, arka kamera

    def test_dugme_birakildi(self):
        d = self.yuruyen()
        d.m.mesaj({"is": "birak"}, KIM)
        self.durdu(d, "Düğmeyi bıraktın")

    def test_baska_telefon_birakamaz_yasatamaz(self):
        d = self.yuruyen()
        d.m.mesaj({"is": "birak"}, 99)
        self.assertTrue(d.m.acik)
        self.assertFalse(d.m.mesaj({"is": "bas"}, 99)["tamam"])
        d.kesik_nabiz = True
        for _ in range(30):
            d.m.mesaj({"is": "tut"}, 99)
            d.adim()
        self.assertFalse(d.m.acik)

    def test_basinca_surus_hemen_alinir(self):
        """Boştaki panelin "gaz 0" iletileri basışla ilk tur arasına düşebilir: yetki onları ancak sürüş alınmışsa eler."""
        d = self.kur()
        self.assertTrue(d.bas()["tamam"])
        self.assertEqual((d.p.source, d.p.inp["t"]), ("geri_iz", 0.0))
        d.birak()                                                # daha hiç tur dönmeden bırakıldı: sürüş de bırakılır
        d.adim()
        self.assertFalse(d.m.acik)
        self.assertNotEqual(d.p.source, "geri_iz")

    def test_gaza_dokunma(self):
        d = self.yuruyen()
        d.adim((0.10, 0.0))
        self.assertFalse(d.m.acik)
        self.assertEqual((d.m.neden, d.p.source), ("Sürüşü sen aldın", "ws"))
        d.sur(1.0, (0.0, 0.0))
        self.assertFalse(d.m.acik)
        self.assertEqual(d.p.out_t, 0.0)

    def test_direksiyona_dokunma(self):
        d = self.yuruyen()
        d.adim((0.0, 0.10))
        self.assertFalse(d.m.acik)
        self.assertEqual((d.m.neden, d.p.out_t), ("Sürüşü sen aldın", 0.0))

    def test_oyun_kolu(self):
        d = self.yuruyen()
        d.p.command("pad", 0.0, 0.2, False)
        self.assertFalse(d.m.acik)
        self.assertEqual(d.p.out_t, 0.0)

    def test_stop(self):
        d = self.yuruyen()
        d.p.set_lock(True)
        self.assertEqual(d.p.out_t, 0.0)                         # kipin çevrimini beklemeden
        self.durdu(d, "Araç kilitli")
        d.p.set_lock(False)                                      # kilidi açmak da başlatmaz
        d.sur(1.0, None)
        self.assertFalse(d.m.acik)
        self.assertEqual(d.p.out_t, 0.0)

    def test_baglanti_koptu(self):
        d = self.yuruyen()
        d.kesik_nabiz = True
        x = d.s.x
        d.sur(0.36, None)
        self.assertTrue(d.m.acik)
        d.sur(0.2, None)
        self.assertEqual(d.p.out_t, 0.0)
        d.kesik_nabiz = False                                    # bağlantı döndü, parmak hâlâ basılı
        self.durdu(d, "Telefon bağlantısı koptu")
        self.assertLess(x - d.s.x, 0.20)

    def test_arkada_engel(self):
        d = self.yuruyen(yol=3.0)
        x = d.s.x - d.g["rear_m"] - 0.8
        d.duvarlar = [(x, -1, x, 1)]
        for _ in range(400):
            d.adim()
            if not d.m.acik:
                break
        self.durdu(d, "Arkada engel var")
        self.assertGreater(d.s.x - d.g["rear_m"] - x, 0.25)

    def test_ondeki_duvar_durdurmaz(self):
        """Asıl kullanım: araç duvara dayandı, asistan önde durdurdu; geri çıkma öndeki engeli arkadaki sanmaz."""
        d = self.kur()
        x = d.s.x + d.g["front_m"] + 0.15
        d.duvarlar = [(x, -1, x, 1)]
        d.sur(0.5, (0.3, 0.0))
        self.assertIn(d.p.pa.stage, ("brake", "stop"))
        d.sur(1.0, (0.0, 0.0))
        yol = d.m.iz.boy
        self.assertTrue(d.bas()["tamam"], d.m.engeller(d.k.saat.t))
        d.sur(3.0, None)
        self.assertTrue(d.m.acik, d.m.neden)
        self.assertLess(d.m.iz.boy, yol - 0.2)

    def test_yanda_engel(self):
        d = self.yuruyen()
        y = -(d.g["body_half_m"] + 0.03)
        d.duvarlar = [(-5, y, 5, y)]
        self.durdu(d, "Sağda engel çok yakın", 0.4)

    def test_izden_sapti(self):
        d = self.yuruyen(yol=3.0)
        d.h.dir_orta = math.radians(40)                          # direksiyon bağlantısı çıktı: komut dinlemiyor
        d.h.dir_kazanc = 0.0
        for _ in range(500):
            d.adim()
            if not d.m.acik:
                break
        self.durdu(d, "Araç yoldan saptı")
        self.assertLess(d.en_yakin(), 0.25)

    def test_arkada_zemin_yok(self):
        d = self.yuruyen()
        d.k.zones["R"].dusme = None
        self.durdu(d, "Arkada zemin yok", 0.3)

    def test_dusme_sensoru_sustu(self):
        d = self.yuruyen()
        d.k.zones["R"].dusme = "fault"
        self.durdu(d, "Düşme sensörü ölçmüyor", 0.3)

    def test_arka_park_sensoru_sustu(self):
        d = self.yuruyen()
        d.k.zones["R"].park[2] = "fault"
        self.durdu(d, "Arka park sensörü ölçmüyor", 0.3)

    def test_asistan_kapatildi(self):
        d = self.yuruyen()
        d.p.toggle("assist")
        self.durdu(d, "Sürüş asistanı kapalı")

    def test_park_modu_kapatildi(self):
        d = self.yuruyen()
        d.p.park = d.p._park_auto = False
        d.cfg["park"]["auto"] = d.p.cfg["park"]["auto"] = False
        self.durdu(d, "Park modu kapatıldı")

    def test_arac_kapatildi(self):
        d = self.yuruyen()
        d.p.set_power(False)
        self.durdu(d, "Araç kapalı", 0.1)

    def test_bakim_modu(self):
        d = self.yuruyen()
        d.p.toggle("service")
        self.durdu(d, "Bakım modu açık")

    def test_batarya_zayif(self):
        d = self.yuruyen()
        d.bat.update = lambda now: None
        d.bat.state = "low"
        self.durdu(d, "Batarya zayıf")

    def test_egim(self):
        d = self.yuruyen()
        d.eg = 0.0
        for _ in range(100):
            d.eg = min(math.radians(9), d.eg + math.radians(0.2))
            d.adim()
        self.durdu(d, "Zemin eğimli", 3.0)

    def test_arac_hizlandi(self):
        d = self.yuruyen()
        d.fizik_ = d.fizik

        def yokus_asagi(dt):
            d.v -= 0.06 if d.m.acik else 0.0
            d.fizik_(dt)
        d.fizik = yokus_asagi
        for _ in range(150):
            d.adim()
        self.durdu(d, "Araç hızlandı")

    def test_takildi(self):
        d = self.yuruyen()
        d.fizik_ = d.fizik

        def takili(dt):
            d.v = 0.0
            d.fizik_(dt)
            d.v = 0.0
        d.fizik = takili
        self.durdu(d, "Araç kıpırdamıyor", 5.0)

    def test_patinaj(self):
        d = self.yuruyen()
        d.patinaj = 2.5
        for _ in range(100):
            d.adim()
            if not d.m.acik:
                break
        d.patinaj = 0.0
        self.assertRegex(d.m.neden, "boşa döndü|hızlandı")
        self.assertLess(d.m.iz.boy, 0.1)                         # sayılan yol güvenilmez: iz de silindi
        self.durdu(d, "")

    def test_hareket_sensoru_sustu(self):
        d = self.yuruyen()
        d.esp.imu = False
        self.durdu(d, "İz silindi. Hareket sensörü ölçmüyor", 0.7)

    def test_teker_sayaci_sustu(self):
        d = self.yuruyen()
        d.esp.teker = False
        self.durdu(d, "İz silindi. Teker sayacı ölçmüyor")

    def test_yazilim_hatasi_surusu_durdurmaz(self):
        d = self.yuruyen()
        d.m._sur = None
        self.durdu(d, "yazılımı hata verdi")
        self.assertEqual(d.m.telemetri(), {})
        d.sur(0.2, (0.0, 0.0))
        d.sur(1.0, (1.0, 0.0))
        self.assertGreater(d.v, 0.3)

    def test_kaldigi_yerden_yeniden_basinca_surer(self):
        d = self.yuruyen(yol=3.0)
        d.birak()
        d.sur(1.0)
        kalan = d.m.iz.boy
        self.assertTrue(0.5 < kalan < 2.7, kalan)
        self.assertTrue(d.geri()["tamam"])
        self.assertTrue(d.m.tamam)
        self.assertLess(math.hypot(*d.yer[:2]), 0.12)

    def test_aninda_birakma_araci_oynatmaz(self):
        d = self.kur()
        x = d.s.x
        d.bas()
        d.sur(0.3, None)
        d.birak()
        d.sur(1.0)
        self.assertAlmostEqual(d.s.x, x, places=3)


class IzGecersiz(Taban):
    def silindi(self, d, neden):
        self.assertIn(neden, d.m.bozan)
        self.assertLess(d.m.iz.boy, 0.5)
        self.engel(d, "İz silindi. " + neden)

    def test_uzun_durus(self):
        d = self.kur(hizli=True)
        d.sur(100)
        self.assertEqual(d.m.engeller(d.k.saat.t), [])
        d.sur(25)
        self.silindi(d, "Araç uzun süre bekledi")

    def test_patinaj(self):
        d = self.kur()
        d.patinaj = 4.0
        d.sur(0.8, (0.7, 0.0))
        self.assertIn("boşa döndü", d.m.bozan)
        d.patinaj = 0.0
        self.assertLess(d.m.iz.boy, 0.5)

    def test_savrulma(self):
        d = self.kur()
        d.p.set_mode(index=1)                                    # hareket.py savrulmayı 1 m/sn üstünde arar
        d.sur(1.5, (0.9, 0.0))
        d.s.kayma_wz = 4.0
        d.sur(0.6, (0.9, 0.0))
        self.assertIn("kaydı", d.m.bozan)
        self.assertLess(d.m.iz.boy, 0.5)

    def test_elle_kaldirma(self):
        d = self.kur()
        for i in range(50):
            d.yan = math.radians(10 * i / 50)
            d.adim((0.0, 0.0))
        self.silindi(d, "Araç elle oynatıldı")

    def test_elle_cevirme(self):
        d = self.kur()
        d.s.kayma_wz = 0.5
        d.sur(0.5)
        d.s.kayma_wz = 0.0
        d.sur(0.5)
        self.silindi(d, "Araç elle oynatıldı")

    def test_elle_itme(self):
        d = self.kur()
        for _ in range(60):
            d.v = 0.3
            d.adim((0.0, 0.0))
        d.v = 0.0
        d.sur(1.0)
        self.silindi(d, "Araç gaz verilmeden hareket etti")

    def test_hareket_sensoru_kopar_ve_doner(self):
        d = self.kur()
        d.esp.imu = False
        d.sur(1.0)
        self.assertIn("Hareket sensörü ölçmüyor", d.m.bozan)
        d.esp.imu = True
        d.sur(1.0)
        self.silindi(d, "Hareket sensörü ölçmüyor")               # sensör döndü ama arada ne olduğu bilinmiyor

    def test_teker_sayaci_kopar(self):
        d = self.kur()
        d.esp.teker = False
        d.sur(0.1)
        d.esp.teker = True
        d.sur(0.5)
        self.silindi(d, "Teker sayacı ölçmüyor")

    def test_sayac_sicrar(self):
        d = self.kur()
        d.esp.hall.n += 40
        d.sur(0.1)
        self.silindi(d, "Teker sayacı sıçradı")

    def test_cevrim_takilir(self):
        d = self.kur()
        d.k.saat.t += 0.6
        d.adim((0.0, 0.0))
        self.assertLess(d.m.iz.boy, 0.1)

    def test_acilista_jiroskop_beklenir(self):
        d = Dunya()
        self.addCleanup(d.kapat)
        d.sur(4)
        d.ileri(duz, 1.0)
        self.engel(d, "Jiroskop ayarlanmadı")

    def test_surucu_izden_geri_giderse_iz_kisalir_cikarsa_silinir(self):
        d = self.kur(yol=3.0)
        b = d.m.iz.boy
        d.sur(4.0, (-1.0, 0.0))
        d.sur(2.0, (0.0, 0.0))
        self.assertLess(d.m.iz.boy, b - 0.4)
        self.assertGreater(d.m.iz.boy, 0.5)
        d.sur(6.0, (-1.0, 1.0))
        self.assertIn("izden çıkıldı", d.m.bozan)

    def test_sonraki_ileri_surus_yeni_iz_baslatir(self):
        d = self.kur()
        d.m._sil("Teker boşa döndü")
        d.ileri(duz, 1.0)
        self.assertEqual(d.m.engeller(d.k.saat.t), [])
        self.assertTrue(0.8 < d.m.iz.boy < 1.2)


class Acilmaz(Taban):
    def test_iz_yok(self):
        self.engel(self.kur(yol=0), "Önce biraz ileri sür")

    def test_arac_yururken(self):
        d = self.kur()
        d.sur(0.6, (1.0, 0.0))                               # kenar payı artınca Hız 1 yavaşladı (dusme.py): aynı hıza tam gazla varılır
        self.engel(d, "Araç hareket ediyor")

    def test_dusme_algilama_takili_degil(self):
        d = self.kur(degis=lambda c: c["opsiyon"].update(dusme=False))
        self.assertEqual(d.m.telemetri(), {})                    # özellik hiç görünmez
        self.assertIsNone(d.m.mesaj({"is": "bas"}, KIM))
        self.assertFalse(d.m.acik)

    def test_sensorler_ve_asistan(self):
        d = self.kur()
        for boz, duzelt, metin in (
                (lambda: d.k.zones["F"].__setattr__("dusme", "fault"), lambda: d.k.zones["F"].__setattr__("dusme", 0.07), "Düşme sensörü ölçmüyor"),
                (lambda: d.k.zones["R"].park.__setitem__(0, "absent"), lambda: d.k.zones["R"].park.__setitem__(0, None), "Arka park sensörü ölçmüyor"),
                (lambda: d.p.toggle("assist"), lambda: d.p.toggle("assist"), "Sürüş asistanı kapalı"),
                (lambda: d.p.set_lock(True), lambda: d.p.set_lock(False), "Araç kilitli")):
            with self.subTest(metin):
                boz()
                d.sur(0.4)
                self.engel(d, metin)
                duzelt()
                d.sur(0.6)
                self.assertEqual(d.m.engeller(d.k.saat.t), [])

    def test_arkada_engel(self):
        d = self.kur()
        x = d.s.x - d.g["rear_m"] - 0.3
        d.duvarlar = [(x, -1, x, 1)]
        d.sur(0.5)
        self.engel(d, "Arkada engel var")

    def test_olculmemis_ve_ilk_deneme(self):
        self.engel(self.kur(yol=0, degis=lambda c: c["olculdu"].clear()), "hızı ve freni ölçülmedi")
        self.engel(self.kur(yol=0, degis=lambda c: c["ilk_deneme"].update(acik=True)), "İlk deneme kipi açık")

    def test_motorun_en_dusuk_gazi(self):
        """Tam gazda 13 m/sn giden araçta kenar sınırı %2 gazın altına iner: Pilot bunu nötr sayar, araç geri yürüyemez."""
        d = self.kur(degis=lambda c: c["geometry"].update(v_full_mps=13.2))
        self.engel(d, "motorun en düşük gazından az")

    def test_baska_kip_acikken(self):
        d = self.kur()
        d.p.isaret = type("I", (), {"aktif": type("K", (), {"ad": "Takip"})(), "limit": lambda s, x: x, "komut_geldi": lambda s, k: None})()
        self.engel(d, "Önce şunu bitir: Takip")

    def test_ayar_siniri_yukseltemez(self):
        c = geri_iz.ayarla({"geri_iz": {"en_uzun_m": 50, "hiz_mps": 3, "tahmin_m": 1, "nabiz_s": 5, "sapma_m": 2, "engel_m": 0.01, "onay_s": 0.01}})
        self.assertEqual(c, geri_iz.VARSAYILAN)
        self.assertEqual(geri_iz.ayarla({"geri_iz": {"en_uzun_m": 2, "engel_m": 0.8}})["en_uzun_m"], 2)
        for kotu in ({"hız": 1}, {"hiz_mps": 0}, {"hiz_mps": True}, {"hiz_mps": float("nan")}):
            with self.assertRaises(ValueError):
                geri_iz.ayarla({"geri_iz": kotu})


class Dogruluk(Taban):
    """Ayrıntılı tablo: tools/gerial_olc.py. Burada yalnız gerileme yakalanır."""

    def test_iz_en_cok_4_metre(self):
        d = self.kur(yol=7.0)
        self.assertTrue(3.0 < d.m.iz.boy <= 4.06, d.m.iz.boy)

    def test_kusursuz_olcumde(self):
        for ad, f in (("düz", duz), ("S", s_viraj), ("L", dar_l(3.0))):
            with self.subTest(ad):
                d = self.kur(yol=3.0, sekil=f, hizli=True)
                d.geri()
                self.assertTrue(d.m.tamam, d.m.neden)
                self.assertLess(math.hypot(*d.yer[:2]), 0.08)

    def test_hatali_olcumde(self):
        for ad, f in (("düz", duz), ("S", s_viraj), ("L", dar_l(3.0))):
            for tohum in (1, 2, 3, 4):
                with self.subTest(ad, tohum=tohum):
                    d = self.kur(yol=3.0, sekil=f, hata=Hata(tohum), hizli=True)
                    d.geri()
                    self.assertTrue(d.m.tamam, d.m.neden)
                    self.assertLess(math.hypot(*d.yer[:2]), 0.20)

    def dar_gecit(self, yari, gaz):
        """Bugünkü ayarla (kenar payı 5 cm) iki yanı duvarlı L geçide girer, geri çıkar. Dönüş: (dünya, gövdenin duvara en yakın uzaklığı)."""
        d = Dunya(hizli=True)
        self.addCleanup(d.kapat)
        self.assertEqual(d.p.dusme.c["on_pay_m"], 0.05)
        d.sur(10)
        d.ileri(dar_l(3.0), 3.0, gaz=gaz)
        x, y, _ = d.yer
        d.duvarlar = [(-3, yari, x + yari, yari), (x + yari, yari, x + yari, y - 3), (-3, -yari, x - yari - 0.3, -yari), (x - yari - 0.3, -yari, x - yari - 0.3, y - 3)]
        en, g = [9.0], d.g

        def olc(d):
            if d.n % 40:
                return
            x, y, a = d.yer
            c, s = math.cos(a), math.sin(a)
            for x0, y0, x1, y1 in d.duvarlar:
                for i in range(61):
                    X, Y = x0 + (x1 - x0) * i / 60 - x, y0 + (y1 - y0) * i / 60 - y
                    f, r = X * c + Y * s, abs(X * s - Y * c)
                    en[0] = min(en[0], math.hypot(max(-g["rear_m"] - f, 0, f - g["front_m"]), max(r - g["body_half_m"], 0)))
        d.geri(her=olc)
        return d, en[0]

    def test_duvarli_dar_l(self):
        """1 m genişliğinde, iki yanı duvarlı L geçit: yan duvarlar çıkışı boş yere durdurmaz, geliş hızı ne olursa olsun."""
        for gaz in (0.45, 0.75, 1.0):
            with self.subTest(gaz=gaz):
                d, pay = self.dar_gecit(0.50, gaz)
                self.assertTrue(d.m.tamam, d.m.neden)
                self.assertLess(math.hypot(*d.yer[:2]), 0.08)
                self.assertGreater(pay, 0.2)

    def test_duvarli_90_cm_l_carpmadan_biter_ya_da_durur(self):
        """90 cm'de araç köşede duvarı yolunda görebilir: gelişteki birkaç santime göre çıkar ya da "Arkada engel var" deyip durur. Hiç değmez."""
        for gaz in (0.55, 0.75):
            with self.subTest(gaz=gaz):
                d, pay = self.dar_gecit(0.45, gaz)
                self.assertTrue(d.m.tamam or "Arkada engel var" in d.m.neden, d.m.neden)
                self.assertGreater(pay, 0.15)
                self.assertAlmostEqual(d.v, 0.0, delta=0.12)


if __name__ == "__main__":
    unittest.main()
