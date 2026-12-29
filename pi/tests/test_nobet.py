# -*- coding: utf-8 -*-
"""Nöbet (nobet.py): motor nötr, elle açılış, dokunma algılama, ışıksız kamera çekmez, pil ve sınırlar. Benzetim; gerçek araçta denenmedi."""
import json
import math
import random
import shutil
import tempfile
import threading
import time
import unittest
from pathlib import Path

from tests.ortak import zifyr
from tests.test_guvenlik import Temel

bm = zifyr()
import disk
import nobet  # noqa: E402
from olaylar import OLAYLAR  # noqa: E402


class Kam:
    """Her bekleyişte yeni kare veren kamera; donuk: hep aynı kare."""

    def __init__(self, donuk=False):
        self.n, self.donuk, self.frame = 0, donuk, b"\xff\xd8eski"

    def wait(self, timeout=1.0):
        time.sleep(0.002)
        if not self.donuk:
            self.n += 1
            self.frame = b"\xff\xd8%d" % self.n
        return self.frame


class Esp:
    sim, fresh = False, True

    def __init__(self):
        self.t, self.v, self.d = 0.0, 0.0, {"ax": 0.0, "ay": 0.0, "az": 1.0, "gz": 0.4}

    def ver(self, t, **d):
        self.t = t
        self.d = {"ax": 0.0, "ay": 0.0, "az": 1.0, "gz": 0.4, **d}

    def wheel_speed(self):
        return self.v

    def summary(self):
        return {"ok": True}


