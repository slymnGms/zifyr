# -*- coding: utf-8 -*-
"""Koyu ve açık (güneş) tema: karşıtlık, tek renk tablosu; panel ölçüm modülleri (node varsa).
Çalıştır:  python3 -m unittest tests.test_tema"""
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

PI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PI / "panel"))
import renk  # noqa: E402

YAZI = ("beyaz", "yazi", "yazi2", "yazi3", "yazi4", "soluk", "uyari", "uyari2")      # yazıda kullanılan renkler
ZEMIN = ("zemin", "zemin2", "zemin3", "yuzey", "yuzey2", "yuzey3")


class Karsitlik(unittest.TestCase):
    def test_yazi_her_zeminde_4_5(self):
        for i in (0, 1):
            for y in YAZI:
                for z in ZEMIN:
                    self.assertGreaterEqual(renk.karsitlik(renk.RENK[y][i], renk.RENK[z][i]), 4.5, (i, y, z))

    def test_surus_sayilari_ve_kirmizi(self):
        for i in (0, 1):
            z = renk.RENK["zemin"][i]
            self.assertGreaterEqual(renk.karsitlik(renk.RENK["yazi"][i], z), 15)     # hız, pil
            self.assertGreaterEqual(renk.karsitlik(renk.RENK["orta5"][i], z), 4.5)   # seçili olmayan vites
            for y in ZEMIN:
                self.assertGreaterEqual(renk.karsitlik(renk.RENK["kirmizi"][i], renk.RENK[y][i]), 3)     # çizgi, simge
        self.assertGreaterEqual(renk.karsitlik(renk.UST, "#c4231a"), 4.5)

    def test_hesap(self):
        self.assertAlmostEqual(renk.karsitlik("#000", "#fff"), 21, places=6)


class Kaynak(unittest.TestCase):
    def test_tabloda_olmayan_renk_yok(self):
        for f in [PI / "panel/uret.py", PI / "panel/parca.py", PI / "panel/konfor_parca.py", *sorted((PI / "static").glob("surus*.js"))]:
            if f.name == "surus-alan.js":                          # deneme sayfasının 3B sahnesi, temadan bağımsız
                continue
            self.assertEqual(renk.bilinmeyen(f.read_text(encoding="utf-8")), [], f"{f.name}: rengi panel/renk.py tablosuna ekle")

    def test_daha_fazla_sayfasi_degiskenleri_kullanir(self):
        ham = {h.lower() for h in renk.HEX.findall((PI / "static/konfor.css").read_text(encoding="utf-8"))}
        self.assertLessEqual(ham, renk.SABIT)

    def test_kirmizi_dolguda_yazi_beyaz_kalir(self):
        self.assertEqual(renk.renkle('<b style="background: #c4231a; color: #fff">'), '<b style="background: #c4231a; color: var(--ust)">')
        self.assertEqual(renk.renkle('<b style="color: #fff">'), '<b style="color: var(--beyaz)">')

    def test_js_tablosu_pythonla_ayni(self):
        js = (PI / "static/surus-tema.js").read_text(encoding="utf-8")
        for h, ad in renk.TABLO.items():
            self.assertRegex(js + (PI / "static/index.html").read_text(encoding="utf-8"), re.escape(h), ad)


@unittest.skipIf(shutil.which("node") is None, "node kurulu değil")
class Panel(unittest.TestCase):
    def js(self, kod):
        r = subprocess.run(["node", "--input-type=module", "-e", f"import assert from 'node:assert/strict';import * as G from '{(PI / 'static/surus-gecikme.js').as_uri()}';{kod}"],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])

    def test_gidis_donus_kademe_ve_uyari(self):
        self.js("""let t=0;const y=[],g=new G.Gecikme((o)=>y.push(o),()=>t);const tur=(ms,n=5)=>{for(let i=0;i<n;i++){t+=600;g.adim(true);t+=ms;g.pong({id:y.at(-1).id});}};
          assert.equal(g.gosterge(null).var,false);
          tur(40);assert.equal(Math.round(g.komut),40);assert.equal(g.gosterge(null).uyari,'');
          tur(300);assert.equal(g.gosterge(null).uyari,'Bağlantı gecikiyor (300 ms), yavaşla');
          tur(230);assert.notEqual(g.gosterge(null).uyari,'');      // sınırın hemen altı: uyarı titremez
          tur(30);assert.equal(g.gosterge(null).uyari,'');
          t+=600;g.adim(true);t+=3000;assert.equal(Math.round(g.komut),3000);assert.notEqual(g.gosterge(null).uyari,'');""")

    def test_goruntu_uyarisi_yalniz_gorunen_kamerada(self):
        self.js("""let t=0,y;const g=new G.Gecikme((o)=>{y=o},()=>t);t=600;g.adim(true);t+=20;g.pong({id:y.id,goruntu:{on:{ms:900,kare:5}}});
          assert.match(g.gosterge('on').uyari,/^Görüntü 0,9 sn/);assert.equal(g.gosterge(null).uyari,'');assert.equal(g.kart().uy,true);""")


if __name__ == "__main__":
    unittest.main()
