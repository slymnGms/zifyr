# -*- coding: utf-8 -*-
"""12 park sensörü, yön kestirimli çarpışma asistanı, şarj evreleri, Başlat / Durdur ve hava freni kuralı.
Sunucu ve donanım gerekmez. Sensör ölçümleri burada ışın izlemeyle üretilir (3d.html fireSonar ile aynı model:
± 35° koni içindeki en yakın yankı, 2–150 cm); asistanın yön kestirimi bu ölçümlerden bağımsız yazılmıştır.
Çalıştır:  python3 -m unittest discover -s tests -t ."""
import json
import math
import os
import unittest

from tests.ortak import PI, Kurulum, ayar, zifyr

bm = zifyr()


def kodlar(k):
    return {d["code"] for d in k.link.dtc_list()}


def olc(u, engeller, menzil=1.5, koni=35.0):
    """Bir sensörün ölçümü: engeller araç çerçevesinde (f ileri, r sağa); ("d", f0, r0, f1, r1) doğru parçası (duvar)
    ya da ("c", f, r, yarıçap) daire (direk). Dönüş: mesafe (m) ya da None."""
    en = None
    for k in range(-20, 21):
        a = math.radians(u["a"] + k * koni / 20)
        dx, dy = math.cos(a), math.sin(a)
        for e in engeller:
            t = None
            if e[0] == "c":
                px, py = e[1] - u["f"], e[2] - u["r"]
                tc = px * dx + py * dy
                q = e[3] ** 2 - (px * px + py * py - tc * tc)
                if tc > 0 and q >= 0:
                    t = tc - math.sqrt(q)
            else:
                x0, y0, x1, y1 = e[1] - u["f"], e[2] - u["r"], e[3] - u["f"], e[4] - u["r"]
                ex, ey = x1 - x0, y1 - y0
                det = ex * dy - ey * dx
                if abs(det) > 1e-9:
                    s = (x0 * dy - y0 * dx) / -det
                    tt = (x0 * ey - y0 * ex) / -det
                    if 0 <= s <= 1 and tt > 0:
                        t = tt
            if t is not None and (en is None or t < en):
                en = t
    return None if en is None or en > menzil else max(0.02, round(en / 0.002) * 0.002)


def birimler(cfg, engeller):
    """config'teki sensörler + ışın izlemeyle ölçülmüş mesafeler (Pilot'un asistana verdiği biçimde)."""
    out = []
    for u in cfg["sonars"]:
        d = olc(u, engeller)
        out.append(dict(u, g=bm.park_group(u), d=d, st="ok" if d is not None else "clear"))
    return out


def duvar_sag(r, f0=-1.0, f1=3.0):
    return ("d", f0, r, f1, r)


class Ayar(unittest.TestCase):
    def test_on_iki_sensor_okunur(self):
        cfg = bm.load_config(os.path.join(PI, "config.json"))
        self.assertEqual([u["id"] for u in cfg["sonars"]], ["F1", "F2", "F3", "F4", "SFL", "SRL", "SRR", "SFR", "R1", "R2", "R3", "R4"])
        self.assertEqual({u["zone"] for u in cfg["sonars"] if u["id"].startswith("F")}, {"F"})
        self.assertEqual({u["zone"] for u in cfg["sonars"] if u["id"].startswith("S")}, {"M"})
        self.assertEqual({u["zone"] for u in cfg["sonars"] if u["id"].startswith("R")}, {"R"})
        for z in "FMR":                                                  # kart başına 4 kanal, her kanal bir kez
            self.assertEqual(sorted(u["ch"] for u in cfg["sonars"] if u["zone"] == z), [0, 1, 2, 3])
        self.assertTrue(all("trig" not in u and "echo" not in u for u in cfg["sonars"]))
        self.assertEqual(cfg["sonars"], bm.DEFAULTS["sonars"])           # config.json ile varsayılanlar aynı tablo
        self.assertIsNone(cfg["can"]["charge"]["present_pin"])            # fişi ANA KART okur
        self.assertNotIn("done_pin", cfg["can"]["charge"])
        self.assertEqual(cfg["can"]["charge"]["settle_s"], 2.0)          # config.json'da yazmayan alt alan varsayılandan gelir
        self.assertEqual([m["limit"] for m in cfg["modes"]], [0.15, 0.30, 0.55])   # Garaj / Sokak / Zifiri değişmedi
        self.assertEqual(cfg["power"], {"start_locked": False, "show": True, "boot_s": 3.2, "wake_s": 0.5, "shut_s": 2.0})

    def test_eski_gpio_bicimi_reddedilir(self):
        yol = os.path.join(PI, "tests", "_eski_.json")
        with open(yol, "w", encoding="utf-8") as f:
            json.dump({"sonars": [{"id": "FC", "trig": 23, "echo": 24, "f": 0.454, "r": 0.0, "a": 0}]}, f)
        try:
            with self.assertRaises(ValueError):
                bm.load_config(yol)
        finally:
            os.remove(yol)

    def test_gruplar_acidan(self):
        g = {u["id"]: bm.park_group(u) for u in bm.DEFAULTS["sonars"]}
        self.assertEqual([g[k] for k in ("F1", "F2", "F3", "F4")], ["front"] * 4)
        self.assertEqual([g[k] for k in ("R1", "R2", "R3", "R4")], ["rear"] * 4)
        self.assertEqual((g["SFL"], g["SRL"], g["SRR"], g["SFR"]), ("left", "left", "right", "right"))
        # Sayıdan ve addan bağımsız: tek bir "arka orta" sensör de arka gruba girer
        self.assertEqual(bm.park_group({"a": 180, "r": 0.0}), "rear")
        self.assertEqual(bm.park_group({"a": 0, "r": 0.0}), "front")


