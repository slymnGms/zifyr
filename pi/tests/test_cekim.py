# -*- coding: utf-8 -*-
"""Çekimler: RAM tamponu, ham kareler, disk sınırı, video yapımı ve araca bağlanma (cekimler.md).
Çalıştır:  python3 -m unittest tests.test_cekim"""
import logging
import math
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cekim  # noqa: E402
import cekim_bag  # noqa: E402
import bahce  # noqa: E402
import cekim_kip  # noqa: E402
import isik_yazi  # noqa: E402

FFMPEG = shutil.which("ffmpeg")


def arac(**k):
    return types.SimpleNamespace(**{"v": 0.0, "out_t": 0.0, "inp": {"t": 0.0, "s": 0.0}, **k})


def jpegler(n):
    """Gerçek JPEG kareler (ffmpeg'in kendi deneme görüntüsü)."""
    b = subprocess.run([FFMPEG, "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=10", "-frames:v", str(n), "-f", "mjpeg", "-"], capture_output=True, check=True).stdout
    return [b"\xff\xd8" + p for p in b.split(b"\xff\xd8")[1:]]


class Kok(unittest.TestCase):
    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.k = tempfile.TemporaryDirectory()
        self.c = {**cekim.VARSAYILAN, "klasor": self.k.name + "/cekim", "bos_mb": 0.001}

    def tearDown(self):
        self.k.cleanup()
        logging.disable(logging.NOTSET)

    def isci(self, **k):
        i = cekim.Isci(self.c, thread=False, **k)
        i.adim()
        return i


class Tampon(unittest.TestCase):
    def test_sure_ve_bellek_siniri(self):
        t = cekim.Tampon(30, 1)
        for i in range(400):
            t.ekle(i * 0.1, b"x" * 1000)
        self.assertLessEqual(t.saniye(), 30.01)
        self.assertAlmostEqual(len(t.son(39.9, 15)), 151, delta=1)
        for i in range(200):
            t.ekle(40 + i * 0.1, b"x" * 20000)
        self.assertLessEqual(t.boy, 1e6)
        self.assertEqual(t.boy, sum(len(j) for _t, j in t.q))


class Ham(Kok):
    def test_yarim_kare_atilir(self):
        y = Path(self.k.name) / "a.ham"
        with open(y, "wb") as f:
            for i in range(5):
                cekim.ham_yaz(f, i, b"j" * 100)
            f.write(cekim.BAS.pack(5, 100) + b"yarim")
        self.assertEqual([x[0] for x in cekim.ham_dizin(y)], [0, 1, 2, 3, 4])

    def test_kare_sirasi_gercek_zamana_uyar(self):
        self.assertEqual(cekim.sirala([0, 0.1, 0.4], 10), [0, 1, 1, 1, 2])
        self.assertEqual(cekim.olc_fps([i / 24 for i in range(50)], 30), 24)
        self.assertEqual(cekim.olc_fps([0, 0.001, 0.002], 30), 30)


class Depo(Kok):
    def test_yer_acarken_en_eski_gider_isaretli_kalir(self):
        self.c["kota_mb"] = 1.0
        d = cekim.Depo(self.c)
        d.ac()
        for i in range(4):
            a = d.yeni("an")
            d._dosya(a, ".mp4").write_bytes(b"x" * 200_000)
            d.yaz(a, durum="hazir")
            d.acik.discard(a)
        d.sakla("000001-an", True)
        self.assertTrue(d.yer_ac(400_000))
        self.assertEqual(sorted(d.bilgi), ["000001-an", "000003-an", "000004-an"])
        self.assertFalse(d.yer_ac(900_000))                  # yetmeyecekse hiçbiri silinmez
        self.assertEqual(len(d.bilgi), 3)

    def test_silme_geri_alinir_sonra_gercekten_gider(self):
        d = cekim.Depo(self.c)
        d.ac()
        a = d.yeni("an")
        self.assertFalse(d.sil(a, 0))                        # çekilirken silinmez
        d.acik.discard(a)
        self.assertTrue(d.sil(a, 0))
        self.assertEqual(d.liste(), [])
        self.assertTrue(d.geri(a))
        d.sil(a, 0)
        d.bosalt(31)
        self.assertFalse(d.geri(a))
        self.assertEqual(list(d.yer.glob("*")), [])

    def test_yol_disari_cikamaz(self):
        d = cekim.Depo(self.c)
        d.ac()
        self.assertIsNone(d.yol("../../etc/passwd"))


