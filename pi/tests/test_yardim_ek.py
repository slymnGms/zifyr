# -*- coding: utf-8 -*-
"""Kendi ayarlanan direksiyon, otomatik dörtlü, yokuşta kayma uyarısı: gürültülü sahte sensörlerle. Donanım gerekmez.
Çalıştır:  python3 -m unittest tests.test_yardim_ek"""
import json
import math
import os
import random
import tempfile
import unittest

from tests.ortak import ayar, zifyr, surus

bm = zifyr()
import direksiyon_orta                                   # noqa: E402
import dortlu                                            # noqa: E402
import hareket                                           # noqa: E402
from tests import test_hareket                           # noqa: E402

M = math.radians(24)
Pist, PilotIcinde = test_hareket.Pist, test_hareket.PilotIcinde.kur
YENI = {"servis": False, "uygun": True}


class Yol:
    """Direksiyon döngüsü: kol + öğrenilen pay → servo (60 ms gecikme) + kaçıklık → araç."""

    def __init__(self, kacik=0.0, tohum=1, acik=True, ayar_=None, **kw):
        _, self.cfg = ayar()
        a = {**direksiyon_orta.VARSAYILAN, "acik": acik, **(ayar_ or {})}
        self.p = Pist(tohum, **kw)
        self.o = direksiyon_orta.Orta(a, self.cfg, 0.329, M)
        self.kacik, self.sira, self.c = kacik, [0.0] * 6, 0.0
        self.p.git(8)                                    # dururken jiroskop sıfırı oturur

    def git(self, sn, v=3.0, kol=0.0, yatma=0.0, yokus=0.0, **kw):
        kw = {**YENI, **kw}
        p, psi = self.p, self.p.s.psi
        for i in range(round(sn / 0.01)):
            al = lambda q: q(i * 0.01) if callable(q) else q      # noqa: E731
            k = al(kol)
            p.hiz += max(-0.09, min(0.045, al(v) - p.hiz))
            p.now += 0.01
            tv = p.hall(p.hiz + p.teker_ek)
            if i % 2 == 0:
                self.o.adim(0.02, p.h, tv, self.c, k, **kw)
                self.c = k + self.o.uygulanan
                p.h.durum(0.02, tv, k * M, 0.5, False)
            self.sira.append(self.c)
            p.h.ornek(p.now, p.s.imu(p.hiz, (self.sira.pop(0) + self.kacik) * M, 0.01, yatma, yokus))
        return math.degrees(p.s.psi - psi)


