# -*- coding: utf-8 -*-
"""Denetim panelinin ekransız sınaması: python3 -B laptop/test_masaustu.py"""
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import masaustu as m      # noqa: E402

BETIK = (Path(__file__).resolve().parent / "zifyr.sh").read_text(encoding="utf-8")


class Hesap(unittest.TestCase):
    def test_metin(self):
        self.assertEqual(m.kisalt("sürüş ekranı", 6), "sürüş…")
        self.assertEqual(m.kisalt("a\tb\x1b", 9), "a b ")
        self.assertTrue(all(m.en(x) <= 20 for x in m.sar("Kart gerekmez. Araç ve sensörler benzetimdir.", 20)))

    def test_cubuk_ve_iz(self):
        self.assertEqual((m.cubuk(0, 4), m.cubuk(0.5, 4), m.cubuk(9, 4)), ("░░░░", "██░░", "████"))
        self.assertEqual(m.iz([0, 0.1, 10], 5, 10), "   ▁█")

    def test_denetim_satirlari(self):
        for ad, sonuc, d in m.denetim():
            self.assertTrue(ad and sonuc and d in ("iyi", "uyari", "kotu"), (ad, sonuc, d))


class Menu(unittest.TestCase):
    def panel(self, kart=(), canli=None):
        p = m.Panel.__new__(m.Panel)
        p.isi, p.alan, p.yazilim, p.pencere = m.Is(), 0, 0, None
        p.bag = mock.Mock(canli=canli, kok="")
        with mock.patch.object(m, "kartlar", lambda: list(kart)):
            return p, {o[0]: o for _, l in p.menu() for o in l}

    def test_kartsiz(self):
        _, o = self.panel()
        self.assertIsNone(o["Ekrandaki aracı sür"][4])
        for ad in ("Gerçek kartlarla sür", "Karta yükle", "Köprü", "Masa denemesi", "Telefon bağla"):
            self.assertTrue(o[ad][4], ad)

    def test_pi_isteyen_olcum_hic_acilmaz(self):
        _, o = self.panel(["/dev/serial/by-id/usb-Espressif_x-if00"], {})
        self.assertIsNone(o["Gaz gecikmesi"][3])
        self.assertTrue(o["Gaz gecikmesi"][4])

    def test_yukleme_iki_kartta_kapali_tek_kartta_sorar(self):
        with mock.patch.object(Path, "exists", lambda s: True):
            _, o = self.panel(["/a/usb-A-if00", "/a/usb-B-if00"])
            self.assertIn("2 kart", o["Karta yükle"][4])
            p, o = self.panel(["/a/usb-Espressif_USB_JTAG-if00"])
            o["Karta yükle"][3]()
        self.assertEqual(p.pencere[0], "sor")
        self.assertIn("Espressif USB JTAG", p.pencere[1])
        self.assertIsNone(p.isi.p)                           # onaysız başlamaz

    def test_butun_isler_betikte_var(self):
        p, o = self.panel(["/a/usb-A-if00"], {})
        cagri = []
        p.basla = lambda ad, *k: cagri.append((ad, k))
        p.sor = lambda metin, is_: is_()
        for ad, x in o.items():
            if ad in m.ISLER:
                x[3]()
                self.assertIn(cagri[-1][0], m.ISLER[ad])
        self.assertEqual(len(cagri), len(m.ISLER))
        for _, k in cagri:
            self.assertRegex(BETIK, rf"(?m)^  {re.escape(k[0])}\)")


class Isler(unittest.TestCase):
    def test_cikti_kod_ve_durdurma(self):
        i = m.Is()
        i.basla("dene", ["sh", "-c", "echo sürüş; exit 3"])
        self._bekle(lambda: i.kod is not None)
        self.assertEqual((list(i.satir), i.kod), (["sürüş"], 3))
        i.basla("uzun", ["sleep", "30"])
        i.dur(6)
        self.assertFalse(i.surer)

    def test_karsi_bilgisayarin_komutu_kaybolmaz(self):
        i = m.Is()
        i.basla("Mac’teki oyun", ["sh", "-c", "echo \"Oyun bekleniyor. Mac'te: ./linux-arac.sh 192.168.1.20:8190 012345\"; seq 500; sleep 30"])
        self._bekle(lambda: i.satir and i.satir[-1] == "500")
        self.assertEqual(i.karsi, "./linux-arac.sh 192.168.1.20:8190 012345")
        i.dur(6)
        i.basla("başka", ["true"])
        self.assertIsNone(i.karsi)

    def test_garaj_isi_kodu_gosterir_ve_stop_garaja_gider(self):
        i = m.Is()
        i.basla("Garaj", ["sh", "-c", "printf '  Aynı ağdan:      http://192.168.1.50:8220\\n  Giriş kodu:      123 456\\n\\n  Mac’te aç:       bash zifyr/garaj/mac.sh 192.168.1.50\\n  Bağlantı kodu:   ABCD EFGH JKLM   (Mac bir kez sorar)\\n'; sleep 30"])
        self._bekle(lambda: i.garaj and "Bağlantı" in i.garaj)
        self.assertEqual(i.garaj, "Aynı ağdan: http://192.168.1.50:8220. Giriş kodu: 123 456. Mac’te aç: bash zifyr/garaj/mac.sh 192.168.1.50. Bağlantı kodu: ABCD EFGH JKLM.")
        p = m.Panel.__new__(m.Panel)
        p.isi, p.bag, soz = i, None, []
        p.bildir = lambda s, *_: soz.append(s)
        with mock.patch.object(m, "GARAJ_KAPI", 9):
            p.stop()
        self.assertIn("ULAŞMADI", soz[0])
        i.dur(6)

    def test_arka_planda_baslasa_da_hemen_durur(self):
        eski = signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            i, t = m.Is(), time.monotonic()
            i.basla("uzun", ["sleep", "30"])
            i.dur(6)
            self.assertFalse(i.surer)
            self.assertLess(time.monotonic() - t, 4)         # 5 sn'deki zorla kapatmaya kalmadan
        finally:
            signal.signal(signal.SIGINT, eski)

    def _bekle(self, f):
        t = time.monotonic()
        while not f() and time.monotonic() - t < 5:
            time.sleep(0.02)

    def test_stop_ulasmazsa_soyler(self):
        with mock.patch.object(m, "KAPI", 9):
            b = m.Baglanti.__new__(m.Baglanti)
            b.kok = "http://127.0.0.1:9"
            self.assertFalse(b.stop())

    def test_kod_dosyasini_yalniz_sahibi_okur(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(m, "AYAR", Path(d)), mock.patch.object(m, "ISTEK", Path(d) / "i"):
            b = m.Baglanti.__new__(m.Baglanti)
            b._iste = lambda *a, **k: None
            self.assertRegex(b.kod_ac(), r"^\d{6}$")
            self.assertEqual(os.stat(Path(d) / "i").st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
