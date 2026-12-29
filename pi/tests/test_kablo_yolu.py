"""Güç hattı kabloları araç eksenlerine paralel gider: modeldeki gerçek yol ölçülür (zifyr_v3.json → "kablo", tools/kablo_orta.py yazar).

Üstten bakışta (x-z) bir bölüm 15°'den çok saparsa çaprazdır; kesintisiz çapraz boy 1,5 cm'yi geçmez.
İstisnalar büküm yarıçapından gelir, tek tek sınırlıdır ve blender/v3/kablo-duzeni.md'de ölçüsüyle yazılıdır: sayıyı büyütme, kablonun yolunu düzelt."""
import json
import math
import re
import unittest
from pathlib import Path

PI = Path(__file__).resolve().parents[1]
MODEL = PI / "static/uc/model/zifyr_v3.json"
SAPMA, SINIR = 15.0, 1.5            # derece, cm
KAPSAM = ("J_BAT", "J_BAL", "J_ESC", "M_A", "M_B", "M_C", "K_BEYIN", "K_PI", "X5", "K_MOTOR", "J_ESCS", "J_STEER", "J_ISIM", "J_HALL")
ISTISNA = {"J_BAT": 2.1, "M_A": 1.8, "M_C": 1.6, "X5": 2.35, "K_MOTOR": 2.25}


def capraz(p):
    """En uzun kesintisiz çapraz bölüm, cm. Dik inişin üstten bakışta boyu yoktur, seriyi bölmez."""
    en = seri = 0.0
    for a, b in zip(p, p[1:]):
        dx, dz = abs(b[0] - a[0]), abs(b[2] - a[2])
        boy = math.hypot(dx, dz)
        if boy < 1e-6:
            continue
        seri = seri + boy if math.degrees(math.atan2(min(dx, dz), max(dx, dz))) > SAPMA else 0.0
        en = max(en, seri)
    return en


