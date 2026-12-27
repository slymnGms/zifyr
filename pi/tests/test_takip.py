# -*- coding: utf-8 -*-
"""Beni takip et: kapalı çevrim. Gerçek Pilot + asistan + tanıma, aracın fiziği ayrı (tests/isaret_ortak.py).
Kişinin bacakları park sensörlerine de görünür; işaret kişinin arkasında, ortası yerden 33 cm'de."""
import math
import unittest

try:
    import cv2  # noqa: F401
except ImportError:
    raise unittest.SkipTest("OpenCV yok")

from tests.isaret_ortak import Dunya, S, bm


class Kisi:
    """Yürüyen kişi: hiz(t) ve donus(t) (rad/sn) işlevleriyle."""

    def __init__(self, d, uzak=1.7, hiz=lambda t: 0.0, donus=lambda t: 0.0):
        self.d, self.hizf, self.donusf = d, hiz, donus
        self.x, self.y, self.a, self.v = d.g["front_m"] + uzak, 0.0, 0.0, 0.0
        self.gizli = self.saydam = False
        self.basla = None
        d.levhalar, d.engeller = self.levha, self.bacak

    def levha(self, d):
        if self.gizli:
            return []
        f, r = d.goreli(self.x, self.y)
        return [S.levha(1, f, r, 0.33 + 0.02 * math.sin(self.x * 9), bakis_deg=180 + math.degrees(self.a - d.yon), yatik_deg=5 * math.sin(self.x * 4.5))] if f > 0.05 else []

    def bacak(self, d):
        f, r = d.goreli(self.x, self.y)
        return [("c", f + d.g["front_m"] + 0.12, r, 0.09)]

    def adim(self, d):
        if self.basla is None:
            return
        t = d.t0 - self.basla
        h = self.hizf(t)
        self.v += max(-0.03, min(0.02, h - self.v))                  # 1–1,5 m/sn²
        self.a += self.donusf(t) * 0.02
        self.x += self.v * math.cos(self.a) * 0.02
        self.y += self.v * math.sin(self.a) * 0.02


class Taban(unittest.TestCase):
    def kur(self, uzak=1.7, hiz=lambda t: 0.0, donus=lambda t: 0.0, ac=True, **kw):
        d = Dunya(**kw)
        self.addCleanup(d.kapat)
        k = Kisi(d, uzak, hiz, donus)
        if ac:
            y = d.takip_ac()
            self.assertEqual(y, {"type": "isaretYanit", "tamam": True}, y)
            k.basla = d.t0
        return d, k

    def yuru(self, d, k, sn, surucu=None):
        L = []

        def her(d):
            k.adim(d)
            f, r = d.goreli(k.x, k.y)
            L.append({"t": d.t0, "uzak": math.hypot(f, r), "yan": r, "v": d.v, "gaz": d.p.out_t, "durum": d.m.takip.durum, "ivme": 0.0})
            if len(L) > 5:
                L[-1]["ivme"] = (L[-1]["v"] - L[-6]["v"]) / 0.1
        d.sur(sn, surucu, her)
        return L


