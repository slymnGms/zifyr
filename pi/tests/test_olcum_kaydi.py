# -*- coding: utf-8 -*-
"""Ölçüm kaydı: biçim, yarım dosya, kuyruk sınırı, yer açma, GPS yazılmaması, ölçülmeyenin null kalması.
Çalıştır:  python3 -m unittest tests.test_olcum_kaydi"""
import gzip
import json
import math
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import tests.ortak  # noqa: F401  (pi/ yola eklenir, ZIFYR_VERI geçici klasör olur)
import olcum_kaydi as ok

ORNEK = Path(__file__).parent / "veri/olcum-ornek.jsonl.gz"


class Esp:
    fresh = True

    def __init__(self):
        self.d = {"ws": 0.0, "odo": 0.0, "gz": 0.0, "ax": 0.0, "ay": 0.0, "lat": 41.0123456, "lon": 28.9876543, "fix": 1}


def arac():
    return types.SimpleNamespace(v=0.0, speed_src="wheel", out_t=0.0, out_s=0.0, esp=Esp(), power=types.SimpleNamespace(state="on"),
                                 battery=types.SimpleNamespace(v=12.0, a=3.0, _t_prev=0.0))


class Temel(unittest.TestCase):
    def setUp(self):
        g = tempfile.TemporaryDirectory()
        self.addCleanup(g.cleanup)
        self.kl = Path(g.name) / "olcum"
        self.p, self.t = arac(), 50.0
        self.k = self.kur()

    def kur(self, **c):
        return ok.OlcumKaydi({**ok.VARSAYILAN, "bos_birak_mb": 0.001, **c}, self.kl, "zifyr", duvar=lambda: 1798205400.0 + self.t, thread=False)

    def sur(self, sn, v=0.0, gz=0.0, yaz=True, tur=None):
        p = self.p
        for n in range(round(sn * 50)):
            self.t += 0.02
            p.v, p.out_t, p.battery._t_prev = v, 0.2 if v else 0.0, self.t
            p.esp.d["odo"] = round(getattr(self, "_o", 0.0), 1)
            self._o = getattr(self, "_o", 0.0) + abs(v) * 0.02
            p.esp.d["gz"] = gz
            self.k.adim(self.t, p, tur=tur)
            if yaz and n % 50 == 0:
                self.k.y.bosalt(self.t)
        if yaz:
            self.k.y.bosalt(self.t)

    def tek(self):
        d, = ok.dosyalar(self.kl)
        return d


