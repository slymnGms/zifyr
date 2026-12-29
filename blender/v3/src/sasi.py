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
import json
import math
import os
from mathutils import Vector, Matrix
import ortak as o
import demet
import moduller
import tutucu as tt
import alt_taban
import kart_pcb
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
# Tekerin x'ine bagli dort olcu iz genisliginden turer: kit gelince yalniz ortak.KIT['track'] degisir (baski.md, 'Iz genisligi')
ARM_OUT = (round(o.KINGPIN_X - .45, 4), 2.9)        # dis pim
DK = o.KINGPIN_X - 11.0       # tasiyici / mafsal parcalari izle birlikte kayar
ARM_L = ARM_OUT[0] - ARM_IN[0]
SHOCK_TOP = (5.0, 10.3)       # kule uzerindeki ust baglanti (x, z)
SHOCK_BOT = (round(o.KINGPIN_X - 2.0, 4), 3.35)       # salincak uzerindeki alt baglanti
ULINK_IN = (3.7, 7.25)
ULINK_OUT = (round(o.KINGPIN_X - .55, 4), 7.15)
ALT_KULAK_Z = o.TUB_Z + .32         # alt panel (2 mm) + 1.2 mm gobek: insertli kulaklarin alt yuzu
PIL_S0 = 19.45                # pilin on yuzu: arkada ana disliye (s 33.65) 3 mm, onde direksiyon servosuna 8 mm
BATT = dict(x=(-7.0, -2.3), s=(PIL_S0, PIL_S0 + K['lipo'][1]), z=(o.TUB_TOP + 0.3, o.TUB_TOP + 0.3 + K['lipo'][2]))
ESC_C = (3.8, 23.6)
SERVO_C = (-3.3, 17.6)        # servo ENINE yatar (uzun kenari x boyunca): boyuna dururken arka kulagi pilin 5.3 mm icindeydi
XT_X, XT_Z = 9.0, 6.5         # pil XT60 soketi (giris karti): agiz arkaya bakar
P2_X = 7.15                   # anahtar -> dagitim guc yolu (sol yan korumanin ustu)
DIST = dict(x=(3.5, 7.6), s=(15.9, 18.3), z=2.9, kat=(4.4, 17.0), q=(6.4, 16.6))   # dagitim karti (ust yuz z)
HALL_X = -1.25                 # hall sensoru: yuzu eksenden 9,5 mm; miknatis kosesi 7,9 mm yaricapta doner (bosluk ~1,6 mm, makaronla ~1,1)
KART = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../elektrik/kicad/model.json')))      # guc kartinin gercek yerlesimi: elektrik/kicad/modele.py yazar (cm, x / s)
MOTK_K = kart_pcb.Kart('MOTOR')
MOTK = dict(x=8.55, s0=28.2, z0=3.4)                           # motor bolge karti (48 x 26 mm): guc_braket'in sol duvarinda dik; kart ekseni u = s, v = z, parca yuzu disa (+x). x: parca yuzu


def motor_karti(coll):
    """Motor bolge karti (elektrik/motor-karti-sema.md): ESC, hiz sensoru, motor ve ESC sicakligi; GUC KARTI'na tek kablo (K_MOTOR). Yeri ve govdeleri cizilmis karttan."""
    k = MOTK_K
    M = Matrix.Translation(Q(MOTK['x'], MOTK['s0'], MOTK['z0'])) @ Matrix((Y, Z, X)).transposed().to_4x4()
    g = G("motor_karti", coll, M)
    alt_taban.levha(g, alt_taban.dik(0, k.en / 10, 0, k.boy / 10), [alt_taban.daire(u / 10, v / 10, .135) for u, v in k.vida], -.16, 0, 'pcb_black')
    kart_pcb.ciz(g, k, lambda u, v: (u / 10, v / 10), soket, X, Y, Z)
    g.done()
    for i, (u, v) in enumerate(k.vida):
        tt.bagla(coll, 'v_motork_%d' % (i + 1), 'motor_karti', 'guc_braket', Q(MOTK['x'], MOTK['s0'] + u / 10, MOTK['z0'] + v / 10), -X, 'M2.5x6', 'tezgah', t=.16)
