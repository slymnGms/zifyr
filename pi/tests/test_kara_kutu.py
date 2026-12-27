# -*- coding: utf-8 -*-
"""Kara kutu: dosya sağlamlığı, döngü, olay algılama, kota, bellek çıkarma ve sürüş döngüsünün beklememesi. Donanım gerekmez.
Çalıştır:  python3 -m unittest discover -s tests -t ."""
import copy
import os
import shutil
import tempfile
import threading
import time
import types
import unittest
import zipfile
from pathlib import Path

import kara_kutu as kk
import kara_kutu_bag as bag
import olaylar
from tests.ortak import Saat, ayar

JPG = b"\xff\xd8" + b"x" * 2000 + b"\xff\xd9"


class Ortam(unittest.TestCase):
    def setUp(self):
        self.kok = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.kok, ignore_errors=True)
        self.saat = Saat(1000.0)

    def kutu(self, usb=False, **ek):
        c = copy.deepcopy(kk.VARSAYILAN)
        c.update(ek)
        c["sd"]["bos_birak_mb"] = c["usb"]["bos_birak_mb"] = 0
        if usb:
            (self.kok / "usb").mkdir(exist_ok=True)
        k = kk.KaraKutu(c, kk.Depo("sd", self.kok / "sd", 512, 0), kk.UsbDepo(c["usb"], klasor=self.kok / "usb"), saat=self.saat, thread=False)
        k.adim()
        return k

    def sur(self, k, sn, v=2.0, kare=True, yaz=True, **ek):
        for i in range(int(sn * 20)):
            self.saat.t += 0.05
            k.ornek(self.saat.t, {"v": v, "g": 0.2, "kod": [], **ek})
            if kare and i % 4 == 0:
                k.goruntu("on", self.saat.t, JPG)
            if yaz and i % 5 == 0:
                k.adim()

    def zkk(self, yer="sd"):
        return sorted((self.kok / ("usb/zifyr-kayit" if yer == "usb" else "sd")).glob("*.zkk"))


class Kayit(Ortam):
    def test_olay_yoksa_sd_yazilmaz(self):
        k = self.kutu()
        self.sur(k, 60)
        self.assertEqual(list((self.kok / "sd").iterdir()), [])
        self.assertLess(len(k.olcum), 46 * 20)                         # tampon sınırlı

    def test_once_ve_sonra(self):
        k = self.kutu()
        self.sur(k, 40)
        k.olay("carpma", self.saat.t, "3,1 g")
        self.sur(k, 20)
        (y,) = self.zkk()
        v = bag.veri_oku(y)
        self.assertAlmostEqual(v["t"][0], -20, delta=0.2)
        self.assertAlmostEqual(v["t"][-1], 15, delta=0.2)
        self.assertAlmostEqual(len(v["t"]), 700, delta=5)
        self.assertAlmostEqual(len(v["kare"]), 175, delta=5)
        self.assertEqual(bag.kare_oku(y, v["kare"][10][2]), JPG)
        self.assertEqual(kk.ozet_oku(y)[1]["kayip"], 0)
        self.assertFalse(kk.ozet_oku(y)[2])

    def test_art_arda_olaylar_tek_kayit(self):
        k = self.kutu()
        self.sur(k, 5)
        k.olay("kod", self.saat.t, "x", "C-061")
        self.sur(k, 10)
        k.olay("elle", self.saat.t)
        self.sur(k, 20)
        (l,) = k.sd.liste()
        self.assertEqual((l["olay"], l["kodlar"], l["yildiz"]), (2, ["C-061"], True))
        self.assertAlmostEqual(l["sure"], 30, delta=0.5)

    def test_surekli_olay_sinirli(self):
        k = self.kutu(en_uzun_s=30)
        for _ in range(12):
            k.olay("kod", self.saat.t, None, "C-061")
            self.sur(k, 5)
        self.assertLessEqual(max(x["sure"] for x in k.sd.liste()), 50.5)


