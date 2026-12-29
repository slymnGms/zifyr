# -*- coding: utf-8 -*-
"""Devrilme, çarpma, patinaj, savrulma, eğim, park alarmı, düz gitme: gürültülü sahte IMU ile (konum_sim.py). Donanım gerekmez.
Çalıştır:  python3 -m unittest tests.test_hareket"""
import copy
import math
import random
import unittest

from tests.ortak import ayar, zifyr

bm = zifyr()
import hareket                                           # noqa: E402  (zifyr.py yolu ekler)
import olaylar                                           # noqa: E402
import surucu_yardim                                     # noqa: E402
from konum_sim import SahteArac                          # noqa: E402

KESEN = {"devrilme", "carpma"}


class Pist:
    """Hareket + sahte araç; IMU 100 Hz, Pilot çevrimi 50 Hz, teker hızı 2 darbe/tur hall gibi basamaklı."""

    def __init__(self, tohum=1, ayar_=None, toplu=1, **kw):
        self.o = []
        self.a = copy.deepcopy(hareket.VARSAYILAN)
        for k, v in (ayar_ or {}).items():
            self.a[k].update(v)
        self.h = hareket.Hareket(self.a, 0.329, lambda ad, s, evre="an", t=None, **ek: self.o.append((ad, evre, s, t, ek)))
        self.s = SahteArac(0.329, tohum, **kw)
        self.now, self.kol, self.park, self.toplu, self.kuyruk = 100.0, 0.0, False, toplu, []
        self.yol, self._isaret, self._an, self.teker = 0.0, 0, None, 0.0
        self.hiz = self.gaz = 0.0
        self.teker_ek = 0.0                              # patinaj: teker gövdeden bu kadar hızlı

    def hall(self, v):
        self.yol += abs(v) * 0.01
        n = int(self.yol / 0.157)
        if n != self._isaret:
            if self._an is not None:
                self.teker = 0.157 * (n - self._isaret) / (self.now - self._an)
            self._isaret, self._an = n, self.now
        elif self._an is None or self.now - self._an > 0.4:
            self.teker = 0.0
        elif self.teker:
            self.teker = min(self.teker, 0.157 / max(0.01, self.now - self._an))
        return math.copysign(self.teker, v)

    def git(self, sn, v=0.0, delta=0.0, yatma=None, yokus=None, her=None):
        for i in range(round(sn / 0.01)):
            t = i * 0.01
            al = lambda q: q(t) if callable(q) else q    # noqa: E731
            self.hiz += max(-0.09, min(0.045, al(v) - self.hiz))      # tutuş: 4,5 m/sn² kalkış, 9 fren
            hiz, d = self.hiz, al(delta)
            self.now += 0.01
            tv = self.hall(hiz + self.teker_ek)
            if i % 2 == 0:
                self.h.durum(0.02, tv, d, self.kol, self.park, self.gaz)
                self.h.coz(self.now)
            self.kuyruk.append(self.s.imu(hiz, d, 0.01, al(yatma), al(yokus)))
            if len(self.kuyruk) >= self.toplu:           # USB: örnekler toplu gelir, hepsi aynı damgayla
                for q in self.kuyruk:
                    self.h.ornek(self.now, q)
                self.kuyruk.clear()
            if her:
                her(self)

    def adlar(self, evre=("an", "basladi")):
        return [o[0] for o in self.o if o[1] in evre]


def sert_surus(p, sn, tohum):
    """4,5 m/sn² kalkış, 9 m/sn² fren, 1,1 g'ye varan viraj, slalom: tutuş sınırında ama devrilmeden."""
    r = random.Random(tohum)
    v = d = 0.0
    t = 0.0
    while t < sn:
        hedef, hd, sure = r.choice([0, 1.5, 3, 4.5, 6]), math.radians(r.uniform(-24, 24)), r.uniform(0.4, 2.0)
        if hedef > 2:
            hd *= 0.4
        for _ in range(round(sure / 0.01)):
            dv = hedef - v
            v += max(-0.09, min(0.045, dv))
            d += max(-0.03, min(0.03, hd - d))
            p.git(0.01, v, d)
        t += sure


