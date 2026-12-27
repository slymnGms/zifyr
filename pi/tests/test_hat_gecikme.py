# -*- coding: utf-8 -*-
"""Seri hatta (can.hat uart) sürüş komutu ne kadar bekler? Gerçek EspBridge + ZoneLink, karşıda C++ çekirdeği (bolge/masaustu/kopru_sim.cpp),
arada 921600 8N1 hattın bayt bayt benzetimi. Saat elle ilerler: sonuç bilgisayarın hızına bağlı değildir. Belge: bolge/beyin-bagi.md.
Çalıştır:  python3 -m unittest tests.test_hat_gecikme        sayılar için başına YUK_YAZ=1"""
import collections
import os
import random
import shutil
import subprocess
import tempfile
import threading
import time
import unittest

from tests.ortak import BOLGE, Saat, ayar, zifyr
from tests.test_kopru import CXX, Kart

bm = zifyr()
BAYT_S = 921600 / 10                                         # 8N1: bayt başına 10 bit
ADIM = 0.0002
HEDEF_S = 0.005


class Tel:
    """Pi → kart: yazılan bayt, önündekiler bitince yola çıkar."""

    def __init__(self, saat):
        self.saat, self.bos, self.yol = saat, 0.0, collections.deque()
        self.yazma, self.bekleyen_en = [], 0.0               # (yazma anı, son baytın varışı, veri)

    def write(self, v):
        v = bytes(v)
        self.bekleyen_en = max(self.bekleyen_en, self.bos - self.saat.t)
        self.bos = max(self.saat.t, self.bos) + len(v) / BAYT_S
        self.yol.append((self.bos, v))
        self.yazma.append((self.saat.t, self.bos, v))

    def varan(self):
        out = b""
        while self.yol and self.yol[0][0] <= self.saat.t:
            out += self.yol.popleft()[1]
        return out


def tur(paket):
    """Yazılan paketin (tipi, ilk CAN kimliği)."""
    g = bm.cobs_decode(paket.strip(b"\0"))
    return (g[0], int.from_bytes(g[1:3], "little") & 0x7FF if g[0] == bm.KP_CAN else None)


