# -*- coding: utf-8 -*-
"""Açılış kontrolü, kullanım sayacı, bakım takibi, ayarlar, bakım modu ve yetki (bakim.md)."""
import asyncio
import contextlib
import io
import json
import logging
import shutil
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

from tests.ortak import PI, Kurulum, ayar, zifyr

bm = zifyr()
if PI not in sys.path:
    sys.path.insert(0, PI)
from ayar import AyarHatasi  # noqa: E402
from bakim import Bakim, Hata  # noqa: E402
from kalici import Kalici  # noqa: E402
from kullanim import SAAT_MIN, Kullanim, Saat  # noqa: E402

AN = SAAT_MIN + 86400 * 30
logging.getLogger("zifyr").setLevel(logging.CRITICAL)


class Klasor(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="zifyr-test-"))
        self.addCleanup(shutil.rmtree, self.d, True)



class BenzetimKlasoru(Klasor):
    def test_iki_arac_ayri_sayar(self):
        from unittest import mock
        yer = []
        for ad in ("a", "b"):
            with mock.patch.dict("os.environ", {"ZIFYR_VERI": str(self.d / ad)}):
                yer.append(Path(Bakim(ayar()[1], True).kullanim.kayit.dizin))
        self.assertEqual(yer, [self.d / "a", self.d / "b"])

    def test_gercek_arac_etkilenmez(self):
        from unittest import mock
        with mock.patch.dict("os.environ", {"ZIFYR_VERI": str(self.d / "a")}):
            self.assertNotIn(str(self.d), str(Bakim(ayar()[1], False).kullanim.kayit.dizin))


class KaliciKayit(Klasor):
    def yaz(self, *veriler):
        for v in veriler:
            k = Kalici(self.d, "x")
            k.yaz(v)
            self.assertTrue(k.kapat())
        return k

    def test_yeni_ve_tamam(self):
        self.assertEqual(Kalici(self.d, "x").durum, "yeni")
        self.yaz({"n": 1}, {"n": 2}, {"n": 3})
        k = Kalici(self.d, "x")
        self.assertEqual((k.veri, k.durum, k.sira), ({"n": 3}, "tamam", 3))

    def test_yarim_yazilan_yuva_oncekine_doner(self):
        self.yaz({"n": 1}, {"n": 2})
        son = self.d / "x.a.json"                                        # sıra 2 → a yuvası
        ham = son.read_bytes()
        for boy in range(0, len(ham) - 2):                               # her bayt sınırında kesik dosya
            son.write_bytes(ham[:boy])
            k = Kalici(self.d, "x")
            self.assertEqual((k.veri, k.durum), ({"n": 1}, "yedekten"), boy)
        self.assertTrue((self.d / "x.a.bozuk").exists())

    def test_tek_bit_bozulsa_ozet_yakalar(self):
        self.yaz({"n": 1}, {"n": 2})
        p = self.d / "x.a.json"
        p.write_bytes(p.read_bytes().replace(b'{"n":2}', b'{"n":9}'))
        self.assertEqual(Kalici(self.d, "x").veri, {"n": 1})

    def test_ikisi_de_bozuk(self):
        self.yaz({"n": 1}, {"n": 2})
        for y in "ab":
            (self.d / f"x.{y}.json").write_bytes(b"\x00\xff cop")
        k = Kalici(self.d, "x")
        self.assertEqual((k.veri, k.durum), (None, "bozuk"))
        self.assertTrue((self.d / "x.a.bozuk").exists())
        k.yaz({"n": 5})                                                  # sonra yine yazılabilir
        self.assertTrue(k.kapat())
        self.assertEqual(Kalici(self.d, "x").veri, {"n": 5})

    def test_artik_gecici_dosya_okunmaz(self):
        self.yaz({"n": 1})
        (self.d / "x.a.yeni").write_text('{"sira":99')
        self.assertEqual(Kalici(self.d, "x").veri, {"n": 1})

    def test_disk_dolu_hata_verir_eski_kayit_durur(self):
        self.yaz({"n": 1})
        k = Kalici(self.d, "x")

        def dolu(metin):
            raise OSError(28, "No space left on device")
        k._diske = dolu
        k.yaz({"n": 2})
        self.assertFalse(k.kapat())
        self.assertIsNotNone(k.hata)
        self.assertEqual(Kalici(self.d, "x").veri, {"n": 1})


