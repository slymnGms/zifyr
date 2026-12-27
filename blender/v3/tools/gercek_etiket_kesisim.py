# -*- coding: utf-8 -*-
"""Etiketler baska bir parcanin icinden geciyor mu (ucgen kesisimi; yapistigi parca haric).
Blender -b out/montaj_gercek.blend -P tools/gercek_etiket_kesisim.py     Govde panelini delen etiket varsa cikis kodu 1."""
import os
import sys
import bpy
from mathutils.bvhtree import BVHTree


def noktalar(o):
    return [o.matrix_world @ v.co for v in o.data.vertices]


def kutu(o):
    v = noktalar(o)
    return [min(q[i] for q in v) for i in range(3)], [max(q[i] for q in v) for i in range(3)]


def agac(o):
    return BVHTree.FromPolygons(noktalar(o), [tuple(p.vertices) for p in o.data.polygons])


O = [o for o in bpy.context.scene.objects if o.type == 'MESH' and len(o.data.polygons) and o.name != 'ground']
E = [o for o in O if o.name.startswith('etk_')]
D = [(o, *kutu(o)) for o in O if not o.name.startswith('etk_')]
T, govde, say = {}, 0, set()
for e in E:
    lo, hi = kutu(e)
    te = agac(e)
    for o, a, b in D:
        if o is e.parent or any(a[i] > hi[i] or b[i] < lo[i] for i in range(3)):
            continue
        if o.name not in T:
            T[o.name] = agac(o)
        n = len(te.overlap(T[o.name]))
        if n:
            say.add(e.name)
            govde += o.name.startswith('body_')
            print('KESISIM %-12s %-22s %4d%s' % (e.name, o.name, n, '  GOVDE' if o.name.startswith('body_') else ''))
print('KESISIM TESTI: %s (%d etiketin %d tanesi baska parcaya giriyor, %d govde paneli)' % ('KALDI' if govde else 'GECTI', len(E), len(say), govde))
sys.stdout.flush()
if govde:
    os._exit(1)
