# -*- coding: utf-8 -*-
"""Araç profilleri ve özellik listesi (beyin.md, araclar/README.md): öncelik, eski ayar, denetim, "takılı değil" ile "arızalı" farkı.
Hepsi benzetimdir. Çalıştır:  python3 -m unittest tests.test_arac_profili"""
import argparse
import contextlib
import copy
import io
import json
import logging
import os
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from tests.ortak import PI, Saat, zifyr

bm = zifyr()
if PI not in sys.path:
    sys.path.insert(0, PI)
import arac  # noqa: E402
import ozellik  # noqa: E402

VERI = Path(PI) / "tests" / "veri"
ORNEKLER = ("ornek-kamera", "ornek-goz")


def oku(yol):
    return json.loads(Path(yol).read_text(encoding="utf-8"))


class Klasor(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="zifyr-test-"))
        self.addCleanup(shutil.rmtree, self.d, True)
        shutil.copytree(Path(PI) / "araclar", self.d / "araclar")
        self.cfg_yol = self.d / "config.json"
        shutil.copy(Path(PI) / "config.json", self.cfg_yol)

    def config(self, **k):
        self.cfg_yol.write_text(json.dumps({**oku(self.cfg_yol), **k}), encoding="utf-8")

    def profil(self, ad, kaynak="ornek-kamera", **k):
        """Örnek profilden türeyen araç; k içindeki bölümler değişir, None silinir."""
        p = {**oku(self.d / "araclar" / f"{kaynak}.json"), **k}
        yol = self.d / "araclar" / f"{ad}.json"
        yol.write_text(json.dumps({a: v for a, v in p.items() if v is not None}, ensure_ascii=False), encoding="utf-8")
        return yol

    def yukle(self, ad=None):
        return bm.load_config(self.cfg_yol, ad)

    def ret(self, parca, ad=None):
        with self.assertRaises(ValueError) as e:
            self.yukle(ad)
        self.assertIn(parca, str(e.exception))


