# -*- coding: utf-8 -*-
"""Kendi giden sürüş ve algı (asistan.py): gerçek Pilot, asistan ve park sensörü zinciriyle, aracın Pilot'un bilmediği ayrı fiziğinde."""
import json
import math
import random
import tempfile
import unittest

import asistan

try:
    import cv2  # noqa: F401
except ImportError:
    raise unittest.SkipTest("OpenCV yok")

from tests.asistan_ortak import KIM, Ag, Taban, kutu
from tests.isaret_ortak import S
import hareketli
import konvoy
import oda_izi
import yasak
import yer_park
from kip_ortak import DUSME_YOK

ODA = kutu(-0.5, -0.5, 4.5, 3.5)


def en_az_pay(d, sn, bitince=None):
    en, vm = [9.9], [0.0]

    def her(d):
        en[0], vm[0] = min(en[0], d.pay()), max(vm[0], abs(d.v))
    for _ in range(int(sn / 0.5)):
        d.sur(0.5, None, her)
        if bitince and bitince():
            break
    return en[0], vm[0]


class Yasak(Taban):
    def test_alana_girince_hiz_bir_tavani_iner_cikinca_kalkar(self):
        d = self.kur(yer_hata=0.04, mod=2)
        d.a.yasak.ekle("alan", [[3.0, -1.0], [8.0, 1.0]])
        low = d.cfg["modes"][0]["limit"]
        self.assertGreater(d.cfg["modes"][2]["limit"], 1.5 * low)
        goren, dis = [], []

        def her(d):
            (goren if d.a.yasak.kisik else dis).append((d.x, d.p.out_t))
        d.sur(0.2, (0, 0))
        d.sur(9.0, (0.5, 0.0), her)
        self.assertTrue(goren and dis)
        self.assertLessEqual(max(t for _, t in goren), low + 1e-9)
        self.assertGreater(max(t for _, t in dis), 1.2 * low)
        self.assertLess(min(x for x, _ in goren) + d.g["front_m"], 3.05)      # burun sınırı geçmeden
        self.assertFalse(d.a.yasak.kisik)                    # arkadan çıktı
        self.assertGreater(d.x, 8.0)

    def test_fren_kisilmaz(self):
        d = self.kur(yer_hata=0.04)
        d.a.yasak.ekle("duvar", [[0, -1], [0, 1]])
        d.sur(0.1)
        self.assertTrue(d.a.yasak.kisik)
        low = d.cfg["modes"][0]["limit"]
        d.p.esc_fwd, d.p.v = True, 1.0
        self.assertEqual(d.a._gaz(-0.9, d.p), -0.9)
        self.assertEqual(d.a._gaz(0.9, d.p), low)
        d.p.esc_fwd, d.p.v = False, -0.2
        self.assertEqual(d.a._gaz(-0.9, d.p), -low)

    def test_icerideyken_yer_kaybolursa_sinir_kalkmaz(self):
        y = yasak.Yasak(tempfile.mkdtemp())
        y.ekle("alan", [[1, -1], [3, 1]])
        y.adim(None, 0.455)
        self.assertEqual((y.durum, y.kisik), ("bilinmiyor", False))
        y.adim((2, 0, 0, 0.05), 0.455)
        y.adim(None, 0.455)
        self.assertEqual((y.durum, y.kisik), ("bilinmiyor", True))
        y.adim((6, 0, 0, 0.05), 0.455)
        self.assertFalse(y.kisik)

    def test_kayit_ve_gecersiz_cizim(self):
        k = tempfile.mkdtemp()
        y = yasak.Yasak(k)
        for tur, n in (("alan", [[0, 0], [0.05, 0.05]]), ("duvar", [[0, 0]]), ("alan", "x"), ("alan", None), ("top", [[0, 0], [1, 1]]),
                       ("duvar", [[0, 0], [float("nan"), 1]]), ("duvar", [[0, 0], [900, 1]]), ("duvar", [[True, 0], [2, 1]])):
            self.assertIsNotNone(y.ekle(tur, n), (tur, n))
        self.assertIsNone(y.ekle("duvar", [[0, 0], [2, 0]]))
        self.assertIsNone(y.ekle("alan", [[0, 0], [2, 1]]))
        y.kayit.kapat(2.0)
        z = yasak.Yasak(k)
        self.assertEqual([b["tur"] for b in z.v["bolge"]], ["duvar", "alan"])
        z.sil(0)
        self.assertEqual([b["tur"] for b in z.v["bolge"]], ["alan"])
        for _ in range(20):
            son = z.ekle("duvar", [[0, 0], [2, 0]])
        self.assertIn("En çok", son)
        z.sil()
        self.assertFalse(z.var)

    def test_oda_ogretilmeden_cizilmez(self):
        d = self.kur()
        r = d.a.mesaj({"is": "yasakEkle", "tur": "duvar", "nokta": [[0, 0], [1, 0]]}, KIM)
        self.assertEqual((r["tamam"], r["yazi"]), (False, "Önce odayı öğret"))


