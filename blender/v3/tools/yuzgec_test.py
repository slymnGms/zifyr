"""Yuzgec mafsali: bicak, kaide, mil, cekirdek ve (varsa) itme cubugu, fin 0 -> 1 arasinda 21 pozda, iki yanda. Kullanim:
    Blender -b -P tools/yuzgec_test.py            (out/ klasorundeki modulleri okur; servolu derleme icin BAT_OUT=<klasor>)
Sozlesme testi kabuk kesisimine bakar; bu test araligi olcer ve parcalarin kapali kati oldugunu (basilabildigini) denetler. Kabuk <-> govde paneli:
parkta bicagin etegi panele oturur (0,1 mm temas), baska pozda degmez."""
import collections
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import ortak as o                                                                           # noqa: E402

HATA, N = [], 21
f, fold = o.MECH['fin'], o.fin_fold_angle()
SINIR = dict(finbase=.25, led_finbase=.15, finaxle=.04, fincore=.10)                        # mm: en az aralik (finaxle: mil deliginin payi)


def bekle(k, m):
    print('%-5s %s' % ('GECTI' if k else 'KALDI', m))
    if not k:
        HATA.append(m)


def yukle():
    r = {}
    for mod in ('govde', 'isiklar', 'eklentiler'):
        with bpy.data.libraries.load(os.path.join(o.OUT_DIR, mod + '.blend')) as (s, d):
            d.objects = ad = [n for n in s.objects if n.startswith(('fin', 'led_fin', 'body_haunch_', 'body_tail_', 'vida_kanat_'))]
            ad = list(ad)
        for n, x in zip(ad, d.objects):
            x.data.calc_loop_triangles()
            r[n] = ([x.matrix_basis @ v.co for v in x.data.vertices], [tuple(t.vertices) for t in x.data.loop_triangles], [tuple(p.vertices) for p in x.data.polygons])
    return r


P = yukle()
SERVO = 'fin_rod_L' in P
print('YUZGEC: %s, servo %s' % (o.OUT_DIR, 'VAR' if SERVO else 'yok (sabit)'))


def agac(ad, M=Matrix.Identity(4)):
    v, t, _ = P[ad]
    v = [M @ p for p in v]
    return v, BVHTree.FromPolygons(v, t)


def aralik(a, b):
    """mm; 0 = kesisiyor. Kose-yuzey iki yonlu + kenar ortalari."""
    if a[1].overlap(b[1]):
        return 0.0
    return 10 * min(min(b[1].find_nearest(p)[3] for p in a[0]), min(a[1].find_nearest(p)[3] for p in b[0]))


for sd, sg in (('L', 1), ('R', -1)):
    for n in ('fin_', 'finbase_', 'fincore_', 'finaxle_', 'finpin_'):
        c = collections.Counter(tuple(sorted((q[i], q[(i + 1) % len(q)]))) for q in P[n + sd][2] for i in range(len(q)))
        v = P[n + sd][0]
        h = sum(v[a].dot(v[b].cross(v[c_])) for a, b, c_ in P[n + sd][1]) / 6
        bekle(set(c.values()) == {2} and h > 0, '%s kapali kati, %.0f mm3' % (n + sd, h * 1000))
    en = collections.defaultdict(lambda: (99.0, 0))
    sabit = {n: agac(n + sd) for n in ('finbase_', 'finaxle_', 'led_finbase_', 'fincore_', 'body_haunch_', 'body_tail_', 'fin_fis_')}
    if SERVO:
        A = json.load(open(os.path.join(o.OUT_DIR, 'anchors.json')))
        A = A.get('eklentiler', A)
        A = next(q for q in ([A] + [v for v in A.values() if isinstance(v, dict)]) if 'fin_horn_' + sd in q)['fin_horn_' + sd]
        tip0, cp0 = Vector(A['tip']), Vector(A['crank'])
    for i in range(N):
        ps = i / (N - 1)
        M = o.fin_rot(sg, -(1 - ps) * fold)
        dn = {n: agac(n + sd, M) for n in ('fin_', 'finpin_', 'led_fin_')}
        if ps > 0 and not SERVO:                                                             # sabit yuzgecin pabucu cekirdege vidali: yalniz park pozunda durur
            del dn['finpin_']
        for a, bler in (('fin_', ('finbase_', 'finaxle_', 'led_finbase_', 'fincore_')), ('finpin_', ('fincore_', 'finaxle_', 'finbase_')), ('led_fin_', ('finbase_', 'led_finbase_', 'fincore_'))):
            for b in bler if a in dn else ():
                d = aralik(dn[a], sabit[b])
                if d < en[a + '-' + b][0]:
                    en[a + '-' + b] = (d, ps)
        if ps > 0:
            for b in ('body_haunch_', 'body_tail_'):
                d = aralik(dn['fin_'], sabit[b])
                if d < en['fin_-' + b][0]:
                    en['fin_-' + b] = (d, ps)
        if SERVO:
            cp = M @ cp0
            v_, t_, _ = P['fin_rod_' + sd]                                                   # iki ucu ayni dusey yolu gider (rig.py orani): cubuk otelenir
            v_ = [p + Vector((0, 0, cp.z - cp0.z)) + (cp - cp0 - Vector((0, 0, cp.z - cp0.z))) * max(0, min(1, (p.z - tip0.z) / (cp0.z - tip0.z))) for p in v_]
            rod = v_, BVHTree.FromPolygons(v_, t_)
            for b in ('finbase_', 'fincore_', 'led_finbase_', 'fin_fis_', 'body_haunch_', 'body_tail_'):
                d = aralik(rod, sabit[b])
                if d < en['cubuk-' + b][0]:
                    en['cubuk-' + b] = (d, ps)
            d = aralik(rod, dn['fin_'])
            if d < en['cubuk-fin_'][0]:
                en['cubuk-fin_'] = (d, ps)
    for k, (d, ps) in sorted(en.items()):
        s = SINIR.get(k.split('-')[1].rstrip('_'), .02)
        bekle(d >= s, '%s %-24s en dar %.2f mm (fin %.2f; sinir %.2f)' % (sd, k, d, ps, s))
