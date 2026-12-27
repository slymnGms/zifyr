# -*- coding: utf-8 -*-
"""
sahne.py - montaj: modul .blend'lerindeki katman koleksiyonlarini Link ile baglar (library override),
gece sahnesini kurar, kontrolleri yapar, GLB'yi yazar, render pozlarini uygular ve onizlemeleri uretir.
"""
import bpy
import bmesh
import math
import os
import time
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import ortak as o
import rig

KS = 1.37        # v2 sahnesine gore olcek (kamera ve isik konumlari)


def build_stage(car_coll):
    sc = bpy.context.scene
    # zemin: koyu, islak
    me = bpy.data.meshes.new("ground")
    s = 600.0
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new("ground", me)
    sc.collection.objects.link(g)
    m = bpy.data.materials.new("mat_wet_ground")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.030, 0.032, 0.038, 1)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.05
    nz.inputs["Detail"].default_value = 6.0
    nz.inputs["Roughness"].default_value = 0.6
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.42
    mr.inputs["From Max"].default_value = 0.62
    mr.inputs["To Min"].default_value = 0.16     # zemin yansimasi hafif (mat govde one cikar)
    mr.inputs["To Max"].default_value = 0.34
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(nz.outputs[0], mr.inputs["Value"])
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.012
    br.inputs["Brick Width"].default_value = 60.0
    br.inputs["Row Height"].default_value = 40.0
    br.inputs["Color1"].default_value = (0, 0, 0, 1)
    br.inputs["Color2"].default_value = (0, 0, 0, 1)
    br.inputs["Mortar"].default_value = (1, 1, 1, 1)
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    mxr = nt.nodes.new("ShaderNodeMath")
    mxr.operation = 'MAXIMUM'
    mseam = nt.nodes.new("ShaderNodeMath")
    mseam.operation = 'MULTIPLY'
    mseam.inputs[1].default_value = 0.7
    nt.links.new(br.outputs["Color"], mseam.inputs[0])
    nt.links.new(mr.outputs[0], mxr.inputs[0])
    nt.links.new(mseam.outputs[0], mxr.inputs[1])
    nt.links.new(mxr.outputs[0], b.inputs["Roughness"])
    nz2 = nt.nodes.new("ShaderNodeTexNoise")
    nz2.inputs["Scale"].default_value = 1.6
    nz2.inputs["Detail"].default_value = 4.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.012
    nt.links.new(tc.outputs["Object"], nz2.inputs["Vector"])
    nt.links.new(nz2.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    me.materials.append(m)

    # dunya: gece
    w = bpy.data.worlds.new("night")
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.010, 0.016, 0.034, 1)
    bg.inputs[1].default_value = 1.0
    sc.world = w

    def area(name, loc, target, size, energy, color, size_y=None, car_only=True):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.energy = energy
        ld.color = color
        ld.size = size
        if size_y:
            ld.shape = 'RECTANGLE'
            ld.size_y = size_y
        ob = bpy.data.objects.new(name, ld)
        loc = Vector(loc) * KS
        target = Vector(target) * KS
        ld.energy = energy * KS * KS
        ld.size = size * KS
        if size_y:
            ld.size_y = size_y * KS
        ob.location = loc
        d = Vector(target) - Vector(loc)
        ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(ob)
        if car_only:
            # studyo isiklari yalniz araci aydinlatir; islak zeminde dev softbox yansimasi olmasin
            try:
                ob.light_linking.receiver_collection = car_coll
            except Exception as e:
                print("light linking yok:", e)
        return ob

    # zemini aydinlatan tek kaynak: yukaridan sokak lambasi gibi spot
    sd = bpy.data.lights.new("street_spot", 'SPOT')
    sd.energy = 9.0e5 * KS * KS
    sd.specular_factor = 0.0   # yalniz difuz: zeminde lamba yansimasi lekesi olmasin
    sd.color = (0.60, 0.72, 1.0)
    sd.spot_size = math.radians(70)
    sd.spot_blend = 0.9
    sd.shadow_soft_size = 6.0
    so = bpy.data.objects.new("street_spot", sd)
    so.location = (10 * KS, -8 * KS, 130 * KS)
    so.rotation_euler = (Vector((0, 0, 0)) - Vector(so.location)).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(so)

    # soguk ana isik (ust-on-sol), soguk dolgu (sag), sicak/cool arka kontur
    # mat siyah govde (taban ~%0.4 yansitma): fasetleri kenar isiklari okutur. Genis yumusak tepe + arkadan/yandan soguk rim.
    area("key_soft", (30, -38, 55), (0, -2, 4), 60, 1.5e4, (0.72, 0.82, 1.0), 40)
    area("fill_cool", (-55, -10, 22), (0, 0, 4), 50, 0.5e4, (0.50, 0.62, 1.0), 30)
    area("rim_back", (-20, 60, 34), (0, 5, 5), 70, 1.3e5, (0.70, 0.82, 1.0), 20)
    area("rim_back_L", (48, 52, 20), (0, 4, 6), 60, 1.1e5, (0.62, 0.78, 1.0), 12)
    area("rim_front_R", (-52, -44, 18), (0, -4, 6), 60, 0.6e5, (0.62, 0.78, 1.0), 12)
    area("side_L", (75, -6, 16), (0, 0, 4), 60, 0.9e4, (0.62, 0.72, 1.0), 16)
    area("side_R", (-75, 6, 16), (0, 0, 4), 60, 0.6e4, (0.62, 0.72, 1.0), 16)
    area("front_low", (0, -80, 9), (0, 0, 4), 50, 0.7e4, (0.62, 0.72, 1.0), 12)
    area("top_soft", (0, 2, 75), (0, 0, 0), 120, 2.6e4, (0.74, 0.82, 1.0), 90)


