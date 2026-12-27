# -*- coding: utf-8 -*-
"""
bosalt.py - panel ici bosaltmalar: butun moduller kurulduktan sonra calisir (build.py), out/govde.blend'i gunceller.

Baski parcasi oldugu icin panelin IC yuzunde, arkasina denk gelen parcanin (serit, kart kenari, kulak, vida basi) yeri acilir:
cep = parcanin kendisi + PAY (0.15 mm), takma yonunde GIRIS boyunca uzatilmis. Dis yuzde en az DIS_ET (0.75 mm, iki cidar) et kalir;
daha derin istek KESILMEZ, 'BOSALT UYARI' olarak yazilir (gercek catisma: parca tasinmali). Sonra takilan sabit panel, once
takilanin dudagina gore ayni yolla tiraslanir. Kesim kapali kati parca parca yapilir; dokunmayan parcalar degismez.
"""
import bpy
import bmesh
import os
import re
import time
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import onbellek
import ortak as o
import tutucu as tt
from fiziki_olcu import ESTOP

PAY = .04                                           # cep / derz payi 0,4 mm
GIRIS = (0.0, .08, .2, .4)
YOL = ((0.0, .4), (.4, 1.0))                        # (8 cm'ye kadar supurme denendi: omuz panelinin kulak dayamalarini ve tel yuvasini da kesiyordu)
YOL_ESKI = ((0.0, .4), (.4, 1.0), (1.0, 2.0), (2.0, 4.0), (4.0, 8.0))      # takma yolu dilimleri (cm): disbukey parcanin dilim boyunca supurulmus hacmi (zarf) tek kesici
DIS_ET = .075                                       # dis yuzde en az 0,75 mm et (iki cidar). 1,2 mm denendi: LED difuzor yuvalari (0,6-0,9 mm et, isik gecsin diye ince) ve
                                                    # tasiyici raylari kesilmeyip panelle ic ice kaliyordu
PAY_DAR = .015                                      # panelin DAYANDIGI parca (iskelet kulagi, kendi vidasi) ve kapaga yapisik parcalar: temas yuzu acilmaz
DAYANAK = re.compile(r'^(frame_kulak|insert_|liner_)')
KAPAK = re.compile(r'^body_(deck|hood|hood_nose|airbrake|service|charge_flap)')      # menteseli: oteleme yolu yok
DELER = re.compile(r'^(fincore_|finbase_|fin_fis_|fin_rod_|vida_kanat_|alet_|yan_(yuva|kapak|kamera)_|vida_yankam_|vida_tail_[LR]_2)')      # dis yuzden gecmesi istenenler (yuzgec altinda / gorunur havsa bas)
YAN_KAM = re.compile(r'^(yan_(yuva|kapak|kamera)_|vida_yankam_)')      # DELER'in yandan takilani: birim panelden SONRA distan girer, pencere disa dogru supurulur
YALNIZ = os.environ.get('BAT_BOSALT', '')           # hizli deneme: yalniz bu panel kalibi

# panel -> takma yonu (parcanin geldigi yon, birim). Kilavuzdaki 'yon' ile ayni olmali.
YON = [(r'^body_side_L$', (1, 0, 0)), (r'^body_side_R$', (-1, 0, 0)), (r'^body_haunch_L$', (1, 0, 0)), (r'^body_haunch_R$', (-1, 0, 0)),
       (r'^body_nose_', (0, 0, 1)), (r'^body_tail_', (0, 0, 1)), (r'^body_bumper_F$', (0, -1, 0)), (r'^body_bumper_R$', (0, 1, 0)),
       (r'^body_bumper_FL$', (.8, -.6, 0)), (r'^body_bumper_FR$', (-.8, -.6, 0)), (r'^body_bumper_RL$', (.7071, .7071, 0)), (r'^body_bumper_RR$', (-.7071, .7071, 0)),
       (r'^body_service', (0, 1, 0)), (r'^body_', (0, 0, 1))]
