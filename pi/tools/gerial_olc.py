#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Geri çıkmanın hata tablosu (../geri-cikma.md): her yol biçimi ve uzunluğu için çok sayıda sahte araç, her biri başka teker ve
jiroskop hatasıyla. Donanım gerekmez.   cd pi && python3 -B tools/gerial_olc.py [--adet 30] [--boy 2 4 6 8] [--kat 1]"""
import argparse
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
SEKIL = ("düz", "S viraj", "dar L")


def bir(is_):
    """Bir deneme. Dönüş: (yolun başına uzaklık, yoldan en çok sapma, yön hatası °, tahmin, bitti mi, neden)"""
    from tests import gerial_ortak as G
    sekil, boy, tohum, kat = is_
    d = G.Dunya(G.Hata(tohum, kat), hizli=True)
    try:
        d.m.c.update(tahmin_m=9.0)                           # sınırın ötesi de ölçülsün
        d.m.iz.en_uzun = 99.0
        d.sur(10)
        d.ileri({"düz": G.duz, "S viraj": G.s_viraj, "dar L": G.dar_l(boy)}[sekil], boy)
        tahmin, en = d.m.telemetri()["geriIz"]["hata"], [0.0]
        d.geri(her=lambda d: en.__setitem__(0, max(en[0], d.en_yakin())), en_cok_s=200)
        x, y, a = d.yer
        return math.hypot(x, y), max(en[0], abs(y)), abs(math.degrees(a)), tahmin, d.m.tamam, d.m.neden
    finally:
        d.kapat()


def yuzde(l, p):
    l = sorted(l)
    return l[min(len(l) - 1, int(math.ceil(p * len(l))) - 1)]


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--adet", type=int, default=30)
    a.add_argument("--boy", type=float, nargs="+", default=[2, 4, 6, 8])
    a.add_argument("--kat", type=float, default=1.0, help="hata büyüklüğü çarpanı (0: kusursuz ölçüm)")
    a.add_argument("--is", dest="is_", type=int, default=4, help="aynı anda çalışan süreç")
    a = a.parse_args()
    print(f"{a.adet} deneme, hata çarpanı {a.kat:g}. cm; yarısı / %95'i / en kötüsü bunun altında")
    print("| Yol | Boy | Başa uzaklık | Yoldan en çok sapma | Yön hatası (%95) | Tahminin altında kalan | Sonuna varan |\n|---|---|---|---|---|---|---|")
    with ProcessPoolExecutor(a.is_) as h:
        for sekil in SEKIL:
            for boy in a.boy:
                r = list(h.map(bir, [(sekil, boy, 100 + i, a.kat) for i in range(a.adet)]))
                u, s = ([100 * q[i] for q in r] for i in (0, 1))
                ic = sum(q[0] <= q[3] for q in r)
                print(f"| {sekil} | {boy:g} m | {yuzde(u, .5):.0f} / {yuzde(u, .95):.0f} / {max(u):.0f} | {yuzde(s, .5):.0f} / {yuzde(s, .95):.0f} / {max(s):.0f} "
                      f"| {yuzde([q[2] for q in r], .95):.1f}° | %{100 * ic / len(r):.0f} (± {100 * sum(q[3] for q in r) / len(r):.0f} cm) | {sum(q[4] for q in r)}/{len(r)} |", flush=True)
                for n in sorted({q[5] for q in r if not q[4]}):
                    print(f"  durdu: {n} × {sum(q[5] == n for q in r)}")


if __name__ == "__main__":
    main()
