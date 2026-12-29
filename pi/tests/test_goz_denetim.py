# -*- coding: utf-8 -*-
"""Göz denemesi: denetim kuralları, MJPEG vermeyen kameranın yedek yolu, mn-78 profili, kurulum seçeneği ve aracın kendi ağı."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

PI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PI))
import arac
import zifyr as bm
import goz_denetim as G

MJPG = "\t[0]: 'MJPG' (Motion-JPEG, compressed)\n\t[1]: 'YUYV' (YUYV 4:2:2)\n"
YUYV = "\t[0]: 'YUYV' (YUYV 4:2:2)\n"


class Kurallar(unittest.TestCase):
    def test_kamera(self):
        for aygit, b, bek in ((None, None, G.KOTU), ("/dev/video0", MJPG, G.IYI), ("/dev/video0", YUYV, G.DIKKAT),
                              ("/dev/video0", "[0]: 'H264'", G.KOTU), ("/dev/video0", None, G.DIKKAT)):
            self.assertEqual(G.kamera_sonuc(aygit, b)[0], bek, b)

    def test_kare(self):
        for a, bek in (((360, 15), G.IYI), ((180, 15), G.DIKKAT), ((60, 15), G.KOTU), ((0, 0.0), G.KOTU), ((300, 15, 3.0), G.KOTU)):
            self.assertEqual(G.kare_sonuc(*a)[0], bek, a)

    def test_guc(self):
        t = "throttled={}\n".format
        for once, sonra, bek in (("0x0", "0x0", G.IYI), ("0x0", "0x50005", G.KOTU), ("0x0", "0x50000", G.KOTU), ("0x50000", "0x50000", G.KOTU),
                                 ("0x0", "0x80008", G.DIKKAT), ("0x0", "0x20002", G.DIKKAT)):
            self.assertEqual(G.guc_sonuc(t(once), t(sonra))[0], bek, sonra)
        self.assertIn("ölçüm sırasında", G.guc_sonuc(t("0x0"), t("0x50000"))[1])
        self.assertIn("bu açılışta", G.guc_sonuc(t("0x50000"), t("0x50000"))[1])
        self.assertEqual(G.guc_sonuc(None, None)[0], G.DIKKAT)       # okunamayan "iyi" sayılmaz

    def test_isi_ve_ag(self):
        self.assertEqual([G.isi_sonuc(c)[0] for c in (45, 72, 81, None)], [G.IYI, G.DIKKAT, G.KOTU, G.DIKKAT])
        self.assertEqual(G.ag_sonuc("", None, "x")[0], G.KOTU)
        self.assertIn("http://10.42.0.1:8080", G.ag_sonuc("10.42.0.1 fe80::1\n", None, "x")[1])
        ev = G.ag_sonuc("192.168.1.20 fd00::2\n", "no:90:Komşu\nyes:71:Ev:5G\n", "zifyr")
        self.assertEqual(ev[0], G.IYI)
        self.assertIn("http://zifyr.local:8080", ev[1])
        self.assertEqual(G.ag_sonuc("192.168.1.20", "yes:22:Ev", "x")[0], G.DIKKAT)

    def test_cikis_kodu(self):
        with mock.patch("builtins.print") as p:
            self.assertEqual(G.yaz([("Kamera", G.IYI, "a", None), ("Güç", G.DIKKAT, "b", "c")]), 0)
            self.assertEqual(G.yaz([("Kamera", G.KOTU, "a", "b")]), 1)
        self.assertIn("HAZIR DEĞİL", p.call_args[0][0])

    def test_olcum_donmayi_gorur(self):
        class Kam:
            kare_t, t0 = 0.0, time.monotonic()

            def wait(self, _):
                time.sleep(0.01)
                if time.monotonic() - self.t0 < 0.4:
                    self.kare_t = time.monotonic()
        adet, sure, uzun, en = G.olc(Kam(), 1.0, isi=lambda: 50.0)
        self.assertGreater(adet, 5)
        self.assertGreater(uzun, 0.4)
        self.assertEqual(en, 50.0)
        self.assertAlmostEqual(sure, 1.0, delta=0.3)

    def test_servis_hatada_da_geri_acilir(self):
        cagri = []
        with mock.patch.object(G, "servis_acik", return_value=True), mock.patch.object(G, "calistir", return_value=None), mock.patch("builtins.print"), \
                mock.patch.object(G, "kamera_olc", side_effect=RuntimeError), \
                mock.patch.object(G.subprocess, "run", side_effect=lambda k, **_: cagri.append(k[2]) or mock.Mock(returncode=0)):
            with self.assertRaises(RuntimeError):
                G.main([])
        self.assertEqual(cagri, ["stop", "start"])


class YuyvKamera(unittest.TestCase):
    def ac(self, liste, size=(640, 480), **k):
        with mock.patch.object(bm.subprocess, "run", return_value=mock.Mock(stdout=liste)) as r, mock.patch.object(bm.subprocess, "Popen") as p, \
                mock.patch.object(bm.shutil, "which", return_value="/usr/bin/ffmpeg"):
            p.return_value.stdout.read1.return_value = b""
            if isinstance(liste, Exception):
                r.side_effect = liste
            kam = bm.UsbCamera("/dev/video0", size, 24, k.pop("flip", False), k.pop("copy", False), **k)
        return kam, p.call_args[0][0]

    def test_mjpeg_varsa_degismez(self):
        for liste in (MJPG, "", FileNotFoundError()):
            kam, cmd = self.ac(liste, ham=True)
            self.assertEqual(cmd[cmd.index("-input_format") + 1], "mjpeg")
            self.assertIn("mjpeg2jpeg", cmd)
            self.assertIsNotNone(kam.ham)

    def test_yuyv(self):
        kam, cmd = self.ac(YUYV, size=(1920, 1080), ham=True, copy=True)
        self.assertEqual(cmd[cmd.index("-input_format") + 1], "yuyv422")
        self.assertEqual(cmd[cmd.index("-video_size") + 1], "640x480")
        self.assertNotIn("copy", cmd)                        # ham görüntü JPEG diye aktarılmaz
        self.assertIsNone(kam.ham)
        self.assertEqual((lambda c: c[c.index("-video_size") + 1])(self.ac(YUYV, size=(320, 240))[1]), "320x240")

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg yok")
    def test_yuyv_gercek_ffmpeg(self):
        """v4l2 yerine aynı biçimde ham YUYV üreten kaynak: ffmpeg'in geri kalan komutu gerçektir."""
        with tempfile.TemporaryDirectory() as d:
            ham = Path(d) / "k.yuv"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=640x480:rate=24", "-t", "4", "-pix_fmt", "yuyv422", "-f", "rawvideo", str(ham)], check=True)
            asil = bm.usb_komut

            def komut(giris, *a):
                self.assertEqual(giris[:4], ["-f", "v4l2", "-input_format", "yuyv422"])
                return asil(["-re", "-f", "rawvideo", "-pixel_format", "yuyv422", "-video_size", "640x480", "-framerate", "24", "-i", str(ham)], *a)
            with mock.patch.object(bm, "usb_komut", komut), mock.patch.object(bm.UsbCamera, "yalniz_yuyv", staticmethod(lambda dev: True)):
                kam = bm.UsbCamera("/dev/video0", (640, 480), 24, False, False, ham=True)
            try:
                adet, sure, _, _ = G.olc(kam, 2.0, isi=lambda: None)
                self.assertGreater(adet / sure, 15)
                self.assertEqual(kam.frame[:2] + kam.frame[-2:], b"\xff\xd8\xff\xd9")
            finally:
                kam.close()
                kam.proc.wait(5)