class ParkMesaji(unittest.TestCase):
    def test_kimlikler_ve_paket(self):
        self.assertEqual((bm.ID_PARK_CMD, bm.ID_PARK_DIST, bm.ID_PARK_STAT), (0x120, 0x208, 0x428))
        self.assertEqual([bm.ID_PARK_DIST + bm.ZONE_IDS[z] for z in "FMR"], [0x209, 0x20A, 0x20B])
        d = [0, 1000, 1023, 513, 1020, 1020]
        raw = bm.park_pack(d, 11)
        self.assertEqual(len(raw), 8)
        self.assertEqual(bm.park_unpack(raw), (d, 11))
        self.assertEqual((raw[0], raw[1], raw[7] >> 4), (0x00, (1000 << 2) & 0xFF, 11))   # çekirdekteki testle aynı baytlar
        for seq in range(16):
            self.assertEqual(bm.park_unpack(bm.park_pack([seq * 60] * 6, seq))[1], seq)

    def test_ozel_degerler(self):
        self.assertEqual(bm.park_value(250), (0.5, "ok"))                # 2 mm adım
        self.assertEqual(bm.park_value(1000), (2.0, "ok"))
        self.assertEqual(bm.park_value(bm.PD_NONE), (None, "clear"))
        self.assertEqual(bm.park_value(bm.PD_NEAR), (None, "near"))
        self.assertEqual(bm.park_value(bm.PD_SKIP), (None, "skip"))
        self.assertEqual(bm.park_value(bm.PD_FAULT), (None, "fault"))
        self.assertEqual(bm.park_value(bm.PD_ABSENT), (None, "absent"))
        self.assertEqual((bm.park_raw(0.5), bm.park_raw(None), bm.park_raw("near"), bm.park_raw("fault")), (250, 1022, 1021, 1023))

    def test_atesleme_dilimleri(self):
        """0: F1 F4 R1 R4 · 1: F3 R2 SFL SRR · 2: F2 R3 SFR SRL; dilim sayacı Pi saatinden, 12,5 ms."""
        self.assertEqual([bm.park_slice(k) for k in ("F1", "F4", "R1", "R4")], [0] * 4)
        self.assertEqual([bm.park_slice(k) for k in ("F3", "R2", "SFL", "SRR")], [1] * 4)
        self.assertEqual([bm.park_slice(k) for k in ("F2", "R3", "SFR", "SRL")], [2] * 4)
        self.assertEqual(sorted(k for ids in bm.PARK_SLICES for k in ids), sorted(u["id"] for u in bm.DEFAULTS["sonars"]))
        self.assertEqual([bm.park_slice_no(ms) for ms in (0, 12, 13, 25, 37, 38, 1000)], [0, 0, 1, 2, 2, 3, 80])
        self.assertEqual(bm.park_slice_no(1000) % bm.PARK_SLICE_COUNT, 2)
        # Aynı dilimde ateşlenenlerin eksenleri arasında en az bir koni (70°) var: birbirinin yankısını duymaz
        u = {s["id"]: s for s in bm.DEFAULTS["sonars"]}
        for ids in bm.PARK_SLICES:
            for a in ids:
                for b in ids:
                    if a < b and bm.park_group(u[a]) == bm.park_group(u[b]):
                        fark = abs((u[a]["a"] - u[b]["a"] + 180) % 360 - 180)
                        self.assertGreaterEqual(fark, 55, (a, b))
        # Başlıktaki tabloyla aynı (bolge/src/park.h)
        with open(os.path.join(PI, "bolge", "src", "park.h"), encoding="utf-8") as f:
            metin = f.read()
        import re
        satirlar = re.findall(r'\{N_(\w), (\d), (\d), "(\w+)"\}', metin)
        self.assertEqual(len(satirlar), 12)
        for z, ch, dilim, ad in satirlar:
            self.assertEqual((u[ad]["zone"], u[ad]["ch"], bm.park_slice(ad)), (z, int(ch), int(dilim)), ad)

    def test_kod_numaralari(self):
        self.assertEqual([bm.park_dtc("F", c) for c in range(4)], ["C-061", "C-062", "C-063", "C-064"])
        self.assertEqual([bm.park_dtc("M", c) for c in range(4)], ["C-065", "C-066", "C-067", "C-068"])
        self.assertEqual([bm.park_dtc("R", c) for c in range(4)], ["C-069", "C-070", "C-071", "C-072"])
        for no in range(61, 75):
            self.assertIn(f"C-{no:03d}", bm.DTC_TABLE)
        u = {(s["zone"], s["ch"]): s["id"] for s in bm.DEFAULTS["sonars"]}
        for (z, ch), ad in u.items():                                    # kod metni doğru sensörü anıyor
            self.assertIn(ad, bm.DTC_TABLE[bm.park_dtc(z, ch)][0])


