# -*- coding: utf-8 -*-
"""Çizgi takibi: sentetik görüntülerle bant bulma (kesişme, parlama, gölge, kopma) ve kapalı çevrim (gerçek Pilot + ayrı fizik).
Ölçüm tablosu: python3 -m tests.test_cizgi"""
import math
import time
import unittest

try:
    import cv2  # noqa: F401
except ImportError:
    raise unittest.SkipTest("OpenCV yok")

import numpy as np

from tests.isaret_ortak import Dunya, S, bm, cizgi, isaret
from tests.test_takip import istek_ve_cikis

A = isaret.VARSAYILAN
B = cizgi.CizgiBulucu(A)


def duz(x0=-1.0, x1=5.0, **kw):
    z = S.Zemin(-1.5, -2.5, 6, 2.5, **kw)
    z.bant([(x0, 0), (x1, 0)])
    return z


def yay(R, aci=5.2, giris=1.2):
    """Düz giriş, sonra R yarıçaplı sağ viraj."""
    p = [(-1.2, 0.0), (giris, 0.0)] + [(giris + R * math.sin(t), R - R * math.cos(t)) for t in np.linspace(0, aci, 160)]
    z = S.Zemin(-1.5, -1, giris + R + 0.8, 2 * R + 1)
    z.bant(p)
    return z, p


def bul(z, x=0.0, y=0.0, a=0.0, **kw):
    kw = {"gurultu": 4, "bulanik": 0.6, **kw}
    return B.bul(S.ciz([], zemin=(z, x, y, a), **kw))


def hata(z, x=0.0, y=0.0, a=0.0, beklenen=lambda x: 0.0, **kw):
    """(görülen boy, en büyük yan sapma) m; bant bulunamadıysa None."""
    c = cizgi.ilk_zincir(bul(z, x, y, a, **kw))
    if not c:
        return None
    return c[-1][0], max(abs(q - beklenen(p)) for p, q in c)


