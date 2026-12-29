# -*- coding: utf-8 -*-
"""Koruma: dalgalı bağlantı, unutma, sıcaklık. Saat elle ilerler, kapatma komutu sahtedir, donanım gerekmez."""
import copy
import os
import random
import re
import unittest
from unittest import mock

import koruma
from koruma import IYI, KOTU, UYARI, ZAYIF, Baglanti, Isi, Koruma, Olcer, Unutma, ayar
from tests.ortak import BOLGE, Kurulum, Saat, zifyr
from tests.ortak import ayar as ortak_ayar

bm = zifyr()


def pilot(saat, kapat=None, **koruma_ayar):
    cfg = copy.deepcopy(bm.DEFAULTS)
    cfg["leds"]["user_file"] = "/yok/yok.json"
    cfg["lights"]["wake"] = False
    cfg["leds"]["transport"] = "esp32"                       # bölge kartsız: kilit nedenleri yalnız burada kurulanlar olsun
    cfg["olculdu"] = {ad: "deneme" for ad in bm.OLCUM}
    cfg["koruma"] = koruma_ayar
    hw = bm.Hardware(cfg, True)
    p = bm.Pilot(cfg, hw.drive, hw.lights, hw.sonar, hw.battery, bm.Turbine(cfg, enabled=False), hw.esp)
    p.armed_at = 0.0
    p.assist = False
    k = Koruma(p, cfg, sim=True, kapat=kapat or (lambda: True), saat=saat)
    return p, k


class BaglantiTesti(unittest.TestCase):
    def setUp(self):
        self.t = 100.0
        self.sinyal = None
        self.b = Baglanti(koruma.AYAR["baglanti"], lambda: self.sinyal)

    def sur(self, sn, gecikme=0.03, kaynak="ws", kim="tel1", komut=True, o=None):
        """Yoklama ve komut, gerçek aralıklarıyla (0,25 sn ve 0,05 sn). gecikme: sayı, None (yanıt yok) ya da işlev."""
        o = o or getattr(self, "o", None) or Olcer(kim)
        self.o, self.yolda, gecmis = o, getattr(self, "yolda", []), []
        for i in range(int(sn * 50)):
            self.t += 0.02
            g = gecikme(self.t) if callable(gecikme) else gecikme
            if i % 12 == 0:
                no = o.yokla(self.t)
                if g is not None:
                    self.yolda.append((self.t + g, no))
            for x in [x for x in self.yolda if x[0] <= self.t]:
                o.yanki(x[1], self.t)
                self.yolda.remove(x)
            if komut and kaynak == "ws" and i % 3 == 0:
                self.b.komut(self.t)
            self.b.tik(self.t, kaynak, o, o.kim, 0.55)
            gecmis.append((self.b.kademe, self.b.tavan))
        return gecmis

    def test_iyi_baglanti_sinirlamaz(self):
        self.assertEqual({(IYI, None)}, set(self.sur(20)))

    def test_once_uyarir_sonra_yavaslatir(self):
        self.sur(5)
        g = self.sur(8, 0.6)
        ilk_uyari = next(i for i, x in enumerate(g) if x[0] == UYARI)
        ilk_sinir = next(i for i, x in enumerate(g) if x[1] is not None)
        self.assertGreaterEqual(ilk_sinir - ilk_uyari, 0.4 * 50 - 1)
        self.assertEqual(g[-1][0], KOTU)
        self.assertAlmostEqual(g[-1][1], 0.15)
        tavan = [x[1] for x in g if x[1] is not None]
        self.assertTrue(all(0 <= a - b <= 0.6 * 0.02 + 1e-9 for a, b in zip(tavan, tavan[1:])), "tavan basamaksız inmeli")

    def test_geri_acilma_yavas_ve_kademeli(self):
        self.sur(8, 0.6)
        g = self.sur(30)
        self.assertEqual(g[-1], (IYI, None))
        self.assertGreater(sum(x[0] == KOTU for x in g), 3 * 50 - 2)
        self.assertGreater(sum(x[1] is not None for x in g), 6 * 50)

    def test_dalgali_baglanti_titremez(self):
        r = random.Random(4)
        self.sur(5)
        g = self.sur(60, lambda t: r.uniform(0.14, 0.27))     # eşiklerin tam çevresinde
        degisim = sum(a[0] != b[0] for a, b in zip(g, g[1:]))
        self.assertLessEqual(degisim, 6)

    def test_tek_takilma_hizi_kesmez(self):
        self.sur(5)
        g = self.sur(5, lambda t, s=self.t: 0.3 if t - s < 0.3 else 0.03)
        self.assertTrue(all(x[1] is None for x in g))

    def test_zayif_sinyal_yalniz_uyarir(self):
        self.sinyal = -85
        self.assertEqual(self.sur(20)[-1], (UYARI, None))

    def test_telefon_degisince_eski_ceza_tasinmaz(self):
        self.sur(8, 0.6)
        self.o, self.yolda = Olcer("tel2"), []
        self.assertEqual({(IYI, None)}, set(self.sur(5, kim="tel2")))

    def test_ayni_telefon_yeniden_baglaninca_ceza_silinmez(self):
        self.sur(8, 0.6)
        self.o, self.yolda = Olcer("tel1"), []
        self.assertEqual(self.sur(0.5)[-1][0], KOTU)

    def test_oyun_kolu_telefona_bagli_degil(self):
        self.sur(8, 0.6)
        self.assertEqual({None}, {x[1] for x in self.sur(5, None, kaynak="pad")})
        self.b.tik(self.t + 1, "pad", None, None)             # telefon hiç yok
        self.assertTrue(self.b.ozet()["kol"])

    def test_dururken_zayiflayan_baglantida_kalkis_sinirli(self):
        self.sur(8, 0.6, kaynak=None)
        self.assertAlmostEqual(self.sur(0.02, 0.6)[-1][1], 0.15)

    def test_yanki_vermeyen_ekran_komut_boslugundan_olculur(self):
        for i in range(400):
            self.t += 0.02
            if i % 20 == 0:                                  # 0,4 sn'de bir komut: kopma sınırının hemen altı
                self.b.komut(self.t)
            self.b.tik(self.t, "ws", None, None)
        self.assertEqual(self.b.kademe, KOTU)
        self.assertIsNone(self.b.ozet()["gecikme"])

    def test_bozuk_yanki_numarasi(self):
        o = Olcer()
        for x in (None, True, "1", 99, [1], {}, 1.0):
            o.yanki(x, 1.0)
        self.assertEqual(o.oku(1.0), (None, None))


