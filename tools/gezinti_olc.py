#!/usr/bin/env python3
"""Gezintinin benzetim ölçümü (../kendi-surus.md): rastgele başlangıçlar, 60 sn.   /usr/bin/python3 -B tools/gezinti_olc.py [bicim ...] [--sensorsuz] [--n 16]

Gerçek Pilot, otomatik fren ve kenar sınırı; fizik ve sensörler benzetim. Düşme sensörü takılı ve zemini görüyor sayılır (--sensorsuz: takılı değil)."""
import argparse
import math
import multiprocessing as mp
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pi"))
DIREK = ("c", 2.0, 1.5, 0.25)


def odalar():
    from tests.asistan_ortak import kutu
    d = lambda *q: [("d", *a, *b) for a, b in zip(q, q[1:] + q[:1])]      # noqa: E731
    return {"bos 5x4": kutu(-0.5, -0.5, 4.5, 3.5), "bos 4x3,2": kutu(0, 0, 4.0, 3.2), "direkli 5x4": kutu(-0.5, -0.5, 4.5, 3.5) + [DIREK],
            # 90 cm genişliğinde L geçit; başladığı uç kapalı, köşeden sonra 3,5 × 3 m odaya açılır
            "L 90 cm": d((0, 0), (3.0, 0), (3.0, 2.0), (4.0, 2.0), (4.0, 5.0), (0.5, 5.0), (0.5, 2.0), (2.1, 2.0), (2.1, 0.9), (0, 0.9))}


def bas(oda, i):
    r = random.Random(1000 + i)
    if oda == "L 90 cm":
        return r.uniform(0.3, 0.9), 0.45 + r.uniform(-0.1, 0.1), math.radians(r.uniform(-10, 10))
    x1, y1 = (3.4, 2.6) if oda == "bos 4x3,2" else (4.0, 3.0)
    x0 = 0.6 if oda == "bos 4x3,2" else 0.0
    while True:
        q = r.uniform(x0, x1), r.uniform(x0, y1), r.uniform(-math.pi, math.pi)
        if oda != "direkli 5x4" or math.dist(q[:2], DIREK[1:3]) > 0.9:
            return q


def kos(a):
    oda, i, bicim, sensorlu, sn = a
    from tests.asistan_ortak import As, olc  # noqa: F401
    D = odalar()[oda]
    q = bas(oda, i)
    d = As(q, duvar=D, tohum=i)
    if d.pay() < 0.10:
        d.kapat()
        return None
    if sensorlu:
        d.p.dusme.acik, d.p.dusme._coz = True, lambda ham: ("zemin", 0.07)
    if bicim:
        d.a.mesaj({"is": "gezintiBicim", "bicim": bicim}, 7)
    y = d.bas("gezinti")
    K, en, vm, geri, iz = d.a.kipler["gezinti"], 9.9, 0.0, 0, set()
    t = 0.0
    if y["tamam"]:
        while t < sn and K.acik:
            e = bool(getattr(K, "geri", None))
            d.adim()
            t += 0.02
            en, vm = min(en, d.pay()), max(vm, abs(d.v))
            geri += bool(getattr(K, "geri", None)) and not e
            iz.add((round(d.x / 0.5), round(d.y / 0.5)))
        d.sur(1.0)
        en = min(en, d.pay())
    o = {"oda": oda, "i": i, "tam": K.acik or t >= sn, "acildi": y["tamam"], "neden": y["yazi"] or K.neden, "t": t, "yol": d.hiz.yol, "pay": en, "v": vm, "geri": geri, "alan": len(iz), "kose": d.y > 1.6 or any(b > 3 for _, b in iz), "bas": q, "tur": abs(K.donme) / 6.283 if y["tamam"] and hasattr(K, "donme") else 0}
    d.kapat()
    return o


def main():
    A = argparse.ArgumentParser()
    A.add_argument("bicim", nargs="*")
    A.add_argument("--n", type=int, default=16)
    A.add_argument("--sn", type=float, default=60)
    A.add_argument("--oda", help="yalnız adında bu geçen odalar")
    A.add_argument("--sensorsuz", action="store_true")
    A.add_argument("--is", type=int, default=4, dest="isci")
    A.add_argument("-v", action="store_true")
    a = A.parse_args()
    O = [o for o in odalar() if not a.oda or a.oda in o]
    with mp.get_context("spawn").Pool(a.isci) as h:
        for b in a.bicim or ["kasif"]:
            S = [r for r in h.map(kos, [(o, i, b, not a.sensorsuz, a.sn) for o in O for i in range(a.n)], chunksize=1) if r]
            for oda in O:
                L = [r for r in S if r["oda"] == oda]
                neden = {}
                for r in L:
                    if not r["tam"]:
                        neden[r["neden"]] = neden.get(r["neden"], 0) + 1
                print(f"{b:8} {oda:12} {sum(r['tam'] for r in L)}/{len(L)} yol {sum(r['yol'] for r in L) / len(L):.1f} m, en dar pay {100 * min(r['pay'] for r in L):.0f} cm, en hızlı {max(r['v'] for r in L):.2f} m/sn, "
                      f"geri {sum(r['geri'] for r in L) / len(L):.1f}, gezilen {sum(r['alan'] for r in L) / len(L) / 4:.1f} m²{', köşeyi dönen ' + str(sum(r['kose'] for r in L)) if oda[0] == 'L' else ''}, tur {sum(r['tur'] for r in L) / len(L):.1f} {neden}", flush=True)
                if a.v:
                    for r in L:
                        if not r["tam"]:
                            print("     ", r["i"], [round(q, 2) for q in r["bas"]], r["neden"], round(r["t"], 1), round(r["pay"], 2), r["geri"])


if __name__ == "__main__":
    main()
