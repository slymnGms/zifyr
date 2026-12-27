"""Arızadan çözüme: her arıza kodunun parçası ve adımı var mı, parçalar modelde ve küçük telefon modelinde duruyor mu.

    python3 -m unittest tests.test_ariza_cozum      (pi/ klasöründen)
"""
import json, re, struct, sys, unittest
from pathlib import Path

PI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PI))
import zifyr as b

T = json.loads((PI / "static" / "ariza-cozum.json").read_text(encoding="utf-8"))


def telefon_modeli():
    d = (PI / "static" / "ariza-model.bin").read_bytes()
    n = struct.unpack("<I", d[4:8])[0]
    return d, json.loads(d[8:8 + n]), 8 + n


class Tablo(unittest.TestCase):
    def test_butun_kodlarin_karsiligi_var(self):
        self.assertEqual(set(b.DTC_TABLE) - set(T["kodlar"]), set(), "çözümü yazılmamış kod")
        self.assertEqual(set(T["kodlar"]) - set(b.DTC_TABLE), set(), "araçta olmayan kod")

    def test_her_kodun_parcasi_ve_adimi(self):
        for kod, k in T["kodlar"].items():
            with self.subTest(kod):
                self.assertTrue(k["parca"]); self.assertEqual(len(k["parca"]), len(set(k["parca"])))
                self.assertTrue(set(k["parca"]) <= set(T["parcalar"]))
                self.assertTrue(2 <= len(k["adim"]) <= 4, "adımlar kısa kalsın")
                for a in k["adim"]:
                    self.assertTrue(8 <= len(a) <= 90, a); self.assertNotRegex(a, r"[.'\"]$|—"); self.assertNotIn("'", a)

    def test_kullanilmayan_parca_yok(self):
        self.assertEqual(set(T["parcalar"]), {p for k in T["kodlar"].values() for p in k["parca"]})

    def test_sensor_kodu_dogru_sensoru_gosterir(self):
        for i, s in enumerate(["F1", "F2", "F3", "F4", "SFL", "SRL", "SRR", "SFR", "R1", "R2", "R3", "R4"]):
            kod = f"C-0{61 + i}"
            self.assertIn(s, b.DTC_TABLE[kod][0]); self.assertEqual(T["parcalar"][T["kodlar"][kod]["parca"][0]]["dugum"], [f"park_{s}"])

    def test_kritik_pil_kodlari_once_durdurur(self):
        self.assertIn("kapat", T["kodlar"]["P-013"]["adim"][0]); self.assertIn("durdur", T["kodlar"]["P-011"]["adim"][0])


class Model(unittest.TestCase):
    def test_parcalar_arac_modelinde(self):
        glb = (PI.parent / "assets/model/zifyr_v3.glb").read_bytes()
        n = struct.unpack("<I", glb[12:16])[0]
        ad = {x.get("name") for x in json.loads(glb[20:20 + n])["nodes"]}
        self.assertEqual({d for p in T["parcalar"].values() for d in p["dugum"]} - ad, set())

    def test_parcalar_telefon_modelinde(self):
        d, m, bas = telefon_modeli()
        self.assertEqual(d[:4], b"ZFA1"); self.assertEqual(bas % 4, 0)
        self.assertEqual(len(d), bas + m["kose"] * 8 + m["ucgen"] * 2)
        self.assertLess(len(d), 500_000)
        for p in T["parcalar"].values():
            for x in p["dugum"]:
                self.assertIn(x, m["nesne"], "tools/ariza_model.sh çalıştır"); self.assertGreater(m["nesne"][x][3], 0)
        u = struct.unpack(f"<{m['ucgen']}H", d[bas + m["kose"] * 8:])
        for kb, kn, ub, un in m["nesne"].values():
            self.assertLessEqual(kb + kn, m["kose"]); self.assertLess(max(u[ub:ub + un]), kn)


class Panel(unittest.TestCase):
    def test_ariza_satiri_cozumu_acar(self):
        for y in (PI / "static" / "index.html", PI.parent / "surus.html"):
            s = y.read_text(encoding="utf-8")
            self.assertEqual(len(re.findall(r'onClick="\{\{ kz\.\d+\.coz \}\}"', s)), len(re.findall(r'value="\{\{ kz\.\d+ \}\}"', s)))
        self.assertNotRegex((PI / "static" / "surus-cozum.js").read_text(encoding="utf-8"), r"https?://(?!www\.w3\.org/2000/svg)")


if __name__ == "__main__":
    unittest.main()