class YanlisAlarm(unittest.TestCase):
    def test_sert_surus_motoru_kesmez(self):
        for tohum in range(6):
            for tit in (0.25, 0.5):
                p = Pist(tohum, titresim_g=tit)
                p.git(1)
                sert_surus(p, 30, tohum)
                self.assertFalse(p.h.kesik, (tohum, tit, p.o))
                self.assertNotIn("devrilme", p.adlar())
                self.assertLessEqual(p.adlar().count("carpma"), 0 if tit == 0.25 else 1, (tohum, p.o))      # 0,5 g titreşimde yalnız kayıt olabilir

    def test_sert_surus_kayma_uyarisi_seyrek(self):
        n = 0
        for tohum in range(6):
            p = Pist(tohum)
            p.git(1)
            sert_surus(p, 30, tohum)
            n += sum(a in ("savrulma", "patinaj", "dik_yokus", "yan_egim") for a in p.adlar())
        self.assertLessEqual(n, 3)                       # 3 dakikada en çok 3 (yalnız uyarı, motoru kesmez)

    def test_uzun_viraj_yatma_sayilmaz(self):
        p = Pist()
        p.git(1)
        p.git(10, 3.0, math.radians(8))                  # ≈ 1 g sürekli: ham ivmeölçer 45° der
        self.assertLess(p.h.egim, 15)
        self.assertEqual(p.adlar(), [])

    def test_kisa_yatma_kesmez(self):
        """Kaldırıma sürtüp 0,15 sn 65°'ye kalkan araç: süre dolmaz."""
        p = Pist()
        p.git(1, 1.0)
        p.git(0.5, 1.0, yatma=lambda t: math.radians(65) * max(0, 1 - abs(t - 0.25) / 0.2))
        p.git(1, 1.0, yatma=0.0)
        self.assertNotIn("devrilme", p.adlar())

    def test_dik_inis_ziplama(self):
        """Rampadan atlama: 0,3 sn serbest düşüş, inişte yalnız düşey darbe."""
        p = Pist()
        p.git(1, 3.0)
        asil = p.s.imu
        p.s.imu = lambda *a, **k: {**asil(*a, **k), "ax": 0.0, "ay": 0.0, "az": 0.0}
        p.git(0.3, 3.0)
        p.s.imu = lambda *a, **k: {**asil(*a, **k), "az": 4.0}
        p.git(0.05, 3.0)
        p.s.imu = asil
        p.git(1, 3.0)
        self.assertFalse(KESEN & set(p.adlar()), p.o)


class Devrilme(unittest.TestCase):
    def devir(self, **kw):
        p = Pist(**kw)
        p.git(1, 2.0)
        p.kol = 1.0
        t0 = p.now
        p.git(1.0, 1.0, yatma=lambda t: math.radians(min(175, 350 * t)))
        self.assertIn("devrilme", p.h.kesik)
        return p, p.h.kesik["devrilme"] - t0

    def test_algilar_ve_keser(self):
        for tohum in range(8):
            p, sure = self.devir(tohum=tohum)
            self.assertLess(sure, 0.65)                  # 60°'ye varış 0,17 sn + süre 0,25 sn + süzgeç
            self.assertEqual(p.h.gaz(0.5, 1.0, True), 0.0)
            self.assertEqual(p.h.gaz(-0.5, 1.0, True), 0.0)

    def test_toplu_gelen_ornekler(self):
        p, sure = self.devir(toplu=5)
        self.assertLess(sure, 0.7)

    def test_duzelmeden_ve_kol_birakilmadan_acilmaz(self):
        p, _ = self.devir()
        p.kol = 0.0
        p.git(3, 0, yatma=math.radians(175))
        self.assertIn("devrilme", p.h.kesik)             # kol ortada ama ters
        p.kol = 1.0
        p.git(1, 0, yatma=lambda t: math.radians(175 * (1 - t)))
        p.git(3, 0, yatma=0.0)
        self.assertIn("devrilme", p.h.kesik)             # düz ama kol basılı
        p.kol = 0.0
        p.git(0.1, 0, yatma=0.0)
        self.assertFalse(p.h.kesik)

    def test_histerezis_esikte_titremez(self):
        p, _ = self.devir()
        p.git(1, 0, yatma=lambda t: math.radians(175 - 125 * t))
        p.git(5, 0, yatma=lambda t: math.radians(50 + 12 * math.sin(6 * t)))
        self.assertEqual([o[1] for o in p.o if o[0] == "devrilme"], ["basladi"])

    def test_yan_yatik_kalan(self):
        p = Pist()
        p.git(1)
        p.git(2, 0, yatma=lambda t: math.radians(min(90, 180 * t)))
        self.assertIn("devrilme", p.h.kesik)

    def test_acilista_ters(self):
        p = Pist()
        p.s.yatma = math.radians(180)
        p.git(1, 0, yatma=math.radians(180))
        self.assertIn("devrilme", p.h.kesik)

    def test_sensor_susarsa_surus_sonsuza_kadar_kilitli_kalmaz(self):
        p, _ = self.devir()
        p.h.kol = 0.0
        p.h.coz(p.now + 4)
        self.assertTrue(p.h.kesik)
        p.h.coz(p.now + 6)
        self.assertFalse(p.h.kesik)


