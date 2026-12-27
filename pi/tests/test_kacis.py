# -*- coding: utf-8 -*-
"""Engelin yanından geçme (kacis.py): ne zaman çalışır, ne zaman çalışmaz, direksiyonu ne zaman bırakır. Toplu karşılaştırma: simulasyon/kacis_dene.py.
Dünya kacis_dene.py'nin dünyasıdır: gerçek Pilot, kartın süzgeci, gecikme, eğik yüzeyin kaybolması."""
import sys
import types
import unittest
from pathlib import Path

SIM = Path(__file__).resolve().parents[2] / "simulasyon"
if not SIM.is_dir():                                          # açık kopyada masa simülasyonu yok
    raise unittest.SkipTest("simulasyon/ yok")
sys.path.insert(0, str(SIM))
import kacis                                                  # noqa: E402
import kacis_dene as kd                                       # noqa: E402

KUTU = [kd.dortgen(3.1, 0.02, 0.3, 0.3)]
DUVAR = [kd.dortgen(3.1, 0.0, 6.0, 0.1)]
TEMIZ = {"tur": "kutu", "hiz": (0.0, 0.0), "bas": (0.0, 0.0), "gurultu": 0.004, "sahte": 0.0, "kayip": 0.0, "tohum": 1}


class KacisTesti(unittest.TestCase):
    def dunya(self, sekil=KUTU, hiz=0.8, ac=True, **ek):
        self.D, _ = kd.kur(hiz, {**TEMIZ, "sekil": sekil, **ek}, ac)
        self.addCleanup(self.D.kapat)
        D = self.D
        D.p.set_mode(index=2)
        self.gaz = hiz / (D.g["v_full_mps"] * D.cfg["modes"][2]["limit"])
        self.k = D.a.kacis
        for _ in range(125):
            D.adim((0.0, 0.0))
        return D

    def sur(self, sn, s=0.0, gaz=None, dek=None):
        """Dönüş: görülen durumlar. dek(): doğru olunca durur."""
        L = []
        for _ in range(int(sn / 0.02)):
            self.D.adim((self.gaz if gaz is None else gaz, s))
            if not L or L[-1] != self.k.durum:
                L.append(self.k.durum)
            if dek and dek():
                break
        return L

    def kacana_dek(self):
        self.sur(8, dek=lambda: self.k.durum == "gec")
        self.assertEqual(self.k.durum, "gec")

    def test_kutunun_yanindan_gecer_cizgisine_doner(self):
        D = self.dunya()
        L = self.sur(12, dek=lambda: D.x > 5.0)
        self.assertIn("gec", L)
        self.assertIn("don", L)
        self.assertIsNone(D.carpan)
        self.assertGreater(D.x, 5.0)
        self.assertLess(abs(D.y), 0.12)
        self.assertLess(abs(D.yon), 0.15)

    def test_kapaliyken_direksiyona_dokunmaz(self):
        D = self.dunya(ac=False)
        self.assertFalse(self.k.acik)                         # her açılışta kapalı gelir
        self.assertEqual(self.sur(8), ["bekliyor"])
        self.assertLess(abs(D.y), 0.02)
        self.assertLess(D.v, 0.03)                            # asistan durdurur

    def test_duvarda_durur(self):
        D = self.dunya(DUVAR)
        self.sur(9)
        self.assertIsNone(D.carpan)
        self.assertLess(D.v, 0.03)
        self.assertGreater(D.enyakin, 0.15)

    def test_direksiyon_hemen_surucuye_doner(self):
        self.dunya()
        self.kacana_dek()
        self.D.adim((self.gaz, 0.3))
        self.D.adim((self.gaz, 0.3))
        self.assertFalse(self.k.suruyor)
        self.assertEqual(self.k.direksiyon(0.3), 0.3)

    def test_gaz_birakilinca_biter(self):
        self.dunya()
        self.kacana_dek()
        self.sur(0.06, gaz=0.0)
        self.assertFalse(self.k.suruyor)
        self.sur(1.5, gaz=0.0)
        self.assertLess(self.D.v, 0.1)

    def test_stop_her_seyin_onunde(self):
        self.dunya()
        self.kacana_dek()
        self.D.p.set_lock(True)
        self.sur(0.06)
        self.assertFalse(self.k.suruyor)
        self.assertLessEqual(self.D.p.out_t, 0.0)

    def test_gazi_hic_artirmaz(self):
        self.dunya()
        for durum in ("bekliyor", "hizli", "yokla", "gec", "don", "dur"):
            self.k.durum = durum
            for g in (-1.0, -0.4, 0.0, 0.02, 0.1, 0.5, 1.0):
                self.assertLessEqual(self.k.gaz(g, self.D.p), g, (durum, g))

    def test_hizliyken_yalniz_fren(self):
        D = self.dunya(hiz=kacis.EN_HIZLI + 0.4)
        L = self.sur(8, dek=lambda: D.v < 0.02 and D.x > 1)
        self.assertIn("hizli", L)
        self.assertFalse({"gec", "yokla"} & set(L[:L.index("hizli") + 1]))
        self.assertIsNone(D.carpan)

    def test_izin_yokken_kacmaz(self):
        D = self.dunya()
        p, k = D.p, self.k
        for ad, kur, neden in (("assist", False, "Otomatik fren kapalı"), ("kaynak", None, "Aracı sen sürmüyorsun")):
            with self.subTest(ad):
                eski = p.assist, p.source
                if ad == "assist":
                    p.assist = kur
                else:
                    p.source = "isaret"
                self.assertEqual(k.engel(p, 0), neden)
                p.assist, p.source = eski

    def goz(self, tur, bakiyor=True):
        self.D.p.on_goz = types.SimpleNamespace(gecme=lambda now: (bakiyor, tur), etiket=lambda: "", sinir=lambda limit, now: limit, kisan=lambda: None)

    def test_kamera_yuruyen_gorunce_baslamaz(self):
        from on_goz import GECMEZ
        self.assertEqual(set(kacis.GORDU), set(GECMEZ))
        for tur in GECMEZ:
            with self.subTest(tur):
                D = self.dunya()
                self.goz(tur)
                L = self.sur(8)
                self.assertEqual((L[-1], self.k.yazi), ("dur", kacis.GORDU[tur]))
                self.assertFalse({"yokla", "gec"} & set(L))
                self.assertIsNone(D.carpan)
                self.assertLess(D.v, 0.03)
                self.assertGreater(D.enyakin, 0.15)

    def test_dururken_de_direksiyon_surucunun(self):
        self.dunya()
        self.goz("kisi")
        self.sur(8, dek=lambda: self.k.durum == "dur")
        self.assertGreater(self.D.v, 0.3)
        self.D.adim((self.gaz, 0.4))
        self.D.adim((self.gaz, 0.4))
        self.assertEqual(self.k.direksiyon(0.4), 0.4)
        self.assertLess(self.D.p.out_t, 0.0)

    def test_gecerken_kamera_gorunce_durur(self):
        D = self.dunya()
        self.goz(None)
        self.kacana_dek()
        self.goz("kisi")
        self.sur(0.06)
        self.assertEqual((self.k.durum, self.k.yazi), ("dur", "Kişi görüldü, duruyor"))
        self.assertLess(D.p.out_t, 0.0)
        self.sur(2)
        self.assertLess(D.v, 0.03)
        self.assertIsNone(D.carpan)

    def test_kamera_bakmiyorsa_sensorle_gecer_ve_bunu_soyler(self):
        D = self.dunya()
        self.assertFalse(self.k.ozet()["goz"])                # ön göz hiç yok
        self.goz(None, False)
        self.kacana_dek()
        self.assertFalse(self.k.ozet()["goz"])
        self.goz(None)
        self.assertTrue(self.k.ozet()["goz"])
        self.assertIsNone(D.carpan)

    def test_kaygan_karakterde_kacmaz(self):
        D = self.dunya()
        D.p.karakter.secili = "kaygan"
        L = self.sur(8)
        self.assertEqual(L, ["bekliyor"])
        self.assertIsNone(D.carpan)

    def test_dusme_sensoru_yoksa_onay_ister(self):
        D = self.dunya(ac=False)
        y = D.a.mesaj({"is": "engelGec", "acik": True}, kd_kim())
        self.assertFalse(y["tamam"])
        self.assertTrue(y["onay"])
        self.assertFalse(self.k.acik)
        self.assertTrue(D.a.mesaj({"is": "engelGec", "acik": True, "onay": True}, kd_kim())["tamam"])
        self.assertTrue(self.k.acik)

    def test_kit_sensoru_kapatinca_acilmaz(self):
        D = self.dunya(ac=False)
        D.p.sonar.kapali = True
        self.assertFalse(D.a.mesaj({"is": "engelGec", "acik": True, "onay": True}, kd_kim())["tamam"])

    def test_disaridan_kendi_gidiyor_ve_kayit(self):
        from isik_merkez import IsikMerkez
        self.dunya()
        self.assertIsNone(self.k.kayit())
        self.kacana_dek()
        m = IsikMerkez.__new__(IsikMerkez)
        m.p = self.D.p
        self.assertTrue(m.kendi_mi())
        s = self.k.kayit()
        self.assertEqual((s[0], len(s)), ("gec", 8))
        o = self.k.ozet()
        self.assertGreater(len(o["yol"]), 5)
        self.assertGreater(o["bosluk"]["sol" if o["yan"] < 0 else "sag"], 0.4)

    def test_boslugu_genis_yani_secer(self):
        """Sağda ikinci kutu: soldan geçer."""
        D = self.dunya([*KUTU, kd.dortgen(3.1, 0.75, 0.3, 0.3)])
        self.sur(12, dek=lambda: D.x > 3.1)
        self.assertGreater(D.x, 3.0)
        self.assertLess(D.y, -0.2)
        self.assertIsNone(D.carpan)

    def test_rastgele_duzenlerde_kacissizdan_kotu_degil(self):
        """Her türden iki düzen; 240 düzenlik koşu kacis_dene.py'dedir."""
        for no in range(20):
            with self.subTest(no=no, tur=kd.duzen(no)["tur"]):
                r = kd.kos((no, 0.8, True, None, False, False))
                if r["carpma"]:
                    self.assertTrue(kd.kos((no, 0.8, False, None, False, False))["carpma"], r)


class Kopru(unittest.TestCase):
    def test_her_iletinin_saati_var(self):
        """Saati tanımsız ileti köprüyü durdurur, araç bağlantısız kalır."""
        import re
        m = (Path(kd.__file__).parent / "kopru.py").read_text(encoding="utf-8")
        saat = set(re.findall(r'"(\w+)"', re.search(r"self\.saat = dict\.fromkeys\(\((.*?)\)", m)[1]))
        self.assertLessEqual(set(re.findall(r'_vakti\("(\w+)"', m)), saat)


def kd_kim():
    from tests import asistan_ortak as ao
    return ao.KIM


if __name__ == "__main__":
    unittest.main()
