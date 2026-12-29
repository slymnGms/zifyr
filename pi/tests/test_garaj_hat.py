# -*- coding: utf-8 -*-
"""Garaj hattı (garaj_hat.py, garaj-sozlesme.md): imza, sayaç, yerel ağ, /ws/garaj ucu. Görüntü gerekmez."""
import argparse
import asyncio
import copy
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

try:
    from aiohttp.test_utils import TestClient, TestServer
except ImportError:
    TestClient = None

import garaj_hat as gh
import tempfile
from tests.ortak import zifyr

bm = zifyr()
KOD = "ABCDEFGHJKLM"


class Imza(unittest.TestCase):
    def cift(self):
        a = gh.Hat(KOD)
        g = gh.Hat(KOD, "g", a.a)
        self.assertTrue(a.merhaba(a.al(g.yaz({"tur": "merhaba", "g": "ab" * 16, "ad": "Pit\n<b>"}))))
        g.oturum = a.a + "ab" * 16
        return a, g

    def test_belgedeki_vektor(self):
        metin = (Path(__file__).resolve().parents[1] / "garaj-sozlesme.md").read_text(encoding="utf-8")
        self.assertIn(gh.imza(KOD, "00112233445566778899aabbccddeeff", "g", '{"tur":"merhaba","n":1}'), metin)

    def test_belge_kodlari(self):
        """Yazılımın verebildiği her kod sözleşmede anlatılır."""
        klasor = Path(__file__).resolve().parents[1]
        kaynak = "".join((klasor / f).read_text(encoding="utf-8") for f in ("garaj_yanas.py", "garaj_hat.py"))
        kod = set(re.findall(r'kod="([a-z_]+)"', kaynak)) | {k for _, k in __import__("garaj_yanas").KOD} | set(gh.YAZI) | {"kit", "sensor", "mesgul", "istek", "dur", "kenar"}
        belge = (klasor / "garaj-sozlesme.md").read_text(encoding="utf-8")
        for k in kod:
            self.assertTrue((f"`{k}`" if k != "iceride" else k) in belge, k)

    def test_gidis_donus(self):
        a, g = self.cift()
        self.assertEqual(a.ad, "Pit<b>")
        self.assertEqual(a.al(g.yaz({"tur": "izin", "yol": True}))["yol"], True)
        self.assertEqual(g.al(a.yaz({"tur": "durum", "yazi": "Araç gözde"}))["yazi"], "Araç gözde")

    def test_yanlislar(self):
        a, g = self.cift()
        m = g.yaz({"tur": "izin"})
        self.assertIsNotNone(a.al(m))
        self.assertIsNone(a.al(m))                           # yineleme
        m = g.yaz({"tur": "izin", "yol": False})
        self.assertIsNone(a.al(m.replace("false", "true")))
        self.assertIsNone(a.al(a.yaz({"tur": "izin"})))      # aracın kendi iletisi geri yollanamaz
        for m in ("", "x" * 32, "é" * 40, "\ud800" * 40, gh.imza(KOD, a.oturum, "g", "[]") + "[]", gh.imza(KOD, a.oturum, "g", '{"n":true}') + '{"n":true}', "0" * 5000):
            self.assertIsNone(a.al(m))
        self.assertIsNone(a.al(gh.Hat("MMMMMMMMMMMM", "g", a.a).yaz({"tur": "izin"})))
        eski, _ = self.cift()
        self.assertIsNone(eski.al(g.yaz({"tur": "izin"})))   # başka oturumun iletisi

    def test_yerel_ag(self):
        for ip in ("127.0.0.1", "::1", "192.168.1.5", "10.0.0.2", "172.20.1.1", "fe80::1%en0", "::ffff:192.168.1.5", "fd00::1"):
            self.assertTrue(gh.yerel(ip), ip)
        for ip in ("8.8.8.8", "100.64.0.1", "::ffff:8.8.8.8", "2001:4860::1", "", None, "x", "0.0.0.0"):
            self.assertFalse(gh.yerel(ip), ip)


