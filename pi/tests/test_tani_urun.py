# -*- coding: utf-8 -*-
"""Zifyr Tanı (../../tani.md): CAN sözlüğü, yetki, salt okunurluk, dinleyicinin izsizliği, parça haritası, örnek kayıt, araçsız sürüm. Uygulamanın sınaması: ../../tani/uygulama/test_tani_ios.py
Çalıştır:  python3 -m unittest tests.test_tani_urun"""
import asyncio
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PI = Path(__file__).resolve().parents[1]
KOK = PI.parent
sys.path[:0] = [str(PI), str(PI / "tools")]
import zifyr as bm  # noqa: E402
import metin  # noqa: E402
import tani  # noqa: E402
import tani_site  # noqa: E402
from tests import test_karakter_defter as kd  # noqa: E402

NODE = shutil.which("node")
STATIK = PI / "static"
DEMO = json.loads((STATIK / "tani-demo.json").read_text(encoding="utf-8"))
MODEL = json.loads((STATIK / "uc/model/zifyr_v3.json").read_text(encoding="utf-8"))
COZUM = json.loads((STATIK / "ariza-cozum.json").read_text(encoding="utf-8"))


def node(betik):
    r = subprocess.run([NODE, "--input-type=module", "-e", betik], cwd=STATIK, capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


class Sozluk(unittest.TestCase):
    def test_kareler_protokolle_ayni(self):
        s = (KOK / "pi/can_protokol.md").read_text(encoding="utf-8")
        belge = {int(k, 16): ad for k, ad in re.findall(r"^\|[^|]*\| `(0x[0-9A-F]{3})` \| `(\w+)` \|", s, re.M)}
        self.assertGreater(len(belge), 30)
        self.assertEqual({k: v[0] for k, v in tani.KARE.items()}, belge)

    def test_radyo_anahtari_hic_gorunmez(self):
        class Z:
            beklenen = ()

            def wire(self, c):
                return True

            def _on_frame(self, c, d, now):
                pass

            def _tx(self, c, d):
                return True
        z = Z()
        d = tani.CanDinle(bm, z)
        d.tak()
        z._tx(0x629, bytes(range(1, 9)))
        z._tx(0x109, bytes(8))
        self.assertEqual(d.no, 2)
        for suz in (None, 0x628):
            y = json.dumps(d.ozet(suz, 0), ensure_ascii=False)
            self.assertNotIn("0102030405", y.replace(" ", ""))
        self.assertIn(0x628, [x["id"] & 0x7F8 for x in d.ozet(None, 0)["satir"]])

    def test_dinleyici_iz_birakmaz(self):
        class Z:
            def _on_frame(self, c, d, now):
                self.g = (c, d)

            def _tx(self, c, d):
                return "döndü"
        z = Z()
        d = tani.CanDinle(bm, z)
        self.assertEqual(vars(z), {})
        d.tak()
        self.assertTrue(d.takili)
        self.assertEqual(z._tx(0x108, b"\0"), "döndü")
        z._on_frame(0x101, bytes(8), 0.0)
        self.assertEqual(z.g[0], 0x101)
        d.cikar()
        self.assertEqual([k for k in vars(z) if k != "g"], [])

    def test_bozuk_kare_dusurmez(self):
        for t in tani.KARE:
            for n in range(9):
                for alt in range(8):
                    for giden in (True, False):
                        self.assertIsInstance(tani.coz(bm, t | alt, b"\xff" * n, giden), str)


class Sunucu(kd.Canli):
    async def bag(self, s):
        w = await s.ws_connect(self.kok + "/ws/tani", headers={"Origin": self.kok})
        self.addAsyncCleanup(w.close)
        return w

    async def test_yalniz_sahip(self):
        t = self.telefon()
        async with t.get(self.kok + "/ws/tani", headers={"Origin": self.kok, "Upgrade": "websocket", "Connection": "Upgrade", "Sec-WebSocket-Version": "13", "Sec-WebSocket-Key": "AAAAAAAAAAAAAAAAAAAAAA=="}) as r:
            self.assertIn(r.status, (401, 403))
        async with t.get(self.kok + "/tani", allow_redirects=False) as r:
            self.assertNotIn("tani.js", await r.text())

    async def test_sayfa_ve_kare(self):
        s = await self.sahip()
        async with s.get(self.kok + "/tani") as r:
            h, p = await r.text(), r.headers["Content-Security-Policy"]
        self.assertIn("tani.js", h)
        self.assertNotIn("unsafe-inline", p)
        w = await self.bag(s)
        selam = await w.receive_json(timeout=5)
        self.assertEqual((selam["type"], selam["sim"], len(selam["sensorler"])), ("selam", True, 12))
        k = await w.receive_json(timeout=5)
        self.assertNotIn("can", k)
        self.assertNotRegex(json.dumps([selam, k]), r'"(lat|lon|enlem|boylam|pin|sir|cerez)"')
        await w.send_json({"type": "can", "acik": True, "suz": None})
        for _ in range(20):
            k = await w.receive_json(timeout=5)
            if k.get("can"):
                break
        self.assertIn("satir", k["can"])

    async def test_stoptan_baska_komut_dinlemez(self):
        s = await self.sahip()
        w = await self.bag(s)
        await w.receive_json(timeout=5)
        once = (self.p.mode_i, self.p.locked, dict(self.p.inp))
        for d in ({"type": "drive", "t": 1, "s": 1, "boost": True}, {"type": "lock", "on": False}, {"type": "power", "on": False}, {"type": "mode", "index": 2}, {"type": "assist"}, {"type": "can", "suz": "x"},
                  {"type": "can", "acik": {}}, [], 5, None, {"type": ["stop"]}):
            await w.send_json(d)
        await w.send_str("{bozuk")
        await asyncio.sleep(0.4)
        self.assertEqual((self.p.mode_i, self.p.locked, dict(self.p.inp)), once)
        await w.send_json({"type": "stop"})
        await self.bekle(lambda: self.p.locked)

    async def test_ekran_sayisi_sinirli_ve_kapaninca_dinleme_biter(self):
        s = await self.sahip()
        L = [await self.bag(s) for _ in range(tani.EN_COK)]
        with self.assertRaises(Exception):
            await s.ws_connect(self.kok + "/ws/tani", headers={"Origin": self.kok})
        k = self.app["tani"]
        await L[0].send_json({"type": "can", "acik": True})
        await self.bekle(lambda: any(e["can"] for e in k.ekranlar.values()))
        for w in L:
            await w.close()
        await self.bekle(lambda: not k.ekranlar)
        self.assertFalse(k.can.takili)


@unittest.skipUnless(NODE, "node yok")
class Harita(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.P = node("import('./tani-parca.js').then((m) => console.log(JSON.stringify({ p: m.PARCALAR, k: m.KATMAN, g: m.GRUPLAR, kb: m.KABLO, h: m.HAT })))".replace("import('./", f"import('{STATIK.as_uri()}/"))

    def olcum(self, k):
        return next(m for p in self.P["p"] for m in p["olcum"] if m["k"] == k)

    def test_on_iki_katman(self):
        self.assertEqual(sorted(k for _, L in self.P["g"] for k in L), sorted(self.P["k"]))
        self.assertEqual(len(self.P["k"]), 12)
        for k in set(self.P["k"]) - {"ariza"}:
            self.assertTrue([p for p in self.P["p"] if k in p["katman"]], k)

    def test_yerler_modelde_var(self):
        import struct
        b = (STATIK / "uc/model/zifyr_v3.glb").read_bytes()
        g = json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]])
        ad = {n.get("name") for n in g["nodes"]}
        for p in self.P["p"]:
            self.assertTrue(p.get("nokta") in MODEL["points"] or p.get("yer") or p["dugum"], p["id"])
            self.assertEqual([d for d in p["dugum"] if d not in ad], [], p["id"])

    def test_kablolar_gercek_yolunda(self):
        """Akım ve CAN çizgisi modeldeki kablonun kendisini izler: yol modelle aynı derlemeden gelir, uçları doğru parçadadır."""
        import struct
        b = (STATIK / "uc/model/zifyr_v3.glb").read_bytes()
        dugum = [n.get("name", "") for n in json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]])["nodes"]]
        var = {m[1] for d in dugum if (m := re.match(r"kb_(?:yan_[LR]|[a-z]+)_(.+?)(?:_\d+)?(?:__\w+)?$", d))}
        yol = MODEL["kablo"]
        self.assertEqual(var - set(yol), {"X7"})                     # kaput kablosu modelde iki parça
        self.assertEqual(set(yol) - var, set())
        self.assertEqual(sorted(self.P["kb"]), sorted(self.P["k"]))
        self.assertEqual({k for L in self.P["kb"].values() for k in L} - var, set())
        h = self.P["h"]
        self.assertEqual({k.strip("-") for L in (h["akim"], h["sarj"], *h["olcusuz"], h["canF"], h["canR"]) for k in L} - set(yol), set())
        uc = lambda k: (yol[k.strip("-")]["a"], yol[k.strip("-")]["b"])[::-1 if k[0] == "-" else 1]      # noqa: E731
        self.assertEqual([uc(k) for k in h["akim"]], [("battery_lipo", "guc_karti"), ("guc_karti", "esc"), ("esc", "motor_4074")])
        self.assertEqual((uc(h["canF"][0]), uc(h["canR"][0])), (("ana_kart", "zone_F"), ("ana_kart", "zone_R")))

    def test_sagin_soldan_eksigi_yok(self):
        """Yanı olan her parçanın karşı yandaki eşi listededir, aynı bilgiyi verir ve modeldeki eş düğümü gösterir."""
        import struct
        b = (STATIK / "uc/model/zifyr_v3.glb").read_bytes()
        dugum = {n.get("name") for n in json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]])["nodes"]}
        ters = {"Sol": "Sağ", "Sağ": "Sol", "sol": "sağ", "sağ": "sol"}
        cevir = lambda s: re.sub(r"\b(Sol|Sağ|sol|sağ)\b", lambda m: ters[m[0]], s)      # noqa: E731
        es = lambda d: re.sub(r"_([LR])(?=_|$)", lambda m: "_" + "LR"["RL".index(m[1])], d)      # noqa: E731
        ad = {p["ad"]: p for p in self.P["p"]}
        yanli = [p for p in self.P["p"] if cevir(p["ad"]) != p["ad"]]
        self.assertEqual({p["id"] for p in yanli}, {"park.SFL", "park.SRL", "park.SFR", "park.SRR", "kamera.sol", "kamera.sag"})
        for p in yanli:
            q = ad.get(cevir(p["ad"]))
            self.assertIsNotNone(q, f"{p['ad']}: karşı yandaki eşi yok")
            bicim = lambda x: (x["katman"], cevir(x["kart"]) if x is q else x["kart"], sorted(set(x) - {"kisa"}), len(x["kod"]), len(x["dugum"]), [{k: v for k, v in m.items() if k not in ("k", "st")} for m in x["olcum"]])      # noqa: E731
            self.assertEqual(bicim(p), bicim(q), p["ad"])
        listede = {d for p in self.P["p"] for d in p["dugum"]}
        self.assertEqual(sorted(d for d in listede if es(d) != d and es(d) in dugum and es(d) not in listede), [])

    def test_kodlar_ve_cozumler_var(self):
        for p in self.P["p"]:
            self.assertEqual([k for k in p["kod"] if k not in bm.DTC_TABLE], [], p["id"])
        parcali = {k for p in self.P["p"] for k in p["kod"]}
        self.assertLessEqual({f"C-0{61 + i}" for i in range(12)}, parcali)
        for i, s in enumerate(("F1", "F2", "F3", "F4", "SFL", "SRL", "SRR", "SFR", "R1", "R2", "R3", "R4")):
            self.assertIn(f"C-0{61 + i}", next(p for p in self.P["p"] if p["id"] == "park." + s)["kod"])

    def test_sinirlar_arizalarla_ayni(self):
        def sayi(kod):
            return float(re.search(r"[<>] (\d+(?:,\d+)?)", bm.DTC_TABLE[kod][0]).group(1).replace(",", "."))
        self.assertEqual((self.olcum("pil.v")["nor"][0], self.olcum("pil.v")["kr"][0]), (sayi("P-010"), sayi("P-011")))
        self.assertEqual((self.olcum("pil.c")["nor"][1], self.olcum("pil.c")["kr"][1]), (sayi("P-012"), sayi("P-013")))
        self.assertEqual(self.olcum("pi.c")["nor"][1], sayi("P-041"))

    def test_akistaki_olcumler(self):
        """Haritadaki her ölçüm akışta vardır; ölçülemeyenler ve CAN dinlenirken hesaplananlar açıkça ayrıdır."""
        ozel = {m["k"] for p in self.P["p"] for m in p["olcum"] if m.get("olcumsuz") or "CAN dinlenirken" in m.get("acik", "")}
        self.assertEqual(ozel, {"dir_geri", "hat5v.v", *(f"kart.{z}.{k}" for z in "FMR" for k in ("kayip", "hata"))})
        self.assertEqual([m["k"] for p in self.P["p"] for m in p["olcum"] if m["k"] not in DEMO["o"] and m["k"] not in ozel and not m["k"].startswith("fov.")], [])


