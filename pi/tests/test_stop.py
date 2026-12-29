# -*- coding: utf-8 -*-
"""STOP ilk dokunuşta, gecikmesiz çalışır; basılı tutma yalnız geri dönüşü zor işlerdedir (basma-tepkisi.md).
Sayfaların kendi kodu node'da, sahte düğme ve saatle çalıştırılır.  python3 -m unittest tests.test_stop"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

PI = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
oku = lambda ad: (PI / ad).read_text(encoding="utf-8")                                          # noqa: E731
SAYFA = {"index.html": "static/index.html", "surus.html": "../surus.html"}


def node(kod):
    r = subprocess.run([NODE, "--input-type=module", "-e", kod], capture_output=True, text=True)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


class Isaretleme(unittest.TestCase):
    def test_stop_dugmesi_basista_calisir(self):
        for ad, f in SAYFA.items():
            d = [x for x in re.findall(r"<button[^>]*>", oku(f)) if "{{ m.down }}" in x]
            self.assertGreaterEqual(len(d), 4, ad)                       # büyük ve sürüş düğmesi, dikey ve yatay
            for x in d:
                self.assertIn('onPointerDown="{{ m.down }}"', x)
                self.assertIn('data-basma="yok"', x)
                self.assertNotIn("data-basili", x)

    def test_basili_tutma_yalniz_kapatmada(self):
        """Yeni bir basılı tutma düğmesi bilerek eklenir: geri dönüşü zor bir iş değilse eklenmez."""
        for ad, f in SAYFA.items():
            d = [x for x in re.findall(r"<button[^>]*>", oku(f)) if "data-basili=" in x]
            self.assertEqual([re.search(r'onTutuldu="\{\{ (\S+) \}\}"', x).group(1) for x in d], ["ortBas"] * (2 if "surus.html" in str(f) else 4), ad)      # dikey ve yatay; araçtaki panelde bir de sade yerleşim
        baska = [p.name for p in [*(PI / "static").glob("*.html"), *(PI / "static").glob("*.js")]
                 if p.name not in ("index.html", "basma.js") and re.search(r"data-basili|dataset\.basili", p.read_text(encoding="utf-8"))]
        self.assertEqual(baska, ["ayrintili.html"])


@unittest.skipUnless(NODE, "node yok")
class Davranis(unittest.TestCase):
    def test_surus_ekrani(self):
        """down() dönmeden araca kilit gider; START ise 0,8 sn ister."""
        s = oku("static/surus.js")
        down = re.search(r"down: (\(\) => \{ if \(s\.aciliyor\).*?\n?.*?\}),\s*\n\s*up:", s, re.S).group(1)
        durdur = re.search(r"^  (durdur\(\) \{.*\})$", s, re.M).group(1)
        r = node(f"""const L = []; const u = {{ {durdur}, birak() {{ L.push('birak'); }}, setState() {{}}, arka: {{ kilit: (x) => L.push(['kilit', x]) }}, basla() {{ L.push('basla'); }},
              kos(ad, ms, f, son, hep) {{ L.push(['kos', ms, hep]); }} }};
            const kur = function (s, baslat) {{ return {down}; }};
            kur.call(u, {{ aciliyor: false }}, false)(); const stop = L.splice(0); kur.call(u, {{ aciliyor: false }}, true)();
            console.log(JSON.stringify([stop, L]));""")
        self.assertEqual(r[0][0], ["kilit", True])
        self.assertNotIn("kos", json.dumps(r[0]))
        self.assertEqual(r[1], [["kos", 800, True]])

    def test_misafir(self):
        s = oku("static/misafir.js")
        satir = re.search(r"^M\.onpointerdown = .*$", s, re.M).group()
        r = node(f"""const M = {{}}, L = []; let sayac = 0, son = {{ durum: 'suruyor' }}; const dur = () => {{ L.push('dur'); }}, yolla = () => L.push('start');
            const setTimeout = (f, ms) => L.push(ms); {satir}
            M.onpointerdown(); const a = L.splice(0); son.durum = 'durdum'; M.onpointerdown(); console.log(JSON.stringify([a, L]));""")
        self.assertEqual(r, [["dur"], [800]])

    def test_davet_sayfasi(self):
        self.assertRegex(oku("static/davet.js"), r"\$\('dur'\)\.onpointerdown = async \(\) => \{ await iste\('/api/dur'")

    def test_ayrintili_panel(self):
        """Kilit ve Durdur motoru ilk dokunuşta keser; parmak kalkınca kilit açılmaz, araç kapanmaz."""
        s = oku("static/ayrintili.html")
        kod = s[s.index("  let durdu = false"):s.index("  const boostBtn = ")]
        yardim = "\n".join(re.findall(r"^  const (?:kilitle|gucle|durdur|kilidiAc) = .*$", s, re.M))
        r = node(f"""const L = [], D = {{}}; const $ = (id) => D[id] ??= {{ dataset: {{}}, o: {{}}, addEventListener(a, f) {{ (this.o[a] ??= []).push(f); }}, ver(a) {{ for (const f of this.o[a] || []) f({{ button: 0 }}); }} }};
            globalThis.fetch = async (y) => {{ I.push(y); return {{ ok: true }}; }}; const I = [], durma = null, S = {{ connected: true, tel: {{ locked: false, power: {{ state: 'on' }} }} }}, send = (m) => {{ L.push(m); if (m.type === 'lock') S.tel.locked = m.on; }};
            {yardim}
            {kod}
            const al = () => L.splice(0).map((m) => m.type + ':' + m.on), R = [], k = $('lockBtn'), g = $('pwrBtn');
            k.ver('pointerdown'); R.push(al()); k.ver('click'); R.push(al()); k.ver('pointerdown'); R.push(al()); k.ver('click'); R.push(al());
            g.dataset.basili = 800; g.ver('pointerdown'); R.push(al()); g.ver('click'); R.push(al()); g.ver('tutuldu'); R.push(al());
            delete g.dataset.basili; S.tel.power.state = 'off'; g.ver('pointerdown'); g.ver('click'); R.push(al());
            S.connected = false; S.tel.locked = true; I.length = 0; k.ver('pointerdown'); k.ver('click'); R.push(al(), I); console.log(JSON.stringify(R));""")
        self.assertEqual(r, [["lock:true"], [], [], ["lock:false"], ["lock:true"], [], ["power:false"], ["power:true", "lock:false"], ["lock:true"], ["/api/dur"]])      # bağlantı yokken düğme STOP'tur, son bilinen kilitli olsa da

    def test_basma_js_stopa_karismaz(self):
        """Basma katmanı STOP'un olayını durdurmaz, geciktirmez, düğmeye dokunmaz."""
        r = node("""const D = {}, L = []; class Element { constructor(yok) { this.yok = yok; this.localName = 'button'; this.dataset = {}; this.children = []; }
              closest(q) { return q === '[data-basma=yok]' ? (this.yok ? this : null) : q === '[data-basili]' ? null : this; } matches() { return false; } animate() { L.push('animate'); return { cancel() {} }; }
              setPointerCapture() { L.push('capture'); } getBoundingClientRect() { return { width: 92, height: 92, left: 0, top: 0, right: 92, bottom: 92 }; } }
            globalThis.Element = Element; globalThis.addEventListener = (a, f) => (D[a] ??= []).push(f);
            globalThis.matchMedia = () => ({ matches: false }); globalThis.CSSStyleSheet = class { replaceSync() {} };
            globalThis.getComputedStyle = () => ({ backgroundColor: 'rgb(1, 2, 3)', backgroundImage: 'none', boxShadow: 'none', color: '#fff', paddingLeft: '0' });
            globalThis.document = { adoptedStyleSheets: [], addEventListener() {}, createElement: () => ({}), head: { append() {} } };
            (0, eval)(BASMA);
            const olay = (yok) => { const e = new Element(yok); for (const ad of ['pointerdown', 'pointerup', 'click']) for (const f of D[ad]) f({ target: e, button: 0, detail: 1, pointerId: 1, clientX: 5, clientY: 5,
              preventDefault() { L.push('engel ' + ad); }, stopPropagation() { L.push('dur ' + ad); }, stopImmediatePropagation() { L.push('dur ' + ad); } }); return L.splice(0); };
            console.log(JSON.stringify([olay(true), olay(false).length > 0]));""".replace("BASMA", json.dumps(oku("static/basma.js"))))
        self.assertEqual(r, [[], True])


if __name__ == "__main__":
    unittest.main()