class SahteArac:
    """Kullanim'in okuduğu alanlar."""

    def __init__(self, sensor=True):
        self.out_t = self.v = 0.0
        self.esc_fwd = True
        self.power = types.SimpleNamespace(state="on")
        self.esp = types.SimpleNamespace(d={"odo": 0.0}, fresh=True) if sensor else None
        self.battery = types.SimpleNamespace(a=1.0, mah=0.0)
        self.cfg = {"geometry": {"v_full_mps": 8.0}}


class Sayac(Klasor):
    def kur(self, sensor=True, boot="b1", saat=AN):
        k = Kullanim(self.d, 5000, Saat(lambda: saat), lambda: boot)
        return k, SahteArac(sensor)

    def sur(self, k, p, sn, v=2.0, t0=0.0, darbe=True):
        p.v, p.out_t = v, 0.3
        for i in range(int(sn * 10)):
            if p.esp and darbe:
                p.esp.d["odo"] += v / 10
            p.battery.mah += 0.5
            k.tik(p, t0 + i / 10)
        p.v = p.out_t = 0.0
        return t0 + sn

    def test_yol_saat_cevrim_kalici(self):
        k, p = self.kur()
        self.sur(k, p, 100)
        k.kapat()
        k2, _ = self.kur(boot="b2")
        o = k2.ozet()
        self.assertAlmostEqual(o["km"], 0.2, places=2)
        self.assertAlmostEqual(k2.ham()["saat"] * 3600, 100, delta=2)
        self.assertAlmostEqual(k2.ham()["cevrim"], 0.1, places=2)
        self.assertEqual(o["acilis"], 2)
        self.assertIsNone(o["yolKm"])                                    # bu açılışta sensörden daha veri gelmedi
        self.assertAlmostEqual(o["onceki"]["km"], 0.2, places=2)

    def test_sunucu_yeniden_baslarsa_acilis_artmaz(self):
        self.kur()[0].kapat()
        self.assertEqual(self.kur()[0].ozet()["acilis"], 1)

    def test_teker_sensoru_yoksa_km_uydurulmaz(self):
        k, p = self.kur(sensor=False)
        self.sur(k, p, 100)
        o = k.ozet()
        self.assertIsNone(o["km"])
        self.assertIsNone(o["yolKm"])
        self.assertEqual(o["teker"], "yok")
        self.assertIn("yol sayılmıyor", o["kmNot"])
        self.assertGreater(o["saat"], 0)
        self.assertEqual(k.d["yol_m"], 0)

    def test_gaz_var_darbe_yok_supheli(self):
        k, p = self.kur()
        self.sur(k, p, 20, darbe=False)
        self.assertEqual(k.teker(), "supheli")
        self.assertEqual(k.d["yol_m"], 0)

    def test_kart_yeniden_baslayinca_yol_sicramaz(self):
        k, p = self.kur()
        t = self.sur(k, p, 10)
        yol = k.d["yol_m"]
        for odo in (0.0, 5e6, float("nan"), 0.0):
            p.esp.d["odo"] = odo
            t += 0.1
            k.tik(p, t)
        self.assertEqual(k.d["yol_m"], yol)

    def test_sd_kart_yorulmaz(self):
        k, p = self.kur()
        n = []
        k.kayit.yaz = n.append
        self.sur(k, p, 600)
        self.assertLessEqual(len(n), 11)                                 # sürerken en çok dakikada bir

    def test_bozuk_alanli_kayit_reddedilir(self):
        k, _ = self.kur()
        k.kapat()
        for v in (-1, "abc", True, None):
            x = Kalici(self.d, "kullanim")
            x.yaz({**k.d, "yol_m": v})
            x.kapat()
        self.assertEqual(self.kur()[0].d["yol_m"], 0)

    def test_saat_ayarsizsa_tarih_yok(self):
        k, _ = self.kur(saat=1000.0)
        self.assertIsNone(k.saat.simdi())
        k.saat.telefon(AN)
        self.assertAlmostEqual(k.saat.simdi(), AN, delta=1)


