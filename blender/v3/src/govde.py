# -*- coding: utf-8 -*-
"""
govde.py - 4_Govde: v1 dis gorunusunden turetilen 3 mm kabuk, montaj parcalarina bolunmus.

Yontem (boolean yok): dis yuzey (ortak.build_surface) uzerinde pencereler yerel bisect ile acilir,
yuzey plan gorunusundeki hucrelere bolunur, her yama iceri dogru esit kalinlikta katilastirilir.
Bindirme flanslari komsu parcanin altina giren 2 mm'lik ikinci katmandir; pim ve miknatislar flans ustundedir.
"""
import bpy
import bmesh
import math
import numpy as np
from mathutils import Matrix, Vector
import ortak as o
from ortak import P, Q, mx, X, Y, Z, MB, G, SKIN
import moduller
import tutucu as tt
from fiziki_olcu import CAM_MANDAL

MATS = ['body', 'body_in', 'pin', 'magnet']

FIN_CIDAR = .12          # yuzgec kabugu cidari (3 hat); cidar x boyunca .155 kaydirmadan cikar: yan yuzlerin |nx| en az .78


def _islem(a, b, op):
    """Iki kapali kati (V, F) -> birlesim / fark / kesisim (V, F)."""
    import bosalt as b_
    oa, ob_ = b_._mesh_ob('_a', a[0], a[1], [], [0] * len(a[1])), b_._mesh_ob('_b', b[0], b[1], [], [0] * len(b[1]))
    m = oa.modifiers.new('k', 'BOOLEAN')
    m.operation, m.object, m.solver = op, ob_, 'MANIFOLD'
    bpy.context.view_layer.update()
    ev = oa.evaluated_get(bpy.context.evaluated_depsgraph_get())
    e_ = ev.to_mesh()
    r = np.array([tuple(p.co) for p in e_.vertices]).reshape(-1, 3), [tuple(p.vertices) for p in e_.polygons]
    ev.to_mesh_clear()
    b_._sil(oa)
    b_._sil(ob_)
    return r


def _kati(mb, ad):
    """Kapali MB -> (V, F); normaller disa."""
    import bosalt as b_
    me = mb.to_mesh('_kati')
    V, F = np.array([tuple(p.co) for p in me.vertices]), [tuple(p.vertices) for p in me.polygons]
    bpy.data.meshes.remove(me)
    if not b_._kapali(F):
        raise RuntimeError('%s: yuzgec katisi kapali degil' % ad)
    return (V, [p[::-1] for p in F]) if b_._hacim(V, F) < 0 else (V, F)


def _boy_kati(a, b):
    """Es sayida noktali iki cokgen arasindaki kapali kati."""
    mb, n = MB(), len(a)
    mb.f(*a[::-1])
    mb.f(*b)
    for k in range(n):
        j = (k + 1) % n
        mb.f(a[k], a[j], b[j], b[k])
    return _kati(mb, 'cokgen')


def _nesne(r, ad, m, coll):
    son = MB()
    son.verts, son.faces, son.fmat = [Vector(p) for p in r[0]], [list(p) for p in r[1]], [0] * len(r[1])
    return son.to_object(ad, [m], coll)


def ici_bos(mb, agiz, ad, coll, kes=(), ek=(), kes2=()):
    """Acik yuzey (mb) + agiz yuzleri = kapali kati; ici FIN_CIDAR kalinca bosaltilir, agizlar acik kalir.
    Bosluk = katinin iki yana ve asagi kaydirilmis kopyalarinin kesisimi: her yuzde cidar en az FIN_CIDAR, LED olugunun tabani dahil.
    (Eskiden yalniz acik yuzeydi: baski dosyasinda ici dolu blok cikiyor, itme pimi, vidasi ve cekirdek dili etin icinde kaliyordu.)
    kes: sonra kesilen kutular [(alt kose, ust kose, donusum)]. ek: once eklenen katilar (mil gobekleri), kes2: en son cikarilanlar (mil deligi)."""
    import bosalt as b_
    dolu = MB()
    for f in mb.faces:
        dolu.f(*[mb.verts[i] for i in f])
    for q in agiz:                                       # agizlar ucgen: dortgenler duzlemsel degil
        for k in range(1, len(q) - 1):
            dolu.f(q[0], q[k], q[k + 1])
    V, F = _kati(dolu, ad)
    dx, h0 = FIN_CIDAR / .775, b_._hacim(V, F)
    bos = (V + (dx, 0, 0), F)
    for d in ((-dx, 0, 0), (0, 0, -FIN_CIDAR * 1.02)):
        bos = _islem(bos, (V + d, F), 'INTERSECT')
    r = (V, F)
    for d in ((0, 0, 0), (0, -.031, 0), (0, 0, -.037)):  # agizlarda zar kalmasin: bosluk one ve asagi da tasar
        r = _islem(r, (bos[0] + d, bos[1]), 'DIFFERENCE')
    for k in ek:
        r = _islem(r, k, 'UNION')
    for lo, hi, M in kes:
        k = [tuple(M @ Vector([(lo, hi)[b][i] for i, b in enumerate(c)])) for c in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))]
        r = _islem(r, (np.array(k), [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]), 'DIFFERENCE')
    for k in kes2:
        r = _islem(r, k, 'DIFFERENCE')
    if not b_._kapali(r[1]) or not .1 * h0 < b_._hacim(*r) < .6 * h0:
        raise RuntimeError('%s: yuzgecin ici bosaltilamadi (%.2f / %.2f cm3)' % (ad, b_._hacim(*r), h0))
    print('GOVDE %s: ici bos, %.2f cm3 (dolu %.2f)' % (ad, b_._hacim(*r), h0))
    return _nesne(r, ad, 'body', coll)


