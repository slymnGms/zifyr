# -*- coding: utf-8 -*-
"""Aracın sesinin üretimi (../arac-sesi.md): hiçbir hazır kayıt yoktur, bütün sesler burada hesaplanır (numpy).

V8'lerin sesi v8_ses.py'dedir (ateşleme ateşleme dizilir). Öbür motor paketleri örnekten çalınır: açılışta her paket için birkaç devirde kısa döngü üretilir, devir değiştikçe komşu iki döngü aynı
fazda karıştırılır. Ne çalınacağına arac_sesi.py karar verir (Komut); burası yalnız çalar.
Karıştırma sırası: uyarı > nöbet alarmı > yavaş gidiş sesi > konuşma > korna ve kısa sesler > motor. Üstteki çalarken alttakiler
kısılır, uyarı hiçbir zaman kısılmaz ve toplam TAVAN'ı geçmez."""
import collections
import fcntl
import logging
import math
import os
import shutil
import subprocess
import sys
import threading
import termios
import time
import wave

import numpy as np

from v8_ses import KUCUK, V8Ses, YolSes
from vites import PAKET

log = logging.getLogger("zifyr")

HZ, BLOK = 22050, 256                                        # 12 ms
CIKIS_MS = 36                                                # aplay tamponu: kısaldıkça gecikme azalır, takılma payı da
TAVAN = 0.8                                                  # çıkışın kesin üst sınırı (tam ölçek = 1)
UYARI_EN_AZ = 0.25                                           # ses kısık olsa da uyarı bu düzeyden çalar
KONUS_HZ, KONUS_BASLA, KONUS_EN_COK = 16000, 0.10, 0.40      # telefondan gelen konuşma: Hz, çalmaya başlamadan biriken ve en çok bekleyen sn
BIP_HZ = 1900
FAZ = 8                                                      # bir motor döngüsündeki çevrim sayısı


# --- Dalga yardımcıları ----------------------------------------------------
def _t(sn):
    return np.arange(int(sn * HZ)) / HZ


def _zarf(n, ac=0.006, kapa=0.02):
    z, a, k = np.ones(n), min(n // 2, int(ac * HZ)), min(n // 2, int(kapa * HZ))
    z[:a] = np.linspace(0, 1, a, endpoint=False)
    z[n - k:] = np.linspace(1, 0, k)
    return z


def _nota(f0, f1, sn, sonum=0.0, kat=((1, 1.0), (2, 0.35), (3, 0.15))):
    """f0'dan f1'e kayan, yumuşak başlayıp biten ses."""
    t = _t(sn)
    faz = 2 * np.pi * np.cumsum(np.linspace(f0, f1, len(t))) / HZ
    return sum(g * np.sin(k * faz) for k, g in kat) * _zarf(len(t)) * np.exp(-sonum * t)


def _sus(sn):
    return np.zeros(int(sn * HZ))


def _boyla(x, tepe=0.9):
    m = np.max(np.abs(x))
    return (x / m * tepe if m > 0 else x).astype(np.float32)


def _suzgec(x, alt=None, ust=None):
    """Döngüsel süzgeç: başı ile sonu birleşen ses birleşik kalır."""
    f, X = np.fft.rfftfreq(len(x), 1 / HZ), np.fft.rfft(x)
    if alt:
        X *= f ** 4 / (f ** 4 + alt ** 4)
    if ust:
        X /= np.sqrt(1 + (f / ust) ** 8)
    return np.fft.irfft(X, len(x))


# --- Motor paketleri ---------------------------------------------------------
def _patlama(ad, r):
    """Tek ateşlemenin sesi. 40 mm hoparlör bası vermez: güç 180 Hz üstündeki çınlamalardadır."""
    t = _t(0.06)
    if ad == "dizel":
        tin = ((170, 90, 1.0), (260, 110, 0.8), (1350, 420, 0.75), (2250, 600, 0.55), (3300, 800, 0.3))      # vuruntu: tiz ve kısa
        g = 0.25
    else:
        tin = ((185, 75, 1.0), (330, 95, 0.9), (610, 150, 0.6), (1150, 260, 0.3))
        g = 0.18
    x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-s * t) for f, s, a in tin)
    return x + g * r.uniform(-1, 1, len(t)) * np.exp(-350 * t)