class IsiTesti(unittest.TestCase):
    def kur(self, takili=True):
        self.t = 0.0
        self.i = Isi("motor", {"takili": takili, "kis": 80, "dur": 95, "ac": 75})

    def ver(self, sn, derece):
        g = []
        for _ in range(int(sn * 50)):
            self.t += 0.02
            self.i.tik(self.t, derece)
            g.append(self.i.carpan)
        return g

    def test_sensor_yoksa_olculmuyor(self):
        self.kur(False)
        self.assertEqual(set(self.ver(5, None)), {1.0})
        self.assertEqual(self.i.ozet(), {"durum": "yok", "c": None, "guc": 100})

    def test_yumusak_kisma_durma_ve_histerezis(self):
        self.kur()
        self.assertEqual(self.ver(5, 60)[-1], 1.0)
        g = self.ver(10, 87.5)
        self.assertAlmostEqual(g[-1], 0.5, 2)
        self.assertLessEqual(max(a - b for a, b in zip(g, g[1:])), 0.5 * 0.02 + 1e-9)
        self.assertEqual(self.ver(10, 97)[-1], 0.0)
        self.assertEqual(self.i.durum, "durdu")
        self.assertEqual(self.ver(20, 78)[-1], 0.0)            # kıs sınırının altı ama açılma sınırının üstü
        self.assertGreater(self.ver(20, 74)[-1], 0.99)

    def test_kopuk_sensor(self):
        self.kur()
        self.ver(5, 60)
        for bozuk in (None, 400.0, -120.0):
            self.ver(5, bozuk)
            self.assertEqual((self.i.durum, self.i.ozet()["c"]), ("kopuk", None))
            self.assertAlmostEqual(self.i.carpan, 0.3)
        self.ver(10, 60)
        self.assertEqual((self.i.durum, self.i.carpan), ("iyi", 1.0))

    def test_sicakken_kopan_sensor_gucu_acmaz(self):
        self.kur()
        self.ver(5, 99)
        self.assertEqual(max(self.ver(590, None)[250:]), 0.0)
        self.assertAlmostEqual(self.ver(30, None)[-1], 0.3)

    def test_hic_gelmeyen_sensor(self):
        self.kur()
        self.ver(5, None)
        self.assertEqual(self.i.durum, "kopuk")


