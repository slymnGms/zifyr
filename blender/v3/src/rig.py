# -*- coding: utf-8 -*-
"""
rig.py - kontrol-sozlesmesi.md'deki arayuz: BAT_Kontrol koku, ozel ozellikler, surucular (driver), pt_* noktalari,
LED_chain nesneleri ve fiziksel degerler. sahne.assemble() montaj sirasinda cagirir.

Kurulum kurali: hareket eden her parca bir "eklem"e baglanir. Eklem = sabit taban Empty (gercek mentese/mil
konumunda, ekseni dogru yonde) + onun altinda surucu ile donen/kayan Empty. Parcalar modullerde "kurulum pozunda"
uretilir (yuzgec dik, hava freni kapali, kalkan yukarida, kanca icerde, tavan kapali, taret icerde); suruculer bu poza
gore fark uretir. Cubuklar (rot, itme cubugu, amortisor) bir ucundaki Empty'den karsi ucu izleyerek doner.
Surucu ifadeleri Blender'in "basit ifade" alt kumesindedir: Python betigi calistirma izni gerektirmez.
"""
import json
import re
import math
import os
import bpy
from mathutils import Vector, Matrix
import ortak as o
import moduller
OPS = moduller.OPSIYON
import sasi
import eklentiler as ek
import elektronik as el

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
T = Matrix.Translation

# ad, varsayilan, min, max, aciklama
PROPS = [
    ('steer', 0.0, -1, 1, "Direksiyon: +1 = saga tam kirma (24 derece)"),
    ('wheel_rot', 0.0, -1e6, 1e6, "Teker donusu [rad], ileri +"),
    ('susp_fl', 0.0, 0, 1, "On sol suspansiyon: 0 = serbest surus yuksekligi, 1 = tam sikisma"),
    ('susp_fr', 0.0, 0, 1, "On sag suspansiyon"),
    ('susp_rl', 0.0, 0, 1, "Arka sol suspansiyon"),
    ('susp_rr', 0.0, 0, 1, "Arka sag suspansiyon"),
    ('body_pitch', 0.0, -0.08, 0.08, "Govde yunuslama [rad], + = burun yukari"),
    ('body_roll', 0.0, -0.08, 0.08, "Govde yalpa [rad], + = sag taraf asagi"),
    ('fin', 0.0, 0, 1, "Yuzgecler (aktif kanat): 0 = park (ust kenar 7 derece), 1 = en yuksek hiz (~13 derece); panel hizdan hesaplar"),
    ('airbrake', 0.0, 0, 1, "Hava freni: 1 = 50 derece acik"),
    ('shield', 0.0, 0, 1, "Burun kalkani: 0 = yukarida (acik), 1 = kameranin onunde"),
    # servis kapaklari (2026-12-21): elle acilir, surus sirasinda hepsi 0. Rig yalniz montaj / servis gosterimi icin oynatir.
    ('hood_nose', 0.0, 0, 1, "Burun on kaputu: 1 = 55 derece acik (ana anahtar + teshis ekrani + ZONE_F)"),
    ('hood_mid', 0.0, 0, 1, "Govde orta kaputu: 1 = 62 derece acik (V servis kapaginin on kanadi)"),
    ('hood_deck', 0.0, 0, 1, "Guverte kapagi: 1 = 62 derece acik (V servis kapaginin arka kanadi)"),
    ('rear_service', 0.0, 0, 1, "Arka servis kapagi: 1 = 92 derece asagi acik"),
    ('charge_flap', 0.0, 0, 1, "Sarj kapagi (manyetik port): 1 = 105 derece acik"),
]
NAMES = [p[0] for p in PROPS]
LED_GAIN = 9.0
ROOT_Y = (o.FRONT_AXLE_S + o.REAR_AXLE_S) / 2 - o.HL      # kok, modul koordinatinda bu y'de (burun -Y)


