# -*- coding: utf-8 -*-
"""
alt_taban_render.py - alt taban ve hava akisi onizlemeleri (sahne.py'ye dokunmaz).

    cp out/montaj.blend /gecici/montaj.blend
    Blender -b /gecici/montaj.blend -P tools/alt_taban_render.py -- [cikti_klasoru]

    previews/26_alt_taban.jpg   alttan: paneller, contalar, drenajlar, hava agizlari, acik aks bolmeleri
    previews/27_hava_akisi.jpg  govde yari saydam: giris -> filtre -> fan -> kanal -> kat -> cikis oklari, isi kaynaklari

Dosya KOPYA uzerinde acilir ve kaydedilmez. Etiketler render sonrasi sistem python3 + Pillow ile yazilir
(Blender'in ic yazi tipi Turkce harf tasimaz); Pillow yoksa gorseller etiketsiz kalir.
"""
import json
import os
import sys

V3 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ============================================================================ etiketleme (sistem python3)
def etiketle(klasor):
    from PIL import Image, ImageDraw, ImageFont

    def font(px, kalin=False):
        for yol in (("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if kalin else "/System/Library/Fonts/Supplemental/Arial.ttf"),
                    "/System/Library/Fonts/Helvetica.ttc", "/Library/Fonts/Arial.ttf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
            if os.path.exists(yol):
                return ImageFont.truetype(yol, px)
        return ImageFont.load_default()

    for ad in ("26_alt_taban", "27_hava_akisi"):
        jp = os.path.join(klasor, ad + ".json")
        ip = os.path.join(klasor, ad + ".jpg")
        if not (os.path.exists(jp) and os.path.exists(ip)):
            continue
        J = json.load(open(jp, encoding="utf-8"))
        im = Image.open(ip).convert("RGB")
        d = ImageDraw.Draw(im)
        W, H = im.size
        f, fb, ft = font(int(H / 46)), font(int(H / 46), True), font(int(H / 26), True)
        d.text((int(W * .025), int(H * .03)), J['baslik'], font=ft, fill=(20, 24, 30))
        d.text((int(W * .025), int(H * .03) + int(H / 26) + 10), J['alt_baslik'], font=f, fill=(70, 76, 86))
        for e in J['etiketler']:
            x, y = e['px']
            tx, ty = e['yazi']
            tx, ty = int(tx * W), int(ty * H)
            satirlar = e['metin'].split("\n")
            w = max(d.textlength(s, font=fb if i == 0 else f) for i, s in enumerate(satirlar))
            lh = int(H / 46 * 1.28)
            yuk = lh * len(satirlar)
            if ty <= y <= ty + yuk:                               # yanda: yatay cizgi
                ax, ay = (tx - 8 if tx > x else tx + w + 8), ty + yuk // 2
            else:                                                # ustte / altta: yazinin en yakin kenarina
                ax, ay = min(max(x, tx), tx + w), (ty + yuk + 6 if y > ty else ty - 6)
            d.line([(x, y), (ax, ay)], fill=(30, 34, 40), width=2)
            d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=tuple(e.get('renk', (30, 34, 40))), outline=(255, 255, 255))
            d.rectangle([tx - 6, ty - 4, tx + w + 6, ty + lh * len(satirlar) + 2], fill=(255, 255, 255))
            for i, s in enumerate(satirlar):
                d.text((tx, ty + i * lh), s, font=fb if i == 0 else f, fill=(20, 24, 30) if i == 0 else (70, 76, 86))
        # renk anahtari
        if J.get('anahtar'):
            x0, y0 = int(W * .025), int(H * .955)
            for renk, metin in J['anahtar']:
                d.rectangle([x0, y0, x0 + 22, y0 + 22], fill=tuple(renk), outline=(60, 60, 60))
                d.text((x0 + 30, y0), metin, font=f, fill=(40, 44, 52))
                x0 += 30 + int(d.textlength(metin, font=f)) + 34
        im.save(ip, quality=90)
        os.remove(jp)
        print("ETIKET:", ip)


if "--etiket" in sys.argv:
    etiketle(sys.argv[sys.argv.index("--etiket") + 1])
    sys.exit(0)

# ============================================================================ render (Blender)
import math                                    # noqa: E402
import subprocess                              # noqa: E402
import bpy                                     # noqa: E402
from mathutils import Vector                   # noqa: E402
from bpy_extras.object_utils import world_to_camera_view   # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
KLASOR = argv[0] if argv else os.path.join(V3, "previews")
ANCH = json.load(open(os.path.join(os.environ.get("BAT_OUT") or os.path.join(V3, "out"), "anchors.json"), encoding="utf-8"))
HL = 28.8 - (bpy.data.objects['chassis_plate'].matrix_world.translation.y if bpy.data.objects.get('chassis_plate') else 0.0)      # montaj.blend'de rig bütün aracı dingil ortasına kaydırır (şimdi 2,5 mm): sabit değil, modelden okunur
sc = bpy.context.scene
RX, RY = 2400, 1500


def tr(metin):
    """ondalik nokta -> virgul (Turkce)"""
    import re
    return re.sub(r"(?<=\d)\.(?=\d)", ",", metin)


def katman(ob):
    return ob.users_collection[0].name if ob.users_collection else ""


def srgb(r, g, b, a=1.0):
    f = lambda c: (c / 255.0) ** 2.2
    return (f(r), f(g), f(b), a)


def hazirla():
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'OBJECT'
    sh.show_cavity = True
    sh.cavity_type = 'BOTH'
    sh.show_object_outline = True
    sh.show_shadows = False
    sh.show_xray = False
    sc.display.render_aa = '16'
    sc.world = bpy.data.worlds.new("alt_taban_dunya")
    sc.world.color = (1, 1, 1)
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = RX, RY, 100
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 92
    for ob in bpy.data.objects:
        if ob.type in ('LIGHT',) or ob.name == 'ground':
            ob.hide_render = True


def kamera(ad, konum, hedef, olcek, yukari=None):
    cam = bpy.data.objects.new(ad, bpy.data.cameras.new(ad))
    sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = olcek
    cam.data.clip_end = 500
    cam.location = Vector(konum)
    d = Vector(hedef) - Vector(konum)
    cam.rotation_euler = d.to_track_quat('-Z', yukari or 'Y').to_euler()
    sc.camera = cam
    bpy.context.view_layer.update()
    return cam


def px(cam, p):
    v = world_to_camera_view(sc, cam, Vector(p))
    return [int(v.x * RX), int((1 - v.y) * RY)]


def boya(kural, varsayilan):
    """kural: [(on ek veya katman, renk)] - ilk eslesen; renk None ise gizle"""
    for ob in bpy.data.objects:
        if ob.type != 'MESH':
            continue
        if ob.name == 'ground':
            continue
        renk = varsayilan
        k = katman(ob)
        for anahtar, r in kural:
            if ob.name.startswith(anahtar) or k == anahtar:
                renk = r
                break
        if renk is None:
            ob.hide_render = True
        else:
            ob.hide_render = False
            ob.color = renk


def ok(ad, noktalar, renk, r=0.16):
    """noktalar boyunca boru + uca koni"""
    cu = bpy.data.curves.new(ad, 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('POLY')
    sp.points.add(len(noktalar) - 1)
    for p, q in zip(sp.points, noktalar):
        p.co = (q[0], q[1], q[2], 1)
    cu.bevel_depth = r
    cu.bevel_resolution = 3
    ob = bpy.data.objects.new(ad, cu)
    sc.collection.objects.link(ob)
    ob.color = renk
    a, b = Vector(noktalar[-2]), Vector(noktalar[-1])
    d = (b - a).normalized()
    me = bpy.data.meshes.new(ad + "_uc")
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=r * 2.6, radius2=0.0, depth=r * 6)
    bm.to_mesh(me)
    bm.free()
    uc = bpy.data.objects.new(ad + "_uc", me)
    sc.collection.objects.link(uc)
    uc.location = b + d * r * 2.2
    uc.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    uc.color = renk
    return [ob, uc]


def kure(ad, p, r, renk):
    import bmesh
    me = bpy.data.meshes.new(ad)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=r)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(ad, me)
    sc.collection.objects.link(ob)
    ob.location = p
    ob.color = renk
    return ob