@unittest.skipUnless(CXX, "C++ derleyicisi yok")
class Gecikme(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="hat")
        cls.yol = os.path.join(cls.tmp, "kopru_sim")
        subprocess.run([CXX, "-std=c++11", "-O1", "-o", cls.yol, os.path.join(BOLGE, "masaustu", "kopru_sim.cpp")], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def kos(self, uc_kart=True, sure=12.0, uyku=0.0, tohum=1, sirasiz=False, sus=None):
        """uyku: Pi'nin sıra iş parçacığı en çok bu kadar geç uyanır (sn). sirasiz: her kare hemen yazılır (sıra eklenmeden önceki hâl).
        sus: bu andan sonra sürüş komutu gelmez."""
        r = random.Random(tohum)
        _, cfg = ayar(True if uc_kart else False, hat="uart")
        if not uc_kart:
            cfg["donanim"]["kartlar"], cfg["sonars"], cfg["donanim"]["isik"] = ["M"], [], ["far", "fren", "sinyal", "geri"]
        saat = Saat()
        kart = Kart(self.yol, saat)
        self.addCleanup(kart.close)
        kart.cmd("Y" if uc_kart else "A")
        b, tel = bm.EspBridge(cfg, clock=saat, thread=False), Tel(saat)
        b.ser = tel
        if sirasiz:
            b.send = lambda cid, d: b._write(bm.kp_packet(bm.KP_CAN, (cid & 0x7FF | len(d) << 12).to_bytes(2, "little") + bytes(d)))
        link = bm.ZoneLink(cfg, bm.LightShow(cfg).lens, bus=b, clock=saat, thread=False)
        link.set_state(armed=True)
        zones = [z for z in bm.LoopBus.with_zones(link.map).zones if z.zone != "M"] if uc_kart else []
        surus, geri, t0, gaz, notr_t, kapali_t = [], 0, saat.t, 1500, None, None
        t_link = t_surus = t_kart = t_kare = t_pompa = t0
        n = 0
        while saat.t < t0 + sure:
            saat.t += ADIM
            t = saat.t
            if uc_kart and t >= t_kare:                      # Pilot'un kare hızı: her piksel her karede değişir
                t_kare += 1 / 30
                n += 1
                link.show(bytes((n * 7 + k * 31) % 255 + 1 for k in range(864)))
                link.display([f"satır {i} {n}: deneme metni" for i in range(4)])
                for ad in bm.CAN_SERVO_OPT:
                    link.servo(ad, (n % 50) / 50)
            if t >= t_link:                                  # ZoneLink._run: adım + 4 ms uyku
                t_link = t + 0.004 + r.random() * 0.002
                link.step(t)
            if t >= t_surus and (sus is None or t < t0 + sus):                              # Pilot 50 Hz, LED'e göre her fazda
                t_surus = t + 0.02 + r.uniform(-0.003, 0.003)
                b.pulse_us(cfg["pca_channels"]["steer"], 1500 + n % 50)
                once = len(tel.yazma)
                gaz = 1500 if t < t0 + 4 else 1600           # kart gazı 2 sn nötr gördükten sonra geçirir
                b.pulse_us(cfg["pca_channels"]["esc"], gaz)
                self.assertEqual(len(tel.yazma), once + 1)   # komut hiçbir sıraya girmez, hemen yazılır
                surus.append((t, tel.yazma[-1][1] - t))
            if t >= t_pompa:
                b._akit()
                t_pompa = t + r.random() * uyku
            if t >= t_kart:                                  # kartın döngü turu ≈ 5 ms (FastLED.show ≈ 4 ms)
                t_kart += 0.005
                if v := tel.varan():
                    kart.write(v)
                kart.cmd(f"N 1 {n % 999 + 300} 4097 8191 -4097 -8191 513 {n + 70000} 70001 70002")
                kart.cmd(f"T {int(round((t - t0) * 1000))}")
                if sus is not None and t > t0 + sus:
                    notr_t = notr_t or (t - t0 - sus if kart.s[3] != 1600 else None)
                    kapali_t = kapali_t or (t - t0 - sus if not kart.s[1] else None)
                for cid, v in kart.wire:
                    for z in zones:
                        z.on_frame(cid, v, t)
                kart.wire = []
                for z in zones:
                    z.tick(t)
                    for cid, v in z.tx:
                        kart.cmd(f"C {cid:x} {bytes(v).hex()}")
                    z.tx = []
                geri += len(kart.usb)
                b.feed(kart.usb)
                kart.usb = b""
                b._yokla(tel.write)                          # EspBridge._session gibi: kart bizi duyuyor mu
        self.b, self.link, self.tel, self.kart, self.zones = b, link, tel, kart, zones
        sabit = [(t, d) for t, d in surus if t > t0 + 2]
        kalp = [v - t for t, v, p in tel.yazma if tur(p) == (bm.KP_CAN, bm.ID_HEARTBEAT) and t > t0 + 2]
        yuk = sum(len(p) for t, _, p in tel.yazma if t > t0 + 2) / (sure - 2)
        return {"surus": max(d for _, d in sabit), "surus_orta": sorted(d for _, d in sabit)[len(sabit) // 2], "acilis": max(d for _, d in surus),
                "kalp": max(kalp), "yuk": yuk, "geri": geri / sure, "fps": link.summary()["fps"], "n": len(sabit),
                "sinir": (notr_t, kapali_t), "gaz": kart.s[3], "bozuk": (b.bad, b.status[1]["bad"], b.status[1]["dropped"]), "yon": b.duydu}

    def yaz(self, ad, s):
        if os.environ.get("YUK_YAZ"):
            print(f"\n{ad}: sürüş en çok {1e3 * s['surus']:.2f} ms (ortanca {1e3 * s['surus_orta']:.2f}, açılış dahil {1e3 * s['acilis']:.2f}; {s['n']} komut), "
                  f"kalp atışı {1e3 * s['kalp']:.2f} ms, Pi→kart {s['yuk']:.0f} B/sn (%{100 * s['yuk'] / BAYT_S:.0f}), kart→Pi {s['geri']:.0f} B/sn, {s['fps']} kare/sn")

    def saglam(self, s):
        self.assertEqual(s["bozuk"], (0, 0, 0))
        self.assertTrue(s["yon"])
        self.assertLess(max(s["surus"], s["acilis"], s["kalp"]), HEDEF_S)

    def test_en_agir_yukte_surus_beklemez(self):
        """Ana araç: 288 LED'in hepsi her karede değişir (30 kare/sn istenir), servolar, ekran, 12 sensör, 50 Hz sürüş."""
        for uyku in (0.0, 0.002):
            for tohum in (1, 2, 3):
                with self.subTest(uyku=uyku, tohum=tohum):
                    s = self.kos(uyku=uyku, tohum=tohum)
                    self.yaz(f"ana araç, sıra {1e3 * uyku:.0f} ms geç uyanabilir, tohum {tohum}", s)
                    self.saglam(s)
                    self.assertEqual(s["gaz"], 1600)                                  # komut çekirdeğe de vardı
                    self.assertGreaterEqual(s["fps"], 24)                             # ışık yavaşlamadı (CAN payı aynı sınırı koyar)
                    self.assertEqual([z["online"] for z in self.link.summary()["zones"]], [True] * 3)

    def test_sira_olmasa_hedef_tutmazdi(self):
        """Ölçüm yöntemi farkı görüyor mu: aynı yük, sıra yok. Sonuç beyin-bagi.md'deki "önce" satırıdır."""
        s = self.kos(sirasiz=True)
        self.yaz("ana araç, sıra yok", s)
        self.assertGreater(s["surus"], 2 * HEDEF_S)

    def test_beyin_karti(self):
        s = self.kos(uc_kart=False)
        self.yaz("beyin kartı", s)
        self.saglam(s)
        self.assertLess(max(s["yuk"], s["geri"]) / BAYT_S, 0.10)

    def test_yuk_siniri(self):
        s = self.kos()
        self.assertLess(s["yuk"] / BAYT_S, 0.60)
        self.assertLess(s["geri"] / BAYT_S, 0.12)

    def test_yuk_altinda_guvenlik_suresi_ayni(self):
        """Pilot susarsa, hat LED ile doluyken de: 300 ms'de nötr, 600 ms'de sürüş çıkışı kapalı (surus.h; süreler değişmedi)."""
        s = self.kos(sure=8.0, sus=6.0)
        notr, kapali = s["sinir"]
        self.assertTrue(0.28 <= notr <= 0.33 and 0.58 <= kapali <= 0.63, s["sinir"])

    def test_acil_durdurma_siranin_onune_gecer(self):
        self.kos(sure=4.0)
        b, tel, saat = self.b, self.tel, self.b.clock
        for i in range(300):                                                          # sıra dolu
            b.send(bm.ID_LED_DATA | 1, bytes(8))
        b._akit()
        self.assertTrue(b.led_dolu())
        n = len(tel.yazma)
        b.send(bm.ID_ESTOP, b"\1\0")
        self.assertEqual(len(tel.yazma), n + 1)
        self.assertEqual(tur(tel.yazma[-1][2]), (bm.KP_CAN, bm.ID_ESTOP))
        self.assertLess(tel.yazma[-1][1] - saat.t, HEDEF_S)
        b.sus(1.0)                                                                    # susturma sınaması: sıradakiler de gitmez
        self.assertFalse(b.led_dolu())

    def test_sira_dolunca_yeni_kare_uretilmez(self):
        self.kos(sure=4.0)
        kare = self.link.stats["frames"]
        for i in range(300):
            self.b.send(bm.ID_LED_DATA | 1, bytes(8))
        for _ in range(5):
            self.b.clock.t += 0.0001
            self.link.show(bytes(range(1, 145)) * 6)
            self.link.step(self.b.clock.t)
        self.assertEqual(self.link.stats["frames"], kare)

    @unittest.skipUnless(os.environ.get("YUK_YAZ"), "bilgisayarın hızına bağlı: yalnız YUK_YAZ=1 ile")
    def test_gercek_is_parcaciklari(self):
        """Aynı yük, Pi tarafının gerçek iş parçacıklarıyla ve gerçek saatle; hat yine benzetim. Sayı bu bilgisayarındır, Pi'nin değil."""
        for sirasiz in (True, False):
            _, cfg = ayar(True, hat="uart")
            saat = GercekSaat()
            kart = Kart(self.yol, saat)
            kart.cmd("Y")
            b, tel, kilit = bm.EspBridge(cfg, clock=saat, thread=False), Tel(saat), threading.Lock()
            asil = tel.write

            def write(v):
                with kilit:
                    asil(v)
            tel.write = write
            b.ser = tel
            if sirasiz:
                b.send = lambda cid, d: b._write(bm.kp_packet(bm.KP_CAN, (cid & 0x7FF | len(d) << 12).to_bytes(2, "little") + bytes(d)))
            threading.Thread(target=b._sira_yurut, daemon=True).start()
            link = bm.ZoneLink(cfg, bm.LightShow(cfg).lens, bus=b, clock=saat)
            link.set_state(armed=True)
            zones = [z for z in bm.LoopBus.with_zones(link.map).zones if z.zone != "M"]
            t0, dur, surus = saat.t, False, []

            def karsi():
                while not dur:
                    with kilit:
                        v = tel.varan()
                    if v:
                        kart.write(v)
                    kart.cmd(f"T {int((saat.t - t0) * 1000)}")
                    for cid, d in kart.wire:
                        for z in zones:
                            z.on_frame(cid, d, saat.t)
                    kart.wire = []
                    for z in zones:
                        z.tick(saat.t)
                        for cid, d in z.tx:
                            kart.cmd(f"C {cid:x} {bytes(d).hex()}")
                        z.tx = []
                    b.feed(kart.usb)
                    kart.usb = b""
                    time.sleep(0.005)
            is_ = threading.Thread(target=karsi, daemon=True)
            is_.start()
            for i in range(600):
                link.show(bytes((i * 7 + k * 31) % 255 + 1 for k in range(864)))
                t = saat.t
                b.pulse_us(cfg["pca_channels"]["esc"], 1500)
                with kilit:
                    son = next(x for x in reversed(tel.yazma) if tur(x[2])[0] == bm.KP_SURUS)
                if i > 100:
                    surus.append(son[1] - t)
                time.sleep(0.02)
            fps = link.summary()["fps"]
            dur = True
            is_.join(2)
            link.closing = b.closing = True
            link.thread.join(2)
            kart.close()
            surus.sort()
            print(f"\ngerçek iş parçacıkları, sıra {'yok' if sirasiz else 'var'}: sürüş en çok {1e3 * surus[-1]:.2f} ms, %99 {1e3 * surus[int(len(surus) * .99)]:.2f}, "
                  f"ortanca {1e3 * surus[len(surus) // 2]:.2f} ({len(surus)} komut), {fps} kare/sn")


class GercekSaat:
    """Gerçek saat, Saat biçiminde."""
    t = property(lambda self: time.monotonic())

    def __call__(self):
        return time.monotonic()


if __name__ == "__main__":
    unittest.main()
