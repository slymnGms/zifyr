# -*- coding: utf-8 -*-
"""Sürüş yardımcıları (../kendi-surus.md): sallanarak kurtulma, yanıma gel, dar geçit, zemin tanıma, yokuş uyarısı ve kenar tavanı.
Çukurun fiziği, zeminin titreşimi ve kameranın hatası TAHMİNDİR; gerçek araçta denenmedi. OpenCV (cv2) ister: işaret gerçekten tanınır."""
import math
import random
import tempfile
import types
import unittest

try:
    import cv2  # noqa: F401
except ImportError as e:
    raise unittest.SkipTest("OpenCV yok") from e

import gecit
import gel
import sallan
import yokus_birak
import zemin_tani
from konum_sim import SahteArac
from tests.asistan_ortak import KIM, Taban, kutu
from tests.isaret_ortak import S, bm
from tests.test_park_asistan import olc


def zeminli(d):
    """Düşme sensörleri takılı ve iki yanda da zemin var."""
    d.p.dusme.acik = True
    d.p.dusme.durum.update({1: "zemin", -1: "zemin"})
    d.p.dusme.adim = lambda now, p: None


class KenarTavani(Taban):
    def test_kenar_korumasi_istenen_gazi_ikinci_kez_kismaz(self):
        d = self.kur((0.3, 0.3, 0.3), duvar=kutu(-3, -3, 9, 9))
        zeminli(d)
        K, L = d.a.kipler["gezinti"], []
        ic = K.adim

        def adim(*a, **k):
            r = ic(*a, **k)
            d.istek = r[0] if r else None
            return r
        K.adim = adim
        self.assertTrue(d.bas("gezinti")["tamam"])
        d.sur(1.5)
        d.sur(2.5, None, lambda d: L.append((d.istek, d.p.out_t, d.v)))
        self.assertTrue(K.acik)
        tavan = d.p.dusme.sinir(1.0, 1.0, d.p)[0]
        for istek, cikis, v in L:
            self.assertAlmostEqual(istek, cikis, delta=0.004)
            self.assertLessEqual(cikis, tavan + 1e-9)        # kenarda durabilecek hızın gazı aşılmaz
        self.assertGreater(sum(v for *_, v in L) / len(L), 0.3)      # önce: 0,19 m/sn

    def test_kenarda_yine_durur(self):
        d = self.kur((0.3, 0.3, 0.3), duvar=kutu(-3, -3, 9, 9))
        zeminli(d)
        K = d.a.kipler["gezinti"]
        self.assertTrue(d.bas("gezinti")["tamam"])
        d.sur(2.0)
        self.assertGreater(d.v, 0.25)
        d.p.dusme.kesik[1] = True
        d.sur(0.1)
        self.assertEqual((K.acik, K.neden), (False, "Önde zemin yok"))
        self.assertLessEqual(d.p.out_t, 0.0)