def frame_y(origin, ydir, xhint=X):
    y = Vector(ydir).normalized()
    x = Vector(xhint) - y * Vector(xhint).dot(y)
    if x.length < 1e-5:
        x = Z - y * Z.dot(y)
    x.normalize()
    z = x.cross(y)
    M = Matrix((x, y, z)).transposed().to_4x4()
    M.translation = Vector(origin)
    return M


def aim(origin, n, up=Z):
    """Yerel -Y = n (isin yonu), yerel Z = yukari."""
    n = Vector(n).normalized()
    return frame_y(origin, -n, xhint=(-n).cross(Vector(up)) if abs(n.dot(up)) < .99 else X)


class Rig:
    def __init__(self, layers, root):
        self.layers = layers
        self.by = {ob.name: ob for c in layers.values() for ob in c.all_objects}
        self.coll = bpy.data.collections.new("rig")
        root.children.link(self.coll)
        self.W = {}
        self.used = set()
        self.ndrv = 0
        ctl = bpy.data.objects.new("BAT_Kontrol", None)
        ctl.empty_display_type = 'ARROWS'
        ctl.empty_display_size = 6.0
        self.coll.objects.link(ctl)
        self.ctl = ctl
        self.W[ctl] = Matrix.Identity(4)
        for name, default, lo, hi, tip in PROPS:
            ctl[name] = float(default)
            ui = ctl.id_properties_ui(name)
            ui.update(min=float(lo), max=float(hi), soft_min=float(lo), soft_max=float(hi), default=float(default), description=tip)
            ctl.property_overridable_library_set('["%s"]' % name, True)

    # ---- temel parcalar
    def empty(self, name, M, parent, size=0.8, typ='PLAIN_AXES'):
        e = bpy.data.objects.new(name, None)
        e.empty_display_type = typ
        e.empty_display_size = size
        self.coll.objects.link(e)
        e.parent = parent
        e.matrix_parent_inverse = Matrix.Identity(4)
        e.matrix_basis = self.W[parent].inverted() @ M
        self.W[e] = M.copy()
        return e

    def joint(self, name, parent, M, size=0.8):
        base = self.empty(name + "_taban", M, parent, size * .5)
        base.hide_viewport = False
        j = self.empty(name, M, base, size, 'ARROWS')
        return j

    def drive(self, ob, path, index, expr):
        fc = ob.driver_add(path, index) if index >= 0 else ob.driver_add(path)
        d = fc.driver
        d.type = 'SCRIPTED'
        for v in NAMES + ['led_gain']:
            if re.search(r'(?<![a-z_])%s(?![a-z_])' % v, expr):
                var = d.variables.new()
                var.name = v
                var.type = 'SINGLE_PROP'
                var.targets[0].id = self.ctl
                var.targets[0].data_path = '["%s"]' % v
        d.expression = expr
        self.ndrv += 1
        return fc

    def attach(self, names, parent):
        if isinstance(names, str):
            names = [names]
        for nm in names:
            ob = self.by.get(nm)
            if ob is None:
                print("RIG UYARI: nesne yok:", nm)
                continue
            ob.parent = parent
            ob.matrix_parent_inverse = self.W[parent].inverted()
            self.used.add(nm)

    def link(self, name, pa, A_, pb, B_, names, stretch=False, govde=None):
        """A_ (pa'ya bagli) ucundan B_ (pb'ya bagli) ucunu izleyen cubuk."""
        A_, B_ = Vector(A_), Vector(B_)
        tgt = self.empty(name + "_hedef", T(B_), pb, .3, 'SPHERE')
        e = self.empty(name, frame_y(A_, B_ - A_), govde or pa, .5, 'SINGLE_ARROW')
        if govde:                                              # bukuk tel: ucu pa'yi izler ama pa ile donmez, kivrimi yerinde kalir
            c = e.constraints.new('COPY_LOCATION')
            c.target = self.empty(name + "_uc", T(A_), pa, .3, 'SPHERE')
        if stretch:
            c = e.constraints.new('STRETCH_TO')
            c.target = tgt
            c.rest_length = (B_ - A_).length
            c.volume = 'NO_VOLUME'
        else:
            c = e.constraints.new('DAMPED_TRACK')
            c.target = tgt
            c.track_axis = 'TRACK_Y'
        self.attach(names, e)
        return e

    def point(self, name, M, parent, **props):
        e = self.empty(name, M, parent, 1.2, 'SINGLE_ARROW')
        for k, v in props.items():
            e[k] = float(v)
        return e


