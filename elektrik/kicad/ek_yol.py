#!/usr/bin/env python3
"""Çizili karta eklenen parçaların yollarını çizer; değişmeyen yollara dokunmaz.   python3 elektrik/kicad/ek_yol.py guc|ana eski_yerles.json eski_ag.json [tur] [tohum sayısı]
eski_ag.json: eklemeden önceki guc_devre.net.json / ana_devre.net.json (git show ile alınır); hangi bacağın ağ değiştirdiği oradan okunur. SOK="AĞ1 AĞ2": yol açmak için baştan çizilecek eski ince ağlar. Ağı değişen bacağa değen eski yol silinir, açıkta kalan uçlar budanır, kopan ve yeni bacaklar yol.c ile bağlanır.
Aynı kart için yalnız bir kez koşulur: sonuç yollar.json'a yazılır."""
import json, math, os, subprocess, sys, tempfile
from collections import defaultdict
BU = os.path.dirname(os.path.abspath(__file__)); KART = sys.argv[1]
if KART == 'guc': sys.path.insert(0, BU); import yol as M; import bakir as BK; LF = os.path.join(BU, 'yollar.json'); DER = []; ELLE = set()
else: sys.path[:0] = [os.path.join(BU, '..', 'ana', 'kicad'), os.path.join(BU, '..', 'ana')]; import ana_yol as M; import ana_bakir as BK; LF = os.path.join(BU, '..', 'ana', 'kicad', 'yollar.json'); DER = ['-DNX=901', '-DNY=1201']; ELLE = set(BK.ELLE)
if KART == 'ana': M.ALAN = [(n, k, p, o, 255 if n in ('VBAT', 'CHG_N') else 60 if k == '2' else s) for n, k, p, o, s in M.ALAN]      # eklenen yol iç kattaki besleme alanını bölmesin: ancak başka çare yoksa oradan geçer. VBAT ve CHG_N kapalı: akımları boğazlanıyor
G, T = M.G, M.T
EY = json.load(open(sys.argv[2]))['yer']; EA = {tuple(b.rsplit('-', 1)) if KART == 'guc' else tuple(b.split('-', 1)): n for n, L in json.load(open(sys.argv[3])).items() for b in L}
YA = {(r, b): n for n, L in G.aglar().items() for r, b in L}
DUZLEM = {'GND', 'P', 'ESC_N'} if KART == 'guc' else set(BK.DUZLEM); ALANLI = {q[0] for q in BK.ALAN}
yer = json.load(open(os.path.join(os.path.dirname(LF), 'yerles.json')))['yer']; L = json.load(open(LF)); assert all(yer[r] == EY[r] for r in EY), 'eski parça kıpırdamış'
AL = {(r, b): n for (r, b), n in EA.items()}                                 # eski ağ


def pads():
    """(ref, ağ, eski ağ, kutu, delik, katlar), M.padler() sırasıyla."""
    o = []
    for r, (x, y, a, alt) in yer.items():
        k = T.kilif(r); ters = defaultdict(list)
        for no in G.P[r]['bacak']: ters[k['es'].get(no, no)].append(no)
        for (no, *_), q in zip(k['pad'], T.geo(r, a, alt)[1]):
            ag, px, py, w, h, d = q[:6]; e = AL.get((r, ters[no][0])) if no and ters.get(no) else None; o.append((r, None if ag == 'NC' else ag, e, (x + px - w / 2, y + py - h / 2, x + px + w / 2, y + py + h / 2), d, (0, 1, 2, 3) if d else (3 if alt else 0,)))
    return o