class Hareketli(Taban):
    def olay(self, duvar, sn=4.0, surucu=None, bas=(0.0, 0.0, 0.0)):
        d = self.kur(bas, duvar=duvar)
        d.sur(1.0)
        d.t1 = d.t0
        o = []

        def her(d):
            h = d.a.hareketli.ozet(d.t0)
            if h:
                o.append((round(d.t0 - d.t1, 2), h["yer"], h["yaklasiyor"]))
        d.sur(sn, surucu, her)
        return o

    def test_duran_aracin_arkasindan_ve_yanindan_gecen_soylenir(self):
        for ad, f in (("arka", lambda t: ("c", -1.2, -1.5 + 0.7 * t, 0.12)), ("sol", lambda t: ("c", 1.6 - 0.7 * t, -0.8, 0.12)), ("sag", lambda t: ("c", -1.2 + 0.7 * t, 0.8, 0.12))):
            o = self.olay(lambda d, f=f: [f(d.t0 - getattr(d, "t1", d.t0))])
            self.assertIn(ad, {x[1] for x in o}, o[:3])

    def test_duran_oda_uyari_vermez(self):
        self.assertEqual(self.olay(ODA, bas=(0.6, 0.6, 0.4)), [])

    def test_yavas_giderken_duran_engel_hareketli_sayilmaz(self):
        for s in (0.0, 0.6, -0.6):
            o = self.olay(ODA + kutu(2.0, 1.2, 2.6, 1.8), sn=5.0, surucu=(0.45, s), bas=(0.2, 1.5, 0.0))
            self.assertLess(len(o), 0.05 * 250, (s, len(o), o[:4]))

    def test_yavas_giderken_arkadan_yetisen_soylenir(self):
        o = self.olay(lambda d: [("c", d.x - 1.5 + 1.0 * min(1.0, d.t0 - getattr(d, "t1", d.t0)), 0.1, 0.12)], surucu=(0.45, 0.0))
        self.assertIn(("arka", True), {x[1:] for x in o})

    def test_dur_kalkta_duvar_hareketli_sayilmaz(self):
        r, kotu = random.Random(3), []
        for i in range(30):
            d = self.kur((r.uniform(-0.2, 3.8), r.uniform(-1.6, 1.6), r.uniform(-3.1, 3.1)), duvar=kutu(-1.3, -2.5, 4.7, 2.5))
            d.sur(1.0)
            for s in (1, r.choice((-1, 0, 1)), r.choice((-1, 0, 1))):
                for sn, k in ((0.45, (0.5, s)), (1.2, (0, 0))):
                    d.sur(sn, k, lambda d, i=i: d.a.hareketli.ozet(d.t0) and kotu.append(i))
        self.assertLessEqual(len(set(kotu)), 1, set(kotu))

    def test_hizliyken_susar(self):
        h = hareketli.Hareketli(self.kur().cfg)
        u = {"id": "x", "g": "rear", "f": -0.1, "r": 0.0, "a": 180.0, "st": "ok", "d": 1.4}
        for i in range(60):
            h.adim(i * 0.02, 0.02, [{**u, "d": 1.4 - i * 0.02}], 1.5, 0.0)
        self.assertIsNone(h.ozet(1.2))


class Mesafe(Taban):
    """Öndeki aracın arka yüzü 40 cm'lik düz bir yüzeydir."""

    def pist(self, hiz, konvoyda=False, ivme=1.5, sn=12.0):
        ag = Ag()
        d = self.kur(ag=ag)
        d.on, d.von = 2.2, 1.2
        d.duvar = lambda _: [("d", d.on, -0.2, d.on, 0.2)]
        self.assertTrue(d.a.mesaj({"is": "mesafe", "acik": True}, KIM) is None and d.a.mesafe.acik)
        o = None
        if konvoyda:
            o = konvoy.Konvoy(tempfile.mkdtemp(), ag.hat)
            o.yeni_kod()
            o.sec("on")
            d.a.mesaj({"is": "konvoyKod", "kod": o.kod}, KIM)
            self.assertTrue(d.a.mesaj({"is": "konvoy", "rol": "arka"}, KIM)["tamam"])
        T, d.ara, d.hizlar = [None], [], []

        def her(d):
            h = 1.35 if T[0] is None else hiz(T[0])
            dv = max(-ivme * 0.02, min(0.03, h - d.von))
            d.von += dv
            d.on += d.von * 0.02
            if T[0] is not None:
                T[0] += 0.02
                d.ara.append(d.on - d.x - d.g["front_m"])
                d.hizlar.append((T[0], d.v))
            if o:
                o.adim(d.t0, d.von, dv < -0.01)
        d.sur(0.2, (0, 0))
        d.sur(2.0, (1.36 / (d.cfg["modes"][0]["limit"] * d.g["v_full_mps"]), 0), her)
        s = d.p.konfor.sabit
        self.assertIsNone(s.ac(d.p, "ws", d.t0))
        T[0] = 0.0
        d.sur(sn, (0, 0), her)
        return d, s

    def test_ondeki_yavaslayinca_yavaslar_acilinca_secilen_hiza_doner(self):
        d, s = self.pist(lambda t: 1.2 if t < 4 else 0.6 if t < 9 else 1.6)
        self.assertTrue(s.acik, s.neden)
        ara = [v for t, v in d.hizlar if 7.5 < t < 9]
        self.assertAlmostEqual(sum(ara) / len(ara), 0.6, delta=0.1)
        self.assertGreater(min(d.ara), 0.6)
        self.assertAlmostEqual(d.v, s.hedef, delta=0.08)

    def test_ondeki_durunca_carpmadan_durur_kisa_durusta_kalkar_uzunda_birakir(self):
        d, s = self.pist(lambda t: 1.2 if t < 4 else 0.0 if t < 5.5 else 1.3)
        self.assertTrue(s.acik, s.neden)
        self.assertGreater(d.v, 1.0)
        d, s = self.pist(lambda t: 1.2 if t < 4 else 0.0, ivme=5.0)
        self.assertEqual((s.acik, s.neden), (False, "Öndeki durdu, hazır olunca yeniden aç"))
        self.assertGreater(min(d.ara), 0.35)
        self.assertLess(d.v, 0.02)

    def test_konvoyda_fren_haberi_sensorden_once_yavaslatir(self):
        t = {}
        for k in (False, True):
            d, s = self.pist(lambda t: 1.3 if t < 4 else 0.0, konvoyda=k, ivme=2.0)
            t[k] = next(t for t, v in d.hizlar if t > 4 and v < 0.9 * s.hedef) if s.acik else next(t for t, v in d.hizlar if t > 4 and v < 1.0)
            self.assertGreater(min(d.ara), 0.35)
        self.assertLess(t[True], t[False] - 0.3)

    def test_bes_kmsa_ustunde_acilmaz_kapaliyken_eski_davranis(self):
        d = self.kur(mod=1)
        d.sur(0.2, (0, 0))
        d.sur(3.0, (0.7, 0))
        self.assertGreater(d.p.v * 3.6, 6)
        d.a.mesafe.acik = True
        self.assertIn("En çok 5 km/sa", d.p.konfor.sabit.ac(d.p, "ws", d.t0))
        d.a.mesafe.acik = False
        self.assertIsNone(d.p.konfor.sabit.ac(d.p, "ws", d.t0))

    def test_hata_gazi_keser_ve_birakir(self):
        d, s = self.pist(lambda t: 1.3, sn=0.5)
        d.a.mesafe._hedef = lambda *a: 1 / 0
        with self.assertLogs("zifyr", "ERROR"):
            d.sur(0.1, (0, 0))
        self.assertEqual((s.acik, s.neden), (False, "Mesafe koruma hata verdi"))

    def test_acikken_degistirilmez(self):
        d, s = self.pist(lambda t: 1.3, sn=0.5)
        self.assertFalse(d.a.mesaj({"is": "mesafe", "acik": False}, KIM)["tamam"])
        self.assertTrue(d.a.mesafe.acik)


