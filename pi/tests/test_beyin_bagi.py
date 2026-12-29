# -*- coding: utf-8 -*-
"""Seri hatlı kartlar, beyin kartı ve Pi şeritli ANA KART (can.hat uart; bolge/beyin-bagi.md): ayar denetimi, Pi açılış dosyaları, seri hat, kurulum sınaması, kart yükleyici.
Hat testleri sahte terminal (pty) çiftinde, karşı uçta gerçek C++ çekirdeği ile döner. Donanım gerekmez.
Çalıştır:  python3 -m unittest tests.test_beyin_bagi"""
import contextlib
import io
import json
import os
import pty
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import tty
import unittest
from pathlib import Path
from unittest import mock

from tests.ortak import BOLGE, PI, Saat, ayar, zifyr
from tests.test_arac_profili import Klasor, oku
from tests.test_kopru import CXX, Kart
from tests.test_kurulum import OTURUM, Kapi, girdi

import acilis
import beyin_bagi as B
import kart_yukle as Y
import konfor
import kurulum as K
from bakim import Hata

bm = zifyr()
try:
    import serial
except ImportError:
    serial = None
ROM = (b"ESP-ROM:esp32s3-20210327\r\nBuild:Mar 27 2021\r\nrst:0x1 (POWERON),boot:0x8 (SPI_FAST_FLASH_BOOT)\r\nSPIWP:0xee\r\nmode:DIO, clock div:1\r\n"
       b"load:0x3fce2820,len:0x1188\r\nentry 0x403c8b8c\r\n")


class Ayar(Klasor):
    def test_ornek_profil(self):
        c = self.yukle("ornek-beyin")
        self.assertEqual((B.hat(c), B.kapi(c), c["donanim"]["kartlar"]), ("uart", "/dev/ttyAMA0", ["M"]))
        k = self.yukle("ornek-kamera")                                                # tek fark: hat, ad ve notlar
        self.assertEqual({a for a in c if c[a] != k[a] and not a.startswith("_")}, {"arac", "can", "kimlik"})
        self.assertEqual(c["can"], {**k["can"], "hat": "uart"})

    def test_usb_varsayilan(self):
        for ad in ("zifyr", "ornek-kamera", "ornek-goz"):
            c = self.yukle(ad)
            self.assertNotIn("hat", c["can"])
            self.assertEqual(B.hat(c), "usb")
        self.assertNotIn("hat", bm.DEFAULTS["can"])

    def test_yanlis_ayar(self):
        can = {"hat": "uart"}
        don = oku(self.d / "araclar" / "ornek-beyin.json")["donanim"]
        for ne, soz in ((dict(can={"hat": "seri"}), "usb ya da uart"), (dict(can={**can, "interface": "socketcan"}), "can"), (dict(can={**can, "bridge_port": "ttyAMA0"}), "bridge_port"),
                        (dict(donanim={**don, "kartlar": ["F", "M"]}), "yalnız beyin kartında"),
                        (dict(sonars=[{"id": "O1", "zone": "M", "ch": 0, "f": 0.3, "r": 0.0, "a": 0.0}]), "mesafe sensörü okumaz"),
                        (dict(nav={"source": "kart"}), "aynı seri hattı"),                       # GNSS'in varsayılan kapısı da ttyAMA0
                        (dict(nav={"source": "kart", "gnss_port": "/dev/ttyAMA3", "hall_pin": 23}), "GPIO23"),
                        (dict(nav={"source": "usb"}, esp32={"port": "/dev/ttyAMA0"}), "aynı seri hattı"),
                        (dict(can={**can, "charge": {"present_pin": 24}}), "GPIO24")):
            with self.subTest(soz):
                self.profil("deneme", "ornek-beyin", **ne)
                self.ret(soz, "deneme")
        self.config(arac="zifyr", can={}, nav={})
        self.yukle()
        self.profil("deneme", "ornek-beyin", nav={"source": "auto", "gnss_port": "/dev/ttyAMA0"})      # auto: GPS karttan gelir, kapı açılmaz
        self.assertEqual(bm.nav_source(self.yukle("deneme")), "kopru")

    def test_ana_arac(self):
        """Pi şeridi: üç kart, 12 mesafe sensörüyle birlikte geçerli. Pinler beyin kartındaki gibi ayrılır; USB varsayılan kalır."""
        z, c = self.yukle("zifyr"), self.yukle("ornek-serit")
        self.assertEqual((B.hat(z), B.hat(c), B.kapi(c), B.kart(c).ortam), ("usb", "uart", "/dev/ttyAMA0", "zone_m_serit"))
        self.assertEqual((len(c["sonars"]), c["donanim"]["kartlar"]), (12, ["F", "M", "R"]))
        fark = {a for a in c if c[a] != z.get(a) and not a.startswith("_")}
        self.assertEqual(fark, {"arac", "kimlik", "can", "konfor"})                   # zifyr.json değişince örnek de yenilenir
        self.assertEqual(konfor.ayar(c), konfor.ayar(z))                              # konfor yalnız varsayılanın açık yazılmış hâli
        self.assertEqual({k: v for k, v in c["can"].items() if k != "hat" and not k.startswith("_")}, {k: v for k, v in z["can"].items() if not k.startswith("_")})
        self.config(arac="zifyr", can={"hat": "uart"})                                # kalıcı kullanım: tek satır
        self.assertEqual(B.kart(self.yukle()).ortam, "zone_m_serit")
        for ne, soz in ((dict(nav={"source": "kart"}), "aynı seri hattı"), (dict(nav={"source": "kart", "gnss_port": "/dev/ttyAMA3", "hall_pin": 23}), "GPIO23"),
                        (dict(can={"hat": "uart", "charge": {"present_pin": 24}}), "GPIO24"), (dict(can={"hat": "uart", "interface": "socketcan"}), "yalnız beyin kartında"),
                        (dict(donanim={**c["donanim"], "kartlar": ["M", "R"]}, sonars=[]), "yalnız beyin kartında"), (dict(drive="tank"), "yalnız beyin kartında")):
            with self.subTest(soz):
                self.config(**{**dict(arac="zifyr", can={"hat": "uart"}, nav={}), **ne})
                self.ret(soz)
                self.cfg_yol.write_text((Path(PI) / "config.json").read_text(encoding="utf-8"), encoding="utf-8")

    def test_yukleyicinin_sectigi_kart(self):
        for ad, ortam in (("ornek-beyin", "zone_m_beyin"), ("ornek-serit", "zone_m_serit")):
            self.assertEqual(Y.secili(self.cfg_yol, ad)[1].ortam, ortam)
        self.config(can={"hat": "uart"})                                              # config.json'da yalnız bu satır, kartlar profilde
        self.assertEqual(Y.secili(self.cfg_yol, None)[1].ortam, "zone_m_serit")
        self.config(can={})
        for ad in ("zifyr", "ornek-kamera"):
            with self.assertRaises(Y.Olmaz):
                Y.secili(self.cfg_yol, ad)
        self.profil("deneme", "ornek-beyin", donanim={"kartlar": ["F", "M"]})
        with self.assertRaises(Y.Olmaz) as e:                                         # belirsizse tahmin yok
            Y.secili(self.cfg_yol, "deneme")
        self.assertIn("belli değil", str(e.exception))

    def test_kart_adi_kurulum_betigine(self):
        o = subprocess.run([sys.executable, "-B", "beyin_bagi.py", "--tur"], cwd=PI, capture_output=True, text=True, check=True)
        self.assertEqual(o.stdout, "Ana kart\n")                                      # config.json zifyr'i seçer
        self.assertIn('== "Ana kart"', Path(PI, "install.sh").read_text(encoding="utf-8"))

    def test_pinler_belgede_ve_yazilimda_ayni(self):
        h = Path(BOLGE, "pinler.h").read_text(encoding="utf-8")
        self.assertRegex(h, r"PIN_HAT_RX 44 .*GPIO14 \(pin 8\)")
        self.assertRegex(h, r"PIN_HAT_TX 43 .*GPIO15 \(pin 10\)")
        ino = Path(BOLGE, "bolge.ino").read_text(encoding="utf-8")
        self.assertIn(f"HAT_HIZ = {B.HIZ};", ino)
        for k in B.KARTLAR:
            self.assertIn(k.damga.decode(), ino)
            self.assertIn(f"[env:{k.ortam}]", Path(BOLGE, "platformio.ini").read_text(encoding="utf-8"))

    def test_ana_arac_yazilimi_ayri(self):
        """Pi şeridi (zone_m_serit): üç kartlı yazılım, kendi damgasıyla. Varsayılan derlemeye girmez."""
        metin = lambda ad: Path(BOLGE, ad).read_text(encoding="utf-8"); ini = metin("platformio.ini"); ort = {a: g for a, g in re.findall(r"^\[env:(\w+)\]\n(.*?)(?=^\[|\Z)", ini, re.M | re.S)}; g = ort["zone_m_serit"]
        self.assertIn("extends = env:zone_m\n", g)
        self.assertIn("-DHAT_UART -DPI_SERIDI", g)
        self.assertNotIn("ILK_DENEME", g)
        self.assertNotIn("zone_m_serit", re.search(r"^default_envs.*$", ini, re.M).group(0))
        damga = {m.encode() for m in re.findall(r"ZIFYR-[A-Z]+-UART0-921600", metin("bolge.ino"))}
        self.assertEqual(damga, {k.damga for k in B.KARTLAR})