class SahteServo:
    """Servo kartı yerine: son darbe genişliklerini tutar."""

    def __init__(self):
        self.us = {}

    def pulse_us(self, ch, us):
        self.us[ch] = us


class Arac(Klasor):
    """Pilot + Bakim, üç benzetilmiş bölge kartıyla; kart saati elle ilerler."""

    def kur(self, opsiyon=True, park=None, **cfg):
        k = Kurulum(opsiyon)
        k.cfg.update(cfg)
        k.cfg["bakim"] = json.loads((Path(PI) / "config.json").read_text(encoding="utf-8"))["bakim"]
        b = Bakim(k.cfg, True, dizin=self.d, saat=Saat(lambda: AN))
        self.servo = SahteServo()
        p = bm.Pilot(k.cfg, bm.CarDrive(self.servo, k.cfg), k.link, bm.ParkArray(k.cfg, link=k.link, sim=True),
                     bm.Battery(None, k.cfg, True), bm.Turbine(k.cfg, enabled=False), bm.Esp32Link(k.cfg, sim=True))
        p.assist = False
        b.bagla(p, [("Ön kamera", None, "kapali")])
        self.addCleanup(b.kapat)
        self.adim(k, p, 1.0)
        p.armed_at = 0.0
        return k, p, b

    def adim(self, k, p, sn):
        k.ilerle(sn, her_adim=lambda t: p.update_zones(t))

    def us(self, p):
        return self.servo.us[p.cfg["pca_channels"]["steer"]]

    def gaz_us(self, p):
        return self.servo.us[p.cfg["pca_channels"]["esc"]]

    def kontrol(self, b, sn=60):
        b.acilis.tik(time.monotonic())
        b.acilis.tik(time.monotonic() + sn)                              # ilk saniyelerin bekleme payı geçti
        return {x["ad"]: x for x in b.acilis.liste}, b.acilis.sonuc