@unittest.skipUnless(TestClient, "aiohttp yok")
class Uc(unittest.TestCase):
    def calistir(self, is_, kod=KOD):
        async def ana():
            cfg = copy.deepcopy(bm.DEFAULTS)
            cfg["leds"]["user_file"] = "/yok/yok.json"
            cfg["olculdu"] = {ad: "deneme" for ad in bm.OLCUM}
            app = bm.build_app(argparse.Namespace(sim=True, no_camera=True, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x480",
                                                  fps=24, flip=False, port=0, cert=None, key=None, yetkisiz=False), cfg)
            self.G, self.p = app["pilot"].garaj, app["pilot"]
            with tempfile.TemporaryDirectory() as d:
                import kalici
                self.G.kayit = kalici.Kalici(d, "garaj", gh.denetle)
                self.G.kod, self.G.kenar = kod, True
                async with TestClient(TestServer(app)) as c:
                    self.c = c
                    await is_()
        asyncio.run(ana())

    async def bagla(self, kod=KOD, **bas):
        ws = await self.c.ws_connect("/ws/garaj", headers=bas)
        d = json.loads((await ws.receive()).data)
        self.assertEqual((d["tur"], d["surum"]), ("sor", 1))
        h = gh.Hat(kod, "g", d["a"])
        await ws.send_str(h.yaz({"tur": "merhaba", "g": "cd" * 16, "ad": "Pit"}))
        h.oturum = d["a"] + "cd" * 16
        return ws, h

    async def oku(self, ws, h, tur, sart=lambda d: True):
        for _ in range(60):
            m = await asyncio.wait_for(ws.receive(), 2)
            d = h.al(m.data)
            if d and d["tur"] == tur and sart(d):
                return d
        self.fail(tur)

    def test_oturumsuz_garaj_baglanir_gorev_verir(self):
        async def f():
            ws, h = await self.bagla()
            d = await self.oku(ws, h, "durum")
            self.assertEqual((d["durum"], d["gorev"]), ("bosta", None))
            for i in range(8):                               # açılışta motor sürücüsü birkaç saniye hazırlanır
                await ws.send_str(h.yaz({"tur": "gorev", "gorev": f"g-{i}", "is": "gir", "no": 103, "tip": "pit"}))
                y = await self.oku(ws, h, "yanit")
                if y["tamam"]:
                    break
                self.assertEqual(y["kod"], "mesgul", y)
                await asyncio.sleep(1.0)
            self.assertTrue(y["tamam"], y)
            d = await self.oku(ws, h, "durum", lambda d: d["durum"] == "sirada")
            self.assertEqual((d["bekliyor"], d["no"], d["onay"]), ("izin", 103, True))
            self.assertEqual((d["garajModu"], d["mod"]), (True, True))
            await ws.send_str(h.yaz({"tur": "izin", "gorev": y["gorev"], "no": 103, "yol": False, "goz": False, "durum_n": d["n"]}))
            await self.oku(ws, h, "durum")
            self.assertIsNotNone(self.G.izin(self.G.saat()))      # sayaç gerçek hatta da tanındı
            await ws.close()
            await asyncio.sleep(0.1)
            self.assertEqual((self.G.hat, self.G.durum()["kod"]), (None, "izin_bayat"))
        self.calistir(f)

    def test_garajin_stopu_surulen_araci_kilitler(self):
        """Görevi olmayan ama telefondan sürülen araç, garajda STOP'a basılınca bir kez kilitlenir; START'tan sonra aynı basış yeniden kilitlemez."""
        async def f():
            G, p = self.G, self.p
            iz = {"tur": "izin", "gorev": None, "no": 103, "yol": False, "goz": False, "durum_n": None}
            v, kay = p.v, p.source
            p.locked, p.v, p.source = False, 0.0, None
            G.hat_mesaj({**iz, "dur": True}, G.saat())
            self.assertFalse(p.locked)                       # kimse sürmüyor: park etmiş araç START istemesin
            p.source = "deneme"
            G.hat_mesaj(iz, G.saat())
            self.assertFalse(p.locked)                       # STOP basılı değil, eski garaj da alanı yollamaz
            G.hat_mesaj({**iz, "dur": True}, G.saat())
            self.assertTrue(p.locked)
            p.set_lock(False)
            G.hat_mesaj({**iz, "dur": True}, G.saat())
            self.assertFalse(p.locked)
            G.hat_mesaj({**iz, "dur": False}, G.saat())
            G.hat_mesaj({**iz, "dur": True}, G.saat())
            self.assertTrue(p.locked)                        # yeni basış
            p.set_lock(False)
            p.v, p.source = v, kay
        self.calistir(f)

    def test_tanima_kurulurken_sorarsa(self):
        """Tanıma iş parçacığı açılır açılmaz "çalışayım mı" diye sorar; o anda Garaj daha kuruluyordur."""
        class Aceleci(gh.ArkaGoz):
            def __init__(self, cfg, kamera, istek, sonuc):
                self.ilk = istek()
                super().__init__(cfg, kamera, istek, sonuc)

        async def f():
            self.assertEqual(self.G.goz.ilk, 0)
        asil, gh.ArkaGoz = gh.ArkaGoz, Aceleci
        try:
            self.calistir(f)
        finally:
            gh.ArkaGoz = asil

    def test_ikinci_baglanti_birinciyi_kapatir(self):
        async def f():
            ws, h = await self.bagla()
            await self.oku(ws, h, "durum")
            ws2, h2 = await self.bagla()
            await self.oku(ws2, h2, "durum")
            for _ in range(40):
                if (await asyncio.wait_for(ws.receive(), 2)).type.name in ("CLOSE", "CLOSED", "CLOSING"):
                    break
            else:
                self.fail("eski bağlantı açık kaldı")
            self.assertIsNotNone(self.G.hat)                 # eskisinin kapanışı yenisini düşürmez
        self.calistir(f)

    def test_yanlis_kod_girmez_sonra_sinirlanir(self):
        async def f():
            for _ in range(10):
                ws, _ = await self.bagla("MMMMMMMMMMMM")
                self.assertEqual((await asyncio.wait_for(ws.receive(), 2)).type.name, "CLOSE")
                self.assertIsNone(self.G.hat)
            self.assertEqual((await self.c.get("/ws/garaj")).status, 429)
        self.calistir(f)

    def test_eslesmemis_ve_baska_sayfa(self):
        async def f():
            self.assertEqual((await self.c.get("/ws/garaj")).status, 403)
        self.calistir(f, kod=None)

        async def g():
            r = await self.c.get("/ws/garaj", headers={"Origin": "http://kotu.example"})
            self.assertEqual(r.status, 403)
            self.assertEqual((await self.c.get("/ws")).status, 403)      # öbür hat Origin'i yine zorunlu ister
        self.calistir(g)

    def test_disaridan_403(self):
        async def f():
            asil, gh.yerel = gh.yerel, lambda a: False
            try:
                self.assertEqual((await self.c.get("/ws/garaj")).status, 403)
            finally:
                gh.yerel = asil
        self.calistir(f)

    def test_yeni_kod_baglantiyi_keser_silmek_kalicidir(self):
        async def f():
            ws, h = await self.bagla()
            await self.oku(ws, h, "durum")
            self.assertTrue(self.G.mesaj({"is": "esles"}, 1)["onay"])      # düşme sensörü yok: kenar sözü eşleşirken alınır
            y = self.G.mesaj({"is": "esles", "kenar": True}, 1)
            self.assertTrue(self.G.kenar)
            self.assertRegex(y["kod"], r"^[A-HJ-NP-Z2-9]{12}$")
            self.assertIsNone(self.G.hat)
            self.G.mesaj({"is": "eslesmeSil"}, 1)
            self.assertEqual(self.G.telemetri()["garaj"]["hat"], "yok")
        self.calistir(f)