def motor_dongusu(ad, devir):
    """Bir devirdeki (rölanti yükü, tam yük) döngüleri: ikisi de FAZ çevrim, aynı fazda, başı sonuna bağlı."""
    p, r = PAKET[ad], np.random.default_rng(1234)            # her üretimde aynı ses
    n = int(round(FAZ * p["cevrim"] * 60 / devir * HZ))
    if not p["silindir"]:                                    # elektrik: ateşleme yok, motorun dönüş katları
        faz = 2 * np.pi * FAZ * np.arange(n) / n
        kat = [(k, a) for k, a in ((3, 0.35), (6, 1.0), (9, 0.3), (12, 0.6), (24, 0.3), (36, 0.12)) if k * FAZ / n * HZ < 8000]
        x = sum(a * np.sin(k * faz + k) for k, a in kat)
        return _boyla(_suzgec(x, 160, 2500), 0.55), _boyla(_suzgec(x + 0.25 * np.tanh(3 * x), 160))
    iz, k = np.zeros(n), p["silindir"]
    esit = r.uniform(0.82, 1.0, k)                           # silindirler tıpatıp aynı değildir
    for c in range(FAZ):
        for s in range(k):
            y = (c + (s + r.normal(0, 0.02)) / k) / FAZ * n % n
            i, o, g = int(y) % n, y % 1, esit[s] * r.uniform(0.93, 1.0)
            iz[i] += g * (1 - o)
            iz[(i + 1) % n] += g * o
    h = _patlama(ad, r)
    kat = np.zeros(n)
    np.add.at(kat, np.arange(len(h)) % n, h)                 # uzun çınlama döngünün başına sarar
    x = _suzgec(np.fft.irfft(np.fft.rfft(iz) * np.fft.rfft(kat), n), 150, 8000)
    x /= np.sqrt(np.mean(x ** 2)) or 1.0
    hafif = _suzgec(x, None, 2600 if ad == "dizel" else 1300)
    return _boyla(hafif, 0.6), _boyla(_suzgec(np.tanh(0.9 * x), 150))


class Motor:
    """Bir paketin döngüleri. al(): istenen devir ve yük için bir blok."""

    def __init__(self, ad):
        self.p, self.faz = PAKET[ad], 0.0
        a, b = self.p["ornek_alt"], self.p["sinir"] * 1.06
        n = max(2, math.ceil(math.log(b / a) / math.log(1.32)) + 1)
        self.capa = np.geomspace(a, b, n)
        self.dongu = [tuple(np.append(x, x[0]) for x in motor_dongusu(ad, d)) for d in self.capa]

    def al(self, d0, d1, y0, y1, n):
        dev = np.linspace(d0, d1, n)
        faz = self.faz + np.cumsum(dev) / (60 * self.p["cevrim"]) / HZ
        self.faz = float(faz[-1] % FAZ)
        faz = faz % FAZ / FAZ
        yer = float(np.interp(np.log(max(d1, self.capa[0])), np.log(self.capa), np.arange(len(self.capa))))
        i = min(int(yer), len(self.capa) - 2)
        o, yuk, out = yer - i, np.linspace(y0, y1, n), np.zeros(n)
        for j, w in ((i, 1 - o), (i + 1, o)):
            if w > 0.001:
                hafif, tam = self.dongu[j]
                x, eks = faz * (len(tam) - 1), np.arange(len(tam))
                out += w * (np.interp(x, eks, hafif) * (1 - yuk) + np.interp(x, eks, tam) * yuk)
        return out