XS = 7.75          # ust paneller ile yan paneller arasindaki derz
XN = 10.44         # burun ortasi ile burun koseleri arasindaki derz (V kanadi ile pah arasindaki kirisim)
XT = 5.39          # kuyruk ortasi ile kuyruk koseleri arasindaki derz
S_NH, S_NS, S_HD, S_SH, S_T = 15.9, 19.4, 33.8, 36.7, 51.2
_AB = o.MECH['airbrake']
_CF = o.MECH['charge_flap']
CF0, CF1, CFW = _CF['s'][0], _CF['s'][1], _CF['hw']
MIZ = o.TAIL_MI_Z
VF_UP, VF_DN, VT_UP, VT_DN = ('F', 1), ('F', -1), ('T', 1), ('T', -1)
KAPAK_PAY = .035   # acilan kapaklarin derz payi, yan basina (cm). Hedef en dar yerde 0,25 mm: et yonu her yamada biraz egik, derz 0,1 mm dalgalanir. Iki kapagin ortak derzinde her biri yarisini verir
# Hucre: plan gorunusunde x / s araligi; 'band': isik bandi orta cizgisinin ustu (+1) / alti (-1); 'z': yukseklik araligi.
# 2026-12-21: on ve arkada isik hatlari ayrim cizgisidir (V far bandi burnu, stop bandi kuyrugu ust / alt parcalara boler).
CELLS = {
    'body_bumper_F': [dict(s=(-99, S_NH), x=(-XN, XN), band=VF_DN)],                 # on tampon: kamera + sensor bandi + etek
    'body_bumper_FL': [dict(s=(-99, S_NH), x=(XN, 99), band=VF_DN)],
    'body_bumper_FR': [dict(s=(-99, S_NH), x=(-99, -XN), band=VF_DN)],
    'body_hood_nose': [dict(s=(-99, S_NH - KAPAK_PAY / 2), x=(-XN + KAPAK_PAY, XN - KAPAK_PAY), band=VF_UP)],    # burun on kaputu (acilir); yan derz payi: acilirken camurluga surtmez
    'body_nose_L': [dict(s=(-99, S_NH), x=(XN, 99), band=VF_UP), dict(s=(S_NH, S_NS), x=(XS, 99))],    # on camurluk
    'body_nose_R': [dict(s=(-99, S_NH), x=(-99, -XN), band=VF_UP), dict(s=(S_NH, S_NS), x=(-99, -XS))],
    'body_hood': [dict(s=(S_NH + KAPAK_PAY / 2, S_HD - KAPAK_PAY / 2), x=(-XS + KAPAK_PAY, XS - KAPAK_PAY))],                                 # govde orta kaputu (acilir)
    'body_deck': [dict(s=(S_HD + KAPAK_PAY / 2, _AB['s'][0] - KAPAK_PAY / 2), x=(-XS + KAPAK_PAY, XS - KAPAK_PAY))],                          # guverte kapagi (acilir)
    'body_airbrake': [dict(s=(_AB['s'][0] + KAPAK_PAY / 2, S_T - KAPAK_PAY), x=(-XS + KAPAK_PAY, XS - KAPAK_PAY))],   # A2 hava freni paneli (on kenarindan menteseli)
    'body_side_L': [dict(s=(S_NS, S_SH), x=(XS, 99))],
    'body_side_R': [dict(s=(S_NS, S_SH), x=(-99, -XS))],
    'body_haunch_L': [dict(s=(S_SH, S_T), x=(XS, 99))],
    'body_haunch_R': [dict(s=(S_SH, S_T), x=(-99, -XS))],
    'body_tail_C': [dict(s=(S_T, 99), x=(-XT, -CFW), band=VT_UP), dict(s=(S_T, 99), x=(CFW, XT), band=VT_UP)],   # kuyruk rafi (sarj kapaginin iki yani)
    'body_tail_L': [dict(s=(S_T, 99), x=(XT, 99), band=VT_UP)],
    'body_tail_R': [dict(s=(S_T, 99), x=(-99, -XT), band=VT_UP)],
    'body_charge_flap': [dict(s=(S_T, 99), x=(-CFW, CFW), band=VT_UP)],                          # sarj kapagi (acilir)
    'body_service_R': [dict(s=(S_T, 99), x=(-XT + .03, XT - .03), band=VT_DN, z=(MIZ, 99))],   # yan derz 0.3 mm: kapak kose tamponuna surtmeden doner      # arka servis kapagi (acilir)
    'body_bumper_R': [dict(s=(S_T, 99), x=(-XT, XT), z=(-99, MIZ))],                  # arka tampon dudagi + etek
    'body_bumper_RL': [dict(s=(S_T, 99), x=(XT, 99), band=VT_DN)],
    'body_bumper_RR': [dict(s=(S_T, 99), x=(-99, -XT), band=VT_DN)],
}
MOVING = ('body_airbrake', 'body_hood_nose', 'body_hood', 'body_deck', 'body_service_R', 'body_charge_flap')
# bindirme flanslari: (sahip parca, hucre). Flans sahibin kendi kenarinin 6 mm icinden baslar, komsunun altina 10 mm
# girer. Acilan kapaklarin (MOVING) kendi flansi yoktur: komsularin flansina ve iskelet kirislerine oturur.
FI, FO = 0.6, 1.0
FP, S_PA = 0.30, 28.0                             # pil agzi: orta kaputun yan dudagi s 28.0'a kadar dar (|x| 7.45'te biter); pil bu agizdan cikar
STRIPS = [
    ('body_bumper_F', dict(s=(-99, S_NH), x=(XN - FI, XN + FO), band=VF_DN)), ('body_bumper_F', dict(s=(-99, S_NH), x=(-XN - FO, -XN + FI), band=VF_DN)),
    ('body_nose_L', dict(s=(-99, S_NH), x=(XN - FO, XN + FI), band=VF_UP)), ('body_nose_R', dict(s=(-99, S_NH), x=(-XN - FI, -XN + FO), band=VF_UP)),
    ('body_nose_L', dict(s=(S_NH, S_NS), x=(XS - FO, XS + FI))), ('body_nose_R', dict(s=(S_NH, S_NS), x=(-XS - FI, -XS + FO))),
    ('body_nose_L', dict(s=(S_NS - FI, S_NS + FO), x=(XS, 99))), ('body_nose_R', dict(s=(S_NS - FI, S_NS + FO), x=(-99, -XS))),
    ('body_side_L', dict(s=(S_NS, S_PA), x=(XS - FP, XS + FI))), ('body_side_R', dict(s=(S_NS, S_PA), x=(-XS - FI, -XS + FP))),
    ('body_side_L', dict(s=(S_PA, S_SH), x=(XS - FO, XS + FI))), ('body_side_R', dict(s=(S_PA, S_SH), x=(-XS - FI, -XS + FO))),
    ('body_haunch_L', dict(s=(S_SH, S_T), x=(XS - FO, XS + FI))), ('body_haunch_R', dict(s=(S_SH, S_T), x=(-XS - FI, -XS + FO))),
    # derzin dudagi hep ONCE takilan panelde: sonraki panel ustune oturur (yan panel -> omuz -> kuyruk / arka kose)
    ('body_side_L', dict(s=(S_SH - FI, S_SH + FO), x=(XS, 99))), ('body_side_R', dict(s=(S_SH - FI, S_SH + FO), x=(-99, -XS))),
    # guverte arka kenari + hava freni mentesesi: iki kalca parcasinin ortada birlesen kirisi
    ('body_haunch_L', dict(s=(_AB['s'][0] - FO, _AB['s'][0] + .5), x=(0, XS - FO))),
    ('body_haunch_R', dict(s=(_AB['s'][0] - FO, _AB['s'][0] + .5), x=(-XS + FO, 0))),
    # kuyruk rafi: hava freninin arka dayama dudagi (ortasi sarj portuna acik), kalca arka kenari
    ('body_tail_C', dict(s=(S_T - FO, S_T + FI), x=(CFW + .2, XT), band=VT_UP)), ('body_tail_C', dict(s=(S_T - FO, S_T + FI), x=(-XT, -CFW - .2), band=VT_UP)),
    ('body_tail_C', dict(s=(S_T + .3, 99), x=(CFW - .12, CFW + FO), band=VT_UP)), ('body_tail_C', dict(s=(S_T + .3, 99), x=(-CFW - FO, -CFW + .12), band=VT_UP)),              # sarj kapaginin yan dayama dudagi: 1,2 mm (agiz 41,4 mm kalir, 40 mm'lik sarj ucu girer)
    ('body_tail_L', dict(s=(S_T - FO, S_T + FI), x=(XT, XS), band=VT_UP)), ('body_tail_R', dict(s=(S_T - FO, S_T + FI), x=(-XS, -XT), band=VT_UP)),
    ('body_haunch_L', dict(s=(S_T - FI, S_T + FO), x=(XS, 99))), ('body_haunch_R', dict(s=(S_T - FI, S_T + FO), x=(-99, -XS))),
    ('body_tail_C', dict(s=(S_T, 99), x=(XT - FI, XT + FO), band=VT_UP)), ('body_tail_C', dict(s=(S_T, 99), x=(-XT - FO, -XT + FI), band=VT_UP)),
    # arka servis kapaginin yan dayama dudaklari (kose tamponlarinda) ve tampon dudagi birlesimi
    ('body_bumper_RL', dict(s=(S_T, 99), x=(XT - FO, XT + FI), band=VT_DN, z=(MIZ + .5, 99))),
    ('body_bumper_RR', dict(s=(S_T, 99), x=(-XT - FI, -XT + FO), band=VT_DN, z=(MIZ + .5, 99))),
    ('body_bumper_R', dict(s=(S_T, 99), x=(XT - FI, XT + FO), z=(-99, MIZ))), ('body_bumper_R', dict(s=(S_T, 99), x=(-XT - FO, -XT + FI), z=(-99, MIZ))),
]
# pim (p) ve miknatis (m) noktalari, plan gorunusunde (x, s); x>0 olanlar aynalanir. Kapak kenarlarinda yalniz miknatis.
JOINTS = [('m', 10.0, 6.6), ('m', 10.0, 12.6),                # burun kaputu (camurluk dudaginda)
          ('m', 7.25, 17.7),
          ('m', 12.4, 19.9),                                 # yan paneller ve omuzlar yandan (x) surulur: derzlerinde dusey pim olamaz
          ('m', 7.25, 30.1), ('m', 7.25, 35.9),
          ('m', 7.25, 40.0), ('m', 7.25, 44.3),
          ('m', 3.4, 45.1),                                  # guverte arka kenari (kalca kirisi ustunde)
          ('p', 9.2, 50.75), ('m', 12.2, 50.75),
          ('p', 5.9, 52.5)]