class An(Kok):
    def test_basilmadikca_diske_yazilmaz(self):
        k = cekim_bag.Cekim(self.c, arac(), on=object(), thread=False)
        for i in range(300):
            k.kare(i / 10, b"\xff\xd8kare\xff\xd9")
            k.isci.adim()
        self.assertEqual(list(Path(self.c["klasor"]).glob("*")), [])

    def test_kamera_yoksa_ve_goruntu_azsa_neden_soylenir(self):
        self.assertIn("ön kamera", cekim_bag.Cekim(self.c, arac(), thread=False).an(1))
        self.assertIn("yeterli görüntü", cekim_bag.Cekim(self.c, arac(), on=object(), thread=False).an(1))

    def test_cift_basma_tek_cekim(self):
        k = cekim_bag.Cekim(self.c, arac(), on=object(), thread=False)
        for i in range(100):
            k.kare(i / 10, b"j" * 50)
        self.assertIsNone(k.an(10))
        self.assertIsNone(k.an(10.5))
        k.isci.adim()
        self.assertEqual(len(k.isci.depo.bilgi), 1)

    def test_disk_yazilamazsa_surus_surer_neden_yazilir(self):
        Path(self.k.name, "dolu").write_text("")
        self.c["klasor"] = self.k.name + "/dolu/cekim"
        k = cekim_bag.Cekim(self.c, arac(), on=object(), thread=False)
        for i in range(50):
            k.kare(i / 10, b"j")
        k.an(5)
        k.isci.adim()
        self.assertEqual(k.isci.sorun, "disk")
        self.assertIn("yazılamadı", k.isci.haber[1])

    @unittest.skipUnless(FFMPEG, "ffmpeg yok")
    def test_video_arac_durunca_yapilir(self):
        p = arac(v=1.0)
        k = cekim_bag.Cekim(self.c, p, on=object(), thread=False)
        for i, j in enumerate(jpegler(40)):
            k.kare(i / 10, j)
        k.an_sn = 30
        self.assertIsNone(k.an(4.0))
        k.isci.adim()
        k.isci.video_adim()
        x, = k.isci.depo.liste()
        self.assertEqual(x["durum"], "bekliyor")             # araç yürüyor
        p.v = 0.0
        k.isci.video_adim()
        x, = k.isci.depo.liste()
        self.assertEqual((x["durum"], x["fps"]), ("hazir", 10))
        self.assertAlmostEqual(x["sn"], 4.0, delta=0.2)
        self.assertTrue(k.isci.depo.yol(x["id"], ".jpg"))
        self.assertFalse(k.isci.depo._dosya(x["id"], ".ham").exists())
        b = k.isci.depo.yol(x["id"]).read_bytes()
        self.assertIn(b"avc1", b)
        self.assertIn(b"ftyp", b[:16])

    @unittest.skipUnless(FFMPEG, "ffmpeg yok")
    def test_guc_kesilince_kareler_kurtulur(self):
        i = self.isci()
        kap = {}
        i.ac(kap, "yol", {})
        for n, j in enumerate(jpegler(12)):
            i.kare(kap, n / 10, j)
        i.adim()
        i.f[kap["ad"]].flush()                               # kapanış yok: güç gitti
        j = self.isci()
        self.assertEqual(j.depo.bilgi[kap["ad"]]["durum"], "bekliyor")
        j.video_adim()
        self.assertEqual(j.depo.bilgi[kap["ad"]]["durum"], "hazir")

    def test_ffmpeg_yoksa_kare_saklanir_neden_yazilir(self):
        k = cekim_bag.Cekim(self.c, arac(), on=object(), thread=False)
        for i in range(30):
            k.kare(i / 10, b"j" * 50)
        k.an(3)
        k.isci.adim()
        with mock.patch.object(cekim.shutil, "which", lambda ad: None):
            k.isci.video_adim()
        x, = k.isci.depo.liste()
        self.assertEqual(x["durum"], "kare")
        self.assertIn("ffmpeg", x["neden"])
        self.assertTrue(k.isci.yeniden(x["id"]))

    def test_surus_dongusu_beklemez(self):
        en = []
        for _ in range(5):                                   # döngüyü bekleten kod beşinde de bekletir; dolu bilgisayarın tek takılması ölçüyü bozmasın
            k = cekim_bag.Cekim(self.c, arac(), on=object(), thread=False)
            for i in range(900):
                k.kare(i / 30, b"j" * 50_000)
            t = time.perf_counter()
            k.an(30)
            en.append(time.perf_counter() - t)
        self.assertLess(min(en), 0.01)