class BakimModu(Arac):
    def test_gaz_kapali_direksiyon_serbest(self):
        k, p, b = self.kur()
        p.command("ws", 0.0, 0.0, False)                                 # kumanda önce boş gazı gösterir
        p.command("ws", 1.0, 0.0, False)
        self.assertGreater(p.out_t, 0.1)
        p.command("ws", 0.0, 0.0, False)
        p.v = 0.0
        b.mod(True)
        for t in (1.0, -1.0):
            p.command("ws", t, 1.0, True)
            self.assertEqual(p.out_t, 0.0)
            self.assertEqual(self.gaz_us(p), p.cfg["esc_neutral_us"])
        self.assertGreater(self.us(p), 1700)

    def test_hareket_ederken_acilmaz(self):
        k, p, b = self.kur()
        p.v = 1.0
        with self.assertRaises(Hata):
            b.mod(True)
        self.assertFalse(p.service)

    def test_cikinca_basili_tetik_arabayi_firlatmaz(self):
        k, p, b = self.kur()
        b.mod(True)
        p.command("ws", 1.0, 0.0, True)
        b.mod(False)
        p.command("ws", 1.0, 0.0, True)
        self.assertEqual(p.out_t, 0.0)
        p.command("ws", 0.0, 0.0, False)
        p.command("ws", 1.0, 0.0, False)
        self.assertGreater(p.out_t, 0.1)

    def test_kilitler_moddan_bagimsiz(self):
        k, p, b = self.kur()
        k.link.charge_sense.sim = {"present": True}                      # şarj fişi takılı
        self.adim(k, p, 0.2)
        b.mod(True)
        b.mod(False)
        p.command("ws", 0.0, 0.0, False)
        p.command("ws", 1.0, 0.0, False)
        self.assertEqual(p.out_t, 0.0)
        self.assertTrue(p.zone_hold)

    def test_stop_ve_kapali_arac_modda_direksiyonu_da_tutar(self):
        k, p, b = self.kur()
        b.mod(True)
        p.toggle("lock")
        with self.assertRaises(Hata):
            b.sina("direksiyon", {})
        p.command("ws", 0.0, 1.0, False)
        self.assertEqual(p.out_s, 0.0)

    def test_sinama_yalniz_modda_ve_motorsuz(self):
        k, p, b = self.kur()
        for ne, d in (("direksiyon", {}), ("isik", {"bolge": "F"}), ("servo", {"servo": "airbrake"})):
            with self.assertRaises(Hata):
                b.sina(ne, d)
        b.mod(True)
        b.sina("direksiyon", {}, time.monotonic() - 0.1)
        p.command("ws", 1.0, 0.0, False)
        self.assertEqual(p.out_t, 0.0)
        self.assertNotEqual(p.out_s, 0.0)
        self.assertLess(abs(p.out_s), 0.5)                               # küçük açı
        b.tik(time.monotonic() + 60)
        self.assertIsNone(b.sinama)

    def test_isik_ve_servo_sinamasi(self):
        k, p, b = self.kur()
        b.mod(True)
        b.sina("isik", {"bolge": "F"})
        b.mod(False)                                                     # çıkış sınamayı da bitirir
        self.assertIsNone(b.sinama)
        b.mod(True)
        for d in ({"servo": "esc"}, {"servo": None}, {}):
            with self.assertRaises(Hata):
                b.sina("servo", d)
        with self.assertRaises(Hata):
            b.sina("motor", {})

    def test_takili_olmayan_servo_sinanmaz(self):
        k, p, b = self.kur(opsiyon=False)
        b.mod(True)
        with self.assertRaises(Hata):
            b.sina("servo", {"servo": "airbrake"})


