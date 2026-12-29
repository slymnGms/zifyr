# -*- coding: utf-8 -*-
"""Gösterge görünümleri: Sakin, Yarış, Gece, Neon. STOP, kumandalar ve uyarılar hiçbirinde yer değiştirmez.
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

    def test_dortlu_arac_cizimlerinde(self):
        """Şerit "Dörtlüler yanıyor" derken büyük araç ve köşedeki simge de yanıp söner; her duruşun köşesi yazılıdır."""
        for h in (self.html, (Path(PI).parent / "surus.html").read_text(encoding="utf-8")):
            n = h.count("animation: dortlu")
            self.assertGreaterEqual(n, 4)
            self.assertEqual(h.count("{{ dort.v }}"), n)
            for y in ("sol", "sag"):                         # dönüşte yalnız dönülen yan, aynı çizimlerde
                self.assertGreaterEqual(h.count("{{ dort.%s }}" % y), 4)
            self.assertEqual(h.count("animation: sinyal") + h.count("animation: dortlu"), sum(h.count("{{ dort.%s }}" % y) for y in ("sol", "sag", "v")))
        js = (Path(PI) / "static/surus.js").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"\bdort: ", js)), 1)      # aynı adlı ikinci değer bunu ezerdi
        kose = re.search(r"const KOSE = \{(.*?)\};", js)[1]
        poz = re.search(r"for \(const k of \[([\d, ]+)\]\) \{ BUYUK", js)[1]
        self.assertEqual(re.findall(r"(\d+): \['M[^']+', 'M[^']+'\]", kose), poz.split(", "))

    def test_iki_yonde_de_secilebilir(self):
        self.assertIn('data-baglam="gosterge"', self.html)
        for i in range(4):                                   # Neon dahil dört seçeneğin de düğmesi var
            self.assertIn("{{ go.s.%d.tap }}" % i, self.html)
        self.assertIn('data-baglam="gosterge"', (Path(PI).parent / "surus.html").read_text(encoding="utf-8"))


@unittest.skipUnless(shutil.which("node"), "node kurulu değil")
class Deger(unittest.TestCase):
    def d(self, g, **a):
        return node("globalThis.localStorage={getItem:()=>%s,setItem(){}};const m=await import('./surus-gosterge.js');const G=new m.Gosterge();G.hiz(12.5,true);"
                    "const o=G.deger({...%s,sec:(on)=>({on})});console.log(JSON.stringify(o))" % (json.dumps(g), json.dumps(a)))

    def test_gorunumler_ve_varsayilan(self):
        self.assertEqual([x["on"] for x in self.d(None)["s"]], [True, False, False, False])
        self.assertEqual([x["on"] for x in self.d("yok")["s"]], [True, False, False, False])
        s, y, g = self.d("sakin"), self.d("yaris"), self.d("gece")
        self.assertEqual([(x["egri"], x["yaris"], x["gece"]) for x in (s, y, g)], [(True, False, False), (False, True, False), (False, False, True)])

    def test_neon_cizeri_yuklenmeden_eski_araci_silmez(self):
        a, b = self.d("neon"), self.d("neon", cizer=True)
        self.assertEqual((a["neon"], a["govde"], a["egri"]), (False, 1, True))
        self.assertEqual((b["neon"], b["govde"], b["egri"]), (True, 0, True))
        self.assertEqual([self.d(x, cizer=True)["neon"] for x in ("sakin", "yaris", "gece")], [False] * 3)

    def test_neon_yalniz_cizer(self):
        """Her durumda çizer, engelden ötesine çizgi çekmez, araca bir şey göndermez."""
        k = (Path(PI) / "static/surus-neon.js").read_text(encoding="utf-8")
        for yasak in ("gonder", "setState", "fetch(", "addEventListener", "WebSocket"):
            self.assertNotIn(yasak, k)
        js = '''globalThis.Path2D=class{moveTo(){}lineTo(){}closePath(){}};globalThis.window={devicePixelRatio:1};globalThis.getComputedStyle=()=>({fontFamily:'x'});let kare,yazi='';globalThis.requestAnimationFrame=(f)=>{kare=f;return 1};
        const m=await import('./surus-neon.js');let Y=[],n=0;const bos=()=>{};
        const g=new Proxy({canvas:{},fillText:(s)=>{yazi=s}},{get:(o,k)=>k in o?o[k]:k==='moveTo'||k==='lineTo'?(x,y)=>{if(!isFinite(x)||!isFinite(y))throw Error('nokta');n++;Y.push(y)}:bos,set:(o,k,v)=>{o[k]=v;return true}});
        const ciz=(ad,ek)=>{const N=new m.Neon(()=>({az:false,olcek:1,hiz:3,d:0.4,kam:'on',goster:true,kilit:false,oranKare:16/9,engel:null,far:true,kirmizi:true,stop:false,geri:false,oran:0.3,...ek}));Y=[];n=0;N.yer(ad,{isConnected:true,clientWidth:390,clientHeight:220,getContext:()=>g});kare(16);const a=n;kare(32);return{n:a,ust:Math.min(...Y),durgun:n===a}};
        const o={};for(const ad of['neonYol','neonTunel','neonMini','neonDikiz','neonSol','neonSag'])for(const kam of['on','arka'])for(const engel of[null,2,60,149])for(const kilit of[false,true])o[[ad,kam,engel,kilit]]=ciz(ad,{kam,engel,kilit}).n;
        yazi='';ciz('neonTunel',{engel:15});const cm=yazi;yazi='';ciz('neonTunel',{});
        console.log(JSON.stringify({o,cm,bos:yazi,uzak:ciz('neonYol',{d:0}).ust,yakin:ciz('neonYol',{d:0,engel:40}).ust,dort:[false,true].map((dortlu)=>ciz('neonMini',{dortlu}).n),sinyal:[-1,0,1].map((sinyal)=>ciz('neonMini',{sinyal}).n),ayna:[null,60].map((ters)=>ciz('neonDikiz',{ters}).n),yanda:['neonSol','neonSag'].map((a)=>[-1,1].map((sinyal)=>ciz(a,{sinyal}).n)),gizli:ciz('neonYol',{goster:false}).n,dur:ciz('neonYol',{hiz:0}).durgun}))'''
        o = node(js)
        self.assertTrue(all(o["o"].values()), o["o"])
        self.assertEqual((o["cm"], o["bos"]), ("15 cm", ""))      # tünelde engelin uzaklığı yazar
        self.assertGreater(o["yakin"], o["uzak"] + 5)      # engel yakınsa çizgi görüntüde daha aşağıda biter
        self.assertGreater(o["dort"][1], o["dort"][0])      # yanan dörtlü köşedeki araçta da çizilir
        s = o["sinyal"]
        self.assertTrue(o["dort"][1] > s[0] > s[1] and s[2] > s[1], s)      # sinyal tek yanda yanar
        self.assertGreater(o["ayna"][1], o["ayna"][0])      # arkadaki engel dikiz aynasında
        (ss, sa), (as_, aa) = o["yanda"]
        self.assertTrue(ss > sa and aa > as_, o["yanda"])      # sinyal yalnız o yanın aynasında
        self.assertEqual((o["gizli"], o["dur"]), (0, True))      # dururken yeniden çizmez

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
