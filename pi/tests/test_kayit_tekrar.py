# -*- coding: utf-8 -*-
"""Kayıt izleme hesapları (static/surus-hesap.js) node ile; tekrar ekranının araca komut göndermediği kaynaktan. node yoksa hesaplar atlanır.
Çalıştır:  python3 -m unittest tests.test_kayit_tekrar"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from guncelleme import kod_mu

STATIK = Path(__file__).resolve().parent.parent / "static"


@unittest.skipUnless(shutil.which("node"), "node kurulu değil")
class Hesap(unittest.TestCase):
    def js(self, govde):
        kod = f"import * as H from {json.dumps((STATIK / 'surus-hesap.js').as_uri())};\nconst c = (() => {{ {govde} }})(); console.log(JSON.stringify(c));"
        r = subprocess.run(["node", "--input-type=module", "-e", kod], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_duz_yol(self):
        x, z, uzun = self.js("const t=[...Array(101).keys()].map(i=>i/20), Y=H.yolHesapla(t,{v:t.map(()=>2),gz:t.map(()=>0)}); return [Y.x[100],Y.z[100],Y.uzun]")
        self.assertAlmostEqual(x, 0, 5)
        self.assertAlmostEqual(z, 10, 3)
        self.assertAlmostEqual(uzun, 10, 3)

    def test_sola_donus_arti_x(self):
        """Jiroskop artı = sola, x artı = sol. 90 derece dönüş, yarıçap v/w."""
        x, z, yon = self.js("const t=[...Array(41).keys()].map(i=>i/20), Y=H.yolHesapla(t,{v:t.map(()=>1),gz:t.map(()=>45)}); return [Y.x[40],Y.z[40],Y.yon[40]]")
        self.assertAlmostEqual(yon, 1.5708, 3)
        self.assertAlmostEqual(x, 1.2732, 2)
        self.assertAlmostEqual(z, 1.2732, 2)

    def test_jiroskopsuz_direksiyondan(self):
        """Direksiyon artı = sağ: araç sağa (x eksi) gider. Geri giderken ters döner."""
        ileri, geri = self.js("const t=[...Array(41).keys()].map(i=>i/20), f=(v)=>H.yolHesapla(t,{v:t.map(()=>v),d:t.map(()=>10)}); return [f(1),f(-1)].map(Y=>[Y.x[40],Y.yon[40]])")
        self.assertLess(ileri[0], 0)
        self.assertLess(ileri[1], 0)
        self.assertGreater(geri[1], 0)

    def test_boslukta_yol_uydurulmaz(self):
        self.assertAlmostEqual(self.js("return H.yolHesapla([0,.05,5,5.05],{v:[2,2,2,2]}).uzun"), 0.2, 5)
        self.assertEqual(self.js("return H.yolHesapla([0,.05,.1],{v:[2,null,2]}).uzun"), 0)
        self.assertEqual(self.js("return H.yolHesapla([0,.05,.1],{}).uzun"), 0)

    def test_ara_deger(self):
        self.assertEqual(self.js("const t=[0,.1,3], a=[0,1,9]; return [H.ara(t,a,.05),H.ara(t,a,2),H.ara(t,a,9),H.ara(t,[null,1,1],.05),H.ara(t,undefined,1)]"), [0.5, 1, 9, None, None])

    def test_g_tepesi_saklanmaz(self):
        t = "const t=[0,.05,.1,.15,.2,.5];"
        self.assertEqual(self.js(t + "const s={ax:[0,3,0,0,0,0],ay:[0,4,0,0,0,0]}; return [H.gDegeri(t,s,.1),H.gDegeri(t,s,.5)]"), [5, 0])
        self.assertEqual(self.js(t + "return H.gDegeri(t,{ax:[0,0,0,0,0,0],ay:[0,0,0,0,0,0],gt:[0,3.6,0,0,0,0]},.1)"), 3.6)
        self.assertIsNone(self.js(t + "return H.gDegeri(t,{v:[1,1,1,1,1,1]},.1)"))

    def test_yazilar(self):
        self.assertEqual(self.js("return [H.yaziAn([0,1],{v:[-2,-2]},0).hiz, H.yaziAn([0,1],{},0), H.mesafeYaz(.0164), H.mesafeYaz(1.234), H.sureYaz(59.6), H.sureYaz(3720)]"),
                         ["7,2", {"hiz": "—", "g": "—", "v": None, "gd": None}, ["16", "m"], ["1,23", "km"], "1 dk 0 sn", "1 sa 2 dk"])

    def test_kare_secimi(self):
        self.assertEqual(self.js("const k=[[0,'on',1],[.2,'on',2],[.4,'on',3]]; return [-1,.2,.39,9].map(x=>H.kareAn(k,x)[2])"), [1, 2, 2, 3])


class YalnizIzler(unittest.TestCase):
    """Kayıt ekranları araca komut göndermez."""

    def test_komut_yok(self):
        for ad in ("surus-tekrar.js", "surus-yonetmen.js", "surus-video.js", "surus-hesap.js", "surus-aktar.js", "surus-ozet.js", "surus-kayit.js"):
            s = (STATIK / ad).read_text(encoding="utf-8")
            self.assertNotRegex(s, r"WebSocket|\.gonder\(|type:\s*'drive'|/api/|arka\.(guc|kilit|ayar)|\.basla\(\)", ad)
            for yol in re.findall(r"(?:fetch|getir)\(\s*[`']([^`'$]*)", s):
                self.assertTrue(yol.startswith("/kayit/"), f"{ad}: {yol}")

    def test_internetten_dosya_yok(self):
        """Araçta internet olmayabilir: 3D kitaplık ve çözücü araçtan gelir."""
        for ad in ("surus-tekrar.js", "surus-yonetmen.js", "surus-video.js", "index.html"):
            s = (STATIK / ad).read_text(encoding="utf-8")
            self.assertNotRegex(s, r"(?:src|href|from|import)\s*[=(]?\s*[\"']https?://", ad)
        m = re.search(r'<script type="importmap">(.*?)</script>', (STATIK / "index.html").read_text(encoding="utf-8"), re.S)
        for yol in json.loads(m[1])["imports"].values():
            self.assertRegex(yol, r"^\.?/s/uc/")
            self.assertTrue((STATIK / yol.split("/s/", 1)[1]).exists(), yol)
        for ad in ("draco/draco_decoder.wasm", "draco/draco_wasm_wrapper.js", "LICENSE"):
            self.assertTrue((STATIK / "uc" / ad).is_file(), ad)

    def test_model_guncel_ve_pakette(self):
        """Güncelleme paketi yalnız pi klasörünü taşır: modelin kopyası static içinde ve aslıyla aynı olmalı (panel/uret.py kopyalar)."""
        for ad in ("zifyr_v3.glb", "zifyr_v3.json"):
            k = STATIK / "uc/model" / ad
            self.assertEqual(k.read_bytes(), (STATIK.parent.parent / "assets/model" / ad).read_bytes(), "python3 -B panel/uret.py çalıştır")
            self.assertTrue(kod_mu(k.relative_to(STATIK.parent).as_posix()))

    def test_kayit_acikken_surus_komutu_sifir(self):
        s = (STATIK / "surus.js").read_text(encoding="utf-8")
        self.assertRegex(s, r"kapali = !!this\.kayit\.pencere \|\|")
        self.assertRegex(s, r"if \(u\.kayit\.pencere && k !== 'Space'\) return;")


if __name__ == "__main__":
    unittest.main()