class KabloYolu(unittest.TestCase):
    def test_olcu(self):
        self.assertEqual(capraz([[0, 0, 0], [5, 0, 0], [5, 3, 0], [5, 3, 4]]), 0)
        self.assertAlmostEqual(capraz([[0, 0, 0], [1, 0, 1], [1, 2, 1], [2, 2, 2], [9, 2, 2], [10, 2, 3]]), 2 * math.sqrt(2))

    def test_eksene_paralel(self):
        k = json.loads(MODEL.read_text(encoding="utf-8"))["kablo"]
        for ad in KAPSAM:
            with self.subTest(kablo=ad):
                self.assertLessEqual(round(capraz(k[ad]["p"]), 2), ISTISNA.get(ad, SINIR))

    def test_istisna_belgede(self):
        """İstisna gerekçesiz eklenmez; gereği kalmayan istisna da listede durmaz."""
        b = (PI.parent / "blender/v3/kablo-duzeni.md").read_text(encoding="utf-8").split("## Güç hattı eksene oturdu", 1)[1].split("\n## ", 1)[0].split("İstisnalar", 1)[1]
        k = json.loads(MODEL.read_text(encoding="utf-8"))["kablo"]
        for ad in ISTISNA:
            self.assertRegex(b, rf"\| `{re.escape(ad)}` \|")
            self.assertGreater(capraz(k[ad]["p"]), SINIR, f"{ad}: istisna gereksiz")

    def test_kanal_tasiyicisi(self):
        """Gövde, iskelet ve kat birlikte kalkar: şasi kablosunun kanalı yalnız şasiye, gövde kablosununki iskelete ya da kata bağlanır."""
        m = json.loads((PI.parent / "blender/v3/moduller.json").read_text(encoding="utf-8"))
        kok = {t["parca"]: t["karsi"] for t in m["tutucular"] if t["parca"].startswith("kanal_")}
        for kanal, tasiyici in {"kanal_guc": "guc_braket", "kanal_guc_dis": "guc_braket", "kanal_sira": "frame_sira", "kanal_kat": "deck_plate"}.items():
            with self.subTest(kanal=kanal):
                self.assertEqual(kok.get(kanal), tasiyici)

    def test_tutucular_tasiyiciya_yedirildi(self):
        """Kablo, taşıyıcıyla tek baskı oluktan gider; tek başına direk yalnız oluğun giremediği yerde kalır. Oluk hazır parçaya, motora ya da panele bağlanmaz."""
        m = json.loads((PI.parent / "blender/v3/moduller.json").read_text(encoding="utf-8"))
        tut = [t for t in m["tutucular"] if t["parca"].startswith("klips_")]
        oluk = [t for t in tut if "kendi kablo olugu" in t["olcu"]]
        self.assertGreaterEqual(len(oluk), 40)
        self.assertLessEqual(len(tut) - len(oluk), 30)                     # model 3.7: 78
        self.assertLessEqual(sum("ayri baski" in t["olcu"] for t in tut), 6)
        for t in oluk:
            with self.subTest(oluk=t["parca"]):
                self.assertTrue(t["karsi"].startswith(("carrier_", "frame_nodes", "frame_sira", "frame_kulak", "deck_plate", "kanal_govde")), t["karsi"])

    def test_fisler_yolu_kapanmadan_takilir(self):
        """Kamera kablolarının kart ucu kat iskelete girmeden, acil durdurma düğmesi denemeden önce takılır; yan kamera fişi modül eldeyken."""
        m = json.loads((PI.parent / "assets/montaj.json").read_text(encoding="utf-8"))
        ne = {}
        for i, (a, b) in enumerate((a, b) for a in m["adimlar"] if a["bolum"] == "montaj" for b in a["alt"]):
            for k in b.get("kablolar", []):
                ne.update({(k["ad"], u): (i, a["id"], b["tur"]) for u, e in k["uclar"].items() if e["durum"] == "takili"})
            for tur in ("uclar", "yolda"):
                ne.update({(x["kablo"], x["uc"]): (i, a["id"], tur) for x in b.get(tur, [])})
            if b["tur"] == "tasi" and b["modul"] == "M-KAT":
                kat = i
            if b["tur"] == "dene" and a["id"] == "m16":
                ne.setdefault("dene", (i,))
        for k in ("K_ON", "K_SOL", "K_SAG", "K_ARKA", "K_KAM"):
            self.assertLess(ne[k, "a"][0], kat, k)
        for k in ("K_SOL", "K_SAG"):
            self.assertEqual(ne[k, "b"][2], "yolda", k)
        for u in "ab":
            self.assertLess(ne["X10", u][0], ne["dene"][0])
        self.assertEqual(m["kablolar"]["X10"]["b"]["tur"], "lehim")
        self.assertEqual({(k, u) for k, d in m["kablolar"].items() for u in "ab" if "elle" in d[u]}, {("J_BAT", "b"), ("J_BAL", "b"), ("X7", "b")})

    def test_direksiyon_kablosu_mile_degmez(self):
        """Köprünün son yuvasından servo fişine kalan parça gerilip mile bastırılsa da telin yüzeyi en az 1 mm uzakta kalır.
        Kötümser: aradaki eyer yok sayılır, orta mil en geniş ve en yüksek hâliyle alınır."""
        p = json.loads(MODEL.read_text(encoding="utf-8"))["kablo"]["J_STEER"]["p"]
        i = min(range(len(p)), key=lambda j: math.dist(p[j], (-1.68, 5.94, 7.15)))
        self.assertLess(math.dist(p[i], (-1.68, 5.94, 7.15)), .3)          # son yuvanın içi
        boy = sum(math.dist(a, b) for a, b in zip(p[i:], p[i + 1:]))
        for z in range(60, 110):
            for x in (-.3, 0, .3):
                mil = (x, 4.2, z / 10)
                pay = (math.dist(p[i], mil) + math.dist(mil, p[-1]) - boy) / 2 - .125
                self.assertGreater(pay, .1, f"mil {mil}")


if __name__ == "__main__":
    unittest.main()