class Kayit(Temel):
    def test_gorulenler_etiket_olarak_yazilir(self):
        ne = [None]
        self.p.on_goz = type("G", (), {"etiket": lambda s: ne[0]})()
        for ne[0] in (None, "", "kisi:yol,top:kenar", "arac:yol"):
            self.sur(2, v=1.0)
        self.k.bitir()
        self.k.y.bosalt(self.t)
        b, s = ok.oku(self.tek())
        self.assertEqual({q[-1] for q in s}, {None, "", "kisi:yol,top:kenar", "arac:yol"})
        self.assertEqual(self.k.y.liste()[0]["gor"], ["arac", "kisi", "top"])

    def test_dururken_dosya_yok_kipirdayinca_once_ile_baslar(self):
        self.sur(5)
        self.assertEqual(ok.dosyalar(self.kl), [])
        self.sur(10, v=1.0)
        self.k.bitir()
        self.k.y.bosalt(self.t)
        b, s = ok.oku(self.tek())
        self.assertEqual((b["surum"], b["hz"], b["arac"], tuple(b["alan"])), (1, 20, "zifyr", ok.ALAN))
        self.assertEqual(self.tek().name, b["kimlik"] + ".jsonl.gz")
        self.assertAlmostEqual(b["basla"], 1798205400.0 + 50 + 3, delta=0.1)
        self.assertEqual(s[0][0], 0.0)
        self.assertAlmostEqual(s[-1][0], 12, delta=0.1)
        self.assertAlmostEqual(len(s) / s[-1][0], 20, delta=0.5)
        self.assertAlmostEqual(s[-1][2], 10, delta=0.15)
        self.assertAlmostEqual(s[-1][11], 10, delta=0.15)

    def test_standart_gzip_ile_de_acilir(self):
        self.sur(3, v=1.0)
        self.k.bitir()
        self.k.y.bosalt(self.t)
        with gzip.open(self.tek(), "rt") as f:
            self.assertEqual(json.loads(f.readline())["surum"], 1)

    def test_gps_yazilmaz(self):
        self.sur(3, v=1.0)
        self.k.bitir()
        self.k.y.bosalt(self.t)
        ham = gzip.decompress(self.tek().read_bytes()).decode()
        self.assertNotIn("41.01", ham)
        self.assertNotIn("28.98", ham)

    def test_daire_kapanir(self):
        self.sur(2)
        self.sur(10, v=1.0, gz=36.0)
        self.k.bitir()
        self.k.y.bosalt(self.t)
        s = ok.oku(self.tek())[1]
        self.assertLess(math.hypot(s[-1][11], s[-1][12]), 0.15)
        self.assertAlmostEqual(max(q[12] for q in s), 2 * 10 / (2 * math.pi), delta=0.1)        # sola: y artı

    def test_olculmeyen_null(self):
        self.p.speed_src = "model"
        for a in ("gz", "ax"):
            self.p.esp.d.pop(a)
        self.p.battery.a = None
        with mock.patch.object(self.p.esp, "d", {"ay": 0.5}):
            for _ in range(200):
                self.t += 0.02
                self.p.v, self.p.battery._t_prev = 1.0, self.t
                self.k.adim(self.t, self.p)
        self.k.bitir()
        self.k.y.bosalt(self.t)
        d = dict(zip(ok.ALAN, ok.oku(self.tek())[1][-1]))
        for a in ("v", "yol", "donme", "ax", "akim", "tur", "x", "y"):
            self.assertIsNone(d[a], a)
        self.assertAlmostEqual(d["ay"], 4.9, places=1)
        self.assertEqual(d["volt"], 12.0)

    def test_jiroskop_kaymasi_dururken_ogrenilir(self):
        z = ok.Iz()
        for i in range(500):
            z.adim(i * 0.02, 0.0, 0.0, 1.0)
        a = z.aci
        for i in range(500, 1000):
            z.adim(i * 0.02, 1.0, None, 1.0)
        self.assertAlmostEqual(z.aci, a, delta=math.radians(1))

    def test_kapanis_uzun_durus_ve_ayar_bitirir(self):
        self.k = self.kur(dur_s=5)
        self.sur(2, v=1.0)
        self.sur(4)
        self.assertTrue(self.k.kimlik)
        self.sur(2)
        self.assertIsNone(self.k.kimlik)
        self.sur(2, v=1.0)
        self.p.power.state = "off"
        self.sur(0.1)
        self.assertIsNone(self.k.kimlik)
        self.p.power.state = "on"
        self.sur(1, v=1.0)
        self.k.sec(False)
        self.sur(2, v=1.0)
        self.k.y.bosalt(self.t)
        l = [ok.oku(p)[0]["kimlik"] for p in ok.dosyalar(self.kl)]
        self.assertEqual([x[:6] for x in l], ["000001", "000002", "000003"])
        self.assertEqual(self.kur().no, 3)                    # yeniden açılınca numara sürer