class Goruntu(unittest.TestCase):
    def iyi(self, r, boy=0.45, sapma=0.008):
        self.assertIsNotNone(r)
        self.assertGreaterEqual(r[0], boy)
        self.assertLess(r[1], sapma)

    def test_duz_ve_kaymis(self):
        self.iyi(hata(duz()), 0.55, 0.004)
        self.iyi(hata(duz(), y=-0.03, beklenen=lambda x: 0.03), 0.55, 0.004)

    def test_kor_bolge(self):
        """Kamera burnun ilk ≈ 7 cm'sini görmez; görünen ilk satır bunun hemen ötesinde."""
        k = A["kamera"]
        a = math.radians(k["egim_deg"]) + math.atan(k["boy"] / 2 / k["fy"])
        kor = k["ileri_m"] + k["yukseklik_m"] / math.tan(a) - 0.455
        self.assertAlmostEqual(kor, 0.069, delta=0.002)
        self.assertLess(min(q[0][0] for q in bul(duz())) - kor, 0.03)

    def test_zemin_ve_isik(self):
        for ton, isik in ((90, 1.0), (165, 0.35), (165, 1.4), (220, 1.0)):
            with self.subTest(ton=ton, isik=isik):
                self.iyi(hata(duz(ton=ton), isik=isik))

    def test_acik_bant(self):
        z = S.Zemin(-1.5, -2.5, 6, 2.5, ton=60)
        z.bant([(-1, 0), (5, 0)], ton=230)
        b = cizgi.CizgiBulucu({**A, "cizgi": {"renk": "acik"}})
        self.assertGreater(len(cizgi.ilk_zincir(b.bul(S.ciz([], zemin=(z, 0, 0, 0), gurultu=4)))), 40)

    def test_kesisme_duz_devam_eder(self):
        for aci in (90, 60, 45, 30):
            with self.subTest(aci=aci):
                z, t = duz(), math.radians(aci)
                z.bant([(0.75 - 2 * math.cos(t), -2 * math.sin(t)), (0.75 + 2 * math.cos(t), 2 * math.sin(t))])
                self.iyi(hata(z), 0.50, 0.02)

    def test_kopma(self):
        z = S.Zemin(-1.5, -2.5, 6, 2.5)
        z.bant([(-1, 0), (0.68, 0)])
        z.bant([(0.78, 0), (5, 0)])
        self.iyi(hata(z))
        z = S.Zemin(-1.5, -2.5, 6, 2.5)                     # 25 cm boşluk: ötesine atlanmaz
        z.bant([(-1, 0), (0.68, 0)])
        z.bant([(0.93, 0), (5, 0)])
        self.assertLess(hata(z)[0], 0.26)

    def test_golge(self):
        z = duz()
        z.golge([(0.6, -2), (0.85, -2), (0.95, 2), (0.7, 2)])                # yolu kesen gölge
        self.iyi(hata(z))
        z = duz()
        z.golge([(0.3, 0.004), (3, 0.004), (3, 2), (0.3, 2)])               # kenarı bandın tam üstünden giden gölge
        self.iyi(hata(z), 0.40, 0.012)
        z = duz()
        z.golge([(0.3, 0.05), (3, 0.05), (3, 0.09), (0.3, 0.09)], 0.6)      # yanında ince uzun gölge
        self.iyi(hata(z))

    def test_yalniz_golge_cizgi_sayilmaz(self):
        z = S.Zemin(-1.5, -2.5, 6, 2.5)
        z.golge([(0.3, 0.0), (3, 0.0), (3, 2), (0.3, 2)])                   # yarım düzlem gölge: tek yanlı kenar
        self.assertIsNone(hata(z))
        z = S.Zemin(-1.5, -2.5, 6, 2.5)
        for y in np.arange(-2.4, 2.4, 0.3):                                  # karo derzleri: 4 mm
            z.bant([(-1, y), (5, y)], en=0.004, ton=90)
        self.assertIsNone(hata(z))

    def test_parlama(self):
        """Bandın üstüne düşen parlama en kötü kısa bir kopma gibi davranır, yön değiştirmez."""
        for g in (60, 120, 200):
            for yer in ((0.5, 0.62), (0.6, 0.75), (0.4, 0.55)):
                with self.subTest(g=g, yer=yer):
                    c = cizgi.ilk_zincir(bul(duz(), parlak=g, parlak_yer=yer))
                    for _, y in c:
                        self.assertLess(abs(y), 0.012)

    def test_bos_zeminde_cizgi_yok(self):
        n = sum(bool(cizgi.ilk_zincir(bul(S.Zemin(-0.5, -1.5, 2.5, 1.5, leke=12, tohum=i), tohum=i))) for i in range(25))
        self.assertEqual(n, 0)


class AyriSurec(unittest.TestCase):
    def test_gercek_surec_cizgiyi_verir(self):
        """Üretimdeki yol: JPEG ayrı sürece gider, yalnız istenen iş yapılır."""
        kare = [S.jpeg(S.ciz([S.levha(1, 1.5, 0, 0.33)], zemin=(duz(), 0, 0, 0), gurultu=4, tohum=i)) for i in range(4)]

        class Kam:
            n = 0

            def wait(self, sure):
                time.sleep(0.03)
                self.n += 1
                return kare[self.n % 4]
        gelen = []
        t = isaret.Tanici(A, Kam(), lambda: isaret.CIZGI, lambda z, b: gelen.append((b, t.cizgi)))
        self.addCleanup(t.close)
        son = time.monotonic() + 15
        while len(gelen) < 5 and time.monotonic() < son:
            time.sleep(0.02)
        b, c = gelen[-1]
        self.assertEqual(b, [])                                  # işaret istenmedi
        self.assertGreater(len(cizgi.ilk_zincir(c)), 40)


