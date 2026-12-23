# -*- coding: utf-8 -*-
"""
sasi.py - 1_Sasi: 1:8 GT sinifi saft tahrikli 4WD hazir sasi (ortak.KIT: dingil 329, iz 265, 100 x 43 teker).
3 mm aluminyum plaka + yan korumalar, on/arka diferansiyel kutulari, orta diferansiyel + ana disli, 4074 fircasiz
motor, 150 A ESC, 3S LiPo, direksiyon servosu + cift kollu direksiyon, amortisor kuleleri, yatik yagli amortisorler,
alt salincaklar, ust rotlar, tasiyicilar, CVD miller, 17 mm alti koseli tekerler, 4 govde diregi, XT60 + anahtar.

Hareketli parcalar ayri nesnedir (rig.py bunlari pivotlarina baglar): arm_*, upright_*, knuckle_F*, shockb_*,
shockr_*, ulink_*, dogbone_*, tierod_F*, wheel_*. Pivot olculeri bu dosyanin basindaki sabitlerdedir.
"""
import bpy
import bmesh
import math
from mathutils import Vector, Matrix
import ortak as o
import demet
import moduller
import tutucu as tt
import alt_taban
from demet import soket
from ortak import Q, X, Y, Z, G

K = o.KIT
SH = o.SH                     # on/arka diferansiyel ekseni
CZ = o.TUB_TOP + 2.6          # orta diferansiyel / motor ekseni
SPUR_S = 34.0                 # ana disli duzlemi
MOTOR_X = 3.2
MOTOR_LANE_X = 6.35            # motor kablo yolu (motorun sol yani, yan korumanin ustu)
MOTOR_TAB_DZ = (-.85, -.2, .45)  # uc faz ucu (alt, orta, ust): yol yukseklikleri CZ + dz
TOWER_OFF = 2.2               # kule, aksin bu kadar onunde (on) / arkasinda (arka)
ARM_IN = (3.3, 2.15)          # alt salincak ic mentesesi (x, z)
ARM_OUT = (10.55, 2.9)        # dis pim
ARM_L = ARM_OUT[0] - ARM_IN[0]
SHOCK_TOP = (5.0, 10.3)       # kule uzerindeki ust baglanti (x, z)
SHOCK_BOT = (9.0, 3.35)       # salincak uzerindeki alt baglanti
ULINK_IN = (3.7, 7.25)
ULINK_OUT = (10.45, 7.15)
ALT_KULAK_Z = o.TUB_Z + .32         # alt panel (2 mm) + 1.2 mm gobek: insertli kulaklarin alt yuzu
PIL_S0 = 19.45                # pilin on yuzu: arkada ana disliye (s 33.65) 3 mm, onde direksiyon servosuna 8 mm
BATT = dict(x=(-7.0, -2.3), s=(PIL_S0, PIL_S0 + K['lipo'][1]), z=(o.TUB_TOP + 0.3, o.TUB_TOP + 0.3 + K['lipo'][2]))
ESC_C = (3.8, 23.6)
SERVO_C = (-3.3, 17.6)        # servo ENINE yatar (uzun kenari x boyunca): boyuna dururken arka kulagi pilin 5.3 mm icindeydi
XT_X, XT_Z = 9.0, 6.5         # pil XT60 soketi (giris karti): agiz arkaya bakar
P2_X = 7.15                   # anahtar -> dagitim guc yolu (sol yan korumanin ustu)
DIST = dict(x=(3.5, 7.6), s=(15.9, 18.3), z=2.9, kat=(4.4, 17.0), q=(6.4, 16.6))   # dagitim karti (ust yuz z)
HALL_Z = 3.75
SV1_Z = 3.6                   # direksiyon servosu kablo cikisi = sag yoldaki serit yuksekligi
XT_S = 31.8                   # XT60 + anahtar braketi (sol kapagin arkasi)
CORNERS = (('FL', 1, True), ('FR', -1, True), ('RL', 1, False), ('RR', -1, False))


def pil_yolu():
    """Gunluk pil cikisi (yalniz orta kaput acik): ONU once kalkar, arka-ust kenari ana disliye degmeden one kayar, 50 derecede
    kendi ekseninde one-yukari cekilir. Doner: anchors.json -> pil_cikis_yolu. Takma ayni yolun tersi.
    Bicim montaj_kilavuz.yol_coz ile ayni: [{d, eksen, aci, merkez}], oturus pozundan disari dogru."""
    (x0, x1), (s0, s1), (z0, z1) = BATT['x'], BATT['s'], BATT['z']
    xm, h = (x0 + x1) / 2, z1 - z0
    son = 50.0
    poz = [dict(aci=0.0, p=[xm, s1, z0])]
    for a_ in (3, 6, 10, 15, 20, 25, 30, 35, 40, 45, son):                      # kaldirma: arka-ust kose s1 - 1 mm'de kalir
        t = math.radians(a_)
        poz.append(dict(aci=float(a_), p=[xm, s1 - .1 - h * math.sin(t), z0 + min(.25, .05 * a_)]))
    t = math.radians(son)
    ps, pz = poz[-1]['p'][1:]
    for k in range(1, 9):                                                      # cekme: 50 derece egik eksen boyunca 16 cm
        poz.append(dict(aci=son, p=[xm, ps - 2.0 * k * math.cos(t), pz + 2.0 * k * math.sin(t)]))
    p0 = [round(c, 3) for c in poz[0]['p']]
    poz = [dict(d=[round(a - b, 3) for a, b in zip(q['p'], p0)], eksen=[1, 0, 0], aci=round(-q['aci'], 1), merkez=p0) for q in poz]
    return dict(kontrol=dict(hood_mid=1.0), dugum=['battery_lipo', 'pil_kayis'], esnek=['kb_pil_', 'fis_pil_', 'klips_pil_'], pozlar=poz,
                once=['J_BAT', 'J_BAL', 'J_NTC'], tutma=dict(kayis_ucu=[round(xm - .4, 3), s0, 8.8], yon=[0, -.64, .77]),
                birim='cm, derece', eksen_takimi='model (x sol +, s burundan kuyruga, z yukari); Blender y = s - 28.8, donus yonu ayni (sag el)',
                not_='Oturus pozundan disari dogru. Parca merkez cevresinde eksen ekseninde aci derece doner, sonra d kadar otelenir: T(d) @ T(merkez) @ R(eksen, aci) @ T(-merkez). '
                     'Eksi aci = on uc (burun tarafi) yukari. kontrol = acik kapak; once = once cekilecek fisler. Pil kayisin sari dilinden tutulup onu kaldirilir.')


def axle_s(front):
    return o.FRONT_AXLE_S if front else o.REAR_AXLE_S


def tower_s(front):
    return axle_s(front) + (-TOWER_OFF if front else TOWER_OFF)