class Sallan(Taban):
    def cukur(self, derin=1.5, gucsuz=8.0, bosta=False, **kw):
        """Tekerler çukurda: motorun itişi (gaz × gucsuz, m/sn²) yamacın en dik yerini (derin) tek başına aşamaz. bosta: teker döner, gövde durur."""
        d = self.kur((0.0, 0.0, 0.0), duvar=kw.pop("duvar", kutu(-3, -3, 3, 3)), **kw)
        d.teker, d.X = 0.0, 0.0

        def fizik(dt):
            o = d.p.out_t if d.p.out_t > 0 or not d.p.esc_fwd else 0.0
            if bosta:
                d.teker += (o * d.g["v_full_mps"] - d.teker) * min(1.0, dt / 0.15)
                d.hiz.ilerle(d.teker, dt)
                d.p.yardim.h.g_boy = 0.0
                return
            it = o * gucsuz
            a = it - (derin * math.sin(math.pi * d.X / 0.12) if abs(d.X) < 0.12 else 0.0)
            surt = 0.25
            if abs(d.v) < 0.01 and abs(a) < surt:
                a, d.v = 0.0, 0.0
            else:
                a -= math.copysign(surt, d.v if abs(d.v) >= 0.01 else a) + 1.2 * d.v
            d.v += a * dt
            d.X += d.v * dt
            d.x = d.X
            d.p.yardim.h.g_boy += (a / 9.81 - d.p.yardim.h.g_boy) * min(1.0, dt / 0.08)
            d.hiz.ilerle(d.v, dt)
        d.fizik = fizik
        return d, d.a.kipler["sallan"]

    def test_tek_yone_gazla_cikamayan_arac_sallanarak_cikar(self):
        d, K = self.cukur()
        d.sur(3.0, (1.0, 0.0))
        self.assertLess(abs(d.X), 0.1)                       # sürücü tek yöne basınca çıkamıyor
        self.assertTrue(d.a.telemetri()["asistan"]["sallan"]["oneri"])
        d.sur(1.0, (0.0, 0.0))
        self.assertTrue(d.bas("sallan")["tamam"])
        L = []
        d.sur(14.0, None, lambda d: L.append((d.p.out_t, abs(d.v))))
        self.assertEqual((K.acik, K.neden, K.tamam), (False, "Kurtuldu", True))
        self.assertGreater(abs(d.X), 0.12)
        self.assertLess(abs(d.X), 0.6)                       # çıkınca gitmeyi sürdürmez
        self.assertTrue(2 <= K.hamle <= sallan.HAMLE, K.hamle)
        self.assertLessEqual(max(t for t, _ in L), d.cfg["modes"][0]["limit"])
        self.assertGreaterEqual(min(t for t, _ in L), -d.cfg["reverse_limit"])
        self.assertLess(max(v for _, v in L), 0.6)

    def test_cikamazsa_hamle_ve_sure_siniriyla_biter_ve_dinlenir(self):
        d, K = self.cukur(derin=9.0)
        self.assertTrue(d.bas("sallan")["tamam"])
        t, L = d.t0, []
        d.sur(20.0, None, lambda d: L.append((d.p.out_t, d.t0) if K.acik else None))
        self.assertEqual((K.acik, K.hamle, K.neden), (False, sallan.HAMLE, "Kurtulamadı, aracı elle kaldır"))
        L = [q for q in L if q]
        self.assertLess(L[-1][1] - t, 15.0)
        sure = en = 0.0
        for o, _ in L:
            sure = sure + 0.02 if abs(o) > 0.02 else 0.0
            en = max(en, sure)
        self.assertLess(en, 0.65)                            # duran motora kesintisiz gaz
        self.assertGreater(min(o for o, _ in L), -0.16)
        self.assertLess(min(o for o, _ in L), -0.03)         # geri hamle gerçekten verildi
        self.assertEqual(d.a.mesaj({"is": "sallanBas", "onay": True}, KIM)["yazi"], "Motor dinleniyor, biraz bekle")

    def test_teker_bosa_donerse_kurtuldu_demez(self):
        d, K = self.cukur(bosta=True)
        self.assertTrue(d.bas("sallan")["tamam"])
        d.sur(20.0)
        self.assertEqual((K.acik, K.tamam), (False, False))

    def test_teker_sensoru_kopuksa_govde_yuruyunce_durur(self):
        d, K = self.cukur(derin=0.0)
        d.hiz.var = True
        ilerle = d.hiz.ilerle
        d.hiz.ilerle = lambda v, dt: ilerle(0.0, dt)         # tel koptu: darbe hiç gelmez, kart "0" der
        self.assertTrue(d.bas("sallan")["tamam"])
        d.sur(6.0)
        self.assertEqual((K.acik, K.neden), (False, "Tekerlek hız sensörü ölçmüyor"))
        self.assertLess(abs(d.X), 0.6)

    def test_geride_ya_da_onde_yer_yoksa_baslamaz(self):
        for x0, x1, yazi in ((-0.45, 3, "Arkada yer yok"), (-3, 0.8, "Önde yer yok")):
            d, K = self.cukur(duvar=kutu(x0, -3, x1, 3))
            r = d.bas("sallan")
            self.assertEqual((r["tamam"], r["yazi"]), (False, yazi))
            d.sur(1.0)
            self.assertEqual(d.p.out_t, 0.0)

    def test_bosluk_susan_sensor_ve_stop(self):
        d, K = self.cukur()
        zeminli(d)
        d.p.dusme.kesik[-1] = True
        self.assertEqual(d.bas("sallan")["yazi"], "Arkada zemin yok")
        d.p.dusme.kesik[-1] = False
        d.p.yardim.h.taze = lambda now: False
        self.assertEqual(d.a.mesaj({"is": "sallanBas"}, KIM)["yazi"], "Hareket sensörü ölçmüyor")
        d.p.yardim.h.taze = lambda now: True
        for kes, neden in ((lambda: d.p.dusme.kesik.update({-1: True}) if isinstance(d.p.dusme.kesik, dict) else d.p.dusme.kesik.__setitem__(-1, True), "Arkada zemin yok"),
                           (lambda: setattr(d.p, "locked", True), None)):
            d, K = self.cukur(derin=9.0)
            zeminli(d)
            self.assertTrue(d.bas("sallan")["tamam"])
            d.sur(1.0)
            self.assertTrue(K.acik)
            kes()
            d.sur(0.1)
            self.assertFalse(K.acik)
            self.assertEqual(d.p.out_t, 0.0)
            if neden:
                self.assertEqual(K.neden, neden)

    def test_akim_siniri_hamleyi_keser(self):
        d, K = self.cukur(derin=9.0)
        self.assertTrue(d.bas("sallan")["tamam"])
        d.sur(0.6)
        d.p.battery.a_ham = 28.0
        L = []
        d.sur(8.0, None, lambda d: L.append(abs(d.p.out_t)))
        self.assertTrue(K.zorlandi)
        self.assertLess(sum(o > 0.02 for o in L), 40)        # her hamle ilk çevrimlerde kesildi

    def test_birakinca_durur(self):
        d, K = self.cukur(derin=9.0)
        self.assertTrue(d.bas("sallan")["tamam"])
        d.sur(1.0)
        d.a.mesaj({"is": "birak"}, KIM)
        d.sur(0.1)
        self.assertEqual((K.acik, K.neden, d.p.out_t), (False, "Düğmeyi bıraktın", 0.0))