SV1_Z = 3.6                   # direksiyon servosu kablo cikisi = sag yoldaki serit yuksekligi
PIL_DIL = .30                 # besigin arka dili pilin arka yuzunden bu kadar geri uzar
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
    # once on mandal cozulur ve on uc kalkar (besik on duvari asana kadar yerinde doner), sonra one kayinca arka dil yuvasindan cikar
    for a_, k_, h_ in ((1.5, .04, 0), (2.2, .04, .005), (3, .10, .01), (4.5, .20, .04), (6, .31, .28 + PIL_DIL * .105)):
        poz.append(dict(aci=float(a_), p=[xm, s1 - k_, z0 + h_]))
    for a_ in (10, 15, 20, 25, 30, 35, 40, 45, son):                         # kaldirma: arka-ust kose s1 + 1,6 mm'de kalir (ana disliye 2,4 mm)
        t = math.radians(a_)
        poz.append(dict(aci=float(a_), p=[xm, s1 + .16 - h * math.sin(t), z0 + .28 + PIL_DIL * math.sin(t)]))
    t = math.radians(son)
    ps, pz = poz[-1]['p'][1:]
    for k in range(1, 9):                                                      # cekme: 50 derece egik eksen boyunca 16 cm
        poz.append(dict(aci=son, p=[xm, ps - 2.0 * k * math.cos(t), pz + 2.0 * k * math.sin(t)]))
    p0 = [round(c, 3) for c in poz[0]['p']]
    poz = [dict(d=[round(a - b, 3) for a, b in zip(q['p'], p0)], eksen=[1, 0, 0], aci=round(-q['aci'], 1), merkez=p0) for q in poz]
    return dict(kontrol=dict(hood_mid=1.0), dugum=['battery_lipo', 'pil_kayis', 'pil_besik', 'pil_mandal', 'pil_kilif'], yay=dict(parca='pil_mandal', karsi='battery_tray', aci=3.0), esnek=['kb_pil_', 'fis_pil_', 'klips_pil_'], pozlar=poz,
                once=['J_BAT', 'J_BAL', 'J_NTC'], tutma=dict(kayis_ucu=[round(xm, 3), round(s0 - .23, 3), 8.8], yon=[0, -.64, .77]),
                birim='cm, derece', eksen_takimi='model (x sol +, s burundan kuyruga, z yukari); Blender y = s - 28.8, donus yonu ayni (sag el)',
                not_='Oturus pozundan disari dogru. Parca merkez cevresinde eksen ekseninde aci derece doner, sonra d kadar otelenir: T(d) @ T(merkez) @ R(eksen, aci) @ T(-merkez). '
                     'Eksi aci = on uc (burun tarafi) yukari. kontrol = acik kapak; once = once cekilecek fisler. Pil iki sari koldan tutulur: kollar birbirine sikilinca on mandal cozulur, onu kaldirilir. yay = donus aci dereceye varana kadar esneyip gecen mandal cifti.')


MAN_X = -4.65                                     # on mandalin ortasi
DIL_X = (-6.30, -4.70)                            # arka dil: pilin ortasindan (x -4,65) disarida, ters takilamaz


def KEMER_S(bs):
    return bs[0] + 3.0, bs[1] - 4.6


def _yz(g, nokta, x0, x1, m):
    """(s, z) cokgeni x boyunca uzatilir."""
    a = [g.bm.verts.new(Q(x0, s, z)) for s, z in nokta]
    b = [g.bm.verts.new(Q(x1, s, z)) for s, z in nokta]
    n, mi = len(a), g.mi(m)
    y = [g.bm.faces.new(a[::-1]), g.bm.faces.new(b)] + [g.bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for i in range(n)]
    for f in y:
        f.material_index = mi
    bmesh.ops.recalc_face_normals(g.bm, faces=y)