class Konvoy(unittest.TestCase):
    def ikili(self):
        ag = Ag()
        a, b = (konvoy.Konvoy(tempfile.mkdtemp(), ag.hat) for _ in range(2))
        a.yeni_kod()
        self.assertIsNone(b.kod_yaz(" ".join(a.kod[i:i + 4] for i in (0, 4, 8)).lower()))      # boşluklu ve küçük harfli
        self.assertIsNone(a.sec("on"))
        self.assertIsNone(b.sec("arka"))
        return ag, a, b

    def test_arkadaki_duyar_susunca_unutur(self):
        ag, a, b = self.ikili()
        for i in range(20):
            a.adim(i * 0.02, 0.8, i > 10)
            b.adim(i * 0.02, 0.0, False)
        self.assertEqual(b.oncu(0.4), {"v": 0.8, "fren": True})
        self.assertIsNone(a.oncu(0.4))
        self.assertIsNone(b.oncu(0.4 + konvoy.ESKI_S))

    def test_yabanci_bozuk_ve_yinelenen_ileti_gecmez(self):
        ag, a, b = self.ikili()
        p = a.paket(0.5, True)
        self.assertEqual(b.coz(p), {"v": 0.5, "fren": True})
        self.assertIsNone(b.coz(p))                          # yineleme
        c = konvoy.Konvoy(tempfile.mkdtemp(), ag.hat)
        c.yeni_kod()
        self.assertIsNone(b.coz(c.paket(0.5, True)))
        q = a.paket(0.5, False)
        self.assertIsNone(b.coz(q[:-3] + b"9" + q[-2:]))
        for kotu in (b"", b"x" * 40, b"\xff" * 300, b"0" * 5000):
            self.assertIsNone(b.coz(kotu))
        for v in ({"o": 1, "n": 5, "v": 1}, {"o": "z", "n": "5", "v": 1}, {"o": "z", "n": 5, "v": "nan"}, {"o": "z", "n": 5}, [1], {"o": "z", "n": 5, "v": -3}):
            g = json.dumps(v).encode()
            self.assertIsNone(b.coz(b._imza(g) + g), v)

    def test_kod_denetimi_ve_acilista_kapali(self):
        k = tempfile.mkdtemp()
        a = konvoy.Konvoy(k, Ag().hat)
        self.assertEqual(a.sec("on"), "Önce konvoy kodunu belirle")
        for x in ("", "abc", None, 5, "O" * 12, "A" * 13):
            self.assertIsNotNone(a.kod_yaz(x), x)
        a.yeni_kod()
        a.sec("on")
        a.kayit.kapat(2.0)
        b = konvoy.Konvoy(k, Ag().hat)
        self.assertEqual((b.kod, b.rol, b.hat), (a.kod, None, None))

    def test_gercek_hat_acilir_ve_beklemez(self):
        h = konvoy.Hat(0)                                    # 0: boş bir kapı
        try:
            self.assertEqual(h.al(), [])
        finally:
            h.close()


class Kurallar(Taban):
    """Üç kipin ortak güvenlik kuralları."""

    def suren(self, ad="gezinti", **kw):
        d = self.kur((0.3, 0.3, 0.3), duvar=kutu(-3, -3, 9, 9), **kw)
        self.assertTrue(d.bas(ad)["tamam"])
        d.sur(1.5)
        self.assertGreater(d.v, 0.15)
        return d, d.a.kipler[ad]

    def durdu(self, d, K, neden):
        d.sur(0.1)
        self.assertEqual((K.acik, K.neden), (False, neden))
        x, y = d.x, d.y
        d.sur(2.0)                                           # parmak basılı kalsa da kendiliğinden başlamaz
        self.assertFalse(K.acik)
        self.assertLess(math.hypot(d.x - x, d.y - y), 0.15)
        self.assertLess(abs(d.v), 0.01)

    def test_dugme_birakilinca_ve_telefon_susunca_durur(self):
        d, K = self.suren()
        d.a.mesaj({"is": "birak"}, KIM)
        self.durdu(d, K, "Düğmeyi bıraktın")
        d, K = self.suren()
        d.tut_as = False
        d.sur(0.42)
        self.durdu(d, K, "Telefon bağlantısı koptu")

    def test_stop_surucu_ve_susan_sensor(self):
        d, K = self.suren()
        d.p.locked = True
        d.sur(0.1)
        self.assertFalse(K.acik)
        self.assertLessEqual(d.p.out_t, 0.0)
        d, K = self.suren()
        d.p.command("ws", 0.0, 0.3, False)
        self.durdu(d, K, "Sürücü devraldı")
        d, K = self.suren()
        d.hiz.var = False
        d.sur(1.0)
        self.assertFalse(K.acik)
        d, K = self.suren()
        d.sonar_bozuk = {u["id"]: None for u in d.cfg["sonars"]}
        d.sur(0.1)
        d.park.set = lambda x: [u.update(st="fault", d=None) for u in d.park.units.values() if u["id"] == "F2"]
        d.sur(0.2)
        self.assertFalse(K.acik)

    def test_dusme_sensoru_yoksa_yalniz_onayla(self):
        d = self.kur(duvar=kutu(-3, -3, 9, 9))
        r = d.bas("gezinti", onay=False)
        self.assertEqual((r["tamam"], r["yazi"], r["onay"]), (False, DUSME_YOK, True))
        self.assertFalse(d.a.kipler["gezinti"].acik)
        self.assertTrue(d.a.telemetri()["asistan"]["dusmeYok"])
        self.assertTrue(d.bas("gezinti")["tamam"])

    def test_dusme_sensoru_takili_ama_suskunsa_acilmaz(self):
        d = self.kur(duvar=kutu(-3, -3, 9, 9))
        d.p.dusme.acik = True
        d.p.dusme.durum = {k: "yok" for k in d.p.dusme.durum}
        self.assertFalse(d.bas("gezinti")["tamam"])

    def test_gaz_hiz_bir_tavanini_asmaz(self):
        d = self.kur((0.3, 0.3, 0.3), duvar=kutu(-3, -3, 9, 9), mod=2)
        d.bas("gezinti")
        en = []
        d.sur(6.0, None, lambda d: en.append((d.p.out_t, d.v)))
        self.assertLessEqual(max(t for t, _ in en), d.cfg["modes"][0]["limit"])
        self.assertLess(max(v for _, v in en), 0.56)         # 2 km/sa

    def test_yazilim_hatasi_kipi_kapatir_surusu_durdurmaz(self):
        d, K = self.suren()
        d.a.olcer.adim = lambda *a: 1 / 0
        with self.assertLogs("zifyr", "ERROR"):
            d.sur(0.1)
        self.assertFalse(K.acik)
        d.tut_as = False
        d.sur(1.0, (0, 0))
        d.sur(1.5, (0.6, 0.0))
        self.assertGreater(d.v, 0.2)
        self.assertIn("hata verdi", d.a.mesaj({"is": "gezintiBas", "onay": True}, KIM)["yazi"])

    def test_oteki_telefon_acamaz_ama_durdurur(self):
        d, K = self.suren()
        self.assertEqual(d.a.mesaj({"is": "gezintiBas"}, 99)["yazi"], "Başka ekrandan sürülüyor")
        d.a.mesaj({"is": "birak"}, 99)
        self.assertEqual(K.neden, "Telefondan durduruldu")

    def test_bos_ve_bozuk_iletiler(self):
        d = self.kur()
        for m in ({}, {"is": None}, {"is": []}, {"is": "izle", "ne": {}}, {"is": "yasakSil", "no": "x"}, {"is": "konvoy", "rol": []}, {"is": "rotaBitir"}, {"is": "izBitir"},
                  {"is": "konvoyKod", "kod": {}}, {"is": "birak"}, {"is": "tut"}, {"is": "yerParkBas", "tur": []}):
            d.a.mesaj(m, KIM)
        json.dumps(d.a.telemetri())