def setup_render():
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x = 1600
    sc.render.resolution_y = 1000
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.film_transparent = False
    ee = sc.eevee
    ee.taa_render_samples = 48
    for attr, val in (("use_raytracing", True), ("use_shadows", True), ("use_fast_gi", False)):
        try:
            setattr(ee, attr, val)
        except Exception:
            pass
    try:
        ee.ray_tracing_options.resolution_scale = '1'
        ee.ray_tracing_options.trace_max_roughness = 0.5
    except Exception:
        pass
    for vt in ('AgX', 'Filmic', 'Standard'):
        try:
            sc.view_settings.view_transform = vt
            break
        except Exception:
            continue
    for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
        try:
            sc.view_settings.look = look
            break
        except Exception:
            continue
    # bloom: kompozitor Glare
    try:
        ng = bpy.data.node_groups.new("bloom_comp", "CompositorNodeTree")
        ng.interface.new_socket(name="Image", in_out='OUTPUT', socket_type='NodeSocketColor')
        rl = ng.nodes.new("CompositorNodeRLayers")
        gl = ng.nodes.new("CompositorNodeGlare")
        out = ng.nodes.new("NodeGroupOutput")
        gl.inputs["Type"].default_value = 'Bloom'
        gl.inputs["Threshold"].default_value = 1.2
        gl.inputs["Strength"].default_value = 0.55
        gl.inputs["Size"].default_value = 0.45
        ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
        ng.links.new(gl.outputs["Image"], out.inputs[0])
        sc.compositing_node_group = ng
        sc.render.use_compositing = True
    except Exception as e:
        print("bloom kompozitor kurulamadi:", e)


def add_camera(name, loc, target, lens=None, ortho=None):
    cd = bpy.data.cameras.new(name)
    loc = Vector(loc) * KS
    target = Vector(target) * KS
    if ortho:
        cd.type = 'ORTHO'
        cd.ortho_scale = ortho * KS
    else:
        cd.lens = lens
    cd.clip_start = 1.0
    cd.clip_end = 4000.0
    ob = bpy.data.objects.new(name, cd)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    up = 'Y'
    ob.rotation_euler = d.to_track_quat('-Z', up).to_euler()
    bpy.context.scene.collection.objects.link(ob)
    return ob



# ----------------------------------------------------------------------------
# Montaj
# ----------------------------------------------------------------------------
VIEWS = ['on34', 'arka34', 'yan', 'katman', 'govde_patlatma', 'ic_ust', 'ic_yan', 'teker_on', 'teker_arka', 'elektronik',
         'kablo', 'sokum', 'fis', 'ek_kapali', 'ek_acik', 'ek_mekanik', 'yuzgec_hiz', 'yuzgec_derz',
         'iskelet', 'servis_v', 'burun_kaputu', 'arka_servis', 'govde_parcalari', 'bolge', 'derz_on', 'derz_arka', 'arka_ust']
FILES = {'on34': "01_on_34", 'arka34': "02_arka_34", 'yan': "03_yan_profil", 'katman': "04_katman_patlatma",
         'govde_patlatma': "05_govde_montaj_patlatma", 'ic_ust': "06_ic_yerlesim_ust", 'ic_yan': "07_ic_yerlesim_yan_kesit",
         'teker_on': "08_teker_boslugu_on", 'teker_arka': "09_teker_boslugu_arka", 'elektronik': "10_elektronik_kati", 'kablo': "11_kablo_demeti", 'sokum': "12_sokum", 'fis': "13_fis_yakin", 'ek_kapali': "14_eklentiler_kapali", 'ek_acik': "15_eklentiler_acik", 'ek_mekanik': "16_eklenti_mekanik", 'yuzgec_hiz': "18_yuzgec_hiz", 'yuzgec_derz': "19_yuzgec_derz",
         'iskelet': "20_iskelet", 'servis_v': "21_servis_v", 'burun_kaputu': "22_burun_kaputu", 'arka_servis': "23_arka_servis_sarj",
         'govde_parcalari': "24_govde_parcalari", 'bolge': "25_bolge_mimarisi", 'derz_on': "28_derz_on_yakin", 'derz_arka': "29_derz_arka_yakin", 'arka_ust': "31_arka_ust_yakin"}
