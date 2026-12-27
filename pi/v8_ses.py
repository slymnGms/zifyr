# -*- coding: utf-8 -*-
"""V8, V10, sıralı altı ve boksör motorun sesi (../arac-sesi.md): static/ses/motor.bin'deki tanecikleri krank açısına göre üst üste dizer. numpy ister.

Döngü çalınmaz: her silindir her çevrimde ayrı ateşler, gücü ve zamanı biraz sapar. Devir yalnız ateşlemelerin arasını ve taneciğin süresini
değiştirir; bu yüzden perde kayması değil, motor gibi duyulur. Katmanlar: egzoz (iki sıra, yüke göre iki tanecik), emme, uçtaki hava,
mekanik tıkırtı, gaz kesince patlama; turbo ıslığı, "tu tu tu", tahliye valfi, kompresör vınlaması. Aynı matematik: static/ses-motor.js, MotorSesi.swift, MotorSesi.cs (tests/test_motor_ortak.py)."""
import json
import math
import struct
from pathlib import Path

import numpy as np

YER = Path(__file__).resolve().parent / "static" / "ses" / "motor.bin"
TAVAN = 0.8
GENIS, KUCUK = 0, 1                                          # çıkış: kulaklık, küçük hoparlör


class Tablo:
    _acik = None

    def __init__(self, yol=YER):
        b = Path(yol).read_bytes()
        if b[:4] != b"ZMS1":
            raise OSError("motor.bin tanınmadı")
        n = 8 + struct.unpack("<I", b[4:8])[0]
        self.bas = json.loads(b[8:n])
        ham = np.frombuffer(b, dtype="<i2", offset=n)
        self.t = {}
        for ad, x in self.bas["tablo"].items():
            m = int(np.prod(x["boyut"]))
            self.t[ad] = (ham[x["yer"]:x["yer"] + m].astype(np.float32) * np.float32(x["carpan"])).reshape(x["boyut"])

    @classmethod
    def ac(cls):
        if cls._acik is None:
            cls._acik = cls()
        return cls._acik


class Zar:
    """xorshift32: dört dilde aynı sırayı verir."""

    def __init__(self, tohum=2463534242):
        self.x = tohum

    def at(self):
        x = self.x
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= x >> 17
        x ^= (x << 5) & 0xFFFFFFFF
        self.x = x
        return x / 4294967296.0


