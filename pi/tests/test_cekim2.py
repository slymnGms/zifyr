# -*- coding: utf-8 -*-
"""Gizlilik perdesi, akıcı sürüş videosu, yakalanan anlar, takip çekimi (cekimler.md).
Çalıştır:  python3 -m unittest tests.test_cekim2"""
import io
import os
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from tests.test_cekim import FFMPEG, Kok, Kamera, canli, jpegler
from tests.ortak import zifyr

bm = zifyr()
import an_yakala  # noqa: E402
import cekim  # noqa: E402
import cekim_bag  # noqa: E402
import foto  # noqa: E402
import gizlilik  # noqa: E402
import kara_kutu  # noqa: E402
import video  # noqa: E402


def surucu(**k):
    """Çekim'in baktığı araç: sürüş açık, kayıt ışığı yanıyor."""
    m = {"patinaj": types.SimpleNamespace(on=False)}
    return canli(**{"cfg": {"donanim": {"isik": ["serit"]}}, "lights": types.SimpleNamespace(ser=object()),
                    "yardim": types.SimpleNamespace(h=types.SimpleNamespace(m=m)), "isaret": None, "surus": types.SimpleNamespace(n=1), **k})


class Cam(Kamera):
    """wait'i olan kamera."""
    def wait(self, timeout=1.0):
        return self.frame

    def foto(self):
        return self.frame


class Kok(Kok):
    """Gizlilik seçimi ayrı iş parçacığında yazılır: klasör silinmeden bitsin."""
    def tearDown(self):
        for g in [getattr(self, "g", None), getattr(getattr(self, "p", None), "gizlilik", None)]:
            if g:
                g.kayit.kapat()
        super().tearDown()


