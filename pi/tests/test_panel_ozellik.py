# -*- coding: utf-8 -*-
"""Panel yalnız araçta olanı gösterir (static/surus-ozellik.js) ve sunucu, ekran gizlese de olmayan özelliğin isteğini uygulamaz
(ozellik.ISTEK). Çalıştır:  python3 -m unittest tests.test_panel_ozellik"""
import argparse
import copy
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PI))
import ayar as ayar_mod  # noqa: E402
import zifyr as bm  # noqa: E402
import ozellik  # noqa: E402

NODE = shutil.which("node")
ORNEKLER = ("ornek-kamera", "ornek-goz")


def yapi(ad, d):
    cfg = bm.load_config(PI / "config.json", ad)
    cfg["bakim"] = {**copy.deepcopy(cfg["bakim"]), "dizin": str(d)}
    cfg["leds"]["user_file"] = str(Path(d) / "yok.json")
    cfg["kayit"]["acik"] = False
    return cfg


def node(kod):
    """Modüller birbirini göreli adla çağırır: .mjs kopyaları geçici klasörde çalışır."""
    with tempfile.TemporaryDirectory() as d:
        for f in ("surus-ozellik", "surus-hesap", "surus-demo", "surus-yol"):
            (Path(d) / f"{f}.js").write_text((PI / f"static/{f}.js").read_text(encoding="utf-8"), encoding="utf-8")
        (Path(d) / "package.json").write_text('{"type": "module"}')
        (Path(d) / "is.js").write_text(kod, encoding="utf-8")
        r = subprocess.run([NODE, "is.js"], cwd=d, capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise AssertionError(r.stderr)
        return json.loads(r.stdout)


@unittest.skipUnless(NODE, "node yok")
class Ekran(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.araclar = {}
        for ad in ("zifyr", *ORNEKLER):
            with tempfile.TemporaryDirectory() as d:
                cls.araclar[ad] = {**ozellik.ozet(yapi(ad, d)), "tavan": None if ad == "zifyr" else {"ileri": 12, "geri": 12}}

    def g(self, ad, ifade="gorunum(A)", degis=None):
        a = copy.deepcopy(self.araclar[ad]) if ad else None
        if degis:
            degis(a)
        return node("import * as O from './surus-ozellik.js'; const { gorunum, ekranSec, dokum, acik, ADLAR, TABLO, islevVar } = O;"
                    f"const A = {json.dumps(a)}; console.log(JSON.stringify({ifade}));")

    def test_her_ozelligin_adi_var(self):
        self.assertEqual(set(self.g(None, "Object.keys(ADLAR)")), set(ozellik.GEREK))

    def test_eski_sunucuda_ve_zifyrde_her_sey_acik(self):
        g = self.g(None)
        self.assertTrue(all(g["oz"].values()) and g["tam"] and g["surus"] and not g["not"])
        self.assertTrue(self.g("zifyr")["tam"])
        self.assertTrue(self.g(None, "acik({}, 'sonradan_gelen')"))

    def test_kapali_ozellik_kapali(self):
        for ad in ORNEKLER:
            o = self.g(ad)["oz"]
            self.assertEqual(o, {k: v["acik"] for k, v in self.araclar[ad]["ozellik"].items()})

    def test_parcasi_eksik_zifyr_sade_yerlesime_gecer(self):
        def sok(a): a["ozellik"]["pil"] = {"acik": False, "eksik": ["pil ölçümü"]}
        self.assertFalse(self.g("zifyr", degis=sok)["tam"])

    def test_yalniz_kamera(self):
        g = self.g("ornek-goz")
        self.assertTrue(g["izle"] and g["kamera"])
        self.assertFalse(g["surus"] or g["gosterge"] or g["park"] or g["seg"] or g["isik"] or g["sarj"])
        E = ["ortulu", "ana", "surus", "park", "kamera", "isik", "sarj", "tani", "ayar", "kopuk"]
        self.assertEqual(self.g("ornek-goz", f"{E}.map((e) => ekranSec(gorunum(A), e))"),
                         ["kamera"] * 7 + ["tani", "ayar", "kopuk"])

    def test_algisiz_arac(self):
        g = self.g("ornek-kamera")
        self.assertEqual(g["not"], "Gaz en çok %12. Araç engelleri görmez.")
        self.assertFalse(g["seg"])
        self.assertEqual(self.g("ornek-kamera", "['surus', 'park', 'kamera', 'isik', 'ana'].map((e) => ekranSec(gorunum(A), e))"), ["kamera", "kamera", "kamera", "ana", "ana"])

        def goren(a): a["ozellik"]["otomatik_fren"]["eksik"] = ["teker hızı sensörü"]
        self.assertIn("hızını ölçmüyor", self.g("ornek-kamera", degis=goren)["not"])

    def test_kol_ve_tus_islevleri(self):
        from kol_atama import ISLEVLER
        v = self.g("ornek-kamera", f"Object.fromEntries({list(ISLEVLER)}.map((i) => [i, !!islevVar(gorunum(A), i)]))")
        self.assertTrue(v["stop"] and v["kamera"] and v["karakter_sonraki"])
        self.assertFalse(v["turbo"] or v["far"] or v["park"] or v["sabitle"] or v["mod_ust"] or v["asistan"])

    def test_bu_arac_dokumu(self):
        d = self.g("ornek-goz", "dokum(A)")
        oz = self.araclar["ornek-goz"]["ozellik"]
        self.assertEqual(d["sayi"], sum(v["acik"] for v in oz.values()))
        self.assertEqual(sum(len(x) for _, x in d["kapali"]), sum(not v["acik"] for v in oz.values()))

    def test_olculer_sunucudan(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = yapi("zifyr", d)
        v = node("import { olculer, yolHesapla } from './surus-hesap.js'; import { ARAC } from './surus-demo.js';"
                 "const h = { geometry: { wheelbase_m: .5, max_steer_deg: 30, front_m: .7 }, sonars: [{ id: 'F1', f: .7, r: -.1, a: -5 }], arac: { tekerCap: .2 } };"
                 "console.log(JSON.stringify({ d: olculer(), s: olculer(h), a: ARAC }));")
        self.assertEqual((v["d"]["dingil"], v["d"]["azami"], v["d"]["teker"], len(v["d"]["sensor"])), (cfg["geometry"]["wheelbase_m"], cfg["geometry"]["max_steer_deg"], cfg["esp32"]["wheel_d_m"] / 2, 12))
        self.assertEqual(v["s"], {"dingil": .5, "aks": .25, "teker": .1, "azami": 30, "sensor": [[.7, -.1, -5]]})
        self.assertEqual({k: round(x, 4) for k, x in v["a"].items()}, {"dingil": .329, "burun": .2905, "kuyruk": .2485, "en": .163, "aks": .1645})


class Ret(unittest.TestCase):
    def test_istekler_tanimli(self):
        self.assertLessEqual(set(ozellik.ISTEK.values()), set(ozellik.GEREK))
        kod = (PI / "zifyr.py").read_text(encoding="utf-8")
        turler = set(re.findall(r'(?:kind|what) == "(\w+)"', kod)) | set(re.findall(r'"(\w+)"', re.search(r'kind in \(([^)]+)\)', kod)[1]))
        for t in ozellik.ISTEK:
            if "." not in t and t not in ("davet", "nobet"):
                self.assertIn(t, turler)

    def test_kapatan_istek_hep_gecer(self):
        with tempfile.TemporaryDirectory() as d:
            oz = ozellik.ozellikler(yapi("ornek-goz", d))
        for t in ("lock", "service", "ping", "drive", "dtcClear"):
            self.assertIsNone(ozellik.ret(oz, t, {}))
        for m in ({"is": "takipBirak"}, {"is": "takipKapat"}, {"is": "cizgiKapat"}, {"is": "izle"}):
            self.assertIsNone(ozellik.ret(oz, "isaret", m))
        for bozuk in (None, 3, [], {}):
            self.assertIsNone(ozellik.ret(oz, bozuk, None))
            self.assertIsNone(ozellik.ret(oz, "konfor", {"ne": bozuk}))

    def test_bakim_isleri(self):
        with tempfile.TemporaryDirectory() as d:
            for ad in ORNEKLER:
                cfg = yapi(ad, d)
                for i in ayar_mod.isleri_oku(cfg)["isler"]:
                    ar = i["aralik"]
                    self.assertNotIn("km", ar, (ad, i["id"]))
                    self.assertNotIn("cevrim", ar, (ad, i["id"]))


class Sunucu(unittest.IsolatedAsyncioTestCase):
    async def ac(self, ad):
        from aiohttp.test_utils import TestServer
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        o = mock.patch.dict(os.environ, {"ZIFYR_VERI": t.name})
        o.start()
        self.addCleanup(o.stop)
        args = argparse.Namespace(sim=True, no_camera=True, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x480", fps=24, flip=False,
                                  yetkisiz=True, yetki_dosyasi=Path(t.name) / "yetki.json", config=str(PI / "config.json"))
        self.app = bm.build_app(args, yapi(ad, t.name))
        s = TestServer(self.app)
        await s.start_server()
        self.addAsyncCleanup(s.close)
        return s

    async def sor(self, ws, m):
        """İletiden sonra ping: pong gelene kadarki uyarılar bu iletinin yanıtıdır."""
        await ws.send_json(m)
        await ws.send_json({"type": "ping", "id": 1})
        u = []
        while (d := await ws.receive_json())["type"] != "pong":
            if d["type"] == "uyari":
                u.append(d["metin"])
        return u

    async def test_olmayan_ozellik_uygulanmaz(self):
        import aiohttp
        ortak = [{"type": "mode", "index": 2}, {"type": "head", "on": True}, {"type": "leds", "on": True}, {"type": "park", "on": True}, {"type": "assist", "on": False},
                 {"type": "fire"}, {"type": "aim", "on": True}, {"type": "chargeLimit", "index": 1}, {"type": "sound", "on": True},
                 {"type": "konfor", "ne": "sabit", "is": "ac"}, {"type": "konfor", "ne": "far", "on": True}, {"type": "konfor", "ne": "selam", "on": True}, {"type": "konfor", "ne": "olcum", "is": "basla"},
                 {"type": "isaret", "is": "takipBas"}, {"type": "isaret", "is": "cizgiAc"}, {"type": "isaret", "is": "turAc"}]
        yalniz_goz = [{"type": "power", "on": True}, {"type": "karakter", "id": "eco"}, {"type": "titresim", "siddet": "guclu"}, {"type": "escRetry"}, {"type": "kumanda", "ne": "hassasiyet", "gaz": "orta"}]
        for ad, L in (("ornek-goz", ortak + yalniz_goz), ("ornek-kamera", ortak)):
            srv = await self.ac(ad)
            async with aiohttp.ClientSession() as s, s.ws_connect(srv.make_url("/ws"), headers={"Origin": str(srv.make_url("")).rstrip("/")}) as ws:
                p = self.app["pilot"]
                hal = lambda: (p.mode_i, p.karakter.secili, p.park, p.head, p.locked)      # noqa: E731
                once = hal()
                for m in L:
                    u = await self.sor(ws, m)
                    self.assertTrue(any(x.startswith("Bu araçta yok, eksik parça: ") for x in u), (ad, m, u))
                self.assertEqual(once, hal())
                for m in ({"type": "lock"}, {"type": "drive", "t": 0, "s": 0}):
                    self.assertFalse([x for x in await self.sor(ws, m) if x.startswith("Bu araçta yok")])
                # Oyun kolunun ve tuşların yolu da kapalı
                p.set_mode(2)
                p.toggle("park")
                p.toggle("head")
                self.assertEqual(once[:4], hal()[:4])
                async with s.post(srv.make_url("/nobet/ac"), json={}, headers={"X-Zifyr": "1", "Origin": str(srv.make_url("")).rstrip("/")}) as r:
                    self.assertIn("Bu araçta yok", await r.text(), (ad, r.status))

    async def test_izlenen_kamera_unutulmus_sayilmaz(self):
        """Sürülmeyen araç hiç kıpırdamaz; ekranına bakan varken kendini kapatmamalı. Sürülen araçta bakmak yetmez."""
        import aiohttp
        for ad, kalir in (("ornek-goz", True), ("ornek-kamera", False)):
            srv = await self.ac(ad)
            u = self.app["pilot"].koruma.unutma
            async with aiohttp.ClientSession() as s, s.ws_connect(srv.make_url("/ws"), headers={"Origin": str(srv.make_url("")).rstrip("/")}) as ws:
                with mock.patch.object(u, "etkin") as e:
                    await ws.send_json({"type": "ping", "id": 1})        # ekran görünürken kendiliğinden gider; başka ileti zaten kullanım sayılır
                    while (await ws.receive_json())["type"] != "pong":
                        pass
                self.assertEqual(e.called, kalir, ad)

    async def test_kendi_aracimizda_ret_yok(self):
        with tempfile.TemporaryDirectory() as d:
            oz = ozellik.ozellikler(yapi("zifyr", d))
        kapali = {o for o, v in oz.items() if not v["acik"]}
        self.assertEqual({t for t, o in ozellik.ISTEK.items() if o in kapali}, {
            "sound", "chargeFlap", "geriIz.bas", "korna", "ses.duzey", "ses.motor", "ses.paket", "ses.vites", "ses.vitesSes", "ses.yol", "ses.gazVer", "ses.yavas", "ses.misafir", "ses.cal", "ses.alarm", "ses.alarmDene", "ses.konus",      # hoparlör alınmadı
            "saha.haber", "saha.isik", "saha.talimBasla", "saha.duello", "saha.stopKip"})      # ön kartta oyun yazılımı yok

    async def test_karsilama_tavan(self):
        import aiohttp
        for ad, bek in (("ornek-kamera", {"ileri": 12, "geri": 12}), ("ornek-goz", None), ("zifyr", None)):
            srv = await self.ac(ad)
            async with aiohttp.ClientSession() as s, s.ws_connect(srv.make_url("/ws"), headers={"Origin": str(srv.make_url("")).rstrip("/")}) as ws:
                while (h := await ws.receive_json())["type"] != "hello":
                    pass
                self.assertEqual(h["arac"]["tavan"], bek, ad)
                self.assertEqual((h["arac"]["kartlar"], h["arac"]["hucre"]), (self.app["cfg"]["donanim"]["kartlar"], self.app["cfg"]["battery_cells"]))


if __name__ == "__main__":
    unittest.main()
