# -*- coding: utf-8 -*-
"""Güncelleme: imza, yarım kurulum, elektrik kesintisi, sınav, geri dönüş. Hepsi geçici klasörde; anahtar yalnız sınama
boyunca geçici klasörde yaşar. Sahte araç yazılımı küçük bir betiktir."""
import gzip
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

import baslat
import guncelleme as g
from tools import paket as pk

# Sahte zifyr.py: TAVIR dosyası ne diyorsa öyle davranır
SAHTE = '''import json, os, sys, time
TAVIR = "%s"
kok = os.environ["ZIFYR_KOK"]
open(os.path.join(kok, "acilan.txt"), "a").write(os.environ["ZIFYR_YUVA"] + ("d" if os.environ.get("ZIFYR_DENEME") else "") + "\\n")
if os.environ.get("ZIFYR_DENEME"):
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "deneme_kaydi.txt"), "w").write("x")
    if TAVIR == "coker": sys.exit(3)
    if TAVIR == "donar": time.sleep(60)
    open(os.path.join(kok, "saglik.tmp"), "w").write(json.dumps({"no": os.environ["ZIFYR_DENEME"], "tamam": TAVIR == "iyi", "neden": "panel açılmıyor"}))
    os.replace(os.path.join(kok, "saglik.tmp"), os.path.join(kok, "saglik.json"))
    time.sleep(0.5 if TAVIR == "iyi" else 60)
'''


class Kesinti(Exception):
    """Elektrik gitti."""


@unittest.skipUnless(shutil.which("openssl"), "openssl yok")
class Temel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = Path(tempfile.mkdtemp(prefix="zifyr-test-"))
        for ad in ("imza", "baska"):
            r = subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", str(cls.g / f"{ad}.pem")], capture_output=True)
            if r.returncode:
                shutil.rmtree(cls.g)
                raise unittest.SkipTest("openssl Ed25519 bilmiyor")
            subprocess.run(["openssl", "pkey", "-in", str(cls.g / f"{ad}.pem"), "-pubout", "-out", str(cls.g / f"{ad}.pub")], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.g)

    def setUp(self):
        self.kok = Path(tempfile.mkdtemp(dir=self.g))
        g.yerel_kur(self.kok, self.kaynak("0.4.0"))
        shutil.copy(self.g / "imza.pub", self.kok / "anahtar.pem")
        (self.kok / "a" / "config.json").write_text('{"benim": 1}')
        (self.kok / "a" / "kayit").mkdir()
        (self.kok / "a" / "kayit" / "surus1.log").write_text("eski kayıt")

    def kaynak(self, surum, tavir="iyi", govde=None):
        k = Path(tempfile.mkdtemp(dir=self.g))
        (k / "static").mkdir()
        (k / "zifyr.py").write_text(govde if govde is not None else SAHTE % tavir)
        shutil.copy(baslat.__file__, k / "baslat.py")
        (k / "static" / "x.js").write_text("// " + surum)
        (k / "config.json").write_text('{"fabrika": 1}')
        (k / "surum.json").write_text(json.dumps({"surum": surum, "kart_en_az": "0.2.0"}))
        return k

    def paket(self, surum="0.5.0", tavir="iyi", anahtar="imza", govde=None):
        k = self.kaynak(surum, tavir, govde)
        y = k.with_suffix(".zfr")
        y.write_bytes(pk.paketle(k, ["zifyr.py", "baslat.py", "static/x.js", "config.json", "surum.json"], self.g / f"{anahtar}.pem", "not"))
        return y

    def ac(self, sn=20, saglik=None):
        """Başlatıcı gerçekten çalışır (sahte yazılımla)."""
        kod = f"import sys; sys.path.insert(0, {str(self.kok)!r}); import baslat; " + \
              (f"baslat.dene.__defaults__ = ({saglik},); " if saglik else "") + "sys.exit(baslat.main([]))"
        return subprocess.run([sys.executable, "-B", "-c", kod], capture_output=True, text=True, timeout=sn)

    def durum(self):
        return json.loads((self.kok / "durum.json").read_text())


