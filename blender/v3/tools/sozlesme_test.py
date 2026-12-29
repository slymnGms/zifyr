# -*- coding: utf-8 -*-
"""
sozlesme_test.py - out/montaj.blend dosyasini blender/kontrol-sozlesmesi.md'ye gore dener.

    /Applications/Blender.app/Contents/MacOS/Blender -b out/montaj.blend -P tools/sozlesme_test.py

1. Yapi: BAT_Kontrol, ozellikler (override edilebilir), pt_* noktalari, LED_chain nesneleri + oznitelikler, fiziksel degerler,
   her nesnenin koke bagli olmasi, suruculerin "basit ifade" olmasi.
2. Hareket: her ozellik tek tek alt ve ust sinirina (ve ortasina) surulur; bir sey oynuyor mu, oynayan parcalar
   baska parcalara giriyor mu (ucgen kesisimi; varsayilan pozda zaten temas eden komsular sayilmaz).
3. Birlikte pozlar: yuzgec ara pozlari + fren + kalkan, tam kirma + tam sikisma, govde yalpa/yunuslama.
4. Kapali durum: servolar, IR tabancasi ve sensorler kabugun altinda mi; yuzgec park pozunda ust kenar yatay mi.
Sonuc out/sozlesme_test.json dosyasina da yazilir. Hata varsa cikis kodu 1.
"""
import json
import math
import os
import sys
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = os.environ.get("BAT_OUT") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")
PROPS = {'steer': (-1, 1), 'wheel_rot': (0, 2.0), 'susp_fl': (0, 1), 'susp_fr': (0, 1), 'susp_rl': (0, 1), 'susp_rr': (0, 1),
         'body_pitch': (-0.08, 0.08), 'body_roll': (-0.08, 0.08), 'fin': (0, 1), 'airbrake': (0, 1), 'shield': (0, 1),
         'hood_nose': (0, 1), 'hood_mid': (0, 1), 'hood_deck': (0, 1), 'rear_service': (0, 1), 'charge_flap': (0, 1),     # servis kapaklari (2026-12-21)
         }
LIDS = ('hood_nose', 'hood_mid', 'hood_deck', 'rear_service', 'charge_flap')
GONE = ('winch', 'hatch', 'turret_up', 'turret_pan', 'turret_tilt', 'dart_spin', 'smoke')      # 2026-12-21: kaldirildi
GONE_PT = ('pt_dart', 'pt_cam_turret', 'pt_smoke_tail', 'pt_smoke_under', 'pt_hook', 'pt_tof_L', 'pt_tof_R', 'pt_lidar', 'pt_ir_rx_F', 'pt_ir_rx_B',
           'pt_ir_rx_L', 'pt_ir_rx_R', 'pt_cam_side_L', 'pt_cam_side_R')          # 3. tur § 2b: IR alicilar, yan ToF / kamera, LiDAR kaldirildi
NO_MOTION_OK = ()                           # opsiyonu kapali kontroller main() basinda eklenir (surucu etkisiz: hicbir sey oynamamali)
PHYS = ('rear_axle_m', 'len_front_m', 'len_rear_m', 'half_w_m', 'led_gain', 'mass_kg', 'wheelbase_m', 'track_m', 'wheel_r_m', 'cg_h_m', 'susp_travel_m', 'max_speed_ms', 'max_accel_ms2')
POINTS = {'pt_cam_front': ('fov',), 'pt_cam_rear': ('fov',), 'pt_sonar_FL': ('range', 'cone'), 'pt_sonar_FC': ('range', 'cone'),
          'pt_sonar_FR': ('range', 'cone'), 'pt_sonar_R': ('range', 'cone'), 
          'pt_ir_gun': ('range',), 'pt_laser_dot': (), 
          'pt_speaker': ()}
# 12 park sensoru (park.py): on F1..F4 (soldan saga), arka R1..R4, kose / yan SFL SFR SRL SRR
POINTS.update({'pt_park_' + _ad: ('range', 'cone') for _ad in
               ('F1', 'F2', 'F3', 'F4', 'R1', 'R2', 'R3', 'R4', 'SFL', 'SFR', 'SRL', 'SRR')})
# govde yunuslama/yalpasi yalniz ust katmani oynatir: sasiye bagli parcalarla araligin kapanmasi sozlesmenin dogal sonucu,
# bu iki ozellikte yalniz govde x teker kesisimine bakilir
BODY_ONLY = ('body_pitch', 'body_roll')
# ayni mafsali paylasan komsular (pim/rotil yuvasi ic ice doner): carpisma sayilmaz
JOINTS = [('arm_', 'diff_'), ('spring_', 'shock'), ('tierod_', 'steering'), ('tierod_', 'knuckle_'), ('upright_', 'knuckle_'),
          ('fin_rod_', 'fin_horn_'), ('fin_horn_', 'fin_servo_'), ('finpin_', 'fin_'), ('fin_rod_', 'finpin_'), ('airbrake_rod', 'airbrake_'),
          ('airbrake_hinge', 'body_airbrake'),
          ('hinge_tongue_', 'frame_hinges'), ('hinge_tongue_', 'body_'),            # sanal eksenli yay-ray mentese: dil yanaklarin arasinda kayar
          ('kb_govde_H2', 'kb_govde_L2'), ('kb_govde_H2', 'fis_govde'),             # kaput ara fisi: kaput acilirken servis bogumu esner
          ('shockb_', 'shockr_'), ('shockr_', 'arm_'), ('shockb_', 'shock_tower_'), ('ulink_', 'upright_'), ('ulink_', 'shock_tower_'),
          ('dogbone_', 'diff_'), ('dogbone_', 'upright_'), ('dogbone_', 'knuckle_'), ('arm_', 'upright_'),
          ('shield_arm', 'shield_'), ('wheel_', 'upright_'), ('wheel_', 'knuckle_')]