def pivots(name, sg, front):
    """Bir kosenin rig noktalari (dunya, serbest konum)."""
    s = axle_s(front)
    ds = -1.0 if front else 1.0
    return dict(
        wheel=Q(sg * o.WHEEL_X, s, o.WHEEL_R),
        kingpin=Q(sg * o.KINGPIN_X, s, o.WHEEL_R),
        arm_in=Q(sg * ARM_IN[0], s, ARM_IN[1]),
        arm_out=Q(sg * ARM_OUT[0], s, ARM_OUT[1]),
        shock_top=Q(sg * SHOCK_TOP[0], tower_s(front) - ds * 0.55, SHOCK_TOP[1]),
        shock_bot=Q(sg * SHOCK_BOT[0], s + ds * 1.25, SHOCK_BOT[1]),
        ulink_in=Q(sg * ULINK_IN[0], s - ds * 0.9, ULINK_IN[1]),
        ulink_out=Q(sg * ULINK_OUT[0], s - ds * 0.9, ULINK_OUT[1]),
        bone_in=Q(sg * 3.35, s, SH),
        bone_out=Q(sg * 10.2, s, o.WHEEL_R),
        tie_in=Q(sg * 2.9, s + 3.1, 5.3),
        tie_out=Q(sg * 10.1, s + 2.2, 5.3),
    )


def build_wheel(name, coll):
    """100 x 43 mm GT teker: dusuk profil lastik, koyu turbin jant, ince parlak dudak, 17 mm somun. Eksen X, dis yuz +X."""
    h = o.WHEEL_W / 2.0
    R = o.WHEEL_R
    rr_ = 3.85                                            # jant yaricapi
    prof = [  # (yaricap, eksenel konum, malzeme 0 lastik / 1 jant / 2 dudak, dis blok mu)
        (0.0, -h + .8, 1, 0), (rr_ - .1, -h + .8, 1, 0), (rr_, -h, 0, 0), (R - .55, -h, 0, 0), (R, -h + .5, 0, 1),
        (R, -.95, 0, 1), (R - .14, -.9, 0, 0), (R - .14, -.72, 0, 0), (R, -.66, 0, 1), (R, .66, 0, 1),
        (R - .14, .72, 0, 0), (R - .14, .9, 0, 0), (R, .95, 0, 1), (R, h - .5, 0, 1), (R - .5, h, 0, 0),
        (rr_ + .08, h, 0, 0), (rr_ + .02, h - .07, 2, 0), (rr_ - .14, h - .07, 2, 0), (rr_ - .2, h - .32, 1, 0),
        (rr_ - .45, h - .8, 1, 0), (1.45, h - 1.0, 1, 0), (1.35, h - .5, 1, 0), (0.7, h - .5, 1, 0), (0.0, h - .5, 1, 0)]
    seg = 84
    bm = bmesh.new()
    cols = []
    for k in range(seg):
        a = 2 * math.pi * k / seg
        col = []
        for r, x, _, blk in prof:
            rr = r - (0.10 if (blk and k % 3 == 2) else 0.0)
            col.append(None if r == 0.0 else bm.verts.new((x, rr * math.cos(a), rr * math.sin(a))))
        cols.append(col)
    c_in = bm.verts.new((prof[0][1], 0, 0))
    c_out = bm.verts.new((prof[-1][1], 0, 0))
    for k in range(seg):
        c0, c1 = cols[k], cols[(k + 1) % seg]
        for i in range(len(prof) - 1):
            a0, a1 = (c0[i], c0[i + 1]), (c1[i], c1[i + 1])
            if a0[0] is None:
                f = bm.faces.new((c_in, a1[1], a0[1]))
            elif a0[1] is None:
                f = bm.faces.new((a0[0], a1[0], c_out))
            else:
                f = bm.faces.new((a0[0], a1[0], a1[1], a0[1]))
            f.material_index = prof[i + 1][2]
            f.smooth = not (prof[i][3] or prof[i + 1][3])
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.link_faces[0].normal.angle(e.link_faces[1].normal, 0) > math.radians(28):
            e.smooth = False
    for k in range(10):                                   # turbin kanatlari
        a = 2 * math.pi * k / 10
        Rm = Matrix.Rotation(a, 4, 'X') @ Matrix.Translation((h - .7, 0, 2.45)) @ Matrix.Rotation(0.5, 4, 'X') \
            @ Matrix.Diagonal((0.4, 0.24, 2.2, 1))
        r = bmesh.ops.create_cube(bm, size=1.0, matrix=Rm)
        for v in r['verts']:
            for f in v.link_faces:
                f.material_index = 1
    r = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.98, radius2=0.98, depth=0.5,     # 17 mm somun
                              matrix=Matrix.Translation((h - .3, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, 'Y'))
    for v in r['verts']:
        for f in v.link_faces:
            f.material_index = 2
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in ('tire', 'rim', 'rim_lip'):
        me.materials.append(o.mat(m))
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def diff_case(coll, name, front):
    s_c = axle_s(front)
    dr = 1 if front else -1          # saft girisi yonu (merkeze dogru)
    g = G(name, coll)
    g.box(Q(0, s_c, 3.55), (6.0, 4.6, 4.1), 'plastic')
    g.cyl(Q(0, s_c, SH), 2.35, 5.0, 'plastic', d=X, seg=28)                    # diferansiyel yuvasi
    g.cyl(Q(0, s_c + dr * 2.6, SH), 1.25, 1.6, 'plastic', d=Y, seg=20)         # konik disli burnu
    g.cyl(Q(0, s_c + dr * 3.5, SH), .55, .5, 'steel', d=Y, seg=14)             # giris kabi
    g.box(Q(0, s_c, 5.72), (5.4, 3.9, .3), 'plastic2')                         # ust kapak
    for sx in (-2.2, 2.2):
        for sy in (-1.5, 1.5):
            g.cyl(Q(sx, s_c + sy, 5.92), .2, .12, 'steel', seg=8)
    for sg in (1, -1):
        g.cyl(Q(sg * 2.95, s_c, SH), .7, 1.0, 'steel', d=X, seg=16)            # cikis kaplari
        zb_ = 2.53 if front else 2.80
        g.box(Q(sg * 3.2, s_c, (1.5 + zb_) / 2), (1.1, 5.6, zb_ - 1.5), 'alu')                  # salincak mesnet bloklari
        g.rod(Q(sg * ARM_IN[0], s_c - 2.9, ARM_IN[1]), Q(sg * ARM_IN[0], s_c + 2.9, ARM_IN[1]), .16, 'steel')   # mentese pimi
        g.box(Q(sg * 3.5, s_c - dr * 0.9, 7.0), (0.9, 0.7, 1.4), 'plastic')    # ust rot mesnedi
    zm_ = 2.53 if front else 3.10                                              # onde: on tasiyici tablasinin (alt yuzu 2.64) altinda biter
    g.box(Q(0, s_c - dr * 2.6, (1.5 + zm_) / 2), (6.6, 0.7, zm_ - 1.5), 'plastic')               # tampon mesnedi
    return g.done()


def tower(coll, name, front):
    s = tower_s(front)
    g = G(name, coll)
    pts = [(-2.4, 5.4), (2.4, 5.4), (5.9, 8.9), (5.9, 10.85), (4.3, 10.85), (2.2, 9.3), (-2.2, 9.3),
           (-4.3, 10.85), (-5.9, 10.85), (-5.9, 8.9)]
    g.prism(pts, s - o.HL - .2, s - o.HL + .2, 'carbon', plane='xz')
    for sg in (1, -1):
        for dz, dx in ((10.3, 5.0), (9.75, 5.45), (9.75, 4.45)):               # amortisor konum delikleri
            g.cyl(Q(sg * dx, s, dz), .16, .46, 'steel', d=Y, seg=8)
        g.cyl(Q(sg * 1.6, s, 6.0), .22, .5, 'steel', d=Y, seg=8)
        g.box(Q(sg * 1.6, s + (.55 if front else -.55), 5.6), (1.0, .9, 1.6), 'plastic')   # kule ayagi
    return g.done()