def pil_besigi(coll, bx, bs, bz):
    """Tek baski PETG (STL'de iki nesne birlesir): taban + on plaka + arka dudak ve dil; on yuzde yayli mandal + sari kol."""
    x0, x1 = -6.33, bx[1] - .05                                              # yan korumanin (x -6,4, ust yuz z 1,75) icinde
    alt = o.TUB_TOP + .155                                                      # tablanin 0,05 mm ustu
    g = G("pil_besik", coll)
    ks = [c for s in KEMER_S(bs) for c in (s - 1.05, s + 1.05)]
    kenar = [bs[0] - .12, *ks, bs[1] + .08]
    prof = [(kenar[0], alt)]
    for a, b in zip(ks[::2], ks[1::2]):                                         # kemer oluklari: taban orada 0,3 mm daha ince degil, 0,7 mm yukarida
        prof += [(a, alt), (a, bz[0] - .03), (b, bz[0] - .03), (b, alt)]
    prof += [(kenar[-1], alt), (kenar[-1], bz[0] + .6), (bs[1], bz[0] + .6), (bs[1], bz[0]), (bs[0], bz[0]), (bs[0], bz[1] - .06), (kenar[0], bz[1] - .06)]
    _yz(g, prof, x0, x1, 'petg_frame')
    _yz(g, [(bs[1] + .02, alt + .04), (bs[1] + PIL_DIL - .06, alt + .04), (bs[1] + PIL_DIL, alt + .09), (bs[1] + PIL_DIL, alt + .24), (bs[1] + PIL_DIL - .05, alt + .275), (bs[1] + .02, alt + .275)], *DIL_X, 'petg_frame')
    g.done()
    g = G("pil_mandal", coll)
    # Kiskac: iki kol orta omurgaya 3,5 mm yuksek boyunla bagli. Ustte sikilinca (kol basina 2,5 mm) altta tirnaklar disari acilir (1,3 mm).
    # Pil ziplarsa dudak tirnagi asagi iter, boyun kolu ICERI dondurur: yuk altinda daha siki kapanir.
    ya, yb, uc = bs[0] - .32, bs[0] - .14, o.TUB_TOP + .43
    def kutu(xa, xb, za, zb, m='petg_frame', sa=ya, sb=yb):
        xa, xb = sorted((xa, xb))
        g.box(Q((xa + xb) / 2, (sa + sb) / 2, (za + zb) / 2), (xb - xa, sb - sa, zb - za), m)
    kutu(MAN_X - .30, MAN_X + .30, 3.4, 5.0, sb=bs[0] - .10)                       # omurga: on plakaya kaynar
    for sg in (1, -1):
        kutu(MAN_X + sg * .29, MAN_X + sg * 1.16, 4.10, 4.45)                       # boyun (yay)
        kutu(MAN_X + sg * 1.15, MAN_X + sg * 1.50, uc - .22, 6.2)                   # kol
        kutu(MAN_X + sg * .87, MAN_X + sg * 1.16, uc - .20, uc)                     # tirnak: dudagin 0,2 mm altinda, 1,3 mm icerde
        kutu(MAN_X + sg * 1.15, MAN_X + sg * 1.50, 6.19, 8.8, 'xt60')
        kutu(MAN_X + sg * 1.12, MAN_X + sg * 1.62, 8.0, 8.98, 'xt60', sa=ya - .10, sb=yb + .25)       # parmak basi
    g.done()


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
        bone_out=Q(sg * (10.2 + DK), s, o.WHEEL_R),
        tie_in=Q(sg * 2.9, s + 3.1, 5.3),
        tie_out=Q(sg * (10.1 + DK), s + 2.2, 5.3),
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
    pts = [(sg * 3.62, y0 - 2.7), (sg * 3.62, y0 + 2.7), (sg * 6.5, y0 + 1.9), (sg * (10.9 + DK), y0 + 1.15),
           (sg * (10.9 + DK), y0 - 1.15), (sg * 6.5, y0 - 1.9)]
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
    x = sg * (10.55 + DK)
    if front:                                                                  # C tasiyici: ince govde + ust/alt kulak, mafsal arada doner
        g.box(Q(sg * (9.55 + DK), s_c, 5.0), (.4, 2.6, 4.9), 'plastic')
        g.box(Q(sg * (10.4 + DK), s_c, 7.12), (2.1, 2.2, .5), 'plastic')
        g.box(Q(sg * (10.4 + DK), s_c, 2.9), (2.1, 2.6, .6), 'plastic')
    else:
        g.box(Q(x, s_c, 5.0), (1.0, 2.6, 4.9), 'plastic')
        g.box(Q(x, s_c, 2.9), (1.2, 3.0, .9), 'plastic')
    g.box(Q(sg * (10.45 + DK), s_c - (.9 if front else -.9), 7.2), (1.0, 1.0, .7), 'plastic')    # ust rot kulagi
    if front:
        g.rod(Q(sg * o.KINGPIN_X, s_c, 2.7), Q(sg * o.KINGPIN_X, s_c, 7.4), .17, 'steel')  # kingpin
    else:
        g.cyl(Q(sg * (10.9 + DK), s_c, o.WHEEL_R), 1.1, 1.3, 'alu', d=X, seg=20)                  # rulman yuvasi
        g.rod(Q(sg * (10.2 + DK), s_c, o.WHEEL_R), Q(sg * (12.75 + DK), s_c, o.WHEEL_R), .4, 'steel')    # aks
        g.cyl(Q(sg * (o.KINGPIN_X + .95), s_c, o.WHEEL_R), .98, .7, 'red_alu', d=X, seg=6)               # 17 mm alti kose
    return g.done()


