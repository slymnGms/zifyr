# -*- coding: utf-8 -*-
"""Kayıtlara soru sorma (tools/kayit_sor.py). Model yerine sahte yerel sunucu kullanılır; gerçek bir dil modeliyle denenmedi.
Çalıştır:  python3 -m unittest tests.test_kayit_sor"""
import contextlib
import http.server
import importlib.util
import io
import json
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

PI = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("kayit_sor", PI / "tools" / "kayit_sor.py")
ks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ks)
ORNEK = next((PI / "tests").rglob("*.jsonl.gz"), None)


def kara(pil, hiz, n=100, enlem="41,0123"):
    s = ["saniye;hiz_mps;gerilim_v;akim_a;pil_c;enlem;boylam"]
    s += [f"{i / 10:.1f};{hiz};11,1;{5 + i % 3};{pil + i / n:.2f};{enlem};28,97".replace(".", ",") for i in range(n)]
    return "\ufeff" + "\n".join(s)


class Sahte(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _ver(self, d, kod=200, **h):
        b = json.dumps(d).encode()
        self.send_response(kod)
        for k, v in h.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self.server.gelen.append((self.path, None))
        if self.server.yonlendir:
            return self._ver({}, 302, Location="http://127.0.0.1:1/baska")
        self._ver({"models": [{"name": "kucuk:latest"}, {"name": "dev:120b-cloud"}, {"name": "uzak:latest", "remote_host": "https://ornek.invalid"}]})

    def do_POST(self):
        g = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.gelen.append((self.path, g))
        self._ver({"response": self.server.yanit.pop(0)})


class Sor(unittest.TestCase):
    def setUp(self):
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)
        self.zip = Path(k.name) / "zifyr.zip"
        with zipfile.ZipFile(self.zip, "w") as z:
            for ad, pil, hiz in (("000001-surus", 25, "1,5"), ("000002-surus", 41, "2,5"), ("000003-carpma", 30, "-4,0")):
                z.writestr(f"{ad}/olcum.csv", kara(pil, hiz))
                z.writestr(f"{ad}/olaylar.txt", "\ufeffZifyr sürüş kaydı\r\n" + ("+0,0 sn  Çarpma  P-041 gizli metin\r\n" if "carpma" in ad else "+1,0 sn  Acil durdurma   \r\n"))
        self.db, bozuk = ks.yukle([self.zip])
        self.addCleanup(self.db.close)
        self.assertEqual(bozuk, [])

    def cevap(self, soru):
        return ks.sor(self.db, soru)["cevap"]

    def test_gorulenler_aranir(self):
        with tempfile.TemporaryDirectory() as k:
            for ad, gor in (("bahce", ("", "arac:kenar", "arac:kenar,kisi:yol")), ("salon", ("", "", "hayvan:yol"))):
                (Path(k) / f"{ad}.csv").write_text("saniye;hiz_mps;gorulen\n" + "".join(f"{i},5;1,0;{g}\n" for i, g in enumerate(gor)), encoding="utf-8")
            db, _ = ks.yukle([k])
            self.addCleanup(db.close)
            self.assertEqual(ks.sor(db, "Hangi kayıtlarda kişi görüldü?")["cevap"], ["bahce: ilk kez 2,5. saniyede kişi görüldü."])
            self.assertEqual(ks.sor(db, "kedi gördü mü")["cevap"], ["salon: ilk kez 2,5. saniyede hayvan görüldü."])
            self.assertIn("gorulen", ks.sema())

    def test_ornek_soru(self):
        r = ks.sor(self.db, "Hangi sürüşte pil en çok ısındı?")
        self.assertEqual(r["cevap"], ["En yüksek pil sıcaklığı 41,99 °C, kayıt 000002-surus."])
        self.assertIn("SELECT", r["sorgu"])

    def test_hazir_sorular(self):
        for soru, y in (("en yüksek hız kaç?", "En yüksek hız 4 m/sn, kayıt 000003-carpma."), ("EN YÜKSEK AKIM", "En yüksek akım 7 A, kayıt 000001-surus."),
                        ("ortalama akım kaç", "Ortalama akım 5,99 A."), ("Toplam yol ne kadar?", "Toplam yol 79,2 m."), ("kaç kayıt var", "3 kayıt var."),
                        ("hangi kayıtta çarpma var", "000003-carpma: 1 çarpma."), ("en düşük gerilim kaç", "En düşük gerilim 11,1 V, kayıt 000001-surus.")):
            self.assertEqual(self.cevap(soru), [y], soru)
        self.assertEqual(self.cevap("Raspberry Pi en çok hangi sürüşte ısındı"), ["Bu kayıtlarda bunun ölçümü yok."])

    def test_ingilizce_sorular(self):
        for soru, y in (("Which drive had the hottest battery?", "Highest battery temperature 41.99 °C, recording 000002-surus."), ("what was the top speed", "Highest speed 4 m/s, recording 000003-carpma."),
                        ("Highest current", "Highest current 7 A, recording 000001-surus."), ("average current?", "Average current 5.99 A."), ("What is the total distance?", "Total distance 79.2 m."),
                        ("How many recordings are there?", "Recordings: 3."), ("Which recordings have a collision?", "000003-carpma: collisions 1."),
                        ("lowest voltage", "Lowest voltage 11.1 V, recording 000001-surus."), ("Which drive was the longest", "Highest duration 9.9 s, recording 000001-surus."),
                        ("When was the Raspberry Pi hottest"[9:], "These recordings have no measurement of that.")):
            r = ks.sor(self.db, soru)
            self.assertEqual((r["cevap"], r["dil"]), ([y], "en"), soru)
        self.assertNotIn("dil", ks.sor(self.db, "en yüksek hız kaç?"))

    def test_ingilizcede_de_emin_olmadigini_yanitlamaz(self):
        for soru in ("highest current above 2 m/s", "top speed after the collision", "how hot was the battery yesterday", "how is the weather", "how many drives over 80 metres", "which drive has the highest average current",
                     "lowest speed", "average lap time", "battery"):
            with self.assertRaises(ks.Olmaz, msg=soru) as h:
                ks.sor(self.db, soru)
            self.assertIn("Ready questions", str(h.exception))

    def test_ingilizce_gorulenler(self):
        with tempfile.TemporaryDirectory() as k:
            (Path(k) / "salon.csv").write_text("saniye;hiz_mps;gorulen\n0,5;1,0;\n1,5;1,0;hayvan:yol\n", encoding="utf-8")
            db, _ = ks.yukle([k])
            self.addCleanup(db.close)
            self.assertEqual(ks.sor(db, "Which recordings saw a cat?")["cevap"], ["salon: an animal first seen at 1.5 s."])

    def test_emin_olmadigini_yanitlamaz(self):
        for soru in ("2 m/sn üstünde en yüksek akım", "dün pil en çok ne kadar ısındı", "hava nasıl", "çarpmadan sonra en yüksek hız"):
            with self.assertRaises(ks.Olmaz, msg=soru) as h:
                ks.sor(self.db, soru)
            self.assertIn("hazır sorgusu yok", str(h.exception))

    def test_konum_ve_serbest_metin_okunmaz(self):
        t = str([ks.calistir(self.db, f"SELECT * FROM {a}") for a in ("kayit", "olcum", "olay")])
        for y in ("41.0123", "28.97", "gizli"):
            self.assertNotIn(y, t)

    def test_yalniz_okur(self):
        for q in ("DROP TABLE kayit", "INSERT INTO olay VALUES (1, 2, 'x')", "UPDATE kayit SET ad = 'x'", "ATTACH '/tmp/x.db' AS x", "SELECT load_extension('x')", "SELECT * FROM sqlite_master",
                  "PRAGMA query_only = OFF", "SELECT 1; DROP TABLE kayit", "SELECT writefile('/tmp/x', 'y')", "VACUUM INTO '/tmp/x.db'"):
            with self.assertRaises(ks.Olmaz, msg=q):
                ks.calistir(self.db, q)
        self.assertEqual(self.cevap("kaç kayıt var"), ["3 kayıt var."])

    def test_uzun_sorgu_kesilir(self):
        ks.SURE_SN, eski = 0.3, ks.SURE_SN
        self.addCleanup(setattr, ks, "SURE_SN", eski)
        with self.assertRaisesRegex(ks.Olmaz, "uzun sürdü"):
            ks.calistir(self.db, "SELECT count(*) FROM olcum a, olcum b, olcum c, olcum d")

    @unittest.skipUnless(ORNEK, "örnek ölçüm kaydı yok")
    def test_olcum_kaydi_ve_bozuk_dosya(self):
        with tempfile.TemporaryDirectory() as k:
            (Path(k) / ORNEK.name).write_bytes(ORNEK.read_bytes())
            (Path(k) / "bozuk.csv").write_text("a;b\n1;2")
            (Path(k) / "bozuk.jsonl.gz").write_bytes(b"xx")
            db, bozuk = ks.yukle([k])
            self.assertEqual(sorted(bozuk), ["bozuk", "bozuk"])
            self.assertRegex(ks.sor(db, "toplam yol")["cevap"][0], r"^Toplam yol [\d,]+ m\.$")
            db.close()

    # ---- model ----
    def sunucu(self, *yanit, yonlendir=False):
        s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Sahte)
        s.gelen, s.yanit, s.yonlendir = [], list(yanit), yonlendir
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return s, f"http://127.0.0.1:{s.server_port}"

    SORU = "2 m/sn üstünde giden kaç kayıt var?"

    def test_model_sorgu_yazar_sayi_kayittan_gelir(self):
        s, a = self.sunucu("Cevap 99.\n```sql\nSELECT count(*) AS adet FROM kayit WHERE en_hiz_mps > 2;\n```")
        r = ks.sor(self.db, self.SORU, "kucuk", a)
        self.assertEqual((r["cevap"], r["yazan"]), (["adet", "2"], "model"))
        giden = json.dumps(s.gelen, ensure_ascii=False)
        self.assertNotIn("99", " ".join(r["cevap"]))
        for y in ("000002", "41,", "41.9", "zifyr.zip"):
            self.assertNotIn(y, giden, "modele kayıtların içeriği gitmez")
        self.assertEqual({y for y, _ in s.gelen}, {"/api/tags", "/api/generate"}, "indirme ucu çağrılmaz")

    def test_yanlis_sorgu_bir_kez_duzeltilir(self):
        s, a = self.sunucu("SELECT yok FROM kayit", "SELECT count(*) FROM kayit WHERE en_hiz_mps > 2")
        self.assertEqual(ks.sor(self.db, self.SORU, "kucuk", a)["cevap"][1], "2")
        s, a = self.sunucu("DROP TABLE kayit", "SELECT 1; x")
        with self.assertRaises(ks.Olmaz):
            ks.sor(self.db, self.SORU, "kucuk", a)

    def test_uzak_ve_yuklu_olmayan_model(self):
        s, a = self.sunucu()
        for m, y in (("yok", "yüklü değil"), ("dev:120b-cloud", "bulutta"), ("uzak", "bulutta")):
            with self.assertRaisesRegex(ks.Olmaz, y):
                ks.sor(self.db, self.SORU, m, a)
        self.assertEqual({y for y, _ in s.gelen}, {"/api/tags"})
        for a in ("http://192.168.1.5:11434", "https://127.0.0.1", "http://ornek.invalid", "http://127.0.0.1@ornek.invalid", "http://127.0.0.1.ornek.invalid"):
            with self.assertRaisesRegex(ks.Olmaz, "yalnız bu bilgisayarda"):
                ks.sor(self.db, self.SORU, "kucuk", a)

    def test_yonlendirme_izlenmez_ve_kapali_sunucu(self):
        _, a = self.sunucu(yonlendir=True)
        for x in (a, "http://127.0.0.1:1"):
            with self.assertRaisesRegex(ks.Olmaz, "ulaşılamadı"):
                ks.sor(self.db, self.SORU, "kucuk", x)

    def test_komut_satiri(self):
        c, h = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(c), contextlib.redirect_stderr(h):
            self.assertEqual(ks.main([str(self.zip), "en yüksek hız"]), 0)
            self.assertEqual(ks.main([str(self.zip), "--sorgu", "SELECT ad FROM kayit"]), 0)
            self.assertEqual(ks.main([str(self.zip)]), 1)
            self.assertEqual(ks.main(["/yok/yok.zip", "en yüksek hız"]), 1)
        self.assertIn("000003-carpma", c.getvalue())
        self.assertIn("bulunamadı", h.getvalue())


if __name__ == "__main__":
    unittest.main()
