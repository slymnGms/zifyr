# -*- coding: utf-8 -*-
"""
14_FPV: surucu goz hizasinda kamera tasiyan kaput modulu (zifyr/fpv.md). KIT: olagan modele girmez, yalniz BAT_FPV verilirse uretilir.

    BAT_FPV=pi       ikinci Pi kamerasi: Camera Module 3 Wide, sag yan aynanin kamera girisine (CAM/DISP 1) serit kabloyla
    BAT_FPV=takim    ayri FPV takimi: 14 mm'lik kamera + 30 x 30 x 6 mm verici, kendi 1 A sigortasi ve 5 V dusurucusuyle; Pi'ye baglanmaz

Uc baski: `body_hood_nose` YERINE gecen kaput (ayni derz, ayni miknatis ve mentese; ustunde alcak, cok yuzlu bir cikinti), iskelete oturan
`fpv_yatak` (kamera / verici) ve kablo oluğu `fpv_ray`. Kaputta elektrik yok: kamera yatakta kalir, kaput ustunden acilir. Yatak yeni delik istemez:
T1 kirisindeki iki iskelet vidasinin altina sikisir (M3 x 10 yerine bombe basli M3 x 12). Uretim ve testler: tools/fpv_kit.sh

Olculer: cm; x sol +, s burundan, z yukari. (T) tahmin.
"""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import moduller
import ortak as o
import yan_kamera as yk
from ortak import G, Q, X, Y, Z

TUR = os.environ.get('BAT_FPV', '')
C = 'petg_frame'
CY = 'fpv_siyah'
GOZ = dict(pi=dict(s=10.05, z=11.95, yatay=102.0, dikey=67.0, tepe=.25), takim=dict(s=10.12, z=12.00, yatay=102.0, dikey=68.0, tepe=.25))     # mercek ucu; gorus: pi belgeden, takim 117,6 derece kosegenden 16:9 dagilimi (T)
CAM14 = dict(w=1.344, h=1.236, boy=1.65)                               # O4 (Pro olmayan) kamera modulu; analog 14 mm'lik nano kamera da ayni yanaklara girer
VERICI = dict(w=3.0, h=.60, s=(11.88, 14.88), z=11.12)                 # 30 x 30 x 6 mm
DUSUR = dict(w=1.78, h=.79, x=3.35, s=32.05)                           # Pololu D24V22F5: 17,8 x 17,8 x 7,9 mm, 5 V 2,2 A surekli
AYAK = (3.4, 13.90, 10.75)                                             # iskelet vidasi (x +-, s, basin oturdugu yuz)
AYAK_T = .27

# ---- kaputtaki cikinti: noktalarin disbukey zarfi. z None: kaput yuzeyinin .1 altindan baslar
CIDAR = .20
DIS = [(1.78, 9.02, None), (1.36, 10.44, 13.47), (1.32, 11.14, 13.52), (3.72, 11.60, None), (3.00, 15.10, None), (1.10, 15.84, .02)]
# on yuz; en yuksek kenar (kart ust ucunun 2 mm disi); yanlar kaputun boyuna kirigina (x 3,7) iner; sirt, dikis ve isik cizgilerinden once sifirlanir
CAM_PAY = dict(alt=.10, ust=.45, yan=.13)                              # pencerenin on yuzun kenarlarindan uzakligi
CAM_T = .10
o.MATDEF.setdefault('fpv_siyah', dict(color=(.006, .006, .007), rough=.9))                       # camin arkasindan gorunen baski: siyah PETG
o.MATDEF.setdefault('fpv_fume', dict(color=(.0037, .0037, .0044), rough=.85, alpha=.94))
o.MATDEF.setdefault('fpv_berrak', dict(color=(.03, .032, .036), rough=.04, alpha=.12))      # berrak akrilik: arkasi mat siyah oldugu icin koyu gorunur


def yz(x, s):
    return o.hood_z(abs(x), s)


def dis_nokta():
    p = []
    for x, s, z in DIS:
        zz = yz(x, s) - .10 if z is None else yz(x, s) + z if z < 1 else z
        p += [Q(x, s, zz), Q(-x, s, zz)]
    return p