BODY_EXPLODE = {
    'body_bumper_F': (0, -13, -3), 'body_bumper_FL': (7, -11, -3), 'body_bumper_FR': (-7, -11, -3),
    'body_hood_nose': (0, -7, 8), 'body_nose_L': (10, -6, 2), 'body_nose_R': (-10, -6, 2),
    'body_tail_C': (0, 9, 8), 'body_tail_L': (8, 10, 4), 'body_tail_R': (-8, 10, 4),
    'body_charge_flap': (0, 10, 13), 'body_service_R': (0, 15, 1), 'body_bumper_R': (0, 13, -4),
    'body_bumper_RL': (8, 12, -3), 'body_bumper_RR': (-8, 12, -3),
    'body_hood': (0, -1.5, 11), 'body_deck': (0, 3, 11.5),
    'body_airbrake': (0, 6, 14),
    'body_side_L': (11, 0, 0), 'body_side_R': (-11, 0, 0), 'body_haunch_L': (11, 5, 1.5), 'body_haunch_R': (-11, 5, 1.5),
    'fin_L': (13, 9, 11), 'fin_R': (-13, 9, 11), 'led_fin_L': (13, 9, 11), 'led_fin_R': (-13, 9, 11),
    'finbase_L': (11, 5, 1.5), 'finbase_R': (-11, 5, 1.5), 'fincore_L': (11, 5, 1.5), 'fincore_R': (-11, 5, 1.5), 'finaxle_L': (11, 5, 1.5), 'finaxle_R': (-11, 5, 1.5),
    'finpin_L': (13, 9, 11), 'finpin_R': (-13, 9, 11),
    'liner_FL': (6, -8, -7), 'liner_FR': (-6, -8, -7),
    'liner_RL': (11, 5, -7), 'liner_RR': (-11, 5, -7),
    'hinge_tongue_hood': (0, -1.5, 11), 'hinge_tongue_deck': (0, 3, 11.5), 'hinge_tongue_nose': (0, -7, 8),
    'cam_glass_front': (0, -13, -3), 'cam_glass_rear': (0, 15, 1), 'cam_mandal_on_L': (0, -13, -3), 'cam_mandal_on_R': (0, -13, -3), 'cam_mandal_arka_L': (0, 15, 1), 'cam_mandal_arka_R': (0, 15, 1), 'win_ir_B': (0, 15, 1), 'win_ir_F': (0, -13, -3), 'win_gun': (0, -13, -3)}
NOSE_C = ('body_hood_nose', 'body_bumper_F')          # eski 'body_nose_C' yerine (hayalet / gizleme listeleri)
TAIL_C = ('body_tail_C', 'body_service_R', 'body_bumper_R', 'body_charge_flap')
ZONE_OF = dict(F=('E1', 'E5', 'E6', 'NP'), M=(), R=('DL', 'DR', 'E2', 'E3', 'E4', 'E7', 'TC'), B=('B1',))


def link_layers(root):
    """Modul koleksiyonlarini montaja kopyalar (Append). v3'te montaj kendi basina tasinabilir tek dosyadir:
    rig (ebeveynlik + surucu) yerel nesne ister, oyun sahneleri de bu dosyadan 'zifyr' koleksiyonunu baglar."""
    layers = {}
    for name in o.ORDER:
        path = os.path.join(o.OUT_DIR, name + ".blend")
        if not os.path.exists(path):
            print("UYARI: modul dosyasi yok:", path)
            continue
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.collections = [c for c in src.collections if c == o.LAYERS[name]]
        if not dst.collections:
            continue
        coll = dst.collections[0]
        root.children.link(coll)
        layers[name] = coll
    bpy.context.view_layer.update()
    return layers


# kabuktan bilerek gecen eklenti parcalari (mentese, krank yuvasi, agizlar, kanca)
SKIP_SHELL = ('fin_rod_L', 'fin_rod_R', 'airbrake_hinge', 'airbrake_clevis', 'shield_plate', 'shield_rails')


def body_bvh(coll):
    bm = bmesh.new()
    for ob in coll.all_objects:
        if ob.type == 'MESH' and (ob.name.startswith('body_') or ob.name.startswith('liner')):
            me = ob.data.copy()
            me.transform(ob.matrix_world)
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    return bm, BVHTree.FromBMesh(bm)


