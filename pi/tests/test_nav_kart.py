#!/usr/bin/env python3
"""ANA KART üstü IMU / GNSS / hall yolu: NMEA, ICM-42688-P çözümü, hız, birleşik kayıt, kaynak seçimi, şönt işareti."""
import copy
import json
import math
import os
import re
import unittest

from tests.ortak import PI, zifyr

bm = zifyr()


def satir(govde):
    x = 0
    for c in govde.encode():
        x ^= c
    return f"${govde}*{x:02X}\r\n"


class NavKart(unittest.TestCase):
    def test_nmea(self):
        d = {}
        self.assertTrue(bm.nmea_update(d, satir("GNGGA,120000.00,4100.5400,N,02858.8000,E,1,09,0.90,10,M,,M,,")))
        self.assertTrue(bm.nmea_update(d, satir("GNRMC,120000.00,A,4100.5400,N,02858.8000,W,10.0,90.5,221226,,,A")))
        self.assertAlmostEqual(d["lat"], 41.009, places=6)
        self.assertAlmostEqual(d["lon"], -28.98, places=6)
        self.assertEqual((d["fix"], d["sats"], d["hdop"], d["course"]), (1, 9, 0.9, 90.5))
        self.assertAlmostEqual(d["gspd"], 5.14444, places=4)
        self.assertTrue(bm.nmea_update(d, satir("GNRMC,120001.00,V,,,,,,,221226,,,N")))
        self.assertEqual(d["fix"], 0)

    def test_nmea_bozuk(self):
        d = {}
        for kotu in ("", "$GNRMC", "\x00\xff", "$GNRMC,1,A,41,N*00", satir("GNRMC,1,A,bozuk,N,1.0,E,x,y"), satir("GNRMC,1,A,5.5,N,1.0,E,1,1")):
            bm.nmea_update(d, kotu)
        self.assertNotIn("lat", d)

    def test_imu_coz(self):
        b = b"".join(v.to_bytes(2, "big", signed=True) for v in (0, 0, 8192, -655, 0, 655))
        ax, ay, az, gx, gy, gz = bm.ICM42688.decode(list(b))
        self.assertEqual((ax, ay, az), (0, 0, 1))
        self.assertAlmostEqual(gx, -10)
        self.assertAlmostEqual(gz, 10)

    def test_egim(self):
        a = bm.Attitude(n=10)
        for _ in range(10):
            self.assertIsNone(a.update((0, 0, 1, 1.5, -0.5, 0.2), 0.01))         # jiroskop sıfırı
        e = math.radians(10)
        for _ in range(600):
            v = a.update((-math.sin(e), 0, math.cos(e), 1.5, -0.5, 0.2), 0.01)
        self.assertAlmostEqual(v["pitch"], 10, delta=0.1)
        self.assertAlmostEqual(v["gz"], 0, places=6)

    def test_hall(self):
        h = bm.HallCounter(0.100, 2)
        for k in range(11):
            h.pulse(k * 50_000_000)                                              # 20 darbe/sn → 10 tur/sn
            h.pulse(k * 50_000_000 + 200_000)                                    # titreşim sayılmaz
        self.assertAlmostEqual(h.speed(500_000_000), math.pi, places=3)
        self.assertAlmostEqual(h.odo, 11 * math.pi * 0.05, places=6)
        self.assertLess(h.speed(700_000_000), math.pi / 2)                       # darbe gecikince hız düşer
        self.assertEqual(h.speed(1_000_000_000), 0.0)

    def test_kayit(self):
        cfg = copy.deepcopy(bm.DEFAULTS)
        n = bm.BoardNav(cfg, sim=True)
        n.publish(0)
        self.assertFalse(n.summary()["ok"])                                      # hiçbir sensör yok
        n.parts.update(fix=1, lat=41.0, lon=29.0, sats=8, pitch=1.0)
        n.hall_ok = True
        n.publish(0)
        s = n.summary()
        self.assertEqual((s["ok"], s["fix"], s["sats"], s["pitch"], s["odo"]), (True, True, 8, 1.0, 0.0))
        self.assertEqual(n.wheel_speed(), 0.0)

    def test_kaynak(self):
        cfg = copy.deepcopy(bm.DEFAULTS)
        cfg["leds"]["transport"] = "esp32"
        self.assertEqual(bm.nav_source(cfg), "usb")
        cfg["leds"]["transport"] = "can"
        self.assertEqual(bm.nav_source(cfg), "kopru")
        cfg["can"]["interface"] = "socketcan"
        self.assertEqual(bm.nav_source(cfg), "kart")
        self.assertIsInstance(bm.make_nav(cfg, sim=True), bm.BoardNav)
        cfg["nav"]["source"] = "x"
        with self.assertRaises(ValueError):
            bm.nav_source(cfg)

    def test_sont_isareti(self):
        """IN+ pil tarafında: 2 A şarj şöntte −1 mV; ChargeMonitor bunu + 2 A şarj sayar."""
        class Hat:
            def write_word_data(self, *a):
                pass

            def read_word_data(self, addr, reg):
                raw = (-400) & 0xFFFF if reg == 1 else round(11.4 / 0.00125)
                return ((raw & 0xFF) << 8) | (raw >> 8)
        cfg = bm.load_config(os.path.join(PI, "config.json"))
        ina = bm.INA226(Hat(), cfg["ina_address"], cfg["shunt_ohm"])
        self.assertAlmostEqual(ina.amps(), -2.0)
        c = dict(cfg["can"]["charge"], state_file=None)
        s = bm.ChargeMonitor(c).update(0, True, ina.volts(), ina.amps(), 20)
        self.assertEqual((s["state"], s["a"]), ("charging", 2.0))

    def test_pinler(self):
        """pinler.h: her kartta GPIO tek kez; 3. turda panel varlık pimi yok; orta kartta sürüş izni bağlı."""
        metin = open(os.path.join(PI, "bolge", "pinler.h"), encoding="utf-8").read()
        ortak = dict(re.findall(r"^#define (PIN_CAN_TX|PIN_CAN_RX|PIN_NTC0) (\d+)", metin, re.M))
        bolum = re.findall(r"^#(?:el)?if defined\(ZONE_([FMR])\)[^\n|&]*\n(.*?)(?=^#elif|^#else)", metin, re.S | re.M)
        self.assertEqual(sorted(z for z, _ in bolum), ["F", "M", "R"])
        for z, govde in bolum:
            pin = dict(ortak, **dict(re.findall(r"#define (PIN_\w+)\s+(-?\d+)", govde)))
            dolu = [int(v) for v in pin.values() if int(v) >= 0]
            self.assertEqual(len(dolu), len(set(dolu)), z)
            if z == "M":                                                      # tek istisna: GPIO 3 acil durdurma düğmesini yalnız okur (X10); açılış ayarını eFuse yazılmadıkça etkilemez
                self.assertEqual(pin.pop("PIN_ESTOP"), "3")
                dolu.remove(3)
            self.assertFalse(set(dolu) & {0, 3, 19, 20, 26, 45, 46}, z)
            self.assertFalse([k for k, v in pin.items() if "PNL" in k and int(v) >= 0], z)
            if z == "M":
                self.assertEqual(pin["PIN_DRIVE_EN"], "47")
            self.assertFalse([k for k in pin if "IR_" in k and k != "PIN_IR_TX"], z)       # IR alıcı yok

    def test_config_ayni(self):
        user = json.load(open(os.path.join(PI, "araclar", "zifyr.json"), encoding="utf-8"))
        self.assertEqual(user["nav"], bm.DEFAULTS["nav"])
        self.assertEqual(user["shunt_ohm"], bm.DEFAULTS["shunt_ohm"])
        self.assertEqual(user["leds"]["transport"], bm.DEFAULTS["leds"]["transport"])


if __name__ == "__main__":
    unittest.main()
