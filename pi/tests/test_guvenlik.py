# -*- coding: utf-8 -*-
"""Güvenlik yolları uçtan uca (benzetim): her kopma, her kilit ve ilk deneme kipi. Kart tarafındaki bekçi (Pi susması, USB
kopması, ESC açma) gerçek C++ çekirdeğiyle tests/test_kopru.py'dedir."""
import asyncio
import json
import os
import shutil
import tempfile
import types
import unittest

from tests.ortak import PI, Kurulum, ayar, zifyr

bm = zifyr()


class SahteIna:
    """ANA KART ölçümü: v None ise okuma hatası."""

    def __init__(self, v=11.4, temp=25.0, a=1.0):
        self.v, self.t, self.a = v, temp, a

    def volts(self):
        if self.v is None:
            raise OSError("yok")
        return self.v

    def amps(self):
        return self.a

    def cells(self):
        return None

    def batt_temp(self):
        return self.t


class Temel(unittest.TestCase):
    def kur(self, park=True, ina=None, degis=None):
        """Pilot + üç benzetilmiş kart, tek saatle. ina None: benzetilmiş pil."""
        self.k = k = Kurulum()
        k.link.charge_sense.sim = {"present": False}
        if degis:
            degis(k.cfg)
            k.link = bm.ZoneLink(k.cfg, k.show.lens, bus=k.bus, clock=k.saat, thread=False)
            k.link.charge_sense.sim = {"present": False}
        gercek = bm.time
        bm.time = types.SimpleNamespace(monotonic=lambda: k.saat.t, sleep=lambda s: None, strftime=gercek.strftime)
        self.addCleanup(lambda: setattr(bm, "time", gercek))
        for z in k.zones.values():
            z.park = [None if park else "absent"] * bm.PARK_CH
        self.bat = bm.Battery(ina, k.cfg, ina is None)
        self.p = bm.Pilot(k.cfg, bm.SimDrive(), k.link, bm.ParkArray(k.cfg, link=k.link), self.bat, bm.Turbine(k.cfg, enabled=False))
        self.komut = (0.0, 0.0)
        return self.p

    def yurut(self, sn, komut="ayni", kaynak="ws"):
        """50 Hz çevrim (Pilot._loop ile aynı sıra). komut None: kumanda susuyor."""
        if komut != "ayni":
            self.komut = komut
        for _ in range(int(round(sn / 0.02))):
            self.k.ilerle(0.02)
            if self.komut is not None:
                if abs(self.komut[0]) + abs(self.komut[1]) > 0.02 or self.p.source == kaynak:
                    self.p.command(kaynak, *self.komut, False)
                else:
                    self.p.bosta(kaynak)
            t = self.k.saat.t
            if self.p.source == "ws" and t - self.p.last_ws > bm.WS_TIMEOUT:
                self.p.release("tarayıcıdan komut gelmiyor")
            self.p.tick(0.02)
            self.bat.update(t)
            self.p.update_zones(t)
            self.p.apply()

    def hazir(self, **kw):
        p = self.kur(**kw)
        self.yurut(5.0, (0.0, 0.0))
        return p


