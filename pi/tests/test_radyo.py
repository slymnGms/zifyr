# -*- coding: utf-8 -*-
"""Cepteki STOP düğmesi ve ön kart radyosu, uçtan uca (../kapisma.md § 2 ve 3).

Zincir: gerçek düğme ve kutu yazılımı (kutular/masaustu/kutu_sim.cpp) → hava → ön kart → CAN → ZoneLink → sürüş kilidi. Ön kart iki
türlüdür ve aynı senaryolar ikisinde de koşar: benzetimin Python eşi (radyo.SimKart) ve karta yüklenecek C++ çekirdek (bolge_sim.cpp).
Gerçek radyo, menzil ve kart burada sınanmaz. Derleyici yoksa C++ isteyen testler atlanır.
Çalıştır:  python3 -m unittest tests.test_radyo"""
import json
import os
import random
import shutil
import stat
import subprocess
import tempfile
import unittest

from tests.ortak import BOLGE, Kurulum, Saat, ayar, zifyr
from tests.test_can_cekirdek import CXX, CekirdekBus

bm = zifyr()
import radyo                                                 # noqa: E402

KUTULAR = os.path.join(BOLGE, "..", "..", "kutular", "masaustu")
ARAC, BASKA = bytes(range(1, 17)), bytes(range(101, 117))
_derle = {}


