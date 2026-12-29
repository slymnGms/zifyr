#!/usr/bin/env python3
"""Çizili karta sonradan parça ekler, öteki yollara dokunmaz: yerles.json + yollar.json yerinde güncellenir. elle.py'den sonra, kart.py'den önce koşar; ikinci kez koşarsa bir şey yapmaz.
Direksiyon akım ölçeri (RS2, U11, C157): V6_S yolu servo fişinin dibinde kesilir, şönt araya girer; ince bağlar 0,1 mm ızgarada en kısa yol aranarak çizilir."""
import heapq, json, math, os, sys
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BU)
import numpy as np
import guc_devre as G
import yerlestir as T
from bakir import ALAN, DELIK
YF, LF = (os.path.join(BU, a) for a in ('yerles.json', 'yollar.json')); YR, L = json.load(open(YF)), json.load(open(LF)); y = YR['yer']
X0, Y0, X1, Y1, H, ARA = 4.5, 84.0, 27.5, 98.5, .1, .21                         # pencere; ARA: bakır aralığı (kural 0,20)
KAT = {'F': 0, '1': 1, '2': 2, 'B': 3}; YENI = ('RS2', 'U11', 'C157')
if 'RS2' in y: print('ekle: zaten var'); sys.exit()
for r in YENI: y[r] = list(T.SABIT[r])
y['R101'][1] = round(y['R101'][1] + .37, 3)                                      # U11'e yer: 0,37 mm öne; yolların ucu padin içinde kalır
KES = [q for q in L['yol'] if q[0] == 'V6_S' and q[1] == 0 and max(q[3], q[5]) > 90.05]; L['yol'] = [q for q in L['yol'] if q not in KES]
L['yol'] += [['V6_S', 0, 9.3, 90.1, 9.5, 90.9, 1.0], ['V6_S', 0, 9.5, 90.9, 9.5, 91.9, 1.0], ['V6_SRV', 0, 11.3, 92.0, 11.4, 93.2, 1.0], ['V6_SRV', 0, 11.4, 93.2, 11.96, 94.4, 1.2], ['V6_SRV', 0, 11.96, 94.4, 11.96, 94.9, 1.6]]


def padler():
    for r, (x, z, a, alt) in y.items():
        for ag, px, py, w, h, dl in T.geo(r, a, alt)[1]:
            if ag is None and not dl: continue
            yield r, ag, x + px - w / 2, z + py - h / 2, x + px + w / 2, z + py + h / 2, (0, 1, 2, 3) if dl else ((3,) if alt else (0,)), dl


def engeller(ag):
    """(kat, uzaklık fonksiyonu) listesi: başka ağların bakırı."""
    E = [[], [], [], []]; D = []
    for r, n, a, b, c, d, ks, dl in padler():
        if c < X0 - 1 or a > X1 + 1 or d < Y0 - 1 or b > Y1 + 1: continue
        if dl: D.append(((a + c) / 2, (b + d) / 2, dl / 2))
        if n != ag or n == 'NC': [E[k].append(('k', a, b, c, d)) for k in ks]
    for n, l, a, b, c, d, g in L['yol']:
        if n != ag and max(a, c) > X0 - 1 and min(a, c) < X1 + 1 and max(b, d) > Y0 - 1: E[l].append(('c', a, b, c, d, g / 2))
    for n, a, b in L['delik'] + [list(q) for q in DELIK]:
        D.append((a, b, .15))
        if n != ag: [E[k].append(('c', a, b, a, b, .3)) for k in range(4)]
    for a, b in T.VIDA: [E[k].append(('c', a, b, a, b, 3.1)) for k in range(4)]
    for n, kat, p, onc, s in ALAN:
        if s == 255 and n != ag and n != 'GND':
            xs, ys = [q[0] for q in p], [q[1] for q in p]; [E[KAT[c]].append(('k', min(xs), min(ys), max(xs), max(ys))) for c in kat]
    return E, D


GX, GZ = np.meshgrid(X0 + H * np.arange(round((X1 - X0) / H) + 1), Y0 + H * np.arange(round((Y1 - Y0) / H) + 1), indexing='ij')


def uz(e):
    """Izgaranın her noktasının engele uzaklığı."""
    if e[0] == 'k': return np.hypot(np.maximum(np.maximum(e[1] - GX, GX - e[3]), 0), np.maximum(np.maximum(e[2] - GZ, GZ - e[4]), 0))
    _, a, b, c, d, r = e; u, v = c - a, d - b; t = np.clip(((GX - a) * u + (GZ - b) * v) / (u * u + v * v), 0, 1) if u or v else 0; return np.hypot(GX - a - t * u, GZ - b - t * v) - r