class Perde(Kok):
    def kur(self, on=None, arka=None):
        self.p = surucu()
        on, arka = on or Cam(), arka
        on.kare()
        d = Path(self.k.name) / "g"
        return (*gizlilik.kur(self.p, on, arka, d), self.p.gizlilik)

    def test_kare_bekleme_ve_foto_kapanir(self):
        on, _, g = self.kur()
        self.assertTrue(on.frame and on.wait(0) and on.foto())
        g.ayarla(True)
        self.assertIsNone(on.frame)
        self.assertIsNone(on.wait(0.01))
        self.assertTrue(on.gizli)
        with self.assertRaisesRegex(OSError, "Gizlilik"):
            on.foto()
        g.ayarla(False)
        self.assertTrue(on.frame)

    def test_cekim_surerken_perde_inerse_foto_verilmez(self):
        cam = Cam()
        on, _, g = self.kur(cam)
        cam.foto = lambda: (g.ayarla(True), b"kare")[1]
        with self.assertRaises(OSError):
            on.foto()

    def test_ham_akis_da_perdenin_arkasinda(self):
        cam = Cam()
        cam.ham = Cam()
        cam.ham.kare()
        on, _, g = self.kur(cam)
        self.assertTrue(on.ham.frame)
        g.ayarla(True)
        self.assertIsNone(on.ham.frame)
        self.assertIsNone(on.ham.wait(0.01))

    def test_olmayan_sey_yok_gorunur(self):
        on, arka, _ = self.kur(Kamera())
        self.assertFalse(hasattr(on, "foto"))
        self.assertIsNone(getattr(on, "ham", None))
        self.assertIsNone(arka)

    def test_secim_kalicidir_bozuk_kayit_kapali_baslar(self):
        _, _, g = self.kur()
        self.assertFalse(g.acik)
        g.ayarla(True)
        self.assertTrue(g.kayit.bosalt())
        d = Path(self.k.name) / "g"
        self.assertTrue(gizlilik.Gizlilik(d).acik)
        for f in d.glob("gizlilik.*.json"):
            f.write_text("bozuk")
        self.assertTrue(gizlilik.Gizlilik(d).acik)

    def test_kamerasiz_aracta_dugme_yok(self):
        p = types.SimpleNamespace(gizlilik=None)
        self.assertEqual(gizlilik.kur(p, None, None), (None, None))
        self.assertIsNone(p.gizlilik)

    def test_bir_bosaltma_hata_verse_de_otekiler_calisir(self):
        _, _, g = self.kur()
        oldu = []
        g.kapanirken += [lambda: 1 / 0, lambda: oldu.append(1)]
        g.ayarla(True)
        self.assertEqual((g.acik, oldu), (True, [1]))

    def test_isik_kayittan_farklidir(self):
        _, _, g = self.kur()
        px = [("v", 0, 0, 0, y) for y in (-3, -2, -1, 1, 2, 3)] + [("tail", 0, 0, 0, y) for y in (-3, -2, -1, 1, 2, 3)] + [("x", 0, 0, 0, 0)]
        bos = [(0.1, 0.1, 0.1)] * 13
        self.assertEqual(g.isik(bos, px), bos)
        kayit = g.isik(bos, px, kayit=True)
        self.assertEqual([i for i, c in enumerate(kayit) if c == gizlilik.KAYIT_ISIK], [2, 3])
        g.ayarla(True)
        gizli = g.isik(bos, px, kayit=True)
        self.assertEqual([i for i, c in enumerate(gizli) if c == gizlilik.ISIK], [0, 1, 4, 5, 6, 7, 10, 11])
        self.assertEqual([gizli[i] for i in (2, 3, 8, 9)], [(0.0, 0.0, 0.0)] * 4)
        import nobet
        self.assertEqual(gizlilik.KAYIT_ISIK, nobet.ISIK)

    def test_yer_tutucu_gercek_jpeg(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow yok")
        self.assertEqual(Image.open(io.BytesIO(gizlilik.YER_TUTUCU)).size, (320, 240))


class GizliyiDiskeYazma(Kok):
    """Gizlilik açıkken hiçbir kare diske çıkmaz: bellekte bekleyen, sırada duran ve yeni gelen."""
    IZ = b"GIZLIKARE"

    def diskte(self):
        for _ in range(20):
            try:
                return [f for f in Path(self.k.name).rglob("*") if f.is_file() and self.IZ in f.read_bytes()]
            except FileNotFoundError:                        # ayar kaydı geçici dosyasını tam o anda yerine taşıdı: baştan tara
                continue
        self.fail("klasör taranamadı")

    def test_cekim(self):
        p, cam = surucu(v=1.0), Cam()
        self.p = p
        on, _ = gizlilik.kur(p, cam, None, Path(self.k.name) / "g")
        g = p.gizlilik
        k = cekim_bag.Cekim(self.c, p, on=on, thread=False, gizli=lambda: g.acik)
        g.kapanirken.append(k.gizlendi)
        k.isci.adim()
        self.assertIsNone(k.video.basla(0.0, p))
        self.assertIsNone(k.yol_basla(0.0))
        for i in range(40):                                  # hepsi sırada ve tamponda bekliyor, daha hiçbiri yazılmadı
            k.kare(i / 30, b"\xff\xd8" + self.IZ + b"\xff\xd9")
        k.isci.ver(k.isci.an, k.tampon.son(2, 30), {})
        g.ayarla(True)
        self.assertFalse(k.tampon.q)
        self.assertFalse(k.video.acik or k.yol.acik)
        for i in range(40, 80):
            k.kare(i / 30, b"\xff\xd8" + self.IZ + b"\xff\xd9")
            k.adim(i / 30, p)
        k.isci.adim()
        self.assertEqual(self.diskte(), [])
        self.assertFalse(k.tampon.q)
        for e in (k.an(9.0), k.yol_basla(9.0), k.video.basla(9.0, p), k.park_basla("on", 5, 9.0), k.alt_ac(), k.bahce_ac()):
            self.assertIn("Gizlilik", e)
        g.ayarla(False)
        k.isci.adim()
        self.assertEqual(self.diskte(), [])                  # yeniden açılınca eski kareler geri gelmez

    def test_kara_kutu(self):
        c = dict(kara_kutu.VARSAYILAN)
        kutu = kara_kutu.KaraKutu(c, kara_kutu.Depo("sd", Path(self.k.name) / "kk", 50, 0), None, thread=False)
        g = self.g = gizlilik.Gizlilik(Path(self.k.name) / "g")
        gizlilik.kutuya_bagla(g, kutu)
        kutu.goruntu("on", 1.0, self.IZ)
        self.assertEqual(len(kutu.kare), 1)
        g.ayarla(True)
        self.assertEqual((len(kutu.kare), kutu.kare_boy), (0, 0))
        kutu.goruntu("on", 2.0, self.IZ)
        self.assertEqual(len(kutu.kare), 0)

    def test_kara_kutu_yazarken_de_atar(self):
        """Tampondan alınmış ama yazılmamış kare: yazıcı son anda yeniden bakar."""
        yazilan = []
        s = types.SimpleNamespace(gizli=lambda: True, _tampon=lambda n: [(1, 0.1, "G", b"k"), (2, 0.2, "A", b"k"), (3, 0.3, "O", b"olcum")])
        a = {"n": 0, "bitis": 9, "d": types.SimpleNamespace(ozet={"kayip": 0}, yaz=lambda tip, t, v: yazilan.append(tip), indir=lambda z: None)}
        kara_kutu.KaraKutu._yaz(s, a)
        self.assertEqual(yazilan, ["O"])

    def test_foto(self):
        cam = Cam()
        p = self.p = surucu()
        on, _ = gizlilik.kur(p, cam, None, Path(self.k.name) / "g")
        p.gizlilik.ayarla(True)
        cam.frame = self.IZ
        f = foto.Fotograf.__new__(foto.Fotograf)
        f.cam, f.kilit, f.hazir, f.yer, f.c = on, threading.Lock(), threading.Event(), Path(self.k.name) / "f", {"bos_mb": 0}
        f.hazir.set()
        with mock.patch.object(foto.Fotograf, "dolu", False), self.assertRaisesRegex(OSError, "Gizlilik"):
            f.cek()
        self.assertEqual(self.diskte(), [])


class SurusVideosu(Kok):
    def kur(self, usb=None, **k):
        self.p, self.cam = surucu(**k), Cam()
        self.k2 = cekim_bag.Cekim(self.c, self.p, on=self.cam, thread=False, usb=usb)
        self.k2.isci.adim()
        return self.k2

    def test_kareler_oldugu_gibi_ve_olcumuyle(self):
        k = self.kur(v=2.0)
        self.assertIsNone(k.video.basla(0.0, self.p))
        J = [b"\xff\xd8" + bytes([i]) * 50 + b"\xff\xd9" for i in range(90)]
        for i, j in enumerate(J):
            t = i / 30
            k.kare(t, j)
            k.imu(t, {"ax": 0.5, "ay": 0.0, "az": 1.0, "gx": 0, "gy": 0, "gz": 10.0})
            k.adim(t, self.p)
            k.isci.adim()
        k.video.bitir()
        k.isci.adim()
        x, = k.isci.depo.liste()
        self.assertEqual((x["tur"], x["kare"], x["fps"], x["atlanan"], x["bitis"]), ("video", 90, 30, 0, None))
        ham = k.isci.depo._dosya(x["id"], ".ham")
        b = ham.read_bytes()
        self.assertEqual([b[yer:yer + n] for _t, yer, n in cekim.ham_dizin(ham)], J)      # yeniden sıkıştırma yok
        o = video.olcum_oku(k.isci.depo.yol(x["id"], ".olcum"))
        self.assertAlmostEqual(o["t"][-1], 2.97, delta=0.1)
        self.assertTrue(all(v == 2.0 for v in o["v"]))
        self.assertAlmostEqual(o["g"][-1], 0.5, delta=0.02)

    def test_disk_yavaslarsa_kare_atilir_surus_beklemez(self):
        k = self.kur(v=1.0)
        k.video.basla(0.0, self.p)
        boy = lambda: {f: f.stat().st_size for f in Path(self.k.name).rglob("*") if f.suffix in (".ham", ".olcum")}      # noqa: E731
        once, sure = boy(), []
        for i in range(300):                                 # yazıcı hiç koşmuyor
            t0 = time.perf_counter()
            k.kare(i / 30, b"j" * 60000)
            k.adim(i / 30, self.p)
            sure.append(time.perf_counter() - t0)
        self.assertLess(sorted(sure)[150], 0.002)            # ortanca: bilgisayar meşgulken tek bir gecikme yanıltmasın
        self.assertEqual(boy(), once)                        # sürüş döngüsünde diske hiçbir şey yazılmadı
        self.assertEqual(k.video.kare_n, k.isci.KUYRUK)
        self.assertEqual(k.video.ozet(10)["atlanan"], 300 - k.isci.KUYRUK)

    def test_isik_yanmiyorsa_baslamaz(self):
        k = self.kur(lights=types.SimpleNamespace(ser=None))
        self.assertIn("ışığı yanmıyor", k.video.basla(0.0, self.p))
        self.p.cfg["donanim"]["isik"] = []                   # şeridi olmayan araçta ışık aranmaz
        self.assertIsNone(k.video.basla(0.0, self.p))

    def test_biten_nedenler(self):
        for degis, t, neden in ((lambda p: setattr(p.power, "drive_ok", False), 1, "araç kapatıldı"), (lambda p: setattr(p, "v", 1.0), video.EN_COK_S + 1, "20 dakika"),
                                (lambda p: None, video.BOS_S + 1, "duruyor"), (lambda p: None, 6, "görüntü gelmiyor")):
            k = self.kur()
            k.video.basla(0.0, self.p)
            if t != 6:
                for i in range(20):
                    k.kare(i / 30, b"j")
            degis(self.p)
            k.adim(t, self.p)
            k.isci.adim()
            self.assertFalse(k.video.acik, neden)

    def usb(self):
        d = types.SimpleNamespace(durum_adi="hazir", bag=Path(self.k.name) / "usb")
        d.bag.mkdir()
        return d

    def test_usb_takiliysa_oraya_cekilince_kapanir(self):
        d = self.usb()
        k = self.kur(usb=d, v=1.0)
        with mock.patch.dict(video.USB, {"bos_mb": 0.001}):
            k.adim(0.0, self.p)
        k.usb.adim()
        self.assertIsNone(k.video.basla(0.1, self.p))
        self.assertEqual(k.video.ozet(1)["yer"], "usb")
        for i in range(30):
            k.kare(0.1 + i / 30, b"\xff\xd8j\xff\xd9")
        i = k.usb
        i.adim()
        k.usb_birak()                                        # güvenle çıkar: dosya kapanır, sonra bellek ayrılır
        self.assertFalse(k.video.acik)
        self.assertIsNone(k.usb)
        self.assertFalse(i.f)
        ad, = i.depo.bilgi
        self.assertTrue(ad.endswith("-vusb"))
        self.assertEqual(i.depo.bilgi[ad]["durum"], "bekliyor")
        self.assertTrue((d.bag / "zifyr-video" / f"{ad}.ham").exists())
        self.assertIsNone(k.isci_of(ad))
        self.assertIsNone(k.video.basla(2.0, self.p))        # bellek yokken SD'ye
        self.assertEqual(k.video.ozet(3)["yer"], "sd")

    def test_usb_yokken_baglama_noktasina_yazilmaz(self):
        d = self.usb()
        d.durum_adi = "yok"
        k = self.kur(usb=d)
        k.adim(0.0, self.p)
        k.video.basla(0.1, self.p)
        k.isci.adim()
        self.assertEqual(list(d.bag.iterdir()), [])

    def test_fat32_siniri(self):
        k = self.kur(v=1.0)
        k.video.basla(0.0, self.p)
        with mock.patch.object(cekim, "EN_BUYUK_DOSYA", 5000):
            for i in range(110):
                k.kare(i / 30, b"j" * 100)
                k.isci.adim()
        k.adim(4.0, self.p)
        self.assertFalse(k.video.acik)

    @unittest.skipUnless(FFMPEG, "ffmpeg yok")
    def test_kameranin_kareleri_iki_akista(self):
        """Gerçek ffmpeg, yapay MJPEG kaynağı: canlı akış seyrelir, ham akış kaynağın bütün karelerini bayt bayt taşır."""
        kaynak = Path(self.k.name) / "k.mjpeg"
        J = jpegler(60)
        kaynak.write_bytes(b"".join(J))
        import subprocess
        r, w = os.pipe()
        os.set_inheritable(w, True)
        cmd = bm.usb_komut(["-f", "mjpeg", "-framerate", "30", "-i", str(kaynak)], 15, False, False, w)
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, pass_fds=(w,))
        os.close(w)
        ham = []
        t = threading.Thread(target=lambda: ham.append(os.fdopen(r, "rb").read()))
        t.start()
        canli_ = p.stdout.read()
        t.join(10)
        p.wait(10)
        self.assertEqual(ham[0].count(b"\xff\xd8\xff"), 60)
        self.assertAlmostEqual(canli_.count(b"\xff\xd8\xff"), 30, delta=2)

    @unittest.skipUnless(FFMPEG, "ffmpeg yok")
    def test_kamera_sinifi(self):
        kaynak = ["-re", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=30"]
        with mock.patch.object(bm, "usb_komut", lambda g, fps, flip, c, fd: ["ffmpeg", "-loglevel", "error", *kaynak, "-r", str(fps), "-c:v", "mjpeg", "-f", "mjpeg", "pipe:1",
                                                                             "-map", "0:v", "-c:v", "mjpeg", "-f", "mjpeg", f"pipe:{fd}"]):
            cam = bm.UsbCamera("yok", (160, 120), 10, False, False, ham=True)
        try:
            say = {"canli": set(), "ham": set()}
            son, yeter = time.monotonic() + 10.0, lambda: len(say["canli"]) >= 10 and len(say["ham"]) > 1.8 * len(say["canli"])
            while time.monotonic() < son and not yeter():
                say["canli"].add(cam.frame)
                say["ham"].add(cam.ham.frame)
                time.sleep(0.004)
            self.assertTrue(yeter(), {a: len(b) for a, b in say.items()})
        finally:
            cam.close()
            cam.proc.wait(5)

    def test_ters_kamerada_ham_yok(self):
        k = bm.usb_komut(["-i", "x"], 24, True, False)
        self.assertNotIn("mjpeg2jpeg", k)
        self.assertIn("hflip,vflip", k)


class Yakala(Kok):
    def kur(self, **k):
        self.p = surucu(v=1.0, **k)
        self.y = an_yakala.Yakala(True, 3.0)
        return self.y

    def ucus(self, t, sn, v=1.5, g=0.1):
        self.y.v = v
        for i in range(int(sn * 100) + 1):
            self.y.imu(t + i / 100, {"ax": 0.0, "ay": 0.0, "az": g})
        self.y.imu(t + sn + 0.02, {"ax": 0.0, "ay": 0.0, "az": 2.5})

    def test_atlama(self):
        y = self.kur()
        self.ucus(1.0, 0.2)
        self.assertIsNone(y.adim(2.0, self.p, 1))            # inişin sonrası da klibe girsin
        t, tur, metin = y.adim(4.0, self.p, 1)
        self.assertEqual(tur, "atlama")
        self.assertRegex(metin, r"0,2\d sn havada")

    def test_atlama_sayilmayanlar(self):
        for sn, v, g in ((0.05, 1.5, 0.1), (0.3, 0.1, 0.1), (2.0, 1.5, 0.1), (0.3, 1.5, 0.8)):      # kasis, elde, bozuk sensör, hafif sarsıntı
            y = self.kur()
            self.ucus(1.0, sn, v, g)
            self.assertFalse(y.bekleyen, (sn, v, g))

    def test_hiz_rekoru(self):
        y = self.kur()
        for i, v in enumerate((2.0, 3.05, 2.0, 3.5, 4.0, 4.2, 3.0)):
            self.p.v = v
            y.adim(i * 0.1, self.p, 1)
        self.assertEqual([(o[2], o[3]) for o in y.bekleyen], [("hiz", "15,1 km/sa")])
        self.assertEqual(y.rekor, 4.2)

    def test_bosa_donen_teker_ve_tahmin_rekor_olmaz(self):
        for ek in ({"speed_src": "model"}, {}):
            y = self.kur(**ek)
            self.p.yardim.h.m["patinaj"].on = not ek
            for i, v in enumerate((2.0, 9.0, 2.0)):
                self.p.v = v
                y.adim(i * 0.1, self.p, 1)
            self.assertFalse(y.bekleyen)
            self.assertEqual(y.rekor, 3.0)

    def test_en_iyi_tur(self):
        T = []
        y = self.kur(isaret=types.SimpleNamespace(tur=types.SimpleNamespace(turlar=T)))
        for i, ms in enumerate((9000, 9500, 8200)):
            T.append(ms)
            y.adim(i * 9.0, self.p, 1)
            if i < 2:
                self.assertFalse(y.bekleyen)
        self.assertEqual(y.bekleyen[0][2:], ("tur", "8,20 sn"))

    def test_ara_sayi_ve_yeni_surus(self):
        y = self.kur()
        for i in range(40):
            self.ucus(i * 3.0, 0.2)
        self.assertEqual(len(y.bekleyen), an_yakala.EN_COK)
        y.ayarla(False)
        self.ucus(500, 0.2)
        self.assertFalse(y.bekleyen)
        y.liste.append(1)
        y.adim(501, self.p, 2)
        self.assertEqual(y.liste, [])

    def test_bastan_sona_foto_ve_klip(self):
        k = cekim_bag.Cekim(self.c, self.kur() and self.p, on=Cam(), thread=False)
        k.isci.adim()
        self.assertFalse(k.yakala.acik)                      # varsayılan kapalı
        k.yakala = self.y
        for i in range(400):
            t = i / 20
            k.kare(t, b"\xff\xd8%03d\xff\xd9" % i)
            if i == 200:
                self.ucus(t - 0.2, 0.2)
            k.adim(t, self.p)
        k.isci.adim()
        x, = k.isci.depo.liste()
        self.assertEqual((x["tur"], x["olay"]), ("klip", "Atlama"))
        self.assertAlmostEqual(x["kare"] / x["fps"], an_yakala.KLIP_S, delta=0.6)
        kapak = k.isci.depo.yol(x["id"], ".jpg").read_bytes()
        self.assertAlmostEqual(int(kapak[2:5]), 200, delta=1)      # fotoğraf olay anından
        self.assertEqual([(o["id"], o["ad"]) for o in k.yakala.liste], [(x["id"], "Atlama")])
        self.assertIn("fotoğraf ve klip", k.isci.haber[1])


class TakipCekimi(Kok):
    def kur(self):
        self.t = types.SimpleNamespace(durum="kapali", neden=None)
        self.p = surucu(isaret=types.SimpleNamespace(takip=self.t, tur=types.SimpleNamespace(turlar=[])))
        self.p.command = mock.Mock()
        k = cekim_bag.Cekim(self.c, self.p, on=Cam(), thread=False)
        k.isci.adim()
        return k

    def git(self, k, t, durum, kare=True):
        self.t.durum = durum
        for i in range(15):
            if kare:
                k.kare(t + i / 30, b"\xff\xd8k\xff\xd9")
            k.adim(t + i / 30, self.p)
        k.isci.adim()

    def test_baslar_kisa_kayipta_surer_biter(self):
        k = self.kur()
        self.git(k, 0, "takip")
        self.assertFalse(k.video.acik)                       # varsayılan kapalı
        self.git(k, 1, "kapali")
        k.takip_cek = True
        self.git(k, 2, "takip")
        self.assertEqual(k.video.kaynak, "takip")
        self.git(k, 3, "kayip")
        self.assertTrue(k.video.acik)
        self.t.neden = "İşaret kayboldu"
        self.git(k, 4, "duruyor")
        self.assertFalse(k.video.acik)
        x, = k.isci.depo.liste()
        self.assertEqual((x["kaynak"], x["bitis"]), ("takip", "İşaret kayboldu"))
        self.p.command.assert_not_called()                   # araca hiçbir komut vermez

    def test_elle_acilan_video_takiple_kapanmaz(self):
        k = self.kur()
        k.takip_cek = True
        k.video.basla(0.0, self.p)
        self.git(k, 0.1, "takip")
        self.git(k, 1, "kapali")
        self.assertTrue(k.video.acik)

    def test_takipte_elle_bitirilen_yeniden_baslamaz(self):
        k = self.kur()
        k.takip_cek = True
        self.git(k, 0, "takip")
        k.video.bitir()
        self.git(k, 1, "takip")
        self.assertFalse(k.video.acik)


if __name__ == "__main__":
    unittest.main()