class Izleme(Taban):
    def guvenli(self, L, enaz=0.8):
        self.assertGreater(min(q["uzak"] for q in L), enaz)
        self.assertLess(max(q["v"] for q in L), 1.2 * 1.15)
        self.assertLessEqual(max(q["gaz"] for q in L), 0.15 + 1e-9)
        self.assertGreaterEqual(min(q["v"] for q in L), 0.0)          # hiç geri gitmez

    def test_duz_yuruyus_ve_durma(self):
        d, k = self.kur(hiz=lambda t: 0.9 if t < 9 else 0.0)
        L = self.yuru(d, k, 14)
        self.guvenli(L)
        orta = [q["uzak"] for q in L if 5 < q["t"] - L[0]["t"] < 9]
        self.assertAlmostEqual(sum(orta) / len(orta), 1.5, delta=0.2)
        self.assertLess(max(orta) - min(orta), 0.25)
        self.assertLess(L[-1]["v"], 0.03)
        self.assertGreater(L[-1]["uzak"], 1.1)
        self.assertEqual(L[-1]["durum"], "takip")

    def test_donusler(self):
        d, k = self.kur(hiz=lambda t: 0.8, donus=lambda t: 0.45 * math.sin(t * 0.8))
        L = self.yuru(d, k, 14)
        self.guvenli(L)
        self.assertEqual({q["durum"] for q in L}, {"takip"})
        self.assertLess(max(abs(q["yan"]) for q in L), 0.8)

    def test_dur_kalk(self):
        d, k = self.kur(hiz=lambda t: 1.0 if t % 5 < 3 else 0.0)
        L = self.yuru(d, k, 15)
        self.guvenli(L)
        self.assertEqual(L[-1]["durum"], "takip")

    def test_arac_beklenenden_gucluyse(self):
        d, k = self.kur(hiz=lambda t: 1.2, kazanc=1.5, mod=2)          # Zifiri seçili olsa da sınır yürüme hızı
        L = self.yuru(d, k, 8)
        self.guvenli(L)

    def test_arac_zayifsa(self):
        d, k = self.kur(hiz=lambda t: 0.7, kazanc=0.75)
        L = self.yuru(d, k, 8)
        self.guvenli(L)
        self.assertEqual(L[-1]["durum"], "takip")

    def test_kisi_kosarsa_arac_kosmaz(self):
        d, k = self.kur(hiz=lambda t: 2.4)
        L = self.yuru(d, k, 9)
        self.guvenli(L)
        self.assertEqual(L[-1]["durum"], "kapali")
        self.assertEqual(d.m.takip.neden, "İşaret kayboldu")
        self.assertEqual(L[-1]["v"], 0.0)

    def test_kisi_araca_dogru_yururse(self):
        """Araç geri kaçmaz, olduğu yerde durur."""
        d, k = self.kur(uzak=2.0, hiz=lambda t: 0.8 if t < 4 else -0.5 if t < 6 else 0.0)
        L = self.yuru(d, k, 9)
        self.guvenli(L, 0.25)
        self.assertLess(L[-1]["v"], 0.03)


def istek_ve_cikis(test, d, ad, her=lambda d: None):
    """Kenar koruması tavanı indirince: kip verilebilecekten fazlasını istemez, istediği de olduğu gibi motora gider (4 sn, ilk saniye kalkış)."""
    K, L = d.m.kipler[ad], []
    asil, ist = K.adim, [None]

    def adim(*a, **k):
        ist[0] = asil(*a, **k)
        return ist[0]
    K.adim = adim
    d.sur(4.0, None, lambda d: (her(d), L.append((ist[0][0], d.p.out_t, d.v))))
    tavan = d.p.dusme.hiz(1, d.p) / d.g["v_full_mps"]
    test.assertLess(tavan, 0.5 * K.tavan)                    # koruma gerçekten indiriyor
    son = [q for q in L[50:] if q[0] > 0.02]
    test.assertGreater(len(son), 100)
    test.assertLessEqual(max(o for _, o, _ in L), tavan + 1e-6)      # sınır yerinde
    test.assertLessEqual(max(i for i, _, _ in son), tavan + 0.005)
    test.assertLess(max(abs(i - o) for i, o, _ in son), 0.005)
    test.assertGreater(L[-1][2], 0.8 * 0.9 * tavan * d.g["v_full_mps"])      # izin verilen hıza yaklaşır


class KenarTavani(Taban):
    def test_kenar_korumasi_takiliyken_istedigi_gazi_alir(self):
        d, k = self.kur(hiz=lambda t: 0.6, ac=False)
        d.p.dusme.acik = True
        self.assertEqual(d.takip_ac(), {"type": "isaretYanit", "tamam": True})
        k.basla = d.t0
        istek_ve_cikis(self, d, "takip", k.adim)


