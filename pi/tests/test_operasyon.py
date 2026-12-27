# -*- coding: utf-8 -*-
"""Operasyon, mürettebat ve sonar görüşü (../operasyon.md): kip mantığı gerçek Pilot ve ayrı fizikle.
Çalıştır:  python3 -m unittest tests.test_operasyon"""
import math
import random
import tempfile
import types
import unittest

from tests.gerial_ortak import Dunya, bm
import murettebat
import operasyon
import ozellik
import sonar_gorus
import yetki as yt


class Taban(unittest.TestCase):
    def kur(self, **kw):
        d = Dunya(**kw)
        self.addCleanup(d.kapat)
        d.p.oz = ozellik.ozellikler(d.cfg)
        return d

    def hazir(self, d, mod=2):
        d.sur(8)
        d.p.set_mode(index=mod)
        self.assertFalse(d.p.engel, d.p.engel)


class Sonar(Taban):
    def ac(self, **kw):
        d = self.kur(**kw)
        g = d.p.sonar_gorus = sonar_gorus.SonarGorus(d.p, d.cfg, saat=d.k.saat)
        self.hazir(d)
        self.assertIsNone(g.ac())
        return d, g

    def test_hiz_1_tavani_ve_turbo(self):
        d, g = self.ac()
        en = 0.0
        for _ in range(200):
            d.adim((1.0, 0.0))
            d.p.command("ws", 1.0, 0.0, True)                # turbo basılı
            en = max(en, d.p.out_t)
        self.assertGreater(en, 0.05)
        self.assertLessEqual(en, d.cfg["modes"][0]["limit"] + 1e-6)

    def test_asistan_kapatilamaz(self):
        d, g = self.ac()
        d.p.toggle("assist")
        self.assertTrue(d.p.assist and g.acik)
        g.kapat()
        d.p.toggle("assist")
        self.assertFalse(d.p.assist)
        self.assertIn("asistan", g.engel(d.k.saat()))

    def _sus(self, ne):
        d, g = self.ac()
        for _ in range(150):
            d.sur(0.02, (1.0, 0.0))
        self.assertGreater(d.v, 0.5)
        ne(d)
        v0, x0, t = d.v, d.yer[0], 0.0
        while d.v > 0.05 and t < 5:                          # sürücü gazı bırakmıyor
            d.sur(0.02, (1.0, 0.0))
            t += 0.02
        self.assertFalse(g.acik)
        self.assertLess(d.v, 0.06)
        for _ in range(100):
            d.sur(0.02, (1.0, 0.0))
        self.assertLess(abs(d.v), 0.06)                      # basılı gazla yeniden kalkmaz
        self.assertFalse(d.p.telemetry()["throttle"] > 0)
        return d, g, d.yer[0] - x0, v0

    def test_sensor_susunca_durur(self):
        def arizala(d):
            next(iter(d.k.zones.values())).park[0] = "fault"
        d, g, yol, v0 = self._sus(arizala)
        self.assertIn("Park sensörü ölçmüyor", g.neden)
        self.assertLess(yol, 0.6)                            # 1,2 m/sn’den: frensiz ≈ 1 m sürerdi
        d.p.command("ws", 0.0, 0.0, False)                   # gaz bırakılınca yeniden sürülebilir
        d.sur(0.1)
        self.assertFalse(d.p.birak)

    def test_teker_susunca_durur(self):
        _, g, _, _ = self._sus(lambda d: setattr(d.esp, "teker", False))
        self.assertIn("Tekerlek", g.neden)

    def test_hata_sensor_susmasi_sayilir(self):
        d, g, _, _ = self._sus(lambda d: setattr(d.p.sonar_gorus.olcer, "adim", lambda *a: 1 / 0))
        self.assertIn("hata", g.neden)

    def test_acilma_kosullari(self):
        d, g = self.ac()
        g.kapat("x")
        d.p.command("ws", 0.0, 0.0, False)
        d.sur(0.2)
        self.assertIsNone(g.engel(d.k.saat()))
        d.p.sonar.kit_ayarla(("rear",))
        self.assertEqual(g.engel(d.k.saat()), sonar_gorus.KIT_KAPATIR)
        d.p.sonar.kit_ayarla(())
        d.sur(0.5)
        for _ in range(60):
            d.sur(0.02, (1.0, 0.0))
        self.assertEqual(g.engel(d.k.saat()), "Önce aracı durdur")
        self.assertIsNotNone(g.mesaj({"is": "ac"})["hata"])
        self.assertFalse(g.acik)
        self.assertIsNotNone(g.mesaj({"is": "uydurma"})["hata"])

    def test_nokta_haritasi_aracla_kayar(self):
        d, g = self.ac(duvarlar=[(2.2, -3.0, 2.2, 3.0)])
        d.sur(3)
        for _ in range(40):
            d.sur(0.02, (0.6, 0.0))
        q = g.ozet()["nokta"]
        self.assertTrue(q)
        self.assertLessEqual(len(q), sonar_gorus.EN_COK)
        on = [n for n in q if n[2] < 0.3 and n[0] > 0]
        self.assertTrue(on)
        self.assertAlmostEqual(min(n[0] for n in on), 2.2 - d.yer[0], delta=0.25)      # taze nokta duvarın gerçek yerinde
        self.assertTrue(all(math.hypot(n[0], n[1]) < 4.2 for n in q))


    def test_gorulen_bos_yer(self):
        d, g = self.ac(duvarlar=[(2.2, -3.0, 2.2, 3.0)])
        self.assertEqual(g.ozet()["bos"], [])                # daha ölçüm toplanmadı
        d.sur(3)
        for _ in range(40):
            d.sur(0.02, (0.6, 0.0))
        b = g.ozet()["bos"]
        self.assertEqual(len(b), sonar_gorus.YON_SAY)
        uzak = (2.2 - d.yer[0] - sonar_gorus.MERKEZ_F) * 100
        self.assertGreater(b[0], uzak - 45)                  # önü duvara kadar boş
        for i in range(-3, 4):                               # duvarın arkası hiçbir yönde boş görünmez
            self.assertLess(b[i] * math.cos(i * 2 * math.pi / sonar_gorus.YON_SAY), uzak + 10)
        d.sur(1)
        g.kapat("x")
        self.assertNotIn("bos", g.ozet())
        self.assertEqual((g.goz, g.bos), ({}, []))

    def test_yanki_yoksa_yalniz_menzil_kadar_bos(self):
        d, g = self.ac()
        d.sur(2)
        b = g.ozet()["bos"]                                  # duran araç: sensörün görmediği yön 0, gördüğü en çok menzil kadar
        self.assertLessEqual(max(b), (g.menzil + 0.455) * 100)
        g._bak(d.k.saat() + sonar_gorus.OMUR_S + 1, [], g.olcer, 1.0, 0.0)
        self.assertEqual(max(g.bos), 0)                      # 20 saniye görülmeyen yer yeniden karanlık

    def test_susan_sensor_bos_saymaz(self):
        d, g = self.ac()
        g.goz = {}
        U = [dict(u, st=st, d=None) for u, st in zip(d.p.sonar.units.values(), ["near", "skip", "fault", "lost", "absent", "kit"] * 2)]
        g._bak(d.k.saat(), U, g.olcer, 1.0, 0.0)
        self.assertEqual(g.goz, {})


