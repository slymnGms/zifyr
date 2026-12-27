# -*- coding: utf-8 -*-
"""Beş teşhis özelliği: yuvarlanma, park sensörü öz sınaması, kayıt sağlığı, güvenlik günlüğü, kurulum denetimi.
Çalıştır:  python3 -m unittest tests.test_arac_sagligi"""
import gzip
import json
import math
import os
import stat
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

import tests.test_zemin as tz
import guvenlik_gunlugu as gg
import kayit_saglik as ks
import kurulum_denet as kd
import park_sina as ps
import arac_sagligi
import yuvarlanma as yv
from tests.ortak import ayar

GUN = 86400
T0 = 1798205400.0


class Gecici(unittest.TestCase):
    def setUp(self):
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)
        self.k = Path(k.name)


# --- 1. Yuvarlanma -----------------------------------------------------------
class Yuvarlanma(tz.Kaygan):
    MU = 0.7

    def setUp(self):
        super().setUp()
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)
        self.gun, self.yon = 0, 0.0
        self.y = yv.Yuvarlanma(k.name, lambda: T0 + self.gun * GUN)
        self.addCleanup(self.y.kayit.kapat)

    def izle(self, sn, t=0.0, s=None):
        self.sur(sn, t, s, her=lambda: self.y.adim(self.saat(), self.p))

    def basla(self, zemin="beton"):
        return self.y.basla(zemin, True, self.p, self.saat())

    def tur(self):
        self.izle(1.2, 0.6)
        self.izle(4.0)

    def olc(self):
        self.assertIsNone(self.basla())
        for _ in range(yv.N):
            self.tur()
        self.assertEqual(self.y.durum, "bitti", self.y.neden)
        return self.y.ozet(self.p, self.saat())["sonuc"]

    def test_mesafe_dogru(self):
        s = self.olc()
        self.assertAlmostEqual(s["yol"], 0.607, delta=0.04)              # modelin çözümü: ivme = 0,6 + 0,35 v
        self.assertTrue(s["guvenilir"])
        self.assertEqual(s["kiyas"]["durum"], "yok")

    def test_yavas_ve_yarida_kesilen_sayilmaz(self):
        self.basla()
        self.izle(0.4, 0.12)
        self.izle(3.0)
        self.assertEqual(self.y.yollar, [])
        self.izle(1.2, 0.6)
        self.izle(0.5)
        self.izle(0.3, 0.3)                                              # araç durmadan gaza basıldı
        self.assertIsNone(self.y._olc)
        self.izle(0.02, 0.0)
        self.assertEqual(self.y.yollar, [])

    def test_stop_keser_ve_gaz_hep_surucude(self):
        self.basla()
        self.izle(5.0)
        self.assertEqual(self.p.out_t, 0.0)                              # araç kendiliğinden hızlanmaz
        self.p.set_lock(True)
        self.izle(0.04)
        self.assertEqual((self.y.durum, self.y.neden), ("gecersiz", "STOP’a basıldı"))
        self.assertIn("Sürüşe hazır", self.basla())

    def test_komut_degismez(self):
        def kos(izle):
            o = []
            for g in (0.6, 0.0):
                self.sur(1.0, g, her=lambda: (izle and self.y.adim(self.saat(), self.p), o.append(round(self.p.out_t, 6))))
            self.sur(4.0, 0.0)
            return o
        a = kos(False)
        self.basla()
        b = kos(True)
        self.assertEqual(len(a), len(b))
        self.assertLess(max(abs(x - y) for x, y in zip(a, b)), 0.02)

    def test_onaysiz_ve_cift_baslamaz(self):
        self.assertIn("onayla", self.y.basla("beton", None, self.p, self.saat()))
        self.assertIn("zemini", self.y.basla("buz", True, self.p, self.saat()))
        self.assertIsNone(self.basla())
        self.assertIn("sürüyor", self.basla())