GECIT = [("d", *a, *b) for q in [((0, 0), (3.0, 0), (3.0, 2.0), (4.0, 2.0), (4.0, 5.0), (0.5, 5.0), (0.5, 2.0), (2.1, 2.0), (2.1, 0.9), (0, 0.9))] for a, b in zip(q, q[1:] + q[:1])]


class DarYol(Taban):
    """Hamle araması (dar_yol.py) duvarları tam bilinen geçitte: yol yazılımın gördüğüne değil, yalnız geometriye bağlı."""

    def ara(self, en, yer=(2.13, 0.45, 0.0), geri=True, kor=()):
        import dar_yol
        D, P = [((0, 0), (3.0, 0)), ((3.0, 0), (3.0, 5.0)), ((0, en), (3.0 - en, en)), ((3.0 - en, en), (3.0 - en, 5.0))], set()
        for (x0, y0), (x1, y1) in D:
            n = int(math.dist((x0, y0), (x1, y1)) / 0.03)
            P |= {(round((x0 + (x1 - x0) * i / n) / 0.05) * 0.05, round((y0 + (y1 - y0) * i / n) / 0.05) * 0.05) for i in range(n + 1)}
        d = self.kur(yer, duvar=ODA)
        g = d.p.cfg["geometry"]
        A = dar_yol.Arama(d.p.pa, list(d.p.sonar.units.values()), g, math.radians(g["max_steer_deg"]), sorted(P), [(x / 10, en / 2, 0.0, 0.0) for x in range(6, 22)], yer, geri, kor)
        while not A.bitti:
            A.adim(500)
        return A

    def test_90_cm_donulur_55_cm_donulmez(self):
        A = self.ara(0.90)
        self.assertTrue(A.yol)
        self.assertEqual(A.yol[-1][0], 1)                    # son hamle hep ileri, açık yola
        self.assertIsNone(self.ara(0.55, (2.13, 0.275, 0.0)).yol)

    def test_geri_yasaksa_geri_hamle_yazmaz(self):
        for yer in ((2.13, 0.45, 0.0), (1.2, 0.45, 0.0)):
            self.assertTrue(all(q[0] > 0 for q in self.ara(0.90, yer, geri=False).yol or ()))

    def test_olmayan_hamle_yeniden_onerilmez(self):
        a = self.ara(0.90).yol
        b = self.ara(0.90, kor=[(2.13, 0.45, 0.0, a[0][0], a[0][1])]).yol
        self.assertNotEqual(a[0][:2], b[0][:2] if b else None)