def canli(**k):
    """Benzetim aracının Çekim'in baktığı kısmı."""
    return arac(**{"speed_src": "wheel", "power": types.SimpleNamespace(state="on", drive_ok=True),
                   "battery": types.SimpleNamespace(state="ok", stop=False, pct=80), **k})


class Kamera:
    n, frame = 0, None

    def kare(self):
        self.n += 1
        self.frame = b"\xff\xd8" + str(self.n).encode() + b"\xff\xd9"


class ParkAtlama(Kok):
    def kur(self):
        self.cam, self.p = Kamera(), canli()
        self.cam.kare()
        return cekim_bag.Cekim(self.c, self.p, on=self.cam, thread=False)

    def sur(self, k, t0, sn, kare=True):
        for i in range(int(sn * 2)):
            if kare:
                self.cam.kare()
            k.adim(t0 + i / 2, self.p)
        k.isci.adim()

    def test_aralikla_kare_ve_sure_siniri(self):
        k = self.kur()
        self.assertIsNone(k.park_basla("on", 5, 0))
        self.assertTrue(k.uyanik)                            # unutma koruması aracı kapatmasın
        self.sur(k, 0, 100)
        self.assertEqual(k.park.kare_n, 20)
        k.adim(cekim_kip.PARK_EN_COK_S + 1, self.p)
        k.isci.adim()
        self.assertFalse(k.park.acik)
        self.assertIsNone(k.uyanik)
        x, = k.isci.depo.liste()
        self.assertEqual((x["durum"], x["kare"], x["fps"], x["bitis"]), ("bekliyor", 20, 24, "3 saat doldu"))
        z = [t for t, _y, _n in cekim.ham_dizin(k.isci.depo._dosya(x["id"], ".ham"))]
        self.assertEqual(cekim.sirala(z, 24), list(range(20)))

    def test_hareket_ve_pil_bitirir(self):
        for degis, neden in ((lambda p: setattr(p, "v", 0.5), "araç hareket etti"), (lambda p: setattr(p.battery, "pct", 35), "pil azaldı"),
                             (lambda p: setattr(p.battery, "state", "low"), "pil azaldı"), (lambda p: setattr(p.power, "state", "shut"), "araç kapatıldı")):
            k = self.kur()
            k.park_basla("on", 5, 0)
            self.sur(k, 0, 80)
            degis(self.p)
            k.adim(81, self.p)
            k.isci.adim()
            self.assertFalse(k.park.acik)
            self.assertIn(neden, k.isci.haber[1])

    def test_donmus_goruntu_yazilmaz(self):
        k = self.kur()
        k.park_basla("on", 5, 0)
        self.sur(k, 0, 60, kare=False)
        self.assertFalse(k.park.acik)
        self.assertEqual(k.isci.depo.bilgi, {})              # tek kare: çok kısa, silindi
        self.assertIn("kısa", k.isci.haber[1])

    def test_yururken_ve_az_pilde_baslamaz(self):
        k = self.kur()
        self.p.v = 0.4
        self.assertIn("durdur", k.park_basla("on", 5, 0))
        self.p.v, self.p.battery.pct = 0.0, 20
        self.assertIn("Pil", k.park_basla("on", 5, 0))
        self.assertIn("bağlı değil", k.park_basla("arka", 5, 0))


