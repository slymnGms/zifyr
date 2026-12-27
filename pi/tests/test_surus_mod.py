# -*- coding: utf-8 -*-
"""Sürüş ekranının tek mod düğmesi (static/surus-mod.js), turbo, mod yükselince yumuşak tavan ve sürüş ekranında örtüşme.
Çalıştır:  python3 -m unittest tests.test_surus_mod"""
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import zifyr as bm
import karakter as kr
from tests.test_karakter import DT, Arac, Taban

PI = Path(__file__).resolve().parent.parent
SWIFT = PI.parent / "simulasyon/uygulama/ios/Zifyr"
NODE = shutil.which("node")


def node(kod):
    with tempfile.TemporaryDirectory() as d:
        for f in ("surus-mod", "surus-ayna", "surus-duzen"):
            shutil.copy(PI / f"static/{f}.js", Path(d) / f"{f}.js")
        (Path(d) / "package.json").write_text('{"type": "module"}')
        (Path(d) / "is.js").write_text("import * as M from './surus-mod.js';\nimport * as A from './surus-ayna.js';\nimport * as D from './surus-duzen.js';\nconst yaz = (x) => console.log(JSON.stringify(x));\n"
                                       f"const KR = {json.dumps([{'id': k, 'ad': x['ad']} for k, x in kr.KARAKTERLER.items()])};\n" + kod, encoding="utf-8")
        r = subprocess.run([NODE, "is.js"], cwd=d, capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout)


@unittest.skipUnless(NODE, "node yok")
class Mod(unittest.TestCase):
    def test_yalniz_var_olan_secimler(self):
        """Her mod, aracın tanıdığı bir kademe ve karakterin birlikte adıdır; aynı ad iki kez geçmez."""
        tam, kademe, karakter, hic = node("yaz([M.modListesi(true, KR), M.modListesi(true, []), M.modListesi(false, KR), M.modListesi(false, [])])")
        self.assertEqual([x["ad"] for x in tam], ["Sakin", "Normal", "Spor", "Eco", "Kaygan", "Halı"])
        for x in tam:
            self.assertIn(x["kademe"], range(len(bm.DEFAULTS["modes"])))
            self.assertIn(x["karakter"], kr.KARAKTERLER)
        self.assertEqual([(x["kademe"], x["karakter"]) for x in kademe], [(0, None), (1, None), (2, None)])      # eksik özellik yollanmaz
        self.assertEqual([(x["kademe"], x["karakter"]) for x in karakter], [(None, k) for k in kr.SIRA])
        self.assertEqual(hic, [])

    def test_gosterilen_aracin_hali(self):
        """Kol kademeyi, ayar sayfası karakteri tek başına değiştirebilir: düğme her birinde bir ad bulur."""
        r = node("const L = M.modListesi(true, KR); yaz(KR.flatMap((k) => [0, 1, 2].map((i) => [k.id, i, M.bulunan(L, i, k.id).ad])))")
        for k, i, ad in r:
            self.assertEqual(ad, ["Sakin", "Normal", "Spor"][i] if k == "normal" else kr.KARAKTERLER[k]["ad"])

    def test_siradaki(self):
        r = node("const L = M.modListesi(true, KR), K = M.modListesi(false, KR); yaz([L.map((x) => M.siradaki(L, x).ad), K.map((x) => M.siradaki(K, x).ad)])")
        self.assertEqual(r[0], ["Normal", "Spor", "Sakin", "Sakin", "Sakin", "Sakin"])      # karakterden çıkış en yavaşadır
        self.assertEqual(r[1], ["Eco", "Kaygan", "Halı", "Normal"])

    def test_en_cok(self):
        r = node("""const L = M.modListesi(true, KR), o = { kmh: [4, 9, 16], turbo: [9, 13, 20], ust: { eco: 11.5, kaygan: 6.5, hali: 8.6 }, kademe: 2 };
        yaz([L.map((x) => M.enCok(x, o)), M.enCok(L[2], { ...o, turboda: true }), M.enCok(L[1], { kmh: null })])""")
        self.assertEqual(r, [[4, 9, 16, 9, 6, 8], 20, None])

    def test_turbo_istemeden_acilmaz(self):
        r = node("""const s = (d, ham, n, izin = true) => { let a; for (let i = 0; i < n; i++) a = d.adim(ham, izin, d.z = (d.z || 0) + .05); return a; }, o = [], y = () => new M.Dip(); let d;
        d = y(); o.push(s(d, 1, 40));                                  // uca doğrudan basmak
        d = y(); s(d, .5, 4); o.push(s(d, .9, 60));                    // tam gaz (0,8 üstü) turbo değildir
        d = y(); s(d, .5, 4); o.push(s(d, 1, 4), s(d, 1, 4));          // 0,3 sn dayanmalı
        o.push(s(d, .92, 3), s(d, .8, 1), s(d, 1, 3));                 // geri çekince biter, yeniden dayanmalı
        d = y(); s(d, .5, 4); s(d, 1, 20); o.push(s(d, 1, 1, false), s(d, 1, 40));      // mod değişti: aynı basışta geri gelmez
        d = y(); s(d, .5, 4); s(d, 1, 20); s(d, null, 1); o.push(s(d, 1, 40));
        yaz(o)""")
        self.assertEqual(r, [False, False, False, True, True, False, False, False, False, False])

    @unittest.skipUnless(SWIFT.is_dir(), "iPhone uygulaması bu kopyada yok")
    def test_iphone_ayni(self):
        s, j = (SWIFT / "Hesap.swift").read_text(encoding="utf-8"), node("yaz([M.KADEME, M.ORTA, M.SPOR, M.DIP])")
        a = re.search(r'kademeler = \[(.+?)\], orta = (\d), spor = (\d)', s)
        self.assertEqual([re.findall(r'"(\w+)"', a[1]), int(a[2]), int(a[3])], j[:3])
        b = re.search(r"ac = ([\d.]+), kapat = ([\d.]+), tut = ([\d.]+)\n    private\(set\) var acik", s)
        self.assertEqual([float(x) for x in b.groups()], [j[3][k] for k in ("ac", "kapat", "tut")])