class Gezinti(Taban):
    def test_bos_odada_dolasir_carpmaz(self):
        yol = []
        for t, bas in enumerate(((0.7, 1.5, 0.2), (0.6, 0.8, 0.6), (1.0, 2.2, -0.5))):
            d = self.kur(bas, duvar=ODA, tohum=t)
            self.assertTrue(d.bas("gezinti")["tamam"])
            K = d.a.kipler["gezinti"]
            pay, v = en_az_pay(d, 25, lambda K=K: not K.acik)
            self.assertGreater(pay, 0.12)
            self.assertLess(v, 0.45)
            yol.append(d.hiz.yol)
        self.assertGreater(sum(yol) / 3, 6.0, yol)

    def test_kosede_sikisir_ve_soyler(self):
        d = self.kur((1.0, 0.0, 0.0), duvar=[("d", 3.0, -0.6, 3.0, 0.6), ("d", 0, -0.6, 3.0, -0.6), ("d", 0, 0.6, 3.0, 0.6)])
        self.assertTrue(d.bas("gezinti")["tamam"])
        K = d.a.kipler["gezinti"]
        pay, _ = en_az_pay(d, 20, lambda: not K.acik)
        self.assertFalse(K.acik)
        self.assertIn("Sıkıştı", K.neden)
        d.sur(1.0)
        self.assertGreater(min(pay, d.pay()), 0.1)

    def test_donecek_yer_kalmadan_doner(self):
        """Ortasında direk olan oda: araç eskiden köşeye yönelip 2–3 m sonra sıkışıyordu. Şimdi gördüğü yüzeylere göre yanını erken seçer."""
        for tohum, bas in ((10, (2.62, 2.43, -1.59)), (22, (0.68, 2.62, -0.87))):
            with self.subTest(bas=bas):
                d = self.kur(bas, duvar=ODA + [("c", 2.0, 1.5, 0.25)], tohum=tohum)
                self.assertTrue(d.bas("gezinti")["tamam"])
                K = d.a.kipler["gezinti"]
                pay, _ = en_az_pay(d, 20, lambda K=K: not K.acik)
                self.assertTrue(K.acik, K.neden)
                self.assertGreater(d.hiz.yol, 5.0)
                self.assertGreater(pay, 0.2)

    def takili(self, d, coz=lambda ham: ("zemin", 0.07)):
        """Arka düşme sensörü takılı ve ölçüyor."""
        d.p.dusme.acik, d.p.dusme._coz = True, coz
        d.sur(0.3)
        return d.a.kipler["gezinti"]

    CIKMAZ = [("d", 3.0, -0.9, 3.0, 0.9), ("d", 0, -0.9, 3.0, -0.9), ("d", 0, 0.9, 3.0, 0.9)]

    def test_sikisinca_kisa_geri_cikar(self):
        """Arkayı gören sensörler ölçüyorsa sıkıştığı yerden geri çıkar, hiçbir yere değmez, sonra yine ileri gider."""
        d = self.kur((1.9, 0.0, 0.0), duvar=self.CIKMAZ)
        K = self.takili(d)
        self.assertIsNone(K.geri_neden(d.p))
        self.assertTrue(d.bas("gezinti")["tamam"])
        v, geri = [], []
        pay, _ = en_az_pay(d, 25, lambda: v.append(d.v) or geri.append(bool(K.geri or K.plan)) or not K.acik)
        self.assertTrue(any(geri), K.neden)
        self.assertLess(min(v), -0.1)
        self.assertGreater(min(v), -0.35)                    # geride hız en az ileri kadar kısık
        self.assertGreater(pay, 0.04)

    def test_sensor_yoksa_geri_cikmaz(self):
        """Düşme sensörü takılı değil, ölçmüyor ya da arka park sensörü sustu: bugünkü gibi durur ve nedenini söyler."""
        for ad, hazirla, soz in (("takili degil", lambda d: None, "arka düşme sensörü takılı değil"),
                                 ("olcmuyor", lambda d: self.takili(d, lambda ham: ("yok", None)), "düşme sensörü"),):
            with self.subTest(ad):
                d = self.kur((1.9, 0.0, 0.0), duvar=self.CIKMAZ)
                hazirla(d)
                K = d.a.kipler["gezinti"]
                y, v = d.bas("gezinti"), []
                if y["tamam"]:
                    en_az_pay(d, 20, lambda: v.append(d.v) or not K.acik)
                    self.assertFalse(K.acik)
                    self.assertGreater(min(v), -0.03)
                    self.assertIn(soz, K.neden)
                self.assertIn(soz, K.geri_neden(d.p))

    def test_geri_cikarken_zemin_bitince_durur(self):
        d = self.kur((1.9, 0.0, 0.0), duvar=self.CIKMAZ)
        K = self.takili(d)
        self.assertTrue(d.bas("gezinti")["tamam"])
        for _ in range(1000):
            d.adim()
            if d.v < -0.1:
                break
        self.assertLess(d.v, -0.1)
        d.p.dusme._coz = lambda ham: ("bosluk", None)
        yol = d.x
        d.sur(1.5)
        self.assertFalse(K.acik)
        self.assertAlmostEqual(d.v, 0.0, delta=0.03)
        self.assertLess(yol - d.x, 0.15)

    def test_dar_l_gecidini_hamlelerle_doner(self):
        """90 cm'lik L geçit: önce 16 başlangıcın hiçbiri dönemiyordu. Araç ileri-geri hamleleri hesaplar; her denemede pay korunur, dördünden
        en az ikisi köşeyi döner (ölçüm: kendi-surus.md)."""
        import gezinti
        donen = 0
        for tohum, bas in ((1, (0.78, 0.36, 0.09)), (2, (0.61, 0.43, -0.10)), (3, (0.60, 0.42, 0.08)), (4, (0.55, 0.55, 0.04))):
            with self.subTest(bas=bas):
                d = self.kur(bas, duvar=GECIT, tohum=tohum)
                K = self.takili(d)
                self.assertTrue(d.bas("gezinti")["tamam"])
                self.assertEqual(d.p.pa.a["stop_m"], 0.25)
                hiz, geri = [], []
                pay, v = en_az_pay(d, 60, lambda: hiz.append(d.v) or geri.append(K.geri_say) or not K.acik or d.y > 1.7)
                self.assertGreater(pay, 0.04)
                self.assertLess(v, 0.45)
                self.assertGreater(min(hiz), -0.35)
                self.assertLessEqual(max(geri), gezinti.GERI_SAY)
                donen += d.y > 1.7
        self.assertGreaterEqual(donen, 2)

    def test_kapali_ucta_capraz_duran_arac_kalkar(self):
        """Eskiden bu iki duruşta düğme hiç açılmazdı: çok hamleli dönüş araç dururken aranır, hiçbir yere değmeden çıkar."""
        for tohum, bas in ((9, (0.41, 0.45, -0.15)), (15, (0.36, 0.41, 0.15))):
            with self.subTest(bas=bas):
                d = self.kur(bas, duvar=GECIT, tohum=tohum)
                K = self.takili(d)
                self.assertTrue(d.bas("gezinti")["tamam"])
                pay, v = en_az_pay(d, 30, lambda: not K.acik)
                self.assertGreater(d.hiz.yol, 1.0, K.neden)
                self.assertGreater(pay, 0.04)
                self.assertLess(v, 0.45)

    def test_gecitte_kapaninca_ne_yapilacagini_soyler(self):
        """70 cm'lik kapalı uçta dönecek yer yoktur: değmeden durur, sahibine ne yapacağını söyler."""
        d = self.kur((1.0, 0.0, 0.0), duvar=[("d", 3.0, -0.35, 3.0, 0.35), ("d", 0, -0.35, 3.0, -0.35), ("d", 0, 0.35, 3.0, 0.35), ("d", 0, -0.35, 0, 0.35)])
        K = self.takili(d)
        self.assertTrue(d.bas("gezinti")["tamam"])
        pay, _ = en_az_pay(d, 170, lambda: not K.acik)
        self.assertFalse(K.acik)
        self.assertIn("elle açık yöne çevir", K.neden)
        self.assertGreater(pay, 0.02)

    def test_bicimler_siniri_asmaz(self):
        """Dört biçim de yalnız yön ve yavaşlık seçer: hiçbiri tavanı aşmaz, hepsi gezer."""
        import gezinti
        for b, v in gezinti.BICIM.items():
            with self.subTest(b):
                self.assertLessEqual(v[2], gezinti.Gezinti.HIZ)
                d = self.kur((0.7, 1.5, 0.2), duvar=ODA)
                K = self.takili(d)
                self.assertTrue(d.a.mesaj({"is": "gezintiBicim", "bicim": b}, KIM)["tamam"])
                self.assertTrue(d.bas("gezinti")["tamam"])
                pay, hiz = en_az_pay(d, 25, lambda: not K.acik)
                self.assertGreater(pay, 0.04)
                self.assertLess(hiz, 0.30 if b == "sakin" else 0.45)
                self.assertGreater(d.hiz.yol, 2.5, K.neden)

    def test_bicim_saklanir_ve_anlatilir(self):
        d = self.kur((0.7, 1.5, 0.2), duvar=ODA)
        self.assertEqual(d.a.kipler["gezinti"].bicim, "kasif")
        self.assertTrue(d.a.mesaj({"is": "gezintiBicim", "bicim": "sakin"}, KIM)["tamam"])
        for x in ("hizli", None, [], 3):
            self.assertFalse(d.a.mesaj({"is": "gezintiBicim", "bicim": x}, KIM)["tamam"])
        self.assertEqual(asistan.denetle({"gezinti": d.a.v["gezinti"]})["gezinti"], "sakin")
        self.assertEqual(asistan.denetle({"gezinti": ["x"]})["gezinti"], "kasif")
        d.a.mesaj({"is": "izle", "ne": "gezinti"}, KIM)
        d.sur(0.1)
        o = d.a.telemetri()["asistan"]["gezinti"]
        self.assertEqual((o["bicim"], len(o["bicimler"])), ("sakin", 4))
        self.assertIn("düşme", o["geriNeden"])

    def test_oyuncu_isiklari(self):
        import isik_anlam
        px = [("sill", 0, 0, i / 9, 0.0) for i in range(10)] + [("v", 0, 0, 0.0, i / 5 - 1) for i in range(11)] + [("tail", 0, 0, 0.0, 0.0)]
        once = [(0.0, 0.5, 0.5)] * 21 + [(1.0, 0.0, 0.0)]
        a, b = (isik_anlam.oyun(once, px, f, 1.0) for f in (0.0, 1.5))
        self.assertNotEqual(a, b)
        self.assertEqual(a[-1], once[-1])                    # stop bandına dokunmaz
        self.assertTrue(all(0.0 <= k <= 1.0 for q in a + b for k in q))

    def test_hafiza_yalniz_yan_secer(self):
        """Aklında kalan yüzey aracı ne hızlandırır ne durdurur: hız ve sıkışma o anki sensörlerdendir."""
        d = self.kur((0.7, 1.5, 0.2), duvar=ODA)
        d.bas("gezinti")
        d.sur(2.0)
        K = d.a.kipler["gezinti"]
        K.harita = {(i, 0): (d.a.olcer.x + 0.5 * math.cos(i), d.a.olcer.y + 0.5 * math.sin(i), d.a.olcer.toplam) for i in range(60)}      # her yan dolu
        o = K.bak(d.p)
        self.assertIn(K._sec(d.p)[0], o.values())
        d.sur(1.0)
        self.assertTrue(K.acik, K.neden)

    def test_yasak_bolgeye_girmez(self):
        d = self.kur((0.0, 0.0, 0.0), duvar=kutu(-3, -3, 9, 9), yer_hata=0.04)
        d.a.yasak.ekle("alan", [[2.0, -6.0], [6.0, 6.0]])
        d.bas("gezinti")
        en = []
        d.sur(20, None, lambda d: en.append(max(x for x, _ in d.koseler())))
        self.assertLess(max(en), 2.05)
        self.assertGreater(d.hiz.yol, 1.0)


