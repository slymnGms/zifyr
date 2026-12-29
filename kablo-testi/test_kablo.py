#!/usr/bin/env python3
"""Tablo üretiminin testleri.  python3 -m unittest kablo-testi/test_kablo.py"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import uret  # noqa: E402

HAM = uret.denetim.yukle()


def degis(f):
    n = copy.deepcopy(HAM)
    f({x["ad"]: x for x in n["fisler"]}, n)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as d:
        json.dump(n, d)
    try:
        return uret.oku(yol=d.name)
    finally:
        Path(d.name).unlink()


class Tablo(unittest.TestCase):
    def setUp(self):
        self.kab, self.ozet, _ = uret.oku()
        self.k = {x["ad"]: x for x in self.kab}

    def test_dosyalar_guncel(self):
        for p, t in uret.dosyalar().items():
            self.assertEqual(p.read_text(encoding="utf-8"), t, f"{p.name} eski: python3 kablo-testi/uret.py")

    def test_her_kablo_bir_kez(self):
        bek = [f["ad"] for f in uret.denetim.surum(HAM)["fisler"] if f["kablo"] or f["ad"] in uret.ARAC_DISI]
        self.assertEqual([x["ad"] for x in self.kab], bek)
        h = (HERE / "elle-denetim.html").read_text(encoding="utf-8")
        for ad in bek:
            self.assertIn(f"<h2>{ad} ", h)

    def test_sarj_kablosu_elle(self):
        k = self.k["PORT_FIS"]                                           # araç dışı: kutuya girmez, elle ölçülür
        self.assertEqual((k["yontem"], k["esle"], k["guc"]), ("el", [0, 1, 2, 3, 4, 5, -1, 7], []))
        self.assertIn(uret.OZEL["PORT_FIS"], (HERE / "elle-denetim.html").read_text(encoding="utf-8"))
        self.assertNotIn('{"PORT_FIS"', uret.baslik_h(self.kab, self.ozet))
        self.assertFalse({"X0", "X9"} & set(self.k))                     # bunların kablosu gerçekten yok

    def test_pil_ucu_kutuya_giremez(self):
        self.assertEqual({x["ad"] for x in self.kab if x["yontem"] == "yasak"}, {"J_BAT", "J_BAL"})
        h = uret.baslik_h(self.kab, self.ozet)
        for ad in ("J_BAT", "J_BAL", "J_ESC", "X6", "U1"):
            self.assertNotIn(f'{{"{ad}"', h)
        # denge fişi (XH-4) hiçbir sabit başlığa uymamalı
        self.assertNotIn(("xh", 4), uret.BASLIK)
        self.assertFalse([a for a, _ in uret.BASLIK if a in ("xt60", "mermi4")])

    def test_bos_pimler_beklenmez(self):
        for ad, x in self.k.items():
            for h, e in zip(x["hat_a"], x["esle"]):
                self.assertEqual(h == "BOS", e < 0, ad)
        eski = {x["ad"]: x for x in uret.oku(yapi=[])[0]}                 # Pi şeridi olmayan eski kurulum
        self.assertEqual(eski["K_USB"]["esle"][0], -1)                    # VBUS kesik
        self.assertEqual(eski["K_USB"]["yontem"], "el")
        self.assertNotIn("K_BEYIN", eski)
        # X6'nın 3, 5, 6, 7. gözleri SHT40'ın telleridir; motor ve ESC sıcaklığı motor kartına gider, X6'ya dokunmaz
        for ac, bek in (([], [0, 1, -1, 3, -1, -1, -1]), (["isi"], [0, 1, -1, 3, -1, -1, -1]), (["sht40"], [0, 1, 2, 3, 4, 5, 6])):
            self.assertEqual({x["ad"]: x for x in uret.oku(ac)[0]}["X6"]["esle"], bek, ac)
        self.assertTrue(HAM["opsiyon"]["isi"])
        self.assertEqual(self.k["X6"]["esle"], [0, 1, -1, 3, -1, -1, -1])

    def test_ucuz_parca_kablolari(self):
        kart = {x["ad"]: x for x in uret.oku(yapi=["pi_seridi", "kamera_karti"])[0]}      # KiCad kartlarındaki düzen
        for ad in ("F_EK", "R_EK"):                                       # sade düzende sekiz göz de dolu; kart düzeninde 5 ve 6’da tel yok (6: kartta TX hattı)
            self.assertEqual((self.k[ad]["esle"], self.k[ad]["yontem"]), (list(range(8)), "kutu"))
            self.assertEqual((kart[ad]["esle"], kart[ad]["yontem"]), ([0, 1, 2, 3, -1, -1, 6, 7], "kutu"))
        for ad in ("F_PL", "F_PR", "R_PL", "R_PR", "YL_P2", "YR_P2"):     # ana kablodan ayrılan kol: kendi fişi yok
            self.assertEqual(self.k[ad]["yontem"], "el", ad)
        for ad in ("J_ISIM", "J_ISIE"):                         # öbür ucu NTC: kutuya girmez
            self.assertEqual(self.k[ad]["yontem"], "el", ad)
        h = (HERE / "elle-denetim.html").read_text(encoding="utf-8")
        for ad in ("F_EK", "R_EK", "J_ISIM", "J_ISIE"):
            self.assertIn(uret.OZEL[ad], h)

    def test_kart_kalkan_iki_kablo(self):
        self.assertEqual(self.k["X6"]["yontem"], "el")                   # fanın kendi teli: motor ölçülür, kutuya girmez
        self.assertEqual(self.k["X7"]["yontem"], "kutu")                 # lehimden önce
        self.assertEqual(self.k["K_BEYIN"]["esle"], [0, 1, 2, 3, 4, 5])
        self.assertFalse({"KP_LED", "H_FAN", "K_USB", "K_USBC", "J_PI", "U1", "U2"} & set(self.k))
        self.assertEqual((self.k["K_PI"]["b"], self.k["K_PI"]["esle"]), ("KAM_FIS", [0, 1]))   # soket yerinde durur, artık kamera modülünü besler

    def test_kamera_ve_motor_karti(self):
        for ad in ("K_ON", "K_SOL", "K_SAG", "K_ARKA"):                   # dört kamera aynı 4’lü fişte, aynı dizilişte
            self.assertEqual((self.k[ad]["yontem"], self.k[ad]["esle"]), ("kutu", [0, 1, 2, 3]), ad)
        self.assertEqual((self.k["K_KAM"]["yontem"], self.k["K_ETH"]["yontem"]), ("kutu", "el"))
        self.assertFalse({"K_USB1", "K_USB2"} & set(self.k))              # Pi’de kamera için USB kablosu yok
        kart = {x["ad"]: x for x in uret.oku(yapi=["pi_seridi", "kamera_karti"])[0]}
        # Kart ucu ortak fişte (15’li, 10’lu): kutuya girmez; elle listede o fişin göz numarası ve komşu kabloların telleri yazar
        for ad, goz in (("K_SOL", [1, 2, 3, 4, 5]), ("K_SAG", [6, 7, 8, 9, 10]), ("K_ON", [11, 12, 13, 14, 15]), ("K_USB1", [3, 6, 2, 1, 8]), ("K_USB2", [7, 9, 4, 5, 10])):
            self.assertEqual((kart[ad]["yontem"], kart[ad]["esle"], kart[ad]["goz"]), ("el", [0, 1, 2, 3, 4], goz), ad)
        self.assertEqual((self.k["K_MOTOR"]["yontem"], self.k["K_MOTOR"]["baslik"]), ("kutu", "GH 1×8"))
        self.assertEqual(self.k["J_ESCS"]["yontem"], "el")               # öbür ucu ESC’nin kendisi
        for ad in ("X6", "X7", "K_BEYIN"):
            self.assertIn(uret.OZEL[ad], (HERE / "elle-denetim.html").read_text(encoding="utf-8"))

    def test_opsiyon_acilinca_tel_beklenir(self):
        kab, ozet, ops = uret.oku("hepsi")
        k = {x["ad"]: x for x in kab}
        self.assertNotIn(-1, k["X6"]["esle"])
        self.assertIn("K_SES", k)
        self.assertNotEqual(ozet, self.ozet)

    def test_netlist_degisince_tablo_degisir(self):
        def f(x, n):
            a = x["X1"]["a"]["pimler"]
            a[2]["hat"], a[6]["hat"] = a[6]["hat"], a[2]["hat"]          # a ucunda CANH ile CANL yer değiştirdi
        kab, ozet, _ = degis(f)
        self.assertEqual({x["ad"]: x for x in kab}["X1"]["esle"], [0, 1, 6, 3, 4, 5, 2, 7])
        self.assertNotEqual(ozet, self.ozet)

    def test_belirsiz_netlist_hata_verir(self):
        with self.assertRaises(ValueError):
            degis(lambda x, n: x["X1"]["b"]["pimler"][2].update(hat="BASKA"))
        with self.assertRaises(ValueError):
            degis(lambda x, n: x["X3L"].update(aile="gpio40"))            # yöntemi bilinmeyen aile sessizce atlanmaz
        with self.assertRaises(ValueError):
            uret.hat_sinifi("V12_YENI")

    def test_hat_siniflari(self):
        for h, s in {"VBAT_F": "pil", "BAL_B1": "pil", "CHG_P": "pil", "GND": "toprak", "FAN_DRN": "toprak", "CHG_N": "toprak", "V5_X3L": "v5", "V6_R": "v6", "V3_F": "v3",
                     "CANH": "sinyal", "CHG_PRESENT_N": "sinyal", "BOS": "bos"}.items():
            self.assertEqual(uret.hat_sinifi(h), s, h)

    def test_pinler(self):
        p = uret.pinler()
        self.assertEqual(len(set(p)), 16)
        self.assertFalse(set(p) & {0, 3, 45, 46, 19, 20, 35, 36, 37, 38, 48, 43, 44} | {x for x in p if 22 <= x <= 34})

    def test_ayni_duzen(self):
        self.assertEqual(self.k["X1"]["ayni"], ["X2"])
        self.assertIn("YR_P1", self.k["YL_P1"]["ayni"])

    def test_dusum(self):
        g = {x["no"]: x for x in self.k["X1"]["guc"]}
        self.assertEqual(set(g), {1, 2, 5, 6})
        self.assertAlmostEqual(g[1]["mv"], 33.3 * 0.182 + 10 * 2, places=0)


if __name__ == "__main__":
    unittest.main()