class Gel(Taban):
    def telefon(self, uzak=1.6, yan=0.0, bakis=0.0, z=0.25, duvar=(), **kw):
        """uzak: burundan telefona."""
        d = self.kur((0.0, 0.0, 0.0), duvar=duvar, **kw)
        d.tel, d.gizli = [d.g["front_m"] + uzak, yan], False

        def levhalar(d):
            f, r = d.goreli(*d.tel)
            return [] if d.gizli or f < 0.05 else [S.levha(18, f, r, z, 180 - math.degrees(d.yon) + bakis, 0.055)]
        d.levhalar = levhalar
        return d, d.a.kipler["gel"]

    def ara(self, d):
        c, s = math.cos(d.yon), math.sin(d.yon)
        return math.hypot(d.tel[0] - d.x - d.g["front_m"] * c, d.tel[1] - d.y - d.g["front_m"] * s)

    def test_yavas_gelir_bir_metre_kala_durur(self):
        for kw in ({}, {"yan": 0.35, "tohum": 2}, {"yan": -0.3, "bakis": 20, "tohum": 3}):
            d, K = self.telefon(**kw)
            r = d.bas("gel")
            self.assertTrue(r["tamam"], r)
            v = []
            d.sur(8.0, None, lambda d: v.append(d.v))
            self.assertEqual((K.neden, K.tamam), ("Yanına geldi", True), kw)
            self.assertAlmostEqual(self.ara(d), 1.0, delta=0.12)
            self.assertLess(max(v), 0.5)
            self.assertGreaterEqual(min(v), -0.01)
            self.assertAlmostEqual(d.v, 0.0, places=2)

    def test_isaret_kaybolursa_durur(self):
        d, K = self.telefon(uzak=1.7)
        self.assertTrue(d.bas("gel")["tamam"])
        d.sur(1.4)
        self.assertGreater(d.v, 0.12)
        d.gizli, x = True, d.x
        d.sur(0.75)
        self.assertEqual((K.acik, K.neden), (False, "İşaret kayboldu"))
        d.gizli = False
        d.sur(2.0)                                           # işaret geri gelse de kendiliğinden başlamaz
        self.assertFalse(K.acik)
        self.assertLess(d.x - x, 0.35)

    def test_isaretsiz_yakin_ve_arada_engel_varken_acilmaz(self):
        d, K = self.telefon()
        d.gizli = True
        self.assertEqual(d.bas("gel")["yazi"], "Telefondaki işaret görünmüyor")
        d, K = self.telefon(uzak=0.95)
        self.assertEqual(d.bas("gel")["yazi"], "Araç zaten yanında")
        d, K = self.telefon(duvar=[("c", 0.85, 0.0, 0.05)])
        self.assertEqual(d.bas("gel")["yazi"], "Önde engel var")

    def test_yolda_araya_giren_durdurur_ve_birakma(self):
        d, K = self.telefon(uzak=1.7)
        self.assertTrue(d.bas("gel")["tamam"])
        d.sur(1.4)
        d.duvar = [("c", d.x + d.g["front_m"] + 0.4, 0.0, 0.05)]
        d.sur(0.2)
        self.assertEqual((K.acik, K.neden), (False, "Önde engel var"))
        d.sur(1.5)
        self.assertGreater(d.pay(), 0.15)
        d, K = self.telefon(uzak=1.7)
        self.assertTrue(d.bas("gel")["tamam"])
        d.sur(1.2)
        d.a.mesaj({"is": "birak"}, KIM)
        d.sur(0.1)
        self.assertEqual((K.acik, K.neden), (False, "Düğmeyi bıraktın"))
        self.assertLessEqual(d.p.out_t, 0.0)

    def test_baska_isarete_gitmez(self):
        d, K = self.telefon()
        d.levhalar = lambda d: [S.levha(1, *d.goreli(*d.tel), 0.25, 180, 0.12)]
        self.assertFalse(d.bas("gel")["tamam"])


