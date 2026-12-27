# -*- coding: utf-8 -*-
"""static/erisim-cekirdek.js: yön tarama, tepki oyunu, kademe önerisi (araçtaki tabloyla).   python3 -m unittest tests.test_erisim_js"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from tepki import KADEME

PI = Path(__file__).resolve().parent.parent


@unittest.skipUnless(shutil.which("node"), "node kurulu değil")
class Cekirdek(unittest.TestCase):
    def js(self, govde):
        kod = f"import * as E from {json.dumps((PI / 'static/erisim-cekirdek.js').as_uri())};console.log(JSON.stringify((()=>{{{govde}}})()));"
        r = subprocess.run(["node", "--input-type=module", "-e", kod], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_kademe_onerisi(self):
        r = self.js(f"const K={json.dumps(KADEME)};return [150,400,401,600,900,901,3000].map((m)=>E.oner(m,K))")
        self.assertEqual(r, [0, 0, 1, 1, 2, 3, 3])
        self.assertEqual(self.js("return [E.ortanca([5,1,3]),E.ortanca([1,2,3,10]),E.ortanca([])]"), [3, 2.5, None])

    def test_oyun(self):
        r = self.js("""const o=new E.Oyun(()=>0);let t=0;o.basla(t);const L=[];
          o.dokun(t+=100);L.push(o.erken,o.sureler.length);
          for(let i=0;i<5;i++){t+=1500;o.adim(t);L.push(o.hal);if(i<4)o.dokun(t+=300+i*100);else{o.adim(t+=E.EN_GEC);}}
          return [L,o.hal,o.sureler,o.sonuc]""")
        self.assertEqual(r[0], [True, 0] + ["yandi"] * 5)
        self.assertEqual(r[1:], ["bitti", [300, 400, 500, 600, 3000], 500])

    def test_tarama_basiliyken_durur(self):
        r = self.js("""const s=new E.Tarama(['ileri','sol','sag','geri'],1000),L=[];s.adim(0,false);
          L.push(s.adim(999,false),s.yon,s.adim(1000,false),s.yon);
          for(let t=1000;t<9000;t+=500)s.adim(t,true);L.push(s.yon);
          s.adim(9400,false);L.push(s.yon);s.adim(9600,false);L.push(s.yon);
          s.oto=false;s.adim(20000,false);L.push(s.yon);s.ileri(20001);s.ileri(20002);L.push(s.yon);return L""")
        self.assertEqual(r, [False, "ileri", True, "sol", "sol", "sol", "sag", "sag", "ileri"])


if __name__ == "__main__":
    unittest.main()
