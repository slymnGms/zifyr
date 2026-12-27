# -*- coding: utf-8 -*-
"""
kaplama_test.py - Zifyr kapak ve kaplamalarinin bosluklari (zifyr/kaplama.md, src/kaplama.py).

    /Applications/Blender.app/Contents/MacOS/Blender -b out/montaj.blend -P tools/kaplama_test.py

F0 kapagi: iki saplama ortulu, 12 mm'lik parmak ucu metale degmez, komsu parcalar >= 2 mm (kart ustu haric), telden uzak. Pil ceketi: iki ucu acik, pil yoluyla cikar (pil_yol_test). Motor bandi: kanatlara degmez.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

V3 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(V3, 'src'))
import moduller          # noqa: E402
import sasi              # noqa: E402
import tutucu as tt      # noqa: E402

KAY = Vector((0, 28.8 - bpy.data.objects['chassis_plate'].matrix_world.translation.y, 0))      # dunya -> (x, s, z)
dg = bpy.context.evaluated_depsgraph_get()
HATA, OLCU = [], {}


def ag(ob):
    ev = ob.evaluated_get(dg)
    M = ob.matrix_world
    return [M @ v.co + KAY for v in ev.data.vertices], [tuple(p.vertices) for p in ev.data.polygons]


AG = {ob.name: ag(ob) for ob in bpy.context.scene.objects if ob.type == 'MESH' and ob.data.polygons and not ob.name.startswith(('ground', 'LED_', 'etk'))}
TR = {n: BVHTree.FromPolygons(*a) for n, a in AG.items()}
KU = {n: ([min(p[i] for p in a[0]) for i in range(3)], [max(p[i] for p in a[0]) for i in range(3)]) for n, a in AG.items()}


def ornek(P, F, adim=.12):
    """Koseler + kenar boyunca noktalar + yuz ortalari."""
    out = list(P)
    for f in F:
        out.append(sum((P[i] for i in f), Vector()) / len(f))
        for i, j in zip(f, f[1:] + f[:1]):
            n = int((P[i] - P[j]).length / adim)
            out += [P[i].lerp(P[j], k / (n + 1)) for k in range(1, n + 1)]
    return out


def mesafe(A, B):
    """Iki ag arasi en kisa yol (mm); kesisirse 0. A, B: (P, F)"""
    ta, tb = BVHTree.FromPolygons(*A), BVHTree.FromPolygons(*B)
    if ta.overlap(tb):
        return 0.0
    return 10 * min(min(tb.find_nearest(p)[3] for p in ornek(*A)), min(ta.find_nearest(p)[3] for p in ornek(*B)))


def adalar(P, F):
    kok = list(range(len(P)))

    def bul(i):
        while kok[i] != i:
            kok[i] = kok[kok[i]]
            i = kok[i]
        return i
    for f in F:
        for i in f[1:]:
            kok[bul(i)] = bul(f[0])
    G = {}
    for f in F:
        G.setdefault(bul(f[0]), []).append(f)
    out = []
    for fs in G.values():
        ix = {i: k for k, i in enumerate(sorted({i for f in fs for i in f}))}
        Q = [P[i] for i in ix]
        out.append((Q, [tuple(ix[i] for i in f) for f in fs], [min(q[i] for q in Q) for i in range(3)], [max(q[i] for q in Q) for i in range(3)]))
    return out


def sart(ok, m):
    if not ok:
        HATA.append(m)


def komsu(ad, haric, sinir=1.5):
    """Kapaga sinir cm'den yakin nesneler: {ad: mm}"""
    lo, hi = KU[ad]
    out = {}
    for n, (a, b) in KU.items():
        if n == ad or n.startswith(haric) or any(a[i] > hi[i] + sinir or b[i] < lo[i] - sinir for i in range(3)):
            continue
        # buyuk aglarda yalniz yakin yuzler
        P, F = AG[n]
        yak = [f for f in F if all(min(P[i][k] for i in f) < hi[k] + sinir and max(P[i][k] for i in f) > lo[k] - sinir for k in range(3))]
        if yak:
            ix = {i: k for k, i in enumerate(sorted({i for f in yak for i in f}))}
            out[n] = mesafe(AG[ad], ([P[i] for i in ix], [tuple(ix[i] for i in f) for f in yak]))
    return out


for n, m in (('kapak_f0', 'M-SASI'), ('pil_kilif', 'PIL'), ('dif_logo', 'M-SASI'), ('motor_bant', 'M-SASI'), ('kanal_logo', 'M-HAVA')):
    sart(n in AG, n + ' modelde yok')
    sart(moduller.modul_of(n) == m, '%s modulu %s' % (n, moduller.modul_of(n)))
if HATA:
    print('KAPLAMA_TEST KALDI', *HATA, sep='\n  ')
    sys.stdout.flush()
    os._exit(1)

