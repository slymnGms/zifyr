# -*- coding: utf-8 -*-
"""Küçük dosyalar güç kesilince yarım kalmaz (disk.py)."""
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import disk


class Disk(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)

    def test_sira_fsync_sonra_yerine_koyma(self):
        """İçerik diske inmeden ad değişirse güç kesilince dosya boş açılır."""
        is_, fsync, replace = [], os.fsync, os.replace
        with mock.patch.object(os, "fsync", lambda fd: (is_.append("fsync"), fsync(fd))), mock.patch.object(os, "replace", lambda a, b: (is_.append("koy"), replace(a, b))):
            disk.yaz(self.d / "alt" / "x.json", "yeni")
        self.assertEqual(is_, ["fsync", "koy", "fsync"])
        self.assertEqual((self.d / "alt" / "x.json").read_text(), "yeni")

    def test_kesilirse_eskisi_durur(self):
        y = self.d / "x.json"
        y.write_text("eski")
        for ad in ("fsync", "replace"):
            with mock.patch.object(os, ad, side_effect=OSError("güç kesildi")), self.assertRaises(OSError):
                disk.yaz(y, "yeni")
            self.assertEqual(y.read_text(), "eski")

    def test_arkada_en_yenisi_yazilir_cagiran_beklemez(self):
        kapi, yazilan, asil = threading.Event(), [], disk.yaz

        def yavas(yol, m):
            kapi.wait(5)
            yazilan.append(m)
            asil(yol, m)
        y = self.d / "x.json"
        with mock.patch.object(disk, "yaz", yavas):
            for i in range(50):
                disk.arkada(y, str(i), self.fail)            # yazıcı takılıyken hepsi hemen döner
            kapi.set()
            self.assertTrue(disk.bosalt())
        self.assertEqual(y.read_text(), "49")
        self.assertLessEqual(len(yazilan), 2)

    def test_hata_bildirilir_yazici_surer(self):
        hata = []
        (self.d / "dosya").write_text("")
        disk.arkada(self.d / "dosya" / "x", "1", hata.append)
        disk.arkada(self.d / "y", "2", hata.append)
        self.assertTrue(disk.bosalt())
        self.assertEqual((len(hata), (self.d / "y").read_text()), (1, "2"))


if __name__ == "__main__":
    unittest.main()
