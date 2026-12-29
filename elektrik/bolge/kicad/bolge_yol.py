#!/usr/bin/env python3
"""zone_*_yerles.json → zone_*_yollar.json: planlanan güç alanlarının dışında kalan bütün bağlantılar. Çizici GÜÇ KARTI'nınkidir (../../kicad/yol.c).   python3 bolge_yol.py F|R [tur] [tohum sayısı] [ilk tohum] [--yalniz AĞ,AĞ]
--yalniz: eldeki zone_*_yollar.json'da yalnız bu ağlar yeniden çizilir, ötekilerin yolları ve delikleri yerinde kalır (sınanmış güç yolları bozulmaz).

Sinyal 0,2 mm; 0,4 A üstü 0,5 mm; 1 A üstü 1,0 mm; 2 A üstü 1,6 mm (yer daralırsa daha ince; asıl akım planlanan alanlardan geçer). Aralık 0,2 mm, delik 0,6 / 0,3 mm. Aynı anda en çok 3 çizici."""
import json, math, os, subprocess, sys, tempfile
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BU)
import bolge_bakir as K
import bolge_yer as T
KAT = {'F': 0, '1': 1, '2': 2, 'B': 3}; YOLG = (.2, .5, 1.0, 1.6)
aglar = lambda z: {n: i for i, n in enumerate(sorted({a for q in T.kart(z).P.values() for a in q['bacak'].values() if a != 'NC'}), 1)}


def dikdortgenler(p):
    """Çokgeni yatay dilimlere böler; eğik kenarlar 0,5 mm'lik basamakla."""
    ys = {q[1] for q in p}; egik = any(a[0] != b[0] and a[1] != b[1] for a, b in zip(p, p[1:] + p[:1]))
    if egik: ys |= {min(ys) + .5 * i for i in range(int((max(ys) - min(ys)) * 2) + 1)}
    ys = sorted(ys)
    for y0, y1 in zip(ys, ys[1:]):
        o = (y0 + y1) / 2; xs = sorted(a[0] + (b[0] - a[0]) * (o - a[1]) / (b[1] - a[1]) for a, b in zip(p, p[1:] + p[:1]) if min(a[1], b[1]) < o < max(a[1], b[1]))
        for x0, x1 in zip(xs[::2], xs[1::2]): yield x0, y0, x1, y1