# ---------------- F0 kapagi ----------------
KF = AG['kapak_f0']
guc = adalar(*AG['guc_karti'])
glev = max(guc, key=lambda a: (a[3][0] - a[2][0]) * (a[3][1] - a[2][1]))
zt = tt.GUC['z']
f0 = [a for a in guc if a is not glev and a[2][0] > 3.5 and a[3][0] < 7.75 and a[2][1] > 35.8 and a[2][2] > zt - .02 and a[3][2] > zt + .3]
sart(len(f0) >= 7, 'F0 bulunamadi (%d ada)' % len(f0))
F0 = ([], [])
for a in f0:
    k = len(F0[0])
    F0[0].extend(a[0])
    F0[1].extend(tuple(i + k for i in f) for f in a[1])
OLCU['f0_ic_bosluk'] = mesafe(KF, F0)
sart(OLCU['f0_ic_bosluk'] >= .4, 'F0 kapagi sigortaya %.2f mm' % OLCU['f0_ic_bosluk'])
tf = TR['kapak_f0']
sart(all(tf.ray_cast(p + Vector((0, 0, .001)), Vector((0, 0, 1)), 3)[0] is not None for a in f0 if a[3][2] - a[2][2] > 1.1 for p in a[0]), 'saplamanin ustu acik')
# parmak ucu: 12 mm kure; kapak, kart ve oteki parcalara degmeden sigortanin metaline erisemez
eng = BVHTree.FromPolygons(*(lambda A: (sum((a[0] for a in A), []), [tuple(i + k for i in f) for a, k in zip(A, [sum(len(b[0]) for b in A[:j]) for j in range(len(A))]) for f in a[1]]))([a for a in guc if a not in f0]))
met = BVHTree.FromPolygons(*F0)
R, en = .6, 99
for i in range(-10, 11):
    for j in range(-8, 9):
        for k in range(-2, 12):
            p = Vector((5.62 + i * .28, 36.45 + j * .2, zt + k * .2))
            if tf.find_nearest(p)[3] >= R and eng.find_nearest(p)[3] >= R and TR['deck_plate'].find_nearest(p)[3] >= R:
                en = min(en, met.find_nearest(p)[3] - R)
OLCU['f0_parmak_ucu'] = 10 * en
sart(en > 0, 'parmak ucu F0 metaline degiyor')
en = min((mesafe(KF, a[:2]), a[2]) for a in guc if a is not glev and a not in f0 and a[3][0] > 3 and a[3][1] > 34.5)
OLCU['f0_kart_parcasi'] = en[0]
sart(en[0] >= .15, 'F0 kapagi kart parcasina %.2f mm (%s)' % en)
K = komsu('kapak_f0', ('guc_karti',), 1.0)
OLCU['f0_komsu'] = min(K.items(), key=lambda q: q[1]) if K else None
sart(all(v >= 2.0 for v in K.values()), 'F0 kapagi komsuya yakin: %s' % {n: round(v, 2) for n, v in K.items() if v < 2})

# ---------------- pil ceketi, etiketler ----------------
(x0, x1), (s0, s1), (z0, z1) = sasi.BATT['x'], sasi.BATT['s'], sasi.BATT['z']
lo, hi = KU['pil_kilif']
sart(lo[1] > s0 + .3 and hi[1] < s1 - .7, 'pil ceketinin uclari acik degil')
sart(lo[2] > z0 + .9, 'pil ceketi alttan kapali')
K = komsu('pil_kilif', ('battery_lipo', 'pil_', 'kb_pil', 'fis_pil', 'klips_pil'), .8)
OLCU['pil_komsu'] = min(K.items(), key=lambda q: q[1]) if K else None
sart(all(v >= .4 for v in K.values()), 'pil ceketi komsuya yakin: %s' % {n: round(v, 2) for n, v in K.items() if v < .4})
m0 = sasi.SPUR_S + .70
son = m0 + 1.2 + .42 * 11 + .08
sart(KU['motor_bant'][0][1] > son + .02, 'motor bandi kanada degiyor')
OLCU['bant_kanat'] = 10 * (KU['motor_bant'][0][1] - son)
for n in ('motor_bant', 'dif_logo', 'kanal_logo'):
    K = komsu(n, {'motor_bant': ('motor_4074',), 'dif_logo': ('center_diff',), 'kanal_logo': ('kopru_kanali', 'vida_hava')}[n], .6)
    OLCU[n + '_komsu'] = min(K.items(), key=lambda q: q[1]) if K else None
    sart(all(v >= .15 for v in K.values()), '%s komsuya degiyor: %s' % (n, {a: round(v, 2) for a, v in K.items() if v < .15}))

for k, v in OLCU.items():
    print('  %-18s %s' % (k, '%.2f' % v if isinstance(v, float) else v if not isinstance(v, tuple) else '%s %.2f mm' % v))
print('KAPLAMA_TEST', 'KALDI' if HATA else 'GECTI', *HATA, sep='\n  ')
sys.stdout.flush()
os._exit(1 if HATA else 0)
