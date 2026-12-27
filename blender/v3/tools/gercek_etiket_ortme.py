# -*- coding: utf-8 -*-
"""gercek_etiket_ortme.py - etiket neyin ustune geliyor: her etiketin yuzunden iki yana 3 cm isin.  Blender -b out/montaj_gercek.blend -P tools/gercek_etiket_ortme.py
Fis, vida, isik, havalandirma, sogutucu ya da sicak parca bulursa yazar (o parcaya erismek icin etiketi kaldirmak gerekir ya da etiket isinir)."""
import json
import os
import re
import sys
from collections import Counter
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = json.load(open(os.path.join(KOK, 'out', 'etiket_yer.json'), encoding='utf-8'))['yer']
ILGI = re.compile(r'^(fis_|vida_|led_|cob_|pi5$|esc$|motor|fan_|filtre|cikis_panjuru|giris_labirenti|park_[FRS]|cam)')
dg = bpy.context.evaluated_depsgraph_get()
A = [(o.name, BVHTree.FromObject(o, dg), o.matrix_world.inverted()) for o in bpy.data.objects if o.type == 'MESH' and ILGI.match(o.name) and len(o.data.polygons)]
for r in R:
    o = bpy.data.objects[r['nesne']]
    me = o.data
    say, n = Counter(), 0
    m = (len(me.vertices) // 2)
    for f in [f for f in me.polygons if all(i < m for i in f.vertices)][::3]:      # yalniz ust yuz
        p, q = o.matrix_world @ f.center, (o.matrix_world.to_3x3() @ f.normal).normalized()
        if abs(q.z) < .4 and r['uc']:
            continue
        n += 1
        d = Vector((0, 0, -1)) if r['uc'] else q                 # kablo bayragi: altinda ne var; duz etiket: karsisinda ne var
        for ad, b, M in A:
            h = b.ray_cast(M @ (p + d * .03), (M.to_3x3() @ d).normalized(), 3.0)
            if h[0] is not None:
                say[ad] += 1
    v = [(ad, round(100 * k / n)) for ad, k in say.most_common(4) if k / n > .12]
    if v:
        print('ORTME %s%s %-9s %s' % (r['kod'], r['uc'], r['ad'], ', '.join('%s %%%d' % q for q in v)))
sys.stdout.flush()
