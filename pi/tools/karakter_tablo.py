#!/usr/bin/env python3
"""Sürüş karakterlerini benzetimde aynı komutla karşılaştırır (surus-karakteri.md'deki tablolar):
    python3 pi/tools/karakter_tablo.py
Araç ve zemin modeldir: gerçek ölçüm değil. mu: tekerleğin yere tutunması (kaygan ≈ 0,15–0,3)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.test_karakter import DT, Arac, bm, kr            # noqa: E402
from tests.test_park_asistan import SahteZaman              # noqa: E402

bm.time = SahteZaman()
tr = lambda x, n=2: "—" if x is None else f"{x:.{n}f}".replace(".", ",")      # noqa: E731


def kalkis(ad, t=1.0, mod=2):
    """Engelsiz tam gaz: 1. saniyedeki hız, en yüksek hız."""
    a, v1, en = Arac(ad, mod=mod, asistan=False), None, 0.0
    for i in range(500):
        a.adim(t)
        en = max(en, a.p.v)
        if i == 49:
            v1 = a.p.v
    return v1, en


def fren(ad, mu):
    """1,5 m/sn'den kolu yarıya kadar geri çekme ve tam çekme: durma yolu."""
    o = []
    for t in (-0.5, -1.0):
        a = Arac(ad, asistan=False, mu=mu)
        a.adim(0.3)
        a.p.v, x = 1.5, a.x
        while a.p.v > 0:
            a.adim(t)
        o.append(a.x - x)
    return o


def duvar(ad, mu):
    """6 m ötedeki duvara tam gaz, asistan açık: en yüksek hız, frenin başladığı mesafe, kalan mesafe."""
    a, en, bas = Arac(ad, bosluk=6.0, mu=mu), 0.0, None
    for _ in range(900):
        a.adim(1.0)
        en = max(en, a.p.v)
        if bas is None and a.p.pa.brake > 0.05:
            bas = 6.0 - a.x
        if a.x > 6.3:
            break
    k = 6.0 - a.x
    return en, bas, None if k <= 0 else k


print("Aynı komut: Zifiri, tam gaz, asistan kapalı; fren 1,5 m/sn'den\n")
print("| Karakter | 1 sn sonra (m/sn) | En yüksek hız (km/sa) | Yarım fren yolu (m) | Tam fren yolu (m) |\n|---|---|---|---|---|")
for ad in kr.SIRA:
    (v1, en), (y, tam) = kalkis(ad), fren(ad, None)
    print(f"| {kr.KARAKTERLER[ad]['ad']} | {tr(v1)} | {tr(en * 3.6, 1)} | {tr(y)} | {tr(tam)} |")
print("\nAynı komut: Zifiri, 6 m ötedeki duvara tam gaz, asistan açık\n")
print("| Karakter | Zemin | En yüksek hız (km/sa) | Fren başlar (m kala) | Durduğu yer (m kala) |\n|---|---|---|---|---|")
for ad in kr.SIRA:
    for zemin, mu in (("tutunan", None), ("kaygan, mu 0,30", 0.30), ("çok kaygan, mu 0,15", 0.15)):
        en, bas, k = duvar(ad, mu)
        print(f"| {kr.KARAKTERLER[ad]['ad']} | {zemin} | {tr(en * 3.6, 1)} | {tr(bas)} | {'**çarptı**' if k is None else tr(k)} |")
