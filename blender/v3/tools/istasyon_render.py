"""Sarj istasyonu gorselleri: Blender -b out/montaj.blend -P tools/istasyon_render.py -- [cikis_klasoru] [gorunum,...] . Dosyayi kaydetmez.
Sarj cihazi ve bos kese olcu maketidir (satin alinir, STL'si yoktur)."""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

V3 = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(V3, 'src'))
import fiziki_olcu as fo                                                                    # noqa: E402
import stand                                                                                # noqa: E402

ARG = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
CIKIS = ARG[0] if ARG else os.path.join(V3, '..', '..', 'cizimler', 'fiziki')
SEC = ARG[1].split(',') if len(ARG) > 1 else None
sc = bpy.context.scene
rig = next(ob for ob in bpy.data.objects if 'charge_flap' in ob.keys())


def boya(ad, renk, puruz, isik=0):
    m = bpy.data.materials.new(ad)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value, b.inputs['Roughness'].default_value = (*renk, 1), puruz
    if isik:
        b.inputs['Emission Color'].default_value, b.inputs['Emission Strength'].default_value = (*renk, 1), isik
    return m


M = dict(siyah=boya('ist_siyah', (.02, .021, .023), .62), gri=boya('ist_gri', (.075, .078, .084), .55), kirmizi=boya('ist_kirmizi', (.40, .006, .006), .5), yazi=boya('ist_yazi', (.62, .62, .6), .7),
         cihaz=boya('ist_cihaz', (.03, .035, .045), .4), ekran=boya('ist_ekran', (.18, .42, .75), .3, .6), pirinc=boya('ist_pirinc', (.62, .45, .16), .3), kese=boya('ist_kese', (.32, .33, .34), .85),
         profil=boya('ist_profil', (.33, .34, .35), .38), ped=boya('ist_ped', (.03, .03, .03), .9))
ARAC = [ob for ob in sc.objects if ob.parent is None and ob.type not in ('LIGHT', 'CAMERA')]
YER_DUZLEMI = [ob for ob in sc.objects if ob.type == 'MESH' and ob.data.vertices and max(abs(c) for v in ob.bound_box for c in ob.matrix_world @ Vector(v)) > 50]
for ob in YER_DUZLEMI:
    ob.hide_render = True
for ob in ARAC:
    ob.location.z += stand.YUK
for ob in sc.objects:
    if ob.type == 'LIGHT':
        ob.hide_render = True
with bpy.data.libraries.load(os.path.join(os.path.dirname(bpy.data.filepath), 'stand.blend')) as (a, b):
    b.objects = [n for n in a.objects if n.startswith(('stand_', 'kol_'))]
IST = {ob.name.split('.')[0]: ob for ob in b.objects}
for n, ob in IST.items():
    ob.data.materials.clear()
    ob.data.materials.append(M['ped' if 'ped' in n else stand.RENK.get(n, 'siyah')])
    sc.collection.objects.link(ob)
    if n in ('stand_tabla', 'stand_rihtim'):                                                 # kazinmis yazinin dibi acik gri boyanir
        ob.data.materials.append(M['yazi'])
        ters = stand.YER.get(n, Matrix.Identity(4)).inverted()
        for p in ob.data.polygons:
            c = ters @ p.center
            if (n == 'stand_tabla' and abs(c.z - .27) < .004 and c.y > 14) or (n == 'stand_rihtim' and abs(abs(c.x) - 8.58) < .004):
                p.material_index = 1


def kutu(ad, x0, x1, y0, y1, z0, z1, m, yer=Matrix.Identity(4), pah=.15):
    bpy.ops.mesh.primitive_cube_add(size=1)
    ob = bpy.context.object
    ob.name = ad
    ob.data.transform(yer @ Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))
    ob.data.materials.append(M[m])
    if pah:
        b = ob.modifiers.new('p', 'BEVEL')
        b.width, b.segments = pah, 3
    return ob


T = stand.YER['stand_tabla']
cx, cy, cz = stand.CIHAZ
MAKET = [kutu('m_cihaz', -cx / 2, cx / 2, .35, .35 + cy, .37, .37 + cz, 'cihaz', T, .4), kutu('m_ekran', -4.2, 1.2, 7.5, 10.2, .36 + cz, .39 + cz, 'ekran', T, 0),
         kutu('m_kese', -stand.KESE[0] / 2, stand.KESE[0] / 2, stand.RIHTIM_Y + .9, stand.RIHTIM_Y + .9 + stand.KESE[1], .42, .42 + stand.KESE[2], 'kese', pah=.5)]
MAKET += [kutu('m_dugme%d' % i, 2.2 + i * 1.15, 3.1 + i * 1.15, 8.2, 9.1, .36 + cz, .52 + cz, 'gri', T, .08) for i in range(4)]


def fis_seti(aci, kuyruk, yer):
    """PORT_FIS (stand.port_fis): fis, alti tel, cihaz ucu. Olcu ve yol modelin kendisidir, resim icin ayrica cizilmez."""
    r = []
    for n, renk, V, F in stand.port_fis(aci, kuyruk):
        me = bpy.data.meshes.new(n)
        me.from_pydata([yer @ Vector(p) for p in V], [], F)
        me.materials.append(M[renk])
        ob = bpy.data.objects.new('g_' + n, me)
        sc.collection.objects.link(ob)
        r.append(ob)
    return r