class Ayar(Klasor):
    def test_zifyr_onceki_ayarla_ayni(self):
        """Profil ayrılmadan önceki config.json'un birleşmiş hâli (tests/veri/ayar-beklenen.json) ile tek fark yeni anahtarlar."""
        beklenen = oku(VERI / "ayar-beklenen.json")
        shutil.copy(VERI / "config-eski.json", self.d / "eski.json")
        for yol in (Path(PI) / "config.json", self.d / "eski.json"):
            with self.subTest(yol.name):
                c = json.loads(json.dumps(bm.load_config(yol)))
                self.assertEqual([c.pop("arac"), c.pop("kimlik")["ad"], c.pop("donanim")["kartlar"]], ["zifyr", "Zifyr", ["F", "M", "R"]])
                self.assertEqual(c.pop("yaris"), {"acik": True})
                self.assertEqual(c.pop("isik_cikis"), {})
                self.assertEqual(c.pop("kapisma"), {"radyo": False, "ir_alici": False})
                self.assertEqual(c["koruma"].pop("servo_akimi"), {"takili": False})
                self.assertEqual(set(c.pop("dusme")), {"yukseklik_m", "egim_deg", "on_aks_m", "arka_aks_m"})      # sensörün araçtaki yeri
                self.assertIs(c["opsiyon"].pop("yan_kamera"), False)
                self.assertIs(c["opsiyon"].pop("fpv_kaput"), False)
                self.assertEqual(c, beklenen)

    def test_profilsiz_eski_kurulum(self):
        """Eski sürümden güncellenen araçta araclar/ daha yoktur: yazılımdaki Zifyr değerleri kullanılır."""
        with mock.patch.object(arac, "klasorler", lambda config=None: [self.d / "yok"]):
            c = json.loads(json.dumps(bm.load_config(VERI / "config-eski.json")))
        for k in ("arac", "kimlik", "donanim"):
            c.pop(k)
        self.assertEqual(c.pop("yaris"), {"acik": True})
        self.assertEqual(c.pop("isik_cikis"), {})
        self.assertEqual(c.pop("kapisma"), {"radyo": False, "ir_alici": False})
        self.assertIs(c["opsiyon"].pop("yan_kamera"), False)
        self.assertIs(c["opsiyon"].pop("fpv_kaput"), False)
        self.assertEqual(c, oku(VERI / "ayar-beklenen.json"))

    def test_oncelik(self):
        z = self.d / "araclar" / "zifyr.json"
        z.write_text(z.read_text(encoding="utf-8").replace('"battery_mah": 5000', '"battery_mah": 4000'), encoding="utf-8")
        self.assertEqual(self.yukle()["battery_mah"], 4000)                  # profil, DEFAULTS'un üstünde
        self.config(battery_mah=3000, assist={"stop_m": 0.4})
        c = self.yukle()
        self.assertEqual((c["battery_mah"], c["assist"]["stop_m"], c["assist"]["firm_mps2"]), (3000, 0.4, 6.0))
        self.profil("genel", volume=0.1, modes=[{"name": "Tek", "limit": 0.1}])
        self.config(arac="genel", battery_mah=None, assist={})
        self.assertEqual(self.yukle()["volume"], 0.35)                       # kullanıcı ayarı profilden üstün

    def test_secim(self):
        self.assertEqual(self.yukle()["arac"], "zifyr")
        self.assertEqual(self.yukle("ornek-goz")["drive"], "yok")            # --arac config.json'u ezer
        self.config(arac="ornek-kamera")
        self.assertEqual(self.yukle()["kimlik"]["olcek"], "1:10")
        self.assertEqual(self.yukle("zifyr")["geometry"]["wheelbase_m"], 0.329)

    def test_zifyr_degeri_baska_araca_karismaz(self):
        c = self.yukle("ornek-kamera")
        self.assertEqual((c["sonars"], c["donanim"]["kartlar"], c["donanim"]["isik"], c["olculdu"]), ([], ["M"], [], {}))
        self.assertEqual(c["geometry"], {k: v for k, v in oku(Path(PI) / "araclar" / "ornek-kamera.json")["geometry"].items()})
        for bolum, deger in (("geometry", {"front_m": 0.455}), ("sonars", []), ("battery_mah", 5000), ("koruma", {"guc_karti": True})):
            with self.subTest(bolum):
                shutil.copy(Path(PI) / "config.json", self.cfg_yol)
                self.config(**{bolum: deger})
                self.ret("araca özel bölümler", "ornek-kamera")
        shutil.copy(VERI / "config-eski.json", self.cfg_yol)
        self.ret("araca özel bölümler", "ornek-goz")

    def test_kotu_ad(self):
        for ad in ("../config", "..", "a/b", "/etc/passwd", "Zifyr", "ç", "", "a" * 41, "-a", "a.json", "a\n", None, 5, ["zifyr"]):
            with self.subTest(ad):
                self.config(arac=ad)
                self.ret("Araç adı geçersiz")
        self.config(arac="zifyr")
        self.ret("Araç adı geçersiz", "../zifyr")
        self.ret("Araç profili yok: araclar/yok-boyle.json", "yok-boyle")

    def test_kotu_profil(self):
        don = oku(self.d / "araclar" / "ornek-kamera.json")["donanim"]
        geo = oku(self.d / "araclar" / "ornek-kamera.json")["geometry"]
        s = {"id": "F1", "zone": "M", "ch": 0, "f": 0.3, "r": 0.0, "a": 0.0}
        for parca, k in (
                ("bilinmeyen bölüm geometri", {"geometri": {}}), ("eksik kimlik", {"kimlik": None}), ("eksik geometry.rear_m", {"geometry": {**geo, "rear_m": None}}),
                ("wheelbase_m", {"geometry": {**geo, "wheelbase_m": 257}}), ("eksik konfor.cizgi.on.y", {"konfor": None}), ("eksik sonars", {"sonars": None}),
                ("M şart", {"donanim": {**don, "kartlar": []}}), ("M şart", {"donanim": {**don, "kartlar": ["F"]}}), ("F, M, R", {"donanim": {**don, "kartlar": ["X"]}}),
                ("true ya da false", {"donanim": {**don, "imu": "var"}}), ("yalnız kartlar", {"donanim": {**don, "lidar": True}}),
                ("serit üç kartlı", {"donanim": {**don, "isik": ["serit"]}}), ("eksik esp32.wheel_d_m", {"donanim": {**don, "teker_hizi": True}}),
                ("eksik battery_cells", {"donanim": {**don, "pil_olcumu": True}}), ("tank yalnız", {"drive": "tank"}), ("car, tank ya da yok", {"drive": "ucak"}),
                ("kartlar boş olmalı", {"drive": "yok"}), ("ESP32 kartından geçer", {"leds": {"transport": "esp32"}}),
                ("ESP32 kartından geçer", {"can": {"interface": "socketcan"}}), ("kapatılamaz", {"can": {"offline_locks_drive": False}}),
                ("takılı değil", {"sonars": [{**s, "zone": "F"}]}), ("iki kez", {"sonars": [s, {**s, "id": "F2"}]}), ("üç kartlı", {"opsiyon": {"yuzgec_servo": True}})):
            with self.subTest(parca, **k):
                self.profil("kotu", **k)
                self.ret(parca, "kotu")
        (self.d / "araclar" / "kotu.json").write_text('{\n  "drive": "car"\n  "x": 1\n}', encoding="utf-8")
        self.ret("3. satırda yazım hatası", "kotu")

    def test_kayitlar_ayri(self):
        self.assertEqual([arac.alt_klasor(self.yukle(a)) for a in ("zifyr", "ornek-kamera")], ["", "arac-ornek-kamera"])
        from bakim import Bakim
        c = self.yukle("ornek-kamera")
        c["bakim"]["dizin"] = str(self.d / "veri")
        b = Bakim(c, True)
        self.assertEqual(Path(b.kullanim.kayit.dizin if hasattr(b.kullanim.kayit, "dizin") else b.kullanim.kayit.yollar[0].parent).name, "arac-ornek-kamera")
        b.kapat()

    def test_kurulum_betigi_ses_okur(self):
        self.assertIs(arac.deger("opsiyon.ses", self.cfg_yol), False)
        self.config(opsiyon={"ses": True})
        self.assertIs(arac.deger("opsiyon.ses", self.cfg_yol), True)
        self.assertIsNone(arac.deger("opsiyon.ses", Path(PI) / "config.json", "ornek-goz"))


