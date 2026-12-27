"""Ceki kancasi ve romork: araca carpma, donus acisi, arka sensor ve kamera golgesi, yuk hesabi.
Kullanim: Blender -b out/montaj.blend -P tools/ceki_test.py   (once tools/fiziki_stl.py: out/romork.blend)"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

BURASI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BURASI, '..', 'src'))
import ceki                                                                                 # noqa: E402

OUT = os.environ.get('BAT_OUT') or os.path.join(BURASI, '..', 'out')
DY = 28.8 - bpy.data.objects['chassis_plate'].matrix_world.translation.y
hata = []
if abs(DY - ceki.DY) > .01:
    hata.append('ceki.DY %.2f, model %.2f' % (ceki.DY, DY))
arac = [x for x in bpy.data.collections['zifyr'].all_objects if x.type == 'MESH' and x.data.polygons and not x.name.startswith(('LED_', 'vida_ceki'))]
with bpy.data.libraries.load(os.path.join(OUT, 'romork.blend')) as (k, h):
    h.objects = list(k.objects)
R = {x.name.split('.')[0]: x for x in h.objects if x}


def ag(x, M=None):
    M = M or x.matrix_world
    return [M @ v.co for v in x.data.vertices], [tuple(p.vertices) for p in x.data.polygons]


A = {}
for x in arac:
    v, f = ag(x)
    if max(p.y for p in v) > 12:
        A[x.name] = BVHTree.FromPolygons(v, f)
PIVOT = Vector((0, ceki.S(ceki.PIM_S) + .15, 0))


def carp(adlar, aci):
    M = Matrix.Translation(PIVOT) @ Matrix.Rotation(math.radians(aci), 4, 'Z') @ Matrix.Translation(-PIVOT)
    r = set()
    for n in adlar:
        t = BVHTree.FromPolygons(*ag(R[n], M))
        r |= {(n, a) for a, b in A.items() if t.overlap(b)}
    return r


sabit = carp(('ceki_dil', 'ceki_kafa'), 0)
if sabit:
    hata.append('kanca araca giriyor: %s' % sorted(sabit))
ROM = ('romork_ok', 'romork_kasa', 'romork_teker', 'romork_mil')
enb = 0
for a in range(0, 91, 5):
    if carp(ROM, a) or carp(ROM, -a):
        break
    enb = a
print('CEKI: romork iki yana %d dereceye kadar araca degmeden doner' % enb)
if enb < 45:
    hata.append('donus acisi %d < 45' % enb)
alt = min(p.z for n in ('ceki_dil',) for p in ag(R[n])[0])
print('CEKI: kancanin yerden yuksekligi %.1f mm; vida basiyla %.1f mm' % (alt * 10, alt * 10 - 1.65))
# sensor golgesi: koni 35 x 20 derece (yari aci), 150 cm
import json                                                                                 # noqa: E402
P = json.load(open(os.path.join(OUT, 'anchors.json')))['park']['sensorler']
for aci in (0, 30):
    M = Matrix.Translation(PIVOT) @ Matrix.Rotation(math.radians(aci), 4, 'Z') @ Matrix.Translation(-PIVOT)
    T = [BVHTree.FromPolygons(*ag(R[n], M)) for n in ROM]
    for n in ('R1', 'R2', 'R3', 'R4'):
        s = P[n]
        p, d, u, w = (Vector(s[k]) for k in ('p', 'n', 'u', 'w'))
        p = p + Vector((0, 28.8 - DY, 0)) + d * .3
        top = kes = 0
        en = 999
        for i in range(-7, 8):
            for j in range(-4, 5):
                y, z = math.radians(i * 5), math.radians(j * 5)
                r = (d + u * math.tan(y) + w * math.tan(z)).normalized()
                top += 1
                ds = [q[3] for t in T for q in [t.ray_cast(p, r, 150)] if q[0] is not None]
                if ds:
                    kes += 1
                    en = min(en, *ds)
        print('CEKI: aci %2d park_%s golge %3d%% en yakin %s cm' % (aci, n, round(100 * kes / top), round(en, 1) if kes else '-'))
# yuk hesabi (T)
kes_alan = math.pi * 1.75 ** 2 / 4
for tau in (30, 45):
    print('CEKI: filament pim kopma kuvveti %.0f N (kayma dayanimi %d MPa T, tek kesit %.2f mm2)' % (kes_alan * tau, tau, kes_alan))
F = kes_alan * 45
Mb = F * (ceki.PIM_Z * 10 + 2.8 - 9.7)
print('CEKI: kopma aninda dilin kokunde egilme %.1f MPa; vida basina cekme %.0f N (T)' % (Mb / (24 * 4.2 ** 2 / 6), Mb / 8))
m = 1.0
print('CEKI: 1,0 kg romork: 2 m/s2 + %%10 rampa + yuvarlanma .05 = %.1f N, 4 kat darbeyle %.0f N' % (m * (2 + 9.81 * .15), 4 * m * (2 + 9.81 * .15)))
print('CEKI: aracin tekerden verebilecegi en cok cekis (5,7 kg, surtunme .8) %.0f N' % (5.7 * 9.81 * .8))
yk = (ceki.KASA['s0'] + ceki.KASA['s1']) / 2
print('CEKI: kasa ortasindaki yukun kancaya dusen payi %%%.0f' % (100 * (ceki.AKS_S - yk) / (ceki.AKS_S - ceki.PIM_S - .15)))
print('CEKI TESTI: %s' % ('GECTI' if not hata else 'KALDI'))
for h_ in hata:
    print('HATA:', h_)
sys.stdout.flush()
os._exit(1 if hata else 0)