class Oda(types.SimpleNamespace):
    pass


class Operasyon(unittest.TestCase):
    def setUp(self):
        self.t = 100.0
        self.kl = tempfile.TemporaryDirectory()
        self.addCleanup(self.kl.cleanup)
        tanici = Oda(hata=None, kamera=object(), neden=lambda now: None)
        self.p = Oda(v=0.0, out_t=0.0, kit="yok", gizlilik=None, battery=Oda(takili=True, a_ham=0.9), yardim=Oda(adim=lambda now, dt, p: None),
                     isaret=Oda(tanici=tanici, dinleyen=None, aktif=None, ek=Oda(av=Oda(acik=False))))
        self.o = self.yeni()

    def yeni(self):
        o = operasyon.Operasyon(self.p, self.kl.name, saat=lambda: self.t, rastgele=random.Random(1))
        self.addCleanup(o.close)
        return o

    def gor(self, no, x=1.0, kare=4):
        for _ in range(kare):
            self.t += 0.05
            self.o.kare(self.t, [{"no": 20 + no, "x": x, "y": 0.0}] if no else [], self.t)
            self.o.adim(self.t, 0.05)

    def bekle(self, sn):
        for _ in range(int(sn / 0.05)):
            self.t += 0.05
            self.o.adim(self.t, 0.05)

    def test_devriye(self):
        o = self.o
        self.assertIsNone(o.basla("devriye"))
        self.assertTrue(o.gerekli(self.t))
        self.assertIsNone(o.sec(3))
        self.gor(1)
        self.assertEqual(o.ara, [])                          # seçilmeyen hedef sayılmaz
        self.gor(3, x=2.0)
        self.assertEqual(o.ara, [])                          # uzaktan sayılmaz
        self.gor(3)
        self.assertEqual(o.ara, [3])
        self.assertIsNotNone(o.sec(3))
        for n in (1, 2):
            self.assertEqual(o.hedef, n)
            self.gor(n)
        self.assertEqual(o.durum, "basarili")
        self.assertTrue(60 <= o.puan <= 100 and o.yeni_rekor)
        o.close()
        self.assertEqual(self.yeni().rekor, {"devriye": o.puan})

    def test_kit_ister(self):
        self.assertEqual(self.o.basla("yol"), operasyon.KIT_ISTER["guc"])
        self.p.kit = "guc"
        self.assertIsNone(self.o.basla("yol"))
        self.p.kit = "yok"                                   # kit görev sürerken çıktı
        self.bekle(0.1)
        self.assertEqual((self.o.durum, self.o.neden), ("kapali", operasyon.KIT_ISTER["guc"]))

    def test_isaretlemek_icin_durmak_gerekir(self):
        self.p.kit, o = "guc", self.o
        o.basla("yol")
        self.assertIsNotNone(o.isaretle())
        self.p.v = 0.5
        self.gor(o.hedef)
        self.assertEqual(o.isaretle(), "İşaretlemek için dur")
        self.p.v = 0.0
        for _ in range(3):
            self.gor(o.hedef)
            self.assertIsNone(o.isaretle())
        self.assertEqual(o.durum, "basarili")

    def test_gurultu_gozetlemeyi_bitirir(self):
        self.p.kit = "gizlilik"
        self.o.basla("gozetleme")
        self.p.v, self.p.battery.a_ham = 0.6, 2.0            # yavaş: duyulmaz
        self.bekle(30)
        self.assertTrue(self.o.acik)
        self.assertEqual(self.o.ozet()["iz"], 0)
        self.p.v, self.p.battery.a_ham = 2.0, 12.0
        self.bekle(6)
        self.assertEqual((self.o.durum, self.o.neden), ("basarisiz", "Duyuldun"))
        self.assertIsNone(self.o.puan)

    def test_gurultu_hesabi(self):
        g = operasyon.gurultu
        self.assertEqual(g(0, 0.9, 0), 0)
        self.assertEqual(g(9, 99, 1), 100)
        self.assertGreater(g(1, 8, 0), g(1, 2, 0))           # aynı hızda yük artınca artar
        self.assertGreater(g(1, None, 0.3), g(1, None, 0.05))

    def test_sure_dolar(self):
        self.p.kit = "hiz"
        self.o.basla("kurye")
        self.bekle(181)
        self.assertEqual((self.o.durum, self.o.neden), ("basarisiz", "Süre doldu"))

    def test_bos_satir_hayir(self):
        o = self.o
        o.basla("satir")
        self.assertIn("Sebep satırı boş.", [s["metin"] for s in o.soz])
        self.assertIsNotNone(o.hayir())                      # önce görmeli
        self.gor(1)
        self.assertIsNone(o.hayir())
        self.assertEqual(o.durum, "basarili")
        o.basla("satir")
        self.gor(1)
        self.assertIsNone(o.isaretle())
        self.assertEqual((o.durum, o.puan), ("basarisiz", None))

    def test_her_emrin_sebebi_var_biri_haric(self):
        self.assertEqual([k for k, g in operasyon.GOREV.items() if not g["sebep"]], ["satir"])
        self.assertEqual({g["kit"] for g in operasyon.GOREV.values()}, {None, "guc", "hiz", "gizlilik"})

    def test_perde_ve_av(self):
        self.p.gizlilik = Oda(acik=True)
        self.assertEqual(self.o.basla("devriye"), operasyon.gizlilik.KAPALI)
        self.p.gizlilik.acik = False
        self.o.basla("devriye")
        self.p.gizlilik.acik = True
        self.bekle(0.1)
        self.assertEqual(self.o.durum, "kapali")
        self.p.gizlilik.acik = False
        self.p.isaret.ek.av.acik = True
        self.assertIsNotNone(self.o.basla("devriye"))

    def test_hata_surusu_durdurmaz(self):
        self.o.basla("devriye")
        self.p.battery = None
        self.p.yardim.adim(self.t, 0.02, self.p)             # yükselmez
        self.assertEqual(self.o.durum, "kapali")
        self.assertIsNotNone(self.o.basla("devriye"))

    def test_bozuk_istek(self):
        for d in ({}, {"is": None}, {"is": []}, {"is": "basla"}, {"is": "basla", "gorev": []}, {"is": "sec", "no": True}):
            self.assertIsNotNone(self.o.mesaj(d)["hata"], d)
        self.o.ozet()


