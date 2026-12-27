#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V8 ve öbür performans motorlarının ses taneciklerini hesaplar: static/ses/motor.bin (../../arac-sesi.md). Hazır kayıt yoktur, her sayı buradaki borular ve darbelerden çıkar.

    python3 -B tools/motor_tablo.py            dosyayı yazar (numpy ister)
    python3 -B tools/motor_tablo.py --denetle  dosya güncel mi

Tanecik, tek bir silindirin tek bir ateşlemesinin egzoz ucundaki sesidir: yanık gaz darbesi (süresi krank açısına bağlı, bu yüzden devirle
kısalır) → manifold borusu → susturucu → uzun boru (yankılı) → uçtan yayılma. Her motor için beş devir × iki yük × iki silindir sırası ×
iki çıkış (geniş: kulaklık, küçük: telefon ve araç hoparlörü) hesaplanır. Araç, telefon, panel ve benzetim aynı dosyayı okur ve tanecikleri
krank açısına göre üst üste dizer (v8_ses.py, ses-motor.js, MotorSesi.swift, MotorSesi.cs).

Dosya: "ZMS1", u32 başlık boyu, JSON başlık, int16 küçük uçlu örnekler. Başlıkta her tablonun yeri, boyutları ve çarpanı vardır."""
import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vites import PAKET                                      # noqa: E402

YER = Path(__file__).resolve().parent.parent / "static" / "ses" / "motor.bin"
HZ, BOY, FFT = 22050, 1536, 8192                             # tanecik 70 ms
F = np.fft.rfftfreq(FFT, 1 / HZ)
W = 2j * np.pi * F
EGRI = 41                                                    # düzey eğrisinin nokta sayısı
IZGARA = 5                                                   # devir ızgarası, rölantiden sınıra eşit oranlı

# Karakterlerin borusu. boru / kol: yankı süresi (ms) ve gücü. sus: susturucunun kestiği yer Hz (gazsız, tam). kutu: susturucu gövdesinin çınlaması (Hz, güç, genişlik)
# sert: tam gazda darbenin şok payı. fark: iki sıranın boru farkı. yakin: uzaktaki egzozun gücü. kolgec: silindirden toplayıcıya gecikme ms. emme: hava kutusu (Hz, güç). duzey: çalarken katman payları
KARAKTER = {
    "v8": {"boru": (9.4, 0.30), "kol": (2.7, 0.34), "sus": (1700, 5200), "kutu": ((118, 0.7, 80), (300, 0.7, 200), (760, 0.8, 380)), "sert": 1.0, "fark": 1.04, "yakin": 0.88, "kolgec": 0.5,
           "emme": ((172, 1.0, 60), (365, 0.7, 120), (820, 0.35, 260)), "duzey": {"emme": 0.60, "hava": 0.10, "mek": 0.03, "patla": 0.7, "sapma": (0.05, 0.24), "zayif": 0.10, "patlama": 0.045, "doyma": 1.55}},
    "v8_sokak": {"boru": (11.8, 0.28), "kol": (3.0, 0.26), "sus": (1100, 2300), "kutu": ((96, 0.8, 70), (210, 0.5, 130), (480, 0.6, 260)), "sert": 0.5, "fark": 1.04, "yakin": 0.85, "kolgec": 0.4,
                 "emme": ((140, 1.0, 50), (300, 0.5, 100), (640, 0.2, 220)), "duzey": {"emme": 0.32, "hava": 0.05, "mek": 0.025, "patla": 0.35, "sapma": (0.04, 0.17), "zayif": 0.05, "patlama": 0.012, "doyma": 1.2}},
    "v8_yaris": {"boru": (5.6, 0.40), "kol": (1.7, 0.45), "sus": (2400, 7500), "kutu": ((190, 0.4, 100), (620, 0.6, 260), (1450, 0.9, 520)), "sert": 1.6, "fark": 1.02, "yakin": 0.92, "kolgec": 0.2,
                 "emme": ((260, 1.0, 90), (560, 0.8, 170), (1250, 0.5, 380)), "duzey": {"emme": 0.55, "hava": 0.08, "mek": 0.035, "patla": 0.8, "sapma": (0.03, 0.18), "zayif": 0.06, "patlama": 0.05, "doyma": 1.7}},
    # Turbo egzozu yumuşatır: şok az, susturucu gibi. Uzun boru, kalın ve düz bir ses kalır.
    "s6_turbo": {"boru": (8.2, 0.22), "kol": (3.4, 0.20), "sus": (1300, 3000), "kutu": ((150, 0.9, 70), (430, 1.0, 190), (900, 0.4, 300)), "sert": 0.35, "fark": 1.0, "yakin": 1.0, "kolgec": 0.05, "esit": 0.96,
                 "emme": ((230, 0.8, 80), (620, 0.6, 200), (1400, 0.5, 420)), "duzey": {"emme": 0.38, "hava": 0.10, "mek": 0.03, "patla": 0.55, "sapma": (0.02, 0.10), "zayif": 0.02, "patlama": 0.02, "doyma": 1.35,
                  "islik": 0.15, "islikHz": (1700, 6200), "dolma": 0.55, "tutu": 1.8, "pist": 0.0, "vin": 0.0, "vinOran": 0.0}},
    "s6_cift": {"boru": (5.0, 0.36), "kol": (2.1, 0.40), "sus": (2200, 6500), "kutu": ((240, 0.5, 100), (820, 1.1, 260), (1900, 0.8, 520)), "sert": 1.2, "fark": 1.03, "yakin": 0.94, "kolgec": 0.1, "esit": 0.95,
                "emme": ((330, 1.0, 110), (760, 0.9, 210), (1700, 0.6, 450)), "duzey": {"emme": 0.60, "hava": 0.09, "mek": 0.035, "patla": 0.75, "sapma": (0.02, 0.13), "zayif": 0.03, "patlama": 0.05, "doyma": 1.6,
                 "islik": 0.10, "islikHz": (2600, 8200), "dolma": 0.32, "tutu": 0.0, "pist": 1.3, "vin": 0.0, "vinOran": 0.0}},
    "v8_kompresor": {"boru": (10.6, 0.36), "kol": (3.2, 0.40), "sus": (1500, 4200), "kutu": ((84, 1.5, 60), (190, 1.8, 90), (540, 0.4, 260)), "sert": 0.8, "fark": 1.07, "yakin": 0.82, "kolgec": 0.7,
                     "emme": ((150, 1.0, 55), (330, 0.6, 110), (980, 0.4, 300)), "duzey": {"emme": 0.45, "hava": 0.08, "mek": 0.03, "patla": 0.9, "sapma": (0.05, 0.26), "zayif": 0.10, "patlama": 0.06, "doyma": 1.6,
                      "islik": 0.0, "islikHz": (0, 0), "dolma": 0.5, "tutu": 0.0, "pist": 0.0, "vin": 0.30, "vinOran": 0.42}},
    "v10": {"boru": (7.0, 0.42), "kol": (2.3, 0.30), "sus": (1500, 3400), "kutu": ((105, 0.3, 60), (270, 1.9, 110), (1150, 1.3, 240)), "sert": 1.3, "fark": 1.10, "yakin": 0.72, "kolgec": 0.3, "esit": 0.92,
            "emme": ((200, 1.0, 60), (470, 0.9, 130), (1000, 0.4, 300)), "duzey": {"emme": 0.75, "hava": 0.12, "mek": 0.045, "patla": 0.8, "sapma": (0.04, 0.20), "zayif": 0.06, "patlama": 0.045, "doyma": 1.7}},
    # Kolları eşit olmayan boksör: art arda gelen iki darbeden biri uzun koldan geç ve zayıf çıkar, ünlü gurultu budur.
    "b4_turbo": {"boru": (10.2, 0.30), "kol": (4.4, 0.42), "sus": (1200, 3000), "kutu": ((92, 0.9, 60), (205, 1.2, 100), (610, 0.8, 220)), "sert": 0.7, "fark": 1.30, "yakin": 0.66, "kolgec": 0.4, "esit": 0.94,
                 "emme": ((180, 0.8, 70), (520, 0.5, 170), (1200, 0.4, 380)), "duzey": {"emme": 0.40, "hava": 0.09, "mek": 0.04, "patla": 0.7, "sapma": (0.05, 0.22), "zayif": 0.08, "patlama": 0.04, "doyma": 1.5,
                  "islik": 0.08, "islikHz": (2100, 7000), "dolma": 0.42, "tutu": 0.0, "pist": 0.8, "vin": 0.0, "vinOran": 0.0}},
}
# Turbo ve kompresör payları; V8'lerde ve V10'da yoktur. islik: turbinin ıslığı (Hz: boşta, tam basınçta). dolma: basıncın dolma süresi sn. tutu: gaz kesince basıncın kanatlardan
# geri kaçışı (tu tu tu). pist: tahliye valfi. vin: kompresör rotorunun vınlaması, vinOran: devir başına Hz.
YOK = {"islik": 0.0, "islikHz": (0, 0), "dolma": 0.5, "tutu": 0.0, "pist": 0.0, "vin": 0.0, "vinOran": 0.0}
# Çapraz krank 1-8-4-3-6-5-7-2: sıralar L R R L R L L R diye ateşler, aynı sırada art arda gelen iki darbe V8'in fokurtusudur. Düz krank: L R L R.
CAPRAZ, DUZ = (0, 1, 1, 0, 1, 0, 0, 1), (0, 1, 0, 1, 0, 1, 0, 1)
# s6_turbo: altı silindir tek toplayıcıda. s6_cift: üçer üçer iki turboya, sırayla. v10: iki sıra 54° ve 90° arayla ateşler. b4: kısa kol, uzun kol
SIRA = {"v8": CAPRAZ, "v8_sokak": CAPRAZ, "v8_yaris": DUZ, "v8_kompresor": CAPRAZ, "s6_turbo": (0,) * 6, "s6_cift": (0, 1) * 3, "v10": (0, 1) * 5, "b4_turbo": (0, 1, 1, 0)}
KAY = {"v10": (0.25, 0.0) * 5, "b4_turbo": (0.0, 0.16, 0.16, 0.0)}      # ateşlemenin gecikmesi, iki ateşleme arasının payı


def tepeler(liste):
    """Çınlayan gövde: 1 + ikinci derece tepeler."""
    return 1 + sum(g * (1j * F * b) / (f0 ** 2 - F ** 2 + 1j * F * b) for f0, g, b in liste)


def alcak(fc, n=2):
    return 1 / (1 + 1j * F / fc) ** n


def yuksek(fc, n=1):
    return (1j * F / fc / (1 + 1j * F / fc)) ** n


def yanki(ms, r, fc):
    """Ucu açık boru: dalga ters dönerek geri gelir, her turda tizi azalır."""
    return 1 / (1 + r * alcak(fc, 1) * np.exp(-W * ms / 1000))


def egzoz(k, devir, tam, sira):
    sure = 0.0005 + 13 / (6 * devir) * (1.0 if tam else 1.25)              # yanık gazın çıkış süresi: 13° krank
    t = np.arange(FFT) / HZ
    darbe = (t / sure) * np.exp(1 - t / sure) - 0.45 * (t / (2.6 * sure)) * np.exp(1 - t / (2.6 * sure))      # basınç, ardından emiş
    if tam:
        kisa = 0.00016
        darbe = darbe + k["sert"] * (t / kisa) * np.exp(1 - t / kisa)       # gazda cephe dikleşir: şok
    f = k["fark"] if sira else 1.0
    H = yanki(k["kol"][0] * f, k["kol"][1], 5000) * yanki(k["boru"][0] * f, k["boru"][1], 1900 if tam else 1100) * tepeler(k["kutu"]) * alcak(k["sus"][1 if tam else 0]) * yuksek(650) * yuksek(34, 2)
    return np.fft.irfft(np.fft.rfft(darbe) * H) * (k["yakin"] if sira else 1.0)      # dinleyen bir egzoza ötekinden yakındır


def cikis(x, kucuk):
    """Küçük hoparlör: 170 Hz altı hiç verilmez, onun yerine harmonikleri taşıyan 200–900 Hz öne çıkar; kulak eksik temeli kendisi duyar."""
    if kucuk:
        x = np.fft.irfft(np.fft.rfft(x, FFT) * yuksek(200, 5) * (1 + 1.1 * (1j * F * 700) / (430 ** 2 - F ** 2 + 1j * F * 700)))
    x = x[:BOY] if len(x) >= BOY else np.pad(x, (0, BOY - len(x)))
    son = np.ones(BOY)
    son[-400:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, 400))
    bas = np.ones(BOY)
    bas[:4] = np.linspace(0, 1, 4)
    x = x * son * bas
    return x - son * bas * x.sum() / (son * bas).sum()                     # ortalaması sıfır: art arda dizilince kaymaz


def dizi_gucu(L, sira, devir, kay):
    """Sabit devirde dizilmiş taneciklerin rms'i."""
    n = int(round(120 / devir * HZ))
    y = np.zeros(n)
    for i, s in enumerate(sira):
        np.add.at(y, (int((i + kay[i]) * n / len(sira)) + np.arange(BOY)) % n, L[s])
    return float(np.sqrt(np.mean(y ** 2)))