class Profil(unittest.TestCase):
    def test_mn78(self):
        c = bm.load_config(str(PI / "config.json"), "mn-78")
        self.assertEqual((c["drive"], c["donanim"]["kartlar"], c["camera"], c["sonars"]), ("yok", [], "usb", []))
        g, p = c["geometry"], arac.oku(PI / "araclar" / "mn-78.json")
        self.assertEqual((g["wheelbase_m"], round(g["front_m"] + g["rear_m"], 3)), (0.215, 0.36))
        self.assertIn("ÖLÇÜLECEK", p["_geometry"])
        self.assertIn("ÖLÇÜLECEK", p["_konfor"])
        self.assertEqual(c["olculdu"], {})


class Ag(unittest.TestCase):
    """zifyr-ag.sh, sahte nmcli ile."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="zifyr-ag-"))
        self.addCleanup(shutil.rmtree, self.d, True)
        n = self.d / "nmcli"
        n.write_text('#!/bin/bash\necho "$*" >>"$D/gunluk"\ncase "$*" in\n'
                     '  *GENERAL.STATE*) cat "$D/durum" ;;\n'
                     '  "-g connection.id"*) [[ -f $D/var ]] ;;\n'
                     '  *"connection add"*) touch "$D/var" ;;\nesac\n')
        n.chmod(0o755)
        self.env = {**os.environ, "PATH": f"{self.d}:{os.environ['PATH']}", "D": str(self.d), "ZIFYR_BEKLE": "2", "ZIFYR_ADIM": "1"}

    def kos(self, *k, **a):
        return subprocess.run(["bash", str(PI / "zifyr-ag.sh"), *k], env=self.env, capture_output=True, text=True, **a)

    def gunluk(self):
        return (self.d / "gunluk").read_text().splitlines()

    def test_kur_parolali_ve_yinelenir(self):
        from kurulum_denet import parola_guclu
        self.assertEqual((self.kos("kur").returncode, self.kos("kur").returncode), (0, 0))
        ekle = [s for s in self.gunluk() if "connection add" in s]
        self.assertEqual(len(ekle), 1)                       # ikinci kurulum parolayı değiştirmez
        self.assertIn("key-mgmt wpa-psk", ekle[0])
        self.assertTrue(parola_guclu(ekle[0].split("wifi-sec.psk ")[1]))

    def izle(self, durum, sn):
        (self.d / "durum").write_text(durum)
        with self.assertRaises(subprocess.TimeoutExpired):
            self.kos("izle", timeout=sn)
        return [s for s in self.gunluk() if s == "connection up zifyr-arac"]

    def test_wifi_varken_ag_acilmaz(self):
        self.assertEqual(self.izle("100 (connected)\n", 4), [])

    def test_wifi_yoksa_ag_acilir(self):
        self.assertTrue(self.izle("30 (disconnected)\n", 4))


class Kurulum(unittest.TestCase):
    def test_kartla_birlikte_olmaz(self):
        r = subprocess.run(["bash", str(PI / "install.sh"), "--goz", "--kart"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("birlikte olmaz", r.stderr)


if __name__ == "__main__":
    unittest.main()
