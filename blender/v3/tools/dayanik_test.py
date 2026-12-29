# -*- coding: utf-8 -*-
"""Modelde ölçülebilen dayanıklılık kuralları.

    Blender -b --python-exit-code 7 out/montaj.blend -P tools/dayanik_test.py        (kural kırılırsa çıkış kodu 1)

  1 somun eti   Her ısı somununun çevresinde en az 1,2 mm plastik (somun_et.py).
  2 kapak payı  Açılan kapağın yan derzinde yan başına en az 0,22 mm (govde.KAPAK_PAY 0,35; derz 0,1 mm dalgalanır).
  3 ısı         Motora ya da ESC'ye 5 mm'den yakın hiçbir parça PETG basılmaz (kopuk_ada.TAKIM'daki malzeme).
  4 taşma       Kat levhasının üstündeki kablo eyeri levhanın alt yüzünden sarkmaz.
  5 dayama      Burun dayaması yumuşak tampona ≤ 1,5 mm, ön diferansiyel kutusuna ≤ 0,5 mm ve ön taşıyıcıya 0,1–0,6 mm: çarpma yükü direklere değil şasiye gider.
Ölçüler benzetim modelinindir; basılmış parçada denenmedi.
"""
import json
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kopuk_ada as ka   # noqa: E402
import somun_et          # noqa: E402

SICAK, SICAK_MM = ('motor_4074', 'esc'), 5.0
SOGUK = ('PETG', 'PETG şeffaf', 'TPU')                          # 75-80 C'de yumuşayan malzemeler
PAY_EN_AZ = .22
KAPAK = ('body_hood_nose', 'body_hood', 'body_deck', 'body_airbrake')
OBJ = {o.name: o for c in bpy.data.collections['zifyr'].children if c.name[:1].isdigit() for o in c.all_objects if o.type == 'MESH'}
HL = 28.8 - OBJ['chassis_plate'].matrix_world.translation.y
with open(os.path.join(os.path.dirname(bpy.data.filepath), 'anchors.json'), encoding='utf-8') as f:
    TUT = json.load(f)['baglanti']['tutucular']
KALDI = []


def orgu(n):
    ob = OBJ[n]
    M = np.array(ob.matrix_world)
    v = np.empty(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    return v, [tuple(p.vertices) for p in ob.data.polygons]


_onbellek = {}


def agac(n):
    if n not in _onbellek:
        v, f = orgu(n)
        t = [q for p in f for q in ((v[p[0]], v[p[i]], v[p[i + 1]]) for i in range(1, len(p) - 1))]
        t = np.array(t)
        nokta = np.unique(np.round(np.vstack([v, t.mean(1), (t[:, 0] + t[:, 1]) / 2, (t[:, 1] + t[:, 2]) / 2]), 4), axis=0)
        _onbellek[n] = (BVHTree.FromPolygons(v.tolist(), f), nokta, v.min(0), v.max(0))
    return _onbellek[n]


def aralik(a, b, ust=20.0):
    """İki parça arası en kısa yol (mm); üst sınırdan uzaksa ust. Köşe, kenar ortası ve üçgen ortası örneklenir."""
    A, B = agac(a), agac(b)
    d = np.maximum(0, np.maximum(A[2] - B[3], B[2] - A[3]))
    if np.linalg.norm(d) * 10 > ust:
        return ust
    if A[0].overlap(B[0]):
        return 0.0
    en = ust / 10
    for (bv, _n, lo, hi), nk in ((B, A[1]), (A, B[1])):
        for p in nk[np.all((nk > lo - en) & (nk < hi + en), axis=1)]:
            h = bv.find_nearest(Vector(p), en)
            if h[0] is not None:
                en = min(en, h[3])
    return en * 10


def yaz(ad, tamam, metin):
    print('%s %-10s %s' % ('GEÇTİ' if tamam else 'KALDI', ad, metin))
    if not tamam:
        KALDI.append(ad)


# 1
S = somun_et.olc(OBJ, TUT)
K = somun_et.kalan(S)
for k in K:
    print('   ', k)
yaz('somun eti', not K, '%d yuva; en ince %.2f mm (sınır %.1f)' % (len(S), min((s['et'] for s in S if s['et'] is not None), default=0), somun_et.ESIK))
# 2
for n in KAPAK:
    v, f = orgu(n)
    mats = [m.name for m in OBJ[n].data.materials]
    komsu = [agac(k) for k in OBJ if k.startswith('body_') and not k.startswith('body_post') and k not in KAPAK]
    hw = abs(v[:, 0]).max()
    en = []
    for p in OBJ[n].data.polygons:                              # yan derz yüzü: kabuğun kenarı, dışa (±x) bakar
        c, nr = np.mean(v[list(p.vertices)], axis=0), p.normal
        if abs(c[0]) < hw - .1 or abs(nr.x) < .8 or not re.search('mat_body', mats[p.material_index]):
            continue
        d = Vector((1 if c[0] > 0 else -1, 0, 0))
        h = [q[3] for q in (b[0].ray_cast(Vector(c), d, 1.0) for b in komsu) if q[0] is not None]
        if h:
            en.append(min(h) * 10)
    yaz('kapak payı', bool(en) and min(en) >= PAY_EN_AZ, '%-15s yan derz en dar %.2f mm (%d yüz)' % (n, min(en, default=-1), len(en)))
# 3
kok = somun_et.koku(TUT)
kotu = []
for n in OBJ:
    mal = next((m for _t, r, m in ka.TAKIM if re.search(r, kok(n))), None)
    if mal is None:
        continue
    for s in SICAK:
        d = aralik(n, s, SICAK_MM)
        if d < SICAK_MM:
            print('    %s: %s %.1f mm, %s' % (s, n, d, mal))
            if mal in SOGUK:
                kotu.append(n)
yaz('ısı', not kotu, 'motora ve ESC’ye %.0f mm’den yakın PETG: %s' % (SICAK_MM, ' '.join(kotu) or 'yok'))
# 4
alt = agac('deck_plate')[0]
ZALT = 7.10
sark = [(n, round(float(agac(n)[2][2]), 3)) for n in OBJ if n.startswith('klips_') and kok(n) == 'deck_plate' and agac(n)[3][2] > ZALT + .3 and agac(n)[2][2] < ZALT - .001]
yaz('taşma', not sark, 'kat levhasının altına sarkan üst eyer: %s' % (sark or 'yok'))
# 5
if 'burun_dayama' in OBJ:
    t, d, c = aralik('burun_dayama', 'tampon_yumusak'), aralik('burun_dayama', 'diff_front'), aralik('burun_dayama', 'carrier_front')
    yaz('dayama', 0 < t <= 1.5 and 0 < d <= .5 and .1 <= c <= .6, 'tampona %.2f, diferansiyel kutusuna %.2f, ön taşıyıcıya %.2f mm' % (t, d, c))
else:
    yaz('dayama', False, 'burun_dayama yok')
print('DAYANIK TESTI:', 'KALDI (%s)' % ', '.join(dict.fromkeys(KALDI)) if KALDI else 'GEÇTİ')
sys.stdout.flush()
if KALDI:
    sys.exit(1)
