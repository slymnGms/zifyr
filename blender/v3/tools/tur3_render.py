# -*- coding: utf-8 -*-
"""
tur3_render.py - 3. tur (modul / iskelet / kablo) gorselleri. sahne.py'ye dokunmaz, dosyayi KAYDETMEZ.

    Blender -b out/montaj.blend -P tools/tur3_render.py -- <cikti_klasoru> [gorunum,gorunum,...]

Gorunurluk moduller.json -> moduller[..].uyeler listesinden gelir (her dugum tek modulde).
"""
import json
import os
import re
import sys

import bpy
from mathutils import Matrix, Vector

V3 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(V3, "src"))
import rig                                        # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
CIKTI = argv[0]
SEC = argv[1].split(",") if len(argv) > 1 else None
sc = bpy.context.scene
MOD = json.load(open(os.path.join(V3, "moduller.json"), encoding="utf-8"))["moduller"]
UYE = {n: m for m, d in MOD.items() for n in d["uyeler"]}
HL = 28.8 - bpy.data.objects['chassis_plate'].matrix_world.translation.y      # montaj.blend'de rig bütün aracı dingil ortasına kaydırır (şimdi 2,5 mm): sabit değil, modelden okunur


POZLAMA = {'46_kat_kartlar_ust': -2.7}               # tam tepeden, isiklarin altinda: beyaz fisler ve kart yazilari patlamasin


def isik(ad, konum, hedef, boy, guc):
    L = bpy.data.lights.new(ad, 'AREA')
    L.size, L.energy, L.color = boy, guc, (0.90, 0.93, 1.0)
    ob = bpy.data.objects.new(ad, L)
    ob.location = konum
    ob.rotation_euler = (Vector(hedef) - Vector(konum)).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(ob)


def kamera(ad, konum, hedef, lens=None, ortho=None):
    cd = bpy.data.cameras.new(ad)
    cd.clip_start, cd.clip_end = 1.0, 2000.0
    if ortho:
        cd.type, cd.ortho_scale = 'ORTHO', ortho
    else:
        cd.lens = lens
    ob = bpy.data.objects.new(ad, cd)
    ob.location = konum
    d = Vector(hedef) - Vector(konum)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(ob)
    sc.camera = ob


def goster(pred):
    arac = set(bpy.data.collections["zifyr"].all_objects)
    for ob in sc.objects:
        if ob.type in ('LIGHT', 'CAMERA'):
            continue
        ob.hide_render = not (ob in arac and ob.type == 'MESH' and pred(ob.name, UYE.get(ob.name, '')))


def kaydir(desen, dv):
    geri = []
    for ob in sc.objects:
        if re.search(desen, ob.name) and ob.type == 'MESH':
            geri.append((ob, ob.matrix_world.copy()))
            ob.matrix_world = Matrix.Translation(Vector(dv)) @ ob.matrix_world
    return geri


PANEL = lambda n, m: m.startswith(('P-', 'K-', 'ALT-')) or m in ('M-BURUN', 'M-KAPUT') or n.startswith(('liner_', 'LED_'))
ICI = lambda n, m: not PANEL(n, m)

# ad: (gorunurluk, kamera konumu (x, s, z), hedef (x, s, z), lens | ('o', olcek), kontrol {..}, kaydirma [(desen, dv)])
GOR = {
    '40_iskelet_moduller_on34': (ICI, (42, -34, 36), (0, 26, 6), 46, {}, []),
    '41_iskelet_moduller_arka34': (ICI, (-42, 92, 36), (0, 30, 6), 46, {}, []),
    '42_on_modul_yakin': (lambda n, m: m in ('M-ON', 'M-ISKELET', 'M-HAVA'), (20, -22, 20), (0, 6, 5), 50, {}, []),
    '43_arka_modul_yakin': (lambda n, m: m in ('M-ARKA', 'M-ISKELET', 'M-YUZGEC_L', 'M-YUZGEC_R'), (-20, 80, 22), (0, 49, 7), 50, {}, []),
    '44_yan_modul_panel_ayri': (lambda n, m: m in ('M-YAN_L', 'M-ISKELET', 'P-side_L', 'M-KAT'), (52, 6, 20), (12, 28, 6), 50, {},
                                [(r'^(body_side_L|vida_side_L_\d+)$', (7, 0, 0))]),
    '45_kaput_kablosu_acik': (lambda n, m: m in ('M-KAT', 'M-ISKELET', 'M-KAPUT'), (-24, 10, 30), (2, 30, 11), 50, {'hood_mid': 1.0}, []),
    '46_kat_kartlar_ust': (lambda n, m: m == 'M-KAT', (0, 32.5, 120), (0, 32.5, 8), ('o', 42), {}, []),
    '47_sasi_ust': (lambda n, m: m in ('M-SASI', 'PIL'), (0, 29, 120), (0, 29, 3), ('o', 52), {}, []),
    '48_kablolar_govdesiz': (lambda n, m: ICI(n, m), (-40, -22, 52), (0, 29, 6), 44, {}, []),
    # gunluk pil cikisi: kaput acik, pil yerinde (cekme kayisi ustte); ustten ek isik
    '49_pil_cikis': (lambda n, m: True, (-34, 4, 44), (-3, 27, 9), 42, {'hood_mid': 1.0}, []),
}


def main():
    os.makedirs(CIKTI, exist_ok=True)
    k = bpy.data.objects["BAT_Kontrol"]
    k.location = (0, rig.ROOT_Y, 0)
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 90
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'
    try:
        sc.eevee.taa_render_samples = 40
    except Exception:
        pass
    w = bpy.data.worlds.new("tur3_dunya")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.20, 0.22, 0.26, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    sc.world = w
    for ob in list(sc.objects):
        if ob.type in ('LIGHT', 'CAMERA'):
            bpy.data.objects.remove(ob)
    isik("ana", (-30, -40, 70), (0, 0, 6), 70, 6.0e4)
    isik("dolgu", (45, 10, 50), (0, 5, 6), 80, 3.5e4)
    isik("arka", (0, 60, 45), (0, 10, 6), 60, 2.5e4)
    isik("on", (10, -70, 30), (0, -10, 6), 60, 2.2e4)
    isik("pil", (-14, -6, 55), (-4, -2, 8), 45, 5.0e4)                # kaput agzinin ustunden: pil yuvasi golgede kalmasin
    sc.render.resolution_x, sc.render.resolution_y = 1500, 1050
    for ad, (pred, kon, hed, lens, ktr, kay) in GOR.items():
        if SEC and not any(s in ad for s in SEC):
            continue
        eski = {p: k[p] for p in ktr}
        for p, v in ktr.items():
            k[p] = v
        k.update_tag()
        bpy.context.view_layer.update()
        sc.frame_set(sc.frame_current)
        goster(pred)
        geri = [g for d, dv in kay for g in kaydir(d, dv)]
        kon_b, hed_b = (kon[0], kon[1] - HL, kon[2]), (hed[0], hed[1] - HL, hed[2])
        if isinstance(lens, tuple):
            kamera("k_" + ad, kon_b, hed_b, ortho=lens[1])
        else:
            kamera("k_" + ad, kon_b, hed_b, lens=lens)
        bpy.context.view_layer.update()
        sc.render.filepath = os.path.join(CIKTI, ad + ".jpg")
        sc.view_settings.exposure = POZLAMA.get(ad, 0.0)
        bpy.ops.render.render(write_still=True)
        for ob, mw in geri:
            ob.matrix_world = mw
        for p, v in eski.items():
            k[p] = v
        print("TUR3 RENDER:", sc.render.filepath)


main()