def derle(kaynak):
    """Süreç başına bir kez derler."""
    if kaynak not in _derle:
        d = tempfile.mkdtemp(prefix="radyo_")
        unittest.addModuleCleanup(shutil.rmtree, d, ignore_errors=True)
        o = _derle[kaynak] = os.path.join(d, "sim")
        r = subprocess.run([CXX, "-std=c++11", "-Wall", "-Wextra", "-Werror", "-O1", "-I" + os.path.join(BOLGE, "src"), "-o", o, kaynak], capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(r.stderr)
    return _derle[kaynak]


def tearDownModule():
    _derle.clear()


class Kutu:
    """Gerçek kutu yazılımı ayrı süreçte. Saati sıfırdan başlar."""

    def __init__(self, tur, anahtar=None, kimlik=77, acilis=1):
        self.p = subprocess.Popen([derle(os.path.join(KUTULAR, "kutu_sim.cpp")), tur], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.ms, self.cikan = 0, []
        if anahtar:
            self.esle(anahtar, kimlik, acilis)

    def esle(self, anahtar, kimlik=77, acilis=1):
        assert self(f"E {radyo.esle_satiri(anahtar).decode().strip()} {kimlik} {acilis}") == ["TAMAM"]

    def __call__(self, satir):
        self.p.stdin.write(satir + "\n")
        self.p.stdin.flush()
        out = []
        while (s := self.p.stdout.readline().rstrip("\n")) != ".":
            if s.startswith("A "):
                self.cikan.append(bytes.fromhex(s[2:]))
            elif s:
                out.append(s)
            elif self.p.poll() is not None:
                raise RuntimeError("kutu_sim kapandı")
        return out

    def adim(self, ms):
        self.ms += ms
        self(f"T {self.ms}")
        o, self.cikan = self.cikan, []
        return o

    def kapat(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            self.p.wait(2)
        self.p.stdout.close()


class _Bus(CekirdekBus):
    def _cmd(self, satir):
        o = super()._cmd(satir)
        self.hava = getattr(self, "hava", [])
        self.hava += [bytes.fromhex(s.split(" ")[2]) for s in o if s.startswith("A ")]
        return [s for s in o if not s.startswith("A ")]


class PyKart:
    """Benzetimin ön kartı."""

    def __init__(self, t):
        self.k = Kurulum()
        self.saat, self.link, self.f, self.hava = self.k.saat, self.k.link, self.k.zones["F"], []
        self.f.radyo = radyo.SimKart(5, self.hava.append)
        self.f.paired, self.f.t_hello = False, -1.0

    def tick(self, now):
        self.k.bus.tick(now)

    def al(self, p):
        self.f.radyo.havadan(p)

    def durdu(self):
        return self.f.state == bm.ZS_ESTOP


class CKart:
    """Karta yüklenecek çekirdek."""

    def __init__(self, t):
        _, cfg = ayar()
        self.saat = Saat()
        self.bus = _Bus(derle(os.path.join(BOLGE, "masaustu", "bolge_sim.cpp")), self.saat.t)
        t.addCleanup(self.bus.close)
        self.bus._cmd("Y 5")
        self.link = bm.ZoneLink(cfg, bm.LightShow(cfg).lens, bus=self.bus, clock=self.saat, thread=False)
        self.link.set_state(armed=True)
        self.tick = self.bus.tick

    @property
    def hava(self):
        return self.bus.hava

    def al(self, p):
        self.bus._cmd("H " + p.hex())

    def durdu(self):
        return self.bus.durum()["F"]["state"] == bm.ZS_ESTOP


class Zincir:
    KART = None

    def kur(self, kip, anahtar=ARAC, dugme=True):
        d = tempfile.mkdtemp(prefix="radyo_")
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        self.k = self.KART(self)
        self.a = radyo.Anahtarlar(os.path.join(d, "radyo.json"))
        self.a.yaz(arac=ARAC.hex(), kip=kip)
        self.link = self.k.link
        self.b = self.link.radyo = radyo.Baglanti(self.a, bm.crc16)
        self.d = Kutu("stop", anahtar) if dugme else None
        if self.d:
            self.addCleanup(self.d.kapat)
        self.kopuk, self.kayip, self.zar, self.duyulan = False, 0.0, random.Random(4), []
        self.ilerle(1.6)
        return self

    def _hava(self, ms):
        gecti = lambda: not self.kopuk and self.zar.random() >= self.kayip                    # noqa: E731
        giden = self.d.adim(ms) if self.d else []
        for p in giden:
            self.duyulan.append(p)
            if gecti():
                self.k.al(p)
        for p in list(self.k.hava):
            if self.d and gecti():
                self.d("H " + p.hex())
        self.k.hava.clear()

    def ilerle(self, sn, pi=True):
        for _ in range(int(round(sn / 0.01))):
            self.k.saat.t += 0.01
            self.link.step(self.k.saat.t) if pi else self.k.tick(self.k.saat.t)
            self._hava(10)

    def nedenler(self):
        return [e["extra"] for e in self.link.pop_events() if e["input"] == "estop"]

    # ---- senaryolar ----
    def test_basinca_durur_birakinca_kendisi_yurumez(self):
        self.kur(radyo.SK_DUGME)
        self.assertEqual(self.link.drive_lock(), [])
        self.assertTrue(self.b.dugme(self.k.saat())["duyuluyor"])
        self.d("B 1")
        self.ilerle(0.15)
        self.assertTrue(self.link.estop and self.k.durdu())
        self.assertEqual(self.nedenler()[0], radyo.ESTOP_RADYO)
        self.assertIn("cepteki STOP düğmesi basılı", self.link.drive_lock())
        self.d("B 0")
        self.ilerle(1.0)
        self.assertTrue(self.link.estop and self.k.durdu())          # bırakmak kilidi açmaz
        self.assertEqual(self.link.drive_lock(), ["acil durdurma"])
        self.link.clear_estop()
        self.ilerle(0.3)
        self.assertEqual((self.link.drive_lock(), self.k.durdu()), ([], False))

    def test_basiliyken_kilit_acilmaz(self):
        self.kur(radyo.SK_DUGME)
        self.d("B 1")
        self.ilerle(0.2)
        self.link.clear_estop()
        self.ilerle(0.5)
        self.assertTrue(self.link.estop and self.k.durdu())

    def test_pi_cokmusken_de_durur(self):
        self.kur(radyo.SK_DUGME)
        self.ilerle(0.2, pi=False)
        self.assertFalse(self.k.durdu())
        self.d("B 1")
        self.ilerle(0.15, pi=False)
        self.assertTrue(self.k.durdu())

    def test_sinyal_kesilince(self):
        for kip, durur in ((radyo.SK_DUGME, False), (radyo.SK_SINYAL, True)):
            with self.subTest(kip=kip):
                self.kur(kip)
                self.assertEqual(self.link.drive_lock(), [])
                self.kopuk = True
                self.ilerle(0.8)
                self.assertFalse(self.link.estop)
                self.ilerle(0.9)
                self.assertEqual(self.link.estop, durur)
                self.assertFalse(self.b.dugme(self.k.saat())["duyuluyor"])
                if durur:
                    self.assertEqual(self.nedenler()[0], radyo.ESTOP_KESIK)
                    self.link.clear_estop()
                    self.ilerle(0.5)
                    self.assertTrue(self.link.estop)                 # sinyal dönmeden açılmaz
                    self.kopuk = False
                    self.ilerle(0.6)
                    self.link.clear_estop()
                    self.ilerle(0.3)
                self.assertEqual(self.link.drive_lock(), [])

    def test_kapali_kipte_dugme_etkisiz(self):
        self.kur(radyo.SK_KAPALI)
        self.d("B 1")
        self.ilerle(0.5)
        self.assertEqual((self.link.estop, self.link.drive_lock()), (False, []))

    def test_baskasinin_dugmesi_ve_saha_anahtari_durduramaz(self):
        self.kur(radyo.SK_DUGME, anahtar=BASKA)
        self.d("B 1")
        self.ilerle(0.4)
        self.assertGreater(len(self.duyulan), 5)                     # gerçekten yayın yapıldı
        v = radyo.Verici(900, 99)
        for _ in range(5):
            self.k.al(v(self.a.saha, radyo.RT_STOP, bytes([1, 0, 0, 0, 1])))
            self.ilerle(0.05)
        self.assertEqual((self.link.estop, self.link.drive_lock()), (False, []))

    def test_eski_paket_ve_bozuk_paket(self):
        self.kur(radyo.SK_SINYAL)
        burada = list(self.duyulan)[-5:]
        self.kopuk = True
        for _ in range(17):                                          # kaydedilmiş "buradayım" sinyali ayakta tutamaz
            for p in burada:
                self.k.al(p)
            self.ilerle(0.1)
        self.assertTrue(self.link.estop)
        self.kur(radyo.SK_DUGME)
        self.d("B 1")
        self.kopuk = True
        self.ilerle(0.1)
        basildi = self.duyulan[-1]
        for i in (1, 4, 12, 16, 24):                                 # tek biti değişen paket geçmez
            q = bytearray(basildi)
            q[i] ^= 1
            self.k.al(bytes(q))
        self.k.al(basildi[:-1])
        self.ilerle(0.1)
        self.assertFalse(self.link.estop)
        self.k.al(basildi)
        self.ilerle(0.05)
        self.assertTrue(self.link.estop)
        self.ilerle(0.7)
        self.link.clear_estop()
        self.ilerle(0.2)
        self.k.al(basildi)                                           # aynı paket ikinci kez
        self.ilerle(0.2)
        self.assertFalse(self.link.estop)

    def test_gec_gelen_paket(self):
        """Sırası yeni ama yanıtladığı davet eski: "buradayım" sayılmaz, basılı düğmeyi bırakılmış göstermez. "Basıldı" ise yine durdurur."""
        self.kur(radyo.SK_SINYAL)
        eski = radyo.coz(ARAC, self.duyulan[-1])[3][:4]
        self.ilerle(2.0)
        self.d("B 1")
        self.ilerle(0.2)
        self.assertTrue(self.b.dugme(self.k.saat())["basili"])
        self.kopuk = True
        self.k.al(radyo.paket(ARAC, radyo.RT_STOP, 77, 1, 50000, eski + b"\0"))
        self.ilerle(0.05)
        self.assertTrue(self.b.dugme(self.k.saat())["basili"])
        self.ilerle(1.5)
        for i in range(5):
            self.k.al(radyo.paket(ARAC, radyo.RT_STOP, 77, 1, 50001 + i, eski + b"\0"))
            self.ilerle(0.1)
        self.assertFalse(self.b.dugme(self.k.saat())["duyuluyor"])
        self.kur(radyo.SK_DUGME)
        self.k.al(radyo.paket(ARAC, radyo.RT_STOP, 77, 1, 50000, bytes(4) + b"\1"))
        self.ilerle(0.05)
        self.assertTrue(self.link.estop)

    def test_paketlerin_yarisi_kaybolsa_da(self):
        self.kur(radyo.SK_SINYAL)
        self.kayip = 0.5
        self.ilerle(4.0)
        self.assertFalse(self.link.estop)                            # kayıp, kopuk sanılmaz
        self.d("B 1")
        self.ilerle(0.3)
        self.assertTrue(self.link.estop)

    def test_yeni_dugme_eskisini_gecersiz_kilar(self):
        self.kur(radyo.SK_DUGME)
        self.a.yaz(arac=BASKA.hex())
        self.ilerle(1.0)
        self.assertEqual(self.link.drive_lock(), [])
        self.d("B 1")
        self.ilerle(0.4)
        self.assertFalse(self.link.estop)
        self.d("B 0")
        self.d.esle(BASKA, acilis=2)
        self.d("B 1")
        self.ilerle(0.3)
        self.assertTrue(self.link.estop)

    def test_pil_dusuk_ve_durum_ayni_okunur(self):
        self.kur(radyo.SK_DUGME)
        q = self.b.dugme(self.k.saat())
        self.assertEqual((q["kip"], q["esli"], q["kart"], q["duyuluyor"], q["basili"], q["kesik"], q["pil"]), (1, True, True, True, False, False, False))
        taze = int.from_bytes(radyo.coz(ARAC, self.duyulan[-1])[3][:4], "little")
        self.k.al(radyo.paket(ARAC, radyo.RT_STOP, 77, 1, 60000, taze.to_bytes(4, "little") + b"\2"))
        self.ilerle(0.05)
        self.assertTrue(self.b.dugme(self.k.saat())["pil"])

    def test_arac_haberi_saha_anahtariyla_cikar_ve_pi_susunca_kesilir(self):
        self.kur(radyo.SK_KAPALI, dugme=False)
        gelen = []
        for _ in range(20):
            self.b.yay(radyo.RT_ARAC, [40, 4, 0, 3, 9])
            self.k.saat.t += 0.05
            self.link.step(self.k.saat.t)
            gelen += self.k.hava
            self.k.hava.clear()
        q = [radyo.coz(self.a.saha, p) for p in gelen]
        self.assertTrue(8 <= len(q) <= 12 and all(q))
        self.assertEqual({(x[0], x[1], x[3]) for x in q}, {(radyo.RT_ARAC, self.a.v["kimlik"], bytes([40, 4, 0, 3, 9]))})
        for _ in range(200):
            self.k.saat.t += 0.01
            self.k.tick(self.k.saat.t)
        self.assertLessEqual(len(self.k.hava), 7)                    # 0,6 sn sonra susar

    def test_gelen_haber_bir_kez_okunur(self):
        self.kur(radyo.SK_KAPALI, dugme=False)
        p = radyo.Verici(1 + self.a.v["kimlik"] % 65535, 3)(self.a.saha, radyo.RT_KAPI, [7, 1, 2, 3, 4])
        for _ in range(3):
            self.k.al(p)
            self.ilerle(0.05)
        self.k.al(radyo.Verici(5, 3)(radyo.saha_anahtari("A" * 16), radyo.RT_KAPI, [8, 1, 2, 3, 4]))      # başka oyun kodu
        self.ilerle(0.1)
        self.assertEqual([(t, y) for _, t, _, y in self.b.olay], [(radyo.RT_KAPI, bytes([7, 1, 2, 3, 4]))])


@unittest.skipUnless(CXX, "C++ derleyicisi yok")
class BenzetimKarti(Zincir, unittest.TestCase):
    KART = PyKart


@unittest.skipUnless(CXX, "C++ derleyicisi yok")
class GercekCekirdek(Zincir, unittest.TestCase):
    KART = CKart


class KartYok(unittest.TestCase):
    """STOP isteniyor ama onu dinleyen yok: araç yürümez."""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="radyo_")
        self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)
        self.yol = os.path.join(self.d, "radyo.json")

    def test_radyosuz_kart(self):
        k = Kurulum()
        a = radyo.Anahtarlar(self.yol)
        k.link.radyo = radyo.Baglanti(a, bm.crc16)
        k.ilerle(1.0)
        self.assertEqual(k.link.drive_lock(), [])
        a.yaz(arac=ARAC.hex(), kip=radyo.SK_DUGME)
        k.ilerle(1.0)
        self.assertEqual(k.link.drive_lock(), ["kablosuz STOP çalışmıyor (ön kart yanıt vermiyor)"])

    def test_kart_susunca(self):
        k = Kurulum()
        f = k.zones["F"]
        f.radyo = radyo.SimKart(5)
        f.paired, f.t_hello = False, -1.0
        a = radyo.Anahtarlar(self.yol)
        a.yaz(arac=ARAC.hex(), kip=radyo.SK_DUGME)
        k.link.radyo = radyo.Baglanti(a, bm.crc16)
        k.ilerle(1.5)
        self.assertEqual(k.link.drive_lock(), [])
        k.ilerle(0.0)
        k.saat.t += radyo.Baglanti.BAYAT_S + 0.1
        self.assertIn("kablosuz STOP çalışmıyor (ön kart yanıt vermiyor)", k.link.drive_lock())

    def test_anahtar_dosyasi(self):
        a = radyo.Anahtarlar(self.yol)
        self.assertEqual(stat.S_IMODE(os.stat(self.yol).st_mode), 0o600)
        a.yaz(arac=ARAC.hex(), kip=2)
        self.assertEqual(stat.S_IMODE(os.stat(self.yol).st_mode), 0o600)
        self.assertEqual(radyo.Anahtarlar(self.yol).v, a.v)
        iyi = dict(a.v)
        for bozuk in ("", "[]", "{}", json.dumps({**iyi, "kip": 3}), json.dumps({**iyi, "arac": "", "kip": 1}), json.dumps({**iyi, "arac": "zz"}),
                      json.dumps({**iyi, "kimlik": 0}), json.dumps({**iyi, "saha": "abc"})):
            with open(self.yol, "w") as f:
                f.write(bozuk)
            b = radyo.Anahtarlar(self.yol)
            self.assertTrue(b.bozuk, bozuk)
            self.assertIn("yeniden eşleştir", radyo.Baglanti(b, bm.crc16).kilit(0.0))      # kip bilinmiyor: yürümez
        b.yaz(arac=ARAC.hex(), kip=1)
        self.assertFalse(b.bozuk or radyo.Anahtarlar(self.yol).bozuk)

    def test_ozet_ve_kod(self):
        self.assertEqual(radyo.siphash(bytes(range(16)), bytes(range(15))), 0xA129CA6149BE45E5)      # SipHash makalesinin örneği
        k = radyo.saha_kodu()
        self.assertEqual(radyo.kod_duzelt(f" {k[:4].lower()}-{k[4:8]} {k[8:]}"), k)
        for x in ("", k[:-1], k + "A", "0" * 16, None):
            self.assertIsNone(radyo.kod_duzelt(x), x)
        self.assertNotEqual(radyo.saha_anahtari(k), radyo.saha_anahtari("A" * 16))

    def test_iki_surec_ayni_havada(self):
        a, b = radyo.HavaUdp(48310), radyo.HavaUdp(48310)
        self.addCleanup(a.kapat)
        self.addCleanup(b.kapat)
        self.assertNotEqual(a.kapi, b.kapi)
        a.yay(b"selam")
        self.assertEqual((b.oku(), a.oku()), ([b"selam"], []))


class SeriKutu:
    """USB'ye takılı aygıt: kutu.ino'nun satır konuşması."""

    def __init__(self, tanit, tamam=True):
        self.tanit, self.tamam, self.gelen, self.yanit, self.acik = tanit, tamam, [], [], True

    def write(self, b):
        self.gelen.append(b)
        if b.strip() == b"?":
            self.yanit += [b"boot...\r\n", self.tanit]
        elif b.startswith(b"ESLE "):
            self.yanit.append(b"TAMAM\r\n" if self.tamam else b"OLMADI\r\n")

    def readline(self):
        return self.yanit.pop(0) if self.yanit else b""

    def close(self):
        self.acik = False


class Esleme(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp(prefix="radyo_")
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        self.a = radyo.Anahtarlar(os.path.join(d, "radyo.json"))
        t = iter(range(10 ** 6))
        self.saat = lambda: next(t) * 0.05

    def esle(self, *kutular):
        return radyo.kutu_esle(range(len(kutular)), lambda i: kutular[i], self.a, ARAC, saat=self.saat)

    def test_dogru_anahtar_dogru_kutuya(self):
        for tur, anahtar in (("stop", ARAC), ("hedef", self.a.saha), ("kapi", self.a.saha), ("isik", self.a.saha)):
            k = SeriKutu(f"ZIFYR-KUTU {tur} 321 bos\r\n".encode())
            self.assertEqual(self.esle(k), (tur, 321))
            self.assertEqual(k.gelen[-1], radyo.esle_satiri(anahtar))
            self.assertFalse(k.acik)

    def test_kutu_olmayan_aygita_anahtar_gitmez(self):
        yabanci, kutu = SeriKutu(b"$GNGGA,1,2,3\r\n"), SeriKutu(b"ZIFYR-KUTU stop 5 esli\r\n")
        self.assertEqual(self.esle(yabanci, kutu), ("stop", 5))
        self.assertEqual(yabanci.gelen, [b"\n?\n"])
        self.assertFalse(yabanci.acik)

    def test_hatalar(self):
        for kutular, soz in (((), "bulunamadı"), ((SeriKutu(b"ZIFYR-KUTU stop 5 radyo-yok\r\n"),), "radyosu"), ((SeriKutu(b"ZIFYR-KUTU stop 5 bos\r\n", tamam=False),), "kaydedemedi")):
            with self.assertRaisesRegex(radyo.KutuYok, soz):
                self.esle(*kutular)
            self.assertFalse(any(k.acik for k in kutular))

    @unittest.skipUnless(CXX, "C++ derleyicisi yok")
    def test_satiri_gercek_kutu_anlar(self):
        k = Kutu("hedef", ARAC, 321, 9)
        self.addCleanup(k.kapat)
        q = radyo.coz(ARAC, k.adim(20)[0])
        self.assertEqual((q[0], q[1], q[2][0]), (radyo.RT_KUTU, 321, 9))
        self.assertEqual(k("E ESLE " + "0" * 32 + " 6 1 1"), ["OLMADI"])


if __name__ == "__main__":
    unittest.main()