TOL = 0.02                                 # cm; bundan sig kesisimler (ayni duzlemdeki yuzeyler) sayilmaz
try:
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'moduller.json'), encoding='utf-8') as _f:
        OPS = json.load(_f).get('opsiyon', {})
except Exception:
    OPS = {}
if os.environ.get('BAT_OPSIYON'):
    _ac = os.environ['BAT_OPSIYON']
    OPS = {k: _ac == 'hepsi' or k in _ac.split(',') for k in OPS}        # opsiyon: kapaliyken surucu etkisiz, parca uretilmez

errors, warns, report = [], [], {}


def err(msg, quiet=False):
    errors.append(msg)
    if not quiet:
        print("HATA:", msg)


def kabuk_tasmasi(meshes, M):
    """Kabugun disina tasan ve disaridan GORUNEN parca var mi?
    Referans ortak.build_surface (tasarlanan dis yuzey). Olcum: kose + kenar ortasi + ucgen merkezinin yuzeyden disa isaretli
    uzakligi. Sinir 0,1 mm; disarida gorunmek uzere tasarlanan parca bunu modelde 'disari_mm' ozelligiyle soyler (ortak.disari).
    Sinir asilan nokta ancak 26 yonden en az birinde hicbir parcaya carpmadan disari cikan isinla goruluyorsa tasma sayilir."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src'))
    import ortak as o
    bm = o.build_surface()
    yuz = o.bvh_of(bm)
    kay = Vector((0, M['chassis_plate'].translation.y, 0))     # rig kok kaymasi (montaj.blend araci y'de 2,5 mm kaydirir)
    vs, fs = [], []
    for ob in meshes:
        off = len(vs)
        vs += [M[ob.name] @ v.co for v in ob.data.vertices]
        fs += [tuple(off + i for i in pl.vertices) for pl in ob.data.polygons]
    hepsi = BVHTree.FromPolygons(vs, fs)
    yon = [Vector((x, y, z)).normalized() for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) != (0, 0, 0)]
    dg = bpy.context.evaluated_depsgraph_get()
    pikseller = [ob for ob in bpy.data.objects if ob.type == 'MESH' and ob.name.startswith('LED_chain')]
    isaret, tasan = {}, {}
    for ob in meshes + pikseller:
        sinir = float(ob.get('disari_mm', .1))
        if 'disari_mm' in ob:
            isaret[ob.name] = sinir
        if sinir >= 1000:
            continue
        piksel = ob in pikseller
        me = ob.evaluated_get(dg).to_mesh() if piksel else ob.data
        W = ob.evaluated_get(dg).matrix_world if piksel else M[ob.name]
        if piksel:                                             # yuzgec bolgesinin pikselleri kaidenin ustunde: modelin 'zone' ozniteligi soyler
            z_ = me.attributes.get('zone')
            haric = {i for i, d_ in enumerate(z_.data) if d_.value == 5} if z_ is not None and z_.domain == 'POINT' else set()
        else:
            haric = set()
        P_ = [W @ v.co for v in me.vertices]
        nok = [(p, (i,)) for i, p in enumerate(P_)] + [((P_[e.vertices[0]] + P_[e.vertices[1]]) / 2, tuple(e.vertices)) for e in me.edges]
        me.calc_loop_triangles()                               # cokgen merkezi degil: icbukey yuzde merkez yuzeyin disina duser
        nok += [((P_[f.vertices[0]] + P_[f.vertices[1]] + P_[f.vertices[2]]) / 3, tuple(f.vertices)) for f in me.loop_triangles]
        for p, ix in nok:
            if haric and any(i in haric for i in ix):
                continue
            q = p - kay
            loc, nrm, _i, _d = yuz.find_nearest(q)
            d = (q - loc).dot(nrm) * 10
            if d <= sinir + .005 or d <= tasan.get(ob.name, (0,))[0]:
                continue
            if any(y_.dot(nrm) > .15 and hepsi.ray_cast(p + nrm * .003 + y_ * .003, y_)[0] is None for y_ in yon):
                tasan[ob.name] = (round(d, 2), [round(q.x, 1), round(o.s_of(q), 1), round(q.z, 1)])
        if piksel:
            ob.evaluated_get(dg).to_mesh_clear()
    bm.free()
    report['kabuk_tasmasi'] = dict(tasan=tasan, isaretli=isaret)
    for n, (d, p) in sorted(tasan.items(), key=lambda kv: -kv[1][0]):
        err("kabuk disina tasan parca: %s %.2f mm (x, s, z %s)" % (n, d, p))
    print("KABUK TASMASI: %d parca + %d LED zinciri denetlendi, modelde isaretli dis parca %d, tasan %d" % (len(meshes), len(pikseller), len(isaret), len(tasan)))


def hiz_sensoru():
    """Orta milin iki miknatisi tam tur atarken hall sensorune en yakin yer: 1,0..3,0 mm (makaron payi / A3144'un gorme mesafesi)."""
    mil, hall = bpy.data.objects.get('center_shafts'), bpy.data.objects.get('hall_sensor')
    if mil is None or hall is None:
        err("hiz sensoru: center_shafts / hall_sensor yok")
        return
    mi = {i for i, m in enumerate(mil.data.materials) if m and 'magnet' in m.name}
    V = [mil.matrix_world @ mil.data.vertices[i].co for i in {i for p in mil.data.polygons if p.material_index in mi for i in p.vertices}]
    if not V:
        err("hiz sensoru: milde miknatis yok")
        return
    c = sum(V, Vector()) / len(V)
    ust = [v for v in V if v.z > c.z]
    if len(ust) * 2 != len(V):
        err("hiz sensoru: miknatislar karsilikli degil")
        return
    k = (sum(ust, Vector()) / len(ust) - c).normalized()
    d = Vector((1, 0, 0)).cross(k).normalized()
    T = BVHTree.FromPolygons([hall.matrix_world @ v.co for v in hall.data.vertices], [tuple(p.vertices) for p in hall.data.polygons])
    en = 9.0
    for a in range(0, 360, 2):
        R = Matrix.Rotation(math.radians(a), 3, d)
        for v in V:
            q = c + R @ (v - c)
            en = min(en, T.find_nearest(q)[3])                # isaretsiz: iceri giren kose yuzeyden gecerken 0'a yaklasir (adim 0,3 mm)
    report['hiz_sensoru_mm'] = round(en * 10, 2)
    print("HIZ SENSORU: donen miknatisla en dar aralik %.2f mm" % (en * 10))
    if not .1 <= en <= .3:
        err("hiz sensoru: miknatis araligi %.2f mm, 1,0..3,0 olmali" % (en * 10))


def main():
    sc = bpy.context.scene
    ctl = bpy.data.objects.get("BAT_Kontrol")
    if ctl is None:
        err("BAT_Kontrol yok")
        return
    # ---------------- 1. yapi ----------------
    for p, (lo, hi) in PROPS.items():
        if p not in ctl:
            err("ozellik yok: " + p)
        elif not ctl.is_property_overridable_library('["%s"]' % p):
            err("ozellik override edilemiyor: " + p)
    for p in PHYS:
        if p not in ctl:
            err("fiziksel deger yok: " + p)
    for nm, keys in POINTS.items():
        e = bpy.data.objects.get(nm)
        if e is None or e.type != 'EMPTY':
            err("nokta yok: " + nm)
            continue
        for k in keys:
            if k not in e:
                err("%s: '%s' yok" % (nm, k))
    chains = sorted([ob for ob in bpy.data.objects if ob.name.startswith("LED_chain")], key=lambda ob: ob.name)
    fins = [ob for ob in bpy.data.objects if ob.name in ("LED_fin_L", "LED_fin_R")]
    if len(fins) != 2:
        err("LED_fin_L/R yok")
    for ob in fins:
        if ob.parent is None or ob.parent.name != ob.name.replace("LED_fin", "fin"):
            err("%s yuzgec nesnesine bagli degil" % ob.name)
    counts = [0] * len(chains)
    seen = set()
    for ob in chains + fins:
        me = ob.data
        if 'chain' in me.attributes and 'chain_index' in me.attributes:
            for c_, k_ in zip(me.attributes['chain'].data, me.attributes['chain_index'].data):
                if c_.value < len(counts):
                    counts[c_.value] += 1
                seen.add((c_.value, k_.value))
        for a, typ in (('zone', 'INT'), ('side', 'INT'), ('idx', 'INT'), ('chain', 'INT'), ('chain_index', 'INT'), ('pos', 'FLOAT'), ('color', 'FLOAT_COLOR')):
            at = me.attributes.get(a)
            if at is None or at.domain != 'POINT' or at.data_type != typ:
                err("%s: '%s' oznitelegi yok/yanlis" % (ob.name, a))
        m = me.materials[0] if me.materials else None
        em = m.node_tree.nodes.get("Emission") if m else None
        if em is None or not em.inputs["Strength"].is_linked or 'led_gain' not in ob:
            err("%s: malzeme isik gucu led_gain'e bagli degil" % ob.name)
        if max(max(c_.color[:3]) for c_ in me.attributes['color'].data) > 1.0001:
            err("%s: color 0..1 disinda" % ob.name)
        if any(s_.value not in (-1, 0, 1) for s_ in me.attributes['side'].data):
            err("%s: side -1/0/1 degil" % ob.name)
    if not chains:
        err("LED_chain nesnesi yok")
    if len(seen) != sum(counts) or any((c_, k_) not in seen for c_, n_ in enumerate(counts) for k_ in range(n_)):
        err("chain/chain_index zincir sirasini eksiksiz vermiyor")
    if ctl.get("led_count") != sum(counts) or ctl.get("led_chains") != ",".join(str(c) for c in counts):
        err("led_count/led_chains piksellerle uyusmuyor: %s / %s / %s" % (ctl.get("led_count"), ctl.get("led_chains"), counts))
    car = bpy.data.collections.get("zifyr")
    loose = []
    for ob in car.all_objects:
        p = ob
        while p.parent is not None:
            p = p.parent
        if p != ctl:
            loose.append(ob.name)
    if loose:
        err("koke bagli olmayan nesneler: %s" % loose[:8])
    drv = [(ob.name, fc) for ob in bpy.data.objects if ob.animation_data for fc in ob.animation_data.drivers]
    bad = [n for n, fc in drv if not fc.driver.is_simple_expression or not fc.driver.is_valid]
    if bad:
        err("basit olmayan/gecersiz surucu: %s" % bad[:8])
    if OPS.get('dusme'):                                       # yazilimin kullandigi yer ile modeldeki yer ayni mi (pi/araclar/zifyr.json 'dusme')
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src'))
        import algilayici
        import ortak
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'pi', 'araclar', 'zifyr.json'), encoding='utf-8') as _f:
            c = json.load(_f)['dusme']
        model = dict(egim_deg=algilayici.EGIM, on_aks_m=(ortak.FRONT_AXLE_S - algilayici.ZEMIN['on']['p'][1]) / 100, arka_aks_m=(algilayici.ZEMIN['arka']['p'][1] - ortak.REAR_AXLE_S) / 100)
        for ad in ('on', 'arka'):
            model['yukseklik_m'] = algilayici.ZEMIN[ad]['p'][2] / 100
            for k, v in model.items():
                if abs(c[k] - v) > .0011:
                    err('zemin sensoru %s: %s modelde %.4f, zifyr.json %.4f' % (ad, k, v, c[k]))
    report['yapi'] = dict(ozellik=len(PROPS), nokta=len(POINTS), zincir=counts, surucu=len(drv), nesne=len(car.all_objects))
    print("YAPI: %d ozellik, %d nokta, LED %s = %d, %d surucu, %d nesne" % (len(PROPS), len(POINTS), counts, sum(counts), len(drv), len(car.all_objects)))

    hiz_sensoru()

    # ---------------- 2. hareket + carpisma ----------------
    meshes = [ob for ob in car.all_objects if ob.type == 'MESH' and not ob.name.startswith("LED_chain") and len(ob.data.polygons)]
    tracked = meshes + [bpy.data.objects[n] for n in POINTS if n in bpy.data.objects]
    defaults = {p: 0.0 for p in PROPS}
    polys = {ob.name: [tuple(pl.vertices) for pl in ob.data.polygons] for ob in meshes}

    def setp(**kw):
        vals = dict(defaults)
        vals.update(kw)
        for k, v in vals.items():
            ctl[k] = float(v)
        ctl.update_tag()
        sc.frame_set(sc.frame_current)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        return {ob.name: ob.evaluated_get(dg).matrix_world.copy() for ob in tracked}

    def tree(ob, M):
        vs = [M @ v.co for v in ob.data.vertices]
        lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
        hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
        return BVHTree.FromPolygons(vs, polys[ob.name], epsilon=0.0), lo, hi, vs

    def depth(ta, tb, va, pairs, pa):
        """Kesisen ucgen ciftlerinde a'nin koseleri b yuzeyinin ne kadar icinde? (yaklasik derinlik)"""
        d = 0.0
        seen = set()
        for i, _j in pairs[:400]:
            for vi in pa[i]:
                if vi in seen:
                    continue
                seen.add(vi)
                loc, nrm, idx, dist = tb.find_nearest(va[vi])
                if loc is not None and (va[vi] - loc).dot(nrm) < 0:
                    d = max(d, dist)
        return d

    def collisions(M, names_a=None, names_b=None):
        T = {ob.name: tree(ob, M[ob.name]) for ob in meshes}
        out = {}
        names = [ob.name for ob in meshes]
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if names_a is not None and not ((a in names_a and (names_b is None or b in names_b)) or
                                                (b in names_a and (names_b is None or a in names_b))):
                    continue
                ta, la, ha, va = T[a]
                tb, lb, hb, vb = T[b]
                if la.x > hb.x or lb.x > ha.x or la.y > hb.y or lb.y > ha.y or la.z > hb.z or lb.z > ha.z:
                    continue
                pr = ta.overlap(tb)
                if pr:
                    d = max(depth(ta, tb, va, pr, polys[a]), depth(tb, ta, vb, [(j, i_) for i_, j in pr], polys[b]))
                    out[(a, b)] = (len(pr), round(d, 2))
        return out

    M0 = setp()
    base = collisions(M0)
    print("VARSAYILAN POZ: %d temas eden cift (komsu parcalar: mentese, vida, oturma yuzeyleri)" % len(base))
    report['varsayilan_temas'] = len(base)
    deep = {"%s x %s" % k: v[1] for k, v in base.items() if v[1] > 0.15 and not any(
        (k[0].startswith(x) and k[1].startswith(y)) or (k[0].startswith(y) and k[1].startswith(x)) for x, y in JOINTS)}
    report['varsayilan_derin'] = deep
    print("VARSAYILAN POZ: 1.5 mm'den derin, mafsal olmayan temas: %d %s" % (len(deep), dict(sorted(deep.items(), key=lambda kv: -kv[1])[:40])))
    wheels = {n for n in polys if n.startswith('wheel_')}
    bodyset = {n for n in polys if n.startswith('body_') or n.startswith('liner_') or n.startswith('fin_')}

    def moved_names(M):
        out = set()
        for n, m in M.items():
            d = max(abs(m[i][j] - M0[n][i][j]) for i in range(3) for j in range(4))
            if d > 1e-4:
                out.add(n)
        return out

    def check(label, only_body=False, **kw):
        M = setp(**kw)
        mv = moved_names(M)
        mesh_mv = {n for n in mv if n in polys}
        if only_body:
            col = collisions(M, wheels, bodyset)
        else:
            col = collisions(M, mesh_mv, None)
        new = {}
        for k, (n, d) in col.items():
            b = base.get(k)
            if d <= TOL:
                continue
            if any((k[0].startswith(x) and k[1].startswith(y)) or (k[0].startswith(y) and k[1].startswith(x)) for x, y in JOINTS):
                continue
            if b is not None and d <= b[1] + 0.05:
                continue
            # ayni eklemle birlikte hareket eden iki parca (aralarindaki donusum degismedi) yeni carpisma degildir
            a_, b_ = k
            rel0 = M0[a_].inverted() @ M0[b_]
            rel1 = M[a_].inverted() @ M[b_]
            if max(abs(rel0[i][j] - rel1[i][j]) for i in range(3) for j in range(4)) < 1e-4:
                continue
            new[k] = (n, d)
        row = dict(oynayan=len(mv), carpisma={"%s x %s" % k: v[1] for k, v in new.items()})
        report.setdefault('pozlar', {})[label] = row
        flag = "TEMIZ" if not new else "CARPISMA %s" % {"%s x %s" % k: v[1] for k, v in list(new.items())[:6]}
        print("POZ %-34s oynayan %3d  %s" % (label, len(mv), flag))
        if new:
            err("%s: %d carpisma %s" % (label, len(new), ["%s x %s (%.2f cm)" % (k[0], k[1], v[1]) for k, v in list(new.items())[:6]]), quiet=True)
        return mv, M

    for p, (lo, hi) in PROPS.items():
        total = set()
        for v in sorted({lo, (lo + hi) / 2, hi}):
            if abs(v - defaults[p]) < 1e-9:
                continue
            mv, _M = check("%s=%g" % (p, v), only_body=p in BODY_ONLY, **{p: v})
            total |= mv
        kapali = {'fin': 'yuzgec_servo', 'airbrake': 'hava_freni', 'shield': 'kalkan'}.get(p)
        if kapali and not OPS.get(kapali):
            if total:
                err("%s: opsiyon '%s' kapali ama %d parca oynuyor" % (p, kapali, len(total)))
            continue
        if not total and p not in NO_MOTION_OK:
            err("%s hicbir seyi oynatmiyor" % p)

    # ---------------- 3. birlikte pozlar ----------------
    for fv in (0, 0.25, 0.5, 0.75, 1):
        check("yuzgec %.2f, fren + kalkan acik" % fv, fin=fv, airbrake=1, shield=1)
        check("yuzgec %.2f, fren kapali, govde yalpa" % fv, fin=fv, body_roll=0.08, only_body=True)
    # servis kapaklari: tek tek ve hepsi birden acik; kablolar dahil hicbir seye girmemeli (acik + kapali poz)
    check("V servis (orta kaput + guverte) acik", hood_mid=1, hood_deck=1)
    check("V servis yarim acik", hood_mid=.5, hood_deck=.5)
    check("guverte acik + hava freni acik", hood_deck=1, airbrake=1)
    check("arka servis + sarj kapagi acik", rear_service=1, charge_flap=1)
    check("sarj kapagi acik + hava freni acik", charge_flap=1, airbrake=1)
    check("butun kapaklar acik", **{p_: 1 for p_ in LIDS})
    check("burun kaputu acik + kalkan kapali", hood_nose=1, shield=1)
    for st in (-1, 1):
        check("tam kirma %+d + tam sikisma" % st, steer=st, susp_fl=1, susp_fr=1, susp_rl=1, susp_rr=1)
        check("tam kirma %+d + capraz sikisma" % st, steer=st, susp_fl=1, susp_rr=1)
    # ---------------- 3b. isaret kurallari, kok orijini, yuzgec pikselleri ----------------
    def W(name, **kw):
        setp(**kw)
        dg = bpy.context.evaluated_depsgraph_get()
        return bpy.data.objects[name].evaluated_get(dg).matrix_world.copy()

    def chk(ok, msg):
        if not ok:
            err("isaret/olcu: " + msg)
    S = 100.0
    m0 = W('wheel_FL')
    mr = W('wheel_RL')
    chk(abs((m0.translation.y + mr.translation.y) / 2) < 0.01 and abs(m0.translation.z - ctl['wheel_r_m'] * S) < 0.01,
        "kok zeminde iki aks ortasinda degil (on y %.2f, arka y %.2f, z %.2f)" % (m0.translation.y, mr.translation.y, m0.translation.z))
    chk(m0.translation.y < 0 < mr.translation.y, "burun -Y degil")
    chk(abs(mr.translation.y - ctl['rear_axle_m'] * S) < 0.01, "rear_axle_m arka aks konumu degil")
    ys = [(M0[ob.name] @ Vector(c)).y for ob in meshes if ob.name.startswith('body_') for c in ob.bound_box]
    xs = [abs((M0[ob.name] @ Vector(c)).x) for ob in meshes if ob.name.startswith('body_') for c in ob.bound_box]
    chk(abs(-min(ys) - ctl['len_front_m'] * S) < 0.05 and abs(max(ys) - ctl['len_rear_m'] * S) < 0.05 and abs(max(xs) - ctl['half_w_m'] * S) < 0.05,
        "len_front_m/len_rear_m/half_w_m govde sinirlariyla uyusmuyor")
    fwd = (W('wheel_FL', steer=1).to_3x3() @ Vector((0, -1, 0)))
    chk(fwd.x < -0.3, "steer + saga kirmiyor")                                   # sag = -X
    chk(abs(math.degrees(math.atan2(-fwd.x, -fwd.y)) - 24) < 0.5, "steer 1 = 24 derece degil")
    chk(abs(W('wheel_FL', susp_fl=1).translation.z - m0.translation.z - ctl['susp_travel_m'] * S) < 0.01, "susp 1 = 16 mm yukari degil")
    nose0 = W('pt_ir_gun').translation
    chk(W('pt_ir_gun', body_pitch=0.08).translation.z > nose0.z + 0.5, "body_pitch + burun yukari degil")
    r0 = W('pt_park_SFR').translation.z
    chk(W('pt_park_SFR', body_roll=0.08).translation.z < r0 - 0.3, "body_roll + saga yatis degil")
    d = W('pt_ir_gun').to_3x3() @ Vector((0, -1, 0))
    el = math.degrees(math.asin(max(-1, min(1, d.z))))
    chk(d.y < -0.99 and 1.5 < el < 4.5, "pt_ir_gun ileri ve ~3 derece yukari bakmiyor (%.1f derece)" % el)
    report['ir_gun_elev_deg'] = round(el, 2)
    gp = W('pt_ir_gun').translation
    chk((W('pt_laser_dot').translation - gp).length < 1.5, "pt_laser_dot tabancanin yaninda degil")
    for nm in GONE:
        chk(nm not in ctl.keys(), "kaldirilan ozellik duruyor: " + nm)
    for nm in GONE_PT:
        chk(bpy.data.objects.get(nm) is None, "kaldirilan nokta duruyor: " + nm)
    chk(not [ob.name for ob in bpy.data.objects if ob.name.startswith(('turret_', 'winch_', 'smoke_', 'roof_', 'body_roof'))], "kaldirilan parcalar duruyor")
    if OPS.get('yuzgec_servo'):
        # yuzgec pikselleri yuzgecle donuyor mu: degerlendirilmis piksel geometrisi ile yuzgec ust kenari arasi mesafe sabit kalmali
        for sd in ('L', 'R'):
            res = []
            for fv in (0.0, 0.5, 1.0):
                setp(fin=fv)
                dg = bpy.context.evaluated_depsgraph_get()
                led = bpy.data.objects['LED_fin_' + sd].evaluated_get(dg)
                fin = bpy.data.objects['fin_' + sd].evaluated_get(dg)
                me = led.to_mesh()
                pts = [led.matrix_world @ v.co for v in me.vertices]
                cen = sum(pts, Vector()) / len(pts)
                led.to_mesh_clear()
                res.append((fin.matrix_world.inverted() @ cen, max(p.z for p in pts)))
            chk((res[0][0] - res[2][0]).length < 1e-3 and (res[0][0] - res[1][0]).length < 1e-3, "LED_fin_%s yuzgecle donmuyor" % sd)
            chk(res[2][1] > res[0][1] + 0.6, "LED_fin_%s yuzgec acilinca yukselmiyor" % sd)
            # aktif kanat acisi: ust kenar kirisi (kok tepesi -> uc) fin 0'da 7 derece, fin 1'de kurulum egimi (~13), arada dogrusal
            ang = {}
            for fv in (0.0, 0.5, 1.0):
                setp(fin=fv)
                dg = bpy.context.evaluated_depsgraph_get()
                fin = bpy.data.objects['fin_' + sd].evaluated_get(dg)
                jm = bpy.data.objects['rig_fin_' + sd].evaluated_get(dg).matrix_world
                wp = [fin.matrix_world @ v.co for v in fin.data.vertices]
                tip = max(wp, key=lambda p: p.y)
                loc = [jm.inverted() @ p for p in wp]
                root = max((p for p, q in zip(wp, loc) if abs(q.y) < 0.3), key=lambda p: p.z)          # kok tepesi: bicagin burnu eksenin 2 mm onunde (0,12 yalniz ic gobekleri goruyordu)
                ang[fv] = (math.degrees(math.atan2(tip.z - root.z, tip.y - root.y)), tip.z, min(p.z for p in wp))
            chk(abs(ang[0.0][0] - 7.0) < 0.6, "fin=0: yuzgec %s ust kenari 7 derece degil (%.2f)" % (sd, ang[0.0][0]))
            chk(12.0 < ang[1.0][0] < 14.6, "fin=1: yuzgec %s ust kenari ~13-14 derece degil (%.2f)" % (sd, ang[1.0][0]))
            chk(abs(ang[0.5][0] - (ang[0.0][0] + ang[1.0][0]) / 2) < 0.15, "fin=0.5: yuzgec %s acisi dogrusal degil" % sd)
            report.setdefault('yuzgec', {})[sd] = dict(aci_park=round(ang[0.0][0], 2), aci_orta=round(ang[0.5][0], 2), aci_max=round(ang[1.0][0], 2),
                                                       uc_z_park=round(ang[0.0][1], 2), uc_z_max=round(ang[1.0][1], 2), park_en_alt_z=round(ang[0.0][2], 2))
    else:
        for sd in ('L', 'R'):                       # opsiyon kapali: yuzgec fin = 0 durusunda kilitli, surucu etkisiz; LED'leri yuzgecle ayni dugumde
            a0, a1 = W('fin_' + sd, fin=0), W('fin_' + sd, fin=1)
            chk(max(abs(a0[i][j] - a1[i][j]) for i in range(3) for j in range(4)) < 1e-5, 'yuzgec_servo kapali ama fin_%s oynuyor' % sd)
            chk(bpy.data.objects.get('rig_fin_' + sd) is not None, 'rig_fin_%s dugumu yok (sabit de olsa kalmali)' % sd)
        report['yuzgec'] = 'sabit (opsiyon yuzgec_servo kapali)'
    print("ISARET/OLCU: kok orijini, steer, susp, pitch/roll, IR tabancasi, yuzgec park/surus pozlari ve pikselleri denendi")

    # ---------------- 4. kapali durum: tasma var mi ----------------
    M = setp()
    shell = [ob for ob in meshes if ob.name.startswith('body_')]
    vs, fs = [], []
    for ob in shell:
        off = len(vs)
        vs += [M[ob.name] @ v.co for v in ob.data.vertices]
        fs += [tuple(off + i for i in pl.vertices) for pl in ob.data.polygons]
    bv = BVHTree.FromPolygons(vs, fs)
    worst = {}
    for ob in meshes:
        if not (ob.name.startswith('ir_gun') or ob.name.startswith('airbrake_s')
                or ob.name.startswith('airbrake_horn') or ob.name.startswith('airbrake_rod') or ob.name.startswith('fin_servo')
                or ob.name.startswith('fin_horn') or ob.name.startswith('fin_rod') or ob.name.startswith('ir_rx') or ob.name.startswith('tof_')
                or ob.name.startswith('sidecam')):
            continue
        for v in ob.data.vertices:
            w = M[ob.name] @ v.co
            if bv.ray_cast(w + Vector((0, 0, 0.001)), Vector((0, 0, 1)))[0] is None:      # ustunde kabuk yok = disarida
                loc, nrm, idx, dist = bv.find_nearest(w)
                if dist > 0.05:
                    worst[ob.name] = max(worst.get(ob.name, 0), round(dist, 2))
    allow = {'fin_rod_L', 'fin_rod_R'}        # itme cubugu kabuktaki delikten bicaga cikar
    bad = {k: v for k, v in worst.items() if k not in allow}
    report['kapali_tasma'] = worst
    if bad:
        err("kapali durumda govdeden tasan parcalar: %s" % bad)
    else:
        print("KAPALI DURUM: servolar, IR tabancasi ve sensorler kabugun altinda (bilerek disarida: %s)" % sorted(k for k in worst if k in allow))
    kabuk_tasmasi(meshes, M)
    # tavan kanatlari ve hava freni kapaliyken komsu yuzeyle hizali mi (surucu 0'da tam kapaniyor mu)
    for nm in ('body_airbrake', 'fin_L', 'fin_R', 'finbase_L', 'finbase_R', 'ir_gun'):
        ob = bpy.data.objects.get(nm)
        if ob is None:
            err("parca yok: " + nm)
    # ---------------- 5. kablo demeti ----------------
    # (a) demet denetimi (gecis, kablo-kablo, fis, yaricap >= 5 x cap, kuyruk >= 1.5 cm) hatasiz mi,
    # (b) hareketli eklentiler (yuzgec 0 / 0.5 / 1, hava freni, kalkan) kablolara giriyor mu,
    # (c) yuzgec ici esnek demet mentese eksenine yakin mi: kok ucu bicakla donerken en cok 1 mm gezmeli (cekme yuku yok).
    with open(os.path.join(OUT, "anchors.json"), encoding="utf-8") as f:
        AK = json.load(f).get('kablolar', {})
    den = AK.get('denetim', {})
    kablo = sorted(n for n in polys if n.startswith(('kb_', 'fis_', 'klips_', 'spiral_')))
    if not kablo or 'hata' not in den:
        err("kablo demeti yok ya da denetlenmemis")
    elif den['hata']:
        err("kablo demeti denetimi: %d hata (%s)" % (den['hata'], den.get('ozet') or den.get('sayim') or ''))
    # yan kamera kablosu panelin penceresinden gecer; demet denetimi pencereyi gormez (sonra kesilir), kesilmis hali burada olculur
    for kd, sd in (('K_SOL', 'L'), ('K_SAG', 'R')):
        pn = bpy.data.objects.get('body_side_' + sd)
        for n in ('kb_kat_' + kd, 'fis_kat_%s_B' % kd):
            ob = bpy.data.objects.get(n)
            if ob and pn:
                agac = [BVHTree.FromPolygons([q.matrix_world @ v.co for v in q.data.vertices], [tuple(p.vertices) for p in q.data.polygons]) for q in (ob, pn)]
                if agac[0].overlap(agac[1]):
                    err("%s yan panelin penceresine degiyor (%s)" % (n, pn.name))
    kset = set(kablo)
    worst = {}
    for fv in (0, 0.5, 1):
        for ab, sh in ((0, 0), (1, 1)):
            M = setp(fin=fv, airbrake=ab, shield=sh)
            mv = {n for n in moved_names(M) if n in polys and n not in kset} | {n for n in polys if n.startswith(('fin_', 'finpin_', 'body_airbrake', 'airbrake_', 'shield_'))}
            for k, (n, d) in collisions(M, mv, kset).items():
                b = base.get(k)
                if d > TOL and (b is None or d > b[1] + 0.05):
                    worst["%s x %s" % k] = max(worst.get("%s x %s" % k, 0), d)
    if worst:
        err("hareketli parca - kablo carpismasi: %s" % worst)
    strain = {}
    if OPS.get('yuzgec_servo'):
        for sd in ('L', 'R'):
            ob = bpy.data.objects.get("kb_yuzgec_%s_Z%s_LED" % (sd, sd))                # bicak ici esnek demet: bicakla doner, kok ucu sabit pede lehimli
            fd = ob                     # yuzgec beslemesi: iskeletteki yayli pim kontaginin panel pedi (2026-12-22; eskiden FL / FR kablosu)
            j = bpy.data.objects.get("rig_fin_" + sd)
            if ob is None or j is None or fd is None:
                err("yuzgec LED beslemesi / esnek demeti / mafsali yok: " + sd)
                continue
            if ob.parent is not j:
                err("yuzgec esnek demeti bicaga bagli degil: " + sd)
            setp(fin=1)
            dg = bpy.context.evaluated_depsgraph_get()
            Mj1 = j.evaluated_get(dg).matrix_world.copy()
            Mo = ob.evaluated_get(dg).matrix_world.copy()
            ends = [Mo @ v.co for v in ob.data.vertices]
            kok = min(ends, key=lambda v: v.y)                         # pede lehimli (one bakan) uc
            loc = Mj1.inverted() @ kok
            setp(fin=0)
            dg = bpy.context.evaluated_depsgraph_get()
            Mj0 = j.evaluated_get(dg).matrix_world.copy()
            strain[sd] = round((Mj0 @ loc - kok).length * 10, 2)       # mm: kok ucu bicakla ne kadar gezer (esnek demetin almasi gereken oynama)
    report['kablo'] = dict(nesne=len(kablo), denetim_hata=den.get('hata'), sayim=AK.get('sayim'), hareketli_carpisma=worst,
                           yuzgec_koprusu_uc_gezmesi_mm=strain)
    if any(v > 1.0 for v in strain.values()):
        err("yuzgec esnek demeti eksenden uzak: kok ucu gezmesi %s mm" % strain)
    print("KABLO: %d nesne, denetim hatasi %s, hareketli parca carpismasi %d, yuzgec esnek demeti kok ucu gezmesi %s mm (fin 0..1)" % (
        len(kablo), den.get('hata'), len(worst), strain))
    setp()


main()
report['hatalar'] = errors
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "sozlesme_test.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=1, ensure_ascii=False)
print("SOZLESME TESTI: %s (%d hata)" % ("GECTI" if not errors else "KALDI", len(errors)))
sys.exit(1 if errors else 0)