class AyarTesti(Arac):
    def uygula(self, b, **d):
        d = {k.replace("__", "."): v for k, v in d.items()}
        return b.uygula(b.goster(d)["onay"])

    def test_modsuz_ayar_yok(self):
        k, p, b = self.kur()
        for f in (lambda: b.goster({"direksiyon.orta": 1510}), lambda: b.uygula("x"), b.ayar_geri, b.fabrika, lambda: b.yedek_goster(b.yedek())):
            with self.assertRaises(Hata):
                f()

    def test_goster_uygulamaz_uygula_isler_geri_alir(self):
        k, p, b = self.kur()
        b.mod(True)
        g = b.goster({"direksiyon.orta": 1520})
        self.assertEqual(k.cfg["steer_center_us"], 1500)
        self.assertEqual([(f["eski"], f["yeni"]) for f in g["fark"]], [(1500, 1520)])
        b.uygula(g["onay"])
        p.command("ws", 0.0, 0.0, False)
        self.assertEqual(self.us(p), 1520)
        with self.assertRaises(AyarHatasi):                              # aynı onay ikinci kez geçmez
            b.uygula(g["onay"])
        b.ayar_geri()
        self.assertEqual(k.cfg["steer_center_us"], 1500)

    def test_eskiyen_onay(self):
        k, p, b = self.kur()
        b.mod(True)
        g = b.goster({"direksiyon.orta": 1520})
        b.mod(False)
        b.mod(True)
        with self.assertRaises(AyarHatasi):                              # moddan çıkınca bekleyen fark düşer
            b.uygula(g["onay"])

    def test_aralik_disi_ve_guvenlik_ayarlari_reddedilir(self):
        k, p, b = self.kur()
        b.mod(True)
        onceki = json.dumps(k.cfg, sort_keys=True, default=str)
        for d in ({"direksiyon.orta": 1300}, {"direksiyon.sol": 500}, {"direksiyon.sag": 0}, {"teker.cevre": 1000}, {"park.F1": 30}, {"egim.pitch": 45},
                  {"direksiyon.orta": "1500"}, {"direksiyon.orta": True}, {"direksiyon.orta": float("nan")}, {"direksiyon.orta": None},
                  {"can.offline_locks_drive": 0}, {"park_sensors.timeout_locks_drive": 0}, {"modes": 1}, {"reverse_limit": 1}, {"assist.enabled": 0}, [], None):
            with self.assertRaises(AyarHatasi, msg=str(d)):
                b.goster(d)
        self.assertEqual(json.dumps(k.cfg, sort_keys=True, default=str), onceki)

    def test_park_duzeltmesi_guvenli_yone_sinirli(self):
        k, p, b = self.kur()
        a = next(x for x in b.ayar.liste if x["k"] == "park.F2")
        self.assertLessEqual(a["encok"], 2)                              # engeli en çok 2 cm uzak gösterebilir
        b.mod(True)
        self.uygula(b, park__F2=-3)
        self.assertAlmostEqual(k.cfg["park_sensors"]["duzelt_sensor_m"]["F2"], -0.03)

    def test_uclar_iki_yanda_ayri_ve_ters_servo(self):
        for ters in (False, True):
            with self.subTest(ters=ters):
                k, p, b = self.kur(steer_invert=ters)
                b.mod(True)
                self.uygula(b, direksiyon__sol=300, direksiyon__sag=200)
                y = -1 if ters else 1
                for s, us in ((-1.0, 1500 - y * 300), (1.0, 1500 + y * 200)):
                    p.drive.set(0.0, s)
                    self.assertAlmostEqual(self.us(p), us)
                b.sina("aday", {"yon": "sol", "degerler": {"direksiyon.orta": 1540, "direksiyon.sol": 250}})
                p.command("ws", 0.0, 0.0, False)
                self.assertAlmostEqual(self.us(p), 1540 - y * 250)       # kaydedilmemiş değer tekerde
                self.assertEqual(k.cfg["steer_center_us"], 1500)
                b.sina_dur()
                b.uygula(b.fabrika()["onay"])
                self.assertTrue(b.ayar.kayit.bosalt())                   # yazma arka planda: ikinci tur aynı klasörü okuyacak

    def test_yeniden_baslayinca_ayar_durur_bozuk_ayar_tabana_doner(self):
        k, p, b = self.kur()
        b.mod(True)
        self.uygula(b, direksiyon__orta=1530)
        self.assertTrue(b.ayar.kayit.bosalt())
        self.assertEqual(self.kur()[0].cfg["steer_center_us"], 1530)
        x = Kalici(self.d, "ayar")                                       # özeti doğru ama içi aralık dışı
        x.yaz({"degerler": {"direksiyon.orta": 2400, "park.F1": 1}, "gecmis": []})
        x.kapat()
        cfg = self.kur()[0].cfg
        self.assertEqual(cfg["steer_center_us"], 1500)
        self.assertAlmostEqual(cfg["park_sensors"]["duzelt_sensor_m"]["F1"], 0.01)
        for y in "ab":
            (self.d / f"ayar.{y}.json").write_text("{")
        k, p, b = self.kur()
        self.assertEqual(k.cfg["steer_center_us"], 1500)
        self.assertTrue(any("Ayarlar" in s for s in b.durum()["sorun"]))

    def test_yedek_ve_fabrika(self):
        k, p, b = self.kur()
        b.mod(True)
        self.uygula(b, direksiyon__orta=1530, park__F1=1)
        y = json.loads(json.dumps(b.yedek()))
        b.uygula(b.fabrika()["onay"])
        self.assertEqual(k.cfg["steer_center_us"], 1500)
        b.uygula(b.yedek_goster(y)["onay"])
        self.assertEqual(k.cfg["steer_center_us"], 1530)
        for kotu in (None, {}, {**y, "surum": 99}, {**y, "tur": "x"}, {**y, "ayar": {"direksiyon.orta": 9000}}, {**y, "ayar": {"reverse_limit": 1}}):
            with self.assertRaises((Hata, AyarHatasi)):
                b.yedek_goster(kotu)

    def test_egim_sifiri(self):
        k, p, b = self.kur()
        b.mod(True)
        b.uygula(b.egim_goster([(2.0, -1.0)] * 10)["onay"])
        self.assertEqual(k.cfg["nav"]["egim_sifir"], {"pitch": 2.0, "roll": -1.0})
        for o in ([None] * 12, [(0, 0), (3, 0)] * 6, [(25.0, 0.0)] * 12):
            with self.assertRaises(Hata):
                b.egim_goster(o)