class YolVideo(Kok):
    def sur(self, hizlar, fps=30):
        """hizlar: [(hız, saniye)]; 50 Hz döngü, fps hızında kamera."""
        self.p, cam = canli(), Kamera()
        k = cekim_bag.Cekim(self.c, self.p, on=cam, thread=False)
        self.assertIsNone(k.yol_basla(0.0))
        t = kare = 0.0
        for v, sn in hizlar:
            self.p.v = v
            for _ in range(int(sn * 50)):
                t += 0.02
                k.adim(t, self.p)
                if t >= kare:
                    kare += 1 / fps
                    cam.kare()
                    k.kare(t, cam.frame)
                k.isci.adim()
        return k, t

    def test_hiz_degisse_de_kare_yola_baglidir(self):
        k, _ = self.sur([(0.5, 6), (0.0, 5), (1.5, 2), (-0.5, 3)])      # 3 m + dur + 3 m + geri
        self.assertAlmostEqual(k.yol.yol, 6.0, delta=0.05)
        self.assertAlmostEqual(k.yol.kare_n, 61, delta=2)
        self.assertLessEqual(k.yol.atlanan, 1)
        k.yol.bitir()
        k.isci.adim()
        x, = k.isci.depo.liste()
        z = [t for t, _y, _n in cekim.ham_dizin(k.isci.depo._dosya(x["id"], ".ham"))]
        self.assertAlmostEqual(z[-1] - z[0], 2.0, delta=0.1)          # 6 m = 60 kare = 2 sn
        self.assertAlmostEqual(x["m"], 6.0, delta=0.05)

    def test_hizli_giderken_video_hizi_bozulmaz(self):
        k, _ = self.sur([(6.0, 3)], fps=20)                  # 18 m: kamera 30 cm'de bir yetişir
        self.assertTrue(k.yol.ozet(0)["seyrek"])
        k.yol.bitir()
        k.isci.adim()
        x, = k.isci.depo.liste()
        z = [t for t, _y, _n in cekim.ham_dizin(k.isci.depo._dosya(x["id"], ".ham"))]
        self.assertAlmostEqual(len(cekim.sirala(z, 30)), 180, delta=5)

    def test_teker_hizi_yoksa_ve_kapaninca(self):
        k, t = self.sur([(1.0, 3)])
        self.p.speed_src = "model"
        k.adim(t + 0.02, self.p)
        self.assertFalse(k.yol.acik)
        self.assertIn("Teker hızı", k.yol_basla(t))

    def test_kapanista_suren_cekim_kaybolmaz(self):
        k, _ = self.sur([(1.0, 3)])
        k.kapat()
        x, = k.isci.depo.liste()
        self.assertEqual(x["durum"], "bekliyor")


