# -*- coding: utf-8 -*-
"""Gösterge görünümleri: Sakin, Yarış, Gece. STOP, kumandalar ve uyarılar hiçbirinde yer değiştirmez.
Çalıştır:  python3 -m unittest tests.test_gosterge"""
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from tests.ortak import PI

sys.path[:0] = [PI, PI + "/panel"]
import renk          # noqa: E402

GO = re.compile(r"\{\{ go\.[\w.]+ \}\}")


def node(js):
    r = subprocess.run(["node", "--input-type=module", "-e", js], cwd=PI + "/static", capture_output=True, text=True, timeout=20)
    if r.returncode:
        raise AssertionError(r.stderr[-800:])
    return json.loads(r.stdout)


class Yerler(unittest.TestCase):
    """Şablonda görünüme bağlı parça yalnız hız, çubuk, birim ve yarış sayılarıdır."""

    @classmethod
    def setUpClass(cls):
        cls.html = (Path(PI) / "static/index.html").read_text(encoding="utf-8")      # uret.py'nin çıktısı; güncelliğini test_tema denetler

    def kosullu(self):
        """go.* koşulunun içinde kalan parçalar."""
        for m in re.finditer(r'<sc-if value="\{\{ go\.(\w+) \}\}">', self.html):
            i, d = m.end(), 1
            for k in re.finditer(r"<sc-if|</sc-if>", self.html[i:]):
                d += 1 if k[0] == "<sc-if" else -1
                if not d:
                    yield m[1], self.html[i:i + k.start()]
                    break

    def test_stop_uyari_ve_kumanda_gorunume_bagli_degil(self):
        L = list(self.kosullu())
        self.assertGreater(len(L), 5)
        for ad, ic in L:
            for yasak in ("dz.", "olay", "pilSerit", "gc.uyari", "kf.olcum", "<button", "onPointerDown", "pil.c", 'role="status"', "mn."):
                self.assertNotIn(yasak, ic, ad)

    def test_konumu_degisen_tek_sey_birim_yazisi(self):
        """STOP ve uyarı kutularının stilinde go.* geçmez."""
        for st in re.findall(r'style="([^"]*)"', self.html):
            if GO.search(st) and re.search(r"(?:top|left|right|bottom|width|height|transform): [^;]*\{\{ go\.", st):
                self.assertIn("{{ go.birim }}", st)
        self.assertEqual(self.html.count("{{ go.birim }}"), 1)

    def test_iki_yonde_de_secilebilir(self):
        self.assertIn('data-baglam="gosterge"', self.html)
        self.assertIn('data-baglam="gosterge"', (Path(PI).parent / "surus.html").read_text(encoding="utf-8"))


@unittest.skipUnless(shutil.which("node"), "node kurulu değil")
class Deger(unittest.TestCase):
    def d(self, g, **a):
        return node("globalThis.localStorage={getItem:()=>%s,setItem(){}};const m=await import('./surus-gosterge.js');const G=new m.Gosterge();G.hiz(12.5,true);"
                    "const o=G.deger({...%s,sec:(on)=>({on})});console.log(JSON.stringify(o))" % (json.dumps(g), json.dumps(a)))

    def test_uc_gorunum_ve_varsayilan(self):
        self.assertEqual([x["on"] for x in self.d(None)["s"]], [True, False, False])
        self.assertEqual([x["on"] for x in self.d("yok")["s"]], [True, False, False])
        s, y, g = self.d("sakin"), self.d("yaris"), self.d("gece")
        self.assertEqual([(x["egri"], x["yaris"], x["gece"]) for x in (s, y, g)], [(True, False, False), (False, True, False), (False, False, True)])

    def test_renkler_yalniz_tablodan_vurgu_kirmizi(self):
        o = self.d("yaris", oran=1)
        self.assertEqual(renk.bilinmeyen(" ".join(o["d"] + [o["c"], self.d("gece")["c"]])), [])
        self.assertEqual(set(o["d"]), {"#fff", "#ff3b2f"})
        for i in (0, 1):                                    # gece sayısı da okunur
            self.assertGreaterEqual(renk.karsitlik(renk.RENK["soluk"][i], renk.RENK["zemin"][i]), 4.5)

    def test_cubuk_hiz_kadar_dolar(self):
        for oran, n in ((0, 0), (0.5, 12), (1, 24)):
            self.assertEqual(sum(c != "#2a2f36" for c in self.d("yaris", oran=oran)["d"]), n)
        self.assertEqual(set(self.d("yaris", oran=0.5, geri=True)["d"]), {"#ff3b2f", "#2a2f36"})

    def test_yaris_sayilari(self):
        o = self.d("yaris", tur={"acik": True, "en_iyi": 64300, "fark": -250})
        self.assertEqual([(x["ad"], x["de"]) for x in o["h"]], [("En iyi", "1:04,30"), ("Fark", "−0,25")])
        o = self.d("yaris", tur={"acik": True, "en_iyi": None, "fark": None})
        self.assertEqual([x["de"] for x in o["h"]], ["—", "—"])
        o = self.d("yaris")
        self.assertEqual((o["iki"], o["h"][0]), (False, {"ad": "En yüksek", "de": "12,5"}))

    def test_tepe_hiz_yeni_suruste_sifirlanir(self):
        self.assertEqual(node("globalThis.localStorage={getItem:()=>null};const m=await import('./surus-gosterge.js');const G=new m.Gosterge();"
                              "G.hiz(12,true);G.hiz(3,true);const a=G.tepe;G.hiz(0,false);G.hiz(2,true);console.log(JSON.stringify([a,G.tepe]))"), [12, 2])


if __name__ == "__main__":
    unittest.main()