class Kopma(Temel):
    def test_acilista_basili_gaz(self):
        p = self.kur()
        self.yurut(6.0, (1.0, 0.0))                          # kumanda ilk andan beri tam gaz
        self.assertEqual(p.out_t, 0.0)
        self.assertTrue(p.telemetry()["release"])
        self.yurut(0.1, (0.0, 0.0))
        self.yurut(0.1, (1.0, 0.0))
        self.assertGreater(p.out_t, 0.1)

    def test_kumanda_susarsa_ve_basili_donerse(self):
        p = self.hazir()
        self.yurut(0.5, (1.0, 0.0))
        self.assertGreater(p.out_t, 0.1)
        self.yurut(0.6, None)
        self.assertEqual((p.out_t, p.source), (0.0, None))
        self.yurut(1.0, (1.0, 0.0))                          # bağlantı döndü, parmak hâlâ gazda
        self.assertEqual(p.out_t, 0.0)
        self.yurut(0.1, (0.0, 0.0))
        self.yurut(0.1, (1.0, 0.0))
        self.assertGreater(p.out_t, 0.1)

    def test_kol_sessizligi(self):
        p = self.hazir()
        p.bosta("pad")
        self.yurut(0.2, (0.8, 0.0), "pad")
        self.assertGreater(p.out_t, 0.05)
        self.yurut(1.8, None)
        self.assertGreater(p.out_t, 0.05)
        self.yurut(0.4)
        self.assertEqual(p.out_t, 0.0)
        self.yurut(0.04, (0.8, 0.0), "pad")                  # kol yaşıyormuş: ilk olayda sürer
        self.assertGreater(p.out_t, 0.05)

    def test_bolge_kart_susarsa(self):
        p = self.hazir()
        for z in ("F", "M", "R"):
            with self.subTest(z):
                self.yurut(0.1, (0.0, 0.0))
                self.yurut(0.1, (1.0, 0.0))
                self.assertGreater(p.out_t, 0.1)
                zone = self.k.zones[z]
                self.k.bus.zones.remove(zone)                # CAN teli koptu ya da kart söndü
                self.yurut(1.2)
                self.assertEqual(p.out_t, 0.0)
                self.assertTrue(p.zone_hold)
                self.k.bus.zones.append(zone)
                self.yurut(5.0)
                self.assertEqual(p.out_t, 0.0)               # geri geldi ama gaz basılı: başlamaz

    def test_sarj_fisi(self):
        p = self.hazir()
        self.yurut(0.1, (1.0, 0.0))
        self.k.link.charge_sense.sim = {"present": True}
        self.yurut(0.1)
        self.assertEqual((p.out_t, p.engel), (0.0, "şarj kablosu takılı"))

    def test_surus_cevrimi_cokerse(self):
        p = self.hazir()
        p.out_t = 0.3
        yazilan = []
        p.drive = types.SimpleNamespace(neutral=lambda: yazilan.append("nötr"), set=lambda *a: None)

        async def patla():
            raise RuntimeError("deneme")
        p._loop = patla
        with self.assertRaises(RuntimeError):
            asyncio.run(p.loop())
        self.assertEqual(yazilan, ["nötr"])
        self.assertTrue(p.engel_nedeni(0.0))

    def test_donanim_acilmazsa_benzetime_gecmez(self):
        _, cfg = ayar()
        hw = bm.Hardware(cfg, False, ariza=True)
        p = bm.Pilot(cfg, hw.drive, hw.lights, hw.sonar, hw.battery, bm.Turbine(cfg, enabled=False), hw.esp, ariza="I2C yok")
        p.armed_at = 0.0
        p.command("ws", 0.0, 0.0, False)
        p.command("ws", 1.0, 1.0, False)
        p.tick(0.02)
        p.apply()
        d = p.telemetry()
        self.assertEqual((p.out_t, p.out_s, d["battery"]["v"], d["sonarOk"]), (0.0, 0.0, None, False))
        self.assertIn("I2C yok", d["block"])


class StopVeKapat(Temel):
    def test_ayri_kalir(self):
        p = self.hazir()
        p.set_lock(True)
        p.set_lock(True)                                     # yinelenen STOP kilidi açmaz
        self.assertEqual((p.locked, p.power.state), (True, "on"))
        p.set_power(True)
        self.assertTrue(p.locked)                            # Başlat kilidi açmaz
        p.set_lock(False)
        p.set_power(False)
        self.assertEqual((p.locked, p.power.state), (False, "shut"))   # Kapat kilitlemez
        p.set_power(False)
        self.assertEqual(p.power.state, "shut")              # yinelenen Kapat yeniden başlatmaz
        self.yurut(2.5, (0.0, 0.0))
        p.set_lock(True)
        self.assertEqual((p.locked, p.power.state), (True, "off"))
        p.set_lock(False)
        self.assertEqual(p.power.state, "off")               # kilidi açmak gücü açmaz

    def test_stop_gazi_keser_ve_frenler(self):
        p = self.hazir()
        p.set_mode(index=2)
        self.yurut(1.5, (1.0, 0.0))
        self.assertGreater(p.v, 1.0)
        p.set_lock(True)
        self.assertEqual(p.out_t, -0.5)
        self.yurut(2.0)
        self.assertEqual((p.out_t, round(p.v, 2)), (0.0, 0.0))
        p.set_lock(False)
        self.yurut(0.5)
        self.assertEqual(p.out_t, 0.0)                       # gaz hâlâ basılı

    def test_fren_olculmediyse_stop_yalniz_keser(self):
        p = self.hazir(degis=lambda c: c.update(olculdu={}))
        self.yurut(1.5, (1.0, 0.0))
        p.set_lock(True)
        self.assertEqual(p.out_t, 0.0)


