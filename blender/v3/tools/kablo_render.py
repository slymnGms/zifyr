# -*- coding: utf-8 -*-
"""
kablo_render.py - kablo duzeni karsilastirma gorselleri (sahne.py'ye dokunmaz, dosyayi KAYDETMEZ).

    Blender -b <bir>/montaj.blend -P tools/kablo_render.py -- <cikti_klasoru> <on_ek>
        -> <on_ek>_genel.jpg (butun arac, govde kabugu gizli), <on_ek>_kat.jpg (kat ortasina sag onden ~45 derece)
    python3 tools/kablo_render.py --birlestir <once_klasoru> <sonra_klasoru> <previews>
        -> 30_kablo_once_sonra.jpg, 32_kat_yakin.jpg (ustte / solda once, altta / sagda sonra; ayni kamera)

"Once" = 6e63f28 surumunun kendi klasorunde kurulmus montaj.blend'i, "sonra" = guncel out/montaj.blend.
"""
import os
import sys

V3 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def birlestir(once, sonra, hedef, yazi):
    from PIL import Image, ImageDraw, ImageFont

    def font(px, kalin=False):
        for yol in (("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if kalin else "/System/Library/Fonts/Supplemental/Arial.ttf"),
                    "/System/Library/Fonts/Helvetica.ttc"):
            if os.path.exists(yol):
                return ImageFont.truetype(yol, px)
        return ImageFont.load_default()

    for ad, dosya in (("genel", "30_kablo_once_sonra.jpg"), ("kat", "32_kat_yakin.jpg")):
        a = Image.open(os.path.join(once, "once_%s.jpg" % ad)).convert("RGB")
        b = Image.open(os.path.join(sonra, "sonra_%s.jpg" % ad)).convert("RGB")
        W, H = a.size
        im = Image.new("RGB", (2 * W + 12, H + 70), (8, 12, 20))
        im.paste(a, (0, 70))
        im.paste(b, (W + 12, 70))
        d = ImageDraw.Draw(im)
        fb, f = font(30, True), font(22)
        for x, bas, alt in ((16, "Önce", yazi[0]), (W + 28, "Sonra", yazi[1])):
            d.text((x, 8), bas, font=fb, fill=(240, 244, 250))
            d.text((x, 42), alt, font=f, fill=(170, 182, 200))
        im.save(os.path.join(hedef, dosya), quality=91)
        print("yazildi", os.path.join(hedef, dosya))


if "--birlestir" in sys.argv:
    i = sys.argv.index("--birlestir")
    birlestir(sys.argv[i + 1], sys.argv[i + 2], sys.argv[i + 3], sys.argv[i + 4:i + 6])
    sys.exit(0)

import bpy                                        # noqa: E402
from mathutils import Vector                      # noqa: E402

sys.path.insert(0, os.path.join(V3, "src"))
import rig                                        # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
CIKTI, EK = argv[0], argv[1]
sc = bpy.context.scene
GIZLE = ('body_', 'led_', 'cob_', 'LED_chain', 'liner_', 'hinge_tongue', 'carrier_', 'cam_glass', 'win_', 'fin_L', 'fin_R', 'finbase', 'fincore',
         'finaxle', 'finpin', 'alt_', 'hava_', 'park_', 'pad_', 'sonar_shroud', 'grille', 'diffuser', 'splitter', 'rail_light')


def isik(ad, konum, hedef, boy, guc):
    L = bpy.data.lights.new(ad, 'AREA')
    L.size, L.energy, L.color = boy, guc, (0.86, 0.90, 1.0)
    ob = bpy.data.objects.new(ad, L)
    ob.location = konum
    ob.rotation_euler = (Vector(hedef) - Vector(konum)).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(ob)


def kamera(ad, konum, hedef, lens):
    cd = bpy.data.cameras.new(ad)
    cd.lens, cd.clip_start, cd.clip_end = lens, 1.0, 2000.0
    ob = bpy.data.objects.new(ad, cd)
    ob.location = konum
    ob.rotation_euler = (Vector(hedef) - Vector(konum)).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(ob)
    sc.camera = ob


def main():
    os.makedirs(CIKTI, exist_ok=True)
    bpy.data.objects["BAT_Kontrol"].location = (0, rig.ROOT_Y, 0)
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 92
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'
    try:
        sc.eevee.taa_render_samples = 48
    except Exception:
        pass
    w = bpy.data.worlds.new("kablo_dunya")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.16, 0.18, 0.22, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    sc.world = w
    for ob in list(sc.objects):
        if ob.type in ('LIGHT', 'CAMERA'):
            bpy.data.objects.remove(ob)
    arac = set(bpy.data.collections["zifyr"].all_objects)
    gov = set()
    for cn in ('01_Govde', '02_Isiklar', '08_AltTaban', '09_Havalandirma', '10_Park'):
        c = bpy.data.collections.get(cn)
        if c:
            gov |= set(c.all_objects)
    for c in bpy.data.collections:
        if any(k in c.name.lower() for k in ('govde', 'isik', 'alt_taban', 'alttaban', 'havalandirma', 'park', 'led')):
            gov |= set(c.all_objects)
    n = 0
    for ob in sc.objects:
        if ob.type == 'EMPTY' or ob not in arac or ob in gov or ob.name.startswith(GIZLE):
            ob.hide_render = True
            n += 1
    print("KABLO RENDER: %d nesne gizli, koleksiyonlar: %s" % (n, [c.name for c in bpy.data.collections][:20]))
    isik("ana", (-30, -40, 70), (0, 0, 6), 70, 1.6e5)
    isik("dolgu", (45, 10, 50), (0, 5, 6), 80, 9.0e4)
    isik("arka", (0, 60, 40), (0, 10, 6), 60, 5.0e4)
    sc.render.resolution_x, sc.render.resolution_y = 1400, 1000
    for ad, konum, hedef, lens in (("genel", (-38, -48, 50), (0, 0.5, 6.0), 44),
                                   ("kat", (-19, -13, 33), (-0.5, 8.5, 9.0), 46)):
        kamera("k_" + ad, konum, hedef, lens)
        bpy.context.view_layer.update()
        sc.render.filepath = os.path.join(CIKTI, "%s_%s.jpg" % (EK, ad))
        bpy.ops.render.render(write_still=True)
    print("KABLO RENDER tamam:", CIKTI, EK)


main()