class TakipTesti(Arac):
    def test_yapildi_gecmis_geri_al(self):
        k, p, b = self.kur()
        b.kullanim.d["yol_m"], b.kullanim.d["ilk_saat"] = 6000.0, AN - 86400
        b.kullanim.darbe = b.kullanim.veri_var = True
        is_ = lambda: next(i for i in b.takip.isler() if i["id"] == "teker")   # noqa: E731
        self.assertEqual(is_()["durum"], "geldi")
        self.assertEqual(b.takip.ozet()["ad"], "Teker somunları")
        no = b.takip.yapildi("teker")["no"]
        self.assertEqual(is_()["durum"], "tamam")
        self.assertIn("Teker somunları", b.takip.csv())
        b.takip.geri_al(no)
        self.assertEqual(is_()["durum"], "geldi")
        self.assertEqual(len(b.takip.gecmis), 1)                         # kayıt silinmez, işaretlenir
        for f in (lambda: b.takip.geri_al(no), lambda: b.takip.geri_al(99), lambda: b.takip.yapildi("yok"), lambda: b.takip.yapildi(["teker"])):
            with self.assertRaises(Hata):
                f()

    def test_km_olculmuyorsa_is_km_ile_gelmez(self):
        k, p, b = self.kur()
        b.kullanim.veri_var = False
        i = next(i for i in b.takip.isler() if i["id"] == "teker")
        self.assertIsNone(next(x for x in i["boyut"] if x["b"] == "km")["gecen"])

    def test_csv_formul_calistirmaz(self):
        k, p, b = self.kur()
        b.b["isler"][0]["ad"] = "=1+1"
        b.takip.yapildi(b.b["isler"][0]["id"])
        self.assertNotIn("\n=1", b.takip.csv().replace(";", "\n").replace(",", "\n"))

    def test_bozuk_gecmis_sunucuyu_durdurmaz(self):
        for y in "ab":
            (self.d / f"bakim.{y}.json").write_text('{"sira":1,"ozet":"x","veri":{"gecmis":[{}]}}')
        k, p, b = self.kur()
        self.assertEqual(b.takip.gecmis, [])
        self.assertTrue(b.durum()["sorun"])