class PilVeIsi(Temel):
    def test_dusuk_pil(self):
        ina = SahteIna(11.4)
        p = self.hazir(ina=ina)
        p.set_mode(index=2)
        p.assist = False
        self.yurut(0.2, (1.0, 0.0))
        self.assertAlmostEqual(p.out_t, 0.55, places=2)
        ina.v = 9.75                                         # 3,25 V/hücre
        self.yurut(5.0)
        self.assertAlmostEqual(p.out_t, 0.15, places=3)
        self.assertIn("P-011", {d["code"] for d in self.k.link.dtc_list()})
        self.yurut(12.0)
        self.assertEqual((p.out_t, p.engel), (0.0, "pil bitti, şarj et"))
        ina.v = 10.4                                         # yük kalkınca toparladı: yine açılmaz
        self.yurut(5.0)
        self.assertTrue(self.bat.stop)
        ina.v = 12.3
        self.yurut(5.0, (0.0, 0.0))
        self.yurut(0.1, (1.0, 0.0))
        self.assertGreater(p.out_t, 0.1)

    def test_dokuz_alti_volt_yukte(self):
        """Donanım kesmesi ≈ 7,5 V: yazılım 9,6 V'un altında 2 sn'de durur, kısa çöküş (kalkış) durdurmaz ve titretmez."""
        ina = SahteIna(11.1)
        p = self.hazir(ina=ina)
        self.yurut(0.2, (1.0, 0.0))
        ina.v = 8.8
        self.yurut(1.0)
        ina.v = 11.1
        self.yurut(4.0)
        self.assertFalse(self.bat.stop)
        self.assertGreater(p.out_t, 0.1)
        ina.v = 9.3
        self.yurut(8.0)
        self.assertEqual((self.bat.stop, p.out_t), (True, 0.0))
        _, cfg = ayar()
        self.assertGreaterEqual(cfg["dip_cell_v"] * cfg["battery_cells"], 9.6 - 1e-9)

    def test_asiri_akim(self):
        ina = SahteIna(11.4, a=8.0)
        p = self.hazir(ina=ina)
        p.set_mode(index=2)
        p.assist = False
        self.yurut(1.0, (1.0, 0.0))
        self.assertAlmostEqual(p.out_t, 0.55, places=2)
        ina.a = 45.0                                         # 50'nin altında: 30 sn ortalamayla yakalanır
        self.yurut(10.0)
        self.assertFalse(p.akim.kisik)
        self.yurut(12.0)
        self.assertTrue(p.akim.kisik)
        self.assertEqual((p.telemetry()["cap"], "P-021" in p.kodlar()), ("güç kartı akımı yüksek", True))
        ina.a, en_buyuk, once = 6.0, 0.0, p.out_t
        for _ in range(400):                                 # gaz basılı: yumuşak iner, 20 A altına inmeden açılmaz
            self.yurut(0.02)
            en_buyuk, once = max(en_buyuk, abs(p.out_t - once)), p.out_t
        self.assertAlmostEqual(p.out_t, 0.15, places=2)
        self.assertTrue(p.akim.kisik)
        self.yurut(30.0)
        self.assertFalse(p.akim.kisik)
        self.assertLess(en_buyuk, 0.01)
        self.assertAlmostEqual(p.out_t, 0.55, places=2)
        self.assertIsNone(p.telemetry()["cap"])

    def test_tepe_akim_ve_sikisma(self):
        k = bm.AkimKoruma(ayar()[1])
        t = 0.0

        def yurut(sn, a):
            nonlocal t
            for _ in range(int(sn / 0.05)):
                t += 0.05
                k.tick(t, a, 0.5)
        yurut(14.0, 55.0)
        self.assertFalse(k.kisik)
        yurut(1.5, 55.0)
        self.assertTrue(k.kisik)
        yurut(5.0, 55.0)
        self.assertEqual(k.tavan, 0.0)                       # kısık gazda da akım yüksek: sıfıra iner
        yurut(60.0, None)
        self.assertTrue(k.kisik)                             # ölçüm kesildi: kendiliğinden açılmaz

    def test_akim_kismasi_freni_zayiflatmaz(self):
        p = self.hazir()
        p.set_mode(index=2)
        p.assist = False
        self.yurut(2.0, (1.0, 0.0))
        p.akim.tavan, p.akim.kisik = 0.0, True
        p.command("ws", -1.0, 0.0, False)
        self.assertLessEqual(p.out_t, -0.4)

    def test_akim_olculmuyor(self):
        p = self.hazir(ina=SahteIna(None))
        self.assertTrue(any("Akım ölçülmüyor" in m for m in p.eksikler()))

    def test_cok_dusuk_pil_hemen(self):
        ina = SahteIna(8.4)
        self.hazir(ina=ina)
        self.assertTrue(self.bat.stop)

    def test_pil_olculmuyorsa_iyi_sayilmaz(self):
        ina = SahteIna(11.4)
        p = self.hazir(ina=ina)
        p.set_mode(index=2)
        self.assertEqual(self.bat.state, "ok")
        ina.v = None                                         # ölçüm sürüşte kesildi
        self.yurut(3.0, (1.0, 0.0))
        d = p.telemetry()
        self.assertEqual((d["battery"]["state"], d["battery"]["v"], d["cap"]), ("unknown", None, "pil ölçülmüyor"))
        self.assertLessEqual(p.out_t, 0.15)
        self.assertIn("U-011", {x["code"] for x in self.k.link.dtc_list()})
        self.assertTrue(any("Pil ölçülmüyor" in m for m in d["missing"]))

    def test_sicak_pil(self):
        ina = SahteIna(11.4, 59.0)
        p = self.hazir(ina=ina)
        self.yurut(0.2, (1.0, 0.0))
        self.assertGreater(p.out_t, 0.1)
        ina.t = 60.0
        self.yurut(0.1)
        self.assertEqual((p.out_t, p.engel), (0.0, "pil çok sıcak"))
        ina.t = 56.0
        self.yurut(0.1)
        self.assertEqual(p.engel, "pil çok sıcak")           # 55'in altına inene kadar
        ina.t = 54.0
        self.yurut(0.1, (0.0, 0.0))
        self.assertIsNone(p.engel)

    def test_sicak_kart_ve_sicak_pi(self):
        p = self.hazir()
        asil, bm.cpu_temp = bm.cpu_temp, lambda: 86.0
        self.addCleanup(lambda: setattr(bm, "cpu_temp", asil))
        p.set_mode(index=2)
        self.yurut(0.3, (1.0, 0.0))
        self.assertAlmostEqual(p.out_t, 0.15, places=3)
        self.k.zones["M"].temp = 80.0
        self.yurut(1.0)
        self.assertEqual(p.out_t, 0.0)
        self.assertIn("kart çok sıcak", p.engel)