class Gecit(Taban):
    def test_yanlis_soz_vermez(self):
        """Kamera ayarı, dokunuş ve sensör hatalıyken: dar boşluğa "sığar", geniş boşluğa "sığmaz" hiç denmez."""
        d, r = self.kur(), random.Random(5)
        K, g, karar = d.m.ayar["kamera"], d.g, 0
        arac = 2 * g["half_width_m"]
        for i in range(400):
            kal, w, x = i % 2 == 0, r.uniform(0.28, 0.75), r.uniform(0.35, 1.2)
            k = dict(K)
            k["egim_deg"] += r.uniform(-1, 1) * gecit.EGIM_HATA[kal]
            k["yukseklik_m"] += r.uniform(-1, 1) * gecit.YUKSEK_HATA[kal]
            m, X, L = r.uniform(-0.1, 0.1), x + g["front_m"], r.choice((0.15, 2.0))
            q = [gecit.piksel(k, x, y, g["front_m"]) for y in (m - w / 2, m + w / 2)]
            q = [(a[0] + r.uniform(-6, 6) / 640, a[1] + r.uniform(-6, 6) / 480) for a in q]
            e = [("d", X, m - w / 2, X, m - w / 2 - L), ("d", X, m + w / 2, X, m + w / 2 + L)]
            U = [{**u, "g": bm.park_group(u), "d": olc(u, e)} for u in d.cfg["sonars"]]
            for u in U:
                u["st"] = "none" if u["d"] is None else "ok"
            s = gecit.olc(K, g, U, *q, kal)["karar"]
            karar += s != "emin_degil"
            self.assertFalse(s == "sigar" and w < arac or s == "sigmaz" and w > arac, (kal, w, x, s))
        self.assertGreater(karar, 100)                       # hep "emin değilim" diyen bir ölçer işe yaramaz

    def test_yarim_metreden_soyler(self):
        d = self.kur()
        K, g = d.m.ayar["kamera"], d.g
        for w, karar in ((0.34, "sigmaz"), (0.44, "emin_degil"), (0.58, "sigar")):
            q = [gecit.piksel(K, 0.6, y, g["front_m"]) for y in (w / 2, -w / 2)]      # sıra önemsiz
            X = 0.6 + g["front_m"]
            e = [("d", X, s * w / 2, X, s * 2) for s in (-1, 1)]
            U = [{**u, "g": bm.park_group(u), "d": olc(u, e), "st": "none" if olc(u, e) is None else "ok"} for u in d.cfg["sonars"]]
            o = gecit.olc(K, g, U, *q, True)
            self.assertEqual(o["karar"], karar, (w, o))
            self.assertLessEqual(o["en_az"], w + 0.005)
            self.assertGreaterEqual(o["en_cok"], w - 0.005)

    def test_mesaj_dururken_ve_bozuk_dokunus(self):
        d = self.kur()
        d.bak_as = "gecit"
        d.sur(0.5)
        t = d.a.telemetri()["asistan"]["gecit"]
        self.assertGreater(len(t["cizim"]), 3)
        for sol, sag, yazi in ((None, [1], "Boşluğun iki kenarına dokun"), ([0.2, float("nan")], [0.8, 0.9], "Boşluğun iki kenarına dokun"),
                               ([0.2, 0.1], [0.8, 0.1], "Kenarın yere değdiği yere dokun"), ([0.2, 0.43], [0.8, 0.43], "Boşluk uzak, biraz yaklaş")):
            self.assertEqual(d.a.mesaj({"is": "gecitOlc", "sol": sol, "sag": sag}, KIM)["gecit"]["neden"], yazi)
        d.p.v = 0.5
        self.assertFalse(d.a.mesaj({"is": "gecitOlc", "sol": [0.2, 0.9], "sag": [0.8, 0.9]}, KIM)["tamam"])

    def test_onundeki_baska_engel(self):
        d = self.kur()
        K, g = d.m.ayar["kamera"], d.g
        q = [gecit.piksel(K, 0.6, y, g["front_m"]) for y in (-0.29, 0.29)]
        U = [{**u, "g": bm.park_group(u), "st": "ok", "d": 0.3} for u in d.cfg["sonars"] if u["id"] in ("F2", "F3")]
        self.assertEqual(gecit.olc(K, g, U, *q, True)["neden"], "Boşluğun önünde başka bir şey var")