class YuvarlanmaKiyas(unittest.TestCase):
    @staticmethod
    def s(no, gun, ivme, zemin="beton", guv=True):
        return {"no": no, "saat": T0 + gun * GUN, "ivme": ivme, "zemin": zemin, "guvenilir": guv, "yol": round(1 / (2 * ivme), 2)}

    def test_esikler(self):
        for ivme, durum, fark in ((0.80, "sabit", 0), (0.91, "sabit", 14), (0.96, "artti", 20), (1.12, "cok", 40), (0.6, "azaldi", -25)):
            k = yv.kiyasla(self.s(2, 30, ivme), [self.s(1, 0, 0.8)])
            self.assertEqual((k["durum"], k["fark"], k["gun"]), (durum, fark, 30))

    def test_yakin_baska_zemin_ve_guvenilmez_kullanilmaz(self):
        son = self.s(9, 60, 1.0)
        self.assertEqual(yv.kiyasla(son, [self.s(1, 55, 0.5), self.s(2, 30, 0.5, "hali"), self.s(3, 30, 0.5, guv=False)])["durum"], "yok")
        self.assertEqual(yv.kiyasla(son, [self.s(1, 0, 0.5), self.s(2, 28, 1.0)])["gun"], 32)      # bir ay öncesine en yakın
        self.assertEqual(yv.kiyasla({**son, "saat": None}, [])["durum"], "tarihsiz")

    def test_egim_ve_yon(self):
        d = lambda a: 1 / (2 * a)      # noqa: E731
        s = yv.hesapla([d(0.8 + 0.1), d(0.8 - 0.1)] * 2, [0, math.pi] * 2)      # hafif eğim iki yönün ortalamasında silinir
        self.assertAlmostEqual(s["ivme"], 0.8, 3)
        self.assertTrue(s["guvenilir"])
        self.assertAlmostEqual(s["egim"], 0.6, 1)
        self.assertFalse(yv.hesapla([d(1.2), d(0.4)] * 2, [None] * 4)["guvenilir"])
        s = yv.hesapla([d(0.8)] * 4, [0.0] * 4)
        self.assertEqual((s["tek_yon"], s["guvenilir"]), (True, False))
        self.assertFalse(yv.hesapla([d(0.8), d(0.8), d(1.2), d(0.8)], [None] * 4)["guvenilir"])