# takma yolunun UZUN supuruldugu ciftler (panel, engel, cm): panelin arka dudagi / kolu, yol ustundeki bu parcaya takiliyordu
UZUN_YOL = [(r'^body_haunch_', r'^frame_kulak_haunch', 5.0), (r'^body_haunch_', r'^cob_rear', 4.0), (r'^body_side_', r'^body_nose_', 3.0),
            (r'^body_bumper_F$', r'^ir_gun', 4.0), (r'^body_bumper_R[LR]$', r'^(led_tail|carrier_rear|park_R|body_haunch_)', 7.0)]
AGIZ = re.compile(r'^led_')                          # difuzor kabuktaki kendi yariginda durur: dis yuze acilan agiz zaten orada, yalniz iceride kalan dudak kesilir
SIRA = [r'^body_bumper_F$', r'^body_bumper_F[LR]$', r'^body_nose_', r'^body_side_', r'^body_haunch_', r'^body_bumper_R$', r'^body_bumper_R[LR]$', r'^body_tail_C$', r'^body_tail_[LR]$',
        r'^body_deck$', r'^body_airbrake$', r'^body_hood_nose$', r'^body_hood$', r'^body_service', r'^body_charge_flap$']
ATLA = re.compile(r'^(kb_(?!yan_[LR]_kamera$)|fis_|spiral_|win_|yan_tipa_|cam_glass_|body_|fin_[LR]$|wheel_|battery|pil_|tampon_yumusak|LED|led_dot)')


def _sira(ad):
    return next(i for i, r in enumerate(SIRA) if re.search(r, ad))


def _parcalar(ob):
    """Nesnenin ayrik kati parcalari: [(verts Nx3, faces, malzeme)]"""
    me, M = ob.data, np.array(ob.matrix_basis if ob.parent is None else ob.matrix_world)
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get('co', co)
    co = co.reshape(n, 3) @ M[:3, :3].T + M[:3, 3]
    ata = list(range(n))

    def kok(i):
        while ata[i] != i:
            ata[i] = ata[ata[i]]
            i = ata[i]
        return i
    for p in me.polygons:
        v = p.vertices
        a = kok(v[0])
        for b in v[1:]:
            ata[kok(b)] = a
    gr = {}
    for p in me.polygons:
        gr.setdefault(kok(p.vertices[0]), []).append(p)
    out = []
    for ps in gr.values():
        ids = sorted({v for p in ps for v in p.vertices})
        ix = {v: i for i, v in enumerate(ids)}
        out.append((co[ids], [tuple(ix[v] for v in p.vertices) for p in ps], [p.material_index for p in ps]))
    return _kapat(out)


KIRINTI = .002                                      # cm3: bundan kucuk kopuk parca baskida tutunamaz
KOPUK = .6                                          # cm3: panele degmeyen (havada kalan) oge bu hacme kadar atilir, buyugu raporlanir; atilan vida / pim gobegi ise montaj testi yakalar


def _adalar(v, f, mi):
    ata = list(range(len(v)))

    def kok(i):
        while ata[i] != i:
            ata[i] = ata[ata[i]]
            i = ata[i]
        return i
    for p in f:
        a = kok(p[0])
        for b in p[1:]:
            ata[kok(b)] = a
    gr = {}
    for p, m in zip(f, mi):
        gr.setdefault(kok(p[0]), []).append((p, m))
    for ps in gr.values():
        ids = sorted({i for p, _m in ps for i in p})
        ix = {i: k for k, i in enumerate(ids)}
        yield np.asarray(v)[ids], [tuple(ix[i] for i in p) for p, _m in ps], [m for _p, m in ps]