class Zemin(unittest.TestCase):
    def setUp(self):
        self.k = tempfile.TemporaryDirectory()
        self.addCleanup(self.k.cleanup)
        self.z = self.yeni()

    def yeni(self):
        z = zemin_tani.ZeminTani(self.k.name)
        self.addCleanup(z.kayit.kapat, 1.0)
        return z

    def sur(self, zemin, v=1.0, sn=12.0, tohum=1, z=None):
        z, a = z or self.z, SahteArac(0.329, tohum=tohum)
        a.zemin, z.v, z.uygun = zemin, v, True
        for _ in range(int(sn * 100)):
            z.ornek(0.0, a.imu(v, 0.0))
        return z

    def test_uc_zemini_ayirir(self):
        for i, (ad, karakter) in enumerate(zemin_tani.ZEMIN.items()):
            for v in (0.7, 1.5, 2.6):
                z = self.sur(ad, v, tohum=i + 1, z=self.yeni())
                self.assertEqual(z.tur, ad, (ad, v))
                self.assertEqual(z.oneri("normal"), None if karakter == "normal" else karakter)

    def test_kendisi_degistirmez_ve_temkinsizi_onermez(self):
        self.sur("asfalt")
        self.assertIsNone(self.z.oneri("kaygan"))
        self.assertIsNone(self.z.oneri("hali"))              # öğretilmemiş iz daha hızlı bir karakter önermeye yetmez
        self.sur("hali", tohum=4)
        self.assertEqual(self.z.oneri("eco"), "hali")
        self.assertIsNone(self.z.oneri("hali"))
        self.assertIsNone(self.z.oneri("kaygan"))

    def test_ogretilen_iz_saklanir_ve_fabrikanin_yerine_gecer(self):
        self.assertEqual(self.z.ogren("cam", 0.0), "Geçersiz istek")
        for ad, yer in (("asfalt", "parke"), ("hali", "hali")):      # bu evin asfaltı fabrikanın parkesi gibi titriyor
            self.assertIsNone(self.z.ogren(ad, 0.0))
            self.sur(yer, sn=15)
            self.assertIsNone(self.z.ogrenen)
        self.z.kayit.kapat(1.0)
        z = self.sur("parke", tohum=9, z=self.yeni())
        self.assertEqual(sorted(z.iz), ["asfalt", "hali"])
        z.sil()
        self.assertEqual(z.ozet("normal")["ogretilen"], [])

    def test_iki_zemin_ogretilince_hali_karakterinden_normale_oner(self):
        for ad in ("asfalt", "hali"):
            self.z.ogren(ad, 0.0)
            self.sur(ad, sn=15)
        self.sur("asfalt", tohum=6)
        self.assertEqual((self.z.oneri("hali"), self.z.oneri("kaygan")), ("normal", None))

    def test_simdi_degil_deyince_zemin_degisene_kadar_susar(self):
        self.sur("hali")
        self.z.sustur = self.z.tur
        self.sur("hali", tohum=2)
        self.assertIsNone(self.z.oneri("normal"))
        self.sur("parke", tohum=3)
        self.assertEqual(self.z.oneri("normal"), "kaygan")

    def test_belirsiz_ve_bozuk_ornek(self):
        self.assertIsNone(self.z.bak(1.0, (2.0, 2.0)))
        for s in ({}, {"az": None}, {"az": float("nan")}):
            self.z.ornek(0.0, s)
        self.assertEqual(self.z.yavas, 0.0)
        z = zemin_tani.ZeminTani(self.k.name, ts=0.05)
        self.addCleanup(z.kayit.kapat, 1.0)
        self.assertFalse(z.olculur)
        self.assertEqual(z.ogren("hali", 0.0), "Bu hareket sensörü titreşimi ölçemiyor")