class V8Ses:
    def __init__(self, ad, cikis=KUCUK, tablo=None):
        tb = tablo or Tablo.ac()
        self.hz, self.boy, self.izgara = tb.bas["hz"], tb.bas["boy"], tb.bas["izgara"]
        self.p, self.t = tb.bas["motorlar"][ad], tb.t
        self.T, self.E = tb.t[ad][cikis], tb.t[ad + ".emme"][cikis]
        self.G, self.egri = tb.t[ad + ".duzey"][cikis], tb.bas["egri"]
        self.zar = Zar()
        self.faz, self.no = 0.0, 0                           # son ateşlemeden beri geçen pay 0…1; sıradaki silindir
        self.d = self.y = self.isi = self.mars_g = 0.0
        self.mars_i = 0
        self.kesik = False
        self.n = len(self.p["sira"])
        self._turbo_sifirla()
        self.ku = np.zeros(8192, dtype=np.float32)           # süren taneciklerin kuyruğu

    def _turbo_sifirla(self):
        self.bas = self.tu = self.tu_t = 0.0                 # basınç 0…1; süren tu dizisinin gücü ve sıradakine kalan örnek
        self.tu_n, self.kurulu = 0, False
        self.ton = {"islik": [0.0, 0.0, 0.0], "vin": [0.0, 0.0, 0.0]}      # yer, adım, düzey

    def sus(self):
        """O anda: kuyrukta kalan da silinir."""
        self.ku[:] = 0
        self._turbo_sifirla()
        self.d = self.y = self.isi = self.mars_g = 0.0

    def _ekle(self, h, t, g):
        i = int(t)
        o, n = t - i, len(h)
        self.ku[i:i + n] += g * (1 - o) * h
        self.ku[i + 1:i + 1 + n] += g * o * h

    def _ton(self, ad, n, f, g1):
        """Tek turluk dalga, blok içinde perdesi ve düzeyi doğrusal kayar."""
        h, w = self.ton[ad], self.t[ad]
        yer, z0, g0 = h
        z1 = f * len(w) / self.hz
        z0 = z0 or z1
        s = np.arange(n)
        y = (yer + z0 * s + (z1 - z0) * s * s / (2 * n)) % len(w)
        a = y.astype(int)
        o = y - a
        self.ton[ad] = [(yer + z0 * n + (z1 - z0) * n / 2) % len(w), z1, g1]
        return (w[a] * (1 - o) + w[(a + 1) % len(w)] * o) * (g0 + (g1 - g0) * s / n)

    def _turbo(self, n, x, y, dt):
        """Basınç yükte dolar. Gaz kesilince kapalı kelebeğe çarpıp geri kaçar: tu tu tu, gittikçe seyrek ve zayıf; ya da valften çıkar: pışt."""
        p, zar = self.p, self.zar
        hedef = y * min(1.0, 0.1 + 1.6 * x)
        self.bas += (hedef - self.bas) * min(1.0, dt / (p["dolma"] if hedef > self.bas else 0.3))
        if y > 0.5:
            self.tu = 0.0
            if self.bas > 0.35:
                self.kurulu = True
        elif self.kurulu and y < 0.25:
            self.kurulu, self.tu, self.tu_t, self.tu_n = False, self.bas if p["tutu"] > 0 else 0.0, 0.0, 0
            if p["pist"] > 0:
                self._ekle(self.t["pist"][int(zar.at() * 2)], 0.0, p["pist"] * self.bas)
        while self.tu > 0.06 and self.tu_t < n:
            r1, r2 = zar.at(), zar.at()
            self._ekle(self.t["tu"][int(r1 * 4)], self.tu_t, p["tutu"] * self.tu * (0.85 + 0.3 * r2))
            self.tu_t += self.hz * (0.050 + 0.006 * self.tu_n)
            self.tu_n += 1
            self.tu *= 0.85
        self.tu_t = max(0.0, self.tu_t - n)

    def al(self, n, devir, yuk, ates):
        """n örnek (n ≤ 1024). devir, yuk: bloğun sonundaki değer; başı öncekinin sonudur. devir < rölantinin yarısı ve ates 0: marş."""
        p, hz, zar = self.p, self.hz, self.zar
        d0, y0 = self.d or devir, self.y
        self.d, self.y = devir, yuk
        rol, sin = p["rolanti"], p["sinir"]
        x = max(0.0, min(1.0, (devir - rol) / (sin - rol)))
        y = 0.5 * (y0 + yuk)
        dt = n / hz
        mars = not ates and devir < 0.5 * rol

        yer = max(0.0, min(self.izgara - 1.0, math.log(max(devir, rol) / rol) / math.log(sin / rol) * (self.izgara - 1)))
        j = min(int(yer), self.izgara - 2)
        o = yer - j
        bos, tam = self.T[0], self.T[1]
        e = p["emme"] * y ** 1.3 * (0.35 + 0.65 * x)
        u = yer / (self.izgara - 1) * (self.egri - 1)
        c = min(int(u), self.egri - 2)
        gb, gt = (float(w * (z[c] + (u - c) * (z[c + 1] - z[c]))) for w, z in ((1 - y, self.G[0]), (y, self.G[1])))
        K = [gb * (1 - o) * bos[j, b] + gb * o * bos[j + 1, b] + gt * (1 - o) * tam[j, b] + gt * o * tam[j + 1, b] + e * self.E for b in (0, 1)]

        # Yanmamış yakıt payı: yükte ve devirde dolar, gaz kesilince boşalır; çıtırtı ona bağlıdır
        hedef = x if y > 0.5 else 0.0
        self.isi += (hedef - self.isi) * min(1.0, dt / (0.4 if hedef > self.isi else 1.1))
        ilk_kesik = not ates and not mars and not self.kesik
        self.kesik = not ates and not mars
        pat = 0.0
        if y < 0.2 and x > 0.22 or self.kesik:
            pat = p["patlama"] * self.isi * (7.0 if self.kesik else 1.0)

        # Ateşlemeler: devir blok içinde doğrusal değişir, sekiz silindirde saniyede devir / 15 ateşleme
        a, q1 = (devir - d0) / (2 * n), 120.0 / self.n * hz
        toplam = self.faz + 0.5 * (d0 + devir) * n / q1
        s0, s1 = p["sapma"]
        sap, zay = s0 + s1 * (1 - y) * (1 - x) ** 2, p["zayif"] * (1 - y) * (1 - x) ** 3
        hava, mek = p["hava"] * (0.12 + 0.88 * y) * (0.3 + 0.7 * x), p["mek"] * (0.35 + 0.65 * x)
        oyna = 1.5 / (6 * max(devir, 200.0)) * hz            # ateşleme anı 1,5° krank içinde oynar: rölantide duyulur, yüksek devirde harmonikleri bozmaz
        m = 1
        while m <= toplam:
            q = (m - self.faz) * q1
            s = 2 * q / (d0 + math.sqrt(max(0.0, d0 * d0 + 4 * a * q)))
            i = self.no
            self.no = (i + 1) % self.n
            r1, r2, r3, r4 = zar.at(), zar.at(), zar.at(), zar.at()
            g = p["sil"][i] * (1 + sap * (2 * r1 - 1))
            if r4 < zay:
                g *= 0.5                                     # rölantide arada bir zayıf yanma
            if not ates:
                g *= 0.2                                     # yalnız hava pompalar
            t = max(0.0, min(n - 0.001, s)) + p["gec"][i] + oyna * r2 + p["kay"][i] * q1 / max(devir, 200.0)
            self._ekle(K[p["sira"][i]], t, g)
            self._ekle(self.t["hava"][int(r3 * 8)], t, g * hava)
            self._ekle(self.t["mek"][int(r1 * 4)], t, mek * (0.5 + 0.5 * r3))
            if r4 > 1 - pat or ilk_kesik and m == 1 and r4 < 0.8 * self.isi:
                self._ekle(self.t["patla"][int(r2 * 4)], t, p["patla"] * (0.25 + 0.5 * r1))
            m += 1
        self.faz = toplam - math.floor(toplam)
        if p["islik"] > 0:
            self._turbo(n, x, y, dt)

        out = self.ku[:n].astype(np.float64)
        if p["islik"] > 0:
            out += self._ton("islik", n, p["islikHz"][0] + (p["islikHz"][1] - p["islikHz"][0]) * self.bas, p["islik"] * self.bas ** 2 * (0.3 + 0.7 * y))
        if p["vin"] > 0:
            out += self._ton("vin", n, p["vinOran"] * devir, p["vin"] * (0.1 + 0.9 * y) * x ** 0.7)
        self.ku[:-n] = self.ku[n:].copy()
        self.ku[-n:] = 0
        mg = 1.0 if mars else 0.0
        if mars or self.mars_g > 0:
            w = self.t["mars"]
            out += np.take(w, np.arange(self.mars_i, self.mars_i + n), mode="wrap") * (self.mars_g + (mg - self.mars_g) * np.arange(1, n + 1) / n)
            self.mars_i = (self.mars_i + n) % len(w)
        self.mars_g = mg
        return TAVAN * np.tanh(p["doyma"] * out)             # sınıra yumuşak yaklaşır: gazda hafif sertlik