def in_cell(c, x, s, z=None):
    xr = c.get('x', (-99, 99))
    sr = c.get('s', (-99, 99))
    if not (xr[0] <= x <= xr[1] and sr[0] <= s <= sr[1]):
        return False
    if z is None:
        return True
    if 'band' in c and (z - o.band_z(c['band'][0], x)) * c['band'][1] < 0:
        return False
    zr = c.get('z')
    return zr is None or zr[0] <= z <= zr[1]


def part_of(p):
    for name, cells in CELLS.items():
        if any(in_cell(c, p.x, o.s_of(p), p.z) for c in cells):
            return name
    for dx, ds in ((.04, 0), (-.04, 0), (0, .04), (0, -.04)):       # derz payinin icine dusen nokta: komsu kapak
        for name, cells in CELLS.items():
            if any(in_cell(c, p.x + dx, o.s_of(p) + ds, p.z) for c in cells):
                return name
    return 'body_hood_nose'


def cut_poly(bm, pts, n, pred=None):
    """Yuzeyden disbukey cokgen bir pencere ac: yerel bisect + icerde kalan yuzleri sil."""
    n = n.normalized()
    k = len(pts)
    cen = sum(pts, Vector()) / k
    rad = max((p - cen).length for p in pts)
    planes = []
    for i in range(k):
        a, b = pts[i], pts[(i + 1) % k]
        m = (b - a).cross(n)
        if m.length < 1e-9:
            continue
        m.normalize()
        if m.dot(cen - a) > 0:
            m = -m
        planes.append((a.copy(), m))

    def dpred(f):
        return f.normal.dot(n) > 0.6 and abs((cen - f.verts[0].co).dot(f.normal)) < 0.3
    pr = pred or dpred

    def near(f):
        c = f.calc_center_median()
        fr = max((v.co - c).length for v in f.verts)
        return (c - cen).length < rad + fr

    for pc, pn in planes:
        fs = [f for f in bm.faces if pr(f) and near(f)]
        geom = set(fs)
        for f in fs:
            geom.update(f.edges)
            geom.update(f.verts)
        if geom:
            bmesh.ops.bisect_plane(bm, geom=list(geom), dist=1e-5, plane_co=pc, plane_no=pn)
    dele = []
    for f in bm.faces:
        if not pr(f):
            continue
        c = f.calc_center_median()
        if pred is None and (c - cen).length > rad + 1e-3:
            continue
        if all((c - pc).dot(pn) < 1e-5 for pc, pn in planes):
            dele.append(f)
    if dele:
        bmesh.ops.delete(bm, geom=dele, context='FACES')
    bm.normal_update()
    return len(dele)


def _bis(bm, co, no):
    """no yonunde kalan (disaridaki) yari silinir."""
    g = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=g, dist=1e-5, plane_co=co, plane_no=no, clear_outer=True)


def clip_cell(src, cell):
    bm = src.copy()
    xr = cell.get('x', (-99, 99))
    sr = cell.get('s', (-99, 99))
    zr = cell.get('z', (-99, 99))
    for val, co, no in ((xr[0], Vector((xr[0], 0, 0)), -X), (xr[1], Vector((xr[1], 0, 0)), X),
                        (sr[0], Vector((0, sr[0] - o.HL, 0)), -Y), (sr[1], Vector((0, sr[1] - o.HL, 0)), Y),
                        (zr[0], Vector((0, 0, zr[0])), -Z), (zr[1], Vector((0, 0, zr[1])), Z)):
        if abs(val) > 90:
            continue
        _bis(bm, co, no)
    if 'band' in cell:
        # isik bandi orta cizgisi: sutunlar arasinda parca parca duzlem (cizgiyi ve boyuna ekseni icerir)
        kind, sign = cell['band']
        keys = o.band_keys(kind)
        segs = []
        for sg in (1, -1):
            for (x0, z0), (x1, z1) in zip(keys, keys[1:]):
                segs.append((sg, x0, x1, z0, z1))
            segs.append((sg, keys[-1][0], 99.0, keys[-1][1], keys[-1][1]))
        out = bmesh.new()
        for sg, x0, x1, z0, z1 in segs:
            lo, hi = (x0, x1) if sg > 0 else (-x1, -x0)
            if hi <= xr[0] or lo >= xr[1]:
                continue
            b2 = bm.copy()
            if lo > -90:
                _bis(b2, Vector((lo, 0, 0)), -X)
            if hi < 90:
                _bis(b2, Vector((hi, 0, 0)), X)
            n = Vector((-(z1 - z0) * sg, 0, x1 - x0 if x1 < 90 else 1.0)).normalized()      # yukari bakan duzlem normali
            _bis(b2, Vector((sg * x0, 0, z0)), -n * sign)
            me = bpy.data.meshes.new("_tmp")
            b2.to_mesh(me)
            b2.free()
            out.from_mesh(me)
            bpy.data.meshes.remove(me)
        bm.free()
        bm = out
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bm.normal_update()
    return bm


def clip_cells(src, cells):
    bm = clip_cell(src, cells[0])
    for c in cells[1:]:
        b2 = clip_cell(src, c)
        me = bpy.data.meshes.new("_tmp")
        b2.to_mesh(me)
        b2.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    if len(cells) > 1:
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bm.normal_update()
    return bm


def thicken(patch, t0, t1, out, mi=0, mi_in=None, tfun=None):
    """Yuzey yamasini iceri dogru t0..t1 araliginda esit kalinlikta kati yap; out bmesh'ine ekle.
    tfun(face) -> (t0, t1): yuz basina kalinlik (teker ustu inceltme); sinirda basamak duvari orulur."""
    patch.normal_update()
    dirs = {}
    for v in patch.verts:
        ns = []
        for f in v.link_faces:
            nn = f.normal
            if nn.length < 0.5:
                continue
            if all(nn.dot(m) < 0.9994 for m in ns):
                ns.append(nn.copy())
        if not ns:
            d = Vector((0, 0, 0))
        elif len(ns) == 1:
            d = ns[0]
        else:
            A = np.array([list(m) for m in ns])
            d = Vector(np.linalg.lstsq(A, np.ones(len(ns)), rcond=None)[0])
            if d.length > 2.2:
                d = d.normalized() * 2.2
        dirs[v] = d
    tt = {f: (tfun(f) if tfun else (t0, t1)) for f in patch.faces}
    cache = {}

    def vert(v, t):
        key = (v, round(t, 4))
        if key not in cache:
            cache[key] = out.verts.new(v.co - dirs[v] * t)
        return cache[key]
    mi_in = mi if mi_in is None else mi_in

    def face(vs, m):
        try:
            out.faces.new(vs).material_index = m
        except ValueError:
            pass
    for f in patch.faces:
        a, b = tt[f]
        face([vert(v, a) for v in f.verts], mi)
        face([vert(v, b) for v in reversed(f.verts)], mi_in)
    for e in patch.edges:
        lf = e.link_faces
        if len(lf) == 1:
            f = lf[0]
            a, b = tt[f]
            for lp in f.loops:
                if lp.edge is e:
                    v1, v2 = lp.vert, lp.link_loop_next.vert
                    face((vert(v2, a), vert(v1, a), vert(v1, b), vert(v2, b)), mi_in)
                    break
        elif len(lf) == 2 and tt[lf[0]] != tt[lf[1]]:
            v1, v2 = e.verts
            for k in (0, 1):
                a, b = tt[lf[0]][k], tt[lf[1]][k]
                if abs(a - b) > 1e-6:
                    face((vert(v1, a), vert(v2, a), vert(v2, b), vert(v1, b)), mi_in)


def skin_t(f):
    return (0.0, o.RELIEF if o.in_relief(f.calc_center_median()) else SKIN)


def flange_t(f):
    a = o.RELIEF if o.in_relief(f.calc_center_median()) else SKIN
    return (a + .015, a + 0.2)                                # komsunun ic yuzune 0.15 mm pay


def dudakta(ad, p):
    """p, `ad` parcasinin bindirme dudagi uzerinde mi (plan gorunusunde)?"""
    return any(ow == ad and in_cell(c, p.x, o.s_of(p), p.z) for ow, c in STRIPS)


