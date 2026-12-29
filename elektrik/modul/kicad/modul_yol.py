#!/usr/bin/env python3
"""<kart>_yerles.json → <kart>_yollar.json. Çizici GÜÇ KARTI'nınkidir (../../kicad/yol.c); iki iç kat kapatılıp iki katlı kullanılır.   python3 modul_yol.py [KART …] [-t tur] [-n tohum]
Sinyal 0,2 mm (PARK 0,15; aralık 0,15; delik 0,45 / 0,2); güç 0,5 / 1,0 / 1,6 mm (0 / 1 / 2 A üstü). Aralık 0,2 mm, delik 0,6 / 0,3 mm."""
import json, math, os, subprocess, sys, tempfile
from matplotlib.path import Path
import numpy as np
import modul_bakir as K
import modul_yer as Y
L = Y.kopya('bolge_yol'); L.K, L.T = K, Y.T; BU = Y.BU; KAT = L.KAT


def girdi(ad, yol):
    s = Y.kart(ad); AG = L.aglar(ad); sinif = lambda A: 3 if A >= 2 else 2 if A >= 1 else 1 if A >= .3 else 0
    with open(yol, 'w') as f:
        w = lambda *a: print(*[('%.4f' % q if isinstance(q, float) else q) for q in a], file=f); w('KENAR', .4); yok = 399
        for n, i in AG.items(): A = s.AKIM.get(n, 0); w('AG', i, 1 if A >= .3 else 0, 1 if n == 'GND' else sinif(A))
        for r, ag, x0, y0, x1, y1, dl, k, no in K.padler(ad):
            if ag is None and min(x1 - x0, y1 - y0) > .4: x0, y0, x1, y1 = x0 - .06, y0 - .06, x1 + .06, y1 + .06
            w('PAD', AG.get(ag, -1), k, *map(float, (x0, y0, x1, y1, dl)), -1 if ag in K.ELLE.get(ad, {}) else int(dl > 0 or min(x1 - x0, y1 - y0) >= .95))
        for n, Q in K.ELLE.get(ad, {}).items():
            for kat, ps, en in Q:
                for (ax, ay), (bx, by) in zip(ps, ps[1:]):
                    m = max(1, math.ceil(math.dist((ax, ay), (bx, by)) / .15)) if ax != bx and ay != by else 1; e = en / 2
                    for i in range(m): xs, ys = (sorted((p0 + (p1 - p0) * i / m, p0 + (p1 - p0) * (i + 1) / m)) for p0, p1 in ((ax, bx), (ay, by))); w('PAD', AG[n], 1 << KAT[kat], *map(float, (xs[0] - e, ys[0] - e, xs[1] + e, ys[1] + e)), 0., -1)
        for ag, x, y in K.dikis(ad): w('PAD', AG[ag], 15, x - .3, y - .3, x + .3, y + .3, .3, -1)
        r = 2.25 if s.DELIK == 'M2,5' else 2.0                                 # vida başının altı
        for x, y in s.VIDA: w('YASAK', 9, float(x), float(y), float(x), float(y), r)
        if s.KATLAR == 4: w('DUZ', AG['GND'], 1, 0., 0., s.EN, s.BOY)           # PARK: 1. iç kat kesintisiz toprak
        else: [w('REZ', yok, q, 255, 0., 0., s.EN, s.BOY) for q in (1, 2)]      # iç kat yok: içinden yol geçmez, delik geçer
        nx, ny = int(s.EN * 10) + 1, int(s.BOY * 10) + 1; yy, xx = np.mgrid[0:ny, 0:nx] / 10.; ic = Path(s.dis()).contains_points(np.c_[xx.ravel(), yy.ravel()], radius=1e-6).reshape(ny, nx) | (xx < .15) | (yy < .15) | (xx > s.EN - .15) | (yy > s.BOY - .15)
        if ad in ('PARK', 'BURUN'):                                          # dikdörtgen olmayan dış hat: dışarısı yasak
            for j in range(ny):
                i = 0
                while i < nx:
                    if ic[j, i]: i += 1; continue
                    e = i
                    while e < nx and not ic[j, e]: e += 1
                    w('YASAK', 15, i / 10, j / 10, (e - 1) / 10, j / 10, .4); i = e
        for ag, kat, p, onc, sin in sorted(K.ALAN[ad], key=lambda q: q[3]):
            for q in L.dikdortgenler(p):
                if sin: w('REZ', AG[ag], KAT[kat], sin, *map(float, q))
                if ad[:3] == 'KAM' and kat == '2': w('DUZ', AG[ag], 2, *map(float, q))      # güç düzlemi


def ciz(ad, tur, say):
    s = Y.kart(ad)
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(['cc', '-O3', '-DNX=%d' % round(s.EN * 10 + 1), '-DNY=%d' % round(s.BOY * 10 + 1), '-DVIA_REZ=0', '-DINCE_R=%.3ff' % (s.KURAL[0] / 2), '-DDELIK_R=%.3ff' % (s.KURAL[2] / 2), '-DARALIK=%.3ff' % s.KURAL[1], '-o', t + '/yol', os.path.join(BU, '..', '..', 'kicad', 'yol.c'), '-lm'], check=True); girdi(ad, t + '/g')
        ps = [subprocess.Popen([t + '/yol', t + '/g', '%s/c%d' % (t, i), str(i), str(tur)], stderr=subprocess.DEVNULL) for i in range(say)]; [p.wait() for p in ps]; S = sorted((L.oku(ad, '%s/c%d' % (t, i)) for i in range(say)), key=L.not_ver)
    p, Y_, D = S[0]; Y_ = [[*q[:6], s.KURAL[0]] if q[6] == .2 else q for q in Y_]; print('%-6s puan %s; %d yol parçası, %.0f mm, %d delik' % (ad, [q[0][0] for q in S], len(Y_), L.boy(Y_), len(D)))
    with open(os.path.join(BU, s.dosya + '_yollar.json'), 'w') as f: json.dump(dict(puan=p[0], tek=p[1], yol=Y_, delik=D), f)
    return p[0]


if __name__ == '__main__':
    a = sys.argv[1:]; al = lambda b, v: int(a.pop(a.index(b) + 1)) if b in a else v; tur, n = al('-t', 70), al('-n', 4)
    sys.exit(any([ciz(ad, tur, n) for ad in [q for q in a if q[0] != '-'] or Y.ADLAR]))