class AcilisDosyalari(unittest.TestCase):
    CFG = "dtparam=audio=on\ncamera_auto_detect=1\nenable_uart=1\n[cm4]\notg_mode=1\n[all]\ndtparam=uart0_console\nusb_max_current_enable=1\n"

    def test_config_txt(self):
        y = B.config_txt(self.CFG)
        self.assertEqual(B.config_txt(y), y)                                          # iki kez = bir kez
        acik = [s for s in y.split("\n") if s and not s.startswith("#")]
        self.assertEqual(acik, ["dtparam=audio=on", "camera_auto_detect=1", "[cm4]", "otg_mode=1", "[all]", "usb_max_current_enable=1", *B.SATIRLAR])
        self.assertEqual(B.config_txt(y + "dtoverlay=vc4\n").count(B.BAS), 1)         # sonradan eklenen satır korunur, bölüm tek kalır
        self.assertIn("dtoverlay=vc4\n", B.config_txt(y + "dtoverlay=vc4\n"))
        self.assertEqual(B.config_txt(B.config_txt("")), B.config_txt(""))

    def test_cmdline(self):
        s = "console=serial0,115200 console=tty1 root=PARTUUID=1-02 rootfstype=ext4 fsck.repair=yes rootwait console=ttyAMA0,115200 quiet\n"
        y = B.cmdline(s)
        self.assertEqual(y, "console=tty1 root=PARTUUID=1-02 rootfstype=ext4 fsck.repair=yes rootwait quiet\n")
        self.assertEqual(B.cmdline(y), y)
        self.assertEqual(B.cmdline("console=ttyAMA10,115200 console=tty1\n"), "console=ttyAMA10,115200 console=tty1\n")       # hata ayıklama ucu ayrı hattır

    def test_komut_satiri(self):
        o = subprocess.run([sys.executable, "-B", str(Path(PI, "beyin_bagi.py")), "--config-txt"], input=self.CFG, capture_output=True, text=True, check=True)
        self.assertEqual(o.stdout, B.config_txt(self.CFG))

    def test_konsol(self):
        with tempfile.TemporaryDirectory() as d:
            y = Path(d, "cmdline")
            for s, var in (("console=ttyAMA0,115200 console=tty1", True), ("console=ttyAMA10,115200 console=tty1", False), ("console=tty1", False)):
                y.write_text(s)
                self.assertEqual(B.konsol_acik(y), var)

    def test_install_yalniz_profil_secince(self):
        s = Path(PI, "install.sh").read_text(encoding="utf-8")
        bolum = re.search(r'\nif \[\[ \$HAT == uart \]\]; then\n(.*?)\nfi\n', s, re.S)
        self.assertIsNotNone(bolum)
        for ne in ("cmdline", "beyin_bagi.py", "serial-getty", "esptool", "PSU_MAX_CURRENT"):
            self.assertIn(ne, bolum.group(1))
            self.assertNotIn(ne, "\n".join(x for x in s.replace(bolum.group(0), "").split("\n") if not x.startswith("#")))
        self.assertEqual(subprocess.run(["bash", "-n", str(Path(PI, "install.sh"))]).returncode, 0)