class YanAyna(unittest.TestCase):
    def hal(self, yan=True, fpv=False, takili=("sol", "sag"), kare_t=None):
        t = tani.Tani.__new__(tani.Tani)
        t.cfg = {"opsiyon": {"yan_kamera": yan, "fpv_kaput": fpv}}
        t.app = {"yan": {y: type("K", (), {"frame": kare_t and b"x", "kare_t": kare_t})() for y in takili}}
        return [t.yan_ayna(y, 100.0) for y in ("sol", "sag")]

    def test_iki_yan_ayni_bilgiyi_verir(self):
        self.assertEqual(self.hal(yan=False, takili=()), ["takılı değil"] * 2)
        self.assertEqual(self.hal(), ["kapalı, bakan yok"] * 2)
        self.assertEqual(self.hal(kare_t=99.5), ["var"] * 2)
        self.assertEqual(self.hal(kare_t=90.0), ["kapalı, bakan yok"] * 2)
        self.assertEqual(self.hal(takili=("sol",)), ["kapalı, bakan yok", "bulunamadı"])
        self.assertEqual(self.hal(takili=("sag",)), ["bulunamadı", "kapalı, bakan yok"])

    def test_fpv_kaputu_yan_aynayi_degistirmez(self):
        self.assertEqual(self.hal(fpv=True), ["kapalı, bakan yok"] * 2)