# --- 2. Park sensörü ---------------------------------------------------------
class ParkHesap(unittest.TestCase):
    def setUp(self):
        self.bm, self.cfg = ayar()
        self.sonar = self.bm.ParkArray(self.cfg)
        self.g = self.cfg["geometry"]

    def deg(self, yon, fark=(), **ozel):
        sen = [u for u in self.sonar.units.values() if u["g"] == yon]
        o = {u["id"]: [(ps.beklenen(u, self.g) + dict(fark).get(u["id"], 0), "ok")] * 30 for u in sen}
        o.update(ozel)
        return ps.degerlendir(o, sen, self.g)

    def liste(self, *a, **k):
        s, neden = self.deg(*a, **k)
        self.assertIsNone(neden)
        return {x["id"]: x for x in s["liste"]}

    def test_hepsi_iyi_12_sensor(self):
        n = 0
        for yon in ps.YON:
            L = self.liste(yon)
            n += len(L)
            self.assertEqual({x["durum"] for x in L.values()}, {"iyi"}, yon)
        self.assertEqual(n, 12)

    def test_sapan_bulunur_duzeltme_ters_isaretli(self):
        L = self.liste("front", {"F3": 0.045}.items())
        self.assertEqual({k: v["durum"] for k, v in L.items()}, {"F1": "iyi", "F2": "iyi", "F3": "sapiyor", "F4": "iyi"})
        self.assertAlmostEqual(L["F3"]["duzelt"], -0.045)

    def test_arti_iki_santim_siniri_korunur(self):
        self.assertAlmostEqual(self.liste("front", {"F3": -0.035}.items())["F3"]["fark"], -0.035)
        self.assertIsNone(self.liste("front", {"F3": -0.035}.items())["F3"]["duzelt"])      # +3,5 cm gerekirdi: engeli uzak gösterir, önerilmez
        self.assertIsNone(self.liste("front", {"F3": 0.09}.items())["F3"]["duzelt"])
        for fark in [x / 1000 for x in range(-120, 121, 5)]:
            s, _ = self.deg("front", {"F2": fark}.items())
            for x in s["liste"] if s else []:
                self.assertTrue(x["duzelt"] is None or -0.05 <= x["duzelt"] <= 0.02, fark)

    def test_oneri_var_olan_duzeltmenin_yerine_yazilacak_toplamdir(self):
        sen = [u for u in self.sonar.units.values() if u["g"] == "front"]
        o = {u["id"]: [(ps.beklenen(u, self.g) + (0.04 if u["id"] == "F3" else 0), "ok")] * 30 for u in sen}
        al = lambda m: next(x["duzelt"] for x in ps.degerlendir(o, sen, self.g, {"F3": m})[0]["liste"] if x["id"] == "F3")      # noqa: E731
        self.assertAlmostEqual(al(0.02), -0.02)
        self.assertIsNone(al(-0.03))                                     # toplam −7 cm olurdu

    def test_ortak_kayma_tek_sensoru_suclamaz(self):
        s, _ = self.deg("front", {k: 0.05 for k in ("F1", "F2", "F3", "F4")}.items())
        self.assertAlmostEqual(s["ortak"], 0.05)
        self.assertEqual({x["durum"] for x in s["liste"]}, {"iyi"})
        s, neden = self.deg("front", {k: 0.4 for k in ("F1", "F2", "F3", "F4")}.items())
        self.assertIsNone(s)
        self.assertIn("90 cm", neden)

    def test_kirli_ve_bozuk(self):
        r = [(0.6 + 0.04 * (i % 2), "ok") for i in range(30)]
        L = self.liste("front", F1=[(None, "clear")] * 30, F2=[(None, "fault")] * 30, F3=r, F4=[(0.6, "ok"), (None, "clear")] * 15)
        self.assertEqual({k: v["durum"] for k, v in L.items()}, {"F1": "bos", "F2": "yok", "F3": "oynak", "F4": "oynak"})


class ParkArac(tz.Kaygan):
    def setUp(self):
        super().setUp()
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)
        self.p.sonar.sim = True
        self.s = ps.ParkSina(k.name, lambda: T0, {"F3": 0.045, "R1": "fault"})
        self.addCleanup(self.s.kayit.kapat)

    def test_stop_ister_motor_donmez_ve_benzetim_geri_doner(self):
        self.assertIn("STOP", self.s.basla("front", self.p, self.saat()))
        self.p.set_lock(True)
        for yon, kotu in (("front", {"F3": "sapiyor"}), ("rear", {"R1": "yok"}), ("left", {}), ("right", {})):
            self.assertIsNone(self.s.basla(yon, self.p, self.saat()))
            for _ in range(200):
                self.saat.t += 0.02
                self.s.adim(self.saat(), self.p)
                self.assertEqual(self.p.out_t, 0)
            self.assertEqual(self.s.durum, "bitti", self.s.neden)
            self.assertEqual({x["id"]: x["durum"] for x in self.s.sonuc[yon]["liste"] if x["durum"] != "iyi"}, kotu)
            self.assertTrue(self.p.sonar.sim)

    def test_genel_pay_sapma_sayilmaz(self):
        self.p.sonar.duzelt = 0.035
        self.p.set_lock(True)
        self.s.basla("left", self.p, self.saat())
        for _ in range(200):
            self.saat.t += 0.02
            self.s.adim(self.saat(), self.p)
        self.assertAlmostEqual(self.s.sonuc["left"]["ortak"], 0.0, 2)

    def test_kilit_acilirsa_biter(self):
        self.p.set_lock(True)
        self.s.basla("front", self.p, self.saat())
        self.p.set_lock(False)
        self.s.adim(self.saat(), self.p)
        self.assertEqual(self.s.durum, "gecersiz")
        self.assertTrue(self.p.sonar.sim)


