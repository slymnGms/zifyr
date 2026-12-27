# -*- coding: utf-8 -*-
"""GPS + jiroskop + teker birleştirme, belirsizlik, başlangıca yön, sürüş sınırı, geçmiş ve /konum uçları: gürültülü sahte veriyle.
Çalıştır:  python3 -m unittest tests.test_konum"""
import asyncio
import copy
import json
import math
import os
import stat
import tempfile
import unittest
from pathlib import Path

from tests.ortak import ayar, zifyr

bm = zifyr()
import konum                                             # noqa: E402
import olaylar                                           # noqa: E402
import surucu_yardim                                     # noqa: E402
from konum_sim import SahteArac                          # noqa: E402

A = konum.VARSAYILAN


class Gezi:
    """Bilinen yol üzerinde sahte araç; teker %2 yanlış okur, jiroskop kayar."""

    def __init__(self, tohum, **kw):
        self.s, self.k = SahteArac(0.329, tohum, **kw), konum.Kestirim(A["gps"])
        self.kayit = []                                  # (gerçek hata, yarıçap, durum, ham GPS hatası)
        self.ham, self.x0, self.n = None, None, 0

    def git(self, sn, v=1.5, delta=0.0, bz=0.4):
        for i in range(round(sn / 0.02)):
            d = delta(self.s.t) if callable(delta) else delta
            dpsi = 0.0
            for _ in range(2):
                q = self.s.imu(v, d)
                dpsi += math.radians(q["gz"] - bz + 0.1) * 0.01      # sıfırlamadan 0,1 °/sn artık kalmış
            self.k.tahmin(0.02, v * 1.02, dpsi)
            g = self.s.gps()
            if g and g.get("lat"):
                if self.k.duz is None:
                    self.z = konum.Duzlem(self.s.lat, self.s.lon)
                self.k.gps(self.s.t, g["lat"], g["lon"], g["sats"], g["hdop"], g["gspd"], g["course"], v)
                hx, hy = self.z.m(g["lat"], g["lon"])
                self.ham = math.hypot(hx - self.s.x, hy - self.s.y)
            self.k.sessiz(self.s.t)
            if self.k.duz and i % 10 == 0:
                x, y = self.z.m(*self.k.duz.derece(self.k.x, self.k.y))
                self.kayit.append((math.hypot(x - self.s.x, y - self.s.y), self.k.yaricap, self.k.durum, self.ham))


sekiz = lambda t: math.radians(6 * math.sin(t / 4))      # noqa: E731