def _temizle(ad, yeni, uyari):
    """Kesimden kalan kirintilar: hacimsiz / 2 mm3'ten kucuk adalar ve panele degmeyen kucuk parcalar atilir."""
    ada = [a for y in yeni for a in _adalar(*y)]
    ada = [(abs(_hacim(v, f)), v, f, m) for v, f, m in ada]
    n0 = len(ada)
    ada = sorted([a for a in ada if a[0] >= KIRINTI], key=lambda a: -a[0])
    if not ada:
        return yeni
    bv = [BVHTree.FromPolygons(_sisir(v, f, .01).tolist(), f) if _kapali(f) else BVHTree.FromPolygons(v.tolist(), f) for _h, v, f, _m in ada]
    grup = []                                                # birbirine degen adalar
    kalan = set(range(len(ada)))
    while kalan:
        k0 = min(kalan)
        grup.append(_degen(k0, ada, bv, kalan))
    out = []
    for gi, g in enumerate(grup):
        h = sum(ada[j][0] for j in g)
        if gi and h <= KOPUK:
            print('BOSALT %s: havada kalan oge atildi: %.2f cm3, (x, s, z) %s' % (ad, h, [round(float(c), 1) for c in ada[min(g)][1].mean(0) + (0, o.HL, 0)]))
            continue
        if gi:
            uyari.append('%s: panel iki ayri parca: ikincisi %.2f cm3, merkez (x, s, z) %s' % (ad, h, [round(float(c), 1) for c in ada[min(g)][1].mean(0) + (0, o.HL, 0)]))
        out += [_kapat([ada[j][1:]])[0] for j in sorted(g)]
    for v, f, _m in out:
        if not _kapali(f):
            uyari.append('%s: acik parca (%d yuz), merkez %s' % (ad, len(f), [round(float(c), 1) for c in v.mean(0) + (0, o.HL, 0)]))
    if len(out) < n0:
        print('BOSALT %s: %d kirinti atildi, %d parca kaldi' % (ad, n0 - len(out), len(out)))
    return out


def _degen(k0, ada, bv, kalan):
    bagli, sira = {k0}, [k0]
    kalan.discard(k0)
    while sira:
        i = sira.pop()
        for j in list(kalan):
            if np.all(ada[i][1].min(0) - .03 <= ada[j][1].max(0)) and np.all(ada[j][1].min(0) - .03 <= ada[i][1].max(0)) and bv[i].overlap(bv[j]):
                bagli.add(j)
                kalan.discard(j)
                sira.append(j)
    return bagli


def _kapat(pr):
    """Acik parcalar (kabukta birkac kopuk kenar, ayri yazilmis levha yuzleri): koseler kaynatilir, kalan kucuk delik doldurulur.
    Hacmi olmayan artik yuzler (tek ucgen) ve yine kapanmayanlar oldugu gibi kalir."""
    kapali = [p for p in pr if _kapali(p[1])]
    acik = [p for p in pr if not _kapali(p[1])]
    if not acik:
        return pr
    out = []
    ortak = [([], [], [])]
    for v, f, m in acik:
        if len(f) >= 100:                                    # kabuk: kendi basina onarilir
            out.append(_onar(v, f, m))
        else:                                                # levha yuzleri: birlikte kaynatilir
            V, F, MI = ortak[0]
            b = len(V)
            V += [tuple(q) for q in v]
            F += [tuple(b + i for i in p) for p in f]
            MI += list(m)
    if ortak[0][1]:
        V, F, MI = _onar(np.array(ortak[0][0]), ortak[0][1], ortak[0][2])
        out.append((V, F, MI))
    return kapali + out


def _onar(v, f, m):
    bm = bmesh.new()
    vs = [bm.verts.new(tuple(p)) for p in v]
    for p, k in zip(f, m):
        try:
            bm.faces.new([vs[i] for i in p]).material_index = k
        except ValueError:
            pass
    for d in (1e-5, 1e-4, 1e-3, 4e-3):
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=d)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-5)
        if all(len(e.link_faces) == 2 for e in bm.edges):
            break
        fz = {fc for e in bm.edges if len(e.link_faces) > 2 for fc in e.link_faces if any(len(k.link_faces) == 1 for k in fc.edges)}      # pah artigi: ust uste binen fazla yuz
        if d >= 1e-4 and 0 < len(fz) < 10:
            bmesh.ops.delete(bm, geom=list(fz), context='FACES')
        ac = [e for e in bm.edges if len(e.link_faces) == 1]
        if d >= 1e-4 and ac and len(ac) < 40:
            bmesh.ops.holes_fill(bm, edges=ac, sides=0)
            if all(len(e.link_faces) == 2 for e in bm.edges):
                break
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.verts.index_update()
    r = (np.array([tuple(q.co) for q in bm.verts]).reshape(-1, 3), [tuple(q.index for q in p.verts) for p in bm.faces], [p.material_index for p in bm.faces])
    bm.free()
    return r if len(r[1]) and _kapali(r[1]) else (v, f, m)


