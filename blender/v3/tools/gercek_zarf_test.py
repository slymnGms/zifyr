# -*- coding: utf-8 -*-
"""
gercek_zarf_test.py - gercekci aglar eski parcanin zarfini asiyor mu, asan yer baska parcaya giriyor mu?
    Blender -b out/montaj.blend -P tools/gercek_zarf_test.py
Eski kutudan 0,3 mm'den cok tasan her nesne listelenir; tasan noktalarin degismeyen parcalara uzakligi ve icinde olup olmadigi olculur.
"""
import os
import sys
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOK, 'src'))
import gercek     # noqa: E402


def icinde(t, p):
    """Isin sayimi: uc yonde de tek sayida yuz gecen nokta kapali govdenin icindedir (en yakin yuzun yonu ince parcalarda yaniltir)."""
    for d in (Vector((.31, .17, .93)), Vector((-.62, .55, .56)), Vector((.21, -.88, .42))):
        d, q, n = d.normalized(), p.copy(), 0
        while n < 60:
            h = t.ray_cast(q, d)
            if h[0] is None:
                break
            n += 1
            q = h[0] + d * 1e-4
        if n % 2 == 0:
            return False
    return True


def kutu(me):
    v = [p.co for p in me.vertices]
    return [min(p[i] for p in v) for i in range(3)], [max(p[i] for p in v) for i in range(3)]


eski = {o.name: (o.data.name, kutu(o.data)) for o in bpy.data.objects if o.type == 'MESH' and len(o.data.vertices)}
gercek.uygula(lambda *a: None, atla=('etiket',))      # etiketler kendi bosluk olcumuyle yapisir
degisen = {n for n, (d, _k) in eski.items() if bpy.data.objects[n].data.name != d}
sabit, ad_, vs, fs = [], [], [], []
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name not in degisen and o.name in eski and not o.name.startswith(('body_', 'ground', 'zarf', 'sanal', 'v_', 'alan_')) and not o.hide_render and len(o.data.polygons):
        b = len(vs)
        vs += [tuple(v.co) for v in o.data.vertices]
        for f in o.data.polygons:
            fs.append(tuple(b + i for i in f.vertices))
            ad_.append(o.name)
bvh = BVHTree.FromPolygons(vs, fs)
print('ZARF degisen nesne %d, sabit nesne %d' % (len(degisen), len(set(ad_))))
kotu = 0
for n in sorted(degisen):
    lo, hi = eski[n][1]
    me = bpy.data.objects[n].data
    l2, h2 = kutu(me)
    tas = max(max(lo[i] - l2[i], h2[i] - hi[i]) for i in range(3)) * 10
    if tas <= .3:
        continue
    gir = {}
    for v in me.vertices:
        p = v.co
        if any(p[i] < lo[i] - .03 or p[i] > hi[i] + .03 for i in range(3)):
            q, nr, ix, d = bvh.find_nearest(p, .5)
            if q is not None and (p - q).dot(nr) < -.02 and d < .3:            # yuzun arkasinda: iceride
                gir[ad_[ix]] = max(gir.get(ad_[ix], 0), d * 10)
    en = sorted(gir.items(), key=lambda t: -t[1])[:3]
    kotu += bool(en)
    print('ZARF %-22s tasma %.1f mm  %s' % (n, tas, ', '.join('%s %.1f mm' % t for t in en) or 'carpma yok'))
# yeni kablolar yeni kartlara karsi (kart parcalari eski kutudan yuksek olabilir)
KART = [n for n in degisen if not n.startswith(('kb_', 'fis_'))]
for k in KART:
    me = bpy.data.objects[k].data
    t = BVHTree.FromPolygons([tuple(v.co) for v in me.vertices], [tuple(f.vertices) for f in me.polygons])
    lo, hi = kutu(me)
    for n in sorted(degisen):
        if not n.startswith('kb_'):
            continue
        en = (0, None)
        for v in bpy.data.objects[n].data.vertices:
            p = v.co
            if all(lo[i] < p[i] < hi[i] for i in range(3)):
                q, nr, ix, d = t.find_nearest(p, .4)
                if q is not None and d * 10 > max(.3, en[0]) and icinde(t, p):
                    en = (d * 10, p.copy())
        if en[0] > .3:
            kotu += 1
            print('ZARF kablo %-14s %-12s icine %.1f mm  (%.1f, %.1f, %.1f)' % (n, k, en[0], *en[1]))
print('ZARF %s' % ('TAMAM' if not kotu else '%d nesne baska parcaya degiyor' % kotu))