class OrnekKayit(unittest.TestCase):
    def test_acikca_benzetim_ve_kisisel_veri_yok(self):
        self.assertTrue(DEMO["selam"]["sim"])
        self.assertIn("Benzetimde kaydedildi", DEMO["_"])
        s = json.dumps(DEMO)
        self.assertNotRegex(s, r'"(lat|lon|enlem|boylam|arac|adres|ip)"')
        self.assertNotRegex(s, r"\b(?:\d{1,3}\.){3}\d{1,3}\b(?!\.0)")
        self.assertNotIn(str(Path.home()), s)

    def test_butunluk(self):
        n = len(DEMO["t"])
        self.assertEqual(DEMO["t"], sorted(DEMO["t"]))
        for ad in ("o", "g"):
            self.assertEqual([k for k, v in DEMO[ad].items() if len(v) not in (1, n)], [])
        for ad in ("led", "dtc", "can"):
            self.assertTrue(all(0 <= x[0] < n for x in DEMO[ad]) and DEMO[ad], ad)
        self.assertIn("C-062", [y["code"] for x in DEMO["dtc"] for y in x[1]])
        self.assertLess((STATIK / "tani-demo.json").stat().st_size, 400_000)


class AracsizSurum(unittest.TestCase):
    def test_tek_basina_calisir(self):
        """Klasördeki her göreli bağlantı klasörün içindedir; dış adres yoktur."""
        with tempfile.TemporaryDirectory() as g:
            tani_site.yaz(Path(g) / "s1")
            k = Path(g) / "s1"
            h = (k / "index.html").read_text(encoding="utf-8")
            self.assertIn("data-demo", h)
            for y in re.findall(r'(?:src|href)="(s/[^"]+)"', h):
                self.assertTrue((k / y).is_file(), y)
            for f in (k / "s").glob("*.js"):
                for y in re.findall(r"(?:from|import\() ?'(\./[^']+)'", f.read_text(encoding="utf-8")):
                    self.assertTrue((f.parent / y).is_file(), f"{f.name}: {y}")
            for f in ("tani.js", "tani-sahne.js", "tani-veri.js", "tani.css"):
                self.assertNotRegex((k / "s" / f).read_text(encoding="utf-8").replace("http://www.w3.org/2000/svg", ""), r"https?://\w", f)
            tani_site.yaz(k)                                 # yeniden yazılabilir
            (k / "baska.txt").write_text("x")
            with self.assertRaises(SystemExit):
                tani_site.yaz(k)


if __name__ == "__main__":
    unittest.main()
