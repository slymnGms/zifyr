#!/usr/bin/env python3
"""Yeni parçaları dizili ve çizili karta yerleştirir; yerleşmiş hiçbir parça, çizilmiş hiçbir yol kıpırdamaz.   python3 elektrik/kicad/ek_yer.py guc|ana eski_yerles.json eski_ag.json [tohum sayısı]
Devrede olup yerles.json'da olmayan her parça aranır: bacakları başka ağın yoluna değmeyen, aynı ağa en yakın boş yer. Kurallar kartın kendi yerleştiricisinin (yerlestir.py, ana_yerlestir.py). Ardından ek_yol.py koşar."""
import json, math, os, random, sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import numpy as np
BU = os.path.dirname(os.path.abspath(__file__)); KART = sys.argv[1]
if KART == 'guc': sys.path.insert(0, BU); import guc_devre as G, yerlestir as T, bakir as BK; KL = BU; ALT = (0, 1)
else: KL = os.path.join(BU, '..', 'ana', 'kicad'); sys.path[:0] = [KL, os.path.join(BU, '..', 'ana')]; import ana_devre as G, ana_yerlestir as T, ana_bakir as BK; ALT = (0,)
YF, LF = os.path.join(KL, 'yerles.json'), os.path.join(KL, 'yollar.json'); H = T.H; NY, NX = round(T.BOY / H), round(T.EN / H)
# ağ → ağırlık; yüksek empedanslı ve kart dışına çıkan ağlar kısa kalsın. SIKI: bütün bacakları bir arada
AGIR = {'PULS_OK': 6, 'PULS_B': 6, 'PULS_A': 2, 'V3_MOT': 3, 'SDA_M': 3, 'SCL_M': 3, 'SERT_A': 3, 'Q8_S': 2, 'U3_EN': 4, 'CHG_PRESENT_N': 2, 'Q1B_G': 4, 'Q2_G': 6, 'Q3AB_G': 4, 'Q3C_G': 4, 'U4_EN': 4, 'KILL_N': 3,
        'V3_GPS': 2, 'V3_X6': 2, 'SDA_X': 4, 'SCL_X': 4, 'ESTOP_OK': 3, 'ESTOP_F': 3, 'KILIT': 3, 'KUR': 2, 'ESTOP_SER': 2, 'IZIN_2': 2, 'CHG_ALGI': 3}
ZEMIN = {'GND', 'P'} if KART == 'guc' else {'GND', 'V3_ANA'}; SIKI = {'PULS_OK', 'PULS_B'}
YAKIN = {'C160': 'U12', 'C161': 'U12'} if KART == 'guc' else {'C125': 'U9', 'C126': 'U10', 'C127': 'U11', 'C128': 'U11', 'C129': 'U12', 'C130': 'X6', 'D7': 'X10', 'D8': 'X5', 'D9': 'X6', 'D10': 'X6', 'U12': 'X6', 'U11': 'K_GPS'}      # yanında duracağı parça
yuk = (lambda r: T.YUK[G.P[r]['kilif']]) if KART == 'guc' else T.yuk


