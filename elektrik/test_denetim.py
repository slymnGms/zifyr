#!/usr/bin/env python3
"""Denetimin kendisini sınar: temiz netlist hatasız, kasıtlı bozulmuş her netlist doğru kuralla yakalanır.
Çalıştır:  cd elektrik && python3 -m unittest test_denetim"""
import copy
import json
import unittest

import denetim as dn

CFG = json.loads(dn.PROFIL.read_text(encoding="utf-8"))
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
        """Başlangıç sürümü, bütün opsiyonlar ve her opsiyon tek başına: hata yok (araç profili, pinler.h ve anahtarlarla birlikte)."""
        cevre = dn.cevre()
        self.assertIn("zifyr.json", cevre["opsiyonlar"])
        for ac in (None, "hepsi", *([k] for k in self.n["opsiyon"])):
            with self.subTest(ac):
                self.assertEqual(dn.denetle(self.n, ac=ac, **cevre).hata, [])

    def test_baslangic_surumu(self):
        # açık dört opsiyon: yeri, kablosu ve akımı hazır olan ucuz parçalar (araçta takılı demek değil; o pi/araclar/zifyr.json'da)
        self.assertEqual({k for k, v in self.n["opsiyon"].items() if v}, {"ses", "dusme", "isi", "ir_alici"})
        az, cok = dn.denetle(self.n, ac=[]), dn.denetle(self.n, ac="hepsi")
        fark = {f["ad"] for f in cok.n["fisler"]} - {f["ad"] for f in az.n["fisler"]}
        self.assertEqual(fark, {"X8L", "X8R", "F_E1", "R_E2", "R_E8", "F_LID", "R_LID", "R_TC", "ZL_SRV", "ZR_SRV", "K_SES", "K_SPK", "J_ISIM", "J_ISIE"})          # F_EK / R_EK park sensörlerini de taşır: hep takılı
        x4 = next(f for f in az.n["fisler"] if f["ad"] == "X4L")["b"]["pimler"]
        self.assertEqual([p["no"] for p in x4 if p["hat"] == "BOS"], [1, 3])       # 6 V ve servo pimi ayrılmış, telsiz
        servolar = [f["ad"] for f in az.n["fisler"] if any("STEER" in p["hat"] or "_PWM" in p["hat"] and "ESC" not in p["hat"] for p in f["b"]["pimler"])]
        self.assertEqual(servolar, ["X0", "J_STEER"])                                # tek servo: direksiyon
        F6 = lambda d: next(e for e in d.n["elemanlar"] if e["ad"] == "F6")["A"]       # noqa: E731
        self.assertEqual((F6(az), F6(cok)), (5, 10))
        self.assertFalse([e for e in az.n["elemanlar"] if e["ad"] == "U_6R"])
        self.assertTrue([e for e in dn.surum(self.n, ["hava_freni"])["elemanlar"] if e["ad"] == "U_6R"])
        self.assertLess(az.pil["ev"], cok.pil["ev"])

    def test_pi_seridi(self):
        """Pi şeridi olağan kurulum: üç kablo ve hazır modül gider, tek kablo gelir. Eski kurulum (yapi=[]) da her opsiyonla temiz."""
        y, cevre = self.n["yapilar"]["pi_seridi"], dn.cevre()
        self.assertIs(y["acik"], True)
        eski, yeni = dn.surum(self.n, yapi=[]), dn.surum(self.n, yapi=["pi_seridi"])
        self.assertEqual(dn.surum(self.n), dn.surum(self.n, yapi=["pi_seridi", "kamera_karti", "kablo_sade"]))
        ad = lambda n, k="fisler": {x["ad"] for x in n[k]}      # noqa: E731
        self.assertEqual(ad(eski) - ad(yeni), {"K_PI", "K_USBC", "K_USB"})
        self.assertEqual(ad(yeni) - ad(eski), {"K_BEYIN", "J_PI"})
        self.assertEqual((ad(eski, "elemanlar") ^ ad(yeni, "elemanlar")), {"U_5PI", "U_5SR"})
        for ac in (None, "hepsi", *([k] for k in self.n["opsiyon"])):
            with self.subTest(ac):
                self.assertEqual(dn.denetle(self.n, ac=ac, yapi=[], **cevre).hata, [])
        self.assertLess(dn.denetle(self.n, yapi=["pi_seridi"]).talep("VBAT_PI"), 5 * .5)      # F8 5 A
        with self.assertRaises(ValueError):
            dn.surum(self.n, yapi=["yok"])

    def test_kamera_karti(self):
        """Kamera kartı: iki doğrudan USB kablosu gider, dört kamera ve iki Pi hattı karttan geçer; kameraların akımı Pi'den değil F8'den gelir."""
        KART = ["pi_seridi", "kamera_karti"]                                                 # KiCad'deki kart: sade düzenden önceki kurulum
        seritli, yeni, cevre = dn.surum(self.n, yapi=["pi_seridi"]), dn.surum(self.n, yapi=KART), dn.cevre()
        ad = lambda n, k="fisler": {x["ad"] for x in n[k]}      # noqa: E731
        self.assertEqual(ad(seritli) - ad(yeni), {"U1", "U2"})
        self.assertEqual(ad(yeni) - ad(seritli), {"K_PI", "K_ON", "K_ARKA", "K_SAG", "K_SOL", "K_USB1", "K_USB2"})
        for ac in (None, "hepsi", *([k] for k in self.n["opsiyon"])):
            with self.subTest(ac):
                self.assertEqual(dn.denetle(self.n, ac=ac, yapi=["pi_seridi"], **cevre).hata, [])
                self.assertEqual(dn.denetle(self.n, ac=ac, yapi=KART, **cevre).hata, [])
        d = dn.denetle(self.n, yapi=KART)
        self.assertLess(d.talep("VBAT_PI"), 5 * .6)                                          # F8 5 A: şerit + kameralar
        self.assertLessEqual(max(p["i_max"] for f in d.n["fisler"] if f["ad"] in ("K_USB1", "K_USB2") for p in f["a"]["pimler"]), .01)

    def test_ortak_fis(self):
        """Kamera kartında ön, sağ ve sol kamera tek 15’li fişte, iki Pi hattı tek 10’lu fişte: her göz bir kez dolar, fiş sayısı buna göre düşer."""
        d = dn.denetle(self.n, yapi=["pi_seridi", "kamera_karti"])
        self.assertEqual({k: len(g) for k, g in d.ortak.items()}, {("KAMERA", "J_KAM"): 15, ("KAMERA", "J_PI"): 10})
        self.assertEqual([d.ortak["KAMERA", "J_KAM"][i][0] for i in (1, 5, 6, 10, 11, 15)], ["K_SOL", "K_SOL", "K_SAG", "K_SAG", "K_ON", "K_ON"])
        self.assertEqual(d.kabuk()[0] - d.kabuk()[1], 3)

    def test_ortak_fis_bozuk(self):
        def uc(ad):
            return next(f for f in self.n["yapilar"]["kamera_karti"]["fisler"] if f["ad"] == ad)["a"]
        temiz = copy.deepcopy(self.n)
        for ad, boz in (("K_SAG", lambda o: o.update(goz=[1, 7, 8, 9, 10])),                   # iki tel aynı gözde
                        ("K_SAG", lambda o: o.update(goz=[6, 7, 8, 9])),                       # tel açıkta
                        ("K_ON", lambda o: o.update(goz=[11, 12, 13, 14, 16])),                # olmayan göz
                        ("K_ON", lambda o: o.update(pim=14))):
            with self.subTest(ad):
                self.n = copy.deepcopy(temiz)
                boz(uc(ad)["ortak"])
                self.assertTrue([h for h in dn.denetle(self.n, yapi=["pi_seridi", "kamera_karti"]).hata if h[0] == "E01"])

    def test_pi_seridi_bozuk(self):
        y = self.n["yapilar"]["pi_seridi"]
        y["fisler"][0]["b"]["pimler"][1]["hat"] = "KB_RX"
        y["pi_pin"]["PI_RESET"] = self.n["pi_pin"]["I2S_BCLK"]                                 # ses amfisinin pini
        y["yukler"][0].update(i_max=5.0, i_sur=5.0)
        for p in y["fisler"][1]["a"]["pimler"] + y["fisler"][1]["b"]["pimler"]:
            if p["hat"] == "V5_PI":
                p["i_max"] = 2.5                                                              # USB'ye 1,6 A yerine 2,6 A: pim sınırının %80'ini aşar
        for kod, yer in (("E01", "K_BEYIN"), ("E09", "Pi GPIO 18"), ("E02", "J_PI")):
            self.bekle(kod, yer, yapi=["pi_seridi"])
        y["cikar"].append("K_YOK")
        with self.assertRaises(ValueError):
            dn.surum(self.n, yapi=["pi_seridi"])

    def test_pi_seridi_kartlarla_ayni(self):
        """Netlist'teki pimler şeridin ve ANA KART'ın devresiyle, Pi pinleri yazılımla aynı."""
        import sys
        for k in ("serit", "ana", "../pi"):
            sys.path.insert(0, str(dn.HERE / k))
        import ana_devre
        import beyin_bagi
        import serit_devre
        y = self.n["yapilar"]["pi_seridi"]
        k, j = y["fisler"]
        pim = {p["no"]: p["hat"] for p in k["a"]["pimler"]}
        self.assertEqual(pim, serit_devre.KABLO)
        for m in (ana_devre, serit_devre):
            self.assertEqual({int(a): b for a, b in m.P["K_BEYIN"]["bacak"].items()}, pim, m.__name__)
        self.assertEqual({p["no"] for p in j["a"]["pimler"] if p["hat"] == "GND"}, {int(a) for a, b in serit_devre.P["J_PI"]["bacak"].items() if b == "GND"})
        dolu = {p["no"] for p in j["a"]["pimler"] if p["hat"] != "BOS"}
        self.assertEqual(dolu, {int(a) for a, b in serit_devre.P["J_PI"]["bacak"].items() if b != "NC"})
        B = beyin_bagi
        self.assertEqual(y["pi_pin"], {"PI_TXD": B.PIN_TX, "PI_RXD": B.PIN_RX, "PI_RESET": B.PIN_RESET, "PI_BOOT": B.PIN_BOOT})

    def test_ara_kart_yok(self):
        """HAVA ve KAPUT kartları yok: fanın teli doğrudan X6'ya, X7 doğrudan LED şeridine gider; menteşe sınırı durur."""
        self.assertFalse({"HAVA", "KAPUT"} & set(self.n["kartlar"]))
        self.assertFalse({"H_FAN", "KP_LED"} & {f["ad"] for f in self.n["fisler"]})
        x6, x7 = self.fis("X6"), self.fis("X7")
        self.assertEqual((x6["b"]["kart"], x7["b"]["kart"]), ("FAN", "LED_KAPUT"))
        self.assertEqual({p["no"]: p["hat"] for p in x6["b"]["pimler"] if "opsiyon" not in p}, {1: "VBAT_FAN", 2: "FAN_DRN", 4: "FAN_TACH"})
        self.assertGreaterEqual(x7["kablo"]["bukulme_mm"], 10 * x7["kablo"]["demet_cap_mm"])
        self.assertGreaterEqual(x7["kablo"]["sabit_bukulme_mm"], 5 * x7["kablo"]["demet_cap_mm"])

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
        eski = ["pi_seridi", "kamera_karti"]                                          # park fişlerinin karta tek tek girdiği kurulum
        self.assertFalse([u for y in (None, eski) for u in dn.denetle(self.n, ac="hepsi", yapi=y).uyari if u[0] == "U05"])
        self.fis("F_PL")["etiket"] = self.fis("F_PR")["etiket"]
        self.fis("R_PR").pop("etiket")
        u = next(u for u in dn.denetle(self.n, yapi=eski).uyari if u[0] == "U05")
        self.assertTrue(u[2].endswith("F_PL, F_PR, R_PR"), u)

    def test_sasi_sayimi(self):
        d = dn.denetle(self.n)
        self.assertEqual((d.sasi["ayri"][0], d.sasi["demet"][0]), (14, 12))              # 10 + motor bölge kartının kablosu + iki sıcaklık ucu + acil durdurma (X10)
        self.assertEqual(dn.denetle(self.n, ac=[]).sasi["ayri"][0], 12)

    def test_opsiyon_uyusmazligi(self):
        c = copy.deepcopy(self.n["opsiyon"])
        c["su"] = True                                                               # araçta açık, netlist'te kapalı
        self.bekle("E16", "zifyr.json", opsiyonlar={"zifyr.json": c})
        self.bekle("E16", "moduller.json", opsiyonlar={"moduller.json": c})
        c = {**self.n["opsiyon"], "ses": False}                                      # yeri hazır, araca takılmamış: profilde hata değil, modelde hata
        self.assertFalse([x for x in dn.denetle(self.n, opsiyonlar={"zifyr.json": c}).hata if x[0] == "E16"])
        self.bekle("E16", "moduller.json", opsiyonlar={"moduller.json": c})
        self.bekle("E16", "uydurma", opsiyonlar={"zifyr.json": {**c, "uydurma": True}})
        self.bekle("E16", "zifyr.json", opsiyonlar={"zifyr.json": {k: v for k, v in c.items() if k != "su"}})
        with self.assertRaises(ValueError):
            dn.surum(self.n, ["yok"])

    def test_kablo_sade(self):
        """Sade düzen: Pi'ye USB kablosu yok, sensörler birer 8'li fişte, güvenlik fişleri olduğu gibi. Kolların telleri ana kablonun aynı hatlı gözünden çıkar."""
        eski, yeni = dn.surum(self.n, yapi=["pi_seridi", "kamera_karti"]), dn.surum(self.n)
        ad = lambda n: {x["ad"] for x in n["fisler"]}      # noqa: E731
        self.assertEqual((ad(eski) - ad(yeni), ad(yeni) - ad(eski)), ({"K_USB1", "K_USB2"}, {"K_KAM", "K_ETH", "J_KAMB"}))
        self.assertFalse([f["ad"] for f in yeni["fisler"] if "PI" in (f["a"]["kart"], f["b"]["kart"]) and f["aile"].startswith("usb")])
        e, y = ({f["ad"]: f for f in n["fisler"]} for n in (eski, yeni))
        for k in ("J_STEER", "J_ESC", "J_BAT", "J_BAL", "X10", "F_L1", "R_L4", "F_E5", "K_BEYIN"):      # birleştirilmez
            self.assertEqual(e[k], y[k], k)
            self.assertFalse([f["ad"] for f in yeni["fisler"] if (f["a"].get("ayrilir") or {}).get("fis") == k], k)
        for z in "FR":
            self.assertEqual({p["no"]: p["hat"] for p in y[z + "_EK"]["a"]["pimler"]},
                             {1: f"V5_EK{z}", 2: "GND", 3: f"{z}_EKSDA", 4: f"VPARK_{z}", 5: f"PARK_{z}1", 6: f"PARK_{z}3", 7: f"{z}_EKSCL", 8: f"{z}_EKRX"})
        for ac in (None, "hepsi", *([k] for k in self.n["opsiyon"])):
            with self.subTest(ac):
                self.assertEqual(dn.denetle(self.n, ac=ac, **dn.cevre()).hata, [])
        kol = next(f for f in self.n["yapilar"]["kablo_sade"]["fisler"] if f["ad"] == "R_PR")
        kol["a"]["ayrilir"]["pim"] = [1, 2, 6]                                       # 12 V'luk sensör 5 V gözünde
        self.bekle("E01", "R_PR")

    def test_genisleme_fisi(self):
        """KiCad kartlarındaki düzen (netlist'in tabanı). F_EK / R_EK: uç sırası iki kartta aynı, 5 V kendi PTC'sinden, I2C kartın öbür I2C'sinden ayrı; akım sürekli sınırın (0,35 A) altında."""
        for z in "FR":
            f = self.fis(z + "_EK")
            self.assertEqual({p["no"]: p["hat"] for p in f["a"]["pimler"]}, {1: f"V5_EK{z}", 2: "GND", 3: f"{z}_EKSDA", 4: "GND", 5: "BOS", 6: "BOS", 7: f"{z}_EKSCL", 8: f"{z}_EKRX"})
            self.assertLess(sum(y["i_sur"] for y in self.n["yukler"] if y["ag"] == f"V5_EK{z}"), .35)
            ptc = next(e for e in self.n["elemanlar"] if e["ad"] == f"PTC2_{z}")
            self.assertEqual((ptc["a"], ptc["b"], ptc["A"]), (f"V5_{z}", f"V5_EK{z}", .5))
            yalniz_ir = next(x for x in dn.surum(self.n, ["ir_alici"], yapi=["pi_seridi", "kamera_karti"])["fisler"] if x["ad"] == z + "_EK")
            self.assertEqual([p["no"] for p in yalniz_ir["a"]["pimler"] if p["hat"] == "BOS"], [3, 4, 5, 6, 7])
        self.assertNotIn("F_EK", {f["ad"] for f in dn.surum(self.n, ["ses"], yapi=["pi_seridi", "kamera_karti"])["fisler"]})
        self.assertEqual(self.fis("F_EK")["a"]["pimler"][5]["kartta"], "F_EKTX")
        self.fis("F_EK")["a"]["pimler"][7]["kartta"] = "F_EKRX"                      # hem telli hem telsiz olamaz
        self.bekle("E01", "F_EK", yapi=["pi_seridi", "kamera_karti"])

    def test_isi_modulu(self):
        """Motor ve ESC sıcaklığı motor bölge kartındadır, X6'daki ortak I2C uçları yalnız SHT40 içindir. ESC sıcaklığının iki teli gaz sinyaliyle aynı kabukta; motor fişi farklı boyda."""
        for ac, bos in ((["isi"], [3, 5, 6, 7]), (["sht40"], []), ([], [3, 5, 6, 7])):
            x6 = next(f for f in dn.surum(self.n, ac)["fisler"] if f["ad"] == "X6")
            self.assertEqual([p["no"] for p in x6["a"]["pimler"] if p["hat"] == "BOS"], bos)
        for ac, bos in ((["isi"], []), ([], [4, 5])):
            j = next(f for f in dn.surum(self.n, ac)["fisler"] if f["ad"] == "J_ESCS")
            self.assertEqual([p["no"] for p in j["a"]["pimler"] if p["hat"] == "BOS"], bos)
        ay = self.fis("J_ISIE")["a"]["ayrilir"]
        ay["pim"] = [5, 4]
        self.bekle("E01", "J_ESCS-5")                                                 # sensör teli toprak gözünde
        ay["pim"] = [4, 5]
        self.assertEqual(len({self.fis(f)["pim"] for f in ("K_MOTOR", "J_ESCS", "J_HALL", "J_ISIM")}), 4)      # hiçbiri ötekinin yerine girmez
        self.n["i2c"]["ANA"]["ADS1115 ısı (isi)"] = "0x48"
        self.bekle("E09", "I2C ANA")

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
        self.fis("F_L1")["a"]["kart"] = "ZONE_R"                                 # R_L4 ile aynı 1×5 aynı kartta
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
