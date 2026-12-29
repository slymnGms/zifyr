# -*- coding: utf-8 -*-
"""Zifyr Tanı'nın ekran düzeni (../../tani.md): 3B etiketler hiçbir ekranda ve açıda üst üste binmez, taşmaz, düğmelerin üstüne gelmez; her ölçüm ya araçta ya listededir.
Ölçen betik tani_etiket.mjs, gerçek Chrome'da koşar (yoksa atlanır). Çalıştır:  python3 -m unittest tests.test_tani_etiket"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PI / "tools"))
import tani_site  # noqa: E402

NODE = shutil.which("node")


@unittest.skipUnless(NODE, "node yok")
class Etiket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory(prefix="zifyr-tani-") as g:
            tani_site.yaz(g)
            r = subprocess.run([NODE, str(PI / "tests/tani_etiket.mjs"), g], capture_output=True, text=True, timeout=240)
        if r.returncode:
            raise AssertionError(r.stderr[-1500:])
        if r.stdout.strip() == "ATLANDI":
            raise unittest.SkipTest("Chrome yok")
        cls.S = json.loads(r.stdout.strip().splitlines()[-1])

    def sifir(self, *anahtar):
        for k in anahtar:
            with self.subTest(k):
                self.assertEqual({e: (s[k], s["orn"].get(k)) for e, s in self.S.items() if s[k]}, {})

    def test_olculen_ekranlar(self):
        self.assertEqual(len(self.S), 9)
        self.assertGreater(min(s["etiket"] for s in self.S.values()), 2000)
        self.assertEqual({e: s["sorun"] for e, s in self.S.items() if s.get("sorun")}, {})

    def test_etiketler_ust_uste_binmez(self):
        self.sifir("ustuste", "dokunma")

    def test_etiket_tasmaz_dugmeyi_ortmez(self):
        self.sifir("tasan", "dugme", "stop")

    def test_her_olcum_aracta_ya_da_listede(self):
        self.sifir("eksik")

    def test_okunur_ve_dokunulur(self):
        self.sifir("hedef")
        self.assertGreaterEqual(min(s["kucuk"] for s in self.S.values()), 12)

    def test_sayfanin_kalani(self):
        """Kesilen düğme, üst üste binen satır, yana taşan sayfa: her katman ve parça açıkken."""
        self.assertEqual({e: s["sayfa"] for e, s in self.S.items() if s["sayfa"]}, {})


if __name__ == "__main__":
    unittest.main()