class Birlestirme(unittest.TestCase):
    def test_yaricap_durust(self):
        """Çizilen daire gerçek konumu en az %95 oranında içermeli."""
        ic = top = 0
        for tohum in range(12):
            g = Gezi(tohum)
            g.git(90, 1.5, sekiz)
            ic += sum(h <= r for h, r, *_ in g.kayit)
            top += len(g.kayit)
        self.assertGreater(ic / top, 0.95)

    def test_iz_ham_gpsten_duzgun(self):
        """Mutlak hata GPS'inkine yakın kalır (ortak kayma düzelmez); adımdan adıma titreme çok azalır."""
        for tohum in range(4):
            g = Gezi(tohum)
            g.git(20, 1.5, sekiz)
            fark = lambda j: sum(abs(b[j] - a[j]) for a, b in zip(g.kayit[25:], g.kayit[26:]))      # noqa: E731
            self.assertLess(fark(0), 0.35 * fark(3))

    def test_dururken_gezinmez(self):
        g = Gezi(2)
        g.git(20, 1.5, sekiz)
        g.git(5, 0)
        x, y = g.k.x, g.k.y
        en = 0
        for _ in range(12):
            g.git(10, 0)
            en = max(en, math.hypot(g.k.x - x, g.k.y - y))
        self.assertLess(en, 2.5)

    def test_uydu_kaybi_daire_buyur_sonra_kayip(self):
        g = Gezi(3)
        self.assertEqual(g.k.durum, "yok")
        g.git(20, 1.5, sekiz)
        self.assertEqual(g.k.durum, "iyi")
        r0 = g.k.yaricap
        g.s.gps_var = False
        g.git(5, 1.5, sekiz)
        self.assertEqual(g.k.durum, "zayif")             # nokta artık kesin sayılmaz
        self.assertGreater(g.k.yaricap, r0)
        self.assertLessEqual(g.kayit[-1][0], g.k.yaricap)
        g.git(400, 1.5, sekiz)
        self.assertEqual(g.k.durum, "kayip")
        g.s.gps_var = True
        g.git(15, 1.5, sekiz)
        self.assertEqual(g.k.durum, "iyi")

    def test_az_uydu_zayif(self):
        g = Gezi(4)
        g.s.uydu, g.s.hdop = 4, 5.0
        g.git(20)
        self.assertNotEqual(g.k.durum, "iyi")

    def test_uydu_bozulunca_daire_sicramaz(self):
        g = Gezi(7)
        g.git(20, 1.5, sekiz)
        g.s.uydu, g.s.hdop, r0 = 4, 6.0, g.k.yaricap
        g.git(1, 1.5, sekiz)
        self.assertEqual(g.k.durum, "zayif")
        self.assertLess(g.k.yaricap, 1.6 * r0)           # araç yerini birkaç saniye kendi ölçer
        g.git(60, 1.5, sekiz)
        self.assertGreater(g.k.yaricap, 2 * r0)
        self.assertGreater(sum(h <= r for h, r, *_ in g.kayit) / len(g.kayit), 0.95)

    def test_sicrama_reddedilir_kalici_kayma_kabul_edilir(self):
        g = Gezi(5)
        g.git(20)
        x = g.k.x
        lat, lon = g.k.duz.derece(g.k.x + 60, g.k.y)
        self.assertFalse(g.k.gps(g.s.t, lat, lon, 9, 1.0, 1.5, 90, 1.5))
        self.assertAlmostEqual(g.k.x, x, delta=0.01)
        for _ in range(12):
            g.k.gps(g.s.t, lat, lon, 9, 1.0, None, None, 1.5)
        self.assertLess(math.hypot(g.k.x - x - 60, 0), 12)

    def test_geri_giderken_yon_ters_donmez(self):
        g = Gezi(6)
        g.git(15, 1.5)
        once = g.k.psi
        g.git(10, -1.5)
        self.assertLess(abs(konum._aci(g.k.psi - once)), math.radians(15))


class Basla(unittest.TestCase):
    def kestirim(self, x, y, psi=0.0):
        k = konum.Kestirim(A["gps"])
        k.duz, k.zayif, k.yon = konum.Duzlem(41, 29), False, True
        k.x, k.y, k.psi = x, y, psi
        return k

    def test_ok_burna_gore(self):
        ev = (0.0, 0.0, 2.0)
        e = konum.eve_yon(self.kestirim(-30, 0), ev)     # başlangıç doğuda, burun doğuda
        self.assertEqual((e["m"], e["ok"], e["pusula"]), (30, 0, "doğu"))
        self.assertEqual(konum.eve_yon(self.kestirim(-30, 0, math.pi / 2), ev)["ok"], 90)      # burun kuzeyde: sağında
        self.assertEqual(konum.eve_yon(self.kestirim(0, 30), ev)["pusula"], "güney")

    def test_belirsizlikten_yakinken_yon_soylenmez(self):
        e = konum.eve_yon(self.kestirim(-2, 0), (0.0, 0.0, 2.0))
        self.assertTrue(e["yakin"])
        self.assertIsNone(e["ok"])
        self.assertIsNone(e["pusula"])

    def test_yon_bilinmiyorsa_yalniz_pusula(self):
        k = self.kestirim(-30, 0)
        k.yon = False
        e = konum.eve_yon(k, (0.0, 0.0, 2.0))
        self.assertIsNone(e["ok"])
        self.assertEqual(e["pusula"], "doğu")