def build(layers, root):
    r = Rig(layers, root)
    ctl = r.ctl
    A = o.anchors_load()
    AE = A.get('eklentiler', {})
    M_ = o.MECH

    # ================= tekerler, suspansiyon, direksiyon =================
    rack = r.joint("rig_rack", ctl, T(o.Q(0, o.FRONT_AXLE_S + 3.1, 5.3)))
    r.drive(rack, "location", 0, "steer*0.86")
    for nm, sg, front in sasi.CORNERS:
        pv = sasi.pivots(nm, sg, front)
        sp = "susp_" + nm.lower()
        arm = pv['arm_out'] - pv['arm_in']
        L = math.hypot(arm.x, arm.z)
        a0 = math.atan2(arm.z, abs(arm.x))
        q = "clamp(%.5f+%s*%.5f,-1,1)" % (math.sin(a0), sp, o.BUMP / L)
        j_arm = r.joint("rig_arm_" + nm, ctl, T(pv['arm_in']))
        r.drive(j_arm, "rotation_euler", 1, "%d*(asin(%s)-%.5f)" % (-sg, q, a0))
        r.attach("arm_" + nm, j_arm)
        hub = r.joint("rig_hub_" + nm, ctl, T(pv['wheel']))
        r.drive(hub, "location", 2, "%s*%.4f" % (sp, o.BUMP))
        r.drive(hub, "location", 0, "%d*%.4f*(sqrt(1-%s*%s)-%.6f)" % (sg, L, q, q, math.cos(a0)))    # kol yayi: iz genisligi degisimi
        r.attach("upright_" + nm, hub)
        spin_parent = hub
        if front:
            st = r.joint("rig_steer_" + nm, hub, T(pv['kingpin']))
            r.drive(st, "rotation_euler", 2, "-steer*%.5f" % math.radians(M_['steer_soft']))
            r.attach("knuckle_" + nm, st)
            spin_parent = st
            r.link("rig_tierod_" + nm, st, pv['tie_out'], rack, pv['tie_in'], "tierod_" + nm)
        spin = r.joint("rig_spin_" + nm, spin_parent, T(pv['wheel']))
        r.drive(spin, "rotation_euler", 0, "wheel_rot")
        r.attach("wheel_" + nm, spin)
        r.link("rig_ulink_" + nm, ctl, pv['ulink_in'], hub, pv['ulink_out'], "ulink_" + nm)
        r.link("rig_bone_" + nm, ctl, pv['bone_in'], hub, pv['bone_out'], "dogbone_" + nm)
        eb = r.link("rig_shockb_" + nm, ctl, pv['shock_top'], j_arm, pv['shock_bot'], "shockb_" + nm)
        er = r.link("rig_shockr_" + nm, j_arm, pv['shock_bot'], ctl, pv['shock_top'], "shockr_" + nm)
        sax = (pv['shock_bot'] - pv['shock_top']).normalized()
        r.link("rig_spring_" + nm, eb, pv['shock_top'] + sax * 1.7, er, pv['shock_bot'] - sax * 1.35, "spring_" + nm, stretch=True)

    # ================= govde (yalniz ust katmanlar oynar) =================
    body = r.joint("rig_body", ctl, T((0, 0, o.WHEEL_R)), 3.0)
    r.drive(body, "rotation_euler", 0, "-body_pitch")
    r.drive(body, "rotation_euler", 1, "-body_roll")

    # ---- A1 yuzgecler
    f = M_['fin']
    fins = {}
    fold = o.fin_fold_angle()
    for sgn, sd in ((1, 'L'), (-1, 'R')):
        pv, ax = o.fin_pivot(sgn), o.fin_pivot_axis(sgn)
        Mf = o.frame(pv, ax, Y)                                        # yerel X = enine mil
        j = r.joint("rig_fin_" + sd, body, Mf)
        if OPS['yuzgec_servo']:
            r.drive(j, "rotation_euler", 0, "-%.5f*(1-fin)" % fold)    # 0 = park (7 derece), 1 = en yuksek hiz (kurulum pozu)
        else:
            j.rotation_euler[0] = -fold                                # sabit yuzgec: fin = 0 durusunda kilitli (surucu yok)
        r.attach(["fin_" + sd, "led_fin_" + sd, "finpin_" + sd], j)
        fins[sd] = (j, pv)
        hs = AE.get('fin_horn_' + sd)
        if hs is not None and r.by.get("fin_horn_" + sd) is not None:
            sh, tip, cp = Vector(hs['shaft']), Vector(hs['tip']), Vector(hs['crank'])
            jh = r.joint("rig_fin_horn_" + sd, body, T(sh))                 # servo mili boyuna (Y): kol ucu dusey oynar
            r.drive(jh, "rotation_euler", 1, "%d*%.5f*(1-fin)" % (sgn, fold * hs['ratio']))
            r.attach("fin_horn_" + sd, jh)
            r.link("rig_fin_rod_" + sd, jh, tip, j, cp, "fin_rod_" + sd, stretch=True, govde=body)

    # ---- A2 hava freni: servo kolu acisi dort cubuk mekanizmasindan cozulur (3 nokta -> 2. derece)
    piv = o.airbrake_pivot()
    sh, hp, cl = ek.ab_points()
    amax = math.radians(M_['airbrake']['angle'])
    L0 = (cl - hp).length

    def horn_delta(a):
        c = piv + Matrix.Rotation(a * amax, 3, 'X') @ (cl - piv)
        best, prev = None, None
        for k in range(0, 2200):
            d = k * .001
            t_ = sh + Matrix.Rotation(-d, 3, 'X') @ (hp - sh)
            e = (t_ - c).length - L0
            if prev is not None and (prev > 0) != (e > 0):
                best = d
                break
            prev = e
        return best
    d1, d2 = horn_delta(.5), horn_delta(1.0)
    j = r.joint("rig_airbrake", body, T(piv))
    if OPS['hava_freni']:
        r.drive(j, "rotation_euler", 0, "airbrake*%.5f" % amax)
    r.attach([n_ for n_ in ("body_airbrake", "airbrake_clevis") if n_ in r.by] + [n_ for n_ in r.by if n_.startswith('vida_airbrake_')], j)
    jh = r.joint("rig_airbrake_horn", body, T(sh))
    if d1 is None or d2 is None:
        print("RIG UYARI: hava freni kol acisi cozulemedi (%s, %s); dogrusal" % (d1, d2))
        d1, d2 = .5, 1.0
    c2 = 2 * (d2 - 2 * d1)
    c1 = d2 - c2
    if OPS['hava_freni']:
        r.drive(jh, "rotation_euler", 0, "-(%.5f*airbrake+%.5f*airbrake*airbrake)" % (c1, c2))
        r.attach("airbrake_horn", jh)
        r.link("rig_airbrake_rod", jh, hp + X * .3, j, cl + X * .3, "airbrake_rod", stretch=True)
    print("RIG hava freni: servo kolu %.0f derece doner (yarim acik %.0f)" % (math.degrees(d2), math.degrees(d1)))

    # ---- A3 burun kalkani
    Ms, _q = ek.shield_frame()
    zax = Ms.to_3x3() @ Z
    j = r.joint("rig_shield", body, Matrix.Identity(4))
    if OPS['kalkan']:
        for i in range(3):
            r.drive(j, "location", i, "shield*%.5f" % (-M_['shield']['travel'] * zax[i]))
        r.attach("shield_plate", j)
    if OPS['kalkan'] and 'shield_arm_pivot' in AE:
        Mp = Ms.copy()
        Mp.translation = Vector(AE['shield_arm_pivot'])
        ja = r.joint("rig_shield_arm", body, Mp)
        r.drive(ja, "rotation_euler", 1, "shield*%.5f" % math.radians(-52.5))
        r.attach("shield_arm", ja)

    # ---- servis kapaklari: sanal eksenli gizli menteseler (eksen derz cizgisinin ustunde, o.lid_axis)
    hareket = o.anchors_load().get('kablolar', {}).get('hareket', {})
    kapak = {}
    for prop, eksen, aci, parcalar in (
            ('hood_nose', 'hood_nose', M_['hood_nose']['angle'], ['body_hood_nose', 'hinge_tongue_nose', 'fpv_cam']),
            ('hood_mid', 'hood_mid', M_['service_v']['hood'], ['body_hood', 'hinge_tongue_hood', 'led_hood', 'cob_hood', 'carrier_hood', 'kaput_led_ucu', 'isik_kaput_ic']),
            ('hood_deck', 'hood_deck', M_['service_v']['deck'], ['body_deck', 'hinge_tongue_deck', 'etiket_yuva', 'etiket_kapak', 'takip_etiketi', 'vida_etiket_1', 'vida_etiket_2']),
            ('rear_service', 'rear_service', M_['rear_service']['angle'], ['body_service_R', 'cam_glass_rear', 'cam_mandal_arka_L', 'cam_mandal_arka_R', 'vida_cam_arka_L', 'vida_cam_arka_R']),
            ('charge_flap', 'charge_flap', M_['charge_flap']['angle'], ['body_charge_flap', 'charge_flap_arm'])):
        pv, dv = o.lid_axis(eksen)
        j = r.joint("rig_" + prop, body, T(pv))
        r.drive(j, "rotation_euler", 0, "%s*%.5f" % (prop, math.radians(aci) * dv.x))
        r.attach([p_ for p_ in parcalar if p_ in r.by], j)
        kapak[prop] = j
    r.kapak = kapak
    for ad, et in hareket.items():                         # kaput ici kablo (etiket 'hood') kaputla doner
        if et == 'hood' and ad in r.by:
            r.attach(ad, kapak['hood_mid'])
    for ad in r.by:                                        # kaputun kendi baski eyerleri kaputla doner
        if ad.startswith('klips_kaput_'):
            r.attach(ad, kapak['hood_mid'])
    for sd in ('L', 'R'):                                  # yuzgec ici LED teli bicakla doner
        for ad in r.by:
            if ad == 'kb_yuzgec_%s_Z%s_LED' % (sd, sd) and sd in fins:      # yalniz LED teli bicakla doner; servo kablosu tasiyicida sabit
                r.attach(ad, fins[sd][0] if isinstance(fins[sd], (list, tuple)) else fins[sd])

    # ================= kalan nesneler: MODULE gore (3. tur): M-SASI + PIL sasi kokune, geri kalan her sey govdeyle (rig_body) =================
    for lname, coll in layers.items():
        for ob in coll.all_objects:
            if ob.name in r.used or ob.parent is not None:
                continue
            r.attach(ob.name, ctl if moduller.modul_of(ob.name) in ('M-SASI', 'PIL') or ob.name.startswith(('kizak', 'vida_kizak')) else body)   # kizak alttan sasiye vidali

    for sid, s_ in o.sonar_slots().items():
        r.point("pt_sonar_" + sid, aim(s_['eye'], s_['n']), ctl, range=4.0, cone=15.0)
    # 12 park sensoru (park.py): tampon panellerine gomulu, govdeyle birlikte oynar. pt_sonar_* eski adlar olarak kalir.
    for ad, sv_ in A.get('park', {}).get('sensorler', {}).items():
        r.point("pt_park_" + ad, aim(Vector(sv_['p']), Vector(sv_['n'])), body, range=1.5, cone=35.0)
    wins = o.windows()
    wcen = lambda w_: sum(w_['quad'], Vector()) / len(w_['quad'])
    r.point("pt_cam_front", aim(wcen(wins['cam_glass_front']) - wins['cam_glass_front']['n'] * 1.2, wins['cam_glass_front']['n']), ctl, fov=120.0)
    r.point("pt_cam_rear", aim(wcen(wins['cam_glass_rear']) - wins['cam_glass_rear']['n'] * 1.0, wins['cam_glass_rear']['n']), ctl, fov=140.0)
    # pt_tof_*, pt_cam_side_*, pt_ir_rx_*, pt_lidar: donanim baslangic surumunde yok (mimari-tur3.md § 2b), noktalar kaldirildi
    c, n = AE['pt_ir_gun']
    r.point("pt_ir_gun", aim(c, n), body, range=12.0)
    c, n = AE['pt_laser_dot']
    r.point("pt_laser_dot", aim(c, n), body)
    if True:                                               # hoparlor yuvasi (opsiyon 'ses' kapaliyken de nokta yerinde)
        r.point("pt_speaker", aim(o.Q(el.SPK_C[0], el.SPK_C[1], o.DECK_Z + .6), Z, up=-Y), ctl)

    # ================= LED zincirleri =================
    counts = led_chains(r, body, fins)

    # ================= kok orijini: zeminde, iki aks ortasi (modul koordinati: govde ortasi) =================
    off = T((0, -ROOT_Y, 0))
    for ch in ctl.children:
        if ch.type == 'EMPTY':
            ch.matrix_basis = off @ ch.matrix_basis
        else:
            ch.matrix_parent_inverse = off @ ch.matrix_parent_inverse

    # ================= fiziksel degerler =================
    vol = 0.0
    import bmesh
    for ob in layers['govde'].all_objects if 'govde' in layers else []:
        if ob.type == 'MESH' and (ob.name.startswith('body_') or ob.name.startswith('fin_') or ob.name.startswith('liner_')):
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            vol += abs(bm.calc_volume())
            bm.free()
    bv_ = [v.co for ob in layers['govde'].all_objects if ob.type == 'MESH' and ob.name.startswith('body_') for v in ob.data.vertices]
    BODY_HALF_W = max(abs(c.x) for c in bv_)
    y_min, y_max = min(c.y for c in bv_), max(c.y for c in bv_)
    body_kg = vol * 1.27 / 1000.0                       # PETG, tam dolu ust sinir
    parts = dict(sasi_kit=2.75, lipo_3s_5000=0.42, govde_petg=round(body_kg * .8, 2), elektronik=0.38,
                 led_ve_kablo=0.22, eklentiler=0.21, iskelet=0.19)       # iskelet: karbon boru 19 g + PETG 80 g + bolge kartlari 55 g + panel/vida 40 g
    mass = round(sum(parts.values()), 2)
    phys = dict(mass_kg=mass, wheelbase_m=(o.REAR_AXLE_S - o.FRONT_AXLE_S) / 100, track_m=2 * o.WHEEL_X / 100,
                wheel_r_m=o.WHEEL_R / 100, cg_h_m=0.058, rear_axle_m=(o.REAR_AXLE_S - o.FRONT_AXLE_S) / 200,
                len_front_m=(ROOT_Y - y_min) / 100, len_rear_m=(y_max - ROOT_Y) / 100, half_w_m=BODY_HALF_W / 100, susp_travel_m=o.BUMP / 100, max_speed_ms=8.0, max_accel_ms2=4.0)
    for k, v in phys.items():
        ctl[k] = float(v)
    ctl["led_count"] = int(sum(counts))
    ctl["led_chains"] = ",".join(str(c) for c in counts)
    simple = sum(1 for ob in bpy.data.objects if ob.animation_data for fc in ob.animation_data.drivers if fc.driver.is_simple_expression)
    total = sum(1 for ob in bpy.data.objects if ob.animation_data for fc in ob.animation_data.drivers)
    loose = [ob.name for c in layers.values() for ob in c.all_objects if ob.parent is None]
    print("RIG: %d surucu (%d basit ifade), %d rig nesnesi, bagsiz nesne %d %s" % (total, simple, len(r.coll.objects), len(loose), loose[:5]))
    print("RIG agirlik tahmini: %s = %.2f kg  (govde hacmi %.0f cm3)" % (parts, mass, vol))
    o.anchors_save('rig', dict(drivers=total, simple=simple, mass=parts, mass_kg=mass, body_cm3=round(vol, 1), phys=phys,
                               led_chains=counts))
    return r


