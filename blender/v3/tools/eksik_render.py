# -*- coding: utf-8 -*-
"""
eksik_render.py - previews/eksik/ gorselleri: onerilen parcalarin yeri (eksik-donanim.md).
Kirmizi govdeler yalniz bu cizimde eklenen olcekli yer tutucudur; out/montaj_gercek.blend degismez, kaydedilmez.
    Blender -b -t 4 out/montaj_gercek.blend -P tools/eksik_render.py -- <gorsel,gorsel|hepsi> <genislik> <ornek> <cikti klasoru>
Her gorselin yaninda <ad>.json olusur (isaret noktalarinin piksel yeri); yazilari tools/eksik_yazi.py basar.
"""
import json
import math
import os
import sys
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOK, 'src'))
import ortak as o            # noqa: E402
import tasiyici              # noqa: E402
from gercek import sahne     # noqa: E402
Q = o.Q
CZ = o.TUB_TOP + 2.6              # orta diferansiyel ekseni (sasi.py)
CUP_S = 35.95                # arka cikis kupasi, hall sensorunun duzlemi (sasi.py: SPUR_S + 1.95)
a = sys.argv[sys.argv.index('--') + 1:]
sc = bpy.context.scene
for ob in list(sc.objects):
    if ob.type in ('LIGHT', 'CAMERA') or ob.name == 'ground':
        bpy.data.objects.remove(ob)
for c in bpy.data.collections:
    c.hide_render = False
for l in bpy.context.view_layer.layer_collection.children:
    l.exclude = False
kalici = set(sc.objects)


def malzeme(ad, renk, alfa=1.0, puru=.45, isik=0.0):
    m = bpy.data.materials.get(ad)
    if m:
        return m
    m = bpy.data.materials.new(ad)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*renk, 1)
    b.inputs['Roughness'].default_value = puru
    b.inputs['Alpha'].default_value = alfa
    if isik:
        b.inputs['Emission Color'].default_value = (*renk, 1)
        b.inputs['Emission Strength'].default_value = isik
    return m


KIRMIZI = lambda: malzeme('ek_kirmizi', (.62, .010, .006), isik=.12)          # noqa: E731
KONI = lambda: malzeme('ek_koni', (.75, .010, .006), alfa=.20, isik=.25)        # noqa: E731
ALAN = lambda: malzeme('ek_alan', (.70, .010, .006), alfa=.60, isik=.12)       # noqa: E731


def ag(ad, v, f, m):
    me = bpy.data.meshes.new(ad)
    me.from_pydata([tuple(p) for p in v], [], f)
    me.materials.append(m)
    ob = bpy.data.objects.new(ad, me)
    sc.collection.objects.link(ob)
    return ob