def interference(layers):
    """Sasi ve elektronik parcalarinin kose noktalari kabugun icinde mi? (kabuk dis yuz malzemesi 0, ic 1)"""
    bm, bvh = body_bvh(layers['govde'])
    out = {}
    for lname in ('sasi', 'elektronik', 'eklentiler'):
        for ob in (layers[lname].all_objects if lname in layers else []):
            if ob.type != 'MESH' or ob.name.startswith('wheel') or ob.name.startswith('body_post') or ob.name in SKIP_SHELL:
                continue
            worst = 0.0
            for v in ob.data.vertices:
                w = ob.matrix_world @ v.co
                loc, nrm, idx, dist = bvh.find_nearest(w)
                if loc is None or dist > 1.0:
                    continue
                side = (w - loc).dot(nrm)
                mi = bm.faces[idx].material_index
                if (mi == 0 and side > 0.02) or (mi == 1 and side < -0.02 and dist < 0.3):
                    worst = max(worst, dist)
            if worst > 0:
                out[ob.name] = round(worst, 2)
    bm.free()
    if out:
        print("GIRISIM (kabuk ile kesisen parca: en derin cm):", out)
    else:
        print("GIRISIM: sasi ve elektronik parcalarinin hepsi kabugun icinde")
    return out


def save_preview(png):
    img = bpy.data.images.load(png)
    w, h = img.size
    img.scale(1400, int(round(1400 * h / w)))
    jpg = os.path.join(o.PREVIEW_DIR, os.path.splitext(os.path.basename(png))[0] + ".jpg")
    img.file_format = 'JPEG'
    img.filepath_raw = jpg
    try:
        img.save(filepath=jpg, quality=85)
    except TypeError:
        bpy.context.scene.render.image_settings.quality = 85
        img.save()
    bpy.data.images.remove(img)
    return jpg


def join_h(paths, out_png):
    """Ayni boyuttaki PNG'leri yan yana tek dosyada birlestirir (arada 4 piksel acik cizgi)."""
    import numpy as np
    arrs = []
    for p in paths:
        im = bpy.data.images.load(p)
        w, h = im.size
        a = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(a)
        arrs.append(a.reshape(h, w, 4))
        bpy.data.images.remove(im)
        os.remove(p)
    h = arrs[0].shape[0]
    bar = np.ones((h, 4, 4), dtype=np.float32) * np.array([.55, .6, .7, 1], dtype=np.float32)
    parts = []
    for i, a in enumerate(arrs):
        if i:
            parts.append(bar)
        parts.append(a)
    full = np.concatenate(parts, axis=1)
    out = bpy.data.images.new("yanyana", full.shape[1], h, alpha=True)
    out.pixels.foreach_set(full.ravel())
    out.filepath_raw = out_png
    out.file_format = 'PNG'
    out.save()
    bpy.data.images.remove(out)


def compare(sc, cams_scale=1.0):
    """00_v2_v3_karsilastirma: v2 (1:10) ve v3 (1:8) ayni olcekte yan yana. v2 modulleri salt okunur Link ile gelir."""
    v2 = o.V2_OUT
    holder = bpy.data.collections.new("v2_karsilastirma")
    sc.collection.children.link(holder)
    n = 0
    for name in ('sasi', 'elektronik', 'isiklar', 'govde', 'kablolar'):
        path = os.path.join(v2, name + ".blend")
        if not os.path.exists(path):
            continue
        try:
            with bpy.data.libraries.load(path, link=True, relative=False) as (src, dst):
                dst.collections = [c for c in src.collections if c == o.LAYERS[name]]
        except Exception as e:
            print("v2 baglanamadi:", name, e)
            continue
        for coll in dst.collections:
            inst = bpy.data.objects.new("v2_" + name, None)
            inst.instance_type = 'COLLECTION'
            inst.instance_collection = coll
            inst.location = (-25.0, 0.0, 0)
            holder.objects.link(inst)
            n += 1
    if not n:
        print("KARSILASTIRMA: v2 ciktilari yok, atlandi")
        return None
    ctl = bpy.data.objects["BAT_Kontrol"]
    ctl.location = (19.0, rig.ROOT_Y, 0)
    ctl["fin"] = 1.0
    ctl.update_tag()
    sc.frame_set(sc.frame_current)
    cam = add_camera("cam_karsilastirma", (4 / KS, -118 / KS, 74 / KS), (-1 / KS, 2 / KS, 3 / KS), lens=46)
    sc.camera = cam
    for ob in sc.objects:
        if ob.type == 'LIGHT' and ob.data.type == 'AREA':
            ob.light_linking.receiver_collection = None
    png = os.path.join(o.OUT_DIR, "00_v2_v3_karsilastirma.png")
    sc.render.filepath = png
    bpy.ops.render.render(write_still=True)
    jpg = save_preview(png)
    print("RENDER karsilastirma  %s (onizleme %.0f KB)" % (png, os.path.getsize(jpg) / 1024.0))
    ctl.location = (0, rig.ROOT_Y, 0)
    ctl["fin"] = 0.0
    return jpg