class IlkDeneme(Temel):
    @staticmethod
    def ac(*kartlar):
        def f(c):
            c["ilk_deneme"].update(acik=True, kartlar=list(kartlar or ("F", "M", "R")))
            c["olculdu"] = {}
        return f

    def test_sensorsuz_normal_kipte_kilitli(self):
        """Sensör takılı değilken ölçüm iletisi yine gelir: timeout kilidi değil, 'ölçmüyor' kilidi işler. Asistanı kapatmak açmaz."""
        p = self.hazir(park=False)
        self.assertEqual(self.k.link.park_lost(), [])
        for asistan in (True, False):
            p.assist = asistan
            self.yurut(0.5, (0.0, 0.0))
            self.yurut(0.5, (1.0, 0.0))
            self.assertEqual((p.out_t, p.engel), (0.0, "park sensörleri ölçmüyor"))

    def test_bir_yon_korse_garaj(self):
        p = self.hazir()
        self.k.zones["F"].park = ["absent"] * 4
        p.set_mode(index=2)
        self.yurut(0.5, (0.0, 0.0))
        self.yurut(0.5, (1.0, 0.0))
        self.assertAlmostEqual(p.out_t, 0.15, places=3)
        self.assertEqual(p.asistan_durum, "yok")

    def test_uc_hazir_kart_sensorsuz(self):
        p = self.hazir(park=False, ina=SahteIna(None, None), degis=self.ac())
        p.set_mode(index=2)
        for boost in (False, True):
            p.inp["boost"] = boost
            self.yurut(0.5, (1.0, 0.0))
            self.assertAlmostEqual(p.out_t, 0.12, places=3)
        d = p.telemetry()
        self.assertEqual((d["firstRun"], d["assistState"], d["stage"], d["block"]), (True, "yok", "off", None))
        self.assertTrue(any("engeli görmez" in m for m in d["missing"]))
        self.assertIsNone(d["frontDist"])
        self.yurut(3.0, (0.0, 0.0))
        self.yurut(1.0, (-1.0, 0.0))
        self.assertAlmostEqual(p.out_t, -0.12, places=3)
        self.k.bus.zones.remove(self.k.zones["R"])           # araçta olan kart sustu: yine kilit
        self.yurut(1.3)
        self.assertEqual(p.out_t, 0.0)

    def test_tek_kart(self):
        p = self.kur(park=False, degis=self.ac("M"))
        self.k.bus.zones[:] = [self.k.zones["M"]]
        self.yurut(5.0, (0.0, 0.0))
        self.yurut(0.3, (1.0, 0.0))
        self.assertAlmostEqual(p.out_t, 0.12, places=3)
        self.assertFalse({"U-031", "U-033"} & {d["code"] for d in self.k.link.dtc_list()})
        self.assertIn("Ön ve arka kart takılı değil: o bölümün ışığı ve sensörü yok", p.telemetry()["missing"])
        self.k.bus.zones[:] = []
        self.yurut(1.3)
        self.assertEqual(p.out_t, 0.0)

    def test_tavan_ayarla_asilamaz(self):
        def f(c):
            self.ac()(c)
            c["ilk_deneme"]["ileri"] = 0.9
        p = self.hazir(park=False, degis=f)
        p.set_mode(index=2)
        self.yurut(0.5, (1.0, 0.0))
        self.assertAlmostEqual(p.out_t, 0.15, places=3)

    def test_kit(self):
        p = self.hazir(degis=lambda c: c.update(kit="gizlilik"))
        p.set_mode(index=2)
        self.yurut(0.5, (1.0, 0.0))
        self.assertAlmostEqual(p.out_t, 0.15, places=3)      # ön kapalı: kör
        self.assertEqual(p.asistan_durum, "yok")
        self.assertTrue(any("Gizlilik kiti" in m for m in p.eksikler()))
        p = self.hazir(degis=lambda c: c.update(kit="hiz"))
        p.set_mode(index=2)
        self.yurut(0.5, (1.0, 0.0))
        self.assertGreater(p.out_t, 0.3)                     # ön sensörler açık
        self.assertEqual(p.sonar.unknown("rear"), ["R1", "R2", "R3", "R4"])

    def test_kit_oto(self):
        """Ayar "oto": kit arka kartın pedlerinden okunur. Okuma yokken sensörler ölçer (paneli engel görmek güvenli taraf)."""
        p = self.hazir(degis=lambda c: c.update(kit="oto"))
        r = self.k.zones["R"]
        self.assertEqual((p.kit, p.kit_okunan, p.sonar.kapali), ("yok", None, ()))      # hazır kart: ped yok
        p.set_mode(index=2)
        self.yurut(0.5, (1.0, 0.0))
        self.assertGreater(p.out_t, 0.3)
        self.yurut(1.0, (0.0, 0.0))
        r.kit = "gizlilik"                                   # panel takıldı
        self.yurut(1.5, (0.0, 0.0))
        self.assertEqual((p.kit, p.telemetry()["kit"], p.telemetry()["kitOkunan"]), ("gizlilik", "gizlilik", "gizlilik"))
        self.assertEqual(p.sonar.unknown("front"), ["F1", "F2", "F3", "F4"])
        self.assertTrue(any("Gizlilik kiti" in m for m in p.eksikler()))
        self.yurut(0.5, (1.0, 0.0))
        self.assertAlmostEqual(p.out_t, 0.15, places=3)      # ön kapalı: kör, gaz tavanı düşük
        self.yurut(1.0, (0.0, 0.0))
        r.kit = "hiz"                                        # kit değişti: ön sensörler yeniden ölçer
        self.yurut(1.5, (0.0, 0.0))
        self.assertEqual((p.kit, p.sonar.unknown("front")), ("hiz", []))
        self.assertEqual(p.sonar.unknown("rear"), ["R1", "R2", "R3", "R4"])
        r.kit = "yok"
        self.yurut(1.5, (0.0, 0.0))
        self.assertEqual((p.kit, p.sonar.kapali, p.sonar.unknown("rear")), ("yok", (), []))
        self.assertFalse(p.kit_uyusmaz)

    def test_kit_oto_kart_susarsa(self):
        """Arka kart susarsa okunan kit düşer: ön sensörler "panel arkasında" sayılmaz, ölçmeye döner."""
        p = self.hazir(degis=lambda c: c.update(kit="oto"))
        self.k.zones["R"].kit = "gizlilik"
        self.yurut(1.5, (0.0, 0.0))
        self.assertEqual(p.kit, "gizlilik")
        self.k.bus.zones.remove(self.k.zones["R"])           # arka kart sustu
        self.yurut(2.0, (0.0, 0.0))
        self.assertEqual((p.kit, p.kit_okunan), ("yok", None))
        self.assertEqual(p.sonar.unknown("front"), [])
        self.assertEqual(len(p.sonar.unknown("rear")), 4)     # arka kart yok: veri yok

    def test_kit_elle_yazili_okunana_uymuyor(self):
        """Ayarda elle yazılan kit geçerlidir (anahtar takılmamış araçta pedler hep "yok" okur); araç başka kit görürse söyler."""
        p = self.hazir(degis=lambda c: c.update(kit="gizlilik"))
        self.k.zones["R"].kit = "yok"                         # anahtar yok ya da mıknatıs oturmadı
        self.yurut(1.5, (0.0, 0.0))
        self.assertEqual((p.kit, p.kit_okunan, p.kit_uyusmaz), ("gizlilik", "yok", False))
        self.assertEqual(p.sonar.unknown("front"), ["F1", "F2", "F3", "F4"])
        self.k.zones["R"].kit = "hiz"
        self.yurut(1.5, (0.0, 0.0))
        self.assertEqual((p.kit, p.kit_uyusmaz), ("gizlilik", True))
        self.assertTrue(any("ayardaki geçerli" in m for m in p.eksikler()))
        self.assertEqual(p.sonar.kapali, ("front", "rear"))


