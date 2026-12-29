# -*- coding: utf-8 -*-
"""
13_YanKamera: sol ve sag yan aynanin kameralari (zifyr/dikiz-ayna.md "Yan aynalar").

Kamera: InnoMaker U20CAM-1080P, 32 x 32 mm kart, yatay 102-106 derece (secildi, ALINMADI). Delik araligi 28 mm, mercek O15 ve 20 mm: kilavuzdaki resimden olculdu (T); kamera gelince kumpasla bak.
Yuva GOVDENIN ICINDEDIR ve M-YAN tasiyicisiyla tek baskidir: ust rayin on parcasinin yerini tutar (tasiyici.YAN_KAM). Kamera ve arka kapak tezgahta ICERIDEN takilir, panel sonra ustune gelir. Mercek panelden yaklasik 4,5 mm
one cikar; cevresindeki alcak kaplama (yan_kaplama) panele yapisiktir ve elektrik tasimaz. Yuvarlak USB kablosu (K_SOL, K_SAG: kablolar.py) kapagin yarigindan kamera kartina gider.

Dosyanin sonundaki serit kablo olculeri ve yardimcilari yalniz FPV kitinindir (fpv.py: Raspberry Pi Camera Module 3 Wide, CAM/DISP 1).

YER, pi/yan_kamera.py VARSAYILAN["yer"] ile aynidir (testi: pi/tests/test_yan_kamera.py). Modeli kapatmak icin: BAT_YAN_KAMERA=0
"""
import math
import os

from mathutils import Matrix, Vector

import bmesh
import bpy
import demet
import moduller
import ortak as o
import tasiyici
import tutucu as tt
from demet import soket
from ortak import G, Q, X, Y, Z

ACIK = os.environ.get('BAT_YAN_KAMERA', '1') != '0'
YER = dict(x=13.48, y=8.92, z=4.75, yon=64.0, egim=8.0, fov=102.0)      # cm: x disa, y yerden, z akslarin ortasindan one; yon duz arkadan disa, egim asagi (derece)
S = (o.FRONT_AXLE_S + o.REAR_AXLE_S) / 2 - YER['z']                    # merceğin s'i
KART = dict(w=3.2, h=3.2, t=.16, on=2.0, boy=2.70, delik=(1.4, (-1.4, 1.4)))      # on: mercek ucundan kart on yuzune; delik z'leri kart merkezine gore
MERCEK_Z = 0.0                                                         # mercek ekseni kart merkezinden
DUVAR, ARKA = .12, 2.84                                                # yuva cidari; arka kapagin dis yuzu (mercek ucundan)
HX, HZ, KOSE = 1.76, 1.76, .10                                         # yuva dis yari olculeri, pah
ON_Y = 1.0                                                             # yuvanin on kenari (mercek ucundan): onunde yalniz mercek vardir
KAP = .12                                                              # dis kaplamanin eti

FIS_Z = -.06                                                          # USB fisinin yuksekligi: kapagin yariginin ortasi

# FPV kitinin serit kablosu: yana bukulmez ve burulmaz. Yolu yalniz duz parca, duz katlama ve kalinlik yonunde donusten kurulur.
KABLO = 50.0                                                           # cm: alinan kablo; artani akordeon olur
R_BUK, KALIN, FAY = .5, .03, .05                                       # serbest donus en az 5 mm (T); serit kalinligi; ust uste iki katin eksen araligi
HW, HW_PI = .80, .575                                                  # yari genislik: 16 mm, Pi fisinde 11,5 mm
PI_UC = {'L': (1.28, 38.63), 'R': (.66, 38.63)}                        # CAM/DISP 0 ve 1 yuvalarinin (x, s) ortasi: Pi 5 cizimi
PI_Z = tt.KAT_Z + .56


def cerceve(sg):
    """Yerel +Y kameranin ICINE (bakisin tersi), X yatay, Z yukari; sifir mercek ucu."""
    a, e = math.radians(YER['yon']), math.radians(YER['egim'])
    f = Vector((sg * math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), -math.sin(e)))      # model: arka = +Y
    y = -f
    x = y.cross(Z).normalized()
    z = x.cross(y)
    return Matrix((x, y, z)).transposed().to_4x4(), Q(sg * YER['x'], S, YER['y'])