class Nobet(Temel):
    def baslat(self, kam=True, **ayar):
        self.dizin = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dizin, ignore_errors=True)
        p = self.hazir()
        p.esp = Esp()
        p.battery.state, p.battery.pct, p.battery.v = "ok", 80, 11.8
        p.battery.update = lambda now: None
        n = p.nobet = nobet.Nobet({"nobet": {"foto_ara_s": 0.01, **ayar}}, klasor=self.dizin)
        self.addCleanup(n.bitir)
        if kam:
            n.kam = {"on": Kam(), "arka": Kam()}
        self.n = n
        self.r = random.Random(1)
        return p

    def yurut(self, sn, komut="ayni", kaynak="ws", imu=None, sus=False, hizli=False):
        """imu: süre boyunca eklenen ivme / dönüş farkı. Ölçüme küçük gürültü eklenir. hizli: yalnız nöbet yürür, kartlar beklemede."""
        if not hasattr(self, "n"):
            return super().yurut(sn, komut, kaynak)
        for _ in range(int(round(sn / 0.02))):
            now = self.simdi()
            if not sus:
                g = {"ax": self.r.gauss(0, .006), "ay": self.r.gauss(0, .006), "az": 1 + self.r.gauss(0, .006), "gz": 0.4 + self.r.gauss(0, .3)}
                for k, v in (imu or {}).items():
                    g[k] += v
                self.p.esp.ver(now, **g)
            self.n.adim(now, self.p)
            if hizli:
                self.k.saat.t += 0.02
                continue
            super().yurut(0.02, komut, kaynak)

    def ac(self):
        self.assertIsNone(self.n.ac(self.p, self.simdi()))
        self.yurut(10.5)

    def bekle(self, sayi, sn=5.0):
        son = time.time() + sn
        while len(self.n.depo.olaylar) < sayi and time.time() < son:
            time.sleep(0.01)
        self.assertEqual(len(self.n.depo.olaylar), sayi)

    def simdi(self):
        return self.k.saat.t

    # ---- motor ----
    def test_motor_ve_direksiyon_notr(self):
        p = self.baslat()
        self.ac()
        for kaynak in ("ws", "pad"):
            for t in (1.0, -1.0):
                self.yurut(1.0, (t, 1.0), kaynak)
                self.assertEqual((p.out_t, p.out_s), (0.0, 0.0))
        self.assertEqual(p.engel, "nöbet açık")
        p.set_lock(True); self.yurut(0.2, (1.0, 0.0)); p.set_lock(False); self.yurut(0.2, (1.0, 0.0))
        self.assertEqual(p.out_t, 0.0)

    def test_kapaninca_once_gaz_birakilir(self):
        p = self.baslat()
        self.ac()
        self.yurut(0.5, (1.0, 0.0))
        self.n.kapat(p, now=self.simdi())
        self.yurut(4.0, (1.0, 0.0))
        self.assertEqual(p.out_t, 0.0)
        self.yurut(0.2, (0.0, 0.0)); self.yurut(0.5, (1.0, 0.0))
        self.assertGreater(p.out_t, 0.0)

    # ---- açılış ----
    def test_kendiliginden_acilmaz_ve_nedenini_soyler(self):
        p = self.baslat()
        self.assertFalse(self.n.acik)
        p.v = 1.0; self.assertEqual(self.n.ac(p), "Önce aracı durdur"); p.v = 0.0
        p.battery.pct = 30; self.assertIn("Pil", self.n.ac(p))
        p.battery.pct = None; self.assertIn("ölçülmüyor", self.n.ac(p)); p.battery.pct = 80
        p.esp.fresh = False; self.assertIn("Hareket sensörü", self.n.ac(p)); p.esp.fresh = True
        p.service = True; self.assertIn("bakım", self.n.ac(p)); p.service = False
        self.assertFalse(self.n.acik)
        self.assertIsNone(self.n.ac(p, self.simdi()))

    def test_kendini_kapatir(self):
        for ad, boz, sus, sn, yazi in (("pil", lambda p: setattr(p.battery, "pct", 29), False, 11, "pil azaldı"),
                                       ("sensör", lambda p: setattr(p.esp, "fresh", False), True, 6, "hareket sensörü sustu"),
                                       ("kapat", lambda p: p.set_power(False), False, .1, "araç kapatıldı"),
                                       ("bakım", lambda p: setattr(p, "service", True), False, .1, "bakım modu açıldı")):
            with self.subTest(ad):
                p = self.baslat()
                self.ac()
                boz(p)
                self.yurut(sn, sus=sus)
                self.assertFalse(self.n.acik)
                self.assertEqual(self.n.ozet()["kapanis"], yazi)
                self.n.bitir(); del self.n

    def test_kisa_pil_dususu_kapatmaz(self):
        p = self.baslat()
        self.ac()
        p.battery.state = "low"; self.yurut(5); p.battery.state = "ok"; self.yurut(8)
        self.assertTrue(self.n.acik)

    # ---- algılama ----
    def test_dokunma_turleri(self):
        for imu, sn, yazi in (({"ax": math.sin(math.radians(8))}, 1.5, "eğildi"), ({"gz": 40.0}, 0.5, "çevrildi"), ({"ay": 0.6}, 0.04, "sarsıldı")):
            with self.subTest(yazi):
                self.baslat()
                self.ac()
                self.yurut(sn, imu=imu)
                self.bekle(1)
                self.assertIn(yazi, self.n.depo.olaylar[0]["neden"])
                self.n.bitir(); del self.n

    def test_teker(self):
        p = self.baslat()
        self.ac()
        p.esp.v = 0.3; self.yurut(0.1)
        self.bekle(1)
        self.assertEqual(self.n.depo.olaylar[0]["neden"], "Araç itildi")

    def test_sakin_dururken_yanlis_uyari_yok(self):
        self.baslat()
        self.ac()
        for i in range(30):                                  # 10 dk; ara sıra adım sarsıntısı, yavaş ısınma kayması
            self.yurut(20, imu={"ax": 0.0006 * i, "gz": 0.05 * i}, hizli=True)
            self.yurut(0.02, imu={"az": 0.2}, hizli=True)
        self.assertEqual(self.n.depo.olaylar, [])
        self.assertTrue(self.n.acik)

    def test_kurulum_suresinde_olay_yok(self):
        self.baslat()
        self.n.ac(self.p, self.simdi())
        self.yurut(3, imu={"gz": 60, "ay": 0.5}); self.yurut(8)
        self.assertEqual(self.n.depo.olaylar, [])

    def test_suren_kurcalama_tek_olay_sonra_yeniden_kurulur(self):
        self.baslat()
        self.ac()
        egik = {"ax": math.sin(math.radians(15))}
        self.yurut(60, imu=egik)                             # eğik bırakıldı: tek olay, yeni duruş öğrenilir
        self.bekle(1)
        self.yurut(1.0, imu={**egik, "gz": 50.0})
        self.bekle(2)

    def test_olay_yolu_ayni_kurcalamayi_iki_kez_saymaz(self):
        self.baslat()
        self.ac()
        self.yurut(0.5, imu={"gz": 40.0})
        OLAYLAR.yayinla("kurcalama", 0.5); self.yurut(0.5)
        self.bekle(1)
        self.yurut(25)
        OLAYLAR.yayinla("carpma", 0.5); self.yurut(0.2)
        self.assertEqual(len(self.n.depo.olaylar), 1)
        OLAYLAR.yayinla("kurcalama", 1.0); self.yurut(0.2)
        self.bekle(2)

    # ---- kamera ve ışık ----
    def test_fotograf_ve_isik(self):
        p = self.baslat()
        self.ac()
        self.assertEqual(self.n.ozet()["isik"], ["arka", "on"])
        self.yurut(0.5, imu={"gz": 40.0})
        self.bekle(1)
        o = self.n.depo.olaylar[0]
        self.assertEqual(o["foto"], ["on-1.jpg", "arka-1.jpg", "on-2.jpg", "arka-2.jpg", "on-3.jpg", "arka-3.jpg"])
        self.assertNotEqual(self.n.depo.foto(o["no"], "on-1.jpg"), b"\xff\xd8eski")
        kare = [(1.0, 1.0, 1.0)] * len(p.show.px)
        yan = {p.show.px[i][0] for i, c in enumerate(self.n.isik(kare, p.show.px)) if any(c)}
        self.assertEqual(yan, {"v", "tail"})
        self.assertEqual(sum(any(c) for c in self.n.isik(kare, p.show.px)), 4)

    def test_isik_kartlara_gercekten_gider(self):
        p = self.baslat()
        p.show.user["power"] = False                         # ışıklar panelden kapalı olsa da kamera ışığı yanar
        self.ac()
        p.update_lights(self.simdi()); self.k.ilerle(0.5)
        for z in "FR":
            self.assertEqual(sum(any(c) for c in self.pikseller(z)), 2, z)
        self.n.kapat(p, now=self.simdi())
        p.update_lights(self.simdi()); self.k.ilerle(0.5)
        self.assertEqual(sum(any(c) for c in self.pikseller("F")), 0)

    def pikseller(self, z):
        b = bytes(self.k.zones[z].shown)
        return [b[i:i + 3] for i in range(0, len(b), 3)]

    def test_isik_yanmiyorsa_fotograf_yok(self):
        self.baslat()
        self.ac()
        self.k.link.z["F"]["online"] = False
        self.assertFalse(nobet.isik_yanar(self.k.link, "F"))
        self.p.lights = type("Bos", (), {})()
        self.yurut(0.5, imu={"gz": 40.0})
        self.bekle(1)
        self.assertEqual((self.n.depo.olaylar[0]["foto"], self.n.depo.olaylar[0]["fotosuz"]), ([], "kamera ışığı yanmıyor"))

    def test_donmus_kamera_eski_kareyi_saklamaz(self):
        self.baslat(foto=1)
        self.n.kam = {"on": Kam(donuk=True)}
        self.ac()
        self.yurut(0.5, imu={"gz": 40.0})
        self.bekle(1)
        self.assertEqual(self.n.depo.olaylar[0]["fotosuz"], "kamera görüntü vermedi")

    def test_kamerasiz_da_bildirir(self):
        self.baslat(kam=False)
        self.ac()
        self.yurut(0.5, imu={"gz": 40.0})
        self.bekle(1)
        self.assertEqual(self.n.depo.olaylar[0]["fotosuz"], "kamera takılı değil")
        self.assertEqual(self.p.notice[0], "Nöbet: araç çevrildi")


