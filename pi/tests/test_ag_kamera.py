# -*- coding: utf-8 -*-
"""Ağ kameraları: yayın servisi (kam_yayin.py) AYRI SÜREÇTE dört sahte kamerayla, Pi tarafı (ag_kamera.py) burada. Gecikme, kopma, donma, geri gelme.
Gerçek modül ve gerçek kablo yoktur; kablonun yavaşlaması ve çekilmesi aradaki vekil soketle taklit edilir."""
import copy
import json
import logging
import shutil
import socket
import subprocess
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

PI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PI))
import ag_kamera as AG  # noqa: E402
import zifyr as bm  # noqa: E402
import kam_yayin as KY  # noqa: E402
import koruma  # noqa: E402
import yan_kamera as Y  # noqa: E402

logging.getLogger("zifyr").setLevel(logging.CRITICAL)
YEREL = "127.0.0.1"
YUK = 0.35                                       # sınama makinesi doluyken tanınan pay


def bekle(kosul, sure=6.0):
    son = time.monotonic() + sure
    while time.monotonic() < son:
        if kosul():
            return True
        time.sleep(0.01)
    return False


class Servis:
    """Modül: ayrı süreç."""

    def __init__(self, port=0, ayar=None):
        self.p = subprocess.Popen([sys.executable, "-B", str(PI / "kam_yayin.py"), "--sahte", "--port", str(port)] + ([str(ayar)] if ayar else []),
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.port = int(self.p.stdout.readline().rsplit(":", 1)[1])

    def de(self, s):
        self.p.stdin.write(s + "\n")
        self.p.stdin.flush()

    def kapat(self):
        self.p.kill()
        self.p.wait()
        self.p.stdin.close()
        self.p.stdout.close()


class Vekil:
    """Kablo: iki yöne bayt taşır. gec: tek yön gecikmesi (sn). cekik: baytlar yutulur, bağlantı kapanmaz (çekilen kablo böyle görünür)."""

    def __init__(self, hedef):
        self.hedef, self.gec, self.cekik, self.acik = hedef, 0.0, False, True
        self.s = socket.create_server((YEREL, 0))
        self.port = self.s.getsockname()[1]
        threading.Thread(target=self._kabul, daemon=True).start()

    def _kabul(self):
        while self.acik:
            try:
                a, _ = self.s.accept()
            except OSError:
                return
            try:
                b = socket.create_connection((YEREL, self.hedef), 1.0)
                b.settimeout(None)
            except OSError:                                  # modül kapalı: Pi'nin denemesi boşa gider, kablo durur
                a.close()
                continue
            for x, y in ((a, b), (b, a)):
                threading.Thread(target=self._tasi, args=(x, y), daemon=True).start()

    def _tasi(self, x, y):
        kuyruk, var = [], threading.Condition()

        def yaz():
            while True:
                with var:
                    while not kuyruk:
                        var.wait()
                    t, d = kuyruk.pop(0)
                time.sleep(max(0.0, t - time.monotonic()))
                try:
                    if not d:
                        y.shutdown(socket.SHUT_RDWR)
                        return
                    y.sendall(d)
                except OSError:
                    return
        threading.Thread(target=yaz, daemon=True).start()
        while True:
            try:
                d = x.recv(65536)
            except OSError:
                d = b""
            if self.cekik and d:
                continue
            with var:
                kuyruk.append((time.monotonic() + self.gec, d))
                var.notify()
            if not d:
                return

    def kapat(self):
        self.acik = False
        self.s.close()


class Taban(unittest.TestCase):
    def setUp(self):
        self.servis = Servis()
        self.addCleanup(lambda: self.servis.kapat())
        self.kablo = Vekil(self.servis.port)
        self.addCleanup(self.kablo.kapat)
        self.modul = AG.Modul({"adres": YEREL, "port": self.kablo.port, "kendi": YEREL})

    def ac(self, *adlar):
        k = [AG.AgKamera(self.modul, a) for a in adlar]
        for c in k:
            self.addCleanup(c.close)
        for c in k:
            self.assertTrue(bekle(lambda: c.frame is not None), c.hata)
        return k if len(k) > 1 else k[0]

    def kesilme(self, cam, boz):
        """boz() anından koruma.Goruntu'nun gazı kestiği ana kadar geçen süre ve o anda karenin yaşı."""
        g = koruma.Goruntu(koruma.ayar(bm.DEFAULTS)["goruntu"])
        self.g = g
        g.bak(time.monotonic() - 2.0, "tel", "on")           # yayın çoktan açık: açılış payı bitmiş
        self.assertFalse(self.tik(cam))
        boz()
        t0 = time.monotonic()
        while time.monotonic() - t0 < 4.0:
            if self.tik(cam):
                return time.monotonic() - t0
            time.sleep(0.01)
        self.fail("gaz kesilmedi")

    def tik(self, cam):
        now = time.monotonic()
        self.g.bak(now, "tel", "on")
        self.g.tik(now, lambda kim, yon: cam.kare_t)
        return self.g.donuk


class DortKamera(Taban):
    def test_dordu_ayni_anda_akar(self):
        k = self.ac("on", "arka", "sol", "sag")
        once = [c.sayac["kare"] for c in k]
        time.sleep(1.5)
        for c, n, en_az in zip(k, once, (12, 8, 6, 6)):
            self.assertGreater(c.sayac["kare"] - n, en_az, c.ad)
            self.assertIn(b"\xff\xfe\x20\x02" + c.ad.encode() + b" ", c.frame)      # kameralar karışmaz
            self.assertLess(time.monotonic() - c.kare_t, 0.5)
            self.assertEqual(c.sayac["gec"] + c.sayac["saatsiz"], 0, c.sayac)
        d = AG.durum(self.modul.a)
        self.assertEqual({a: q["bakan"] for a, q in d["kameralar"].items()}, dict.fromkeys(KY.KAMERALAR, 1))

    def test_biri_bozulunca_oburleri_surer(self):
        on, arka = self.ac("on", "arka")
        self.servis.de("kop on")
        self.assertTrue(bekle(lambda: on.frame is None))
        n = arka.sayac["kare"]
        time.sleep(0.6)
        self.assertGreater(arka.sayac["kare"], n + 3)
        self.assertIsNotNone(arka.frame)

    def test_kapaninca_kare_vermez_modul_kamerayi_birakir(self):
        on = self.ac("on")
        on.close()
        self.assertIsNone(on.frame)
        self.assertIsNone(on.wait(0.05))
        self.assertEqual(self.modul.n, 0)
        self.assertTrue(bekle(lambda: not AG.durum(self.modul.a)["kameralar"]["on"]["acik"], 8.0))


class Zaman(Taban):
    def test_kablodaki_gecikme_karenin_yasina_girer(self):
        on = self.ac("on")
        self.kablo.gec = 0.25
        time.sleep(1.0)
        yas = []
        for _ in range(8):
            if on.wait(1.0) is not None:
                yas.append(time.monotonic() - on.kare_t)
        self.assertGreaterEqual(len(yas), 4)
        self.assertGreater(min(yas), 0.24)                                      # hiçbir kare olduğundan genç görünmez
        self.assertLess(sorted(yas)[len(yas) // 2], 0.25 + 0.2)

    def test_bastan_yavas_kabloda_da_yas_gizlenmez(self):
        """Saat, yavaşlığı hiç görmediği hızlı bir andan öğrenemez: yine de kare genç gösterilmez."""
        self.kablo.gec = 0.15
        on = self.ac("on")
        for _ in range(5):
            if on.wait(1.0) is not None:
                self.assertGreater(time.monotonic() - on.kare_t, 0.149)

    def test_gec_kare_verilmez_ve_gaz_kesilir(self):
        on = self.ac("on")
        sure = self.kesilme(on, lambda: setattr(self.kablo, "gec", 0.9))
        self.assertLess(sure, 0.5 + YUK)
        n = on.sayac["kare"]
        self.assertTrue(bekle(lambda: on.sayac["gec"] > 3))
        self.assertLessEqual(on.sayac["kare"], n + 1)
        self.assertIsNone(on.frame)
        self.assertIsNone(on.wait(0.3))

    def test_modulde_geciken_kare_de_gectir(self):
        on = self.ac("on")
        sure = self.kesilme(on, lambda: self.servis.de("gecik on 0.8"))
        self.assertLess(sure, 0.5 + YUK)
        self.assertTrue(bekle(lambda: on.sayac["gec"] > 3))
        self.assertIsNone(on.frame)


class Kesinti(Taban):
    def geri(self, cam, onar):
        """Yayın dönünce kare yine gelir; gaz, görüntü don_sn boyunca akmadan açılmaz."""
        onar()
        self.assertTrue(bekle(lambda: cam.frame is not None, 10.0), cam.hata)
        t0 = time.monotonic()
        self.assertTrue(self.tik(cam))
        self.assertTrue(bekle(lambda: not self.tik(cam), 6.0))
        self.assertGreaterEqual(time.monotonic() - t0, 0.45)

    def test_donan_kamera(self):
        on = self.ac("on")
        self.assertLess(self.kesilme(on, lambda: self.servis.de("don on")), 0.5 + YUK)
        self.assertIsNone(on.wait(0.2))
        self.geri(on, lambda: self.servis.de("ak on"))

    def test_ayni_kareyi_yineleyen_kamera_donmus_sayilir(self):
        on = self.ac("on")
        self.assertLess(self.kesilme(on, lambda: self.servis.de("tekrar on")), 0.5 + YUK)
        self.assertGreater(on.sayac["ayni"], 3)
        self.geri(on, lambda: self.servis.de("ak on"))

    def test_kamera_sokulur_takilir(self):
        on = self.ac("on")
        self.assertLess(self.kesilme(on, lambda: self.servis.de("kop on")), 0.5 + YUK)
        self.geri(on, lambda: self.servis.de("ak on"))

    def test_kablo_cekilir_takilir(self):
        on = self.ac("on")
        self.assertLess(self.kesilme(on, lambda: setattr(self.kablo, "cekik", True)), 0.5 + YUK)
        self.geri(on, lambda: setattr(self.kablo, "cekik", False))

    def test_modul_yeniden_acilir(self):
        on = self.ac("on")
        eski, port = on.sira, self.servis.port
        self.assertLess(self.kesilme(on, self.servis.kapat), 0.5 + YUK)

        def ac():
            self.servis = Servis(port)
        self.geri(on, ac)
        self.assertNotEqual(on.sira[0], eski[0])                                 # sıra ve saat baştan sayılır, kare yine kabul edilir


class SaatHesabi(unittest.TestCase):
    def setUp(self):
        self.t = [100.0]
        self.s = AG.Saat({}, lambda: self.t[0])

    def test_kare_hicbir_zaman_oldugundan_genc_cikmaz(self):
        fark = 1000.0                                                           # Pi saati = modül saati − 1000
        for gidis, donus in ((0.2, 0.001), (0.001, 0.3), (0.05, 0.05), (0.0004, 0.0004)):
            p0 = self.t[0]
            self.s.ekle("a", p0, p0 + gidis + fark, p0 + gidis + donus)
            self.t[0] += 0.5
            self.assertLessEqual(self.s.cevir("a", 5000.0), 4000.0)
        self.assertAlmostEqual(self.s.cevir("a", 5000.0), 4000.0, delta=0.0005)

    def test_eslemesiz_kare_kabul_edilmez(self):
        self.assertIsNone(self.s.cevir("a", 1.0))
        self.s.ekle("a", 100.0, 5.0, 100.001)
        self.assertIsNotNone(self.s.cevir("a", 5.0))
        self.assertIsNone(self.s.cevir("b", 5.0))                                # modülün önceki açılışı
        self.assertIsNone(self.s.cevir(None, 5.0))
        self.t[0] = 100.001 + AG.SAAT_ESKI_S + 0.01
        self.assertIsNone(self.s.cevir("a", 5.0))                                # saat bağlantısı kopmuş


class Kabul(unittest.TestCase):
    """AgKamera._al: ağ olmadan, kare kare."""

    def setUp(self):
        self.k = AG.AgKamera.__new__(AG.AgKamera)
        self.k.cond, self.k._kare, self.k.kare_t, self.k.sira = threading.Condition(), None, None, None
        self.k.sayac = AG.collections.Counter()
        self.k.saat = mock.Mock(cevir=lambda a, m: m)

    def test_sira_geri_gitmez(self):
        t = time.monotonic()
        self.assertTrue(self.k._al("a", 5, t - .05, b"1"))
        self.assertFalse(self.k._al("a", 5, t - .04, b"2"))
        self.assertFalse(self.k._al("a", 4, t - .03, b"3"))
        self.assertTrue(self.k._al("a", 8, t - .02, b"4"))
        self.assertEqual(self.k.sayac["atlanan"], 2)
        self.assertTrue(self.k._al("b", 1, t - .01, b"5"))                      # modül yeniden açıldı

    def test_gelecekten_gelen_ve_yasli_kare(self):
        self.assertFalse(self.k._al("a", 1, time.monotonic() + 1.0, b"1"))
        self.assertFalse(self.k._al("a", 2, time.monotonic() - 0.6, b"2"))
        self.assertIsNone(self.k.frame)
        self.assertEqual((self.k.sayac["saatsiz"], self.k.sayac["gec"]), (1, 1))

    def test_kare_beklerken_yaslanir(self):
        self.k._al("a", 1, time.monotonic() - 0.4, b"1")
        self.assertEqual(self.k.frame, b"1")
        time.sleep(0.15)
        self.assertIsNone(self.k.frame)

    def test_sinir_korumanin_siniridir(self):
        self.assertLessEqual(AG.TAZE_S, koruma.ayar(bm.DEFAULTS)["goruntu"]["donuk_sn"])
        self.assertEqual(koruma.ayar(bm.DEFAULTS)["goruntu"]["donuk_sn"], 0.5)


class YayinAyari(unittest.TestCase):
    def test_disari_acik_adres_reddedilir(self):
        for a in ("0.0.0.0", "", "8.8.8.8", "255.255.255.255", "224.0.0.1", "::", "localhost", None, "192.168.77.0/24"):
            with self.assertRaises(ValueError, msg=a):
                KY.ayar({"adres": a})
            with self.assertRaises(ValueError, msg=a):
                KY.ayar({"izinli": [a]})
        self.assertEqual(KY.ayar({})["adres"], "192.168.77.2")
        for kotu in ({"izinli": []}, {"baska": 1}, {"port": "80"}, {"kameralar": {"ust": {}}}, {"kameralar": {}}, {"kameralar": {"on": {"fps": 0}}},
                     {"kameralar": {"on": {"giris": "/dev/a"}, "sol": {"giris": "/dev/a"}}}):
            with self.assertRaises(ValueError, msg=kotu):
                KY.ayar(kotu)

    def test_ornek_kendini_dogrular(self):
        self.assertEqual(KY.ayar(copy.deepcopy(KY.ORNEK)), KY.ORNEK)

    def test_yalniz_verilen_adreste_dinler_izinsizi_almaz(self):
        a = KY.ayar({"adres": YEREL, "port": 0, "izinli": ["192.168.77.1"], "kameralar": {"on": {"giris": "sahte"}}})
        s = KY.Sunucu(a)
        self.addCleanup(s.server_close)
        self.assertEqual(s.server_address[0], YEREL)
        threading.Thread(target=s.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(s.shutdown)
        with self.assertRaises(OSError):
            urllib.request.urlopen(f"http://{YEREL}:{s.server_port}/durum", timeout=2).read()
        s.izinli = frozenset([YEREL])
        self.assertIn("on", json.load(urllib.request.urlopen(f"http://{YEREL}:{s.server_port}/durum", timeout=2))["kameralar"])
        with self.assertRaises(urllib.error.HTTPError) as h:
            urllib.request.urlopen(f"http://{YEREL}:{s.server_port}/kamera/../etc", timeout=2)
        h.exception.close()

    def test_bakan_siniri(self):
        k = KY.Kamera("on", {"giris": "sahte", "fps": 10})
        self.assertEqual([k.gir() for _ in range(KY.EN_COK_BAKAN + 1)], [True] * KY.EN_COK_BAKAN + [False])
        for _ in range(KY.EN_COK_BAKAN):
            k.cik()
        self.assertTrue(k.gir())
        k.cik()

    def test_usb_kamera_yeniden_sikistirilmaz(self):
        q = KY.ORNEK["kameralar"]["on"]
        self.assertIn("mjpeg2jpeg", KY.ffmpeg_komut(q))
        self.assertIn("hflip,vflip", KY.ffmpeg_komut({**q, "cevir": True}))


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg yok")
class FfmpegYolu(unittest.TestCase):
    def test_gercek_jpeg_ffmpeg_surecinden_gecer(self):
        q = {**KY.ORNEK["kameralar"]["on"], "giris": "lavfi:testsrc2=size=320x240:rate=15"}
        s = KY.Sunucu({"adres": YEREL, "port": 0, "izinli": [YEREL], "kameralar": {"on": q}})
        threading.Thread(target=s.serve_forever, args=(0.05,), daemon=True).start()
        k = AG.AgKamera(AG.Modul({"adres": YEREL, "port": s.server_port, "kendi": YEREL}), "on")
        try:
            self.assertTrue(bekle(lambda: k.sayac["kare"] > 10, 15.0), k.hata)
            self.assertGreater(len(k.wait(1.0)), 1000)
        finally:
            k.close()
            s.shutdown()
            self.assertTrue(bekle(lambda: s.kameralar["on"].is_ is None, 8.0))      # bakan gidince ffmpeg kapanır
            s.server_close()


class PiAyari(unittest.TestCase):
    def cfg(self, **k):
        return {**copy.deepcopy(bm.DEFAULTS), **k}

    def test_varsayilan_usb_ve_csi_yolu_degismedi(self):
        c = self.cfg()
        self.assertEqual(c["camera"], "auto")
        with mock.patch.object(bm, "csi_present", return_value=[]), mock.patch.object(bm, "find_uvc", return_value="/dev/video0"), \
                mock.patch.object(bm, "UsbCamera") as U, mock.patch.object(AG, "AgKamera") as A:
            self.assertEqual(bm.open_camera(c, (640, 480), 20, False)[1], "USB /dev/video0")
        U.assert_called_once()
        A.assert_not_called()

    def test_ag_secilince_dort_kamera_da_agdan(self):
        c = self.cfg(camera="ag")
        c["opsiyon"]["yan_kamera"] = True
        with mock.patch.object(AG, "AgKamera") as A:
            self.assertEqual(bm.open_camera(c, (640, 480), 20, False)[1], "ağ")
            self.assertEqual(bm.open_rear_camera(c, "ağ", (640, 480), 20)[1], "ağ")
            self.assertEqual([q.args[1] for q in A.call_args_list], ["on", "arka"])
            self.assertEqual(set(AG.yanlar(c)), {"sol", "sag"})
        c["rear_camera"] = ""
        with mock.patch.object(bm, "find_uvcs", return_value=[]):
            self.assertEqual(bm.open_rear_camera(c, "ağ", (640, 480), 20), (None, None))

    def test_ayar(self):
        self.assertEqual(AG.ayar({}), AG.VARSAYILAN)
        for kotu in ({"adres": "0.0.0.0"}, {"kendi": "1.1.1.1"}, {"port": 0}, {"x": 1}):
            with self.assertRaises(ValueError):
                AG.ayar({"ag_kamera": kotu})
        self.assertEqual((AG.VARSAYILAN["adres"], AG.VARSAYILAN["port"], [AG.VARSAYILAN["kendi"]]), (KY.ORNEK["adres"], KY.ORNEK["port"], KY.ORNEK["izinli"]))

    def test_yan_kamera_cekim_anini_korur(self):
        t = time.monotonic() - 0.3
        usb = mock.Mock(kare_t=t, cekim_t=t, wait=lambda s: time.sleep(0.02) or b"k", proc=None)
        k = Y.YanKamera("sol", lambda ver: Y.UsbYan(usb, ver))
        self.addCleanup(k.close)
        self.assertTrue(bekle(lambda: k.wait(0.1) is not None or k.kare_t is not None))
        self.assertEqual(k.kare_t, t)


if __name__ == "__main__":
    unittest.main()