def zarf(pts):
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    r = bmesh.ops.convex_hull(bm, input=vs)
    sil = [g for g in r['geom_interior'] + r['geom_unused'] if isinstance(g, bmesh.types.BMVert)]
    if sil:
        bmesh.ops.delete(bm, geom=sil, context='VERTS')
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1.2), verts=bm.verts[:], edges=bm.edges[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    return bm


def duzlemler(bm):
    return [(f.verts[0].co.copy(), f.normal.copy()) for f in bm.faces]


def kes_kutu(dz, pay, taban):
    """Yarim uzaylarin kesisimi: her duzlem pay kadar iceri; alta bakan duzlem yerine z = taban(s) (kaputun altina iner)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(Q(0, 13, 12.5)) @ Matrix.Diagonal((12, 12, 8, 1)))
    dz = [(p - n * pay, n) for p, n in dz if n.z > -.5] + [(taban, Vector((0, .12, -1)).normalized())]
    for p, n in dz:
        r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-6, plane_co=p, plane_no=n, clear_outer=True)
        kn = [g for g in r['geom_cut'] if isinstance(g, bmesh.types.BMEdge)]
        if kn:
            bmesh.ops.contextual_create(bm, geom=kn)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def vf(bm):
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    r = np.array([tuple(v.co) for v in bm.verts]), [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return r


def on_yuz():
    """Pencerenin dort kosesi (sol alt, sag alt, sag ust, sol ust; sol = +x), normal."""
    (x0, s0, _z), (x1, s1, z1) = DIS[0], DIS[1]
    a = [Q(x0, s0, yz(x0, s0) - .1), Q(-x0, s0, yz(x0, s0) - .1), Q(-x1, s1, z1), Q(x1, s1, z1)]
    n = (a[1] - a[0]).cross(a[3] - a[0]).normalized()
    if n.y > 0:
        n = -n
    up = ((a[3] + a[2]) / 2 - (a[0] + a[1]) / 2)
    L = up.length
    up.normalize()
    # kaput yuzeyinin onden kestigi yer: cam oradan CAM_PAY.alt yukarida baslar
    def kose(t):
        w = x0 + (x1 - x0) * t / L - CAM_PAY['yan'] / math.cos(math.atan((x0 - x1) / L))
        c = (a[0] + a[1]) / 2 + up * t
        return c + X * w, c - X * w
    b0, b1 = kose(.10 + CAM_PAY['alt']), kose(L - CAM_PAY['ust'])
    return [b0[0], b0[1], b1[1], b1[0]], n


def prizma(q, n, d0, d1):
    bm = bmesh.new()
    a, b = [bm.verts.new(p + n * d0) for p in q], [bm.verts.new(p + n * d1) for p in q]
    bm.faces.new(a)
    bm.faces.new(b)
    for i in range(len(q)):
        j = (i + 1) % len(q)
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def yariklar(dz):
    """Vericinin sicak havasi icin iki yanda ucer egik yarik (yan paneldeki cizgilerin dili)."""
    out = []
    for sg in (1, -1):
        p, n = max(((p, n) for p, n in dz if n.x * sg > .5), key=lambda q: abs(q[1].x))
        for i in range(3):
            s_ = 11.75 + i * .42
            q = []
            for ds, z in ((0, 12.15), (.13, 12.15), (.36, 12.60), (.23, 12.60)):
                x = p.x - ((s_ + ds - o.HL - p.y) * n.y + (z - p.z) * n.z) / n.x
                q.append(Q(x, s_ + ds, z))
            out.append(prizma(q, Vector((sg, 0, 0)), -.6, .3))
    return out


def panel():
    """out/govde.blend icindeki body_hood_nose -> FPV kaputu. Olagan panelin kenari, dudagi, miknatis yuvalari aynen kalir; yalniz ortasi degisir."""
    import bosalt as b_
    gp = os.path.join(o.OUT_DIR, 'govde.blend')
    bpy.ops.wm.open_mainfile(filepath=gp)
    ob = bpy.data.objects['body_hood_nose']
    if ob.get('fpv'):
        print('FPV: kaput zaten degismis')
        return
    mats = list(ob.data.materials)
    pr = sorted(b_._parcalar(ob), key=lambda k: -len(k[0]))
    V, F, _MI = pr[0]
    h0 = b_._hacim(V, F)
    bm = zarf(dis_nokta())
    dz = duzlemler(bm)
    dis = vf(bm)
    ic = vf(kes_kutu(dz, CIDAR, Q(0, 13.0, yz(0, 13) - .75)))
    q, n = on_yuz()

    def islem(A, B, op):
        for ek in (0, .0007, .0019, .004):
            a = b_._mesh_ob('_a', A[0], A[1], [], [0] * len(A[1]))
            b = b_._mesh_ob('_b', b_._sisir(B[0], B[1], ek) if ek else B[0], B[1], [], [0] * len(B[1]))
            m = a.modifiers.new('k', 'BOOLEAN')
            m.operation, m.object, m.solver = op, b, 'MANIFOLD'
            me = bpy.data.meshes.new_from_object(a.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            r = np.array([tuple(v.co) for v in me.vertices]).reshape(-1, 3), [tuple(p.vertices) for p in me.polygons]
            b_._sil(a)
            b_._sil(b)
            if len(r[1]) and b_._kapali(r[1]):
                return r
        raise RuntimeError('FPV kaput: %s kesimi kapali cikmadi' % op)
    A = islem((V, F), dis, 'UNION')
    A = islem(A, ic, 'DIFFERENCE')
    A = islem(A, vf(prizma(q, n, -.5, .3)), 'DIFFERENCE')
    if TUR == 'takim':
        for y_ in yariklar(dz):
            A = islem(A, vf(y_), 'DIFFERENCE')
    # cam 1 mm: disaridan oturan basamak
    q2 = [c + (c - sum(q, Vector()) / 4).normalized() * .12 for c in q]
    A = islem(A, vf(prizma(q2, n, -CAM_T - .02, .3)), 'DIFFERENCE')
    # eski dis / ic yuz malzemesi: disa bakan yuz govde, ice bakan yuz ic malzeme
    from mathutils.bvhtree import BVHTree
    bv = BVHTree.FromPolygons(ic[0].tolist(), ic[1])
    eski = BVHTree.FromPolygons(V.tolist(), F)
    tv, tf, tm = [], [], []
    for f in A[1]:
        c = Vector(np.mean([A[0][i] for i in f], axis=0))
        h = eski.find_nearest(c)
        tm.append(_MI[h[2]] if h[3] < .002 else 1 if bv.find_nearest(c)[3] < .01 else 0)
    tv, tf = [tuple(p) for p in A[0]], list(A[1])
    for v, f, mi in pr[1:]:
        b = len(tv)
        tv += [tuple(p) for p in v]
        tf += [tuple(b + i for i in p) for p in f]
        tm += list(mi)
    me = bpy.data.meshes.new('body_hood_nose')
    me.from_pydata(tv, [], tf)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', tm)
    ob.data = me
    me.validate()
    ob['fpv'] = TUR
    ob['disari_mm'] = 1000.0                             # kabugun kendisi: cikinti bilerek disarida
    g = G('fpv_cam', ob.users_collection[0])
    for alt_, ust_, m_ in cam():
        g.loft(alt_, ust_, m_)
    o.disari(g.done(), 1000)
    bpy.ops.wm.save_as_mainfile(filepath=gp + '.yaz', compress=True)
    os.replace(gp + '.yaz', gp)
    print('FPV kaput: %.1f -> %.1f cm3, kaput yuzeyinden %.1f mm yuksek, tepesi z %.2f' % (h0, b_._hacim(*A), 10 * (max(p[2] for p in dis[0]) - yz(0, 13.1)), max(p[2] for p in dis[0])))


# ---------------------------------------------------------------- iskeletteki parcalar
def yatak(coll):
    g = G('fpv_yatak', coll)
    k = lambda x0, x1, s0, s1, z0, z1: g.box(Q((x0 + x1) / 2, (s0 + s1) / 2, (z0 + z1) / 2), (x1 - x0, s1 - s0, z1 - z0), CY)
    ax, as_, az = AYAK
    pi = TUR == 'pi'
    b0, b1 = 13.62, 14.18
    kx = (1.33, 1.57) if pi else (1.53, 1.69)            # boyuna kiris: pi'de kartin, takimda vericinin disindan gecer
    for sg in (1, -1):
        xx = lambda a, b: tuple(sorted((sg * a, sg * b)))
        # ayak: iskelet vidasinin cevresinde D
        pts = [(sg * ax + .40 * math.cos(t), as_ - o.HL + .40 * math.sin(t)) for t in (2 * math.pi * i / 20 for i in range(20))]
        for i in range(20):                              # delikli: vida ortasindan gecer
            a, b = pts[i], pts[(i + 1) % 20]
            ic = lambda q: (sg * ax + (q[0] - sg * ax) * .43, as_ - o.HL + (q[1] - as_ + o.HL) * .43)
            g.prism([a, b, ic(b), ic(a)], az, az + AYAK_T, CY)
        k(*xx(2.96, 3.10), b0, b1, az + .02, 11.30)
        k(*xx(kx[0] + .03, 3.02), b0, b1, 11.09, 11.30)  # kolun yarisi: hava koprusunun (ust z 11,05) ustunden
        k(*xx(*kx), 10.57, b1 - .04, 11.25, 11.62 if pi else 11.52)       # boyuna kiris: filtre kasetinin (ust z 11,20) ustunden one, kaputun altindaki bosluga
        k(*xx(*kx), b0 if pi else 11.92, b1 - .04, 11.09, 11.30)
    if pi:
        s0, z = GOZ['pi']['s'], GOZ['pi']['z']
        y0, y1 = s0 + .52, s0 + .68                      # kartin onundeki levha: ortasi mercege acik
        for x0, x1, z0, z1 in ((-1.57, -.47, z - 1.17, 11.80), (.47, 1.57, z - 1.17, 11.80), (-1.22, -.47, 11.78, z + .75), (.47, 1.22, 11.78, z + .75), (-1.20, 1.20, z + .47, z + 1.10), (-.5, .5, z - 1.17, z - .47)):
            k(x0, x1, y0, y1, z0, z1)
        for sx in (-1, 1):
            for dz in yk.KART['delik'][1]:
                g.cyl(Q(sx * yk.KART['delik'][0], s0 + .63, z + dz - yk.MERCEK_Z), .20, .46, CY, d=Y, seg=12)
            g.prism([(s_ - o.HL, z_) for s_, z_ in ((y1 - .02, 11.60), (y1 - .02, 11.78), (y1 + .85, 11.60))], sx * 1.45 - .12, sx * 1.45 + .12, CY, plane='yz')      # kosebent: levha kirisin ustunde sallanmaz
    else:
        v, c = VERICI, CAM14
        s0, z = GOZ['takim']['s'], GOZ['takim']['z']
        c0 = s0 + .45                                    # kamera yanaginin boyu: M2 deligi ortada
        k(-1.69, 1.69, c0, c0 + .80, 11.09, 11.30)       # iki kolu birlestiren kiris, kameranin altinda
        for sg in (1, -1):
            xx = lambda a, b: tuple(sorted((sg * a, sg * b)))
            k(*xx(1.30, 1.56), v['s'][0] + .04, v['s'][1], v['z'] - .05, v['z'])            # vericinin altinda iki ray: ortasi havaya acik
            k(*xx(.75, 1.66), v['s'][1] + .01, v['s'][1] + .11, v['z'] - .06, 11.46)        # arka dayama
            k(*xx(1.53, 1.66), b0, v['s'][1] + .11, v['z'] - .06, 11.46)
            k(*xx(1.53, 1.69), c0, c0 + .80, 11.09, 11.30)
            k(*xx(.69, .86), c0, c0 + .80, 11.28, z - .54)                                   # kamera yanagi: 14 mm'lik kamerayi iki yandan M2 ile tutar
            for q in range(16):                          # yanak ortasinda egim ayari icin yuvarlak delik (O2,2)
                a, b = 2 * math.pi * q / 16, 2 * math.pi * (q + 1) / 16
                def dis(t):
                    c_, s_ = math.cos(t), math.sin(t)
                    r = min(.40 / max(abs(c_), 1e-6), .56 / max(abs(s_), 1e-6))
                    return (c0 + .40 - o.HL + c_ * r, z + s_ * r)
                de = lambda t: (c0 + .40 - o.HL + .11 * math.cos(t), z + .11 * math.sin(t))
                g.prism([de(a), dis(a), dis(b), de(b)], *xx(.69, .86), CY, plane='yz')
    return g.done()


RX, RX2, RW = 1.75, 3.45, .82                                          # kablo olugunun iki hatti (x) ve yari ic genisligi


def ray(coll):
    """T1'den T2'ye kablo olugu: serit (ya da takimin iki teli) burada durur, hicbir yeri 4 cm'den uzun bosta kalmaz."""
    g = G('fpv_ray', coll)

    def olug(xm, s0, s1, z0, z1, yan=(1, -1), h=.20, w=RW):
        g.loft([Q(xm - w, s0, z0 - .15), Q(xm + w, s0, z0 - .15), Q(xm + w, s0, z0), Q(xm - w, s0, z0)],
               [Q(xm - w, s1, z1 - .15), Q(xm + w, s1, z1 - .15), Q(xm + w, s1, z1), Q(xm - w, s1, z1)], C)
        for sg in yan:
            a, b = sorted((sg * w, sg * (w + .10)))
            g.loft([Q(xm + a, s0, z0 - .15), Q(xm + b, s0, z0 - .15), Q(xm + b, s0, z0 + h), Q(xm + a, s0, z0 + h)],
                   [Q(xm + a, s1, z1 - .15), Q(xm + b, s1, z1 - .15), Q(xm + b, s1, z1 + h), Q(xm + a, s1, z1 + h)], C)
    zA, zB, zT = 10.76, 11.07, 11.84
    olug(RX, 16.82, 28.70, zA, zA)
    olug(RX, 28.68, 29.22, zA, zB)
    olug(RX, 29.20, 31.12, zB, zB)
    g.box(Q((RX + RX2) / 2, 32.02, zB - .075), (RX2 - RX + 2 * RW + .2, 1.90, .15), C)        # kat / dusurucu tablasi
    olug(RX2, 32.95, 33.45, zB, zT)
    olug(RX2, 33.43, 35.42, zT, zT)
    g.box(Q(RX2, 35.37, 11.50), (1.2, .10, .85), C)                   # T2'nin arkasindan inen dudak
    g.box(Q(RX, 17.28, 10.52), (1.2, .10, .40), C)                      # T1'in arkasindan inen dudak: ray one kaymaz
    if TUR == 'takim':
        d = DUSUR
        for sx in (-1, 1):
            g.box(Q(d['x'] + sx * (d['w'] / 2 - .1), d['s'], zB + .03), (.2, 1.5, .08), C)       # altinda 0,7 mm hava
    g.done()
    return zA, zB, zT


def kamera_pi(coll):
    s0, z = GOZ['pi']['s'], GOZ['pi']['z']
    yk.kamera(coll, 'fpv', Matrix.Translation(Q(0, s0, z)))
    ob = bpy.data.objects['yan_kamera_fpv']
    ob.name = ob.data.name = 'fpv_kamera'
    o.disari(ob, 1000)
    import tutucu as tt
    for i, (sx, dz) in enumerate(((-1, yk.KART['delik'][1][0]), (1, yk.KART['delik'][1][0]), (-1, yk.KART['delik'][1][1]), (1, yk.KART['delik'][1][1]))):
        p = Q(sx * yk.KART['delik'][0], s0 + yk.KART['on'], z + dz - yk.MERCEK_Z)
        tt.bagla(coll, 'v_fpv_%d' % (i + 1), 'fpv_kamera', 'fpv_yatak', p, -Y, 'M2x5', 'tezgah', t=yk.KART['t'])
        o.disari(bpy.data.objects['vida_fpv_%d' % (i + 1)], 1000)


def serit(coll, zA, zB, zT):
    """Camera Module 3 Wide -> Pi CAM/DISP 1: 50 cm serit. Yan aynanin seridiyle ayni kurallar: duz gidis, duz katlama, kalinlik yonunde donus."""
    s0, z = GOZ['pi']['s'], GOZ['pi']['z']
    bas_s = s0 + yk.KART['on'] + yk.KART['t'] + .14
    zd = 11.26                                                          # kartin altindan arkaya donen serit
    px, ps = yk.PI_UC['R']
    F = [(0, 14.96), (RX, 14.96), (RX, 32.02), (RX2, 32.02), (RX2, ps)]
    FAY, R = yk.FAY, yk.R_BUK
    uc = [Q(0, bas_s, 0)] + [Q(x, s, 0) for x, s in F] + [Q(px, ps, 0)]
    yon = [(b - a).normalized() for a, b in zip(uc, uc[1:])]
    boy = [(b - a).length for a, b in zip(uc, uc[1:])]
    h2 = lambda s: s - F[1][1]
    zs = zA + .03
    top_z = zB + .03
    # akordeon: olugun alcak bolumunde (s 18,5 - 28), kaput isik seridinin altinda
    say = lambda q: sum((Vector(b) - Vector(a)).length for a, b in zip(q, q[1:]))
    P = {0: ([(0, z - .72), (0, 10.52), (.17, 10.52), (.17, zd), (boy[0], zd)], [0] * 5),       # soketten asagi, soketin arkasindan yukari: uc duz kat; filtre kasetinin ustunden arkaya
         1: ([(0, zd + FAY), (boy[1], zd + FAY)], [0, 0]),
         3: ([(0, top_z + 3 * FAY), (boy[3], top_z + 3 * FAY)], [0, 0]),
         4: ([(0, top_z + 4 * FAY), (.62, top_z + 4 * FAY), (1.75, zT + .03), (3.6, zT + .03), (5.35, 10.86), (boy[4], 10.86)], [0, .5, .5, .5, .5, 0]),
         5: ([(0, 10.86 + FAY), (boy[5], 10.86 + FAY), (boy[5], yk.PI_Z + .25)], [0, R, 0])}
    a_, b_ = h2(18.3), h2(28.3)
    duz2 = [(0, zd + 2 * FAY), (1.25, zd + 2 * FAY), (2.35, zs)]
    son2 = [(h2(28.75), None), (h2(29.35), None), (boy[2], top_z + 2 * FAY)]
    sabit = sum(say(yk.yuvarla(*q)) for q in P.values()) + boy[2] + .4
    kat = max(1, math.ceil((yk.KABLO - sabit) / (2 * (b_ - a_))))
    lp = (yk.KABLO - sabit) / (2 * kat)
    m0 = (a_ + b_ - lp) / 2
    k = duz2 + [(m0 + lp, zs)]
    for i in range(kat):
        z_ = zs + FAY * (2 * i + 1)
        k += [(m0 + lp, z_), (m0, z_), (m0, z_ + FAY), (m0 + lp if i < kat - 1 else h2(28.75), z_ + FAY)]
    k += [(h2(29.40), top_z + 2 * FAY), (boy[2], top_z + 2 * FAY)]
    P[2] = (k, [0] * len(k))
    g = G('kb_fpv_serit', coll)
    top = 0.0
    egim = lambda a, b, u: (lambda c: c.dot(u) / c.dot(Vector((-u.y, u.x, 0))))((a + b).normalized())
    for i in range(6):
        cz = yk.yuvarla(*P[i])
        k0 = egim(yon[i - 1], yon[i], yon[i]) if i else 0.0
        k1 = egim(yon[i], yon[i + 1], yon[i]) if i < 5 else 0.0
        hw = lambda j: yk.HW
        if i == 5:
            L = boy[5]
            cz[1:1] = [Vector((L - 1.75, cz[0].y)), Vector((L - 1.25, cz[0].y))]
            hw = lambda j: yk.HW if j <= 1 else yk.HW_PI
        top += yk.parca(g, uc[i], yon[i], cz, hw, k0, k1)
        if i < 5:
            c = (yon[i] + yon[i + 1]).normalized()
            d = (yon[i] - yon[i + 1]).normalized() * yk.KALIN
            yy = yk.HW / abs(c.dot(Vector((-yon[i].y, yon[i].x, 0))))
            z0, z1 = cz[-1].y - yk.KALIN / 2, yk.yuvarla(*P[i + 1])[0].y + yk.KALIN / 2
            g.loft([uc[i + 1] + c * q + Z * zz for q, zz in ((-yy, z0), (yy, z0), (yy, z1), (-yy, z1))],
                   [uc[i + 1] + c * q + d + Z * zz for q, zz in ((-yy, z0), (yy, z0), (yy, z1), (-yy, z1))], 'label_w')
    o.disari(g.done(), 1000)
    print('FPV serit: %.1f cm (kablo %.0f), 8 duz katlama, akordeon %d x 2 x %.1f cm' % (top, yk.KABLO, kat, lp))
    return round(top, 1)


def takim(coll, zA, zB, zT):
    s0, z = GOZ['takim']['s'], GOZ['takim']['z']
    c, v, d = CAM14, VERICI, DUSUR
    g = G('fpv_kamera', coll)
    g.box(Q(0, s0 + .35 + (c['boy'] - .35) / 2, z), (c['w'], c['boy'] - .35, c['h']), 'chip')
    g.cyl(Q(0, s0 + .20, z), .46, .40, 'chip', d=Y, seg=24)
    g.cyl(Q(0, s0 - .004, z), .34, .012, 'lens', d=Y, seg=24)
    o.disari(g.done(), 1000)
    g = G('fpv_verici', coll)
    sm = sum(v['s']) / 2
    g.box(Q(0, sm, v['z'] + v['h'] / 2), (v['w'], v['s'][1] - v['s'][0], v['h']), 'alu_dark' if 'alu_dark' in o.MATDEF else 'chip')
    for i in range(-3, 4):
        g.box(Q(i * .36, sm + .62, v['z'] + v['h'] + .02), (.16, 1.3, .05), 'chip')            # sogutma dilleri (cizim)
    o.disari(g.done(), 1000)
    g = G('fpv_anten', coll)                                             # iki esnek anten: olcusu yazmiyor (T)
    for sg in (1, -1):
        g.box(Q(sg * .62, 12.02, 12.26), (.62, .08, .86), 'chip')
        g.rod(Q(sg * .62, 12.05, 11.84), Q(sg * .62, 12.9, 11.76), .05, 'cable_black' if 'cable_black' in o.MATDEF else 'chip', seg=8)
    o.disari(g.done(), 1000)
    g = G('fpv_dusurucu', coll)
    g.box(Q(d['x'], d['s'], zB + .07 + .08), (d['w'], d['w'], .16), 'pcb_green')
    g.box(Q(d['x'], d['s'] + .1, zB + .23 + .28), (.9, .9, .56), 'chip')
    g.done()
    g = G('fpv_sigorta', coll)
    g.cyl(Q(RX, 30.1, zB + .40), .38, 1.6, 'chip', d=Y, seg=16)
    g.cyl(Q(RX, 30.1, zB + .40), .40, .3, 'red_alu', d=Y, seg=16)
    g.done()
    # guc: K_BEYIN'in kart ucundaki ikiz uctan (VBAT, F8'in arkasi) -> 1 A sigorta -> dusurucu -> olukta one -> verici
    r = .13
    g = G('kb_fpv_guc', coll)
    yol = [Q(1.10, 33.30, 9.35), Q(1.10, 33.10, 10.6), Q(1.35, 32.7, 11.3), Q(RX, 31.6, zB + .30), Q(RX, 30.92, zB + .40)]
    yol2 = [Q(RX, 29.28, zB + .40), Q(RX - .45, 28.95, zB + .16), Q(RX - .55, 29.6, zB + .16), Q(RX - .58, 31.4, zB + .16), Q(2.0, 32.3, zB + .16), Q(2.47, 32.4, zB + .2)]
    yol3 = [Q(2.47, 31.6, zB + .2), Q(2.2, 31.35, zB + .16), Q(RX + .55, 30.9, zB + .16), Q(RX + .55, 29.2, zB + .16), Q(RX + .3, 28.5, zA + .15), Q(RX, 27.5, zA + .15), Q(RX, 17.2, zA + .15),
            Q(RX, 16.3, 11.22), Q(RX - .2, 15.6, 11.28), Q(.9, 15.2, 11.36), Q(.45, 14.90, 11.45)]
    boy = 0
    for y_ in (yol, yol2, yol3):
        for a, b in zip(y_, y_[1:]):
            g.rod(a, b, r, 'cable_red' if 'cable_red' in o.MATDEF else 'chip', seg=8)
            boy += (b - a).length
    o.disari(g.done(), 1000)
    print('FPV takim: guc kablosu %.0f cm' % boy)
    return round(boy, 1)


def vida_uzat():
    """Yatagi sikan iki iskelet vidasi: M3 x 10 yerine bombe basli M3 x 12. Bas AYAK_T yukarida, uc 0,7 mm yukarida biter (direkte 4,3 mm tutunur)."""
    p = os.path.join(o.OUT_DIR, 'iskelet.blend')
    bpy.ops.wm.open_mainfile(filepath=p)
    for n in ('vida_iskelet_1', 'vida_iskelet_2'):
        ob = bpy.data.objects[n]
        if ob.get('fpv'):
            continue
        for v in ob.data.vertices:
            z = (ob.matrix_world @ v.co).z
            if z > AYAK[2] - .03:
                v.co.z += AYAK_T - (.135 if z > AYAK[2] + .18 else 0)
            else:
                v.co.z += .07 if z < AYAK[2] - .9 else 0
        ob['fpv'] = 1
    bpy.ops.wm.save_as_mainfile(filepath=p + '.yaz', compress=True)
    os.replace(p + '.yaz', p)
    A = o.anchors_load()['iskelet']
    for t in A['baglanti']['tutucular']:
        if t['id'] in ('v_iskelet_1', 'v_iskelet_2') and t['olcu'] == 'M3x10':
            t.update(olcu='M3x12', t_cm=round(t['t_cm'] + AYAK_T, 3))
    o.anchors_save('iskelet', A)


def build(coll):
    moduller.sifirla()
    yatak(coll)
    zz = ray(coll)
    ham = dict(tur=TUR, goz=GOZ[TUR])
    t = moduller.tutucu
    for i, sg in enumerate((1, -1)):
        t('b_fpv_yatak_%d' % (i + 1), 'gecme', 'fpv_yatak', 'frame_nodes', (sg * (AYAK[0] + .3), AYAK[1], AYAK[2]), (0, 0, -1), 'kulak vida_iskelet_%d ile sikisir (M3 x 12, bombe bas)' % (i + 1), 'arac')
    t('y_fpv_ray_on', 'yapistirma', 'fpv_ray', 'frame_nodes', (RX, 17.0, 10.6), (0, 0, -1), 'sokulebilir cift yanli bant; dudak kirisin arkasina iner', 'arac')
    t('g_fpv_ray', 'gecme', 'fpv_ray', 'frame_nodes_T2', (RX2, 34.3, 11.75), (0, 0, -1), 'T2 kirisinin ustune oturur, dudak arkasina iner', 'arac')
    q, n = on_yuz()
    c = (q[0] + q[1]) / 2
    t('y_fpv_cam', 'yapistirma', 'fpv_cam', 'body_hood_nose', (c.x, c.y + o.HL, c.z), tuple(-n), 'pencerenin 1 mm yuvasina epoksi, disaridan', 'tezgah')
    if TUR == 'pi':
        kamera_pi(coll)
        ham['serit'] = serit(coll, *zz)
        g = G('fis_fpv_cam', coll)
        px, ps = yk.PI_UC['R']
        g.box(Q(px, ps, yk.PI_Z + .2), (.30, 1.33, .38), 'chip')
        g.done()
        t('g_fpv_serit', 'gecme', 'kb_fpv_serit', 'fpv_kamera', (0, GOZ['pi']['s'] + yk.KART['on'] + yk.KART['t'] + .14, GOZ['pi']['z'] - 1.18), (0, 0, 1), 'FPC mandali, iki ucta', 'arac')
        t('g_fpv_cam', 'gecme', 'fis_fpv_cam', 'pi5', (px, ps, yk.PI_Z), (0, 0, -1), 'sag yan aynanin CAM/DISP 1 yuvasi', 'arac')
    else:
        ham['guc_cm'] = takim(coll, *zz)
        z, v = GOZ['takim'], VERICI
        import tutucu as tt
        for i, sg in enumerate((1, -1)):
            tt.bagla(coll, 'v_fpv_%d' % (i + 1), 'fpv_yatak', 'fpv_kamera', Q(sg * .70, z['s'] + .85, z['z']), -X * sg, 'M2x5', 'tezgah', t=.16)
            o.disari(bpy.data.objects['vida_fpv_%d' % (i + 1)], 1000)
        t('g_fpv_verici', 'gecme', 'fpv_verici', 'fpv_yatak', (1.4, 13.0, v['z']), (0, 0, -1), 'iki yan dudak + bir kablo bagi', 'tezgah')
        t('y_fpv_anten', 'yapistirma', 'fpv_anten', 'fpv_verici', (.62, 12.9, v['z'] + v['h']), (0, 0, -1), 'antenler dik, kameranin arkasinda; metalden uzak', 'tezgah')
        t('y_fpv_dusurucu', 'yapistirma', 'fpv_dusurucu', 'fpv_ray', (DUSUR['x'] + DUSUR['w'] / 2 - .1, DUSUR['s'], zz[1] + .07), (0, 0, -1), 'isi iletken bant + bag', 'tezgah')
        t('y_fpv_sigorta', 'yapistirma', 'fpv_sigorta', 'fpv_ray', (RX, 30.1, zz[1]), (0, 0, -1), 'kablo bagi', 'tezgah')
        t('g_fpv_guc', 'gecme', 'kb_fpv_guc', 'fpv_ray', (RX, 22, zz[0]), (0, 0, -1), 'olukta', 'arac')
    o.disari(bpy.data.objects['fpv_yatak'], 1000)
    ham['baglanti'] = moduller.kayit()
    o.anchors_save('fpv', ham)


def optik(q, n):
    """Gorusun camdan gectigi dortgen: goz bebeginden kadrajin dort kosesine giden isinlar + 0,6 mm."""
    g = GOZ[TUR or 'pi']
    p = Q(0, g['s'] + g['tepe'], g['z'])
    th, tv = math.tan(math.radians(g['yatay'] / 2)), math.tan(math.radians(g['dikey'] / 2))
    out = []
    for i, j in ((1, -1), (-1, -1), (-1, 1), (1, 1)):
        d = Vector((th * i, -1, tv * j))
        out.append(p + d * ((q[0] - p).dot(n) / d.dot(n)))
    c = sum(out, Vector()) / 4
    return [v + (v - c).normalized() * .06 for v in out]


def cam():
    """Kaputa yapisan 1 mm pencere: kaputla kalkar, govde.blend'e ayri nesne. Uc bolge: disarida mat siyah cerceve, sonra fume film, ortada kadrajin gectigi berrak akrilik."""
    q, n = on_yuz()
    c = sum(q, Vector()) / 4
    dis = [p + (p - c).normalized() * .10 for p in q]
    cer = [p + (c - p).normalized() * .07 for p in q]
    ic = optik(q, n)
    for i, p in enumerate(ic):                           # berrak bolge cercevenin icinde kalir
        assert all((cer[(k + 1) % 4] - cer[k]).cross(p - cer[k]).dot(n) * (cer[(k + 1) % 4] - cer[k]).cross(c - cer[k]).dot(n) > -1e-3 for k in range(4)), 'FPV cam: kadraj cerceveye giriyor (%d)' % i
    ust = lambda v: [p - n * .01 for p in v]
    alt = lambda v: [p - n * (CAM_T + .01) for p in v]
    out = [(alt(ic), ust(ic), 'fpv_berrak')]
    for a, b, m in ((dis, cer, 'chip'), (cer, ic, 'fpv_fume')):
        for i in range(4):
            j = (i + 1) % 4
            k = [a[i], a[j], b[j], b[i]]
            out.append((alt(k), ust(k), m))
    return out