class AcilisKontrolu(Arac):
    def test_hazir_ve_olculmeyen_tamam_sayilmaz(self):
        k, p, b = self.kur()
        for i in range(5):
            b.kullanim.tik(p, i / 10)
        liste, son = self.kontrol(b)
        self.assertEqual(liste["Direksiyon"]["durum"], "olculmez")
        self.assertEqual(liste["Ön kamera"]["durum"], "olculmez")
        self.assertIn(son["durum"], ("hazir", "uyari"))

    def test_hicbir_ciktiyi_surmez(self):
        k, p, b = self.kur()
        once = dict(self.servo.us)
        self.servo.pulse_us = lambda *a: self.fail("açılış kontrolü çıkış sürdü")
        for i in range(50):
            b.acilis.tik(time.monotonic() + i / 10)
        self.assertEqual(self.servo.us, once)

    def test_kopuk_kart_engel_ve_ne_yapilacagi(self):
        k, p, b = self.kur()
        k.zones["R"].tick = lambda now: None
        self.adim(k, p, 2.0)
        liste, son = self.kontrol(b)
        self.assertEqual(son["durum"], "engel")
        self.assertIn("Arka", son["yazi"])
        self.assertTrue(son["ne"])

    def test_engel_yalniz_var_olan_kilitten(self):
        """Uyarılar sürüşü kapatmaz: teker sensörü olmayan araç gaz alır."""
        k, p, b = self.kur()
        p.esp = None
        for i in range(5):
            b.kullanim.tik(p, i / 10)
        liste, son = self.kontrol(b)
        self.assertEqual(liste["Teker sensörü"]["durum"], "uyari")
        self.assertNotIn("engel", [x["durum"] for x in liste.values()])
        p.command("ws", 0.0, 0.0, False)                                 # kumanda önce boş gazı gösterir
        p.command("ws", 1.0, 0.0, False)
        self.assertGreater(p.out_t, 0.1)

    def test_bakim_modu_engel(self):
        k, p, b = self.kur()
        b.mod(True)
        self.assertEqual(self.kontrol(b)[1]["durum"], "engel")


RET = (401, 403)                          # misafir.py kuruluysa oturumsuz istek daha kapıda 401 alır


class Oturum:
    def __init__(self, rol, gecerli=True):
        self.rol, self.ok = rol, gecerli