class ParkVeriYolu(unittest.TestCase):
    def kur(self):
        k = Kurulum()
        park = bm.ParkArray(k.cfg, link=k.link)
        k.ilerle(1.5)
        return k, park

    def test_olcum_pi_ye_ulasir(self):
        k, park = self.kur()
        park.update()
        self.assertEqual({u["st"] for u in park.units.values()}, {"clear"})
        self.assertEqual(kodlar(k), set())
        self.assertEqual(k.link.drive_lock(), [])
        park.set({"F2": 0.5, "SRR": 0.214, "R4": "near", "R1": 2.4})     # R1 menzil dışında
        k.ilerle(0.1)
        park.update()
        u = park.units
        self.assertEqual((u["F2"]["d"], u["F2"]["st"]), (0.5, "ok"))
        self.assertEqual((u["SRR"]["d"], u["SRR"]["st"]), (0.214, "ok"))
        self.assertEqual((u["R4"]["d"], u["R4"]["st"]), (None, "near"))
        self.assertEqual(u["R1"]["st"], "clear")
        self.assertEqual(k.zones["M"].park[2], 0.214)                    # SRR orta kartın 2. kanalı
        self.assertEqual(park.unknown("front"), [])
        # PARK_CMD: kip, maske, menzil 150 cm, dilim 12,5 ms, bayraklar
        self.assertEqual(k.link._park_sent[0], bytes([bm.PM_ON, 0x0F, 150, 125, bm.PKF_ALTERNATE | bm.PKF_JITTER]))
        self.assertTrue(all(z.park_cycles > 30 for z in k.zones.values()))    # ≈ 26,7 çevrim/sn

    def test_sensor_arizasi_kod_uretir_kilitlemez(self):
        k, park = self.kur()
        park.set({"F3": "fault"})
        k.ilerle(0.3)
        park.update()
        self.assertEqual(kodlar(k), {"C-063"})
        d = [d for d in k.link.dtc_list() if d["code"] == "C-063"][0]
        self.assertEqual((d["zone"], d["sev"]), ("F", "U"))
        self.assertEqual(k.link.drive_lock(), [])                        # tek sensör arızası kilitlemez
        self.assertEqual(park.unknown("front"), ["F3"])                  # ama asistan o yönde kör sayılır (hız sınırı)
        self.assertEqual(park.unknown("rear"), [])
        park.set({"F3": None})
        k.ilerle(0.3)
        self.assertEqual(kodlar(k), set())

    def test_zaman_asimi_kod_ve_surus_kilidi(self):
        """Bir karttan 200 ms PARK_DIST gelmezse: dört sensörünün C kodu + sürüş kilidi."""
        k, park = self.kur()
        k.zones["R"].park_mute = True                                    # kart çalışıyor (kalp atışı var) ama ölçüm göndermiyor
        k.ilerle(0.15)
        self.assertEqual(kodlar(k), set())                               # 200 ms dolmadan değil
        self.assertEqual(k.link.drive_lock(), [])
        k.ilerle(0.1)
        self.assertEqual(kodlar(k), {"C-069", "C-070", "C-071", "C-072"})
        self.assertEqual(k.link.drive_lock(), ["park sensörü verisi yok (arka)"])
        self.assertEqual(k.link.summary()["park_lost"], ["R"])
        park.update()
        self.assertEqual({u["st"] for u in park.units.values() if u["zone"] == "R"}, {"lost"})
        self.assertEqual({u["st"] for u in park.units.values() if u["zone"] != "R"}, {"clear"})
        self.assertEqual(park.unknown("rear"), ["R1", "R2", "R3", "R4"])
        k.zones["R"].park_mute = False
        k.ilerle(0.1)
        self.assertEqual(kodlar(k), set())
        self.assertEqual(k.link.drive_lock(), [])

    def test_zaman_asimi_kilidi_ayarla_kapatilir(self):
        k = Kurulum()
        k.link.pk["timeout_locks_drive"] = False
        k.ilerle(1.5)
        k.zones["F"].park_mute = True
        k.ilerle(0.3)
        self.assertEqual(k.link.drive_lock(), [])
        self.assertEqual(kodlar(k), {"C-061", "C-062", "C-063", "C-064"})

    def test_pilot_zaman_asiminda_gazi_keser(self):
        k = Kurulum()
        park = bm.ParkArray(k.cfg, link=k.link)
        pilot = bm.Pilot(k.cfg, bm.SimDrive(), k.link, park, bm.Battery(None, k.cfg, True), bm.Turbine(k.cfg, enabled=False))
        adim = lambda sn: k.ilerle(sn, her_adim=lambda t: pilot.update_zones(t))   # noqa: E731
        adim(1.5)
        pilot.armed_at = 0.0
        pilot.sonar.update()
        pilot.command("ws", 0.0, 0.0, False)                             # engel kalktı: önce gaz bırakılır
        pilot.command("ws", 1.0, 0.0, False)
        self.assertGreater(pilot.out_t, 0.1)
        k.zones["F"].park_mute = True
        adim(0.3)
        pilot.command("ws", 1.0, 0.2, False)
        self.assertEqual(pilot.out_t, 0.0)
        self.assertNotEqual(pilot.out_s, 0.0)
        self.assertIn("park sensörü verisi yok (ön)", pilot.telemetry()["zones"]["lock"])

    def test_panel_takili_degil_ariza_degil(self):
        """Arka tampon sol paneli (K_RL: R1, R2) sökülü: C kodu yok, bilgi kodu B-067, sürüş serbest."""
        k, park = self.kur()
        arka = k.zones["R"]
        arka.set_panels(arka.panel_all & ~0x08, 0x18)
        park.set({"R1": "fault", "R2": "fault"})                         # sökülü paneldeki sensörler doğal olarak yanıt vermez
        k.ilerle(1.2)
        park.update()
        self.assertEqual(kodlar(k), {"B-067"})
        d = k.link.dtc_list()[0]
        self.assertEqual((d["sev"], d["zone"]), ("B", "R"))
        self.assertEqual(k.link.drive_lock(), [])
        self.assertEqual((park.units["R1"]["st"], park.units["R2"]["st"], park.units["R3"]["st"]), ("absent", "absent", "clear"))
        self.assertEqual(k.link.panels_missing(), [("R", "K_RL", "arka tampon sol")])
        self.assertEqual(k.link.summary()["zones"][2]["missing"], ["arka tampon sol"])
        self.assertEqual(park.unknown("rear"), ["R1", "R2"])
        arka.set_panels(arka.panel_all, 0x18)                            # panel takıldı; sensörler hâlâ yanıt vermiyorsa bu kez arıza
        k.ilerle(1.2)
        self.assertEqual(kodlar(k), {"C-069", "C-070"})
        self.assertEqual(k.link.panels_missing(), [])

    def test_servis_kapagi_acikken_r2_r3_olculmez(self):
        k, park = self.kur()
        k.zones["R"].set_input("rear_hatch", True)
        k.ilerle(0.3)
        park.update()
        self.assertEqual([park.units[i]["st"] for i in ("R1", "R2", "R3", "R4")], ["clear", "skip", "skip", "clear"])


