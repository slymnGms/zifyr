#!/usr/bin/env python3
"""Denetimin kendisini sınar: temiz netlist hatasız, kasıtlı bozulmuş her netlist doğru kuralla yakalanır.
Çalıştır:  cd elektrik && python3 -m unittest test_denetim"""
import copy
import json
import unittest

import denetim as dn

CFG = json.loads(dn.CONFIG.read_text(encoding="utf-8"))
TEMIZ = dn.yukle()


class Bozuk(unittest.TestCase):
    def setUp(self):
        self.n = copy.deepcopy(TEMIZ)

    def fis(self, ad):
        return next(f for f in self.n["fisler"] if f["ad"] == ad)

    def el(self, ad):
        return next(e for e in self.n["elemanlar"] if e["ad"] == ad)

    def pim(self, ad, no, **k):
        for uc in "ab":
            next(p for p in self.fis(ad)[uc]["pimler"] if p["no"] == no).update(k)

    def bekle(self, kod, yer=None, cfg=None, boy=None, **k):
        h = dn.denetle(self.n, boy, cfg, **k).hata
        self.assertTrue([x for x in h if x[0] == kod and (yer is None or yer in x[1] or yer in x[2])], f"{kod} {yer}: {h}")

    def test_temiz(self):
        """Başlangıç sürümü, bütün opsiyonlar ve her opsiyon tek başına: hata yok (config.json, pinler.h ve anahtarlarla birlikte)."""
        cevre = dn.cevre()
        self.assertIn("config.json", cevre["opsiyonlar"])
        for ac in (None, "hepsi", *([k] for k in self.n["opsiyon"])):
            with self.subTest(ac):
                self.assertEqual(dn.denetle(self.n, ac=ac, **cevre).hata, [])

    def test_baslangic_surumu(self):
        self.assertEqual(set(self.n["opsiyon"].values()), {False})
        az, cok = dn.denetle(self.n), dn.denetle(self.n, ac="hepsi")
        fark = {f["ad"] for f in cok.n["fisler"]} - {f["ad"] for f in az.n["fisler"]}
        self.assertEqual(fark, {"X8L", "X8R", "F_E1", "R_E2", "R_E8", "F_LID", "R_LID0", "R_LID1", "R_TC", "ZL_SRV", "ZR_SRV", "K_SES", "K_SPK"})
        x4 = next(f for f in az.n["fisler"] if f["ad"] == "X4L")["b"]["pimler"]
        self.assertEqual([p["no"] for p in x4 if p["hat"] == "BOS"], [1, 3])       # 6 V ve servo pimi ayrılmış, telsiz
        servolar = [f["ad"] for f in az.n["fisler"] if any("STEER" in p["hat"] or "_PWM" in p["hat"] and "ESC" not in p["hat"] for p in f["b"]["pimler"])]
        self.assertEqual(servolar, ["X0", "J_STEER"])                                # tek servo: direksiyon
        F6 = lambda d: next(e for e in d.n["elemanlar"] if e["ad"] == "F6")["A"]       # noqa: E731
        self.assertEqual((F6(az), F6(cok)), (5, 10))
        self.assertFalse([e for e in az.n["elemanlar"] if e["ad"] == "U_6R"])
        self.assertTrue([e for e in dn.surum(self.n, ["hava_freni"])["elemanlar"] if e["ad"] == "U_6R"])
        self.assertLess(az.pil["ev"], cok.pil["ev"])

    def test_yuzgec_kuyrugu(self):
        """Yüzgeç kartı yok: X4 doğrudan yüzgece gider, LED yükü ondan geçer; modeldeki eski kısa boy hesaba girmez."""
        self.assertFalse({"YUZ_L", "YUZ_R"} & set(self.n["kartlar"]))
        self.assertFalse({"ZL_LED", "ZR_LED"} & {f["ad"] for f in self.n["fisler"]})
        self.assertEqual([self.fis(a)["b"]["kart"] for a in ("X4L", "X4R")], ["YUZGEC_L", "YUZGEC_R"])
        kisa, uzun = dn.denetle(self.n, {"X4L": 3.1}), dn.denetle(self.n, {"X4L": 30})
        self.assertEqual([u[1] for u in kisa.uyari if u[0] == "U06"], ["X4L"])
        self.assertFalse([u for u in uzun.uyari if u[0] == "U06"])
        self.assertLess(kisa.dusum["Yüzgeç LED L, 20 px"][0], uzun.dusum["Yüzgeç LED L, 20 px"][0])
        self.bekle("E04", "Yüzgeç LED L", boy={"X4L": 90})

    def test_etiket(self):
        self.assertFalse([u for u in dn.denetle(self.n, ac="hepsi").uyari if u[0] == "U05"])
        self.fis("F_P2")["etiket"] = self.fis("F_P3")["etiket"]
        self.fis("R_P4").pop("etiket")
        u = next(u for u in dn.denetle(self.n).uyari if u[0] == "U05")
        self.assertTrue(u[2].endswith("F_P2, F_P3, R_P4"), u)

    def test_sasi_sayimi(self):
        d = dn.denetle(self.n)
        self.assertEqual((d.sasi["ayri"][0], d.sasi["demet"][0]), (10, 8))

    def test_opsiyon_uyusmazligi(self):
        c = copy.deepcopy(self.n["opsiyon"])
        c["ses"] = True
        self.bekle("E16", "config.json", opsiyonlar={"config.json": c})
        with self.assertRaises(ValueError):
            dn.surum(self.n, ["yok"])

    def test_ir_alici_yok(self):
        hatlar = {p["hat"] for f in self.n["fisler"] for uc in "ab" for p in f[uc]["pimler"]}
        self.assertEqual({h for h in hatlar if "IR" in h}, {"IR_TX"})

    def test_kart_pini(self):
        self.n["esp_pin"]["KILL"] = 11
        self.bekle("E09", "GPIO 11")
        self.n["esp_pin"]["KILL"] = 13                                              # pinler.h 12 diyor
        self.bekle("E16", "KILL", pinler_h=dn.PINLER.read_text(encoding="utf-8"))

    def test_pim_yer_degisti(self):
        b = self.fis("X1")["b"]["pimler"]
        b[2]["hat"], b[6]["hat"] = b[6]["hat"], b[2]["hat"]                      # CANH ↔ CANL
        self.bekle("E01", "X1")

    def test_yon(self):
        self.fis("X3L")["b"]["pimler"][2]["yon"] = "c"                           # iki uç da LED hattını sürüyor
        self.bekle("E01", "X3L")

    def test_eksik_pim(self):
        self.fis("X5")["b"]["pimler"].pop()
        self.bekle("E01", "X5")

    def test_pim_akimi(self):
        self.pim("X2", 1, i_max=4.5)
        self.bekle("E02", "X2")

    def test_bildirilen_akim_yukten_az(self):
        for no in (1, 2):
            self.pim("X7", no, i_max=0.5)
        self.bekle("E02", "X7")

    def test_yuk_artti(self):
        next(y for y in self.n["yukler"] if y["ag"] == "V5_X7")["i_max"] = 6.0
        self.bekle("E02", "X7")

    def test_kesit(self):
        for no in (1, 6):
            self.pim("X5", no, awg=26)
        self.bekle("E03", "X5")

    def test_dusum_uzun_kablo(self):
        self.bekle("E04", "Kaput", boy={"X7": 60})

    def test_karisan_fis(self):
        self.fis("X9")["b"]["kart"] = "PORT"                                     # X5 ile aynı 1×8 aynı kartta
        self.bekle("E05")

    def test_anahtar_ayni(self):
        self.fis("X3R")["anahtar"] = "A"                                         # sol ve sağ yan modül aynı fiş
        self.bekle("E05", "X3")

    def test_sigortasiz_pil(self):
        self.el("F0")["tur"] = self.el("F1")["tur"] = "sont"
        self.bekle("E06", "X0")

    def test_ana_sigorta_x0_icin_buyuk(self):
        self.el("F1")["tur"] = "sont"                                            # X0 yalnız 60 A'in arkasında kalır
        self.bekle("E10", "X0")

    def test_denge_sigortasi(self):
        self.n["elemanlar"].remove(self.el("F_B1"))
        self.bekle("E06", "BAL_B1")

    def test_can_ortada_sonlandirma(self):
        self.n["can"]["sonlandirma"] = ["ZONE_F", "ANA", "ZONE_R"]
        self.bekle("E07")

    def test_can_tek_uc(self):
        self.n["can"]["sonlandirma"] = ["ZONE_F"]
        self.bekle("E07")

    def test_topraksiz_modul(self):
        for no in (2, 6):
            self.pim("X3L", no, hat="BOS", yon="-")
        self.bekle("E08", "YAN_L")

    def test_bec_bagli(self):
        self.pim("J_ESCS", 2, yon="c")
        self.bekle("E08", "J_ESCS")

    def test_pi_cakisma(self):
        self.n["pi_pin"]["AMP_SD"] = 19
        self.bekle("E09", "GPIO 19")

    def test_i2c_cakisma(self):
        self.n["i2c"]["ANA"]["INA226"] = "0x48"
        self.bekle("E09", "I2C")

    def test_sigorta_kucuk(self):
        self.el("F6").pop("buyur")                                               # servolar açık ama sigorta 5 A'de kalmış
        self.bekle("E10", "F6", ac="hepsi")

    def test_secicilik(self):
        self.el("F6")["A"] = 15
        self.bekle("E10", "seçicilik")

    def test_sigorta_kablodan_buyuk(self):
        self.el("F_X3L")["A"] = 7.5
        self.bekle("E10", "F_X3L")

    def test_dusurucu_tasti(self):
        self.el("U_5M")["A"] = 4
        self.bekle("E11", "U_5M")

    def test_denge_komsulugu(self):
        for uc in "ab":
            p = self.fis("X5")[uc]["pimler"]
            p[1]["hat"], p[4]["hat"] = p[4]["hat"], p[1]["hat"]                  # B− şarj + ’nın yanında: 3 hücre
        self.bekle("E12", "X5")

    def test_port_fisi_komsulugu(self):
        for uc in "ab":
            p = self.fis("PORT_FIS")[uc]["pimler"]
            p[1]["hat"], p[5]["hat"] = p[5]["hat"], p[1]["hat"]                  # şarj − şarj + ’nın yanında: 3 hücre
        self.bekle("E12", "PORT_FIS")

    def test_sont_sarji_gormuyor(self):
        self.el("F3")["a"] = "BAT_F"
        self.bekle("E12", "RS1")

    def test_sarj_kilidi_yok(self):
        self.pim("X5", 8, hat="BOS", yon="-")
        self.bekle("E12", "X5")

    def test_canli_uc_erkek(self):
        self.fis("X0")["canli_uc"] = "GUC:erkek"
        self.bekle("E13", "X0")

    def test_config(self):
        c = copy.deepcopy(CFG)
        c["shunt_ohm"] = 0.002
        self.bekle("E16", "shunt_ohm", cfg=c)
        c = copy.deepcopy(CFG)
        c["can"]["charge"]["current_sign"] = 1
        self.bekle("E16", "current_sign", cfg=c)

    def test_fisler_md_guncel(self):
        t = dn.FISLER.read_text(encoding="utf-8")
        d = dn.denetle(self.n, dn.gercek_boylar(), ac="hepsi")
        self.assertIn(dn.tablo(d), t, "python3 denetim.py --tablo çalıştır")


if __name__ == "__main__":
    unittest.main()