class Rota(Taban):
    def ogret(self, d, *parca):
        d.sur(0.5)
        self.assertTrue(d.a.mesaj({"is": "rotaOgret"}, KIM)["tamam"])
        d.sur(0.3, (0, 0))
        for sn, t, s in parca:
            d.sur(sn, (t, s))
        d.sur(1.5, (0, 0))
        r = d.a.mesaj({"is": "rotaBitir"}, KIM)
        self.assertTrue(r["tamam"], r)
        iz, d.iz = list(d.iz), []
        return iz

    PARCA = ((3, 0.5, 0.0), (4, 0.5, 0.6), (2, 0.5, -0.4))

    def test_yolu_tekrar_eder(self):
        d = self.kur(yer_hata=0.05)
        iz = self.ogret(d, *self.PARCA)
        son = d.x, d.y
        d.x, d.y, d.yon = 0.08, 0.08, 0.1
        self.assertTrue(d.bas("rota")["tamam"])
        K, sap = d.a.kipler["rota"], []
        for _ in range(80):
            d.sur(0.5, None, lambda d: sap.append(min(math.hypot(d.x - a, d.y - b) for a, b, _ in iz[::6])))
            if not K.acik:
                break
        self.assertEqual((K.neden, K.tamam), ("Rota bitti", True))
        self.assertLess(max(sap), 0.15)
        self.assertLess(math.dist(son, (d.x, d.y)), 0.2)

    def test_engelde_ve_yer_kaybinda_durur(self):
        d = self.kur(yer_hata=0.05)
        self.ogret(d, *self.PARCA)
        d.x, d.y, d.yon = 0.0, 0.0, 0.0
        d.duvar = [("d", 1.9, -0.4, 1.9, 0.4)]
        d.bas("rota")
        K = d.a.kipler["rota"]
        pay, _ = en_az_pay(d, 15, lambda: not K.acik)
        self.assertEqual(K.neden, "Önde engel var")
        self.assertGreater(pay, 0.1)
        d.sur(1.0)
        d.duvar, d.x = [], 0.0
        d.bas("rota")
        d.sur(2.0)
        self.assertTrue(K.acik, K.neden)
        d.a._yer_bul = lambda: None
        d.sur(0.1)
        self.assertEqual(K.neden, "Aracın yeri belirsiz, bir oda işaretine yaklaş")

    def test_acilmama_nedenleri_ve_silme(self):
        d = self.kur(yer_hata=0.05)
        self.assertEqual(d.bas("rota")["yazi"], "Önce bir rota öğret")
        self.ogret(d, *self.PARCA)
        d.x, d.y, d.yon = 0.0, 1.2, 0.0
        self.assertIn("rotanın üstünde değil", d.bas("rota")["yazi"])
        d.x, d.y, d.yon = 0.0, 0.0, math.pi
        self.assertIn("rotanın üstünde değil", d.bas("rota")["yazi"])
        d.a.mesaj({"is": "rotaSil"}, KIM)
        self.assertIsNone(d.a.kipler["rota"].v)
        self.assertFalse(any(y.exists() for y in d.a.kipler["rota"].kayit.yuva))

    def test_geri_gidilen_yol_ogretilmez(self):
        d = self.kur(yer_hata=0.05)
        d.sur(0.5)
        d.a.mesaj({"is": "rotaOgret"}, KIM)
        d.sur(0.3, (0, 0))
        d.sur(3.0, (-0.6, 0))
        self.assertIn("yalnız ileri", d.a.kipler["rota"].bozan)

    def test_oda_bilinmeden_ogretilmez(self):
        d = self.kur()
        self.assertIn("yeri bilinmiyor", d.a.mesaj({"is": "rotaOgret"}, KIM)["yazi"])


