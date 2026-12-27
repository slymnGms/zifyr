"""Yol, atolye ve sergi takiminin ortak dili (bpy gerektirmez). Arac modeline GIRMEZ; tools/aksesuar_stl.py uretir. Belge: zifyr/aksesuarlar.md

Olcu cm. Arac koordinati: x sol +, y burundan kuyruga (iki aksin ortasi 0), z yerden. Arac olculeri aksesuar_olcu.json'dan gelir (tools/aksesuar_olc.py).
Islem: (isaret, koseler, yuzler), sirayla uygulanir. Parca: PARCALAR[ad] = dict(f=islem listesi veren, taban=tablaya oturan yon, ...).
"""
import json
import math
import os

OLCU = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'aksesuar_olcu.json')))
TABLA = 22.0                      # baski tablasi (cm)
KART = .30                        # isaretin yapistirildigi levha: 3 mm mukavva ya da kopuk karton (T)
VURGU = dict(derin=.10, pay=.01)  # kirmizi gecme: yuvanin derinligi, her yandaki pay
_EKS = {'x': ((0, 1, 0), (0, 0, 1), (1, 0, 0)), 'y': ((0, 0, 1), (1, 0, 0), (0, 1, 0)), 'z': ((1, 0, 0), (0, 1, 0), (0, 0, 1))}


def _yer(o, u, v, n, p, d):
    return tuple(o[i] + u[i] * p[0] + v[i] * p[1] + n[i] * d for i in range(3))


def F(op, o, u, v, n, pts, d0, d1, pts1=None):
    """(u, v) duzlemindeki cokgen, n boyunca d0..d1. pts1 verilirse ust uc o cokgendir (koni)."""
    k, ust = len(pts), pts1 or pts
    V = [_yer(o, u, v, n, p, d0) for p in pts] + [_yer(o, u, v, n, p, d1) for p in ust]
    return op, V, [tuple(range(k))[::-1], tuple(range(k, 2 * k))] + [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)]