class Turbin:
    """Gaza ve hıza göre incelen türbin; turboda hava uğultusu."""

    def __init__(self):
        self.faz, self.uflama, self.son = 0.0, 0.0, np.zeros(7)

    def al(self, d0, d1, y0, y1, n, turbo):
        b = PAKET["turbin"]["sinir"]
        ph = self.faz + 2 * np.pi * np.cumsum(140 + 650 * np.linspace(d0, d1, n) / b) / HZ
        self.faz = float(ph[-1] % (2 * np.pi * 100))         # 0,5 ve 2,01 katları da sıçramasın
        yuk = np.linspace(y0, y1, n)
        ses = 0.55 * np.sin(ph) + 0.25 * np.sin(2.01 * ph) + 0.1 * np.tanh(4 * np.sin(0.5 * ph))
        ham = np.concatenate([self.son, np.random.uniform(-1, 1, n)])
        self.son = ham[-7:]
        gur = np.convolve(ham, np.ones(8) / 8, mode="valid")
        u = 0.9 if turbo else 0.0
        out = ses * (0.35 + 0.65 * yuk) + gur * (0.25 * yuk + np.linspace(self.uflama, u, n))
        self.uflama += (u - self.uflama) * 0.25
        return out


# --- Tek seferlik sesler --------------------------------------------------------
def _kontak(ad):
    if ad == "turbin":
        return _nota(90, 220, 1.1, 0.3) * np.linspace(0.2, 1, int(1.1 * HZ))
    if ad == "elektrik":
        return np.concatenate([_nota(523, 523, 0.16, 6), _nota(784, 784, 0.16, 6), _nota(1046, 1046, 0.4, 7)])
    r, t = np.random.default_rng(5), _t(0.75)
    mars = (np.sin(2 * np.pi * 310 * t) + 0.5 * np.sin(2 * np.pi * 930 * t) + 0.3 * r.uniform(-1, 1, len(t))) * (0.45 + 0.55 * np.abs(np.sin(2 * np.pi * 5.5 * t)))
    m = Motor(ad)
    a = PAKET[ad]["rolanti"]
    tut = np.concatenate([m.al(a * x, a * y, 0.8, 0.6, HZ // 20) for x, y in zip(np.linspace(1, 2.1, 6), np.linspace(1.2, 2.2, 6))] + [m.al(a * 2.2, a, 0.5, 0.0, HZ // 3)])
    return np.concatenate([0.45 * mars * _zarf(len(t), 0.02, 0.05), tut * _zarf(len(tut), 0.004, 0.08)])


def _vites_sesi(ad):
    r, t = np.random.default_rng(9), _t(0.12)
    if ad == "elektrik":
        return _nota(420, 260, 0.08, 10) * 0.7
    gurultu = _suzgec(r.uniform(-1, 1, len(t)), 500, 2600 if ad == "dizel" else 3600)
    return (np.sin(2 * np.pi * 190 * t) * np.exp(-45 * t) + (1.6 if ad == "dizel" else 0.9) * gurultu * np.exp(-28 * t)) * _zarf(len(t))


def _korna():
    """420 ve 525 Hz: ortak dönemi tam 210 örnek, basılı tutuldukça kesintisiz döner."""
    t = np.arange(210) / HZ
    x = sum(np.sin(2 * np.pi * f * k * t + k) / k ** 0.8 for f in (420, 525) for k in range(1, 8))
    return _boyla(np.tanh(0.8 * x), 0.9)


def _alarm():
    """Sabit iki perdeden kısa bipler. Perdesi gezmez: resmî araç sireni gibi duyulmaz."""
    b = _nota(1480, 1480, 0.16, 0, ((1, 1.0), (1.25, 0.8), (3, 0.2)))
    return _boyla(np.concatenate([b, _sus(0.09), b, _sus(0.09), b, _sus(0.41)]), 0.95)


TEK = {
    "selam": lambda: np.concatenate([_nota(620, 880, 0.11), _sus(0.05), _nota(880, 1180, 0.14)]),
    "nese": lambda: np.concatenate([_nota(f, f, 0.1, 5) for f in (523, 659, 784)] + [_nota(1046, 1046, 0.3, 7)]),
    "saskin": lambda: np.concatenate([_nota(480, 460, 0.09), _nota(460, 1000, 0.24)]),
    "hayir": lambda: np.concatenate([_nota(392, 370, 0.16), _sus(0.06), _nota(294, 262, 0.28)]),
    "hazir": lambda: _nota(1046, 1046, 0.6, 6, ((1, 1.0), (2.76, 0.4), (5.4, 0.15))),
    "dur": lambda: np.concatenate([_nota(988, 988, 0.09), _sus(0.03), _nota(659, 659, 0.16)]),
    "engel": lambda: np.concatenate([_nota(1500, 1500, 0.07), _sus(0.05)] * 3),
    # yarış güçleri (yaris_guc.py): vurulma inen, itki çıkan, kalkan duran ses
    "guc_vuruldu": lambda: np.concatenate([_nota(740, 620, 0.09, 3), _nota(520, 260, 0.3, 4)]),
    "guc_it": lambda: _nota(330, 1320, 0.32, 1.5, ((1, 1.0), (2, 0.25))),
    "guc_kalkan": lambda: _nota(784, 784, 0.4, 5, ((1, 1.0), (1.5, 0.6), (3, 0.15))),
    "alarm": _alarm,
}


def tek_ses(ad):
    """ad: TEK'ten ya da "kontak:v8", "vites:dizel"."""
    tur, _, paket = ad.partition(":")
    return _boyla({"kontak": _kontak, "vites": _vites_sesi}[tur](paket) if paket else TEK[ad]())


# --- Karıştırıcı ------------------------------------------------------------------
class Komut:
    """arac_sesi.py'nin yazdığı, ses iş parçacığının okuduğu değerler. Tek tek atanır, kilit gerekmez."""

    def __init__(self):
        self.duzey = 0.35                                    # 0…1
        self.paket, self.motor, self.devir, self.yuk, self.turbo = "turbin", False, 0.0, 0.0, False
        self.ates = 1                                        # V8: ateşleme var mı (vites geçişi ve devir kesicide 0)
        self.yol = (0.0, 0.0, 0.0)                           # lastik ve rüzgâr: düzey 0…1, hız 0…1, kayma 0…1
        self.yavas = None                                    # (hız m/sn, geri mi, düzey 0…1) ya da None
        self.bip = None                                      # park bipi aralığı sn; 0: sürekli; None: sessiz
        self.korna = False
        self.alarm = 0.0                                     # nöbet alarmının düzeyi, 0: susuyor
        self.uyari, self.kisa = collections.deque(maxlen=4), collections.deque(maxlen=2)      # çalınacak tek sesler
        self.motor_tek = collections.deque(maxlen=2)         # kontak ve vites: motor kanalı
        self.kes = 0                                         # artınca eğlence sesleri o anda kesilir (STOP)
        self.konusma = Konusma()


class Konusma:
    """Telefondan gelen konuşma: yalnız bellekte, en çok KONUS_EN_COK sn bekler, çalınınca silinir."""

    def __init__(self):
        self.kilit, self.d, self.caliyor, self.yer = threading.Lock(), bytearray(), False, 0.0

    def ekle(self, veri):
        with self.kilit:
            self.d += veri
            if (fazla := len(self.d) - int(KONUS_EN_COK * KONUS_HZ) * 2) > 0:
                del self.d[:fazla]                           # ağ takıldıysa eskisi atılır: ses geride kalmasın

    def temizle(self):
        with self.kilit:
            self.d, self.caliyor, self.yer = bytearray(), False, 0.0

    def al(self, n):
        """n örnek (HZ) ya da None."""
        with self.kilit:
            var = len(self.d) // 2
            if not self.caliyor and var < KONUS_BASLA * KONUS_HZ:
                return None
            self.caliyor = True
            yer = self.yer + np.arange(n) * (KONUS_HZ / HZ)
            son = int(yer[-1]) + 1
            if var <= son + 1:                               # bitti ya da gecikti: kalanı sönerek çalar, yeniden birikmesini bekler
                ham, self.d, self.caliyor, self.yer = bytes(self.d[:var * 2]), bytearray(), False, 0.0
                x = np.frombuffer(ham, dtype="<i2").astype(float) / 32768
                return np.interp(yer, np.arange(var), x, right=0.0) * np.linspace(1, 0, n) if var else None
            x = np.frombuffer(bytes(self.d[:(son + 1) * 2]), dtype="<i2").astype(float) / 32768
            out = np.interp(yer, np.arange(son + 1), x)
            ileri = yer[-1] + KONUS_HZ / HZ
            del self.d[:int(ileri) * 2]
            self.yer = ileri - int(ileri)
            return out


class Kanal:
    """Sıradaki tek sesleri art arda çalar."""

    def __init__(self, sira, onbellek):
        self.sira, self.o, self.ses, self.i = sira, onbellek, None, 0

    def kes(self):
        self.sira.clear()
        self.ses = None

    def al(self, n):
        out, yaz = np.zeros(n), 0
        while yaz < n:
            if self.ses is None:
                if not self.sira:
                    break
                ad = self.sira.popleft()
                if ad not in self.o:
                    self.o[ad] = tek_ses(ad)
                self.ses, self.i = self.o[ad], 0
            p = self.ses[self.i:self.i + n - yaz]
            out[yaz:yaz + len(p)] = p
            yaz, self.i = yaz + len(p), self.i + len(p)
            if self.i >= len(self.ses):
                self.ses = None
        return out if yaz else None


class Karistirici:
    def __init__(self, komut):
        self.k, self._o = komut, {}
        self.korna_t, self.alarm_t = _korna(), _alarm()
        self.uyari, self.kisa, self.motor_tek = (Kanal(q, self._o) for q in (komut.uyari, komut.kisa, komut.motor_tek))
        self.motorlar, self.m_ad = {"turbin": Turbin()}, "turbin"
        self._kes, self._korna_i, self._alarm_i, self._t = 0, 0, 0, 0
        self._dev = self._yuk = 0.0
        self.g = collections.defaultdict(float)              # kanal → o anki düzey (sıçramasın diye rampalı)
        self.yolses = YolSes()
        self._yf = [0.0, 0.0]                                # yavaş gidiş sesinin fazları
        self._yhz, self._bipf = 380.0, 0.0

    def _rampa(self, ad, hedef, n, hizli=False):
        a = self.g[ad]
        b = a + (hedef - a) * (1.0 if hizli else 0.35)
        self.g[ad] = 0.0 if hedef == 0 and b < 1e-3 else b
        return np.linspace(a, self.g[ad], n)

    def _dongu(self, tablo, i, n):
        return np.take(tablo, np.arange(i, i + n), mode="wrap"), (i + n) % len(tablo)

    def _motor(self, n):
        k = self.k
        ad = k.paket
        if ad != self.m_ad and self.g["motor"] < 0.01:       # paket ancak ses inmişken değişir: çıt olmaz
            self.m_ad, self._dev = ad, k.devir
            if isinstance(self.motorlar.get(ad), V8Ses):
                self.motorlar[ad].sus()
        hedef = 1.0 if k.motor and ad == self.m_ad else 0.0
        g = self._rampa("motor", hedef, n)
        v8 = "oranlar" in PAKET[self.m_ad]
        if v8 and not k.motor and self.g["motor"] > 0:       # kapanırken son devirde söner
            pay, devir = 0.0, self._dev
        else:
            pay, devir = 0.6 if v8 else 0.25, k.devir
        d0, self._dev = self._dev, self._dev + (devir - self._dev) * pay
        y0, self._yuk = self._yuk, self._yuk + (k.yuk - self._yuk) * pay
        if g[0] == 0 and g[-1] == 0:
            return np.zeros(n)
        m = self.motorlar.get(self.m_ad)
        if m is None:
            m = self.motorlar[self.m_ad] = V8Ses(self.m_ad, KUCUK) if v8 else Motor(self.m_ad)
        if v8:
            return m.al(n, max(150.0, self._dev), self._yuk, k.ates) * g
        p = PAKET[self.m_ad]
        d0, d1 = max(d0, p["rolanti"]), max(self._dev, p["rolanti"])
        x = m.al(d0, d1, y0, self._yuk, n, k.turbo) if self.m_ad == "turbin" else m.al(d0, d1, y0, self._yuk, n)
        oran = (d1 - p["rolanti"]) / (p["sinir"] - p["rolanti"])
        taban = p["durus"] + (1 - p["durus"]) * min(1.0, 4 * oran)      # elektrik motoru dururken susar
        return x * g * p["guc"] * taban * (0.4 + 0.35 * min(1.0, oran) + 0.25 * self._yuk)

    def _yol(self, n):
        """Lastik ve rüzgâr. Kendi düzeyi vardır; düzeyi sıfırken hesaplanmaz."""
        d, h, ky = self.k.yol
        g = self._rampa("yol", d, n)
        return self.yolses.al(n, h, ky) * g if g[0] or g[-1] else np.zeros(n)

    def _yavas(self, n):
        y = self.k.yavas
        g = self._rampa("yavas", y[2] if y else 0.0, n)
        if g[0] == 0 and g[-1] == 0:
            return np.zeros(n)
        v, geri = (y[0], y[1]) if y else (0.0, False)
        hz = 300.0 if geri else 380.0 * (1 + 0.28 * min(3.0, v))         # hızlandıkça incelir
        eski, self._yhz = self._yhz, self._yhz + (hz - self._yhz) * 0.3
        out = np.zeros(n)
        for i, (kat, a) in enumerate(((1.0, 0.6), (1.5, 0.4))):
            f = self._yf[i] + 2 * np.pi * np.cumsum(np.linspace(eski, self._yhz, n) * kat) / HZ
            self._yf[i] = float(f[-1] % (2 * np.pi))
            out += a * (np.sin(f) + 0.25 * np.sin(2 * f))
        t = (self._t + np.arange(n)) / HZ
        sal = np.clip(3 * np.sin(2 * np.pi * 1.6 * t), 0, 1) if geri else 0.8 + 0.2 * np.sin(2 * np.pi * 3 * t)      # geri viteste aralıklı
        return out * sal * g

    def _bip(self, n):
        b = self.k.bip
        if b is None:
            self.g["bip"] = 0.0
            return None
        t = (self._t + np.arange(n)) / HZ
        kapi = np.ones(n) if b <= 0 else ((t % b) < 0.07).astype(float)
        kapi = np.convolve(np.append(np.full(31, self.g["bip"]), kapi), np.ones(32) / 32, mode="valid")
        self.g["bip"] = float(kapi[-1])
        f = self._bipf + 2 * np.pi * BIP_HZ * np.arange(1, n + 1) / HZ
        self._bipf = float(f[-1] % (2 * np.pi))
        return np.sin(f) * kapi

    def blok(self, n=BLOK):
        k, duz = self.k, max(0.0, min(1.0, self.k.duzey))
        if k.kes != self._kes:                               # STOP: eğlence sesi bir blok içinde susar
            self._kes = k.kes
            self.kisa.kes()
            self.motor_tek.kes()
            k.konusma.temizle()
            for ad in ("motor", "korna", "alarm", "yol"):
                self.g[ad] = 0.0
            self.yolses.sus()
            for m in self.motorlar.values():
                if isinstance(m, V8Ses):
                    m.sus()
        u, b = self.uyari.al(n), self._bip(n)
        uy = np.zeros(n) if u is None else 0.6 * u
        if b is not None:
            uy = uy + 0.45 * b
        uy *= max(duz, UYARI_EN_AZ)
        uyari_var = u is not None or b is not None

        konus = k.konusma.al(n)
        kisa, mt = self.kisa.al(n), self.motor_tek.al(n)
        kg = self._rampa("korna", 1.0 if k.korna else 0.0, n)
        korna, self._korna_i = self._dongu(self.korna_t, self._korna_i, n)
        ag = self._rampa("alarm", k.alarm, n)
        self._alarm_i = 0 if ag[-1] == 0 else self._alarm_i
        al, self._alarm_i = self._dongu(self.alarm_t, self._alarm_i, n)

        motor = self._motor(n) + self._yol(n)
        if mt is not None:
            motor = motor + 0.7 * mt
        ust = konus is not None or kisa is not None or k.korna
        x = motor * self._rampa("motor_kis", 0.3 if ust else 1.0, n)
        x = x + 0.8 * korna * kg
        if kisa is not None:
            x = x + 0.8 * kisa
        if konus is not None:
            x = x * 0.5 + np.tanh(1.8 * konus)
        x = x * duz
        y = self._yavas(n) * 0.4 * max(duz, UYARI_EN_AZ)     # korna ve konuşma bunu kısmaz, yer açar
        x = x * self._rampa("eglence", 0.6 if self.g["yavas"] > 0.05 else 1.0, n) + y
        x = x * self._rampa("alarmdan", 0.15 if ag[-1] > 0 else 1.0, n) + al * ag
        x = x * self._rampa("uyaridan", 0.2 if uyari_var else 1.0, n, uyari_var)
        self._t += n
        uy = np.clip(uy, -TAVAN, TAVAN)
        yer, tepe = TAVAN - float(np.max(np.abs(uy))), float(np.max(np.abs(x)))
        if tepe > yer:                                       # yer daralınca kısılan hep uyarının dışındakiler
            x = x * (max(0.0, yer) / tepe)
        return np.clip(uy + x, -TAVAN, TAVAN)


# --- Çıkış -------------------------------------------------------------------------
class Cikis:
    """Ses iş parçacığı: gerçek araçta aplay (I2S amfi), benzetimde dinleyen telefonlar. Dinleyen yoksa benzetimde hesap da yapılmaz."""

    def __init__(self, komut, sim=False):
        self.sim, self.kar = sim, Karistirici(komut)
        self.dinleyen, self.acik, self.hata = [], True, None
        self.proc = None
        if not sim:
            if not shutil.which("aplay"):
                raise OSError("aplay yok")
            oku, self.boru = os.pipe()
            self.oku = oku                                   # okuma ucu bizde de açık: borudaki ses buradan sayılır (_bekle)
            self.proc = subprocess.Popen(["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-r", str(HZ), "-c", "1", f"--buffer-time={CIKIS_MS * 1000}", f"--period-time={CIKIS_MS * 250}"],
                                         stdin=oku, stderr=subprocess.DEVNULL)
        threading.Thread(target=self._calis, daemon=True, name="ses").start()

    def dinle(self):
        q = collections.deque(maxlen=int(0.5 * HZ / BLOK))   # yavaş telefon eskiyi kaçırır, ses geride kalmaz
        self.dinleyen.append(q)
        return q

    def birak(self, q):
        if q in self.dinleyen:
            self.dinleyen.remove(q)

    def _bekle(self):
        """Boruda bir bloktan çok ses biriktirmez. Boru 64 KB alır: beklenmezse ses, gazdan ve STOP'tan 1,5 saniye geride çalar."""
        b, son = bytearray(4), time.monotonic() + 1.0
        while self.acik:
            if self.proc.poll() is not None:
                raise BrokenPipeError("aplay kapandı")
            fcntl.ioctl(self.oku, termios.FIONREAD, b)
            if int.from_bytes(b, sys.byteorder) <= 2 * BLOK:
                return
            if time.monotonic() > son:
                raise OSError("aplay ses almıyor")
            time.sleep(0.002)

    def _calis(self):
        t = time.monotonic()
        try:
            while self.acik:
                if self.sim and not self.dinleyen:
                    time.sleep(0.05)
                    t = time.monotonic()
                    self.kar.uyari.kes()                     # sonradan açan telefon birikmiş sesi duymasın
                    self.kar.kisa.kes()
                    self.kar.motor_tek.kes()
                    self.kar.k.konusma.temizle()
                    continue
                if self.proc:
                    self._bekle()
                b = pcm(self.kar.blok())
                if self.proc:
                    os.write(self.boru, b)
                for q in list(self.dinleyen):
                    q.append(b)
                if self.sim:
                    t += BLOK / HZ
                    time.sleep(max(0.0, t - time.monotonic()))
        except (BrokenPipeError, OSError, ValueError) as exc:
            if self.acik:
                self.hata = "Ses çıkışı kapandı"
                log.warning("Ses çıkışı kapandı: %s", exc)
        except Exception:
            self.hata = "Ses çıkışı kapandı"
            log.exception("Ses üretimi durdu, sürüş sürüyor")
        self.acik = False
        if self.proc:
            os.close(self.boru)
            os.close(self.oku)

    def kapat(self):
        self.acik = False
        if self.proc:
            self.proc.kill()


def pcm(x):
    return (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()


def wav_yaz(yol, x):
    with wave.open(str(yol), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(HZ)
        f.writeframes(pcm(x))
