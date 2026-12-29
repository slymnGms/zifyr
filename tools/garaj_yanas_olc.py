#!/usr/bin/env python3
"""Garaja geri geri yanaşmanın benzetim ölçümü (../garaj.md § 4, ../notlar/garaj-pit.md § 3).

    /usr/bin/python3 -B tools/garaj_yanas_olc.py 200 [--cizgi blender/v3/out/garaj_arac.npz] [--is 6]

Gerçek Pilot, gerçek işaret tanıma (yapay görüntü), gerçek otomatik fren; araç fiziği, bordür ve sensörler benzetim. Başlangıç, kamera
hatası, motor gücü ve direksiyon kaçıklığı rastgeledir, tohum sabittir.
--tara: fren ağzı hangi duruşlardan engel sayıyor (sürmeden, geometriyle)."""
import argparse
import json
import math
import multiprocessing as mp
import random
import sys
from pathlib import Path

KLASOR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KLASOR / "pi"))
HAL = ("standart", "guc", "hiz", "gizlilik")
RAY = 0.23                                                   # tek garajda kapı raylarının iç yarısı (ilk 5 cm), sonra duvar 0.24


def baslangic(tip, r):
    if tip == "tek":
        return r.uniform(0.45, 1.0), r.uniform(-0.20, 0.20), math.radians(r.uniform(-15, 15))
    return r.uniform(0.30, 0.55), r.uniform(-0.12, 0.12), math.radians(r.uniform(-12, 12))      # yol 130 cm: daha uzağa burun sığmaz


def kos(a):
    tip, no = a
    from tests.garaj_ortak import GarajDunya, gy
    r = random.Random(f"{tip}{no}")
    bas = baslangic(tip, r)
    d = GarajDunya(tip, bas, tohum=no, kazanc=r.uniform(0.85, 1.25), dir_kay=r.uniform(-1.0, 1.0),
                   kamera_hata=(r.uniform(0.98, 1.02), r.uniform(-1, 1), r.uniform(-1, 1)))
    y = d.gorev()
    iz = []
    s = d.bitir(her=lambda d: iz.append((d.x, d.y, d.yon))) if y["tamam"] else {**d.G.durum(), "kod": "red", "yazi": y["yazi"]}
    kuyruk = min((q[0] for q in iz), default=bas[0]) - 0.121
    o = {"tip": tip, "no": no, "bas": [round(bas[0], 3), round(bas[1], 3), round(math.degrees(bas[2]), 1)], "durum": s["durum"], "kod": s["kod"], "yazi": s["yazi"],
         "x": d.x, "y": d.y, "aci": math.degrees(d.yon), "deneme": d.G.K.deneme, "esik": d.esikte, "kacti": d.kacti, "oturdu": s["oturdu"],
         "tasma": max(0.0, d.x + 0.455), "kuyruk": kuyruk, "iz": [[round(q, 4) for q in z] for z in iz[::5]], "tahmin": s["yan_m"], "sure": round(len(iz) * 0.02, 1)}
    d.kapat()
    return o


def yari(tip, x, np):
    if tip == "tek":
        return np.where(x > 0, 9.0, np.where(x > -0.05, RAY, 0.24))
    from tests.garaj_ortak import YAN
    q = sorted(YAN["pit"])
    return np.where(x > 0, 9.0, np.interp(x, [a[0] for a in q], [a[1] for a in q]))


def paylar(L, cizgi):
    """Kit başına yolda yan duvara en dar pay (m): sürüş yolu aynı, dış çizgi kitin kendisi."""
    import numpy as np
    D, o = np.load(cizgi), {}
    for h in HAL:
        p = np.concatenate([D[h], D[h + "_teker"]]).reshape(-1, 3) / 100
        dil = np.round(p[:, 1] * 200) / 200
        c = np.array([[np.abs(p[dil == q][:, 0]).max(), -q] for q in np.unique(dil)])      # (yarı en, arka akstan ileri)
        en = 9.0
        for r in L:
            for x, y, th in r["iz"]:
                X = x + c[:, 1] * math.cos(th)
                Y = np.abs(y + c[:, 1] * math.sin(th)) + c[:, 0] * math.cos(th)
                en = min(en, float((yari(r["tip"], X, np) - Y).min()))
        o[h] = en
    return o