def led_chains(r, body, fins):
    """LED_chain0..N: piksel basina bir nokta (zincir sirasinda) + zone/side/pos/idx/n/chain/chain_index/color oznitelikleri.
    Yuzgec pikselleri LED_fin_L/R nesnelerindedir ve yuzgec nesnesine baglidir (yuzgecle doner); zincirdeki yerleri
    chain + chain_index ile bulunur. Geometry Nodes her noktaya serit pikseli boyutunda kucuk bir yuzey koyar; malzeme
    'color' x nesnenin led_gain ozelligi (BAT_Kontrol["led_gain"] surucusu) kadar isik verir."""
    path = os.path.join(o.OUT_DIR, "led_pixels.json")
    if not os.path.exists(path):
        print("RIG UYARI: led_pixels.json yok")
        return []
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    ctl = r.ctl
    ctl["led_gain"] = LED_GAIN
    ctl.id_properties_ui("led_gain").update(min=0.0, max=50.0, default=LED_GAIN, description="LED isik carpani (malzeme emission = color x led_gain)")
    ctl.property_overridable_library_set('["led_gain"]', True)
    mat = bpy.data.materials.new("mat_led_pixel")
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_type = 'GEOMETRY'
    at.attribute_name = "color"
    gn = nt.nodes.new("ShaderNodeAttribute")
    gn.attribute_type = 'OBJECT'
    gn.attribute_name = "led_gain"
    nt.links.new(at.outputs["Color"], em.inputs["Color"])
    nt.links.new(gn.outputs["Fac"], em.inputs["Strength"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    ng = led_nodes(mat)
    # anahtar: bolge:taraf:sira(idx):n  (pi/zifyr.py ile ayni)
    rows_all = []
    for ci, rows in enumerate(data['chains']):
        for k, r_ in enumerate(rows):
            z, pos = data['zones'][r_['zone']], r_['pos']
            t_, u_, seg = pos, 0.0, 0
            if z in ('v', 'intake', 'tail'):
                u_ = 2 * pos - 1
                t_ = abs(u_) if z != 'intake' else 0.0
                seg = r_.get('tseg', 0) if z == 'tail' else 0
            elif z == 'hood':
                x = min(max(pos * 5, 0.0), 4.9999)
                seg, t_ = 4 - int(x), x - int(x)
            elif z == 'gill':
                x = min(max(pos * 3, 0.0), 2.9999)
                seg, t_ = int(x), x - int(x)
            r_.update(chain=ci, chain_index=k, idx=seg, _t=t_, _u=u_)
            rows_all.append(r_)
    groups = {}
    for r_ in rows_all:
        groups.setdefault((r_['zone'], r_['side'], r_['idx']), []).append(r_)
    for arr in groups.values():
        for n, r_ in enumerate(sorted(arr, key=lambda a: (a['_t'], a['_u']))):
            r_['_n'] = n

    def make(name, rows, parent):
        me = bpy.data.meshes.new(name)
        me.from_pydata([r_['p'] for r_ in rows], [], [])

        def attr(an, typ, vals, field='value'):
            a = me.attributes.new(an, typ, 'POINT')
            a.data.foreach_set(field, vals)
        for an in ('zone', 'side', 'idx', 'chain', 'chain_index'):
            attr(an, 'INT', [int(r_[an]) for r_ in rows])
        attr('n', 'INT', [int(r_['_n']) for r_ in rows])
        attr("pos", 'FLOAT', [float(r_['pos']) for r_ in rows])
        cols = []
        for r_ in rows:
            cols += [min(1.0, r_['color'][0]), min(1.0, r_['color'][1]), min(1.0, r_['color'][2]), 1.0]    # dogrusal 0..1
        attr("color", 'FLOAT_COLOR', cols, 'color')
        rots, sizes = [], []
        for r_ in rows:
            d, nn = Vector(r_['d']).normalized(), Vector(r_['n']).normalized()
            yv = nn.cross(d).normalized()
            e = Matrix((d, yv, nn)).transposed().to_euler('XYZ')
            rots += [e.x, e.y, e.z]
            sizes += [r_['l'] * .98, r_['w'] * .92, .03]
        attr("rot", 'FLOAT_VECTOR', rots, 'vector')
        attr("size", 'FLOAT_VECTOR', sizes, 'vector')
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        r.coll.objects.link(ob)
        ob.parent = parent
        ob.matrix_parent_inverse = r.W.get(parent, r.W[body]).inverted()
        md = ob.modifiers.new("pikseller", 'NODES')
        md.node_group = ng
        ob["led_gain"] = LED_GAIN
        r.drive(ob, '["led_gain"]', -1, "led_gain")
        return ob
    counts = []
    for ci, rows in enumerate(data['chains']):
        counts.append(len(rows))
        make("LED_chain%d" % ci, [r_ for r_ in rows if not r_.get('fin')], r.kapak['hood_mid'] if ci == 1 and getattr(r, 'kapak', None) else body)
    for sd, val in (('L', -1), ('R', 1)):
        rows = [r_ for r_ in rows_all if r_.get('fin') == val]
        fin_ob = r.by.get("fin_" + sd)
        if rows and fin_ob is not None:
            r.W[fin_ob] = Matrix.Identity(4)                  # yuzgec nesnesi kurulum pozunda birim matrisli
            make("LED_fin_" + sd, rows, fin_ob)
    return counts


def led_nodes(mat):
    ng = bpy.data.node_groups.new("LED_pikseller", 'GeometryNodeTree')
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N = ng.nodes
    Lk = ng.links.new
    gi = N.new("NodeGroupInput")
    go = N.new("NodeGroupOutput")

    def named(name, typ):
        n = N.new("GeometryNodeInputNamedAttribute")
        n.data_type = typ
        n.inputs["Name"].default_value = name
        return n.outputs["Attribute"]
    e2r = N.new("FunctionNodeEulerToRotation")
    Lk(named("rot", 'FLOAT_VECTOR'), e2r.inputs[0])
    m2p = N.new("GeometryNodeMeshToPoints")
    Lk(gi.outputs[0], m2p.inputs[0])
    cube = N.new("GeometryNodeMeshCube")
    iop = N.new("GeometryNodeInstanceOnPoints")
    Lk(m2p.outputs[0], iop.inputs["Points"])
    Lk(cube.outputs[0], iop.inputs["Instance"])
    Lk(e2r.outputs[0], iop.inputs["Rotation"])
    Lk(named("size", 'FLOAT_VECTOR'), iop.inputs["Scale"])
    rz = N.new("GeometryNodeRealizeInstances")
    Lk(iop.outputs[0], rz.inputs[0])
    sm = N.new("GeometryNodeSetMaterial")
    Lk(rz.outputs[0], sm.inputs[0])
    sm.inputs["Material"].default_value = mat
    Lk(sm.outputs[0], go.inputs[0])
    return ng
