# -*- coding: utf-8 -*-
"""Belgede arama: üretici (tools/belge_uret.py), arama kuralları (static/belge-ara.js, node ile). Çalıştır:  python3 -m unittest tests.test_belge"""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

PI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PI / "tools"))
import belge_uret  # noqa: E402

NODE = shutil.which("node")


class Uretici(unittest.TestCase):
    def test_bol(self):
        self.assertEqual(belge_uret.bol("# A\ngiriş\n```\n# baş değil\n```\n## **B** `x`\n![r](a.png)\n[ad](http://x.y) son"),
                         [(1, "A", "giriş\n```\n# baş değil\n```"), (2, "B x", "ad son")])

    def test_dosya_gecerli(self):
        """Dosya belgelerden geri kalabilir (belge değişince üretici koşulur); ama yapısı tam, dışlanan belge içinde yok."""
        d = json.loads((PI / "static/belge.json").read_text(encoding="utf-8"))
        self.assertGreater(len(d["bolum"]), 300)
        for bi, duzey, bas, _ in d["bolum"]:
            self.assertTrue(0 <= bi < len(d["belge"]) and 1 <= duzey <= 6 and bas)
        self.assertEqual(d["bolum"][d["uyari"]][2], "Güvenlik")
        self.assertFalse({Path(a).stem for a, _ in d["belge"]} & belge_uret.DISI)
        self.assertNotRegex(json.dumps(d), r"\]\(https?:")


class Kart(unittest.TestCase):
    def test_kart_turu(self):
        """Seri hatlı kartta kablo adımları değişir; USB'li kartta ve kartsız araçta temel adımlar kalır."""
        import types

        import belge
        p = lambda b: types.SimpleNamespace(zones=None if b == "yok" else types.SimpleNamespace(board=b))      # noqa: E731
        k = lambda uart: types.SimpleNamespace(uart=uart, kart=types.SimpleNamespace(tur="serit"))      # noqa: E731
        self.assertEqual([belge.kart(p(x)) for x in ("yok", None, k(False), k(True))], [None, None, None, "serit"])
        self.assertIn("U-037", json.loads((PI / "static/ariza-cozum.json").read_text(encoding="utf-8"))["serit"])


@unittest.skipUnless(NODE, "node yok")
class Ara(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.SORU = ["pili nasıl çıkarırım", "PİLİ NASIL ÇIKARIRIM?", "pil şişti ne yapmalıyım", "nöbet modu nasıl açılır", "hız sabitleme", "kamera camı nasıl temizlenir", "ESC gaz öğretme",
                    "en iyi kahve makinesi", "yarın hava nasıl olacak", "pasta tarifi", "ne demek", "", "fan dönmüyor"]
        kod = """import fs from 'fs'; const {Arama, kodBul} = await import(process.argv[1]); const d = JSON.parse(fs.readFileSync(process.argv[2])), a = new Arama(d);
          const s = JSON.parse(process.argv[3]), t = performance.now();
          const l = s.map((q) => { const r = a.ara(q); return [r.map((i) => d.bolum[i][2]), !!a.guc(q, r)]; });
          console.log(JSON.stringify({ l, ms: (performance.now() - t) / s.length, kod: ['U-037 ne demek', 'u37', 'p 10', 'B12 vitamini', 'usb 20', '(C-061)', 'U-0371'].map(kodBul),
            gecen: a.kodda('P-053').every((i) => d.bolum[i][3].includes('P-053') || d.bolum[i][2].includes('P-053')), kodAra: a.kodAra('fan dönmüyor', { 'P-067': ['Ön fan dönmüyor', 'U'], 'P-010': ['Batarya düşük', 'U'] }) }));"""
        r = subprocess.run([NODE, "--input-type=module", "-e", kod, (PI / "static/belge-ara.js").as_uri(), str(PI / "static/belge.json"), json.dumps(cls.SORU)],
                           capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr
        cls.c = json.loads(r.stdout)
        cls.y = dict(zip(cls.SORU, cls.c["l"]))

    def test_dogru_bolum_ilk_sirada(self):
        for s, b in {"pili nasıl çıkarırım": "6. Aletsiz pil değişimi", "PİLİ NASIL ÇIKARIRIM?": "6. Aletsiz pil değişimi", "pil şişti ne yapmalıyım": "Güvenlik", "nöbet modu nasıl açılır": "Nöbet modu",
                     "hız sabitleme": "1. Hız sabitleme", "kamera camı nasıl temizlenir": "Kirli kamera uyarısı", "ESC gaz öğretme": "7. ESC’ye gazı öğret"}.items():
            self.assertEqual(self.y[s][0][:1], [b], s)

    def test_bulamazsa_bos_doner(self):
        for s in ("en iyi kahve makinesi", "yarın hava nasıl olacak", "pasta tarifi", "ne demek", ""):
            self.assertEqual(self.y[s][0], [], s)

    def test_guc_sorusunda_uyari(self):
        self.assertTrue(self.y["pili nasıl çıkarırım"][1])
        self.assertFalse(self.y["nöbet modu nasıl açılır"][1])

    def test_kod(self):
        self.assertEqual(self.c["kod"], ["U-037", "U-037", "P-010", "B-012", None, "C-061", None])
        self.assertTrue(self.c["gecen"])
        self.assertEqual(self.c["kodAra"], ["P-067"])

    def test_hizli(self):
        self.assertLess(self.c["ms"], 200)


if __name__ == "__main__":
    unittest.main()
