# -*- coding: utf-8 -*-
"""
tani_render.py - uygulamadaki Tanilama sayfasinin arac ici gorseli (ham kareler). Birlestirme: tani_birlestir.py.
    Blender -b out/montaj_gercek.blend -P tools/tani_render.py -- <genislik> <ornek> <klasor>
Kamera, uygulamanin ustten gorunen govde karesiyle ayni (pi/tasarim/uygulama/kaynak/tur.py, kare 24): rontgen gecisinde ikisi ust uste oturur.
Renk: siyah ve koyu gri. Kirmizi yalniz uyari icindir, gorselde kullanilmaz.
"""
import math
import os
import re
import sys
import bpy
from mathutils import Vector
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOK, 'src'))
from gercek import sahne     # noqa: E402
W, ORNEK, YER = int(sys.argv[-3]), int(sys.argv[-2]), sys.argv[-1]
sc = bpy.context.scene
PARCA = [('ana_kart',), ('zone_F',), ('zone_R',), ('guc_karti',), ('battery_lipo', 'pil_kilif', 'pil_kayis', 'pil_besik', 'pil_mandal'), ('pi5',)]     # surus-tani.js KARTLAR sirasi
TUT = {q for p in PARCA for q in p}
GIZLI_KOL = ('3_Isiklar', '4_Govde', '6_Eklentiler', '7_Iskelet', '10_Park', '11_Ekler')
GIZLI = ('etk_', 'vida_', 'klips_', 'park_klips', 'ground', 'LED_', 'sokum_', 'on_bolme', 'on_perde', 'fan_', 'kopru_', 'filtre', 'giris_', 'cikis_', 'hava_', 'rakor_', 'kanal_', 'alt_', 'body_post', 'camera_', 'charge_port', 'sarj_halka', 'port_karti')
KABLO = re.compile(os.environ.get('TANI_KABLO', '.^'))      # cizilecek kablo ve fisler


def malzemeler():
    """Her renk griye yaklasir; metal parlak, plastik mat kalir."""
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        nt = m.node_tree
        for n in list(nt.nodes):
            if n.type == 'EMISSION':
                n.inputs['Strength'].default_value = 0
            if n.type != 'BSDF_PRINCIPLED':
                continue
            for q in list(n.inputs['Emission Strength'].links):
                nt.links.remove(q)
            n.inputs['Emission Strength'].default_value = 0
            i = n.inputs['Base Color']
            h = nt.nodes.new('ShaderNodeHueSaturation')
            kart = m.name.startswith('g_kart')
            kablo = m.name.startswith('g_kablo')
            h.inputs['Saturation'].default_value = .28 if kart else .0
            h.inputs['Value'].default_value = 1.0 if kart else .22 if kablo else .5
            if i.links:
                nt.links.new(i.links[0].from_socket, h.inputs['Color'])
            else:
                r = i.default_value
                h.inputs['Color'].default_value = r
                if not kart and not kablo and max(r[:3]) < .05:
                    h.inputs['Value'].default_value = 1.0
            nt.links.new(h.outputs[0], i)


gizle = set()
for c in bpy.data.collections:
    if c.name.startswith(GIZLI_KOL):
        gizle |= {o.name for o in c.all_objects}
for o in list(sc.objects):
    if o.type in ('LIGHT', 'CAMERA'):
        bpy.data.objects.remove(o)
for o in sc.objects:
    kb = o.name.startswith(('kb_', 'fis_'))
    o.hide_render = o.name not in TUT and (o.name in gizle or o.name.startswith(GIZLI) or (kb and not KABLO.search(o.name)))
if os.environ.get('TANI_LISTE'):
    print('KABLOLAR', ' '.join(sorted(o.name for o in sc.objects if o.name.startswith(('kb_', 'fis_')))))
malzemeler()
sahne.cycles(W, W * 3 // 4, ORNEK)
cd = bpy.data.cameras.new('t')
cd.sensor_fit, cd.angle, cd.clip_end = 'HORIZONTAL', math.radians(26), 2000
co = bpy.data.objects.new('t', cd)
co.location = (0, 0, 190)
co.rotation_euler = (0, 0, math.pi)      # burun ekranin ustunde, tur.py kare 24
sc.collection.objects.link(co)
sc.camera = co
w = bpy.data.worlds.new('w')
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)
sc.world = w
SOG = (.86, .92, 1)
L = [sahne.isik('a', (-75, -45, 70), (0, 0, 6), 18, 105000, SOG, 120), sahne.isik('b', (85, 40, 45), (0, 0, 6), 14, 52000, SOG, 120),
     sahne.isik('c', (0, -10, 150), (0, 0, 6), 60, 52000, (1, 1, 1), 60)]
r = sc.render
r.image_settings.file_format, r.image_settings.color_mode = 'PNG', 'RGB'
os.makedirs(YER, exist_ok=True)
r.filepath = os.path.join(YER, 'ic.png')
bpy.ops.render.render(write_still=True)
# maske: alti parcanin gorunen yuzeyi, her biri kendi gri duzeyinde
sc.view_settings.view_transform, sc.view_settings.look = 'Raw', 'None'
sc.cycles.samples, sc.cycles.use_denoising = 8, False
duz = {}
for k in range(7):
    m = bpy.data.materials.new('mk%d' % k)
    m.use_nodes = True
    e = m.node_tree.nodes.new('ShaderNodeEmission')
    e.inputs[0].default_value = (k / 6,) * 3 + (1,)
    m.node_tree.links.new(e.outputs[0], m.node_tree.nodes['Material Output'].inputs[0])
    duz[k] = m
for o in sc.objects:
    if o.type in ('MESH', 'CURVE') and not o.hide_render:
        k = next((i + 1 for i, p in enumerate(PARCA) if o.name in p), 0)
        if o.data.users > 1:
            o.data = o.data.copy()
        for i in range(max(1, len(o.data.materials))):
            if i < len(o.data.materials):
                o.data.materials[i] = duz[k]
            else:
                o.data.materials.append(duz[k])
        for s in o.material_slots:
            s.material = duz[k]
r.filepath = os.path.join(YER, 'maske.png')
bpy.ops.render.render(write_still=True)
