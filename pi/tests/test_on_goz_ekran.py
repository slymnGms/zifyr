# -*- coding: utf-8 -*-
"""Ön gözün çizimi (static/surus-ongoz.js): yoldaki dolu, kenardaki köşe; uzaklık yalnız araç yazdıysa; tavan çalışmıyorsa söylenir.
Çalıştır:  python3 -m unittest tests.test_on_goz_ekran"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PI))
import on_goz  # noqa: E402

NODE = shutil.which("node")


@unittest.skipUnless(NODE, "node yok")
class Ekran(unittest.TestCase):
    def node(self, kod):
        with tempfile.TemporaryDirectory() as d:
            shutil.copy(PI / "static/surus-ongoz.js", Path(d) / "surus-ongoz.js")
            (Path(d) / "package.json").write_text('{"type": "module"}')
            (Path(d) / "is.js").write_text("import * as O from './surus-ongoz.js';\nconst yaz = (x) => console.log(JSON.stringify(x));\n" + kod, encoding="utf-8")
            r = subprocess.run([NODE, "is.js"], cwd=d, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(r.stdout)

    def test_cerceve(self):
        r = self.node("""const k = [.4, .3, .2, .4];
          yaz({ yol: O.cerceve({ tur: 'kisi', k, yol: true, d: .8 }), kenar: O.cerceve({ tur: 'arac', k, yol: false, d: null }), arac: O.cerceve({ tur: 'arac', k, yol: true, d: null }),
            sag: O.cerceve({ tur: 'top', k: [.8, .05, .19, .2], yol: false, d: null }), yok: [O.cerceve({ tur: 'koni', k, yol: true }), O.cerceve({ tur: 'top', k: null }), O.cerceve({ tur: 'top', k: [1.2, .1, .1, .1] })] });""")
        self.assertEqual((r["yol"]["yazi"], r["yol"]["m"], r["yol"]["d"].count("M")), ("Kişi", "0,8 m", 1))
        self.assertEqual((r["kenar"]["m"], r["kenar"]["d"].count("M")), ("", 4))      # ayrım yalnız renkle değil, biçimle de
        self.assertNotEqual(r["yol"]["c"], r["arac"]["c"])
        self.assertTrue(r["sag"]["t"].startswith("translate(-100%, 3px"))
        self.assertEqual(r["yok"], [None, None, None])

    def test_deger_ve_anahtarlar(self):
        r = self.node("""const soz = [], giden = [], g = new O.OnGoz((m) => soz.push(m)), dug = (k, on, tap) => ({ on, tap });
          const n = [{ tur: 'kisi', k: [.4, .3, .2, .4], yol: true, d: null }], G = { tanima: true, tavan: true, n, neden: null, kisti: true };
          const bos = g.deger(true, dug, (m) => giden.push(m)); g.oku(G); const a = g.deger(true, dug, (m) => giden.push(m)), arka = g.deger(false, dug, () => {}); a.t.tap(); a.c.tap();
          const kotu = { ...G, n: [], neden: 'Tanıma modeli yüklü değil' }; g.oku(kotu); g.oku(kotu); g.oku(G); g.oku({ ...kotu, neden: 'Ön kameradan tanıma bekleniyor' });
          yaz({ bos: [bos.v, bos.var], a: [a.v, a.soz, a.k.map((q) => q.v)], arka: arka.v, giden, soz });""")
        self.assertEqual(r["bos"], [False, False])
        self.assertEqual(r["a"], [True, "Kişi yolda", [True, False, False]])
        self.assertFalse(r["arka"])
        self.assertEqual(r["giden"], [{"type": "goz", "is": "tanima", "on": False}, {"type": "goz", "is": "tavan", "on": False}])
        self.assertEqual(r["soz"], ["Canlı görünce yavaşlama şu an çalışmıyor. Tanıma modeli yüklü değil"])      # bir kez

    def test_turler_aracla_ayni(self):
        kod = (PI / "static/surus-ongoz.js").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r"(\w+): '", re.search(r"const TUR = \{(.+?)\}", kod)[1])), set(on_goz.AD))


if __name__ == "__main__":
    unittest.main()