def kutu(c, u, v, n, boy, m=None):
    """u, v, n eksenli kutu; boy = tam olculer (cm)."""
    u, v, n = (Vector(k).normalized() * b / 2 for k, b in zip((u, v, n), boy))
    V = [c + u * i + v * j + n * k for k in (-1, 1) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    F = [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]
    ob = ag('ek', V, F, m or KIRMIZI())
    p = ob.modifiers.new('pah', 'BEVEL')
    p.width, p.segments = min(boy) * .12, 2
    return ob


def koni(p, d, r0, r1, L, m=None, n=40, kapak=True):
    d = Vector(d).normalized()
    u = d.orthogonal().normalized()
    w = d.cross(u)
    V = [p + d * k * L + (u * math.cos(2 * math.pi * i / n) + w * math.sin(2 * math.pi * i / n)) * r for k, r in ((0, r0), (1, r1)) for i in range(n)]
    F = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    if kapak:
        F += [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    return ag('ek', V, F, m or KIRMIZI())


def isinkoni(p, d, yari, m=None, n=48):
    """p'den cikan gorus konisi, zeminde (z = 0) biter."""
    d = Vector(d).normalized()
    u = Vector((1, 0, 0))
    w = d.cross(u)
    t = math.radians(yari)
    V = [p]
    for i in range(n):
        f = 2 * math.pi * i / n
        e = d * math.cos(t) + (u * math.cos(f) + w * math.sin(f)) * math.sin(t)
        V.append(p + e * (p.z - .02) / -e.z)
    return ag('ek', V, [(0, i + 1, (i + 1) % n + 1) for i in range(n)] + [tuple(range(n, 0, -1))], m or KONI())


def tof(x, s, z, yon):
    d = Vector((0, yon * math.sin(math.radians(30)), -math.cos(math.radians(30))))
    p = Q(x, s, z)
    u = Vector((1, 0, 0))
    kutu(p - d * .15, u, d.cross(u), d, (1.8, 1.3, .2))
    kutu(p, u, d.cross(u), d, (.44, .24, .1))
    isinkoni(p, d, 12.5)
    return p


def dusme(on=True, arka=True):
    r = {}
    if on:
        r['on'] = tof(-3.0, 2.6, 5.2, -1)
    if arka:
        r['arka'] = tof(-3.0, 51.5, 6.0, 1)
    return r


def ntc(p, n):
    """halkali NTC: O8 mm pabuc + boncuk + iki tel"""
    n = Vector(n).normalized()
    koni(p, n, .40, .40, .10)
    u = Vector((0, 0, 1)) if abs(n.z) < .5 else Vector((1, 0, 0))
    kutu(p + u * .55 + n * .1, u, n.cross(u), n, (.6, .42, .26))
    return p


def olcer():
    """ikinci ADS1115 modulu 28 x 18 mm, pil ile GUC KARTI arasinda"""
    p = Q(-.7, 27, 5.8)
    kutu(p, (1, 0, 0), (0, 1, 0), (0, 0, 1), (2.8, 1.8, .16))
    kutu(p + Vector((-.2, 0, .14)), (1, 0, 0), (0, 1, 0), (0, 0, 1), (.5, .5, .12))
    kutu(p + Vector((0, .75, .3)), (1, 0, 0), (0, 1, 0), (0, 0, 1), (2.5, .25, .45))
    return p


def ust(ad, x, s):
    """parcanin (x, s) noktasindaki ust yuzeyi"""
    ob = bpy.data.objects[ad]
    M = ob.matrix_world.inverted()
    ok, p, n, _ = ob.ray_cast(M @ Q(x, s, 40), (M.to_3x3() @ Vector((0, 0, -1))).normalized())
    assert ok, (ad, x, s)
    return ob.matrix_world @ p


def isi():
    for m in bpy.data.materials:                      # tek kirmizi vurgu: motorun kirmizi kapagi bu cizimde gri
        if m.name.startswith('mat_red_alu') and m.use_nodes:
            for b in m.node_tree.nodes:
                if b.type == 'BSDF_PRINCIPLED':
                    b.inputs['Base Color'].default_value = (.25, .25, .26, 1)
    m = Q(3.35, 42.25, CZ + 1.0)
    e = ust('esc', 1.2, 22.4)
    return {'motor': ntc(m, (0, 1, 0)), 'esc': ntc(e, (0, 0, 1)), 'olcer': olcer()}


def miknatis():
    r = {}
    for k, i in ((0, 1), (1, -1)):
        p = Q(0, CUP_S, CZ + i * .58)
        koni(p, (0, 0, i), .15, .15, .20)
        r['m%d' % k] = p + Vector((0, 0, i * .2))
    r['hall'] = Q(-1.25, CUP_S, 4.05)
    return r


def pi_ek():
    """saat pili (ML2020 yuva O24 x 5) tablada, USB bellek dorduncu USB-A yuvasinda. pi5 kutusu: x -4.6..4.4, s 37.4..43.2."""
    b = Q(-7.2, 39.3, 8.0 + .1)
    koni(b, (0, 0, 1), 1.15, 1.15, .5)
    return {'saat': b + Vector((0, 0, .5)), 'bellek': bellek(Vector((4.3, 13.8, 9.14)), (1, 0, 0))}


def bellek(p, d):
    d = Vector(d)
    kutu(p + d * .95, d, (0, 0, 1), d.cross(Vector((0, 0, 1))), (1.9, .55, 1.25))
    return p + d * 1.2


def kor_alan():
    """on kameranin yerde gormedigi alan, arac genisliginde (92 derece kosegen, 16:9)."""
    w = o.windows()['cam_glass_front']
    M = tasiyici.kam_cerceve(w)
    p = M @ Vector((0, w['mercek'] + .37, 0))
    R = M.to_3x3()
    k = math.tan(math.radians(46)) / math.hypot(16, 9)
    TH, TV = 16 * k, 9 * k

    def yer(i, j):
        d = R @ Vector((i * TH, -1, j * TV))
        return p + d * (p.z / -d.z)
    A, B = yer(-1, -1), yer(1, -1)
    if A.x > B.x:
        A, B = B, A
    C = yer(1, -.35)
    C2 = Vector((abs(C.x), C.y, 0))
    A2 = Vector((abs(A.x), A.y, 0))
    X = 16.2
    t = (X - A2.x) / (C2.x - A2.x)
    y = A2.y + (C2.y - A2.y) * t
    z = .06
    ob = ag('ek', [(-X, -22, z), (-X, y, z), (A.x, A.y, z), (B.x, B.y, z), (X, y, z), (X, -22, z)], [(0, 1, 2, 3, 4, 5)], ALAN())
    print('KOR orta %.1f cm, kenar %.1f cm (burundan)' % (-28.8 - A.y, -28.8 - y))
    assert ob
    return {'orta': Vector((0, (A.y - 28.8) / 2, z)), 'sol': Vector((13.5, -33, z)), 'sag': Vector((-13.5, -33, z))}


def park_karti():
    ob = bpy.data.objects['park_F2']
    b = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    return {'kart': sum(b, Vector()) / 8}


def tani():
    """ANA KART sag kenarinda bes tani isigi (0603, 1,6 x 0,8 mm): uc guc, veri, ariza"""
    r = {}
    for i, (ad, renk) in enumerate((('v12', (.05, .9, .12)), ('v5', (.05, .9, .12)), ('v3', (.05, .9, .12)), ('veri', (1, .42, .01)), ('ariza', (1, .012, .008)))):
        p = ust('ana_kart', 7.2, 29.4 - .62 * i)
        kutu(p + Vector((0, 0, .02)), (1, 0, 0), (0, 1, 0), (0, 0, 1), (.20, .10, .04), malzeme('ek_kilif', (.8, .8, .78)))
        kutu(p + Vector((0, 0, .055)), (1, 0, 0), (0, 1, 0), (0, 0, 1), (.13, .09, .04), malzeme('ek_isik_' + ad[:2], renk, isik=1.6))
        ld = bpy.data.lights.new('ek_' + ad, 'POINT')
        ld.energy, ld.color, ld.shadow_soft_size = 1.8, renk, .05
        ob = bpy.data.objects.new('ek_' + ad, ld)
        ob.location = p + Vector((0, 0, .22))
        sc.collection.objects.link(ob)
        r[ad] = p + Vector((.22, 0, .02))
    return r


SASI = ('guc_', 'vida_guc', 'hall_sensor', 'center_', 'motor', 'esc', 'chassis', 'side_guards', 'diff_', 'shock', 'arm_', 'upright', 'knuckle', 'tierod', 'ulink', 'dogbone', 'spring',
        'steering', 'battery', 'pil_', 'kb_pil', 'kb_sasi', 'fis_pil', 'fis_sasi', 'klips_sasi', 'klips_pil', 'wheel')
# ad: (gizli onekler ya da ('yalniz', onekler), ekler, odak, bakis yonu, kadraj cm, en/boy, dunya isigi, zemin)
V = {
    'kor_alan': ((), kor_alan, (0, -31, 0), (.62, -1, .95), 62, 1.5, .5, 0),
    'dusme_on': (('body_bumper_F', 'body_hood', 'body_nose', 'vida_bumper_F', 'led_', 'cob_', 'alt_', 'vida_alt', 'cam_glass', 'fill', 'rim', 'key', 'top', 'street', 'front'),
                 lambda: dusme(True, False), (-2.5, -25.5, 3.2), (-1, -.75, .22), 21, 1.5, .5, 0),
    'dusme_arka': (('body_bumper_R', 'body_service', 'body_tail', 'vida_bumper_R', 'vida_tail', 'led_', 'cob_', 'alt_', 'vida_alt', 'cam_glass', 'fill', 'rim', 'key', 'top', 'street', 'front'),
                   lambda: dusme(False, True), (-2.5, 23, 3.8), (-1, .8, .3), 23, 1.5, .5, 0),
    'hiz_sensoru': (('yalniz', ('hall_sensor', 'center_', 'chassis', 'motor', 'kb_sasi_J_HALL', 'fis_sasi_J_HALL')), miknatis, (-.4, 7.2, 4.0), (-1, .55, .55), 9, 1.5, .5, None),
    'sicaklik_akim': (('yalniz', SASI), isi, (.6, 2.2, 4), (-.45, .62, 1.15), 36, 1.5, .5, None),
    'park_karti': (('yalniz', ('park_F2', 'park_F1')), park_karti, None, (.4, 1, .45), 7, 1.5, .6, None),
    'tani_isiklari': (('yalniz', ('ana_kart',)), tani, (5.6, -.9, 8.8), (.75, -1, 1.25), 7.5, 1.5, .22, None),
    'pi_saat_bellek': (('yalniz', ('pi5', 'vida_pi', 'kb_kat', 'fis_kat', 'deck_plate', 'pi_serit', 'ana_kart', 'klips_kat', 'vida_ana')), pi_ek, (-.6, 11.6, 8), (.35, -.55, 1.25), 20, 1.5, .5, None),
}


def main():
    yer = a[3]
    os.makedirs(yer, exist_ok=True)
    for ad in (list(V) if a[0] == 'hepsi' else a[0].split(',')):
        gizli, ek, od, yon, k, eb, dunya, zemin = V[ad]
        for ob in list(sc.objects):
            if ob not in kalici:
                bpy.data.objects.remove(ob)
            elif gizli and gizli[0] == 'yalniz':
                ob.hide_render = not ob.name.startswith(gizli[1])
            else:
                ob.hide_render = ob.name.startswith(gizli) if gizli else False
        nok = ek()
        w = int(a[1])
        sahne.cycles(w, int(w / eb), int(a[2]))
        sc.cycles.transparent_max_bounces = 16
        c = Vector(od) if od else nok['kart']
        sahne.studyo(c, k * .55, dunya=dunya, zemin=zemin)
        d = Vector(yon).normalized()
        cam = sahne.kamera(c + d * k * 85 / 36, c, lens=85, yukari='Y')
        bpy.context.view_layer.update()
        px = {}
        for n, p in nok.items():
            q = world_to_camera_view(sc, cam, p)
            px[n] = [round(q.x, 4), round(1 - q.y, 4)]
        json.dump(px, open(os.path.join(yer, ad + '.json'), 'w'))
        sahne.cek(os.path.join(yer, ad + '.jpg'))
        print('GORSEL', ad, px)


main()