class Olculen(Klasor):
    def yaz(self, metin, ad=None):
        with contextlib.redirect_stdout(io.StringIO()) as o:
            self.kod = bm.tool_yaz(str(self.cfg_yol), metin, ad)
        return o.getvalue()

    def test_secili_aracin_dosyasina(self):
        once = {p.name: p.read_text(encoding="utf-8") for p in (self.d / "araclar").glob("*.json")}
        cfg_once = self.cfg_yol.read_text(encoding="utf-8")
        self.assertIn("ornek-kamera.json (yedek: ornek-kamera.json.yedek-", self.yaz("v_full_mps=6.5", "ornek-kamera"))
        self.assertIn("zifyr.json", self.yaz("esc_brake_mps2=6,1"))
        yedek = next((self.d / "araclar").glob("ornek-kamera.json.yedek-*"))
        self.assertEqual(yedek.read_text(encoding="utf-8"), once["ornek-kamera.json"])
        self.assertEqual(self.cfg_yol.read_text(encoding="utf-8"), cfg_once)
        self.assertEqual((self.d / "araclar" / "ornek-goz.json").read_text(encoding="utf-8"), once["ornek-goz.json"])
        z, o = self.yukle(), self.yukle("ornek-kamera")
        self.assertEqual((z["geometry"]["v_full_mps"], z["assist"]["esc_brake_mps2"], list(z["olculdu"])), (8.0, 6.1, ["esc_brake_mps2"]))
        self.assertEqual((o["geometry"]["v_full_mps"], list(o["olculdu"])), (6.5, ["v_full_mps"]))
        self.assertEqual(arac.liste(self.cfg_yol), ["mn-78", "ornek-beyin", "ornek-goz", "ornek-kamera", "ornek-serit", "zifyr"])      # yedekler araç sayılmaz

    def test_duzen_korunur(self):
        yol = self.d / "araclar" / "zifyr.json"
        once = yol.read_text(encoding="utf-8")
        bm.config_yaz(yol, {"v_full_mps": 9.4, "steer_center_us": 1512, "ring_limit_us": 1650, "esc_brake_mps2": 6.1}, "2027-01-02")
        yeni = yol.read_text(encoding="utf-8")
        self.assertEqual(list(json.loads(yeni)), list(json.loads(once)))
        self.assertEqual(sum(a != b for a, b in zip(once.split("\n"), yeni.split("\n"))), 5)

    def test_eski_duzende_config_json(self):
        shutil.copy(VERI / "config-eski.json", self.cfg_yol)
        self.assertIn("→ config.json (yedek", self.yaz("v_full_mps=9"))
        self.assertEqual(self.yukle()["geometry"]["v_full_mps"], 9)

    def test_ret_dosyaya_dokunmaz(self):
        self.assertIn("kaydedilmedi", self.yaz("v_full_mps=90", "ornek-kamera"))
        self.assertEqual(self.kod, 1)
        self.assertIn("kaydedilmedi", self.yaz("v_full_mps=9", "../config"))
        self.assertIn("bilinmiyor", self.yaz("uydurma=9"))
        self.assertEqual(len(list((self.d / "araclar").iterdir())), 7)