def sekiz(hx, hz, k, y):
    return [Vector((a, y, b)) for a, b in ((hx - k, -hz), (hx, -hz + k), (hx, hz - k), (hx - k, hz), (-hx + k, hz), (-hx, hz - k), (-hx, -hz + k), (-hx + k, -hz))]


def halka(g, d0, d1, t, m):
    """Iki sekizgen kesit arasinda ince cidar: her kenar ayri disbukey parca (bosalt parca parca keser)."""
    def ic(p, y):
        q = Vector((p.x, 0, p.z))
        return Vector((p.x * (1 - t / abs(q.x) if abs(q.x) > t else 1), y, p.z * (1 - t / abs(q.z) if abs(q.z) > t else 1)))
    for i in range(8):
        j = (i + 1) % 8
        g.loft([d0[i], d0[j], ic(d0[j], d0[j].y), ic(d0[i], d0[i].y)], [d1[i], d1[j], ic(d1[j], d1[j].y), ic(d1[i], d1[i].y)], m)


def kamera(coll, sd, M, usb=False):
    g = G('yan_kamera_' + sd, coll, M)
    k, on = KART, KART['on']
    g.box((0, on + k['t'] / 2, -MERCEK_Z), (k['w'], k['t'], k['h']), 'pcb_green')
    g.box((0, on - .25, 0), (1.6, .5, 1.6), 'chip')                                 # M12 mercek yuvasi
    g.cyl((0, 1.20, 0), .68, .72, 'chip', d=Y, seg=32)                              # ayar halkasi
    g.cyl((0, .44, 0), .75, .84, 'chip', d=Y, seg=40)
    g.cyl((0, .012, 0), .60, .012, 'lens', d=Y, seg=32)
    if usb:                                                                         # 4 uclu SH1.0 USB soketi: arka yuzde dik, kapagin yarigina bakar
        soket(g, 'cam_%s_usb' % {'L': 'sol', 'R': 'sag'}[sd], 'sh4', (0, on + k['t'] + .30, FIS_Z), Y, Z)
        g.box((-.6, on + k['t'] + .05, .75), (.7, .10, .5), 'chip')                  # goruntu islemcisi
    else:
        g.box((0, on + k['t'] + .13, -.92), (2.1, .26, .52), 'chip')                # 15 pimli FPC yuvasi: arka yuzde, alt kenarda
    o.disari(g.done(), 8)                                                           # yalniz mercegin agzi panelden cikar


def yuva(coll, sd, sg, M, bv):
    """Onu mercege acik, arkaya dogru genisleyen govde. Tasiyicinin on diregine ve ust rayin kesik ucuna baglanir: tasiyiciyla tek baski."""
    C = 'carrier'
    g = G('yan_yuva_' + sd, coll, M)
    on, tam, arka = sekiz(.95, .95, .30, ON_Y), sekiz(HX, HZ, KOSE, 1.60), sekiz(HX, HZ, KOSE, ARKA - DUVAR)
    halka(g, on, tam, DUVAR, C)
    halka(g, tam, arka, DUVAR, C)
    for sx in (-1, 1):                                                              # dort direk: kart on yuzune dayanir
        for dz in KART['delik'][1]:
            g.cyl((sx * KART['delik'][0], KART['on'] - .20, dz - MERCEK_Z), .20, .40, C, d=Y, seg=10)
            g.box((sx * (KART['delik'][0] + HX - .02) / 2, KART['on'] - .20, dz - MERCEK_Z), (HX - .02 - KART['delik'][0], .40, .30), C)      # diregi yan cidara baglar: araligi 0,4 mm'ydi, baskida kopuk kaliyordu
    g.M = Matrix.Identity(4)
    bag = []
    for s_, z_ in ((tasiyici.YAN_KAM[0], 7.75), (tasiyici.YAN_KAM[1] + .12, 9.05), (tasiyici.YAN_KAM[1] + .12, 8.2)):
        co = bv.find_nearest(Q(sg * 12.2, s_, z_))[0]
        k = min((M @ Vector((a, y, b)) for a in (-HX + .06, HX - .06) for y in (1.7, 2.0, 2.3, 2.6) for b in (-1.5, -1.2, -.9, -.6, -.3, 0, .3)), key=lambda q: (q - co).length)
        g.bar(co + (co - k).normalized() * .08, k, .5, .4, C)
        bag.append((co, k))
        print('YAN KAMERA %s: bag %.1f mm' % (sd, (co - k).length * 10))
    o.disari(g.done(), 7)                                                           # omuzdaki kosesi panelden tasar: yan_kaplama orter
    co, k = bag[0]
    moduller.tutucu('k_yan_yuva_' + sd, 'yapistirma', 'yan_yuva_' + sd, 'carrier_side_' + sd, (co.x, o.s_of(co), co.z), (co - k).normalized(), 'tek baski: tasiyicinin ust rayinin on parcasi', 'tezgah',
                    butunlesik=True, arayuz=[round(co.x, 3), round(o.s_of(co), 3), round(co.z, 3)])