class Dosya(Temel):
    def test_guc_kesilirse_son_on_saniye_disinda_okunur(self):
        self.sur(35, v=1.0)
        s = ok.oku(self.tek())[1]                             # kapatılmadı
        self.assertGreater(s[-1][0], 24)

    def test_her_yerden_kesilen_dosya_okunur(self):
        self.sur(15, v=1.0)
        self.k.bitir()
        self.k.y.bosalt(self.t)
        ham, y = self.tek().read_bytes(), self.kl / "x"
        tam, once = ok.oku(self.tek())[1], -1
        for n in range(400, len(ham), 97):
            y.write_bytes(ham[:n])
            s = ok.oku(y)[1]
            self.assertEqual(s, tam[:len(s)])
            self.assertGreaterEqual(len(s), once)
            once = len(s)
        bozuk = bytearray(ham)
        bozuk[len(ham) // 2] ^= 0xFF
        y.write_bytes(bozuk)
        ok.oku(y)
        y.write_bytes(b"")
        self.assertRaises(ValueError, ok.oku, y)
        y.write_bytes(gzip.compress(b'{"surum":9,"alan":[]}\n'))
        self.assertRaises(ValueError, ok.oku, y)

    def test_kuyruk_sinirli_surus_beklemez(self):
        self.sur(60, v=1.0, yaz=False)                       # yazıcı hiç çalışmadı
        self.assertLessEqual(len(self.k.y.q), ok.KUYRUK + 2)
        self.assertGreater(self.k.y.kayip, 0)
        self.k.y.bosalt(self.t)
        self.k.y.bosalt(self.t + 11)
        self.assertEqual(len(ok.oku(self.tek())[1]), ok.KUYRUK)

    def test_kota_en_eskiyi_siler_yazilani_silmez(self):
        self.k = self.kur(kota_mb=0.012)
        for _ in range(6):
            self.sur(20, v=1.3)
            self.k.bitir()
        self.sur(12, v=1.0)
        ad = [p.name[:6] for p in ok.dosyalar(self.kl)]
        self.assertNotIn("000001", ad)
        self.assertEqual(ad[-1], "000007")
        self.assertLessEqual(sum(p.stat().st_size for p in ok.dosyalar(self.kl)), 12000)

    def test_yer_yoksa_durur_ve_soyler(self):
        self.k = self.kur(bos_birak_mb=1e12)
        self.sur(3, v=1.0)
        self.assertEqual((self.k.durum()["hata"], self.k.durum()["kaydediyor"]), ("dolu", False))
        self.assertEqual(ok.dosyalar(self.kl), [])

    def test_disk_hatasi_surusu_durdurmaz(self):
        with mock.patch("builtins.open", side_effect=OSError("salt okunur")):
            self.sur(3, v=1.0)
        self.assertEqual(self.k.durum()["hata"], "disk")

    def test_liste_ve_silme(self):
        for _ in range(3):
            self.sur(5, v=2.0)
            self.k.bitir()
        self.sur(12, v=1.0)
        (self.kl / "000000-20200101-000000.jsonl.gz").write_bytes(b"cop")
        l = self.k.y.liste()
        self.assertEqual([x["id"][:6] for x in l], ["000004", "000003", "000002", "000001", "000000"])
        self.assertTrue(l[0]["suruyor"] and l[-1]["bozuk"])
        self.assertEqual(l[1]["hiz"], 2.0)
        self.assertEqual(self.k.y.sil(l[0]["id"]), 0)         # yazılan kayıt silinmez
        self.assertEqual(self.k.y.sil(l[1]["id"]), 1)
        self.assertIsNone(self.k.y.yol("../../etc/passwd"))
        self.assertEqual(self.k.y.sil(), 3)
        self.assertEqual(len(ok.dosyalar(self.kl)), 1)

    def test_is_parcacigi_ile(self):
        k = ok.OlcumKaydi({**ok.VARSAYILAN, "bos_birak_mb": 0.001}, self.kl, "zifyr")
        self.k = k
        self.sur(3, v=1.0, yaz=False)
        k.kapat()
        self.assertGreater(len(ok.oku(self.tek())[1]), 55)

    def test_ayar_denetlenir(self):
        self.assertEqual(ok.ayarla({"olcum_kaydi": {"_not": "x", "kota_mb": 5}})["kota_mb"], 5)
        for k in ({"kota": 5}, {"acik": 1}, {"kota_mb": 0}, {"kota_mb": True}):
            self.assertRaises(ValueError, ok.ayarla, {"olcum_kaydi": k})


class Ornek(unittest.TestCase):
    def test_ornek_dosya(self):
        b, s = ok.oku(ORNEK)
        self.assertEqual(tuple(b["alan"]), ok.ALAN[:-1])      # "gor" sütunundan önceki kayıt da okunur
        self.assertEqual(ok.ozetle(b, s)["gor"], [])
        self.assertGreater(len(s), 350)
        i = {a: n for n, a in enumerate(b["alan"])}
        self.assertEqual({q[i["tur"]] for q in s if q[i["tur"]]}, {1, 2})
        yol = [q[i["yol"]] for q in s]
        self.assertEqual(yol, sorted(yol))


def ornek_yaz():
    """Örnek dosyayı yeniden üretir:  python3 -c "import tests.test_olcum_kaydi as t; t.ornek_yaz()" """
    t = Kayit("test_gps_yazilmaz")
    t.setUp()
    try:
        t.sur(2)
        for tur in (1, 2):
            t.p.out_s = -0.6
            t.p.esp.d.update(ax=0.0, ay=1.5 * math.radians(40) / 9.81)
            t.sur(9, v=1.5, gz=40.0, tur=tur)
        t.k.bitir()
        t.k.y.bosalt(t.t)
        ORNEK.write_bytes(t.tek().read_bytes())
    finally:
        t.doCleanups()


if __name__ == "__main__":
    unittest.main()