# --- 3. Kayıt sağlığı --------------------------------------------------------
class SahteOku:
    def __init__(self):
        self.d, self.f, self.g, self.b = (20000, 32000, False), 0, (False, False), "a"

    def disk(self): return self.d            # noqa: E704
    def fs_hata(self): return self.f         # noqa: E704
    def gerilim(self): return self.g         # noqa: E704
    def boot(self): return self.b            # noqa: E704


class Kayit(Gecici):
    def setUp(self):
        super().setUp()
        self.o, self.h, self.t = SahteOku(), {}, T0
        self.s = self.yeni()

    def yeni(self):
        s = ks.KayitSaglik(self.k, lambda: self.h, lambda: self.t, self.o)
        self.addCleanup(s.kayit.kapat)
        return s

    def test_iyi_az_dolu(self):
        self.assertFalse(self.s.ozet()["hazir"])
        for mb, beklenen in ((20000, ("iyi", [])), (1400, ("izle", ["az"])), (400, ("izle", ["dolu"]))):
            self.o.d = (mb, 32000, False)
            self.s.tara()
            self.assertEqual(self.s.duzey(), beklenen)

    def test_yazma_hatasi_bir_kez_sayilir_uyari_bir_kez(self):
        self.h = {"Bakım kaydı": True}
        for _ in range(5):
            self.s.tara()
        self.assertEqual((self.s.d["yazma"], self.s.duzey()[0]), (1, "yedek"))
        p = types.SimpleNamespace(v=1.0, notice=None)
        self.s.adim(1, p)
        self.assertIsNone(p.notice)                                      # giderken haber vermez
        p.v = 0
        self.s.adim(2, p)
        self.assertIn("yedek al", p.notice[0])
        p.notice = None
        self.s.adim(3, p)
        self.assertIsNone(p.notice)
        self.h = {}
        self.s.tara()
        self.assertEqual(self.s.duzey(), ("izle", ["yazma"]))
        self.s.yedeklendi()
        self.assertEqual((self.s.duzey()[0], self.s.ozet()["yedekGun"]), ("iyi", 0))

    def test_dosya_sistemi_hatasi_ve_salt_okunur(self):
        self.o.f = 7                                                     # karttaki eski hata bugünün sayılmaz
        self.s.tara()
        self.assertEqual(self.s.duzey()[0], "iyi")
        self.o.f = 8
        self.s.tara()
        self.assertEqual((self.s.duzey(), self.s.ozet()["fs"]), (("yedek", ["fs"]), 1))
        self.o.d = (9000, 32000, True)
        self.s.tara()
        self.assertIn("salt", self.s.duzey()[1])

    def test_gerilim_acilislar_arasi(self):
        for g, b, n in (((False, True), "a", 1), ((False, True), "a", 1), ((True, True), "a", 2), ((True, True), "a", 2), ((False, True), "b", 3), ((False, False), "c", 3)):
            self.o.g, self.o.b = g, b
            self.s.tara()
            self.assertEqual(self.s.d["gerilim"], n, (g, b))
        self.assertEqual(self.s.duzey(), ("izle", ["gerilim"]))
        self.s.kayit.kapat()
        self.assertEqual(self.yeni().d["gerilim"], 3)

    def test_okuyucu(self):
        kok = self.k / "kok"
        for y, m in (("sys/fs/ext4/mmcblk0p2/errors_count", "2\n"), ("sys/class/hwmon/hwmon1/in0_lcrit_alarm", "1\n"), ("proc/sys/kernel/random/boot_id", "abc\n")):
            (kok / y).parent.mkdir(parents=True, exist_ok=True)
            (kok / y).write_text(m)
        o = ks.Okuyucu(self.k / "yok" / "daha", kok, lambda *k: None)
        self.assertEqual((o.fs_hata(), o.gerilim(), o.boot()), (2, (True, True), "abc"))
        self.assertGreater(o.disk()[1], 0)
        self.assertEqual(ks.Okuyucu(self.k, kok, lambda *k: "throttled=0x50000\n").gerilim(), (False, True))
        bos = ks.Okuyucu(self.k, self.k / "bos", lambda *k: None)
        self.assertEqual((bos.fs_hata(), bos.gerilim(), bos.boot()), (None, None, None))