class Kayip(Taban):
    def test_kisa_kapanma_surer(self):
        d, k = self.kur(hiz=lambda t: 0.9)
        self.yuru(d, k, 5)
        k.gizli = True
        L = self.yuru(d, k, 0.22)
        k.gizli = False
        L += self.yuru(d, k, 3)
        self.assertGreater(min(q["v"] for q in L), 0.5)
        self.assertEqual(L[-1]["durum"], "takip")

    def test_uzun_kayipta_yumusak_durur_ve_kapanir(self):
        d, k = self.kur(hiz=lambda t: 1.0)
        self.yuru(d, k, 6)
        k.gizli, x0, v0 = True, d.x, d.v
        L = self.yuru(d, k, 4)
        self.assertGreater(v0, 0.8)
        self.assertEqual(L[-1]["durum"], "kapali")
        self.assertEqual(L[-1]["v"], 0.0)
        self.assertLess(d.x - x0, 1.5)
        self.assertGreater(min(q["ivme"] for q in L), -2.6)            # yumuşak
        self.assertEqual(d.p.source, None)
        k.gizli = False                                               # işaret geri gelse de kendiliğinden açılmaz
        L = self.yuru(d, k, 1.5)
        self.assertEqual((L[-1]["durum"], d.v), ("kapali", 0.0))

    def test_kamera_donarsa(self):
        d, k = self.kur(hiz=lambda t: 1.0)
        self.yuru(d, k, 5)
        d.kamera_var, x0 = False, d.x
        L = self.yuru(d, k, 4)
        self.assertEqual((L[-1]["durum"], L[-1]["v"]), ("kapali", 0.0))
        self.assertLess(d.x - x0, 1.5)
        self.assertIn(d.m.takip.neden, ("Kameradan yeni görüntü gelmiyor", "İşaret kayboldu"))


class Ustunluk(Taban):
    def test_surucu_aninda_devralir(self):
        d, k = self.kur(hiz=lambda t: 0.9)
        self.yuru(d, k, 4)
        d.adim((0.0, -0.8))                                            # yalnız direksiyon bile yeter
        self.assertEqual((d.m.takip.durum, d.m.takip.neden, d.p.source), ("kapali", "Sürücü devraldı", "ws"))
        self.assertLess(d.p.out_s, -0.4)
        self.assertEqual(d.p.out_t, 0.0)

    def test_stop_aninda_keser(self):
        d, k = self.kur(hiz=lambda t: 0.9)
        self.yuru(d, k, 4)
        d.p.toggle("lock")
        d.adim()
        self.assertLessEqual(d.p.out_t, 0.0)                           # gaz yok; hareketliyken STOP fren de yapar
        self.assertEqual(d.m.takip.durum, "kapali")
        d.p.toggle("lock")
        L = self.yuru(d, k, 2)                                         # kilit açılınca takip geri gelmez
        self.assertEqual(max(q["gaz"] for q in L), 0.0)

    def test_telefon_susarsa_durur(self):
        d, k = self.kur(hiz=lambda t: 0.9)
        self.yuru(d, k, 4)
        d.nabiz, x0 = False, d.x
        L = self.yuru(d, k, 4)
        self.assertEqual((L[-1]["durum"], L[-1]["v"], d.m.takip.neden), ("kapali", 0.0, "Telefon bağlantısı koptu"))
        self.assertLess(d.x - x0, 1.5)

    def test_araya_giren_engelde_asistan_durdurur(self):
        """İşaret hâlâ görünürken önüne alçak bir kutu girer: takip istese de asistan durdurur."""
        d, k = self.kur(hiz=lambda t: 1.0)
        self.yuru(d, k, 4)
        kutu = d.x + d.g["front_m"] + 0.9
        d.engeller = lambda d: k.bacak(d) + [("d", kutu - d.x, -0.25 - d.y, kutu - d.x, 0.25 - d.y)]
        L = self.yuru(d, k, 3)
        self.assertLess(L[-1]["v"], 0.03)
        self.assertGreater(kutu - d.x - d.g["front_m"], 0.08)

    def test_sensor_giderse_kapanir(self):
        d, k = self.kur(hiz=lambda t: 0.9)
        self.yuru(d, k, 4)
        d.sonar_bozuk = {"F2": "lost"}
        L = self.yuru(d, k, 3)
        self.assertEqual((L[-1]["durum"], d.m.takip.neden), ("kapali", "Ön park sensörü ölçmüyor: F2"))

    def test_hiz_sensoru_giderse_kapanir(self):
        d, k = self.kur(hiz=lambda t: 0.9)
        self.yuru(d, k, 4)
        d.hiz.var = False
        L = self.yuru(d, k, 3)
        self.assertEqual((L[-1]["durum"], d.m.takip.neden), ("kapali", "Tekerlek hız sensörü ölçmüyor"))

    def test_asistan_kapatilirsa_kapanir(self):
        d, k = self.kur(hiz=lambda t: 0.9)
        self.yuru(d, k, 3)
        d.p.toggle("assist")
        self.assertEqual(self.yuru(d, k, 3)[-1]["durum"], "kapali")


