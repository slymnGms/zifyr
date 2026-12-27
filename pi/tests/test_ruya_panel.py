# -*- coding: utf-8 -*-
"""Rüya sonucu (static/surus-ruya.js) ve pist mimarı sayfası (static/surus-asistan.js → pist), tarayıcısız.   python3 -m unittest tests.test_ruya_panel"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

PI = Path(__file__).resolve().parent.parent
DAIRE = [[1, 0], [0.8, 0.6], [0.5, 0.8], [0, 1], [-0.5, 0.8], [-1, 0], [-0.8, -0.6], [0, -1], [0.5, -0.8], [0.8, -0.6]]
SONUC = {"tip": "zifyr-ruya", "surum": 1, "kazanc_s": [0.1, 0.25, 0.4], "belirgin": True, "varsayim": False, "ayni_cizgi_s": 5.1, "oneri_s": 4.85, "boy_m": 9.4, "yer_m": 0.1,
         "tur": {"alinan": 4, "bulunan": 5, "en_iyi_s": 5.0}, "ikiz": {"sen_s": 5.2, "oneri_s": 5.0}, "uyari": ["az_tur", "<b>"],
         "viraj": [{"no": 1, "yon": "sol", "giris": 0.12, "orta": -0.08, "cikis": 0.01, "kazanc_s": 0.2, "i": 3}, {"no": 2, "yon": "sag", "giris": 0.01, "orta": 0, "cikis": 0, "kazanc_s": 0, "i": 7}],
         **{k: DAIRE for k in ("sen", "oneri", "sag", "sol")}}


def node(kod):
    r = subprocess.run(["node", "--input-type=module", "-e", kod], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


@unittest.skipUnless(shutil.which("node"), "node kurulu değil")
class Ruya(unittest.TestCase):
    def ac(self, *metin):
        return node(f"import * as R from {json.dumps((PI / 'static/surus-ruya.js').as_uri())};"
                    f"console.log(JSON.stringify({json.dumps(metin)}.map((m)=>{{try{{const d=R.oku(m);return [R.ozet(d),R.sekil(d)]}}catch(e){{return e.message}}}})))")

    def test_oneri_ve_belirsiz_sonuc(self):
        (o, s), (y, _), (v, _) = self.ac(*[json.dumps({**SONUC, **e}) for e in ({}, {"belirgin": False}, {"varsayim": True})])
        self.assertEqual(o["baslik"], "Turda yaklaşık 0,25 sn kazandırabilir")
        self.assertEqual(o["viraj"], [[1, "sola", ["Girişte 12 cm dıştan", "Ortada 8 cm içten"], "0,20 sn"]])
        self.assertEqual(len(o["uyari"]), 1)                  # tanınmayan uyarı ekrana yazılmaz
        self.assertEqual((y["baslik"], y["viraj"]), ("Belirgin kazanç yok", []))
        self.assertTrue(v["baslik"].startswith("Pist yeterince genişse"))
        self.assertNotIn("NaN", s)

    def test_yanlis_dosya_neden_soyler(self):
        r = self.ac("", "[]", json.dumps({**SONUC, "surum": 2}), json.dumps({**SONUC, "sen": [["<img>", 1]] * 20}), json.dumps({**SONUC, "viraj": [{**SONUC["viraj"][0], "no": "<b>"}]}), json.dumps({**SONUC, "viraj": [{**SONUC["viraj"][0], "i": 99}]}))
        self.assertTrue(all(isinstance(q, str) for q in r), r)
        self.assertEqual([("değil" in q, "sürümü" in q, "bozuk" in q) for q in r], [(True, False, False)] * 2 + [(False, True, False)] + [(False, False, True)] * 3)

    @unittest.skipUnless((Path(__file__).resolve().parents[2] / "simulasyon").is_dir(), "simulasyon/ yok")
    def test_uyari_adlari_betikle_ayni(self):
        ad = lambda y: set(re.findall(r'^\s+"?(\w+)"?: f?[\'"][A-ZÇĞİÖŞÜ]', re.search(r"UYARI = \{(.*?)\n\}", (PI / y).read_text(encoding="utf-8"), re.S)[1], re.M))      # noqa: E731
        self.assertEqual(ad("static/surus-ruya.js"), ad("../simulasyon/ruya.py"))
        self.assertEqual(len(ad("static/surus-ruya.js")), 5)


@unittest.skipUnless(shutil.which("node"), "node kurulu değil")
class Pist(unittest.TestCase):
    """Sayfanın her hâli çizilir: ortak dosyanın yerine sahte tuval ve sahte sayfa konur."""
    PLAN = {"duzey": 1, "zorluk": 3, "boy": 12.1, "viraj": 4, "degisim": 0, "dar": 1.1, "pay": 0.31, "cizgi": [[1, 1], [2, 1], [2, 2], [1, 2]], "isaret": [[81, 1.5, 0.5, 90, 0.4]]}

    def hal(self, iz, pist):
        s = (PI / "static/surus-asistan.js").read_text(encoding="utf-8")
        s = re.sub(r"^import .*$", "", s, flags=re.M)
        on = """const kayit={yazi:'',durum:''};const X2=new Proxy({},{get:(_,k)=>k==='measureText'?()=>({width:9}):()=>{},set:()=>true});
          const canvas={style:{}},ek={v:''},d={v:'',classList:{toggle(){}}};const ic={innerHTML:'',addEventListener(){}},stil={textContent:''},dolum={style:{}},CIP=[],SAYFA={},SIMGE={},IK=new Proxy({},{get:()=>''}),uyg={};
          const $=(q)=>q==='canvas'?(ic.innerHTML.includes('<canvas')?canvas:null):q==='[data-ek]'?ek:d;const htm=(n,v)=>{n===ic?ic.innerHTML=v:n.v=v;},yaz=()=>{},satir=(a,b)=>`[${b}]`,tr=(n,k=1)=>n.toFixed(k).replace('.',','),cm=String,taze=()=>'',soru=()=>'',git=(a)=>{kayit.git=a;},gonder=()=>{},ciz=()=>{},uyar=()=>{};
          const odaCiz=(c,O,e)=>e.ciz(X2,(a,b)=>[a,b],40);let D_;const veri=()=>D_;"""
        son = f"""D_={{as:{json.dumps({'iz': iz, 'pist': pist, 'yasak': {'bolge': []}})},oda:{{durum:'bos'}}}};const y=SAYFA.pist.ciz(D_);SAYFA.pist.yerel('iz');console.log(JSON.stringify([y,ic.innerHTML+d.v+ek.v,kayit.git]));"""
        return node(on + s + son)

    def test_haller(self):
        var = {"durum": "var", "oda": False, "goz": 0.05, "nokta": [[0, 0], [60, 0], [60, 60], [0, 60]]}
        y, h, git = self.hal({"durum": "bos"}, {"durum": "bos"})
        self.assertEqual((y["is"], git), ("!iz", "iz"))
        self.assertIn("Odanın taslağı yok", h)
        self.assertEqual(self.hal(var, {"durum": "bos", "plan": []})[0]["is"], "pistCiz")
        y, h, _ = self.hal(var, {"durum": "hesapliyor", "plan": []})
        self.assertTrue(y["olmaz"] and y["alt"] == [["pistSil", "Vazgeç"]] and "Pist hesaplanıyor" in h)
        y, h, _ = self.hal(var, {"durum": "olmadi", "neden": "Pist sığmadı", "plan": []})
        self.assertTrue(y["ana"] == "Yeniden dene" and "Pist sığmadı" in h)
        self.assertEqual(self.hal(var, {"durum": "hazir"})[0], {})      # plan bir sonraki telemetride gelir
        y, h, _ = self.hal(var, {"durum": "hazir", "plan": [self.PLAN, {**self.PLAN, "zorluk": 7}]})
        self.assertNotIn("ana", y)
        for q in ("Zorluk 3", "Zorluk 7", "12,1 m", "en az 31 cm", "Pist levhalarını", "yasak bölgeler hesaba katılmadı"):
            self.assertIn(q, h)
        self.assertIn("tur sayılmaz", self.hal({**var, "oda": True}, {"durum": "hazir", "plan": [{**self.PLAN, "isaret": []}]})[1])


if __name__ == "__main__":
    unittest.main()
