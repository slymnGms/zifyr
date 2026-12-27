# -*- coding: utf-8 -*-
"""ANA KART köprüsü ve opsiyonlar. EspBridge'in ürettiği baytlar gerçek C++ çekirdeğine (bolge/masaustu/kopru_sim.cpp) gider,
onun baytları geri okunur; CAN tarafında ön ve arka kart benzetimi (SimZone) vardır."""
import contextlib
import io
import math
import os
import re
import shutil
import subprocess
import tempfile
import types
import unittest

from tests.ortak import BOLGE, PI, Kurulum, Saat, ayar, zifyr

bm = zifyr()
CXX = shutil.which("clang++") or shutil.which("g++")
KAPALI, NOTR, ACIK = 0, 1, 2


class Kart:
    """Seri port gibi davranır (write); T komutu kartı yürütür."""

    def __init__(self, yol, saat):
        self.p = subprocess.Popen([yol], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.saat, self.t0 = saat, saat.t
        self.usb, self.wire, self.s, self.kesik = b"", [], (0,) * 8, False

    def cmd(self, satir):
        self.p.stdin.write(satir + "\n")
        self.p.stdin.flush()
        while (s := self.p.stdout.readline().rstrip("\n")) != ".":
            if not s:
                raise RuntimeError("kopru_sim kapandı")
            a = s.split(" ")
            if a[0] == "U":
                self.usb += bytes.fromhex(a[1])
            elif a[0] == "W":
                self.wire.append((int(a[1], 16), bytes.fromhex(a[2])))
            else:
                self.s = tuple(int(x) for x in a[1:])

    def write(self, veri):
        if not self.kesik:
            self.cmd("B " + bytes(veri).hex())

    def close(self):
        self.p.stdin.close()
        self.p.wait(5)
        self.p.stdout.close()


@unittest.skipUnless(CXX, "C++ derleyicisi yok")
class Kopru(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kopru")
        cls.yol = os.path.join(cls.tmp, "kopru_sim")
        subprocess.run([CXX, "-std=c++11", "-Wall", "-Wextra", "-Werror", "-O1", "-o", cls.yol, os.path.join(BOLGE, "masaustu", "kopru_sim.cpp")], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def kur(self, opsiyon=False):
        _, self.cfg = ayar(opsiyon)
        self.saat = Saat()
        self.kart = Kart(self.yol, self.saat)
        self.addCleanup(self.kart.close)
        self.b = bm.EspBridge(self.cfg, clock=self.saat, thread=False)
        self.b.ser = self.kart
        show = bm.LightShow(self.cfg)
        self.link = bm.ZoneLink(self.cfg, show.lens, bus=self.b, clock=self.saat, thread=False)
        self.link.set_state(armed=True)
        self.zones = {z.zone: z for z in bm.LoopBus.with_zones(self.link.map).zones if z.zone != "M"}
        self.wire = []
        self.gaz = None                                      # None: Pilot susuyor
        self.pi = True

    def ilerle(self, sn, adim=0.01):
        for _ in range(int(round(sn / adim))):
            self.saat.t += adim
            if self.pi:
                if self.gaz is not None:
                    self.b.pulse_us(self.cfg["pca_channels"]["steer"], 1600)
                    self.b.pulse_us(self.cfg["pca_channels"]["esc"], self.gaz)
                self.link.step(self.saat.t)
            self.kart.cmd(f"T {int(round((self.saat.t - self.kart.t0) * 1000))}")
            for cid, d in self.kart.wire:
                self.wire.append((cid, d))
                for z in self.zones.values():
                    z.on_frame(cid, d, self.saat.t)
            self.kart.wire = []
            for z in self.zones.values():
                z.tick(self.saat.t)
                for cid, d in z.tx:
                    self.kart.cmd(f"C {cid:x} {bytes(d).hex()}")
                z.tx = []
            self.b.feed(self.kart.usb)
            self.kart.usb = b""

    def test_cerceve_iki_dilde_ayni(self):
        for veri in (b"", b"\0", b"\0\0", bytes(range(1, 255)), bytes(range(1, 255)) + b"\0", bytes(240), bytes([7] * 243), os.urandom(200)):
            k = bm.cobs_encode(veri)
            self.assertNotIn(0, k)
            self.assertEqual(bm.cobs_decode(k), veri)
        self.assertIsNone(bm.cobs_decode(b"\x05ab"))
        with open(os.path.join(BOLGE, "src", "kopru.h"), encoding="utf-8") as f:
            metin = f.read()
        for ad, v in re.findall(r"\b(KP_(?:CAN|SURUS|KAPAT|KIM|CAN_UP|NAV|NMEA|GUC|DURUM)) = 0x(\w+)", metin):
            self.assertEqual(getattr(bm, ad), int(v, 16), ad)
        self.kur()
        gelen = []
        self.b.on_nmea = gelen.append
        self.kart.cmd("M $GPGGA,1,2*00")
        self.kart.cmd("T 5")
        self.b.feed(b"\x33bozuk\0" + self.kart.usb[:3])                 # bozuk paket ve bölünmüş akış
        self.b.feed(self.kart.usb[3:])
        self.assertEqual((gelen, self.b.bad), (["$GPGGA,1,2*00"], 1))

    def test_uc_bolge_eslesir_orta_led_hatta_cikmaz(self):
        self.kur()
        self.gaz = 1500
        self.ilerle(1.0)
        for k in range(12):
            self.link.show(bytes([20 * k, 40, 200 - k]) * 288)
            self.ilerle(0.05)
        s = self.link.summary()
        self.assertTrue(s["ok"] and s["kopru"])
        self.assertEqual([z["online"] for z in s["zones"]], [True] * 3)
        self.assertEqual(self.link.drive_lock(), [])
        self.assertEqual([d for d in s["dtc"] if not d["code"].startswith("C-06")], [])   # benzetimde yan sensör yankısı yok
        kimler = {cid for cid, _ in self.wire}
        self.assertTrue({bm.ID_LED_DATA | 1, bm.ID_LED_DATA | 3, bm.ID_THERMAL | 2} <= kimler)
        self.assertEqual({c for c in kimler if c & 7 == 2}, {bm.ID_THERMAL | 2})
        self.assertEqual(self.zones["R"].shown[:3], bytes([220, 40, 189]))
        self.assertEqual((self.b.status[1]["dropped"], self.b.status[1]["bad"], self.b.bad), (0, 0, 0))

    def test_pi_susarsa_gaz_kesilir(self):
        self.kur()
        self.gaz = 1500
        self.ilerle(4.0)
        self.assertEqual(self.kart.s[:4], (ACIK, 1, 1600, 1500))
        self.gaz = 1750
        self.ilerle(0.1)
        self.assertEqual(self.kart.s[3], 1750)
        for sustur in ("pilot", "pi", "kablo"):              # yalnız sürüş çevrimi takıldı · Pi çöktü · USB çıktı
            with self.subTest(sustur):
                self.gaz = 1750
                self.ilerle(0.1)
                if sustur == "pilot":
                    self.gaz = None
                elif sustur == "pi":
                    self.pi = False
                else:
                    self.kart.kesik = True
                self.ilerle(0.28)
                self.assertEqual(self.kart.s[1], 1)
                self.ilerle(0.06)
                self.assertEqual(self.kart.s[3], 1500)       # 300 ms: nötr
                self.ilerle(0.32)
                self.assertEqual(self.kart.s[:4], (KAPALI, 0, 0, 0))   # 600 ms: DRIVE_EN kapalı, darbe yok
                self.pi, self.kart.kesik, self.gaz = True, False, 1750
                self.ilerle(2.5)
                self.assertEqual((self.kart.s[0], self.kart.s[3]), (NOTR, 1500))   # basılı gazla dönüş: açılmaz
                self.gaz = 1500
                self.ilerle(2.5)
                self.assertEqual(self.kart.s[0], ACIK)

    def test_acil_durdurma_ve_sarj_fisi(self):
        self.kur()
        self.gaz = 1500
        self.ilerle(4.0)
        self.link.emergency_stop(2)
        self.ilerle(0.1)
        self.assertEqual(self.kart.s[1], 0)
        self.assertTrue(any(cid == bm.ID_ESTOP for cid, _ in self.wire))
        self.link.clear_estop()
        self.ilerle(3.0)
        self.assertEqual(self.kart.s[1], 1)
        self.kart.cmd("F 1")
        self.ilerle(0.05)
        self.assertEqual(self.kart.s[1], 0)

    def test_kapanis_gazi_hemen_keser(self):
        self.kur()
        self.gaz = 1500
        self.ilerle(4.0)
        self.gaz = None
        self.b.off_all()
        self.ilerle(0.02)
        self.assertEqual(self.kart.s[:2], (KAPALI, 0))

    def olc(self, hucre=(3.8, 3.8, 3.8), oran=0.5, fis=1):
        """ADS1115 ham: B1 ÷2, B2 ÷4, B+ ÷5 (0,125 mV adım); NTC oranı 3,3 V'a göre."""
        t = [sum(hucre[:k + 1]) for k in range(3)]
        ham = [round(v / m * 8000) for v, m in zip(t, (2, 4, 5))] + [round(oran * 26400)]
        self.kart.cmd(f"F {fis}")
        self.kart.cmd(f"G 1 1 400 {round(t[2] / 0.00125)} {' '.join(map(str, ham))}")
        self.ilerle(0.05)

    def test_guc_olcumu_ve_sarj_vetosu(self):
        self.kur()
        self.olc(hucre=(3.70, 3.80, 3.90))
        self.assertAlmostEqual(self.b.volts(), 11.4, places=2)
        self.assertAlmostEqual(self.b.amps(), 2.0, places=3)
        for a, c in zip(self.b.cells(), (3.7, 3.8, 3.9)):
            self.assertAlmostEqual(a, c, places=2)
        self.assertAlmostEqual(self.b.batt_temp(), 25.0, places=1)
        self.assertEqual((self.b.charge_present(), self.b.charge_cut(), self.kart.s[4]), (True, False, 0))
        self.olc(oran=0.27)                                  # ≈ 49 °C
        self.assertGreater(self.b.batt_temp(), 45)
        self.assertEqual((self.b.charge_cut(), self.kart.s[4]), (True, 1))
        self.olc()
        self.assertFalse(self.b.charge_cut())
        self.olc(oran=0.999)                                 # NTC kopuk: şarj kesilir
        self.assertIsNone(self.b.batt_temp())
        self.assertTrue(self.b.charge_cut())
        self.olc(hucre=(4.0, 4.3, 4.0))
        self.assertTrue(self.b.charge_cut())
        mon = bm.ChargeMonitor(dict(self.cfg["can"]["charge"], state_file=None))
        s = mon.update(0, True, 12.3, -1.0, temp=25, cells=self.b.cells(), cut=True)
        self.assertEqual(s["state"], "fault")
        self.assertIn("4,30", s["text"] + str(s))
        # Pil izleme en zayıf hücreyi temel alır
        self.olc(hucre=(3.9, 3.3, 3.9), fis=0)
        bat = bm.Battery(self.b, self.cfg, False)
        bat.update(1.0)
        self.assertAlmostEqual(min(bat.summary()["cells"]), 3.3, places=2)
        self.assertLess(bat.pct, 20)
        self.saat.t += 2.0                                   # veri bayatladı
        with self.assertRaises(OSError):
            self.b.volts()
        self.assertIsNone(self.b.charge_present())

    def test_nav(self):
        self.kur()
        nav = bm.BridgeNav(self.cfg, self.b)
        for k in range(300):
            self.kart.cmd(f"N 1 0 0 8192 65 0 0 {k // 5 + 2} 50000 {(k % 5) * 10000}")
            self.ilerle(0.01)
        s = nav.summary()
        self.assertAlmostEqual(s["pitch"], 0.0, places=1)
        self.assertAlmostEqual(nav.wheel_speed(), 20 * nav.step, delta=0.02)    # 20 darbe/sn
        self.assertAlmostEqual(s["odo"], 59 * nav.step, delta=0.1)
        self.kart.cmd("N 0 0 0 0 0 0 0 1 0 900000")          # kart yeniden başladı, IMU kopuk
        self.ilerle(0.06)
        self.assertEqual(nav.wheel_speed(), 0.0)
        self.assertGreaterEqual(nav.summary()["odo"], 59 * nav.step - 0.1)
        self.assertNotIn("pitch", nav.parts)

    def guc_karti(self, acik=False, esc_p=True, alti_v=True):
        g = (bm.TG_ESC_ACIK if acik else 0) | (bm.TG_ESC_P if esc_p else 0) | (bm.TG_6V if alti_v else 0)
        self.kart.cmd(f"E 1 {g:x}")

    def test_esc_sabitleri_iki_dilde_ayni(self):
        with open(os.path.join(BOLGE, "src", "escac.h"), encoding="utf-8") as f:
            metin = f.read()
        for ad, v in re.findall(r"\b(ED_\w+) = (\d)", metin):
            self.assertEqual(getattr(bm, ad), int(v), ad)
        for ad, v in re.findall(r"\b(TG_\w+) = 0x(\w+)", metin):
            self.assertEqual(getattr(bm, ad), int(v, 16), ad)
        self.assertEqual(bm.ESC_DENEME, int(re.search(r"ESC_DENEME = (\d)", metin).group(1)))

    def test_esc_acilir_sonra_gaz_verilir(self):
        """Güç kartı var, ESC kapalı: izin gelince röle 0,3 sn basar; ESC açılmadan ve 2 sn nötr geçmeden gaz gitmez."""
        self.kur()
        self.guc_karti()
        self.gaz = 1500
        self.ilerle(3.0)
        self.assertEqual((self.b.esc(), self.kart.s[7] & 0x20), (bm.ED_KAPALI, 0))   # Pi izin vermedi: basılmaz
        self.assertIn("motor sürücüsü açılıyor", self.link.drive_lock())
        self.b.esc_ac = True
        basili = 0
        for _ in range(100):
            self.ilerle(0.01)
            basili += bool(self.kart.s[7] & 0x20)
        self.assertTrue(28 <= basili <= 32, basili)
        self.guc_karti(acik=True)
        self.gaz = 1700
        self.ilerle(3.0)
        self.assertEqual((self.kart.s[0], self.kart.s[3]), (NOTR, 1500))             # basılı gazla başlamaz
        self.gaz = 1500
        self.ilerle(2.3)
        self.gaz = 1700
        self.ilerle(0.1)
        self.assertEqual((self.kart.s[0], self.kart.s[3], self.b.esc()), (ACIK, 1700, bm.ED_ACIK))
        self.assertFalse([x for x in self.link.drive_lock() if "motor" in x])
        self.guc_karti(acik=False)                                                    # ESC sürüşte kapandı
        self.ilerle(0.3)
        self.assertEqual((self.kart.s[3], self.b.esc()), (1500, bm.ED_KAPANDI))
        self.assertIn("P-030", [d["code"] for d in self.link.dtc_list()])

    def pilot(self):
        nav = bm.BridgeNav(self.cfg, self.b)
        p = bm.Pilot(self.cfg, bm.CarDrive(self.b, self.cfg), self.link, bm.ParkArray(self.cfg, sim=True), bm.Battery(None, self.cfg, True),
                     bm.Turbine(self.cfg, enabled=False), nav)
        p.armed_at, p.assist = 0.0, False                    # Pi'nin kendi beklemesi bitmiş
        return p

    def sur(self, p, sn, t):
        """Pilot kartı sn boyunca t gazıyla sürer (kol gibi, 50 Hz)."""
        for _ in range(int(round(sn / 0.02))):
            p.command("pad", t, 0.0, False)
            self.ilerle(0.02)

    def test_kart_notr_beklerken_engel_gorunur(self):
        """ESC açık, Pi hazır ama kart 2 sn'lik nötr beklemesinde: panel nedeni gösterir, sonra 'önce gazı bırak' der."""
        self.kur()
        self.guc_karti()
        self.b.esc_ac = True
        p = self.pilot()
        self.sur(p, 1.5, 0.0)
        self.guc_karti(acik=True)
        self.sur(p, 0.5, 0.0)
        self.assertEqual((self.kart.s[0], self.b.esc()), (NOTR, bm.ED_ACIK))
        self.assertEqual(self.link.drive_lock(), [])
        self.sur(p, 0.3, 0.9)
        d = p.telemetry()
        self.assertEqual((d["block"], d["armed"], d["release"], d["throttle"]), ("motor sürücüsü hazırlanıyor", False, False, 0))
        self.sur(p, 2.3, 0.9)                                # gaz basılı kaldı: Pi nötr yolladığı için bekleme yine biter
        d = p.telemetry()
        self.assertEqual((self.kart.s[0], self.kart.s[3]), (ACIK, 1500))
        self.assertEqual((d["block"], d["armed"], d["release"]), (None, True, True))
        self.sur(p, 0.1, 0.0)
        self.sur(p, 0.1, 0.9)
        self.assertGreater(self.kart.s[3], 1520)

    def test_kapanis_baslayinca_kol_da_gaz_veremez(self):
        self.kur()
        self.b.esc_ac = True
        p = self.pilot()
        self.sur(p, 3.0, 0.0)
        self.sur(p, 0.2, 0.9)
        self.assertGreater(self.kart.s[3], 1520)
        hw = bm.Hardware.__new__(bm.Hardware)
        hw.drive, hw.bridge = p.drive, self.b
        p.kapaniyor = True                                   # build_app → gaz_kes
        hw.gaz_kes()
        self.ilerle(0.02)
        self.assertEqual(self.kart.s[:2], (KAPALI, 0))
        for t in (0.9, 0.0, 0.0, 0.9):                       # basılı tutmak da bırakıp yeniden basmak da çıkışı açmaz
            self.sur(p, 1.5, t)
            self.assertEqual((self.kart.s[:2], self.kart.s[3], p.out_t), ((KAPALI, 0), 0, 0.0))
        self.assertEqual(p.telemetry()["block"], "sunucu kapanıyor")

    def test_yavas_hiz_gaz_verirken_sifir_okunmaz(self):
        """0,08 m/sn: darbeler 0,59 sn arayla. Motor iterken hız tutulur, gaz kesilince 0,4 sn'de sıfırlanır."""
        self.kur()
        p = self.pilot()
        aralik = p.esp.step / 0.08

        def oku(gaz, sn):
            hiz = []
            for k in range(int(sn / 0.02)):
                self.saat.t += 0.02
                t = k * 0.02
                p.esp.nav(None, (int(t / aralik) + 5, int(aralik * 1e6), int(t % aralik * 1e6)), self.saat.t)
                p.out_t = gaz
                p.tick(0.02)
                hiz.append(p.v)
            return hiz[5:]
        self.assertTrue(all(0.07 <= v <= 0.09 for v in oku(0.1, 3.0)))
        p.esc_fwd = False
        self.assertTrue(all(-0.09 <= v <= -0.07 for v in oku(-0.1, 3.0)))
        p.esc_fwd = True
        self.assertEqual(min(oku(0.0, 1.2)), 0.0)            # gaz kesik: eski süre
        self.assertEqual(min(oku(-0.3, 1.2)), 0.0)           # fren: eski süre
        p.out_t = 0.1
        for yas, beklenen in ((1.4, 0.03), (1.6, 0.0)):      # takılan teker: önce düşer, 1,5 sn'de sıfır
            self.saat.t += 0.06
            p.esp.darbe_s = bm.DARBE_GAZ_S
            p.esp.nav(None, (30, int(aralik * 1e6), int(yas * 1e6)), self.saat.t)
            self.assertAlmostEqual(p.esp.wheel_speed(), beklenen, places=2)

    def test_esc_acilmazsa_uc_denemede_durur(self):
        self.kur()
        self.guc_karti()
        self.gaz, self.b.esc_ac = 1500, True
        basis, once = 0, 0
        for _ in range(1800):
            self.ilerle(0.01)
            r = self.kart.s[7] & 0x20
            basis, once = basis + (1 if r and not once else 0), r
        self.assertEqual((basis, self.b.esc()), (3, bm.ED_HATA))
        self.assertIn("motor sürücüsü 3 denemede açılmadı", self.link.drive_lock())
        self.assertTrue(self.link.summary()["esc"]["yeniden"])
        self.b.esc_yeniden()
        for _ in range(200):
            self.ilerle(0.01)
            r = self.kart.s[7] & 0x20
            basis, once = basis + (1 if r and not once else 0), r
        self.assertEqual(basis, 4)

    def test_sarj_fisinde_esc_acilmaz_guc_girisleri(self):
        self.kur()
        self.kart.cmd("F 1")
        self.guc_karti()
        self.gaz, self.b.esc_ac = 1500, True
        for _ in range(500):
            self.ilerle(0.01)
            self.assertFalse(self.kart.s[7] & 0x20)
        self.kart.cmd("F 0")
        self.guc_karti(acik=True, alti_v=False)
        self.ilerle(1.0)
        self.assertNotIn("P-052", [d["code"] for d in self.link.dtc_list()])       # süre ilk bakışta başlar (Pilot her tikte bakar)
        self.ilerle(1.6)
        self.assertIn("P-052", [d["code"] for d in self.link.dtc_list()])
        self.assertIn("direksiyonun 6 V beslemesi yok", self.link.drive_lock())

    def test_guc_karti_yokken_esc_elle(self):
        """Hazır modüllü ilk araç: güç kartı yok. ESC durumu bilinmez, sürüş bu yüzden kilitlenmez; pil 'iyi' sayılmaz."""
        self.kur()
        self.gaz, self.b.esc_ac = 1500, True
        self.ilerle(4.0)
        self.assertEqual((self.b.esc(), self.kart.s[0], self.kart.s[7]), (bm.ED_OKUNMUYOR, ACIK, 0x02))
        self.assertEqual(self.link.drive_lock(), [])
        bat = bm.Battery(self.b, self.cfg, False)
        bat.update(1.0)
        self.assertEqual((bat.state, bat.summary()["v"]), ("unknown", None))
        self.assertIsNone(self.b.guc_giris())

    def denetim(self, ilk, park):
        """--check'i gerçek kart çekirdeğiyle, sanal saatle çalıştırır; yazdığını döndürür."""
        self.cfg["ilk_deneme"]["acik"], self.cfg["olculdu"] = ilk, {}
        for z in self.zones.values():
            z.park = [park] * bm.PARK_CH
        self.ilerle(2.0)
        link = bm.ZoneLink(self.cfg, bm.LightShow(self.cfg).lens, bus=self.b, clock=self.saat, thread=False)
        link.close = lambda: None
        self.link = link
        saat = types.SimpleNamespace(monotonic=lambda: self.saat.t, sleep=self.ilerle, strftime=bm.time.strftime, time=bm.time.time)
        eski = bm.time, bm.EspBridge, bm.ZoneLink
        bm.time, bm.EspBridge, bm.ZoneLink = saat, lambda cfg: self.b, lambda *a, **k: link
        self.b.wait_ready = lambda t: self.ilerle(0.5) or True
        link.wait_ready = lambda t: self.ilerle(1.0) or True
        cikti = io.StringIO()
        try:
            with contextlib.redirect_stdout(cikti):
                bm.tool_check(self.cfg)
        finally:
            bm.time, bm.EspBridge, bm.ZoneLink = eski
        return cikti.getvalue()

    def test_check_ilk_deneme(self):
        self.kur()
        m = self.denetim(True, "absent")
        for parca in ("İLK DENEME KİPİ: gaz en çok %12", "GÜÇ KARTI yok", "araç engeli GÖRMEZ", "döngü turu", "ölçülmedi: tam gazdaki hız"):
            self.assertIn(parca, m)
        self.assertNotIn("✗ GÜÇ KARTI", m)
        self.assertNotIn("bölge kartı yanıt vermiyor", m)

    def test_check_normal_kip(self):
        self.kur()
        self.guc_karti()
        m = self.denetim(False, "absent")
        self.assertIn("sürüş kilitli kalır (sensörsüz sürüş yalnız", m)
        self.assertIn("motor sürücüsü (ESC): ", m)
        self.assertIn("denge fişi takılı mı", m)
        self.assertFalse(self.kart.s[7] & 0x20)                                       # denetim ESC düğmesine basmaz

    def test_guc_kes(self):
        self.kur()
        self.assertTrue(self.b.power_off(5))
        self.ilerle(4.9)
        self.assertEqual(self.kart.s[5], 0)
        self.ilerle(0.2)
        self.assertEqual(self.kart.s[5], 1)


class Opsiyon(unittest.TestCase):
    def pilot(self, k):
        k.cfg["can"]["charge"]["state_file"] = None
        return bm.Pilot(k.cfg, bm.SimDrive(), k.link, bm.ParkArray(k.cfg, link=k.link), bm.Battery(None, k.cfg, True),
                        bm.Turbine(k.cfg, enabled=False))

    def hizli_fren(self, k, p):
        p.v, p.inp["t"] = 6.0, -1.0
        k.ilerle(0.5, her_adim=p.update_zones)

    def test_ayar(self):
        self.assertEqual(bm.DEFAULTS["opsiyon"], {ad: False for ad in bm.OPSIYONLAR + bm.OPSIYON_EK + bm.OPSIYON_PI})
        self.assertEqual(bm.load_config(os.path.join(PI, "config.json"))["opsiyon"], bm.DEFAULTS["opsiyon"])
        self.assertFalse([n for n in bm.INPUT_NAMES if n.startswith("ir")])
        with open(os.path.join(PI, "zifyr.py"), encoding="utf-8") as f:
            self.assertNotRegex(f.read(), r"ir_[flrb]\b|IR vuruş")

    def test_kapali(self):
        """Boş kapak pimi 'açık' okunur, SHT40 yok, servo yok: hiçbiri kilit, kod, komut ya da panel alanı üretmez."""
        k = Kurulum(opsiyon=False)
        for z, ad in (("F", "nose_hood"), ("M", "body_hood"), ("M", "deck"), ("M", "wet_l"), ("R", "rear_hatch"), ("R", "charge_door")):
            k.zones[z].set_input(ad, True)
        k.zones["R"].air = 70.0
        gonder, servo = k.bus.send, []
        k.bus.send = lambda cid, d: (servo.append(cid) if cid & 0x7F8 in (bm.ID_SERVO_CMD, bm.ID_SERVO_CFG) else None, gonder(cid, d))[1]
        p = self.pilot(k)
        self.assertFalse(p.set_flap(True))
        self.hizli_fren(k, p)
        k.ilerle(2.0, her_adim=p.update_zones)
        self.assertEqual(servo, [])
        self.assertFalse(p._airbrake)
        self.assertEqual(k.link.drive_lock(), [])
        self.assertEqual(k.link.dtc_list(), [])
        self.assertEqual(k.link.led_ceiling(), 1.0)
        self.assertTrue(all("air" not in z for z in k.link.summary()["zones"]))
        d = p.telemetry()
        for ad in ("chargeFlap", "airbrake", "sound", "soundAvailable"):
            self.assertNotIn(ad, d)
        p.toggle("sound")                                    # düğme yok; gelen komut da etkisiz
        k.zones["R"].temp = 66.0                             # hava algılayıcısı yokken kart sıcaklığı ışığı kısar
        k.ilerle(1.5)
        self.assertAlmostEqual(k.link.led_ceiling(), 0.8, places=1)
        self.assertNotIn("P-072", [c["code"] for c in k.link.dtc_list()])

    def test_tek_tek_acilinca(self):
        k = Kurulum(opsiyon=["hava_freni"])
        p = self.pilot(k)
        self.hizli_fren(k, p)
        self.assertEqual([k.zones["R"].servo[c]["target"] for c in range(4)], [1000, 0, 0, 0])
        self.assertTrue(p.telemetry()["airbrake"])
        k = Kurulum(opsiyon=["yuzgec_servo"])
        p = self.pilot(k)
        self.hizli_fren(k, p)
        self.assertEqual(k.zones["R"].servo[0]["target"], 0)
        self.assertGreater(k.zones["R"].servo[1]["target"], 0)
        k = Kurulum(opsiyon=["kalkan", "sarj_kapak_servo", "ses"])
        p = self.pilot(k)
        self.assertTrue(p.set_flap(True))
        p.locked = True
        k.ilerle(0.5, her_adim=p.update_zones)
        self.assertEqual(k.zones["F"].servo[0]["target"], 1000)
        self.assertEqual(k.zones["R"].servo[3]["target"], 1000)
        self.assertIn("chargeFlap", p.telemetry())
        self.assertIn("sound", p.telemetry())
        k = Kurulum(opsiyon=["kapak_algi", "su", "sht40"])
        k.zones["M"].set_input("body_hood", True)
        k.zones["M"].set_input("wet_l", True)
        k.zones["R"].air = 48.0
        k.ilerle(2.5)
        self.assertTrue({"B-070", "P-072"} <= {c["code"] for c in k.link.dtc_list()})
        self.assertTrue(k.link.drive_lock())


if __name__ == "__main__":
    unittest.main()