def _zarf(v):
    bm = bmesh.new()
    for p in v:
        bm.verts.new(tuple(p))
    r = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bmesh.ops.delete(bm, geom=list({g for g in r['geom_interior'] + r['geom_unused'] if isinstance(g, bmesh.types.BMVert) and g.is_valid}), context='VERTS')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.verts.index_update()
    out = np.array([tuple(q.co) for q in bm.verts]).reshape(-1, 3), [tuple(q.index for q in p.verts) for p in bm.faces]
    bm.free()
    return out


_DB = {}


def _disbukey(v, f):
    k = id(v)
    if k not in _DB:
        hv, hf = _zarf(v)
        h0, h1 = abs(_hacim(v, f)), abs(_hacim(hv, hf)) if len(hf) >= 4 else 0.0
        _DB[k] = h1 > 0 and h1 <= h0 * 1.06 + 1e-6
    return _DB[k]


def _hacim(v, f):
    h, w = 0.0, np.asarray(v, float).tolist()
    for p in f:
        ax, ay, az = w[p[0]]
        for i in range(1, len(p) - 1):
            bx, by, bz = w[p[i]]
            cx, cy, cz = w[p[i + 1]]
            h += (ax * (by * cz - bz * cy) + ay * (bz * cx - bx * cz) + az * (bx * cy - by * cx)) / 6
    return h


def _kapali(f):
    k = {}
    for p in f:
        for a, b in zip(p, p[1:] + p[:1]):
            k[(a, b)] = k.get((a, b), 0) + 1
    return all(k.get((b, a), 0) == n for (a, b), n in k.items())


_ALAN = {}


def _sisir(v, f, pay):
    """Kapali kati parcayi yuz duzlemlerine gore `pay` kadar buyut."""
    return v + _alan(v, f) * pay


def _alan(v, f):
    """Kose basina sisme yonu (pay = 1). Ayni ag defalarca sorulur: bir kez hesaplanir."""
    k = (v.tobytes(), hash(tuple(map(tuple, f))))
    if k not in _ALAN:
        _ALAN[k] = _alan_hesap(v, f)
    return _ALAN[k]


def _alan_hesap(v, f):
    ns = [[] for _ in v]
    w = v.tolist()
    for p in f:                                              # np.cross ucgen basina 15 kat yavas: ayni islemler ayni sirayla (sonuc bit bit ayni)
        ax, ay, az = w[p[0]]
        n0 = n1 = n2 = 0.0
        for i in range(1, len(p) - 1):
            bx, by, bz = w[p[i]]
            cx, cy, cz = w[p[i + 1]]
            bx, by, bz, cx, cy, cz = bx - ax, by - ay, bz - az, cx - ax, cy - ay, cz - az
            n0 += by * cz - bz * cy
            n1 += bz * cx - bx * cz
            n2 += bx * cy - by * cx
        n = np.array((n0, n1, n2))
        L = np.linalg.norm(n)
        if L < 1e-12:
            continue
        n /= L
        for i in p:
            if all(n @ m < .999 for m in ns[i]):
                ns[i].append(n)
    out = np.zeros((len(v), 3))
    for i, m in enumerate(ns):
        if m:
            d = np.linalg.lstsq(np.array(m), np.ones(len(m)), rcond=None)[0]
            out[i] = d * min(1.0, 2.0 / max(np.linalg.norm(d), 1e-9))
    return out


def _mesh_ob(ad, v, f, mats, mi):
    me = bpy.data.meshes.new(ad)
    me.from_pydata([tuple(p) for p in v], [], f)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', mi)
    ob = bpy.data.objects.new(ad, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _sil(ob):
    me = ob.data
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)


