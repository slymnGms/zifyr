# -*- coding: utf-8 -*-
"""
gercek_arac_render.py - etiketli aracin gercekci cizimleri (previews/gercek/).
    Blender -b out/montaj_gercek.blend -P tools/gercek_arac_render.py -- <etiket_ic,etiket_yakin,dis_kapali,dis_arka> <genislik> <ornek> [klasor]
Govde: belgedeki gibi mat siyah, baski PETG. Baski katmani izi (0,2 mm) ve toz VARSAYIMDIR; yuzey islemi belgede karara baglanmadi.
"""
import json
import os
import sys
import bpy
from mathutils import Vector
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOK, 'src'))
from gercek import etiket, sahne     # noqa: E402
a = sys.argv[sys.argv.index('--') + 1:]
IC = ('kb_', 'fis_', 'vida_', 'klips_', 'park_klips', 'etk_', 'frame_', 'carrier_', 'cob_', 'g_')
sc = bpy.context.scene


def govde_boyasi():
    for ad in ('mat_body',):
        m = bpy.data.materials[ad]
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        b.inputs['Roughness'].default_value = .52
        tc, sep, ml, sn, n1, n2, r, bp, k = (nt.nodes.new('ShaderNode' + t) for t in ('NewGeometry', 'SeparateXYZ', 'Math', 'Math', 'TexNoise', 'TexNoise', 'MapRange', 'Bump', 'MapRange'))
        nt.links.new(tc.outputs['Position'], sep.inputs[0])
        ml.operation, ml.inputs[1].default_value = 'MULTIPLY', 6.2832 / .02      # 0,2 mm katman
        sn.operation = 'SINE'
        nt.links.new(sep.outputs[2], ml.inputs[0])
        nt.links.new(ml.outputs[0], sn.inputs[0])
        bp.inputs['Strength'].default_value, bp.inputs['Distance'].default_value = .12, .0008
        nt.links.new(sn.outputs[0], bp.inputs['Height'])
        nt.links.new(bp.outputs[0], b.inputs['Normal'])
        for n, o in ((n1, .35), (n2, 9.0)):
            n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = o, 6
            nt.links.new(tc.outputs['Position'], n.inputs['Vector'])
        r.inputs['From Min'].default_value, r.inputs['From Max'].default_value, r.inputs['To Min'].default_value, r.inputs['To Max'].default_value = .3, .7, .50, .57
        nt.links.new(n1.outputs[0], r.inputs[0])
        nt.links.new(r.outputs[0], b.inputs['Roughness'])
        k.inputs['From Min'].default_value, k.inputs['From Max'].default_value, k.inputs['To Min'].default_value, k.inputs['To Max'].default_value = .4, .8, .014, .022
        nt.links.new(n2.outputs[0], k.inputs[0])
        cc = nt.nodes.new('ShaderNodeCombineColor')
        for i in range(3):
            nt.links.new(k.outputs[0], cc.inputs[i])
        nt.links.new(cc.outputs[0], b.inputs['Base Color'])


def isik_gucu(k):
    m = bpy.data.materials.get('mat_led_pixel')
    if m:
        e = next(n for n in m.node_tree.nodes if n.type == 'EMISSION')
        for q in list(e.inputs['Strength'].links):
            m.node_tree.links.remove(q)
        e.inputs['Strength'].default_value = k


def kapak(**kw):
    c = bpy.data.objects['BAT_Kontrol']
    for k, v in kw.items():
        c[k] = float(v)
    c.update_tag()
    sc.frame_set(sc.frame_current)
    bpy.context.view_layer.update()


govde_boyasi()
for o in list(sc.objects):
    if o.type in ('LIGHT', 'CAMERA'):
        bpy.data.objects.remove(o)
kalici = list(sc.objects)
w, ornek = int(a[1]), int(a[2])
yer = a[3] if len(a) > 3 else os.path.join(KOK, 'previews', 'gercek')
os.makedirs(yer, exist_ok=True)
for ad in a[0].split(','):
    for o in list(sc.objects):
        if o not in kalici:
            bpy.data.objects.remove(o)
    dis = ad.startswith('dis_')
    kapak(hood_mid=ad == 'etiket_ic', hood_deck=ad == 'etiket_ic')
    mod = {d: q for q, x in json.load(open(etiket.MONTAJ, encoding='utf-8'))['moduller'].items() for d in x['dugum']}
    for o in kalici:
        o.hide_render = ad == 'etiket_yakin' and (mod.get(o.name) or mod.get(o.parent.name if o.parent else '')) in etiket.KAPAK or o.name == 'ground' or (dis and (o.name.startswith(IC) or o.name in ('pi5', 'ana_kart', 'guc_karti', 'zone_F', 'zone_R', 'pi_5v', 'gnss_modul'))) or (not dis and o.name.startswith('LED_'))
    sahne.cycles(w, int(w / 1.5), ornek)
    if ad == 'etiket_yakin':
        r = next(r for r in json.load(open(etiket.RAPOR, encoding='utf-8'))['yer'] if r['kod'] == (a[4] if len(a) > 4 else 'M02') and r['uc'] != 'b')
        T = bpy.data.objects[r['nesne']]
        c = sum((T.matrix_world @ Vector(q) for q in T.bound_box), Vector()) / 8
        n, y = Vector(r['normal']), Vector(r['yukari'])
        d = (n + y.cross(n) * -.35 - y * .55).normalized()
        sahne.studyo(c, 5, dunya=.5)
        sahne.kamera(c + d * 18, c, lens=100, f=9, yukari='Y')
    elif dis:
        isik_gucu(2.6)
        c = Vector((0, 0, 6))
        sahne.studyo(c, 34, dunya=.55, zemin=0)
        d = Vector((.62, -1, .30) if ad == 'dis_kapali' else (-.62, 1, .38)).normalized()
        sahne.kamera(c + d * 150, c + Vector((0, 0, -.5)), lens=88, f=22, yukari='Y')
    else:
        c = Vector((0, -2.5, 10))
        sahne.studyo(c, 30, dunya=.9, zemin=0)
        sahne.isik('ic', c + Vector((-6, -34, 52)), c, 22, 26000)          # acik kaputun icine
        sahne.kamera(c + Vector((.22, -.95, 1.0)).normalized() * 110, c, lens=112, f=22, yukari='Y')
    sahne.cek(os.path.join(yer, ad + '.jpg'))
    print('GORSEL', ad)