class YonKestirimi(unittest.TestCase):
    def setUp(self):
        _, self.cfg = ayar()
        self.pa = bm.PathAssist(self.cfg)

    def adim(self, engeller, v=1.0, delta=0.0, yon=1, limit=0.30, n=1):
        u = birimler(self.cfg, engeller)
        for _ in range(n):
            asama = self.pa.step(0.02, u, v * yon, delta, yon, limit, True)
        return asama, u

    def test_paralel_duvar_fren_yaptirmaz(self):
        """Gövdenin 8 cm yanında yola paralel duvar: sensörler 12–25 cm okur ama yol açık; yalnız uyarı."""
        for taraf in (1, -1):
            pa = self.pa = bm.PathAssist(self.cfg)
            asama, u = self.adim([duvar_sag(taraf * (0.163 + 0.08))], v=1.5, n=50)
            dis = "F4" if taraf > 0 else "F1"
            d = {x["id"]: x["d"] for x in u}
            self.assertLess(d[dis], 0.15)                                # köşe sensörü duvarı çok yakın görüyor
            self.assertIsNone(pa.d)                                      # ama yolda engel yok
            self.assertEqual(asama, "warn")
            self.assertEqual((pa.brake, pa.cap), (0.0, 1.0))
            self.assertEqual({p["kind"] for p in pa.points}, {"wall"})
            for p in pa.points:
                self.assertAlmostEqual(abs(p["y"]), 0.243, delta=0.01)   # duvarın yan mesafesi doğru kestirildi

    def test_dar_gecit_fren_yaptirmaz(self):
        """İki yanda 8 cm boşluklu geçit (toplam genişlik 49 cm): F2 ve F3 aynı mesafeyi okur, üçgenleme sahte bir
        "önde engel" verirdi; duvar uyumu önce gelir."""
        asama, u = self.adim([duvar_sag(0.243), duvar_sag(-0.243)], v=1.5, n=50)
        self.assertIsNone(self.pa.d)
        self.assertEqual(asama, "warn")
        self.assertEqual(self.pa.brake, 0.0)
        # Geçidin içinde, 20 cm önde direk: duvar uyumu bozulur, fren gelir
        asama, _ = self.adim([duvar_sag(0.243), duvar_sag(-0.243), ("c", 0.455 + 0.20, 0.0, 0.03)], v=1.0, n=10)
        self.assertIn(asama, ("brake", "stop"))
        self.assertLess(self.pa.d, 0.25)

    def test_onde_engel_fren_yaptirir(self):
        """Önde duvar: iki orta sensör aynı yankıyı görür (üçgenleme), yol kapalı."""
        asama, _ = self.adim([("d", 0.455 + 0.60, -1.0, 0.455 + 0.60, 1.0)], v=2.0, n=5)
        self.assertAlmostEqual(self.pa.d, 0.60, delta=0.02)
        self.assertEqual(asama, "brake")
        self.assertGreater(self.pa.brake, 0.1)
        self.assertTrue({"F2", "F3"} <= set(self.pa.hits))
        self.pa = bm.PathAssist(self.cfg)
        asama, _ = self.adim([("d", 0.455 + 0.20, -1.0, 0.455 + 0.20, 1.0)], v=0.5)
        self.assertEqual(asama, "stop")
        # İnce direk tam önde, 90 cm: F2 ve F3 görür, kesişim direğin üstünde
        self.pa = bm.PathAssist(self.cfg)
        self.adim([("c", 0.455 + 0.90, 0.0, 0.02)], v=1.0)
        nokta = [p for p in self.pa.points if p["kind"] == "point"]
        self.assertTrue(nokta)
        self.assertAlmostEqual(nokta[0]["x"], 0.455 + 0.88, delta=0.03)
        self.assertAlmostEqual(nokta[0]["y"], 0.0, delta=0.02)
        self.assertAlmostEqual(self.pa.d, 0.88, delta=0.03)

    def test_yandaki_direk_yalniz_uyari(self):
        """Yolun 45 cm sağında direk: iki sensör görür, kestirilen yer koridorun dışında → fren yok."""
        asama, _ = self.adim([("c", 0.455 + 0.50, 0.45, 0.03)], v=1.5, n=20)
        self.assertIsNone(self.pa.d)
        self.assertEqual(asama, "warn")
        self.assertEqual(self.pa.brake, 0.0)
        self.assertLess(self.pa.near, 1.2)
        # Aynı direk yolun içinde (5 cm sağda): fren
        self.pa = bm.PathAssist(self.cfg)
        asama, _ = self.adim([("c", 0.455 + 0.50, 0.05, 0.03)], v=1.5, n=5)
        self.assertIsNotNone(self.pa.d)
        self.assertIn(asama, ("slow", "brake"))

    def test_tek_sensor_kendi_eksenini_kabul_eder(self):
        """Yalnız bir sensör görüyorsa yankı ekseninde sayılır: koridordaysa fren, dışındaysa yalnız uyarı."""
        u = [dict(s, g=bm.park_group(s), d=None, st="clear") for s in self.cfg["sonars"]]
        tek = {x["id"]: x for x in u}
        tek["F2"].update(d=0.50, st="ok")                                # ekseni −15°: 50 cm'de yan sapma 18 cm → koridorda
        asama = self.pa.step(0.02, u, 1.0, 0.0, 1, 0.30, True)
        self.assertEqual([p["kind"] for p in self.pa.points], ["axis"])
        self.assertIsNotNone(self.pa.d)
        self.assertEqual(self.pa.hits, ["F2"])
        tek["F2"].update(d=None, st="clear")
        tek["F1"].update(d=0.60, st="ok")                                # ekseni −35°: 60 cm'de yan sapma 47 cm → koridor dışı
        self.pa = bm.PathAssist(self.cfg)
        asama = self.pa.step(0.02, u, 1.0, 0.0, 1, 0.30, True)
        self.assertIsNone(self.pa.d)
        self.assertEqual(asama, "warn")
        tek["F1"].update(d=None, st="near")                              # "çok yakın" (mesafe yok): burnun dibinde sayılır
        self.pa = bm.PathAssist(self.cfg)
        asama = self.pa.step(0.02, u, 0.3, 0.0, 1, 0.30, True)
        self.assertEqual(asama, "stop")