def kapak(coll, sd, sg, M):
    """Arka kapak: iki capraz M2 x 12 hem kapagi hem karti yuvanin direklerine ceker. Ortasinda USB fisinin gectigi yarik."""
    g = G('yan_kapak_' + sd, coll, M)
    a, b = ARKA - DUVAR + .005, ARKA                                               # yuvanin arka kenarina 0,05 mm: yuzler ayni duzlemde degil
    ust, hx = HZ - .02, HX - .02
    for sz in (-1, 1):
        g.loft(*[[Vector((x, y, sz * z)) for x, z in ((-hx, .33), (hx, .33), (hx, ust - KOSE), (hx - KOSE, ust), (-hx + KOSE, ust), (-hx, ust - KOSE))] for y in (a, b)], 'plastic')
    for sx in (-1, 1):
        g.box((sx * (hx + .42) / 2, (a + b) / 2, 0), (hx - .42, b - a, .68), 'plastic')
    arka = KART['on'] + KART['t']
    n = M.to_3x3() @ -Y
    for i, (sx, dz) in enumerate(((-sg, KART['delik'][1][0]), (sg, KART['delik'][1][1]))):
        q = Vector((sx * KART['delik'][0], 0, dz - MERCEK_Z))
        k_ = Vector((math.copysign(.7071, q.x), 0, math.copysign(.7071, q.z)))      # burc yuvanin pahli kosesine bakar: o yani duz
        hal = [Vector((.18 * math.cos(t), 0, .18 * math.sin(t))) for t in (math.pi * n_ / 8 for n_ in range(16))]
        hal = [h + q - k_ * max(0.0, h.dot(k_) - .12) for h in hal]
        g.loft([h + Y * arka for h in hal], [h + Y * a for h in hal], 'plastic')     # kapaktan karta dayama burcu
        p = M @ Vector((q.x, arka, q.z))
        tt.bagla(coll, 'v_yankam_%s_%d' % (sd, i + 1), 'yan_kapak_' + sd, 'yan_kamera_' + sd, p, n, 'M2x12', 'tezgah', t=ARKA - arka)      # burc karta, kart direge basar; vida direkte tutunur
    o.disari(g.done(), 7)
    moduller.tutucu('g_yan_kamera_' + sd, 'gecme', 'yan_kamera_' + sd, 'yan_yuva_' + sd, (p.x, o.s_of(p), p.z), n, 'dort direk ile kapak burclari arasinda', 'tezgah')


