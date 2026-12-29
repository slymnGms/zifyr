# -*- coding: utf-8 -*-
"""
eklentiler.py - 6_Eklentiler: eklentiler.md'deki eklentilerden modelde kalanlar.
    A2 hava freni menteseleri + servo + kol + itme cubugu (panel govde.py'de: body_airbrake)
    A3 burun kalkani: kizak raylari + plaka + mikro servo
    B1 IR tabancasi + gorunur nisan LED'i: burunda sabit (orta sonar yariginin solundaki koyu pencere), ~3 derece yukari
    B2 4 IR alici (TSOP + vurus LED'i), D1 2 yan ToF, D3 2 yan kamera (govdedeki kucuk koyu pencerelerin arkasinda)
    A1 yuzgec tahriki: eksenin arkasindaki bicak enine mil etrafinda doner (fin 0 = 7 derece, 1 = ~13 derece);
       bicak basina bir mikro servo (teker yuvasi ic duvarinin icinde) + itme cubugu. Bicak ve sabit on kisim govde.py'de.
Kaldirilanlar (kullanici karari, 2026-12-21): taret + asansor + dart atici + taret kamerasi, tavan kapagi (A5),
vinc/kanca (A4), duman (A6/A7), yana yatan yuzgec mekanizmasi (boyuna mil, krank, itme cubugu).
Hareket eden her parca ayri nesnedir; rig.py bunlari kontrol-sozlesmesi.md'deki BAT_Kontrol ozelliklerine baglar.
"""
import math
import bpy
from mathutils import Vector, Matrix
import ortak as o
import demet
import moduller
import algilayici
import alt_taban
import tasiyici
import tutucu as tt
from demet import soket
from ortak import P, Q, X, Y, Z, G

M = o.MECH
A = {}

FIN_SERVO = (9.0, 52.15, 8.4)         # yuzgec servosu mil ucu (|x|, s, z)
FIN_TEL = [(-1.941, .781, -4.077), (-1.016, .17, -2.408), (-.579, .156, -2.194)]      # itme telinin kivrimlari, pimden (x disa); yalniz yuzgec_servo
FIN_HORN = 0.9
AB = dict(x=-3.25, shaft_s=50.7, shaft_z=9.2, horn=2.3, horn_rest=-38.0, clevis_s=48.85)     # hava freni tahriki
def ab_points():
    """Hava freni: (servo mili, kol ucu [kapali], panel catali [kapali])."""
    sh = Q(AB['x'], AB['shaft_s'], AB['shaft_z'])
    a = math.radians(AB['horn_rest'])
    tip = sh + Vector((0, -AB['horn'] * math.cos(a), AB['horn'] * math.sin(a)))
    cl = P(AB['x'], AB['clevis_s'], o.hood_z(abs(AB['x']), AB['clevis_s']) - o.SKIN - .55)
    return sh, tip, cl


def servo_micro(g, c, axis=Z, long=Y, m='plastic2'):
    """MG90S sinifi mikro servo: 23 x 12.5 x 23 mm govde + kulaklar + cikis mili. c: govde merkezi."""
    R = o.frame((0, 0, 0), long.cross(axis), long).to_3x3()
    g.box(c, (1.25, 2.3, 2.3), m, rot=R)
    g.box(Vector(c) + axis * .55, (1.25, 3.25, .25), m, rot=R)
    sh = Vector(c) + axis * 1.3 + long * .55
    g.cyl(sh, .3, .45, 'brass', d=axis, seg=10)
    g.box(Vector(c) - long * 1.2, (.6, .2, .4), 'chip', rot=R)
    return sh + axis * .2


def kalkan_kulak():
    """Kalkan kizaginin on tasiyicidaki iki M2 kulagi: [(nokta, eksen)] (dunya). Kalkan uretilmese de kulak kalir."""
    Ms, q = shield_frame()
    hw = (q[1] - q[0]).length / 2 + .12
    tr = M['shield']['travel']
    return [(Ms @ Vector((sx * (hw + .12), .74, tr * .5)), Ms.to_3x3() @ Y) for sx in (-1, 1)]


