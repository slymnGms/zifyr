"""3. tur: modul tasiyicilari (isik modulu govdeleri) + bolge kartlari. isiklar.py'den cagrilir (3_Isiklar katmani).

Her tasiyici tek baski parca: LED yuvalari (serit arkaligi) + omurga + iskelet pabuclari. Cihazlar (kamera, IR, servo,
park sensoru) kendi modullerinde cizilir ve `aski()` ile tasiyiciya M2 vidali kisa kolla baglanir.
"""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import bolge_pcb
import kablo_duzeni as kd
import demet
import iskelet_olcu as isk
import algilayici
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


YAN_KAM = (21.0, 25.15) if os.environ.get('BAT_YAN_KAMERA', '1') != '0' else None      # ust rayda yan kamera yuvasinin yeri (s araligi)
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


def kart(coll, ad, c, R, w, l, col='pcb_zone', dis=None):
    """Kart: yerel X = genislik, Y = boy, Z = ust yuz normali; c = ust yuz merkezi. dis: dis hat (yerel cm), yoksa dikdortgen."""
    M = Matrix.Translation(c) @ R.to_4x4()
    g = G(ad, coll, M)
    if dis:
        g.prism(dis, -.16, 0, col)
    else:
        g.box((0, 0, -.08), (w, l, .16), col)
    return g