class AsistanYonSecimi(unittest.TestCase):
    def setUp(self):
        _, self.cfg = ayar()
        self.pa = bm.PathAssist(self.cfg)

    def test_ileri_on_grup_geri_arka_grup(self):
        arkada = [("d", -0.121 - 0.40, -1.0, -0.121 - 0.40, 1.0)]        # kuyruğun 40 cm arkasında duvar
        onde = [("d", 0.455 + 0.40, -1.0, 0.455 + 0.40, 1.0)]
        u = birimler(self.cfg, arkada)
        self.assertEqual(self.pa.step(0.02, u, 1.0, 0.0, 1, 0.30, True), "free")    # ileri giderken arkadaki duvar sayılmaz
        self.assertIsNone(self.pa.d)
        asama = self.pa.step(0.02, u, -0.5, 0.0, -1, 0.45, True)                    # geri giderken sayılır
        self.assertAlmostEqual(self.pa.d, 0.40, delta=0.02)
        self.assertIn(asama, ("slow", "brake", "stop"))
        self.assertTrue(all(h.startswith("R") for h in self.pa.hits))
        u = birimler(self.cfg, onde)
        self.pa = bm.PathAssist(self.cfg)
        self.assertEqual(self.pa.step(0.02, u, -0.5, 0.0, -1, 0.45, True), "free")  # geri giderken öndeki duvar sayılmaz
        self.pa.step(0.02, u, 1.0, 0.0, 1, 0.30, True)
        self.assertAlmostEqual(self.pa.d, 0.40, delta=0.02)
        self.assertTrue(all(h.startswith("F") for h in self.pa.hits))

    def test_yan_sensor_fren_yaptirmaz_donuste_ic_yan_uyarir(self):
        sag = [duvar_sag(0.163 + 0.20, -0.2, 0.35)]                      # sağ yanda 20 cm'de kısa duvar (yalnız yan sensörler görür)
        u = birimler(self.cfg, sag)
        d = {x["id"]: x["d"] for x in u}
        self.assertIsNotNone(d["SFR"])
        self.assertIsNone(d["SFL"])
        self.assertEqual(self.pa.step(0.02, u, 1.0, 0.0, 1, 0.30, True), "free")            # düz giderken: uyarı yok
        self.assertIsNone(self.pa.side)
        asama = self.pa.step(0.02, u, 1.0, math.radians(15), 1, 0.30, True)                # sağa dönerken: iç yan
        self.assertEqual(asama, "warn")
        self.assertEqual(self.pa.side["side"], "right")
        self.assertIn(self.pa.side["id"], ("SFR", "SRR"))
        self.assertLess(self.pa.side["d"], 0.35)
        self.assertEqual((self.pa.brake, self.pa.cap), (0.0, 1.0))                         # fren de gaz tavanı da yok
        self.assertEqual(self.pa.step(0.02, u, 1.0, math.radians(-15), 1, 0.30, True), "free")   # sola dönerken dış yan: yok
        self.assertIsNone(self.pa.side)
        self.assertIsNone(self.pa.step(0.02, u, 0.0, math.radians(15), 1, 0.30, True) and None)  # dururken
        self.assertIsNone(self.pa.side)
        # 35 cm'den uzak yan engel uyarmaz
        u = birimler(self.cfg, [duvar_sag(0.163 + 0.45, -0.2, 0.35)])
        self.pa.step(0.02, u, 1.0, math.radians(15), 1, 0.30, True)
        self.assertIsNone(self.pa.side)

    def test_donuste_koridor_yayi_izler(self):
        """Sağa tam direksiyonda sağ öndeki engel yolda, sol öndeki değil."""
        sag_on = [("c", 0.455 + 0.35, 0.30, 0.04)]
        sol_on = [("c", 0.455 + 0.35, -0.30, 0.04)]
        delta = math.radians(24)
        self.pa.step(0.02, birimler(self.cfg, sag_on), 0.8, delta, 1, 0.30, True)
        self.assertIsNotNone(self.pa.d)
        self.pa.step(0.02, birimler(self.cfg, sol_on), 0.8, delta, 1, 0.30, True)
        self.assertIsNone(self.pa.d)
        self.pa.step(0.02, birimler(self.cfg, sag_on), 0.8, 0.0, 1, 0.30, True)            # düz giderken ikisi de yolun dışında
        self.assertIsNone(self.pa.d)

    def test_guvenli_hiz_menzilden(self):
        """1,5 m gören sensörle durulabilecek hız ≈ 13 km/sa; geri viteste fren olmadığı için çok daha düşük."""
        self.assertAlmostEqual(self.pa.v_safe * 3.6, 12.8, delta=0.3)
        self.assertAlmostEqual(self.pa.v_safe_rev, math.sqrt(2 * 0.7 * 1.05), places=3)
        self.assertLess(self.pa.v_safe_rev, self.pa.v_safe / 2)

    def test_gaz_tavani_gecerli_sinirdan_iner(self):
        """Tavan 1'den değil geçerli sınırdan (park 0,15) aşağı iner: düşük hızda etkisi hemen gelir."""
        onde = birimler(self.cfg, [("d", 0.455 + 0.45, -1.0, 0.455 + 0.45, 1.0)])
        self.assertEqual(self.pa.cap, 1.0)
        self.pa.step(0.02, onde, 0.3, 0.0, 1, 0.15, True)
        self.assertLess(self.pa.cap, 0.15)                               # tek adımda sınırın altına
        self.assertGreater(self.pa.cap, 0.05)
        eski = bm.PathAssist(self.cfg)
        eski.cap = 1.0
        self.assertGreater(1.0 - 1.6 * 0.02, 0.9)                        # 1'den inseydi 0,15'e ulaşması 0,5 sn sürerdi


class SahteZaman:
    def __init__(self, t=1000.0):
        self.t = t

    def monotonic(self):
        return self.t

    def __getattr__(self, ad):
        import time
        return getattr(time, ad)