def tidy(bm):
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-5)
    bm.normal_update()


KANAT_YARIK = (41.95, 43.12, 10.5)      # davlumbazin ic duvarinda (s0, s1, alt z): yuzgec vidasinin iskelet kolu buradan gecer; ustu acik, davlumbaz yandan girip cikar

def build(coll):
    surf = o.build_surface()
    raw = surf.copy()
    raw_bvh = o.bvh_of(raw)

    # ---------------- pencereler ----------------
    slots = o.led_slots()
    for sl in [s_ for s_ in slots if not s_['gizli']]:
        if not cut_poly(surf, sl['quad'], sl['n']):
            print("UYARI: yarik acilamadi", sl['name'])
    wins = o.windows()
    for name, w in wins.items():
        if not cut_poly(surf, w['quad'], w['n']):
            print("UYARI: cam penceresi acilamadi", name)
    for name, poly, n in o.service_holes():
        if not cut_poly(surf, poly, n):
            print("UYARI: delik acilamadi", name)
    fh = o.MECH['fin']
    for sgn in (1, -1):                                 # yuzgec kok kablosu deligi (kaidenin altinda, disaridan gorunmez)
        hx_, hs_, hh = fh['hole'][0], fh['hole'][1], fh['hole_hw']
        hit = raw_bvh.ray_cast(Vector((sgn * hx_, hs_ - o.HL, 40)), -Z)
        q = []
        hs2 = fh['hole_hs']
        for dx, ds in ((-hh, -hs2), (hh, -hs2), (hh, hs2), (-hh, hs2)):
            h_ = raw_bvh.ray_cast(Vector((sgn * hx_ + dx, hs_ + ds - o.HL, 40)), -Z)[0]
            q.append(h_)
        if hit[0] is None or any(v is None for v in q) or not cut_poly(surf, q, hit[1]):
            print("UYARI: yuzgec kablo deligi acilamadi", sgn)
    for ad_, dl in o.anchors_load().get('park', {}).get('delikler', {}).items():      # park sensoru delikleri (O14.4): konumlar park.py'nin onceki derlemesinden (kararli)
        pc, pn = Vector(dl['p']), Vector(dl['n'])
        if not cut_poly(surf, o.circle(pc + pn * .0, pn, pn.orthogonal().normalized(), dl['r'], 14), pn):
            print("UYARI: park deligi acilamadi", ad_)
    swins = o.small_windows()
    for name, w in swins.items():
        if not cut_poly(surf, w['quad'], w['n']):
            print("UYARI: kucuk pencere acilamadi", name)
    for key in ('F', 'R'):
        for sgn in (1, -1):
            top = o.ARCH[key]['top']
            cut_poly(surf, o.arch_poly(key, sgn), X * sgn,
                     pred=lambda f, sgn=sgn, top=top: f.calc_center_median().x * sgn > o.ARCH_X
                     and f.calc_center_median().z < top + 0.6)
    # teker ustu inceltme bolgesinin sinirlari (kalinlik basamagi bu cizgilerde)
    for co, no in [(Vector((sg * x_, 0, 0)), X) for x_ in o.RELIEF_X for sg in (1, -1)] + \
                  [(Vector((0, s - o.HL, 0)), Y) for rng in o.RELIEF_S for s in rng]:
        bmesh.ops.bisect_plane(surf, geom=surf.verts[:] + surf.edges[:] + surf.faces[:], dist=1e-5, plane_co=co, plane_no=no)
    tidy(surf)
    print("GOVDE yuzey (pencereler acik): tris %d" % len(surf.faces))

    # ---------------- parcalar ----------------
    extras = {name: MB() for name in CELLS}
    bms = {}
    for name, cells in CELLS.items():
        patch = clip_cells(surf, cells)
        bm = bmesh.new()
        thicken(patch, 0.0, SKIN, bm, 0, 1, tfun=skin_t)
        patch.free()
        bms[name] = bm
    flange = {name: bmesh.new() for name in CELLS}
    for owner, cell in STRIPS:
        patch = clip_cell(surf, cell)
        thicken(patch, SKIN, SKIN + 0.2, flange[owner], 1, 1, tfun=flange_t)
        patch.free()

    # LED cepleri (duvarlar parcaya ait): yarik disarida ince, arkasindaki cep 8 mm serit icin 9 mm
    for sl in [s_ for s_ in slots if not s_['gizli']]:
        cen = sum(sl['quad'], Vector()) / len(sl['quad'])
        if sl['seg'].startswith('v_') or sl['seg'].startswith('tail_c'):
            cen = cen - Z * .2                          # bant yariginin cebi alt parcada (yarik zaten derzdir)
        ex = extras[part_of(cen)]
        if sl['kind'] == 'face':
            tg = o.tray_geom(sl)
            ex.ring(tg['inner'], tg['outer'], sl['n'], -SKIN + 0.01, -sl['depth'], 1)
    shroud_R = None
    for name, w in wins.items():
        q, n, k = w['quad'], w['n'], w['off']
        ex = extras[part_of(sum(q, Vector()) / 4)]
        of = lambda d: o.off_poly(q, n, [d * c for c in k])
        ex.ring(of(.17), of(.30), n, -SKIN + 0.01, -SKIN - w['kal'] - .02, 1)   # cam yatagi
        for _s, p_, _u in o.cam_mandallari(name, CAM_MANDAL):                   # donen mandalin gobegi (O1,6 mm on delik, M2 kendi disini acar)
            ex.prism(o.circle(p_, n, n.orthogonal().normalized(), CAM_MANDAL['r'], 14), n, w['kal'] + .07, 0.0, 1)
    # ---------------- panel tutuculari (3. tur): pabuc / pim gobegi panelde, insertli kulak iskelette ya da tasiyicida ----------------
    def mb_cyl(mb, c0, e, r, L, mi=1, k=12):
        u = e.orthogonal().normalized()
        mb.prism(o.circle(c0, e, u, r, k), e, L, 0.0, mi)

    def mb_bar(mb, a, b, w, h, mi=1):
        d = b - a
        if d.length < .06:
            return
        n = d.normalized()
        sd = n.cross(Z)
        sd = sd.normalized() if sd.length > 1e-4 else X.copy()
        up = sd.cross(n)
        mb.prism([a - sd * w / 2 - up * h / 2, a + sd * w / 2 - up * h / 2, a + sd * w / 2 + up * h / 2, a - sd * w / 2 + up * h / 2], n, d.length, 0.0, mi)
    def ic_boy(p, e, r, L):
        """Gobegin disa dogru boyu: egik yuzeyde kenari da dis yuzun 0,6 mm icinde kalir."""
        u = e.orthogonal().normalized()
        w = e.cross(u)
        for i_ in range(12):
            a_ = i_ * math.pi / 6
            h_ = raw_bvh.ray_cast(p + (u * math.cos(a_) + w * math.sin(a_)) * r, -e, L + .5)
            if h_[0] is not None:
                L = min(L, h_[3] - .06)
        return max(L, .1)
    PN = tt.panel_noktalari(raw_bvh)
    TUT = []
    for t in PN:
        nm = 'body_' + t['panel']
        p, e = t['p'], t['e']
        own = [(d, co, n) for co, n, _i, d in raw_bvh.find_nearest_range(p, 6.0) if part_of(co) == nm]
        if not own:
            print("UYARI: panel tutucusu icin kendi yuzeyi bulunamadi", t['id'])
            continue
        d, co, n = min(own, key=lambda r_: r_[0])
        if t['ek'].get('kok'):                                          # kolun koku elle: en yakin yuzey isik bandinin / komsu dudagin arkasinda kaliyor, kol kesilip gobek havada kaliyordu
            kx_, ks_, kz_ = t['ek']['kok']
            hd = Q(math.copysign(kx_, p.x), ks_, kz_)
            d, co, n = min([(d_, c_, n_) for c_, n_, _i, d_ in raw_bvh.find_nearest_range(hd, 4.0) if part_of(c_) == nm], key=lambda r_: r_[0])
        kok = co - n * (.30 if t['ek'].get('kok') else SKIN * .6)      # elle koklu kol yuzeye egik gelir: ucu ic yuzde biter, kosesi disari tasmaz
        ex = extras[nm]
        if t['tur'] == 'vida':
            if t['ek'].get('havsa'):
                L_ = ic_boy(p, e, .42, .25)
                mb_cyl(ex, p - e * L_, e, .42, L_)
            else:
                L_ = ic_boy(p, e, .45, .25)
                mb_cyl(ex, p - e * L_, e, .45, L_)
                if not dudakta(nm, p):
                    mb_bar(ex, p - e * .125, kok, .6, .25)
        else:
            L_ = ic_boy(p, e, .36, .5)
            mb_cyl(ex, p - e * L_, e, .36, L_)
            if not dudakta(nm, p):
                mb_bar(ex, p - e * min(.25, L_ - .15), kok, .5, .3)
        if (kok - p).length > 3.0:
            print("GOVDE tutucu %s: panel kolu %.1f cm (uzun)" % (t['id'], (kok - p).length))
        TUT.append(t)

    # ---- arka servis ve sarj kapagi mentesesi: derzin altinda, iki panelin ic yuzune yapisik 0.5 mm TPU film (disaridan gorunmez)
    def film(sahip, kapak, id_, a, b):
        uc = []
        for p0, d0 in (a, b):
            loc, nrm, _i, _d = raw_bvh.ray_cast(Vector(p0), Vector(d0))
            uc.append(loc - nrm * (SKIN + .03))
        mb_bar(extras[sahip], uc[0], uc[1], 1.4, .06)
        MENTESE.append((id_, kapak, sahip, uc[1]))
    MENTESE, PIM_K = [], []
    zm, sc = o.TAIL_MI_Z, o.MECH['charge_flap']['s'][0]
    for i_, x_ in enumerate((3.2, -3.2)):
        film('body_bumper_R', 'body_service_R', 'm_servis_%d' % (i_ + 1), ((x_, 40, zm - .45), (0, -1, 0)), ((x_, 40, zm + .4), (0, -1, 0)))
    film('body_airbrake', 'body_charge_flap', 'm_sarj', ((0, sc - .45 - o.HL, 40), (0, 0, -1)), ((0, sc + .3 - o.HL, 40), (0, 0, -1)))
    # pimler ve miknatislar
    njoint = {'p': 0, 'm': 0}
    DERZ = []
    for kind, x0, s in JOINTS:
        for sgn in (1, -1):
            x = x0 * sgn
            loc, nrm, _, _ = raw_bvh.ray_cast(Vector((x, s - o.HL, 40)), -Z)
            if loc is None:
                print("UYARI: birlesim noktasi yuzeyi bulamadi", x, s)
                continue
            # flansin sahibi: bu noktada serit hucresi olan parca; komsu: kabugu burada olan parca
            owner = next((ow for ow, c in STRIPS if in_cell(c, x, s, loc.z) and ow != part_of(loc)), None)
            nb = part_of(loc)
            if owner is None:
                continue
            u = nrm.cross(Y).normalized()
            njoint[kind] += 1
            if kind == 'p':
                DERZ.append((owner, nb, loc - nrm * .15, nrm.copy()))
                extras[owner].prism(o.circle(loc, nrm, u, .15, 10), nrm, -0.08, -SKIN - 0.2, 2)
            else:
                extras[owner].prism(o.circle(loc, nrm, u, .30, 12), nrm, -SKIN - 0.2, -SKIN - 0.42, 3)
                extras[owner].ring(o.circle(loc, nrm, u, .30, 12), o.circle(loc, nrm, u, .5, 12), nrm,
                                   -SKIN - 0.19, -SKIN - 0.42, 1)
                extras[nb].prism(o.circle(loc, nrm, u, .30, 12), nrm, -SKIN + 0.16, -SKIN - 0.005, 3)
    print("GOVDE birlesim: %d pim, %d miknatis cifti" % (njoint['p'], njoint['m']))

    objs = {}
    for name, bm in bms.items():
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.6), verts=bm.verts[:], edges=bm.edges[:],
                                 delimit={'MATERIAL'})
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        for m in MATS:
            me.materials.append(o.mat(m))
        ob = o.disari(bpy.data.objects.new(name, me), .2)                       # panel kabugun kendisi: yarik kenarlari kabugun kirisi kadar (0,12 mm) sapar
        coll.objects.link(ob)
        bev = ob.modifiers.new("bevel", 'BEVEL')
        bev.width = 0.035
        bev.segments = 1
        bev.limit_method = 'ANGLE'
        bev.angle_limit = math.radians(28)
        o.apply_modifiers(ob)
        # flans + ekler (pah gormez)
        bm2 = bmesh.new()
        bm2.from_mesh(ob.data)
        fl = flange[name]
        if fl.faces:
            bmesh.ops.recalc_face_normals(fl, faces=fl.faces[:])
            tmp = bpy.data.meshes.new("_fl")
            fl.to_mesh(tmp)
            bm2.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
        fl.free()
        if not extras[name].empty():
            tmp = extras[name].to_mesh("_ex")
            bm2.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
        bm2.to_mesh(ob.data)
        bm2.free()
        for poly in ob.data.polygons:
            poly.use_smooth = False
        ob.data.validate()
        objs[name] = ob

    # ---------------- kamera camlari (1 mm polikarbonat; icten yataga oturur, ekler.cam_mandal tutar) ----------------
    for name, w in wins.items():
        gl = MB()
        gl.prism(o.off_poly(w['quad'], w['n'], [.15 * c for c in w['off']]), w['n'], -SKIN - 0.005, -SKIN - w['kal'])
        objs[name] = gl.to_object(name, ['glass'], coll)

    # ---------------- kucuk pencere camlari (IR alici, ToF, yan kamera): koyu, icten yapistirilir ----------------
    for name, w in swins.items():
        gl = MB()
        gl.prism(o.off_poly(w['quad'], w['n'], .12), w['n'], -SKIN - 0.005, -SKIN - 0.15)
        objs['win_' + name] = gl.to_object('win_' + name, ['ir_glass'], coll)

    # ---------------- davlumbazlar ----------------
    for key, s_ax in (('F', o.FRONT_AXLE_S), ('R', o.REAR_AXLE_S)):
        L = o.LINER[key]
        xw = L['xin'] - .15 if key == 'F' else L['xin']
        for sgn, sd in ((1, 'L'), (-1, 'R')):
            g = G("liner_%s%s" % (key, sd), coll)

            def section(s0):
                c0 = Q(sgn * o.WHEEL_X, s0, o.WHEEL_R + .3)
                pts = []
                for a in range(0, 181, 10):
                    ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
                    d = Vector((sgn * ca, 0, sa))
                    hit = raw_bvh.ray_cast(c0, d)
                    dist = hit[3] - ((o.RELIEF if o.in_relief(hit[0]) else SKIN) + 0.025) if hit[0] is not None else 8.0
                    if hit[0] is not None and any(in_cell(c_, hit[0].x, o.s_of(hit[0]), hit[0].z) for _ow, c_ in STRIPS):
                        dist -= .30                                        # derz dudaginin altinda biter
                    if ca < 0:
                        dist = min(dist, (o.WHEEL_X - L['xin']) / max(1e-3, -ca))
                    pts.append(c0 + d * dist)
                pts.append(Vector((pts[-1].x, c0.y, 1.9)))
                pts.append(Vector((pts[0].x, c0.y, 1.9)))
                g.poly(pts, Y, -0.07, 0.07, 'body_in')
            section(L['s1'])
            if key == 'R':
                section(L['s0'])
            # ic perde: yandan bakinca govde ici gorunmesin; ust rot ve amortisorun ulasamadigi yukseklikten tavana
            pts = []
            n = 10
            for i in range(n):
                s = L['s0'] + (L['s1'] - L['s0']) * i / (n - 1)
                hit = raw_bvh.ray_cast(Q(sgn * xw, s, L['zc'] - .5), Z)
                pts.append(Q(sgn * xw, s, (hit[0].z - SKIN - 0.06) if hit[0] is not None else L['zc'] + 2))
            if key == 'R':                                                      # X4 yuzgec kablosunun gecisi: ust kenara acik U yarik, 17 mm genis (kablolar.py rota.delik ile ayni yer)
                on_, ar_ = [p for p in pts if o.s_of(p) < 48.85], [p for p in pts if o.s_of(p) > 50.55]
                zu = lambda s: raw_bvh.ray_cast(Q(sgn * xw, s, L['zc'] - .5), Z)[0].z - SKIN - 0.06
                on_ = ([p for p in on_ if o.s_of(p) < KANAT_YARIK[0]] + [Q(sgn * xw, KANAT_YARIK[0], zu(KANAT_YARIK[0])), Q(sgn * xw, KANAT_YARIK[0], KANAT_YARIK[2]), Q(sgn * xw, KANAT_YARIK[1], KANAT_YARIK[2]),
                       Q(sgn * xw, KANAT_YARIK[1], zu(KANAT_YARIK[1]))] + [p for p in on_ if o.s_of(p) > KANAT_YARIK[1]])
                pts = on_ + [Q(sgn * xw, 48.85, zu(48.85)), Q(sgn * xw, 48.85, 10.35), Q(sgn * xw, 50.55, 10.35), Q(sgn * xw, 50.55, zu(50.55))] + ar_
            pts += [Q(sgn * xw, L['s1'], L['zc']), Q(sgn * xw, L['s0'], L['zc'])]
            if min(p.z for p in pts[:n]) > L['zc'] + .2:
                g.poly(pts, X, -0.07, 0.07, 'body_in')
            if key == 'F':                                                     # on perdenin (havalandirma) dis kanadi: x 7.5'ten ic duvara; perde borularin arasindan inebilsin
                g.box(Q(sgn * (7.50 + xw) / 2, 15.23, (6.95 + 8.75) / 2), (xw - 7.50, .16, 1.8), 'body_in')
            objs[g.name] = g.done()

    # ---------------- yuzgecler (A1): mile bagli bicak; dik konumda kurulur, rig mili dondurur ----------------
    # v2 bicimi: camurluktan yukselen fasetli kama. Eksenin onu sabit (finbase_*: govdeye gomulu, kesintisiz gecis),
    # arkasi donen ici bos kabuk (fin_*: alti acik, park pozunda govdeye 0.8 mm arayla oturur). Kabugun icinde govdeye
    # sabit dar bir kaide (fincore_*) durur: kabuk yukselince alttan icerisi gorunmez, mil ve itme cubugu icinde kalir.
    f = o.MECH['fin']
    fold = o.fin_fold_angle()

    MIL_UC = {}

    def oluklu(mb, o1, o2, i2, i1, q, mov):
        """Yuzgecin ust yuzu (o1, o2, i2, i1) + icinde LED seridinin dik oturdugu 3,6 mm derin oluk."""
        a, b, y = o.fin_serit(q, mov)
        nu = o.qnormal([o1, o2, i2, i1], o.UP)
        y = (y if y.dot(o1 - i1) > 0 else -y) * .06
        d_ = (b - a).normalized() * .01
        if (b - a).dot(o2 - o1) < 0:
            a, b, d_ = b, a, -d_
        r = [p - nu * (p - o1).dot(nu) for p in (a - d_ + y, b + d_ + y, b + d_ - y, a - d_ - y)]
        t_ = [p - nu * .36 for p in r]
        dis = [o1, o2, i2, i1]
        for k in range(4):
            j = (k + 1) % 4
            mb.f(dis[k], dis[j], r[j], r[k])
            mb.f(r[k], r[j], t_[j], t_[k])
        mb.f(*t_)
    for side in ('L', 'R'):
        sgn = 1 if side == 'L' else -1
        fq_ = {mov: q for q, _n, mov in o.fin_led_quads(side)}

        def zs(x, s):
            h = raw_bvh.ray_cast(Vector((sgn * x, s - o.HL, 40)), -Z)[0]
            return h.z if h is not None else 10.0
        t = o.fin_top(side)
        A_o, A_i = t['A']
        K_o, K_i = t['K']
        P_o, P_i = t['P']
        T_o, T_i = t['T']
        hx, sp, w = f['hx'], f['sp'], f['w']
        # ---- sabit on kisim
        mb = MB()
        B_o, B_i = P(sgn * (hx + w), sp, zs(hx + w, sp) - .05), P(sgn * (hx - w), sp, zs(hx - w, sp) - .05)
        A_b = P(sgn * hx, f['s0'] - .9, zs(hx, f['s0'] - .9) - .04)              # burun: yuzeye oturan on uc (kabugu delmez)

        def ek(B, a, k_, t):                                                   # yan duzlemin panel yuzeyiyle kesistigi nokta (0.5 mm gomulu): duz taban yuzeyin 5 mm altina iniyor, ustten gecis agzi 1.7 mm oluk birakiyordu
            c, tp = A_b.lerp(B, t), a.lerp(k_, t)
            lo, hi = 0.0, 1.0
            for _ in range(24):
                u = (lo + hi) / 2
                q = c.lerp(tp, u)
                if q.z < zs(abs(q.x), o.s_of(q)) - .05:
                    lo = u
                else:
                    hi = u
            return c.lerp(tp, lo)
        TS = [0.0, .12, .25, .4, .55, .7, .84, .952, 1.0]
        eo, ei = [A_b] + [ek(B_o, A_o, K_o, t_) for t_ in TS[1:]], [A_b] + [ek(B_i, A_i, K_i, t_) for t_ in TS[1:]]
        to, ti = [A_o.lerp(K_o, t_) for t_ in TS], [A_i.lerp(K_i, t_) for t_ in TS]
        for a_ in range(len(TS) - 1):
            b_ = a_ + 1
            mb.f(eo[a_], eo[b_], to[b_], to[a_])
            mb.f(ei[a_], ti[a_], ti[b_], ei[b_])
            mb.f(to[a_], to[b_], ti[b_], ti[a_])
            mb.f(*([A_b, ei[b_], eo[b_]] if a_ == 0 else [eo[a_], ei[a_], ei[b_], eo[b_]]))
        mb.f(A_b, A_o, A_i)
        mb.f(eo[-1], ei[-1], ti[-1], to[-1])                                   # arka yuz: dolu ve duz. (Eskiden 3,5 mm derin, KALINLIKSIZ bir yaka vardi: baskida yarisi yoktu, servo acilinca burun icine giriyordu.)
        kd = _kati(mb, 'finbase_' + side)
        a, b, y = o.fin_serit(fq_[False], False)                               # LED olugu 3,6 mm derin; arka ucu acik, bicaktakiyle uc uca
        nu, y, d_ = o.qnormal([A_o, K_o, K_i, A_i], o.UP), y * .06, (b - a).normalized()
        a, b = a - d_ * .01, b + d_ * .1
        # onde kaide oluktan alcak: oluk tabani deliyordu. Olugun altina 1 mm omurga: panel agzinin icinde, ic yuzu panelin ic yuzuyle bir (tekere yaklasmaz)
        so = [o.s_of(a) - .15 + .35 * k for k in range(7)]
        om = [(s_, zs(hx - .1, s_) - .15) for s_ in so] + [(s_, zs(hx - .1, s_) + .03) for s_ in so[::-1]]
        kd = _islem(kd, _boy_kati(*[[P(sgn * (hx - .1 + h), s_, z_) for s_, z_ in om] for h in (-.2, .2)]), 'UNION')
        kd = _islem(kd, _boy_kati(*[[p + nu * h for p in (a + y, b + y, b - y, a - y)] for h in (-.36, .3)]), 'DIFFERENCE')
        pv, dl = o.fin_pivot(sgn), f['dil']                                    # mafsal dili: kaideyle tek baski, bos bicagin icinde mili tasir
        ds = [P(0, dl['s0'], pv.z + dl['r']), P(0, dl['s0'], dl['z0']), P(0, sp + .06, dl['z0'])] + \
             [P(0, f['piv_s'] + dl['r'] * math.cos(q), pv.z + dl['r'] * math.sin(q)) for q in [math.radians(-60 + 15 * k) for k in range(11)]]
        kd = _islem(kd, _boy_kati(*[[p + X * (pv.x + h) for p in ds] for h in (-dl['hw'], dl['hw'])]), 'UNION')
        mb = MB()
        mb.verts, mb.faces, mb.fmat = [Vector(p) for p in kd[0]], [list(p) for p in kd[1]], [0] * len(kd[1])
        mb.prism(o.circle(P(sgn * hx, 42.6, zs(hx, 42.6) - .04), Z, X, .25, 12), Z, -.12, .06, 0)        # vida gobegi: panelin 1.5 mm etini gecer, iskelet kulagina oturur
        PIM_K.append(('g_kanat_%s_kaide' % side, 'finbase_' + side, 'body_haunch_' + side, (eo[4] + eo[5]) / 2))
        objs['finbase_' + side] = o.disari(mb.to_object('finbase_' + side, ['body'], coll), 1000)
        # ---- donen arka kabuk: taban noktalari park pozunda yuzeyin 0.8 mm ustunde tanimlanir, kurulum pozuna dondurulur
        Mup = o.fin_rot(sgn, fold)
        sg_ = sp + f['gap']

        def park(x, s, dz=.08):
            return Mup @ P(sgn * x, s, zs(x, s) + dz)
        Mdn = o.fin_rot(sgn, -fold)
        # burun: once kaidenin icine uzatilir, sonra iki uc pozda birden kesilir (asagida): hicbir pozda kaideye girmez
        wn = w - f['inset']
        sn = sp - f['nose'] - (f['piv_z'] - (zs(hx, sp) + .08)) * math.sin(fold)
        Bo2, Bi2 = park(hx + wn, sn), park(hx - wn, sn)
        Mo, Mi = park(hx + f['wM'], f['sM']), park(hx - f['wM'], f['sM'])
        D = park(hx - .1, f['D'][0], f['D'][1])
        N = P(sgn * o.fin_x(f['N'][1]), f['N'][0], f['N'][1])
        Ro = (Mo + P_o + T_o) / 3 + X * sgn * .12                                  # yan faset tepeleri (v2'deki R)
        Ri = (Mi + P_i + T_i) / 3 - X * sgn * .12
        mb = MB()
        for Rg, loop in ((Ro, [Bo2, P_o, T_o, N, D, Mo]), (Ri, [Bi2, P_i, T_i, N, D, Mi])):
            for k in range(6):
                mb.f(Rg, loop[k], loop[(k + 1) % 6])
        oluklu(mb, P_o, T_o, T_i, P_i, fq_[True], True)
        mb.f(T_o, T_i, N)
        # burun ve alt acik: LED kablosu burundan kaideye gecer; cekirdek, itme pimi ve vidasi alttan girer. Burun, kaidenin duz arka yuzunun `derz` kadar
        # gerisinde baslar: mil eksenin altinda en yakin poz park (fin 0), ustunde fin 1; ikisi de kesilir, aradaki pozlarda aralik daha buyuktur.
        # Mil: kabugun iki ic gobegindeki delikte; ic yandan surulur, dis yanda `kor` kadar et kalir (disaridan gorunmez).
        bas, ml, dl = P(0, sp, 10).y + f['derz'], f['mil'], f['dil']
        kes = [((min(0, sgn * 20), bas - 3, 5), (max(0, sgn * 20), bas, 20), M_) for M_ in (Mup, Matrix.Identity(4))]
        dk = o.BVHTree.FromPolygons([tuple(v_) for v_ in mb.verts], [tuple(f_) for f_ in mb.faces])

        def yanx(dz, yon):                                                     # kabugun dis yuzu, milden `dz` yukarida; yon + dis yan, - ic yan
            h = dk.ray_cast(pv + Z * dz, X * sgn * yon)[0]
            return (h.x - pv.x) * sgn
        rg = dl['r'] - .01
        d_dis, d_ic = min(yanx(rg, 1), yanx(-rg, 1)) - .03, max(yanx(rg, -1), yanx(-rg, -1)) + .03
        m_dis, m_ic = yanx(ml['r'] + .01, 1) - ml['kor'], max(yanx(ml['r'], -1), yanx(-ml['r'], -1)) + .02
        halka = lambda h, r_: [pv + X * sgn * h + Y * r_ * math.cos(q) + Z * r_ * math.sin(q) for q in [2 * math.pi * k / 16 for k in range(16)]]      # noqa: E731
        gob = [_boy_kati(halka(a_, rg), halka(b_, rg)) for a_, b_ in ((dl['hw'] + .04, d_dis), (d_ic, -dl['hw'] - .04))]
        MIL_UC[side] = (pv + X * sgn * m_ic, pv + X * sgn * (m_dis - .01))
        objs['fin_' + side] = o.disari(ici_bos(mb, ((Bo2, P_o, P_i, Bi2), (Bo2, Bi2, Mi, Mo), (Mo, Mi, D)), 'fin_' + side, coll, kes, gob,
                                               [_boy_kati(halka(-1.5, ml['r'] + .008), halka(m_dis, ml['r'] + .008))]), 1000)
        # ---- kaide (sabit, kabugun icinde): park pozundaki kabugun icine sigar
        # kaide: alti ve onu acik kabuk (LED kok kablosunun kanali); kablo kuyruktan govdedeki delikten icine cikar
        sc = f['core_s']                                                       # kaide mentesenin 1.1 cm arkasinda baslar: onu kok lehim pedinin yeri
        zc_ = f['zK'] - .55 - (sc - sg_ - .14) * .204
        c0 = [P(sgn * (hx + .55), sc, zs(hx + .55, sc) - .1), P(sgn * (hx - .7), sc, zs(hx - .7, sc) - .1),
              P(sgn * o.fin_x(zc_), sc, zc_)]
        sb = 51.90                                                             # 52,05'te ic arka kosesi parktaki bicagin ic cidarina giriyordu
        c1 = [P(sgn * (hx + .42), sb, zs(hx + .42, sb) - .1), P(sgn * (hx - .60), sb, zs(hx - .60, sb) - .1),
              P(sgn * (hx - .2), sb, zs(hx, sb) + .92)]
        # Bicagin itme pimi cekirdege ustten iner: dolu cekirdekte pimin yolu kadar yarik gerekir (eskiden acik yuzeydi, baskida pim etin icinde kaliyordu).
        mb = MB()
        mb.f(c0[0], c0[2], c1[2], c1[0])
        mb.f(c0[1], c0[2], c1[2], c1[1])
        mb.f(c1[0], c1[1], c1[2])
        mb.f(c0[0], c0[1], c0[2])
        mb.f(c0[0], c0[1], c1[1], c1[0])
        ck = _kati(mb, 'fincore_' + side)
        yr, pn = f['yarik'], P(sgn * f['pin'][0], f['pin'][1], f['pin'][2])
        pk = o.fin_rot(sgn, -fold) @ pn                                        # pim parkta (sabit yuzgecte hep burada)
        servo = moduller.OPSIYON['yuzgec_servo']
        pb_ = 0.0 if servo else .07                                            # sabit yuzgecin pabucu pimden genis
        yk = lambda x0, x1, z0: _boy_kati(*[[P(x_, s_, z_) for s_, z_ in ((o.s_of(pk) - yr['on'] - pb_, z0), (o.s_of(pn) + yr['ar'] + pb_, z0), (o.s_of(pn) + yr['ar'] + pb_, 14), (o.s_of(pk) - yr['on'] - pb_, 14))] for x_ in sorted((sgn * x0, sgn * x1))])      # noqa: E731
        ck = _islem(ck, yk(11, 15, pk.z + yr['z']), 'DIFFERENCE')
        if not servo:                                                          # sabit yuzgec: kilit vidasi (M2x6) alttan, cekirdegin tabanindan bicagin pabucuna: gecis deligi + bas yuvasi + alyan agzi
            kv, daire = Vector(o.fin_kilit(sgn)), lambda r_, z_: [Vector((o.fin_kilit(sgn)[0] + r_ * math.cos(q), o.fin_kilit(sgn)[1] + r_ * math.sin(q), z_)) for q in [2 * math.pi * k / 20 for k in range(20)]]      # noqa: E731
            for r_, zu in ((.11, kv.z + 1), (.22, kv.z - .3), (.31, kv.z - .5)):
                ck = _islem(ck, _boy_kati(daire(r_, 9), daire(r_, zu)), 'DIFFERENCE')
        if servo:                                                              # itme cubugu alttan, ic yandan gelir: ic yan da acilir, cekirdegin iki ucunu dis yandaki et baglar
            ck = _islem(ck, yk(11, yr['x'], 10), 'DIFFERENCE')
        # ortu dili: X4 kuyruk karti (eklentiler.py fin_fis_*, |x| 12,1-13, s 49,2-50,2, ustu z 11,28) kaidenin ic yanindan 4 mm tasiyor; panel agzinin bu
        # serbest seridinden arkadan bakinca teker boslugunun isigi beyaz leke gibi gorunuyordu. Dil kaideyle tek baski (cekirdegin altina 4-6 mm girer, kart ona
        # yapisir), kartin ustune oturur, ustu panel yuzunun 0,4 mm altinda; kenarlari kartinkiyle ayni: panel agzi buyumez.
        ck = _islem(ck, _boy_kati(*[[P(sgn * x_, s_, z_) for x_, z_ in ((12.1, 11.275), (13.0, 11.275), (13.0, zs(13.0, s_) - .04), (12.1, zs(12.1, s_) - .04))]
                                    for s_ in (49.2, 50.2)]), 'UNION')
        objs['fincore_' + side] = o.disari(_nesne(ck, 'fincore_' + side, 'body_in', coll), 1000)
        g = G("finaxle_" + side, coll)                                          # 1.2 mm celik mil: kaidenin dilinden gecer, uclari bicagin iki gobeginde; dis yandan gorunmez
        g.rod(*MIL_UC[side], f['mil']['r'], 'body_in', seg=12)
        objs[g.name] = o.disari(g.done(), 1000)                          # yuzgec kabugunun icinde
        if not servo:                                                          # sabit yuzgec: pim yerine ayni yarikta pabuc (kabugun ic cidarina yapisik), kilit vidasi buna girer; o1,6 delik, M2 disini kendi acar
            pb = _islem(_boy_kati(*[[Vector((sgn * x_, kv.y + y_, kv.z + z_)) for y_, z_ in ((-.21, .03), (.21, .03), (.21, .40), (-.21, .40))] for x_ in (12.40, 13.30)]),
                        _boy_kati(daire(.08, kv.z - 1), daire(.08, kv.z + 1)), 'DIFFERENCE')
            pb = (np.array([tuple(Mup @ Vector(v_)) for v_ in pb[0]]), pb[1])      # kabuk fin 1 pozunda kurulur, rig parka indirir
            objs['finpin_' + side] = o.disari(_nesne(pb, 'finpin_' + side, 'body_in', coll), 1000)
            continue
        g = G("finpin_" + side, coll)                                           # kabugun ic yuzundeki itme pimi (kabukla doner)
        g.rod(pn - X * sgn * .28, pn + X * sgn * .14, .07, 'body_in', seg=8)       # kabugun ic cidarina yapisik (eskiden 2,2 mm onunde bosta bitiyordu); kaide kanalindaki kabloya uzanmaz
        objs[g.name] = o.disari(g.done(), 1000)

    # ---------------- olcu + teker boslugu ----------------
    info = {}
    allbm = bmesh.new()
    big = (0, '')
    for name, ob in objs.items():
        allbm.from_mesh(ob.data)
        if name.startswith('body_'):
            xs = [v.co.x for v in ob.data.vertices]
            ys = [v.co.y for v in ob.data.vertices]
            zs = [v.co.z for v in ob.data.vertices]
            dim = (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
            info['dim_' + name] = [round(d, 2) for d in dim]
            print("PARCA %-14s %5.1f x %5.1f x %4.1f cm  tris %d" % (name, dim[0], dim[1], dim[2], len(ob.data.loop_triangles) or 0))
            if max(dim) > big[0]:
                big = (max(dim), name)
    print("EN BUYUK PARCA: %s %.1f cm" % (big[1], big[0]))
    info['largest'] = [big[1], round(big[0], 2)]
    xs = [v.co.x for v in allbm.verts]
    ys = [v.co.y for v in allbm.verts]
    zs = [v.co.z for v in allbm.verts]
    info['bbox'] = [round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2), round(max(zs), 2)]
    print("GOVDE bbox: W %.2f  L %.2f  tepe z %.2f" % tuple(info['bbox']))
    bvh = o.bvh_of(allbm)
    samples = o.tyre_samples()
    rows = []
    print("wheel_clearance (cm): aks, kirma, sikisma -> en yakin mesafe / giren nokta")
    for key, s_ax, steers in (('F', o.FRONT_AXLE_S, (-o.STEER_MAX, -24, -14, 0, 14, 24, o.STEER_MAX)), ('R', o.REAR_AXLE_S, (0,))):
        for st in steers:
            for bump in (0.0, 0.6, o.BUMP):
                M = o.wheel_pose(1, s_ax, st, bump)
                c = M.translation
                mind, pen, worst, mloc = 9.0, 0, None, c
                for p in samples:
                    w = M @ p
                    d = w - c
                    hit = bvh.ray_cast(c, d.normalized(), d.length)
                    if hit[0] is not None:
                        pen += 1
                        dep = d.length - hit[3]
                        if worst is None or dep > worst[0]:
                            worst = (dep, w.copy())
                    else:
                        nd = bvh.find_nearest(w)[3]
                        if nd < mind:
                            mind, mloc = nd, w.copy()
                rows.append([key, st, bump, round(mind, 2), pen, round(worst[0], 2) if worst else 0.0])
                msg = "  %s  kirma %+5.0f  sikisma %.1f : bosluk %.2f (x %.1f s %.1f z %.1f)" % (
                    key, st, bump, mind, mloc.x, mloc.y + o.HL, mloc.z)
                if pen:
                    msg += "   GIRISIM %d nokta, en derin %.2f @ x %.1f s %.1f z %.1f" % (
                        pen, worst[0], worst[1].x, worst[1].y + o.HL, worst[1].z)
                print(msg)
    info['wheel_clearance'] = rows
    # dusey: camurluk ic tavani
    for key, s_ax in (('F', o.FRONT_AXLE_S), ('R', o.REAR_AXLE_S)):
        hit = bvh.ray_cast(Q(o.WHEEL_X, s_ax, o.WHEEL_R), Z)
        if hit[0] is not None:
            info['roof_' + key] = round(hit[0].z, 2)
            print("  %s camurluk ic tavani z %.2f  (lastik tepesi %.2f, sikismada %.2f)" %
                  (key, hit[0].z, 2 * o.WHEEL_R, 2 * o.WHEEL_R + o.BUMP))
    allbm.free()
    surf.free()
    raw.free()
    moduller.sifirla()
    for t in TUT:
        if t['tur'] == 'vida':
            hv = bool(t['ek'].get('havsa'))
            gz = hv or bool(t['ek'].get('dudak'))
            tt.bagla(coll, t['id'], 'body_' + t['panel'], t['karsi'], t['p'], t['e'], t['olcu'], 'arac', t=.25, havsa=gz,
                     mat='chip' if hv else 'steel', **({'neden': t['ek']['neden']} if hv else {}))
        else:
            tt.kayit(t['id'], 'pim', 'body_' + t['panel'], t['karsi'], t['p'], t['e'], t['olcu'], 'arac')
    for id_, pa_, kr_, p in PIM_K:
        tt.kayit(id_, 'gecme', pa_, kr_, p, -Z, 'kaide panelin agzina 3-5 mm gomulu: cevresi donmeyi keser', 'arac', derinlik_cm=.4)
    for id_, kapak, sahip, p in MENTESE:
        tt.kayit(id_, 'mentese', kapak, sahip, p, X, 'TPU film mentese 14 x 0.5 mm, iki ic yuze yapisik', 'arac')
    for i, (ow, nb, p, n) in enumerate(DERZ):                                        # derz pimleri: kabuga gomulu D3 pim, komsunun kor deligine girer (derinlik 2.2 mm)
        tt.kayit('p_derz_%d' % (i + 1), 'pim', nb, ow, p, -n, 'D3 derz pimi', 'arac', derinlik_cm=.22)
    info['baglanti'] = moduller.kayit()
    o.anchors_save('govde', info)