def _kati(ad, bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(ad)
    bm.to_mesh(me)
    ob = bpy.data.objects.new(ad, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _zarf(ad, nok):
    bm = bmesh.new()
    for p in nok:
        bm.verts.new(p)
    r = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=list({v for v in r['geom_interior'] + r['geom_unused'] if isinstance(v, bmesh.types.BMVert)}), context='VERTS')
    return _kati(ad, bm)


def kaplama(coll, sd, sg, M, yuz):
    """Mercegin cevresindeki alcak dis kaplama: mercekte en yuksek, one dogru panele sifirlanir. Icini yuvanin omuz kosesi doldurur. Panele yapisir, elektrik tasimaz."""
    def nok(e):                                                                     # e: ic yuzden disari pay
        p = [M @ Vector(((.84 + e) * math.cos(t), y, (.84 + e) * math.sin(t))) for t in (math.pi * i / 16 for i in range(32)) for y in (.16 - (0 if e else .2), 1.7)]
        p += [M @ Vector((x, y, z)) for x in (-HX - .05 - e, HX + .05 + e) for z in (-HZ - .05 - e, HZ + .05 + e) for y in (1.58 - e, ARKA + .05 + e)]
        for s_, z in ((20.5, 8.0), (20.5, 9.2), (20.5, 10.3), (20.9, 10.9), (25.6, 10.75), (26.6, 10.35)):      # kama: onde panelin dikey derzine, ustte omuz cizgisine sifirlanir
            h = yuz.ray_cast(Q(sg * 30, s_ + (0 if e else .4), z), -X * sg)
            p.append(h[0] - h[1] * (.02 if e else .15))
        for x_, s_ in ((10.3, 21.6), (9.7, 22.7), (9.7, 24.1)):                      # omuzun ustu: yuvanin ic kosesinin acikligini da orter
            h = yuz.ray_cast(Q(sg * (x_ + (0 if e else .2)), s_, 30), -Z)
            p.append(h[0] - h[1] * .02 + h[1] * (.14 if e else -.13))
        return p
    dis, ic = _zarf('_kap_dis', nok(KAP)), _zarf('_kap_ic', nok(0))
    yol = [M @ Vector((x, y, z)) for x in (-HX - .03, HX + .03) for z in (-HZ - .03, HZ - KOSE) for y in (1.6, ARKA + .03)] + [M @ Vector((x, y, HZ + .03)) for x in (-HX + KOSE, HX - KOSE) for y in (1.6, ARKA + .03)]
    yol = _zarf('_kap_yol', yol + [p - X * sg * 1.5 for p in yol])                    # panelle birlikte disaridan gelirken yuva ve kapak ic yuze surtmesin
    bm = o.build_surface()
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if len(e.link_faces) == 1], sides=0)      # dis yuzeyin alt kenari acik: kati olsun diye kapatilir
    assert all(len(e.link_faces) == 2 for e in bm.edges), 'dis yuzey kapanmadi'
    gov = _kati('_kap_gov', bm)
    bm = bmesh.new()                                                                # arka yuz: mercegin duzleminde duz kesik (onunde hicbir sey kalmaz, gorus acik)
    bmesh.ops.create_cube(bm, size=1.0, matrix=M @ Matrix.Translation((0, -3.88, 0)) @ Matrix.Diagonal((16, 8, 16, 1)))
    huni = _kati('_kap_huni', bm)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=.80, radius2=.80, depth=2.0, matrix=M @ Matrix.Translation((0, .99, 0)) @ Matrix.Rotation(-math.pi / 2, 4, 'X'))
    delik = _kati('_kap_delik', bm)
    for k in (gov, ic, yol, delik, huni):
        m = dis.modifiers.new('b', 'BOOLEAN')
        m.operation, m.solver, m.object = 'DIFFERENCE', 'EXACT', k
    me = bpy.data.meshes.new_from_object(dis.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    for k in (dis, ic, yol, gov, delik, huni):
        bpy.data.objects.remove(k)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.002)
    ada, kal = [], set(bm.verts)                                                    # boolean'in biraktigi kirintilari at: yalniz en buyuk parca
    while kal:
        yig, a = [kal.pop()], []
        while yig:
            v = yig.pop()
            a.append(v)
            for e in v.link_edges:
                w = e.other_vert(v)
                if w in kal:
                    kal.discard(w)
                    yig.append(w)
        ada.append(a)
    ada.sort(key=len, reverse=True)
    bmesh.ops.delete(bm, geom=[v for a in ada[1:] for v in a], context='VERTS')
    bm.to_mesh(me)
    me.materials.clear()
    me.materials.append(o.mat('body'))
    me.name = 'yan_kaplama_' + sd
    ob = bpy.data.objects.new('yan_kaplama_' + sd, me)
    coll.objects.link(ob)
    yuk = max(((v.co - (h := yuz.find_nearest(v.co))[0]).dot(h[1]), abs(v.co.x)) for v in me.vertices)
    print('YAN KAPLAMA %s: panelden en cok %.1f mm, en dis |x| %.2f, %d ada, acik kenar %d' % (sd, yuk[0] * 10, max(abs(v.co.x) for v in me.vertices), len(ada), sum(1 for e in bm.edges if len(e.link_faces) != 2)))
    assert yuk[0] < 1.1, 'yan kaplama panelden 11 mm\'den cok tasiyor'
    o.disari(ob, 11)
    q = min((v.co for v in me.vertices), key=lambda c: c.y)
    h = yuz.find_nearest(q)
    moduller.tutucu('g_yan_kaplama_' + sd, 'yapistirma', 'yan_kaplama_' + sd, 'body_side_' + sd, (h[0].x, o.s_of(h[0]), h[0].z), -h[1], 'kenari panele epoksiyle yapisir', 'tezgah')