def kutular():
    """Sürüş ekranının üretilen şablonundaki parçalar: (ad, x, y, en, boy), 390 × 844 ve 844 × 390 birimde. Yerler uret.py'den okunur."""
    u = (PI / "panel/uret.py").read_text(encoding="utf-8")

    def say(kalip):
        m = re.findall(kalip, u)
        assert len(m) == 1, (kalip, len(m))
        return tuple(map(int, m[0] if isinstance(m[0], tuple) else (m[0],)))
    mx, mw, my = say(r"modlar\('position: absolute; left: (\d+)px; width: (\d+)px; top: (\d+)px'\)")
    dx, dt = tuple(map(int, re.search(r"left: (\d+)px; right: \d+px; top: (\d+)px; display: grid; grid-template-columns: repeat\(4", u).groups()))
    boy, dboy = int(re.search(r"def modlar\(st, h=(\d+)", u)[1]), int(re.search(r"def dugmeler\(h=(\d+)", u)[1])
    dikey = {"mod": (mx, my, mw, boy), "liste": (mx, my, mw, 2 * (boy - 4) + 4), "sessiz": (dx, dt, 390 - 2 * dx, dboy)}
    yx, yw, yt, yb = map(int, re.search(r"modTus\('position: absolute; left: (-\d+)px; width: (\d+)px; top: (\d+)px', (\d+)", u).groups())
    lx, lw, lt, lb = map(int, re.search(r"modPanel\('position: absolute; left: (-\d+)px; width: (\d+)px; top: (\d+)px[^']*', (\d+)\)", u).groups())
    hiz, vites = say(r'left: 0; width: 200px; top: (\d+)px; text-align')[0], say(r"right: 0; top: (\d+)px; display: flex; justify-content: center\{H")[0]
    yatay = {"hiz": (322, hiz, 200, 56), "vites": (322, vites, 200, 22), "mod": (322 + yx, yt, yw, yb), "liste": (322 + lx, lt, lw, 2 * lb + 8)}
    return dikey, yatay


