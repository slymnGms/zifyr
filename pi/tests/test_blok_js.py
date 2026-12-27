# -*- coding: utf-8 -*-
"""static/blok.js: blok taşıma, iç içe koyma ve çizilen yol. Python yorumlayıcısının sınırlarıyla aynı olmalı.   python3 -m unittest tests.test_blok_js"""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

PI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PI))
import blok  # noqa: E402


@unittest.skipUnless(shutil.which("node"), "node kurulu değil")
class Duzenleyici(unittest.TestCase):
    def js(self, govde):
        kod = f"import * as B from {json.dumps((PI / 'static/blok.js').as_uri())};const I=(c)=>({{b:'ileri',cm:c}}),T=(...ic)=>({{b:'tekrar',kez:2,ic}});console.log(JSON.stringify((()=>{{{govde}}})()));"
        r = subprocess.run(["node", "--input-type=module", "-e", kod], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_sinirlar_aracla_ayni(self):
        self.assertEqual(self.js("return [B.EN_COK,B.DERIN,B.KEZ]"), [blok.EN_COK, blok.DERIN, list(blok.KEZ)])

    def test_paletteki_her_blok_arac_icin_gecerli(self):
        turler = "['ileri','geri','sag','sol','engele','bekle','isik','sondur','hiz','tekrar','eger','dur']"
        for b in self.js(f"return {turler}.map((t)=>B.yeni(t))"):
            blok.denetle({"bloklar": [b]})

    def test_tasima(self):
        d = lambda l: [x.get("cm") or [y["cm"] for y in x["ic"]] for x in l]      # noqa: E731,E741
        r = self.js("const k=[I(10),T(I(20)),I(30)];return [B.tasi(k,[0],[3]),B.tasi(k,[0],[1,'ic',1]),B.tasi(k,[1],[1,'ic',0]),B.tasi(k,[1,'ic',0],[0]),k]")
        self.assertEqual((d(r[0]["kok"]), r[0]["yol"]), ([[20], 30, 10], [2]))
        self.assertEqual((d(r[1]["kok"]), r[1]["yol"]), ([[20, 10], 30], [0, "ic", 1]))
        self.assertIsNone(r[2])                               # kendi içine giremez
        self.assertEqual([x.get("cm") for x in r[3]["kok"]], [20, 10, None, 30])
        self.assertEqual(d(r[4]), [10, [20], 30])             # eskisi bozulmaz: geri al ona döner

    def test_ok_dugmeleri_her_yere_ulasir(self):
        r = self.js("""let k=[I(10),T(),I(30)],y=[0];const iz=[];for(let i=0;i<9;i++){const s=B.kaydir(k,y,1);if(!s)break;k=s.kok;y=s.yol;iz.push(y);}
          const geri=[];for(let i=0;i<9;i++){const s=B.kaydir(k,y,-1);if(!s)break;k=s.kok;y=s.yol;geri.push(y);}return [iz,geri,k]""")
        self.assertEqual(r[0], [[0, "ic", 0], [1], [2]])
        self.assertEqual(r[1], [[1], [0, "ic", 0], [0]])
        self.assertEqual([x.get("cm") for x in r[2]], [10, None, 30])

    def test_derinlik_ve_sayi_siniri(self):
        r = self.js("let k=[T(T(T()))];return [B.derinlik(k),B.ekle(k,[0,'ic',0,'ic',0,'ic',0],I(1))!==null,B.ekle(k,[0,'ic',0,'ic',0,'ic',0],T(I(1))),B.ekle(Array(100).fill(I(10)),[0],I(1))]")
        self.assertEqual(r, [3, True, None, None])

    def test_cizilen_yol(self):
        r = self.js("""const u=(k)=>B.iz(k).at(-1);const D={b:'don',yon:'sag',derece:90};
          return [u([I(100),{b:'geri',cm:40}]),u([{b:'tekrar',kez:4,ic:[I(50),D]}]),u([I(100),{b:'dur'},I(100)]),u([D])]""")
        self.assertAlmostEqual(r[0]["x"], 0.6)
        self.assertAlmostEqual(r[1]["x"], 0, places=6)        # kare kapanır
        self.assertAlmostEqual(r[1]["y"], 0, places=6)
        self.assertAlmostEqual(r[2]["x"], 1.0)
        self.assertGreater(r[3]["y"], 0.5)                    # sağ artı


if __name__ == "__main__":
    unittest.main()