class IsikYazi(unittest.TestCase):
    """Uzun pozlamanın benzetimi: her karede yanan ışığın yeri filme işlenir; filmde resmin kendisi görünmeli."""

    def setUp(self):
        import zifyr
        cfg = {"leds": {"counts": {"v": 26, "intake": 18, "hood": [6, 6, 6, 6, 4], "gill": 6, "sill": 18, "fin": 20, "tail_center": 21, "tail_chamfer": 4, "tail_tri": [0, 0]}}}
        self.px = [p for c in zifyr.led_layout(cfg["leds"]["counts"]) for p in c]
        self.y = isik_yazi.Yazi()

    def poz(self, hizlar, taraf, fps=30):
        """Dönüş: {(yer sütunu, satır)} yanan noktalar; yer aracın gittiği yönde artar."""
        film, t, yol, son = set(), 0.0, 0.0, -1.0
        self.y.basla(0.0)
        for v, sn in hizlar:
            for _ in range(int(sn * 50)):
                t += 0.02
                yol += v * 0.02
                self.y.adim(t, v)
                if t - son < 1 / fps:
                    continue
                son = t
                yeni = self.y.isik([(0.5, 0.5, 0.5)] * len(self.px), self.px, False, 1.0)
                for (z, s, i, u, _), c in zip(self.px, yeni):
                    if z == "gill" and s == taraf and i == 1 and max(c) > 0:
                        n = round(u * 6 - 0.5)
                        film.add((int((yol + isik_yazi.GILL_Z[0] + isik_yazi.GILL_Z[1] * n - isik_yazi.BAS_M) // isik_yazi.SUTUN_M), 5 - n))
        return film

    def test_filmde_yazi_okunur(self):
        self.y.ayarla({"tur": "yazi", "yazi": "Zifyr şö", "renk": "mavi"})
        self.assertEqual(self.y.ayar["yazi"], "ZİFYR ŞÖ")
        r, n = self.y.resim, len(self.y.resim[0])
        beklenen = {(c, s) for s in range(6) for c in range(n) if r[s][c] == "1"}
        for hizlar in ([(isik_yazi.HIZ_MPS, 9)], [(0.2, 4), (0.35, 1), (0.0, 2), (0.3, 6)]):          # hız değişse, dursa da
            self.assertEqual(self.poz(hizlar, 1), beklenen)                             # sağdan bakınca araç sağa gider
            self.assertEqual({(n - 1 - c, s) for c, s in self.poz(hizlar, -1)}, beklenen)  # soldan bakınca sola

    def test_resimler_tam(self):
        for tur in isik_yazi.DESEN:
            r = isik_yazi.ciz(tur)
            self.assertEqual((len(r), len({len(s) for s in r})), (6, 1))
        for h in "ABCÇDEFGĞHIİJKLMNOÖPQRSŞTUÜVWXYZ0123456789 !?.-♥":
            r = isik_yazi.ciz("yazi", h)
            self.assertEqual((len(r), len({len(s) for s in r})), (6, 1), h)

    def test_uyari_isiklarina_dokunmaz(self):
        self.y.basla(0.0)
        self.y.adim(1.0, 0.3)
        ham = [(0.1, 0.2, 0.3)] * len(self.px)
        for mesgul in (True, False):
            yeni = self.y.isik(ham, self.px, mesgul, 1.0)
            for (z, *_), c in zip(self.px, yeni):
                if z == "tail" or mesgul and z in ("v", "hood", "intake"):
                    self.assertEqual(c, ham[0])
                elif z in ("v", "hood", "intake"):
                    self.assertEqual(max(c), 0.0)

    def test_bitis_ve_tavan(self):
        self.assertEqual(self.y.tavan(0.5, 8.0), 0.5)
        self.y.basla(0.0)
        self.assertLessEqual(self.y.tavan(0.5, 8.0), isik_yazi.KALKIS)
        self.y.v = 0.5
        self.assertEqual(self.y.tavan(0.5, 8.0), 0.0)        # hızlandıkça gaz kesilir
        self.y.v = 0.0
        self.assertEqual(self.y.tavan(0.02, 8.0), 0.02)      # tavan hiçbir zaman yükseltmez
        t, d = 0.0, []
        for v, sn in ((0.45, 6), (0.0, 6)):
            for _ in range(int(sn * 50)):
                t += 0.02
                self.y.adim(t, v)
                d.append(self.y.durum)
        self.assertEqual(sorted(set(d), key=d.index), ["yaziyor", "bitti", "kapali"])


def ornek():
    """foto.temizle'nin kabul ettiği en küçük JPEG iskeleti."""
    return b"\xff\xd8\xff\xc0\x00\x0b\x08\x00\x10\x00\x10\x01\x01\x11\x00\xff\xda\x00\x02ab\xff\xd9"


def tag(no=31, x=0.6, y=0.1, aci=0.0, kenarda=False):
    a = math.radians(aci)
    return {"no": no, "x": x, "y": y, "z": 0.08, "n": [-math.cos(a), math.sin(a), 0.0], "u": [0, 0, 1], "px": 40, "kenarda": kenarda}


class Bahce(Kok):
    def kur(self):
        self.cam = Kamera()
        self.cam.frame = ornek()
        self.isci = cekim.Isci(self.c, thread=False)
        self.gun = time.mktime((2026, 5, 1, 12, 0, 0, 0, 0, -1))
        d = bahce.Depo(Path(self.k.name) / "bahce", bos_mb=0)
        d.ac()
        self.p, self.t = canli(), 0.0
        self.g = bahce.Gunluk(d, self.isci, self.cam, saat=lambda: self.gun)
        self.g.ac(0.0)
        return self.g

    def bak(self, b, sn=4.0, v=0.0):
        self.p.v = v
        for _ in range(int(sn * 50)):
            self.t += 0.02
            self.g.adim(self.t, self.p, (self.t, [b] if b else []))
        self.isci.adim()

    def test_ilk_foto_yeri_ogretir_sonraki_ayni_yeri_bekler(self):
        g = self.kur()
        self.bak(tag(x=0.62, y=0.12), v=0.3)
        self.assertEqual(g.depo.d, {})                       # yürürken çekmez
        self.bak(tag(x=0.62, y=0.12), sn=2)
        self.assertEqual(g.depo.d, {})                       # ilk seferde uğrayıp geçmek yetmez
        self.bak(tag(x=0.62, y=0.12), sn=2)
        self.assertEqual(list(g.depo.d["31"]["foto"]), ["20260501"])
        self.assertAlmostEqual(g.depo.d["31"]["ref"]["x"], 0.62)
        self.bak(tag(x=0.62, y=0.12))
        self.assertIn("Bugünkü", g.tarif)
        self.gun += 7 * 86400
        for b, bekle in ((tag(x=0.9, y=0.12), "28 cm ileri"), (tag(x=0.5, y=0.12), "12 cm geri"), (tag(x=0.62, y=0.3), "sağdan"),
                         (tag(x=0.62, y=-0.05), "soldan"), (tag(x=0.62, y=0.12, aci=20), "sağdan"), (tag(kenarda=True), "ortala")):
            self.bak(b)
            self.assertIn(bekle, g.tarif)
            self.assertEqual(len(g.depo.d["31"]["foto"]), 1)
        self.bak(tag(x=0.65, y=0.10, aci=3))
        self.assertEqual(list(g.depo.d["31"]["foto"]), ["20260501", "20260508"])
        self.assertAlmostEqual(g.depo.d["31"]["ref"]["x"], 0.62)                 # ölçü ilk günkü kalır, kaymaz

    def test_baska_isaretler_ve_yine_de(self):
        g = self.kur()
        self.bak(tag(no=21))
        self.assertEqual((g.no, g.depo.d), (None, {}))
        self.assertIn("işareti", g.yine_de())
        self.bak(tag(x=0.6))
        self.gun += 86400
        self.bak(tag(x=1.0))
        self.assertIsNone(g.yine_de())
        self.bak(tag(x=1.0))
        self.assertEqual(len(g.depo.d["31"]["foto"]), 2)
        self.assertAlmostEqual(g.depo.d["31"]["ref"]["x"], 1.0)

    def test_disk_hatasi_kapatir(self):
        g = self.kur()
        with mock.patch.object(g.depo, "yer_ac", return_value=False):
            self.bak(tag())
        self.assertFalse(g.acik)
        self.assertIn("yer kalmadı", self.isci.haber[1])

    def test_kota_ilk_ve_sonu_korur_aradan_siler(self):
        self.kur()
        d = self.g.depo
        for gun in ("20260501", "20260508", "20260509", "20260520"):
            d.ekle("31", gun, b"x" * 100, {"x": 1, "y": 0, "aci": 0})
        d.kota = 420
        d.ekle("31", "20260601", b"x" * 100, None)
        self.assertEqual(sorted(d.d["31"]["foto"]), ["20260501", "20260509", "20260520", "20260601"])

    def test_sil_geri_al_ve_yeniden_ac(self):
        self.kur()
        d = self.g.depo
        d.ekle("31", "20260501", b"a", {"x": 1, "y": 0, "aci": 0})
        d.ekle("31", "20260508", b"b", None)
        self.assertTrue(d.adla("31", "  Domates  fidesi "))
        self.assertTrue(d.sil("31"))
        self.assertEqual(d.liste(), [])
        self.assertTrue(d.geri())
        self.assertFalse(d.geri())
        y = bahce.Depo(d.yer, bos_mb=0)
        y.ac()
        self.assertEqual(y.liste(), [{"no": "31", "ad": "Domates fidesi", "foto": ["20260501", "20260508"]}])
        self.assertEqual(y.d["31"]["ref"]["x"], 1)
        self.assertIsNone(y.yol("../31", "20260501"))


if __name__ == "__main__":
    unittest.main()