def bakir():
    """[yüz] → {ağ: dolu hücre}: çizili yollar ve delikler (0,2 mm pay), güç alanları."""
    L = json.load(open(LF)); SOK = set(os.environ.get('SOK', '').split()); L['yol'] = [q for q in L['yol'] if q[0] not in SOK]; L['delik'] = [q for q in L['delik'] if q[0] not in SOK]; gy, gx = np.mgrid[0:NY, 0:NX] * H + H / 2; B = [defaultdict(lambda: np.zeros((NY, NX), bool)) for _ in ALT]
    def cizgi(M, x0, y0, x1, y1, r):
        a, b, c, d = (max(0, int((min(x0, x1) - r) / H) - 1), max(0, int((min(y0, y1) - r) / H) - 1), int((max(x0, x1) + r) / H) + 2, int((max(y0, y1) + r) / H) + 2); X, Y = gx[b:d, a:c], gy[b:d, a:c]; u, v = x1 - x0, y1 - y0
        t = np.clip(((X - x0) * u + (Y - y0) * v) / (u * u + v * v), 0, 1) if u or v else 0; M[b:d, a:c] |= np.hypot(X - x0 - t * u, Y - y0 - t * v) < r
    for n, l, x0, y0, x1, y1, w in L['yol'] + [[n, {'F': 0, 'B': 3}.get(k, 1), *p, *q, BK.ELLE_EN] for n, S in getattr(BK, 'ELLE', {}).items() for k, ps in S for p, q in zip(ps, ps[1:])]:
        for f in ALT:
            if l == 3 * f: cizgi(B[f][n], x0, y0, x1, y1, w / 2 + .2)
    for n, x, y in L['delik'] + [list(q) for q in BK.DELIK] + [list(q) for q in getattr(BK, 'ELLE_DELIK', [])]:
        for f in ALT: cizgi(B[f][n], x, y, x, y, .45)
    for n, kat, p, o, s in BK.ALAN:
        if n == 'GND' or s < 4: continue
        xs, ys = [q[0] for q in p], [q[1] for q in p]
        for f in ALT:
            if 'FB'[f] in kat: B[f][n][int(min(ys) / H):int(max(ys) / H) + 1, int(min(xs) / H):int(max(xs) / H) + 1] = 1
    return [dict(b) for b in B]


def topla(M): I = np.zeros((NY + 1, NX + 1), np.int32); I[1:, 1:] = np.cumsum(np.cumsum(M, 0), 1); return I


def ara(a_):
    eski, tohum, ER = a_; tur = 8; pay = .15; R = random.Random(tohum); y = {r: tuple(v) for r, v in eski.items()}; yeni = [r for r in G.P if r not in y and G.P[r]['kilif'] != 'MODULDE']
    if KART == 'ana':
        for r in list(yeni):
            if r in T.SABIT: y[r] = tuple(T.SABIT[r]); yeni.remove(r)
    taban = T.yukseklik(); taban = [taban] if KART == 'ana' else taban; dolu = [np.zeros((NY, NX), np.int16) for _ in ALT]; gy, gx = np.mgrid[0:NY, 0:NX] * H
    BA = bakir(); HEP = [topla(sum(v.astype(np.int16) for v in b.values())) for b in BA]; BI = [{n: topla(v) for n, v in b.items()} for b in BA]
    def yaz(r, s):
        x, z, a, alt = y[r]
        if KART == 'guc': Z = [np.zeros((NY, NX)), np.zeros((NY, NX))]; T.koy(r, x, z, a, alt, Z, {}, defaultdict(list)); [dolu[i].__iadd__(((Z[i] < 0) * s).astype(np.int16)) for i in ALT]; return
        k, pad, par = T.geo(r, a, alt)
        for q in ([(x + p[1] - p[3] / 2 - .25, z + p[2] - p[4] / 2 - .25, x + p[1] + p[3] / 2 + .25, z + p[2] + p[4] / 2 + .25) for p in pad] if alt else [(x + q[0], z + q[1], x + q[2], z + q[3]) for q in par]): dolu[0][T.dilim(*q)] += s
    pd = lambda r: [(q[0], y[r][0] + q[1], y[r][1] + q[2]) for q in T.geo(r, *y[r][2:])[1] if q[0] and q[0] != 'NC']
    PD = {r: pd(r) for r in y}; [yaz(r, 1) for r in y]; top = 0
    for t in range(tur):
        R.shuffle(yeni); yeni.sort(key=lambda r: (r in YAKIN, G.P[r]['kilif'] == 'TestPad', not set(G.P[r]['bacak'].values()) & SIKI)) if not t else None; top = 0
        for r in yeni:
            if r in y: yaz(r, -1); del y[r]; PD.pop(r)
            en = None; yk = PD.get(YAKIN.get(r))
            for alt in ALT:
                I = topla((taban[alt] < yuk(r)) | (dolu[alt] > 0))
                for a in (0, 90, 180, 270):
                    k, pad = T.geo(r, a, alt)[:2]; w, l = (math.ceil((k[i + 2] - k[i] + 2 * pay) / H - 1e-6) for i in (0, 1)); bos = (I[l:, w:] - I[:-l, w:] - I[l:, :-w] + I[:-l, :-w]) == 0
                    if not bos.any(): continue
                    jj, ii = np.nonzero(bos); X = gx[jj, ii] - k[0] + pay; Z = gy[jj, ii] - k[1] + pay; c = np.random.default_rng(tohum * 31 + t).uniform(0, .6, len(X)); gor = set()
                    for q in pad:
                        ag, px, py, pw, ph = q[:5]; i0, j0 = np.floor((X + px - pw / 2) / H + 1e-6).astype(int), np.floor((Z + py - ph / 2) / H + 1e-6).astype(int); i1, j1 = np.ceil((X + px + pw / 2) / H - 1e-6).astype(int), np.ceil((Z + py + ph / 2) / H - 1e-6).astype(int)
                        f = lambda Q: Q[j1, i1] - Q[j0, i1] - Q[j1, i0] + Q[j0, i0]
                        c += ((f(HEP[alt]) - (f(BI[alt][ag]) if ag in BI[alt] else 0)) > 0) * 5000.    # başka ağın bakırına değen bacak: ek_yol.py eski yolu silmez, kısa devre olurdu. SOK'taki ağlar baştan çizilir, sayılmaz
                        if ag and ag != 'NC': c += ~ER.get(ag, ER['*'])[alt][np.clip(np.round((Z + py) * 10).astype(int), 0, round(T.BOY * 10)), np.clip(np.round((X + px) * 10).astype(int), 0, round(T.EN * 10))] * 1000.    # yol çıkmayan cep
                        if not ag or ag == 'NC' or ag in gor: continue
                        if yk and any(n == ag for n, *_ in yk): c += (4 if ag != 'GND' else 2) * np.min([np.hypot(X + px - u, Z + py - v) for n, u, v in yk if n == ag], 0)
                        gor.add(ag)
                        if ag in ZEMIN: continue
                        hed = [(u, v) for L in PD.values() for n, u, v in L if n == ag]
                        if hed: c += AGIR.get(ag, .4 if ag == 'V3_ANA' else 1) * (np.mean if ag in SIKI else np.min)([np.abs(X + px - u) + np.abs(Z + py - v) for u, v in hed], 0)
                    m = int(c.argmin())
                    if en is None or c[m] < en[0]: en = (float(c[m]), round(float(X[m]), 3), round(float(Z[m]), 3), a, alt)
            if not en: return 1e9, r, y
            y[r] = en[1:]; PD[r] = pd(r); yaz(r, 1); top += en[0]
    return top, None, y