class Acilis(Taban):
    def ret(self, d):
        y = d.takip_ac()
        self.assertFalse(y["tamam"])
        self.assertEqual(d.m.takip.durum, "kapali")
        d.sur(0.5)
        self.assertEqual(d.v, 0.0)
        return y["yazi"]

    def test_acilista_kapali_ve_kisa_basis_acmaz(self):
        d, k = self.kur(ac=False)
        d.m.mesaj({"is": "izle"}, 7)
        d.sur(1.5)
        self.assertEqual((d.m.takip.durum, d.v), ("kapali", 0.0))
        self.assertEqual(d.m.mesaj({"is": "takipAc"}, 7)["tamam"], False)          # basış olmadan
        d.m.mesaj({"is": "takipBas"}, 7)
        d.sur(0.5)
        self.assertEqual(d.m.mesaj({"is": "takipAc"}, 7)["tamam"], False)          # erken
        d.m.mesaj({"is": "takipBas"}, 7)
        d.sur(1.3)
        self.assertEqual(d.m.mesaj({"is": "takipAc"}, 8)["tamam"], False)          # başka telefon
        d.m.mesaj({"is": "takipBirak"}, 7)
        self.assertEqual(d.m.mesaj({"is": "takipAc"}, 7)["tamam"], False)          # parmak kalkmış

    def test_nedenler(self):
        d, k = self.kur(ac=False)
        k.gizli = True
        self.assertEqual(self.ret(d), "Takip işareti görünmüyor")
        k.gizli = False
        k.x = d.g["front_m"] + 3.4
        self.assertEqual(self.ret(d), "İşaret çok uzak, yaklaş")
        k.x = d.g["front_m"] + 1.6
        d.sonar_bozuk = {"F1": "fault"}
        self.assertEqual(self.ret(d), "Ön park sensörü ölçmüyor: F1")
        d.sonar_bozuk = {"F1": None}
        d.p.assist = False
        self.assertEqual(self.ret(d), "Sürüş asistanı kapalı")
        d.p.assist = True
        d.hiz.var = False
        self.assertEqual(self.ret(d), "Tekerlek hız sensörü ölçmüyor")
        d.hiz.var = True
        d.p.locked = True
        self.assertEqual(self.ret(d), "Araç kilitli")
        d.p.locked = False
        d.kamera_var = False
        self.assertEqual(self.ret(d), "Kameradan yeni görüntü gelmiyor")

    def test_ayar_sinirlari_gevsetemez(self):
        d = Dunya(takip={"hiz_mps": 9.0, "gaz_tavan": 0.9})
        self.addCleanup(d.kapat)
        self.assertLessEqual(d.m.takip.hiz, 1.4)
        self.assertEqual(d.m.takip.tavan, bm.DEFAULTS["modes"][0]["limit"])

    def test_takip_kapaliyken_surus_degismez(self):
        d, k = self.kur(ac=False)
        d.p.set_mode(index=2)
        self.assertEqual(d.p._limit(False), 0.55)


if __name__ == "__main__":
    unittest.main()