@unittest.skipUnless(NODE, "node yok")
class Ortusme(unittest.TestCase):
    """Yeni düzen: ayna en üstte, mod düğmesi, sessiz düğmeler, pedallar ve STOP birbirine binmez."""
    def ayri(self, a, b, kim):
        self.assertTrue(a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1], (kim, a, b))

    def test_ortusmez(self):
        T = node("yaz(D.DUZENLER.map(([k]) => [k, D.yerler(false, k), D.yerler(true, k)]))")
        for (y, P), W in zip(((1, kutular()[0]), (2, kutular()[1])), (390, 844)):
            for T1 in T:
                Q = {k: (x if s == "sol" else W - x - en, ust, en, boy) for k, (s, x, ust, en, boy) in T1[y].items()}
                for a, ka in P.items():
                    self.assertGreaterEqual(ka[0], 0)
                    self.assertLessEqual(ka[1] + ka[3], 844 if W == 390 else 390)
                    for b, kb in Q.items():
                        if b not in ("sabit", "daha", "korna", "foto") or a in ("mod", "liste"):      # onlar görünüme göre değişir
                            with self.subTest(duzen=T1[0], a=a, b=b, W=W):
                                self.ayri(ka, kb, (a, b))
                for a, b in (("mod", "sessiz"), ("hiz", "vites"), ("vites", "mod"), ("hiz", "liste")):
                    if a in P and b in P:
                        self.ayri(P[a], P[b], (a, b))

    def test_stop_yerinde(self):
        T = node("yaz(D.DUZENLER.flatMap(([k]) => [D.yerler(false, k).motor, D.yerler(true, k).motor]))")
        self.assertEqual(T, [["sol", 149, 676, 92, 92], ["sag", 212, 280, 92, 92], ["sag", 149, 676, 92, 92], ["sol", 212, 280, 92, 92], ["sag", 222, 676, 92, 92], ["sag", 212, 280, 92, 92], ["sol", 222, 676, 92, 92], ["sol", 212, 280, 92, 92]])

    def test_ust_orta_aynanin(self):
        """Ayna iki yönde de en üst kenardadır; sürüş başlığında geri düğmesinden başka düğme yoktur."""
        self.assertEqual(node("yaz([A.CAM.yatay.ust, A.CAM.dikey.ust])"), [0, 0])
        s = (PI / "static/index.html").read_text(encoding="utf-8")
        for h in re.findall(r"<header.*?</header>", s, re.S):
            if "Araç sayfasına dön" in h:
                self.assertEqual(h.count("<button"), 1)


class YumusakTavan(Taban):
    def surer(self, mod):
        a = Arac(mod=mod, asistan=False)
        for _ in range(200):
            a.adim(1.0, 0.0, False)
        return a

    def test_surerken_spor_aniden_hizlandirmaz(self):
        a = self.surer(0)
        once, sinir, yol = a.p.out_t, kr.GECIS_IVME / a.cfg["geometry"]["v_full_mps"] * DT, []
        a.p.set_mode(index=2)
        for _ in range(300):
            yol.append(a.adim(1.0, 0.0, False))
        self.assertLessEqual(max(y - x for x, y in zip([once] + yol, yol)), sinir + 1e-9)
        self.assertAlmostEqual(yol[-1], a.p._limit(False), places=3)      # sonunda modun tavanına varır, aşmaz

    def test_turbo_da_yumusak(self):
        a = self.surer(2)
        once = a.p.out_t
        self.assertLessEqual(a.adim(1.0, 0.0, True) - once, kr.GECIS_IVME / a.cfg["geometry"]["v_full_mps"] * DT + 1e-9)

    def test_dusus_hemen(self):
        a = self.surer(2)
        a.p.set_mode(index=0)
        self.assertLessEqual(a.adim(1.0, 0.0, False), a.p._limit(False) + 1e-9)

    def test_dururken_gecis_beklemez(self):
        a = Arac(mod=0, asistan=False)
        for _ in range(10):
            a.adim(0.0, 0.0, False)
        a.p.set_mode(index=2)
        a.adim(0.0, 0.0, False)
        self.assertAlmostEqual(a.p._izin, a.p._limit(False))


if __name__ == "__main__":
    unittest.main()
