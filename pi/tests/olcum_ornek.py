# -*- coding: utf-8 -*-
"""Ölçüm kaydı örneği ve küçük okuyucu. Üründe kaydı pi/olcum_kaydi.py yazar ve okur; burası yalnız o biçimi taklit eder."""
import gzip
import json
import math

ALAN = ["t", "v", "yol", "donme", "ax", "ay", "gaz", "direksiyon", "volt", "akim", "tur", "x", "y"]
R = 2.0                                                      # daire pist: 12,57 m


def oku(yol):
    """olcum_kaydi.oku'nun yerine: (başlık, satırlar). Yarım kalan son satır atlanır."""
    with gzip.open(yol, "rt", encoding="utf-8") as f:
        bas, S = json.loads(f.readline()), []
        for s in f:
            try:
                S.append(json.loads(s))
            except ValueError:
                break
    return bas, S


def yaz(yol, turlar, basla=1766500000.0, gec=0.2, konum=True, bas_s=3.0, son_s=2.0, olcek=(1.0,), bosluk=None):
    """turlar: [hız(u)] (u: turun 0…1 yeri). Dönüş: gerçek geçiş anları (kayıt saatinde). gec: tur sütunu bu kadar geç değişir.
    olcek: turun teker yolunun gerçek yola oranı (patinaj)."""
    L, dt = 2 * math.pi * R, 0.005
    t = s = teker = 0.0
    S, gecis, son = [], [], -1.0
    bas_yol = bas_s * turlar[0](0)

    def ornek(v, no, a, oran):
        S.append([round(t, 3), round(v * oran, 3), round(teker, 3), round(-math.degrees(v / R), 2), 0.0, 0.0, 0.3 if v > 1.5 else -0.2, 0.4, 7.9, 6.0, no,
                  round(R * math.sin(a), 3) if konum else None, round(R * math.cos(a) - R, 3) if konum else None])

    while True:
        if s < bas_yol:
            u, k = 0.0, -1
        else:
            k = int((s - bas_yol) / L)
            u = (s - bas_yol) / L - k
        if k >= 0 and k >= len(gecis):
            gecis.append(t)
        if gecis and len(gecis) > len(turlar) and t - gecis[-1] > son_s:
            break
        v = turlar[min(max(k, 0), len(turlar) - 1)](u)
        oran = olcek[min(max(k, 0), len(olcek) - 1)]
        if t - son >= 0.05 - 1e-9 and not (bosluk and bosluk[0] < t < bosluk[1]):
            no = sum(1 for g in gecis if t - g >= gec) or None
            ornek(v, no, (s - bas_yol) / R, oran)
            son = t
        t, s, teker = t + dt, s + v * dt, teker + v * oran * dt
    with gzip.open(yol, "wt", encoding="utf-8") as f:
        f.write(json.dumps({"surum": 1, "kimlik": "x", "basla": basla, "arac": "zifyr", "hz": 20, "alan": ALAN}) + "\n")
        for q in S:
            f.write(json.dumps(q) + "\n")
    return gecis