def girdi(z, yol, kalan=None):
    """kalan: yerinde duracak yollar (dict yol, delik); onların ağları çizilmez, yalnız engeldir."""
    KAL = {q[0] for q in kalan['yol'] + kalan['delik']} if kalan else set()
    s = T.kart(z); AG = aglar(z); ELLE = K.ELLE.get(z, {}); sinif = lambda A: 3 if A >= 2 else 2 if A >= 1 else 1 if A else 0
    with open(yol, 'w') as f:
        w = lambda *a: print(*[('%.4f' % q if isinstance(q, float) else q) for q in a], file=f); w('KENAR', .4)
        for n, i in AG.items(): A = s.AKIM.get(n, 0); w('AG', i, 1 if A else 0, 2 if n == 'GND' else sinif(A))
        for r, ag, x0, y0, x1, y1, dl, k, no in K.padler(z):
            if ag is None: x0, y0, x1, y1 = x0 - .06, y0 - .06, x1 + .06, y1 + .06
            w('PAD', AG.get(ag, -1), k, float(x0), float(y0), float(x1), float(y1), float(dl), -1 if ag in ELLE or ag in KAL else int(dl > 0 or min(x1 - x0, y1 - y0) >= .95))
        for n, L in ELLE.items():
            for kat, ps, en in L:
                for (ax, ay), (bx, by) in zip(ps, ps[1:]):
                    m = max(1, math.ceil(math.dist((ax, ay), (bx, by)) / .15)) if ax != bx and ay != by else 1; e = en / 2
                    for i in range(m):
                        xs = sorted((ax + (bx - ax) * i / m, ax + (bx - ax) * (i + 1) / m)); ys = sorted((ay + (by - ay) * i / m, ay + (by - ay) * (i + 1) / m)); w('PAD', AG[n], 1 << KAT[kat], *map(float, (xs[0] - e, ys[0] - e, xs[1] + e, ys[1] + e)), 0., -1)
        for ag, x, y in K.dikis(z): w('PAD', AG[ag], 15, x - .3, y - .3, x + .3, y + .3, .3, -1)
        for n, l, ax, ay, bx, by, g in (kalan['yol'] if kalan else ()):
            m = max(1, math.ceil(math.dist((ax, ay), (bx, by)) / .15)) if ax != bx and ay != by else 1; e = g / 2
            for i in range(m):
                xs = sorted((ax + (bx - ax) * i / m, ax + (bx - ax) * (i + 1) / m)); ys = sorted((ay + (by - ay) * i / m, ay + (by - ay) * (i + 1) / m)); w('PAD', AG[n], 1 << l, *map(float, (xs[0] - e, ys[0] - e, xs[1] + e, ys[1] + e)), 0., -1)
        for n, x, y in (kalan['delik'] if kalan else ()): w('PAD', AG[n], 15, x - .3, y - .3, x + .3, y + .3, .3, -1)
        for x, y in s.VIDA: w('YASAK', 9, float(x), float(y), float(x), float(y), 2.75); w('YASAK', 6, float(x), float(y), float(x), float(y), 1.65)
        x0, y0, x1, y1 = s.ANTEN; w('YASAK', 15, float(x0), float(y0), float(x1), float(y1), .05)
        for ag, kat, p, onc, sin in sorted(K.ALAN[z], key=lambda q: q[3]):
            for c in kat:
                for q in dikdortgenler(p):
                    if sin: w('REZ', AG[ag], KAT[c], sin, *map(float, q))
        for ag, kat, q, sin in K.AYRILAN.get(z, []): w('REZ', AG[ag], KAT[kat], sin, *map(float, q))
        if kalan: w('REZ', AG['V3_' + z], KAT['2'], int(os.environ.get('V3REZ', 12)), 0., 0., s.EN, s.BOY)      # sonradan çizilen hat 3,3 V düzlemini olabildiğince az kessin
        for ag, q in K.KAPALI[z]: w('REZ', AG[ag], KAT['2'], 255, *map(float, q))
        for ag, kat, p, onc, sin in sorted(K.ALAN[z], key=lambda q: q[3]):
            for c in kat:
                if c not in '12': continue
                for q in dikdortgenler(p): w('DUZ', 0, KAT[c], q[0] - .5, q[1] - .5, q[2] + .5, q[3] + .5)
                for q in dikdortgenler(p): w('DUZ', AG[ag], KAT[c], q[0] + .5, q[1] + .0, q[2] - .5, q[3] - .0)


def oku(z, yol):
    ad = {i: n for n, i in aglar(z).items()}; Y = []; D = set(); puan = None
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
    kalan = None; yalniz = set(sys.argv.pop(sys.argv.index('--yalniz') + 1).split(',')) if '--yalniz' in sys.argv else set(); sys.argv = [q for q in sys.argv if q != '--yalniz']
    if yalniz:
        with open(os.path.join(BU, T.kart(sys.argv[1]).dosya + '_yollar.json')) as f: e = json.load(f)
        assert not yalniz - set(aglar(sys.argv[1])), yalniz; kalan = {k: [q for q in e[k] if q[0] not in yalniz and q[0] in aglar(sys.argv[1])] for k in ('yol', 'delik')}
    z = sys.argv[1]; s = T.kart(z); tur = sys.argv[2] if len(sys.argv) > 2 else '60'; say = int(sys.argv[3]) if len(sys.argv) > 3 else 3; ilk = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(['cc', '-O3', '-DNX=%d' % (s.EN * 10 + 1), '-DNY=%d' % (s.BOY * 10 + 1), '-DVIA_REZ=%d' % K.DELIK_BEDEL[z], '-o', t + '/yol', os.path.join(BU, '..', '..', 'kicad', 'yol.c'), '-lm'], check=True); girdi(z, t + '/g', kalan)
        ps = [subprocess.Popen([t + '/yol', t + '/g', '%s/c%d' % (t, i), str(i + ilk), tur]) for i in range(min(say, 3))]; [p.wait() for p in ps]
        S = sorted((oku(z, '%s/c%d' % (t, i)) for i in range(len(ps))), key=not_ver)
    p, Y, D = S[0]
    if kalan: Y, D = kalan['yol'] + Y, kalan['delik'] + D
    print('puan %s (çakışma; 0 = hepsi çizildi); %d yol parçası, %.0f mm, %d delik + %d dikiş' % ([tuple(round(q, 1) for q in not_ver(q_)) for q_ in S], len(Y), boy(Y), len(D), len(K.dikis(z))))
    with open(os.path.join(BU, s.dosya + '_yollar.json'), 'w') as f: json.dump(dict(puan=p[0], tek=p[1], yol=Y, delik=D), f)