def hedef(x, tam):
    """İstenen düzey: gazda ve devirle açılır, gazsız ince kalır. x: rölantiden sınıra 0…1."""
    return (0.24 + 0.26 * x ** 0.7) if tam else (0.105 + 0.045 * x)


def egri(T, sira, kay, p):
    """Boru çınlaması bazı devirlerde sesi birden büyütür. Dörtte üçü burada düzeltilir, kalanı motorun kendi huyudur."""
    G = np.zeros((2, 2, EGRI))
    for c in range(2):
        for y in range(2):
            for i, q in enumerate(np.linspace(0, IZGARA - 1, EGRI)):
                d, j = p["rolanti"] * (p["sinir"] / p["rolanti"]) ** (q / (IZGARA - 1)), min(int(q), IZGARA - 2)
                L = (1 - q + j) * T[c, y, j] + (q - j) * T[c, y, j + 1]
                G[c, y, i] = (hedef((d - p["rolanti"]) / (p["sinir"] - p["rolanti"]), y) / dizi_gucu(L, sira, d, kay)) ** 0.75
    return G


def karakter(ad):
    k, p, sira = KARAKTER[ad], PAKET[ad], SIRA[ad]
    n, kay = len(sira), KAY.get(ad, (0.0,) * len(sira))
    devirler = np.geomspace(p["rolanti"], p["sinir"], IZGARA)
    T = np.zeros((2, 2, IZGARA, 2, BOY))                                   # çıkış, yük, devir, sıra
    E = np.zeros((2, BOY))
    for c in range(2):
        for y in range(2):
            for j, d in enumerate(devirler):
                L = [cikis(egzoz(k, d, bool(y), s), c == 1) for s in range(2)]
                x = (d - p["rolanti"]) / (p["sinir"] - p["rolanti"])
                g = hedef(x, y) / dizi_gucu(L, sira, d, kay)
                T[c, y, j] = [g * a for a in L]
        t = np.arange(FFT) / HZ
        h = np.fft.irfft(np.fft.rfft((t / 0.0011) * np.exp(1 - t / 0.0011)) * (tepeler(k["emme"]) - 1) * alcak(2600) * yuksek(70, 2))      # emme: hava kutusunun boğuk uğultusu
        h = cikis(h, c == 1)
        E[c] = h * 0.3 / dizi_gucu([h, h], sira, 0.6 * p["sinir"], kay)
    r = np.random.default_rng(77)
    sil = r.uniform(k.get("esit", 0.86), 1.0, n)
    if sira == CAPRAZ:
        for i in range(8):
            if sira[i] == sira[i - 1]:
                sil[i] *= 0.86                                             # toplayıcı hâlâ dolu: aynı sıranın ikinci darbesi zayıf ve geç çıkar
    gec = r.uniform(0, k["kolgec"], n) * HZ / 1000
    return T, E, egri(T, sira, kay, p), [round(float(x), 4) for x in sil], [round(float(x), 3) for x in gec], list(sira), list(kay)


