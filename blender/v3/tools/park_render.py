# -*- coding: utf-8 -*-
"""
park_render.py - park sensoru onizlemeleri (sahne.py'ye dokunmaz).

    Blender -b out/montaj.blend -P tools/park_render.py -- [cikti_klasoru]

    33_park_sensorleri.jpg   ustten: 12 sensorun +-35 derece yatay gorus dilimi (150 cm), renk = atesleme dilimi
    34_park_on_yakin.jpg     on tampon yakin plan
    35_park_arka_yakin.jpg   arka tampon yakin plan

montaj.blend park modulu ile kurulmus olmali (build.py ORDER'da 'park'). Dosya acilir, KAYDEDILMEZ. Sensor konumlari
out/anchors.json -> park.sensorler (BAT_OUT gecerli). Etiketler render sonrasi sistem python3 + Pillow ile yazilir
(Blender'in ic yazi tipi Turkce harf tasimaz); Pillow yoksa gorseller etiketsiz kalir.
"""
import json
import math
import os
import subprocess
import sys

V3 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADLAR = ("33_park_sensorleri", "34_park_on_yakin", "35_park_arka_yakin")
DILIM_RENK = [(0.10, 0.75, 1.00), (1.00, 0.62, 0.10), (0.45, 1.00, 0.35)]      # atesleme dilimi 0 / 1 / 2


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

    for ad in ADLAR:
        jp, ip = os.path.join(klasor, ad + ".json"), os.path.join(klasor, ad + ".jpg")
        if not (os.path.exists(jp) and os.path.exists(ip)):
            continue
        J = json.load(open(jp, encoding="utf-8"))
        im = Image.open(ip).convert("RGB")
        d = ImageDraw.Draw(im)
        W, H = im.size
        f, fb, fs = font(int(H * 0.021)), font(int(H * 0.030), True), font(int(H * 0.017))
        for e in J.get("etiket", []):
            x, y = e["x"] * W, (1 - e["y"]) * H
            dx, dy = e.get("dx", 0) * W, e.get("dy", 0) * H
            if dx or dy:
                d.line([(x, y), (x + dx, y + dy)], fill=(200, 210, 225), width=max(1, H // 500))
            t = e["t"]
            tb = d.textbbox((0, 0), t, font=f)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            cx, cy = x + dx, y + dy
            ox = cx - tw / 2 + (tw / 2 + 6) * (1 if dx > 0 else -1 if dx < 0 else 0)
            oy = cy - th / 2 + (th / 2 + 6) * (1 if dy > 0 else -1 if dy < 0 else 0) - tb[1]
            d.rectangle([ox - 4, oy + tb[1] - 3, ox + tw + 4, oy + tb[1] + th + 3], fill=(8, 12, 20))
            d.text((ox, oy), t, font=f, fill=tuple(e.get("c", (235, 240, 248))))
        nalt = len(J.get("alt", []))
        d.rectangle([0, 0, W, int(H * (0.075 + 0.026 * nalt))], fill=(8, 12, 20))
        d.text((int(W * 0.025), int(H * 0.025)), J.get("baslik", ""), font=fb, fill=(240, 244, 250))
        y = int(H * 0.025) + int(H * 0.045)
        for s in J.get("alt", []):
            d.text((int(W * 0.025), y), s["t"], font=fs, fill=tuple(s.get("c", (170, 182, 200))))
            y += int(H * 0.026)
        im.save(ip, quality=90)
        os.remove(jp)


if "--etiket" in sys.argv:
    etiketle(sys.argv[sys.argv.index("--etiket") + 1])
    sys.exit(0)

# ============================================================================ Blender
import bpy                                        # noqa: E402
import bmesh                                      # noqa: E402
from mathutils import Vector                      # noqa: E402
from bpy_extras.object_utils import world_to_camera_view   # noqa: E402

sys.path.insert(0, os.path.join(V3, "src"))
import ortak as o                                 # noqa: E402
import rig                                        # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CIKTI = argv[0] if argv else o.PREVIEW_DIR
sc = bpy.context.scene
PARK = o.anchors_load().get('park', {})
SV = PARK.get('sensorler', {})
PLAN = PARK.get('atesleme', {})


def hazirla():
    ctl = bpy.data.objects["BAT_Kontrol"]
    ctl.location = (0, rig.ROOT_Y, 0)             # arac modul koordinatinda dursun (anchors ile ayni)
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 92
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'
    try:
        sc.eevee.taa_render_samples = 64
        sc.eevee.use_raytracing = True
    except Exception:
        pass
    w = bpy.data.worlds.new("park_dunya")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.013, 0.020, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    sc.world = w
    for ob in list(sc.objects):
        if ob.type in ('LIGHT', 'CAMERA'):
            bpy.data.objects.remove(ob)
    arac = set(bpy.data.collections["zifyr"].all_objects)
    for ob in sc.objects:                           # rig bosluklari, isaret noktalari, sahne zemini / sis gorunmesin
        if ob.type == 'EMPTY' or ob not in arac:
            ob.hide_render = True
    for ad in ('park_ring', 'park_disc'):           # yakin planda halka / zar ayrimi okunsun
        m = bpy.data.materials.get('mat_' + ad) or bpy.data.materials.get(ad)
        print("PARK RENDER malzeme", ad, bool(m))
    bpy.context.view_layer.update()


def isik(ad, konum, hedef, boy, guc, renk=(0.80, 0.87, 1.0)):
    L = bpy.data.lights.new(ad, 'AREA')
    L.size, L.energy, L.color = boy, guc, renk
    ob = bpy.data.objects.new(ad, L)
    ob.location = konum
    ob.rotation_euler = (Vector(hedef) - Vector(konum)).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(ob)
    return ob


def kamera(ad, konum, hedef, lens=None, olcek=None, yukari='Y'):
    cd = bpy.data.cameras.new(ad)
    if olcek:
        cd.type, cd.ortho_scale = 'ORTHO', olcek
    else:
        cd.lens = lens
    cd.clip_start, cd.clip_end = 1.0, 2000.0
    ob = bpy.data.objects.new(ad, cd)
    ob.location = konum
    ob.rotation_euler = (Vector(hedef) - Vector(konum)).to_track_quat('-Z', yukari).to_euler()
    sc.collection.objects.link(ob)
    sc.camera = ob
    bpy.context.view_layer.update()
    return ob


def px(cam, p):
    v = world_to_camera_view(sc, cam, Vector(p))
    return float(v.x), float(v.y)


def saydam(ad, renk, alfa, guc):
    m = bpy.data.materials.new(ad)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs[0].default_value = (*renk, 1)
    em.inputs[1].default_value = guc
    mix.inputs[0].default_value = alfa
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    for k, v in (("blend_method", 'BLEND'), ("surface_render_method", 'BLENDED'), ("use_backface_culling", False)):
        try:
            setattr(m, k, v)
        except Exception:
            pass
    return m


def dilim(ad, sv, r0, r1, yari, mat, z=None, n_seg=14):
    """Sensorun yatay gorus dilimi (halka parcasi): yatay duzlemde, eksen = normalin yatay izdusumu."""
    p, n = Vector(sv['p']), Vector(sv['n'])
    nh = Vector((n.x, n.y, 0)).normalized()
    a0 = math.atan2(nh.y, nh.x)
    bm = bmesh.new()
    ic, dis = [], []
    for i in range(n_seg + 1):
        a = a0 + math.radians(-yari + 2 * yari * i / n_seg)
        d = Vector((math.cos(a), math.sin(a), 0))
        zz = p.z if z is None else z
        ic.append(bm.verts.new(Vector((p.x, p.y, zz)) + d * r0))
        dis.append(bm.verts.new(Vector((p.x, p.y, zz)) + d * r1))
    for i in range(n_seg):
        bm.faces.new((ic[i], dis[i], dis[i + 1], ic[i + 1]))
    me = bpy.data.meshes.new(ad)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(ad, me)
    sc.collection.objects.link(ob)
    return ob


def cizgi(ad, pts, mat, kalin=0.25):
    cu = bpy.data.curves.new(ad, 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for q, p in zip(sp.points, pts):
        q.co = (*p, 1)
    cu.bevel_depth = kalin
    cu.materials.append(mat)
    ob = bpy.data.objects.new(ad, cu)
    sc.collection.objects.link(ob)
    return ob


def render(ad, J):
    sc.render.filepath = os.path.join(CIKTI, ad + ".jpg")
    bpy.ops.render.render(write_still=True)
    with open(os.path.join(CIKTI, ad + ".json"), "w", encoding="utf-8") as f:
        json.dump(J, f, ensure_ascii=False)


def r33():
    """Ustten: gorus dilimleri. Renk = atesleme dilimi (ayni renk ayni anda atesler)."""
    sc.render.resolution_x, sc.render.resolution_y = 1500, 1800
    ek = []
    mats = [saydam("park_dilim_%d" % i, c, 0.16, 1.0) for i, c in enumerate(DILIM_RENK)]
    matk = [saydam("park_kenar_%d" % i, c, 0.85, 1.6) for i, c in enumerate(DILIM_RENK)]
    gri = saydam("park_halka", (0.55, 0.62, 0.72), 0.55, 0.6)
    for k, (ad, sv) in enumerate(sorted(SV.items())):
        g = sv['dilim']
        zz = 16.5 + 0.02 * k                                    # aracin ustunde, ust uste binenler titresmesin
        ek.append(dilim("koni_" + ad, sv, 2.0, 150.0, 35.0, mats[g], z=zz))
        ek.append(dilim("koni_yakin_" + ad, sv, 2.0, 50.0, 35.0, mats[g], z=zz + 0.3))
        p, n = Vector(sv['p']), Vector(sv['n'])
        nh = Vector((n.x, n.y, 0)).normalized()
        a0 = math.atan2(nh.y, nh.x)
        for sg in (-1, 1):
            a = a0 + sg * math.radians(35)
            d = Vector((math.cos(a), math.sin(a), 0))
            ek.append(cizgi("kenar_%s_%d" % (ad, sg), [Vector((p.x, p.y, 17.2)) + d * 2, Vector((p.x, p.y, 17.2)) + d * 150], matk[g], .22))
        ek.append(cizgi("eksen_" + ad, [Vector((p.x, p.y, 17.3)), Vector((p.x, p.y, 17.3)) + nh * 150], matk[g], .10))
    for r in (50, 100, 150):                                   # menzil halkalari (arac merkezinden)
        ek.append(cizgi("halka_%d" % r, [(r * math.cos(t / 90 * math.pi) * 1.0, r * math.sin(t / 90 * math.pi), 0.2) for t in range(181)], gri, .18))
    isik("ust", (0, 0, 220), (0, 0, 0), 160, 3.0e5)
    isik("yan", (140, -120, 120), (0, 0, 5), 120, 1.5e5)
    cam = kamera("cam33", (0, -30, 600), (0, -30, 0), olcek=445.0)
    cam.rotation_euler = (0, 0, math.pi)          # burun yukari, aracin solu gorselin solunda
    cam.data.sensor_fit = 'VERTICAL'
    bpy.context.view_layer.update()
    et = []
    for ad, sv in SV.items():
        p, n = Vector(sv['p']), Vector(sv['n'])
        nh = Vector((n.x, n.y, 0)).normalized()
        x, y = px(cam, p + nh * (62 + 16 * sv['kanal']) + Vector((0, 0, 17)))      # ayni yone bakanlar ust uste binmesin
        et.append(dict(x=x, y=y, t=ad, c=[int(255 * c) for c in DILIM_RENK[sv['dilim']]]))
    for r in (50, 100, 150):
        x, y = px(cam, (r * 0.999, r * 0.04, 0))
        et.append(dict(x=x, y=y, t="%d cm" % r, c=(150, 162, 180)))
    alt = [dict(t="Dilimler: ±35° yatay, 2–150 cm (iç koyu bölüm 50 cm). Renk = ateşleme dilimi: aynı renk aynı anda ateşler."),
           dict(t="Dilim 0: F1 F4 R1 R4   ·   Dilim 1: F3 R2 SFL SRR   ·   Dilim 2: F2 R3 SFR SRL"),
           dict(t="Çevrim %.1f ms = %.1f Hz. Halkalar araç merkezinden 50 / 100 / 150 cm." % (PLAN.get('cevrim_ms', 0), PLAN.get('hz', 0)))]
    render(ADLAR[0], dict(baslik="Park sensörleri: 12 sensörün yatay görüş dilimleri", alt=alt, etiket=et))
    for ob in ek + [cam]:
        bpy.data.objects.remove(ob)
    for ob in [x for x in sc.objects if x.type == 'LIGHT']:
        bpy.data.objects.remove(ob)


def yakin(ad, baslik, konum, hedef, lens, adlar, isiklar, alt):
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    Ls = [isik(*a) for a in isiklar]
    cam = kamera("cam_" + ad, konum, hedef, lens=lens, yukari='Y')
    et = []
    for s in adlar:
        sv = SV[s]
        x, y = px(cam, Vector(sv['p']))
        et.append(dict(x=x, y=y, t=s, dx=0.0, dy=0.085))
    render(ad, dict(baslik=baslik, alt=alt, etiket=et))
    for ob in Ls + [cam]:
        bpy.data.objects.remove(ob)


def main():
    if not SV:
        print("PARK RENDER: anchors.json icinde park.sensorler yok (once build.py --only park)")
        return
    os.makedirs(CIKTI, exist_ok=True)
    hazirla()
    r33()
    HL = o.HL
    olcu = PARK.get('olcu', {})
    alt = [dict(t="Görünen yüz Ø%.0f mm zar + Ø%.1f mm siyah çerçeve halkası, yüzeyle aynı hizada (halka %.2f mm taşar)." % (
        olcu.get('zar_cap_mm', 14), olcu.get('halka_cap_mm', 17.2), 0.45))]
    yakin(ADLAR[1], "Ön tampon: F1 · F2 · F3 · F4", (9.0, -HL - 40.0, 13.0), (0.0, -HL + 3.0, 4.2), 42,
          ['F1', 'F2', 'F3', 'F4'],
          [("ana", (20, -HL - 60, 40), (0, -HL, 4), 50, 8.0e4), ("dolgu", (-45, -HL - 35, 14), (0, -HL, 3), 60, 3.5e4),
           ("alt", (0, -HL - 60, 4), (0, -HL, 3), 40, 2.0e4), ("ust", (0, -HL - 5, 70), (0, -HL + 5, 5), 80, 6.0e4)], alt)
    yakin(ADLAR[2], "Arka tampon: R4 · R3 · R2 · R1", (-9.0, HL + 40.0, 16.0), (0.0, HL - 2.0, 6.4), 42,
          ['R1', 'R2', 'R3', 'R4'],
          [("ana", (-20, HL + 60, 42), (0, HL, 6), 50, 8.0e4), ("dolgu", (45, HL + 35, 16), (0, HL, 5), 60, 3.5e4),
           ("alt", (0, HL + 60, 5), (0, HL, 5), 40, 2.0e4), ("ust", (0, HL + 5, 70), (0, HL - 5, 6), 80, 6.0e4)], alt)
    try:
        subprocess.run(["python3", os.path.abspath(__file__), "--etiket", CIKTI], check=True, timeout=120)
    except Exception as e:
        print("ETIKET yazilamadi (Pillow?):", e)
    print("PARK RENDER:", ", ".join(a + ".jpg" for a in ADLAR), "->", CIKTI)


main()