class GucKesilmesi(Ortam):
    def test_her_noktada_kesilen_dosya_okunur(self):
        k = self.kutu()
        self.sur(k, 3)
        k.olay("carpma", self.saat.t)
        self.sur(k, 17)
        ham = self.zkk()[0].read_bytes()
        y = self.kok / "kesik.zkk"
        onceki = 0
        for i in range(1, 40):
            y.write_bytes(ham[:len(ham) * i // 40])
            _b, z, yarim = kk.ozet_oku(y)
            self.assertTrue(yarim)
            self.assertGreaterEqual(z["n"], onceki)
            onceki = z["n"]
        self.assertGreater(onceki, 300)

    def test_bozuk_bayt_oncesi_okunur(self):
        k = self.kutu()
        self.sur(k, 3, kare=False)
        k.olay("carpma", self.saat.t)
        self.sur(k, 17, kare=False)
        ham = bytearray(self.zkk()[0].read_bytes())
        ham[len(ham) // 2] ^= 0xFF
        y = self.kok / "bozuk.zkk"
        y.write_bytes(ham[:-30])
        self.assertGreater(kk.ozet_oku(y)[1]["n"], 100)

    def test_yarim_kayit_acilista_kurtarilir(self):
        k = self.kutu()
        self.sur(k, 5)
        k.olay("carpma", self.saat.t)
        self.sur(k, 4)                                                  # kapat() çağrılmadı: güç gitti
        k.acik["d"].f.flush()
        (yaz,) = (self.kok / "sd").glob("*.yaz")
        with open(yaz, "ab") as f:
            f.write(b"ZKO\x10\x00")                                    # yarım çerçeve
        k2 = self.kutu()
        (l,) = k2.sd.liste()
        self.assertTrue(l["yarim"])
        self.assertGreater(l["sure"], 8)

    def test_usb_dongusu_beklenmedik_kapanma(self):
        k = self.kutu(usb=True)
        self.sur(k, 95)
        self.assertLessEqual(len(list((self.kok / "usb/zifyr-kayit/dongu").iterdir())), kk.KaraKutu.PARCA_ADET)
        self.assertEqual(list((self.kok / "sd").iterdir()), [])
        k.dongu["d"].f.flush()
        k2 = self.kutu(usb=True)
        (l,) = k2.usb.liste()
        self.assertEqual((l["tur"], l["yarim"]), ("guc", False))
        self.assertGreater(l["sure"], 25)
        self.assertFalse((self.kok / "usb/zifyr-kayit/dongu").exists())

    def test_duzgun_kapanis_kayit_uretmez(self):
        k = self.kutu(usb=True)
        self.sur(k, 20)
        k.kapat()
        self.assertEqual(self.kutu(usb=True).usb.liste(), [])

    def test_durunca_dongu_silinir(self):
        k = self.kutu(usb=True)
        self.sur(k, 10)
        for _ in range(130):
            self.saat.t += 0.25
            k.ornek(self.saat.t, {"v": 0.0, "g": 0.0})
            k.adim()
        self.assertFalse((self.kok / "usb/zifyr-kayit/dongu").exists())


class Bellek(Ortam):
    def test_usb_once_sonra_sd(self):
        k = self.kutu(usb=True)
        self.sur(k, 5)
        self.assertEqual(k.durum()["yer"], "usb")
        k.olay("carpma", self.saat.t)
        self.sur(k, 16)
        self.assertEqual((len(self.zkk("usb")), len(self.zkk())), (1, 0))

    def test_kayit_sirasinda_cekilen_bellek_sd_ye_gecer(self):
        k = self.kutu(usb=True)
        self.sur(k, 25)
        k.olay("carpma", self.saat.t)
        self.sur(k, 5)
        shutil.rmtree(self.kok / "usb")
        self.sur(k, 15)
        (l,) = k.sd.liste()
        self.assertAlmostEqual(l["sure"], 35, delta=0.5)                # öncesi dahil baştan yazıldı
        self.assertEqual((k.durum()["yer"], k.durum()["usb"]), ("sd", "yok"))

    def test_guvenle_cikar(self):
        k = self.kutu(usb=True)
        self.sur(k, 5)
        k.olay("carpma", self.saat.t)
        self.sur(k, 3)
        s = {"ev": threading.Event()}
        k.emir.append(("cikar", s))
        k.adim()
        self.assertTrue(s["sonuc"])
        self.assertEqual(k.durum()["usb"], "cikarildi")
        self.assertEqual(len(self.zkk("usb")), 1)                       # açık kayıt tamamlandı
        once = sorted(p.name for p in (self.kok / "usb").rglob("*"))
        k.olay("carpma", self.saat.t)
        self.sur(k, 40)
        self.assertEqual(sorted(p.name for p in (self.kok / "usb").rglob("*")), once)      # çıkarılan belleğe dokunulmaz
        self.assertEqual(len(self.zkk()), 1)
        shutil.rmtree(self.kok / "usb")                                 # çekildi, yeniden takıldı
        self.sur(k, 2)
        (self.kok / "usb").mkdir()
        self.sur(k, 2)
        self.assertEqual(k.durum()["usb"], "hazir")

    def test_iki_depo_da_yazilamazsa_surer(self):
        k = self.kutu()
        shutil.rmtree(self.kok / "sd")
        (self.kok / "sd").write_text("klasör değil")
        k.olay("carpma", self.saat.t)
        self.sur(k, 3)
        self.assertEqual(k.durum()["sorun"], "yazilamadi")
        self.assertIsNone(k.acik)

    def test_takilan_bellek_surusu_bekletmez(self):
        """Yazıcı diskte asılı kalsa da ornek() ve olay() hemen döner, bellek kullanımı sınırlı kalır."""
        k = self.kutu()
        dur, girdi = threading.Event(), threading.Event()
        self.addCleanup(dur.set)
        asil = kk.Dosya.indir

        def asili(d, zorla=False):
            girdi.set()
            dur.wait(20)
            asil(d, zorla)
        kk.Dosya.indir = asili
        self.addCleanup(setattr, kk.Dosya, "indir", asil)
        k.olay("carpma", self.saat.t)
        t = threading.Thread(target=k.adim, daemon=True)
        t.start()
        self.assertTrue(girdi.wait(5))
        sure = []
        for i in range(4000):                                           # 200 sn'lik sürüş
            self.saat.t += 0.05
            t0 = time.perf_counter()
            k.ornek(self.saat.t, {"v": 1.0})
            k.goruntu("on", self.saat.t, JPG)
            if i % 100 == 0:
                k.olay("kod", self.saat.t, None, "C-061")
            k.durum()
            sure.append(time.perf_counter() - t0)
        self.assertTrue(t.is_alive())
        sure.sort()
        self.assertLess(sure[-1], 1.0)                                  # asılı yazıcıyı bekleyen çağrı 20 sn sürerdi
        self.assertLess(sure[-3], 0.05)                                 # olay() 40, ötekiler 4000 kez çağrılır: bekleten çağrı üçten çok görünür; dolu makinenin bir iki takılması sayılmaz
        self.assertEqual(k.durum()["sorun"], "takildi")
        self.assertLess(len(k.olcum), 1000)
        dur.set()
        t.join(5)
        k.adim()                                                        # bellek döndü: eksik süre sayılır, dosya sağlam
        self.assertGreater((k.acik["d"].ozet if k.acik else kk.ozet_oku(self.zkk()[0])[1])["kayip"], 1000)

    def test_tampon_mb_siniri(self):
        k = self.kutu(tampon_mb=0.05)
        self.sur(k, 30, yaz=False)
        self.assertLessEqual(k.kare_boy, 50_000)


class Kota(Ortam):
    def dosya(self, no, tur, boy=1000):
        (self.kok / "sd").mkdir(exist_ok=True)
        (self.kok / "sd" / f"{no:06d}-{tur}.zkk").write_bytes(b"0" * boy)

    def kalan(self):
        return [y.name[:6] + y.name[6:-4] for y in self.zkk()]

    def test_silme_sirasi(self):
        for no, tur in ((1, "carpma"), (2, "kod"), (3, "acil"), (4, "kod"), (5, "devrilme")):
            self.dosya(no, tur)
        d = kk.Depo("sd", self.kok / "sd", 0.005, 0)
        d.yildizla(2, True)
        for beklenen in (["000001-carpma", "000002-kod", "000004-kod", "000005-devrilme"], ["000001-carpma", "000002-kod", "000005-devrilme"],
                         ["000002-kod", "000005-devrilme"], ["000002-kod"]):
            self.assertTrue(d.yer_ac(1000 * (5 - len(beklenen))))
            self.assertEqual(self.kalan(), beklenen)
        self.assertFalse(d.yer_ac(4500))                                # yalnız yıldızlı kaldı
        self.assertEqual(self.kalan(), ["000002-kod"])

    def test_yetmeyecekse_hic_silmez(self):
        self.dosya(1, "kod")
        self.dosya(2, "kod", 4000)
        d = kk.Depo("sd", self.kok / "sd", 0.005, 0)
        d.yildizla(2, True)
        self.assertFalse(d.yer_ac(3000))
        self.assertEqual(len(self.kalan()), 2)

    def test_dolu_depo_bildirilir(self):
        k = self.kutu()
        k.sd.kota = 1000
        k.olay("carpma", self.saat.t)
        self.sur(k, 1)
        self.assertEqual((k.durum()["sorun"], k.acik), ("dolu", None))

    def test_sil_geri_al_bosalt(self):
        k = self.kutu()
        k.olay("carpma", self.saat.t)
        self.sur(k, 16)

        def emir(ad, **kw):
            s = {"ev": threading.Event(), "yer": "sd", "no": 1, **kw}
            k.emir.append((ad, s))
            k.adim()
            return s["sonuc"]
        self.assertTrue(emir("sil"))
        self.assertEqual(k.sd.liste(), [])
        self.assertTrue(emir("geri"))
        self.assertEqual(len(k.sd.liste()), 1)
        self.assertTrue(emir("yildiz", acik=True))
        self.assertTrue(k.sd.liste()[0]["yildiz"])
        emir("sil")
        self.saat.t += 31
        k.adim()
        self.assertEqual(list((self.kok / "sd").iterdir()), [])
        self.assertFalse(emir("geri"))


class Algilama(unittest.TestCase):
    def setUp(self):
        self.a = bag.OlayAlgila(kk.VARSAYILAN["olay"], 0.0)
        self.t = 10.0

    def ver(self, sn=0.05, onem=None, **d):
        out = []
        for _ in range(max(1, round(sn / 0.05))):
            self.t += 0.05
            out += self.a.adim(self.t, {"v": 2.0, "kay": "wheel", "gt": 0.3, "pitch": 1, "roll": 2, "kod": [], **d}, onem or {})
        return [(x[0], x[2]) for x in out]

    def test_carpma(self):
        self.assertEqual(self.ver(1), [])
        self.assertEqual(self.ver(0.3, gt=3.0), [("carpma", None)])
        self.assertEqual(self.ver(1), [])

    def test_ani_durma_ve_sert_fren(self):
        self.ver(1, v=4.0, gt=None)
        self.assertEqual(self.ver(0.4, v=0.0, gt=None), [("carpma", None)])      # ivmeölçer yok: teker tek başına yeter
        self.assertEqual(self.ver(3, v=0.0, gt=None), [])
        self.ver(1, v=4.0)
        self.assertEqual(self.ver(0.05, v=1.0, gt=1.9) + self.ver(0.4, v=0.3), [("carpma", None)])      # yumuşak çarpma: 2,5 g'ye varmıyor
        self.ver(3, v=0.0)
        a = [x for i in range(40) for x in self.ver(v=max(0.0, 4.0 - 9.0 * 0.05 * i))]      # ESC tam freni 9 m/sn²
        self.assertEqual(a, [])

    def test_teker_hizi_sicrayinca_carpma_sayilmaz(self):
        """26 Aralık 2026 kayıtlarından: gaz sabit, gövde 0,1–0,4 g, hız bir ölçümlüğüne düşüp geri geliyor. 19 kaydın 18'i böyleydi."""
        for iz in ((3.26, 3.27, 0.29, 3.28, 0.69, 3.28, 3.28), (3.24, 3.24, 3.24, 3.24, 0.99, 3.24, 3.23), (4.18, 4.08, 3.97, 3.86, 1.46, 1.46, 3.63),
                   (2.25, 3.27, 3.27, 3.27, 1.05, 3.28, 3.28)):
            for g in (0.3, None):
                self.ver(1, v=iz[0], gt=g)
                self.assertEqual([x for v in iz + iz[-1:] * 8 for x in self.ver(v=v, gt=g)], [], iz)

    def test_frende_kilitlenen_teker_carpma_degil(self):
        """Tam frende lastik kilitlenir: teker 0,1 sn'de durur, gövde ≈ 1 g ile kaymayı sürdürür."""
        self.ver(1, v=4.0)
        self.assertEqual(self.ver(1, v=0.0, gt=1.05), [])
        self.assertEqual(self.ver(0.05, v=0.0, gt=3.2), [("carpma", None)])      # kayarken duvara vurursa yine yakalanır

    def test_modelden_gelen_hiz_carpma_saymaz(self):
        self.ver(1, v=4.0, kay="model")
        self.assertEqual(self.ver(0.3, v=0.0, kay="model"), [])

    def test_devrilme(self):
        self.assertEqual(self.ver(0.3, roll=80), [])                    # kısa sıçrama
        self.ver(0.2)
        self.assertEqual(self.ver(3, roll=-170), [("devrilme", None)])
        self.ver(1)
        self.assertEqual(self.ver(1, pitch=70), [("devrilme", None)])

    def test_acil(self):
        self.assertEqual(self.ver(1, acil=True), [("acil", None)])
        self.ver(1)
        self.assertEqual(self.ver(1, kl=True), [("acil", None)])
        self.ver(1, v=0.0)
        self.assertEqual(self.ver(1, v=0.0, kl=True), [])               # dururken STOP olağandır

    def test_kod(self):
        o = {"C-061": "U", "P-071": "B"}
        self.ver(1, o)
        self.assertEqual(self.ver(1, o, kod=["C-061", "P-071"]), [("kod", "C-061")])
        self.assertEqual([self.ver(1, o) + self.ver(1, o, kod=["C-061"]) for _ in range(5)], [[]] * 5)      # yanıp sönen kod
        self.ver(61, o)
        self.assertEqual(self.ver(1, o, kod=["C-061"]), [("kod", "C-061")])

    def test_acilistaki_kodlar_taban(self):
        self.a = bag.OlayAlgila(kk.VARSAYILAN["olay"], self.t)
        self.assertEqual(self.ver(8, {}, kod=["U-031"]), [])

    def yol(self, ad, evre="an", siddet=0.6, t=None, **ek):
        e = self.a.yoldan({"ad": ad, "evre": evre, "siddet": siddet, "t": self.t if t is None else t, "ek": ek})
        return e and e[:2]

    def test_yoldan_carpma_iki_kez_sayilmaz(self):
        self.assertEqual(self.yol("carpma", yon="on", hiz_degisimi_mps=1.8), ("carpma", "Önden, hız değişimi 1,8 m/sn"))
        self.assertEqual(self.ver(0.3, gt=3.0), [])                     # önce yol, sonra kendi algılaması
        self.ver(3)
        self.assertEqual(self.ver(0.1, gt=3.0), [("carpma", None)])
        self.assertIsNone(self.yol("carpma", t=self.t - 0.08))          # önce kendi algılaması, sonra yol
        self.ver(3)
        self.assertEqual(self.yol("carpma"), ("carpma", None))

    def test_yoldan_devrilme_iki_kez_sayilmaz(self):
        self.assertEqual(self.yol("devrilme", "basladi", 0.5), ("devrilme", "90° yattı"))
        self.assertEqual(self.ver(2, roll=90), [])
        self.assertIsNone(self.yol("devrilme", "bitti", 0.1))
        self.ver(1)
        self.assertEqual(self.ver(1, roll=90), [("devrilme", None)])    # yol susarsa kendi algılaması sürer
        self.assertIsNone(self.yol("devrilme", "basladi", 0.5))
        self.ver(1)                                                     # "bitti" hiç gelmedi
        self.assertEqual(self.ver(1, roll=90), [("devrilme", None)])

    def test_yoldaki_obur_olaylar_kayit_acmaz(self):
        for ad in olaylar.ADLAR:
            if ad not in ("carpma", "devrilme"):
                self.assertIsNone(self.yol(ad, "basladi"), ad)


class Arac(Ortam):
    """Gerçek Pilot ile uçtan uca, benzetim sürücüsü."""

    def test_pilot(self):
        bm, cfg = ayar(False)
        cfg["power"]["show"] = False
        cfg["kayit"] = {"once_s": 1, "sonra_s": 1}
        hw = bm.Hardware(cfg, True)
        p = bm.Pilot(cfg, hw.drive, hw.lights, hw.sonar, hw.battery, bm.Turbine(cfg, False), hw.esp)
        self.addCleanup(hw.close)
        p.kayit = b = bag.kur(cfg, True, kok=self.kok)
        self.addCleanup(b.kutu.kapat)
        p.on_goz = types.SimpleNamespace(etiket=lambda: "kisi:yol,top:kenar", sinir=lambda limit, now: limit, kisan=lambda: None)
        son = time.monotonic() + 1.2
        while time.monotonic() < son:
            now = time.monotonic()
            p.tick(0.02)
            p.battery.update(now)
            p.pil.adim(now, p.battery)
            b.adim(now, p)
            time.sleep(0.02)
        b.sakla()
        son = time.monotonic() + 1.5
        while time.monotonic() < son:
            b.adim(time.monotonic(), p)
            time.sleep(0.02)
        b.kutu.kapat()
        (l,) = b.kutu.sd.liste()
        self.assertEqual((l["tur"], l["yildiz"], l["yarim"]), ("elle", True, False))
        self.assertEqual(l["gor"], ["kisi", "top"])
        v = bag.veri_oku(self.zkk()[0])
        self.assertEqual(set(v["s"]["gor"]), {"kisi:yol,top:kenar"})
        for k in ("v", "g", "fr", "d", "u", "e", "i", "pitch", "roll", "ax", "lat"):
            self.assertIn(k, v["s"], k)
        with zipfile.ZipFile(bag.zip_yap(self.zkk()[0])) as z:
            self.assertEqual(sorted(z.namelist()), ["olaylar.txt", "olcum.csv"])
            satir = z.read("olcum.csv").decode("utf-8-sig").splitlines()
            self.assertEqual(len(satir), len(v["t"]) + 1)
            self.assertEqual(dict(zip(satir[0].split(";"), satir[1].split(";")))["gorulen"], "kisi:yol,top:kenar")
            self.assertEqual({s.count(";") for s in satir}, {satir[0].count(";")})
        self.assertIn("kademe", p.telemetry()["battery"])
        self.assertIsNone(p.telemetry()["kayit"]["sorun"])

    def test_olay_yolundan_kayit(self):
        bm, cfg = ayar(False)
        cfg["power"]["show"] = False
        cfg["kayit"] = {"once_s": 1, "sonra_s": 0.5}
        hw = bm.Hardware(cfg, True)
        p = bm.Pilot(cfg, hw.drive, hw.lights, hw.sonar, hw.battery, bm.Turbine(cfg, False), hw.esp)
        self.addCleanup(hw.close)
        y = olaylar.OlayYolu()
        b = bag.kur(cfg, True, kok=self.kok, olaylar=y)
        self.addCleanup(b.kutu.kapat)
        for i in range(60):
            if i == 25:
                y.yayinla("patinaj", 0.4, evre="basladi")
                y.yayinla("carpma", 0.6, yon="sol", hiz_degisimi_mps=1.8)
            b.adim(time.monotonic(), p)
            time.sleep(0.02)
        b.kutu.kapat()
        (yol,) = self.zkk()
        self.assertEqual([(o["tur"], o.get("metin")) for o in bag.veri_oku(yol)["olaylar"]], [("carpma", "Soldan, hız değişimi 1,8 m/sn")])


if __name__ == "__main__":
    unittest.main()