def knuckle(coll, name, sg):
    """On direksiyon mafsali: kingpin etrafinda doner."""
    s_c = o.FRONT_AXLE_S
    g = G(name, coll)
    g.box(Q(sg * (11.05 + DK), s_c, o.WHEEL_R), (0.9, 2.0, 3.3), 'alu')
    g.cyl(Q(sg * (11.3 + DK), s_c, o.WHEEL_R), 1.05, 1.1, 'alu', d=X, seg=20)
    g.rod(Q(sg * (10.3 + DK), s_c, o.WHEEL_R), Q(sg * (12.75 + DK), s_c, o.WHEEL_R), .4, 'steel')
    g.cyl(Q(sg * (o.KINGPIN_X + .95), s_c, o.WHEEL_R), .98, .7, 'red_alu', d=X, seg=6)
    p = pivots(name, sg, True)['tie_out']
    g.bar(Q(sg * (10.9 + DK), s_c + .6, 5.3), p, .7, .4, 'alu')                        # direksiyon kolu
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
    p = a + d * ((Q(0, SPUR_S + 1.95, 0).y - a.y) / d.y)                         # hiz sensorunun iki miknatisi (4 x 2 mm), arka cikis kupasinda karsilikli
    k = d.cross(X).normalized()
    A['hall_mil'] = p
    for i in (1, -1):
        g.cyl(p + k * (i * .66), .2, .2, 'magnet', d=k, seg=16)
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
        g.rod(Q(x, s, base), Q(x, s, 7.9), .32, 'plastic2', seg=12)              # altta ust rot / diferansiyel kutusu var: dar
        g.rod(Q(x, s, 7.8), Q(x, s, tip), .5, 'plastic2', seg=16)                # ustte O10: insertin cevresinde 3 mm et. Icinden M3 gijon gecer (baski.md, tools/dayanim.py)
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
    tt_ = o.TUB_TOP + .15                                                       # tabla 1,5 mm; besigin tabani 1,5 mm: pilin yuksekligi degismez
    g.box(Q((-6.35 + bx[1] + .14) / 2, (bs[0] - .4 + bs[1] + .3) / 2, (o.TUB_TOP + tt_) / 2), (bx[1] + .14 + 6.35, bs[1] - bs[0] + .7, tt_ - o.TUB_TOP), 'plastic')      # yan korumanin (x -6.4) icinde kalir
    w_ = bx[1] - bx[0] + .5
    # on duvar alcak (on uc 5 mm kalkinca ustunden gecer): ortada T dudak, icte dayama (dista yok: tabla x -6,35'te biter, mandal kolu orada disari acilir); mandal tirnaklari dudagin altina iki yandan girer
    for xa, xb, za, zb in ((MAN_X + 1.75, MAN_X + 2.35, 0, .65), (MAN_X - .72, MAN_X + .72, 0, .65), (MAN_X - 1.0, MAN_X + 1.0, .45, .65)):
        g.box(Q((xa + xb) / 2, bs[0] - .24, o.TUB_TOP + (za + zb) / 2), (xb - xa, .16, zb - za), 'plastic')
    d0, d1 = bs[1] + .2, bs[1] + .4                                                       # arka duvar: dil penceresi pilin DIS yarisinda, besik ters oturmaz
    p0, p1 = DIL_X[0] - .05, DIL_X[1] + .05
    xk = -6.35                                                                            # yan korumanin dudagi (x -6,4, plakadan 2,5 mm yuksek) ustunde duvar 3 mm yukaridan baslar
    for xa, xb, za, zb in ((cen.x - w_ / 2, xk + .01, .3, 1.4), (p1, cen.x + w_ / 2, 0, 1.4), (p0 - .01, p1 + .01, .45, 1.4)):
        g.box(Q((xa + xb) / 2, (d0 + d1) / 2, o.TUB_TOP + (za + zb) / 2), (xb - xa, d1 - d0, zb - za), 'plastic')
    g.box(Q(bx[1] + .105, 21.0, o.TUB_TOP + .45), (.07, 3.0, .7), 'plastic')       # ic konum dili yalniz onde: ilk kalkan uc burasi, arkada dar gecis bos kalir
    g.done()
    # ---------------- pil besigi: pille BIRLIKTE cikar (her yedek pilin kendi besigi). Tezgahta iki cirt kemerle pile baglanir; aracta
    # arka dil duvardaki pencereye girer, on mandal tablanin T dudagi altina oturur. Iki sari kol hem mandali cozer hem pili tasir.
    pil_besigi(coll, bx, bs, bz)
    kt = .06
    g = G("pil_kayis", coll)
    for s in KEMER_S(bs):                                                       # arka kemer orta diferansiyel yatagindan (s 29.85) once
        g.box(Q(cen.x, s, bz[1] + .03 + kt / 2), (bx[1] - bx[0] + 2 * kt, 2.0, kt), 'velcro')
        g.box(Q((-6.33 + bx[1] + kt) / 2, s, bz[0] - .035 - kt / 2), (bx[1] + kt + 6.33, 2.0, kt), 'velcro')      # altta besik tabaninin oluguna yatar
        g.box(Q((bx[0] - kt - 6.30) / 2, s, bz[0] - .018), (-6.30 - bx[0] + kt, 2.0, .036), 'velcro')             # yan korumanin ustunden disari doner
        for xe in (bx[0] - kt / 2, bx[1] + kt / 2):
            g.box(Q(xe, s, (bz[0] + bz[1]) / 2), (kt, 2.0, bz[1] - bz[0] + .07), 'velcro')
    g.done()
    moduller.tutucu('c_pil_kayis', 'gecme', 'pil_kayis', 'battery_lipo', (cen.x, bs[0] + 3.0, bz[1]), (0, 0, 1), 'iki cirt kemer: pil + besik', 'tezgah')
    moduller.tutucu('c_pil_besik', 'gecme', 'pil_besik', 'battery_lipo', (cen.x, bs[0] - .01, (bz[0] + bz[1]) / 2), (0, 1, 0), 'iki cirt kemerle pile bagli', 'tezgah')
    moduller.tutucu('b_pil_mandal', 'yapistirma', 'pil_mandal', 'pil_besik', (MAN_X, bs[0] - .12, 4.3), (0, 1, 0), 'besikle tek baski', 'tezgah')
    moduller.tutucu('g_pil_mandal', 'gecme', 'pil_mandal', 'battery_tray', (MAN_X + .85, bs[0] - .24, o.TUB_TOP + .43), (0, 0, 1), 'yayli kiskac mandal: iki sari kolu sik, kaldir', 'arac', yay_aci=3.0)
    moduller.tutucu('g_pil_dil', 'gecme', 'pil_besik', 'battery_tray', ((DIL_X[0] + DIL_X[1]) / 2, bs[1] + .25, o.TUB_TOP + .4), (0, 1, 0), 'arka dil tabla penceresinde', 'arac')
    A['pil'] = dict(x=list(bx), s=list(bs), z=list(bz), kayis_ucu=[cen.x, bs[0] - .23, 8.8])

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
            g.box(Q(wx, 29.6, o.TUB_TOP + .15), (.44, 6.4, .3), PB)                                   # duvar dibi; plaka x 6,5'te biter, yan korumanin dudagi x 6,4'te baslar
            for a_, b_ in ((26.8, 28.25), (30.65, 31.75)):                                            # ayaklar ICERI bakar: vidalar metal plakada (disarida plastik yan korumaya denk geliyordu)
                g.box(Q(5.65, (a_ + b_) / 2, o.TUB_TOP + .15), (.95, b_ - a_, .3), PB)
        else:                                                                                         # sol ayak orta diferansiyelin on yatagini (s 29.35-29.85) atlar
            for a_, b_ in ((26.4, 29.1), (30.45, 33.2)):
                g.box(Q(wx - .5, (a_ + b_) / 2, o.TUB_TOP + .15), (1.3, b_ - a_, .3), PB)
        sb = 36.85 if wx < 4 else 35.8                                                                # sag kol F0 saplama ignelerinin (s 36,0'dan sonra, kart altindan 1,9 mm) onunde biter
        g.box(Q(wx - (.55 if wx < 4 else -1.30), (32.95 + sb) / 2, gz - .48), (.5, sb - 32.95, .16), PB)         # motorun ustune uzanan kol: kartin 2,4 mm altinda (motor flansi z 6.45: 0,5 mm pay)
    g.box(Q(6.45, 34.465, gz - .48), (2.2, .73, .16), PB)                                             # arka vidalarin koprusu; arka kenari s 34,83: RS1 (3 mm yuksek, kartin altinda) ile arasi 1,5 mm
    FV = [(2.25, 26.85), (2.25, 32.6), (5.6, 27.65), (5.6, 31.2)]                                    # sasiye 4 x M3: tornavida tabladaki D6.8 deliklerden iner
    # tabla ortasi acik cerceve: X0, F1, F3 ve on fislerin lehim uclari (1,9 mm) ile alt yuzdeki parcalar icin (elektrik/yerlesim/yerlesim.py PENCERE ile ayni)
    DIS = [(1.7, 26.4), (7.7, 26.4), (7.7, 33.2), (5.35, 33.2), (5.35, 32.2), (5.95, 32.2), (5.95, 30.3), (7.5, 30.3), (7.5, 29.2), (5.95, 29.2), (5.95, 28.45), (7.05, 28.45), (7.05, 27.35),
           (5.95, 27.35), (5.95, 27.25), (2.45, 27.25), (2.45, 28.2), (2.95, 28.2), (2.95, 32.2), (4.1, 32.2), (4.1, 33.2), (1.7, 33.2)]
    # sag arka vida motorun YANINDA: 1,6 mm'lik kolun altina kaburga + duvara baglayan perde (kol tek basina X0 / XT60 kuvvetinde egiliyordu)
    g.box(Q(7.55, (33.2 + 35.8) / 2, gz - 1.0), (.3, 2.6, .9), PB)
    g.box(Q(6.85, 33.35, gz - 1.3), (1.7, .3, 1.7), PB)
    PEN = [(1.85, 2.55, 28.35, 30.3), (1.85, 2.55, 31.8, 32.2), (6.35, 7.5, 31.8, 32.35)]
    alt_taban.levha(g, [(x_, s_ - HLs) for x_, s_ in DIS], [alt_taban.daire(vx, vs - HLs, .34) for vx, vs in FV[:2]] + [alt_taban.dik(a_, b_, c_ - HLs, d_ - HLs) for a_, b_, c_, d_ in PEN], gz - .46, gz - .30, PB)
    VG = [tuple(v) for v in KART['vida']]              # arka iki vida fislerin ve ana sigortanin onunde: ustten acik
    for i, (vx, vs) in enumerate(VG):
        g.cyl(Q(vx, vs, gz - .16 - .15), min(.3, gx1 - vx), .3, PB, seg=8)                                           # kart direkleri (alt bosluk 3 mm)
        if i == KART['pim']:                                                                           # kopru telinin alti: vida yerine konumlama pimi (kart deligi O3,2)
            g.cyl(Q(vx, vs, gz - .09), .145, .28, PB, seg=12)
        else:                                                                                          # insert tablanin ALTINDAKI kalin gobekte (cidar 2,2 mm); ustteki 3 mm direk yalniz dayama
            g.cyl(Q(vx, vs, gz - .67), .42, .46, PB, seg=14)
            g.cyl(Q(vx, vs, gz - .698), .2, .4, 'brass', seg=10)
    for u, v in MOTK_K.vida + [(43., 13.)]:                                                             # motor bolge kartinin direkleri: sol duvardan disa; sonuncusu yalniz dayama (arka fislerin itme kuvveti)
        ps_, pz_ = MOTK['s0'] + u / 10, MOTK['z0'] + v / 10
        g.cyl(Q((WX[1] + MOTK['x'] - .16) / 2, ps_, pz_), .33, MOTK['x'] - .16 - WX[1], PB, d=X, seg=16)
        if (u, v) in MOTK_K.vida:
            g.cyl(Q(MOTK['x'] - .16 - .25, ps_, pz_), .17, .5, 'brass', d=X, seg=8)
    for px, ps in tt.X0_PIM:                                                                           # iki konik kilavuz pim (O5 mm), ucu tt.X0_PIM_UC
        xa = gx0 if px < gx0 else gx1
        g.box(Q((xa + px) / 2, ps, gz - (.21 if px < gx0 else .38)), (abs(px - xa) + .6, .9, .10 if px < gx0 else .14), PB)        # sol dil orta diferansiyelin ust plakasinin (z 6.78) ustunden gecer
        g.cyl(Q(px, ps, (gz - .3 + tt.X0_PIM_UC - .8) / 2), .25, tt.X0_PIM_UC - .8 - gz + .3, 'steel', seg=12)
        g.cyl(Q(px, ps, tt.X0_PIM_UC - .4), .25, .8, 'steel', seg=12, r2=.1)
    for d0, d1 in ((2.50, 3.02), (5.95, 6.45)):                              # sokum iticilerinin dayamasi: itici karta basar, kart buraya, buradan dik duvarla plakaya (sol yastigin ic kenari braket vidasi v_gucb_4'un alet yolunu acik birakir)
        g.box(Q((d0 + d1) / 2, tt.SOKUM['itici_s'], gz - .23), (d1 - d0, .56, .14), PB)
    g.box(Q(1.86, 31.02, gz - .24), (.3, .9, .16), PB)                                                 # sol kilavuz pimin dili tablaya bagli (arada 0,4 mm bosluk kaliyordu)
    g.done()
    for i, (vx, vs) in enumerate(FV):
        tt.bagla(coll, 'v_gucb_%d' % (i + 1), 'guc_braket', 'chassis_plate', Q(vx, vs, o.TUB_TOP + .3), -Z, 'M3x8', 'tezgah', t=.3)
    g = G("guc_karti", coll)
    alt_taban.levha(g, [(gx0, gs0 - HLs), (gx1, gs0 - HLs), (gx1, gs1 - HLs), (gx0, gs1 - HLs)], [alt_taban.daire(vx, vs - HLs, .165) for vx, vs in VG], gz - .16, gz, 'pcb_black')
    def kp(x, s_, w, l, h, m='chip'):
        g.box(Q(x, s_, gz + h / 2), (w, l, h), m)
    f0x, f0s = KART['f0']                                                  # F0: MIDI 60 A sigorta, iki pres gecme M5 saplama (Wurth 7461383) ustunde; toplam 12,5 mm (kademeler T)
    g.box(Q(f0x, f0s, gz + .72), (1.9, 1.2, .8), 'fuse')
    for sg in (1, -1):
        g.box(Q(f0x + sg * 1.5, f0s, gz + .2), (.9, .9, .4), 'silver')                          # 9 x 9 mm taban
        g.box(Q(f0x + sg * 1.5, f0s, gz + .5), (1.1, 1.2, .22), 'silver')                       # sigortanin kulagi
        g.cyl(Q(f0x + sg * 1.5, f0s, gz + .8), .45, .42, 'steel', seg=6)                        # M5 somun
        g.cyl(Q(f0x + sg * 1.5, f0s, gz + .625), .25, 1.25, 'steel', seg=12)
        g.box(Q(f0x + sg * 1.5, f0s, gz - .16 - .095), (.85, .85, .19), 'silver')               # 16 igne kart altindan 1,9 mm cikar
    # KiCad yerlesimindeki 6 mm2'den buyuk parcalar: (ad, x, s, en, boy, yukseklik, yuz 0 ust / 1 alt, malzeme)
    for _n, x_, s_, w_, l_, h_, yuz_, m_ in KART['parca']:
        if m_ == 'cap':                                                    # 470 uF dik kapasitor
            g.cyl(Q(x_, s_, gz + h_ / 2), .4, h_, m_, d=Z, seg=16)
        else:
            g.box(Q(x_, s_, gz + h_ / 2 if not yuz_ else gz - .16 - h_ / 2), (w_, l_, h_), m_)
    def yatik(x0_, x1_, sc, en, gov, kal, yon):                            # yatik bicak sigorta: yuva (yalitkan kapakli) + karta paralel govde
        g.box(Q((x0_ + x1_) / 2, sc, gz + .35), (x1_ - x0_, en, .7), 'plastic2')
        xg = x0_ if yon < 0 else x1_
        g.box(Q(xg + yon * gov / 2, sc, gz + .31), (gov, en - .16, kal), 'fuse')
    f1x, f1s = KART['f1']
    yatik(f1x - .475, f1x + .525, f1s, 2.07, 1.18, .51, -1)                          # F1: ATO 20 A + Keystone 3550 (6,2 mm) + kapak; govde ayrikken sola cekilir
    f3x, f3s = KART['f3']
    for ds in (-.375, .375):                                               # F3: 2 x Keystone 3549 ciplak klips (delikler 7,5 x 10,2 mm, klips 4 mm genis, <= 5,8 mm yuksek)
        g.box(Q(f3x, f3s + ds, gz + .29), (1.18, .4, .58), 'silver')
        for dx in (-.51, .51):
            g.cyl(Q(f3x + dx, f3s + ds, gz - .16 - .095), .05, .19, 'silver', seg=6)
    g.box(Q(f3x + .59 + .435, f3s, gz + .31), (.87, 1.09, .38), 'fuse')                          # mini 5 A sigortanin govdesi; saga cekilir
    x0c = Q(tt.X0['x'], tt.X0['s'], gz)
    fl, hd, dl, dw = tt.X0['flans'], tt.X0['h_disi'], tt.X0['disi_L'], tt.X0['disi_W']      # X0 disi yari (pil tarafi: korumali; erkek govde karta 1,4 mm yaklasir: ayak izinde, 59 x 15 mm, baska parca olmaz): flans + iki pim kanalli govde
    g.box(x0c + Z * (fl / 2), (.96, 5.76, fl), 'jst')
    for dx, w in ((-dw / 2 + .05, .1), (0, .1), (dw / 2 - .05, .1)):
        g.box(x0c + X * dx + Z * ((fl + hd) / 2), (w, dl, hd - fl), 'jst')
    for i in range(13):                                                    # devre aralari (4,2 mm adim)
        for dx in (-.225, .225):
            g.box(x0c + X * dx + Y * (.42 * (i - 6)) + Z * ((fl + hd) / 2), (.35, .08, hd - fl), 'jst')
    # motor donusunun kopru teli (W1 - W2, 12 AWG silikon): kart ustunde, parcalara >= 0,4 mm
    tel = [Q(x_, s_, gz + z_) for x_, s_, z_ in KART['tel']]
    for a_, b_ in zip(tel, tel[1:]):
        lo = min(a_.z, b_.z) - gz
        ek = (b_ - a_).normalized() * .04                                  # parcalar ust uste biner: bukumde aralik kalmaz
        g.rod(a_ - ek * (lo >= .12), b_ + ek, .125 if lo < .12 else .225, 'silver' if lo < .12 else 'w_black', seg=12)
    F_ = KART['fis']                                                       # agizlar kart kenarinda, yer KiCad'den
    soket(g, 'GUC_JBAT', 'xt60', Q(gx0, F_['J_BAT'][1], gz + .42), -X, Z)
    soket(g, 'GUC_JBAL', 'xh4', Q(gx0, F_['J_BAL'][1], gz + .30), -X, Z)
    soket(g, 'GUC_JNTC', 'gh2', Q(gx0, F_['J_NTC'][1], gz + .21), -X, Z)
    soket(g, 'GUC_JESC', 'xt60', Q(F_['J_ESC'][0], gs0, gz + .42), -Y, Z)
    soket(g, 'GUC_KMOTOR', 'gh8', Q(F_['K_MOTOR'][0], gs0, gz + .21), -Y, Z)
    soket(g, 'GUC_JSTEER', 'servo', Q(F_['J_STEER'][0], gs0 + .03, gz + .22), -Y, Z)
    g.done()
    for i, (vx, vs) in enumerate([v for k, v in enumerate(VG) if k != KART['pim']]):
        tt.bagla(coll, 'v_guc_%d' % (i + 1), 'guc_karti', 'guc_braket', Q(vx, vs, gz), -Z, 'M3x10', 'tezgah', t=.16)
    for i in range(4):                                                     # 4 govde diregi: iskelet buraya vidalanir (kayit iskelet.py'de)
        pass
    A['guc'] = dict(x=[gx0, gx1], s=[gs0, gs1], z=gz)
    motor_karti(coll)
    A['motor_karti'] = dict(MOTK)

    # hall sensoru: orta diferansiyelin arka cikis kupasinda (miknatis kupada), sasiye sabit
    hp = Q(HALL_X, SPUR_S + 1.95, A['hall_mil'].z)
    A['hall'] = hp
    g = G("hall_sensor", coll)                                                 # A3144; miknatislar center_shafts'ta
    g.box(hp + X * .2, (.2, .45, .4), 'chip')
    g.box(hp - X * .1, (.4, .9, .5), 'plastic2')
    g.rod(hp - X * .1 - Z * .25, Vector((hp.x - .1, hp.y, o.TUB_TOP)), .16, 'plastic2', seg=6)
    soket(g, 'hall', 'lehim', hp - X * .1 + Z * .25, Z, Y, ciz=False)            # tel ustten gelir: diferansiyelin ust plakasindan arkaya asar
    g.done()

    # ---------------- tekerler ----------------
    for nm, sg, front in CORNERS:
        w = o.disari(build_wheel("wheel_" + nm, coll), 1000)
        w.matrix_world = o.wheel_pose(sg, axle_s(front))
    A['soketler'] = SK
    A['baglanti'] = moduller.kayit()
    o.anchors_save('sasi', A)
    o.anchors_save('pil_cikis_yolu', pil_yolu())
