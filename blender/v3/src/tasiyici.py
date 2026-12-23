"""3. tur: modul tasiyicilari (isik modulu govdeleri) + bolge kartlari. isiklar.py'den cagrilir (3_Isiklar katmani).

Her tasiyici tek baski parca: LED yuvalari (serit arkaligi) + omurga + iskelet pabuclari. Cihazlar (kamera, IR, servo,
park sensoru) kendi modullerinde cizilir ve `aski()` ile tasiyiciya M2 vidali kisa kolla baglanir.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import demet
import iskelet_olcu as isk
import moduller
import ortak as o
import tutucu as tt
from demet import soket
from ortak import G, Q

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
C = 'carrier'


def g_from_mb(mb, name, coll, mats):
    ob = mb.to_object(name + "__tmp", mats, None)
    g = G(name, coll)
    g.bm.from_mesh(ob.data)
    g.mats = list(mats)
    me = ob.data
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return g


ENGEL = []          # [(p, n)] park sensoru eksenleri (dunya): tasiyici cubuklari bu silindirlerden gecmez


def engel_yukle():
    ENGEL[:] = [(Vector(v['p']), Vector(v['n'])) for v in o.anchors_load().get('park', {}).get('sensorler', {}).values()]


KUTU = []           # [(lo, hi)] dunya kutulari: tasiyici agaci bu hacimlerden gecmez (kart, fis, tornavida yolu)


def kam_cerceve(win, up=0.0):
    """Kameranin yerel eksen takimi (elektronik.camera ile ayni): X = yana, Y = cam normalinin tersi (iceri), Z = yukari."""
    q, n = win['quad'], win['n']
    c = sum(q, Vector()) / 4 + (q[0] - q[3]).normalized() * up
    u = (q[1] - q[0]).normalized()
    if u.cross(-n).z < 0:
        u = -u
    return o.frame(c, u, -n)


def engelli(a, b, pay=.45):
    """a-b cubugu bir park sensorunun govdesinden (O15.9 x 12 mm + pay) ya da yasak bir kutudan geciyor mu?"""
    for lo, hi in KUTU:
        k = max(2, int((b - a).length / .15))
        for i in range(k + 1):
            q = a + (b - a) * (i / k)
            if all(min(lo[j], hi[j]) - .25 < q[j] < max(lo[j], hi[j]) + .25 for j in range(3)):
                return True
    for p, n in ENGEL:
        if min((a - p).length, (b - p).length) > (b - a).length + 3.0:
            continue
        k = max(2, int((b - a).length / .15))
        for i in range(k + 1):
            q = a + (b - a) * (i / k)
            ax = (p - q).dot(n)
            if -.2 - pay < ax < 1.3 + pay and ((q - p) + n * ax).length < .80 + pay:
                return True
    return False


PED = {}            # park sensoru adi -> dict(p = ped ust yuzu merkezi, n, r): sensor tutucusunun kulagi buraya vidalanir
PED_R, PED_D = 1.5, .65     # pedin sensor ekseninden uzakligi; ped ust yuzunun panel dis yuzunden EN AZ derinligi
YUZEY = []                  # ham dis yuzey BVH'i (isiklar verir): ped + kulak + vida basi kabugun (3 mm) 5 mm altinda kalacak kadar derine iner


def sensor_pedleri(g, tad, bagli, ek=None):
    """Bu tasiyicidaki her park sensoru icin sensor eksenine DIK, govdenin 15 mm yaninda insertli ped + agaca baglanti kolu.
    Sensor tutucusunun kulagi pede disaridan (panel tarafindan) tek M2 ile vidalanir: tornavida ekseni sensor eksenine paralel,
    govdenin 7 mm disinda; tezgahta (panel yokken) onu bos."""
    hepsi = [(ad, v['p'], v['n']) for ad, v in o.anchors_load().get('park', {}).get('sensorler', {}).items()
             if ('carrier_front' if ad[0] == 'F' else 'carrier_rear' if ad[0] == 'R' else 'carrier_side_' + ad[-1]) == tad]
    for ad, p, n in hepsi + list(ek or []):
        p, n = Vector(p), Vector(n).normalized()
        en = None
        for k in bagli:
            rv = (k - p) - n * (k - p).dot(n)
            if rv.length < .3:
                continue
            r_ = rv.normalized()
            D_ = PED_D
            while YUZEY and D_ < 1.1:                      # panel egri: pedin ve kulagin her noktasi dis yuzeyin >= 8,5 mm altinda (kabuk 3 + pay 0,5 + bas 2 + kulak 2 + 1)
                ok_ = True
                for a_ in (.5, 1.0, 1.5, 2.0):
                    for b_ in (-.45, 0, .45):
                        q_ = p - n * D_ + r_ * a_ + n.cross(r_) * b_
                        h_ = YUZEY[0].find_nearest(q_, 3.0)
                        if h_[0] is not None and (h_[0] - q_).dot(h_[1]) < .85:
                            ok_ = False
                if ok_:
                    break
                D_ += .05
            c = p - n * (D_ + .15) + r_ * PED_R
            d = (k - c).length + (50.0 if engelli(k, c) else 0.0) + (D_ - PED_D) * 4
            if en is None or d < en[0]:
                en = (d, rv.normalized(), c)
        if en is None:
            continue
        _d, r, c = en
        R = Matrix((r, n.cross(r), n)).transposed()
        g.box(c, (1.0, .9, .3), C, rot=R)
        g.cyl(c + n * .05, .13, .22, 'brass', d=n, seg=6)
        agac(g, list(bagli), [(c - n * .05,)])
        PED[ad] = dict(p=list(c + n * .15), n=list(n), r=list(r))


def agac(g, kok, uclar, w=.45, h=.3, m=C):
    """kok: omurga dugumleri (bagli). uclar: [(a,) | (a, b)] baglanacak noktalar / kirisler. En yakin bagli dugume cubukla baglar."""
    bagli = [Vector(k) for k in kok]
    kalan = [tuple(Vector(p) for p in u) for u in uclar]
    while kalan:
        en = None
        for i, u in enumerate(kalan):
            for j, p in enumerate(u):
                for k in bagli:
                    d = (p - k).length + (50.0 if engelli(k, p) else 0.0)
                    if en is None or d < en[0]:
                        en = (d, i, j, k)
        d, i, j, k = en
        u = kalan.pop(i)
        if d > 50.0:
            print("TASIYICI %s: park sensorunu dolanamayan cubuk %s" % (g.name, [round(c, 1) for c in u[j]]))
            d -= 50.0
        if d > .05:
            g.bar(k, u[j], w, h, m)
        if len(u) == 2:
            g.bar(u[0], u[1], w, h, m)
        bagli += list(u)
    return bagli


def led_uclari(slots, pred, bvh=None):
    """Yuva arkaliklarinin baglanti noktalari: 'face' -> arka kiris (a, b); 'top' -> serit alti orta nokta."""
    out = []
    for sl in slots:
        if not pred(sl):
            continue
        if sl['kind'] == 'face':
            a, b, _w = o.slot_axis(sl['quad'])
            n = sl['n']
            off = n * (sl['depth'] + .25)
            out.append((a - off, b - off))
        else:
            st = sl['top_strip']
            c = sum(st, Vector()) / 4
            out.append(((st[0] + st[3]) / 2 - Z * .33, (st[1] + st[2]) / 2 - Z * .33))
    return out


def kart(coll, ad, c, R, w, l, col='pcb_zone'):
    """Kart: yerel X = genislik, Y = boy, Z = ust yuz normali; c = ust yuz merkezi."""
    M = Matrix.Translation(c) @ R.to_4x4()
    g = G(ad, coll, M)
    g.box((0, 0, -.08), (w, l, .16), col)
    return g


def mcu(g, x, y, can=(1.35, 0.0)):
    g.box((x, y, .05), (1.56, 1.76, .1), 'pcb_black')                       # ESP32-S3-MINI-1
    g.box((x, y - .15, .22), (1.3, 1.25, .24), 'silver')
    g.box((x + can[0], y + can[1], .09), (.5, .4, .18), 'chip')              # CAN alici-verici


def buck(g, x, y, w=1.0):
    g.box((x, y, .25), (w, w, .5), 'chip')
    g.cyl((x - w * .95, y, .35), .28, .7, 'cap', seg=12)
    g.box((x, y + w * .85, .12), (.9, .35, .24), 'fuse')


def kenar_soket(g, liste, yon, kenar, u=Z):
    """liste: [(ad, tip, konum)]: kart kenarina yatik soketler. yon: 'x+','x-','y+','y-' (yerel)."""
    for ad, tip, t in liste:
        hz = demet.FIS[tip]['sok'][2] / 2 if 'sok' in demet.FIS[tip] else .13
        if yon[0] == 'y':
            sg = 1 if yon[1] == '+' else -1
            soket(g, ad, tip, (t, sg * kenar, hz), Vector((0, sg, 0)), u)
        else:
            sg = 1 if yon[1] == '+' else -1
            soket(g, ad, tip, (sg * kenar, t, hz), Vector((sg, 0, 0)), u)


# ----------------------------------------------------------------------------
def on(g, coll, slots, bars):
    """M-ON: taban tabla (ZONE_F) + dik perde (kamera) + V bandi kanat kirisleri + iskelet pabuclari."""
    ZF = isk.ZF
    zf0, zf1 = ZF['s']
    zt = ZF['z'] - .16 - .34                                              # tabla ust yuzu 2.80
    g.box(Q(0, (4.75 + 9.95) / 2, zt - .08), (2 * ZF['hw'] + .5, 9.95 - 4.75, .16), C)
    for sg in (1, -1):
        for s_ in (zf0 + .3, zf1 - .3):
            g.cyl(Q(sg * (ZF['hw'] - .3), s_, zt + .17), .2, .34, C, seg=8)
            g.cyl(Q(sg * (ZF['hw'] - .3), s_, zt + .2), .13, .3, 'brass', seg=6)
    PS = 4.9
    zb1 = 6.9
    # dik perde: ortasi acik (34 mm). Kamera kendi braketiyle (kam_braket_on) bu agizdan ARKADAN girer, 2 x M2.5 ile perdeye vidalanir:
    # baska kamera denenecekse yalniz braket basilir. Kablo agzin altindan gecer.
    for sg in (1, -1):
        g.box(Q(sg * 2.76, PS, (zt - .16 + zb1) / 2), (2.08, .3, zb1 - zt + .16), C)
        g.box(Q(sg * 1.95, PS, zb1 + .1), (.46, .3, .9), C)
    g.box(Q(0, PS, (zt - .16 + 3.6) / 2), (3.6, .3, 3.6 - zt + .16), C)
    g.box(Q(0, PS, 7.35), (4.36, .3, .4), C)                              # ust kopru: kamera cikis yolunun ustunde
    for sg in (1, -1):
        g.bar(Q(sg * 3.65, PS + .15, 5.2), Q(sg * 3.65, 7.6, zt), .3, .3, C)   # kosebent: ZONE_F kose vidasinin (x 3,2) tornavida ekseninin disinda
    wins = o.windows()
    Mc = kam_cerceve(wins['cam_glass_front'])                              # kameranin KENDI ekseni (cam normaline egik): direkler kart deliklerine tam gelir
    kc_ = Mc.translation                                                   # kamera vidalarinin tornavida koridoru (kartin onu, 80 mm): agac kollari buradan gecmez
    KUTU_ON = [(Vector((-1.3, Q(0, .5, 0).y, kc_.z - 1.0)), Vector((1.3, Q(0, 5.0, 0).y, kc_.z + 1.45))),
               (Vector((-1.45, Q(0, 5.0, 0).y, kc_.z - 1.0)), Vector((1.45, Q(0, PS + 8.4, 0).y, kc_.z + 1.8)))]          # perdenin ARKASI: tornavida + takma yolu
    kb = G("kam_braket_on", coll, Mc)
    ya = wins['cam_glass_front']['mercek'] + 2.21                          # kameranin arka yuzu
    kb.box((0, ya + .15, 0), (3.24, .3, 2.5), C)
    for sg in (1, -1):
        kb.box((sg * 1.51, (ya + 5.0) / 2, 0), (.22, 5.0 - ya, 1.6), C)
        fl = Mc.inverted() @ Q(sg * 2.02, PS + .30, kc_.z + .42)
        kb.box(fl, (1.24, .3, 1.5), C, rot=Mc.to_3x3().inverted())         # kulak: perdenin arka yuzune duz oturur
        p = Q(sg * 2.2, PS + .15, kc_.z + .42)
        tt.kulak(g, p, -Y, None, olcu='M2.5', L=.5, mat=C)
        tt.bagla(coll, 'v_kamon_%d' % (5 if sg > 0 else 6), 'kam_braket_on', 'carrier_front', p, -Y, 'M2.5x6', 'tezgah', t=.3)
    ek_ = (Mc.to_3x3() @ Y).normalized()
    for i, (sx, sz) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        # vida ARKADAN (braket tabani acik): braket + kameranin arka kapagi + kart, on yuzde M2 somun
        p = Mc @ Vector((sx * 1.05, ya, sz * 1.05))
        kb.cyl((sx * 1.05, ya - .75 - .08, sz * 1.05), .2, .16, 'steel', d=Y, seg=6)
        tt.bagla(coll, 'v_kamon_%d' % (i + 1), 'camera_front', 'kam_braket_on', p, -ek_, 'M2x12', 'tezgah', t=.3,
                 somun='M2 somun kartin on yuzunde; tornavida arkadan')
    kb.done()
    # iskelet pabuclari: altta burun besigi ayaklarina (alttan), ustte T0 koprusunun on yuzune (onden). Ayar yarigi +-1 mm.
    for i, sg in enumerate((1, -1)):
        p = Q(sg * 4.45, 9.3, zt)
        g.box(p - Z * .15 - X * sg * .35, (1.8, .8, .3), C)
        tt.bagla(coll, 'v_on_%d' % (i + 1), 'carrier_front', 'frame_nose_cradle', p, Z, 'M3x8', 'tezgah', t=.3, ayar='yarik +-1 mm (x)')
        pt = Q(sg * 4.75, isk.S_T0 - .25, isk.ZB0)
        g.bar(Q(sg * 4.45, 8.6, zt - .1), pt - Y * .15 - Z * .5, .5, .3, C)
        g.box(Q(sg * 4.1, 8.6, zt - .15), (1.2, .6, .3), C)
        tt.pabuc(g, pt, Y, kok=pt - Y * .15 - Z * .5, t=.3, mat=C)
        tt.bagla(coll, 'v_on_%d' % (i + 3), 'carrier_front', 'frame_kulak_on', pt, Y, 'M3x8', 'tezgah', t=.3, ayar='yarik +-1 mm (z)')
    kok = [Q(sg * 3.4, PS, z_) for sg in (1, -1) for z_ in (6.7, 3.9)] + [Q(sg * 1.95, PS, 7.35) for sg in (1, -1)]
    uc = led_uclari(slots, lambda s: s['chain'] == 0)
    for ib in bars:
        q, n = ib['guide'], ib['n']
        c = sum(q, Vector()) / len(q)
        if ib['sid'] == 'FC':                                              # orta hava girisi rafi: kol kameranin ALTINDAN sag perdeye gider (V bandina baglanan kol seridin ve kameranin takma yolunu kesiyordu)
            a_ = c - n * .46 - X * 1.6
            a_.z -= .16
            g.bar(a_, Q(-2.0, PS, a_.z), .36, .35, C)
            continue
        uc.append((c - n * .66,))
    KUTU[:] = KUTU_ON
    gw_ = o.small_windows()['gun']
    sensor_pedleri(g, 'carrier_front', agac(g, kok, uc), ek=[('ir_gun', sum(gw_['quad'], Vector()) / 4, gw_['n'])])
    KUTU[:] = []
    A = {}
    # ZONE_F (70 x 45 mm): tablada yatay
    gk = kart(coll, "zone_F", Q(0, (zf0 + zf1) / 2, ZF['z']), Matrix.Identity(3), 7.0, 4.5)
    mcu(gk, -1.9, .9, can=(1.35, -1.2))                                    # CAN cipi ve dusurucu, ZF_X9 soketine yer acmak icin kaydi
    buck(gk, 2.2, -.35)
    # ZF_X9, burun panelindeki NP_X9 (x 0, s 8,55; asagi bakar) ile AYNI EKSENDE: X9 4 cm duz ara kablo (eskiden 6,7 mm kaciklik 15 cm'lik dongu istiyordu)
    # fisler kartin USTUNDE dik: burun kaputu acikken yukaridan takilir (kenar fisi on diferansiyele / tampona carpiyordu)
    for ad, tip, x_, y_ in (('ZF_X1', 'mf8', 2.1, 1.55), ('ZF_X9', 'nf8', 0.0, .9), ('ZF_FL1', 'nf5', -1.9, 1.55),
                            ('ZF_FP1', 'xh3', 2.35, -1.6), ('ZF_FP2', 'xh3', 1.27, -1.6), ('ZF_FE5', 'xh4', 0.0, -1.6), ('ZF_FP3', 'xh3', -1.27, -1.6), ('ZF_FP4', 'xh3', -2.35, -1.6)) + \
            ((('ZF_FE1', 'servo', -2.9, .1),) if moduller.OPSIYON['kalkan'] else ()):
        soket(gk, ad, tip, (x_, y_, demet.FIS[tip]['sok'][1] if 'sok' in demet.FIS[tip] else .87), Z, Y)
    gk.done()
    for i, (sg, s_) in enumerate(((1, zf0 + .3), (-1, zf0 + .3), (1, zf1 - .3), (-1, zf1 - .3))):
        tt.bagla(coll, 'v_zonef_%d' % (i + 1), 'zone_F', 'carrier_front', Q(sg * (ZF['hw'] - .3), s_, ZF['z']), -Z, 'M2.5x6', 'tezgah', t=.16)
    return A


def arka(g, coll, slots):
    """M-ARKA: enine kiris + iki kol (T3'e) + dik perde (park kamerasi, ZONE_R) + sarj portu koprusu + stop bandi yuvalari."""
    K = tt.ARKA_KIRIS
    (ks0, ks1), (kz0, kz1), hx = K['s'], K['z'], K['hx']
    sm, zm = (ks0 + ks1) / 2, (kz0 + kz1) / 2
    g.box(Q(0, sm, zm), (2 * hx, ks1 - ks0, kz1 - kz0), C)
    z3 = isk.lon_z(isk.S_T3) + .17 + .25                                  # T3 kirisi ust yuzu
    for i, sg in enumerate((1, -1)):
        p3 = Q(sg * 6.6, isk.S_T3, z3)
        g.bar(Q(sg * 6.6, sm, kz1 - .1), Q(sg * 6.6, 48.3, z3 + .15), .5, .3, C)
        g.bar(Q(sg * 6.6, 48.3, z3 + .15), Q(sg * 6.6, isk.S_T3 - .4, z3 + .15), .9, .3, C)
        tt.bagla(coll, 'v_arka_%d' % (i + 1), 'carrier_rear', 'frame_nodes', p3, -Z, 'M3x8', 'tezgah', t=.3, ayar='yarik +-1 mm (s)')
        pl = Q(sg * 7.4, sm, kz0)
        tt.bagla(coll, 'v_arka_%d' % (i + 3), 'carrier_rear', 'frame_kulak_arka', pl, -Z, 'M3x10', 'tezgah', t=kz1 - kz0, ayar='yarik +-1 mm (s)')
    ZR = tt.ZR
    (x0, x1), (z0, z1), sf = ZR['x'], ZR['z'], ZR['s']
    PS = ks1 + .15                                                         # perde ekseni
    # perde = CERCEVE (orta serit + alt ray + ust kose pabuclari): ZONE_R'nin ARKA yuzundeki fisler perdeden gecer
    g.box(Q(0, PS, (z0 - .15 + kz0) / 2), (3.2, .3, kz0 - z0 + .15), C)
    g.box(Q((x0 + x1) / 2, PS, z0), (x1 - x0 + .3, .3, .3), C)
    for xk in (x0 + .3, x1 - .3):
        g.box(Q(xk, PS, (8.5 + kz0) / 2), (.6, .3, kz0 - 8.5), C)
        g.box(Q(xk, PS, z0 + .3), (.6, .3, .6), C)
    wins = o.windows()
    Mc = kam_cerceve(wins['cam_glass_rear'])
    # park kamerasi kendi braketinde (kam_braket_arka): baska kamera denenecekse yalniz braket basilir. Braket perdeye arkadan 2 x M2;
    # kamera brakete altta 2 x M2 (arkadan), ustteki iki deligi braketin O1,8 pimlerine gecer (ustte tornavidaya yer yok: port karti)
    ya = wins['cam_glass_rear']['mercek'] + 2.21
    yb = (Mc @ Vector((0, ya, 0))).y                                       # kameranin arka yuzu
    y0 = Q(0, PS + .15, 0).y                                               # perdenin arka yuzu
    ek = (Mc.to_3x3() @ Y).normalized()
    kb = G("kam_braket_arka", coll)
    kb.box(Vector((0, (yb + y0) / 2, (5.95 + 9.62) / 2)), (2.5, yb - y0, 9.62 - 5.95), C)
    for k, sx in enumerate((-1, 1)):
        p = Mc @ Vector((sx * 1.05, ya, -1.05))
        kb.cyl(p + ek * .18, .16, .35, 'brass', d=ek, seg=8)
        tt.bagla(coll, 'v_kamarka_%d' % (k + 1), 'camera_rear', 'kam_braket_arka', p, ek, 'M2x10', 'tezgah', t=.75)
        pu = Mc @ Vector((sx * 1.05, ya, 1.05))
        kb.cyl(pu - ek * .3, .09, .62, 'steel', d=ek, seg=8)
        tt.kayit('p_kamarka_%d' % (k + 1), 'pim', 'camera_rear', 'kam_braket_arka', pu, ek, 'D1,8 pim', 'tezgah')
        pa = Vector((sx * .95, y0, 6.4))
        tt.kulak(g, pa, -Y, None, olcu='M2', L=.35, mat=C)
        tt.bagla(coll, 'v_kamarka_%d' % (k + 3), 'kam_braket_arka', 'carrier_rear', pa, -Y, 'M2x8', 'tezgah', t=round(yb - y0, 3))
    kb.done()
    # sarj portu koprusu: kiristen arkaya, port kartinin iki vida gobegi
    el = o.anchors_load().get('elektronik', {})
    s0p, zkp = el.get('port_karti', [51.7, 9.9])
    for dx_, ds_ in tt.PORT_VIDA:                                          # iki ray: kameranin iki yanindan kirise; arka uclar kartin vidasiz dayanagi
        pb, pr_ = Q(dx_, s0p + ds_, zkp - .16), Q(dx_, s0p + .5, zkp - .16)
        g.cyl(pb - Z * .25, .22, .5, C, seg=8)
        g.cyl(pr_ - Z * .25, .2, .5, C, seg=8)
        g.bar(pr_ - Z * .37, pb - Z * .37, .36, .25, C)
        g.bar(pb - Z * .37, Q(dx_, sm, kz1 - .1), .36, .25, C)
    kok = [Q(x_, sm, kz1 - .1) for x_ in (-hx + .2, -4.7, 4.7, hx - .2)]
    # stop bandi kollari port kartinin, sarj portunun ve X5 fisinin hacminden gecmez
    fx, fs, fz = tt.FREN_VIDA
    kose_ = [(Q(sg * 12.0, 52.3, 6.9), Q(sg * 13.8, 54.5, 9.0)) for sg in (1, -1)]      # stop bandi ucu ile R1 / R4 pedi arasi: dogrudan inen kol kabuktan disari cikar
    kose_ += [(Q(sg * 5.0, 52.4, 6.9), Q(sg * 8.0, 54.5, 9.0)) for sg in (1, -1)]         # stop bandi kolu ile R2 / R3 pedi arasi: ayni neden
    KUTU[:] = kose_ + [(Q(-2.0, s0p - 1.95, zkp - 1.0), Q(4.6, s0p + .75, zkp + 1.3)), (Q(fx - .3, fs, fz - .3), Q(fx + .3, 58.0, fz + .3)),
               (Q(fx - .3, fs, fz - .3), Q(fx + .3, fs + .3, 11.0))]         # hava freni kulagi + tornavida yolu
    sensor_pedleri(g, 'carrier_rear', agac(g, kok, led_uclari(slots, lambda s: s['chain'] == 3)))
    KUTU[:] = []
    # ZONE_R (80 x 50 mm): perdenin on yuzunde dik; yerel X = +x, Y = z, ust yuz one (-s) bakar
    R = Matrix((X, Z, -Y)).transposed()
    cz = Q((x0 + x1) / 2, sf, (z0 + z1) / 2)
    gk = kart(coll, "zone_R", cz, R, x1 - x0, z1 - z0)
    mcu(gk, -1.6, .6)
    buck(gk, 2.2, -1.4)
    buck(gk, -.2, -1.4, .8)
    # fisler kartin yuzunde dik, one bakar (kart dik durdugu icin kenar fisinin ustunde / yaninda kablo donusune yer yok)
    OP = moduller.OPSIYON
    # IKI YUZLU kart (kule ile perde arasi 14 mm: dik fis sigmaz). ON yuz: X2 (kanaldan gelir, +x'e yatik) + stop bandi (sol kenar).
    # ARKA yuz (perde cercevesinin icinden): yuzgec, park sensorleri, sarj halkasi: bunlarin hepsi perdenin arkasina gider.
    soket(gk, 'ZR_X2', 'mf8', (1.76, 1.2, demet.FIS['mf8']['sok'][2] / 2), X, Z)          # (1.65'ti: kablo sol ust kose vidasinin basina 0,2 mm giriyordu)
    kenar_soket(gk, (('ZR_RL4', 'nf5', -.1),), 'x+', 4.0)
    for ad, tip, sx_, y_ in (('ZR_X4L', 'nf6d', 1, 1.3), ('ZR_RP1', 'xh3', 1, .2), ('ZR_RP2', 'xh3', 1, -.95),
                             ('ZR_X4R', 'nf6e', -1, 1.3)):
        soket(gk, ad, tip, (1.6 if sx_ > 0 else -3.6, y_, -.16 - demet.FIS[tip]['sok'][2] / 2), X * sx_, -Z)
    for ad, y_ in (('ZR_RRING', .42), ('ZR_RP3', -.3), ('ZR_RP4', -1.02)):          # sag sutun: XH dik durur (dar yuzu 6 mm)
        soket(gk, ad, 'xh3', (-3.6, y_, -.16 - demet.FIS['xh3']['sok'][0] / 2), -X, Y)
    kenar_soket(gk, ((('ZR_RE2', 'servo', 1.6),) if OP['hava_freni'] else ()) + ((('ZR_RE8', 'servo', .6),) if OP['sarj_kapak_servo'] else ()) + ((('ZR_RTC', 'ph4', -.5),) if OP['sht40'] else ()), 'x-', 4.0)
    gk.done()
    for i, (sx, sz) in enumerate(((1, 1), (-1, 1), (1, -1), (-1, -1))):
        p = cz + X * sx * ((x1 - x0) / 2 - .3) + Z * sz * ((z1 - z0) / 2 - .3)
        g.rod(p + Y * .16, Vector((p.x, Q(0, PS - .15, 0).y, p.z)), .2, C, seg=8)
        tt.bagla(coll, 'v_zoner_%d' % (i + 1), 'zone_R', 'carrier_rear', p, Y, 'M2.5x6', 'tezgah', t=.16)


def yan(g, coll, slots, sg, bvh):
    """M-YAN: ust ray + alt ray + iki dik direk; cember ve esik kulaklarina DISTAN vidalanir (panel takilmadan once)."""
    sd = 'L' if sg > 0 else 'R'

    def wall(s, z):
        hit = bvh.ray_cast(Q(sg * 5.0, s, z), X * sg)
        return (abs(hit[0].x) - o.SKIN) if hit[0] is not None else 12.0
    S0, S1, ZU, ZL = 21.0, 34.95, 8.6, 3.55
    def ray_x(z, pay, zy):
        # duz ray, egri yan duvarin ic yuzunden her yerde >= 4,5 mm iceride (ray yuksekligi boyunca): uc noktalar yetmez, duvar arada iceri bombeli
        x0_, x1_ = wall(S0, z) - pay, wall(S1, z) - pay
        du = 0.0
        for i_ in range(15):
            f_ = i_ / 14.0
            for dz_ in (-zy, 0, zy):
                du = max(du, x0_ + (x1_ - x0_) * f_ + .45 - wall(S0 + (S1 - S0) * f_, z + dz_))
        return x0_ - du, x1_ - du
    xu0, xu1 = wall(S0, ZU) - 1.0, wall(S1, ZU) - 1.0        # (ray_x ile iceri kaydirmak cemberlere 2,3 mm giriyordu: panel cebi bosalt.py'de)
    xl0, xl1 = wall(S0, ZL) - 1.15, wall(S1, ZL) - 1.15       # (ray_x ile iceri almak on / arka cemberlere 2,3 mm giriyor: iki kez denendi)
    a0, a1 = Q(sg * xu0, S0, ZU), Q(sg * xu1, S1, ZU)
    b0, b1 = Q(sg * xl0, S0, ZL), Q(sg * xl1, S1, ZL)
    g.bar(a0, a1, .25, 1.4, C)
    g.bar(b0, b1, .25, .8, C)
    for a, b in ((a0, b0), (a1, b1)):
        zs = (7.2, 5.6)
        pts = [a] + [Q(sg * (wall(o.s_of(a), z_) - 1.0), o.s_of(a), z_) for z_ in zs] + [b]
        for p, q in zip(pts, pts[1:]):
            g.bar(p, q, .8, .25, C)
    kok = [a0 + (a1 - a0) * t for t in (0, .25, .5, .75, 1)] + [b0 + (b1 - b0) * t for t in (0, .25, .75, 1)]          # alt rayin ortasi yan vidanin: esik kolu oradan cikmaz
    yp_ = lambda s: s['chain'] == 2 and sum(s['quad'], Vector()).x * sg > 0
    uc_ = led_uclari(slots, yp_)
    sensor_pedleri(g, 'carrier_side_' + sd, agac(g, kok, uc_))
    for sl, u2 in zip([s for s in slots if yp_(s)], uc_):                     # isik yuvasi uc tirnaklari: arka kiristen difuzorun iki ucuna (difuzor tasiyicida durur, panelde degil)
        if sl['kind'] != 'face':                                              # esik (alt) difuzoru alt panelin dudaginda durur: tirnak alt panele carpar
            continue
        a_, b_, _w = o.slot_axis(sl['quad'])
        for u_ in u2:
            e_ = a_ if (u_ - a_).length < (u_ - b_).length else b_
            g.bar(u_, e_ - sl['n'] * (o.SKIN + .16), .3, .25, C)      # tirnak difuzor tablasinin ARKASINDA biter (icine girince difuzor yandan takilamiyordu)
    for i, (s_, z_, kk) in enumerate(((S0, ZU, a0), (S1, ZU, a1), (28.2, ZL + .15, (b0 + b1) / 2))):
        w_ = min(wall(s_, z_ + dz_) for dz_ in (-.3, 0, .15, .3)) if i == 2 else wall(s_, z_)      # esik kivriminda duvar 5 mm'de 8 mm iceri girer: bas ve pabuc kenari da kabugun icinde
        p = Q(sg * min(w_ - .75, abs((kk.x)) - .13), s_, z_)      # oturma yuzu rayin IC yuzu: kulak raya girmez, vida basi (3 mm) panelin ic yuzunden >= 4 mm iceride
        tt.pabuc(g, p, -X * sg, kok=kk, t=.25, mat=C)
        tt.bagla(coll, 'v_yan_%s_%d' % (sd, i + 1), 'carrier_side_' + sd, 'frame_kulak_yan_' + sd, p, -X * sg, 'M3x8', 'tezgah', t=.25)
    # yan modul karti (45 x 18 mm): ust rayin ic yuzunde dik; yerel X = s, Y = z, ust yuz iceri bakar
    pm = (a0 + a1) / 2
    cz = Vector((pm.x - sg * .45, Q(0, 27.0, 0).y, ZU))
    R = Matrix((Y * sg, Z, -X * sg)).transposed()
    gk = kart(coll, "yan_karti_" + sd, cz, R, 4.5, 1.8, 'pcb_black')
    # fisler kisa kenarlarda, ray boyunca: one bakan kenarda on sensor + LED, arkaya bakan kenarda X3 + arka sensor
    pf, pr = ('Y%s_P1' % sd, 'Y%s_P2' % sd) if sg > 0 else ('Y%s_P2' % sd, 'Y%s_P1' % sd)
    # ON kenar: X3 (ANA KART'in on kenarindan U donusuyle gelir) + on sensor (dik duran XH); ARKA kenar: arka sensor; LED lehimi alt kenarda
    sr = 1 if sg > 0 else -1
    soket(gk, 'Y%s_X3' % sd, 'nf8d' if sg > 0 else 'nf8e', (-sr * 2.25, .3, demet.FIS['nf8d']['sok'][2] / 2), -X * sr, Z)
    # sensor fisleri kenarda degil kartin ORTASINDA sirt sirta (dik duran XH): kablo kart yuzu boyunca gider, sensore tek S ile iner
    # (kenardayken 5 cm kabloda 5 x cap yaricap + 1.5 cm kuyruk sigmiyordu)
    soket(gk, pf, 'xh3', (-sr * .45, -.58, demet.FIS['xh3']['sok'][0] / 2), -X * sr, Y)
    soket(gk, pr, 'xh3', (sr * 1.3, -.58, demet.FIS['xh3']['sok'][0] / 2), X * sr, Y)
    kenar_soket(gk, (('Y%s_LED' % sd, 'lehim', -sr * 1.0),), 'y-', .9)
    gk.done()
    for i, t in enumerate((-1.9, 1.9)):
        p = cz + Y * sg * t - (Z * .62 if sg * t < 0 else Z * 0)             # on uctaki vida X3 soketinin altinda (soket govdesi tornavida ekseninin disinda)
        g.rod(p + X * sg * .16, p + X * sg * .33, .2, C, seg=8)
        tt.bagla(coll, 'v_yan_%s_%d' % (sd, i + 4), 'yan_karti_' + sd, 'carrier_side_' + sd, p, X * sg, 'M2x5', 'tezgah', t=.16)


# ----------------------------------------------------------------------------
class Taban:
    """Baska moduldeki tasiyici nesnelerinin BVH'si: cihaz askilari en yakin noktaya baglanir."""

    def __init__(self, modul='isiklar', adlar=None):
        import os
        self.bvh = {}
        path = os.path.join(o.OUT_DIR, modul + ".blend")
        if not os.path.exists(path):
            return
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = [n for n in src.objects if (adlar is None and n.startswith('carrier_')) or (adlar and n in adlar)]
        for ob in dst.objects:
            if ob is None or ob.type != 'MESH':
                continue
            M = ob.matrix_world
            self.bvh[ob.name] = BVHTree.FromPolygons([M @ v.co for v in ob.data.vertices], [list(p.vertices) for p in ob.data.polygons])
            me = ob.data
            bpy.data.objects.remove(ob)
            if me.users == 0:
                bpy.data.meshes.remove(me)

    def ekle(self, ob):
        M = ob.matrix_world
        self.bvh[ob.name] = BVHTree.FromPolygons([M @ v.co for v in ob.data.vertices], [list(p.vertices) for p in ob.data.polygons])

    def yakin(self, ad, p):
        co, n, _i, d = self.bvh[ad].find_nearest(Vector(p))
        return co, n, d


def aski(coll, g, taban, tad, p, vid, olcu='M2x6', w=.45, h=.25, m=C, maks=6.0, govde=None):
    """g (dunya p noktasindan) tasiyici `tad`a kol + kokte vida. Doner: kok noktasi.
    Vida ARKADAN: basi tasiyicinin oteki yuzunde, kolun ucundaki inserte girer; tornavida tasiyicinin arkasindan gelir (onden girseydi
    tornavida ekseni cihazin govdesinden gecerdi). Kol, en yakin noktaya degil, bu sarti saglayan EN YAKIN noktaya gider:
    tasiyici orada <= 6 mm kalin ve arkasinda 80 mm x O6 mm tornavida yolu tasiyicinin kendisinden bos."""
    p = Vector(p)
    bv = taban.bvh[tad]
    Mi = g.M.inverted()

    def cikis(co, e):
        # tasiyici ust uste binen kutulardan olusur (ic yuzler de var): cikis = ardindan >= 2,5 mm bosluk gelen ilk yuz
        gec, o_, yol_ = [], co + e * .01, .01
        while yol_ < 1.2 and len(gec) < 30:
            h_ = bv.ray_cast(o_, e, 1.2 - yol_)
            if h_[0] is None:
                break
            yol_ += h_[3]
            gec.append(yol_)
            o_ = h_[0] + e * 1e-4
            yol_ += 1e-4
        if not gec:
            return None
        for k_, y_ in enumerate(gec):
            if k_ == len(gec) - 1 or gec[k_ + 1] - y_ > .25:
                return (y_, 0)
        return None

    def yol_bos(q, e):
        u_ = e.orthogonal().normalized()
        v_ = e.cross(u_)
        for k_ in range(7):
            o_ = q + e * .05 + (Vector() if k_ == 0 else (u_ * math.cos(k_ * math.pi / 3) + v_ * math.sin(k_ * math.pi / 3)) * .32)
            if bv.ray_cast(o_, e, 8.0)[0] is not None:
                return False
        return True
    en = None
    co0, n0, d0 = taban.yakin(tad, p)
    N = 600
    for i_ in range(N):                                    # kure uzerinde esit dagilmis yonler
        zc = 1 - 2 * (i_ + .5) / N
        rr = math.sqrt(max(0.0, 1 - zc * zc))
        ph = i_ * 2.399963
        e = Vector((rr * math.cos(ph), rr * math.sin(ph), zc))
        hh = bv.ray_cast(p, e, min(maks, d0 + 2.5))
        if hh[0] is None or (en is not None and hh[3] >= en[0]):
            continue
        if govde is not None and ((govde - hh[0]) - e * (govde - hh[0]).dot(e)).length < 1.15 and (govde - p).dot(e) > 0:
            continue
        c_ = cikis(hh[0], e)
        if c_ is None or not (.05 < c_[0] <= .6) or c_[1] > 0:
            continue
        q = hh[0] + e * c_[0]
        if not yol_bos(q, e):
            continue
        en = (hh[3], hh[0].copy(), e.copy(), c_[0], q)
    if en is not None:
        d, co, e, kal, q = en
        if d > .05:
            g.bar(Mi @ p, Mi @ co, w, h, m)
        tt.bagla(coll, vid, g.name, tad, q, -e, olcu, 'tezgah', t=round(kal + .02, 3), arkadan=True)
        return co
    co, d = co0, d0
    e = (co - p).normalized() if d > .05 else -n0
    if d > .05:
        g.bar(Mi @ p, Mi @ co, w, h, m)
    print("ASKI %s -> %s: arkadan vida icin uygun yer yok (kol %.1f cm; vida onden, tornavida govdeden gecer)" % (g.name, tad, d))
    tt.bagla(coll, vid, g.name, tad, co, e, olcu, 'tezgah', t=.2)
    return co


def panel_kulak(g, ad, PN):
    """Panellerin bu tasiyiciya baglandigi noktalarda insertli kulak / konum pimi (kol: tasiyicinin en yakin noktasina)."""
    bv = BVHTree.FromBMesh(g.bm)
    ek = []
    if ad == 'carrier_front':
        import eklentiler
        ek = [dict(karsi=ad, p=p, e=e, tur='vida', id='v_kalkan', olcu='M2') for p, e in eklentiler.kalkan_kulak()]
    for t in list(PN) + ek:
        if t['karsi'] != ad:
            continue
        p, e = t['p'], t['e']
        c = p + e * .3
        kok = bv.find_nearest(c)[0]
        kk_ = (t.get('ek') or {}).get('kulak_kok')                 # (sol, sag) elle kok: en yakin nokta tornavida / kablo yolundan geciyorsa
        if kk_:
            kok = Q(*kk_[0 if p.x > 0 else 1])
        if t['tur'] == 'vida':
            tt.kulak(g, p, e, kok, olcu=t['olcu'].split('x')[0], L=.6, mat=C)
        else:
            g.cyl(c, .32, .6, C, d=e, seg=12)
            tt.pim(g, p, -e)
            if (kok - c).length > .05:
                g.bar(c, kok, .5, .3, C)
        if (kok - c).length > 4.0:
            print("TASIYICI %s kulak %s: kol %.1f cm (uzun)" % (ad, t['id'], (kok - c).length))