# --- 4. Güvenlik günlüğü -----------------------------------------------------
class Gunluk(Gecici):
    def setUp(self):
        super().setUp()
        self.t = T0
        self.g = gg.Gunluk(self.k, lambda: self.t)
        self.addCleanup(self.g.kayit.kapat)
        self.sahip = types.SimpleNamespace(rol="sahip", ad="iPhone")
        self.misafir = types.SimpleNamespace(rol="misafir", ad="")

    def ne(self):
        return [(x["ne"], x["kim"], x["n"]) for x in self.g.olaylar]

    def test_http_olaylari(self):
        for a in (("/api/esles", "POST", None, "10.0.0.5", 200, None, "iPhone"), ("/api/esles", "POST", None, "10.0.0.9", 403, "yanlis", "Android telefon"),
                  ("/api/esles", "POST", None, "10.0.0.9", 403, "yanlis", "Android telefon"), ("/api/bakim/ayar/uygula", "POST", self.sahip, "x", 200),
                  ("/api/bakim/ayar/uygula", "POST", self.sahip, "x", 400), ("/api/cocuk/bitir", "POST", self.misafir, "x", 403, "pin"),
                  ("/api/bakim", "GET", self.sahip, "x", 200), ("/api/davet/iptal", "POST", self.sahip, "x", 200)):
            self.g.istek(*a)
        self.assertEqual(self.ne(), [("eslesti", "iPhone", 1), ("yanlis_kod", "Android telefon", 2), ("ayar", "iPhone", 1), ("yanlis_pin", "Misafir", 1)])
        self.g.istek("/api/esles", "POST", None, "10.0.0.9", 409, "kapali", "Android telefon")      # son hakkı da yakan deneme
        self.g.istek("/api/cocuk/bitir", "POST", self.misafir, "x", 429, "cok")
        self.g.istek("/api/davet/kullan", "POST", None, "x", 429, "cok", "Mac")
        self.g.istek("/api/ortak/x", "POST", self.sahip, "x", 429, "cok")
        self.assertEqual([x["n"] for x in self.g.olaylar], [1, 3, 1, 2, 1])
        self.assertEqual(self.g.olaylar[1]["adres"], "10.0.0.9")
        self.assertIsNone(self.g.olaylar[2]["adres"])

    def pilot(self, **k):
        y = types.SimpleNamespace(son_dur=None, son_basla=None, saat=lambda: self.now, surucu=None)
        return types.SimpleNamespace(**{"locked": False, "yetki": y, "source": None, "v": 0.0, **k})

    def test_stop_kimden(self):
        p, self.now = self.pilot(), 10.0
        self.g.adim(10.0, p)
        p.locked, p.yetki.son_dur = True, (self.sahip, 9.99)
        self.g.adim(10.02, p)
        p.locked, self.now = False, 100.0                                # düğmeyle açıldı: eski kayda yazılmaz
        self.g.adim(100.0, p)
        p.locked, p.yetki.son_dur, self.now = True, (None, 200.0), 200.0
        self.g.adim(200.0, p)
        self.assertEqual(self.ne(), [("stop", "iPhone", 1), ("start", gg.KOL, 1), ("stop", gg.KIMSIZ, 1)])

    def test_surus_tek_satir(self):
        p, self.now = self.pilot(v=1.0), 0.0
        p.yetki.surucu = types.SimpleNamespace(oturum=self.misafir)
        for t in range(0, 100):
            p.v = 1.0 if t % 40 < 20 else 0.0
            self.g.adim(float(t), p)
        self.assertEqual(self.ne(), [])
        p.v = 0
        self.g.adim(200.0, p)
        self.assertEqual(self.ne(), [("surdu", "Misafir", 1)])
        self.assertEqual((self.g.olaylar[0]["sn"], self.g.olaylar[0]["saat"]), (99, T0 - 200))      # satırda başlangıç saati yazar

    def test_yagmur_onemliyi_silemez_ve_eski_silinir(self):
        self.g.ekle("eslesti", "iPhone")
        for i in range(gg.EN_COK + 50):
            self.g.now += 100
            self.g.ekle("yanlis_kod", "Telefon", f"10.0.0.{i}")
        self.assertEqual((len(self.g.olaylar), self.g.olaylar[0]["ne"]), (gg.EN_COK, "eslesti"))
        self.t += 31 * GUN
        self.assertEqual(self.g.ozet()["olaylar"], [])

    def test_tarihsiz_kalir_ve_silme_iz_birakir(self):
        self.t = None
        self.g.ekle("eslesti", "iPhone")
        self.assertIsNone(self.g.ozet()["olaylar"][0]["saat"])
        self.g.sil("iPhone")
        self.assertEqual(self.ne(), [("silindi", "iPhone", 1)])