class Carpma(unittest.TestCase):
    def carp(self, tohum, boy, yan, n=5, v=3.0):
        p = Pist(tohum)
        p.git(1.5, v)
        p.kol = 1.0
        p.s.vurus = [(boy, yan)] * n
        p.git(0.3, v)
        return p

    def test_yonler(self):
        for boy, yan, yon in ((-4, 0, "on"), (4, 0, "arka"), (0, 4, "sag"), (0, -4, "sol")):
            for tohum in range(5):
                p = self.carp(tohum, boy, yan)
                c = [o for o in p.o if o[0] == "carpma"]
                self.assertEqual(len(c), 1, (yon, tohum, p.o))
                self.assertEqual(c[0][4]["yon"], yon)
                self.assertIn("carpma", p.h.kesik)

    def test_gaz_kesilir_fren_kalir_kol_birakilinca_acilir(self):
        p = self.carp(1, -4, 0)
        self.assertEqual(p.h.gaz(0.5, 2.0, True), 0.0)
        self.assertEqual(p.h.gaz(-0.5, 2.0, True), -0.5)     # fren
        self.assertEqual(p.h.gaz(-0.5, 0.0, True), 0.0)      # durduktan sonra geri vitese dönmez
        self.assertEqual(p.h.gaz(-0.3, -1.0, False), 0.0)
        p.git(3, 0)
        self.assertIn("carpma", p.h.kesik)
        p.kol = 0.0
        p.git(0.1, 0)
        self.assertFalse(p.h.kesik)

    def test_hafif_dokunma_kesmez(self):
        for tohum in range(5):
            p = self.carp(tohum, -1.5, 0, n=3)               # ≈ 0,45 m/sn
            self.assertNotIn("carpma", p.adlar())


class Kayma(unittest.TestCase):
    def test_patinaj(self):
        for tohum in range(5):
            p = Pist(tohum)
            p.git(1)
            p.git(1.5, 1.0)
            p.teker_ek = 3.0
            p.git(0.6, 1.0)
            p.teker_ek = 0.0
            p.git(1.5, 1.0)
            e = [o[1] for o in p.o if o[0] == "patinaj"]
            self.assertEqual(e, ["basladi", "bitti"], tohum)
            self.assertFalse(p.h.kesik)

    def test_savrulma(self):
        for tohum in range(5):
            p = Pist(tohum)
            p.git(1)
            p.git(1.5, 3.0)
            p.s.kayma_wz = 3.5
            p.git(0.5, 3.0)
            p.s.kayma_wz = 0.0
            p.git(1, 3.0)
            e = [o for o in p.o if o[0] == "savrulma"]
            self.assertEqual([x[1] for x in e], ["basladi", "bitti"])
            self.assertEqual(e[0][4]["yon"], "sol")