def arm(coll, name, sg, front):
    s_c = axle_s(front)
    g = G(name, coll)
    y0 = s_c - o.HL
    pts = [(sg * 3.62, y0 - 2.7), (sg * 3.62, y0 + 2.7), (sg * 6.5, y0 + 1.9), (sg * 10.9, y0 + 1.15),
           (sg * 10.9, y0 - 1.15), (sg * 6.5, y0 - 1.9)]
    if sg < 0:
        pts = pts[::-1]
    # egik salincak: ic uc ARM_IN, dis uc ARM_OUT yuksekliginde
    lo, hi = [], []
    for x, y in pts:
        t = (abs(x) - ARM_IN[0]) / ARM_L
        zc = ARM_IN[1] + (ARM_OUT[1] - ARM_IN[1]) * t
        lo.append(Vector((x, y, zc - .32)))
        hi.append(Vector((x, y, zc + .32)))
    g.loft(lo, hi, 'plastic')
    for (x0, x1), w in (((4.3, 6.2), 1.5), ((7.0, 8.2), 1.0)):                 # agirlik azaltma cepleri (ustte koyu)
        t = ((x0 + x1) / 2 - ARM_IN[0]) / ARM_L
        zc = ARM_IN[1] + (ARM_OUT[1] - ARM_IN[1]) * t
        g.box(Q(sg * (x0 + x1) / 2, s_c, zc + .31), (x1 - x0, 2 * w, .06), 'plastic2')
    g.rod(Q(sg * ARM_OUT[0], s_c - 1.5, ARM_OUT[1]), Q(sg * ARM_OUT[0], s_c + 1.5, ARM_OUT[1]), .15, 'steel')   # dis pim
    p = pivots(name, sg, front)['shock_bot']
    g.cyl(p - Z * .35, .45, .5, 'plastic', d=Z, seg=10)                         # amortisor alt mesnedi
    return g.done()


def upright(coll, name, sg, front):
    """Tasiyici (C hub / arka hub): duseyde tekerle birlikte hareket eder."""
    s_c = axle_s(front)
    g = G(name, coll)
    x = sg * 10.55
    if front:                                                                  # C tasiyici: ince govde + ust/alt kulak, mafsal arada doner
        g.box(Q(sg * 9.55, s_c, 5.0), (.4, 2.6, 4.9), 'plastic')
        g.box(Q(sg * 10.4, s_c, 7.12), (2.1, 2.2, .5), 'plastic')
        g.box(Q(sg * 10.4, s_c, 2.9), (2.1, 2.6, .6), 'plastic')
    else:
        g.box(Q(x, s_c, 5.0), (1.0, 2.6, 4.9), 'plastic')
        g.box(Q(x, s_c, 2.9), (1.2, 3.0, .9), 'plastic')
    g.box(Q(sg * 10.45, s_c - (.9 if front else -.9), 7.2), (1.0, 1.0, .7), 'plastic')    # ust rot kulagi
    if front:
        g.rod(Q(sg * o.KINGPIN_X, s_c, 2.7), Q(sg * o.KINGPIN_X, s_c, 7.4), .17, 'steel')  # kingpin
    else:
        g.cyl(Q(sg * 10.9, s_c, o.WHEEL_R), 1.1, 1.3, 'alu', d=X, seg=20)                  # rulman yuvasi
        g.rod(Q(sg * 10.2, s_c, o.WHEEL_R), Q(sg * 12.75, s_c, o.WHEEL_R), .4, 'steel')    # aks
        g.cyl(Q(sg * 11.95, s_c, o.WHEEL_R), .98, .7, 'red_alu', d=X, seg=6)               # 17 mm alti kose
    return g.done()


def knuckle(coll, name, sg):
    """On direksiyon mafsali: kingpin etrafinda doner."""
    s_c = o.FRONT_AXLE_S
    g = G(name, coll)
    g.box(Q(sg * 11.05, s_c, o.WHEEL_R), (0.9, 2.0, 3.3), 'alu')
    g.cyl(Q(sg * 11.3, s_c, o.WHEEL_R), 1.05, 1.1, 'alu', d=X, seg=20)
    g.rod(Q(sg * 10.3, s_c, o.WHEEL_R), Q(sg * 12.75, s_c, o.WHEEL_R), .4, 'steel')
    g.cyl(Q(sg * 11.95, s_c, o.WHEEL_R), .98, .7, 'red_alu', d=X, seg=6)
    p = pivots(name, sg, True)['tie_out']
    g.bar(Q(sg * 10.9, s_c + .6, 5.3), p, .7, .4, 'alu')                        # direksiyon kolu
    g.cyl(p, .3, .5, 'plastic2', seg=10)
    return g.done()


def link(coll, name, a, b, r, m, ends='plastic2', end_r=None):
    """a -> b arasi cubuk (rot, CVD mili): a ucunda izleme pivotu."""
    g = G(name, coll)
    g.rod(a, b, r, m, seg=10)
    er = end_r or r * 2.2
    d = (b - a).normalized()
    for p in (a + d * er * .4, b - d * er * .4):
        g.cyl(p, er, er * 1.6, ends, d=d, seg=12)
    return g.done()


def shock(coll, nm, sg, front):
    pv = pivots(nm, sg, front)
    top, bot = pv['shock_top'], pv['shock_bot']
    ax = (bot - top).normalized()
    L = (bot - top).length
    rb = K['shock_bore'] / 2
    g = G("shockb_" + nm, coll)                                                # govde: kapak, silindir, ust tabla, yay
    g.cyl(top, .34, .7, 'plastic2', d=Y, seg=10)
    g.rod(top + ax * .25, top + ax * 1.0, rb + .1, 'blue_alu', seg=16)
    g.rod(top + ax * 1.0, top + ax * 4.6, rb, 'blue_alu', seg=16)
    g.cyl(top + ax * 1.55, 1.12, .22, 'blue_alu', d=ax, seg=18)                # ayarli yay tablasi
    g.done()
    g = G("spring_" + nm, coll)                                                # yay: rig iki tabla arasinda sikistirir
    n = 9
    for i in range(n):
        g.cyl(top + ax * (1.85 + (L - 3.35) * i / (n - 1)), 1.0, .14, 'spring', d=ax, seg=18)
    g.done()
    g = G("shockr_" + nm, coll)                                                # mil + alt goz + alt tabla
    g.rod(top + ax * 3.6, bot - ax * .5, .16, 'steel', seg=8)
    g.cyl(bot - ax * 1.25, 1.1, .2, 'plastic2', d=ax, seg=18)
    g.rod(bot - ax * 1.15, bot - ax * .3, .32, 'plastic2', seg=10)
    g.cyl(bot, .34, .7, 'plastic2', d=Y, seg=10)
    g.done()