class Ozellikler(Klasor):
    def liste(self, ad):
        return ozellik.ozellikler(self.yukle(ad))

    def test_uc_arac(self):
        z, k, g = (self.liste(a) for a in ("zifyr", *ORNEKLER))
        self.assertEqual({a for a, v in z.items() if not v["acik"]},
                         {"dusme", "geri_iz", "ses", "motor_sesi", "yapay_vites", "yavas_ses", "korna", "nobet_alarmi", "bas_konus", "yuzgec", "hava_freni", "kalkan", "sarj_kapagi", "kapak_algilama", "su_algilama", "servo_sagligi", "yan_ayna", "koltuk_kamerasi",
                          "kablosuz_stop", "arac_haberi", "trafik_isigi", "atis_talimi", "bitis_kapisi", "duello"})      # hepsi opsiyon
        her = {"kayit_sagligi", "guvenlik_gunlugu", "kurulum_denetimi", "belge_arama", "agda_bulma", "kisayol", "ariza_raporu", "parca_foto", "pit_ekrani", "ariza_oyunu", "gercek_boy", "sanal_garaj", "kaplama_studyosu", "sesli_komut", "serbest_komut", "rutinler",
               "ev_baglantisi", "kilit_ekrani", "saat", "ic_gorunum", "ev_tarama"}      # parça istemez, her araçta vardır
        self.assertEqual({a for a, v in k.items() if v["acik"]} - her,
                         {"surus", "karakter", "misafir", "on_kamera", "foto", "kara_kutu", "isaret_tanima", "olcum_kaydi", "isaret_avi", "surus_pini", "surucu_tanima", "kamera_ayari",      # av: sürüş ve ön kamera yeter
                          "viraj_siniri", "surucu_dengesi", "kendi_karakteri",     # yalnız gaz ve direksiyon sınırı: hız ölçümü istemez
                          "hayat_defteri", "gosterge_gorunumleri", "sesli_uyari", "ros_koprusu", "an_sakla", "park_atlama", "bahce", "gizlilik", "akici_video", "gecit", "pist_gucleri", "yakalamaca", "operasyon_kipi", "murettebat_kipi", "yavas_tepki", "nesne_tanima", "canli_tavan"})
        self.assertEqual({a for a, v in g.items() if v["acik"]} - her, {"on_kamera", "foto", "kara_kutu", "isaret_tanima", "kamera_ayari", "an_sakla", "park_atlama", "gizlilik", "nesne_tanima"})
        self.assertEqual(k["otomatik_fren"], {"acik": False, "eksik": ["ön mesafe sensörü", "teker hızı sensörü"]})
        self.assertEqual(g["surus"], {"acik": False, "eksik": ["sürüş kartı"]})
        for o in (z, k, g):
            self.assertEqual(set(o), set(ozellik.GEREK))
            self.assertTrue(all(o[a]["acik"] for a in her))
            self.assertTrue(all(v["acik"] == (not v["eksik"]) for v in o.values()))

    def test_parca_eklenince_acilir(self):
        don = oku(self.d / "araclar" / "ornek-kamera.json")["donanim"]
        self.profil("algi", donanim={**don, "teker_hizi": True}, esp32={"wheel_d_m": 0.065, "pulses_per_rev": 4},
                    sonars=[{"id": "ON", "zone": "M", "ch": 0, "f": 0.33, "r": 0.0, "a": 0.0}])
        o = self.liste("algi")
        self.assertTrue(all(o[a]["acik"] for a in ("otomatik_fren", "hiz_sabitleme", "takip", "turbo", "park_sensorleri")))
        self.assertEqual(o["geri_asistani"]["eksik"], ["arka mesafe sensörü"])
        self.assertEqual(o["konum"]["eksik"], ["GPS"])

    def test_yon_kurali_pilotla_ayni(self):
        c = self.yukle()
        for a in range(-180, 181, 5):
            c["sonars"] = [{"a": float(a)}]
            self.assertTrue(ozellik._yon(c, {"front": "on", "rear": "arka"}.get(bm.park_group(c["sonars"][0]), "yan")), a)