class Unutma(unittest.TestCase):
    def test_nobet_surerken_unutma_korumasi_bekler(self):
        import types
        import koruma
        k = object.__new__(koruma.Koruma)
        k.kilitler = {}
        k.p = types.SimpleNamespace(charge=None, service=False, battery=types.SimpleNamespace(a=0.9), nobet=types.SimpleNamespace(acik=True))
        self.assertEqual(k._engel(), "nöbet açık")
        k.p.nobet.acik = False
        self.assertIsNone(k._engel())


class Depo(unittest.TestCase):
    def setUp(self):
        self.kok = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.kok, ignore_errors=True)

    def depo(self, **c):
        return nobet.Depo(self.kok, {**nobet.VARSAYILAN, "bos_birak_mb": 0.001, **c})

    def test_sinirlar(self):
        d = self.depo(olay_en_cok=5)
        for i in range(12):
            d.yaz(None, "x", [("on-1.jpg", b"a" * 1000)])
        self.assertEqual([o["no"] for o in d.olaylar], [8, 9, 10, 11, 12])
        self.assertEqual(sorted(int(x.name) for x in self.kok.iterdir() if x.name.isdigit()), [8, 9, 10, 11, 12])
        d = self.depo(alan_mb=0.0025)
        d.yaz(None, "x", [("on-1.jpg", b"a" * 1000)])
        self.assertEqual(len(d.olaylar), 2)

    def test_yeniden_acilinca_durur_gorulen_hatirlanir(self):
        d = self.depo()
        a, b = d.yaz(1.8e9, "x", [("on-1.jpg", b"q")]), d.yaz(None, "y", [])
        d.goruldu(a); self.assertTrue(disk.bosalt())                         # arkada yazılır
        (self.kok / ".9.yeni").mkdir(); (self.kok / "7").mkdir()              # elektrik kesilmiş: yarım klasör
        d = self.depo()
        self.assertEqual([o["no"] for o in d.olaylar], [a, b]); self.assertEqual(d.yeni(), 1)
        self.assertEqual(d.foto(a, "on-1.jpg"), b"q")
        d.sil(); self.assertEqual(d.olaylar, []); self.assertEqual(self.depo().olaylar, [])

    def test_baska_dosya_okunamaz(self):
        d = self.depo()
        no = d.yaz(None, "x", [("on-1.jpg", b"q")])
        for ad in ("olay.json", "../gorulen", "arka-1.jpg", "on-1.jpg/.."):
            with self.assertRaises(FileNotFoundError):
                d.foto(no, ad)

    def test_yer_yoksa_fotosuz_ama_olay_durur(self):
        d = self.depo(bos_birak_mb=1e9)
        d.yaz(None, "x", [("on-1.jpg", b"q")])
        self.assertEqual((d.olaylar[0]["foto"], d.olaylar[0]["fotosuz"]), ([], "bellekte yer yok"))

    def test_yazilamazsa_soyler(self):
        d = nobet.Depo(self.kok / "dosya" / "alt", nobet.VARSAYILAN)
        (self.kok / "dosya").write_text("klasör değil")
        d.yaz(None, "x", [("on-1.jpg", b"q")])
        self.assertIn("saklanamadı", d.hata); self.assertEqual(len(d.olaylar), 1)

    def test_ayar(self):
        for kotu in ({"foto": 0}, {"pil_yuzde": 5}, {"ara_s": "x"}, {"egim": 3}, {"kamera_hareket": 1}):
            with self.assertRaises(ValueError):
                nobet.ayarla({"nobet": kotu})


class Yetki(unittest.TestCase):
    def test_uclar_yalniz_sahibe(self):
        from yetki import MISAFIR_UC
        self.assertFalse([u for u in MISAFIR_UC if u[1].startswith(("/nobet", "/kamera"))])


if __name__ == "__main__":
    unittest.main()
