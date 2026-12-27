# -*- coding: utf-8 -*-
"""
gercek_render.py - previews/gercek/ gorselleri.
    Blender -b out/montaj_gercek.blend -P tools/gercek_render.py -- <gorsel,gorsel|hepsi> <genislik> <ornek> [cikti klasoru]
    "eski" gorseller icin ayni betik out/montaj.blend ile kosulur (ayni kamera): -- kat_ust,kat_34 ... <klasor>
"""
import math
import os
import sys
import bpy
from mathutils import Vector
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOK, 'src'))
from gercek import sahne     # noqa: E402
a = sys.argv[sys.argv.index('--') + 1:]
EL = ['guc_karti', 'pi5', 'ana_kart', 'pi_serit', 'gnss_modul', 'kb_*', 'fis_*', 'klips_kat*', 'klips_sasi*', 'vida_ana*', 'sokum_*', 'vida_sokum*', 'vida_gps*', 'vida_pi*', 'vida_guc*']
KAT = EL + ['deck_plate']
# ad: (nesneler, odak nesnesi, odak kaydirma cm, bakis yonu, kadraj cm, en/boy, dunya isigi)
V = {
    'kat_34': (KAT, 'ana_kart', (-1.5, 3, 0), (-.45, -1, 1.15), 28, 1.5, .45),
    'kat_ust': (KAT, 'ana_kart', (-1.5, 2.5, 0), (0, -.001, 1), 27, 1.0, .45),
    'kablo_fis': (EL + ['zone_F'], 'fis_kat_X3L_A', (0, .6, 0), (.75, -.9, .95), 5.2, 1.5, .5),
    'kablo_etiket': (EL, 'fis_hava_X6_A', (0, -.6, 0), (.2, -1, 1.1), 4.2, 1.5, .5),
    'guc_fisi': (EL, 'fis_pil_J_BAT_B', (0, 0, .3), (-.9, -.5, .9), 7.5, 1.5, .5),
    'guc_karti': (['guc_karti'], 'guc_karti', (0, 0, -.3), (-.55, -1, 1.15), 14.5, 1.5, .5),
    'tani_isiklari': (['ana_kart'], 'ana_kart', (3.6, -.2, 0), (.55, -1, 1.35), 7.0, 1.5, .28),
    'hiz_sensoru': (['hall_*', 'center_shafts'], 'hall_miknatis_1', (-.35, 0, -.6), (-1, .75, .55), 4.6, 1.5, .5),
    'ana_kart': (['ana_kart'], 'ana_kart', (0, 0, 0), (-.55, -1, 1.15), 18.5, 1.5, .45),
    'ana_kart_alt': (['ana_kart'], 'ana_kart', (0, 0, 0), (-.5, -.8, -1.1), 18.5, 1.5, .8),
    'sokum_kolu': (['ana_kart', 'sokum_*', 'vida_sokum*', 'vida_ana*'], 'sokum_kolu', (0, .3, -.4), (-.75, -1, .85), 10.5, 1.5, .5),
    'burun_x9': (['nose_panel*', 'burun_dikme', 'zone_F', 'vida_burun*'], 'zone_F', (0, 0, .2), (.8, -1, .45), 10.5, 1.5, .8),
    'zone_F': (['zone_F'], 'zone_F', (0, 0, 0), (-.5, -1, 1.2), 9.6, 1.5, .5),
    'zone_R': (['zone_R'], 'zone_R', (0, 0, 0), (-.45, -1, .45), 9.6, 1.5, .5),
    'kamera': (['camera_front'], 'camera_front', (0, 0, 0), (-.7, -1, .4), 4.6, 1.5, .5),
}


def ortala(ad):
    o = bpy.data.objects[ad]
    b = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return sum(b, Vector()) / 8


sc = bpy.context.scene
for o in list(sc.objects):
    if o.type in ('LIGHT', 'CAMERA'):
        bpy.data.objects.remove(o)
for c in bpy.data.collections:
    c.hide_render = False
for l in bpy.context.view_layer.layer_collection.children:
    l.exclude = False
kalici = set(sc.objects)
yer = a[3] if len(a) > 3 else os.path.join(KOK, 'previews', 'gercek')
os.makedirs(yer, exist_ok=True)
for ad in (list(V) if a[0] == 'hepsi' else a[0].split(',')):
    ns, od, kay, yon, k, eb, dunya = V[ad]
    for o in list(sc.objects):
        if o not in kalici:
            bpy.data.objects.remove(o)
        else:
            ob = o.parent if o.name.startswith('etk_') else o              # etiket, yapistigi parcayla gorunur
            o.hide_render = not any(ob.name == n or (n.endswith('*') and ob.name.startswith(n[:-1])) for n in ns)
    w = int(a[1])
    sahne.cycles(w, int(w / eb), int(a[2]))
    c = ortala(od) + Vector(kay)
    sahne.studyo(c, k * .55, dunya=dunya)
    d = Vector(yon).normalized()
    sahne.kamera(c + d * k * 85 / 36, c, lens=85, f=None if ad == 'kat_ust' else 16 * max(1, 6 / k), yukari='Y')
    if yon[2] < 0:                                       # alttan bakis: isiklar da alta
        for o in sc.objects:
            if o.type == 'LIGHT':
                o.location.z = 2 * c.z - o.location.z
                o.rotation_euler = (c - o.location).to_track_quat('-Z', 'Y').to_euler()
    sahne.cek(os.path.join(yer, ad + '.jpg'))
    print('GORSEL', ad)
assert math