@unittest.skipUnless(shutil.which("node"), "node kurulu değil")
class Panel(unittest.TestCase):
    """Garaj sayfası (static/surus-garaj.js), tarayıcısız: "yakında kenar yok" sözü yalnız soru ekrandayken yollanır."""

    def dene(self, G, soru, is_):
        s = re.sub(r"^import .*$", "", (Path(__file__).resolve().parents[1] / "static/surus-garaj.js").read_text(encoding="utf-8"), flags=re.M)
        G = {"hat": "yok", "kod": None, "yazi": None, "sira": 0, "mod": False, "engel": [], "dusmeYok": True, "kenar": False, **G}
        kod = f"""let html = '', sor = {json.dumps(soru)}; const giden = [], SAYFA = {{}}, CIP = [], IK = {{}}, SIMGE = {{}}, stil = {{ textContent: '' }}, ic = {{ addEventListener() {{}} }};
const $ = () => null, htm = (_, h) => {{ html = h; }}, satir = (_, m) => m, cm = String, tr = String, G = {json.dumps(G)}, veri = () => ({{ gr: G }}), gonder = (...a) => giden.push(a), taze = () => '', ciz = () => {{}}, soru = () => sor, acikSayfa = () => 'garaj';
{s}
const b = S.ciz({{ gr: G }}); S.yerel({json.dumps(is_)}); console.log(JSON.stringify([html, b, giden]));"""
        r = subprocess.run(["node", "--input-type=module", "-e", kod], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_soru_sorulmadiysa_soz_yollanmaz(self):
        h, b, g = self.dene({"dusmeYok": False}, "", "esles")
        self.assertEqual((b["is"], g), ("!esles", [["esles", {}]]))
        h, b, g = self.dene({"dusmeYok": False, "hat": "eslesti"}, "esles", "esles")
        self.assertNotIn("Düşme sensörü yok", h)
        self.assertEqual(g, [["esles", {}]])

    def test_soru_sorulduysa_yollanir(self):
        h, b, g = self.dene({}, "esles", "esles")
        self.assertIn("Düşme sensörü yok", h)
        self.assertEqual(g, [["esles", {"kenar": True}]])

    def test_sensor_sokulunce_giris_yerine_soru(self):
        h, b, _ = self.dene({"hat": "bagli"}, "", "tamam")
        self.assertIn("Düşme sensörü yok", h)
        self.assertEqual(b["is"], "!kenar")
        self.assertEqual(self.dene({"hat": "bagli", "dusmeYok": False}, "", "tamam")[1]["is"], "!basla")


if __name__ == "__main__":
    unittest.main()