def tara():
    """Düz geri giderken fren gözün ağzını engel saymadan geçilebilen duruşlar: ±7 cm, ±6°."""
    from tests.garaj_ortak import GarajDunya
    from tests.test_park_asistan import olc
    for tip in ("tek", "pit"):
        d = GarajDunya(tip, (0.6, 0, 0))
        dur = d.p.pa.a["stop_m"]

        def kalan(x, y, a, koni):
            d.x, d.y, d.yon = x, y, math.radians(a)
            E = [d.cevir(e) for e in d.duvar]
            U = [{**u, "d": m, "st": "clear" if m is None else "ok"} for u in d.p.sonar.units.values() for m in [olc(u, E, koni=koni)]]
            r = d.p.pa.path_dist(U, 0.0, -1)
            return 9.0 if r is None else r
        for koni in (35, 25, 15, 7):
            say = sum(all(kalan(0.6 - 0.04 * i, y, a, koni) >= dur for i in range(20)) for y in (-.07, -.05, -.03, -.015, 0, .015, .03, .05, .07) for a in range(-6, 7, 2))
            print(f"{tip}: gerçek yarım açı {koni}°: 63 duruşun {say} tanesinden ağız geçiliyor")
        d.kapat()


def main():
    A = argparse.ArgumentParser()
    A.add_argument("n", type=int)
    A.add_argument("--tara", action="store_true")
    A.add_argument("--cizgi", default=str(KLASOR / "blender/v3/out/garaj_arac.npz"))
    A.add_argument("--is", type=int, default=4, dest="isci")
    A.add_argument("--yaz")
    a = A.parse_args()
    if a.tara:
        return tara()
    with mp.get_context("spawn").Pool(a.isci, maxtasksperchild=20) as h:
        S = h.map(kos, [(t, i) for t in ("tek", "pit") for i in range(a.n)], chunksize=2)
    if a.yaz:
        Path(a.yaz).write_text(json.dumps(S))
    for tip in ("tek", "pit"):
        L = [r for r in S if r["tip"] == tip]
        hiza = [r for r in L if r["kod"] in ("engel", "iceride") and abs(r["y"]) <= 0.07 and abs(r["aci"]) <= 6 and not r["kacti"]]
        gir = [r for r in hiza if r["kod"] == "iceride"]
        otur = [r for r in gir if r["oturdu"]]
        nedir = {}
        for r in L:
            nedir[r["kod"]] = nedir.get(r["kod"], 0) + 1
        sira = lambda q: sorted(q) or [float("nan")]      # noqa: E731
        yuzde = lambda q, p: sira(q)[min(len(sira(q)) - 1, int(p * len(q)))]      # noqa: E731
        print(f"{tip}: {len(L)} başlangıç; ağza hizalı geldi {len(hiza)}, göze girdi {len(gir)}, tam oturdu {len(otur)}; sonuçlar {nedir}")
        print(f"   duruşta yan sapma cm: ortanca {100 * yuzde([abs(r['y']) for r in hiza], .5):.1f}, onda dokuz {100 * yuzde([abs(r['y']) for r in hiza], .9):.1f}, en kötü {100 * sira([abs(r['y']) for r in hiza])[-1]:.1f}; "
              f"açı: {yuzde([abs(r['aci']) for r in hiza], .5):.1f} / {yuzde([abs(r['aci']) for r in hiza], .9):.1f} / {sira([abs(r['aci']) for r in hiza])[-1]:.1f}°")
        print(f"   burun ağızdan taşıyor cm: ortanca {100 * yuzde([r['tasma'] for r in hiza], .5):.1f}, en çok {100 * sira([r['tasma'] for r in hiza])[-1]:.1f}; yeniden hizalanma {[sum(r['deneme'] == k for r in hiza) for k in (1, 2, 3, 4)]}; süre ortanca {yuzde([r['sure'] for r in hiza], .5):.0f} sn; huniden taşan {sum(r['kacti'] for r in L)}")
        if Path(a.cizgi).exists():
            print("   en dar yan pay cm:", ", ".join(f"{k} {100 * v:.1f}" if v < 1 else f"{k} girmedi" for k, v in paylar(L, a.cizgi).items()))


if __name__ == "__main__":
    main()