# ---- dayanim (kaba, T): kaidenin gercek kesitlerinden. Yuk mile gelir: bicagin arka ucuna 20 N dusey (mil + itme pimi tasir), mile 30 N yanal.
SINIR_MPA = 20.0                                                                            # PETG tasarim siniri (tools/dayanim.py ile ayni)


def kesit(ad, y):
    """y duzlemindeki kesit: (alan, agirlik merkezi, W_dusey, W_yanal) cm."""
    v, t, _ = P[ad]
    A = Sx = Sz = Ixx = Izz = 0.0
    nok = []
    for q in t:
        p = [v[i] for i in q]
        d = [c.y - y for c in p]
        if min(d) >= 0 or max(d) < 0:
            continue
        k = []
        for i in range(3):
            j = (i + 1) % 3
            if (d[i] >= 0) != (d[j] >= 0):
                w = d[i] / (d[i] - d[j])
                k.append((p[i] + (p[j] - p[i]) * w, d[i] >= 0))
        (a, ust), (b, _u) = k
        (x0, z0), (x1, z1) = ((a.x, a.z), (b.x, b.z)) if ust else ((b.x, b.z), (a.x, a.z))    # yuz yonu siniri hep ayni yonde dolasir
        c = x0 * z1 - x1 * z0
        A += c / 2
        Sx += (x0 + x1) * c / 6
        Sz += (z0 + z1) * c / 6
        Ixx += (z0 * z0 + z0 * z1 + z1 * z1) * c / 12
        Izz += (x0 * x0 + x0 * x1 + x1 * x1) * c / 12
        nok += [(x0, z0), (x1, z1)]
    if not nok or abs(A) < 1e-6:
        return None
    if A < 0:
        A, Sx, Sz, Ixx, Izz = -A, -Sx, -Sz, -Ixx, -Izz
    cx, cz = Sx / A, Sz / A
    return A, (cx, cz), (Ixx - A * cz * cz) / max(abs(z - cz) for _x, z in nok), (Izz - A * cx * cx) / max(abs(x - cx) for x, _z in nok)


for sd, sg in (('L', 1), ('R', -1)):
    pv = o.fin_pivot(sg)
    uc = max(p.y for p in P['fin_' + sd][0])
    pim = o.P(0, f['pin'][1], 0).y
    Fv = 20.0 * max(1.0, (uc - pim) / (pim - pv.y))                                          # itme pimi destek: arka uca basinca mildeki tepki
    en = [(0, 0), (0, 0)]
    y = f['sp'] - o.HL + .02                                                                # kaide panel agzina boydan boya oturur: konsol, dilin kaidenin arka yuzunden cikan boyu
    while y < pv.y - f['mil']['r'] - .005:
        k = kesit('finbase_' + sd, y)
        for i, F in ((0, Fv), (1, 30.0)):
            en[i] = max(en[i], (F * (pv.y - y) / k[2 + i] / 100, y))                         # N cm / cm3 = 0,01 MPa
        y += .02
    for i, n in ((0, 'dusey %.0f N' % Fv), (1, 'yanal 30 N')):
        bekle(en[i][0] < SINIR_MPA, '%s kaide dili, mile %s: en cok %.1f MPa (s %.2f; sinir %.0f)' % (sd, n, en[i][0], en[i][1] + o.HL, SINIR_MPA))
    bekle(en[0][0] + en[1][0] < SINIR_MPA, '%s kaide dili, ikisi birden: %.1f MPa' % (sd, en[0][0] + en[1][0]))
    xs = [p.x for p in P['finbase_' + sd][0] if (p - pv).yz.length < f['dil']['r'] + .02]
    et = (max(xs) - min(xs)) * 10
    ez = Fv / (2 * f['mil']['r'] * 10 * et)
    bekle(et >= 3.0 and ez < SINIR_MPA, '%s mil deliginde ezilme: %.1f MPa (dil kalinligi %.1f mm)' % (sd, ez, et))
    # yukari: yuzgecten tutup kaldirmak. Arka ucu yalniz miknatis tutar; miknatis birakinca kaidenin ince burnu konsol kalir (olcut degil, bilgi)
    k = min((SINIR_MPA * 100 * q[2] / (pv.y - y_), y_ + o.HL) for y_ in [43.0 - o.HL + .05 * i for i in range(90)] for q in [kesit('finbase_' + sd, y_)] if q)
    print('BILGI %s yukari cekme: miknatis biraktiktan sonra kaide mildeki %.1f N ile sinira gelir (s %.2f): arac yuzgecten KALDIRILMAZ' % (sd, *k))
print('YUZGEC TESTI: %s' % ('GECTI' if not HATA else 'KALDI, %d hata' % len(HATA)))
sys.stdout.flush()
os._exit(bool(HATA))