class Egim(unittest.TestCase):
    def test_yokus_ve_yan(self):
        p = Pist()
        p.git(1)
        p.kol = 0.3                                          # gazla çıkıyor: kayma değil
        p.git(3, 0.5, yokus=lambda t: math.radians(min(25, 25 * t)))
        self.assertEqual(p.adlar(), ["dik_yokus"])
        self.assertAlmostEqual(p.h.yokus, 25, delta=4)
        p.git(3, 0.5, yokus=lambda t: math.radians(25 * max(0, 1 - t)))
        self.assertEqual(p.adlar(("bitti",)), ["dik_yokus"])
        p.git(3, 0.5, yatma=lambda t: math.radians(min(30, 30 * t)))
        self.assertEqual(p.adlar()[-1], "yan_egim")
        self.assertAlmostEqual(p.h.yan, 30, delta=4)         # + sağa yatık
        self.assertFalse(p.h.kesik)

    def test_jiro_sifiri_dururken_ogrenilir(self):
        p = Pist(jiro_kayma_dps=2.0)
        p.git(12)
        self.assertAlmostEqual(math.degrees(p.h.bz), 2.0, delta=0.4)

    def test_yavas_donerek_kalkis_sifiri_bozmaz(self):
        """Teker hızı ilk iki darbeye kadar 0 okunur; o sırada yavaş dönen araç duruyor sayılıp dönüşü sıfıra yazılmamalı."""
        p = Pist(jiro_kayma_dps=0.4)
        p.git(12)
        once, aci, psi = p.h.bz, p.h.donus_top, p.s.psi
        p.gaz = 0.1
        p.git(12, 0.03, math.radians(-24))                   # ≈ 2,3 °/sn sola: 4 °/sn'lik duruş eşiğinin altında
        self.assertLess(math.degrees(abs(p.h.bz - once)), 0.05)
        gercek = math.degrees(p.s.psi - psi)
        self.assertGreater(gercek, 25)
        self.assertAlmostEqual(math.degrees(p.h.donus_top - aci), gercek, delta=0.05 * gercek + 1)
        p.gaz = 0.0
        p.git(12)
        self.assertAlmostEqual(math.degrees(p.h.bz), 0.4, delta=0.3)      # durunca öğrenme sürer


class ParkAlarmi(unittest.TestCase):
    def kur(self, tohum=1):
        p = Pist(tohum, {"park_alarmi": {"acik": True}})
        p.park = True
        p.git(6)
        self.assertTrue(p.h.kuruldu)
        return p

    def test_varsayilan_kapali(self):
        p = Pist()
        p.park = True
        p.git(7)
        p.git(1, 0, yatma=0.5)
        self.assertNotIn("kurcalama", p.adlar())

    def test_kaldirinca_calar(self):
        for tohum in range(5):
            p = self.kur(tohum)
            p.git(1.5, 0, yokus=lambda t: math.radians(min(15, 20 * t)))
            self.assertIn("kurcalama", p.adlar())

    def test_iterek_goturunce_calar(self):
        p = self.kur()
        p.git(2, 0.5)
        self.assertIn("kurcalama", p.adlar())

    def test_dort_dakika_sessiz_ve_tek_darbe_calmaz(self):
        p = self.kur()
        p.git(240)
        p.s.vurus = [(1.5, 1.0)] * 2
        p.git(5)
        self.assertEqual(p.adlar(), [])