def B(op, x0, x1, y0, y1, z0, z1):
    return F(op, (0, 0, 0), *_EKS['z'], [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1)


def P(op, pts, a0, a1, eksen='x'):
    """x: noktalar (y, z); y: noktalar (x, z); z: noktalar (x, y)."""
    if eksen == 'y':
        return F(op, (0, 0, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0), pts, a0, a1)
    return F(op, (0, 0, 0), *_EKS[eksen], pts, a0, a1)


def C(op, c, r, boy, eksen='z', n=48, r1=None):
    p = lambda q: [(q * math.cos(2 * math.pi * i / n), q * math.sin(2 * math.pi * i / n)) for i in range(n)]       # noqa: E731
    return F(op, c, *_EKS[eksen], p(r), -boy / 2, boy / 2, p(r1) if r1 is not None else None)


def pahli(a, k, b=None):
    """Koseleri k kadar pahli dikdortgen: yari en a, yari boy b."""
    b = a if b is None else b
    return [(a - k, -b), (a, -b + k), (a, b - k), (a - k, b), (-a + k, b), (-a, b - k), (-a, -b + k), (-a + k, -b)]


def K(op, p0, z0, p1, z1):
    return F(op, (0, 0, 0), *_EKS['z'], p0, z0, z1, p1)


def ayna(isl):
    return [(op, [(-x, y, z) for x, y, z in v], [f[::-1] for f in fs]) for op, v, fs in isl]


def egik(h, w=.16, ara=.30, yat=.38):
    """Aracin uc egik cizgisi (///): h boyunda uc paralelkenar, ortasi (0, 0)."""
    s, r = h * yat, []
    for i in (-1, 0, 1):
        x = i * (w + ara)
        r.append([(x - w / 2 - s / 2, -h / 2), (x + w / 2 - s / 2, -h / 2), (x + w / 2 + s / 2, h / 2), (x - w / 2 + s / 2, h / 2)])
    return r


def _kucult(p, d):
    """Paralelkenari her kenarindan d kadar iceri al."""
    cx, cy = sum(a for a, _ in p) / 4, sum(b for _, b in p) / 4
    ex, ey = abs(p[1][0] - p[0][0]) / 2, abs(p[2][1] - p[1][1]) / 2
    return [(cx + (a - cx) * (1 - 1.1 * d / ex), cy + (b - cy) * (1 - d / ey)) for a, b in p]


def vurgu(o, u, v, n, h, **k):
    """(yuva islemleri, kirmizi gecme islemleri). n disari bakar, o yuzeyde."""
    y, g = [], []
    for p in egik(h, **k):
        y.append(F('-', o, u, v, n, p, -VURGU['derin'], .3))
        g.append(F('+', o, u, v, n, _kucult(p, VURGU['pay']), -VURGU['derin'], 0))
    return y, g


# rakam ve ZIFYR vuruslari: src/kaplama.py HARF ile ayni iskelet (orasi bpy ister, buradan alinamaz)
HARF = {'0': [[(.12, 0), (.6, 0), (.72, .14), (.72, .86), (.6, 1), (.12, 1), (0, .86), (0, .14), (.12, 0)]], '1': [[(.12, .82), (.4, 1), (.4, 0)]],
        '2': [[(0, .86), (.12, 1), (.6, 1), (.72, .86), (.72, .62), (0, 0), (.74, 0)]], '3': [[(0, 1), (.6, 1), (.72, .88), (.72, .62), (.6, .5), (.2, .5)], [(.6, .5), (.72, .38), (.72, .12), (.6, 0), (0, 0)]],
        '4': [[(.56, 0), (.56, 1), (0, .3), (.76, .3)]], '5': [[(.7, 1), (0, 1), (0, .56), (.58, .56), (.72, .42), (.72, .14), (.58, 0), (0, 0)]],
        '6': [[(.66, 1), (.14, 1), (0, .86), (0, .14), (.12, 0), (.6, 0), (.72, .14), (.72, .42), (.6, .54), (0, .54)]], '7': [[(0, 1), (.74, 1), (.26, 0)]],
        '8': [[(.12, 0), (.6, 0), (.72, .12), (.72, .4), (.6, .52), (.12, .52), (0, .64), (0, .88), (.12, 1), (.6, 1), (.72, .88), (.72, .64), (.6, .52)], [(.12, .52), (0, .4), (0, .12), (.12, 0)]],
        '9': [[(.06, 0), (.58, 0), (.72, .14), (.72, .86), (.6, 1), (.12, 1), (0, .86), (0, .58), (.12, .46), (.72, .46)]],
        'Z': [[(0, 1), (.78, 1), (0, 0), (.78, 0)]], 'I': [[(.1, 0), (.1, 1)]], 'F': [[(0, 0), (0, 1), (.7, 1)], [(0, .52), (.55, .52)]],
        'Y': [[(0, 1), (.4, .5), (.8, 1)], [(.4, .5), (.4, 0)]], 'R': [[(0, 0), (0, 1), (.58, 1), (.75, .82), (.75, .66), (.58, .48), (0, .48)], [(.34, .48), (.76, 0)]],
        'G': [[(.72, .86), (.6, 1), (.12, 1), (0, .86), (0, .14), (.12, 0), (.6, 0), (.72, .14), (.72, .46), (.4, .46)]], 'U': [[(0, 1), (0, .14), (.12, 0), (.6, 0), (.72, .14), (.72, 1)]],
        'C': [[(.72, .86), (.6, 1), (.12, 1), (0, .86), (0, .14), (.12, 0), (.6, 0), (.72, .14)]], 'H': [[(0, 0), (0, 1)], [(.72, 0), (.72, 1)], [(0, .5), (.72, .5)]],
        'L': [[(0, 1), (0, 0), (.68, 0)]], 'K': [[(0, 0), (0, 1)], [(.72, 1), (.06, .5), (.76, 0)]]}
EN = {'I': .52, 'Z': 1.12, 'Y': 1.12, '1': .8}
NOKTA = {'Ü': 'U', 'İ': 'I', 'Ç': 'C'}
EK = {'Ü': [[(.16, 1.2), (.24, 1.2)], [(.50, 1.2), (.58, 1.2)]], 'İ': [[(.06, 1.2), (.14, 1.2)]], 'Ç': [[(.38, 0), (.32, -.24)]]}


def yazi(op, metin, o, u, v, n, h, d0, d1, w=.16):
    """Yazinin ortasi o; her vurus ayri kapali govde (birlestirme sonra)."""
    boy = sum(EN.get(NOKTA.get(c, c), 1.02) for c in metin) - .26
    x0, r, k = -boy / 2, [], 0
    for ch in metin:
        c = NOKTA.get(ch, ch)
        yol = HARF[c] + EK.get(ch, [])
        for y in yol:
            for a, b in zip(y, y[1:]):
                dx, dy = b[0] - a[0], b[1] - a[1]
                L = math.hypot(dx, dy)
                ex, ey, nx, ny = dx / L * w / 2, dy / L * w / 2, -dy / L * w / 2, dx / L * w / 2
                q = [(a[0] - ex - nx, a[1] - ey - ny), (b[0] + ex - nx, b[1] + ey - ny), (b[0] + ex + nx, b[1] + ey + ny), (a[0] - ex + nx, a[1] - ey + ny)]
                r.append(F(op, o, u, v, n, [((x0 + s) * h, (t - .5) * h) for s, t in q], d0, d1 + .0007 * (k % 7)))
                k += 1
        x0 += EN.get(c, 1.02)
    return r