def gurultu(r, n, H):
    return np.fft.irfft(np.fft.rfft(r.uniform(-1, 1, n)) * H, n)


def suz(n, alt, ust, n1=2, n2=2):
    f = np.fft.rfftfreq(n, 1 / HZ)
    return (f / np.maximum(1e-9, np.sqrt(f ** 2 + alt ** 2))) ** n1 / np.sqrt(1 + (f / ust) ** (2 * n2))


def birim(x):
    return x / np.sqrt(np.mean(x ** 2))


def ortak():
    r, D = np.random.default_rng(4242), {}
    t = np.arange(882) / HZ
    D["hava"] = np.array([gurultu(r, 882, suz(882, 700, 4200)) * (t / 0.004) * np.exp(1 - t / 0.004) for _ in range(8)])      # egzoz ucundaki hışırtı
    t = np.arange(331) / HZ
    D["mek"] = np.array([sum(g * np.sin(2 * np.pi * f * t + r.uniform(0, 6)) * np.exp(-s * t) for f, g, s in ((r.uniform(2300, 2700), 1, 420), (r.uniform(3700, 4300), 0.7, 520), (r.uniform(5600, 6400), 0.35, 700)))
                         * np.minimum(1, t / 0.0006) for _ in range(4)])      # supap ve itici tıkırtısı
    t = np.arange(3307) / HZ
    P = []
    for _ in range(4):                                       # gaz kesince egzozda yanan artık: kısa, geniş bantlı, borunun çınlamasıyla
        x = gurultu(r, 3307, suz(3307, 160, r.uniform(1500, 3400))) * np.minimum(1, t / 0.0008) * np.exp(-t / r.uniform(0.010, 0.022))
        x = x / np.abs(x).max() + 0.7 * np.sin(2 * np.pi * r.uniform(120, 210) * t) * np.minimum(1, t / 0.001) * np.exp(-t / 0.022)
        for ms, g in ((7.5, -0.4), (15.2, 0.22)):
            x = x + g * np.concatenate([np.zeros(int(ms * HZ / 1000)), x])[:3307]
        P.append(x * np.linspace(1, 0, 3307))
    D["patla"] = np.array(P)
    r2 = np.random.default_rng(5150)                          # ayrı zar: yukarıdaki tablolar değişmesin
    t = np.arange(1102) / HZ
    T = []
    for _ in range(4):                                       # tu: geri kaçan basıncın kanatlardan bir geçişi. Yumuşak vuruş, inen "u"
        f0 = r2.uniform(640, 760)
        u = np.sin(2 * np.pi * np.cumsum(f0 * (0.55 + 0.45 * np.exp(-t / 0.012))) / HZ)
        x = birim(gurultu(r2, 1102, suz(1102, 480, 1500, 2, 2))) * np.exp(-t / 0.011) + 1.1 * u * np.exp(-t / 0.013) + 0.35 * birim(gurultu(r2, 1102, suz(1102, 2200, 5200))) * np.exp(-t / 0.006)
        T.append(x * (1 - np.exp(-t / 0.0012)) * np.linspace(1, 0, 1102) ** 0.5)
    D["tu"] = np.array(T)
    t = np.arange(5733) / HZ
    D["pist"] = np.array([(birim(gurultu(r2, 5733, suz(5733, 2400, 8000))) * np.exp(-t / 0.035) + 0.8 * birim(gurultu(r2, 5733, suz(5733, 900, 3000))) * np.exp(-t / 0.075))
                          * (1 - np.exp(-t / 0.003)) for _ in range(2)])      # tahliye valfi: tiz başlar, inerek söner
    for a in ("hava", "mek", "patla", "tu", "pist"):
        D[a] = D[a] / np.abs(D[a]).max()
        D[a][:, -40:] *= np.linspace(1, 0, 40)

    # Tek turluk dalgalar; perdeyi çalan verir. En yüksek katları da yarı örnekleme hızının altında kalır
    a = 2 * np.pi * np.arange(2048) / 2048
    D["islik"] = np.sin(a) + 0.06 * np.sin(2 * a)
    D["vin"] = np.sin(a) + 0.42 * np.sin(2 * a + 0.7) + 0.16 * np.sin(3 * a + 1.9)

    # Döngüler: uzunlukları birbirinin katı değil, üst üste binince tekrarı seçilmez
    n = 11025
    t = np.arange(n) / HZ
    disli = 1 + 0.5 * np.sin(2 * np.pi * 6 * t)
    D["mars"] = birim((np.sin(2 * np.pi * 312 * t) + 0.5 * np.sin(2 * np.pi * 936 * t) + 0.25 * np.sin(2 * np.pi * 1560 * t)) * disli + 0.25 * gurultu(r, n, suz(n, 900, 4000))) * 0.14
    n = 26449
    f = np.fft.rfftfreq(n, 1 / HZ)
    yuv = gurultu(r, n, suz(n, 90, 420, 2, 2) + 0.35 * suz(n, 700, 1300, 2, 2))      # lastiğin yolda yuvarlanması: pes uğultu, üstünde ince hışırtı
    D["yuvar"] = birim(yuv) * 0.2
    n = 31319
    z = 1 + 0.35 * birim(gurultu(r, n, suz(n, 0.2, 1.5, 1, 2)))      # rüzgâr: yavaş dalgalanan hışırtı
    D["ruzgar"] = birim(gurultu(r, n, suz(n, 300, 900, 2, 1)) * np.clip(z, 0.3, 2)) * 0.2
    n = 22051                                                # kayan lastik: titreyen birkaç yakın ton ve sürtünme
    gez = birim(gurultu(r, n, suz(n, 1, 9, 1, 2)))
    x = np.zeros(n)
    for f0, g in ((742, 1.0), (811, 0.7), (1009, 0.45), (1490, 0.35), (1630, 0.25), (2240, 0.15)):
        tur = round(f0 * n / HZ)                             # döngünün başı sonuna bağlansın
        d = np.cumsum(gez - gez.mean()) * 0.004
        x += g * np.sin(2 * np.pi * tur * np.arange(n) / n + (d - np.linspace(0, d[-1], n)) * f0 / 742 + g * 9)
    x = x * (1 + 0.35 * birim(gurultu(r, n, suz(n, 10, 60, 1, 2)))) + 0.9 * birim(gurultu(r, n, suz(n, 600, 2600)))
    D["ciyak"] = birim(x) * 0.2
    return D