# --- 5. Kurulum denetimi -----------------------------------------------------
PAROLA = "Cok-Gizli-Ev-Agi-77"


class Kurulum(Gecici):
    def yaz(self, y, m):
        f = self.k / y
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(m) if isinstance(m, bytes) else f.write_text(m)
        return f

    def denet(self, psk=PAROLA, tur="wpa-psk", https=True, ssh=True, **k):
        self.komut = []

        def cal(*a):
            self.komut.append(a)
            if a[0] == "nmcli":
                return "u-1:802-11-wireless\nu-2:loopback\n" if "--active" in a else None if psk is None else f"{tur}\n{psk}\n"
            return "enabled\n" if ssh else None
        L = kd.Denetim(https, kok=self.k, calistir=cal, simdi=lambda: T0, **k).calis()
        self.metin = json.dumps(L, ensure_ascii=False)
        return {x["id"]: x for x in L}

    def test_wifi(self):
        for psk, tur, d in ((PAROLA, "wpa-psk", "iyi"), ("12345678", "wpa-psk", "kotu"), ("kisa", "sae", "iyi"), ("", "none", "kotu"), ("", "wpa-psk", "bilinmiyor"), (None, "", "bilinmiyor"), ("a" * 8 + "b" * 8, "wpa-psk", "kotu")):
            self.assertEqual(self.denet(psk, tur)["wifi"]["duzey"], d, (psk, tur))
            if psk:
                self.assertNotIn(psk, self.metin)

    def test_https_ve_tek_cozum(self):
        self.assertEqual(self.denet(https=False)["https"]["duzey"], "kotu")
        for x in self.denet(https=False, psk="12345678").values():
            if x["duzey"] == "kotu":
                self.assertIsInstance(x["cozum"], str)

    def test_ssh(self):
        self.assertEqual(self.denet()["ssh"]["duzey"], "iyi")            # kurulu değil
        ana = "Include /etc/ssh/sshd_config.d/*.conf\nKbdInteractiveAuthentication no\n#PasswordAuthentication no\n"
        self.yaz("etc/ssh/sshd_config", ana)
        self.assertEqual(self.denet()["ssh"]["duzey"], "kotu")
        self.yaz("etc/ssh/sshd_config.d/50-cloud-init.conf", "PasswordAuthentication yes\n")
        self.assertEqual(self.denet()["ssh"]["duzey"], "kotu")
        self.yaz("etc/ssh/sshd_config.d/00-zifyr.conf", "PasswordAuthentication no\n")      # önerilen çözüm: ilk yazılan kazanır
        self.assertEqual(self.denet()["ssh"]["duzey"], "iyi")
        self.yaz("etc/ssh/sshd_config", "KbdInteractiveAuthentication no\nMatch User x\nPasswordAuthentication no\n")
        self.assertEqual(self.denet()["ssh"]["duzey"], "kotu")
        self.assertEqual(self.denet(ssh=False)["ssh"]["duzey"], "iyi")
        with mock.patch.object(kd, "_oku", lambda y: None):
            self.assertEqual(self.denet()["ssh"]["duzey"], "bilinmiyor")

    def test_sistem(self):
        self.assertEqual(self.denet()["sistem"]["duzey"], "bilinmiyor")

        def blok(gun, komut):
            z = time.strftime("%Y-%m-%d  %H:%M:%S", time.localtime(T0 - gun * GUN))
            return f"\nStart-Date: {z}\nCommandline: {komut}\nUpgrade: x\nEnd-Date: {z}\n"
        self.yaz("var/log/apt/history.log.1.gz", gzip.compress(blok(90, "apt full-upgrade").encode()))
        self.yaz("var/log/apt/history.log", blok(3, "apt-get install ffmpeg"))
        s = self.denet()["sistem"]
        self.assertEqual((s["duzey"], "90 gündür" in s["bulgu"]), ("kotu", True))
        self.yaz("var/log/apt/history.log", blok(3, "/usr/bin/unattended-upgrade"))
        self.assertEqual(self.denet()["sistem"]["duzey"], "iyi")

    def test_kart_ve_dosya(self):
        f = self.yaz("yetki.json", "{}")
        os.chmod(f, 0o644)
        k = [{"ad": "Ön kart", "surum": "0.2.9"}, {"ad": "Ana kart", "surum": "0.3.0"}]
        s = self.denet(gizli=[f, None, self.k / "yok"], kartlar=lambda: k, kart_en_az="0.3.0")
        self.assertEqual((s["kart"]["duzey"], s["dosya"]["duzey"]), ("kotu", "kotu"))
        self.assertIn("Ön kart", s["kart"]["bulgu"])
        self.assertEqual(stat.S_IMODE(f.stat().st_mode), 0o644)          # yalnız okur, izni kendisi düzeltmez

    def test_yalniz_okur(self):
        self.yaz("etc/ssh/sshd_config", "PasswordAuthentication yes\n")
        once = {str(f): (f.stat().st_mtime_ns, f.read_bytes()) for f in self.k.rglob("*") if f.is_file()}
        self.denet(https=False)
        self.assertEqual(once, {str(f): (f.stat().st_mtime_ns, f.read_bytes()) for f in self.k.rglob("*") if f.is_file()})
        for a in self.komut:
            self.assertTrue(a[0] == "nmcli" and "show" in a or a[:2] in (("systemctl", "is-enabled"), ("systemctl", "is-active")), a)
        L = kd.Denetim(True, pi=False, calistir=lambda *a: self.fail("benzetimde komut çalıştı")).calis()
        self.assertEqual({x["id"]: x["duzey"] for x in L}["wifi"], "bilinmiyor")

    def test_hata_metni_sizmaz(self):
        with mock.patch.object(kd, "parola_guclu", side_effect=ValueError(PAROLA)):
            self.assertEqual(self.denet()["wifi"]["duzey"], "bilinmiyor")
        self.assertNotIn(PAROLA, self.metin)