class YolSes:
    """Lastik ve rüzgâr. hiz: aracın kendi en yüksek hızına oranı 0…1; kayma 0…1."""

    def __init__(self, tablo=None):
        self.t = (tablo or Tablo.ac()).t
        self.g, self.yer, self.hz = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [1.0, 1.0, 1.0]

    def sus(self):
        self.g = [0.0, 0.0, 0.0]

    def al(self, n, hiz, kayma):
        h, k = max(0.0, min(1.0, hiz)), max(0.0, min(1.0, kayma))
        if h < 0.03:
            k = 0.0                                          # duran araçta lastik ötmez
        hedef = (0.75 * h ** 0.8, 1.1 * h ** 2, 1.15 * k ** 0.7)
        tempo = (0.55 + 0.8 * h, 0.8 + 0.5 * h, 0.88 + 0.2 * k + 0.08 * h)
        out = np.zeros(n)
        for i, ad in enumerate(("yuvar", "ruzgar", "ciyak")):
            w = self.t[ad]
            g0, z0 = self.g[i], self.hz[i]
            g1 = g0 + (hedef[i] - g0) * (0.25 if i == 2 else 0.12)
            z1 = z0 + (tempo[i] - z0) * 0.12
            if g1 < 1e-4:
                g1 = 0.0
            self.g[i], self.hz[i] = g1, z1
            if g0 == 0 and g1 == 0:
                continue
            s = np.arange(n)
            y = (self.yer[i] + z0 * s + (z1 - z0) * s * s / (2 * n)) % len(w)
            a = y.astype(int)
            o = y - a
            out += (w[a] * (1 - o) + w[(a + 1) % len(w)] * o) * (g0 + (g1 - g0) * s / n)
            self.yer[i] = (self.yer[i] + z0 * n + (z1 - z0) * n / 2) % len(w)
        return out