class Sinir(unittest.TestCase):
    def kur(self, acik=True):
        self.o = []
        a = {**copy.deepcopy(A["sinir"]), "acik": acik}
        return konum.Sinir(a, lambda ad, s, evre="an", **k: self.o.append((ad, evre)))

    def adim(self, s, sn, d, durum="iyi"):
        for _ in range(round(sn / 0.02)):
            s.adim(0.02, d, durum)

    def test_once_uyarir_sonra_yavaslatir_geri_gelince_birakir(self):
        s = self.kur()
        self.adim(s, 2, 10)
        self.adim(s, 2, 42)
        self.assertEqual((self.o, s.k), ([("sinir_uyari", "an")], 0.0))
        self.adim(s, 1.5, 52)
        self.assertEqual(self.o[-1], ("sinir_asildi", "basladi"))
        self.assertLess(s.k, 1.0)                        # yumuşak iniş
        self.adim(s, 2, 52)
        self.assertEqual(s.gaz(0.55, 0.15, True), 0.15)
        self.assertEqual(s.gaz(-0.45, 0.15, False), -0.15)
        self.assertEqual(s.gaz(-0.9, 0.15, True), -0.9)  # fren kısılmaz
        self.assertEqual(s.gaz(0.1, 0.15, True), 0.1)    # durdurmaz: geri dönebilir
        self.adim(s, 3, 48.5)
        self.assertEqual(s.hal, "disari")                # histerezis
        self.adim(s, 4, 45)
        self.assertEqual(s.gaz(0.55, 0.15, True), 0.55)

    def test_gps_titremesi_yavaslatmaz(self):
        s = self.kur()
        self.adim(s, 2, 45)
        for _ in range(50):
            self.adim(s, 0.2, 52)
            self.adim(s, 0.2, 48)
        self.assertEqual(s.k, 0.0)

    def test_zayif_konumda_karar_yok(self):
        s = self.kur()
        self.adim(s, 5, 200, "zayif")
        self.assertEqual((s.hal, s.k, self.o), ("bilinmiyor", 0.0, []))

    def test_varsayilan_kapali(self):
        self.assertFalse(A["sinir"]["acik"])
        s = self.kur(False)
        self.adim(s, 5, 500)
        self.assertEqual(s.gaz(1.0, 0.15, True), 1.0)


class Gecmis(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.g = konum.Gecmis({**A["gecmis"], "klasor": self.d.name + "/s", "tut": 3})

    def surus(self, v=2.0, sn=20):
        k = Basla().kestirim(0, 0)
        t = 0.0
        for i in range(round(sn / 0.02)):
            t += 0.02
            k.x += v * 0.02
            self.g.adim(t, v, k, 0.4)
        for _ in range(6200):
            t += 0.02
            r = self.g.adim(t, 0.0, k, 0.0)
            if r:
                return r

    def test_kaydet_listele_sil(self):
        s = self.surus()
        self.assertAlmostEqual(s["yol"], 40, delta=1)
        self.assertEqual((s["sure"], s["hiz"]), (20, 2.0))
        self.assertAlmostEqual(len(s["iz"]), 40, delta=3)
        for _ in range(5):
            self.g.yaz(s)
        ls = self.g.liste()
        self.assertEqual(len(ls), 3)                     # en yeni 3
        self.assertNotIn("iz", ls[0])
        p = next(Path(self.d.name, "s").glob("*.json"))
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o600)
        self.g.sil(ls[0]["kimlik"])
        self.assertEqual(len(self.g.liste()), 2)

    def test_kisa_kipirdama_kaydedilmez(self):
        self.assertIsNone(self.surus(1.0, 5))

    def test_yol_disina_cikilamaz_bozuk_dosya_atlanir(self):
        for kotu in ("../../etc/passwd", "", "20261223-120000/../x", None):
            with self.assertRaises(KeyError):
                self.g.oku(kotu)
        self.g.yaz(self.surus())
        (Path(self.d.name) / "s" / "20260101-000000.json").write_text("{yarım")
        self.assertEqual(len(self.g.liste()), 1)


class Nmea(unittest.TestCase):
    def test_her_gecerli_rmc_bir_kez_sayilir(self):
        from tests.test_nav_kart import satir
        d = {}
        for _ in range(3):
            bm.nmea_update(d, satir("GNRMC,120000.00,A,4100.5400,N,02858.8000,E,0.0,90.5,221226,,,A"))
        self.assertEqual(d["gn"], 3)                     # araç dururken aynı konum da yeni ölçümdür

    def test_kablo_koparsa_eski_konum_yeni_sanilmaz(self):
        _, cfg = ayar()
        y = surucu_yardim.Yardim(cfg, olaylar=olaylar.OlayYolu())
        d = {"fix": 1, "lat": 41.0, "lon": 29.0, "sats": 9, "hdop": 1.0, "gspd": 0, "gn": 1}
        for i in range(500):
            y._gps_isle(i * 0.02, d, d["gn"])
            y.k.sessiz(i * 0.02)
        self.assertEqual(y.k.gps_t, 0.0)
        self.assertNotEqual(y.k.durum, "iyi")


