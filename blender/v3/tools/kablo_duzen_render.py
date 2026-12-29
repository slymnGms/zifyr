# -*- coding: utf-8 -*-
"""
kablo_duzen_render.py - eski ve yeni kablo duzeni, ayni kamera: ustten ve sagdan (dosyayi KAYDETMEZ).

    Blender -b <bir>/montaj.blend -P tools/kablo_duzen_render.py -- <klasor> once|sonra
    python3 tools/kablo_duzen_render.py --birlestir <klasor> <previews>    -> 50_kablo_duzen_ust.jpg, 51_kablo_duzen_sag.jpg
    KANAL=1 ile ayni iki komut 3.4 -> 3.6 kanal turunu cizer: on modul ile sag ust boru yakindan -> 52_kablo_kanal_on.jpg, 53_kablo_kanal_sag.jpg
    DUZ=1 ile guc hattinin eksene oturmasini cizer: kat levhasi ve kartlar gizli, ustten ve capraz -> 54_guc_hatti_ust.jpg, 55_guc_hatti_capraz.jpg

Renkler yalniz bu gorselde: degisen kablo turuncu, yeni ya da degisen kart / kanal / fis camgobegi, dokunulmayan kablo acik gri.
"""
import os
import re
import sys

V3 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KANAL, DUZ = os.environ.get("KANAL") == "1", os.environ.get("DUZ") == "1"
BASLIK = {"ust": "54_guc_hatti_ust.jpg", "capraz": "55_guc_hatti_capraz.jpg"} if DUZ else {"on": "52_kablo_kanal_on.jpg", "sag": "53_kablo_kanal_sag.jpg"} if KANAL else {"ust": "50_kablo_duzen_ust.jpg", "sag": "51_kablo_duzen_sag.jpg"}

if "--birlestir" in sys.argv:
    from PIL import Image, ImageDraw, ImageFont
    k, hedef = sys.argv[sys.argv.index("--birlestir") + 1:][:2]
    F = lambda px: ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", px)
    for ad, dosya in BASLIK.items():
        a, b = (Image.open(os.path.join(k, "%s_%s.jpg" % (e, ad))).convert("RGB") for e in ("once", "sonra"))
        W, H = a.size
        im = Image.new("RGB", (W, 2 * H + 170), (8, 12, 20))
        d = ImageDraw.Draw(im)
        for y, g, t in ((0, a, "Önce (3.4)" if KANAL else "Önce"), (H + 60, b, "Sonra (3.6)" if KANAL else "Sonra")):
            d.text((20, y + 12), t, font=F(32), fill=(240, 244, 250))
            im.paste(g, (0, y + 60))
        x = 20
        for renk, t in (((255, 110, 20), "değişen kablo"), ((0, 190, 215), "kanal ve tutucu" if KANAL else "tutucu ve kablo yolu" if DUZ else "yeni ya da değişen kart, kanal, yol"), *(() if DUZ else (((190, 195, 200), "dokunulmayan kablo"),))):
            d.rectangle((x, 2 * H + 134, x + 22, 2 * H + 156), fill=renk)
            d.text((x + 32, 2 * H + 131), t, font=F(24), fill=(200, 208, 220))
            x += 70 + int(d.textlength(t, font=F(24)))
        im.save(os.path.join(hedef, dosya), quality=90)
        print("yazildi", dosya, im.size)
    sys.exit(0)

import bpy                                        # noqa: E402
from mathutils import Vector                      # noqa: E402
sys.path.insert(0, os.path.join(V3, "src"))
import rig                                        # noqa: E402

CIKTI, EK = sys.argv[sys.argv.index("--") + 1:][:2]
KOD = r"(K_\w+?|[FR]_(PL|PR|EK|P[1-4])|Y[LR]_P[12]|J_HALL|J_ISIM|FAZ)"
DEGISEN = re.compile(r"^(kb|spiral)_[a-zA-Z]+(_[LR])?_%s(_\d+)?$" % KOD)
YENI = re.compile(r"^(kamera_(karti|modulu|fis_karti|yuva_karti)|kanal_sag_kapak|sasi_kablo_yolu|fis_sasi_FAZ_B)")
if KANAL:
    DEGISEN = re.compile(r"^(kb|spiral)_[a-zA-Z]+(_[LR])?_(X3R|K_SAG|K_ON|F_EK|F_P1|F_P4|F_PL|F_PR)(_\d+)?$")
    YENI = re.compile(r"^(kanal_(on|sag_ust)|klips_(on|iskelet)_\d+)$")
GIZLE = ('body_', 'led_', 'cob_', 'LED_chain', 'liner_', 'hinge_tongue', 'carrier_', 'cam_glass', 'win_', 'fin_L', 'fin_R', 'finbase', 'fincore',
         'finaxle', 'finpin', 'alt_', 'hava_', 'park_', 'pad_', 'sonar_shroud', 'grille', 'diffuser', 'splitter', 'rail_light', 'wheel', 'tire', 'rim')
