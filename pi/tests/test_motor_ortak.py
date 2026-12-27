# -*- coding: utf-8 -*-
"""V8'in dört eşi (Python, JavaScript, Swift, C#) aynı sürüşte aynı devri ve aynı sesi verir. Derleyicisi olmayan dil atlanır; numpy ister.
Aynı testte sesin kendisi de ölçülür: çıt, düzey, tekrar, küçük hoparlör, işlem yükü. Ölçüler ses.olc'tadır, kulakla dinleme yerine geçmez."""
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

try:
    import numpy as np
    import v8_ses
    from tools import motor_tablo
except ImportError:
    np = None
from devir import Devir
from tests.motor_surus import VMAX, surus
from vites import PAKET

PI = Path(__file__).resolve().parent.parent
KOK, N, HZ = PI.parent, 256, 22050
V8 = [a for a, p in PAKET.items() if "oranlar" in p]
IOS = KOK / "simulasyon/uygulama/ios/Zifyr/MotorSesi.swift"


def girdi():
    L = [(g, v, VMAX, int(f), 0, 1, k) for _, g, v, k, f in surus(N / HZ)]
    return L + [(1.0 if i < 120 else 0.0, 0.0, VMAX, 0, 1, 1, 0.0) for i in range(300)]      # sonunda boşta gaz


