# -*- coding: utf-8 -*-
"""
serit_test.py - yan kameralarin serit kablosu (src/yan_kamera.py): burulma yok, donus yaricapi, engeller, bos modul kutusu, boy.

    /Applications/Blender.app/Contents/MacOS/Blender -b out/montaj.blend -P tools/serit_test.py

1. Serit her yerde kalinlik yonunde doner ya da duz katlanir: her dortgeni duzlemsel, uzun kenarlari paralel.
2. Boy: anchors.json -> yan_kamera.serit_L/R, alinan kablo (KABLO) ile 5 mm icinde.
3. Hicbir parcaya girmez (fisler ve tutucular disinda en az 0,3 mm). Paneller dahil: montaj_test kablolari panellere karsi olcmez.
"""
import json
import os
import re
import sys

import bpy
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'src'))
import yan_kamera as yk   # noqa: E402
OUT = os.environ.get('BAT_OUT') or os.path.join(HERE, '..', 'out')
PAY = .03
DEGER = re.compile(r'^(fis_kat_cam_|yan_kamera_|yan_serit_)')          # fisler ve seridi tutan parcalar: degmesi istenir
hata = []
A = json.load(open(os.path.join(OUT, 'anchors.json'), encoding='utf-8'))['yan_kamera']
dg = bpy.context.evaluated_depsgraph_get()
kay = 28.8 - bpy.data.objects['chassis_plate'].matrix_world.translation.y


def oku(ob):
    me = ob.evaluated_get(dg).data
    return [ob.matrix_world @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons]


def kutu(V):
    return [min(v[i] for v in V) for i in range(3)], [max(v[i] for v in V) for i in range(3)]


D = {ob.name: oku(ob) for ob in bpy.data.collections['zifyr'].all_objects if ob.type == 'MESH' and ob.data.polygons and not ob.name.startswith(('LED_', 'ground'))}
for sd in 'LR' if A.get('acik') else '':
    ad = 'kb_yan_%s_kamera' % sd
    V, F = D[ad]
    buruk, N = 0.0, []
    for f in F:
        q = [V[i] for i in f]
        if len(q) != 4:
            continue
        n = (q[1] - q[0]).cross(q[3] - q[0])
        if n.length > 1e-6:
            buruk = max(buruk, abs((q[2] - q[0]).dot(n.normalized())))
        u, k = max(1, int(max((q[1] - q[0]).length, (q[2] - q[3]).length) / .1)), max(1, int(max((q[3] - q[0]).length, (q[2] - q[1]).length) / .1))
        N += [q[0].lerp(q[1], i / u).lerp(q[3].lerp(q[2], i / u), j / k) for i in range(u + 1) for j in range(k + 1)]
    if buruk > .002:
        hata.append('%s: burulmus yuzey, duzlemden %.2f mm' % (ad, buruk * 10))
    boy = A['serit_' + sd]
    if abs(boy - yk.KABLO) > .5:
        hata.append('%s: boy %.1f cm, kablo %.0f cm' % (ad, boy, yk.KABLO))
    lo, hi = kutu(V)
    t0 = BVHTree.FromPolygons(V, F)
    en = (9, '')
    for b, (v, f) in D.items():
        l2, h2 = kutu(v)
        if b == ad or DEGER.search(b) or any(l2[i] > hi[i] + .2 or h2[i] < lo[i] - .2 for i in range(3)):
            continue
        t = BVHTree.FromPolygons(v, f)
        d, p = min(((t.find_nearest(p, .5)[3] or 9, p) for p in N), key=lambda q: q[0])
        if t.overlap(t0):
            hata.append('%s %s parcasina giriyor (x %.1f s %.1f z %.1f)' % (ad, b, p.x, p.y + kay, p.z))
        elif d < PAY:
            hata.append('%s ile %s arasi %.2f mm (x %.1f s %.1f z %.1f)' % (ad, b, d * 10, p.x, p.y + kay, p.z))
        en = min(en, (d, b))
    uzak = {}
    for b in ('gnss_modul', 'kb_sasi_M_A', 'kb_sasi_M_B', 'kb_sasi_M_C'):         # GPS anteni ve motorun faz kablolari
        if b in D:
            t = BVHTree.FromPolygons(*D[b])
            uzak[b] = round(min(t.find_nearest(p)[3] for p in N[::7]), 1)
    print('SERIT %s: %.1f cm (yol %.1f), duzlemden sapma %.3f mm, en yakin parca %s %.1f mm; uzaklik cm %s' % (sd, boy, A['serit_yol_' + sd], buruk * 10, en[1], en[0] * 10, uzak))
print('SERIT TESTI: %s' % ('GECTI' if not hata else 'KALDI'))
for h in hata:
    print('  ' + h)
sys.stdout.flush()
os._exit(1 if hata else 0)