FIS_ = {(0, 'stand'): fis_seti(0, True, Matrix.Identity(4)), (stand.ACIK, 'stand'): fis_seti(stand.ACIK, True, Matrix.Identity(4)), (0, 'garaj'): fis_seti(0, False, stand.GARAJ_YER)}
wd = fo.KOL_DUVAR
KIRIS = [kutu('m_kiris', -24, 24, wd['s'] - 29.05, wd['s'] - 27.05, wd['z'] - 1, wd['z'] + 1, 'profil', pah=.12)]
KIRIS += [kutu('m_vida%d' % i, sg * wd['vida']['x'] - .42, sg * wd['vida']['x'] + .42, wd['s'] - 29.95, wd['s'] - 29.5, wd['z'] - .42, wd['z'] + .42, 'profil', pah=.2) for i, sg in enumerate((1, -1))]
zemin = kutu('zemin', -300, 300, -300, 300, -.5, 0, 'gri', pah=0)
zemin.data.materials.clear()
zemin.data.materials.append(boya('ist_zemin', (.36, .365, .37), .75))

w = bpy.data.worlds.new('ist')
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value, w.node_tree.nodes['Background'].inputs[1].default_value = (.72, .75, .8, 1), .55
sc.world = w


def isik(konum, hedef, boy, guc):
    L = bpy.data.lights.new('i', 'AREA')
    L.size, L.energy = boy, guc
    ob = bpy.data.objects.new('i', L)
    ob.location = konum
    ob.rotation_euler = (Vector(hedef) - Vector(konum)).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(ob)


isik((70, 60, 90), (0, 15, 5), 60, 90000)
isik((-90, 90, 60), (0, 20, 5), 50, 60000)
isik((0, -90, 80), (0, 0, 5), 70, 50000)

GOR = {   # ad: (kamera, hedef, mercek, kol acisi, arac var mi, maket var mi)
    'istasyon': ((58, 94, 50), (0, 13.5, 4.5), 48, 0, 1, 1),
    'istasyon-yan': ((112, 34, 20), (0, 9.5, 7.5), 48, 0, 1, 1),
    'istasyon-uc': ((17, 38, 27), (0, 24.2, 14.6), 60, 0, 1, 0),
    'istasyon-kablo': ((-21, -4, 7), (0, 27, 11.2), 62, 0, 0, 0),                            # fis, alti tel ve kelepce; aracsiz, kolun oluklu yuzunden
    'istasyon-bos': ((50, 82, 56), (0, 18, 2), 48, stand.ACIK, 0, 0),
    'kol-garaj': ((46, 62, 27), (0, 27.5, 7.5), 52, 0, 1, 0),                               # tekerler yerde, modul kiris parcasinda
    'kol-modul': ((-30, -18, 27), (0, 31.5, 6.2), 62, 0, 0, 0),                              # modul ortada, iki ara parca iki yanda
}
sc.render.engine = 'BLENDER_EEVEE'
sc.eevee.taa_render_samples = 48
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1200, 780, 100
sc.view_settings.view_transform, sc.view_settings.exposure = 'AgX', .35
sc.render.image_settings.file_format, sc.render.image_settings.quality = 'JPEG', 88
sc.use_nodes = False
sc.render.use_compositing = False
GIZLI = {ob.name: ob.hide_render for ob in sc.objects}
KOKLER, Z0 = set(ARAC), {ob.name: ob.location.z for ob in ARAC}
AR_HEP = [ob for ob in sc.objects if ob in KOKLER or any(p in KOKLER for p in iter(lambda o=[ob]: o.__setitem__(0, o[0].parent) or o[0], None))]
rig['charge_flap'] = type(rig['charge_flap'])(1)
rig.update_tag()
for ad, (kam, hed, mm, aci, arac, maket) in GOR.items():
    if SEC and ad not in SEC:
        continue
    for ob in AR_HEP:
        ob.hide_render = GIZLI[ob.name] or not arac or ob.type == 'LIGHT'
    for ob in MAKET:
        ob.hide_render = not maket
    garaj, ayrik = ad == 'kol-garaj', ad == 'kol-modul'
    for (a_, y_), obs in FIS_.items():
        for ob in obs:
            ob.hide_render = ayrik or (a_, y_) != (aci, 'garaj' if garaj else 'stand')
    for ob in KIRIS:
        ob.hide_render = not garaj
    for ob in ARAC:
        ob.location.z = Z0[ob.name] - (stand.YUK if garaj else 0)
    for n, ob in IST.items():
        yer = stand.GARAJ_YER if garaj else Matrix.Identity(4)
        if ayrik:
            yer = Matrix.Translation(dict(stand_direk=(9.5, 3, 0), kol_duvar=(-9.5, 3, -4.4)).get(n, (0, -5, 0)))
        ob.matrix_world = yer @ (stand.kol_yeri(aci) if n in stand.KOLLA_DONEN else Matrix.Identity(4))
        ob.hide_render = n not in (*stand.KOLUN, 'kol_duvar', 'stand_direk')[:None if ayrik else 5] if garaj or ayrik else n == 'kol_duvar'
    cd = bpy.data.cameras.new(ad)
    cd.lens, cd.clip_end = mm, 1000
    ob = bpy.data.objects.new(ad, cd)
    ob.location = kam
    ob.rotation_euler = (Vector(hed) - Vector(kam)).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(ob)
    sc.camera = ob
    sc.render.filepath = os.path.abspath(os.path.join(CIKIS, ad + '.jpg'))
    bpy.ops.render.render(write_still=True)
    print('GORSEL', sc.render.filepath)
