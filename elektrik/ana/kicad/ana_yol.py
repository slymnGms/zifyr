#!/usr/bin/env python3
"""yerles.json → yollar.json: CAN dışındaki bütün bağlantılar. Çizici GÜÇ KARTI'nınkidir (../../kicad/yol.c), ızgara 901 × 1201 ile derlenir.   python3 ana_yol.py [tur] [tohum sayısı] [ilk tohum]

Sinyal 0,2 mm; V3_ANA ve küçük akımlar 0,5 mm; 2 A'in üstü 1,6 mm (yer daralırsa 1,0 / 0,5). Aralık 0,2 mm, delik 0,6 / 0,3 mm."""
import json, math, os, subprocess, sys, tempfile
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [BU, os.path.join(BU, '..')]
import ana_devre as G
import ana_yerlestir as T
from ana_bakir import ALAN, IC2_BOS, DELIK, DUZLEM, ELLE, ELLE_DELIK, ELLE_EN
AG = {n: i for i, n in enumerate(sorted(G.aglar()), 1)}; KAT = {'F': 0, '1': 1, '2': 2, 'B': 3}; YOLG = (.2, .5, 1.0, 1.6)


def padler():
    with open(os.path.join(BU, 'yerles.json')) as f: yer = json.load(f)['yer']
    for r, (x, y, a, alt) in yer.items():
        for ag, px, py, w, h, dl, no in T.geo(r, a, alt)[1]:
            if not no and not dl: continue
            yield r, None if ag == 'NC' else ag, x + px - w / 2, y + py - h / 2, x + px + w / 2, y + py + h / 2, dl, 15 if dl else (8 if alt else 1)


def dikdortgenler(p):
    """Çokgeni 1 mm'lik (ya da köşelerde bölünen) yatay dilimlere böler; eğik kenarlar içten yaklaşık."""
    ys = {q[1] for q in p}; egik = any(a[0] != b[0] and a[1] != b[1] for a, b in zip(p, p[1:] + p[:1]))
    if egik: ys |= {min(ys) + .5 * i for i in range(int((max(ys) - min(ys)) * 2) + 1)}
    ys = sorted(ys)
    for y0, y1 in zip(ys, ys[1:]):
        o = (y0 + y1) / 2; xs = sorted(a[0] + (b[0] - a[0]) * (o - a[1]) / (b[1] - a[1]) for a, b in zip(p, p[1:] + p[:1]) if min(a[1], b[1]) < o < max(a[1], b[1]))
        for x0, x1 in zip(xs[::2], xs[1::2]): yield x0, y0, x1, y1


def girdi(yol):
    with open(yol, 'w') as f:
        w = lambda *a: print(*[('%.4f' % q if isinstance(q, float) else q) for q in a], file=f); w('KENAR', .4)
        for n, i in AG.items(): A = G.AKIM.get(n, 0); w('AG', i, 1 if A else 0, 2 if n == 'GND' else 3 if A >= 2 else 1 if A else 0)
        for r, ag, x0, y0, x1, y1, dl, k in padler():
            if ag is None: x0, y0, x1, y1 = x0 - .06, y0 - .06, x1 + .06, y1 + .06
            w('PAD', AG.get(ag, -1), k, float(x0), float(y0), float(x1), float(y1), float(dl), -1 if ag in ELLE else int(dl > 0 or min(x1 - x0, y1 - y0) >= .85))
        for n, L in ELLE.items():
            for kat, ps in L:
                for (ax, ay), (bx, by) in zip(ps, ps[1:]):
                    m = max(1, math.ceil(math.dist((ax, ay), (bx, by)) / .15)) if ax != bx and ay != by else 1; e = ELLE_EN / 2
                    for i in range(m):
                        xs = sorted((ax + (bx - ax) * i / m, ax + (bx - ax) * (i + 1) / m)); ys = sorted((ay + (by - ay) * i / m, ay + (by - ay) * (i + 1) / m)); w('PAD', AG[n], 1 << KAT[kat], *map(float, (xs[0] - e, ys[0] - e, xs[1] + e, ys[1] + e)), 0., -1)
        for ag, x, y in ELLE_DELIK + DELIK: w('PAD', AG[ag], 15, x - .3, y - .3, x + .3, y + .3, .3, -1)
        for x, y in T.VIDA: w('YASAK', 9, float(x), float(y), float(x), float(y), 3.25); w('YASAK', 6, float(x), float(y), float(x), float(y), 1.9)
        for (x, y), r in [(T.DELIK_8, 4.3)] + [(p, 3.1) for p in T.DELIK_56]: w('YASAK', 15, float(x), float(y), float(x), float(y), r)
        for u0, v0, u1, v1 in (T.ANTEN, *T.AYAK): w('YASAK', 15, float(u0), float(T.BOY - v1), float(u1), float(T.BOY - v0), .05)
        for k in IC2_BOS: w('YASAK', 4, *map(float, k), .05)
        for ag, kat, p, onc, s in sorted(ALAN, key=lambda q: q[3]):
            for c in kat:
                for q in dikdortgenler(p):
                    if s: w('REZ', AG[ag], KAT[c], s, *map(float, q))
        for ag, kat, p, onc, s in sorted(ALAN, key=lambda q: q[3]):
            for c in kat:
                if c not in '12': continue
                for x0, y0, x1, y1 in dikdortgenler(p):
                    w('DUZ', 0, KAT[c], x0 - .5, y0 - .5, x1 + .5, y1 + .5)
                for x0, y0, x1, y1 in dikdortgenler(p): w('DUZ', AG[ag], KAT[c], x0 + .5, y0 + .0, x1 - .5, y1 - .0)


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


boy = lambda Y: sum(math.dist(a[2:4], a[4:6]) for a in Y)
not_ver = lambda r: (r[0][0], r[0][1] * 5 + len(r[2]) * 1.5 + boy(r[1]) / 10)

if __name__ == '__main__':
    tur = sys.argv[1] if len(sys.argv) > 1 else '60'; say = int(sys.argv[2]) if len(sys.argv) > 2 else 4; ilk = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(['cc', '-O3', '-DNX=901', '-DNY=1201', '-o', t + '/yol', os.path.join(BU, '..', '..', 'kicad', 'yol.c'), '-lm'], check=True); girdi(t + '/g')
        ps = [subprocess.Popen([t + '/yol', t + '/g', '%s/c%d' % (t, i), str(i + ilk), tur]) for i in range(min(say, 5))]; [p.wait() for p in ps]
        S = sorted((oku('%s/c%d' % (t, i)) for i in range(len(ps))), key=not_ver)
    p, Y, D = S[0]
    with open(os.path.join(BU, 'yollar.json'), 'w') as f: json.dump(dict(puan=p[0], tek=p[1], yol=Y, delik=D), f)
    print('puan %s (çakışma; 0 = hepsi çizildi); %d yol parçası, %.0f mm, %d delik' % ([tuple(round(q, 1) for q in not_ver(s)) for s in S], len(Y), boy(Y), len(D)))