class PilotTesti(unittest.TestCase):
    def setUp(self):
        self.saat = Saat()
        self.komut = []
        self.p, self.k = pilot(self.saat, lambda: self.komut.append("poweroff") or True)
        self.k.isi["motor"].c = {**self.k.isi["motor"].c, "takili": True}

    def test_sinir_yalniz_kisar(self):
        for bag in (None, 0.15, 0.9, 5.0):
            for c in (0.0, 0.4, 1.0):
                self.k.bag.tavan, self.k.isi["motor"].carpan = bag, c
                for lim in (0.0, 0.2, 0.55, 1.0):
                    self.assertLessEqual(self.k.sinir(lim), lim)

    def test_guncelleme_kilidi_ana_kurala_bagli(self):
        """Kilit Pilot.engel_nedeni'nden geçer: neden görünür ve kalkınca basılı gazla fırlamaz."""
        self.p.power.state = "on"
        self.gaz(0)
        self.assertGreater(self.gaz(1.0), 0.1)
        self.k.kilitler["x"] = "güncelleniyor"
        self.assertEqual((self.gaz(1.0), self.p.engel), (0.0, "güncelleniyor"))
        self.k.kilitler.clear()
        self.assertEqual(self.gaz(1.0), 0.0)
        self.gaz(0)
        self.assertGreater(self.gaz(1.0), 0.1)

    def test_soguyunca_basili_gazla_firlamaz(self):
        self.p.power.state = "on"
        self.gaz(0)
        self.k.sim_isi["motor"] = 99
        self.gaz(1.0)
        self.yuru(5, 0.02)
        self.assertEqual((self.gaz(1.0), self.p.telemetry()["cap"]), (0.0, "motor sıcak"))
        self.k.sim_isi["motor"] = 60
        self.yuru(20, 0.02)
        self.assertEqual(self.gaz(1.0), 0.0)
        self.gaz(0)
        self.assertGreater(self.gaz(1.0), 0.1)

    def test_akim_korumasiyla_birlikte_en_siki_sinir(self):
        self.p.power.state = "on"
        self.gaz(0)
        self.k.bag.tavan = 0.15
        for akim, beklenen in ((1.0, 0.15), (0.05, 0.05)):
            self.p.akim.tavan = akim
            self.assertAlmostEqual(self.gaz(1.0), min(beklenen, self.p._limit(False)))

    def test_olculmeyen_sicaklik_eksikler_listesinde(self):
        self.k.isi["motor"].durum = self.k.isi["esc"].durum = "yok"
        self.assertTrue(any("Motor ve motor sürücüsü sıcaklığı ölçülmüyor" in x for x in self.p.eksikler()))

    def test_guc_karti_yanit_vermiyorsa_pil_fisi_istenir(self):
        self.k.guc_karti = True
        for giris, istenir in ((None, True), (0x04, False)):
            self.p.battery.ina = mock.Mock(guc_giris=lambda g=giris: g)
            self.assertEqual(self.k.ozet()["unutma"]["pilFisi"], istenir)
        self.k.guc_karti = False
        self.assertTrue(self.k.ozet()["unutma"]["pilFisi"])

    def gaz(self, t):
        self.p.command("ws", t, 0, False)
        return self.p.out_t

    def test_isi_gazi_kisar_ama_freni_kismaz(self):
        self.p.power.state = "on"
        self.gaz(0)
        normal = self.gaz(1.0)
        self.assertGreater(normal, 0.1)
        self.p.v, self.p.esc_fwd = 2.0, True
        fren = self.gaz(-1.0)
        self.k.isi["motor"].carpan = 0.0
        self.assertEqual(self.gaz(-1.0), fren)
        self.assertEqual(self.gaz(1.0), 0.0)
        self.p.v, self.p.esc_fwd = 0.0, False
        geri = self.gaz(-1.0)
        self.assertEqual(geri, 0.0)

    def izle(self, sn, t=1.0, goz="on", akiyor=True):
        """20 ms'lik adımlarla sür: telefon komut yollar, kareler akar ya da akmaz."""
        for _ in range(round(sn / 0.02)):
            self.saat.t += 0.02
            if akiyor:
                self.kare = self.saat.t
            self.k.goruntu.bak(self.saat.t, "tel1", goz)
            self.k.tik()
            self.gaz(t)
        return self.p.out_t

    def donuk_kur(self):
        self.p.power.state, self.kare, self.k.sim_isi["motor"] = "on", None, 40
        self.k.kare_yasi = lambda kim, yon: self.kare
        self.gaz(0)
        self.assertGreater(self.izle(2.0), 0.1)

    def test_donan_goruntu_gazi_keser(self):
        self.donuk_kur()
        self.assertGreater(self.izle(0.4, akiyor=False), 0.1)
        self.assertEqual(self.izle(0.2, akiyor=False), 0.0)
        self.assertEqual((self.p.telemetry()["cap"], self.k.ozet()["goruntu"]), ("görüntü dondu", {"yon": "on", "donuk": True}))
        self.p.v, self.p.esc_fwd = 2.0, True
        self.assertLess(self.gaz(-1.0), 0.0)                 # fren serbest
        self.p.v, self.p.esc_fwd = 0.0, False
        self.assertEqual(self.izle(0.3), 0.0)                # tek tük kare yetmez
        self.assertEqual(self.izle(1.0), 0.0)                # görüntü geldi ama gaz basılı: araç fırlamaz
        self.assertFalse(self.k.goruntu.donuk)
        self.izle(0.1, 0.0)
        self.assertGreater(self.izle(0.1), 0.1)

    def test_fpv_kaputunun_goruntusu_donunca_da_gaz_kesilir(self):
        self.donuk_kur()
        self.k.goruntu.yon = None
        self.assertGreater(self.izle(2.0, goz="fpv"), 0.1)
        self.assertEqual(self.izle(0.7, goz="fpv", akiyor=False), 0.0)
        self.assertEqual(self.k.ozet()["goruntu"], {"yon": "fpv", "donuk": True})
        self.assertEqual(self.izle(1.0, goz="on"), 0.0)      # telefon ön kameraya döndü: gaz bırakılmadan araç yürümez
        self.izle(0.1, 0.0)
        self.assertGreater(self.izle(0.1), 0.1)

    def test_kamera_ekrani_disinda_goruntu_kurali_yok(self):
        self.donuk_kur()
        self.assertGreater(self.izle(2.0, goz=None, akiyor=False), 0.1)
        self.assertGreater(self.izle(2.0, goz=["on"], akiyor=False), 0.1)      # bozuk ileti kural başlatmaz, hata da vermez

    def test_hic_gelmeyen_ve_kamera_degistirince_donuk_kalan_goruntu(self):
        self.donuk_kur()
        self.kare = None
        self.k.goruntu.yon = None
        self.assertGreater(self.izle(1.2, akiyor=False), 0.1)      # yayın açılıyor
        self.assertEqual(self.izle(0.5, akiyor=False), 0.0)
        self.assertEqual(self.izle(1.0, goz="arka", akiyor=False), 0.0)      # öbür kameraya geçmek süre kazandırmaz

    def test_kameralar_kapaliyken_ve_ayar_kapaliyken_gaz_kesilmez(self):
        self.donuk_kur()
        self.p.gizlilik = mock.Mock(acik=True)
        self.assertGreater(self.izle(2.0, akiyor=False), 0.1)
        self.p.gizlilik.acik, self.k.goruntu.c = False, {**self.k.goruntu.c, "acik": False}
        self.assertGreater(self.izle(2.0, akiyor=False), 0.1)

    def test_goruntu_ayari_denetlenir(self):
        for kotu in ({"donuk_sn": 5}, {"acik": 1}, {"don_sn": 0}):
            with self.assertRaises(ValueError):
                ayar({"koruma": {"goruntu": kotu}})

    def test_kopma_durusu_degismedi(self):
        self.assertEqual(bm.WS_TIMEOUT, 0.5)

    # ---- unutma ----
    def yuru(self, sn, adim=0.5):
        for _ in range(int(sn / adim)):
            self.saat.t += adim
            self.k.tik()
            self.p.power.tick(self.saat.t) if hasattr(self.p.power, "tick") else None

    def test_unutulunca_uyarir_kapatir(self):
        self.p.power.state = "on"
        self.yuru(599)
        self.assertEqual(self.k.unutma.durum, "bekliyor")
        self.yuru(3)
        self.assertEqual(self.k.unutma.durum, "uyari")
        self.assertTrue(self.k.ozet()["unutma"]["pilFisi"])
        px = self.p.show.px
        self.k.unutma.uyari_at = self.saat.t
        self.assertTrue(any(sum(c) > 0 for c in self.k.isik([(0, 0, 0)] * len(px), px, self.saat.t)))
        self.assertEqual(self.komut, [])
        self.yuru(121)
        self.p.power.state = "off"                           # Pilot'un kendi Kapat sırası bitti
        self.yuru(2)
        self.assertEqual((self.k.unutma.durum, self.komut), ("kapandi", ["poweroff"]))

    def test_kapanma_var_olan_sirayi_kullanir(self):
        self.p.power.state = "on"
        with mock.patch.object(self.p, "set_power", wraps=self.p.set_power) as bas:
            self.yuru(600 + 121)
        bas.assert_called_once_with(False)
        self.assertNotIn(self.p.power.state, ("on", "boot"))
        self.assertLessEqual(len(self.komut), 1)

    def test_sarjda_unutma_calismaz(self):
        self.p.power.state = "on"
        self.p.charge = {"plugged": True, "state": "full"}
        self.yuru(4 * 3600, 2)
        self.assertEqual((self.k.unutma.durum, self.komut), ("bekliyor", []))
        self.p.charge = None                                 # fiş çekildi: saat baştan
        self.yuru(590)
        self.assertEqual(self.k.unutma.durum, "bekliyor")

    def test_uyari_sirasinda_sarja_takilirsa_vazgecer(self):
        self.p.power.state = "on"
        self.yuru(660)
        self.assertEqual(self.k.unutma.durum, "uyari")
        self.p.charge = {"plugged": True, "state": "charging"}
        self.yuru(600)
        self.assertEqual((self.k.unutma.durum, self.komut), ("bekliyor", []))

    def test_bakim_guncelleme_ve_suruste_calismaz(self):
        for ad in ("bakim", "guncelleme", "surus"):
            with self.subTest(ad):
                self.setUp()
                self.p.power.state = "on"
                if ad == "bakim":
                    self.p.service = True
                elif ad == "guncelleme":
                    self.k.kilitler["g"] = "güncelleniyor"
                else:
                    self.p.source, self.p.inp = "pad", {"t": 0.3, "s": 0.0, "boost": False}
                self.yuru(3600, 2)
                self.assertEqual((self.k.unutma.durum, self.komut), ("bekliyor", []))

    def test_erteleme(self):
        self.p.power.state = "on"
        self.yuru(660)
        self.assertTrue(self.k.unutma.ertele(self.saat.t))
        self.yuru(29 * 60)
        self.assertEqual(self.k.unutma.durum, "bekliyor")
        self.yuru(2 * 60)
        self.assertEqual(self.k.unutma.durum, "uyari")

    def test_kapatilamazsa_soyler(self):
        self.k.unutma.kapat = lambda: False
        self.p.power.state = "off"
        with mock.patch("koruma.log"):
            self.yuru(600 + 125)
        self.assertTrue(self.k.unutma.hata)
        self.assertEqual(self.k.unutma.durum, "bekliyor")

    def test_ayar_denetimi(self):
        for kotu in ({"isi": {"motor": {"dur": 120}}}, {"isi": {"motor": {"ac": 90}}}, {"unutma": {"kapat_sn": 1}}, {"olmayan": 1}):
            with self.assertRaises(ValueError):
                ayar({"koruma": kotu})

    def test_guc_kesme_komutu_acilir(self):
        """Pi kapanırken çağrılan betik: köprü yokken sessizce çıkar, çökmez."""
        with mock.patch("sys.argv", ["zifyr.py", "--config", "/yok/yok.json", "--guc-kes", "15"]), \
             mock.patch.object(bm, "tool_power_off", return_value=0) as kes, self.assertRaises(SystemExit) as c:
            bm.main()
        self.assertEqual((c.exception.code, kes.call_args[0][1]), (0, 15))

    def test_gercek_kapatma_yalniz_aracta(self):
        with mock.patch("koruma.subprocess.run") as calis:
            p, k = pilot(self.saat)
            k2 = Koruma(p, p.cfg, sim=True, saat=self.saat)
            self.assertIs(k2.unutma.kapat, koruma.sahte_kapat)
            k2.unutma.kapat()
            calis.assert_not_called()