@unittest.skipUnless(np is not None, "numpy yok")
class Ortak(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yer = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.yer, True)
        cls.g = girdi()
        (cls.yer / "girdi").write_text("\n".join(" ".join(repr(x) for x in s) for s in cls.g))
        cls.py, cls.dev = {}, {}
        for ad in V8:
            for c in (0, 1):
                d, m, y, A, D = Devir(PAKET[ad]), v8_ses.V8Ses(ad, c), v8_ses.YolSes(), [], []
                for g, v, vm, f, b, vi, k in cls.g:
                    d.adim(N / HZ, g, v, vm, True, bool(vi), bool(f), bool(b))
                    A.append(m.al(N, d.devir, d.yuk, d.ates) + 0.4 * y.al(N, v / 8, k))
                    D.append((d.devir, d.yuk, d.no, d.ates))
                cls.py[ad, c], cls.dev[ad] = np.concatenate(A), np.array(D, dtype=float)

    def es(self, dil, komut):
        for i, ad in enumerate(V8):
            c = (i + 1) % 2
            r = subprocess.run([*komut, str(v8_ses.YER), str(self.yer / "girdi"), ad, str(c), str(self.yer / "cikti")], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr[-800:])
            dev = np.array([[float(x) for x in s.split()] for s in r.stdout.strip().split("\n")])
            np.testing.assert_allclose(dev, self.dev[ad], rtol=1e-6, atol=1e-6, err_msg=f"{dil} {ad} devir")
            x = np.frombuffer((self.yer / "cikti").read_bytes(), dtype="<f4")
            self.assertLess(float(np.max(np.abs(x - self.py[ad, c]))), 2e-3, f"{dil} {ad} ses")
            print(f"{dil} {ad}: en büyük fark {np.max(np.abs(x - self.py[ad, c])):.1e}, işlemci %{100 * float(r.stderr.strip().split()[-1]):.2f}")

    @unittest.skipUnless(shutil.which("node"), "node yok")
    def test_javascript(self):
        self.es("JavaScript", ["node", str(PI / "tests/motor_ortak.mjs")])

    @unittest.skipUnless(shutil.which("swiftc") and IOS.exists(), "swiftc ya da iPhone uygulaması yok")
    def test_swift(self):
        subprocess.run(["swiftc", "-O", "-parse-as-library", "-o", str(self.yer / "swift"), str(IOS), str(PI / "tests/motor_ortak.swift")], check=True, capture_output=True)
        self.es("Swift", [str(self.yer / "swift")])

    @unittest.skipUnless((KOK / "simulasyon/unity").is_dir() and shutil.which("dotnet"), "dotnet yok")
    def test_csharp(self):
        kop = self.yer / "cs"
        shutil.copytree(PI / "tests/motor_cs", kop)          # obj ve bin depoya yazılmasın
        r = subprocess.run(["dotnet", "build", str(kop / "motor.csproj"), "-c", "Release", "-o", str(kop / "cik"), f"-p:Kok={KOK}", "-v", "q", "--nologo"], capture_output=True, text=True,
                           env={**os.environ, "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1"})
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        self.es("C#", ["dotnet", str(kop / "cik/motor.dll")])

    def test_tablo_guncel(self):
        self.assertTrue(motor_tablo.ayni(v8_ses.YER.read_bytes(), motor_tablo.yap()), "python3 -B tools/motor_tablo.py")

    # ---- sesin kendisi ----
    def bolum(self, ad, c, a, b):
        return self.py[ad, c][int(a * HZ):int(b * HZ)]

    def test_sinir_ve_sonlu(self):
        for x in self.py.values():
            self.assertTrue(np.all(np.isfinite(x)))
        for ad in V8:
            m = v8_ses.V8Ses(ad)
            x = np.concatenate([m.al(N, PAKET[ad]["sinir"], 1.0, 1) for _ in range(200)])
            self.assertLessEqual(float(np.max(np.abs(x))), v8_ses.TAVAN)

    def test_blok_sinirinda_ve_vites_gecisinde_cit_yok(self):
        """Blok sınırındaki adımlar öbür adımlardan büyük değil; bütün sürüşte tek örnekte sıçrama yok."""
        for (ad, c), x in self.py.items():
            f = np.abs(np.diff(x, 2))
            sinir = np.concatenate([f[N - 2::N], f[N - 1::N]])
            self.assertLess(float(np.mean(sinir)), 1.15 * float(np.mean(f)), (ad, c))
            self.assertLess(float(np.quantile(sinir, 0.999)), 1.4 * float(np.quantile(f, 0.999)), (ad, c))

    def test_devir_kayarken_perde_basamaksiz(self):
        """Sabit hızla artan devirde ateşleme aralıkları da düzgün kısalır: ses bloğa göre basamaklanmaz."""
        m, an, t0 = v8_ses.V8Ses("v8"), [], 0
        ekle = m._ekle

        def dinle(h, t, g):
            if len(h) == m.boy:
                an.append(t0 + t)
            ekle(h, t, g)
        m._ekle = dinle
        m.p = {**m.p, "gec": [0] * 8}
        m.zar.at = lambda: 0.5
        for i in range(300):
            t0 = i * N
            m.al(N, 1500 + 10 * i, 1.0, 1)
        ara = np.diff(an)
        self.assertLess(float(np.max(np.abs(np.diff(ara)[5:]))), 0.02 * float(np.max(ara)))

    def test_dongu_gibi_tekrar_etmez(self):
        """Hiçbir iki çevrim aynı değildir (eski V8 her 8 çevrimde birebir aynıydı)."""
        for ad in V8:
            m, d = v8_ses.V8Ses(ad, 0), 3000
            x = np.concatenate([m.al(N, d, 0.8, 1) for _ in range(260)])[HZ // 2:]
            n = 120 / d * HZ
            M = np.array([np.interp(np.arange(int(n)) + i * n, np.arange(len(x)), x) for i in range(int(len(x) / n) - 1)])
            en = max(np.corrcoef(M[0], y)[0, 1] for y in M[1:])
            self.assertTrue(0.7 < en < 0.9995, (ad, en))

    def test_yuk_tiniyi_degistirir(self):
        """Gazda dolu ve tiz, gazsız ince: hem düzey hem renk değişir."""
        for ad in V8:
            r = {}
            for y in (0.0, 1.0):
                m = v8_ses.V8Ses(ad, 0)
                x = np.concatenate([m.al(N, 0.6 * PAKET[ad]["sinir"], y, 1) for _ in range(200)])[HZ // 2:]
                X, f = np.abs(np.fft.rfft(x)) ** 2, np.fft.rfftfreq(len(x), 1 / HZ)
                r[y] = float(np.sqrt(np.mean(x ** 2))), float(np.sum(X * f) / np.sum(X))
            self.assertGreater(r[1.0][0], 2 * r[0.0][0], ad)
            self.assertGreater(r[1.0][1], 1.2 * r[0.0][1], ad)

    def test_kucuk_hoparlorde_pes_yok_ama_atesleme_araligi_duyulur(self):
        for ad in V8:
            d = 1500
            m = v8_ses.V8Ses(ad, 1)
            x = np.concatenate([m.al(N, d, 0.6, 1) for _ in range(260)])[HZ // 2:]
            X, f = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2, np.fft.rfftfreq(len(x), 1 / HZ)
            self.assertLess(float(X[f < 150].sum()), 0.05 * float(X.sum()), ad)
            at = d * len(m.p["sira"]) / 120                  # ateşleme sıklığı (V8'de 100 Hz): kendisi yok, katları var; kulak temeli katlardan duyar
            en, ust = 4.0, 12
            if any(m.p["kay"]):                              # aralıkları eşit olmayan motorun deseni çevrimde bir tekrar eder
                at, en, ust = d / 120, 1.5, 200
            kat = sum(X[np.abs(f - k * at) < en].sum() for k in range(2 if ust == 12 else 10, ust))
            self.assertGreater(float(kat), 0.35 * float(X.sum()), ad)

    def test_gaz_kesince_olculu_citirti(self):
        """Yüksek devirde gaz bırakılınca birkaç patlama; sokak sesinde az, sakin sürüşte hiç."""
        def say(ad, d, y0):
            m, n = v8_ses.V8Ses(ad), [0]
            ekle = m._ekle

            def dinle(h, t, g):
                n[0] += len(h) == 3307
                ekle(h, t, g)
            m._ekle = dinle
            for i in range(700):
                m.al(N, d if i < 350 else max(1500, d - 12 * (i - 350)), y0 if i < 350 else 0.0, 1)
            return n[0]
        self.assertTrue(3 <= say("v8", 5800, 1.0) <= 40, say("v8", 5800, 1.0))
        self.assertLess(say("v8_sokak", 5400, 1.0), say("v8", 5800, 1.0))
        self.assertEqual(say("v8", 2000, 0.3), 0)

    def kes(self, ad, devir=5200, once=1.2, sonra=1.2, gir=1.0, **p):
        """Tam gaz, sonra gaz kesilir. Dönüş: eklenen kısa seslerin [(uzunluk, an sn)]. Basınç dolsun diye önce once sn yük verilir."""
        m, L, t0 = v8_ses.V8Ses(ad), [], 0
        ekle = m._ekle

        def dinle(h, t, g):
            L.append((len(h), (t0 + t) / HZ - once))
            ekle(h, t, g)
        m._ekle = dinle
        for i in range(int((once + sonra) * HZ / N)):
            t0 = i * N
            m.al(N, devir, gir if t0 < once * HZ else 0.0, 1)
        return L

    def test_turbo_tu_tu_tu(self):
        """Gaz kesilince basınç geri kaçar: hemen başlar, 8–16 vuruş, gittikçe seyrekleşir. Az gazda hiç, V8'de hiç."""
        tu = [t for n, t in self.kes("s6_turbo") if n == 1102]
        self.assertTrue(8 <= len(tu) <= 16, len(tu))
        self.assertLess(tu[0], 0.05)
        self.assertGreaterEqual(tu[0], 0)
        ara = np.diff(tu)
        self.assertTrue(np.all(np.diff(ara) > 0), ara)
        self.assertTrue(0.045 < ara[0] < 0.06, ara)
        self.assertEqual([1 for n, _ in self.kes("s6_turbo", devir=1500, gir=0.3) if n == 1102], [])
        for ad in ("v8", "v10", "v8_kompresor", "s6_cift"):
            self.assertEqual([1 for n, _ in self.kes(ad) if n == 1102], [], ad)

    def test_valf_bir_kez(self):
        for ad in ("s6_cift", "b4_turbo"):
            self.assertEqual(len([1 for n, _ in self.kes(ad) if n == 5733]), 1, ad)

    def test_gaz_verince_ve_stopta_tu_biter(self):
        m, say = v8_ses.V8Ses("s6_turbo"), []
        ekle = m._ekle
        m._ekle = lambda h, t, g: (say.append(1) if len(h) == 1102 else None, ekle(h, t, g))
        for y, n in ((1.0, 100), (0.0, 12), (1.0, 4)):
            for _ in range(n):
                m.al(N, 5200, y, 1)
        once = len(say)
        for _ in range(40):
            m.al(N, 5200, 1.0, 1)
        self.assertGreater(once, 0)
        self.assertEqual(len(say), once)
        for _ in range(3):
            m.al(N, 5200, 0.0, 1)
        m.sus()
        self.assertEqual((m.tu, m.bas, m.kurulu, m.ton["islik"][2]), (0.0, 0.0, False, 0.0))

    def test_kompresor_devirle_vinlar(self):
        """Vınlamanın perdesi devirle tam orantılı; gazsız çok kısık."""
        for d in (3000, 6000):
            def tepe(y):
                m = v8_ses.V8Ses("v8_kompresor", 0)
                x = np.concatenate([m.al(N, d, y, 1) for _ in range(260)])[HZ // 2:]
                X, f = np.abs(np.fft.rfft(x * np.hanning(len(x)))) / len(x), np.fft.rfftfreq(len(x), 1 / HZ)
                i = np.abs(f - 0.42 * d) < 60
                return f[i][np.argmax(X[i])], X[i].max(), np.median(X[i])
            f, g, orta = tepe(1.0)
            self.assertLess(abs(f - 0.42 * d), 2, d)
            self.assertGreater(g, 8 * orta, d)
            self.assertLess(tepe(0.0)[1], 0.4 * g, d)

    def test_motorlar_birbirinden_ayrilir(self):
        """Rölanti, orta ve yüksek devirde bant dağılımları arasında en az 4 dB fark: iki seçenek aynı motor gibi durmasın."""
        b, o = np.geomspace(60, 9000, 25), {}
        for ad in V8:
            s, v = PAKET[ad]["sinir"], []
            for d, y in ((PAKET[ad]["rolanti"], 0.0), (0.55 * s, 1.0), (0.92 * s, 1.0)):
                m = v8_ses.V8Ses(ad, 0)
                x = np.concatenate([m.al(N, d, y, 1) for _ in range(260)])[HZ // 2:]
                X, f = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2, np.fft.rfftfreq(len(x), 1 / HZ)
                e = np.array([X[(f >= p) & (f < q)].sum() for p, q in zip(b, b[1:])])
                v.append(10 * np.log10(e / e.sum() + 1e-4))
            o[ad] = np.concatenate(v)
        for i, p in enumerate(V8):
            for q in V8[i + 1:]:
                self.assertGreater(float(np.sqrt(np.mean((o[p] - o[q]) ** 2))), 4.0, (p, q))

    def test_ad_marka_tasimaz(self):
        """Adlar motor türüdür. Marka ve model adı arayüze girmez."""
        import re
        for ad, p in PAKET.items():
            self.assertIsNone(re.search(r"supra|toyota|nissan|skyline|gt-?r|dodge|charger|viper|hellcat|subaru|jz|rb26|hemi|mustang|ferrari", f"{ad} {p['ad']} {p['alt']}", re.I), ad)

    def test_lastik_ve_ruzgar(self):
        def g(h, k):
            y = v8_ses.YolSes()
            x = np.concatenate([y.al(N, h, k) for _ in range(150)])[HZ:]
            return float(np.sqrt(np.mean(x ** 2)))
        self.assertEqual(g(0.0, 1.0), 0.0)                   # duran araçta ses yok
        self.assertLess(g(0.2, 0), g(0.6, 0))
        self.assertLess(g(0.6, 0), g(1.0, 0))
        self.assertGreater(g(0.5, 0.8), 1.5 * g(0.5, 0.0))

    def test_hizli(self):
        m, y = v8_ses.V8Ses("v8_yaris"), v8_ses.YolSes()
        t = time.process_time()
        for _ in range(431):                                 # 5 sn
            m.al(N, 8000, 1.0, 1)
            y.al(N, 1.0, 1.0)
        self.assertLess(time.process_time() - t, 0.5)        # gerçek zamanın onda biri


class PanelListesi(unittest.TestCase):
    def test_telefonun_motorlari_araciyla_ayni(self):
        """Panelde ve iPhone'da elle yazılı ad ve açıklama vites.py'den ayrı düşmesin."""
        import re
        from vites import PAKET
        js = (PI / "static/surus-motor-ses.js").read_text(encoding="utf-8").split("MOTORLAR = [", 1)[1].split("];", 1)[0]
        self.assertEqual(re.findall(r"\['(\w+)', '([^']+)', '([^']+)'\]", js + "]"), [(k, x["ad"], x["alt"]) for k, x in PAKET.items() if "oranlar" in x])


if __name__ == "__main__":
    unittest.main()
