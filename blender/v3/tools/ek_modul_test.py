"""MODUL taban kartinin klipsleri ve kablosu: baska parcaya girmez, kendi yerine degmeden oturur, kablonun desteksiz bolumu 6 cm'yi asmaz.
    BAT_OPSIYON=...,ek_modul BAT_OUT=<klasor> Blender -b <klasor>/montaj.blend -P tools/ek_modul_test.py        (tools/ek_modul_kit.sh calistirir)"""
import os
import re
import sys

import bpy
from mathutils.bvhtree import BVHTree

OUT = os.environ['BAT_OUT']
EV = {'klips_ek_1': 'frame_nodes_T0', 'klips_ek_2': 'frame_tubes_on', 'klips_ek_3': 'frame_nodes', 'klips_ek_4': 'deck_plate'}
IZIN = {('klips_ek_4', 'deck_plate'), ('klips_ek_4', 'vida_ek_3'), ('kb_on_EK_J', 'fis_on_EK_J_B'), ('kb_on_EK_J', 'kb_on_F_EK')}      # taban levhaya oturur; vidasi; kendi fisi; catal
B, KOSE = {}, {}
for ob in bpy.data.objects:
    if ob.type == 'MESH' and ob.data.polygons and not ob.name.startswith(('LED', 'ground')):
        KOSE[ob.name] = [ob.matrix_world @ v.co for v in ob.data.vertices]
        B[ob.name] = BVHTree.FromPolygons(KOSE[ob.name], [tuple(p.vertices) for p in ob.data.polygons])
hata = []
for k in [*EV, 'kb_on_EK_J']:
    if k not in B:
        hata.append('%s yok' % k)
        continue
    for n, b in B.items():
        if n != k and (k, n) not in IZIN and B[k].overlap(b):
            hata.append('%s, %s ile kesisiyor' % (k, n))
    if k in EV:
        en = min((h[3] for v in KOSE[k] for h in [B[EV[k]].find_nearest(v, 1.0)] if h[0] is not None), default=9)
        kb = min((h[3] for v in KOSE[k] for h in [B['kb_on_EK_J'].find_nearest(v, 1.0)] if h[0] is not None), default=9)
        print('  %s: %s ile aralik %.2f mm, kabloyla %.2f mm' % (k, EV[k], en * 10, kb * 10))
        if en > .04 or kb > .06:
            hata.append('%s yerine ya da kabloya uzak' % k)
m = re.search(r'KLIPS EK_J .*?klips (\d+)\s+en uzun desteksiz aralik\s+([\d.]+) cm', open(os.path.join(OUT, 'derleme.txt')).read())
print('  en uzun desteksiz bolum %s cm, klips %s' % (m.group(2), m.group(1)))
if float(m.group(2)) > 6.0 or m.group(1) != '4':
    hata.append('desteksiz bolum')
for h in hata:
    print('HATA', h)
print('EK MODUL:', 'KALDI (%d)' % len(hata) if hata else 'GECTI')
sys.stdout.flush()
if hata:
    os._exit(1)