class KapaliCevrim(unittest.TestCase):
    """Pilot + hız modeli + ışın izleme: araç duvara doğru sürülür, nerede durduğuna bakılır."""

    def setUp(self):
        self.gercek, bm.time = bm.time, SahteZaman()
        self.addCleanup(lambda: setattr(bm, "time", self.gercek))

    def sur(self, yon, bosluk, sn=14.0, mod=2, park=False):
        _, cfg = ayar()
        cfg["leds"]["transport"] = "esp32"
        cfg["park"]["auto"] = park
        dizi = bm.ParkArray(cfg, sim=True)
        pilot = bm.Pilot(cfg, bm.SimDrive(), bm.NullLights(), dizi, bm.Battery(None, cfg, True), bm.Turbine(cfg, enabled=False))
        pilot.armed_at = 0.0
        pilot.set_mode(index=mod)
        yol = {"x": 0.0}
        on, arka = cfg["geometry"]["front_m"], cfg["geometry"]["rear_m"]
        duvar = on + bosluk if yon > 0 else -arka - bosluk

        def olcum(v, dt):
            yol["x"] += v * dt
            e = [("d", duvar - yol["x"], -2.0, duvar - yol["x"], 2.0)]
            dizi.set({u["id"]: olc(u, e) for u in cfg["sonars"]})
        dizi.sim_step = olcum
        en_hizli, asamalar = 0.0, []
        pilot.bosta("ws")
        for _ in range(int(sn / 0.02)):
            bm.time.t += 0.02
            pilot.command("ws", 1.0 * yon, 0.0, False)
            pilot.tick(0.02)
            pilot.apply()
            en_hizli = max(en_hizli, abs(pilot.v))
            if not asamalar or asamalar[-1] != pilot.pa.stage:
                asamalar.append(pilot.pa.stage)
        kalan = bosluk - abs(yol["x"])
        return kalan, en_hizli, asamalar, pilot

    def test_ileri_duvarin_onunde_durur(self):
        kalan, hiz, asamalar, pilot = self.sur(1, 6.0)
        self.assertAlmostEqual(hiz, pilot.pa.v_safe, delta=0.15)         # Zifiri 4,4 m/sn ister; asistan ≈ 3,5 m/sn'ye sınırlar
        self.assertGreater(kalan, 0.08)                                  # fren hedefi durma payının içinde (3d.html ile aynı formül)
        self.assertLess(kalan, 0.40)
        self.assertEqual(abs(pilot.v), 0.0)
        self.assertEqual(asamalar[-1], "stop")
        self.assertIn("brake", asamalar)

    def test_geri_viteste_25_cm_de_durur(self):
        """Geri viteste ESC fren yapmaz: yalnız gaz kesilir. Durma yolu baştan düşülmezse araç 1–2 cm'de duruyordu."""
        kalan, hiz, asamalar, pilot = self.sur(-1, 4.0)
        self.assertLessEqual(hiz, pilot.pa.v_safe_rev + 0.1)
        self.assertGreater(kalan, 0.18)
        self.assertLess(kalan, 0.40)
        self.assertEqual(abs(pilot.v), 0.0)
        # Park modunda (geri sınır 0,12) da aynı
        kalan, hiz, _, pilot = self.sur(-1, 2.0, mod=0, park=True)
        self.assertTrue(pilot.park)
        self.assertGreater(kalan, 0.18)
        self.assertLess(kalan, 0.40)

    def test_kor_yonde_en_dusuk_mod_sinirina_iner(self):
        """Gidiş yönündeki sensör ölçemiyorsa (arıza, panel yok) asistan kördür: hız Garaj sınırına iner."""
        _, cfg = ayar()
        cfg["leds"]["transport"] = "esp32"
        dizi = bm.ParkArray(cfg, sim=True)
        dizi.sim_step = lambda v, dt: None
        dizi.set({u["id"]: None for u in cfg["sonars"]})
        pilot = bm.Pilot(cfg, bm.SimDrive(), bm.NullLights(), dizi, bm.Battery(None, cfg, True), bm.Turbine(cfg, enabled=False))
        pilot.armed_at = 0.0
        pilot.set_mode(index=2)
        pilot.bosta("ws")
        pilot.command("ws", 1.0, 0.0, False)
        pilot.tick(0.02)
        pilot.apply()
        self.assertAlmostEqual(pilot.out_t, min(0.55, pilot.pa.v_safe / 8.0), places=3)
        dizi.set({"F2": "fault"})
        pilot.tick(0.02)
        pilot.apply()
        self.assertEqual(pilot.blind, ["F2"])
        self.assertAlmostEqual(pilot.out_t, 0.15, places=3)
        self.assertEqual(pilot.telemetry()["blind"], ["F2"])
        pilot.toggle("assist")                                           # asistan kapalıyken sınırlama da yok
        pilot.tick(0.02)
        pilot.apply()
        self.assertAlmostEqual(pilot.out_t, 0.55, places=3)

    def test_park_bipi_en_yakin_mesafeden(self):
        _, cfg = ayar()
        cfg["leds"]["transport"] = "esp32"
        dizi = bm.ParkArray(cfg, sim=True)
        dizi.sim_step = lambda v, dt: None
        dizi.set({u["id"]: None for u in cfg["sonars"]})
        pilot = bm.Pilot(cfg, bm.SimDrive(), bm.NullLights(), dizi, bm.Battery(None, cfg, True), bm.Turbine(cfg, enabled=False))
        pilot.park = True
        self.assertIsNone(pilot._beep())
        dizi.set({"R2": 0.044 + 0.30, "R3": 0.044 + 0.42})               # arka sensörler yüzgeç uçlarının 4,4 cm önünde
        self.assertAlmostEqual(pilot.rear_dist(), 0.30, places=3)
        self.assertAlmostEqual(pilot._beep(), 0.12 + 0.20 * 1.2, places=3)
        dizi.set({"SFL": 0.029 + 0.04})                                  # sol yanda 4 cm: yan eşikler yarı mesafede → 8 cm sayılır
        self.assertAlmostEqual(pilot.park_dist(), 0.08, places=3)
        self.assertEqual(pilot._beep(), 0)                               # sürekli ton
        dizi.set({"SFL": None, "R2": None, "R3": None, "F1": 0.047 + 0.25})
        self.assertIsNone(pilot._beep())                                 # dururken öndeki engel bip yaptırmaz
        pilot.v = 0.3                                                    # parkta ileri giderken: ön + yanlar
        self.assertAlmostEqual(pilot.park_dist(), 0.25, places=2)
        self.assertIsNotNone(pilot._beep())


class HavaFreni(unittest.TestCase):
    C = {"on_mps": 3.0, "off_mps": 1.0, "brake_t": -0.5, "release_t": -0.2}

    def test_kural(self):
        k = lambda acik, gaz, asama, v: bm.airbrake_rule(acik, gaz, asama, v, self.C)   # noqa: E731
        self.assertFalse(k(False, 0.0, "free", 5.0))                     # gazı bırakmak açmaz
        self.assertFalse(k(False, -0.4, "free", 5.0))                    # hafif fren açmaz
        self.assertTrue(k(False, -0.5, "free", 3.1))                     # 3 m/sn üstünde sert fren açar
        self.assertFalse(k(False, -1.0, "free", 3.0))                    # 3 m/sn'de ve altında açmaz
        self.assertTrue(k(False, 0.6, "brake", 4.0))                     # asistan freni de açar (sürücü gazda olsa da)
        self.assertTrue(k(False, 0.0, "stop", 4.0))
        self.assertFalse(k(False, 0.0, "slow", 4.0))
        self.assertTrue(k(True, -0.6, "free", 2.0))                      # açıkken fren sürüyorsa 1 m/sn'ye kadar açık kalır
        self.assertTrue(k(True, -0.3, "free", 2.0))                      # fren gevşedi ama bırakılmadı
        self.assertFalse(k(True, -0.2 + 0.01, "free", 2.0))              # fren bırakıldı: kapanır
        self.assertFalse(k(True, -1.0, "free", 0.9))                     # 1 m/sn altında kapanır
        self.assertTrue(k(True, 0.0, "brake", 2.0))                      # asistan hâlâ frenliyor: açık kalır
        self.assertFalse(k(True, 0.0, "slow", 2.0))
        self.assertFalse(k(False, -1.0, "stop", -4.0))                   # geri giderken açılmaz
        self.assertEqual(bm.DEFAULTS["airbrake"], self.C)


