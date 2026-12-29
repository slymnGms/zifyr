# -*- coding: utf-8 -*-
"""Zifyr Tanı (../../tani.md): CAN sözlüğü, yetki, salt okunurluk, dinleyicinin izsizliği, parça haritası, örnek kayıt, araçsız sürüm. Uygulamanın sınaması: ../../tani/uygulama/test_tani_ios.py
Çalıştır:  python3 -m unittest tests.test_tani_urun"""
import asyncio
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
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

    async def test_kamera_tek_kare(self):
        class Kam:
            frame, kare_t, gizli, istek = None, None, False, 0

            def tek(self, timeout=1.0):
                self.istek += 1
                self.frame, self.kare_t = b"\xff\xd8" + bytes([self.istek]), time.monotonic()
                return self.frame

        async def al(o, yan):
            async with o.get(f"{self.kok}/tani/kamera/{yan}.jpg") as r:
                return r.status, await r.read()
        k, self.app["yan"] = Kam(), {}
        self.app["yan"]["sol"] = k
        s = await self.sahip()
        self.assertIn((await al(self.telefon(), "sol"))[0], (401, 403))
        self.assertEqual(k.istek, 0)
        self.assertEqual(await al(s, "sol"), (200, b"\xff\xd8\x01"))
        self.assertEqual((await al(s, "sol"), k.istek), ((200, b"\xff\xd8\x01"), 1))      # ikinci ekran kameraya yeni iş çıkarmaz
        self.assertEqual((await al(s, "sag"))[0], 404)
        self.assertEqual((await al(s, "ust"))[0], 404)
        k.gizli = True
        self.assertEqual(await al(s, "sol"), (423, b""))

    def test_donmus_kare_canli_sayilmaz(self):
        class Donuk:
            frame, kare_t = b"x", time.monotonic() - 9

            def wait(self, timeout=1.0):
                return self.frame
        self.assertIsNone(tani.tek_kare(Donuk()))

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

    def test_hafif_model_guncel(self):
        """tani.glb asıl modelden üretilir: model değişince tools/tani_model.sh çalışmalı. Parçalar, kablolar ve tekerler adıyla durur."""
        def ac(yol):
            b = yol.read_bytes()
            n = struct.unpack("<I", b[12:16])[0]
            return json.loads(b[20:20 + n]), b[20 + n:]
        asil = next((STATIK / "uc/model").glob("*_v3.glb"))
        h, _ = ac(STATIK / "uc/model/tani.glb")
        self.assertEqual(h["asset"]["extras"]["kaynak"], hashlib.sha256(ac(asil)[1]).hexdigest()[:16], "tools/tani_model.sh çalıştır")
        ad = {x["name"] for x in h["nodes"]}
        eski = {x["name"] for x in ac(asil)[0]["nodes"]}
        for p in self.P["p"]:
            self.assertLessEqual({d for d in p["dugum"] if d in eski}, ad, p["id"])
        self.assertLessEqual({"4_govde", "1_sasi", "wheel_FL", "wheel_FR", "wheel_RL", "wheel_RR"}, ad)
        self.assertFalse(h.get("images") or h.get("materials"))
        self.assertLess((STATIK / "uc/model/tani.glb").stat().st_size, 1_500_000)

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
            for d in tani_site.ESKI:                         # eski sürümün dosyası güncellemeyi durdurmaz
                (k / "s" / d).write_text("x")
            tani_site.yaz(k)                                 # yeniden yazılabilir
            self.assertFalse([d for d in tani_site.ESKI if (k / "s" / d).exists()])
            (k / "baska.txt").write_text("x")
            with self.assertRaises(SystemExit):
                tani_site.yaz(k)


if __name__ == "__main__":
    unittest.main()
