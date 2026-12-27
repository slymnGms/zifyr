# -*- coding: utf-8 -*-
"""Stüdyo sayfası gerçek sunucuda: yetki, hesap uçları, şablon dosyası, güvenlik başlığı (../studyo.py)."""
import base64
import hashlib
import io
import json
import re
import shutil
import subprocess
import unittest
import zipfile
from pathlib import Path

from tests.test_karakter_defter import Canli, Web

import kaplama

PI = Path(__file__).resolve().parents[1]


class Studyo(Canli):
    async def test_yalniz_sahip(self):
        for yol in ("/api/studyo", "/api/studyo/sablon.pdf?t={}"):
            async with self.telefon().get(self.kok + yol) as r:
                self.assertIn(r.status, (401, 403))

    async def test_uclar(self):
        s = await self.sahip()
        async with s.get(self.kok + "/api/studyo") as r:
            d = await r.json()
        self.assertTrue(d["zifyr"] and d["garaj"]["parca"]["sasi"] and d["kaplama"]["desen"]["egik"])
        kod, y = await self.post(s, "/api/studyo/garaj", {"secim": [{"pinyon": "18"}]})
        self.assertEqual((kod, len(y["liste"])), (200, 2))
        self.assertEqual((await self.post(s, "/api/studyo/garaj", {"secim": [{"pinyon": "99"}]}))[0], 409)
        self.assertEqual((await self.post(s, "/api/studyo/garaj", []))[0], 409)
        kod, y = await self.post(s, "/api/studyo/kaplama", d["kaplama"]["ornek"])
        self.assertEqual(kod, 200, y)
        self.assertTrue(all(len(f["xyz"]) % 9 == 0 and f["cm2"] > 0 for f in y["folyo"]))
        self.assertEqual((await self.post(s, "/api/studyo/kaplama", {"zemin": "mavi", "katman": []}))[0], 409)
        asil, kaplama.onizleme = kaplama.onizleme, None      # aynı tasarım yeniden hesaplanmaz
        try:
            self.assertEqual(await self.post(s, "/api/studyo/kaplama", d["kaplama"]["ornek"]), (200, y))
        finally:
            kaplama.onizleme = asil

    async def test_sablon_iner(self):
        s = await self.sahip()
        for tur in ("pdf", "zip"):
            async with s.get(self.kok + f"/api/studyo/sablon.{tur}", params={"t": json.dumps(kaplama.ORNEK)}) as r:
                veri = await r.read()
                self.assertEqual(r.status, 200)
                self.assertTrue(r.headers["Content-Disposition"].startswith("attachment"))
            self.assertTrue(veri.startswith(b"%PDF" if tur == "pdf" else b"PK"))
        with zipfile.ZipFile(io.BytesIO(veri)) as z:
            self.assertEqual(len(z.namelist()), len(kaplama.sayfalar(kaplama.oku(kaplama.ORNEK))))
        async with s.get(self.kok + "/api/studyo/sablon.pdf?t=x") as r:
            self.assertEqual(r.status, 409)

    async def test_hareket_ederken_hesaplamaz(self):
        s = await self.sahip()
        self.p.kumanda.hareketsiz = lambda: False
        kod, y = await self.post(s, "/api/studyo/kaplama", kaplama.ORNEK)
        self.assertEqual((kod, y["hata"]), (409, "ret"))
        self.assertIn("dur", y["metin"])

    async def test_sayfa_basligi_3b_modele_izin_verir(self):
        s = await self.sahip()
        async with s.get(self.kok + "/studyo") as r:
            self.assertEqual(r.status, 200)
            p, html = r.headers["Content-Security-Policy"], await r.text()
        h = re.search(r'<script type="importmap">(.*?)</script>', html, re.S).group(1)
        self.assertIn("'sha256-" + base64.b64encode(hashlib.sha256(h.encode()).digest()).decode() + "'", p)
        self.assertIn("worker-src 'self' blob:", p)
        self.assertNotIn("unsafe-inline", p)
        self.assertEqual(len(re.findall(r"<script(?![^>]*src=)", html)), 1)      # haritadan başka satır içi betik yok
        for u in re.findall(r'(?:src|href)="(/s/[^"]+)"', html) + ["/s/studyo-3b.js", "/s/uc/draco/draco_decoder.wasm", "/s/uc/model/zifyr_v3.glb"]:
            async with s.get(self.kok + u) as r:
                self.assertEqual(r.status, 200, u)


@unittest.skipUnless(shutil.which("node"), "node yok")
class Betik(unittest.TestCase):
    def test_modul_sozdizimi(self):
        for ad in ("studyo", "studyo-3b"):
            r = subprocess.run(["node", "--input-type=module", "--check"], input=(PI / f"static/{ad}.js").read_text(encoding="utf-8"), capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_her_ayarin_ve_parcanin_adi_var(self):
        import sanal_garaj
        m = (PI / "static/studyo.js").read_text(encoding="utf-8")
        ayar = re.search(r"const AYAR = \{(.*?)\};", m).group(1)
        for _, _, a in kaplama.DESEN.values():
            for k in a:
                self.assertRegex(ayar, rf"\b{k}: \[")
        for p in sanal_garaj.PARCA:
            self.assertRegex(m, rf"\b{p}: '")
        h = sanal_garaj.hesapla(sanal_garaj.oku({}))
        for k in re.findall(r"\['(\w+)', '[^']+', ' ", re.search(r"const OLCUT = \[(.*?)\];", m).group(1)):
            self.assertIn(k, h)


def load_tests(loader, tests, _):
    s = unittest.TestSuite()
    for c in (Studyo, Betik):
        s.addTests(c(n) for n in loader.getTestCaseNames(c) if not (c is Studyo and Web and hasattr(Web, n)))
    return s


if __name__ == "__main__":
    unittest.main()