class Direksiyon(unittest.TestCase):
    def test_kaciklik_bulunur_iki_yonde(self):
        for kacik in (0.05, -0.05, 0.02):
            for tohum in (1, 2, 3):
                y = Yol(kacik, tohum)
                y.git(120)
                self.assertAlmostEqual(y.o.deger, -kacik, delta=0.008, msg=(kacik, tohum))
                self.assertLess(abs(y.git(5)), 0.35 * abs(5 * 3 * math.tan(kacik * M) / 0.329) * 180 / math.pi)

    def test_surucu_duzeltirken_de_dogru_ogrenir(self):
        y = Yol(0.05)
        y.git(120, kol=lambda t: -0.05 - y.o.uygulanan)      # sürücü düz tutuyor: kalan kaçıklığı kolla kapatır
        self.assertAlmostEqual(y.o.deger, -0.05, delta=0.008)

    def test_yavas_ve_sinirli(self):
        y = Yol(0.15, ayar_={"en_cok": 5.0})
        y.git(5)
        self.assertLess(abs(y.o.deger), 0.021)           # saniyede en çok 0,004
        y.git(120)
        self.assertLessEqual(abs(y.o.deger), direksiyon_orta.TAVAN + 1e-9)
        self.assertTrue(y.o.sinirda)

    def test_ogrenmedigi_durumlar(self):
        def patinaj(y):
            y.p.teker_ek = 3.0
        for ad, kw, once in (("yan eğim", {"yatma": math.radians(6)}, None), ("yokuş", {"yokus": math.radians(10)}, None),
                             ("viraj", {"kol": 0.3}, None), ("slalom", {"kol": lambda t: 0.4 * math.sin(3 * t)}, None),
                             ("yavaş", {"v": 0.6}, None), ("servis", {"servis": True}, None), ("model hızı", {"uygun": False}, None),
                             ("patinaj", {"v": 1.5}, patinaj)):
            y = Yol(0.05)
            y.git(2, **{**kw, "uygun": False})           # koşul oturana kadar öğrenme kapalı
            if once:
                once(y)
            y.git(20, **kw)
            self.assertLess(abs(y.o.deger), 0.004, ad)

    def test_kacik_yokken_yerinde_kalir(self):
        r = random.Random(5)
        for tohum in range(4):
            y = Yol(0.0, tohum)
            for _ in range(40):                          # karışık sürüş: düz, viraj, dur-kalk
                y.git(r.uniform(1, 4), v=r.choice([0, 2, 3, 5]), kol=r.choice([0, 0, 0.05, -0.05, 0.4, -0.4]))
            self.assertLess(abs(y.o.deger), 0.012, tohum)

    def test_kapali_geri_al_ve_yumusak(self):
        self.assertFalse(direksiyon_orta.VARSAYILAN["acik"])
        y = Yol(0.05, acik=False)
        y.git(30)
        self.assertEqual((y.o.deger, y.o.uygulanan), (0.0, 0.0))
        y.o.acik = True
        y.git(90)
        d = y.o.deger
        y.o.sifirla()
        onceki = y.o.uygulanan
        y.git(0.02, v=0)
        self.assertLess(abs(y.o.uygulanan - onceki), 0.0011)
        self.assertTrue(y.o.geri())
        self.assertEqual(y.o.deger, d)
        self.assertFalse(y.o.geri())
        y.o.acik = False
        y.git(3, v=0)
        self.assertEqual(y.o.uygulanan, 0.0)

    def test_bakimdaki_orta_ayari_ustun(self):
        y = Yol(0.05)
        orta = y.cfg["steer_center_us"]
        y.git(60)
        self.assertEqual(y.cfg["steer_center_us"], orta)      # elle ayara dokunmaz
        self.assertNotEqual(y.o.deger, 0)
        y.git(0.02, servis=True)
        self.assertEqual(y.o.uygulanan, 0.0)             # bakımda teker elle ayarın gerçek yerini gösterir
        y.cfg["steer_center_us"] = orta - 20
        y.git(0.02)
        self.assertEqual((y.o.deger, y.o.uygulanan), (0.0, 0.0))

    def test_kayit(self):
        with tempfile.TemporaryDirectory() as k:
            a = {**direksiyon_orta.VARSAYILAN, "dosya": os.path.join(k, "x", "o.json")}
            _, cfg = ayar()
            o = direksiyon_orta.Orta(a, cfg, 0.329, M)
            o.acik, o.deger = True, -0.03
            o.yaz(o.kayit())
            self.assertIsNone(o.kayit())
            o.sifirla()
            self.assertEqual(o.kayit()["deger"], 0)
            b = direksiyon_orta.Orta(a, cfg, 0.329, M)
            b.oku()
            self.assertEqual((b.acik, b.deger), (True, -0.03))
            cfg["steer_center_us"] += 5                  # bu arada elle ayarlandı: eski pay geçersiz
            b = direksiyon_orta.Orta(a, cfg, 0.329, M)
            b.oku()
            self.assertEqual((b.acik, b.deger), (True, 0.0))
            for bozuk in ("{", "[]", json.dumps({"acik": True, "deger": "nan"})):
                with open(a["dosya"], "w") as f:
                    f.write(bozuk)
                b.oku()
                self.assertEqual(b.deger, 0.0)


class Kayma(unittest.TestCase):
    def test_yokusta_geri_kayma_uyarir_gaza_dokunmaz(self):
        p = Pist()
        p.git(3, yokus=math.radians(10))
        p.kol = 0.0
        p.git(3, v=lambda t: -min(0.5, 0.3 * t), yokus=math.radians(10))
        self.assertEqual(p.adlar().count("yokusta_kayma"), 1)
        self.assertEqual(p.h.gaz(0.0, -0.3, True), 0.0)      # tutmak için gaz vermez

    def test_yanlis_uyari_yok(self):
        for kw in ({"yokus": 0.0}, {"yokus": math.radians(10), "gaz": 0.4}):
            gaz = kw.pop("gaz", 0.0)
            p = Pist()
            p.git(3, **kw)
            p.kol = gaz
            p.git(3, v=1.0, **kw)
            p.kol = 0.0
            p.git(1, v=0.8, **kw)                        # gaz bırakıldı, araç süzülüyor
            self.assertNotIn("yokusta_kayma", p.adlar())


