# -*- coding: utf-8 -*-
"""Pi ↔ GERÇEK bölge çekirdeği: aygıt yazılımının saf C++ çekirdeği (bolge/src) masaüstünde derlenir
(bolge/masaustu/bolge_sim.cpp) ve Pi tarafının ürettiği CAN kareleri ona verilir. Böylece Python benzetimi
(SimZone) değil, karta yüklenecek kodun kendisi sınanır: pikseller, veri çıkışı sırası, güvenli durum deseni,
servo darbeleri, ekran satırları. Derleyici yoksa bu dosyadaki testler atlanır."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

from tests.ortak import BOLGE, Saat, ayar, zifyr, surus

bm = zifyr()
CXX = shutil.which("clang++") or shutil.which("g++")


class CekirdekBus:
    """ZoneLink'in veri yolu arayüzü → bolge_sim süreci. Saat ms'ye çevrilip T komutuyla ilerletilir."""
    name = "çekirdek"

    def __init__(self, yol, t0):
        self.p = subprocess.Popen([yol], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.t0, self.rx, self.drop = t0, [], None

    def _cmd(self, satir):
        self.p.stdin.write(satir + "\n")
        self.p.stdin.flush()
        out = []
        while True:
            s = self.p.stdout.readline()
            if not s:
                raise RuntimeError("bolge_sim kapandı")
            s = s.rstrip("\n")
            if s == ".":
                break
            if s.startswith("F "):
                _, _, cid, *veri = s.split(" ")
                self.rx.append((int(cid, 16), bytes.fromhex(veri[0] if veri else "")))
            else:
                out.append(s)
        return out

    def send(self, cid, data):
        if not (self.drop and self.drop(cid, data)):
            self._cmd(f"C {cid:x} {bytes(data).hex()}")
        return True

    def tick(self, now):
        self._cmd(f"T {int(round((now - self.t0) * 1000))}")

    def recv(self, timeout=0.0):
        return self.rx.pop(0) if self.rx else None

    def pikseller(self):
        px, port = {}, {}
        for s in self._cmd("P"):
            a = s.split(" ")
            if a[0] == "PIX":
                px[a[1]] = bytes.fromhex(a[2] if len(a) > 2 else "")
            else:
                port[(a[1], int(a[2]))] = bytes.fromhex(a[3])
        return px, port

    def durum(self):
        out = {}
        for s in self._cmd("Q"):
            a = s.split(" ")
            out[a[1]] = {"state": int(a[2]), "flags": int(a[3]), "lock": int(a[4]), "no": int(a[5]), "led_mode": int(a[6]),
                         "drive_en": a[7] == "1", "fan": int(a[8]), "servo": [tuple(int(x) for x in v.split(":")) for v in a[9:]]}
        return out

    def ekran(self):
        return [s.split(" ", 2)[2] if s.count(" ") >= 2 else "" for s in self._cmd("D")]

    def kodlar(self):
        return {(a[1], a[2]): int(a[3]) for a in (s.split(" ") for s in self._cmd("X"))}

    def close(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            self.p.wait(2)
        self.p.stdout.close()


@unittest.skipUnless(CXX, "C++ derleyicisi yok (clang++ / g++)")
class GercekCekirdek(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="bolge_")
        cls.sim = os.path.join(cls.tmp, "bolge_sim")
        for kaynak, hedef in (("bolge_sim.cpp", cls.sim), ("test_cekirdek.cpp", os.path.join(cls.tmp, "test_cekirdek"))):
            r = subprocess.run([CXX, "-std=c++11", "-Wall", "-Wextra", "-Werror", "-O1", "-o", hedef, os.path.join(BOLGE, "masaustu", kaynak)],
                               capture_output=True, text=True)
            if r.returncode:
                raise AssertionError(f"{kaynak} derlenemedi:\n{r.stderr}")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        _, self.cfg = ayar()
        self.show = bm.LightShow(self.cfg)
        self.saat = Saat()
        self.bus = CekirdekBus(self.sim, self.saat.t)
        self.addCleanup(self.bus.close)
        self.link = bm.ZoneLink(self.cfg, self.show.lens, bus=self.bus, clock=self.saat, thread=False)
        self.link.set_state(armed=True)

    def ilerle(self, sn, adim=0.005):
        for _ in range(int(round(sn / adim))):
            self.saat.t += adim
            self.link.step(self.saat.t)

    def pi_sus(self, sn):
        self.saat.t += sn
        self.bus.tick(self.saat.t)

    def test_cekirdegin_kendi_birim_testleri(self):
        r = subprocess.run([os.path.join(self.tmp, "test_cekirdek")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:])
        self.assertIn(" 0 hata", r.stdout)

    def test_esleme_ve_harita_ozeti(self):
        self.ilerle(1.0)
        d = self.bus.durum()
        for zl in "FMR":
            self.assertEqual(d[zl]["state"], bm.ZS_RUN, zl)
            self.assertTrue(self.link.z[zl]["paired"])
            self.assertIsNone(self.link.z[zl]["reject"])                 # çekirdeğin mapCrc()'si Pi'nin hesabıyla aynı
            self.assertEqual(self.link.z[zl]["caps"]["crc"], self.link.map.crc(zl))
            self.assertEqual(self.link.z[zl]["caps"]["px"], self.link.map.count[zl])
        self.assertTrue(d["M"]["drive_en"] and not d["F"]["drive_en"])
        self.assertEqual(self.link.drive_lock(), [])

    def test_kare_piksel_piksel_ve_cikis_sirasi(self):
        self.ilerle(1.0)
        sahneler = [{"v": 0.0}, {"v": 2.4, "t": 0.5, "head": True}, {"v": 4.0, "t": 0.9, "boost": True}, {"v": 0.6, "t": 0.2, "s": 0.8},
                    {"v": 1.5, "t": 0.3, "stage": "brake", "brake": True}, {"locked": True}]
        for i, sahne in enumerate(sahneler):
            for _ in range(12):
                kare = self.show.encode(surus(bm, self.show, self.saat.t, **sahne))
                self.link.show(kare)
                self.ilerle(1 / 30)
            self.ilerle(0.25)
            px, port = self.bus.pikseller()
            self.assertEqual(self.link.map.join(px), kare, f"sahne {i}")
            for zl in "FMR":                                             # veri çıkışlarındaki şerit sırası Pi'nin hesabıyla aynı
                for p, veri in self.link.map.ports(zl, px[zl]).items():
                    self.assertEqual(port[(zl, p)], veri, f"{zl} çıkış {p}")
        # ESP32 yoluyla aynı baytlar: zincir 0 = ön kartın çıkışı, zincir 1 = orta 0, zincir 3 = arka 2
        self.assertEqual(port[("F", 0)], kare[:210])
        self.assertEqual(port[("M", 0)], kare[210:378])
        self.assertEqual(port[("R", 0)], kare[714:])
        self.assertEqual(port[("R", 2)], b"".join(kare[3 * i:3 * i + 3] for i in range(201, 181, -1)))   # sağ yüzgeç sondan beslenir
        d = self.bus.durum()
        self.assertTrue(all(not d[z]["flags"] & bm.ZF_NEED_KEY for z in "FMR"))
        self.assertTrue(all(self.link.z[z]["led"]["bad"] == 0 for z in "FMR"))

    def test_kayip_karede_toparlanir(self):
        self.ilerle(1.0)
        import random
        rnd = random.Random(9)
        sayac = {"n": 0}

        def dusur(cid, data):
            if cid in (bm.ID_LED_DATA + 2, bm.ID_LED_SYNC):
                sayac["n"] += 1
                return sayac["n"] % 9 == 0
            return False

        self.bus.drop = dusur
        for _ in range(20):
            kare = bytes(rnd.randrange(256) for _ in range(864))
            self.link.show(kare)
            self.ilerle(0.07)
        self.bus.drop = None
        self.ilerle(0.6)
        px, _ = self.bus.pikseller()
        self.assertEqual(self.link.map.join(px), kare)
        self.assertGreater(self.link.z["M"]["led"]["bad"], 0)

    def test_pi_susunca_guvenli_durum(self):
        self.ilerle(1.0)
        self.link.show(bytes([200, 0, 0]) * 288)
        self.link.servo("fin", 0.8)
        self.link.servo("airbrake", 1.0)
        self.ilerle(1.0)
        d = self.bus.durum()
        self.assertEqual(d["R"]["servo"][:3], [(2000, 1000), (1800, 800), (1800, 800)])   # SRV0 hava freni, SRV1 / SRV2 yüzgeçler
        self.pi_sus(0.5)
        self.assertEqual(self.bus.durum()["R"]["state"], bm.ZS_RUN)
        self.pi_sus(0.2)
        d = self.bus.durum()
        for zl in "FMR":
            self.assertEqual(d[zl]["state"], bm.ZS_SAFE, zl)
        self.assertFalse(d["M"]["drive_en"])
        px, _ = self.bus.pikseller()
        self.assertEqual(px["F"][:3], bytes([38, 34, 30]))               # V bandı beyaz %15
        self.assertEqual(px["M"], bytes(384))                            # kaput ve yanlar sönük
        self.assertEqual(px["R"][150:], bytes(120))                      # yüzgeçler sönük
        self.assertEqual(px["R"][:3], bytes([64, 2, 0]))                 # stop kırmızı %25
        intake = {px["F"][156:159]}
        self.pi_sus(0.5)
        intake.add(self.bus.pikseller()[0]["F"][156:159])
        self.assertEqual(intake, {bytes(3), bytes([255, 96, 0])})        # hava girişi amber, 1 Hz yanıp söner
        self.pi_sus(2.0)
        d = self.bus.durum()
        self.assertEqual(d["R"]["servo"][:3], [(0, 0), (1000, 0), (1000, 0)])  # hava freni kapalı ve serbest, yüzgeçler parkta tutulur
        self.assertEqual(self.bus.kodlar()[("F", "U-022")] & 1, 1)
        ekran = self.bus.ekran()
        self.assertEqual(ekran[1], "GÜVENLİ DURUM")
        self.assertEqual(ekran[3], "U-022 Pİ YANIT VERMİYOR")
        # Pi döner
        self.ilerle(0.6)
        d = self.bus.durum()
        self.assertTrue(all(d[z]["state"] == bm.ZS_RUN for z in "FMR"))
        px, _ = self.bus.pikseller()
        self.assertEqual(self.link.map.join(px), bytes([200, 0, 0]) * 288)
        self.assertEqual(self.bus.kodlar()[("F", "U-022")] & 1, 0)
        self.assertNotIn("U-022", {x["code"] for x in self.link.dtc_list()})

    def test_girisler_kodlar_ekran(self):
        self.bus._cmd("S 1 0 365")
        self.bus._cmd("S 2 0 480")
        self.bus._cmd("S 3 0 390")
        self.ilerle(1.5)
        self.assertEqual(self.link.dtc_list(), [])
        s = self.link.summary()
        self.assertEqual([z["temp"] for z in s["zones"]], [36.5, 48.0, 39.0])
        self.assertGreater(s["zones"][1]["fan"], 30)
        self.assertEqual(s["zones"][0]["fan"], 0)
        self.bus._cmd("I 1 2 1")                                         # burun kaputu açıldı
        self.bus._cmd("I 3 6 1")                                         # şarj kapağı açıldı: bilgi kodu, kilit yok
        self.ilerle(1.5)
        kod = {d["code"] for d in self.link.dtc_list()}
        self.assertEqual(kod, {"B-062", "B-064"})
        self.assertEqual(self.link.drive_lock(), ["burun kaputu açık (ön)"])
        self.assertTrue(any(e["input"] == "nose_hood" and e["value"] == 1 for e in self.link.pop_events()))
        self.link.display(["11,4 V  %78", "SÜRÜŞ KİLİTLİ", "BURUN KAPUTU AÇIK (ÖN)", "B-062 Burun kaputu açık: sürüş kilitli"])
        self.ilerle(0.5)
        ekran = self.bus.ekran()
        self.assertEqual(ekran[:3], ["11,4 V  %78", "SÜRÜŞ KİLİTLİ", "BURUN KAPUTU AÇIK (ÖN)"])
        self.assertTrue("B-062 Burun kaputu açık: sürüş kilitli".startswith(ekran[3]) and len(ekran[3]) > 20)
        self.bus._cmd("I 1 2 0")
        self.bus._cmd("I 3 6 0")
        self.ilerle(1.5)
        self.assertEqual(self.link.drive_lock(), [])
        self.assertEqual(self.link.dtc_list(), [])
        # ana anahtar düğmesi 2 sn
        self.bus._cmd("I 1 0 1")
        self.ilerle(2.2)
        self.assertTrue(any(e["input"] == "master" and e["value"] == 2 for e in self.link.pop_events()))

    def test_fanlar_birbirini_duyar(self):
        """Hava farkı (arka çıkış − orta giriş) ve Pi'nin tam güç isteği gerçek çekirdekte fanları açıyor mu?"""
        self.ilerle(0.5)                                                # eşleşme: hava değerleri sht40 opsiyonu bildirilince alınır
        for komut in ("S 1 0 300", "S 2 0 350", "S 3 0 320", "S 2 2 270", "S 3 2 300", "R 2 0 2400", "R 3 0 2400"):
            self.bus._cmd(komut)
        self.ilerle(2.5)
        s = self.link.summary()
        self.assertEqual([z["fan"] for z in s["zones"]], [0, 0, 0])      # fark 3 °C: fanlar durur
        self.assertEqual((s["zones"][1]["air"], s["zones"][2]["air"]), (27.0, 30.0))
        self.assertEqual((s["zones"][0]["rpm"], s["zones"][1]["rpm"]), ([], [2400]))
        self.bus._cmd("S 3 2 350")                                       # fark 8 °C
        self.ilerle(2.5)
        s = self.link.summary()
        self.assertEqual((s["zones"][1]["fan"], s["zones"][2]["fan"]), (65, 65))
        self.bus._cmd("S 3 2 285")                                       # fark 1,5 °C: kapanır
        self.ilerle(2.5)
        self.assertEqual(self.link.summary()["zones"][1]["fan"], 0)
        self.link.fan_boost = True                                       # Pi > 70 °C
        self.ilerle(1.5)
        self.assertEqual([z["fan"] for z in self.link.summary()["zones"]], [0, 100, 100])   # ön kartta fan yok
        self.link.fan_boost = False
        self.bus._cmd("S 3 2 350")                                       # fanlar %65'te dönerken…
        self.bus._cmd("R 3 0 0")                                         # …arka kartın fanı durdu
        self.ilerle(6.0)
        s = self.link.summary()
        self.assertTrue(s["zones"][2]["fan_fault"])
        self.assertIn("P-069", {d["code"] for d in s["dtc"]})
        self.assertEqual(s["zones"][1]["fan"], 100)                      # emiş fanı tam güce çıkar

    def test_park_olcumu_gercek_cekirdekten(self):
        """Gerçek çekirdeğin PARK_DIST / PARK_STAT / PANEL_STAT kareleri Pi tarafında doğru çözülüyor mu?"""
        park = bm.ParkArray(self.cfg, link=self.link)
        for komut in ("S 1 0 200", "S 2 0 200", "S 3 0 200"):            # kart sıcaklığı 20 °C (ses hızı buna göre)
            self.bus._cmd(komut)
        self.ilerle(1.5)
        park.update()
        self.assertEqual({u["st"] for u in park.units.values()}, {"clear"})
        self.assertEqual(self.link.dtc_list(), [])
        self.assertEqual(self.link.drive_lock(), [])
        self.assertEqual(self.link.z["F"]["park_stat"]["ok"], 0x0F)
        self.bus._cmd("K 1 1 2915 700")                                  # F2: 2915 µs yankı ≈ 50 cm
        self.bus._cmd("K 3 3 0 2600")                                    # R4: çınlama uzun → çok yakın
        self.bus._cmd("K 2 2 0 0")                                       # SRR: dönüştürücü yanıt vermiyor
        self.ilerle(0.6)
        park.update()
        u = park.units
        self.assertEqual(u["F2"]["st"], "ok")
        self.assertAlmostEqual(u["F2"]["d"], 0.50, delta=0.01)
        self.assertEqual((u["R4"]["st"], u["SRR"]["st"], u["SFL"]["st"]), ("near", "fault", "clear"))
        self.assertEqual({d["code"] for d in self.link.dtc_list()}, {"C-067"})
        self.assertEqual(self.link.drive_lock(), [])
        self.bus._cmd("K 2 2 0 700")
        self.bus._cmd("N 3 17 18")                                       # arka tampon sol paneli (K_RL) takılı değil
        self.ilerle(1.5)
        park.update()
        self.assertEqual((u["R1"]["st"], u["R2"]["st"], u["R3"]["st"]), ("absent", "absent", "clear"))
        self.assertEqual({d["code"] for d in self.link.dtc_list()}, {"B-067"})
        self.assertEqual(self.link.panels_missing(), [("R", "K_RL", "arka tampon sol")])
        # Dilimler Pi saatinden: üç kart aynı anda aynı dilimde
        dilim = [int(x.split(" ")[2]) for x in self.bus._cmd("G") if x.startswith("PARK")]
        self.assertEqual(len(set(dilim)), 1)
        # Pi susunca ölçüm durur; Pi tarafı bunu zaman aşımı değil "kart yok" olarak görür
        self.pi_sus(1.0)
        self.assertEqual(self.bus.durum()["F"]["state"], bm.ZS_SAFE)

    def test_kit_gercek_cekirdekten(self):
        """Arka kartın kit tanıma pedleri: çekirdeğin PANEL_STAT 3. baytı Pi'de kit adına dönüyor mu? Kodlar iki yanda aynı mı?"""
        with open(os.path.join(os.path.dirname(os.path.abspath(bm.__file__)), "bolge", "src", "protokol.h"), encoding="utf-8") as f:
            metin = f.read()
        for komut in ("S 1 0 200", "S 2 0 200", "S 3 0 200"):
            self.bus._cmd(komut)
        kod = dict(re.findall(r"KIT_(\w+) = (\d)", re.search(r"enum Kit[^{]*\{([^}]*)\}", metin).group(1)))
        self.assertEqual([k.lower() for k, _ in sorted(kod.items(), key=lambda x: int(x[1]))], list(bm.KIT_KOD))
        self.assertEqual(int(re.search(r"KITF_OKUNDU = (0x[0-9A-Fa-f]+)", metin).group(1), 16), bm.KITF_OKUNDU)
        self.ilerle(1.5)
        self.assertIsNone(self.link.kit_okunan())                        # ped yok (hazır kart): kit bildirilmez
        for uclar, ad in ((0, "yok"), (1, "guc"), (2, "hiz"), (3, "gizlilik"), (0, "yok")):
            self.bus._cmd(f"E 3 {uclar}")
            self.ilerle(0.3)
            if ad != "yok":
                self.assertNotEqual(self.link.kit_okunan(), ad)          # karar süresi dolmadan kabul edilmez
            self.ilerle(0.5)
            self.assertEqual(self.link.kit_okunan(), ad)
        self.bus._cmd("E 1 3")                                           # ön kartın yazdığı kit baytına bakılmaz
        self.bus._cmd("E 3 -1")
        self.ilerle(1.5)
        self.assertIsNone(self.link.kit_okunan())
        self.assertEqual(self.link.dtc_list(), [])
        self.assertEqual(self.link.drive_lock(), [])

    def test_sarj_halkasi_ve_kapak_gercek_cekirdekte(self):
        halka = lambda: int([x for x in self.bus._cmd("G") if x.startswith("RING")][0].split(" ")[1])   # noqa: E731
        self.link.charge_sense.sim = {"present": False}
        self.link.servo("charge_flap", 1.0)
        self.ilerle(1.5)
        self.assertEqual(halka(), bm.CR_OFF)
        self.assertEqual(self.bus.durum()["R"]["servo"][3][1], 1000)      # SRV3 açık
        self.link.charge_sense.sim = {"present": True}
        self.link.feed_power(11.8, -2.0)
        self.ilerle(0.6)
        self.assertEqual(halka(), bm.CR_CHARGING)
        self.link.feed_power(12.58, -0.03)
        self.ilerle(2.6)
        self.assertEqual(halka(), bm.CR_FULL)
        self.pi_sus(1.5)                                                 # Pi sustu: kapak olduğu yerde kalır
        self.assertEqual(self.bus.durum()["R"]["servo"][3][1], 1000)
        self.assertEqual(self.bus.durum()["R"]["servo"][0][1], 0)
        self.pi_sus(3.0)                                                 # halka komutu 3 sn ömürlü
        self.assertEqual(halka(), bm.CR_OFF)

    def test_duzgun_kapanis(self):
        self.ilerle(1.0)
        self.link.show(bytes([90, 90, 90]) * 288)
        self.ilerle(0.3)
        self.link.close()
        self.pi_sus(2.0)
        d = self.bus.durum()
        self.assertTrue(all(d[z]["state"] == bm.ZS_BLACKOUT for z in "FMR"))
        px, _ = self.bus.pikseller()
        self.assertEqual(self.link.map.join(px), bytes(864))
        self.assertFalse(d["M"]["drive_en"])
        self.assertNotIn(("F", "U-022"), {k for k, v in self.bus.kodlar().items() if v & 1})


if __name__ == "__main__":
    unittest.main()