class Surus(Klasor):
    """Hardware (benzetim) + Pilot, elle yürüyen saatle."""

    def kur(self, ad, ina=None, **degis):
        self.saat = Saat()
        gercek = bm.time
        sahte = types.SimpleNamespace(monotonic=lambda: self.saat.t, sleep=lambda s: None, strftime=gercek.strftime, monotonic_ns=lambda: int(self.saat.t * 1e9), time=gercek.time)
        bm.time = sahte
        self.addCleanup(setattr, bm, "time", gercek)
        cfg = self.yukle(ad)
        cfg["olculdu"] = {k: "deneme" for k in bm.OLCUM}
        cfg["lights"]["wake"] = False
        for k, v in degis.items():
            cfg[k] = {**cfg[k], **v} if isinstance(v, dict) else v
        self.cfg, asil = cfg, bm.ZoneLink
        with mock.patch.object(bm, "ZoneLink", lambda *a, **k: asil(*a, **{**k, "clock": self.saat, "thread": False})), \
                mock.patch.object(bm, "isinstance", isinstance, create=True):
            bm_isinstance = isinstance
            bm.isinstance = lambda o, t: bm_isinstance(o, asil if t is bm.ZoneLink else t)
            self.hw = bm.Hardware(cfg, True)
        self.yazilan = []
        surucu = self.hw.drive
        asil_set = surucu.set
        surucu.set = lambda t, s: (self.yazilan.append((t, s)), asil_set(t, s))
        self.p = bm.Pilot(cfg, surucu, self.hw.lights, self.hw.sonar, self.hw.battery, bm.Turbine(cfg, enabled=False), self.hw.esp)
        return self.p

    def yurut(self, sn, t=0.0, s=0.0, boost=False):
        en = [0.0, 0.0]
        for _ in range(int(round(sn / 0.02))):
            for _ in range(4):
                self.saat.t += 0.005
                if self.p.zones:
                    self.p.zones.step(self.saat.t)
            self.p.command("ws", t, s, boost)
            self.p.tick(0.02)
            self.hw.battery.update(self.saat.t)
            if self.p.zones:
                self.p.update_zones(self.saat.t)
            self.p.apply()
            en = [min(en[0], self.p.out_t), max(en[1], self.p.out_t)]
        return en

    def test_tek_kartli_arac(self):
        p = self.kur("ornek-kamera")
        self.yurut(5.0)
        self.assertIsNone(p.engel)
        for i in range(len(self.cfg["modes"])):                              # hiçbir kip ve turbo tavanı yükseltmez
            p.set_mode(index=i)
            self.assertEqual(self.yurut(1.5, 1.0, 0.2, True)[1], 0.12)
            self.yurut(3.0)
            self.assertGreaterEqual(self.yurut(3.0, -1.0, 0.0, True)[0], -0.12)
            self.assertAlmostEqual(p.out_t, -0.12)
            self.yurut(3.0)
        t = p.telemetry()
        self.assertEqual((t["cap"], t["assistState"], t["firstRun"], t["blind"], t["speedSrc"]), ("ön mesafe sensörü yok", "yok", False, [], "model"))
        self.assertEqual((t["zones"]["dtc"], t["zones"]["dtc_past"], t["zones"]["lock"], t["zones"]["charge"], t["zones"]["park_lost"]), ([], [], [], None, []))
        self.assertEqual((t["battery"]["state"], t["battery"]["takili"], t["battery"]["stop"]), ("unknown", False, False))
        self.assertIn("Pil ölçülmüyor: denge fişine hücre alarmı tak", t["missing"])
        self.assertFalse([m for m in t["missing"] if "kart takılı değil" in m or "park sensörü ölçmüyor" in m], t["missing"])
        self.assertIsNotNone(p.konfor.sabit.engel(p, self.saat.t))
        self.assertIsNone(p.zones.latest)                                    # ışığı yok: karta kare gitmez

    def test_tavan_ayarla_da_15i_gecmez(self):
        for deger, beklenen in ((0.9, bm.ILK_TAVAN), (0.08, 0.08)):
            p = self.kur("ornek-kamera", ilk_deneme={"ileri": deger, "geri": deger}, reverse_limit=1.0, modes=[{"name": "x", "limit": 1.0}], park={"auto": False})
            self.yurut(4.0)
            self.assertAlmostEqual(self.yurut(1.0, 1.0, 0, True)[1], beklenen)
            self.yurut(3.0)
            self.assertAlmostEqual(self.yurut(2.0, -1.0)[0], -beklenen)
            self.assertLessEqual(max(abs(t) for t, _ in self.yazilan), beklenen + 1e-9)
            self.assertLessEqual(p._limit(True), beklenen)

    def test_teker_hizi_yoksa_tavan_yine_dusuk(self):
        """Sensörlü kendi aracımızdan teker hızı çıkarılırsa: arıza yok, tavan düşük, turbo yok."""
        d = dict(self.yukle()["donanim"], teker_hizi=False)
        p = self.kur("zifyr", donanim=d)
        for u in p.sonar.units:
            p.sonar.set({u: None})
        p.sonar.sim = False
        p.zones.park_mode = bm.PM_ON
        self.yurut(5.0)
        p.set_mode(index=2)
        self.assertEqual(self.yurut(1.0, 1.0, 0, True)[1], 0.12)
        self.assertEqual((p.telemetry()["cap"], p.telemetry()["zones"]["dtc"], p.speed_src), ("teker hızı sensörü yok", [], "model"))

    def test_kart_susarsa_tek_kartli_arac_durur(self):
        p = self.kur("ornek-kamera")
        self.yurut(5.0)
        self.assertGreater(self.yurut(1.0, 1.0)[1], 0.1)
        p.zones.bus.zones.clear()
        self.yurut(1.5, 1.0)
        self.assertEqual(p.out_t, 0.0)
        self.assertEqual(p.engel, "orta bölge kartı yok")
        self.assertIn("U-032", [k["code"] for k in p.zones.dtc_list()])
        self.assertFalse({"U-031", "U-033"} & {k["code"] for k in p.zones.dtc_list()})

    def test_takili_sensor_susarsa_kilit(self):
        """Aynı tek kartlı araç, profilinde ön sensör var: susunca bugünkü gibi kilit ve yalnız o sensörün kodu."""
        don = dict(oku(self.d / "araclar" / "ornek-kamera.json")["donanim"], teker_hizi=True)
        self.profil("algi", donanim=don, esp32={"wheel_d_m": 0.065, "pulses_per_rev": 4}, sonars=[{"id": "ON", "zone": "M", "ch": 1, "f": 0.33, "r": 0.0, "a": 0.0}])
        p = self.kur("algi")
        p.sonar.sim = False                                                  # sanal duvar olmasın
        self.yurut(5.0)
        self.assertEqual((p.engel, p.algisiz, p.arkasiz), (None, None, True))
        self.assertGreater(self.yurut(1.5, 1.0)[1], 0.12)                    # ön sensör ve teker hızı var: tavan kalktı
        self.yurut(4.0)
        self.assertGreaterEqual(self.yurut(3.0, -1.0)[0], -0.12)             # arkada sensör yok: geri düşük
        self.yurut(3.0)
        p.zones.bus.zones[0].park[1] = "fault"
        self.yurut(1.0, 1.0)
        self.assertEqual((p.engel, p.out_t), ("park sensörleri ölçmüyor", 0.0))
        p.zones.bus.drop = None
        p.zones.park_snapshot, p.zones.z["M"]["park_at"] = p.zones.park_snapshot, None
        asil = p.zones._on_frame
        p.zones._on_frame = lambda cid, d, now: None if cid & 0x7F8 == bm.ID_PARK_DIST else asil(cid, d, now)      # karttan ölçüm hiç gelmiyor
        self.yurut(1.0, 1.0)
        self.assertEqual((p.engel, p.out_t), ("park sensörü verisi yok (orta)", 0.0))
        self.assertEqual({k["code"] for k in p.zones.dtc_list() if k["code"].startswith("C-0")}, {"C-066"})

    def test_yalniz_kamera_hic_cikis_yok(self):
        """Göz paketi: hangi mesaj gelirse gelsin sürüş çıkışına tek komut yazılmaz, kart ve veri yolu açılmaz."""
        with mock.patch.object(bm, "EspBridge", side_effect=AssertionError("köprü açıldı")), mock.patch.object(bm, "open_bus", side_effect=AssertionError("I2C açıldı")):
            for sim in (True, False):
                hw = bm.Hardware(self.yukle("ornek-goz"), sim)
                self.assertIsInstance(hw.drive, bm.SurusYok)
                self.assertEqual((hw.bridge, hw.ina, hw.pca, hw.esp), (None, None, None, None))
        p = self.kur("ornek-goz")
        for ne in ("lock", "lock", "power", "power", "service", "park", "assist", "cruise", "service", "head"):
            p.toggle(ne)
            self.assertEqual(self.yurut(1.0, 1.0, 1.0, True), [0.0, 0.0])
            self.assertEqual(self.yurut(0.5, -1.0, -1.0, True), [0.0, 0.0])
        p.set_mode(index=2)
        p.command("pad", 1.0, 1.0, True)
        p.release("deneme", yumusak=True)
        p.set_lock(False)
        p.set_power(True)
        self.yurut(4.0, 1.0, 1.0)
        self.assertEqual((self.yazilan, p.out_t, p.out_s, p.engel), ([], 0.0, 0.0, "bu araçta sürüş yok"))
        t = p.telemetry()
        self.assertEqual((t["block"], t["zones"], t["missing"], t["release"], t["battery"]["takili"]), ("bu araçta sürüş yok", None, [], False, False))
        self.assertEqual(p.kodlar(), [])

    def test_zifyr_kisitsiz(self):
        p = self.kur("zifyr")
        self.assertEqual((p.algisiz, p.arkasiz, p.surussuz, p.zones.yok_kod, p.zones.beklenen, p.zones.park_mode), (None, False, False, set(), ["F", "M", "R"], bm.PM_ON))
        self.assertEqual((p.esp.yok, p.battery.takili), (set(), True))

    def test_acilis_kontrolu_yalniz_takili_parcayi_sayar(self):
        from acilis import Acilis
        k = types.SimpleNamespace(teker=lambda: "yok")
        for ad, yok in (("ornek-kamera", {"Ön kart", "Arka kart", "Park sensörleri", "Eğim sensörü", "Teker sensörü", "GPS", "Kapaklar"}),
                        ("ornek-goz", {"Ana kart", "CAN hattı", "Pil", "Direksiyon", "Kumanda", "Sürüş izni"})):
            with self.subTest(ad):
                p = self.kur(ad)
                self.yurut(5.0)
                a = Acilis(p, k, [], sim=True)
                a.t0 = self.saat.t - 60
                x = {m["ad"]: m for m in a._bak(self.saat.t)}
                self.assertFalse(yok & set(x), x)
                self.assertFalse([m for m in x.values() if m["durum"] in ("uyari", "engel")], x)


