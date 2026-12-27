# -*- coding: utf-8 -*-
"""Sanal garaj: sayılar kaynaklarıyla aynı, bilinmeyen uydurulmuyor, profil değişmiyor (../sanal_garaj.py)."""
import json
import math
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sanal_garaj as sg  # noqa: E402

KOK = Path(__file__).resolve().parents[2]


class Kaynak(unittest.TestCase):
    def test_sasi_olculeri_modelle_ayni(self):
        for ad, q in sg.veri()["sasi"].items():
            k = json.loads((KOK / "blender/v3/sasiler" / f"{ad}.json").read_text(encoding="utf-8"))["kit"]
            self.assertAlmostEqual(q["aks_mm"], k.get("wheelbase", 32.9) * 10, places=3, msg=ad)
            self.assertAlmostEqual(q["iz_mm"], k.get("track", 26.5) * 10, places=3, msg=ad)
        k = json.loads((KOK / "blender/v3/sasiler/remo-8085-kendi-lastigi.json").read_text(encoding="utf-8"))["kit"]
        self.assertAlmostEqual(sg.veri()["lastik"]["remo-109"]["cap_mm"], k["tyre_d"] * 10)

    def test_her_secenegin_kaynagi_depoda(self):
        for p in sg.PARCA:
            for k, q in sg.veri()[p].items():
                self.assertTrue((KOK / q["kaynak"]).exists(), (p, k))
        metin = (KOK / "alisveris-listesi.md").read_text(encoding="utf-8") + (KOK / "fiyatlar.md").read_text(encoding="utf-8")
        for x in ("4274SL", "2000 kV", "4074 2150 kV", "13 diş", "18 diş", "3S 5400", "2S 4200", "3650"):
            self.assertIn(x, metin)

    def test_temel_profille_ayni(self):
        c, t = json.loads((KOK / "pi/araclar/zifyr.json").read_text(encoding="utf-8")), sg.veri()["temel"]
        g = c["geometry"]
        self.assertAlmostEqual(sg.veri()["sasi"]["hobao-gtse"]["aks_mm"] / 1000, g["wheelbase_m"])
        self.assertAlmostEqual(g["wheelbase_m"] + t["on_cikinti_m"], g["front_m"])
        self.assertEqual((t["yari_en_m"], t["direksiyon_derece"], t["hiz_siniri_mps"]), (g["body_half_m"], g["max_steer_deg"], g["v_full_mps"]))
        self.assertEqual((sg.veri()["pil"]["3s-5000"]["mah"], sg.veri()["pil"]["3s-5000"]["hucre"]), (c["battery_mah"], c["battery_cells"]))

    def test_akimlar_havalandirma_hesabiyla_ayni(self):
        m = (KOK / "blender/v3/tools/havalandirma_hesap.py").read_text(encoding="utf-8")
        t = sg.veri()["temel"]
        self.assertEqual([float(x) for x in re.search(r"MOTOR_VERIM, ESC_VERIM = ([\d.]+), ([\d.]+)", m).groups()], [t["motor_verim"], t["esc_verim"]])
        for k in ("seyir", "sert"):
            self.assertAlmostEqual(t["motor_w"][k], t["motor_a"][k] * t["olcu_v"] * (1 - t["motor_verim"]), delta=.06)


class Hesap(unittest.TestCase):
    def test_belgedeki_yuksuz_hizlar(self):
        """alisveris-listesi.md: 13 diş 34, 18 diş 47 km/sa."""
        self.assertAlmostEqual(sg.hesapla(sg.oku({}))["bos_kmh"], 34, delta=1)
        self.assertAlmostEqual(sg.hesapla(sg.oku({"pinyon": "18"}))["bos_kmh"], 47, delta=1)

    def test_yonler(self):
        a, b = sg.hesapla(sg.oku({})), sg.hesapla(sg.oku({"pinyon": "18"}))
        self.assertGreater(b["hiz_kmh"], a["hiz_kmh"])
        self.assertGreater(b["isi_w"], a["isi_w"])
        self.assertLess(b["sure_dk"], a["sure_dk"])
        self.assertEqual(b["donus_m"], a["donus_m"])
        self.assertTrue(any("30 A" in x for x in b["not"]))
        self.assertEqual(a["not"], ["Gövde bu şasiye göre çizildi."])
        self.assertGreater(sg.hesapla(sg.oku({"pil": "3s-5400"}))["sure_dk"], a["sure_dk"])
        self.assertLess(sg.hesapla(sg.oku({"sasi": "maverick-quantum-r"}))["donus_m"], a["donus_m"])
        self.assertTrue(sg.hesapla(sg.oku({"sasi": "maverick-quantum-r"}))["engel"])

    def test_bilinmeyen_uydurulmaz(self):
        h = sg.hesapla(sg.oku({"motor": "remo-3650"}))
        for k in ("hiz_kmh", "isi_w", "sert_a", "sure_dk", "isi_kat"):
            self.assertIsNone(h[k], k)
        self.assertIsNotNone(h["donus_m"])
        with self.assertRaises(ValueError):
            sg.dunya_araci(sg.oku({"motor": "remo-3650"}), {})

    def test_bozuk_secim(self):
        for d in (None, [], {"sasi": "x"}, {"kanat": "a"}, {"motor": 5}, {"motor": ["x"]}):
            with self.assertRaises(ValueError):
                sg.oku(d)
        with self.assertRaises(ValueError):
            sg.kiyas([{}] * 4)
        self.assertEqual(len(sg.kiyas([{}, {"pinyon": "18"}])), 3)

    def test_her_bilesim_hesaplanir(self):
        import itertools
        v = sg.veri()
        for s in itertools.product(*(v[p] for p in sg.PARCA)):
            h = sg.hesapla(dict(zip(sg.PARCA, s)))
            for x in h.values():
                self.assertFalse(isinstance(x, float) and not math.isfinite(x))

    def test_profile_yazmaz(self):
        m = Path(sg.__file__).read_text(encoding="utf-8")
        self.assertNotRegex(m, r"write_text|write_bytes|open\(")


if __name__ == "__main__":
    unittest.main()