class DuzGitme(unittest.TestCase):
    def surus(self, acik, cekme=math.radians(2.5), gecikme=6):
        """Kol ortada, araç kendiliğinden bir yana çekiyor; servo 60 ms gecikir. Dönüş: (son yön hatası °, düzeltmenin işaret değiştirme sayısı)."""
        p = Pist(3, {"duz_gitme": {"acik": acik}})
        p.git(3)
        psi0, sira, isaret, son = p.s.psi, [0.0] * gecikme, 0, 0
        for i in range(300):
            if i % 2 == 0:
                p.h.direksiyon(0.0, 0.02, p.now)
            sira.append(p.h.ek)
            # sürücünün komutu (0) beklenen dönüştür; araca giden = komut + düzeltme + çekme
            v, gercek = min(3.0, i * 0.04), sira.pop(0) * math.radians(24) + cekme
            p.now += 0.01
            if i % 2 == 0:
                p.h.durum(0.02, v, 0.0, 0.5, False)
            p.h.ornek(p.now, p.s.imu(v, gercek, 0.01))
            if i > 150 and abs(p.h.ek) > 0.02:
                y = 1 if p.h.ek > 0 else -1
                isaret, son = isaret + (y != son and son != 0), y
            self.assertLessEqual(abs(p.h.ek), hareket.GUC_TAVAN)
        return abs(math.degrees(p.s.psi - psi0)), isaret

    def test_kapaliyken_dokunmaz(self):
        p = Pist()
        p.git(2, 3.0, 0.1)
        self.assertEqual(p.h.direksiyon(0.3, 0.02, p.now), 0.3)

    def test_cekmeyi_azaltir_salinmaz(self):
        kapali, _ = self.surus(False)
        for gecikme in (6, 12, 20):                      # servo + lastik gecikmesi 60, 120, 200 ms
            acik, salinim = self.surus(True, gecikme=gecikme)
            self.assertLess(acik, 0.65 * kapali, gecikme)
            self.assertLessEqual(salinim, 1, gecikme)

    def test_guc_siniri_config_ile_asilamaz(self):
        p = Pist(1, {"duz_gitme": {"acik": True, "guc": 5.0, "kazanc": 90.0}})
        p.git(1, 3.0)
        p.s.kayma_wz = 3.0
        for _ in range(100):
            p.git(0.02, 3.0)
            self.assertLessEqual(abs(p.h.direksiyon(0.0, 0.02, p.now)), hareket.GUC_TAVAN + 1e-9)

    def test_geri_viteste_calismaz(self):
        p = Pist(1, {"duz_gitme": {"acik": True}})
        p.git(1, -2.0)
        p.s.kayma_wz = 2.0
        p.git(0.5, -2.0)
        self.assertEqual(p.h.direksiyon(0.2, 0.02, p.now), 0.2)


class GazKurali(unittest.TestCase):
    def test_hicbir_kosulda_gazi_artirmaz(self):
        r = random.Random(4)
        _, cfg = ayar()
        y = surucu_yardim.Yardim(cfg, olaylar=olaylar.OlayYolu())

        class P:
            pass
        for _ in range(5000):
            y.h.kesik = {k: 0.0 for k in KESEN if r.random() < 0.3}
            y.sinir.k = r.choice([0, r.random(), 1])
            p = P()
            p.v, p.esc_fwd = r.uniform(-5, 5), r.random() < 0.7
            out = r.uniform(-1, 1)
            son = y.gaz(out, p)
            self.assertLessEqual(abs(son), abs(out))
            self.assertGreaterEqual(son * out, 0)