# --- Bağlantı: sunucu, yetki, sızıntı ----------------------------------------
class Dongu(unittest.TestCase):
    def test_hata_surusu_durdurmaz(self):
        m = types.SimpleNamespace(adim=mock.Mock(side_effect=RuntimeError("deneme")))
        t = arac_sagligi.Teshis(m, None, m, m, None)
        with self.assertLogs("zifyr", "ERROR") as g:
            for i in range(50):
                t.adim(i, None)
        self.assertEqual(len(g.records), 3)


import tests.test_olcumler as to  # noqa: E402


@unittest.skipUnless(to.aiohttp, "aiohttp yok")
class Web(unittest.IsolatedAsyncioTestCase):
    asyncTearDown, iste, giris = to.Web.asyncTearDown, to.Web.iste, to.Web.giris

    async def asyncSetUp(self):
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)

        def ayar_(**a):
            bm, cfg = ayar(**a)
            cfg["kumanda"]["dizin"] = k.name                             # PIN kaydı depoya düşmesin
            return bm, cfg
        with mock.patch.object(to, "ayar", ayar_):
            await to.Web.asyncSetUp(self)

    async def test_yalniz_sahip(self):
        for y, u in [("GET", "/api/teshis")] + [("POST", "/api/teshis/" + x) for x in ("yuvarlanma", "park", "yedek", "gunluk-sil", "denetle")]:
            self.assertEqual((await self.iste(y, u, {} if y == "POST" else None))[0], 401, u)
            m = types.SimpleNamespace(rol="misafir", kamera=True)
            with mock.patch.object(self.app["kapi"].y, "gecerli", lambda o: True):
                self.assertFalse(self.app["kapi"].y.uc_izinli(m, y, u))
        await self.giris()
        self.assertEqual((await self.iste("GET", "/teshis"))[0], 200)
        self.assertEqual((await self.iste("POST", "/api/teshis/denetle", {}, Origin="http://baska"))[0], 403)

    async def test_gunluk_gercek_isteklerden_ve_kod_gecmez(self):
        y = self.app["kapi"].y
        y.kod_ac("482913")
        self.assertEqual((await self.iste("POST", "/api/esles", {"kod": "771155"}))[0], 403)
        self.assertEqual((await self.iste("POST", "/api/esles", {"kod": "482913"}))[0], 200)
        r = await self.iste("POST", "/api/cocuk/pin", {"pin": "7394"})
        self.assertEqual(r[0], 200, r)
        await self.iste("POST", "/api/dur", {})
        await to.asyncio.sleep(0.15)
        d = (await self.iste("GET", "/api/teshis"))[1]
        ne = [x["ne"] for x in d["gunluk"]["olaylar"]]
        self.assertEqual(sorted(ne), sorted(["yanlis_kod", "eslesti", "pin", "stop"]))
        ham = json.dumps(d) + "".join(f.read_text() for f in self.app["teshis"].gunluk.kayit.yuva if f.exists())
        cerez = [c.value for c in self.s.cookie_jar]
        for gizli in ("482913", "771155", "7394", *cerez):
            self.assertNotIn(gizli, ham)
        self.assertTrue(cerez)

    async def test_uclar(self):
        await self.giris()
        d = (await self.iste("POST", "/api/teshis/denetle", {}))[1]
        self.assertEqual({x["id"] for x in d["kurulum"]["liste"]} >= {"wifi", "https", "ssh", "sistem"}, True)
        k, d = await self.iste("POST", "/api/teshis/park", {"yon": "front"})
        self.assertEqual(k, 409)
        await self.iste("POST", "/api/dur", {})
        k, d = await self.iste("POST", "/api/teshis/park", {"yon": "front"})
        self.assertEqual((k, d.get("park", {}).get("durum")), (200, "olcuyor"), d)
        for g in ({"yon": 5}, {"yon": ["front"]}, {}):
            self.assertEqual((await self.iste("POST", "/api/teshis/park", g))[0], 409)
        for g in ({"is": "basla", "zemin": ["x"], "onay": True}, {"is": 7}, {}):
            self.assertEqual((await self.iste("POST", "/api/teshis/yuvarlanma", g))[0], 409)
        d = (await self.iste("POST", "/api/teshis/gunluk-sil", {}))[1]
        self.assertEqual([x["ne"] for x in d["gunluk"]["olaylar"]], ["silindi"])


if __name__ == "__main__":
    unittest.main()