class Sensor(Klasor):
    def test_takili_olmayan_alan_suzulur(self):
        """Boş hall girişi 0 okur; profilde yoksa "duruyor" sayılmaz. Takılıysa bugünkü gibi geçer."""
        for ad, ws in (("zifyr", 0.0), ("ornek-kamera", None)):
            e = bm.BridgeNav(self.yukle(ad), types.SimpleNamespace())
            e.nmea("$GPRMC,1,A,4100.0,N,02900.0,E,0,0,1,,*00")
            for i in range(120):
                e.nav((0, 0, 8192, 0, 0, 0), (0, 0, 0), 10.0 + i * 0.01)
            self.assertEqual((e.wheel_speed(), "pitch" in e.d, len(e.ornekler) > 0), (ws, ad == "zifyr", ad == "zifyr"))


class Web(unittest.IsolatedAsyncioTestCase):
    async def test_karsilama_mesaji(self):
        import aiohttp
        from aiohttp.test_utils import TestServer
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        for ad in ("zifyr", *ORNEKLER):
            with self.subTest(ad), tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"ZIFYR_VERI": d}):
                cfg = bm.load_config(Path(PI) / "config.json", ad)
                cfg["bakim"] = {**copy.deepcopy(cfg["bakim"]), "dizin": d}
                cfg["leds"]["user_file"] = str(Path(d) / "yok.json")
                cfg["kayit"]["acik"] = False
                args = argparse.Namespace(sim=True, no_camera=True, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x480", fps=24, flip=False,
                                          yetkisiz=True, yetki_dosyasi=Path(d) / "yetki.json", config=str(Path(PI) / "config.json"))
                srv = TestServer(bm.build_app(args, cfg))
                await srv.start_server()
                try:
                    async with aiohttp.ClientSession() as s, s.ws_connect(srv.make_url("/ws"), headers={"Origin": str(srv.make_url("")).rstrip("/")}) as ws:
                        h = await ws.receive_json()
                        while h["type"] != "hello":
                            h = await ws.receive_json()
                        self.assertLessEqual({"camera", "park", "geometry", "drive", "opsiyon", "modes", "leds", "zones", "sonars", "konfor"}, set(h))
                        self.assertEqual((h["arac"]["profil"], h["arac"]["ad"], h["arac"]["sinif"]), (ad, cfg["kimlik"]["ad"], cfg["kimlik"]["sinif"]))
                        self.assertEqual(h["arac"]["ozellik"], ozellik.ozellikler(cfg))
                        if ad == "ornek-goz":
                            for m in ({"type": "drive", "t": 1, "s": 1, "boost": True}, {"type": "lock"}, {"type": "power", "on": True}, {"type": "mode", "index": 2},
                                      {"type": "fire"}, {"type": "aim", "on": True}, {"type": "service"}):
                                await ws.send_json(m)
                            for _ in range(8):
                                t = await ws.receive_json()
                                if t["type"] == "telemetry":
                                    self.assertEqual((t["throttle"], t["steer"], t["block"]), (0.0, 0.0, "bu araçta sürüş yok"))
                finally:
                    await srv.close()


if __name__ == "__main__":
    unittest.main()