class YerPark(Taban):
    def gec(self, tur, boy, yan=1, y0=0.45, tohum=1):
        k = lambda x0, x1: kutu(x0, min(yan * y0, yan * (y0 + 0.4)), x1, max(yan * y0, yan * (y0 + 0.4)))      # noqa: E731
        d = self.kur((-0.3, 0, 0), duvar=k(0.2, 1.2) + k(1.2 + boy, 2.5 + boy), tohum=tohum)
        d.bak_as = "yerPark"
        d.sur(2.5)
        d.sur(0.1, (0, 0))
        while d.x < 1.2 + boy + (0.25 if tur == "dik" else 0.35):
            d.sur(0.1, (0.34, 0))
        d.sur(1.5, (0, 0))
        return d, d.a.kipler["yerPark"]

    def surdur(self, d, K, tur):
        r = d.bas("yerPark", tur=tur)
        self.assertTrue(r["tamam"], r)
        pay, v = en_az_pay(d, 45, lambda: not K.acik)
        self.assertGreater(pay, 0.04)
        self.assertLess(v, 0.56)
        self.assertEqual((K.neden, K.tamam), ("Yerine park etti", True))

    def test_boslugu_olcer(self):
        for boy, yan in ((0.95, 1), (1.6, -1)):
            d, K = self.gec("paralel", boy, yan)
            t, = K.yerler()
            self.assertEqual(t.yan, yan)
            self.assertLess(t.yer["u1"] - t.yer["u0"], boy + 0.02)      # geniş ölçmek tehlikeli, dar ölçmek değil
            self.assertGreater(t.yer["u1"] - t.yer["u0"], boy - 0.2)
            self.assertAlmostEqual(t.yer["v"], 0.45, delta=0.03)

    def test_paralel_park(self):
        for yan in (1, -1):
            d, K = self.gec("paralel", 1.65, yan, tohum=2 + yan)
            self.surdur(d, K, "paralel")
            self.assertLess(abs(math.degrees(d.yon)), 8)
            y = [q * yan for _, q in d.koseler()]
            x = [q for q, _ in d.koseler()]
            self.assertGreater(min(y), 0.40)                 # gövde yoldan çekildi
            self.assertTrue(1.2 < min(x) and max(x) < 1.2 + 1.65)

    def test_dik_park(self):
        d, K = self.gec("dik", 0.95, 1, 0.55, tohum=2)
        self.surdur(d, K, "dik")
        self.assertAlmostEqual(math.degrees(d.yon), -90, delta=8)

    def test_dar_bosluk_ve_yakin_gecis_acilmaz(self):
        d, K = self.gec("paralel", 1.1)
        self.assertEqual(d.bas("yerPark", tur="paralel")["yazi"], "Boşluk dar")
        d, K = self.gec("paralel", 1.65, y0=0.30)
        self.assertIn("çok yakın", d.bas("yerPark", tur="paralel")["yazi"])
        d = self.kur()
        self.assertIn("Boş yer bulunmadı", d.bas("yerPark", tur="paralel")["yazi"])

    def test_araya_giren_durdurur(self):
        d, K = self.gec("paralel", 1.65)
        self.assertTrue(d.bas("yerPark", tur="paralel")["tamam"])
        d.sur(1.6)
        self.assertLess(d.v, -0.1)
        d.duvar = d.duvar + [("c", d.x - 0.65, d.y, 0.1)]
        pay, _ = en_az_pay(d, 6, lambda: not K.acik)
        d.sur(1.0)
        self.assertFalse(K.acik)
        self.assertIn("Arkada engel", K.neden)
        self.assertGreater(min(pay, d.pay()), 0.05)

    def test_uc_noktali_donus(self):
        d = self.kur((0, 0, 0), duvar=[("d", -6, -1.1, 6, -1.1), ("d", -6, 1.1, 6, 1.1)])
        self.assertTrue(d.bas("yerPark", tur="donus")["tamam"])
        K = d.a.kipler["yerPark"]
        pay, _ = en_az_pay(d, 60, lambda: not K.acik)
        self.assertEqual((K.neden, K.tamam), ("Yönünü çevirdi", True))
        self.assertAlmostEqual(abs(math.degrees(d.yon)) % 360, 180, delta=10)
        self.assertGreater(pay, 0.15)
        d = self.kur((0, 0, 0), duvar=[("d", -6, -0.45, 6, -0.45), ("d", -6, 0.45, 6, 0.45)])
        r = d.bas("yerPark", tur="donus")
        en_az_pay(d, 30, lambda: not d.a.kipler["yerPark"].acik)
        self.assertFalse(d.a.kipler["yerPark"].tamam)
        self.assertTrue(r["yazi"] or "yer" in d.a.kipler["yerPark"].neden)

    def test_plan_hesabi_govdeyle_carpismaz(self):
        g = self.kur().g
        yer = {"u0": 0.0, "u1": 1.5, "v": 0.45, "derin": None, "yan": 1}
        h = yer_park.paralel(g, yer, (1.9, 0.0, 0.0))
        self.assertIsNotNone(yer_park.sinanir(g, yer, (1.9, 0.0, 0.0), h, 0.03))
        x, y, th = yer_park.sinanir(g, yer, (1.9, 0.0, 0.0), h, 0.03)
        self.assertAlmostEqual(th, 0.0, delta=0.02)
        self.assertIsNone(yer_park.paralel(g, {**yer, "u1": 1.1}, (1.9, 0.0, 0.0)))


