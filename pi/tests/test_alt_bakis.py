# -*- coding: utf-8 -*-
"""Araç ve kanepe altı bakış: far, hız tavanı ve telefondaki yer ölçeği.  python3 -m unittest tests.test_alt_bakis"""
import json
import shutil
import subprocess
import sys
import types
import unittest
from pathlib import Path

PI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PI))
import alt_bakis  # noqa: E402
import isaret  # noqa: E402
import isik_yazi  # noqa: E402
from konfor_sim import nokta  # noqa: E402


class Konfor:
    def __init__(self, oto):
        self.far = types.SimpleNamespace(acik=oto)

    def far_elle(self):
        self.far.acik = False

    def _far_oto(self, acik):
        self.far.acik = acik


def pilot(head=False, oto=False):
    return types.SimpleNamespace(head=head, v=0.0, konfor=Konfor(oto), power=types.SimpleNamespace(drive_ok=True))


class Kip(unittest.TestCase):
    def test_far_eski_haline_doner(self):
        for head, oto in ((False, False), (True, False), (False, True)):
            p, a = pilot(head, oto), alt_bakis.AltBakis()
            a.basla(0.0, p)
            self.assertEqual((p.head, p.konfor.far.acik), (True, False))
            a.bitir(p)
            self.assertEqual((p.head, p.konfor.far.acik), (head, oto))

    def test_elle_sondurulen_fara_karismaz(self):
        p, a = pilot(True), alt_bakis.AltBakis()
        a.basla(0.0, p)
        p.head = False
        a.bitir(p)
        self.assertFalse(p.head)

    def test_kendiliginden_biter(self):
        p, a = pilot(), alt_bakis.AltBakis()
        a.basla(0.0, p)
        self.assertIsNone(a.adim(599, p))
        self.assertIn("kapandı", a.adim(601, p))
        self.assertFalse(p.head)
        a.basla(700.0, p)
        p.power.drive_ok = False
        self.assertIn("kapandı", a.adim(700.1, p))

    def test_tavan_yalniz_dusurur(self):
        for v in (0.0, 0.2, 0.4, 0.6, -0.6):
            for lim in (0.0, 0.03, 0.5, 1.0):
                self.assertLessEqual(isik_yazi.yavas(lim, v, alt_bakis.HIZ_MPS, 8.0), lim)
        self.assertEqual(isik_yazi.yavas(1.0, 0.6, alt_bakis.HIZ_MPS, 8.0), 0.0)


@unittest.skipUnless(shutil.which("node"), "node kurulu değil")
class Olcek(unittest.TestCase):
    def js(self, govde):
        kod = f"import {{ yer, cubuk }} from {json.dumps((PI / 'static/surus-olcek.js').as_uri())}; console.log(JSON.stringify((() => {{ {govde} }})()));"
        r = subprocess.run(["node", "--input-type=module", "-e", kod], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_yerdeki_nokta_geri_bulunur(self):
        """Yapay kameranın izdüşümüyle (konfor_sim.nokta) ters yönde sınanır: uzaklık ve 10 cm'lik cismin eni."""
        for K, W, H in (({"y": 0.135, "egim": 7.0, "fov": 92.0, "burun": 0.02}, 1296, 972), (alt_bakis.geometri(isaret.VARSAYILAN["kamera"], 0.455), 640, 480)):
            C = {"y": K["y"], "z": 0.0, "egim": K["egim"], "fov": K["fov"]}
            for uzak in (0.15, 0.3, 0.6, 1.2):
                a, b = nokta(C, 1, 0, 0, uzak, W, H), nokta(C, 1, 0.1, 0, uzak, W, H)
                r = self.js(f"return yer({json.dumps(K)}, {a[0] / W}, {a[1] / H}, {W / H})")
                self.assertAlmostEqual(r["burundan"], uzak - K["burun"], places=4)
                self.assertAlmostEqual(r["metre"] * 0.1 * W, b[0] - a[0], places=2)

    def test_ufkun_ustunde_olcek_yok(self):
        self.assertIsNone(self.js("return yer({y:.05,egim:5,fov:68,burun:.01}, .5, .2, 4/3)"))

    def test_cubuk_sigar(self):
        self.assertEqual(self.js("return [cubuk(1000,400), cubuk(4000,400), cubuk(100,400), cubuk(90000,400)]"), [20, 5, 100, None])

    def test_geometri(self):
        k = alt_bakis.geometri(isaret.VARSAYILAN["kamera"], 0.455)
        self.assertEqual((k["y"], k["egim"]), (0.052, 5.3))
        self.assertAlmostEqual(k["fov"], 68.4, places=1)
        self.assertAlmostEqual(k["burun"], 0.013, places=3)

    def test_acik_ekranda_stop_var(self):
        """Pencere sürüş ekranındaki STOP'u örter: altı bakış açıkken kendi STOP'u görünür ve sürüş ekranınınkiyle aynı işi yapar."""
        js = (PI / "static/surus-cekim.js").read_text(encoding="utf-8")
        self.assertIn("this.stop.hidden = !(this.gorunum === 'alt' && d?.alt.acik)", js)
        self.assertRegex(js, r"this\.stop = el\('button', \{[^}]*onclick: \(\) => \{ this\.k\.u\.durdur\(\);")


if __name__ == "__main__":
    unittest.main()