if __name__ == '__main__':
    d = json.load(open(YF)); eski = {r: v for r, v in d['yer'].items() if r in G.P}
    if set(eski) >= {r for r in G.P if G.P[r]['kilif'] != 'MODULDE'}: print('ek_yer: yeni parça yok'); sys.exit()
    sys.argv = ['ek_yol.py', KART, *sys.argv[2:4], *sys.argv[4:]]; import ek_yol as E, ek_erisim; say = defaultdict(set); [say[n].add(r) for n, L in G.aglar().items() for r, _ in L]
    ER = ek_erisim.harita(E, [n for n, L in say.items() if L - set(eski) and L & set(eski)] + ['*'])
    with ProcessPoolExecutor(6) as ex: S = sorted(ex.map(ara, [(eski, t, ER) for t in range(int(sys.argv[4]) if len(sys.argv) > 4 else 12)]), key=lambda s: s[0])
    top, yok, y = S[0]
    if yok: sys.exit('sığmadı: ' + yok)
    kotu = lambda r: [q[0] for q in T.geo(r, *y[r][2:])[1] if q[0] and q[0] != 'NC' and not ER.get(q[0], ER['*'])[y[r][3]][round((y[r][1] + q[2]) * 10), round((y[r][0] + q[1]) * 10)]]
    print('yol çıkmayan bacaklar:', {r: kotu(r) for r in y if r not in eski and kotu(r)})
    h = T.denetle(y); print('toplam %s; denetim: %s' % ([round(s[0]) for s in S[:5]], h or 'TEMİZ')); print({r: y[r] for r in y if r not in eski})
    if h: sys.exit(1)
    d['yer'] = {r: list(v) for r, v in y.items()}; json.dump(d, open(YF, 'w'), ensure_ascii=False, indent=0)
