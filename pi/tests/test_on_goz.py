# -*- coding: utf-8 -*-
"""Ön göz (on_goz.py): yolda mı kenarda mı, en çok üç titremeyen çerçeve, uydurulmayan uzaklık, kayıt etiketi, canlı görünce hız tavanı."""
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nesne as N  # noqa: E402
import on_goz as O  # noqa: E402

CFG = {"geometry": {"wheelbase_m": 0.329, "front_m": 0.455, "body_half_m": 0.163, "max_steer_deg": 24}, "modes": [{"limit": 0.3}, {"limit": 0.6}],
       "konfor": {"cizgi": {"on": {"y": 0.16, "z": 0.2, "egim": 6, "fov": 92}}}}


class Temel(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.s = [100.0]
        u = {"F1": {"id": "F1", "g": "front", "r": 0, "st": "clear", "d": None}}
        self.p = types.SimpleNamespace(out_s=0.0, locked=False, sonar=types.SimpleNamespace(units=u), nesne=None)
        self.g = self.kur()

    def kur(self, kamera=None):
        o = N.Ortak({"nesne": {"model": "x"}}, ["yok"])
        o.ekle = lambda k, *a, **b: types.SimpleNamespace(kamera=k, hata=None, close=lambda: None)      # süreç açılmaz
        self.p.nesne = o
        g = O.OnGoz(self.p, CFG, kamera or types.SimpleNamespace(gizli=False), 16 / 9, saat=lambda: self.s[0], dizin=self.d.name)
        self.addCleanup(g.kayit.kapat, 1.0)
        return g

    def gor(self, *kutular, n=1, dt=0.3):
        for _ in range(n):
            self.s[0] += dt
            self.g.gordu(self.s[0], [[*k, None] for k in kutular])
        return self.g.bak()


class Cerceve(Temel):
    ORTA, KENAR = ("kisi", .45, .35, .1, .4), ("arac", .02, .42, .2, .2)

    def test_tek_karelik_yanlis_cizilmez(self):
        self.assertEqual(self.gor(self.ORTA), [])
        self.assertEqual(len(self.gor(self.ORTA)), 1)

    def test_yavas_islemcide_de_cizilir_ve_sonmez(self):
        self.gor(self.ORTA, n=2, dt=2.0)                       # iki kare arası, olağan unutma süresinden uzun
        self.s[0] += 1.9
        self.assertEqual(len(self.g.bak()), 1)
        self.s[0] += 1.5
        self.assertEqual(self.g.bak(), [], "kaybolan nesne ekranda asılı kalmamalı")

    def test_yolda_ve_kenarda(self):
        n = {q["tur"]: q["yol"] for q in self.gor(self.ORTA, self.KENAR, n=3)}
        self.assertEqual(n, {"kisi": True, "arac": False})

    def test_direksiyon_yolu_kaydirir(self):
        sag = ("kisi", .72, .3, .06, .32)
        self.assertFalse(self.gor(sag, n=3)[0]["yol"])
        self.p.out_s = 0.6
        self.assertTrue(self.gor(sag, n=2)[0]["yol"], "sağa kırınca sağdaki yolun üstünde olmalı")
        self.p.out_s = -0.6
        self.assertFalse(self.gor(sag, n=2)[0]["yol"])

    def test_en_cok_uc_once_yoldaki_canli(self):
        n = self.gor(("arac", .0, .4, .1, .1), ("arac", .2, .4, .1, .1), ("arac", .75, .4, .1, .1), ("arac", .9, .4, .08, .1), self.ORTA, n=3)
        self.assertEqual(len(n), 3)
        self.assertEqual((n[0]["tur"], n[0]["yol"]), ("kisi", True))

    def test_titremez(self):
        ilk = self.gor(self.ORTA, n=6)[0]["k"]
        for i in range(8):
            e = .004 * (-1) ** i
            k = self.gor(("kisi", .45 + e, .35 - e, .1, .4))[0]["k"]
            self.assertEqual(k, ilk)
        self.assertNotEqual(self.gor(("kisi", .55, .35, .1, .4), n=3)[0]["k"], ilk)

    def test_hizli_kayan_iz_birakmaz(self):
        """Dönerken kutu iki kare arasında kendi eninden çok kayar: aynı şey sayılır, eski yerinde hayalet kalmaz."""
        for i in range(5):
            n = self.gor(("kisi", .2 + i * .13, .35, .1, .4))
        self.assertEqual([q["no"] for q in n], [1])
        self.assertAlmostEqual(n[0]["k"][0], .72, delta=.02)

    def test_tek_kacan_karede_sonmez_sonra_silinir(self):
        self.gor(self.ORTA, n=3)
        self.assertEqual(len(self.gor(dt=0.4)), 1)
        self.assertEqual(self.gor(n=3, dt=0.5), [])

    def test_tur_oyla_belirlenir(self):
        self.gor(self.ORTA, n=4)
        self.assertEqual(self.gor(("hayvan", *self.ORTA[1:]))[0]["tur"], "kisi")

    def test_uzaklik_yalniz_sensorden(self):
        self.assertIsNone(self.gor(self.ORTA, n=3)[0]["d"])
        m = self.g.yol.yer(.5, .75)[0] - self.g.yol.on
        self.p.sonar.units["F1"].update(st="ok", d=max(0.3, m))
        self.assertEqual(self.gor(self.ORTA)[0]["d"], round(max(0.3, m), 1))
        self.assertIsNone(self.gor(self.KENAR, n=8)[0]["d"], "kenardakine yankı yazılmaz")

    def test_yandaki_topun_yankisi_uzaktaki_kisiye_yazilmaz(self):
        uzak = ("kisi", .43, 0, .09, .441)                     # 3 m ötede; top solda, 0,8 m'de, tanınmıyor
        self.p.sonar.units["F1"].update(st="ok", d=0.8, f=0.408, r=-0.126, a=-35.0)
        self.assertIsNone(self.gor(uzak, n=3)[0]["d"])
        self.p.sonar.units["F2"] = {"id": "F2", "g": "front", "f": 0.43, "r": -0.04, "a": -10.0, "st": "ok", "d": 0.8}
        self.assertIsNone(self.gor(uzak, n=3)[0]["d"], "yankı kutunun ayağından çok yakında")

    def test_yanki_uyusmazsa_yazilmaz(self):
        uzak = ("arac", .47, .40, .06, .06)                    # ufka yakın: metrelerce ileride
        self.gor(uzak, n=2)
        self.p.sonar.units["F1"].update(st="ok", d=0.3)
        self.assertIsNone(self.gor(uzak)[0]["d"])

    def test_yol_duzlemi(self):
        y = self.g.yol
        self.assertAlmostEqual(y.yer(0.5, 0.9)[1], 0.0)
        self.assertLess(y.yer(0.5, 0.9)[0], y.yer(0.5, 0.6)[0])
        self.assertLess(y.yer(0.5, 0.1)[0], 9.0)
        self.assertAlmostEqual(y.yana(1.0, 1.0, 1.0), 0.0, msg="1 m yarıçaplı yayın çeyreği")
        self.assertAlmostEqual(y.yana(1.0, -1.0, -1.0), 0.0)
        self.assertAlmostEqual(y.yana(0.0, 0.5, 1.0), 0.5)


class Gecme(Temel):
    """Engelin yanından geçmeyi (kacis.py) durduran görüş."""
    def test_yolda_ve_kenarda_yuruyen_sayilir(self):
        for tur in O.GECMEZ:
            for k in ((.45, .35, .1, .4), (.02, .42, .06, .2)):
                with self.subTest(tur=tur, k=k):
                    self.g = self.kur()
                    self.gor((tur, *k))
                    self.assertEqual(self.g.gecme(self.s[0]), (True, None), "tek kare yetmez")
                    self.gor((tur, *k))
                    self.assertEqual(self.g.gecme(self.s[0]), (True, tur))

    def test_top_durdurmaz(self):
        self.gor(("top", .45, .5, .1, .1), n=3)
        self.assertEqual(self.g.gecme(self.s[0]), (True, None))

    def test_kacan_karelerde_hatirlar_sonra_unutur(self):
        self.gor(("kisi", .45, .35, .1, .4), n=2)
        self.gor(n=8)
        self.assertEqual(self.g.gecme(self.s[0])[1], "kisi")
        self.gor(n=3)
        self.assertIsNone(self.g.gecme(self.s[0])[1])

    def test_tanima_susarsa_ya_da_kapaliysa_bakmiyor_der(self):
        self.assertEqual(self.g.gecme(self.s[0]), (False, None))
        self.gor(("kisi", .45, .35, .1, .4), n=2)
        self.assertEqual(self.g.gecme(self.s[0] + O.GECMEZ_S + 0.1), (False, None))
        self.g.sec_["tanima"] = False
        self.assertEqual(self.g.gecme(self.s[0]), (False, None))
        self.g.sec_["tanima"] = True
        self.g.kamera.gizli = True
        self.assertEqual(self.g.gecme(self.s[0]), (False, None))


class Istek(Temel):
    def test_gizlilikte_ve_kapaliyken_kare_okunmaz(self):
        self.assertEqual(self.g.istek(), N.MODEL)
        self.g.kamera.gizli = True
        self.assertEqual(self.g.istek(), 0)
        self.g.kamera.gizli = False
        self.g.mesaj({"is": "tanima", "on": False})
        self.assertEqual(self.g.istek(), 0)

    def test_kilitli_ve_bakan_yoksa_calismaz(self):
        self.g.izleyen = lambda: False
        self.assertEqual(self.g.istek(), N.MODEL)              # araç açık: tavan ve kayıt için
        self.p.locked = True
        self.assertEqual(self.g.istek(), 0)

    def test_gizlilik_acilinca_eski_cerceve_kalmaz(self):
        self.gor(Cerceve.ORTA, n=3)
        self.g.kamera.gizli = True
        self.s[0] += 0.2
        self.assertEqual(self.g.ozet()["n"], [])

    def test_model_yoksa_neden_ve_tavan_yok(self):
        self.g.ortak.model, self.g.ortak.neden = False, N.MODEL_YOK
        self.g.mesaj({"is": "tavan", "on": True})
        self.assertEqual(self.g.istek(), 0)
        self.assertEqual(self.g.ozet()["neden"], N.MODEL_YOK)
        self.assertEqual(self.g.sinir(1.0), 1.0)

    def test_ayar_saklanir_ve_bozuk_istek_reddedilir(self):
        self.assertEqual(self.g.sec_, {"tanima": True, "tavan": False})
        for d in ({"is": "tavan"}, {"is": "tavan", "on": 1}, {"is": "yok", "on": True}, {}):
            self.assertTrue(self.g.mesaj(d)["hata"])
        self.assertIsNone(self.g.mesaj({"is": "tavan", "on": True})["hata"])
        self.g.kayit.kapat(2.0)
        self.assertEqual(self.kur().sec_, {"tanima": True, "tavan": True})

    def test_tavani_acmak_tanimayi_da_acar(self):
        self.g.mesaj({"is": "tanima", "on": False})
        self.g.mesaj({"is": "tavan", "on": True})
        self.assertTrue(self.g.sec_["tanima"])


class Kayit(Temel):
    def test_etiket(self):
        self.assertIsNone(self.g.etiket())                     # hiç bakılmadı
        self.gor()
        self.assertEqual(self.g.etiket(), "")
        self.gor(Cerceve.ORTA, Cerceve.KENAR, n=3)
        self.assertEqual(self.g.etiket(), "arac:kenar,kisi:yol")
        self.s[0] += 5
        self.assertIsNone(self.g.etiket())


class Tavan(Temel):
    def setUp(self):
        super().setUp()
        self.g.mesaj({"is": "tavan", "on": True})

    def yurut(self, sn, *kutu, limit=1.0):
        """50 Hz sürüş, 0,3 sn'de bir kare."""
        out, kare = [], self.s[0] + 0.3
        for _ in range(int(sn * 50)):
            self.s[0] += 0.02
            if self.s[0] >= kare:
                kare += 0.3
                self.g.gordu(self.s[0], [[*k, None] for k in kutu])
            out.append(self.g.sinir(limit))
        return out

    def test_iner_bekler_yumusak_acilir(self):
        self.yurut(0.5)
        inis = self.yurut(1.6, Cerceve.ORTA)
        self.assertEqual(inis[-1], 0.3)
        self.assertEqual(self.g.kisan(), O.KISAN)
        self.assertLess(max(abs(a - b) for a, b in zip(inis, inis[1:])), 0.05, "gaz sıçradı")
        self.assertEqual(set(self.yurut(2.4)), {0.3}, "temiz süre dolmadan açıldı")
        acilis = self.yurut(4.0)
        self.assertEqual(acilis[-1], 1.0)
        self.assertEqual(acilis, sorted(acilis))
        self.assertLess(max(b - a for a, b in zip(acilis, acilis[1:])), 0.02)
        self.assertIsNone(self.g.kisan())

    def test_kenardaki_canli_da_indirir_arac_indirmez(self):
        self.assertEqual(self.yurut(2, ("hayvan", .02, .45, .1, .15))[-1], 0.3)
        self.yurut(8)
        self.assertEqual(self.yurut(2, ("arac", .45, .35, .1, .3), ("top", .5, .7, .05, .05))[-1], 1.0)

    def test_hicbir_zaman_artirmaz_ve_eksi_vermez(self):
        for limit in (0.0, 0.1, 0.3, 0.6, 1.0):
            for q in self.yurut(1.5, Cerceve.ORTA, limit=limit):
                self.assertTrue(0.0 <= q <= limit)

    def test_dusuk_kipte_neden_yazmaz(self):
        self.yurut(2, Cerceve.ORTA, limit=0.3)
        self.assertIsNone(self.g.kisan())                       # zaten Hız 1: kısılan bir şey yok

    def test_kapaliyken_etkisiz(self):
        self.g.mesaj({"is": "tavan", "on": False})
        self.assertEqual(set(self.yurut(2, Cerceve.ORTA)), {1.0})

    def test_tanima_susarsa_yavasa_kilitlenmez(self):
        self.yurut(2, Cerceve.ORTA)
        a = []
        for _ in range(int(14 * 50)):                           # kare hiç gelmiyor
            self.s[0] += 0.02
            a.append(self.g.sinir(1.0))
        self.assertEqual(a[int(5 * 50)], 0.3, "kamera susunca hemen açıldı")
        self.assertEqual(a[-1], 1.0)


class Dongu(unittest.TestCase):
    """Gerçek Pilot: tavan ileri gazı indirir, freni ve geriyi değiştirmez."""

    def test_pilot(self):
        kaynak = (Path(__file__).resolve().parents[1] / "zifyr.py").read_text(encoding="utf-8")
        tick = kaynak[kaynak.index("    def apply(self):"):]
        self.assertLess(tick.index("self.on_goz.sinir(limit, now)"), tick.index("out = t * limit if t > 0 else t * rev"))
        self.assertEqual(kaynak.count("self.on_goz.sinir("), 1, "asistan kısılmamış sınırı görmeli")
        self.assertNotIn("rev", kaynak[kaynak.index("limit = min(limit, self.on_goz"):][:60])


if __name__ == "__main__":

    unittest.main()