class ZeminArac(Taban):
    def test_pilotla_onerir_ama_karakteri_degistirmez(self):
        d = self.kur()
        yol, a = [], SahteArac(0.329, tohum=2)
        a.zemin = "hali"

        def her(d):
            for _ in range(2):
                d.hiz.ornekler.append((d.t0, a.imu(d.v, 0.0)))
            yol.append(d.p.karakter.secili)
        d.sur(1.0, (0.0, 0.0))
        eski = d.p.karakter.secili
        d.sur(16.0, (1.0, 0.0), her)
        self.assertGreater(d.v, 0.5)
        o = d.a.telemetri()["asistan"]["zemin"]
        self.assertEqual((o["tur"], o["oneri"], set(yol)), ("hali", "hali", {eski}))
        d.a.mesaj({"is": "zeminSus"}, KIM)
        self.assertIsNone(d.a.telemetri()["asistan"]["zemin"]["oneri"])

    def test_hata_surusu_durdurmaz(self):
        d = self.kur()
        d.a.zemin.adim = lambda *a: 1 / 0
        with self.assertLogs("zifyr", "ERROR"):
            d.sur(1.0, (1.0, 0.0))
        d.sur(1.0, (1.0, 0.0))
        self.assertGreater(d.v, 0.2)


class Yokus(unittest.TestCase):
    def setUp(self):
        self.h = types.SimpleNamespace(yokus=0.0, m={"devrilme": types.SimpleNamespace(on=False)}, taze=lambda now: True)
        self.p = types.SimpleNamespace(yardim=types.SimpleNamespace(h=self.h, bozuk=None), v=0.0, inp={"t": 0.0}, out_t=0.0, notice=None)
        self.y, self.t = yokus_birak.YokusBirak(), 100.0

    def sur(self, sn):
        for _ in range(int(sn / 0.02)):
            self.t += 0.02
            self.y.adim(self.t, 0.02, self.p)
        return self.y.durum

    def test_egimde_durunca_soyler_duzde_susar(self):
        self.assertIsNone(self.sur(3.0))
        self.h.yokus = 3.0
        self.assertIsNone(self.sur(3.0))
        self.h.yokus = 6.0
        self.assertIsNone(self.sur(0.8))
        self.assertEqual(self.sur(0.6), "duruyor")
        self.assertEqual((self.p.notice[0], self.y.ozet()["yon"]), (yokus_birak.DURUYOR, "arka"))
        ilk = self.p.notice
        self.sur(10.0)
        self.assertIs(self.p.notice, ilk)                    # yalnız bir kez
        self.h.yokus = 2.8
        self.assertEqual(self.sur(0.5), "duruyor")
        self.h.yokus = 2.0
        self.assertIsNone(self.sur(0.1))

    def test_kayma_baslayinca_haber_verir_ve_yineler(self):
        self.h.yokus = -7.0
        self.sur(1.5)
        self.p.v = 0.05
        self.assertEqual(self.sur(0.14), "kayiyor")
        self.assertEqual(self.p.notice[0], yokus_birak.KAYIYOR)
        self.assertEqual(self.y.ozet()["yon"], "on")
        t = self.p.notice[1]
        self.p.v = 0.4
        self.sur(5.0)
        self.assertGreater(self.p.notice[1], t)
        self.assertAlmostEqual(self.y.ozet()["kayan"], 2.0, delta=0.1)
        self.p.v = 0.0
        self.assertEqual(self.sur(0.7), "duruyor")

    def test_gazla_gidince_ve_sensor_susunca_susar(self):
        self.h.yokus = 7.0
        self.sur(1.5)
        self.p.inp["t"] = 0.3
        self.assertIsNone(self.sur(0.02 * 2))
        self.p.inp["t"] = 0.0
        self.p.v = 0.5                                       # yokuş aşağı boşta yuvarlanıyor, hiç durmadı
        self.assertIsNone(self.sur(3.0))
        self.p.v = 0.0
        self.h.taze = lambda now: False
        self.assertIsNone(self.sur(3.0))


