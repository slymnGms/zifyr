# -*- coding: utf-8 -*-
"""3D tekrarın kendiliğinden geçen kameraları (static/surus-yonetmen.js) node ile.  python3 -m unittest tests.test_yonetmen"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

STATIK = Path(__file__).resolve().parent.parent / "static"
BAS = "".join(f"import * as {a} from {json.dumps((STATIK / f'surus-{d}.js').as_uri())};" for a, d in (("H", "hesap"), ("N", "yonetmen")))


@unittest.skipUnless(shutil.which("node"), "node kurulu değil")
class Yonetmen(unittest.TestCase):
    def js(self, hiz, donus, sn, govde):
        """20 Hz kayıt; hiz ve donus: i saniyesindeki değer (JS)."""
        kod = BAS + f"""const t=[...Array({sn}*20+1).keys()].map(i=>i/20), v=t.map(s=>{hiz}), gz=t.map(s=>{donus}), Y=H.yolHesapla(t,{{v,gz}}), P=N.plan(t,Y,v);
        console.log(JSON.stringify((()=>{{{govde}}})()));"""
        r = subprocess.run(["node", "--input-type=module", "-e", kod], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_kayit_bosluksuz_kaplanir(self):
        for hiz, donus, sn in (("1.5", "20", 60), ("6", "0", 40), ("1", "0", 1), ("0", "0", 30), ("s<10?2:0", "0", 40)):
            P = self.js(hiz, donus, sn, "return P")
            self.assertEqual(P[0]["t0"], 0)
            self.assertAlmostEqual(P[-1]["t1"], sn, 5)
            for a, b in zip(P, P[1:]):
                self.assertAlmostEqual(a["t1"], b["t0"], 6)
                self.assertGreaterEqual(a["t1"] - a["t0"], 2.4)

    def test_uc_kamera_da_kullanilir(self):
        P = self.js("1.5", "15", 60, "return P.map(p=>p.tur)")
        self.assertEqual(set(P), {"kenar", "teker", "tepe"})

    def test_duran_arac_kamerayi_degistirmez(self):
        self.assertEqual(len(self.js("0", "0", 60, "return P")), 1)

    def test_kenar_kamerasi_aracin_ustunde_degil_ve_arac_kadrajda(self):
        for hiz, donus in (("1.5", "20"), ("3", "Math.sin(s)*60"), ("5", "0")):
            r = self.js(hiz, donus, 60, """return t.flatMap((x,i)=>{const p=N.gecis(P,x); if(p.tur!=='kenar') return []; const A={x:Y.x[i],z:Y.z[i],yon:Y.yon[i]}, k=N.kamera(p,x,A,A.yon,16/9);
              return [[Math.hypot(k.yer[0]-A.x,k.yer[2]-A.z),k.fov]]})""")
            self.assertTrue(r)
            self.assertGreater(min(u for u, _ in r), 0.4)
            self.assertLess(max(u for u, _ in r), 9)
            self.assertTrue(all(14 <= f <= 62 for _, f in r))

    def test_ayni_an_ayni_kamera(self):
        a, b = self.js("2", "10", 30, "const q=()=>N.plan(t,Y,v); return [q(),q()]")
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
