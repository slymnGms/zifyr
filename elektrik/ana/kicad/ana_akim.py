#!/usr/bin/env python3
"""Güç ağlarının direnci, en dar yeri ve en yüklü deliği: karttaki GERÇEK bakır, 0,2 mm ızgarada çözülür → akim.json
    <KiCad python> ana_dok.py dok.json ;  python3 ana_akim.py dok.json

Bakır: dış 35 µm (0,49 mΩ/kare), iç 17,5 µm (0,98 mΩ/kare), delik kaplaması 25 µm, 25 °C. Akımlar netlist bütçesi (ana_devre.AKIM), dallar sigortadan sonrakilerin payı. Isı benzetimi değildir."""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageDraw
BU = os.path.dirname(os.path.abspath(__file__)); H, S = .2, 4; RS = (.49, .98, .98, .49); ARA = (.21, 1.1, .21)
X0, V5M = ('X0',), {'F_X3L': 2.2, 'F_X3R': 2.2, 'U1': .4}                     # 4,8 A: iki yan 2,2, ESP32 + sürücüler 0,4 (T)
ISLER = [('VBAT', X0, {'F5': 2.7, 'F6': 3.7, 'F7': 2.1, 'F8': 2.4, 'F10': 2.9, 'F9': .25}), ('VBAT_F', ('F5',), {'X1': 2.7}), ('VBAT_R', ('F6',), {'X2': 3.7}), ('VBAT_PI', ('F8',), {'K_PI': 2.4}), ('VBAT_PI', ('F8',), {'K_BEYIN': 2.4}),
         ('M5K_IN', ('F7',), {'U_5K': 2.1}), ('M5_IN', ('F10',), {'U_5M': 2.9}), ('V5_K', ('U_5K',), {'F_X7': 3.4}), ('V5_X7', ('F_X7',), {'X7': 3.4}), ('V5_M', ('U_5M',), V5M),
         ('V5_X3L', ('F_X3L',), {'X3L': 2.2}), ('V5_X3R', ('F_X3R',), {'X3R': 2.2}), ('CHG_P', X0, {'X5': 3}), ('CHG_N', X0, {'X5': 3}), ('BAL_BP', X0, {'X5': .5}), ('BAL_B2', X0, {'X5': .5}), ('BAL_B1', X0, {'X5': .5}), ('BAL_BN', X0, {'X5': .5}),
         ('GND', X0, {'X1': 2.7, 'X2': 3.7, 'K_PI': 2.4, 'U_5K': 2.1, 'U_5M': 2.9}), ('GND', X0, {'X1': 2.7, 'X2': 3.7, 'K_BEYIN': 2.4, 'U_5K': 2.1, 'U_5M': 2.9}), ('GND', ('U_5K',), {'X7': 3.4}), ('GND', ('U_5M',), {'X3L': 2.2, 'X3R': 2.2, 'U1': .4}), ('V3_ANA', ('U1',), {'X6': .1, 'K_GPS': .05, 'U6': .01, 'U4': .07, 'JP1': .02, 'X0': .05})]


def bakir(D, nx, ny, ox, oy):
    C = []
    for l in range(4):
        im = Image.new('1', (nx * S, ny * S)); q = ImageDraw.Draw(im); o = S / H; P = lambda p: [((x - ox) * o, (y - oy) * o) for x, y in p]
        for k, dis, ic in D['alan']:
            if k != l: continue
            m = Image.new('1', im.size); r = ImageDraw.Draw(m); r.polygon(P(dis), fill=1); [r.polygon(P(h), fill=0) for h in ic]; im.paste(1, mask=m)
        for k, x0, y0, x1, y1, w in D['yol']:
            if k == l: q.line(P([(x0, y0), (x1, y1)]), fill=1, width=max(1, round(w * o))); [q.ellipse(sum(P([(x - w / 2, y - w / 2), (x + w / 2, y + w / 2)]), ()), fill=1) for x, y in ((x0, y0), (x1, y1))]
        for x, y, d in D['delik']: q.ellipse(sum(P([(x - .3, y - .3), (x + .3, y + .3)]), ()), fill=1)
        for ref, no, ks, x0, y0, x1, y1, d in D['pad']:
            if l in ks: q.rectangle(sum(P([(x0, y0), (x1, y1)]), ()), fill=1)
        C.append(np.asarray(im, float).reshape(ny, S, nx, S).mean((1, 3)))
    return np.array(C)