class Olcum(Temel):
    def test_olculmemisken_guvenli_taraf(self):
        _, cfg = ayar()
        cfg["olculdu"] = {}
        e = bm.etkin_ayar(cfg)
        self.assertGreaterEqual(e["geometry"]["v_full_mps"], 13.2)
        self.assertEqual((e["assist"]["esc_brake_mps2"], e["assist"]["coast_mps2"]), (5.0, 0.5))
        self.assertEqual(cfg["geometry"]["v_full_mps"], 8.0)              # asıl ayar değişmez
        p = self.hazir(degis=lambda c: c.update(olculdu={}))
        p.set_mode(index=2)
        for asistan in (True, False):                                    # asistanı kapatmak sınırı kaldırmaz
            p.assist = asistan
            self.yurut(0.5, (1.0, 0.0))
            self.assertLessEqual(p.out_t, 0.15)

    def dosya(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        return shutil.copy(os.path.join(PI, "tests", "veri", "config-eski.json"), os.path.join(d, "config.json"))   # bütün bölümler tek dosyada

    def test_config_yaz(self):
        yol = self.dosya()
        with open(yol, encoding="utf-8") as f:
            once = f.read()
        yedek = bm.config_yaz(yol, {"v_full_mps": 9.4, "steer_center_us": 1512, "ring_limit_us": 1650, "esc_brake_mps2": 6.1}, "2027-01-02")
        with open(yedek, encoding="utf-8") as f:
            self.assertEqual(f.read(), once)
        cfg = bm.load_config(yol)
        self.assertEqual((cfg["geometry"]["v_full_mps"], cfg["steer_center_us"], cfg["park_sensors"]["ring_limit_us"], cfg["assist"]["esc_brake_mps2"]),
                         (9.4, 1512, 1650, 6.1))
        self.assertEqual(cfg["olculdu"]["v_full_mps"], "2027-01-02")
        self.assertEqual(bm.olculmemis(cfg), ["coast_mps2", "duzelt_m"])
        with open(yol, encoding="utf-8") as f:
            yeni = f.read()
        self.assertEqual([k for k in json.loads(yeni)], [k for k in json.loads(once)])      # açıklamalar ve sıra korunur
        self.assertEqual(sum(a != b for a, b in zip(once.split("\n"), yeni.split("\n"))), 5)
        ikinci = bm.config_yaz(yol, {"coast_mps2": 0.9})
        self.assertNotEqual(ikinci, yedek)

    def test_config_yaz_reddeder(self):
        yol = self.dosya()
        with open(yol, encoding="utf-8") as f:
            once = f.read()
        for d in ({"v_full_mps": 80}, {"steer_center_us": 900}, {"bilinmeyen": 1}, {"coast_mps2": True}):
            with self.assertRaises(ValueError):
                bm.config_yaz(yol, d)
        with open(yol, encoding="utf-8") as f:
            self.assertEqual(f.read(), once)
        self.assertEqual(len(os.listdir(os.path.dirname(yol))), 1)

    def test_config_yaz_eksik_anahtar(self):
        yol = self.dosya()
        with open(yol, "w", encoding="utf-8") as f:
            f.write('{\n  "drive": "car"\n}\n')
        bm.config_yaz(yol, {"v_full_mps": 9.0, "steer_center_us": 1490})
        cfg = bm.load_config(yol)
        self.assertEqual((cfg["geometry"]["v_full_mps"], cfg["steer_center_us"], cfg["geometry"]["wheelbase_m"]), (9.0, 1490, 0.329))

    def surus(self, tur, profil, kaynak="wheel"):
        """profil: [(sn, out, ivme)]; hız elle yürütülür."""
        cikan = []
        o = bm.SurusOlcer(tur, lambda ad, v: cikan.append((ad, v)))
        p, t = types.SimpleNamespace(v=0.0, out_t=0.0, esc_fwd=True, speed_src=kaynak), 0.0
        for _ in range(3):
            p.v = 0.0
            for sn, out, a in profil:
                for _ in range(int(sn / 0.02)):
                    t += 0.02
                    p.v, p.out_t = max(0.0, p.v + a * 0.02), out
                    o.tick(t, p)
        return cikan

    def test_surus_olcumleri(self):
        # Tam gaz 12 m/sn, ölü bölge 0,04: hız ÷ gaz 0,12'de 8,3 der; iki gazlı uydurma gerçeği bulur
        def hiz(o):
            v = 12 * (o - 0.04) / 0.96
            return [(1.0, o, v), (2.0, o, 0.0), (2.0, 0.0, -1.0)]
        self.assertEqual(self.surus("hiz", hiz(0.12)), [])                    # tek gazla yazmaz
        (ad, v), = self.surus("hiz", hiz(0.12) + hiz(0.07))
        self.assertEqual(ad, "v_full_mps")
        self.assertAlmostEqual(v, 12.0, delta=0.6)
        (ad, v), = self.surus("yavaslama", [(1.0, 0.12, 1.4), (3.0, 0.0, -0.8), (1, 0, 0)])
        self.assertEqual(ad, "coast_mps2")
        self.assertAlmostEqual(v, 0.8, delta=0.05)
        (ad, v), = self.surus("fren", [(1.0, 0.15, 1.5), (1.0, -0.45, -2.7), (1, 0, 0)])
        self.assertEqual(ad, "esc_brake_mps2")
        self.assertAlmostEqual(v, 6.0, delta=0.4)
        self.assertEqual(self.surus("hiz", [(1.0, 0.12, 1.2), (2.0, 0.12, 0.0)], "model"), [])      # tahminle ölçülmez

    def test_mesafe_duzeltmesi_ve_cinlama(self):
        def f(c):
            c["park_sensors"].update(duzelt_m=0.035, ring_limit_us=1650)
        p = self.hazir(degis=f)
        gonderilen = []
        gonder = self.k.bus.send
        self.k.bus.send = lambda cid, d: (gonderilen.append((cid, bytes(d))), gonder(cid, d))[1]
        self.k.zones["F"].park[1] = 0.80
        self.k.zones["F"].park[2] = 0.04
        self.yurut(11.0, (0.0, 0.0))
        self.assertAlmostEqual(p.sonar.units["F2"]["d"], 0.765, places=3)
        self.assertAlmostEqual(p.sonar.units["F3"]["d"], bm.PARK_NEAR_M, places=3)      # hiçbir zaman eksiye inmez
        self.assertIn((bm.ID_PARAM_SET | 1, bytes([6, 0, 165, 0])), gonderilen)

    def test_ayar_denetimi(self):
        for kotu in ({"kit": "roket"}, {"esc_ac": "x"}, {"ilk_deneme": {"kartlar": ["F"]}}, {"olculdu": {"hiz": 1}}, {"akim_koruma": {"birak_a": 40}}):
            yol = self.dosya()
            with open(yol, "w", encoding="utf-8") as f:
                json.dump(kotu, f)
            with self.assertRaises(ValueError):
                bm.load_config(yol)
        cfg = bm.load_config(os.path.join(PI, "config.json"))
        self.assertEqual((cfg["ilk_deneme"]["acik"], cfg["can"]["offline_locks_drive"], cfg["park_sensors"]["timeout_locks_drive"]), (False, True, True))
        self.assertEqual(cfg["leds"]["transport"], "can")


class AtolyeKoprusu(unittest.TestCase):
    def test_kart_acmazsa_neden_yazilir(self):
        """BridgeTool eskiden olmayan bir işlevi çağırıp çöküyordu."""
        _, cfg = ayar()

        class B(bm.EspBridge):
            def __init__(self, cfg):
                super().__init__(cfg, thread=False)
                self.status = (self.clock(), {"drive": 0, "esc": 0, "tca": None})

            def wait_ready(self, t):
                return True
        asil, saat = bm.EspBridge, [0.0]
        gercek = bm.time
        bm.EspBridge = B
        bm.time = types.SimpleNamespace(monotonic=lambda: saat[0], sleep=lambda s: (saat.__setitem__(0, saat[0] + 0.5), gercek.sleep(0.001)))
        try:
            with self.assertRaises(SystemExit) as e:
                bm.BridgeTool(cfg)
        finally:
            bm.EspBridge, bm.time = asil, gercek
        self.assertIn("sürüş çıkışını açmadı", str(e.exception))


if __name__ == "__main__":
    unittest.main()