def assemble(render=True, views=None):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 0.01
    sc.unit_settings.length_unit = 'CENTIMETERS'
    montaj = os.path.join(o.OUT_DIR, "montaj.blend")
    bpy.context.preferences.filepaths.save_version = 0    # .yaz1 / .blend1 yedegi birakma
    montaj_tmp = montaj + ".yaz"                         # gecici dosya; sonunda os.replace (canli izleme icin)
    bpy.ops.wm.save_as_mainfile(filepath=montaj_tmp)      # goreli Link yollari icin once kaydet
    root = bpy.data.collections.new("zifyr")
    sc.collection.children.link(root)
    layers = link_layers(root)
    R = rig.build(layers, root)
    ctl = R.ctl
    bpy.context.view_layer.update()
    build_stage(root)
    setup_render()
    sun = bpy.data.lights.new("tech_sun", 'SUN')
    sun.energy = 2.2
    sun.angle = math.radians(25)
    sun_ob = bpy.data.objects.new("tech_sun", sun)
    sun_ob.rotation_euler = (math.radians(38), math.radians(-18), math.radians(25))
    sc.collection.objects.link(sun_ob)
    sun_ob.hide_render = True
    ghost = bpy.data.materials.new("mat_ghost")
    ghost.use_nodes = True
    b = ghost.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.30, 0.50, 0.80, 1)
    b.inputs["Roughness"].default_value = 0.25
    b.inputs["Alpha"].default_value = 0.13
    ghost.surface_render_method = 'BLENDED'

    cams = {
        'on34': add_camera("cam_on34", (41, -62, 22), (-0.5, -0.5, 3.8), lens=52),
        'arka34': add_camera("cam_arka34", (-41, 64, 23), (0.5, 1.5, 4.0), lens=52),
        'yan': add_camera("cam_yan", (300, 0, 5.6), (0, 0, 5.6), ortho=48),
        'katman': add_camera("cam_katman", (88, -104, 60), (0, 0, 24.5), lens=50),
        'govde_patlatma': add_camera("cam_govde_patlatma", (58, -72, 66), (0.5, 1, 9), lens=47),
        'ic_ust': add_camera("cam_ic_ust", (0, 0, 300), (0, 0, 0), ortho=48),
        'ic_yan': add_camera("cam_ic_yan", (300, 0, 5.6), (0, 0, 5.6), ortho=48),
        'teker_on': add_camera("cam_teker_on", (34, -30, 15), (7.8, -11.5, 5.2), lens=62),
        'teker_arka': add_camera("cam_teker_arka", (36, 22, 15), (7.8, 12.0, 5.2), lens=62),
        'elektronik': add_camera("cam_elektronik", (22, 30, 40), (0, 0.8, 5.0), lens=40),
        'kablo': add_camera("cam_kablo", (-36, -46, 46), (0, 0.5, 5.5), lens=44),
        'sokum': add_camera("cam_sokum", (74, -88, 52), (0, 0, 15), lens=50),
        'fis': add_camera("cam_fis", (15, 28, 21), (0.6, 7.6, 8.8), lens=62),
        'ek_kapali': add_camera("cam_ek_kapali", (-36, 52, 34), (0.5, 2.5, 5.0), lens=50),
        'ek_acik': add_camera("cam_ek_acik", (-36, 52, 34), (0.5, 0.5, 7.5), lens=44),
        'ek_mekanik': add_camera("cam_ek_mekanik", (-30, 44, 30), (0.5, 4.0, 8.0), lens=50),
        'yuzgec_hiz': add_camera("cam_yuzgec_hiz", (300, 15.2, 9.9), (0, 15.2, 9.9), ortho=18.5),
        'yuzgec_derz': add_camera("cam_yuzgec_derz", (27.0, 9.1, 13.5), (9.56, 14.1, 9.25), lens=105),
        'iskelet': add_camera("cam_iskelet", (40, -52, 44), (0, 0.5, 6.5), lens=48),
        'servis_v': add_camera("cam_servis_v", (44, 30, 34), (0, 4.5, 11.0), lens=50),
        'burun_kaputu': add_camera("cam_burun_kaputu", (15, -56, 26), (0, -20.0, 8.6), lens=58),
        'arka_servis': add_camera("cam_arka_servis", (-17, 58, 21), (0, 23.5, 8.0), lens=60),
        'govde_parcalari': add_camera("cam_govde_parcalari", (62, -76, 70), (0.5, 1, 9), lens=45),
        'bolge': add_camera("cam_bolge", (-30, -44, 52), (0, 0.5, 7.0), lens=46),
        'derz_on': add_camera("cam_derz_on", (22, -52, 15), (3.0, -22.5, 7.2), lens=78),
        'derz_arka': add_camera("cam_derz_arka", (-20, 54, 16), (-2.0, 24.5, 8.4), lens=78),
        'arka_ust': add_camera("cam_arka_ust", (-9, 50, 44), (0, 17.5, 9.5), lens=70),     # guverte + hava freni + sarj kapagi + stop bandi, ustten
    }
    cams['ic_ust'].rotation_euler = (0, 0, math.pi / 2)
    sc.camera = cams['on34']
    bpy.context.view_layer.update()

    # ---------------- istatistik + kontroller ----------------
    stats = {}
    total = 0
    for name, coll in layers.items():
        t = 0
        for ob in coll.all_objects:
            if ob.type == 'MESH':
                ob.data.calc_loop_triangles()
                t += len(ob.data.loop_triangles)
        stats[name] = t
        total += t
    print("MONTAJ: %d katman, %d ucgen %s" % (len(layers), total, stats))
    info = {'tris': total}
    if 'govde' in layers and 'sasi' in layers and 'elektronik' in layers:
        info['interference'] = interference(layers)
    for scr in bpy.data.screens:                          # Empty - cocuk iliski cizgileri (noktali) viewport'u kalabaliklastiriyor
        for ar in scr.areas:
            for sp in ar.spaces:
                if sp.type == 'VIEW_3D':
                    sp.overlay.show_relationship_lines = False
    bpy.ops.wm.save_as_mainfile(filepath=montaj_tmp)
    os.replace(montaj_tmp, montaj)
    print("MONTAJ: %s  %.1f KB  (nesne: %d)" % (montaj, os.path.getsize(montaj) / 1024.0, len(bpy.data.objects)))

    # ---------------- GLB ----------------
    for ob in sc.objects:
        ob.select_set(False)
    car = [ob for coll in layers.values() for ob in coll.all_objects]
    for ob in car:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = car[0]
    glb = os.path.join(o.OUT_DIR, "zifyr_v3.glb")
    glb_yaz = os.path.join(o.OUT_DIR, "zifyr_v3.yaz.glb")           # atomik yazim: once gecici ad, sonra os.replace
    kw = dict(filepath=glb_yaz, export_format='GLB', use_selection=True, export_apply=True, export_yup=True,
              export_cameras=False, export_animations=False)
    try:
        bpy.ops.export_scene.gltf(export_hierarchy_full_collections=True, **kw)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    os.replace(glb_yaz, glb)
    info['glb_kb'] = round(os.path.getsize(glb) / 1024.0, 1)
    print("GLB: %s  %.1f KB  ucgen %d" % (glb, info['glb_kb'], total))
    info['assemble_s'] = round(time.time() - t0, 1)
    o.anchors_save('montaj', info)
    if not render:
        return

    # ---------------- render pozlari ----------------
    ctl.location = (0, rig.ROOT_Y, 0)          # renderlarda arac modul koordinatinda durur (kayitli montajda kok orijinde)
    ctl['led_gain'] = 13.0
    ctl.update_tag()
    bpy.context.view_layer.update()
    obs = {name: list(coll.all_objects) for name, coll in layers.items()}
    obs['rig_led'] = [ob for ob in R.coll.objects if ob.name.startswith('LED_chain')]
    led_fin = [ob for ob in R.coll.objects if ob.name.startswith('LED_fin')]      # yuzgece bagli: tasinmaz, yalniz gizlenir
    byname = {ob.name: ob for lst in obs.values() for ob in lst}
    base = {ob: ob.matrix_world.copy() for ob in byname.values()}
    slots0 = {}
    moved = set()
    world = sc.world.node_tree.nodes.get("Background")


    def setp(**kw):
        for k, v in kw.items():
            ctl[k] = float(v)
        ctl.update_tag()
        sc.frame_set(sc.frame_current)
        bpy.context.view_layer.update()

    def reset():
        setp(**{p[0]: p[1] for p in rig.PROPS})
        for ob in list(moved):
            ob.matrix_world = base[ob]
        moved.clear()
        for ob in list(base) + led_fin:
            ob.hide_render = False
        for (ob, i), (lk, m) in slots0.items():
            if lk == 'DATA':
                ob.material_slots[i].material = None      # nesne duzeyindeki hayalet malzemeyi birak
                ob.material_slots[i].link = 'DATA'
            else:
                ob.material_slots[i].material = m
        slots0.clear()
        sun_ob.hide_render = True
        world.inputs[0].default_value = (0.010, 0.016, 0.034, 1)
        world.inputs[1].default_value = 1.0

    def tech(strength=1.0):
        sun_ob.hide_render = False
        sun.energy = 2.2 * strength
        world.inputs[0].default_value = (0.10, 0.12, 0.16, 1)
        world.inputs[1].default_value = 1.6

    def move(ob, d):
        ob.matrix_world = Matrix.Translation(Vector(d)) @ base[ob]
        moved.add(ob)

    def hide(layer=None, names=()):
        for ob in obs.get(layer, []) + (led_fin if layer == 'rig_led' else []):
            ob.hide_render = True
        for nm in names:
            if nm in byname:
                byname[nm].hide_render = True

    def ghostify(names):
        for nm in names:
            ob = byname.get(nm)
            if ob is None:
                continue
            for i, sl in enumerate(ob.material_slots):
                slots0[(ob, i)] = (sl.link, sl.material)
                sl.link = 'OBJECT'
                sl.material = ghost

    zmat = {}
    for zn, rgb in (('F', (1.0, .45, .05)), ('M', (.05, .75, 1.0)), ('R', (1.0, .12, .55)), ('B', (.95, .95, .95))):
        m_ = bpy.data.materials.new("mat_zone_" + zn)
        m_.use_nodes = True
        b_ = m_.node_tree.nodes.get("Principled BSDF")
        b_.inputs['Base Color'].default_value = rgb + (1,)
        b_.inputs['Emission Color'].default_value = rgb + (1,)
        b_.inputs['Emission Strength'].default_value = 1.2
        zmat[zn] = m_

    def tint(names, m_):
        for nm in names:
            ob = byname.get(nm)
            if ob is None:
                continue
            for i, sl in enumerate(ob.material_slots):
                slots0[(ob, i)] = (sl.link, sl.material)
                sl.link = 'OBJECT'
                sl.material = m_

    body_names = [ob.name for ob in obs.get('govde', [])]
    kb_govde = [ob.name for ob in obs.get('kablolar', []) if '_govde' in ob.name]
    kb_kat = [ob.name for ob in obs.get('kablolar', []) if '_kat' in ob.name]

    def pose(key):
        if key in ('on34', 'arka34', 'yan'):
            setp(fin=1)
            hide('kablolar')                                  # ana gorunumlerde kablo gorunmez (izgara acikliklarindan bile)
        elif key == 'katman':
            tech()
            for lname, dz in (('elektronik', 14), ('kablolar', 14), ('eklentiler', 30), ('isiklar', 32), ('rig_led', 32), ('govde', 48)):
                for ob in obs.get(lname, []):
                    move(ob, (0, 0, dz))
        elif key == 'govde_patlatma':
            tech(1.7)
            for lname in ('sasi', 'elektronik', 'kablolar', 'isiklar', 'eklentiler', 'rig_led', 'iskelet', 'alt_taban', 'havalandirma'):
                hide(lname)
            for nm, d in BODY_EXPLODE.items():
                if nm in byname:
                    move(byname[nm], (d[0], d[1], d[2] + 7))
        elif key == 'ic_ust':
            tech(0.8)
            ghostify(body_names)
            hide('isiklar')
            hide('rig_led')
        elif key == 'ic_yan':
            tech(0.8)
            hide(names=[n for n in list(byname) if n.endswith('_L') or n.endswith('FL') or n.endswith('RL')
                        or n in ('hinge_tongue_hood',)])
            hide('isiklar')
            hide('rig_led')
            ghostify([n for n in body_names if n in NOSE_C + TAIL_C + ('body_hood', 'body_deck', 'body_airbrake')])
        elif key == 'teker_on':
            tech(0.7)
            ghostify(list(NOSE_C) + ['body_nose_L', 'body_bumper_FL', 'body_side_L', 'body_hood'])
            hide(names=['liner_FL'])
            hide('isiklar')
            hide('rig_led')
            setp(steer=-1, susp_fl=1)
        elif key == 'teker_arka':
            tech(0.7)
            ghostify(list(TAIL_C) + ['body_haunch_L', 'body_tail_L', 'body_bumper_RL', 'fin_L', 'body_airbrake'])
            hide('isiklar')
            hide('rig_led')
            setp(susp_rl=1)
        elif key == 'elektronik':
            tech()
            hide('govde')
            hide('isiklar')
            hide(names=[n for n in byname if n.startswith(('ir_gun', 'fin_', 'airbrake_', 'shield_', 'side_rail', 'ir_rx', 'tof_', 'sidecam'))])
            hide(names=kb_govde)                              # govdeyle kalkan kablolar bu gorunumde yok
            hide('rig_led')
        elif key == 'kablo':
            # butun demet: sasi + kat + govde gruplari yerinde, govde kabugu gizli
            tech()
            hide('govde')
            hide('isiklar')
            hide('rig_led')
        elif key == 'sokum':
            # sokum sirasi: govde (kendi kablolari ve eklentileriyle) yukari, sonra kat (kendi kablolariyla), sasi yerinde
            tech()
            for lname in ('govde', 'isiklar', 'eklentiler', 'rig_led', 'iskelet', 'alt_taban', 'havalandirma'):
                for ob in obs.get(lname, []):
                    move(ob, (0, 0, 21))
            for nm in kb_govde:
                move(byname[nm], (0, 0, 21))
            for ob in obs.get('elektronik', []):
                move(ob, (0, 0, 8.5))
            for nm in kb_kat:
                move(byname[nm], (0, 0, 8.5))
            ghostify(body_names)
            for ob in led_fin:
                ob.hide_render = True
        elif key == 'fis':
            # yakin plan: govde kartindaki dik fisler, Pi'nin acili USB fisleri
            tech(1.2)
            for lname in ('govde', 'isiklar', 'eklentiler', 'rig_led'):
                hide(lname)
        elif key == 'iskelet':
            # ic iskelet + bolge kartlari + omurga: govde kabugu hayalet
            tech(1.25)
            for lname in ('govde', 'isiklar', 'rig_led', 'alt_taban', 'havalandirma'):
                hide(lname)
            hide(names=[n for n in byname if n.startswith('wheel')])
            for zn in 'FMR':
                tint(['zone_' + zn], zmat[zn])
            tint(['kb_govde_B1'], zmat['B'])
        elif key == 'servis_v':
            tech(1.0)
            setp(hood_mid=1, hood_deck=1)
        elif key == 'burun_kaputu':
            tech(1.0)
            setp(hood_nose=1)
        elif key == 'arka_servis':
            tech(1.0)
            setp(rear_service=1, charge_flap=1)
        elif key == 'govde_parcalari':
            # 21 govde parcasi iskeletin cevresinde patlatilmis: her panel iskelete tek tek takilir
            tech(1.6)
            for lname in ('sasi', 'elektronik', 'kablolar', 'isiklar', 'eklentiler', 'rig_led', 'alt_taban', 'havalandirma'):
                hide(lname)
            for nm, d in BODY_EXPLODE.items():
                if nm in byname:
                    move(byname[nm], (d[0], d[1], d[2] + 2))
        elif key == 'bolge':
            # bolge mimarisi: yalniz kartlar + omurga + bolge kablolari, bolge basina renk
            tech(1.3)
            for lname in ('govde', 'isiklar', 'rig_led', 'sasi', 'alt_taban', 'havalandirma'):
                hide(lname)
            hide(names=[n for n in byname if n in [ob.name for ob in obs.get('elektronik', [])] and n not in ('backbone_board', 'deck_plate', 'power_board', 'carrier_board')])
            hide(names=[n for n in byname if ('_sasi' in n or '_kat' in n) and n.startswith(('kb_', 'fis_', 'klips_', 'spiral_'))
                        and not n.endswith(('_P7', '_C0', '_P7_A', '_P7_B', '_C0_A', '_C0_B'))])
            for zn, kods in ZONE_OF.items():
                tint([n for n in byname if n.startswith('kb_govde_') and n[9:] in kods], zmat[zn])
            tint(['zone_F'], zmat['F'])
            tint(['zone_M'], zmat['M'])
            tint(['zone_R'], zmat['R'])
            ghostify(['deck_plate'])
        elif key in ('derz_on', 'derz_arka', 'arka_ust'):
            setp(fin=1)
            hide('kablolar')
        elif key == 'ek_kapali':
            setp(fin=0)
        elif key == 'yuzgec_hiz':
            tech(0.5)
        elif key == 'yuzgec_derz':
            tech(0.9)                                         # yakin plan: sabit on kisim / donen bicak birlesimi
        elif key == 'ek_acik':
            setp(fin=1, airbrake=1, shield=1, steer=0.5)
        elif key == 'ek_mekanik':
            tech(0.9)
            setp(fin=0.5, airbrake=1, shield=1)
            ghostify([n for n in body_names if n.startswith('body_') and n not in ('body_airbrake',)])
            hide('isiklar')
            hide('rig_led')

    os.makedirs(o.PREVIEW_DIR, exist_ok=True)
    for key in VIEWS:
        if views and key not in views:
            continue
        reset()
        pose(key)
        bpy.context.view_layer.update()
        sc.camera = cams[key]
        png = os.path.join(o.OUT_DIR, FILES[key] + ".png")
        sc.render.filepath = png
        t1 = time.time()
        if key in ('yuzgec_hiz', 'yuzgec_derz'):
            # ayni yan gorunus iki kez: solda park (fin 0), sagda en yuksek hiz (fin 1); yarim genislikte yan yana
            sc.render.resolution_x = 800
            halves = []
            for fv in (0.0, 1.0):
                setp(fin=fv)
                hp = os.path.join(o.OUT_DIR, "_%s_%d.png" % (key, int(fv)))
                sc.render.filepath = hp
                bpy.ops.render.render(write_still=True)
                halves.append(hp)
            sc.render.resolution_x = 1600
            join_h(halves, png)
        else:
            bpy.ops.render.render(write_still=True)
        jpg = save_preview(png)
        print("RENDER %-15s %4.1f s  %s  (onizleme %.0f KB)" % (key, time.time() - t1, png, os.path.getsize(jpg) / 1024.0))
    reset()
    if not views or 'karsilastirma' in views:
        compare(sc)