def _kes_guvenli(v, f, mi, mats, kes, uyari, ad):
    """kes: [(engel, d, verts, faces)]. Ayni engelin kaydirilmis kopyalari ust uste gelen (es duzlemli) yan yuzler tasir ve cozucu
    bunlarda (ve ic ice gecen kesicilerde) kesimi sessizce atlar: kesiciler kutulari ayrik demetlere bolunup sirayla gecilir. Gecersiz cikan gecis tek tek denenir, yine olmayan raporlanir."""
    V, F, MI = v, f, mi
    kalan = {}

    def gecer(r, h):                                         # hacim, kendi icine binen dudak ilk geciste birlesirken en cok %25 oynar
        if r is None:
            return False
        if not len(r[1]):
            return True
        return _kapali(r[1]) and -1e-6 < _hacim(r[0], r[1]) <= h * 1.25 and np.all(r[0].min(0) > v.min(0) - .01) and np.all(r[0].max(0) < v.max(0) + .01)
    demet = []
    for k in kes:
        a, b = k[2].min(0) - .01, k[2].max(0) + .01
        for gr, ks in demet:
            if all(np.any(a > d_) or np.any(b < c_) for c_, d_ in ks):
                gr.append(k)
                ks.append((a, b))
                break
        else:
            demet.append(([k], [(a, b)]))
    for gr, _ks in demet:
        if not len(F):
            break
        r = _kes(V, F, MI, mats, [k[2:] for k in gr], 'MANIFOLD')
        if gecer(r, abs(_hacim(V, F))):
            V, F, MI = r
            continue
        for e, _d, q, g in gr:
            for ek, coz in ((0, 'MANIFOLD'), (.0023, 'MANIFOLD'), (.0051, 'MANIFOLD'), (0, 'EXACT')):      # es duzlem kalirsa kesiciyi 23-51 mikron buyutup yeniden dene
                if not len(F):
                    break
                r = _kes(V, F, MI, mats, [(_sisir(q, g, ek) if ek else q, g)], coz)
                if gecer(r, abs(_hacim(V, F))):
                    V, F, MI = r
                    break
            else:
                kalan[e] = kalan.get(e, 0) + 1
    if kalan:
        uyari.append('%s: kesim gecersiz: %s' % (ad, kalan))
    return V, F, MI


def _kes(v, f, mi, mats, kesiciler, coz='EXACT'):
    a = _mesh_ob('_a', v, f, mats, mi)
    ic = next((i for i, m in enumerate(mats) if m is not None and 'body_in' in m.name), 0)
    kv, kf = [], []
    for q, g in kesiciler:
        b = len(kv)
        kv += [tuple(p) for p in q]
        kf += [tuple(b + i for i in p) for p in g]
    b = _mesh_ob('_b', kv, kf, mats, [ic] * len(kf))
    m = a.modifiers.new('k', 'BOOLEAN')
    m.operation, m.object, m.solver = 'DIFFERENCE', b, coz
    if coz == 'EXACT':
        m.use_self = True
    bpy.context.view_layer.update()
    ev = a.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    V = np.array([tuple(p.co) for p in me.vertices]).reshape(-1, 3)
    F = [tuple(p.vertices) for p in me.polygons]
    MI = [p.material_index for p in me.polygons]
    ev.to_mesh_clear()
    _sil(a)
    _sil(b)
    return V, F, MI


_kes_guvenli = onbellek.hatirla(_kes_guvenli, (_kes_guvenli, _kes, _sisir, _alan, _alan_hesap, _hacim, _kapali, _mesh_ob))


