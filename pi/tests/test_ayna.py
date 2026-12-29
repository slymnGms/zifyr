# -*- coding: utf-8 -*-
"""Dikiz aynasının kuralı (static/surus-ayna.js): ne zaman büyür, nereye sığar, kimi nasıl söyler.
Çalıştır:  python3 -m unittest tests.test_ayna"""
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

PI = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")


@unittest.skipUnless(NODE, "node yok")
class Ayna(unittest.TestCase):
    def node(self, kod):
        with tempfile.TemporaryDirectory() as d:
            for f in ("surus-ayna", "surus-demo", "surus-yol"):
                shutil.copy(PI / f"static/{f}.js", Path(d) / f"{f}.js")
            (Path(d) / "package.json").write_text('{"type": "module"}')
            (Path(d) / "is.js").write_text("import * as A from './surus-ayna.js';\nconst yaz = (x) => console.log(JSON.stringify(x));\n" + kod, encoding="utf-8")
            r = subprocess.run([NODE, "is.js"], cwd=d, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(r.stdout)

    def test_esikler_ayri(self):
        """Aç 0,35 ve kapat 0,20: ikisinin arasında oynayan direksiyon aynayı titretmez."""
        r = self.node("""const D = new A.Donus(), y = []; let t = 0;
        const s = (d, n, i = true) => { for (let k = 0; k < n; k++) { t += .05; y.push(D.adim(d, i, t)); } return y.at(-1); };
        const a = s(.3, 20), b = s(.36, 1), c = s(.36, 4), n = y.length; for (let i = 0; i < 40; i++) s(i % 2 ? .22 : .34, 1);
        const titrek = new Set(y.slice(n)).size; const e = s(.1, 2), f = s(-.6, 5), g = s(-.6, 1, false);
        yaz([a, b, c, titrek, e, f, g]);""")
        self.assertEqual(r, [None, None, "sag", 1, None, "sol", None])

    def test_kisa_dokunus_buyutmez(self):
        r = self.node("const D = new A.Donus(); yaz([D.adim(.9, true, 1), D.adim(0, true, 1.05), D.adim(.9, true, 1.1), D.adim(0, true, 1.3)])")
        self.assertEqual(r, [None] * 4)

    def test_dugmeleri_ortmez(self):
        """Büyümüş cam geri düğmesine, pile ve ufkun altına taşmaz; hep en üst kenardadır."""
        r = self.node("""const o = []; for (const [y, W] of [[true, 844], [true, 760], [true, 932], [true, 1029], [false, 390], [false, 480]]) for (const k of ['sol', 'sag', null]) o.push([y, W, k, A.camYeri(y, W, k)]); yaz(o);""")
        for yatay, W, yan, c in r:
            with self.subTest(W=W, yan=yan):
                sol, sag = (174, W - 174) if yatay else (W / 2 - 131, W / 2 + 131)      # dikeyde geri 52'de biter, pil 330'da başlar
                self.assertEqual(c["Y"], 0)
                self.assertGreaterEqual(c["X"], sol - .1)
                self.assertLessEqual(c["X"] + c["W"], sag + .1)
                self.assertLessEqual(c["H"], 78)
                if yan:
                    self.assertTrue(c["kx"] >= 0 if yan == "sag" else c["kx"] <= 0)
                    self.assertGreaterEqual(c["s"], 1)
                else:
                    self.assertEqual((c["s"], c["kx"]), (1, 0))
        self.assertGreater(r[0][3]["s"], 1.5)

    def test_panel_olculeri_ayni(self):
        """Şablondaki camın eni, boyu ve üstü CAM ile aynıdır; görüntünün kesimi de."""
        u = (PI / "panel/uret.py").read_text(encoding="utf-8")
        o = {tuple(map(int, m)) for m in re.findall(r"AYNA\((\d+), (\d+), (\d+)\)", u)}
        c = self.node("yaz([A.CAM])")
        self.assertEqual(o, {(q["w"], q["h"], q["ust"]) for q in c[0].values()})

    def test_ufuk_ayni_yerde(self):
        """Eğimi farklı kameralarda ufuk camın aynı yerindedir; çok eğik kamerada görüntünün kenarı aşılmaz."""
        r = self.node("""yaz([13, -.91, 7, 45].map((egim) => { const M = { fov: 100, egim }, cam = 152 / 44, k = A.kesim(M, 16 / 9, cam), b = cam * 9 / 16, u = .5 - .5 / Math.tan(M.fov * Math.PI / 360) * Math.tan(egim * Math.PI / 180) * 16 / 9; return [k, (1 - b) * k + u * b]; }))""")
        for _, u in r[:3]:
            self.assertAlmostEqual(u, .42, places=6)
        self.assertEqual(r[3][0], 0)

    def test_bildirim(self):
        r = self.node("""const q = { no: 1, tur: 'arac', yer: 'sag', k: null, yak: true, hizli: true, d: 1.2 };
        yaz([A.bildirim({ n: [q] }), A.bildirim({ n: [{ ...q, hizli: false, d: null, tur: 'kisi', yer: 'arka' }, q] }), A.bildirim({ n: [{ ...q, yak: false }] }), A.bildirim(null), Object.keys(A.SIMGE)])""")
        self.assertEqual((r[0]["ad"], r[0]["d"], r[0]["soz"]), ("Arkadan hızla yaklaşıyor: araç, sağda", "1,2 m", "Hızlı"))
        self.assertEqual((r[1]["ad"], r[1]["d"], r[1]["soz"], r[1]["daha"]), ("Arkadan yaklaşıyor: kişi, tam arkada", "", "", "+1"))      # ölçülmeyen uzaklık yazılmaz
        self.assertEqual(r[2:4], [None, None])
        self.assertEqual(set(r[4]), {"arac", "kisi", "bisiklet", "hayvan", "cisim"})

    def test_cerceve_cama_gore(self):
        r = self.node("yaz([A.camKutu([.4, .3, .2, .1], 4, 16 / 9, .22), A.camKutu([.4, .9, .1, .1], 4, 16 / 9, .22)])")
        self.assertEqual([round(v, 1) for v in r[0]], [40, 40, 60, 62.5])
        self.assertIsNone(r[1])                                       # camın altında kalan çizilmez

    def test_deneme_araci_degmez(self):
        """Tanıtımdaki araç izden gelir, hiç değmez ve yaklaşırken bildirimi doğurur."""
        r = self.node("""const { Izleyen } = await import('./surus-demo.js'); const I = new Izleyen(), P = { x: 0, z: 0, yon: 0, v: 0 }; let en = 9, yak = 0, hizli = 0, uzak = 0, sayi = 0;
        for (let i = 0; i < 6000; i++) { P.v = i % 1500 < 1200 ? 1.5 : i % 1500 < 1350 ? 0 : -.6; P.yon += (i % 900 < 300 ? .3 : 0) * .016 * P.v; P.x += Math.sin(P.yon) * P.v * .016; P.z += Math.cos(P.yon) * P.v * .016; I.adim(.016, P);
          if (I.var_) { sayi++; en = Math.min(en, Math.hypot(I.x - P.x, I.z - P.z)); const q = I.gor(P).n[0]; if (q) { yak += q.yak; hizli += q.hizli; if (q.k.some((v) => !(v >= -1 && v <= 2))) uzak++; } } }
        yaz([sayi, en, yak, hizli, uzak]);""")
        self.assertGreater(r[0], 300)
        self.assertGreater(r[1], .6)
        self.assertGreater(r[2], 20)
        self.assertGreater(r[3], 0)
        self.assertEqual(r[4], 0)

    ORTAK = """const f = (o) => ({ yatay: true, W: 844, H: 390, cam: true, arkada: true, duz: true, d: 0, A: null, az: false, kare: 16 / 9, mercek: { egim: 13, fov: 100 }, sec: () => 0, yanlar: { sol: '/s', sag: '/g' }, ...o });
        const S = (a, o, n = 20) => { let r; for (let i = 0; i < n; i++) r = a.deger(f({ ...o, an: (a.t = (a.t || 0) + .05) })); return r; }, B = (ayna, hizli = false) => ({ n: [{ no: 1, tur: 'arac', yer: ayna, ayna, k: [.4, .3, .2, .2], yak: true, hizli, d: null }] });
        """

    def test_yan_ayna_duzde_yarim(self):
        """Düz giderken iki yan aynanın da yarısı ekrandadır; dönünce yalnız o yandaki tam açılıp büyür, ortadaki büyümez."""
        r = self.node(self.ORTAK + """const a = new A.Ayna(), q = (y) => [y.acik, +(y.yer.X).toFixed(1), +y.yer.gor.toFixed(3), +y.yer.s.toFixed(3), y.src], duz = S(a, {}), sag = S(a, { d: .7 }), geri = S(a, { d: .7, duz: false });
        yaz([[q(duz.y.sol), q(duz.y.sag), duz.y.sol.T, duz.y.sag.T], [q(sag.y.sol), q(sag.y.sag), sag.y.sag.T, sag.T], [geri.y.sol.acik, geri.y.sag.acik, geri.y.sag.gizli], S(new A.Ayna(), { d: .7, yanlar: null }).T, S(new A.Ayna(), { d: .7, yanlar: { sol: '/s', sag: '' } }).T]);""")
        self.assertEqual(r[0], [[True, -56, .5, 1, "/s"], [True, 788, .5, 1, "/g"], "translateX(-50.0%) scale(1.000)", "translateX(50.0%) scale(1.000)"])
        self.assertEqual(r[1], [[True, -56, .5, 1, "/s"], [True, 704, 1, 1.25, "/g"], "translateX(0.0%) scale(1.250)", "translateX(0.0px) scale(1.000)"])
        self.assertEqual(r[2], [False, False, "true"])
        self.assertNotIn("scale(1.000)", r[3])                         # yan kamera yoksa eskisi gibi ortadaki büyür
        self.assertNotIn("scale(1.000)", r[4])                         # o yanın kamerası yoksa da

    def test_dondukce_buyur(self):
        """Açılma direksiyonla kademelidir: hiç sıçramaz, hiç geri gitmez; merkezdeki küçük oynama aynayı kıpırdatmaz."""
        r = self.node(self.ORTAK + """const o = (secim, y, k) => { const a = new A.Ayna(); a.secim = secim; return Array.from({ length: 101 }, (_, i) => { const p = S(a, { d: k * i / 100 }, 1).y[y].yer; return [p.gor * p.W, p.s]; }); };
        yaz([o('buyur', 'sag', 1), o('buyur', 'sol', -1), o('acik', 'sag', 1), o('buyur', 'sol', 1)]);""")
        for yol in r[:2]:
            self.assertEqual(yol[0], yol[8])
            for (e0, s0), (e1, s1) in zip(yol, yol[1:]):
                self.assertTrue(-1e-9 <= e1 - e0 < 2.5 and -1e-9 <= s1 - s0 < .01, (e0, e1, s0, s1))
            self.assertEqual([round(v, 3) for v in yol[70]], [140, 1.25])
        self.assertEqual({s for _, s in r[2]}, {1})                    # Açık: açılır ama büyümez
        self.assertAlmostEqual(r[2][-1][0], 112)
        self.assertEqual({tuple(q) for q in r[3]}, {(56, 1)})          # öteki yan yarım kalır

    def test_sinyal_yaninda_tam_acilir(self):
        """Gerçek sürüş kipi: ayna direksiyon düzken, yalnız sinyal verilen yanda ve yalnız ileri giderken açılır."""
        r = self.node(self.ORTAK + """const o = (ek) => { const y = S(new A.Ayna(), ek, 30).y; return [y.sol.yer.gor, y.sag.yer.gor]; };
        yaz([o({ sinyal: -1 }), o({ sinyal: 1 }), o({ sinyal: 0 }), S(new A.Ayna(), { duz: false, sinyal: 1 }, 30).y.sag.acik]);""")
        self.assertEqual(r, [[1, .5], [.5, 1], [.5, .5], False])

    def test_yan_yayin_bir_sure_acik_kalir(self):
        r = self.node(self.ORTAK + """const a = new A.Ayna(); S(a, {}); const k = S(a, { duz: false }, 30), s = S(a, { duz: false }, 60);
        yaz([[k.y.sag.acik, k.y.sag.src, k.surer], [s.y.sag.src, s.surer]]);""")
        self.assertEqual(r, [[False, "/g", True], ["", False]])         # kısa geri manevrada yayın kopup yeniden açılmaz

    def test_yaklasan_dogru_aynada(self):
        r = self.node(self.ORTAK + """const a = new A.Ayna(), y = S(a, { A: B('sol') }), o = S(new A.Ayna(), { A: B('arka') }); a.secim = 'kapali'; const k = S(a, { A: B('sol') });
        yaz([[y.y.sol.yer.gor, y.y.sag.yer.gor, y.y.sol.k[0].v, y.k[0].v, y.b.ad, y.b.x], [o.y.sol.yer.gor, o.k[0].v, o.b.ad], [k.y.sol.v, k.b.v]]);""")
        self.assertEqual(r[0], [1, .5, True, False, "Yandan yaklaşıyor: araç, solda", "translate(8px, 143.0px) translateX(0%)"])
        self.assertEqual(r[1], [.5, True, "Arkadan yaklaşıyor: araç, tam arkada"])
        self.assertEqual(r[2], [False, False])

    def test_yan_ayna_kumandalari_ortmez(self):
        """Dört düzende, bildirimiyle birlikte: STOP, gaz, direksiyon, kip düğmeleri ve Sakla açıkta kalır."""
        r = self.node("""const o = []; for (const [y, W, H] of [[true, 844, 390], [true, 760, 390], [true, 932, 430], [true, 1180, 820], [false, 390, 844], [false, 480, 844]]) for (const k of ['sol', 'sag']) o.push([y, W, H, k, A.yanYeri(y, W, H, k, 1)]); yaz(o);""")
        with tempfile.TemporaryDirectory() as d:
            shutil.copy(PI / "static/surus-duzen.js", d + "/d.mjs")
            duz = json.loads(subprocess.run([NODE, "--input-type=module", "-e", f"const D = await import('{d}/d.mjs'); console.log(JSON.stringify(D.DUZENLER.map(([k]) => [D.yerler(true, k), D.yerler(false, k)])))"], capture_output=True, text=True, check=True).stdout)
        for yatay, W, H, yan, c in r:
            for dz in duz:
                for ad, (kenar, x, ust, en, boy) in dz[0 if yatay else 1].items():
                    ust += H - (390 if yatay else 844)
                    kol = 0 if yatay else (W - 390) / 2
                    X = kol + x if kenar == "sol" else W - kol - x - en
                    with self.subTest(W=W, yan=yan, parca=ad):
                        self.assertTrue(c["X"] + c["W"] <= X or X + en <= c["X"] or c["Y"] + c["H"] + 30 <= ust, (c, X, ust))
            if yatay:
                self.assertGreaterEqual(c["Y"], 74)                     # geri düğmesi ve gecikme yazısı

    def test_yan_kamera_yeri_ayni(self):
        import sys
        sys.path.insert(0, str(PI))
        import yan_kamera
        self.assertEqual(self.node("const { YANKAM } = await import('./surus-yol.js'); yaz(YANKAM)"), yan_kamera.VARSAYILAN["yer"])

    def test_yalniz_bilgi(self):
        """Aynanın kodu araca komut yollamaz."""
        k = (PI / "static/surus-ayna.js").read_text(encoding="utf-8")
        for yasak in ("send(", "ayar(", "yolla(", "WebSocket", "fetch("):
            self.assertNotIn(yasak, k)


if __name__ == "__main__":
    unittest.main()