class YokusArac(Taban):
    def test_kilitliyken_de_soyler_ve_araca_komut_vermez(self):
        d = self.kur()
        h = d.p.yardim.h
        d.p.locked = True
        e = math.radians(8)
        h.u = (math.sin(e), 0.0, math.cos(e))
        d.sur(1.5)
        self.assertEqual(d.a.telemetri()["asistan"]["yokus"], {"durum": "duruyor", "derece": 8, "yon": "arka", "kayan": 0.0})
        self.assertEqual(d.p.out_t, 0.0)


class EkrandakiIsaret(unittest.TestCase):
    def test_telefondaki_resim_aracin_aradigi_isaret(self):
        """Panel ve iPhone "Yanıma gel" işaretini kendileri çizer: gel.ISARET değişirse resimler de değişmeli."""
        import re
        from pathlib import Path
        from tools import isaret_bas
        beyaz = [[not x for x in r] for r in isaret_bas.desen(gel.ISARET)]
        pi = Path(__file__).resolve().parent.parent
        yol = re.search(r'fill="#fff" d="([^"]*)"', (pi / "static/surus-yardimci.js").read_text(encoding="utf-8")).group(1)
        web = [[False] * 8 for _ in range(8)]
        for x, y, n in re.findall(r"M(\d) (\d)h(\d)v1", yol):
            for k in range(int(n)):
                web[int(y)][int(x) + k] = True
        self.assertEqual(web, beyaz)
        swift = pi.parent / "simulasyon" / "uygulama" / "ios" / "Zifyr" / "KendiSurus.swift"
        if swift.exists():                                       # araçta yalnız pi klasörü vardır
            satir = re.search(r"beyaz = \[([^\]]*)\]", swift.read_text(encoding="utf-8")).group(1)
            self.assertEqual([[c == "1" for c in s] for s in re.findall(r'"([01]{8})"', satir)], beyaz)

if __name__ == "__main__":
    unittest.main()