try:
    import aiohttp                                       # noqa: F401
    from aiohttp.test_utils import TestClient, TestServer
except ImportError:
    aiohttp = None


@unittest.skipUnless(aiohttp, "aiohttp yok")
class Web(unittest.TestCase):
    def calistir(self, fn, harita=None):
        async def is_():
            from types import SimpleNamespace as N
            with tempfile.TemporaryDirectory() as d:
                _, cfg = ayar()
                cfg["konum"] = {"gecmis": {"klasor": d + "/s"}, "harita": d + "/alan.geojson"}
                if harita is not None:
                    Path(d, "alan.geojson").write_text(harita)
                cfg["leds"]["transport"] = "can"
                app = bm.build_app(N(sim=True, no_camera=True, no_gamepad=True, no_sound=True, size="640x480", fps=24, flip=False, debug_gamepad=False, yetkisiz=True), cfg)
                async with TestClient(TestServer(app)) as c:
                    await fn(c, app["pilot"])
        asyncio.run(is_())

    def test_uclar(self):
        async def fn(c, p):
            r = await c.get("/konum")
            self.assertEqual(r.status, 200)
            self.assertIn("default-src 'self'", r.headers["Content-Security-Policy"])
            await asyncio.sleep(1)
            d = await (await c.get("/konum/durum")).json()
            self.assertEqual(d["konum"]["durum"], "iyi")
            self.assertTrue(d["hareket"]["ok"])
            self.assertEqual((await c.post("/konum/komut", data='{"ne":"baslangic"}', headers={"Origin": str(c.make_url("/")).rstrip("/")})).status, 415)      # başka siteden form
            self.assertEqual((await c.post("/konum/komut", json={"ne": "baslangic"}, headers={"Origin": str(c.make_url("/")).rstrip("/")})).status, 200)
            for kotu in ({"ne": "sinir", "acik": True, "yaricap": 9999}, {"ne": "duz_gitme", "acik": "evet"}, {"ne": "kesik"}):
                self.assertEqual((await c.post("/konum/komut", json=kotu, headers={"Origin": str(c.make_url("/")).rstrip("/")})).status, 409)
            self.assertEqual((await c.post("/konum/komut", json=[1], headers={"Origin": str(c.make_url("/")).rstrip("/")})).status, 400)
            self.assertEqual((await c.post("/konum/komut", json={"ne": "sinir", "acik": True, "yaricap": 25}, headers={"Origin": str(c.make_url("/")).rstrip("/")})).status, 200)
            self.assertTrue(p.yardim.sinir.acik)
            self.assertEqual(await (await c.get("/konum/surusler")).json(), [])
            self.assertEqual((await c.get("/konum/surusler/20260101-000000")).status, 404)
            self.assertEqual((await (await c.get("/konum/harita")).json())["cizgi"], [])
        self.calistir(fn)

    def test_harita(self):
        gj = json.dumps({"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {"highway": "path"}, "geometry": {"type": "LineString", "coordinates": [[28.98, 41.009], [28.981, 41.009]]}},
            {"type": "Feature", "properties": {}, "geometry": {"type": "Point", "coordinates": [28.98, 41.009]}}]})

        async def fn(c, p):
            await asyncio.sleep(0.5)
            d = await (await c.get("/konum/harita")).json()
            self.assertEqual([x["t"] for x in d["cizgi"]], ["yol"])
            a, b = d["cizgi"][0]["p"]
            self.assertAlmostEqual(b[0] - a[0], 84, delta=1)
        self.calistir(fn, gj)

        async def bozuk(c, p):
            await asyncio.sleep(0.5)
            self.assertIn("hata", await (await c.get("/konum/harita")).json())
        self.calistir(bozuk, "{")


if __name__ == "__main__":
    unittest.main()