PD = pads(); say = lambda s: print(s, flush=True)
uz = lambda x, y, k: math.hypot(max(k[0] - x, 0, x - k[2]), max(k[1] - y, 0, y - k[3]))
def dseg(x, y, s): u, v = s[4] - s[2], s[5] - s[3]; t = max(0, min(1, ((x - s[2]) * u + (y - s[3]) * v) / (u * u + v * v))) if u or v else 0; return math.hypot(x - s[2] - t * u, y - s[3] - t * v)
def seg_pad(s, k): n = max(1, int(math.dist(s[2:4], s[4:6]) / .1)); return min(uz(s[2] + (s[4] - s[2]) * i / n, s[3] + (s[5] - s[3]) * i / n, k) for i in range(n + 1)) - s[6] / 2


degisen = {}                                                                 # eski ağ → ağından ayrılan pad kutuları
for r, ag, e, k, d, kt in PD:
    if e and e != ag and r in EY: degisen.setdefault(e, []).append((k, kt))
YOL = [list(s) for s in L['yol']]; DL = [list(v) for v in L['delik']]; yeni_pad = {}; hedefsiz = {}; ada = set()
for n, KU in degisen.items():
    if n in ELLE: continue
    S = [s for s in YOL if s[0] == n]; V = [v for v in DL if v[0] == n]; sil = [s for s in S if any(s[1] in kt and seg_pad(s, k) < .2 for k, kt in KU)]; vs = [v for v in V if any(uz(v[1], v[2], k) < .5 for k, kt in KU)]
    S = [s for s in S if s not in sil]; V = [v for v in V if v not in vs]; P = [(k, kt) for r, ag, e, k, d, kt in PD if ag == n and r in EY and e == n]
    def bag(x, y, l, w, ben):
        return any(l in kt and uz(x, y, k) <= w / 2 for k, kt in P) or any(math.dist((x, y), v[1:]) < .31 for v in V) or any(s is not ben and s[1] == l and dseg(x, y, s) < (w + s[6]) / 2 - .02 for s in S)
    while n not in DUZLEM or KART == 'guc':                                   # açıkta kalan uçları buda
        a = [s for s in S if not (bag(*s[2:4], s[1], s[6], s) and bag(*s[4:6], s[1], s[6], s))] if n not in ALANLI else []; b = [] if n in ALANLI or n in DUZLEM else [v for v in V if len({s[1] for s in S if dseg(v[1], v[2], s) < .3} | {l for k, kt in P if uz(v[1], v[2], k) <= .3 for l in kt}) < 2]
        if not a and not b: break
        S = [s for s in S if s not in a]; V = [v for v in V if v not in b]
    if n not in ALANLI:                                                      # parçalara ayrılmış mı: en çok padli parça kalır, ötekilerin padi yeniden bağlanır
        E = [('s', s) for s in S] + [('v', v) for v in V] + [('p', p) for p in P]; ata = list(range(len(E)))
        def kok(i):
            while ata[i] != i: i = ata[i]
            return i
        def deger(a, b):
            if a[0] > b[0]: a, b = b, a
            A, B = a[1], b[1]
            if a[0] == b[0] == 's': return A[1] == B[1] and min(dseg(*A[2:4], B), dseg(*A[4:6], B), dseg(*B[2:4], A), dseg(*B[4:6], A)) < (A[6] + B[6]) / 2 - .02
            if a[0] == 's': return dseg(B[1], B[2], A) < .3 + A[6] / 2 - .02
            if a[0] == b[0]: return False
            if a[0] == 'p' and b[0] == 's': return B[1] in A[1] and seg_pad(B, A[0]) < 0
            return uz(B[1], B[2], A[0]) < .3
        for i in range(len(E)):
            for j in range(i):
                if deger(E[i], E[j]): ata[kok(i)] = kok(j)
        grup = defaultdict(list); [grup[kok(i)].append(E[i]) for i in range(len(E))]; ana = max(grup.values(), key=lambda g: (sum(q[0] == 'p' for q in g), len(g)))
        nk = [q[2:4] for t, q in ana if t == 's'] + [q[4:6] for t, q in ana if t == 's'] or [((q[0][0] + q[0][2]) / 2, (q[0][1] + q[0][3]) / 2) for t, q in ana if t == 'p']; yeni_pad[n] = []; hedefsiz[n] = []; kal = list(ana)
        for g in grup.values():                                              # kopan parça durur; ana parçaya en yakın bir bacağı yeniden bağlanır
            pp = [q[0] for t, q in g if t == 'p']
            if g is ana or not pp: continue
            kal += g; pp.sort(key=lambda k: min(uz(*u, k) for u in nk)); yeni_pad[n].append(pp[0]); hedefsiz[n] += pp[1:]; ada |= {id(q) for t, q in g}
        S = [q for t, q in kal if t == 's']; V = [q for t, q in kal if t == 'v']
    elif n in DUZLEM and KART == 'ana':                                      # iç kattaki alana deliği kalmamış parça: bacağı varsa yeni delik alır, yoksa silinir
        kal = [s for s in S if s[1] in (0, 3)]; dt = [p for p in P if len(p[1]) > 1]; ic = lambda q, x, y: sum((y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0 for (x0, y0), (x1, y1) in zip(q, q[1:] + q[:1])) % 2
        alanda = lambda v: max((o, a) for a, k_, p, o, s in BK.ALAN if k_ == '2' and ic(p, *v[1:]))[1] == n                          # delik bu ağın alanına mı iniyor
        while kal:
            g = [kal.pop()]; i = 0
            while i < len(g): y_ = [s for s in kal if s[1] == g[i][1] and min(dseg(*s[2:4], g[i]), dseg(*s[4:6], g[i]), dseg(*g[i][2:4], s), dseg(*g[i][4:6], s)) < (s[6] + g[i][6]) / 2 - .02]; g += y_; kal = [s for s in kal if s not in y_]; i += 1
            if any(p[0] for p in P if any(s[1] in p[1] and seg_pad(s, p[0]) < 0 for s in g)) and (any(dseg(v[1], v[2], s) < .3 + s[6] / 2 - .02 for s in g for v in V if alanda(v)) or any(seg_pad(s, p[0]) < 0 for s in g for p in dt)): continue
            V = [v for v in V if not any(dseg(v[1], v[2], s) < .3 for s in g)]; S = [s for s in S if s not in g]; pp = [p for p in P if any(s[1] in p[1] and seg_pad(s, p[0]) < 0 for s in g)]; yeni_pad.setdefault(n, []).extend(p[0] for p in pp); say('  %s: iç kattan kopan %d yol silindi, %d bacak yeni delik alacak' % (n, len(g), len(pp)))
        ko = [p for p in P if len(p[1]) == 1 and not any(s[1] in p[1] and seg_pad(s, p[0]) < 0 for s in S) and not any(uz(v[1], v[2], p[0]) < .3 for v in V) and p[0] not in yeni_pad.get(n, [])]
        yeni_pad.setdefault(n, []).extend(p[0] for p in ko); say('  %s: yolu silinen %d bacak yeni delik alacak' % (n, len(ko)))
    YOL = [s for s in YOL if s[0] != n or s in S]; DL = [v for v in DL if v[0] != n or v in V]; say('%-14s ağdan ayrılan %d bacak; silinen yol %d, delik %d; yeniden bağlanacak eski bacak %d' % (n, len(KU), sum(s[0] == n for s in L['yol']) - len(S), sum(v[0] == n for v in L['delik']) - len(V), len(yeni_pad.get(n, []))))
SOK = {n for n in os.environ.get('SOK', '').split() if n}; assert not SOK & (DUZLEM | ALANLI | ELLE); YOL = [s for s in YOL if s[0] not in SOK]; DL = [v for v in DL if v[0] not in SOK]; [d_.pop(n, None) for n in SOK for d_ in (yeni_pad, hedefsiz)]      # baştan çizilecek ince ağlar
eski_var = {n for n in M.AG if any(s[0] == n for s in YOL) or any(v[0] == n for v in DL)} | DUZLEM | ALANLI | ELLE


def girdi(yol):
    M.girdi(yol); s = open(yol).read().split('\n'); i = 0; o = []; mp = list(M.padler()); pq = [q for q in PD if q[1] is not None or q[4]] if KART == 'guc' else [q for q in PD]
    pq = [q for q in PD if any(abs(q[3][0] - m[2]) + abs(q[3][1] - m[3]) + abs(q[3][2] - m[4]) < 1e-6 and q[0] == m[0] for m in mp)] if len(pq) != len(mp) else pq; assert len(pq) == len(mp), (len(pq), len(mp))
    for t in s:
        if t.startswith('PAD') and i < len(mp):
            r, ag, e, k, d, kt = pq[i]; assert mp[i][0] == r and abs(mp[i][2] - k[0]) < 1e-6; i += 1; q = t.split()
            if ag and r in EY and e == ag and k not in yeni_pad.get(ag, []) and ag in eski_var: q[-1] = '-1' if ag in DUZLEM or k in hedefsiz.get(ag, []) else '-2'
            t = ' '.join(q)
        if t.strip(): o.append(t)
    for sg in YOL:
        n, l, x0, y0, x1, y1, w = sg; a = M.AG[n]; m = max(1, math.ceil(math.dist((x0, y0), (x1, y1)) / .1)); dz = x0 == x1 or y0 == y1
        for i in range(1 if dz else m):
            xs = sorted((x0, x1) if dz else (x0 + (x1 - x0) * i / m, x0 + (x1 - x0) * (i + 1) / m)); ys = sorted((y0, y1) if dz else (y0 + (y1 - y0) * i / m, y0 + (y1 - y0) * (i + 1) / m)); o.append('PAD %d %d %.4f %.4f %.4f %.4f 0 -1' % (a, 1 << l, xs[0] - w / 2, ys[0] - w / 2, xs[1] + w / 2, ys[1] + w / 2))
        if n not in DUZLEM and id(sg) not in ada: o += ['HED %d %d %d %d' % (a, l, round((x0 + (x1 - x0) * i / m) * 10), round((y0 + (y1 - y0) * i / m) * 10)) for i in range(m + 1)]
    for dl in DL:
        n, x, y = dl
        o.append('PAD %d 15 %.4f %.4f %.4f %.4f .3 -1' % (M.AG[n], x - .3, y - .3, x + .3, y + .3))
        if n not in DUZLEM and id(dl) not in ada: o += ['HED %d %d %d %d' % (M.AG[n], l, round(x * 10), round(y * 10)) for l in (0, 3)]
    open(yol, 'w').write('\n'.join(o) + '\n')


if __name__ == '__main__':
    tur = sys.argv[4] if len(sys.argv) > 4 else '60'; n = int(sys.argv[5]) if len(sys.argv) > 5 else 6
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(['cc', '-O3', *DER, '-o', t + '/yol', os.path.join(BU, 'yol.c'), '-lm'], check=True, stderr=subprocess.DEVNULL); girdi(t + '/g')
        ps = [subprocess.Popen([t + '/yol', t + '/g', '%s/c%d' % (t, i), str(i), tur]) for i in range(n)]; [p.wait() for p in ps]
        S = sorted((M.oku('%s/c%d' % (t, i)) for i in range(n)), key=lambda r: (r[0][0], len(r[2]) * 1.5 + sum(math.dist(a[2:4], a[4:6]) for a in r[1]) / 10))
    p, Y, D = S[0]; say('puan %s; eklenen %d yol, %d delik' % ([s[0][0] for s in S], len(Y), len(D)))
    if p[0]: sys.exit('bağlanamayan ya da çakışan yol var, yollar.json yazılmadı')
    L.update(yol=YOL + Y, delik=sorted(DL + D)); json.dump(L, open(LF, 'w'))