class Yetki(Klasor):
    """Gerçek HTTP. Rol denetimi küçük bir uygulamada sahte kapıyla, gerisi asıl sunucuyla (misafir.py varsa onun kapısıyla) sınanır."""

    def _kos(self, app, f):
        async def kos():
            from aiohttp.test_utils import TestClient, TestServer
            async with TestClient(TestServer(app)) as c:
                await f(c, app)
        with contextlib.redirect_stderr(io.StringIO()):
            asyncio.run(kos())

    def sunucu(self, f, yerel=True):
        args = types.SimpleNamespace(sim=True, no_camera=True, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x360", fps=30, flip=False,
                                     yetkisiz=yerel, port=8080)
        _, cfg = ayar()
        cfg["bakim"] = {**json.loads((Path(PI) / "config.json").read_text(encoding="utf-8"))["bakim"], "dizin": str(self.d)}
        cfg["yetki_dosya"] = str(self.d / "yetki.json")
        app = bm.build_app(args, cfg)
        app["bakim_yerel"] = yerel
        self._kos(app, f)

    def kapili(self, f, oturum):
        from aiohttp import web
        import bakim_web
        k = Kurulum()
        k.cfg["bakim"] = {"dizin": str(self.d), "isler": []}
        b = Bakim(k.cfg, True)
        b.bagla(bm.Pilot(k.cfg, bm.SimDrive(), k.link, bm.ParkArray(k.cfg, link=k.link, sim=True), bm.Battery(None, k.cfg, True),
                         bm.Turbine(k.cfg, enabled=False), None))

        @web.middleware
        async def ara(request, handler):
            request["oturum"] = oturum
            return await handler(request)
        app = web.Application(middlewares=[ara])
        app["kapi"], app["pilot"] = types.SimpleNamespace(y=types.SimpleNamespace(gecerli=lambda o: o.ok)), b.pilot
        bakim_web.kur(app, b, yerel=True)                                # yerel olsa bile kapı varken söz onun
        self._kos(app, f)

    async def kapali(self, c, app):
        self.assertIn((await c.get("/bakim", allow_redirects=False)).status, (*RET, 302))   # 302: giriş ekranına
        for yol in ("", "/kayit.csv", "/yedek.json"):
            self.assertIn((await c.get("/api/bakim" + yol)).status, RET, yol)
        yollar = [r.resource.canonical for r in app.router.routes() if r.method == "POST" and r.resource.canonical.startswith("/api/bakim/")]
        self.assertGreaterEqual(len(yollar), 11)
        for yol in yollar:
            self.assertIn((await c.post(yol, json={"on": True})).status, RET, yol)
        self.assertFalse(app["pilot"].service)

    async def acik(self, c, app):
        self.assertEqual((await c.get("/bakim")).status, 200)
        r = await c.post("/api/bakim/mod", json={"on": True}, headers={"Origin": str(c.make_url("/")).rstrip("/")})
        self.assertEqual((r.status, (await r.json())["mod"]), (200, True))
        self.assertTrue(app["pilot"].service)

    def test_varsayilan_ret(self):
        self.sunucu(self.kapali, yerel=False)

    def test_misafir_ve_oturumsuz_giremez(self):
        for o in (None, Oturum("misafir"), Oturum("sahip", False), Oturum("Sahip"), Oturum(None)):
            with self.subTest(o=o and (o.rol, o.ok)):
                self.kapili(self.kapali, o)

    def test_sahip_girer(self):
        self.kapili(self.acik, Oturum("sahip"))

    def test_yerel_gelistirme_girer(self):
        self.sunucu(self.acik)

    def test_websocket_servis_mesaji_ayni_yetkiden_gecer(self):
        import bakim_web
        for o, girer in ((None, False), (Oturum("misafir"), False), (Oturum("sahip"), True)):
            b = types.SimpleNamespace(acildi=[])
            b.mod = b.acildi.append

            class Istek(dict):
                app = {"kapi": types.SimpleNamespace(y=types.SimpleNamespace(gecerli=lambda x: x.ok)), "bakim": b}
            p = types.SimpleNamespace(service=False, notice=None)
            bakim_web.servis_mesaji(Istek(oturum=o), p)
            self.assertEqual((b.acildi, p.notice is None), ([True], True) if girer else ([], False))

    def test_baska_ad_ve_baska_kaynak(self):
        async def f(c, app):
            self.assertIn((await c.get("/api/bakim", headers={"Host": "kotu.example"})).status, RET)
            g = {"on": True}
            self.assertEqual((await c.post("/api/bakim/mod", json=g, headers={"Origin": "http://kotu.example"})).status, 403)
            kaynak = {"Origin": str(c.make_url("/")).rstrip("/")}
            for veri, tur, kod in ((json.dumps(g), "text/plain", 403), ("{", "application/json", 400), ("[" * 30000, "application/json", 400),
                                   (json.dumps({"x": "a" * 40000}), "application/json", 413)):
                self.assertEqual((await c.post("/api/bakim/mod", data=veri, headers={**kaynak, "Content-Type": tur})).status, kod)
            self.assertFalse(app["pilot"].service)
        self.sunucu(f)

    def test_donanim_acilamayinca_bakim_acilmaz(self):
        """Araçta donanım açılamazsa araç kilitli kalır: bakım yetkisi açılmaz, sayaç durur, kontrol bunu engel olarak söyler."""
        args = types.SimpleNamespace(sim=False, no_camera=True, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x360", fps=30, flip=False)
        _, cfg = ayar()
        cfg["bakim"] = {"dizin": str(self.d), "isler": []}
        asil = bm.Hardware

        def bozuk(cfg, sim, ariza=False):
            if not sim and not ariza:
                raise OSError("I2C yok")
            return asil(cfg, sim, ariza)
        bm.Hardware = bozuk
        self.addCleanup(setattr, bm, "Hardware", asil)
        app = bm.build_app(args, cfg)
        self.assertFalse(app["bakim_yerel"])
        self.assertFalse(app["bakim"].kullanim.say)
        app["bakim"].acilis.tik(0.0)
        self.assertEqual({x["ad"]: x["durum"] for x in app["bakim"].acilis.liste}["Donanım"], "engel")

        async def kapat():                                   # aç, kapat. Kapanmayan uygulamanın olay aboneliği sonraki testlerin çarpmasını diske yazar ve sürüşü kilitler
            from aiohttp.test_utils import TestServer
            async with TestServer(app):
                pass
        asyncio.run(kapat())


if __name__ == "__main__":
    unittest.main()