class PilotIcinde(unittest.TestCase):
    """Gerçek Pilot, sahte araçla: kol tam gazdayken devrilme ve çarpma çıkışı sıfırlar."""

    def kur(self, **bolum):
        _, cfg = ayar()
        cfg.update(bolum)
        cfg["power"]["show"] = False
        nav = bm.Esp32Link(cfg, sim=True)
        p = bm.Pilot(cfg, bm.SimDrive(), bm.NullLights(), bm.ParkArray(cfg, sim=True), bm.Battery(None, cfg, True),
                     bm.Turbine(cfg, enabled=False), nav)
        p.assist, p.armed_at = False, 0.0
        self.saat, self.asil = 1000.0, bm.time.monotonic
        bm.time.monotonic = lambda: self.saat
        self.addCleanup(setattr, bm.time, "monotonic", self.asil)
        p.power.state = "on"
        return p

    def git(self, p, sn, gaz, yon=0.0):
        for _ in range(round(sn / 0.02)):
            self.saat += 0.02
            p.inp = {"t": gaz, "s": yon, "boost": False}
            p.tick(0.02)
            p.apply()

    def test_devrilme(self):
        p = self.kur()
        self.git(p, 2, 1.0)
        self.assertGreater(p.out_t, 0.1)
        p.yardim.sahte.senaryo("devril")
        self.git(p, 1.5, 1.0)
        self.assertEqual(p.out_t, 0.0)
        self.assertIn("devrildi", p.notice[0])
        self.git(p, 12, 1.0)
        self.assertEqual(p.out_t, 0.0)                       # düzeldi ama kol bırakılmadı
        self.git(p, 0.1, 0.0)
        self.git(p, 1, 1.0)
        self.assertGreater(p.out_t, 0.1)

    def test_sinir_disinda_garaj_hizi(self):
        p = self.kur()
        p.mode_i = 1
        self.git(p, 3, 0.0)
        self.assertIsNone(p.yardim.komut({"ne": "sinir", "acik": True, "yaricap": 25}))
        self.git(p, 5, 1.0)
        self.assertAlmostEqual(p.out_t, 0.30, delta=0.01)
        self.git(p, 20, 1.0)
        self.assertEqual(p.yardim.sinir.hal, "disari")
        self.assertAlmostEqual(p.out_t, 0.15, delta=0.001)

    def test_yardim_cokerse_surus_surer(self):
        p = self.kur()
        self.git(p, 1, 0.5)
        p.yardim.h.ornek = None
        self.git(p, 1, 0.5)
        self.assertTrue(p.yardim.bozuk)
        self.assertGreater(p.out_t, 0.02)
        self.assertFalse(p.yardim.ozet()["hareket"]["ok"])

    def test_bilinmeyen_ayar(self):
        with self.assertRaises(ValueError):
            self.kur(hareket={"devrilmee": {}})

    def test_ham_ornekler_koprudan_gelir(self):
        """ANA KART paketinden gelen ham IMU, jiroskopun üç ekseniyle örnek kuyruğuna girer."""
        _, cfg = ayar()

        class K:
            on_nav = on_nmea = None
        n = bm.BridgeNav(cfg, K())
        for i in range(105):
            n.nav([0, 0, 8192, 0, 0, 0], (0, 0, 0), 10 + i * 0.01)
        self.assertEqual(len(n.ornekler), 5)
        self.assertEqual({"ax", "ay", "az", "gx", "gy", "gz"} - set(n.ornekler[-1][1]), set())


class OlayYolu(unittest.TestCase):
    def test_hatali_dinleyici_otekini_durdurmaz(self):
        y, al = olaylar.OlayYolu(), []
        y.abone(lambda o: 1 / 0)
        birak = y.abone(al.append)
        o = y.yayinla("carpma", 7, yon="on")
        self.assertEqual((o["siddet"], o["sira"], al[0]["ek"]), (1.0, 1, {"yon": "on"}))
        birak()
        y.yayinla("carpma", 0.1)
        self.assertEqual((len(al), len(y.sonrakiler(1))), (1, 1))
        with self.assertRaises(ValueError):
            y.yayinla("yok", 1)



class EgimSifiri(unittest.TestCase):
    """Jiroskopun açılış sıfırı araç kıpırdarken alınmış: yunuslamada 3°/sn kalıyor."""
    def pist(self, kalan=3.0):
        p = Pist()
        ham = p.s.imu
        p.s.imu = lambda *a: (lambda q: {**q, "gy": q["gy"] - kalan})(ham(*a))
        return p

    def test_dururken_duzelir(self):
        p = self.pist()
        p.git(5)
        self.assertGreater(abs(p.h.yokus), 2.0, "sınama hatayı kurmuyor")
        p.git(15)
        self.assertLess(abs(p.h.yokus), 0.7)
        self.assertLess(abs(p.h.yan), 0.7)

    def test_gercek_yokus_silinmez(self):
        p = self.pist(0.0)
        p.git(25, yokus=math.radians(10))
        self.assertAlmostEqual(abs(p.h.yokus), 10, delta=1)

    def test_elle_yavasca_egilen_arac_ogretmez(self):
        p = self.pist(0.0)
        p.git(5)
        p.git(8, yokus=lambda t: math.radians(3.0 * t))
        self.assertLess(abs(math.degrees(p.h.by)), 0.5)
        self.assertGreater(abs(p.h.yokus), 20)

    def test_gaz_verilince_ogrenmez(self):
        p = self.pist()
        p.gaz = 0.1
        p.git(10)
        self.assertEqual(p.h.by, 0.0)


if __name__ == "__main__":
    unittest.main()