def bolge_kart(coll, ad, z, c, R):
    """ZONE_F / ZONE_R: dis hat, fisler ve butun govdeler cizilmis karttan (bolge_pcb). Arka yuzdeki fisin 'yukari' ekseni karttan disari."""
    K = bolge_pcb.kart(z)
    yer = lambda u, v: ((u - K.en / 2) / 10, (v - K.boy / 2) / 10)
    g = kart(coll, ad, c, R, K.en / 10, K.boy / 10, dis=[yer(*q) for q in K.dis])
    for _r, u0, u1, v0, v1, h, m in K.parcalar():
        g.box((*yer((u0 + u1) / 2, (v0 + v1) / 2), h / 20), ((u1 - u0) / 10, (v1 - v0) / 10, h / 10), m)
    for u, v, alt in K.kuyruk():                                           # delikli bacagin obur yuze cikan ucu
        g.box((*yer(u, v), KUYRUK[z] / 20 if alt else -.16 - KUYRUK[z] / 20), (.07, .07, KUYRUK[z] / 10), 'silver')
    fis = [(s_, r_, t_) for s_, (r_, t_) in bolge_pcb.FIS[z].items()] + [(s_, r_, t_) for s_, (r_, t_, o_) in bolge_pcb.EK[z].items() if moduller.OPSIYON[o_]]
    for s_, r_, t_ in fis:
        q = K.soket(r_)
        w, d, h = (v / 10 for v in q['govde'])
        yz, n = (-.16, -Z) if q['alt'] else (0.0, Z)
        gv = (w, d, h) if 'sok' in demet.FIS[t_] else None                 # servo basligi: yalniz pinler
        if q['yon']:
            soket(g, s_, t_, Vector((*yer(*q['agiz']), yz)) + n * h / 2, X * q['yon'] if abs(q['yon']) == 1 else Y * (q['yon'] // 2), n, govde=gv)
        else:
            soket(g, s_, t_, Vector((*yer(*q['agiz']), yz)) + n * d, n, Y if q['en_u'] else X, govde=gv)
    g.done()
    return K, lambda sx, sy: yer(*max(K.vida, key=lambda q: sx * q[0] + sy * q[1]))


KUYRUK = {'F': 1.8, 'R': 1.0}                                              # mm; ZONE_R'de kesilir (bolge_yer.KUYRUK), ZONE_F'de fisin kendi bacak boyu (T)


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
    zt = isk.TABLA_Z                                                      # tabla ust yuzu 2.80
    g.box(Q(0, (4.75 + 9.95) / 2, zt - .08), (2 * ZF['hw'] + .5, 9.95 - 4.75, .16), C)
    for sg in (1, -1):
        # ZONE_F'nin dort kose direkleri: ondekiler perdenin ustunde, arkadakiler T0 kollarindan iceri uzanan cubukta. Kartin alti kablolar icin bos.
        xk, zk = ZF['hw'] - .3, ZF['z'] - .16
        g.box(Q(sg * xk, (4.75 + zf0 + .55) / 2, 6.7), (.8, zf0 + .55 - 4.75, .4), C)
        g.bar(Q(sg * 4.72, 8.82, 7.3), Q(sg * 3.95, 8.82, 7.3), .3, .36, C)
        g.bar(Q(sg * 4.05, 8.82, 7.3), Q(sg * xk, zf1 - .3, 7.3), .3, .36, C)
        for s_, z_ in ((zf0 + .3, 6.7), (zf1 - .3, 7.2)):
            tt.dikme(g, Q(sg * xk, s_, zk), -Z, zk - z_ + .05, 'M2.5', C, ust=.26)      # uc O5,2: kartin bakir yasak bolgesi
        tt.dikme(g, Q(sg * 3.6, 5.55, zt - .16), Z, .55, 'M3', C)                    # burun alt panelinin vidasi (alt_taban.tasiyici_alti): tabla tek basina 1,6 mm
    PS = 4.9
    zb1 = 6.9
    # dik perde: ortasi acik (34 mm). Kamera kendi braketiyle (kam_braket_on) bu agizdan ARKADAN girer, 2 x M2.5 ile perdeye vidalanir:
    # baska kamera denenecekse yalniz braket basilir. Kablo agzin altindan gecer.
    for sg in (1, -1):
        g.box(Q(sg * 2.76, PS, (zt - .16 + zb1) / 2), (2.08, .3, zb1 - zt + .16), C)
    g.box(Q(0, PS, (zt - .16 + 3.6) / 2), (3.6, .3, 3.6 - zt + .16), C)
    # ust kopru yok: kameranin cikis yolu (z 7,0'a kadar) ile one bakan fislerin (z 7,1'den yukari) arasina sigmiyor. Iki yanagi kamera braketi (z 5,5) ve ZONE_F'nin vidalari baglar.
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
    if moduller.OPSIYON['ir_alici']:
        algilayici.ir_kol(kb, Matrix.Identity(4), 'on', ya + .30)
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
    kok = [Q(sg * 3.4, PS, z_) for sg in (1, -1) for z_ in (6.7, 3.9)] + [Q(sg * 1.95, PS, 6.75) for sg in (1, -1)]
    uc = led_uclari(slots, lambda s: s['chain'] == 0)
    for ib in bars:
        q, n = ib['guide'], ib['n']
        c = sum(q, Vector()) / len(q)
        if ib['sid'] == 'FC':                                              # orta hava girisi rafi: kol kameranin ALTINDAN sag perdeye gider (V bandina baglanan kol seridin ve kameranin takma yolunu kesiyordu)
            for sg in (1, -1):                                             # iki yandan: baski x = 0'da bolunuyor, tek kolla rafin sag yarisi bosta kaliyordu
                a_ = c - n * .46 + X * sg * 1.6
                a_.z -= .16
                g.bar(a_, Q(sg * 2.0, PS, a_.z), .36, .35, C)
            continue
        uc.append((c - n * .66,))
    KUTU[:] = KUTU_ON + [(Vector((-2.2, Q(0, 2.2, 0).y, 7.0)), Vector((2.2, Q(0, 4.7, 0).y, 8.0)))]      # one bakan uc fisin takma yolu (25 mm)
    gw_ = o.small_windows()['gun']
    sensor_pedleri(g, 'carrier_front', agac(g, kok, uc), ek=[('ir_gun', sum(gw_['quad'], Vector()) / 4, gw_['n'])])
    KUTU[:] = []
    A = {}
    # ZONE_F (70 x 45 mm): yatay, yukarida. Kablo fisleri kartin ALTINDA yatik, kenardan disari bakar: burun kaputu acikken yandan takilir; ustu burun paneline kalir
    K, kose = bolge_kart(coll, "zone_F", 'F', Q(0, (zf0 + zf1) / 2, ZF['z']), Matrix.Identity(3))
    assert abs(K.en - 20 * ZF['hw']) < .01 and abs(K.boy - 10 * (zf1 - zf0)) < .01, 'ZONE_F olcusu iskelet_olcu.ZF ile uyusmuyor'
    for i, (sx, sy) in enumerate(((1, -1), (-1, -1), (1, 1), (-1, 1))):
        p_ = kose(sx, sy)
        tt.bagla(coll, 'v_zonef_%d' % (i + 1), 'zone_F', 'carrier_front', Q(p_[0], (zf0 + zf1) / 2 + p_[1], ZF['z']), -Z, 'M2.5x6', 'tezgah', t=.16)
    burun_paneli(coll, K)
    return A


def burun_paneli(coll, K):
    """M-BURUN: 60 x 24,5 mm kart (22 mm + kosede 7,5 x 2,5 mm kulak), ZONE_F'nin uzerinde duz. X9 (2 x 6, 2,54 mm) kablosuz gecer; uc dikme hem hizalar hem titresimde fisi yukten kurtarir.
    Dikmeler karta tezgahta, kart modulden ayriyken alttan M2,5 x 5 ile baglanir: modulde tornavida yolu yoktur, gerekmez."""
    ZF, PN = isk.ZF, isk.PANEL
    ps0, ps1 = PN['s']
    L_, zp, za = ps1 - ps0, PN['z'], ZF['z'] + isk.ARA_X9                       # panel ust yuzu, alt yuzu
    M = Matrix.Translation(Q(0, (ps0 + ps1) / 2, zp))
    yer = lambda u, v, z: Q(u / 10 - ZF['hw'], ZF['s'][0] + v / 10, z)
    d = G("burun_dikme", coll)
    g = G("nose_panel", coll, M)
    hw_, (ke, kb) = PN['hw'], isk.PANEL_KULAK
    g.prism([(-hw_, -L_ / 2), (hw_, -L_ / 2), (hw_, L_ / 2), (-hw_ + ke, L_ / 2), (-hw_ + ke, L_ / 2 + kb), (-hw_, L_ / 2 + kb)], -.16, 0, 'pcb_black')
    g.box((-1.05, -.45, .1), (3.8, 1.2, .2), 'pcb_blue')                      # 0.91" OLED modulu
    g.box((-.85, -.45, .26), (2.3, .75, .12), 'screen')
    g.cyl((1.5, -.1, .22), .62, .44, 'alu', seg=20)                           # ana anahtar: isikli basmali dugme
    g.cyl((1.5, -.1, .47), .46, .1, 'led_green', seg=20)
    g.box((2.64, 0, .16), (.74, .9, .32), 'silver')                           # USB-C teshis portu: arac soluna bakar
    g.done()
    for i, (u, v) in enumerate(K.vida[4:]):                                   # M2,5 disi-disi 11 mm dikme: ZONE_F'ye alttan, panele ustten M2,5 x 5
        d.cyl(yer(u, v, (ZF['z'] + za) / 2), .27, za - ZF['z'], 'brass', seg=6)
        moduller.tutucu('g_dikme_%d' % (i + 1), 'gecme', 'burun_dikme', 'zone_F', (u / 10 - ZF['hw'], ZF['s'][0] + v / 10, ZF['z']), -Z, 'alttan M2,5 x 5, kart modulden ayriyken', 'tezgah')
        tt.bagla(coll, 'v_burun_%d' % (i + 1), 'nose_panel', 'burun_dikme', yer(u, v, zp), -Z, 'M2.5x5', 'arac', t=.16)
    d.done()
    u, v = K.T.MODEL['X9']
    c = yer(u, v, za)
    g = G("nose_panel_port", coll)                                            # X9 erkek yarisi: 2,54 mm yalitkan + 5,84 mm pimler, asagi bakar
    g.box(c - Z * .127, (1.52, .5, .254), 'chip')
    for i in range(6):
        for j in (-1, 1):
            if (i, j) != K.x9_kesik:                                          # 12. pim kesik: kart ters cevrilirse tipali delige pim gelir
                g.box(c + X * (.254 * (i - 2.5)) + Y * (.127 * j) - Z * .419, (.064, .064, .838), 'gold')
    g.done()
    moduller.tutucu('l_burun_port', 'yapistirma', 'nose_panel_port', 'nose_panel', (c.x, o.s_of(c), c.z), (0, 0, 1), 'lehim (kart altinda erkek baslik)', 'tezgah')
    moduller.tutucu('g_x9', 'gecme', 'nose_panel_port', 'zone_F', (c.x, o.s_of(c), ZF['z'] + .851), (0, 0, 1), 'pimler sokette: 2 x 6, 2,54 mm', 'arac')
    moduller.fis('X9', ('zone_F', (c.x, o.s_of(c), ZF['z'] + .851), (0, 0, 1)), ('nose_panel', (c.x, o.s_of(c), ZF['z'] + .851), (0, 0, -1)), 'baslik', 12, 'arac', sinif='saha', not_='kart-kart, kablosuz')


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
        tt.bagla(coll, 'v_arka_%d' % (i + 1), 'carrier_rear', 'frame_nodes_T3', p3, -Z, 'M3x8', 'tezgah', t=.3, ayar='yarik +-1 mm (s)')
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
        tt.dikme(kb, p, ek, (y0 - p.y) / ek.y, 'M2', C)                       # braketin kenarini vida cevresinde 1 mm genisletir
        tt.bagla(coll, 'v_kamarka_%d' % (k + 1), 'camera_rear', 'kam_braket_arka', p, ek, 'M2x10', 'tezgah', t=.75)
        pu = Mc @ Vector((sx * 1.05, ya, 1.05))
        kb.cyl(pu - ek * .3, .09, .62, 'steel', d=ek, seg=8)
        tt.kayit('p_kamarka_%d' % (k + 1), 'pim', 'camera_rear', 'kam_braket_arka', pu, ek, 'D1,8 pim', 'tezgah')
        pa = Vector((sx * .95, y0, 6.4))
        tt.kulak(g, pa, -Y, None, olcu='M2', L=.35, mat=C)
        tt.bagla(coll, 'v_kamarka_%d' % (k + 3), 'kam_braket_arka', 'carrier_rear', pa, -Y, 'M2x8', 'tezgah', t=round(yb - y0, 3))
    if moduller.OPSIYON['ir_alici']:
        algilayici.ir_kol(kb, Mc, 'arka', ya + .30)
    kb.done()
    # sarj portu koprusu: kiristen arkaya, port kartinin iki vida gobegi
    el = o.anchors_load().get('elektronik', {})
    s0p, zkp = el.get('port_karti', [51.7, 9.9])
    for dx_, ds_ in tt.PORT_VIDA:                                          # iki ray: kameranin iki yanindan kirise; arka uclar kartin vidasiz dayanagi
        pb, pr_ = Q(dx_, s0p + ds_, zkp - .16), Q(dx_, s0p + .5, zkp - .16)
        tt.dikme(g, pb, -Z, .5, 'M2', C, ust=.26, kirp=(X * (-1 if dx_ > 0 else 1), 2.6))      # ic yanda park kamerasinin karti (|x| 1,25)
        g.cyl(pr_ - Z * .25, .2, .5, C, seg=8)
        g.bar(pr_ - Z * .37, pb - Z * .37, .36, .25, C)
        g.bar(pb - Z * .37, Q(dx_, sm, kz1 - .1), .36, .25, C)
    kok = [Q(x_, sm, kz1 - .1) for x_ in (-hx + .2, -4.7, 4.7, hx - .2)]
    # stop bandi kollari port kartinin, sarj portunun ve X5 fisinin hacminden gecmez
    fx, fs, fz = tt.FREN_VIDA
    kose_ = [(Q(sg * 12.0, 52.3, 6.9), Q(sg * 13.8, 54.5, 9.0)) for sg in (1, -1)]      # stop bandi ucu ile R1 / R4 pedi arasi: dogrudan inen kol kabuktan disari cikar
    kose_ += [(Q(sg * 5.0, 52.4, 6.9), Q(sg * 8.0, 54.5, 9.0)) for sg in (1, -1)]         # stop bandi kolu ile R2 / R3 pedi arasi: ayni neden
    KUTU[:] = kose_ + [(Q(-2.0, s0p - 1.95, zkp - 1.0), Q(5.05, s0p + .75, zkp + 1.3)), (Q(fx - .3, fs, fz - .3), Q(fx + .3, 58.0, fz + .3)),
               (Q(fx - .3, fs, fz - .3), Q(fx + .3, fs + .3, 11.0))]         # hava freni kulagi + tornavida yolu
    sensor_pedleri(g, 'carrier_rear', agac(g, kok, led_uclari(slots, lambda s: s['chain'] == 3)))
    KUTU[:] = []
    # ZONE_R (80 x 47 mm): perdenin on yuzunde dik; yerel X = +x, Y = z, ust yuz one (-s) bakar
    # IKI YUZLU kart (kule ile perde arasi 14 mm: dik fis sigmaz). ON yuz: yalniz tezgahta takilan iki sol fis (stop bandi, R1).
    # ARKA yuz (perde cercevesinin icinden): X2, yuzgecler, R2-R4; aracta takilip sokulen fislerin hepsi arka servis agzindan gorunur.
    R = Matrix((X, Z, -Y)).transposed()
    cz = Q((x0 + x1) / 2, sf, (z0 + z1) / 2)
    K, kose = bolge_kart(coll, "zone_R", 'R', cz, R)
    assert abs(K.en - 10 * (x1 - x0)) < .01 and abs(K.boy - 10 * (z1 - z0)) < .01, 'ZONE_R olcusu tutucu.ZR ile uyusmuyor'
    for i, (sx, sz) in enumerate(((1, 1), (-1, 1), (1, -1), (-1, -1))):
        p_ = kose(sx, sz)
        p = cz + X * p_[0] + Z * p_[1]
        tt.dikme(g, p + Y * .16, Y, Q(0, PS + .15, 0).y - p.y - .16, 'M2.5', C, ust=.26)      # perdenin arka yuzune kadar: somun 4 mm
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
    RP = .76                                                  # ray ekseni ile kabuk arasi: 1,0 idi; yan kartin dik XH fisi bos modul kutusuna (|x| 10,4) girmesin diye 2,4 mm disarida
    xu0, xu1 = wall(S0, ZU) - RP, wall(S1, ZU) - RP        # (ray_x ile iceri kaydirmak cemberlere 2,3 mm giriyordu: panel cebi bosalt.py'de)
    xl0, xl1 = wall(S0, ZL) - 1.15, wall(S1, ZL) - 1.15       # (ray_x ile iceri almak on / arka cemberlere 2,3 mm giriyor: iki kez denendi)
    a0, a1 = Q(sg * xu0, S0, ZU), Q(sg * xu1, S1, ZU)
    b0, b1 = Q(sg * xl0, S0, ZL), Q(sg * xl1, S1, ZL)
    if YAN_KAM:                                               # rayin on parcasinin yerinde yan kameranin yuvasi durur (yan_kamera.py; ayni baski)
        g.bar(a0 + (a1 - a0) * ((YAN_KAM[1] - S0) / (S1 - S0)), a1, .25, 1.4, C)
        g.box(a0, (.25, .8, 1.4), C)                          # rayin kesilen on ucu: rayla ayni et (cubuk dikken enine doner, kulagin arkasina geciyordu)
    else:
        g.bar(a0, a1, .25, 1.4, C)
    g.bar(b0, b1, .25, .8, C)
    for a, b in ((a0, b0), (a1, b1)):
        zs = (7.2, 5.6)
        pts = [a] + [Q(sg * (wall(o.s_of(a), z_) - (RP if z_ > 7 else 1.0)), o.s_of(a), z_) for z_ in zs] + [b]
        for p, q in zip(pts, pts[1:]):
            g.bar(p, q, .8, .25, C)
    kok = [a0 + (a1 - a0) * t for t in ((0, .32, .5, .75, 1) if YAN_KAM else (0, .25, .5, .75, 1))] + [b0 + (b1 - b0) * t for t in (0, .25, .75, 1)]          # alt rayin ortasi yan vidanin: esik kolu oradan cikmaz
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
    cz = Vector((pm.x - sg * .45, Q(0, 28.2 if YAN_KAM else 27.0, 0).y, ZU))      # yan kamera varken 12 mm arkada: on ucu yuvaya girmesin
    ters = -1 if YAN_KAM else 1                                           # yan kamera varken kart duzleminde 180 derece doner: X3 arkaya bakar, kablosu kameranin arkasina girmez (ayni PCB)
    R = Matrix((Y * sg * ters, Z * ters, -X * sg)).transposed()
    gk = kart(coll, "yan_karti_" + sd, cz, R, 4.5, 1.8, 'pcb_black')
    # fisler kisa kenarlarda, ray boyunca: one bakan kenarda on sensor + LED, arkaya bakan kenarda X3 + arka sensor
    pf, pr = ('Y%s_P1' % sd, 'Y%s_P2' % sd) if sg > 0 else ('Y%s_P2' % sd, 'Y%s_P1' % sd)
    # X3 + on sensor bir kenarda, arka sensor obur kenarda, LED lehimi uzun kenarda. Kamerasiz kart X3'u one, kamerali (180 derece donuk) arkaya bakar
    sr = 1 if sg > 0 else -1
    soket(gk, 'Y%s_X3' % sd, 'nf8d' if sg > 0 else 'nf8e', (-sr * 2.25, .3, demet.FIS['nf8d']['sok'][2] / 2), -X * sr, Z)
    # sensor fisleri DIK (Nano-Fit 1x3, 10 mm; elektrik/modul/kicad/yan_*.kicad_pcb): kablo ice dogru cikar, sensore tek S ile iner
    if kd.YENI:                                                           # iki park sensoru tek 4'lu fiste
        soket(gk, 'Y%s_P1' % sd, 'nf4', (sr * .62, -.53, 1.0), Z, Y, govde=(1.094, 1.0, .634))
    for ad_, x_ in () if kd.YENI else ((pf, -.05), (pr, 1.025)):
        soket(gk, ad_, 'nf3', (sr * x_, -.53, 1.0), Z, Y, govde=(.844, 1.0, .634))
    gk.cyl((sr * .93, .28, .51), .4, 1.02, 'cap', seg=20)                    # 220 uF, O8 x 10,2 mm
    kenar_soket(gk, (('Y%s_LED' % sd, 'lehim', -sr * 1.0),), 'y-', .9)
    gk.done()
    for i, t in enumerate((-1.9, 1.9)):
        p = cz + (Y * sg * t - (Z * .62 if sg * t < 0 else Z * 0)) * ters             # on uctaki vida X3 soketinin altinda (soket govdesi tornavida ekseninin disinda)
        tt.dikme(g, p + X * sg * .16, X * sg, .39, 'M2', C, ust=.26)       # gobek ray kirisinin ICINDE biter: .33'te arka gobek kirise 0,1 mm kala havada kaliyordu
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


def aski(coll, g, taban, tad, p, vid, olcu='M2x6', w=.45, h=.25, m=C, maks=6.0, govde=None, uygun=None):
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
        if (uygun is not None and not uygun(q, e)) or not yol_bos(q, e):
            continue
        en = (hh[3], hh[0].copy(), e.copy(), c_[0], q)
    if en is not None:
        d, co, e, kal, q = en
        if d > .05:
            g.bar(Mi @ p, Mi @ co, w, h, m)
        cap = olcu.split('x')[0]
        M0, g.M = g.M, Matrix.Identity(4)
        tt.dikme(g, co, -e, .40, cap, m)                   # somun kolun ucunda; boy: tasiyicinin eti + en az 2,2 mm dis
        g.M = M0
        boy = next(b for b in (6, 8, 10, 12) if b >= (kal + .22) * 10)
        tt.bagla(coll, vid, g.name, tad, co, -e, '%sx%d' % (cap, boy), 'tezgah', t=round(kal, 3), arkadan=True)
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