class Taban(unittest.TestCase):
    def kur(self, z, yol=None, ac=True, x=0.0, y=0.0, **kw):
        d = Dunya(**kw)
        self.addCleanup(d.kapat)
        d.zemin, d.x, d.y, self.yol = z, x, y, np.array(yol if yol is not None else [(-1.0, 0.0), (5.0, 0.0)], float)
        if ac:
            r = d.ac("cizgi")
            self.assertEqual(r, {"type": "isaretYanit", "tamam": True}, r)
        return d

    def sapma(self, d):
        """Bakış noktasının (burnun 16,5 cm önü) banda uzaklığı."""
        L = d.m.cizgi.c["bakis_m"]
        p = np.array([d.x + L * math.cos(d.yon), d.y + L * math.sin(d.yon)])
        a, b = self.yol[:-1], self.yol[1:]
        t = np.clip(((p - a) * (b - a)).sum(1) / np.maximum(((b - a) ** 2).sum(1), 1e-12), 0, 1)
        return float(np.linalg.norm(a + (b - a) * t[:, None] - p, axis=1).min())

    def git(self, d, sn, her=None):
        L = []

        def f(d):
            if her:
                her(d)
            L.append({"x": d.x, "v": d.v, "gaz": d.p.out_t, "durum": d.m.cizgi.durum, "e": self.sapma(d), "s": d.p.out_s})
        d.sur(sn, None, f)
        self.assertLess(max(q["v"] for q in L), 0.5 * 1.3)
        self.assertLessEqual(max(q["gaz"] for q in L), 0.15 + 1e-9)
        self.assertGreaterEqual(min(q["v"] for q in L), 0.0)
        return L


class Izleme(Taban):
    def test_duz_ve_bitince_durur(self):
        z = S.Zemin(-1.5, -2.5, 6, 2.5)
        z.bant([(-1, 0), (3.0, 0)])
        d = self.kur(z, y=0.03)
        L = self.git(d, 12)
        self.assertLess(max(q["e"] for q in L if 1.0 < q["x"] < 2.0), 0.01)
        self.assertEqual((L[-1]["durum"], L[-1]["v"], d.m.cizgi.neden), ("kapali", 0.0, "Çizgi bitti ya da kayboldu"))
        self.assertLess(d.x + d.g["front_m"], 3.05)           # bandın sonunu geçmez
        self.assertGreater(d.x + d.g["front_m"], 2.6)

    def test_viraj(self):
        for R in (2.0, 1.2):
            with self.subTest(R=R):
                z, p = yay(R)
                d = self.kur(z, p)
                L = self.git(d, 16)
                self.assertEqual({q["durum"] for q in L}, {"takip"})
                self.assertLess(max(q["e"] for q in L), 0.05)
                self.assertGreater(d.yon, 2.0)

    def test_s_viraj(self):
        x = np.linspace(-1.2, 6, 300)
        p = np.stack([x, 0.25 * np.sin(np.maximum(x - 1, 0) * 1.6) ** 1], 1)
        z = S.Zemin(-1.5, -1.5, 6.5, 1.5)
        z.bant(p)
        d = self.kur(z, p)
        L = self.git(d, 9)
        self.assertEqual({q["durum"] for q in L}, {"takip"})
        self.assertLess(max(q["e"] for q in L), 0.05)

    def test_keskin_kose_izlenmez_durur(self):
        z = S.Zemin(-1.5, -2.5, 6, 2.5)
        z.bant([(-1, 0), (2.5, 0), (2.5, 2.4)])
        d = self.kur(z)
        L = self.git(d, 12)
        self.assertEqual((L[-1]["durum"], L[-1]["v"]), ("kapali", 0.0))
        self.assertLess(d.x + d.g["front_m"], 2.6)

    def test_kesisme_kopma_golge_parlama_birlikte(self):
        z = S.Zemin(-1.5, -2.5, 6, 2.5)
        z.bant([(-1, 0), (1.5, 0)])
        z.bant([(1.6, 0), (5, 0)])
        z.bant([(2.2, -2), (2.2, 2)])
        z.bant([(2.0, -1), (4.0, 1)])                          # 45° kesişme
        z.golge([(3.4, -2), (3.8, -2), (4.0, 2), (3.6, 2)])
        d = self.kur(z)
        d.goruntu = {"parlak": 90, "parlak_yer": (0.55, 0.65)}
        L = self.git(d, 8)
        self.assertEqual({q["durum"] for q in L}, {"takip"})
        self.assertLess(max(q["e"] for q in L), 0.025)
        self.assertGreater(d.x, 2.8)

    def test_dar_acili_kesisme(self):
        z = duz()
        t = math.radians(30)
        z.bant([(2 - 2 * math.cos(t), -2 * math.sin(t)), (2 + 3 * math.cos(t), 3 * math.sin(t))])
        d = self.kur(z)
        L = self.git(d, 7)
        self.assertGreater(d.x, 2.3)
        self.assertLess(max(q["e"] for q in L), 0.03)

    def test_kamera_egimi_yanlis_olculmusse(self):
        z, p = yay(1.5)
        for fark in (-1.5, 1.5):
            with self.subTest(fark=fark):
                d = self.kur(z, p, ac=False)
                k = d.m.ayar["kamera"]
                d.gercek = {**d.m.ayar, "kamera": {**k, "egim_deg": k["egim_deg"] + fark, "yukseklik_m": k["yukseklik_m"] + 0.004}}
                self.assertTrue(d.ac("cizgi")["tamam"])
                L = self.git(d, 10)
                self.assertEqual({q["durum"] for q in L}, {"takip"})
                self.assertLess(max(q["e"] for q in L), 0.05)

    def test_guclu_ve_zayif_arac(self):
        for k in (0.75, 1.5):
            with self.subTest(kazanc=k):
                d = self.kur(duz(), kazanc=k, mod=2)
                self.assertEqual({q["durum"] for q in self.git(d, 6)}, {"takip"})