class Guc(unittest.TestCase):
    C = {"start_locked": True, "show": True, "boot_s": 3.2, "wake_s": 0.5, "shut_s": 2.0}

    def test_durum_makinesi(self):
        p = bm.PowerState(self.C, 0.0)
        self.assertEqual((p.state, p.drive_ok, p.dark), ("off", False, True))
        self.assertEqual(p.press(10.0), "boot")
        self.assertFalse(p.drive_ok)
        self.assertTrue(p.dark)                                          # ilk yarım saniye karanlık
        self.assertIsNone(p.tick(10.3))
        self.assertEqual(p.tick(10.5), "wake")                           # ışıklar uyanır
        self.assertFalse(p.dark)
        self.assertIsNone(p.tick(12.0))
        self.assertEqual(p.tick(13.25), "on")
        self.assertEqual((p.state, p.drive_ok, p.woke), ("on", True, True))
        self.assertEqual(p.press(20.0, v=2.0), "stopping")               # hareket hâlinde Durdur: önce aracı durdur
        self.assertFalse(p.drive_ok)
        self.assertIsNone(p.tick(20.5, v=1.0))
        self.assertEqual(p.tick(21.0, v=0.0), "shut")
        self.assertIsNone(p.tick(22.9))
        self.assertEqual(p.tick(23.0), "off")
        self.assertEqual(p.summary()["action"], "Başlat")

    def test_atlama_ve_gosterisiz_acilis(self):
        p = bm.PowerState(self.C, 0.0)
        p.press(1.0)
        self.assertEqual(p.press(1.2), "on")                             # açılışta ikinci basış: atla
        p.press(2.0)                                                     # dururken Durdur: doğrudan kapanış
        self.assertEqual(p.state, "shut")
        self.assertEqual(p.press(2.5), "boot")                           # kapanırken basılırsa yeniden açılır
        self.assertEqual(p.tick(2.6, gas=0.5), "on")                     # gaz verilirse gösteri atlanır
        q = bm.PowerState(dict(self.C, show=False), 0.0)
        self.assertEqual(q.press(1.0), "on")                             # gösteri kapalı: doğrudan açık
        self.assertTrue(q.woke)
        self.assertEqual(bm.PowerState(dict(self.C, start_locked=False), 0.0).state, "on")

    def test_kapaliyken_surus_kilitli_isiklar_kilit_nabzinda(self):
        k = Kurulum()
        k.cfg["power"]["start_locked"] = True
        pilot = bm.Pilot(k.cfg, bm.SimDrive(), k.link, bm.ParkArray(k.cfg, link=k.link), bm.Battery(None, k.cfg, True),
                         bm.Turbine(k.cfg, enabled=False))
        adim = lambda sn: k.ilerle(sn, her_adim=lambda t: pilot.update_zones(t))   # noqa: E731
        adim(1.5)
        pilot.armed_at = 0.0
        pilot.command("ws", 1.0, 0.4, False)
        self.assertEqual((pilot.out_t, pilot.out_s), (0.0, 0.0))         # kapalı: gaz da direksiyon da yok
        self.assertEqual(pilot.telemetry()["power"]["state"], "off")
        self.assertTrue(k.link.pi["flags"] & bm.PF_LOCKED)               # kartlar kilit görünümünde
        self.assertEqual(k.zones["F"].servo[0]["target"], 1000)          # kalkan inik
        self.assertEqual(k.zones["F"].lines[1], "KAPALI")
        kare = pilot.show.frame(100.0, {"v": 0.0, "t": 0.0, "s": 0.0, "boost": False, "head": False,
                                        "locked": pilot.locked or pilot.power.dark, "stage": "free", "battery": "ok",
                                        "park": False, "brake": False, "rear_dist": None, "beep": None, "vmax": 4.4})
        kilitli = pilot.show.frame(100.0, {"v": 0.0, "t": 0.0, "s": 0.0, "boost": False, "head": False, "locked": True,
                                           "stage": "free", "battery": "ok", "park": False, "brake": False,
                                           "rear_dist": None, "beep": None, "vmax": 4.4})
        self.assertEqual(kare, kilitli)                                  # ışıklar park / kilit nabzında
        # Burun kaputundaki ana düğme (kısa basış) panel düğmesiyle aynı durumu yönetir
        k.zones["F"].press("master", long=False)
        adim(0.2)
        self.assertEqual(pilot.power.state, "boot")
        pilot.toggle("power")                                            # panelden: atla
        self.assertEqual(pilot.power.state, "on")
        adim(0.5)
        pilot.armed_at = 0.0
        pilot.sonar.update()
        pilot.command("ws", 0.0, 0.0, False)                             # engel kalktı: önce gaz bırakılır
        pilot.command("ws", 1.0, 0.0, False)
        self.assertGreater(pilot.out_t, 0.1)
        self.assertFalse(k.link.pi["flags"] & bm.PF_LOCKED)
        self.assertEqual(k.zones["F"].servo[0]["target"], 0)