def yap():
    tablo, veri, yer = {}, [], 0

    def ekle(ad, x):
        nonlocal yer
        x = np.asarray(x, dtype=float)
        c = float(np.max(np.abs(x))) / 32700
        v = np.round(x / c).astype("<i2")
        tablo[ad] = {"yer": yer, "boyut": list(x.shape), "carpan": float(f"{c:.9g}")}
        veri.append(v.tobytes())
        yer += v.size
    motorlar = {}
    for ad in KARAKTER:
        T, E, G, sil, gec, sira, kay = karakter(ad)
        ekle(ad, T)
        ekle(ad + ".emme", E)
        ekle(ad + ".duzey", G)
        p = PAKET[ad]
        motorlar[ad] = {"ad": p["ad"], "alt": p["alt"], **{a: p[a] for a in ("rolanti", "sinir", "oranlar", "kalkis", "yukselme", "dusme", "gezinme", "ara", "kesinti")},
                        "sil": sil, "gec": gec, "sira": sira, "kay": kay, **YOK, **KARAKTER[ad]["duzey"]}
    for ad, x in ortak().items():
        ekle(ad, x)
    b = json.dumps({"hz": HZ, "boy": BOY, "izgara": IZGARA, "egri": EGRI, "motorlar": motorlar, "tablo": tablo}, ensure_ascii=False, separators=(",", ":")).encode()
    b += b" " * (-len(b) % 4)
    return b"ZMS1" + struct.pack("<I", len(b)) + b + b"".join(veri)


def ayni(a, b):
    """Kitaplık sürümü son basamağı değiştirebilir: başlık aynı, örnekler en çok 2 basamak farklı olabilir."""
    na, nb = (8 + struct.unpack("<I", x[4:8])[0] for x in (a, b))
    x, y = (np.frombuffer(v[n:], dtype="<i2").astype(int) for v, n in ((a, na), (b, nb)))
    ja, jb = (json.loads(v[8:n]) for v, n in ((a, na), (b, nb)))
    ka, kb = ([t.pop("carpan") for t in j["tablo"].values()] for j in (ja, jb))
    return ja == jb and np.allclose(ka, kb, rtol=1e-4) and len(x) == len(y) and int(np.max(np.abs(x - y))) <= 2


if __name__ == "__main__":
    yeni = yap()
    if "--denetle" in sys.argv:
        tamam = YER.exists() and ayni(YER.read_bytes(), yeni)
        print("motor.bin güncel" if tamam else "motor.bin eski: python3 -B tools/motor_tablo.py")
        raise SystemExit(0 if tamam else 1)
    YER.parent.mkdir(parents=True, exist_ok=True)
    YER.write_bytes(yeni)
    print(f"{YER.name}: {len(yeni) / 1024:.0f} KB")