def coz(D, kay, yuk):
    X = [p[0] for a in D['alan'] for p in a[1]] + [q for y in D['yol'] for q in (y[1], y[3])] + [q for p in D['pad'] for q in (p[3], p[5])]; Y_ = [p[1] for a in D['alan'] for p in a[1]] + [q for y in D['yol'] for q in (y[2], y[4])] + [q for p in D['pad'] for q in (p[4], p[6])]
    ox, oy = min(X) - 1, min(Y_) - 1; nx, ny = int((max(X) + 1 - ox) / H) + 1, int((max(Y_) + 1 - oy) / H) + 1; c = bakir(D, nx, ny, ox, oy); m = c > .05; A = np.zeros(m.shape, bool); f = np.zeros(m.shape); gz = np.zeros((3, ny, nx)); P = {}
    for ref, no, ks, x0, y0, x1, y1, d in D['pad']:
        i0, i1, j0, j1 = int((x0 - ox) / H), int(np.ceil((x1 - ox) / H)), int((y0 - oy) / H), int(np.ceil((y1 - oy) / H)); u = np.zeros(m.shape, bool); u[ks, j0:j1, i0:i1] = True; u &= m
        if ref in kay: A |= u
        if ref in yuk: P.setdefault(ref, []).append(u)
        if d: gz[:, j0:j1, i0:i1] += 200 / ((j1 - j0) * (i1 - i0))              # lehim dolu bacak deliği
    for ref, us in P.items():
        for u in us: f[u] -= yuk[ref] / len(us) / u.sum()
    assert A.any() and set(P) == set(yuk), (kay, set(yuk) - set(P)); G = np.array([1 / r for r in RS])[:, None, None]
    for x, y, d in D['delik']:
        for k in range(3): gz[k, int((y - oy) / H), int((x - ox) / H)] += np.pi * (d + .025) * .025 / (1.72e-2 * ARA[k])       # 1/mΩ
    ort = lambda u, v: np.where((u > .05) & (v > .05), 2 * u * v / (u + v + 1e-9), 0); gx, gy, gz = ort(c[:, :, 1:], c[:, :, :-1]) * G, ort(c[:, 1:], c[:, :-1]) * G, gz * m[1:] * m[:-1]
    def L(v):
        o = np.zeros_like(v); q = gx * (v[:, :, 1:] - v[:, :, :-1]); o[:, :, 1:] += q; o[:, :, :-1] -= q; q = gy * (v[:, 1:] - v[:, :-1]); o[:, 1:] += q; o[:, :-1] -= q; q = gz * (v[1:] - v[:-1]); o[1:] += q; o[:-1] -= q; return o
    k = np.zeros(m.shape); k[:, :, 1:] += gx; k[:, :, :-1] += gx; k[:, 1:] += gy; k[:, :-1] += gy; k[1:] += gz; k[:-1] += gz; k[k == 0] = 1; ic = m & ~A
    v = np.zeros(m.shape); r = f * ic; z = r / k; p = z.copy(); rz = ilk = (r * z).sum()
    for it in range(6000):
        if rz <= 1e-9 * ilk: break
        q = L(p) * ic; al = rz / (p * q).sum(); v += al * p; r -= al * q; z = r / k; y = (r * z).sum(); p = z + y / rz * p; rz = y
    jx = np.zeros(m.shape); jx[:, :, :-1] = gx * (v[:, :, 1:] - v[:, :, :-1]); jy = np.zeros(m.shape); jy[:, :-1] = gy * (v[:, 1:] - v[:, :-1]); J = np.hypot(jx, jy) / H; J[A | (f != 0)] = 0
    W = sum(((g * d ** 2).sum() for g, d in ((gx, v[:, :, 1:] - v[:, :, :-1]), (gy, v[:, 1:] - v[:, :-1]), (gz, v[1:] - v[:-1])))) / 1e3; yer = []
    for ls in ((0, 3), (1, 2)):                                                # en yoğun 0,4 mm²'nin alt sınırı: köşe tekilliğini atar, kısa boğazı kaçırmaz
        q = np.zeros_like(J); q[list(ls)] = J[list(ls)]; n = np.argsort(q.ravel())[::-1][int(.4 / H / H)]; l, j, i = np.unravel_index(n, q.shape); yer.append([round(float(q.ravel()[n]), 2), 'F12B'[l], round(float(i * H + ox), 1), round(float(j * H + oy), 1)])
    dl = max(((abs(gz[k, int((y - oy) / H), int((x - ox) / H)] * (v[k + 1, int((y - oy) / H), int((x - ox) / H)] - v[k, int((y - oy) / H), int((x - ox) / H)])), x, y) for x, y, d in D['delik'] for k in range(3)), default=(0, 0, 0))
    return dict(mV={r: round(float(-min(v[u].mean() for u in us)), 1) for r, us in P.items()}, W=round(float(W), 3), dis=yer[0], ic=yer[1], delik=[round(float(q), 2) for q in dl], tur=it)


def yap(i): ag, kay, yuk = ISLER[i]; return coz(DOK[ag], kay, yuk)


def ac(d): global DOK; DOK = d


if __name__ == '__main__':
    d = json.load(open(sys.argv[1]))
    with ProcessPoolExecutor(5, initializer=ac, initargs=(d,)) as h: R = list(h.map(yap, range(len(ISLER))))
    print('%-8s %6s %7s  %-28s %-28s %s' % ('ağ', 'A', 'W', 'dış kat A/mm', 'iç kat A/mm', 'en yüklü delik A; düşüm mV'))
    for (ag, kay, yuk), r in zip(ISLER, R): print('%-8s %6.2f %7.3f  %-28s %-28s %s %s' % (ag, sum(yuk.values()), r['W'], r['dis'], r['ic'], r['delik'], r['mV']))
    json.dump([dict(ag=ag, kaynak=kay, yuk=yuk, **r) for (ag, kay, yuk), r in zip(ISLER, R)], open(os.path.join(BU, 'akim.json'), 'w'), indent=0)