def ciz(ag, bas, son, w=.2):
    """bas, son: (kat, x, y). A*: 8 yön, kat değiştirme 2 mm sayılır. İç kat 1 (toprak) kullanılmaz. son yoksa en yakın yere delik iner (toprak düzlemi)."""
    E, D = engeller(ag); U = []
    for l in range(4):
        m = np.full(GX.shape, 9.)
        for e in E[l]: m = np.minimum(m, uz(e))
        U.append(m)
    yer = np.min(U, 0) >= .3 + ARA - 1e-6
    for a, b, r in D: yer &= np.hypot(GX - a, GZ - b) >= r + .15 + .26
    for r_, n, a, b, c, d, ks, dl in padler():
        if not dl: yer &= uz(('k', a, b, c, d)) >= .32                        # pad içine delik yok: lehimi emer
    ic = lambda i, j: 0 <= i < GX.shape[0] and 0 <= j < GX.shape[1]
    acik = lambda l, i, j, r: ic(i, j) and U[l][i, j] >= r + ARA - 1e-6; delinir = lambda i, j: yer[i, j]
    ij = lambda q: (q[0], round((q[1] - X0) / H), round((q[2] - Y0) / H)); s, t = ij(bas), ij(son) if son else None; Q = [(0, 0, s, None)]; G_ = {s: 0}; O = {}
    h = lambda n: math.hypot(n[1] - t[1], n[2] - t[2]) * H if son else 0
    while Q:
        _, g, n, o = heapq.heappop(Q)
        if n in O: continue
        O[n] = o
        if n == t: break
        if not son and delinir(*n[1:]): t = n; break
        l, i, j = n; K = [((l, i + a, j + b), H * math.hypot(a, b)) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]
        if delinir(i, j): K += [((m, i, j), 2.) for m in (0, 2, 3) if m != l]
        for m, c in K:
            if m in O or m[0] == l and m != t and not acik(*m, w / 2): continue
            if g + c < G_.get(m, 1e9): G_[m] = g + c; heapq.heappush(Q, (g + c + h(m), g + c, m, n))
    assert t in O, '%s çizilemedi' % ag
    if not son: L['delik'].append([ag, round(X0 + t[1] * H, 2), round(Y0 + t[2] * H, 2)])
    yol = [t]
    while O[yol[-1]]: yol.append(O[yol[-1]])
    nk = lambda n: (round(X0 + n[1] * H, 2), round(Y0 + n[2] * H, 2)); P = yol[::-1]; k = 0; boy = 0
    while k < len(P) - 1:
        if P[k][0] != P[k + 1][0]: L['delik'].append([ag, *nk(P[k])]); k += 1; continue
        d = (P[k + 1][1] - P[k][1], P[k + 1][2] - P[k][2]); m = k + 1
        while m < len(P) - 1 and P[m + 1][0] == P[k][0] and (P[m + 1][1] - P[m][1], P[m + 1][2] - P[m][2]) == d: m += 1
        L['yol'].append([ag, P[k][0], *nk(P[k]), *nk(P[m]), w]); boy += math.dist(nk(P[k]), nk(P[m])); k = m
    assert all(abs(q[2] - q[4]) + abs(q[3] - q[5]) for q in L['yol'][-3:]); print('  %-7s %.1f mm, %d delik' % (ag, boy, sum(a[0] != b[0] for a, b in zip(P, P[1:]))))


def pad(r, no):
    x, z, a, alt = y[r]; k = T.kilif(r); q = next(q for q in k['pad'] if q[0] == no); px, py = T.donus(q[1], q[2], a, alt); return 3 if alt else 0, x + px, z + py


ciz('GND', pad('U11', '1'), pad('U11', '2')); ciz('GND', pad('U11', '1'), None); ciz('GND', pad('U11', '7'), None, .28); ciz('GND', pad('C157', '2'), None, .4)
ciz('V3_ANA', pad('C157', '1'), pad('U11', '6')); ciz('V3_ANA', (0, 13.0, 90.6), pad('C157', '1'))
# akım uçları şöntün iç yüzünden alınır (Kelvin); toprak bacakları padin yanındaki delikle düzleme iner
ciz('V6_S', (0, 9.9, 92.3), pad('U11', '10')); ciz('V6_SRV', (0, 11.0, 92.3), pad('U11', '9')); l, a, b = pad('U11', '9'); ciz('V6_SRV', (l, a, b), pad('U11', '8'))
ciz('SDA', (0, 19.0, 89.8), pad('U11', '4')); ciz('SCL', (2, 22.6, 88.5), pad('U11', '5'))
json.dump(YR, open(YF, 'w'), ensure_ascii=False, indent=0); json.dump(L, open(LF, 'w'))