class KenarTavani(Taban):
    def test_kenar_korumasi_takiliyken_istedigi_gazi_alir(self):
        d = self.kur(duz(), ac=False)
        d.p.dusme.acik = True
        self.assertEqual(d.ac("cizgi"), {"type": "isaretYanit", "tamam": True})
        istek_ve_cikis(self, d, "cizgi")


class Guvenlik(Taban):
    def yolda(self, **kw):
        d = self.kur(duz(), **kw)
        L = self.git(d, 4)
        self.assertGreater(L[-1]["v"], 0.35)
        return d

    def durdu(self, d, sn=4, yol=0.6):
        x = d.x
        L = self.git(d, sn)
        self.assertEqual((L[-1]["durum"], L[-1]["v"], d.p.source), ("kapali", 0.0, None))
        self.assertLess(d.x - x, yol)
        return L

    def test_bant_kaybolunca(self):
        d = self.yolda()
        d.zemin = S.Zemin(-1.5, -2.5, 6, 2.5)
        L = self.durdu(d)
        self.assertGreater(min(q["gaz"] for q in L), -0.2)      # yumuşak
        d.zemin = duz()
        self.assertEqual(max(q["v"] for q in self.git(d, 1.5)), 0.0)      # bant geri gelse de kendiliğinden açılmaz

    def test_kamera_donarsa(self):
        d = self.yolda()
        d.kamera_var = False
        self.durdu(d)

    def test_telefon_susarsa(self):
        d = self.yolda()
        d.nabiz = False
        self.durdu(d)
        self.assertEqual(d.m.cizgi.neden, "Telefon bağlantısı koptu")

    def test_sensorler(self):
        d = self.yolda()
        d.sonar_bozuk = {"F2": "lost"}
        self.durdu(d)
        self.assertIn("F2", d.m.cizgi.neden)
        d = self.yolda()
        d.hiz.var = False
        self.durdu(d)

    def test_surucu_ve_stop(self):
        d = self.yolda()
        d.adim((0.0, 0.7))
        self.assertEqual((d.m.cizgi.durum, d.p.source, d.p.out_t), ("kapali", "ws", 0.0))
        d = self.yolda()
        d.p.set_lock(True)
        d.adim()
        self.assertLessEqual(d.p.out_t, 0.0)
        self.assertEqual(d.m.cizgi.durum, "kapali")
        d.p.set_lock(False)
        self.assertLessEqual(max(q["gaz"] for q in self.git(d, 2)), 0.0)

    def test_engelde_asistan_durdurur_kalkinca_surer(self):
        d = self.yolda()
        kutu = d.x + d.g["front_m"] + 0.8
        d.engeller = lambda d: [("d", kutu - d.x, -0.3 - d.y, kutu - d.x, 0.3 - d.y)]
        L = self.git(d, 3)
        self.assertLess(L[-1]["v"], 0.03)
        self.assertGreater(kutu - d.x - d.g["front_m"], 0.08)
        d.engeller = lambda d: []
        L = self.git(d, 3)
        self.assertEqual(L[-1]["durum"], "takip")
        self.assertGreater(L[-1]["v"], 0.3)

    def test_iki_kip_birlikte_acilmaz(self):
        d = self.yolda()
        d.levhalar = lambda d: [S.levha(1, 1.6, 0.0, 0.33)]
        r = d.ac("takip")
        self.assertEqual((r["tamam"], r["yazi"], d.m.takip.durum), (False, "Önce şunu bitir: Çizgi takibi", "kapali"))
        self.assertEqual(d.m.cizgi.durum, "takip")

    def test_acilis_nedenleri(self):
        def ret(d):
            r = d.ac("cizgi")
            self.assertEqual((r["tamam"], d.m.cizgi.durum), (False, "kapali"))
            return r["yazi"]
        d = self.kur(S.Zemin(-1.5, -2.5, 6, 2.5), ac=False)
        self.assertEqual(ret(d), "Çizgi görünmüyor")
        d.zemin, d.y = duz(), 0.08
        self.assertEqual(ret(d), "Aracı çizginin üstüne, çizgi yönünde koy")
        d.y = 0.0
        d.p.ilk = True
        self.assertEqual(ret(d), "İlk deneme kipi açık")
        d.p.ilk, d.p.olculmemis = False, ["esc_brake_mps2"]
        self.assertEqual(ret(d), "Aracın hızı ve freni ölçülmedi")
        d.p.olculmemis = []
        d.sonar_bozuk = {"F1": "fault"}
        self.assertEqual(ret(d), "Ön park sensörü ölçmüyor: F1")
        d.sonar_bozuk = {"F1": None}
        d.kamera_var = False
        self.assertEqual(ret(d), "Kameradan yeni görüntü gelmiyor")
        d.kamera_var = True
        d.sur(0.5)
        d.m.mesaj({"is": "takipBas"}, 7)                         # öteki kipin onayı bunu açmaz
        d.sur(1.3)
        self.assertFalse(d.m.mesaj({"is": "cizgiAc"}, 7)["tamam"])

    def test_ayar_sinirlari_gevsetemez(self):
        d = Dunya(cizgi={"hiz_mps": 5, "gaz_tavan": 0.9})
        self.addCleanup(d.kapat)
        self.assertEqual((d.m.cizgi.hiz, d.m.cizgi.tavan), (0.8, bm.DEFAULTS["modes"][0]["limit"]))