class Imza(Temel):
    def ret(self, yol, parca):
        once = self.durum()
        with self.assertRaisesRegex(g.Ret, parca):
            g.kur(self.kok, yol)
        self.assertEqual(self.durum(), once)
        self.assertFalse((self.kok / "b").exists())

    def test_baska_anahtar(self):
        self.ret(self.paket(anahtar="baska"), "İmza doğrulanamadı")

    def test_her_bolgede_bozulma(self):
        ham = self.paket().read_bytes()
        n = int.from_bytes(ham[16:20], "big")
        for yer in (0, 17, 25, 20 + n + 3, 20 + n + 64 + 10, len(ham) - 1):
            with self.subTest(yer=yer):
                b = bytearray(ham)
                b[yer] ^= 1
                y = self.g / "bozuk.zfr"
                y.write_bytes(b)
                self.ret(y, ".")

    def test_yarim_ve_uzamis_dosya(self):
        ham = self.paket().read_bytes()
        for kes in (0, 10, 18, 200, len(ham) // 2, len(ham) - 1):
            (self.g / "y.zfr").write_bytes(ham[:kes])
            self.ret(self.g / "y.zfr", ".")
        (self.g / "y.zfr").write_bytes(ham + b"x")
        self.ret(self.g / "y.zfr", "bozuk")

    def test_anahtar_yoksa_kapali(self):
        (self.kok / "anahtar.pem").unlink()
        self.ret(self.paket(), "imza anahtarı yok")

    def test_eski_ve_ayni_surum(self):
        self.ret(self.paket("0.4.0"), "daha yeni")
        self.ret(self.paket("0.3.9"), "daha yeni")

    def test_imzali_ama_kotu_arsiv(self):
        """İmzalayanın bilgisayarı hata yapsa bile klasör dışına dosya, bağlantı ya da fazladan dosya açılmaz."""
        def tar(uyeler):
            h = io.BytesIO()
            with gzip.GzipFile(fileobj=h, mode="wb") as z, tarfile.open(fileobj=z, mode="w") as t:
                for m, v in uyeler:
                    m.size = len(v)
                    t.addfile(m, io.BytesIO(v))
            return h.getvalue()
        iyi = {"zifyr.py": b"x=1\n", "surum.json": b'{"surum":"0.5.0","kart_en_az":"0.2.0"}'}
        bag = tarfile.TarInfo("zifyr.py")
        bag.type, bag.linkname = tarfile.SYMTYPE, "/etc/passwd"
        for ek in ([(tarfile.TarInfo("../kacak.py"), b"")], [(tarfile.TarInfo("/tmp/kacak.py"), b"")], [(tarfile.TarInfo("ek.py"), b"")]):
            yuk = tar([(tarfile.TarInfo(a), v) for a, v in iyi.items()] + ek)
            self.ret(self._sar(iyi, yuk), "beklenmeyen")
        self.ret(self._sar(iyi, tar([(bag, b"")])), "beklenmeyen")
        self.ret(self._sar({**iyi, "../kacak.py": b""}, tar([])), "geçersiz")
        self.ret(self._sar({**iyi, "config.json": b"{}"}, tar([])), "geçersiz")

    def _sar(self, dosyalar, yuk):
        b = {"urun": g.URUN, "surum": "0.5.0", "kart_en_az": "0.2.0", "boy": len(yuk), "yuk": hashlib.sha256(yuk).hexdigest(),
             "dosyalar": {a: hashlib.sha256(v).hexdigest() for a, v in dosyalar.items()}}
        y = self.g / "kotu.zfr"
        y.write_bytes(pk.sar(json.dumps(b).encode(), yuk, self.g / "imza.pem"))
        return y


class Kurulum(Temel):
    def test_basarili_guncelleme_ayarlari_korur(self):
        g.kur(self.kok, self.paket())
        r = self.ac()
        self.assertEqual(r.returncode, 0, r.stderr)
        d = self.durum()
        self.assertEqual((d["aktif"], d["deneme"], d["sonuc"]["ne"]), ("b", None, "kuruldu"))
        self.assertEqual((self.kok / "b" / "config.json").read_text(), '{"benim": 1}')
        self.assertEqual((self.kok / "b" / "kayit" / "surus1.log").read_text(), "eski kayıt")
        self.assertEqual(json.loads((self.kok / "b" / "config.varsayilan.json").read_text()), {"fabrika": 1})
        self.assertEqual(g.onceki(self.kok), "0.4.0")

    def test_elektrik_kurulumun_her_adiminda_kesilir(self):
        p = self.paket()
        for adim in ("basladi", "acildi", "yazildi", "silindi", "yerlesti", "bitti"):
            with self.subTest(adim):
                def kes(ad, adim=adim):
                    if ad == adim:
                        raise Kesinti
                with self.assertRaises(Kesinti):
                    g.kur(self.kok, p, adim=kes)
                r = self.ac()
                self.assertEqual(r.returncode, 0, r.stderr)
                acilan = (self.kok / "acilan.txt").read_text().split()[-1]
                self.assertEqual(acilan, "bd" if adim == "bitti" else "a")
        self.assertEqual((self.kok / "b" / "config.json").read_text(), '{"benim": 1}')

    def test_sinavi_gecemeyen_geri_doner(self):
        for tavir, saglik in (("coker", None), ("kotu", None), ("donar", 1.0)):
            with self.subTest(tavir):
                g.kur(self.kok, self.paket(tavir=tavir))
                r = self.ac(saglik=saglik)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual((self.kok / "acilan.txt").read_text().split()[-2:], ["bd", "a"])
                d = self.durum()
                self.assertEqual((d["aktif"], d["deneme"], d["sonuc"]["ne"]), ("a", None, "geri"))
                self.assertEqual((self.kok / "a" / "config.json").read_text(), '{"benim": 1}')
                self.assertTrue((self.kok / "a" / "deneme_kaydi.txt").exists())

    def test_her_denemede_elektrik_kesilirse_haklar_biter(self):
        g.kur(self.kok, self.paket())
        for _ in range(baslat.HAK):
            d, deneme = baslat.hazirla(self.kok)             # hak diske yazıldı, sonra elektrik gitti
            self.assertTrue(deneme)
        self.ac()
        self.assertEqual((self.kok / "acilan.txt").read_text().split(), ["a"])
        self.assertEqual(self.durum()["sonuc"]["ne"], "geri")

    def test_diskte_bozulan_yeni_surum_acilmaz(self):
        for bozan in (lambda p: p.write_text("x = ("), lambda p: p.unlink(), lambda p: p.write_bytes(b"")):
            g.kur(self.kok, self.paket())
            bozan(self.kok / "b" / "zifyr.py")
            self.ac()
            self.assertEqual((self.kok / "acilan.txt").read_text().split()[-1], "a")
            self.assertEqual(self.durum()["sonuc"]["ne"], "geri")

    def test_durum_kaydi_bozulursa_onayli_surum_acilir(self):
        for ham in (b"", b"{", b"[]", b'{"aktif":"z"}', None):
            if ham is None:
                (self.kok / "durum.json").unlink()
            else:
                (self.kok / "durum.json").write_bytes(ham)
            self.assertEqual(self.ac().returncode, 0)
            self.assertEqual((self.kok / "acilan.txt").read_text().split()[-1], "a")

    def test_calisan_surum_bozulursa_yedek_acilir(self):
        g.kur(self.kok, self.paket())
        self.ac()
        (self.kok / "b" / "zifyr.py").unlink()
        self.ac()
        self.assertEqual((self.durum()["aktif"], self.durum()["sonuc"]["ne"]), ("a", "yedek"))

    def test_elle_geri_donus_yeni_ayarlari_tasir(self):
        g.kur(self.kok, self.paket())
        self.ac()
        (self.kok / "b" / "config.json").write_text('{"benim": 2}')
        self.assertEqual(g.oncekine_don(self.kok), "0.4.0")
        self.ac()
        self.assertEqual((self.durum()["aktif"], (self.kok / "a" / "config.json").read_text()), ("a", '{"benim": 2}'))

    def test_acilmayan_kod_kurulmaz(self):
        with self.assertRaisesRegex(g.Ret, "açılamıyor"):
            g.kur(self.kok, self.paket(govde="x = ("))
        self.assertIsNone(self.durum()["deneme"])

    def test_atolye_komutu_deneme_hakki_harcamaz(self):
        g.kur(self.kok, self.paket())
        once = self.durum()
        for k in ("--check", "--guc-kes", "--olc", "--yaz=v_full_mps=9", "--center-servo", "--calibrate-esc"):
            subprocess.run([sys.executable, "-B", str(self.kok / "baslat.py"), k], capture_output=True, timeout=20)
        self.assertEqual(self.durum(), once)
        self.assertEqual(set((self.kok / "acilan.txt").read_text().split()), {"a"})

    def test_yarim_kalan_onay_yazisi(self):
        """Onay işareti yazıldı, durum yazılamadan elektrik gitti: yeni sürüm bir daha sınanır, araç açılır."""
        g.kur(self.kok, self.paket())
        d, _ = baslat.hazirla(self.kok)
        baslat.yaz(self.kok / "b" / baslat.ONAY, {"sira": 2})
        self.assertEqual(self.ac().returncode, 0)
        self.assertEqual(self.durum()["aktif"], "b")

    def test_paket_betigi_depodaki_anahtari_reddeder(self):
        y = g.HERE / "_gecici_test.pem"
        r = subprocess.run([sys.executable, "-B", str(g.HERE / "tools" / "paket.py"), "--anahtar", str(y), "--cikti", str(self.g / "c.zfr")], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("deponun içinde", r.stderr)


if __name__ == "__main__":
    unittest.main()
