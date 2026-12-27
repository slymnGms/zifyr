# -*- coding: utf-8 -*-
"""Çekim hareketleri ve bakış turu (cekimler.md): gerçek Pilot, park ve düşme zinciri, ayrı fizik (gerial_ortak.Dunya).
Çalıştır:  python3 -m unittest tests.test_cekim_hareket"""
import logging
import math
import tempfile
import types
import unittest
from unittest import mock

from tests import gerial_ortak
from tests.gerial_ortak import KIM, Dunya, bm

import cekim  # noqa: E402
import cekim_bag  # noqa: E402
import cekim_hareket as ch  # noqa: E402


class Cam:
    n, frame, dur = 0, b"\xff\xd8x\xff\xd9", False


class Sahne(Dunya):
    def __init__(self, klasor, degis=None, **k):
        super().__init__(hizli=True, degis=degis, **k)
        p = self.p
        self.cam, self.gizli = Cam(), False
        c = {**cekim.VARSAYILAN, "klasor": klasor, "bos_mb": 0.001}
        self.c = p.cekim = cekim_bag.Cekim(c, p, on=self.cam, thread=False, gizli=lambda: self.gizli)
        self.c.isci.adim()
        self.iz_m, self.m = self.m, self                     # Dunya.adim: m.mesaj ve m.adim buraya gelir
        self.h_ = self.c.hareket = ch.CekimHareket(p, self.cfg, self.c, saat=self.k.saat)
        self.ad, self.gazlar, self.foto = "yaysag", [], 0
        p.konfor.foto = types.SimpleNamespace(cek=self._cek)
        self.sur(9.0)                                        # açılış, jiroskop

    def _cek(self):
        self.foto += 1

    def mesaj(self, d, kim):
        return self.h_.mesaj({**d, "hareket": self.ad}, kim)

    # Dunya'nın adim'i m.adim(t, dt) çağırır; Sahne'nin kendi adim'i Dunya'nınki olduğundan ayır
    def adim(self, *a, **k):
        if len(a) == 2 and isinstance(a[0], float) and isinstance(a[1], float):      # (t, dt): çevrimin içinden
            t, dt = a
            self.iz_m.adim(t, dt)
            self.h_.adim(t, dt)
            self.gazlar.append(self.p.out_t)
            self.c.adim(t, self.p)
            if not self.cam.dur:
                self.c.kare(t, self.cam.frame)
            self.c.isci.adim()
            return None
        return super().adim(*a, **k)

    @property
    def acik(self):
        return self.h_.acik

    def yap(self, ad, sn=40.0, her=None):
        self.ad = ad
        return self.geri(sn, her)