class GercekTanima(Taban):
    """Oda konumu taklit edilmez: yapay kamera görüntüsünden işaretler üretimdeki tanıyıcıyla okunur."""

    def test_yasak_bolge_ve_rota_isaretlerle(self):
        M = {60: (4.0, 0.3, 180), 61: (3.0, 1.5, -90), 63: (-1.0, 0.4, 0), 64: (1.0, -1.5, 90)}
        d = self.kur()
        d.levhalar = lambda d: [S.levha(no, f, r, 0.2, a - math.degrees(d.yon)) for no, (x, y, a) in M.items() for f, r in [d.goreli(x, y)] if 0.1 < f < 4.5]
        d.o.oda.harita = {"isaret": {str(n): [x, y, math.radians(a)] for n, (x, y, a) in M.items()}, "hata": 0.0}
        self.assertIsNone(d.a.yer())
        self.assertTrue(d.a.mesaj({"is": "yasakEkle", "tur": "duvar", "nokta": [[2.4, -2], [2.4, 2]]}, KIM)["tamam"])
        d.x, d.yon = -0.8, 0.05
        d.sur(0.2, (0, 0))                                   # hiçbir ekran açık değil: yasak bölge oda konumunu kendisi izletir
        d.sur(2.5, (0.45, 0.1))
        d.sur(1.0, (0, 0))
        x, y, th, _ = d.a.yer()
        self.assertLess(math.hypot(x - d.x, y - d.y), 0.2)
        self.assertEqual(d.a.yasak.durum, "disarda")
        self.assertTrue(d.a.mesaj({"is": "rotaOgret"}, KIM)["tamam"])
        bas = d.x, d.y, d.yon
        d.sur(0.2, (0, 0))
        gir = []
        d.sur(4.5, (0.45, 0.0), lambda d: d.a.yasak.kisik and gir.append(d.x + d.g["front_m"]))
        self.assertTrue(1.6 < min(gir) < 2.3, gir[:1])
        d.sur(1.0, (0, 0))
        self.assertTrue(d.a.mesaj({"is": "rotaBitir"}, KIM)["tamam"])
        d.a.yasak.sil()
        son = d.x
        d.x, d.y, d.yon = bas
        d.o.oda.k = None                                     # araç elle başa taşındı: yeri yeniden bulunur
        d.a.mesaj({"is": "izle", "ne": "rota"}, KIM)
        d.sur(0.2, (0, 0))
        d.bak_as = "rota"
        d.sur(1.5, (0.35, 0.0))
        d.sur(1.0, (0, 0))
        r = d.bas("rota")
        self.assertTrue(r["tamam"], r)
        for _ in range(40):
            d.sur(0.5)
            if not d.a.kipler["rota"].acik:
                break
        self.assertEqual(d.a.kipler["rota"].neden, "Rota bitti")
        self.assertLess(abs(d.x - son), 0.25)


class OdaIzi(Taban):
    def test_duvarlar_gercek_yerinde_cizilir_kaydedilir_silinir(self):
        d = self.kur((0.3, 0.3, 0.0), duvar=ODA, yer_hata=0.04)
        d.sur(0.5)
        d.a.mesaj({"is": "izBasla"}, KIM)
        self.assertEqual(d.a.mesaj({"is": "izBitir"}, KIM)["tamam"], False)
        d.sur(0.2, (0, 0))
        d.sur(6, (0.5, 0.0))
        d.sur(6, (0.5, 0.95))
        d.sur(5, (0.5, 0.0))
        self.assertTrue(d.a.mesaj({"is": "izBitir"}, KIM)["tamam"])
        n = [(a * oda_izi.GOZ_M, b * oda_izi.GOZ_M) for a, b in d.a.iz.v["nokta"]]
        uz = sorted(min(abs(x + 0.5), abs(x - 4.5), abs(y + 0.5), abs(y - 3.5)) for x, y in n)
        self.assertGreater(len(n), 60)
        self.assertLess(uz[len(uz) // 2], 0.15)
        self.assertLess(uz[int(0.9 * len(uz))], 0.5)
        d.a.iz.kayit.kapat(2.0)
        z = oda_izi.OdaIzi(d.veri.name)
        self.assertEqual(len(z.v["nokta"]), len(n))
        z.sil()
        self.assertFalse(any(y.exists() for y in z.kayit.yuva))
        self.assertEqual(z.ozet(0)["durum"], "bos")

    def test_yalniz_ekrani_acikken_yollanir(self):
        d = self.kur((0.3, 0.3, 0.0), duvar=ODA)
        self.assertNotIn("nokta", d.a.telemetri()["asistan"]["iz"])
        d.bak_as = "iz"
        d.sur(0.1)
        self.assertIn("nokta", d.a.telemetri()["asistan"]["iz"])


if __name__ == "__main__":
    unittest.main()
