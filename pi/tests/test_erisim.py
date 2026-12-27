# -*- coding: utf-8 -*-
"""Erişilebilir sürüş ve sesli komut (erisim.py): gerçek Pilot, aracın Pilot'un bilmediği ayrı fiziğinde. Çalıştır:  python3 -m unittest tests.test_erisim"""
import collections
import tempfile
import unittest

try:
    import cv2  # noqa: F401
except ImportError:
    raise unittest.SkipTest("OpenCV yok")

from tests.isaret_ortak import Dunya, bm
import anahtar
import erisim
import komut
import konfor
import rutin
import tepki
from kip_ortak import DUSME_YOK

KIM = 7


class Er(Dunya):
    """bas: None ya da baş açısı; tut: anahtar basılı sayılır (telefon "tut" yollar)."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.nabiz = self.kamera_var = False
        self.eski_k, konfor.time = konfor.time, bm.time
        self.veri = tempfile.TemporaryDirectory()
        self.engeller = lambda d: [("c", 90.0, 0.0, 0.1)]
        self.e = self.p.erisim = erisim.Erisim(self.p, self.cfg, self.m, dizin=self.veri.name, saat=lambda: bm.time.t)
        self.tut, self.ekran, self.aci, self.basili = False, "anahtar", None, False
        self.hiz.ornekler, self.hiz.t = collections.deque(), bm.time.t      # hareket algılama bu dünyada örneksiz çalışır
        self.p.yardim.h.taze = lambda now: True
        ic = self.m.adim

        def adim(now, dt):
            if self.ekran:
                self.ile({"is": "izle", "ne": self.ekran, "basili": self.basili})
            if self.ekran == "bas" and not self.tut:
                self.ile({"is": "yuz", "a": self.aci})
            if self.tut:
                self.ile({"is": "tut", "a": self.aci})
            self.e.adim()
            ic(now, dt)
        self.m.adim = adim

    def ile(self, d, kim=KIM):
        return self.e.mesaj(d, kim)

    def bas(self, yon="ileri", ne="anahtar"):
        self.ekran = ne
        self.sur(0.2)
        self.ile({"is": "kenarOnay"})
        self.basili = self.tut = True
        return self.ile({"is": ne + "Bas", "yon": yon})

    def birak(self):
        self.basili = self.tut = False
        self.ile({"is": "birak"})

    def kapat(self):
        self.e.kayit.kapat(1.0)
        konfor.time = self.eski_k
        super().kapat()
        self.veri.cleanup()


class Taban(unittest.TestCase):
    def kur(self, **kw):
        d = Er(**kw)
        self.addCleanup(d.kapat)
        return d

    def durdu(self, d, K, neden, sn=0.15):
        """K kapandı, gaz kesik, araç kısa yolda durdu ve kendiliğinden kalkmıyor."""
        d.sur(sn)
        self.assertFalse(K.acik)
        self.assertIn(neden, K.neden)
        self.assertLessEqual(d.p.out_t, 0.0)
        x, y = d.x, d.y
        d.sur(3.0)
        self.assertFalse(K.acik)
        self.assertAlmostEqual(d.v, 0.0, places=2)
        self.assertLess(abs(d.x - x) + abs(d.y - y), 0.35)
        self.assertNotEqual(d.p.source, K.kaynak)


class AnahtarSurus(Taban):
    def giden(self, yon="ileri", sn=2.5, **kw):
        d = self.kur(**kw)
        self.assertEqual(d.bas(yon)["tamam"], True, d.m.engeller(d.t0, d.e.kipler["anahtar"]))
        d.sur(sn)
        return d, d.e.kipler["anahtar"]

    def test_basinca_yavas_gider_birakinca_durur(self):
        for mod in (0, 2):
            d, K = self.giden(sn=0.0, mod=mod)
            vm, tm = [0], [0]

            def her(d):
                vm[0], tm[0] = max(vm[0], d.v), max(tm[0], d.p.out_t)
            d.sur(4.0, None, her)
            self.assertGreater(d.v, 0.3)
            self.assertLess(vm[0], anahtar.Basili.HIZ + 0.25)
            self.assertLessEqual(tm[0], d.cfg["modes"][0]["limit"] + 1e-9)
            d.birak()
            self.durdu(d, K, "Bıraktın")

    def test_yonler(self):
        d, K = self.giden("sol")
        self.assertLess(d.yon, -0.05)
        d, K = self.giden("sag")
        self.assertGreater(d.yon, 0.05)
        d, K = self.giden("geri", sn=4.0)
        self.assertLess(d.x, -0.1)
        self.assertGreater(d.v, -0.8)
        d.birak()
        self.durdu(d, K, "Bıraktın")

    def test_takili_kalan_anahtar_en_uzun_basista_durur(self):
        d = self.kur()
        self.assertTrue(d.ile({"is": "enUzun", "sn": 5})["tamam"])
        self.assertTrue(d.bas()["tamam"])
        K = d.e.kipler["anahtar"]
        d.sur(4.9)
        self.assertTrue(K.acik)
        self.durdu(d, K, "En uzun basış doldu", 0.3)
        # Telefon basmayı yinelese de anahtar bırakılmadan yeniden kalkmaz
        for _ in range(5):
            r = d.ile({"is": "anahtarBas", "yon": "ileri"})
            self.assertEqual((r["tamam"], r["yazi"]), (False, "Önce anahtarı bırak"))
            d.sur(0.3)
        self.assertAlmostEqual(d.v, 0.0, places=2)
        d.birak()
        self.assertTrue(d.bas()["tamam"])

    def test_baglanti_kesilince_arac_durur(self):
        d, K = self.giden()
        d.tut, d.ekran = False, None                         # telefon sustu, "bırak" hiç gelmedi
        self.durdu(d, K, "Telefon bağlantısı koptu", 0.5)

    def test_baska_telefon_basisi_surduremez_ama_durdurur(self):
        d, K = self.giden()
        d.tut = False
        for _ in range(30):
            d.ile({"is": "tut"}, 9)
            d.sur(0.02)
        self.assertFalse(K.acik)
        d, K = self.giden()
        d.ile({"is": "birak"}, 9)
        self.durdu(d, K, "Telefondan durduruldu")

    def test_stop_ve_surucu_ustun(self):
        d, K = self.giden()
        d.p.set_lock(True)
        self.durdu(d, K, "kilitli")
        self.assertTrue(d.p.locked)
        d.birak()
        self.assertIn("kilitli", d.bas()["yazi"])
        self.assertTrue(d.p.locked)                          # anahtar kilidi açmaz
        d, K = self.giden()
        d.sur(0.1, (0.0, 0.0))
        self.assertFalse(K.acik)
        self.assertIn("Sürücü devraldı", K.neden)

    def test_engelde_durur(self):
        d = self.kur()
        d.engeller = lambda d: [("d", 2.0 - d.x, -2.0, 2.0 - d.x, 2.0)]
        self.assertTrue(d.bas()["tamam"])
        d.sur(9.0)
        self.assertLess(d.x + d.g["front_m"], 1.97)
        self.assertAlmostEqual(d.v, 0.0, places=2)

    def test_acilmaz(self):
        d = self.kur()
        d.sur(0.2)
        r = d.ile({"is": "anahtarBas", "yon": "ileri"})
        self.assertEqual((r["tamam"], r["yazi"], r["onay"]), (False, DUSME_YOK, True))      # düşme sensörü yok: önce onay
        d.birak()
        d.p.assist = False
        self.assertIn("asistan", d.bas()["yazi"])
        d.p.assist = True
        d.birak()
        for yon in ("yukari", None, ["ileri"], 3):
            self.assertFalse(d.bas(yon)["tamam"])
            d.birak()
        d.ekran = None
        d.sur(3.2)
        self.assertEqual(d.ile({"is": "anahtarBas", "yon": "ileri"})["yazi"], "Sürüş ekranı kapalı")
        self.assertIsNone(d.e.kenar)                         # ekran kapanınca kenar onayı düşer

    def test_kendi_gidiyor_isigi_yanmaz(self):
        import isik_merkez
        d, K = self.giden()
        m = isik_merkez.IsikMerkez.__new__(isik_merkez.IsikMerkez)
        m.p = d.p
        self.assertFalse(m.kendi_mi())


class BasSurus(Taban):
    def giden(self, aci=0.0):
        d = self.kur()
        d.aci = 0.0
        r = d.bas(ne="bas")
        self.assertTrue(r["tamam"], r)
        d.sur(1.0)
        d.aci = aci
        d.sur(1.5)
        return d, d.e.kipler["bas"]

    def test_bas_direksiyonu_cevirir(self):
        self.assertGreater(self.giden(25)[0].yon, 0.05)
        self.assertLess(self.giden(-25)[0].yon, -0.05)
        self.assertAlmostEqual(self.giden(5)[0].yon, 0.0, places=3)      # ortadaki boşluk
        self.assertEqual([anahtar.bas_direksiyon(a) for a in (0, 7, -7, 28, -28, 80)], [0, 0, 0, 1, -1, 1])

    def test_yuz_kaybolunca_durur(self):
        for a in (None, float("nan"), "3", True):
            d, K = self.giden()
            d.aci = a                                        # telefon bağlı, düğme basılı, yüz yok
            self.durdu(d, K, "Yüzün görünmüyor", 0.6)

    def test_bas_cok_donunce_durur(self):
        d, K = self.giden(10)
        d.aci = 60
        self.durdu(d, K, "Başını çok çevirdin")

    def test_birakinca_ve_baglanti_kesilince_durur(self):
        d, K = self.giden()
        d.birak()
        self.durdu(d, K, "Bıraktın")
        d, K = self.giden()
        d.tut, d.ekran = False, None
        self.durdu(d, K, "Telefon bağlantısı koptu", 0.5)

    def test_yuz_ve_orta_olmadan_kalkmaz(self):
        d = self.kur()
        self.assertEqual(d.bas(ne="bas")["yazi"], "Yüzün görünmüyor")
        d.birak()
        d.aci = 20.0
        self.assertEqual(d.bas(ne="bas")["yazi"], "Önce karşıya bak")
        self.assertEqual(d.p.out_t, 0.0)


class TepkiDestegi(Taban):
    def tam_gaz(self, kademe):
        d = self.kur(mod=2)
        self.assertTrue(d.ile({"is": "tepki", "kademe": kademe})["tamam"])
        d.sur(0.2, (0, 0))
        vm = [0.0]

        def her(d):
            vm[0] = max(vm[0], d.v)
        d.sur(6.0, (1.0, 0.0), her)
        return d, vm[0]

    def test_hiz_tavani_iner(self):
        hiz = [self.tam_gaz(k)[1] for k in range(4)]
        self.assertGreater(hiz[0], 1.3 * hiz[1])
        for k in (1, 2, 3):
            self.assertLess(hiz[k], tepki.KADEME[k]["tavan"] + 0.1)

    def test_erken_uyarir_ve_erken_durur(self):
        def pay(k):
            d = self.kur(mod=0)
            d.ile({"is": "tepki", "kademe": k})
            d.engeller = lambda d: [("d", 4.0 - d.x, -2.0, 4.0 - d.x, 2.0)]
            uyari = []

            def her(d):
                if d.p.pa.stage != "free" and not uyari:
                    uyari.append(4.0 - d.x)
            d.sur(0.2, (0, 0))
            d.sur(8.0, (1.0, 0.0), her)
            return uyari[0], 4.0 - d.x - d.g["front_m"]
        a, b = pay(0), pay(3)
        self.assertGreater(b[0], a[0] + 0.1)
        self.assertGreaterEqual(b[1], a[1] - 0.03)

    def test_karakterle_birlikte_guvenli_kalir(self):
        d = self.kur()
        asil = dict(d.p.pa.a)
        d.ile({"is": "tepki", "kademe": 2})
        for ad in ("kaygan", "normal", "hali"):
            d.p.karakter.sec(ad, d.t0)
            d.sur(2.0)
            self.assertGreaterEqual(d.p.pa.a["warn_m"], asil["warn_m"] + 0.2 - 1e-9)
            self.assertAlmostEqual(d.p.pa.a["react_s"], asil["react_s"] + 0.3)
        d.p.karakter.sec("normal", d.t0)
        d.sur(2.0)
        d.ile({"is": "tepki", "kademe": 0})
        self.assertEqual(d.p.pa.a, asil)

    def test_fren_kisilmaz(self):
        d = self.kur()
        d.ile({"is": "tepki", "kademe": 3})
        d.p.esc_fwd, d.p.v = True, 1.0
        self.assertEqual(d.e.tepki.gaz(-0.9, d.p), -0.9)
        d.p.esc_fwd, d.p.v = False, -0.2
        self.assertGreater(d.e.tepki.gaz(-0.9, d.p), -0.2)

    def test_giderken_gevsemez_ve_kayit(self):
        d, _ = self.tam_gaz(2)
        self.assertEqual(d.ile({"is": "tepki", "kademe": 0})["yazi"], "Önce aracı durdur")
        self.assertTrue(d.ile({"is": "tepki", "kademe": 3})["tamam"])
        for k in (4, -1, True, "1", None):
            self.assertFalse(d.ile({"is": "tepki", "kademe": k})["tamam"])
        d.e.kayit.bosalt()
        self.assertEqual(erisim.Kalici(d.veri.name, "erisim", erisim.denetle).veri["tepki"], 3)      # yeniden açılınca sınır kalkmaz

    def test_olculen_sure_araca_yazilmaz(self):
        d = self.kur()
        d.ile({"is": "tepki", "kademe": 1, "ms": 512})
        d.e.kayit.bosalt()
        self.assertNotIn("512", "".join(f.read_text() for f in d.e.kayit.yuva if f.exists()))


class Komut(Taban):
    def test_liste_kapali_ve_surussuz(self):
        self.assertEqual(set(komut.KOMUT), set(komut.SOZLUK))
        self.assertTrue(15 <= len(komut.KOMUT) <= 25)
        for ad, _, ileti, _ in komut.KOMUT.values():
            if ileti:
                self.assertNotIn(ileti[0], ("drive", "power", "lock", "start", "service"), ad)

    def test_listedeki_her_soz_kendi_komutuna_gider(self):
        for k, d in komut.SOZLUK.items():
            for s in d["tr"] + d["en"]:
                self.assertEqual(komut.coz(s), ("tam", k), s)
                self.assertEqual(komut.coz(f"Zifyr, {s.upper() if s in d['en'] else s} lütfen!"), ("tam", k), s)

    def test_serbest_cumle_oneri_cikarir(self):
        for s, k in {"biraz karanlık oldu": "far_ac", "ortalık çok karardı": "far_ac", "önümü göremiyorum": "far_ac", "far lazım": "far_ac", "farları söndürür müsün": "far_kapat", "şu anı kaydeder misin": "kayit_sakla",
                     "araba nerede": "bul", "arabaya göz kulak ol": "nobet_ac", "pil yeter mi": "pil_soyle", "çok gürültülü": "ses_kapat", "çok hızlı oldu": "kip_dusur",
                     "zemin ıslak": "kaygan", "it is too dark here": "far_ac", "the road is wet": "kaygan", "park edelim": "park_ac", "güzel bir fotoğraf al": "foto_cek"}.items():
            self.assertEqual(komut.coz(s), ("oner", [k]), s)

    def test_surus_ve_olumsuz_cumle_komut_olmaz(self):
        for s in ("ileri git", "hızlan", "gaza bas git", "hızı artır", "kilidi aç", "kilit açılsın", "aracı başlat", "sağa dön", "turboyu aç turbo", "speed up and go", "unlock the car", "start the car", "farı aç ve git"):
            self.assertEqual(komut.coz(s), ("ret", komut.RET_SURUS), s)
        for s in ("farı açma", "farları kapatmayın", "bugün hava güzel", "", "   ", "?!", None, 5, ["dur"], "do not turn off the lights"):
            self.assertEqual(komut.coz(s), ("ret", komut.ANLAMADIM), s)

    def test_dur_her_cumlede_durdurur(self):
        for s in ("dur", "DUR!", "Zifyr dur", "hemen dur lütfen", "stop", "farı aç dur", "ileri git dur", "durdur"):
            self.assertEqual(komut.coz(s)[0], "dur", s)
        for s in ("durum ne", "durma"):
            self.assertNotEqual(komut.coz(s)[0], "dur", s)

    def test_dur_giden_araci_kilitler_kilidi_acmaz(self):
        d = self.kur()
        d.sur(0.2, (0, 0))
        d.sur(2.0, (0.6, 0))
        self.assertGreater(d.v, 0.3)
        d.ile({"is": "komut", "metin": "dur"})
        self.assertTrue(d.p.locked)
        d.ile({"is": "komut", "metin": "dur"})
        self.assertTrue(d.p.locked)
        d.sur(2.0, (0.6, 0))
        self.assertAlmostEqual(d.v, 0.0, places=2)
        for s in komut.TAM:
            d.ile({"is": "komut", "metin": s})
        self.assertTrue(d.p.locked)

    def test_hicbir_komut_araci_yurutmez_siniri_yukseltmez(self):
        for mod, kr in ((1, "normal"), (2, "kaygan"), (0, "hali")):
            d = self.kur(mod=mod)
            d.p.karakter.sec(kr, d.t0)
            d.sur(1.5)
            for k in komut.KOMUT:
                once = (d.p._limit(True), d.p.karakter._ust(d.p.karakter.k), d.p.power.state, d.p.locked, d.p.assist)
                d.e._yap(k)
                sonra = (d.p._limit(True), d.p.karakter._ust(d.p.karakter.k), d.p.power.state, d.p.locked, d.p.assist)
                self.assertLessEqual(sonra[0], once[0], k)
                self.assertLessEqual(sonra[1], once[1], k)
                self.assertEqual(sonra[2:4], once[2:4], k)
                self.assertGreaterEqual(sonra[4], once[4], k)
                d.sur(0.3)
                self.assertEqual((d.p.out_t, d.v), (0.0, 0.0), k)

    def test_oneri_onaysiz_yapilmaz(self):
        d = self.kur()
        r = d.ile({"is": "komut", "metin": "biraz karanlık oldu"})
        self.assertEqual([x["id"] for x in r["oneri"]], ["far_ac"])
        self.assertFalse(d.p.head)
        self.assertFalse(d.ile({"is": "onay", "no": r["no"], "komut": "bul"})["tamam"])        # öneride olmayan iş
        r = d.ile({"is": "komut", "metin": "biraz karanlık oldu"})
        self.assertFalse(d.ile({"is": "onay", "no": r["no"], "komut": "far_ac"}, 9)["tamam"])   # başka telefon
        self.assertFalse(d.p.head)
        r = d.ile({"is": "komut", "metin": "biraz karanlık oldu"})
        d.sur(erisim.ONAY_S + 0.1)
        self.assertFalse(d.ile({"is": "onay", "no": r["no"], "komut": "far_ac"})["tamam"])
        r = d.ile({"is": "komut", "metin": "biraz karanlık oldu"})
        self.assertEqual(d.ile({"is": "onay", "no": r["no"], "komut": "far_ac"})["yazi"], "Far açıldı")
        self.assertTrue(d.p.head)
        self.assertFalse(d.ile({"is": "onay", "no": r["no"], "komut": "far_ac"})["tamam"])      # bir kez

    def test_far_giderken_sonmez_ve_yinelemek_ters_cevirmez(self):
        d = self.kur()
        for _ in range(2):
            self.assertTrue(d.ile({"is": "komut", "metin": "farı aç"})["tamam"])
            self.assertTrue(d.p.head)
        d.sur(0.2, (0, 0))
        d.sur(1.5, (0.6, 0))
        self.assertEqual(d.ile({"is": "komut", "metin": "farı kapat"})["yazi"], "Önce aracı durdur")
        self.assertTrue(d.p.head)

    def test_cumle_saklanmaz(self):
        d = self.kur()
        with self.assertLogs("zifyr", "DEBUG") as g:
            bm.log.debug("bos")
            d.ile({"is": "komut", "metin": "gizli bir cümle söyledim"})
            d.ile({"is": "tepki", "kademe": 1})
        d.e.kayit.bosalt()
        self.assertNotIn("gizli", str(g.output) + str(d.e.v) + str(d.e.oneri) + "".join(f.read_text() for f in d.e.kayit.yuva if f.exists()))


class Rutin(Taban):
    def test_adimlar_kapali_listeden(self):
        for r in rutin.RUTIN.values():
            self.assertLessEqual(set(r["adim"]) - {"profil"}, set(komut.KOMUT) - {"rutin_aksam"})
        v = rutin.denetle({"aksam": {"adim": ["power", "far_ac", "lock"], "profil": 3}, "sarj": "x", "uydurma": {}})
        self.assertEqual(v, {"aksam": {"adim": ["far_ac"], "profil": None}, "sarj": {"adim": []}, "kapanis": {"adim": []}})

    def test_aksam(self):
        d = self.kur(mod=2)
        self.assertTrue(d.ile({"is": "rutin", "ad": "aksam"})["tamam"])
        self.assertTrue(d.p.head and d.p.park)
        self.assertEqual((d.p.out_t, d.p.locked, d.p.mode_i), (0.0, False, 2))
        d.p.set_lock(True)
        d.ile({"is": "rutin", "ad": "aksam"})
        self.assertTrue(d.p.locked)

    def test_profil_yavas_karakteri_hizlandirmaz(self):
        d = self.kur()
        k = d.p.kumanda
        k.isle({"ne": "profil_ekle", "ad": "Hızlı"})         # normal karakterle
        no = k.profil.liste[0]["id"]
        self.assertTrue(d.ile({"is": "rutinProfil", "id": no})["tamam"])
        self.assertFalse(d.ile({"is": "rutinProfil", "id": "yok"})["tamam"])
        self.assertTrue(d.ile({"is": "rutinAyar", "ad": "aksam", "adim": "profil", "acik": True})["tamam"])
        d.p.karakter.sec("kaygan", d.t0)
        d.sur(2.0)
        self.assertTrue(d.ile({"is": "rutin", "ad": "aksam"})["tamam"])
        self.assertEqual((d.p.karakter.secili, k.profil.aktif), ("kaygan", no))

    def test_kendiliginden_calisan_secilene_kadar_bos(self):
        d = self.kur()
        d.p.head = True

        def sarj(durum):
            d.p.charge = {"state": durum, "plugged": True}
            d.sur(0.04)
        sarj("charging")
        sarj("full")
        self.assertIsNone(d.p.notice)
        self.assertTrue(d.ile({"is": "rutinAyar", "ad": "sarj", "adim": "bul", "acik": True})["tamam"])
        d.sur(0.1)
        self.assertIsNone(d.p.notice)                        # zaten doluydu: seçmek çalıştırmaz
        sarj("charging")
        sarj("limit")
        self.assertEqual(d.p.notice[0], "Rutin tamamlandı")

    def test_kapanis_ve_kayit(self):
        d = self.kur()
        d.p.head = True
        d.ile({"is": "rutinAyar", "ad": "kapanis", "adim": "far_kapat", "acik": True})
        d.p.set_power(False)
        d.sur(3.0)
        self.assertEqual((d.p.power.state, d.p.head), ("off", False))
        self.assertFalse(d.ile({"is": "rutinAyar", "ad": "kapanis", "adim": "power", "acik": True})["tamam"])
        d.e.kayit.bosalt()
        self.assertEqual(erisim.Kalici(d.veri.name, "erisim", erisim.denetle).veri["rutin"]["kapanis"], {"adim": ["far_kapat"]})


class Bozuk(Taban):
    def test_bozuk_ileti_araci_oynatmaz(self):
        d = self.kur()
        for is_ in ("izle", "kenarOnay", "yuz", "anahtarBas", "basBas", "tut", "birak", "tepki", "enUzun", "komut", "onay", "vazgec", "rutin", "rutinAyar", "rutinProfil", "oku", None, 4, [], "power"):
            for ek in ({}, {"a": [], "ad": [], "adim": {}, "acik": 1, "kademe": [], "sn": {}, "no": [], "komut": [], "metin": {}, "yon": {}, "id": [], "ne": []}):
                d.ile({"is": is_, **ek})
                d.sur(0.02)
        self.assertEqual((d.p.out_t, d.p.locked), (0.0, False))


if __name__ == "__main__":
    unittest.main()