def yuvarla(nok, r):
    """(h, z) kirik cizgisinin koselerini r yaricapli yayla yuvarlar. r: kose basina yaricap (0: keskin kat)."""
    out = [Vector(nok[0])]
    for i in range(1, len(nok) - 1):
        a, b, c = Vector(nok[i - 1]), Vector(nok[i]), Vector(nok[i + 1])
        u, v = (b - a), (c - b)
        d = math.acos(max(-1.0, min(1.0, u.normalized().dot(v.normalized()))))
        if r[i] <= 0 or d < 1e-4:
            out.append(b)
            continue
        t = r[i] * math.tan(d / 2)
        if t > u.length + 1e-6 or t > v.length + 1e-6:
            raise ValueError('yan kamera seridi: %s kosesine %.1f mm yaricap sigmiyor' % (tuple(round(q, 2) for q in b), r[i] * 10))
        p0, u, v = b - u.normalized() * t, u.normalized(), v.normalized()
        n = Vector((-u.y, u.x)) * (1 if u.x * v.y - u.y * v.x > 0 else -1)
        m, k = p0 + n * r[i], max(2, math.ceil(math.degrees(d) / 9))
        for q in range(k + 1):
            f = d * q / k
            out.append(m - n * (r[i] * math.cos(f)) + u * (r[i] * math.sin(f)))
    out.append(Vector(nok[-1]))
    return [p for i, p in enumerate(out) if i == 0 or (p - out[i - 1]).length > 1e-5]


def parca(g, p0, u, cz, hw, k0, k1):
    """Bir duz gidis: p0'dan yatay u yonunde. cz: (h, z) orta cizgisi; hw(i): yari genislik; k0, k1: bas ve son kenarin egimi (katlama cizgisi, h / yan)."""
    w = Vector((-u.y, u.x, 0))
    n = len(cz)
    kes = []
    for i, c in enumerate(cz):
        a = (cz[i] - cz[i - 1]).normalized() if i else (cz[1] - cz[0]).normalized()
        b = (cz[i + 1] - cz[i]).normalized() if i < n - 1 else a
        t = a + b
        t = t.normalized() if t.length > 1e-4 else a
        q = KALIN / 2 / max(.5, abs(t.dot(a)))                                      # gonye: kalinlik donuste korunur
        nn = Vector((-t.y, t.x)) * q
        e = k0 if i == 0 else k1 if i == n - 1 else 0.0

        def nk(y, sg_, c=c, nn=nn, e=e):
            z = c + nn * sg_
            return p0 + u * (z.x + y * e) + w * y + Z * z.y
        h = hw(i)
        kes.append([nk(-h, -1), nk(h, -1), nk(h, 1), nk(-h, 1)])
    for a, b in zip(kes, kes[1:]):
        g.loft(a, b, 'label_w')
    return sum((b - a).length for a, b in zip(cz, cz[1:]))


def build(coll):
    if not ACIK:
        o.anchors_save('yan_kamera', dict(acik=False))
        return
    SK = demet.yeni_kayit()
    moduller.sifirla()
    tb = tasiyici.Taban()
    yuz = o.bvh_of(o.build_surface())
    ham = {'acik': True, 'yer': dict(YER)}
    for sd, sg in (('L', 1), ('R', -1)):
        R, p = cerceve(sg)
        M = Matrix.Translation(p) @ R

        kamera(coll, sd, M, usb=True)
        yuva(coll, sd, sg, M, tb.bvh['carrier_side_' + sd])
        kapak(coll, sd, sg, M)
        kaplama(coll, sd, sg, M, yuz)
    ham['soketler'] = SK
    ham['baglanti'] = moduller.kayit()
    o.anchors_save('yan_kamera', ham)
