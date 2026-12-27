#!/usr/bin/env python3
"""yerles.json → yollar.json: bütün bağlantıları çizer (yol.c, 0,1 mm ızgara).   python3 elektrik/kicad/yol.py [tur] [tohum sayısı] [ilk tohum]

Yol 0,2 mm, aralık 0,2 mm (2 oz bakırın üretim sınırı 0,16 – 0,2); güç ağlarında yer varsa 0,5 / 1,0 / 1,6 mm. Delik 0,6 / 0,3 mm."""
import json, os, subprocess, sys, tempfile
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BU)
import guc_devre as G
import yerlestir as T
from bakir import ALAN, DELIK
YR = {r: tuple(v) for r, v in json.load(open(os.path.join(BU, 'yerles.json')))['yer'].items()}
AG = {n: i for i, n in enumerate(sorted(G.aglar()), 1)}; KAT = {'F': 0, '1': 1, '2': 2, 'B': 3}
YARIM = {'V3_ANA', 'V33A', 'V33C', 'P_AO', 'V_ESC_ON', 'OND_K', 'OND_R', 'Q2_G', 'SGND', 'BEC_6V', 'ESC_SW_A', 'ESC_SW_B', 'U5_VCC'}
YOLG = (.2, .5, 1.0, 1.6)


def padler():
    for r, (x, y, a, alt) in YR.items():
        for ag, px, py, w, h, dl in T.geo(r, a, alt)[1]:
            if ag is None and not dl: continue                                # yalnız krem lehim açıklığı
            yield r, ag, x + px - w / 2, y + py - h / 2, x + px + w / 2, y + py + h / 2, dl, 15 if dl else (8 if alt else 1)


def dikdortgenler(p):
    """Dik açılı çokgeni yatay dilimlere böler."""
    ys = sorted({q[1] for q in p})
    for y0, y1 in zip(ys, ys[1:]):
        o = (y0 + y1) / 2; xs = sorted(a[0] for a, b in zip(p, p[1:] + p[:1]) if a[0] == b[0] and min(a[1], b[1]) < o < max(a[1], b[1]))
        for x0, x1 in zip(xs[::2], xs[1::2]): yield x0, y0, x1, y1


def girdi(yol):
    with open(yol, 'w') as f:
        w = lambda *a: print(*[('%.4f' % q if isinstance(q, float) else q) for q in a], file=f)
        w('KENAR', .4)
        for n, i in AG.items():
            A = G.AKIM.get(n, 0); A = 1 if n == 'U5_SW' else A; w('AG', i, 1 if A or n in YARIM else 0, 2 if n == 'GND' else 3 if A >= 3 else 1 if A or n in YARIM else 0)
        for r, ag, x0, y0, x1, y1, dl, k in padler():
            if ag is None: x0, y0, x1, y1 = x0 - .06, y0 - .06, x1 + .06, y1 + .06     # kaplamasız delik: 0,25 mm
            w('PAD', AG.get(ag, -1), k, float(x0), float(y0), float(x1), float(y1), float(dl), int(dl > 0 or min(x1 - x0, y1 - y0) >= .85))
        for ag, x, y in DELIK: w('PAD', AG[ag], 15, x - .3, y - .3, x + .3, y + .3, .3, -1)
        for x, y in T.VIDA:
            for k, r in ((9, 3.25), (6, 1.9)): w('YASAK', k, float(x), float(y), float(x), float(y), r)
        for ag, kat, p, onc, s in sorted(ALAN, key=lambda q: q[3]):
            for c in kat:
                for q in dikdortgenler(p):
                    if s: w('REZ', AG[ag], KAT[c], s, *map(float, q))
        for ag, kat, p, onc, s in sorted(ALAN, key=lambda q: q[3]):          # düzlem: delikle inilince bağlı sayılan yer
            for c in kat:
                if c not in '12': continue
                for x0, y0, x1, y1 in dikdortgenler(p):
                    if s != 255 and (ag, c) not in (('BAT_P', '1'), ('BAT_F', '1')): continue
                    w('DUZ', AG[ag] if ag in ('GND', 'P', 'ESC_N') else 0, KAT[c], x0 - .5, y0 - .5, x1 + .5, y1 + .5) if ag not in ('GND', 'P', 'ESC_N') else w('DUZ', AG[ag], KAT[c], x0 + .5, y0 + .5, x1 - .5, y1 - .5)


def oku(yol):
    ad = {i: n for n, i in AG.items()}; Y = []; D = set(); puan = None
    for s in open(yol):
        q = s.split()
        if q[0] == 'PUAN': puan = (int(q[1]), int(q[2])); continue
        n = ad[int(q[1])]; h = [tuple(map(int, t.split(','))) for t in q[2:]]; onc = None; par = None
        for x, y, l, w in h:
            if l == 4: D.add((n, x, y)); onc = None; continue
            if onc and onc[2] == l and (x, y) != onc[:2]:
                yon = (x - onc[0], y - onc[1]); g = min(w, onc[3])
                if par and par[0] == yon and par[1] == g and par[2] == l and Y[-1][4:6] == [onc[0], onc[1]]: Y[-1][4:6] = [x, y]
                else: Y.append([n, l, onc[0], onc[1], x, y, g])
                par = (yon, g, l)
            else: par = None
            onc = (x, y, l, w)
    return puan, [[n, l, x0 / 10, y0 / 10, x1 / 10, y1 / 10, YOLG[g]] for n, l, x0, y0, x1, y1, g in Y], sorted([n, x / 10, y / 10] for n, x, y in D)


ANAHTAR = {'U5_CB': 12, 'U5_RB': 8, 'U5_SW': 20, 'U5_FB': 25}                 # anahtarlama ağları en çok mm (test_kicad_kart.py aynı sınırı sınar)


def not_ver(r):
    boy = {n: sum(((a[4] - a[2]) ** 2 + (a[5] - a[3]) ** 2) ** .5 for a in r[1] if a[0] == n) for n in ANAHTAR}
    return r[0][0], sum(max(0, boy[n] - ANAHTAR[n]) for n in ANAHTAR), r[0][1]


if __name__ == '__main__':
    ilk = int(sys.argv[3]) if len(sys.argv) > 3 else 0; tur = sys.argv[1] if len(sys.argv) > 1 else '60'; say = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(['cc', '-O3', '-o', t + '/yol', os.path.join(BU, 'yol.c'), '-lm'], check=True); girdi(t + '/g')
        ps = [subprocess.Popen([t + '/yol', t + '/g', '%s/c%d' % (t, i), str(i + ilk), tur]) for i in range(say)]; [p.wait() for p in ps]
        S = sorted((oku('%s/c%d' % (t, i)) for i in range(say)), key=not_ver)
    p, Y, D = S[0]; json.dump(dict(puan=p[0], tek=p[1], yol=Y, delik=D), open(os.path.join(BU, 'yollar.json'), 'w'))
    print('puan %s (çakışma, anahtarlama ağı taşması mm, eşsiz güç deliği; 0 = hepsi çizildi); %d yol parçası, %.0f mm, %d delik' % ([tuple(round(q, 1) for q in not_ver(s)) for s in S], len(Y), sum(((a[4] - a[2]) ** 2 + (a[5] - a[3]) ** 2) ** .5 for a in Y), len(D)))
