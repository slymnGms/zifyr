# -*- coding: utf-8 -*-
"""miknatis.py - hiz sensorunun iki miknatisi (4 x 2 mm, karsilikli), orta diferansiyelin arka cikis kupasinda. Karar: eksik-donanim.md, hiz sensoru.
Temel montajda center_shafts aginin icindeki iki sade disk silinir, yerine ayrintilisi konur. Sensorun yeri sasi.py HALL_X. Kupa donerken miknatis sensore degiyor mu, olculup yazilir."""
import math
import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from .alet import Y

CAP, KAL, KUPA_R = 2.0, 2.0, 5.6                   # mm: yaricap, kalinlik, 12 kenarli kupanin duz yuzu


def _eksen(ob):
    """Kupanin iki ucundaki halkalarin (12 kose) merkezinden mil ekseni."""
    v = [ob.matrix_world @ q.co for q in ob.data.vertices]
    h = sorted((q for q in v if 5.6 < q.y < 8.2 and math.hypot(q.x, q.z - 4.05) > .42), key=lambda q: q.y)
    n = len(h) // 2
    uc = [sum(h[:n], Vector()) / n, sum(h[n:], Vector()) / (len(h) - n)]
    return uc[0], (uc[1] - uc[0]).normalized()


def kur(yaz=print):
    mil, hall = bpy.data.objects.get('center_shafts'), bpy.data.objects.get('hall_sensor')
    if mil is None or hall is None:
        return 0
    i = [k for k, m in enumerate(mil.data.materials) if m and 'magnet' in m.name]
    bm = bmesh.new()
    bm.from_mesh(mil.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in i], context='FACES')
    bm.to_mesh(mil.data)
    bm.free()
    p, d = _eksen(mil)
    c = p + d * ((35.95 - 28.8 - p.y) / d.y)                    # hall sensorunun duzlemi
    z = (Vector((0, 0, 1)) - d * d.z).normalized()
    ob = []
    for n, s in ((1, 1), (2, -1)):
        k = z * s
        F = Matrix((d.cross(k), d, k)).transposed().to_4x4()
        F.translation = c
        y = Y()
        with y.it(F @ Matrix.Scale(.1, 4)):
            y.don([(0, KUPA_R - .5), (2.9, KUPA_R - .5), (2.7, KUPA_R + .05), (2.25, KUPA_R + .35), (CAP, KUPA_R + .45)], 'epoksi_parlak', 32)
            y.don([(CAP - .12, KUPA_R), (CAP, KUPA_R + .12), (CAP, KUPA_R + KAL - .12), (CAP - .12, KUPA_R + KAL), (0, KUPA_R + KAL)], 'nikel', 32)
        ad = 'hall_miknatis_%d' % n
        o = bpy.data.objects.new(ad, y.ag(ad))
        mil.users_collection[0].objects.link(o)
        o.parent = mil
        o.matrix_parent_inverse = mil.matrix_world.inverted()
        ob.append(o)
    # donus denetimi: kupa bir tur atarken miknatisin en dis noktasi ile sensorun en yakin noktasi
    H = [hall.matrix_world @ v.co for v in hall.data.vertices]
    b = BVHTree.FromPolygons(H, [tuple(f.vertices) for f in hall.data.polygons])
    en, r = 9, 0
    for v in ob[0].data.vertices:
        r = max(r, ((v.co - c) - d * (v.co - c).dot(d)).length)
        for a in range(0, 360, 3):
            q = c + Matrix.Rotation(math.radians(a), 3, d) @ (v.co - c)
            n = b.find_nearest(q)
            s = (q - n[0]).dot(n[1])
            en = min(en, -n[3] if s < 0 and n[3] < .3 else n[3])
    yaz('MIKNATIS kupa s %.2f..%.2f' % (p.y + 28.8, max(q.y for q in [mil.matrix_world @ v.co for v in mil.data.vertices] if q.y < 8.2) + 28.8))
    yaz('MIKNATIS donus yaricapi %.1f mm, sensore en yakin %.1f mm%s' % (r * 10, en * 10, '  *** CARPIYOR' if en < 0 else ''))
    return 2
