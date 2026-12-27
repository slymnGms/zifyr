# -*- coding: utf-8 -*-
"""kart.py - gercek delikli devre karti agi. Yerel cerceve: x saga 0..W, y YUKARI (0 .. -H, KiCad y'nin tersi), ust yuz z = 0, alt z = -t. mm."""
import math
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from .alet import PI


def levha(y, W, H, delikler, doku, t=1.6, dis=None, r=.0, kaplama='altin'):
    """delikler: [(x, y_kicad, cap, kaplamali, uzunluk2)] ; doku: (ust malzeme, alt malzeme). dis: ozel dis cizgi [(x, y_kicad)]."""
    if dis is None:
        if r > 0:
            dis = []
            for cx, cy, a0 in ((r, r, 180), (W - r, r, 270), (W - r, H - r, 0), (r, H - r, 90)):
                dis += [(cx + r * math.cos(math.radians(a0 + 90 * i / 8)), cy + r * math.sin(math.radians(a0 + 90 * i / 8))) for i in range(9)]
        else:
            dis = [(0, 0), (W, 0), (W, H), (0, H)]
    dis = [(x, -q) for x, q in dis]
    if sum(dis[i - 1][0] * dis[i][1] - dis[i][0] * dis[i - 1][1] for i in range(len(dis))) < 0:
        dis = dis[::-1]
    V = [Vector(p) for p in dis]
    F = [list(range(len(dis)))]
    hal = []
    for d in delikler:
        x, q, c, kp = d[:4]
        L = d[4] if len(d) > 4 else 0.0                      # dikey yarik boyu
        k = 28 if c > 1.2 else 18
        p = []
        for i in range(k):
            a = -2 * PI * i / k                              # saat yonu: delik
            sy = (L / 2) * (1 if math.sin(a) > 1e-9 else (-1 if math.sin(a) < -1e-9 else 0))
            p.append((x + c / 2 * math.cos(a), -q + c / 2 * math.sin(a) + sy))
        b = len(V)
        V += [Vector(v) for v in p]
        F.append(list(range(b, b + k)))
        hal.append((p, kp, x, -q))
    vo, _e, fo, *_ = delaunay_2d_cdt(V, [], F, 2, 1e-5)      # 2: yalniz sinir icindeki ucgenler
    nok = [(p, x, q) for p, _k, x, q in hal]

    def delikte(c):
        for (p, x, q), d in zip(nok, delikler):
            L = d[4] if len(d) > 4 else 0
            if abs(c.x - x) < d[2] / 2 and max(0, abs(c.y - q) - L / 2) ** 2 + (c.x - x) ** 2 < (d[2] / 2 * .97) ** 2:
                return True
        return False
    ust = [y.nokta((p.x, p.y, 0), (0, 0, 1), (p.x / W, 1 + p.y / H)) for p in vo]
    alt = [y.nokta((p.x, p.y, -t), (0, 0, -1), (p.x / W, 1 + p.y / H)) for p in vo]
    for f in fo:
        c = sum((vo[i] for i in f), Vector((0, 0))) / len(f)
        if delikte(c):
            continue
        y.yuz([ust[i] for i in f], doku[0])
        y.yuz([alt[i] for i in f[::-1]], doku[1])
    n = len(dis)
    for i in range(n):                                       # freze kenari
        a, b = Vector(dis[i]), Vector(dis[(i + 1) % n])
        d = (b - a).normalized()
        nn = (d.y, -d.x, 0)
        y.yuz([y.nokta((a.x, a.y, -t), nn), y.nokta((b.x, b.y, -t), nn), y.nokta((b.x, b.y, 0), nn), y.nokta((a.x, a.y, 0), nn)], 'fr4')
    for p, kp, x, q in hal:
        m = kaplama if kp else 'fr4'
        k = len(p)
        nr = [Vector((x - a, 0 if abs(b - q) < 1e-9 else q - b, 0)).normalized() for a, b in p]
        u = [y.nokta((a, b, 0), nn) for (a, b), nn in zip(p, nr)]
        w = [y.nokta((a, b, -t), nn) for (a, b), nn in zip(p, nr)]
        y.bag(w[::-1], u[::-1], m)