def render(ad, J):
    os.makedirs(KLASOR, exist_ok=True)
    yol = os.path.join(KLASOR, ad + ".jpg")
    sc.render.filepath = yol
    bpy.ops.render.render(write_still=True)
    for e in J['etiketler']:
        e['metin'] = tr(e['metin'])
    J['baslik'], J['alt_baslik'] = tr(J['baslik']), tr(J['alt_baslik'])
    json.dump(J, open(os.path.join(KLASOR, ad + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("RENDER:", yol)


PANEL = srgb(96, 116, 142)
CONTA = srgb(236, 128, 28)
DREN = srgb(20, 190, 215)
HAVA = srgb(40, 120, 235)
AT = ANCH.get('alt_taban', {})
HV = ANCH.get('havalandirma', {})
AI = ANCH.get('iskelet', {}).get('arayuz', {})


def r26():
    boya([('alt_panel_', PANEL), ('alt_conta', CONTA), ('alt_drenaj', DREN), ('alt_vida', srgb(230, 230, 222)),
          ('cikis_panjuru', HAVA), ('giris_labirenti', HAVA), ('sensor_su', srgb(250, 210, 40)),
          ('9_Havalandirma', srgb(60, 90, 130)),
          ('wheel_', srgb(34, 34, 36)), ('chassis_plate', srgb(150, 154, 160)), ('side_guards', srgb(120, 124, 130)),
          ('1_Sasi', srgb(118, 122, 128)), ('4_Govde', srgb(38, 39, 43)), ('5_Kablolar', srgb(170, 60, 50)),
          ('rig', None)], srgb(90, 92, 96))
    cam = kamera("cam_alt_taban", (0, 0, -80), (0, 0, 4), 84)
    cam.rotation_euler = (math.pi, 0, math.pi / 2)               # tam alttan, burun solda
    bpy.context.view_layer.update()
    E = []

    def et(metin, p, yazi, renk=(30, 34, 40)):
        """p ve x aynasindan, yaziya yakin olan isaretlenir"""
        aday = [px(cam, p), px(cam, (-p[0], p[1], p[2]))]
        hedef = (yazi[0] * RX, yazi[1] * RY)
        q = min(aday, key=lambda c: abs(c[1] - hedef[1]))
        E.append(dict(metin=metin, px=q, yazi=yazi, renk=renk))
    z = AT.get('z_alt', 1.2)
    pn = AT.get('paneller', {})
    dl = AT.get('delikler', {})
    vd = AT.get('vida', [])
    dr = AT.get('drenaj', [])
    ab = AT.get('acik_bolge', {})
    g = lambda k: pn.get(k, {})
    U, A = .135, .86
    if dl.get('giris'):
        a = dl['giris'][0]
        et("Hava giriş ağzı (2 adet)\nalttan emer; üstünde labirent", ((a[0] + a[1]) / 2, (a[2] + a[3]) / 2, z), (.10, U), (40, 120, 235))
    et("Orta panel (sol / sağ)\n%.0f cm², eşik kirişine %d × M3" % (g('alt_panel_orta_L').get('alan_cm2', 0),
                                                                    sum(1 for v in vd if v[0] > 9 and abs(v[1]) < 9)), (11.5, -2.0, z), (.33, U))
    if dr:
        d0 = min(dr, key=lambda q: abs(q[1] - 4.0))
        et("Drenaj Ø4 mm (%d adet)\nüstünde labirent şapka" % len(dr), (d0[0], d0[1], z), (.56, U), (20, 190, 215))
    if dl.get('cikis'):
        a = dl['cikis'][1]
        et("Çıkış yarıkları (%d adet)\nkanatlı, arkaya bakar" % len(dl['cikis']), ((a[0] + a[1]) / 2, (a[2] + a[3]) / 2, z), (.76, U), (40, 120, 235))
    et("Burun paneli\n%.0f cm², %d vida,\n%d drenaj" % (g('alt_panel_burun').get('alan_cm2', 0), g('alt_panel_burun').get('vida', 0),
                                                        g('alt_panel_burun').get('drenaj', 0)), (0.0, -26.5, z), (.02, .46))
    et("Kuyruk paneli\n%.0f cm²,\nçıkış panjuru" % g('alt_panel_kuyruk').get('alan_cm2', 0), (0.0, 22.9, z), (.885, .46))
    if ab:
        et("Ön aks bölmesi açık (ıslak bölge)\nsalıncak, şaft, rot burada çalışır", (7.0, sum(ab['on_salincak_y']) / 2, 2.6), (.08, A))
        et("Arka aks bölmesi açık\nhavanın ana çıkışı", (7.0, sum(ab['arka_salincak_y']) / 2, 2.6), (.80, A))
    et("TPU conta 1 mm\ngövde alt kenarı ile panel arası", (max([v[0] for v in vd if abs(v[1]) < 9] or [12.2]) + 1.3, 2.0, z + .25), (.59, A), (236, 128, 28))
    et("TPU dudak\nşasi yan korumasına yaslanır", (7.62, -4.0, z), (.36, A), (236, 128, 28))
    et("Şasi plakası (alüminyum)\npanel alt yüzü aynı hizada", (0.0, 1.0, z), (.40, .47))
    render("26_alt_taban", dict(
        baslik="Alt taban: 4 panel, %.0f cm², ~%.0f g PETG" % (AT.get('toplam_alan_cm2', 0), AT.get('toplam_kutle_g', 0)),
        alt_baslik="Alttan görünüş, burun solda. %d vida, %d drenaj; şasi altı ile aynı düzlemde, yerden yükseklik değişmez." % (len(vd), len(dr)),
        etiketler=E,
        anahtar=[((96, 116, 142), "Panel (PETG 2 mm)"), ((236, 128, 28), "Conta (TPU 95A)"), ((20, 190, 215), "Drenaj"),
                 ((40, 120, 235), "Hava ağzı"), ((150, 154, 160), "Şasi")]))
    bpy.data.objects.remove(cam)


def r27():
    cam_ad = "cam_hava_akisi"
    saydam = srgb(70, 74, 84, 0.10)
    boya([('alt_panel_', srgb(96, 116, 142, 0.55)), ('alt_conta', None), ('alt_drenaj', None), ('alt_vida', None),
          ('fan_govdesi', srgb(40, 120, 235, 0.55)), ('kopru_kanali', srgb(40, 120, 235, 0.45)), ('on_perde', srgb(110, 150, 215, 0.55)),
          ('filtre_kaseti', srgb(150, 160, 90)), ('fan_emis', srgb(225, 190, 130)), ('giris_labirenti', srgb(40, 120, 235, 0.6)),
          ('cikis_panjuru', srgb(40, 120, 235)), ('sensor_', srgb(250, 210, 40)), ('fan_ara', srgb(250, 210, 40)),
          ('9_Havalandirma', srgb(236, 128, 28)),
          ('4_Govde', saydam), ('wheel_', srgb(40, 40, 44, 0.35)), ('deck_plate', srgb(120, 150, 120, 0.55)),
          ('chassis_plate', srgb(150, 154, 160, 0.8)), ('1_Sasi', srgb(120, 124, 130, 0.30)), ('2_Elektronik', srgb(70, 110, 80, 0.55)),
          ('3_Isiklar', None), ('5_Kablolar', None), ('6_Eklentiler', srgb(90, 92, 96, 0.15)), ('7_Iskelet', srgb(60, 62, 68, 0.30)),
          ('rig', None)], saydam)
    for ob in bpy.data.objects:                                  # cam, far gibi govde disi saydamlar da gizli
        if ob.type == 'MESH' and ob.name.startswith(('win_', 'cam_glass', 'canopy')):
            ob.hide_render = True
    cam = kamera(cam_ad, (62, -30, 46), (0, 0.5, 5.0), 64, yukari='Y')
    cam.rotation_euler = (Vector((0, 0.5, 5.0)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.update()
    eklenen = []
    SOGUK, ILIK, SICAK = srgb(30, 110, 240), srgb(245, 150, 30), srgb(225, 50, 40)
    Yk = lambda s: s - HL
    u = HV.get('unite', {})
    kn = HV.get('kanal', {})
    pd = HV.get('perde', {})
    fm = (HV.get('fan', {}).get('merkez', {}) or {}).get('emis', [0, -16.2, 8.5])
    yf = Yk(u.get('s', [11.4, 13.3])[0])
    yp = Yk(pd.get('s', 15.4))
    zf = fm[2]
    dl = AT.get('delikler', {})
    # 1) giris: burun paneli agizlari -> labirent -> kulenin iki yanindan emis unitesine
    for a in dl.get('giris', []):
        xm, ym = (a[0] + a[1]) / 2, (a[2] + a[3]) / 2
        sg = 1 if xm > 0 else -1
        eklenen += ok("ok_giris", [(xm, ym, -1.6), (xm, ym, 2.0), (xm - sg * 1.4, ym, 3.4), (sg * 3.2, ym + 1.5, 4.6),
                                   (sg * 3.0, yf - 2.2, 7.2), (sg * 1.3, yf - 0.6, zf)], SOGUK)
    # 2) on aks bolmesinden (salincak acikliklari) yukari
    for sg in (1, -1):
        eklenen += ok("ok_aks", [(sg * 6.5, yf + 0.9, -1.6), (sg * 6.2, yf + 0.3, 3.2), (sg * 4.6, yf - 0.9, 6.6), (sg * 1.6, yf - 0.5, zf + 1.2)],
                      SOGUK, r=0.12)
    # 3) filtre -> fan -> kanal -> perde
    eklenen += ok("ok_kanal", [(0, yf - 0.2, zf), (0, fm[1], zf), (0, yp - 0.3, (kn.get('z', [6.4, 11])[0] + kn.get('z', [6.4, 11])[1]) / 2 + .2),
                               (0, yp + 2.2, 9.0)], SOGUK, r=0.22)
    # 4) kat ustu: uc kol (Pi uzerinden, iki yandan), isinarak arkaya
    for x, renk in ((0, ILIK), (5.2, ILIK), (-5.2, ILIK)):
        eklenen += ok("ok_kat", [(x * 0.4, yp + 3.0, 8.9), (x, -6.0, 9.0), (x, 4.0, 9.1), (x, 11.0, 9.0)], renk)
    # 5) kat altina: ESC, pil, motor
    eklenen += ok("ok_alt", [(0, yp + 0.4, 6.7), (0.8, -9.0, 4.6), (0.8, 2.0, 4.2), (1.8, 9.5, 4.2)], ILIK, r=0.13)
    # 6) cikis: kat arkasindan asagi, kuyruk panjuru ve arka salincak acikliklari
    for a in (dl.get('cikis', [])[1:2] + dl.get('cikis', [])[5:6]):
        xm, ym = (a[0] + a[1]) / 2, (a[2] + a[3]) / 2
        eklenen += ok("ok_cikis", [(xm * 0.7, 12.0, 8.8), (xm, ym - 3.2, 6.5), (xm, ym - 0.3, 3.0), (xm, ym + 0.9, -1.8)], SICAK)
    ab = AT.get('acik_bolge', {})
    if ab:
        ym = sum(ab['arka_salincak_y']) / 2
        for sg in (1, -1):
            eklenen += ok("ok_cikis_aks", [(sg * 4.0, 11.5, 5.0), (sg * 6.2, ym - 1.0, 4.0), (sg * 6.6, ym, -1.8)], SICAK, r=0.13)
    # isi kaynaklari: kure, yaricap ~ sqrt(W)
    E = []
    yazi = {'pi5': (.44, .13), 'led_seritleri': (.60, .13), 'ZONE_F': (.05, .46), 'guc_karti_5V': (.27, .13), 'ZONE_M': (.74, .20),
            'ZONE_R': (.84, .30), 'sarj_modulu': (.86, .42), 'motor': (.80, .88), 'esc': (.62, .90), 'lipo': (.44, .90)}
    adlar = {'pi5': "Pi 5", 'led_seritleri': "LED şeritleri (kabukta)", 'ZONE_F': "ZONE_F", 'ZONE_M': "ZONE_M", 'ZONE_R': "ZONE_R",
             'guc_karti_5V': "5 V güç kartı", 'sarj_modulu': "Şarj modülü", 'motor': "Motor", 'esc': "ESC", 'lipo': "Pil (3S)"}
    for k in AI.get('isi_kaynaklari', []):
        p = (k['p'][0], k['p'][1] - HL, k['p'][2])
        w = k['W_tipik']
        t = min(1.0, w / 15.0)
        renk = srgb(250, int(200 - 150 * t), int(60 - 20 * t), 0.9)
        if k['ad'] != 'led_seritleri':
            eklenen.append(kure("isi_" + k['ad'], p, 0.45 + 0.28 * math.sqrt(w), renk))
        E.append(dict(metin="%s\n%.1f W tipik, %.0f W tepe" % (adlar.get(k['ad'], k['ad']), w, k['W_tepe']),
                      px=px(cam, p), yazi=yazi.get(k['ad'], (.5, .5)), renk=(235, 90, 40)))
    E.append(dict(metin="Giriş ağzı + labirent\nalttan, %.0f cm²; su sensörü" % HV.get('giris', {}).get('agiz_cm2', 0),
                  px=px(cam, ((dl.get('giris') or [[6, 7, -23, -22]])[0][0] + 0.6, (dl.get('giris') or [[6, 7, -23, -22]])[0][2] + 0.4, 2.0)),
                  yazi=(.05, .62), renk=(30, 110, 240)))
    E.append(dict(metin="Filtre kaseti + fan 50 × 15 mm\nfiltre %.0f cm², yukarı çekilir" % HV.get('filtre', {}).get('alan_cm2', 0),
                  px=px(cam, (fm[0] + 1.5, fm[1], fm[2] + 2.0)), yazi=(.05, .22), renk=(30, 110, 240)))
    E.append(dict(metin="Köprü kanalı + ön perde\nfiltreli hava kata buradan girer", px=px(cam, (2.0, yp - 0.6, 10.6)), yazi=(.20, .30), renk=(30, 110, 240)))
    E.append(dict(metin="Çıkış: kuyruk panjuru + arka aks bölmesi\n%.0f + %.0f cm²" % (HV.get('cikis', {}).get('panjur_cm2', 0),
                                                                                   HV.get('cikis', {}).get('arka_salincak_acikligi_cm2', 0)),
                  px=px(cam, (7.6, 21.0, 1.4)), yazi=(.70, .66), renk=(225, 50, 40)))
    hs = HV.get('hesap', {})
    f = hs.get('fan', {})
    n = f.get('nokta', {})
    alt = "Gövde yarı saydam. %s: seyirde %.1f m³/h, ΔT %.1f °C; park gösteride %.1f °C; sert sürüşte %.1f °C." % (
        f.get('ad', 'fan'), n.get('seyir', {}).get('q', 0), n.get('seyir', {}).get('dt', 0), n.get('park_gosteri', {}).get('dt', 0),
        n.get('sert_surus', {}).get('dt', 0)) if n else "Gövde yarı saydam."
    render("27_hava_akisi", dict(
        baslik="Hava akışı: önden arkaya, elektronik katı pozitif basınçta",
        alt_baslik=tr(alt),
        etiketler=E,
        anahtar=[((30, 110, 240), "Soğuk hava (filtreli)"), ((245, 150, 30), "Isınan hava"), ((225, 50, 40), "Sıcak çıkış"),
                 ((250, 120, 45), "Isı kaynağı (küre ~ W)")]))
    for ob in eklenen:
        bpy.data.objects.remove(ob)
    bpy.data.objects.remove(cam)


hazirla()
r26()
r27()
try:
    subprocess.run(["python3", os.path.abspath(__file__), "--etiket", KLASOR], check=True)
except Exception as e:                                           # Pillow yoksa etiketsiz kalir
    print("ETIKET yazilamadi:", e)