def build(coll):
    A = {}
    SK = demet.yeni_kayit()
    moduller.sifirla()
    HLs = o.HL
    # ---------------- sasi plakasi + yan korumalar ----------------
    g = G("chassis_plate", coll)
    hw = K['plate_hw']
    out = [(-3.2, 7.4), (3.2, 7.4), (3.2, 14.9), (hw, 18.0), (hw, 42.0), (3.5, 43.6), (3.5, 50.6),
           (-3.5, 50.6), (-3.5, 43.6), (-hw, 42.0), (-hw, 18.0), (-3.2, 14.9)]
    g.prism([(x, s - HLs) for x, s in out], o.TUB_Z, o.TUB_TOP, 'can')
    for s in (20.5, 26.5, 32.5, 38.5):                                          # havsa vida baslari (alt yuz ayrintisi ustten de okunur)
        for sx in (-5.6, 5.6):
            g.cyl(Q(sx, s, o.TUB_TOP + .02), .22, .06, 'steel', seg=8)
    g.done()
    g = G("side_guards", coll)
    for sg in (1, -1):
        gp = [(sg * (hw - .1), 18.4), (sg * K['guard_hw'], 19.8), (sg * K['guard_hw'], 40.6), (sg * (hw - .1), 41.8)]
        g.prism([(x, s - HLs) for x, s in (gp if sg > 0 else gp[::-1])], o.TUB_Z + .05, o.TUB_TOP + .25, 'plastic')
        g.bar(Q(sg * (K['guard_hw'] - .1), 19.8, o.TUB_TOP + .8), Q(sg * (K['guard_hw'] - .1), 40.6, o.TUB_TOP + .8), .2, 1.4, 'plastic')
        for s in (21.4, 30.2, 39.6):                                            # alt panelin ic kenari buraya vidalanir (insertli kulak, panelin ustunde)
            a_, b_ = sorted((sg * 7.42, sg * 8.82))
            alt_taban.levha(g, alt_taban.dik(a_, b_, s - HLs - .4, s - HLs + .4), [alt_taban.daire(sg * 8.4, s - HLs, .21)], ALT_KULAK_Z, ALT_KULAK_Z + .5, 'plastic')
            alt_taban.levha(g, alt_taban.daire(sg * 8.4, s - HLs, .215), [alt_taban.daire(sg * 8.4, s - HLs, .165)], ALT_KULAK_Z, ALT_KULAK_Z + .42, 'brass')
            A.setdefault('alt_kulak', []).append(dict(panel='orta_L' if sg > 0 else 'orta_R', karsi='side_guards', p=[sg * 8.4, s, ALT_KULAK_Z]))
    g.done()

    diff_case(coll, "diff_front", True)
    diff_case(coll, "diff_rear", False)
    tower(coll, "shock_tower_F", True)
    tower(coll, "shock_tower_R", False)

    # ---------------- orta diferansiyel, ana disli, saftlar ----------------
    g = G("center_diff", coll)
    g.cyl(Q(0, SPUR_S - 1.9, CZ), 1.55, 2.9, 'plastic', d=Y, seg=24)            # diferansiyel govdesi
    g.cyl(Q(0, SPUR_S, CZ), 2.35, .7, 'plastic2', d=Y, seg=46)                  # 46T ana disli (modul 1)
    for k in range(46):
        a = 2 * math.pi * k / 46
        g.box(Q(2.42 * math.cos(a), SPUR_S, CZ + 2.42 * math.sin(a)), (.17, .7, .16), 'plastic2', rot=Matrix.Rotation(-a, 3, 'Y'))
    for s, xa, xb in ((SPUR_S - 3.9, -1.95, 2.1), (SPUR_S + 1.0, -2.1, 1.0)):    # yatak ayaklari + ust plaka: on ayak pil yolundan, arka ayak motor govdesinden (x 1.08) uzak
        g.box(Q((xa + xb) / 2, s, (o.TUB_TOP + CZ + 1.3) / 2), (xb - xa, .5, CZ + 1.3 - o.TUB_TOP), 'alu')
        g.cyl(Q(0, s, CZ), .75, .6, 'steel', d=Y, seg=16)
    g.box(Q(0, SPUR_S - 1.45, CZ + 2.55), (3.2, 5.6, .25), 'carbon')
    for sx, s in ((-1.35, SPUR_S - 3.9), (1.35, SPUR_S - 3.9), (-1.35, SPUR_S + 1.0), (.75, SPUR_S + 1.0)):
        g.rod(Q(sx, s, CZ + 1.3), Q(sx, s, CZ + 2.45), .22, 'alu', seg=8)
    g.done()
    g = G("center_shafts", coll)
    for a, b in ((Q(0, o.FRONT_AXLE_S + 3.75, SH), Q(0, SPUR_S - 4.3, CZ)), (Q(0, SPUR_S + 1.4, CZ), Q(0, o.REAR_AXLE_S - 3.75, SH))):
        g.rod(a, b, .3, 'alu', seg=12)
        d = (b - a).normalized()
        for p in (a + d * .5, b - d * .5):
            g.cyl(p, .58, 1.1, 'steel', d=d, seg=12)
    g.done()

    # ---------------- motor ----------------
    g = G("motor_4074", coll)
    md, ml = K['motor']
    m0 = SPUR_S + 0.70                                                           # motor plakasinin arka yuzu
    g.cyl(Q(MOTOR_X, m0 + ml / 2, CZ), md / 2, ml, 'can', d=Y, seg=36)
    for i in range(12):                                                         # sogutma kanatlari
        g.cyl(Q(MOTOR_X, m0 + 1.2 + .42 * i, CZ), md / 2 + .12, .16, 'can', d=Y, seg=36)
    g.cyl(Q(MOTOR_X, m0 + ml + .12, CZ), md / 2 - .25, .25, 'red_alu', d=Y, seg=30)
    g.rod(Q(MOTOR_X, m0, CZ), Q(MOTOR_X, SPUR_S - .45, CZ), .25, 'steel', seg=8)
    g.cyl(Q(MOTOR_X - .02, SPUR_S, CZ), .82, .75, 'steel', d=Y, seg=16)          # 16T pinyon
    g.box(Q(MOTOR_X - .3, m0 - .15, CZ - .15), (5.6, .30, 5.0), 'alu')           # motor plakasi 3 mm: ana dislinin arkasinda
    g.box(Q((1.12 + 5.7) / 2, m0 + 1.0, o.TUB_TOP + .3), (5.7 - 1.12, 2.0, .6), 'alu')      # kizakli taban
    # 3 faz ucu: arka kapagin sol yaninda terminal blogu; teller one dogru (motor yolu) lehimlenir
    ts = m0 + ml - 1.0
    g.box(Q(MOTOR_X + md / 2 + .52, ts + .45, CZ - .2), (1.15, .9, 2.0), 'plastic2')
    for i, dz in enumerate(MOTOR_TAB_DZ):
        g.box(Q(MOTOR_LANE_X - .1, ts + .3, CZ + dz), (.75, .6, .12), 'gold')
        soket(g, 'motor_tab%d' % i, 'lehim', Q(MOTOR_LANE_X, ts, CZ + dz), -Y, Z, ciz=False)
        A['motor_tab%d' % i] = Q(MOTOR_LANE_X, ts, CZ + dz)
    g.done()

    # ---------------- suspansiyon: her kose ----------------
    for nm, sg, front in CORNERS:
        pv = pivots(nm, sg, front)
        arm(coll, "arm_" + nm, sg, front)
        upright(coll, "upright_" + nm, sg, front)
        if front:
            knuckle(coll, "knuckle_" + nm, sg)
            link(coll, "tierod_" + nm, pv['tie_in'], pv['tie_out'], .15, 'steel', end_r=.32)
        link(coll, "ulink_" + nm, pv['ulink_in'], pv['ulink_out'], .17, 'steel', end_r=.4)
        link(coll, "dogbone_" + nm, pv['bone_in'], pv['bone_out'], .24, 'steel', ends='steel', end_r=.55)
        shock(coll, nm, sg, front)

    # ---------------- direksiyon: servo + cift kol + ackermann plakasi ----------------
    g = G("steering", coll)
    sw, sl, sh_ = K['servo']
    sx_, ss_ = SERVO_C
    zc = o.TUB_TOP + .5 + sh_ / 2
    g.box(Q(sx_, ss_, zc), (sw, sl, sh_), 'plastic')                            # servo: uzun kenari x boyunca, mil ucu eksene yakin
    g.box(Q(sx_, ss_, zc + .95), (sw + 1.4, sl - .05, .25), 'plastic')           # kulaklar
    g.box(Q(sx_, ss_, zc + sh_ / 2 + .01), (sw - .3, sl - .2, .02), 'label_w')
    for dx in (-sw / 2 - .45, sw / 2 + .45):
        g.rod(Q(sx_ + dx, ss_, o.TUB_TOP), Q(sx_ + dx, ss_, zc + .82), .3, 'alu', seg=8)     # servo direkleri
    hz = zc + sh_ / 2 + .45
    hp = Q(sx_ + 1.0, ss_, hz)
    ht = Q(sx_ - .1, ss_, hz)                                                   # kol ucu: rot dis kola duz (s boyunca) gider
    g.cyl(hp - Z * .22, .3, .45, 'brass', seg=12)
    g.cyl(hp, .7, .3, 'alu', seg=18)                                            # servo kolu
    g.bar(hp, ht, .7, .26, 'alu')
    for sx in (-2.1, 2.1):                                                      # cift kol (bellcrank) direkleri
        g.rod(Q(sx, 15.7, o.TUB_TOP), Q(sx, 15.7, 5.3), .3, 'alu', seg=10)
        g.cyl(Q(sx, 15.7, 5.3), .6, .5, 'plastic', seg=14)
        g.bar(Q(sx, 15.7, 5.3), Q(sx * 1.38, 15.7, 5.3), .7, .4, 'plastic')
        g.bar(Q(sx, 15.7, 5.3), Q(sx, 14.6, 5.3), .7, .4, 'plastic')
    g.bar(Q(-2.3, 14.6, 5.55), Q(2.3, 14.6, 5.55), .8, .2, 'alu')                # ackermann plakasi
    g.rod(ht, Q(-2.9, 15.75, 5.55), .14, 'steel', seg=8)                          # servo rotu -> cift kolun dis ucu
    g.done()
    A['servo_lead'] = Q(sx_ + sw / 2 - .35, ss_ + sl / 2 + .1, SV1_Z)            # kablo arkaya, pil ile orta saftin ARASINDAN gider (pilin ustunden gecmez)
    soket(g, 'servo_lead', 'lehim', A['servo_lead'], Y, Z, ciz=False)

    # ---------------- on tampon + govde direkleri ----------------
    g = G("bumper_front", coll)
    g.prism([(x, s - HLs) for x, s in ((-5.6, 6.4), (5.6, 6.4), (4.2, 8.6), (-4.2, 8.6))], o.TUB_Z, o.TUB_Z + .4, 'plastic')
    for sg in (1, -1):                                                          # burun panelinin on koseleri: tampondan one-disa uzanan insertli kollar
        g.bar(Q(sg * 5.0, 6.0, ALT_KULAK_Z + .25), Q(sg * 6.95, 4.75, ALT_KULAK_Z + .25), .6, .5, 'plastic')
        alt_taban.levha(g, alt_taban.daire(sg * 7.2, 4.5 - HLs, .42), [alt_taban.daire(sg * 7.2, 4.5 - HLs, .21)], ALT_KULAK_Z, ALT_KULAK_Z + .5, 'plastic')
        alt_taban.levha(g, alt_taban.daire(sg * 7.2, 4.5 - HLs, .215), [alt_taban.daire(sg * 7.2, 4.5 - HLs, .165)], ALT_KULAK_Z, ALT_KULAK_Z + .42, 'brass')
        A.setdefault('alt_kulak', []).append(dict(panel='burun', karsi='bumper_front', p=[sg * 7.2, 4.5, ALT_KULAK_Z]))
    g.done()
    for i, (x, s) in enumerate(o.POSTS):
        g = G("body_post_%d" % i, coll)
        base = 5.87
        tip = 10.25 if i < 2 else 10.556                                        # direk iskelet dugumunun (T1 / T3) altinda biter
        if i < 2:
            g.cyl(Q(x, s, base - .06), .6, .12, 'plastic2', seg=12)              # taban difin ustune oturur
        g.rod(Q(x, s, base), Q(x, s, tip), .3, 'plastic2', seg=12)
        g.cyl(Q(x, s, base + .2), .6, .4, 'plastic2', seg=12)
        g.cyl(Q(x, s, tip - .25), .2, .5, 'brass', seg=10)                     # M3 pirinc gomme somun: iskelet buraya vidalanir
        g.done()

    # ---------------- pil + tabla + kayis ----------------
    g = G("battery_lipo", coll)
    bx, bs, bz = BATT['x'], BATT['s'], BATT['z']
    cen = Q((bx[0] + bx[1]) / 2, (bs[0] + bs[1]) / 2, (bz[0] + bz[1]) / 2)
    dz = (bz[1] - bz[0]) / 2
    g.box(cen, (bx[1] - bx[0], bs[1] - bs[0], bz[1] - bz[0]), 'lipo')
    g.box(cen + Z * (dz + .005), (3.6, 10.0, .02), 'label')
    g.box(cen + Z * (dz + .01) + Y * 2.0, (2.4, 1.4, .02), 'label_w')
    for sx in (-.9, .9):
        g.cyl(Q(cen.x + sx, bs[1], bz[1] - .9), .35, .16, 'gold', d=Y, seg=12)   # 5 mm fislerin yuzdeki halkasi (kablo kovanlardan cikar)
    g.box(Q(cen.x - 1.6, bs[1] + .12, bz[1] - .9), (.9, .25, .5), 'jst')              # denge fisi
    for x_, r_ in ((-5.3, .30), (-4.0, .22), (-3.2, .2)):                       # kablolarin paketten ciktigi kaucuk kovanlar (kablolar.py uclari s 33.75, z 5.0)
        g.cyl(Q(x_, (bs[1] + 33.74) / 2 - .05, 5.0), r_, 33.74 - bs[1] + .1, 'jst', d=Y, seg=10)
    A['batt_out'] = Q(cen.x, bs[1] + .3, bz[1] - .9)
    soket(g, 'batt_out', 'lehim', Q(cen.x, bs[1] + .3, bz[1] - .9), Y, Z, ciz=False)
    g.done()
    g = G("battery_tray", coll)
    for a_, b_, h_ in ((bs[0] - .3, bs[0] + 1.75, .22), (bs[0] + 1.75, bs[1] + .3, .3)):        # onde 0.8 mm alcak: cekme kayisinin pil altina donen ucu buraya oturur
        g.box(Q((-6.35 + bx[1] + .14) / 2, (a_ + b_) / 2, o.TUB_TOP + h_ / 2), (bx[1] + .14 + 6.35, b_ - a_, h_), 'plastic')      # yan korumanin (x -6.4) icinde kalir
    for s, zt in ((bs[0] - .3, .65), (bs[1] + .3, 1.3)):                          # on duvar alcak: on uc 7 mm kalkinca ustunden gecer
        g.box(Q(cen.x, s, o.TUB_TOP + .1 + zt / 2), (bx[1] - bx[0] + .5, .2, zt), 'plastic')
    g.box(Q(bx[1] + .105, 21.0, o.TUB_TOP + .45), (.07, 3.0, .7), 'plastic')       # ic konum dili yalniz onde: ilk kalkan uc burasi, arkada dar gecis bos kalir
    g.done()
    # ---------------- pil kayisi: pille BIRLIKTE cikar. Iki kemer (tablanin yan kancalarina cirt) + on yuzun altindan gecen
    # cekme kayisi; ucu kat levhasi agzindan yukari cikar, kaput acilinca ilk tutulan yer burasidir.
    g = G("pil_kayis", coll)
    kt = .06
    for s in (bs[0] + 3.0, bs[1] - 4.6):                                        # arka kemer orta diferansiyel yatagindan (s 29.85) once
        g.box(Q(cen.x, s, bz[1] + .03 + kt / 2), (bx[1] - bx[0] + 2 * kt, 2.0, kt), 'velcro')
        for xe in (bx[0] - kt / 2, bx[1] + kt / 2):
            g.box(Q(xe, s, (bz[0] + bz[1]) / 2 + .45), (kt, 2.0, bz[1] - bz[0] - .85), 'velcro')
    kx = cen.x - .4
    g.box(Q(kx, bs[0] - kt / 2, (bz[0] + 8.8) / 2), (2.0, kt, 8.8 - bz[0]), 'xt60')          # on yuz + cekme dili (sari: ilk bakista gorunur)
    g.box(Q(kx, bs[0] + .8, bz[0] - kt / 2 + .01), (2.0, 1.6, kt), 'xt60')                     # pilin altina donen 16 mm: kaldirma kuvvetini tasir
    g.cyl(Q(kx, bs[0] - kt / 2, 8.8), .16, 2.0, 'xt60', d=X, seg=10)                          # dilin ucu: parmak takilan kalin dikis
    g.done()
    moduller.tutucu('c_pil_kayis', 'gecme', 'pil_kayis', 'battery_lipo', (kx, bs[0] - .01, (bz[0] + bz[1]) / 2), (0, 1, 0), 'iki kemer pilin cevresinde, cekme dili on yuzde', 'tezgah')
    A['pil'] = dict(x=list(bx), s=list(bs), z=list(bz), kayis_ucu=[kx, bs[0], 8.8])

    # ---------------- ESC ----------------
    g = G("esc", coll)
    ew, el, eh = K['esc']
    eh -= 1.77                                                                # govde; 40,4 mm toplam boy: sogutucu (6,8 mm acikta) + 10 mm fan ustunde
    ec = Q(ESC_C[0], ESC_C[1], o.TUB_TOP + .2 + eh / 2)
    g.box(ec, (ew, el, eh), 'plastic2')
    for ds in (-1, 1):
        g.box(Q(ESC_C[0] - .3, ESC_C[1] + ds * (el / 2 - .9), o.TUB_TOP + .1), (ew - 1.2, 1.4, .2), 'velcro')      # cift tarafli bant: 2 mm
    g.box(ec + Z * (eh / 2 + .06), (ew - .5, el - .6, .12), 'alu')
    for i in range(10):
        g.box(ec + Z * (eh / 2 + .45) + X * (-2.0 + .44 * i), (.14, el - .8, .7), 'alu')      # sogutucu kanatlari
    g.box(ec + Z * (eh / 2 + 1.25), (3.0, 3.0, 1.0), 'chip')                                  # 30 mm fan
    g.cyl(ec + Z * (eh / 2 + 1.76), 1.3, .04, 'plastic2', seg=20)
    g.box(ec + X * (ew / 2 + .02), (.04, 3.2, 1.6), 'label')
    for dx in (-.9, .9):                                                        # kondansator blogu (on)
        g.cyl(ec - Y * (el / 2 + 1.1) + X * dx + Z * .2, .65, 2.0, 'cap', d=Y, seg=14)
    g.box(ec + Y * (el / 2 - .5) - X * (ew / 2 + .25), (.5, .9, .7), 'plastic')   # ayar dugmesi
    A['esc_pwr'] = ec - Y * (el / 2 + .2) + X * 2.4 - Z * .25      # iki ayri telin (eksenler +-3 mm) ikisi de kondansator kutusunun solunda kalir; GUC_JESC ile ayni x: U tek duzlemde
    for i in range(3):
        A['esc_motor%d' % i] = ec + Y * (el / 2 + .1) + X * (-.4 + 1.05 * i) + Z * .3
    soket(g, 'esc_pwr', 'lehim', A['esc_pwr'], -Y, Z, ciz=False)               # guc ve faz uclari ESC govdesinin kendi lehim pabuclari
    g.box(A['esc_pwr'] + Y * .12, (.9, .25, .3), 'alu')
    for i in range(3):
        soket(g, 'esc_motor%d' % i, 'lehim', A['esc_motor%d' % i], Y, Z, ciz=False)
        g.box(A['esc_motor%d' % i] - Y * .06, (.5, .14, .3), 'alu')
    g.done()
    A['esc_signal'] = ec + Y * (el / 2 - .3) - X * (ew / 2 - .12) + Z * (eh / 2)      # sag ust kenar, yukari cikar
    gs = G("esc_uclar", coll)
    soket(gs, 'esc_signal', 'lehim', A['esc_signal'], Z, Y, ciz=False)
    gs.box(A['esc_signal'] - Z * .1, (.3, .5, .2), 'chip')
    gs.done()

    # ---------------- GUC KARTI (3. tur): pil - ESC - motor arasindaki bosluga oturan brakette, 60 x 99 mm ----------------
    # XT60 pil girisi + denge + NTC kartin SAG ARKA kosesinde: kat levhasindaki pil agzinin cebine bakar, pil en son (govde
    # takiliyken) guverte / kaput acikligindan takilir. ESC gucu, ESC sinyali, direksiyon ve hall fisleri ON kenarda.
    # X0 (Mini-Fit BMI 2x12, disi) yukari bakar: iskelet inerken ANA KART'in altindaki erkek yari kor gecer.
    gx0, gx1 = tt.GUC['x']
    gs0, gs1 = tt.GUC['s']
    gz = tt.GUC['z']
    PB = 'petg_frame'
    g = G("guc_braket", coll)
    WX = (2.75, 6.15)
    for wx in WX:
        g.box(Q(wx, 29.8, (o.TUB_TOP + gz - .46) / 2), (.3, 6.8, gz - .46 - o.TUB_TOP), PB)          # iki dik duvar (aralari motor kablo kanali)
        if wx > 4:
            g.box(Q(wx + .5, 29.8, o.TUB_TOP + .15), (1.3, 6.8, .3), PB)                              # ayak
        else:                                                                                         # sol ayak orta diferansiyelin on yatagini (s 29.35-29.85) atlar
            for a_, b_ in ((26.4, 29.1), (30.45, 33.2)):
                g.box(Q(wx - .5, (a_ + b_) / 2, o.TUB_TOP + .15), (1.3, b_ - a_, .3), PB)
        g.box(Q(wx - (.55 if wx < 4 else -1.30), 34.9, gz - .48), (.5, 3.9, .16), PB)                # motorun ustune uzanan kol: kartin 2,4 mm altinda (motor flansi z 6.45: 0,5 mm pay)
    g.box(Q(6.45, 34.5, gz - .48), (2.2, .8, .16), PB)                                                # arka vidalarin koprusu
    FV = [(2.25, 26.85), (2.25, 32.6), (6.65, 26.9), (6.9, 32.75)]                                    # sasiye 4 x M3: tornavida tabladaki D6.8 deliklerden iner
    # tabla ortasi acik cerceve: X0, F1, F3 ve on fislerin lehim uclari (1,9 mm) ile alt yuzdeki parcalar icin (elektrik/yerlesim/yerlesim.py PENCERE ile ayni)
    DIS = [(1.7, 26.4), (7.7, 26.4), (7.7, 33.2), (5.35, 33.2), (5.35, 32.2), (5.95, 32.2), (5.95, 30.3), (7.5, 30.3), (7.5, 29.2), (5.95, 29.2), (5.95, 28.45), (7.05, 28.45), (7.05, 27.35),
           (5.95, 27.35), (5.95, 27.25), (2.45, 27.25), (2.45, 28.2), (2.95, 28.2), (2.95, 32.2), (4.1, 32.2), (4.1, 33.2), (1.7, 33.2)]
    PEN = [(1.85, 2.55, 28.35, 30.3), (1.85, 2.55, 31.8, 32.2), (6.35, 7.5, 31.8, 32.35)]
    alt_taban.levha(g, [(x_, s_ - HLs) for x_, s_ in DIS], [alt_taban.daire(vx, vs - HLs, .34) for vx, vs in FV] + [alt_taban.dik(a_, b_, c_ - HLs, d_ - HLs) for a_, b_, c_, d_ in PEN], gz - .46, gz - .30, PB)
    VG = [(2.1, 27.6), (7.38, 28.8), (5.75, 34.5), (7.2, 34.5), (3.6, 32.6), (6.1, 32.1)]              # arka iki vida fislerin ve ana sigortanin onunde: ustten acik
    for vx, vs in VG:
        g.cyl(Q(vx, vs, gz - .16 - .15), .3, .3, PB, seg=8)                                           # kart direkleri (alt bosluk 3 mm)
        g.cyl(Q(vx, vs, gz - .16 - .2), .2, .4, 'brass', seg=8)
    for px, ps in tt.X0_PIM:                                                                           # iki konik kilavuz pim (O5 mm), ucu tt.X0_PIM_UC
        xa = gx0 if px < gx0 else gx1
        g.box(Q((xa + px) / 2, ps, gz - (.21 if px < gx0 else .38)), (abs(px - xa) + .6, .9, .10 if px < gx0 else .14), PB)        # sol dil orta diferansiyelin ust plakasinin (z 6.78) ustunden gecer
        g.cyl(Q(px, ps, (gz - .3 + tt.X0_PIM_UC - .8) / 2), .25, tt.X0_PIM_UC - .8 - gz + .3, 'steel', seg=12)
        g.cyl(Q(px, ps, tt.X0_PIM_UC - .4), .25, .8, 'steel', seg=12, r2=.1)
    g.done()
    for i, (vx, vs) in enumerate(FV):
        tt.bagla(coll, 'v_gucb_%d' % (i + 1), 'guc_braket', 'chassis_plate', Q(vx, vs, o.TUB_TOP + .3), -Z, 'M3x8', 'tezgah', t=.3)
    g = G("guc_karti", coll)
    g.box(Q((gx0 + gx1) / 2, (gs0 + gs1) / 2, gz - .08), (gx1 - gx0, gs1 - gs0, .16), 'pcb_black')
    def kp(x, s_, w, l, h, m='chip'):
        g.box(Q(x, s_, gz + h / 2), (w, l, h), m)
    kp(5.62, 36.45, 4.1, 1.2, 1.0, 'fuse')                                   # F0: MIDI 60 A sigorta (M5 saplamali)
    # elektrik/yerlesim denemesinin 3 mm'den buyuk parcalari: (ad, x, s, en, boy, yukseklik, yuz 0 ust / 1 alt, malzeme)
    PAR = [('CB3', 2.96, 34.17, 0.84, 1.8, 0.82, 0, 'cap'), ('CB1', 6.3, 35.31, 1.8, 0.84, 0.82, 0, 'cap'), ('CB2', 4.4, 34.56, 1.8, 0.84, 0.82, 0, 'cap'),
           ('J_ESCSW', 5.84, 33.5, 0.59, 0.45, 0.5, 0, 'jst'), ('RS1', 5.61, 36.44, 1.02, 0.68, 0.1, 1, 'silver'), ('D1', 4.88, 35.46, 0.81, 0.62, 0.26, 0, 'chip'),
           ('Q22', 5.58, 30.56, 0.54, 0.62, 0.11, 1, 'chip'), ('Q11', 3.36, 30.4, 0.62, 0.54, 0.11, 1, 'chip'), ('Q12', 3.36, 31.1, 0.62, 0.54, 0.11, 1, 'chip'),
           ('Q24', 5.58, 31.34, 0.54, 0.62, 0.11, 1, 'chip'), ('Q21', 6.88, 29.61, 0.54, 0.62, 0.11, 1, 'chip'), ('Q23', 5.91, 32.8, 0.62, 0.54, 0.11, 0, 'chip'),
           ('L1', 2.83, 32.23, 0.75, 0.77, 0.7, 0, 'chip'), ('Q31', 5.58, 28.79, 0.62, 0.54, 0.11, 1, 'chip'), ('Q33', 3.85, 31.76, 0.62, 0.54, 0.11, 1, 'chip'),
           ('Q32', 6.5, 33.54, 0.62, 0.54, 0.11, 1, 'chip'), ('U9', 4.7, 34.2, 0.66, 0.51, 0.12, 1, 'chip'), ('K1', 4.7, 34.76, 0.7, 0.44, 0.23, 1, 'chip'),
           ('FB4', 2.7, 34.45, 0.32, 0.7, 0.27, 1, 'fuse'), ('RPD2', 6.3, 28.61, 0.7, 0.34, 0.08, 0, 'chip'), ('F4', 3.95, 31.02, 0.32, 0.7, 0.27, 1, 'fuse'),
           ('FB1', 3.1, 34.45, 0.32, 0.7, 0.27, 1, 'fuse'), ('FB2', 2.15, 33.0, 0.7, 0.32, 0.27, 0, 'fuse'), ('RPD1', 6.33, 28.61, 0.7, 0.34, 0.08, 1, 'chip'),
           ('FB3', 2.1, 32.4, 0.32, 0.7, 0.27, 0, 'fuse'), ('PTC1', 7.33, 28.15, 0.35, 0.5, 0.1, 0, 'chip'), ('U6', 2.85, 33.02, 0.51, 0.31, 0.11, 0, 'chip'),
           ('DC', 3.26, 31.77, 0.39, 0.56, 0.25, 1, 'chip'), ('DV', 2.2, 30.04, 0.56, 0.39, 0.25, 1, 'chip'), ('U8', 3.3, 33.42, 0.51, 0.31, 0.11, 1, 'chip'),
           ('CO1', 3.49, 32.06, 0.38, 0.28, 0.27, 0, 'chip'), ('U1', 5.6, 35.83, 0.51, 0.31, 0.11, 1, 'chip'), ('CV', 3.94, 30.39, 0.28, 0.38, 0.27, 1, 'chip'),
           ('CE2', 5.26, 27.84, 0.38, 0.28, 0.27, 1, 'chip'), ('CO3', 3.61, 33.19, 0.28, 0.38, 0.27, 0, 'chip'), ('U5', 2.81, 32.21, 0.29, 0.39, 0.1, 1, 'chip'),
           ('CE1', 7.34, 27.66, 0.38, 0.28, 0.27, 0, 'chip'), ('U2', 5.4, 31.93, 0.3, 0.3, 0.11, 1, 'chip'), ('U3', 2.76, 30.41, 0.33, 0.33, 0.08, 1, 'chip'),
           ('CO2', 2.34, 29.56, 0.28, 0.38, 0.27, 1, 'chip'), ('CI2', 3.24, 33.81, 0.38, 0.28, 0.27, 1, 'chip'), ('CP1', 6.39, 36.44, 0.28, 0.38, 0.27, 1, 'chip'),
           ('CO4', 2.34, 29.09, 0.28, 0.38, 0.27, 1, 'chip'), ('CP2', 6.14, 35.84, 0.38, 0.28, 0.27, 1, 'chip'), ('D2', 6.21, 33.96, 0.53, 0.29, 0.24, 0, 'chip'),
           ('U4', 5.7, 28.8, 0.3, 0.3, 0.11, 0, 'chip'), ('CI1', 3.61, 33.66, 0.28, 0.38, 0.27, 0, 'chip')]
    for _n, x_, s_, w_, l_, h_, yuz_, m_ in PAR:
        if _n[:2] == 'CB':                                                 # 470 uF yatik kapasitor
            g.cyl(Q(x_, s_, gz + .41), .4, max(w_, l_) - .3, m_, d=X if w_ > l_ else Y, seg=14)
        else:
            g.box(Q(x_, s_, gz + h_ / 2 if not yuz_ else gz - .16 - h_ / 2), (w_, l_, h_), m_)
    def yatik(x0_, x1_, sc, en, gov, kal, yon):                            # yatik bicak sigorta: yuva (yalitkan kapakli) + karta paralel govde
        g.box(Q((x0_ + x1_) / 2, sc, gz + .35), (x1_ - x0_, en, .7), 'plastic2')
        xg = x0_ if yon < 0 else x1_
        g.box(Q(xg + yon * gov / 2, sc, gz + .31), (gov, en - .16, kal), 'fuse')
    yatik(2.90, 3.90, 29.22, 2.07, 1.18, .51, -1)                          # F1: ATO 20 A + Keystone 3550 (6,2 mm) + kapak; govde ayrikken sola cekilir
    yatik(5.52, 6.52, 29.64, 1.25, .98, .38, 1)                            # F3: mini 5 A + Keystone 3549-2 (olcusu varsayim: 12,5 x 10 x 7 mm); saga cekilir
    x0c = Q(tt.X0['x'], tt.X0['s'], gz)
    fl, hd, dl, dw = tt.X0['flans'], tt.X0['h_disi'], tt.X0['disi_L'], tt.X0['disi_W']      # X0 disi yari (pil tarafi: korumali; erkek govde karta 1,4 mm yaklasir: ayak izinde, 59 x 15 mm, baska parca olmaz): flans + iki pim kanalli govde
    g.box(x0c + Z * (fl / 2), (.96, 5.76, fl), 'jst')
    for dx, w in ((-dw / 2 + .05, .1), (0, .1), (dw / 2 - .05, .1)):
        g.box(x0c + X * dx + Z * ((fl + hd) / 2), (w, dl, hd - fl), 'jst')
    for i in range(13):                                                    # devre aralari (4,2 mm adim)
        for dx in (-.225, .225):
            g.box(x0c + X * dx + Y * (.42 * (i - 6)) + Z * ((fl + hd) / 2), (.35, .08, hd - fl), 'jst')
    soket(g, 'GUC_JBAT', 'xt60', Q(gx0, 36.35, gz + .42), -X, Z)
    soket(g, 'GUC_JBAL', 'xh4', Q(gx0, 34.45, gz + .30), -X, Z)
    soket(g, 'GUC_JNTC', 'ph2', Q(gx0, 33.5, gz + .21), -X, Z)
    soket(g, 'GUC_JESC', 'xt60', Q(6.3, gs0, gz + .42), -Y, Z)
    soket(g, 'GUC_JESCS', 'ph3', Q(4.75, gs0, gz + .21), -Y, Z)
    soket(g, 'GUC_JHALL', 'xh3', Q(3.85, gs0, gz + .30), -Y, Z)
    soket(g, 'GUC_JSTEER', 'servo', Q(2.92, gs0 + .03, gz + .22), -Y, Z)
    g.done()
    for i, (vx, vs) in enumerate(VG):
        tt.bagla(coll, 'v_guc_%d' % (i + 1), 'guc_karti', 'guc_braket', Q(vx, vs, gz), -Z, 'M3x6', 'tezgah', t=.16)
    for i in range(4):                                                     # 4 govde diregi: iskelet buraya vidalanir (kayit iskelet.py'de)
        pass
    A['guc'] = dict(x=[gx0, gx1], s=[gs0, gs1], z=gz)

    # hall sensoru: orta diferansiyelin arka cikis kupasinda (miknatis kupada), sasiye sabit
    hp = Q(-.95, SPUR_S + 1.95, HALL_Z)
    A['hall'] = hp
    g = G("hall_sensor", coll)                                                 # A3144 + kupa miknatisi
    g.box(hp + X * .2, (.2, .45, .4), 'chip')
    g.box(hp - X * .1, (.4, .9, .5), 'plastic2')
    g.rod(hp - X * .1 - Z * .25, Vector((hp.x - .1, hp.y, o.TUB_TOP)), .16, 'plastic2', seg=6)
    g.cyl(Q(0, SPUR_S + 1.95, CZ + .6), .12, .2, 'magnet', d=Z, seg=8)
    soket(g, 'hall', 'lehim', hp - X * .3, -X, Z, ciz=False)
    g.done()

    # ---------------- tekerler ----------------
    for nm, sg, front in CORNERS:
        w = o.disari(build_wheel("wheel_" + nm, coll), 1000)
        w.matrix_world = o.wheel_pose(sg, axle_s(front))
    A['soketler'] = SK
    A['baglanti'] = moduller.kayit()
    o.anchors_save('sasi', A)
    o.anchors_save('pil_cikis_yolu', pil_yolu())