def tablo():
    t = Izleme("test_viraj")
    for R in (2.0, 1.5, 1.2, 1.1, 1.0, 0.95, 0.9, 0.8):
        z, p = yay(R)
        d = t.kur(z, p)
        L = t.git(d, 14)
        print(f"R {R:4} m  en büyük sapma {100 * max(q['e'] for q in L):4.1f} cm  direksiyon %{100 * max(abs(q['s']) for q in L):3.0f}  "
              f"{L[-1]['durum']}, dönülen {math.degrees(d.yon):.0f}°")
        d.kapat()
    for ad, kw in (("bulanık σ", [{"bulanik": q} for q in (1, 2, 3, 4)]), ("hareket px (ileri)", [{"hareket": (0, q)} for q in (6, 12, 24)]),
                   ("hareket px (yan)", [{"hareket": (q, 0)} for q in (6, 12, 24)]), ("ışık", [{"isik": q} for q in (0.1, 0.2, 0.35, 1.4)]),
                   ("parlama", [{"parlak": q, "parlak_yer": (0.5, 0.62)} for q in (60, 120, 200)])):
        for k in kw:
            r = hata(duz(), **k)
            print(ad, list(k.values())[0], "yok" if r is None else f"{100 * r[0]:.0f} cm'ye kadar, sapma {1000 * r[1]:.0f} mm")


if __name__ == "__main__":
    tablo()