class Sarj(unittest.TestCase):
    C = dict(bm.DEFAULTS["can"]["charge"], state_file=None, settle_s=2.0)

    def test_evreler_ina226_dan(self):
        m = bm.ChargeMonitor(dict(self.C, limit_pct=100))
        self.assertIsNone(m.update(0.0, None))                           # fiş pimi tanımlı değil
        s = m.update(0.0, False, 11.4, 1.2)
        self.assertEqual((s["state"], s["plugged"], s["ring"]), ("none", False, "sönük"))
        s = m.update(1.0, True, 11.4, 0.9)                               # takıldı; akım araçtan dışarı (şarj cihazı kapalı)
        self.assertEqual((s["state"], s["ring"], s["text"]), ("connected", "aralıklı mavi", "bağlandı"))
        s = m.update(2.0, True, 11.7, -2.0)                              # şarj akımı (ana hat şöntünde eksi)
        self.assertEqual(s["state"], "connected")                        # 2 sn sürmeden değişmez
        s = m.update(4.1, True, 11.8, -2.0)
        self.assertEqual((s["state"], s["phase"], s["ring"]), ("charging", "cc", "yeşil nabız"))
        self.assertEqual(s["text"], "şarj oluyor · sabit akım")
        self.assertEqual(s["a"], 2.0)
        s = m.update(5.0, True, 12.55, -1.1)                             # gerilim tavana geldi: sabit gerilim
        self.assertEqual((s["state"], s["phase"]), ("charging", "cv"))
        self.assertEqual(s["text"], "şarj oluyor · sabit gerilim")
        s = m.update(6.0, True, 12.58, -0.05)                            # akım eşiğin altına indi
        self.assertEqual(s["state"], "charging")
        s = m.update(8.1, True, 12.58, -0.05)
        self.assertEqual((s["state"], s["ring"], s["text"]), ("full", "sabit yeşil", "doldu"))
        s = m.update(9.0, False, 12.5, 0.9)
        self.assertEqual(s["state"], "none")

    def test_hata_gerilim_hucre_sicaklik(self):
        for v, a, sic, parca in ((12.70, -0.5, 25.0, "gerilim yüksek"), (8.7, -1.0, 25.0, "hücre gerilimi düşük"),
                                 (11.8, -2.0, 47.0, "sıcaklık"), (11.8, -2.0, -2.0, "sıcaklık")):
            m = bm.ChargeMonitor(self.C)
            s = m.update(0.0, True, v, a, sic)
            self.assertEqual((s["state"], s["ring"]), ("fault", "yanıp sönen amber"), parca)
            self.assertIn(parca, s["text"])
        m = bm.ChargeMonitor(dict(self.C, limit_pct=100))
        self.assertEqual(m.update(0.0, True, 12.64, -0.5, 44.0)["state"], "charging")     # sınırın içinde

    def test_sinir_durustce_soyler(self):
        """Pi harici şarj cihazını durduramaz: sınıra gelince "fişi çek" der, halka sabit yeşile döner."""
        m = bm.ChargeMonitor(dict(self.C, limit_pct=80))
        s = m.update(0.0, True, 11.5, -2.0)
        self.assertEqual((s["state"], s["limit"], s["limits"]), ("charging", 80, [55, 80, 100]))
        self.assertLess(s["pct"], 80)
        s = m.update(1.0, True, 12.06, -2.0)                             # yüksüz 12,00 V = 4,00 V/hücre = %82
        self.assertGreaterEqual(s["pct"], 80)
        s = m.update(3.1, True, 12.06, -2.0)
        self.assertEqual((s["state"], s["ring"]), ("limit", "sabit yeşil"))
        self.assertEqual(s["text"], "sınıra ulaşıldı, fişi çek")
        self.assertTrue(s["plugged"])                                    # akım sürüyor, sürüş kilidi de
        self.assertTrue(m.set_limit(100))                                # sınır yükseltilirse şarja döner
        m.update(4.0, True, 12.06, -2.0)
        self.assertEqual(m.update(6.1, True, 12.06, -2.0)["state"], "charging")
        self.assertFalse(m.set_limit(70))                                # yalnız 55 / 80 / 100
        self.assertTrue(m.set_limit(55))
        self.assertEqual(m.update(6.2, True, 12.06, -2.0)["limit"], 55)

    def test_sinir_kalicidir(self):
        yol = os.path.join(PI, "tests", "_sarj_.json")
        try:
            m = bm.ChargeMonitor(dict(self.C, state_file=yol))
            self.assertEqual(m.limit, 80)
            m.set_limit(55)
            self.assertTrue(bm.disk.bosalt())                # yazma sürüş çevrimini bekletmesin diye arkada
            self.assertEqual(bm.ChargeMonitor(dict(self.C, state_file=yol)).limit, 55)
        finally:
            if os.path.exists(yol):
                os.remove(yol)

    def test_akim_olculemiyorsa(self):
        m = bm.ChargeMonitor(self.C)
        s = m.update(0.0, True)
        self.assertEqual((s["state"], s["note"], s["ring"]), ("connected", "akım ölçülemiyor", "aralıklı mavi"))

    def test_halka_ve_kapak_kartta(self):
        """Port halkası (ZONE_R, stop zincirinin ucu) ve kapak servosu (SRV3): renkler duruma göre, fiş takılıyken kapak kapanmaz."""
        k = Kurulum()
        k.cfg["can"]["charge"]["state_file"] = None
        k.link.charge_mon = bm.ChargeMonitor(dict(k.cfg["can"]["charge"], limit_pct=100))
        pilot = bm.Pilot(k.cfg, bm.SimDrive(), k.link, bm.ParkArray(k.cfg, link=k.link), bm.Battery(None, k.cfg, True),
                         bm.Turbine(k.cfg, enabled=False))
        guc = {"v": 11.6, "a": 0.9}

        def adim(sn):
            def her(t):
                pilot.battery.v, pilot.battery.a = guc["v"], guc["a"]
                pilot.update_zones(t)
            k.ilerle(sn, her_adim=her)
        arka = k.zones["R"]
        k.link.charge_sense.sim = {"present": False}
        adim(1.5)
        self.assertEqual(arka.ring, bm.CR_OFF)
        self.assertEqual(arka.servo[3]["target"], 0)                     # kapak kapalı
        self.assertTrue(pilot.set_flap(True))                            # panelden kapak aç
        arka.set_input("charge_door", True)
        adim(0.5)
        self.assertEqual(arka.servo[3]["target"], 1000)
        self.assertEqual(arka.ring, bm.CR_DOOR)                          # beyaz: kapak açık, fiş yok
        k.link.charge_sense.sim = {"present": True}
        adim(0.5)
        self.assertEqual(arka.ring, bm.CR_CONNECTED)                     # mavi
        self.assertEqual(pilot.telemetry()["charge"]["state"], "connected")
        pilot.command("ws", 1.0, 0.0, False)
        self.assertEqual(pilot.out_t, 0.0)                               # şarjda sürüş kilitli
        guc.update(v=11.9, a=-2.0)
        adim(2.6)
        self.assertEqual(arka.ring, bm.CR_CHARGING)                      # yeşil nabız
        self.assertFalse(pilot.set_flap(False))                          # fiş takılıyken kapak kapanmaz
        self.assertIn("kapanmaz", pilot.telemetry()["notice"])
        adim(0.3)
        self.assertEqual(arka.servo[3]["target"], 1000)
        guc.update(v=12.58, a=-0.04)
        adim(2.6)
        self.assertEqual(arka.ring, bm.CR_FULL)                          # sabit yeşil
        guc.update(v=12.72, a=-0.04)
        adim(2.6)
        self.assertEqual(arka.ring, bm.CR_FAULT)                         # amber
        self.assertIn("P-073", kodlar(k))
        k.pi_sus(3.5)                                                    # Pi sustu: halka kartın kendi kararına döner, kapak yerinde kalır
        self.assertEqual(arka.ring, bm.CR_DOOR)
        self.assertEqual(arka.servo[3]["pos"], 1000)
        k.link.charge_sense.sim = {"present": False}
        guc.update(v=12.5, a=0.9)
        adim(1.5)
        self.assertEqual(arka.ring, bm.CR_DOOR)
        self.assertTrue(pilot.set_flap(False))                           # fiş çekildi: kapak kapanır
        arka.set_input("charge_door", False)
        adim(0.5)
        self.assertEqual((arka.servo[3]["target"], arka.ring), (0, bm.CR_OFF))


if __name__ == "__main__":
    unittest.main()
