"""Ikinci lastik takimi: baska cap ve genislikteki teker araca siger mi?   Blender -b out/montaj.blend -P tools/teker_takim_test.py
Teker agi kendi ekseninde olceklenir, 7 direksiyon x 5 suspansiyon konumunda aracin geri kalanina uzakligi olculur (kendi aks takimi haric).
Cikis kodu 1: TAKIM listesindeki (alinacak) olculerden biri 2 mm'den yakin ya da degiyor."""
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

TAKIM = [(98, 41)]                                             # cap, genislik (mm): GRP GT TO1 Revo sinifi disli lastik (ikinci takim)
MERAK = [(100, 43), (103, 42), (117, 42)]                      # modeldeki GT; Louise GT-Shiv / PH Beast; 1:8 arazi lastigi: yalniz bilgi
DIREKSIYON = (-1, -.857, -.5, 0, .5, .857, 1)                  # 1 = 28 derece (mekanik), .857 = 24 derece (yazilim siniri)
PAY = 2.0
KENDI = ('wheel_', 'arm_', 'dogbone_', 'knuckle_', 'upright_', 'tierod_', 'ulink_', 'shock', 'spring_', 'hub', 'hex', 'cvd', 'ground', 'zemin', 'LED_')
rig = next(ob for ob in bpy.data.objects if 'susp_fl' in ob.keys())
hep = [ob for ob in bpy.data.collections['zifyr'].all_objects if ob.type == 'MESH' and ob.data.polygons and not ob.name.startswith(KENDI)]
teker = [ob for ob in bpy.data.objects if ob.type == 'MESH' and ob.name.startswith('wheel_')]


def poz(*k):
    for a, v in zip(('steer', 'susp_fl', 'susp_fr', 'susp_rl', 'susp_rr'), k):
        rig[a] = float(v)
    rig.update_tag()
    bpy.context.view_layer.update()
    return bpy.context.evaluated_depsgraph_get()


def olcek(ob, cap, en):
    """Yerel koordinatta olcekli noktalar: eksen = en dar boyut."""
    v = [Vector(p.co) for p in ob.data.vertices]
    lo, hi = [min(p[i] for p in v) for i in range(3)], [max(p[i] for p in v) for i in range(3)]
    e = min(range(3), key=lambda i: hi[i] - lo[i])
    c = [(a + b) / 2 for a, b in zip(lo, hi)]
    D, W = max(hi[i] - lo[i] for i in range(3)), hi[e] - lo[e]
    k = [en / 10 / W if i == e else cap / 10 / D for i in range(3)]
    return [Vector([c[i] + (p[i] - c[i]) * k[i] for i in range(3)]) for p in v], D, W


dg = poz(0, 0, 0, 0, 0)
sabit = []
for ob in hep:
    M = ob.evaluated_get(dg).matrix_world
    sabit.append((ob.name, BVHTree.FromPolygons([M @ v.co for v in ob.data.vertices], [tuple(f.vertices) for f in ob.data.polygons])))
print('TEKER modelde: cap %.1f, genislik %.1f mm' % tuple(10 * c for c in olcek(teker[0], 100, 43)[1:]))
hata = []
for cap, en in TAKIM + MERAK:
    top = {}
    for st in DIREKSIYON:
        for s in ((-.6,) * 4, (0,) * 4, (1,) * 4, (1, -.6, -.6, 1), (-.6, 1, 1, -.6)):
            dg = poz(st, *s)
            for ob in teker:
                M = ob.evaluated_get(dg).matrix_world
                V = [M @ p for p in olcek(ob, cap, en)[0]]
                b = BVHTree.FromPolygons(V, [tuple(f.vertices) for f in ob.data.polygons])
                lo, hi = [min(p[i] for p in V) - 1 for i in range(3)], [max(p[i] for p in V) + 1 for i in range(3)]
                for ad, sb in sabit:
                    if b.overlap(sb):
                        d = 0.0
                    else:
                        d = min((r[3] for r in (sb.find_nearest(p, 1.0) for p in V[::3]) if r[0] is not None), default=9) * 10
                    k = (ob.name.split('_')[1][0].upper(), ad)
                    if d < top.get(k, (99,))[0]:
                        top[k] = (d, 'steer %+.2f susp %s' % (st, s))
    print('TEKER %d x %d mm' % (cap, en))
    for ek in sorted({k[0] for k in top}):
        for (_e, ad), (d, nerede) in sorted((x for x in top.items() if x[0][0] == ek), key=lambda x: x[1][0])[:5]:
            print('   %s  %-22s %5.1f mm  %s' % (ek, ad, d, nerede))
            if (cap, en) in TAKIM and d < PAY:
                hata.append('%d x %d: %s %.1f mm (%s)' % (cap, en, ad, d, nerede))
for h in hata:
    print('HATA:', h)
print('TEKER TAKIMI TESTI: %s' % ('GECTI' if not hata else 'KALDI'))
sys.exit(1 if hata else 0)
