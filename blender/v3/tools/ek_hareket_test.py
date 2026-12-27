"""Govde altindaki eklerin hareket denetimi: Blender -b out/montaj.blend -P tools/ek_hareket_test.py
Alt kizak, camur pacaliklari, tutamaklar ve kaput ici serit: her direksiyon x suspansiyon konumunda teker ve kollara, durusta butun parcalara karsi.
Cikis kodu 1: temas var ya da teker payi 3 mm'den az."""
import sys

import bpy
from mathutils.bvhtree import BVHTree

EK = ('on_bolme', 'kizak', 'pacalik_', 'tutamak_', 'isik_kaput', 'cam_mandal_')
OYNAR = ('wheel_', 'arm_', 'dogbone_', 'knuckle_', 'upright_', 'tierod_', 'ulink_', 'shock', 'spring_')
BAG = {'on_bolme': ('on_bolme', 'deck_plate'), 'pacalik_': ('pacalik_', 'liner_'), 'kizak': ('kizak', 'chassis_plate', 'bumper_front'), 'tutamak_': ('frame_hoops',), 'isik_kaput': ('body_hood',), 'cam_mandal_on': ('body_bumper_F', 'cam_glass_front'), 'cam_mandal_arka': ('body_service_R', 'cam_glass_rear')}   # oturdugu / yapistigi parca
PAY = .30
rig = next(ob for ob in bpy.data.objects if 'susp_fl' in ob.keys())
hep = [ob for ob in bpy.data.collections['zifyr'].all_objects if ob.type == 'MESH' and ob.data.polygons and not ob.name.startswith(('LED_', 'ground'))]
ek = [ob for ob in hep if ob.name.startswith(EK)]
hata, en = [], {}


def agac(ob, dg):
    M = ob.evaluated_get(dg).matrix_world
    p = [M @ v.co for v in ob.data.vertices]
    return p, BVHTree.FromPolygons(p, [tuple(f.vertices) for f in ob.data.polygons])


def poz(*k):
    for a, v in zip(('steer', 'susp_fl', 'susp_fr', 'susp_rl', 'susp_rr'), k or (0,) * 5):
        rig[a] = float(v)
    rig.update_tag()
    bpy.context.view_layer.update()
    return bpy.context.evaluated_depsgraph_get()


oynar = [ob for ob in hep if ob.name.startswith(OYNAR)]
n = 0
for st in (-1, -.5, 0, .5, 1):
    for s in ((-.6,) * 4, (0,) * 4, (1,) * 4, (1, -.6, -.6, 1), (-.6, 1, 1, -.6)):
        n += 1
        ad, dg = 'steer %+.1f susp %s' % (st, s), poz(st, *s)
        A = {ob.name: agac(ob, dg) for ob in ek}
        for h in oynar:
            hp, hb = agac(h, dg)
            for e, (p, b) in A.items():
                if b.overlap(hb):
                    hata.append('%s: %s <-> %s temas' % (ad, e, h.name))
                elif h.name.startswith('wheel_'):
                    d = min([hb.find_nearest(q)[3] for q in p] + [b.find_nearest(q)[3] for q in hp])
                    if d < en.get(e, (9, ''))[0]:
                        en[e] = (d, ad)
# alt on bolme: donen saft ve direksiyon takimi (servo, kollar) her konumda
SAC = (('center_shafts', .30), ('steering', .20), ('kapak_f0', .30))
for st in (-1, 0, 1):
    dg = poz(st, 0, 0, 0, 0)
    for e in [ob for ob in ek if ob.name.startswith('on_bolme')]:
        p, b = agac(e, dg)
        for ad_, pay in SAC:
            hp, hb = agac(bpy.data.objects[ad_], dg)
            r = min([hb.find_nearest(q)[3] for q in p] + [b.find_nearest(q)[3] for q in hp])
            if r < pay or b.overlap(hb):
                hata.append('%s ile %s arasi %.1f mm (en az %.0f), steer %+d' % (e.name, ad_, r * 10, pay * 10, st))
            print('BOLME PAYI %-16s %-14s steer %+d  %.1f mm' % (e.name, ad_, st, r * 10))
dg = poz()
A = {ob.name: agac(ob, dg)[1] for ob in ek}
for h in hep:
    if h.name.startswith(OYNAR + ('vida_', 'insert_')):
        continue
    hb = agac(h, dg)[1]
    for a, b in A.items():
        if h.name != a and not h.name.startswith(next(v for k, v in BAG.items() if a.startswith(k))) and b.overlap(hb):
            hata.append('durus: %s <-> %s temas' % (a, h.name))
for a, (d, ad) in sorted(en.items()):
    if d < PAY:
        hata.append('%s tekere %.1f mm (%s)' % (a, d * 10, ad))
    if d < 2.5:
        print('TEKER PAYI %-18s %.1f mm  %s' % (a, d * 10, ad))
for h in hata[:20]:
    print('HATA', h)
print('EK HAREKET TESTI: %s (%d poz, %d ek, %d hata)' % ('GECTI' if not hata else 'KALDI', n, len(ek), len(hata)))
sys.exit(bool(hata))