class KartUyumu(unittest.TestCase):
    def test_surum_numaralari_firmware_ile_ayni(self):
        metin = open(os.path.join(BOLGE, "src", "protokol.h"), encoding="utf-8").read()
        fw = tuple(int(x) for x in re.search(r"FW_MAJOR = (\d+), FW_MINOR = (\d+), FW_PATCH = (\d+)", metin).groups())
        self.assertEqual(Kurulum().zones["F"].fw, fw)
        self.assertLessEqual(bm.KART_EN_AZ, fw)

    def test_kopru_paketi_eklenince_surum_artar(self):
        """Bilmediği paketi kart sessizce atar: savrulma düzeltmesi açık görünür ama çalışmaz. Bu yüzden her paketin geldiği sürüm yazılıdır ve o
        sürümden eski kart sürüş kilidine girer. Yeni paket eklersen protokol.h → FW_*, surum.json → kart_en_az ve buradaki tablo birlikte değişir."""
        ILK = {**dict.fromkeys(("CAN", "SURUS", "KAPAT", "KIM", "CAN_UP", "NAV", "NMEA", "GUC", "DURUM"), (0, 3, 0)), **dict.fromkeys(("SAVRULMA", "SAV_DURUM"), (0, 4, 0)), "KORUMA": (0, 5, 0)}
        metin = open(os.path.join(BOLGE, "src", "kopru.h"), encoding="utf-8").read()
        self.assertEqual(set(re.findall(r"^  KP_(\w+) = 0x", metin, re.M)), set(ILK))
        self.assertGreaterEqual(Kurulum().zones["F"].fw, max(ILK.values()))
        self.assertGreaterEqual(bm.KART_EN_AZ, max(ILK.values()))

    def test_paketi_bilmeyen_eski_kart_surusu_kilitler(self):
        k = Kurulum()
        k.zones["M"].fw = (0, 3, 0)
        k.ilerle(1.0)
        self.assertIn("orta kart uyumsuz", k.link.drive_lock())
        self.assertIn("U-035", {d["code"] for d in k.link.dtc_list()})

    def kopru(self):
        _, cfg = ortak_ayar()
        k = bm.EspBridge(cfg, clock=Saat(), thread=False)

        def al(tur, veri):
            k.buf += bm.kp_packet(tur, veri)
            k.feed(b"")
        return k, al

    def test_motor_ve_esc_sensoru(self):
        k, al = self.kopru()
        yarim = (13200).to_bytes(2, "little")                # 25 °C
        al(bm.KP_GUC, bytes(13))                             # bugünkü kart: sıcaklık alanı yok
        self.assertEqual((k.motor_isi("motor"), k.motor_isi("esc")), (None, None))
        al(bm.KP_GUC, bytes([16]) + bytes(12) + yarim + (26390).to_bytes(2, "little"))     # ESC sensörünün teli kopuk
        self.assertAlmostEqual(k.motor_isi("motor"), 25, 3)
        self.assertIsNone(k.motor_isi("esc"))
        self.assertIsNone(k.servo_volt())                    # eski kart yazılımı: servo alanı yok
        al(bm.KP_GUC, bytes([16]) + bytes(12) + yarim * 2 + (1600).to_bytes(2, "little"))
        self.assertAlmostEqual(k.servo_volt(), 0.004)       # 10 mΩ’da 0,4 A
        self.assertAlmostEqual(k.motor_isi("motor"), 25, 3)
        al(bm.KP_GUC, bytes([16]) + bytes(12) + yarim * 2 + (0x7FFF).to_bytes(2, "little"))
        self.assertIsNone(k.servo_volt())
        k.clock.t += 10                                      # kart sustu: bayat ölçüm sayılmaz
        self.assertIsNone(k.motor_isi("motor"))

    def test_kopru_surumu_uyusmazligi(self):
        k, al = self.kopru()
        al(bm.KP_DURUM, bytes([bm.KP_PROTO + 1]) + bytes(11))
        self.assertEqual(k.fault, "ANA KART yazılımı uyumsuz")
        al(bm.KP_DURUM, bytes([bm.KP_PROTO]) + bytes(11))
        self.assertIsNone(k.fault)

    def test_durum_eski_ve_yeni_kart(self):
        """DURUM'un sonuna eklenen alanlar: eski kart 15 bayt yollar, "ölçülmüyor" görünür; hiçbiri sürüşü kilitlemez."""
        k, al = self.kopru()
        al(bm.KP_DURUM, bytes([bm.KP_PROTO, 0, 4, 0, 2]) + bytes(10))
        self.assertEqual((k.direksiyon(), k.status[1]["i2c"], k.status[1]["kapanis_red"], k.kacak()), (None, None, False, False))
        al(bm.KP_DURUM, bytes([bm.KP_PROTO, 0, 5, 0, 2, 0, 0, 0, 0, 0, 0, 4 | 8, 0, 0, 0, bm.DD_SIKISTI, 0x34, 0x12, 99]))        # sonraki sürüm bir bayt daha ekler
        self.assertEqual((k.direksiyon(), k.status[1]["i2c"], k.status[1]["kapanis_red"], k.kacak()), (bm.DD_SIKISTI, 0x1234, True, True))
        k.clock.t += 2
        self.assertEqual((k.direksiyon(), k.kacak()), (None, False))

    def test_esikler_ham_adima_cevrilir(self):
        a = koruma.ayar({"koruma": {"guc_karti": True, "servo_akimi": {"takili": True}, "kacak": {"acik": True}}})
        p = koruma.kart_paketi(a, 0.0005)
        self.assertEqual((p[0], [int.from_bytes(p[i:i + 2], "little") for i in range(1, 15, 2)]), (5, [6800, 1000, 160, 300, 120, 5000, 4000]))
        self.assertEqual(koruma.kart_paketi(koruma.ayar({}), 0.0005)[0], 0, "ayar açılmadan kart hiçbir şeye bakmaz")
        a["guc_karti"] = False
        self.assertEqual(koruma.kart_paketi(a, 0.0005)[0], 1, "GÜÇ KARTI yoksa kesecek anahtar da yok")
        for ad, q in (("servo_akimi", {"sikisma_a": 9}), ("servo_akimi", {"yanit_a": 0.003}), ("servo_akimi", {"sikisma_sn": 0}), ("kacak", {"esik_hiz_a": 12}), ("kacak", {"esik_a": 19})):
            with self.assertRaises(ValueError, msg=q):
                koruma.ayar({"koruma": {ad: q}})

    def test_eski_kart_yazilimi_surusu_kilitler(self):
        k = Kurulum()
        for z in k.zones.values():
            z.fw = (0, 1, 9)
        k.ilerle(3)
        self.assertTrue(all(z["reject"] == "version" for z in k.link.z.values()))
        self.assertTrue(k.link.drive_lock())


if __name__ == "__main__":
    unittest.main()