class Hareket(unittest.TestCase):
    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.t = tempfile.TemporaryDirectory()
        self.d = None

    def tearDown(self):
        if self.d:
            self.d.kapat()
        self.t.cleanup()
        logging.disable(logging.NOTSET)

    def kur(self, **k):
        if self.d:
            self.d.kapat()
        self.t.cleanup()
        self.t = tempfile.TemporaryDirectory()
        self.d = Sahne(self.t.name + "/c", **k)
        return self.d

    def test_uc_hareket_yolunu_yurur_ve_kaydeder(self):
        for ad, yon, m in (("yaysol", 1, 1.6), ("yaysag", 1, 1.6), ("yaklas", 1, 2.5), ("geri", -1, 2.0)):
            d = self.kur()
            x0, y0, a0 = d.yer
            en = [0.0]
            y = d.yap(ad, her=lambda d: en.__setitem__(0, max(en[0], abs(d.v))))
            self.assertTrue(y["tamam"], (ad, y))
            self.assertTrue(d.h_.tamam, (ad, d.h_.neden))
            x, yy, a = d.yer
            yol = abs(a - a0) * 1.1 if "yay" in ad else math.hypot(x - x0, yy - y0)
            self.assertAlmostEqual(yol, m, delta=0.3, msg=ad)
            self.assertLess(en[0], 0.6, ad)
            if "yay" not in ad:
                self.assertGreater(yon * ((x - x0) * math.cos(a0) + (yy - y0) * math.sin(a0)), 0, ad)
            d.sur(1.5)
            self.assertFalse(d.c.video.acik)
            k, = d.c.isci.depo.liste()
            self.assertEqual((k["tur"], k["kaynak"], k["durum"]), ("video", "hareket", "bekliyor"), ad)
            self.assertIsNone(d.p.source)

    def test_yaylar_ters_yone_doner(self):
        yon = {}
        for ad in ("yaysol", "yaysag"):
            d = self.kur()
            a0 = d.yer[2]
            d.yap(ad)
            yon[ad] = d.yer[2] - a0
        self.assertGreater(yon["yaysol"], 0.9)               # psi + sola
        self.assertLess(yon["yaysag"], -0.9)

    def test_garaj_siniri_asilmaz(self):
        d = self.kur()
        d.p.mode_i = len(d.cfg["modes"]) - 1
        for ad in ("yaysag", "yaklas"):
            d.gazlar.clear()
            d.yap(ad)
            self.assertLessEqual(max(d.gazlar), d.cfg["modes"][0]["limit"] + 1e-9)
            d.sur(2)

    def test_yaklasma_60_cm_kala_durur(self):
        d = self.kur(duvarlar=[(2.3, -2, 2.3, 2)])
        self.assertTrue(d.yap("yaklas")["tamam"])
        self.assertTrue(d.h_.tamam, d.h_.neden)
        kalan = 2.3 - d.yer[0] - d.g["front_m"]
        self.assertGreater(kalan, 0.5)
        self.assertLess(kalan, 0.75)

    def test_yaklasacak_yer_yoksa_baslamaz(self):
        d = self.kur(duvarlar=[(1.0, -2, 1.0, 2)])
        self.assertEqual(d.yap("yaklas")["yazi"], "Önde engel var")
        self.assertFalse(d.c.video.acik)

    def test_geri_cekilirken_arkada_engel(self):
        d = self.kur(duvarlar=[(-1.7, -2, -1.7, 2)])
        self.assertTrue(d.yap("geri")["tamam"])
        self.assertEqual((d.h_.neden, d.h_.tamam), ("Arkada engel var", False))
        self.assertGreater(d.yer[0] - d.g["rear_m"] + 1.7, 0.1)

    def test_geri_cekilme_dusme_sensoru_ister(self):
        d = self.kur(degis=lambda c: c["opsiyon"].__setitem__("dusme", False))
        self.assertEqual(d.yap("geri")["yazi"], "Düşme algılama kapalı")
        self.assertTrue(d.yap("yaysag")["tamam"])            # öbürleri etkilenmez

    def durdur(self, is_, ad="yaysag", pay=0.25):
        d = self.kur()
        d.ad = ad
        self.assertTrue(d.bas()["tamam"])
        d.sur(2.5, None)
        self.assertGreater(abs(d.v), 0.15, d.h_.neden)
        x, y, _ = d.yer
        is_(d)
        d.sur(1.5, None)
        self.assertFalse(d.acik)
        self.assertLess(abs(d.v), 0.02)
        self.assertLess(math.hypot(d.yer[0] - x, d.yer[1] - y), pay)
        x, y, _ = d.yer
        d.sur(2.0, None)                                     # parmak hâlâ basılı: kendiliğinden yeniden başlamaz
        self.assertFalse(d.acik)
        self.assertLess(math.hypot(d.yer[0] - x, d.yer[1] - y), 0.01)
        return d

    def test_durduran_nedenler(self):
        for ad in ("yaysag", "geri"):
            for is_, neden in ((lambda d: d.p.set_lock(True), "Araç kilitli"), (lambda d: d.birak(), "Düğmeyi bıraktın"),
                               (lambda d: setattr(d, "kesik_nabiz", True), "Telefon bağlantısı koptu"), (lambda d: setattr(d, "gizli", True), "Gizlilik açık, kameralar kapalı"),
                               (lambda d: d.p.command("pad", 0.0, 0.0, False), "Sürüşü sen aldın"), (lambda d: d.c.video.bitir(), "Kayıt durdu"),
                               (lambda d: setattr(d.p, "assist", False), "Sürüş asistanı kapalı")):
                d = self.durdur(is_, ad)
                self.assertEqual(d.h_.neden, neden)

    def test_teker_sensoru_susarsa_durur(self):
        d = self.durdur(lambda d: setattr(d.esp, "teker", False))
        self.assertIn("hız sensörü", d.h_.neden)

    def test_kamera_kare_vermiyorsa_yurumez(self):
        d = self.kur()
        d.cam.dur = True
        x = d.yer[0]
        self.assertTrue(d.yap("yaysag")["tamam"])
        self.assertEqual(d.h_.neden, "Kameradan görüntü gelmiyor")
        self.assertLess(abs(d.yer[0] - x), 0.005)

    def test_kayit_isigi_yanmiyorsa_yurumez(self):
        d = self.kur()
        with mock.patch.object(cekim_bag.video.nobet, "isik_yanar", lambda *a: False):
            self.assertIn("ışığı", d.yap("yaysag")["yazi"])
        self.assertFalse(d.acik)

    def test_acilamadigi_haller(self):
        for hazirla, yazi in ((lambda d: d.p.set_lock(True), "Araç kilitli"), (lambda d: setattr(d.p, "ilk", True), "İlk deneme kipi açık"),
                              (lambda d: d.p.olculmemis.append("v_full_mps"), "Aracın hızı ve freni ölçülmedi"), (lambda d: setattr(d.p.konfor.sabit, "acik", True), "Hız sabitleme açık"),
                              (lambda d: setattr(d.p, "yetki", types.SimpleNamespace(misafir=lambda: True)), "Araç misafirde"), (lambda d: setattr(d, "gizli", True), "Gizlilik açık, kameralar kapalı"),
                              (lambda d: setattr(d.p, "isaret", types.SimpleNamespace(aktif=types.SimpleNamespace(ad="Takip"))), "Önce şunu bitir: Takip")):
            d = self.kur()
            hazirla(d)
            self.assertEqual(d.h_.engeller(d.k.saat.t, "yaysag"), [yazi])

    def test_bilinmeyen_hareket_ve_baska_telefon(self):
        d = self.kur()
        d.ad = "firla"
        self.assertIsNone(d.bas())
        for x in (None, 3, ["geri"]):
            d.ad = x
            self.assertIsNone(d.bas())
        d.ad = "yaysag"
        d.bas()
        self.assertFalse(d.mesaj({"is": "bas"}, KIM + 1)["tamam"])
        d.mesaj({"is": "birak"}, KIM + 1)
        self.assertTrue(d.acik)
        d.birak()

    def test_suren_elle_kayit_kapanmaz(self):
        d = self.kur()
        d.c.video.basla(d.k.saat.t, d.p)
        d.yap("yaysag")
        d.sur(3)
        self.assertTrue(d.c.video.acik)

    def test_kendi_gidiyor_isigi_ve_ozet(self):
        d = self.kur()
        self.assertFalse(d.c.kendi)
        self.assertEqual(set(d.h_.ozet()["engel"]), set(ch.HAREKET))
        d.bas()
        self.assertTrue(d.c.kendi)
        self.assertEqual(d.h_.ozet()["ad"], "yaysag")