class Dortlu(unittest.TestCase):
    kur, git = PilotIcinde, test_hareket.PilotIcinde.git

    def test_devrilme_onayla_soner(self):
        p = self.kur()
        self.git(p, 2, 0.5)
        self.assertEqual(p.yardim.dortlu.neden, {})
        p.yardim.sahte.senaryo("devril")
        self.git(p, 2, 0.5)
        self.assertIn("devrilme", p.yardim.dortlu.neden)
        self.assertIn("devrik", p.yardim.komut({"ne": "dortlu_sondur"}))
        self.git(p, 12, 0.5)                             # düzeldi, gaz hâlâ basılı
        self.assertIn("gazı bırak", p.yardim.komut({"ne": "dortlu_sondur"}))
        self.git(p, 5, 0.0)
        self.assertIn("devrilme", p.yardim.dortlu.neden)     # kendiliğinden sönmez
        self.assertIsNone(p.yardim.komut({"ne": "dortlu_sondur"}))
        self.assertEqual(p.yardim.ozet()["dortlu"], [])

    def test_carpma(self):
        p = self.kur()
        self.git(p, 2, 0.5)
        p.yardim.sahte.senaryo("carp")
        self.git(p, 1, 0.5)
        self.assertIn("carpma", p.yardim.dortlu.neden)

    def surerken_kop(self, p):
        p.command("ws", 0.0, 0, False)
        p.command("ws", 0.5, 0, False)
        self.git(p, 2, 0.5)
        p.release("tarayıcıdan komut gelmiyor")
        self.git(p, 0.1, 0.0)

    def test_kopma(self):
        p = self.kur()
        self.surerken_kop(p)
        self.assertEqual(p.out_t, 0.0)
        self.assertIn("baglanti", p.yardim.dortlu.neden)
        p.command("ws", 0.0, 0, False)
        self.git(p, 5, 0.0)
        self.assertIn("baglanti", p.yardim.dortlu.neden)     # yeniden bağlanmak yetmez, onay gerekir
        self.assertIsNone(p.yardim.komut({"ne": "dortlu_sondur"}))
        self.git(p, 5, 0.0)
        p.release("sürüş ekranı kapandı")                # dururken kapatmak kopma sayılmaz
        self.git(p, 1, 0.0)
        self.assertEqual(p.yardim.dortlu.neden, {})

    def test_kilit_acmak_ve_kapatmak_onaydir(self):
        p = self.kur()
        self.surerken_kop(p)
        p.set_lock(True)
        self.git(p, 0.1, 0.0)
        self.assertIn("baglanti", p.yardim.dortlu.neden)     # STOP dörtlüyü söndürmez
        p.set_lock(False)
        self.git(p, 0.1, 0.0)
        self.assertEqual(p.yardim.dortlu.neden, {})
        self.surerken_kop(p)
        p.power.state = "off"
        self.git(p, 0.1, 0.0)
        self.assertEqual(p.yardim.dortlu.neden, {})

    def test_hareket_algilama_dursa_da_calisir_ve_soner(self):
        p = self.kur()
        p.yardim.h.ornek = None
        self.surerken_kop(p)
        self.assertTrue(p.yardim.bozuk)
        self.assertIn("baglanti", p.yardim.dortlu.neden)
        self.assertIsNone(p.yardim.komut({"ne": "dortlu_sondur"}))

    def test_isik_onceligi(self):
        _, cfg = ayar()
        show = bm.LightShow(cfg)
        yan, son = 100.0 / 1.5 + 0.1, 100.0 / 1.5 + 0.45      # evre 0,15 ve 0,68
        kose = [j for j, (z, s, i, t, u) in enumerate(show.px) if dortlu.kosede(z, i, t, u, bm.V_SPLIT, bm.TAIL_SPLIT)]
        self.assertEqual({(show.px[j][0], show.px[j][1]) for j in kose}, {("v", -1), ("v", 1), ("tail", -1), ("tail", 1)})
        for kw in ({}, {"locked": True}, {"park": True}, {"brake": True}, {"s": 1.0}, {"boost": True, "t": 0.5}, {"battery": "low"}):
            duz, a, b = surus(bm, show, yan, **kw), surus(bm, show, yan, dortlu=True, **kw), surus(bm, show, son, dortlu=True, **kw)
            for j in kose:
                self.assertGreater(a[j][0], 0.5, kw)
                self.assertGreater(a[j][0], a[j][1])     # amber
                self.assertEqual(sum(b[j]), 0.0, kw)
            for j in set(range(len(show.px))) - set(kose):
                self.assertEqual(a[j], duz[j])           # fren, geri vites, kilit ışığı değişmez
        for z in show.user["zones"].values():            # sürücünün renk düzeni dörtlüyü örtmez
            z.update(on=False)
        self.assertGreater(surus(bm, show, yan, dortlu=True)[kose[0]][0], 0.3)

    def test_yanip_sonme_hizi(self):
        n = sum(dortlu.yanik(i / 100) and not dortlu.yanik((i - 1) / 100) for i in range(1, 6001))
        self.assertTrue(60 <= n <= 120, n)               # dakikada


if __name__ == "__main__":
    unittest.main()