if DUZ:
    DEGISEN = re.compile(r"^(kb|spiral)_[a-zA-Z]+(_[LR])?_(J_BAT|J_BAL|J_ESC|M_[ABC]|K_BEYIN|K_PI|X5|K_MOTOR|J_ESCS|J_STEER|J_ISIM|J_HALL|FAZ)(_\d+)?$")
    YENI = re.compile(r"^(sasi_kablo_yolu|klips_(sasi|pil)_\d+)$")
    KAPSAM_FIS = re.compile(r"^fis_[a-zA-Z]+(_[LR])?_(J_BAT|J_BAL|J_ESC|M_[ABC]|K_BEYIN|K_PI|X5|K_MOTOR|J_ESCS|J_STEER|J_ISIM|J_HALL|FAZ)_[AB]")
    GIZLE += ('deck_plate', 'guc_karti', 'ana_kart', 'LED', 'frame_', 'kanal_', 'hoparlor', 'speaker', 'ses_', 'gnss', 'pi5', 'pi_', 'kamera_', 'vida_', 'klips_kat', 'klips_isk', 'estop', 'sokum', 'etiket', 'fan_', 'filtre', 'yan_', 'zone_', 'port_', 'camera', 'shock', 'spring', 'burun')
sc = bpy.context.scene


def renk(ad, c):
    m = bpy.data.materials.new(ad)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value = .5
    return m


def main():
    os.makedirs(CIKTI, exist_ok=True)
    bpy.data.objects["BAT_Kontrol"].location = (0, rig.ROOT_Y, 0)
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.16, .18, .22, 1)
    sc.world = w
    for ob in list(sc.objects):
        if ob.type in ('LIGHT', 'CAMERA'):
            bpy.data.objects.remove(ob)
    M = [renk("t", (1, .16, .01)), renk("c", (0, .5, .7)), renk("g", (.5, .53, .56))]
    say = [0, 0, 0]
    gov = set()
    for c in bpy.data.collections:
        if any(k in c.name.lower() for k in ('govde', 'alttaban', 'alt_taban', 'havalandirma')):
            gov |= set(c.all_objects)
    for ob in sc.objects:
        ad = ob.name.split('.')[0]
        if ob in gov or ob.name.startswith(GIZLE) or DUZ and ad.startswith('fis_') and not KAPSAM_FIS.match(ad):
            ob.hide_render = True
        if ob.type != 'MESH':
            continue
        i = 0 if DEGISEN.match(ad) else 1 if YENI.match(ad) else 2 if ad.startswith(('kb_', 'spiral_')) else None
        if i is not None:
            say[i] += 1
            if DUZ and i == 2:
                ob.hide_render = True
            for s in ob.material_slots:
                s.link = 'OBJECT'
                s.material = M[i]
    print("DUZEN RENDER %s: %d degisen kablo, %d yeni parca, %d oteki" % (EK, *say))
    for konum, boy, guc in (((-30, -40, 70), 70, 1.6e5), ((45, 10, 60), 80, 9e4), ((-70, 5, 15), 60, 9e4)):
        L = bpy.data.lights.new("a", 'AREA')
        L.size, L.energy = boy, guc * .22
        o_ = bpy.data.objects.new("a", L)
        o_.location = konum
        o_.rotation_euler = (Vector((0, 0, 6)) - Vector(konum)).to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(o_)
    for ad, konum, yuk, olcek, boyut in ((("ust", (0, -1.5, 90), (-1, 0, 0), 38, (1700, 1000)), ("capraz", (52, 40, 62), None, 34, (1700, 1000))) if DUZ else (("on", (0, -90, 5), (0, 0, 1), 27, (1700, 700)), ("sag", (-90, 0, 9.5), (0, 0, 1), 27, (1700, 600))) if KANAL else
                                         (("ust", (0, 0, 90), (-1, 0, 0), 60, (1700, 760)), ("sag", (-90, 0, 6.5), (0, 0, 1), 60, (1700, 560)))):
        cd = bpy.data.cameras.new(ad)
        cd.type, cd.ortho_scale, cd.clip_end = 'ORTHO', olcek, 500
        cam = bpy.data.objects.new(ad, cd)
        z_ = (Vector(konum) - (Vector((0, 0, konum[2] if ad != "ust" else 0)) if yuk and not DUZ else Vector((0, -1.5, 4 if ad != "ust" else 0)))).normalized()
        y_ = Vector(yuk) if yuk else (Vector((0, 0, 1)) - z_ * z_.z).normalized()
        x_ = y_.cross(z_)
        from mathutils import Matrix
        cam.matrix_world = Matrix.Translation(konum) @ Matrix((x_, y_, z_)).transposed().to_4x4()
        sc.collection.objects.link(cam)
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = boyut
        sc.render.filepath = os.path.join(CIKTI, "%s_%s.jpg" % (EK, ad))
        bpy.ops.render.render(write_still=True)


main()