class BakisTuru(Hareket):
    """Hareket'in kurulumu; kıpırtı görüntüden değil, verilen işaretten."""

    def kur(self, kipirti=None, **k):
        d = super().kur(**k)
        d.bakti = []

        def adim(now):
            d.bakti.append(round(now, 1))
            self.assertLess(abs(d.v), 0.03)                  # yalnız dururken bakar
            return bool(kipirti and d.h_.durak >= kipirti)
        d.h_.bakis = types.SimpleNamespace(adim=adim, sifirla=lambda: None)
        return d

    def test_bulunca_uzaktan_foto_ceker_ve_biter(self):
        d = self.kur(kipirti=3)
        self.assertTrue(d.yap("hayvan")["tamam"])
        self.assertEqual((d.foto, d.h_.durak, d.h_.tamam), (1, 3, True))
        self.assertIn("fotoğraf çekildi", d.h_.neden)
        self.assertFalse(d.c.video.acik)

    def test_bulamazsa_tur_biter_hic_geri_gitmez(self):
        d = self.kur()
        en = [0.0, 0.0]
        d.yap("hayvan", 90, her=lambda d: en.__setitem__(slice(None), [min(en[0], d.v), max(en[1], d.v)]))
        self.assertEqual((d.foto, d.h_.durak, d.h_.tamam), (0, ch.DURAK, True))
        self.assertGreaterEqual(en[0], -1e-6)
        self.assertLess(en[1], 0.45)

    def test_yaklasan_ve_yakindaki_durdurur(self):
        d = self.kur()
        d.ad = "hayvan"
        d.bas()
        d.sur(1.2, None)
        self.assertEqual(d.h_.durum, "bakiyor")
        x, y, a = d.yer
        r = d.g["front_m"] + 1.1
        d.duvarlar.append((x + r, y - .3, x + r, y + .3))    # menzile yeni giren
        d.sur(1.0, None)
        self.assertEqual(d.h_.neden, "Önden bir şey yaklaşıyor")
        d = self.kur(duvarlar=[(1.0, -1, 1.0, 1)])
        self.assertEqual(d.yap("hayvan")["yazi"], "Önde yakında bir şey var")

    def test_foto_cekilemezse_nedeni_yazar(self):
        d = self.kur(kipirti=1)
        d.p.konfor.foto.cek = mock.Mock(side_effect=OSError("Fotoğraf alanı dolu, önce birkaçını sil"))
        d.yap("hayvan")
        self.assertEqual((d.h_.tamam, d.h_.neden), (False, "Fotoğraf alanı dolu, önce birkaçını sil"))