class Murettebat(Taban):
    def kur(self):
        d = super().kur()
        self.kl = tempfile.TemporaryDirectory()
        self.addCleanup(self.kl.cleanup)
        d.y = d.p.yetki = yt.Yetki(self.kl.name + "/yetki.json", d.p, saat=d.k.saat)
        d.mur = murettebat.Murettebat(d.p, d.y, saat=d.k.saat)
        self.hazir(d)
        d.mur.davet_yarat()
        _, o = d.mur.davet_kullan(d.mur.davet["anahtar"], "1.2.3.4")
        d.b = yt.Baglanti(o)
        d.mur.al(d.b)
        return d

    def enerji(self, d, **e):
        return d.mur.mesaj(d.b, {"is": "enerji", "enerji": e})

    def test_suremez_stop_verir_kaldiramaz(self):
        d = self.kur()
        self.assertEqual(d.y.sur(d.b, 1.0, 1.0), "yetki")
        for tur in ("drive", "power", "lock", "sonar", "operasyon"):
            self.assertFalse(d.y.mesaj_izinli(d.b.oturum, tur))
        for i in ("drive", "power", "kilit", None, 5):
            self.assertIsNotNone(d.mur.mesaj(d.b, {"is": i, "t": 1}))
        d.y.dur(d.b.oturum)
        self.assertTrue(d.p.locked)
        self.assertFalse(d.y.basla(d.b.oturum))
        self.assertTrue(d.p.locked)

    def test_enerji_yalniz_kisar_ve_yumusak(self):
        d = self.kur()
        gaz = d.p.yardim.gaz
        for e in ({"surus": 0, "isik": 0, "radar": 0}, {"surus": 3, "isik": 2, "radar": 3}, {"surus": 3, "isik": 1}, {"surus": True, "isik": 1, "radar": 1}, None):
            self.assertIsNotNone(d.mur.mesaj(d.b, {"is": "enerji", "enerji": e}), e)
        self.assertIsNone(self.enerji(d, surus=1, isik=2, radar=3))
        ilk = gaz(0.5, d.p)
        self.assertGreater(ilk, 0.45)                        # bir anda düşmez
        for _ in range(100):
            d.k.saat.t += 0.02
            d.p.esc_fwd = True
            son = gaz(0.5, d.p)
            self.assertLessEqual(son, 0.5)
        self.assertAlmostEqual(son, 0.35, places=3)
        self.assertEqual(gaz(-0.5, d.p), -0.5)               # fren kısılmaz
        d.p.v = -0.5
        self.assertEqual(gaz(0.5, d.p), 0.5)                 # geri giderken de
        d.p.v = 0.0
        d.mur.ayrildi(d.b)                                     # ayrılınca pay yavaşça geri gelir
        d.k.saat.t += 0.02
        self.assertLess(gaz(0.5, d.p), 0.36)

    def test_tek_koltuk(self):
        d = self.kur()
        b2 = yt.Baglanti(yt.Oturum(yt.MURETTEBAT, d.y.arac))
        with self.assertRaises(yt.Hata):
            d.mur.al(b2)
        self.assertIsNotNone(d.mur.mesaj(b2, {"is": "far", "on": True}))
        s = yt.Baglanti(yt.Oturum(yt.SAHIP, d.y.arac))
        d.mur.al(s)
        self.assertIsNotNone(d.mur.mesaj(d.b, {"is": "far", "on": True}))

    def test_far(self):
        d = self.kur()
        self.enerji(d, surus=3, isik=0, radar=3)
        self.assertIsNotNone(d.mur.mesaj(d.b, {"is": "far", "on": True}))
        self.enerji(d, surus=3, isik=1, radar=2)
        self.assertIsNone(d.mur.mesaj(d.b, {"is": "far", "on": True}))
        self.assertTrue(d.p.head)
        d.p.v = 0.5
        self.assertIsNotNone(d.mur.mesaj(d.b, {"is": "far", "on": False}))
        self.assertTrue(d.p.head)

    def test_radar_puani_ve_suzulmus_veri(self):
        d = self.kur()
        for u in d.p.sonar.units.values():
            u["d"], u["st"] = 0.8, "ok"
        next(iter(d.p.sonar.units.values()))["st"] = "fault"
        for n, var in ((1, 0), (2, 11), (0, 0)):
            self.enerji(d, surus=2, isik=1, radar=n)
            r = d.mur.veri(d.b)["radar"]
            self.assertEqual((sum(q[3] == "var" for q in r), sum(q[3] == "yok" for q in r)), (var, 1), n)
        self.assertFalse({"nav", "kayit", "camera", "konum", "nobet"} & set(d.mur.veri(d.b)))

    def test_hedefi_yonetir(self):
        d = self.kur()
        self.assertIsNotNone(d.mur.mesaj(d.b, {"is": "sec", "no": 2}))
        L = []
        d.p.operasyon = Oda(sec=lambda no: L.append(no), isaretle=lambda: L.append("i"), hayir=lambda: L.append("h"), ozet=lambda: {"durum": "kapali"})
        self.assertIsNotNone(d.mur.mesaj(d.b, {"is": "isaretle"}))      # ışıkta bir puan yetmez
        self.enerji(d, surus=2, isik=2, radar=2)
        for m in ({"is": "sec", "no": 2}, {"is": "isaretle"}, {"is": "hayir"}):
            self.assertIsNone(d.mur.mesaj(d.b, m))
        self.assertEqual(L, [2, "i", "h"])


if __name__ == "__main__":
    unittest.main()
