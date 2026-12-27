"""X0 söküm kolu yerinde çalışıyor mu? Kol 0–64° döner, iticiler 0–10,4 mm iner; hiçbiri sabit parçaya girmemeli.

    Blender -b out/montaj.blend -P tools/sokum_test.py          hata varsa çıkış kodu 1

Orta kaput (ve üstündekiler) sökümde açıktır, sayılmaz. Kablolar esnektir: değen kablo yalnız yazılır. Kol ile itici birbirini iter, sayılmaz. Kol kalkarken çıtçıtın tırnağına sürtünür; tam kalkınca bırakmalı."""
import math
import os
import re
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import tutucu as tt   # noqa: E402

HL = 28.8 - bpy.data.objects['chassis_plate'].matrix_world.translation.y
S = tt.SOKUM
ACIK = re.compile(r'(_hood|kb_kaput|fis_kaput|klips_kaput|kaput)')
ESNEK = re.compile(r'^(kb_|fis_|klips_|spiral_|park_klips_)')
N = {}
for ob in bpy.context.scene.objects:
    if ob.type == 'MESH' and ob.data.vertices and not ACIK.search(ob.name):
        vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
        if max(v.y for v in vs) + HL > 23 and min(v.y for v in vs) + HL < 33 and max(v.x for v in vs) > 1 and max(v.z for v in vs) > 6:
            N[ob.name] = (vs, [tuple(p.vertices) for p in ob.data.polygons])
B = {n: BVHTree.FromPolygons(v, p) for n, (v, p) in N.items()}
pv = Vector((0, S['pivot'][0] - HL, S['pivot'][1]))
YOL = (S['a'] * 2 * math.sin(math.radians(S['aci']))) - (S['uc'] - 7.06)      # iticinin güç kartını ittiği net yol
TAM = 2 * S['aci']
hata, kablo = [], {}


def dene(ad, M, not_, atla):
    v, p = N[ad]
    t = BVHTree.FromPolygons([M @ q for q in v], p)
    for m, b in B.items():
        if m == ad or m.startswith(atla):
            continue
        if t.overlap(b):
            if ESNEK.match(m):
                kablo.setdefault(m, not_)
            else:
                hata.append('%s, %s: %s' % (ad, not_, m))


for k in range(1, 17):
    a = TAM * k / 16
    dene('sokum_kolu', Matrix.Translation(pv) @ Matrix.Rotation(-math.radians(a), 4, 'X') @ Matrix.Translation(-pv), '%.0f derece' % a, ('sokum_itici_', 'sokum_mil_', 'sokum_yatak_R') if a < TAM else ('sokum_itici_', 'sokum_mil_'))
    h = S['a'] * (math.sin(math.radians(S['aci'])) - math.sin(math.radians(S['aci'] - a)))
    for y in 'LR':                                                           # güç kartı itilince aşağı kaçar: itici ona ve brakete girmez, onlar atlanır
        dene('sokum_itici_' + y, Matrix.Translation((0, 0, -h)), '%.1f mm' % (h * 10), ('sokum_kolu', 'guc_', 'vida_guc'))
if YOL < .99:
    hata.append('itici yolu %.1f mm: fiş 9,9 mm ister' % (YOL * 10))
print('\n===== SÖKÜM KOLU =====\nnet itme %.1f mm (fiş 9,9 mm ister), %d parça denetlendi' % (YOL * 10, len(N)))
for n, k in sorted(kablo.items()):
    print('  bilgi: %s’e değiyor (%s), kablo esner' % (n, k))
for h in hata:
    print('  HATA ' + h)
print('SONUÇ: %s' % ('%d HATA' % len(hata) if hata else 'geçti'))
sys.stdout.flush()
sys.exit(1 if hata else 0)
