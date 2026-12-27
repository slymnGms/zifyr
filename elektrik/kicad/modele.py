#!/usr/bin/env python3
"""yerles.json → model.json: güç kartının 3D modelde (blender/v3/src/sasi.py) çizilecek parçaları, fiş ağızları ve köprü telinin güzergâhı.   python3 kicad/modele.py
Birim cm, model çerçevesi: x = (17 + x_kicad) / 10, s = (371 − y_kicad) / 10, h = kart yüzünden yükseklik. Gövde = kılıf çevresi − 0,25 mm pay."""
import json, math, os, sys
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BU)
import guc_devre as G
import yerlestir as T
from bakir import TEL
AYRI = {'X0', 'F0', 'F1', 'F3', 'J_BAT', 'J_BAL', 'J_NTC', 'J_STEER', 'J_ESCS', 'J_HALL', 'J_ESC', 'W1', 'W2'}      # sasi.py kendi çizer
RENK = {'2410': 'fuse', '4026': 'silver', 'PH-2': 'jst', 'D8x11.5-dik': 'cap'}
GOVDE = {'4026': (6.9, 6.6)}                                # yükselen gövde, akım yönünde × enine (Bourns CSS4J s. 2); kılıf çevresi ayakları da sayar, ayaklar 0,42 mm
PIM = 2                                                     # T.VIDA sırası: H3 (40.5, 26) vida değil, braketten çıkan konumlama pimi (köprü teli üstünden geçer, tornavida inemez)
CAP = 2.25                                                                                                   # 12 AWG silikon: Ø 4,5 mm
# telin orta çizgisi: Bezier denetim noktaları (x, y, kart üstünden z) mm, KiCad ekseni. Büküm ≥ 8 mm, tavan 12 mm, parçalara ≥ 0,4 mm koşullarıyla arandı.
YOL = [(16.7, 8.7, 0), (13.0, 14.8, 6.0), (18.5, 15.8, 10.3), (25.4, 29.2, 10.4), (29.1, 17.8, 7.5), (50.7, 20.1, 7.9), (40.1, 29.3, 12.1), (45.2, 26.8, 9.6), (48.8, 33.4, 8.0), (48.6, 33.2, 0)]


def egri(P, n=120):
    d = len(P) - 1; return [tuple(sum(math.comb(d, i) * (k / n) ** i * (1 - k / n) ** (d - i) * p[e] for i, p in enumerate(P)) for e in range(3)) for k in range(n + 1)]


def govdeler(y):
    for r, (x, z, a, alt) in y.items():
        k = T.geo(r, a, alt)[0]; h = T.YUK.get(G.P[r]['kilif'])
        yield r, alt, x + k[0] + .25, z + k[1] + .25, x + k[2] - .25, z + k[3] - .25, h


FIS_H = {'X0': 12.0, 'F0': 12.5, 'F1': 7.0, 'F3': 7.0, 'J_BAT': 8.4, 'J_BAL': 6.0, 'J_NTC': 4.8, 'J_STEER': 3, 'J_ESCS': 4.8, 'J_HALL': 4.8, 'J_ESC': 8.4}


def tel_olc(y):
    E = egri(YOL); boy = sum(math.dist(a, b) for a, b in zip(E, E[1:])); R = 1e9
    for a, b, c in zip(E[::6], E[6::6], E[12::6]):
        u, v, w = math.dist(a, b), math.dist(b, c), math.dist(a, c); s = (u + v + w) / 2; al = math.sqrt(max(1e-12, s * (s - u) * (s - v) * (s - w))); R = min(R, u * v * w / 4 / al)
    en = []
    for r, alt, x0, y0, x1, y1, h in govdeler(y):
        if alt or r in ('W1', 'W2') or r[:2] in ('NT', 'TP'): continue
        h = FIS_H.get(r, h); yuv = G.P[r]['kilif'] == 'D8x11.5-dik'; m = 99
        for px, py, pz in E:
            if pz < 2.2: continue                                               # soyulmuş uç
            d = max(0, math.hypot(px - (x0 + x1) / 2, py - (y0 + y1) / 2) - 4) if yuv else math.hypot(max(x0 - px, px - x1, 0), max(y0 - py, py - y1, 0))
            m = min(m, math.hypot(d, max(0, pz - h)) - CAP)
        en.append((round(m, 2), r))
    for i, (vx, vy) in enumerate(T.VIDA):                                      # vida: Ø 6 mm tornavida yolu yukarı kadar boş; pim: karttan 0,5 mm çıkar
        en.append((round(min(math.hypot(max(0, math.hypot(px - vx, py - vy) - (1.5 if i == PIM else 3)), max(0, pz - .5) if i == PIM else 0) - CAP for px, py, pz in E), 2), 'H%d' % (i + 1)))
    return E, boy, R, max(p[2] for p in E) + CAP, sorted(en)


def yaz():
    y = json.load(open(os.path.join(BU, 'yerles.json')))['yer']; c = lambda x, z: [round((17 + x) / 10, 3), round((371 - z) / 10, 3)]; P = []
    for r, alt, x0, y0, x1, y1, h in govdeler(y):
        k = G.P[r]['kilif']
        if r in AYRI or r[:2] in ('NT', 'TP') or (x1 - x0) * (y1 - y0) < 6: continue
        if k in GOVDE:
            a, b = GOVDE[k] if y[r][2] % 180 == 0 else GOVDE[k][::-1]; mx, my = (x0 + x1) / 2, (y0 + y1) / 2; x0, x1, y0, y1 = mx - a / 2, mx + a / 2, my - b / 2, my + b / 2
        P.append([r, *c((x0 + x1) / 2, (y0 + y1) / 2), round((x1 - x0) / 10, 3), round((y1 - y0) / 10, 3), h / 10, int(alt), RENK.get(k, 'chip')])
    F = {}
    for r in ('J_BAT', 'J_BAL', 'J_NTC', 'J_STEER', 'J_ESCS', 'J_HALL', 'J_ESC'):
        q = [(px + y[r][0], pz + y[r][1]) for ag, px, pz, *_ in T.geo(r, y[r][2], y[r][3])[1] if ag]; F[r] = c(sum(a for a, _ in q) / len(q), sum(b for _, b in q) / len(q))
    E, boy, R, tepe, en = tel_olc(y)
    json.dump(dict(parca=P, fis=F, f1=c(*y['F1'][:2]), f3=c(*y['F3'][:2]), f0=c(*y['F0'][:2]), vida=[c(*v) for v in T.VIDA], pim=PIM, tel=[[*c(a, b), round(z / 10, 3)] for a, b, z in E[::5]]), open(os.path.join(BU, 'model.json'), 'w'), ensure_ascii=False)
    print('%d parça, fişler %s' % (len(P), F)); print('tel: %.0f mm, en dar büküm R %.1f mm, üst nokta %.1f mm, en yakın parçalar (mm) %s' % (boy, R, tepe, en[:7]))


if __name__ == '__main__': yaz()