for ad in [a for a in dir(Hareket) if a.startswith("test_")]:      # yalnız kurulum için türetildi
    setattr(BakisTuru, ad, None) if ad not in BakisTuru.__dict__ else None


class Kipirti(unittest.TestCase):
    def kare(self, x=None, isik=90):
        import io
        from PIL import Image, ImageDraw
        im = Image.new("L", (640, 480), isik)
        d = ImageDraw.Draw(im)
        for i in range(0, 640, 80):
            d.line((i, 0, i, 480), fill=isik + 30, width=4)
        if x is not None:
            d.ellipse((x, 250, x + 120, 330), fill=20)
        b = io.BytesIO()
        im.save(b, "JPEG")
        return b.getvalue()

    def bak(self, kareler):
        q = []
        cam = types.SimpleNamespace(frame=None)
        b = ch.Bakis(types.SimpleNamespace(ver=lambda f, *a: q.append((f, a))), cam)
        for i, k in enumerate(kareler):
            cam.frame = k
            b.adim(i * 0.4)
            while q:
                f, a = q.pop()
                f(*a)
        return b.adim(99)

    def setUp(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("Pillow yok")

    def test_hayvan_gorulur_duran_oda_ve_isik_gorulmez(self):
        self.assertTrue(self.bak([self.kare(x) for x in (100, 180, 260, 340)]))
        self.assertFalse(self.bak([self.kare(100)] * 5))
        self.assertFalse(self.bak([self.kare(isik=i) for i in (90, 120, 90, 120)]))      # lamba, bulut
        self.assertFalse(self.bak([self.kare(100), self.kare(180), self.kare(180), self.kare(180)]))      # tek sıçrama yetmez


del gerial_ortak, bm
if __name__ == "__main__":
    unittest.main()