@unittest.skipUnless(CXX and serial, "C++ derleyicisi ya da pyserial yok")
class Hat(unittest.TestCase):
    """EspBridge'in kendi iş parçacığı, sahte terminal, karşıda C++ çekirdeği; saat gerçektir."""
    K, KARTLAR, AC = B.BEYIN, ["M"], "A"

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="beyin")
        cls.yol = os.path.join(cls.tmp, "kopru_sim")
        subprocess.run([CXX, "-std=c++11", "-O1", "-o", cls.yol, os.path.join(BOLGE, "masaustu", "kopru_sim.cpp")], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.ana, uc = pty.openpty()
        tty.setraw(uc)
        self.kapi = os.ttyname(uc)
        self.addCleanup(os.close, uc)
        self.addCleanup(os.close, self.ana)
        os.set_blocking(self.ana, False)
        self.sagir = False                                                            # yalnız Pi → kart yönü kopuk
        self.kes, self.on, self.parca, self.bitti = False, b"", None, False
        self.kart = None
        d = mock.patch.object(B, "DURUM", Path(self.tmp, "durum.json"))
        d.start()
        self.addCleanup(d.stop)
        k = mock.patch.object(B, "konsol_acik", lambda: False)
        k.start()
        self.addCleanup(k.stop)

    def kart_ac(self):
        saat = types_saat()
        self.kart = Kart(self.yol, saat)
        self.kart.cmd(self.AC)
        self.is_ = threading.Thread(target=self._kart, daemon=True)
        self.is_.start()

        def kapat():
            self.bitti = True
            self.is_.join(2)
            self.kart.close()
        self.addCleanup(kapat)

    def _yaz(self, v):
        with contextlib.suppress(BlockingIOError):
            os.write(self.ana, v)

    def _kart(self):
        t0 = time.monotonic()
        while not self.bitti:
            with contextlib.suppress(OSError):
                v = os.read(self.ana, 4096)
                if v and not self.kes and not self.sagir:
                    self.kart.write(v)
            self.kart.cmd(f"T {int((time.monotonic() - t0) * 1000)}")
            if self.on:                                                               # kart yeniden açıldı: önce ROM yazısı, 0,3 sn sessizlik
                self.kart.usb = b""
                self._yaz(self.on)
                self.on = b""
                time.sleep(0.3)
                self.kart.cmd("R")
            v, self.kart.usb = self.kart.usb, b""
            if not self.kes:
                for i in range(0, len(v), self.parca or len(v) or 1):
                    self._yaz(v[i:i + (self.parca or len(v))])
                    if self.parca:
                        time.sleep(0.0005)
            time.sleep(0.004)

    def pi_ac(self, kapi=None):
        _, cfg = ayar(False, hat="uart", bridge_port=kapi or self.kapi)
        cfg["donanim"]["kartlar"] = self.KARTLAR
        if self.K is B.BEYIN:
            cfg["sonars"] = []
        self.cfg = cfg
        b = bm.EspBridge(cfg, thread=False)
        self.assertEqual(b.hiz, 921600)
        b.hiz = 115200                                                                # sahte terminal özel hız tanımaz
        threading.Thread(target=b._run, daemon=True).start()
        self.addCleanup(b.close)
        self.b = b
        return b

    def sur(self):
        """ZoneLink + sürüş paketi, gerçek tempoda."""
        self.link = bm.ZoneLink(self.cfg, bm.LightShow(self.cfg).lens, bus=self.b)
        self.link.set_state(armed=True)
        self.gaz, self.dur = 1500, False

        def dongu():
            while not self.dur:
                self.b.pulse_us(self.cfg["pca_channels"]["steer"], 1500)
                self.b.pulse_us(self.cfg["pca_channels"]["esc"], self.gaz)
                time.sleep(0.02)
        t = threading.Thread(target=dongu, daemon=True)
        t.start()

        def bitir():
            self.dur = True
            t.join(1)
            self.link.close()
        self.addCleanup(bitir)

    def bekle(self, kosul, sure=6.0):
        son = time.monotonic() + sure
        while time.monotonic() < son:
            if kosul():
                return True
            time.sleep(0.01)
        return False

    def test_acilis_yazisi_ve_bolunmus_paketler(self):
        self._yaz(ROM + b"\xff\x00\xfe\x80garip")
        self.parca = 3
        self.kart_ac()
        b = self.pi_ac()
        self.assertTrue(b.wait_ready(4))
        self.assertEqual((b.name, b.fault, b.status[1]["fw"]), (self.K.ad, None, "0.6.0"))
        self.sur()
        self.assertTrue(self.bekle(lambda: b.status[1]["drive"] == 2))
        self.gaz = 1600
        self.assertTrue(self.bekle(lambda: self.kart.s[3] == 1600, 1))
        self.assertEqual(b.status[1]["bad"], 0)

    def test_hat_kopar_geri_gelir(self):
        self.kart_ac()
        b = self.pi_ac()
        self.assertTrue(b.wait_ready(4))
        self.sur()
        self.assertTrue(self.bekle(lambda: self.kart.s[0] == 2))
        self.gaz = 1600
        self.assertTrue(self.bekle(lambda: self.kart.s[3] == 1600, 1))
        self.kes = True
        self.assertTrue(self.bekle(lambda: self.kart.s[3] == 1500, 0.6))              # kart kendisi nötre geçti
        self.assertTrue(self.bekle(lambda: self.kart.s[1] == 0, 0.6))                 # ve çıkışı kapattı
        self.assertTrue(self.bekle(lambda: b.fault == self.K.sorun["sessiz"], 4))
        self.assertIn(bm.DTC_TABLE["U-037"][0], self.link.drive_lock())
        s = self.link.summary()
        self.assertEqual((s["hat"], s["tur"], s["ok"], s["error"], s["bus"]), ("uart", self.K.tur, False, self.K.sorun["sessiz"], self.K.ad))
        self.kes = False
        self.assertTrue(self.bekle(lambda: b.fault is None and b.port, 4))
        time.sleep(2.5)
        self.assertNotEqual(self.kart.s[0], 2)                                        # gaz basılı: açılmaz
        self.gaz = 1500
        self.assertTrue(self.bekle(lambda: self.kart.s[0] == 2, 4))

    def test_kart_surus_ortasinda_sifirlanir(self):
        self.kart_ac()
        b = self.pi_ac()
        self.assertTrue(b.wait_ready(4))
        self.sur()
        self.assertTrue(self.bekle(lambda: self.kart.s[0] == 2))
        self.assertTrue(self.bekle(lambda: b.yeni is False, 2))
        self.gaz = 1600
        self.assertTrue(self.bekle(lambda: self.kart.s[3] == 1600, 1))
        koptu = []
        t = threading.Thread(target=lambda: koptu.append(self.bekle(lambda: b.port is None, 3)))
        t.start()
        self.on = ROM
        t.join()
        self.assertEqual(koptu, [True])                                               # USB'de olduğu gibi: kapı düştü görülür
        self.assertTrue(self.bekle(lambda: b.port is not None, 4))
        time.sleep(2.5)
        self.assertNotEqual(self.kart.s[0], 2)                                        # gaz basılı kaldı: motor kendiliğinden dönmez
        self.assertNotEqual(self.kart.s[3], 1600)
        self.gaz = 1500
        self.assertTrue(self.bekle(lambda: self.kart.s[0] == 2, 4))

    def test_yanlis_yazilim(self):
        b = self.pi_ac()
        self.assertTrue(self.bekle(lambda: b.sorun == "sessiz", 4))                   # USB'li yazılım yüklü ya da kart yok: hat sessiz
        for _ in range(8):
            self._yaz(ROM)                                                            # sürekli yeniden başlayan ya da başka yazılım
            time.sleep(0.3)
        self.assertTrue(self.bekle(lambda: b.sorun == "cozulmez", 3))
        self.assertEqual((b.port, b.fault), (None, self.K.sorun["cozulmez"]))
        self.assertIn(self.K.ortam, bm.kart_yok_metni(b))

    def test_uyumsuz_surum(self):
        b = self.pi_ac()
        d = bytes([9, 0, 9, 0]) + bytes(11)
        for _ in range(12):
            self._yaz(b"\0" + bm.kp_packet(bm.KP_DURUM, d))
            time.sleep(0.2)
        self.assertEqual((b.port, b.uyumsuz, b.fault), (None, True, self.K.sorun["uyumsuz"]))

    def test_kapi_yok_izin_yok_dolu(self):
        b = self.pi_ac("/dev/ttyYOK0")
        self.assertTrue(self.bekle(lambda: b.sorun == "yok", 2))
        b.t0 -= 5
        self.assertEqual(b.fault, self.K.sorun["yok"])
        self.assertIn("install.sh", bm.kart_yok_metni(b))
        with serial.Serial(self.kapi, 115200, exclusive=True):
            b = self.pi_ac()
            self.assertTrue(self.bekle(lambda: b.sorun == "dolu", 2))
        self.assertEqual(B.acma_sorunu(PermissionError(13, "x"), "/dev/null"), "izin")

    def test_kart_pi_yi_duymuyor(self):
        """Yalnız Pi → kart yönü kopuk (şeritte sökülmemiş R7): kart konuşur ama cevap vermez. Bağlı sayılmaz, neden yazılır."""
        self.kart_ac()
        self.sagir = True
        b = self.pi_ac()
        self.assertFalse(b.wait_ready(1.0))
        self.assertIsNotNone(b.port)
        metin = bm.kart_yok_metni(b)
        self.assertIn(self.K.sorun["sagir"], metin)
        self.assertEqual("R7" in metin, self.K is B.SERIT)
        self.sur()
        self.assertTrue(self.bekle(lambda: b.fault == self.K.sorun["sagir"], 3))
        self.assertIn(bm.DTC_TABLE["U-037"][0], self.link.drive_lock())
        self.assertEqual(self.kart.s[0], 0)
        self.sagir = False
        self.assertTrue(self.bekle(lambda: b.fault is None, 3))
        self.assertTrue(b.wait_ready(1.0))
        self.assertTrue(self.bekle(lambda: self.kart.s[0] == 2, 5))

    def test_usb_kartlari_denenmez(self):
        with mock.patch.object(bm, "serial_candidates", side_effect=AssertionError("USB tarandı")):
            b = self.pi_ac("/dev/ttyYOK0")
            self.assertTrue(self.bekle(lambda: b.sorun == "yok", 2))

    def test_durum_dosyasi(self):
        self.kart_ac()
        b = self.pi_ac()
        self.assertTrue(b.wait_ready(4))
        self.assertTrue(self.bekle(lambda: (B.durum_oku() or {}).get("bagli"), 2))
        d = B.durum_oku()
        self.assertEqual((d["kapali"], d["drive"], d["teker_s"]), (False, 0, None))
        self.assertEqual(stat.S_IMODE(os.stat(B.DURUM).st_mode), 0o600)
        self.assertIsNone(B.durum_oku(en_eski=-1))


class HatSerit(Hat):
    """Aynı sınamalar Pi şeritli ANA KART ile: üç kart, 12 mesafe sensörü, sade ışık yok."""
    K, KARTLAR, AC = B.SERIT, ["F", "M", "R"], "Y"
    test_usb_kartlari_denenmez = test_durum_dosyasi = test_acilis_yazisi_ve_bolunmus_paketler = None      # karta bağlı değil, üstte sınandı


def types_saat():
    return Saat(0.0)


class Sinama(Kapi):
    """Kurulum ekranı: beyin kartında kopma sınaması. Çekilecek kablo yoktur, Pi susar."""
    for _ad in [a for a in dir(Kapi) if a.startswith("test_")]:
        locals()[_ad] = None

    def yaz_profil(self, g=None, **k):
        return super().yaz_profil(g or girdi(parca={"beyin": True}), **k)

    def test_profil(self):
        p = K.profil(girdi(parca={"beyin": True}))
        self.assertEqual(p["can"], {"hat": "uart"})
        self.assertNotIn("can", K.profil(girdi()))
        geri = K.profil(girdi(), {**p, "can": {"hat": "uart", "led_fps": 20}})
        self.assertEqual(geri["can"], {"led_fps": 20})                                # kapatılınca yalnız hat kalkar
        self.assertEqual(B.hat(self.yukle_profil(geri)), "usb")
        with self.assertRaises(Hata):
            K.parca_oku({"beyin": True, "on": 1}, True)
        with self.assertRaises(Hata):
            K.parca_oku({"beyin": 1}, True)

    def yukle_profil(self, p):
        (self.d / "araclar" / "deneme.json").write_text(json.dumps(p), encoding="utf-8")
        return self.yukle("deneme")

    def test_hat_degisince_kayit_duser(self):
        usb, uart = (self.yukle_profil(K.profil(girdi(parca={"beyin": x}))) for x in (False, True))
        for ad in K.ADIMLAR:
            self.assertNotEqual(K.imza(usb, ad), K.imza(uart, ad))
        self.assertEqual(len(json.loads(K.imza(usb, "usb"))), 5)                       # USB'li eski kayıt geçerli kalır

    def test_benzetimde(self):
        self.ac(K.ADIMLAR[:-2])
        self.assertEqual(self.k.eksik()[0], "usb")
        for _ in range(2):
            tok = self.bas("usb")
            en = self.tut(tok, 4.0)
            self.assertGreater(en[1], 0.1)
            self.assertEqual((self.p.out_t, self.k.bekleyen["ad"]), (0.0, "usb"))
            self.k.cevap({"ad": "usb", "cevap": "durdu", "token": tok}, self.saat.t)
            self.yurut(3.0)
        self.assertEqual(self.k.eksik()[0], "sinyal")
        self.assertEqual(self.k.ozet(self.p, OTURUM, self.saat.t)["hat"], "uart")

    class SahteKart:
        """kurulum.py'nin gördüğü köprü: susunca 0,6 sn sonra (ya da hiç) çıkışı kapatır."""
        port, fault = "/dev/ttyAMA0", None

        def __init__(self, saat, keser=True):
            self.saat, self.keser, self.sus_t, self.t0 = saat, keser, 0.0, None

        def sus(self, sn):
            self.t0 = self.saat.t if sn else None
            self.sus_t = self.saat.t + sn if sn else 0.0

        def surus_kapali(self):
            return self.keser and self.t0 is not None and self.saat.t - self.t0 >= 0.6

    def kopma(self, keser=True, araya=None):
        self.ac(K.ADIMLAR[:-2])
        kart = self.SahteKart(self.saat, keser)
        tok = self.bas("usb")
        self.tut(tok, 1.0)
        a, p = self.k.is_, self.p
        z = mock.Mock()
        z.board, z.z = kart, {"M": {"online": True}}
        cikan = []
        with mock.patch.object(p, "zones", z), mock.patch.object(p, "engel_nedeni", lambda *x, **k: None):
            for i in range(200):
                self.saat.t += 0.02
                if araya != "sessiz" or kart.t0 is None:
                    a["son"] = self.saat.t
                if araya == "birak" and kart.t0 is not None:
                    self.k.birak(tok, self.saat.t)
                cikan.append(self.k.cikis(p, self.saat.t)[0])
                if self.k.is_ is None:
                    break
        self.assertEqual((cikan[-1], kart.sus_t), (0.0, 0.0))                         # nötr paketi hemen gidebilsin
        self.assertLessEqual(max(cikan), K.GAZ)
        return kart

    def test_kart_kesince_soru_gelir(self):
        self.kopma()
        self.assertEqual(self.k.bekleyen["ad"], "usb")

    def test_kart_kesmezse_gecmez(self):
        self.kopma(keser=False)
        self.assertEqual((self.k.bekleyen, self.k.son["neden"]), (None, "kesmedi"))

    def test_birakinca_susturma_biter(self):
        for araya, neden in (("birak", "birak"), ("sessiz", "sessiz")):
            with self.subTest(araya):
                self.kopma(keser=False, araya=araya)
                self.assertEqual((self.k.bekleyen, self.k.son["neden"]), (None, neden))

    def test_susunca_yalniz_acil_durdurma_gider(self):
        _, cfg = ayar(False, hat="uart")
        saat, giden = Saat(), []
        b = bm.EspBridge(cfg, clock=saat, thread=False)
        b.ser = mock.Mock(write=giden.append)
        b.sus(1.5)
        b.pulse_us(cfg["pca_channels"]["esc"], 1600)
        b.send(bm.ID_HEARTBEAT, bytes(8))
        self.assertEqual(giden, [])
        b.send(bm.ID_ESTOP, b"\1\0")
        b.off_all()
        self.assertEqual(len(giden), 2)
        saat.t += 1.6
        b.pulse_us(cfg["pca_channels"]["esc"], 1500)
        self.assertEqual(len(giden), 3)
        _, usb = ayar(False)
        u = bm.EspBridge(usb, clock=saat, thread=False)
        u.sus(5)
        self.assertFalse(u.susuyor())                                                 # USB'li araçta susturma yoktur

    def test_yarim_kalan_yazma(self):
        _, cfg = ayar(False, hat="uart")
        b = bm.EspBridge(cfg, thread=False)
        giden = []
        b.ser = mock.Mock(write=mock.Mock(side_effect=[OSError("doldu"), None, None]))
        b.off_all(), b.off_all(), b.off_all()
        giden = [c.args[0] for c in b.ser.write.call_args_list]
        self.assertEqual([g[:1] == b"\0" for g in giden], [False, True, False])

    def test_serit(self):
        """Ana araçta (Pi şeridi) aynı sınama; kartın adı ve kablo sözü değişir."""
        self.ac(K.ADIMLAR[:-2])
        self.k.cfg["donanim"]["kartlar"] = ["F", "M", "R"]
        with mock.patch.object(K, "kart_yok", lambda p: True):
            self.k.havada = (OTURUM, self.saat.t + 60)
            self.assertIn("K_BEYIN", self.k.neden(self.p, OTURUM, self.saat.t)[0])
        self.assertEqual([self.k.ozet(self.p, OTURUM, self.saat.t)[a] for a in ("hat", "tur")], ["uart", "serit"])
        js = Path(PI, "static", "kurulum.js").read_text(encoding="utf-8")
        self.assertIn("ad === 'rst' && D.sinama.tur === 'serit'", js)

    def test_acilis_denetimi(self):
        self.ac(K.ADIMLAR)
        a = acilis.Acilis(self.p, None, [])
        p = self.p
        with mock.patch.object(p.zones, "summary", lambda: {"error": "x", "hat": "uart", "tur": "beyin", "kopru": True, "zones": []}):
            liste = []
            a.t0 = -99
            with contextlib.suppress(Exception):
                liste = a._bak(self.saat.t)
        self.assertNotIn("USB", json.dumps(liste, ensure_ascii=False))
        for tur, ad in (("beyin", "Beyin kartı"), ("serit", "Ana kart")):
            for hata in ("x", None):
                s = {"error": hata, "hat": "uart", "tur": tur, "kopru": True, "load": 1,
                     "zones": [{"id": z, "online": False, "state": None} for z in ("F", "M")]}
                out = []
                a._kartlar(lambda *x: out.append(x), object(), s, [], False, {"F", "M"})
                self.assertIn(ad, [x[0] for x in out])
                self.assertNotIn("USB", json.dumps(out, ensure_ascii=False))
                self.assertTrue(hata or out[0][0] == "Ön kart")


class SahteServis:
    def __init__(self, acik=True):
        self.a, self.olay = acik, []

    def acik(self):
        return self.a

    def durdur(self):
        self.olay.append("dur")
        self.a = False

    def baslat(self):
        self.olay.append("aç")
        self.a = True
        return True


class SahteLg:
    def __init__(self):
        self.pin, self.olay, self.birakilan, self.kapandi = {}, [], [], False

    def gpio_claim_output(self, h, p, v):
        self.pin[p] = v

    def gpio_write(self, h, p, v):
        if self.pin[p] != v:
            self.olay.append((p, v))
            if p == B.PIN_RESET and v == 0:
                self.olay.append("yükleme kipi" if self.pin[B.PIN_BOOT] else "yazılım")
        self.pin[p] = v

    def gpio_free(self, h, p):
        self.birakilan.append((p, self.pin[p]))

    def gpiochip_close(self, h):
        self.kapandi = True


class SahtePort:
    """Kartın cevabı: DURUM + NAV, 0,2 sn'de bir ve sorulunca hemen; None: sessiz kart. sagir: soruları duymaz (sökülmemiş R7)."""

    def __init__(self, st, sagir=False):
        self.st, self.in_waiting, self.sagir, self.sira = st, 0, sagir, 0.0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def reset_input_buffer(self):
        pass

    def write(self, v):
        if bm.kp_packet(bm.KP_KIM) in v and not self.sagir:
            self.sira = 0.0

    def read(self, n):
        time.sleep(0.02)
        if self.st is None or time.monotonic() < self.sira:
            return b""
        self.sira = time.monotonic() + 0.2
        fw, drive, hall = self.st
        self.st = (fw, drive, hall + (1 if hall else 0))
        d = bytes([bm.KP_PROTO, *map(int, fw.split(".")), drive]) + bytes(10)
        return bm.kp_packet(bm.KP_DURUM, d) + bm.kp_packet(bm.KP_NAV, bytes(13) + hall.to_bytes(4, "little") + bytes(8))


class Yukleyici(unittest.TestCase):
    K, OTEKI = B.BEYIN, B.SERIT

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="kart-yukle-"))
        self.addCleanup(shutil.rmtree, self.d, True)
        (self.d / "app0").write_bytes(b"app0")
        for ad in ("bootloader.bin", "partitions.bin"):
            (self.d / ad).write_bytes(ad.encode())
        (self.d / "firmware.bin").write_bytes(b"\xe9" + bytes(100) + self.K.damga + bytes(50))
        self.paket = Y.paketle(self.d / "p.zip", self.d, self.d / "app0", self.K)
        self.surum = Y.surum_oku()
        self.et = self.d / "esptool"
        self.et.write_text(f"#!{sys.executable}\nimport json,os,sys,time\n"
                           f"open({str(self.d / 'cagri')!r},'a').write(json.dumps(sys.argv[1:])+'\\n')\n"
                           "time.sleep(float(os.environ.get('ET_SN','0')))\nsys.exit(int(os.environ.get('ET_'+next(a for a in sys.argv if a in('write_flash','verify_flash')),'0')))\n")
        self.et.chmod(0o755)
        self.lg, self.servis = SahteLg(), SahteServis()
        for p in (mock.patch.object(B, "DURUM", self.d / "durum.json"), mock.patch.object(Y.time, "sleep", lambda s, _u=time.sleep: _u(min(s, 0.03)))):
            p.start()
            self.addCleanup(p.stop)
        self.durum(bagli=True, kapali=True, notr_s=9.0, teker_s=None, drive=0)
        self.eski = signal.getsignal(signal.SIGINT)

    def durum(self, **k):
        B.durum_yaz(k)

    def cagri(self):
        y = self.d / "cagri"
        return [json.loads(s) for s in y.read_text().splitlines()] if y.exists() else []

    def yukle(self, once=("0.2.0", 0, 0), sonra=None, sor=None, **k):
        L = [once, sonra or (self.surum, 0, 0)]
        self.cikti = []
        dinle = Y.dinle
        with mock.patch.object(Y, "dinle", lambda ac, sure: dinle(ac, 0.3)):
            return Y.yukle({"hat": "uart"}, k.pop("paket", self.paket), self.K, servis=self.servis, hatlar=lambda: Y.Hatlar(self.lg, lambda lg: 1), port_ac=lambda: SahtePort(L.pop(0)),
                           on=[str(self.et)], sor=sor or (lambda s: self.fail("soru beklenmiyordu")), yaz=self.cikti.append, **k)

    def ret(self, parca, *a, **k):
        with self.assertRaises(Y.Olmaz) as e:
            self.yukle(*a, **k)
        self.assertIn(parca, str(e.exception))
        self.toparlandi()

    def toparlandi(self):
        self.assertTrue(self.servis.a)                                                # servis eski hâlinde
        self.assertTrue(all(v == 0 for v in self.lg.pin.values()))
        self.assertIs(signal.getsignal(signal.SIGINT), self.eski)
        if self.lg.pin:
            self.assertTrue(self.lg.kapandi)
            self.assertEqual(sorted(self.lg.birakilan), [(B.PIN_RESET, 0), (B.PIN_BOOT, 0)])
            self.assertEqual([x for x in self.lg.olay if isinstance(x, str)][-1], "yazılım")      # son sıfırlama: kart yazılımı açılır

    def test_yukler_dogrular_acar(self):
        self.assertEqual(self.yukle(), self.surum)
        self.toparlandi()
        self.assertEqual(self.servis.olay, ["dur", "aç"])
        self.assertEqual([x for x in self.lg.olay if isinstance(x, str)], ["yükleme kipi", "yükleme kipi", "yazılım"])
        c = self.cagri()
        self.assertEqual([[x for x in s if x.endswith("_flash")][0] for s in c], ["write_flash", "verify_flash"])
        for s in c:
            self.assertEqual(s[:12], ["--chip", "esp32s3", "--port", "/dev/ttyAMA0", "--baud", "460800", "--before", "no_reset", "--after", "no_reset", "--no-stub", s[11]])
            self.assertEqual([(a, Path(f).name) for a, f in zip(s[12::2], s[13::2])], [("0x0", "bootloader.bin"), ("0x8000", "partitions.bin"), ("0xe000", "boot_app0.bin"), ("0x10000", "firmware.bin")])

    def test_arac_durmuyorsa_dokunmaz(self):
        for d, soz in ((dict(kapali=False), "Araç açık"), (dict(notr_s=0.5), "Gaz daha yeni"), (dict(teker_s=0.1), "Tekerler dönüyor"), (dict(kapali=None), "Araç açık")):
            with self.subTest(soz):
                self.durum(**{**dict(bagli=True, kapali=True, notr_s=9.0, teker_s=None, drive=0), **d})
                self.ret(soz)
        B.DURUM.unlink()
        self.ret("durumu okunamıyor")
        self.assertEqual((self.servis.olay, self.cagri(), self.lg.pin), ([], [], {}))      # servis bile durmadı

    def test_kart_cikisi_acik_ya_da_teker_doner(self):
        self.ret("çıkışını kapatmadı", ("0.2.0", 1, 0))
        self.ret("Teker dönüyor", ("0.2.0", 0, 5))
        self.assertEqual((self.cagri(), self.lg.pin), ([], {}))

    def test_sessiz_kart(self):
        B.durum_yaz({"bagli": False})
        self.ret("--kart-sessiz", None)
        self.ret("R7 direnci" if self.K is B.SERIT else "40'lı uca", None)
        self.ret("J_ESC" if self.K is B.SERIT else "motor pilini çıkar", None)        # ana araçta pil çıkarsa Pi de kapanır
        self.ret("Onay verilmedi", None, sessiz=True, sor=lambda s: "evet")
        self.assertEqual(self.cagri(), [])
        self.assertEqual(self.yukle(None, sessiz=True, sor=lambda s: " HAVADA "), self.surum)
        self.toparlandi()

    def test_yanlis_ve_bozuk_paket(self):
        import zipfile
        (self.d / "firmware.bin").write_bytes(b"\xe9" + bytes(200))
        with self.assertRaises(Y.Olmaz) as e:                                         # zone_m_tek paketlenemez
            Y.paketle(self.d / "tek.zip", self.d, self.d / "app0", self.K)
        self.assertIn("değil", str(e.exception))

        def boz(ad, veri=None, **bildirim):
            y = self.d / f"boz-{ad}.zip"
            with zipfile.ZipFile(self.paket) as z, zipfile.ZipFile(y, "w") as w:
                for i in z.namelist():
                    v = z.read(i)
                    if i == ad:
                        v = veri
                    if i == "paket.json":
                        v = json.dumps({**json.loads(v), **bildirim})
                    w.writestr(i, v)
            return y
        for p, soz in ((boz("firmware.bin", b"\xe9" + self.K.damga), "özeti tutmuyor"), (boz("", ortam="zone_m_tek"), "için değil"), (self.d / "firmware.bin", "okunamadı"), (self.d / "yok.zip", "okunamadı")):
            with self.subTest(soz):
                self.ret(soz, paket=p)
        self.assertEqual((self.servis.olay, self.lg.pin), ([], {}))

    def test_oteki_kartin_yazilimi(self):
        """Beyin kartının paketi ana araca, ana aracınki beyin kartına yüklenmez; paketin adı değiştirilse de içindeki damga ele verir."""
        import zipfile
        (self.d / "firmware.bin").write_bytes(b"\xe9" + bytes(100) + self.OTEKI.damga + bytes(50))
        y = Y.paketle(self.d / "oteki.zip", self.d, self.d / "app0", self.OTEKI)
        self.ret(f"seçili araç {self.K.ortam} ister, pakette {self.OTEKI.ortam} var", paket=y)
        with self.assertRaises(Y.Olmaz):
            Y.paketle(self.d / "yanlis.zip", self.d, self.d / "app0", self.K)
        with zipfile.ZipFile(y) as z, zipfile.ZipFile(self.d / "kilik.zip", "w") as w:
            for i in z.namelist():
                w.writestr(i, z.read(i) if i != "paket.json" else json.dumps({**json.loads(z.read(i)), "ortam": self.K.ortam}))
        self.ret("Yazılım bu kartın değil", paket=self.d / "kilik.zip")
        self.assertEqual((self.servis.olay, self.cagri(), self.lg.pin), ([], [], {}))      # servis bile durmadı

    def test_kart_duymuyorsa(self):
        """Kart konuşuyor, sorulara cevap vermiyor: yükleme denenmez, şeritte R7 söylenir."""
        port = SahtePort(("0.2.0", 0, 0), sagir=True)
        d = Y.dinle(lambda: port, 1.0)
        self.assertEqual((d["duydu"], d["drive"]), (False, 0))
        with mock.patch.object(Y, "dinle", lambda ac, sure: d), self.assertRaises(Y.Olmaz) as e:
            Y.yukle({}, self.paket, self.K, servis=self.servis, hatlar=lambda: self.fail("hatlara dokunuldu"), port_ac=lambda: port, on=[str(self.et)], yaz=lambda s: None)
        self.assertIn(self.K.sorun["sagir"], str(e.exception))
        self.assertEqual("R7" in str(e.exception), self.K is B.SERIT)
        self.assertEqual(self.cagri(), [])
        self.assertTrue(self.servis.a)

    def test_esptool_hatasi(self):
        for is_ in ("write_flash", "verify_flash"):
            with self.subTest(is_), mock.patch.dict(os.environ, {"ET_" + is_: "2"}):
                self.lg = SahteLg()
                self.ret(f"esptool {is_} başarısız")
        with mock.patch.dict(os.environ, {"ET_write_flash": "2"}), self.assertRaises(Y.Olmaz) as e:
            self.lg = SahteLg()
            self.yukle()
        self.assertIn("R7 direnci" if self.K is B.SERIT else "40'lı uca", str(e.exception))

    def test_yeni_surum_gelmezse(self):
        self.ret("yeni sürümle açılmadı (okunan 0.2.0)", sonra=("0.2.0", 0, 0))

    def test_ctrl_c_ve_sonlandirma(self):
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            with self.subTest(s), mock.patch.dict(os.environ, {"ET_SN": "20"}):
                self.lg = SahteLg()
                t0 = time.monotonic()

                def vur():
                    n = len(self.cagri())
                    while len(self.cagri()) == n and time.monotonic() - t0 < 10:
                        threading.Event().wait(0.02)
                    os.kill(os.getpid(), s)
                threading.Thread(target=vur, daemon=True).start()
                self.ret("Yarıda kesildi")
                self.assertLess(time.monotonic() - t0, 12)

    def test_usb_li_aracta_calismaz(self):
        err = io.StringIO()
        with mock.patch.object(sys, "argv", ["kart_yukle.py", str(self.paket)]), contextlib.redirect_stderr(err):
            self.assertEqual(Y.main(), 1)
        self.assertIn("USB'ye bağlı", err.getvalue())


class YukleyiciSerit(Yukleyici):
    """Aynı sınamalar ana aracın kartıyla."""
    K, OTEKI = B.SERIT, B.BEYIN


if __name__ == "__main__":
    unittest.main()