def shield_frame():
    """Kalkan duzlemi: orijin cam penceresinin merkezi (dis yuzde), X = saga-sola, Y = iceri, Z = yuz boyunca yukari."""
    w = o.windows()['cam_glass_front']
    q, n = w['quad'], w['n']
    c = sum(q, Vector()) / 4
    up = ((q[0] + q[1]) / 2 - (q[3] + q[2]) / 2).normalized()
    return o.frame(c, up.cross(-n), -n), q


KANAT_VIDA = [(42.6, 11.68, 12.03, 'M3x8')]      # (s, panel ic yuzu z = gobek ustu, kaide ustu z = vida basi) x = +-13.2. Tek vida: s 41.0'da kaide 1 mm genis (M3 bas 5.5 mm sigmaz); donmeyi kaidenin oturdugu panel agzi keser


def build(coll):
    A.clear()
    SK = demet.yeni_kayit()
    moduller.sifirla()
    TB = tasiyici.Taban('isiklar')
    C = 'carrier'
    OPS = moduller.OPSIYON
    # ============ A1 yuzgec tahriki: bicak basina bir mikro servo + kisa itme cubugu ============
    f = M['fin']
    for sgn, sd in ((1, 'L'), (-1, 'R')):
        pv = o.fin_pivot(sgn)
        cp = P(sgn * f['pin'][0], f['pin'][1], f['pin'][2])                    # donen kabugun icindeki pim
        sh = Q(sgn * FIN_SERVO[0], FIN_SERVO[1], FIN_SERVO[2])                 # servo mili ucu (kol duzlemi); mil geriye bakar
        tip = sh + X * sgn * FIN_HORN - Z * .2                                  # kolun kendi duzleminde: 2 mm ustunden carrier_rear kolu gecer
        c = sh - Y * 1.5 - Z * .55
        if OPS['yuzgec_servo']:
            g = G("fin_servo_" + sd, coll)                                         # mikro servo: teker yuvasi ic duvarinin icinde, boyuna yatik
            servo_micro(g, c, axis=Y, long=Z)
            soket(g, 'srv_fin_' + sd, 'lehim', c + Vector((0, -1.15, -.1)), -Y, Z)      # servo kablosu one cikar; altindan R_L4 dolanir
            g.done()
        gc = G("carrier_fin_" + sd, coll)                                      # yuzgec modulu tasiyicisi: servo yatagi + iskelet pabuclari (kuyruk ayagina, disaridan 3 x M3)
        pc = c + Vector((-sgn * .72, 0, .4))
        gc.box(pc, (.16, 2.9, 3.6), C)
        for k_, dz_ in enumerate((1.55, -1.55)):
            gc.box(pc + Vector((sgn * .25, 0, dz_ * .0 + (1.1 if k_ == 0 else -.65))), (.5, 2.9, .25), C)      # servo kulak raflari
        for k_, (ds_, dz_) in enumerate(((-.8, -.05), (-.8, -1.4), (.2, -1.4)) if OPS['yuzgec_servo'] else ((-1.0, -.05), (-1.0, -1.4), (.2, -1.4))):      # servoda R_L4 kulagin onunden iner
            pt_ = pc + Vector((-sgn * .08, ds_, dz_))
            tt.bagla(coll, 'v_yuzgec_%s_%d' % (sd, k_ + 1), 'carrier_fin_' + sd, 'frame_kulak_yuzgec_' + sd, pt_, -X * sgn, 'M3x8', 'tezgah', t=.16)
        # yuzgec takimi (M-KANAT) panelden SONRA distan oturur: tasiyicidan kalca panelinin ic yuzune uzanan kol + 2 x M3 insertli gobek.
        # Vidalar kaidenin ustunden, paneldeki gecis deliginden bu gobeklere iner (mat siyah havsa bas: serit yandan isir, kanal dibi yok).
        # Teker tam sikismada panele 1-3 mm kaldigi icin gobekler tekerin ONUNDE (s 41.0 / 42.6); kol tasiyicidan degil iskeletten gelir
        # (tasiyicidan 11 cm konsol yerine en yakin borudan kisa kol). Arkada cekirdegin dili panel agzinin kenarinin altina girer.
        for k_, (s_, zi_, zt_, ol_) in enumerate(KANAT_VIDA):
            p_ = Q(sgn * 13.2, s_, zi_)
            tt.bagla(coll, 'v_kanat_%s_%d' % (sd, k_ + 1), 'finbase_' + sd, 'frame_kulak_yuzgec_' + sd, p_, -Z, ol_, 'arac', t=zt_ - zi_, havsa=True, mat='chip',
                     neden='kaide ustunde gorunur: mat siyah havsa bas (LED seridi yandan isir, bas saklanacak kanal yok)')
            o.disari(bpy.data.objects['vida_kanat_%s_%d' % (sd, k_ + 1)], 3)         # bas kaidenin ustunde, kaide kabuktan yuksek
        moduller.tutucu('m_kanat_%s_arka' % sd, 'miknatis', 'fincore_' + sd, 'body_haunch_' + sd, [round(sgn * 13.0, 2), 49.0, 11.45], (0, 0, -1), 'D6x2 miknatis cifti: yuzgec ustten duz oturur, arka ucu miknatis tutar', 'arac',
                        arayuz=[round(sgn * 13.74, 2), 49.31, 11.49])          # kaidenin dis yan duvari panel agzina burada degiyor
        # X4 kuyruk fisi: sabit cekirdegin altinda, panel agzinin icinde; ZONE_R'den gelen X4 yuzgec oturmadan hemen once takilir
        gf = G("fin_fis_" + sd, coll)
        pf = Q(sgn * 12.55, 49.7, 10.8)
        gf.box(pf + Z * .42, (.9, 1.0, .12), 'pcb_black')
        soket(gf, 'ZL_X4' if sgn > 0 else 'ZR_X4_R', 'nf6d' if sgn > 0 else 'nf6e', pf, -X * sgn, -Z)
        gf.done()
        ob_ = gc.done()
        TB.ekle(ob_)
        if OPS['yuzgec_servo']:
            for k_, dz_ in enumerate((1.1, -.65)):
                tt.bagla(coll, 'v_yuzgec_%s_%d' % (sd, k_ + 4), 'fin_servo_' + sd, 'carrier_fin_' + sd, c + Vector((sgn * .0, 1.45, dz_ + .4 + .125)), -Z, 'M2x6', 'tezgah', t=.25)
            g = G("fin_horn_" + sd, coll)                                          # servo kolu: disa bakar, ucu dusey oynar
            g.cyl(sh - Z * .2, .19, .14, 'nylon', d=Y, seg=12)                      # ince kol (1,4 x 2 mm), mil ekseninin 2 mm altinda: ustunden carrier_rear kolu gecer
            g.box((sh + tip) / 2 - Z * .1, (FIN_HORN, .14, .2), 'nylon')
            g.done()
            nh_ = [round(sh.x, 2), round(o.s_of(sh), 2), round(sh.z, 2)]
            moduller.tutucu('v_yuzgec_%s_kol' % sd, 'gecme', 'fin_horn_' + sd, 'fin_servo_' + sd, nh_, (0, -1, 0), 'servo mili dislisi + kendi vidasi', 'tezgah')
            moduller.tutucu('p_yuzgec_%s_cubuk' % sd, 'pim', 'fin_rod_' + sd, 'fin_horn_' + sd, [round(tip.x, 2), round(o.s_of(tip), 2), round(tip.z, 2)], (0, -1, 0), 'rotil, kol ucunda', 'tezgah')
            # itme teli (1,5 mm yay celigi, uc kivrim): duz cubuk iki govde panelini, arka tasiyiciyi ve bicagin etegini deliyordu. Tel kol ucundan arka tampon
            # vidasinin (vida_bumper_RL_2) onunden, davlumbazin arkasindan gecer, cekirdegin yarigindan pime cikar. Her pozda her parcaya en az 0,6 mm
            # (tools/yuzgec_test.py). Kol ucu rotil, pim ucu goz (pim x boyunca): tel kendi cevresinde donemez.
            g = G("fin_rod_" + sd, coll)
            nk_ = [tip] + [cp + Vector((sgn * x_, y_, z_)) for x_, y_, z_ in FIN_TEL] + [cp]
            for a_, b_ in zip(nk_, nk_[1:]):
                g.rod(a_, b_, .075, 'steel', seg=8)
            for p_ in nk_[1:-1]:
                g.cyl(p_, .075, .15, 'steel', d=Y, seg=8)
            g.cyl(tip, .14, .20, 'carbon', d=Y, seg=8)
            g.cyl(cp, .13, .20, 'steel', d=X, seg=10)
            g.done()
            # bicak LED'inin esnek teli: sabit cekirdekteki kok ucu mil ekseninde (donerken cekilmez), oteki ucu bicak seridinin basinda; bicakla doner (rig.py)
            sq_ = [q_ for q_, n_, h_ in o.fin_led_quads(sd) if h_][0]
            lb_ = min(sq_, key=lambda v: v.y).copy()
            lb_ = Vector((sum(v.x for v in sq_) / 4, lb_.y + .55, lb_.z - .25))
            g = G("kb_yuzgec_%s_Z%s_LED" % (sd, sd), coll)
            g.rod(pv + Y * .02, pv + Y * .3 - Z * .12, .08, 'chip', seg=6)
            g.rod(pv + Y * .3 - Z * .12, lb_, .08, 'chip', seg=6)
            o.disari(g.done(), 1000)                                         # yuzgec kabugunun icinde (finaxle gibi)
            moduller.tutucu('y_yuzgec_%s_ledtel' % sd, 'yapistirma', "kb_yuzgec_%s_Z%s_LED" % (sd, sd), 'led_fin_' + sd, [round(lb_.x, 2), round(o.s_of(lb_), 2), round(lb_.z, 2)], (0, 0, 1), 'serit pedine lehim', 'tezgah')
        else:                                                                  # sabit yuzgec: bicagin pabucu cekirdegin yarigina oturur, alttan M2 kilit vidasiyla kilitli (takim tezgahta kurulur)
            kv_ = o.fin_kilit(sgn)
            kt_ = tt.bagla(coll, 'v_kanat_%s_3' % sd, 'fincore_' + sd, 'finpin_' + sd, kv_, Z, 'M2x6', 'tezgah', t=.3, arayuz=[round(kv_.x - sgn * .2, 3), round(o.s_of(kv_), 3), round(kv_.z + .015, 3)])
            kt_['nokta'] = [round(kv_.x, 3), round(o.s_of(kv_), 3), round(kv_.z - .3, 3)]      # bas oturma yuzu (arayuz elle verildi)
        moduller.tutucu('p_kanat_%s_mil' % sd, 'pim', 'fin_' + sd, 'finaxle_' + sd, [round(pv.x, 2), round(o.s_of(pv), 2), round(pv.z, 2)], (sgn, 0, 0), 'O1,2 celik mil: ic yandan surulur, ic ucuna bir damla yapistirici', 'tezgah',
                        arayuz=[round(pv.x + (.21 if sd == 'L' else -.21), 3), round(o.s_of(pv), 3), round(pv.z, 3)])          # mil ucu kabugun yan cidarinda
        nk = [round(pv.x, 2), round(o.s_of(pv), 2), round(pv.z, 2)]               # tezgah zinciri: kaide > kabuk (dile) > mil > itme pimi > cekirdek
        moduller.tutucu('g_kanat_%s_yatak' % sd, 'gecme', 'finaxle_' + sd, 'finbase_' + sd, nk, (sgn, 0, 0), 'mil kaidenin dilinden gecer, uclari bicagin iki ic gobeginde', 'tezgah')
        moduller.tutucu('y_kanat_%s_pim' % sd, 'yapistirma', 'finpin_' + sd, 'fin_' + sd, [round(cp.x, 2), round(o.s_of(cp), 2), round(cp.z, 2)], (1, 0, 0), 'itme pimi kabugun ic cidarina yapisik', 'tezgah')
        moduller.tutucu('y_kanat_%s_led' % sd, 'yapistirma', 'led_finbase_' + sd, 'finbase_' + sd, nk, (0, 0, -1), 'yapiskan bant / yuva', 'tezgah')
        dz = (f['pin'][1] - f['piv_s']) * math.sin(o.fin_fold_angle())             # pimin dusey yolu
        A['fin_horn_' + sd] = dict(shaft=list(sh), tip=list(tip), crank=list(cp), ratio=round(math.asin(dz / FIN_HORN) / o.fin_fold_angle(), 4))
        A['fin_servo_' + sd] = list(c)
        A['fin_pivot_' + sd] = list(pv)
    A['fin_deg'] = dict(park=f['park_deg'], max=round(math.degrees(o.fin_max_angle()), 2), travel=round(math.degrees(o.fin_fold_angle()), 2))
    A['fin_mech'] = dict(x=(7.6, 9.75), s=(48.6, 52.35), z=(4.0, 10.0))        # servo + kol icin ayrilan hacim (teker yuvasi ic duvarinin icinde), cm

    # ============ A2 hava freni ============
    piv = o.airbrake_pivot()
    g = G("airbrake_hinge", coll)
    hp_ = piv - Z * (o.SKIN + .2)                                            # gizli mentese (2026-12-22): pim ve yuvalar kabugun ALTINDA,
    g.rod(hp_ + X * -5.2, hp_ + X * 5.2, .06, 'steel', seg=8)               # O1,2 x 104 mm celik tel + dort pirinc boru: satin alinir, basilmaz. Panel ic yuzundeki kaz boynu kollarla doner; dis yuzde hicbir parca yok
    for sx in (-4.6, -1.6, 1.6, 4.6):
        g.cyl(hp_ + X * sx, .13, 1.2, 'brass', d=X, seg=10)
    g.done()
    sh, hp, cl = ab_points()
    if OPS['hava_freni']:
        g = G("airbrake_servo", coll)                                           # standart 9-15 kg servo, yan yatik; mil +x
        bc = sh + Vector((-2.05, 0, -1.05))                                      # govde dik durur (40 mm dusey), mil ustte
        g.box(bc, (3.6, 2.0, 4.0), 'plastic')
        g.box(sh + Vector((-.95, 0, -1.05)), (.25, 2.0, 5.3), 'plastic')         # kulaklar
        g.box(bc + Vector((0, -1.005, 0)), (3.0, .01, 3.2), 'label_w')
        g.cyl(sh - X * .1, .3, .5, 'brass', d=X, seg=12)
        soket(g, 'srv_airbrake', 'lehim', bc + Vector((-.9, -1.0, -1.5)), -Y, Z)
        g.box(bc + Vector((0, 1.3, -.6)), (3.6, .6, 2.0), C)                     # servo besigi: arka tasiyiciya askili
        tasiyici.aski(coll, g, TB, 'carrier_rear', bc + Vector((.5, 1.3, -1.2)), 'v_frenservo_1', 'M2.5x6')
        tasiyici.aski(coll, g, TB, 'carrier_rear', bc + Vector((-1.2, 1.3, -1.2)), 'v_frenservo_2', 'M2.5x6')
        g.done()
        g = G("airbrake_horn", coll)                                            # mil etrafinda doner
        g.cyl(sh + X * .3, .42, .22, 'alu', d=X, seg=14)
        g.bar(sh + X * .3, hp + X * .3, .22, .5, 'alu')
        g.done()
        g = G("airbrake_clevis", coll)                                          # panele yapisik catal (panelle doner)
        g.box(cl + X * .3 + Z * .25, (.5, .7, .5), 'plastic')
        g.cyl(cl + X * .3, .12, .6, 'steel', d=X, seg=8)
        g.done()
        g = G("airbrake_rod", coll)                                             # kol ucu -> catal
        g.rod(hp + X * .3, cl + X * .3, .08, 'steel', seg=6)
        for p_ in (hp, cl):
            g.cyl(p_ + X * .3, .2, .34, 'plastic2', d=X, seg=8)
        g.done()
        k_ = lambda v: [round(v.x + .3, 2), round(o.s_of(v), 2), round(v.z, 2)]
        moduller.tutucu('g_fren_kol', 'gecme', 'airbrake_horn', 'airbrake_servo', k_(sh), (-1, 0, 0), 'servo mili dislisi + kendi vidasi', 'tezgah')
        moduller.tutucu('p_fren_cubuk', 'pim', 'airbrake_rod', 'airbrake_horn', k_(hp), (-1, 0, 0), 'rotil, kol ucunda', 'tezgah')
        moduller.tutucu('p_fren_catal', 'pim', 'airbrake_clevis', 'airbrake_rod', k_(cl), (-1, 0, 0), 'catal pimi; catal panele yapisik', 'arac')

    # ============ A3 burun kalkani ============
    Ms, q = shield_frame()
    hw = (q[1] - q[0]).length / 2 + .12
    hh = ((q[0] + q[1]) / 2 - (q[3] + q[2]) / 2).length / 2 + .08
    tr = M['shield']['travel']
    tip = Vector((hw + 1.05, 1.5 - .95, tr * .5 + .1))
    if OPS['kalkan']:
        g = G("shield_plate", coll, Ms @ Matrix.Translation((0, 0, tr)))        # 0 = yukarida (acik) konumda kurulur
        g.box((0, .45, 0), (2 * hw, .06, 2 * hh), 'steel')                      # cam ile mercek (0.58) arasinda kayar
        g.box((hw + .12, .46, hh - .25), (.5, .08, .22), 'steel')                 # servo koluna giden pim kulagi
        g.done()
        g = G("shield_rails", coll, Ms)
        for sx in (-1, 1):
            g.box((sx * (hw + .12), .46, tr / 2), (.1, .16, 2 * hh + tr + .2), 'plastic')
        sc = Vector((hw + 1.05, 1.5, tr * .5 + .1))
        tip = servo_micro(g, sc, axis=Vector((0, -1, 0)), long=Vector((0, 0, 1)))
        soket(g, 'srv_shield', 'lehim', sc + Vector((0, 1.15, -.8)), Y, Z)
        for k_, sx in enumerate((-1, 1)):
            g.box((sx * (hw + .12), .64, tr * .5), (.5, .2, .5), 'plastic')
            tt.bagla(coll, 'v_kalkan_%d' % (k_ + 1), 'shield_rails', 'carrier_front', Ms @ Vector((sx * (hw + .12), .74, tr * .5)), Ms.to_3x3() @ Y, 'M2x6', 'tezgah', t=.2)
        g.done()
        g = G("shield_arm", coll, Ms)                                           # kulisli kol: servo mili etrafinda doner
        g.bar(tip + Y * .1, tip + Vector((-1.0, .1, .35)), .22, .1, 'nylon')      # 1 mm iceride: disa bakan kosesi kabuktan 0,4 mm tasiyordu
        g.done()
        k_ = lambda v: [round((Ms @ v).x, 2), round(o.s_of(Ms @ v), 2), round((Ms @ v).z, 2)]
        moduller.tutucu('g_kalkan_kol', 'gecme', 'shield_arm', 'shield_rails', k_(tip), (0, -1, 0), 'servo mili dislisi + kendi vidasi', 'tezgah')
        moduller.tutucu('g_kalkan_plaka', 'gecme', 'shield_plate', 'shield_rails', k_(Vector((hw + .12, .46, tr * .5))), (0, 0, -1), 'iki yan kizak; kol pimi ceker', 'tezgah')
    A['shield_arm_pivot'] = Ms @ tip
    A['shield_M'] = [list(r) for r in Ms]

    # ============ B1 IR tabancasi + nisan LED'i (burunda sabit) ============
    gw = o.small_windows()['gun']
    gq, gn = gw['quad'], gw['n']
    gc = sum(gq, Vector()) / 4
    gu = (gq[1] - gq[0]).normalized()
    if gu.cross(-gn).z < 0:
        gu = -gu
    Mg = o.frame(gc, gu, -gn)                                               # X = yana, Y = iceri, Z = yukari
    g = G("ir_gun", coll, Mg)
    g.cyl((0, 1.05, .28), .5, 1.5, 'chip', d=Y, seg=18)                      # 940 nm LED + 12 mm kolimator mercek tupu
    g.cyl((0, .28, .28), .43, .04, 'ir_glass', d=Y, seg=18)
    g.cyl((0, .42, -.47), .15, .5, 'laser', d=Y, seg=10)                     # gorunur kirmizi nisan LED'i (5 mm)
    g.box((0, 1.95, -.05), (1.3, .12, 1.7), 'pcb_green')                     # surucu karti (MOSFET + direnc)
    g.box((0, 1.25, -.78), (1.3, 1.6, .15), C)                               # yatak: on tasiyiciya askili (panelde degil)
    g.box((.62, 1.25, -.05), (.12, 1.6, 1.5), C)
    soket(g, 'ir_gun', 'lehim', (0, 2.01, .35), Y, Z)
    ped = o.anchors_load().get('isiklar', {}).get('sensor_ped', {}).get('ir_gun')
    if ped:                                                                  # tup yakasindan yana cikan kulak, tasiyicidaki pede disaridan 1 x M2 (park sensorleriyle ayni duzen)
        pp, pn, pr = Vector(ped['p']), Vector(ped['n']), Vector(ped['r'])
        Mi = Mg.inverted()
        a_ = pp - pr * (tasiyici.PED_R - .91) + pn * .1                       # kulak yakadan baslar, tupun icinden gecmez
        b_ = pp + pr * .45 + pn * .1
        g.box(Mi @ ((a_ + b_) / 2), ((b_ - a_).length, .9, .2), C, rot=Mi.to_3x3() @ Matrix((pr, pn.cross(pr), pn)).transposed())
        M0, g.M = g.M, Mg @ Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))      # tupu saran basili yaka: kulagi yataga baglar
        alt_taban.levha(g, alt_taban.daire(0, .28, .70, 28), [alt_taban.daire(0, .28, .515, 28)], -.90, -.70, C)
        g.M = M0
        tt.bagla(coll, 'v_irtabanca_1', 'ir_gun', 'carrier_front', pp + pn * .2, -pn, 'M2x6', 'tezgah', t=.2)
    else:
        tasiyici.aski(coll, g, TB, 'carrier_front', Mg @ Vector((0, 2.0, -.78)), 'v_irtabanca_1', 'M2x6')
    g.done()
    A['gun_M'] = [list(r) for r in Mg]
    A['pt_ir_gun'] = [list(Mg @ Vector((0, .2, .28))), list(gn)]
    A['pt_laser_dot'] = [list(Mg @ Vector((0, .15, -.47))), list(gn)]

    # B2 IR alicilar (kamera camlarinin arkasinda) ve zemini goren iki ToF: algilayici.py. D1 yan ToF, D3 yan kameralar baslangic surumunde yok (mimari-tur3.md § 2b)
    if OPS['dusme']:
        algilayici.zemin(coll, TB, soket)
    if OPS['ir_alici']:
        algilayici.ir(coll, soket)
    A['soketler'] = SK
    A['baglanti'] = moduller.kayit()
    o.anchors_save('eklentiler', A)