def calistir():
    onbellek.dagit('bosalt')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    raw = o.bvh_of(o.build_surface())
    nes, gov = {}, {}
    for name in o.ORDER:
        path = os.path.join(o.OUT_DIR, name + '.blend')
        if not os.path.exists(path):
            continue
        with bpy.data.libraries.load(path) as (src, dst):
            adlar = list(src.objects)
            dst.objects = list(src.objects)
        for ob, ad in zip(dst.objects, adlar):
            if ob is None or ob.type != 'MESH' or not ob.data.polygons:
                continue
            if name == 'govde' and ad.startswith('body_'):
                gov[ad] = ob
            elif not ATLA.search(ad):
                nes[ad] = ob
    bpy.context.view_layer.update()
    engel, acik = {}, []
    for ad, ob in nes.items():
        for v, f, _m in _parcalar(ob):
            if len(f) >= 4 and not _kapali(f) and DELER.search(ad):      # arka agzi acik yaka: disbukey zarfi kesici olur (2026-12-27'den beri finbase kapali kati, kendisi keser)
                v, f = _zarf(v)
            if len(f) < 4 or not _kapali(f):
                acik.append(ad)
                continue
            if _hacim(v, f) < 0:
                f = [p[::-1] for p in f]
            engel.setdefault(ad, []).append((v, f, v.min(0), v.max(0)))
    for t in tt.panel_noktalari(raw):                        # tornavida koridorlari: once takilan panelin (gorunmeyen) arka dudagina D7 delik
        if t['ek'].get('koridor'):
            c = np.array(t['p']) + (0, 0, .4)
            a = [2 * np.pi * k / 14 for k in range(14)]
            v = np.array([c + (.35 * np.cos(q), .35 * np.sin(q), z) for z in (0, 5.0) for q in a])
            f = [tuple(range(13, -1, -1)), tuple(range(14, 28))] + [(k, (k + 1) % 14, 14 + (k + 1) % 14, 14 + k) for k in range(14)]
            engel['alet_%s_%s' % (t['ek']['koridor'], t['id'])] = [(v, f, v.min(0), v.max(0))]
    # acil durdurma dugmesinin agzi: yalniz guverte kapaginda. Ortak dis yuzeyde (o.service_holes) delinirse uzaktaki panellerin de siniri oynar
    c, r = (ESTOP['x'], ESTOP['s'] - o.HL, 0.0), ESTOP['bas_r'] + ESTOP['pay'] - PAY_DAR
    a = [2 * np.pi * k / 36 for k in range(36)]
    v = np.array([np.array(c) + (r * np.cos(q), r * np.sin(q), z) for z in (12.0, 15.0) for q in a])
    f = [tuple(range(35, -1, -1)), tuple(range(36, 72))] + [(k, (k + 1) % 36, 36 + (k + 1) % 36, 36 + k) for k in range(36)]
    engel['alet_body_deck_estop'] = [(v, f, v.min(0), v.max(0))]
    if acik:
        print('BOSALT: acik (kati olmayan) parcasi olan nesneler, kesici degil:', sorted(set(acik)))
    sonuc, rapor, uyari = {}, [], []
    bagli = {}                                               # panel -> ona tutucuyla bagli parcalar (temas yuzu: dar pay, uzun supurme yok)
    for m_ in o.anchors_load().values():
        for t_ in ((m_.get('baglanti') or {}).get('tutucular') or []) if isinstance(m_, dict) else []:
            for a_, b_ in ((t_.get('parca'), t_.get('karsi')), (t_.get('karsi'), t_.get('parca'))):
                if a_ and b_:
                    bagli.setdefault(a_, set()).add(b_)
                    if t_.get('vida'):                   # panele giren vidanin deligi vida capinda
                        bagli[a_].add(t_['vida'])
    t0 = time.time()
    sira = [ad for ad in sorted(gov, key=_sira) if not YALNIZ or re.search(YALNIZ, ad)]
    parcalar = {ad: _parcalar(gov[ad]) for ad in sira}
    kabuklar = {ad: [(v, f, v.min(0), v.max(0)) for v, f, _mi in parcalar[ad] if _kapali(f) and _hacim(v, f) > 0] for ad in sira}      # kesilmemis hali: cozucu icin yalin
    for ad in sira[::-1] if onbellek.PAY else sira:          # yardimci surec sondan baslar, ana surecle ortada bulusur
        ob, kabuk = gov[ad], {a_: kabuklar[a_] for a_ in sira[:sira.index(ad)]}      # yalniz once takilan paneller keser
        yon = np.array(next(y for r, y in YON if re.search(r, ad)), float)
        mats = list(ob.data.materials)
        pr = parcalar[ad]
        lo, hi = np.min([v.min(0) for v, _f, _m in pr], 0) - .5, np.max([v.max(0) for v, _f, _m in pr], 0) + .5
        aday = [(e, v, f) for e, ps in list(engel.items()) + list(kabuk.items()) for v, f, a0, a1 in ps if np.all(a1 >= lo) and np.all(a0 <= hi) and (not e.startswith('alet_') or ad[:-2] in e)]
        yeni, sayac = [], {}
        for v, f, mi in pr[::-1] if onbellek.PAY else pr:
            if _kapali(f) and _hacim(v, f) < 0:                             # ters yonlu kati: cozucu farki degil kesisimi verir
                f = [p[::-1] for p in f]
            a0, a1 = v.min(0), v.max(0)
            kes, bv = [], None
            for e, q, g in aday if _kapali(f) else []:
                kendi = e.startswith('vida_%s_' % ad[5:])                      # panelin kendi vidasi panel oturduktan sonra takilir: takma yonunde yarik acilmaz
                if kendi or e.startswith('kb_yan_'):                          # serit kablo da panelden sonra, yuvanin penceresinden girer
                    kesici = [(0.0, q, g)]
                elif e.startswith('body_'):
                    kesici = [(d, q - yon * d, g) for d in GIRIS[:2]]
                elif YAN_KAM.search(e):
                    kesici = [(0.0, q, g)]
                    for d0, d1 in ((0.0, .4), (.4, 1.0), (1.0, 2.0), (2.0, 4.0)) if _disbukey(q, g) else ():
                        hv, hf = _zarf(np.concatenate([q + yon * d0, q + yon * d1]))
                        if len(hf) >= 4 and _kapali(hf):
                            kesici.append((d0, hv, [p_[::-1] for p_ in hf] if _hacim(hv, hf) < 0 else hf))
                elif e.startswith('fin_rod_'):        # servolu yuzgecin itme teli: parkta 4 mm asagi, 0,7 mm one iner (egik parcasi agizda yana kayar)
                    kesici = [(0.0, q + np.array((0, y_, -.1 * k_)), g) for k_ in range(5) for y_ in ((0.0, -.07) if k_ else (0.0,))]
                elif DELER.search(e):                 # yuzgec takimi panelden sonra ustten iner: gecis agzi
                    kesici = [(d, q + np.array((0, 0, d)), g) for d in GIRIS]
                elif KAPAK.search(ad) or DAYANAK.search(e) or e in bagli.get(ad, ()) or not _disbukey(q, g):
                    kesici = [(d, q - yon * d, g) for d in GIRIS]              # panel yon*d kadar disaridayken engel panele gore -yon*d'de
                else:
                    kesici = []
                    for d0, d1 in YOL:                                          # yolun tamami: dilim dilim supurulmus hacim
                        lo_, hi_ = np.minimum(q.min(0) - yon * d0, q.min(0) - yon * d1), np.maximum(q.max(0) - yon * d0, q.max(0) - yon * d1)
                        if np.any(hi_ < a0 - .01) or np.any(lo_ > a1 + .01):
                            continue
                        hv, hf = _zarf(np.concatenate([q - yon * d0, q - yon * d1]))
                        if len(hf) < 4 or not _kapali(hf):
                            continue
                        if _hacim(hv, hf) < 0:
                            hf = [p_[::-1] for p_ in hf]
                        kesici.append((d0, hv, hf))
                uzun = 0.0 if kendi else max([L_ for p_, e_, L_ in UZUN_YOL if re.search(p_, ad) and re.search(e_, e)] or [0.0])
                d0 = max([k_[0] for k_ in kesici]) if e.startswith('body_') else .4
                while d0 < uzun - 1e-6:
                    if _disbukey(q, g):
                        hv, hf = _zarf(np.concatenate([q - yon * d0, q - yon * min(d0 + .8, uzun)]))
                        if len(hf) >= 4 and _kapali(hf):
                            kesici.append((d0, hv, [p_[::-1] for p_ in hf] if _hacim(hv, hf) < 0 else hf))
                        d0 += .8
                    else:
                        d0 += .15
                        kesici.append((d0, q - yon * d0, g))
                g0 = g
                for d, qq, g in kesici:
                    if np.any(qq.max(0) < a0 - .01) or np.any(qq.min(0) > a1 + .01):
                        continue
                    bv = bv or BVHTree.FromPolygons(v.tolist(), f)
                    yk = [i for i, p in enumerate(g) if np.all(qq[list(p)].max(0) > a0) and np.all(qq[list(p)].min(0) < a1)]
                    if not yk:
                        continue
                    ov = [(i, yk[j]) for i, j in bv.overlap(BVHTree.FromPolygons(qq.tolist(), [g[i] for i in yk]))]
                    if not ov:
                        continue
                    # dis yuze kalan et: kesisen bolgedeki engel noktalari ham yuzeyin DIS_ET altinda olmali
                    ince = 9.0
                    for j in {j for _i, j in ov}:
                        P = qq[list(g[j])]
                        for p in np.concatenate([P, [P.mean(0)]]):
                            if np.all(p > a0 - .02) and np.all(p < a1 + .02):
                                h = raw.find_nearest(Vector(p), 2.0)
                                if h[0] is not None:
                                    ince = min(ince, (h[0] - Vector(p)).dot(h[1]))
                    if ince < DIS_ET and not e.startswith('body_') and not DELER.search(e) and not AGIZ.search(e) and not (e.startswith('kb_yan_') and ad.startswith('body_side_')):      # seridin panelden cikan ucu yuvanin penceresinin icinde
                        uyari.append('%s <- %s (d %.2f): dis yuze %.1f mm kaliyor, kesilmedi' % (ad, e, d, ince * 10))
                        continue
                    pay_ = PAY_DAR if (kendi or AGIZ.search(e) or e.startswith('body_') or KAPAK.search(ad) or DAYANAK.search(e) or e in bagli.get(ad, ())) else PAY
                    kes.append((e, d, qq + _alan(q if g is g0 else qq, g) * pay_, g))      # otelenmis kopyanin sisme yonu asil parcaninkidir
                    sayac[e] = sayac.get(e, 0) + 1
            if not kes:
                yeni.append((v, f, mi))
                continue
            r = _kes_guvenli(v, f, mi, mats, kes, uyari, ad)
            if onbellek.PAY:
                continue
            V, F, MI = r
            if len(F):
                yeni.append((V, F, MI))
        if onbellek.PAY:                                     # yardimci surec: yalniz kesimleri hesaplar
            continue
        if sayac:
            rapor.append((ad, sayac))
        print('BOSALT %s: %d parca, %.1f s' % (ad, len(pr), time.time() - t0), flush=True)
        sonuc[ad] = _temizle(ad, yeni, uyari)
    if onbellek.PAY:
        return
    onbellek.ozet('bosalt')
    gp = os.path.join(o.OUT_DIR, 'govde.blend')
    bpy.ops.wm.open_mainfile(filepath=gp)
    for ad, yeni in sonuc.items():
        ob = bpy.data.objects[ad]
        Mi = np.array((ob.matrix_basis if ob.parent is None else ob.matrix_world).inverted())
        vv, ff, mm = [], [], []
        for v, f, mi in yeni:
            b = len(vv)
            vv += [tuple(p) for p in v @ Mi[:3, :3].T + Mi[:3, 3]]
            ff += [tuple(b + i for i in p) for p in f]
            mm += list(mi)
        me = bpy.data.meshes.new(ad)
        me.from_pydata(vv, [], ff)
        for m in ob.data.materials:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', mm)
        eski = ob.data
        ob.data = me
        bpy.data.meshes.remove(eski)
        me.name = ad
        me.validate()
    bpy.ops.wm.save_as_mainfile(filepath=gp + '.yaz', compress=True)
    os.replace(gp + '.yaz', gp)
    for ad, s in rapor:
        print('BOSALT %-16s %s' % (ad, ', '.join('%s x%d' % k for k in sorted(s.items(), key=lambda k: (not k[0].startswith('alet_'), -k[1]))[:14])))
    oz = {}
    for u in uyari:
        k = u.split(' (d ')[0]
        oz.setdefault(k, u)
    for u in oz.values():
        print('BOSALT UYARI', u)
