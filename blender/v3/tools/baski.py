"""Basılacak her parçayı ayrı, kapalı (manifold) ve mm ölçekli STL olarak baski/ altına döker; tablo verisini baski/parcalar.json'a yazar.

    /Applications/Blender.app/Contents/MacOS/Blender -b blender/v3/out/montaj.blend --python blender/v3/tools/baski.py [-- <ad kalıbı>]
    Hepsi, çekirdeklere bölünmüş: bash blender/v3/tools/baski_hepsi.sh

1  Bir baskı = bir nesne + onunla tek baskı olanlar (tutucu 'butunlesik': kablo eyeri, düğüm kulağı, menteşe yanağı).
2  Plastik katılar birleştirilir (boolean UNION); metal, kart, LED, cam, conta alınmaz.
3  Delikler: vida gövdesi ve başı (vida_* örgüsü + 0,2 mm), ısı somunu yuvası (tutucu kaydı), konum pimi, mıknatıs, menteşe mili.
4  Ayrık adalar ayrı dosya olur (…_1, …_2). Yön: destek isteyen alanı en küçük olan; taşıyıcı parçada YON ile elle verilir.
5  Tablaya (220 × 220 × 250 mm) sığmayan parça düzlemle bölünür.
Gram ve süre kaba tahmindir (T). Çıktı: baski/<takım>/<ad>.stl (ikili), baski/parcalar.json
"""
import json
import math
import os
import re
import struct
import sys
import time
import zlib

import bpy
import numpy as np
import openvdb
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'src'))
import bosalt as b_   # noqa: E402
sys.path.insert(0, HERE)
import kopuk_ada   # noqa: E402
from kopuk_ada import ACIK, ADA, KIRINTI, METAL, TAKIM, kati   # noqa: E402
from somun_et import SOMUN, yuvalar   # noqa: E402   yuvanın yeri ve ölçüsü tek kaynaktan: denetlenen yer basılan yerdir

KOK = os.path.join(HERE, '..', '..', '..')
CIKTI = os.environ.get('BAT_BASKI') or os.path.join(KOK, 'baski')
SUZ = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv and len(sys.argv) > sys.argv.index('--') + 1 else ''
HL = 28.8 - bpy.data.objects['chassis_plate'].matrix_world.translation.y
PAY = [int(x) for x in os.environ.get('BAT_BASKI_PAY', '0/1').split('/')]      # i/n: parcalarin n'de biri (tools/baski_hepsi.sh)
AYAR = {'4-govde': (3, .15), '5-alt-taban': (3, .15), '6-esnek': (3, .20), '7-isik': (2, 1.0)}      # takım → (cidar sayısı, iç dolgu); ötekiler taşıyıcı: 5 cidar, % 50
TABLA = (220.0, 220.0, 250.0)
YOGUN = {'PETG': 1.27, 'ASA': 1.07, 'PC': 1.20, 'TPU': 1.21, 'PETG şeffaf': 1.27}

# taşıyıcı parçalarda yön elle: katman çizgisi eğilmeye dik gelmesin. Değer: modeldeki hangi yön tablaya yukarı bakar.
YON = [(r'^on_bolme$', (0, 0, -1)), (r'^on_bolme_yan_', (0, 0, 1)), (r'^body_post_', (1, 0, 0)), (r'^sokum_itici_', (1, 0, 0)), (r'^sokum_', (0, 0, 1)), (r'^frame_nodes(_T0|_T2|_T3)?$', (0, 0, 1)), (r'^guc_braket$', (0, 0, 1)), (r'^burun_dayama$', (0, 0, 1)), (r'^body_bumper_F$', (0, -1, 0)), (r'^deck_plate$', (0, 0, 1)), (r'^battery_tray$', (0, 0, 1)), (r'^kapak_f0$', (0, 0, -1))]
NEDEN = {r'^on_bolme$': 'raf tablada, sac dik: desteksiz', r'^sokum_itici_': 'yatık: katman basıya dik gelmez', r'^body_post_': 'yatık: katman eğilmeye dik gelmez', r'^frame_nodes(_T0|_T2|_T3)?$': 'kiriş yatık', r'^guc_braket$': 'geniş taban plakası tablada', r'^body_bumper_F$': 'yatık: ön yüz yukarı'}
TABAN_AZ = 300.0                                               # mm²: tablaya bundan az değen yön seçilmez (daha iyisi varsa); hiçbir yönde yoksa kenarlıkla (brim) basılır



BOL = {'deck_plate': ((0, 1, 0), 37.27)}                       # bolme duzlemi (normal, yer cm)
# pil agzinda (x0, x1, s0, s1) on yarinin levhasi yok: orada ne varsa (kablo eyeri) butunuyle arka yariya kalir
DERZ_CEP = {'deck_plate': (-4.4, 8.0, 34.0, 37.5)}
# derzlerin altina epoksilenen 3 mm levhalar (kat levhasinin altinda 20 mm bos): ad, takim, (x0, x1, s0, s1, kalinlik)
EK = [('olcu_cubugu', '0-deneme', (0.0, 15.0, 0.0, 1.0, .4)),      # 150 x 10 x 4 mm: baski cekmesi kumpasla bununla olculur
      ('deck_ek_sol', '1-ilk-surus', (-10.0, -4.9, 35.4, 39.2, .3)), ('deck_ek_sag', '1-ilk-surus', (8.3, 10.0, 35.4, 39.2, .3))]

if os.environ.get('BAT_FPV'):                                  # FPV kaput modülü (tools/fpv_kit.sh): yalnız kitin üç baskısı
    TAKIM = [('fpv', r'^(body_hood_nose|fpv_yatak|fpv_ray)$', 'PETG')]
    YON = [(r'^fpv_yatak$', (0, 0, 1)), (r'^fpv_ray$', (0, 0, 1))] + YON
if 'ek_modul' in os.environ.get('BAT_OPSIYON', '').split(','):      # MODUL taban kartının kablo klipsleri (tools/ek_modul_kit.sh): yalnız kitin dört baskısı
    TAKIM = [('modul', r'^klips_ek_\d$', 'PETG')]


def bool_(A, B, op, coz='MANIFOLD'):
    """A, B: (verts, faces). Boş dönerse None."""
    a = b_._mesh_ob('_a', A[0], A[1], [], [0] * len(A[1]))
    b = b_._mesh_ob('_b', B[0], B[1], [], [0] * len(B[1]))
    m = a.modifiers.new('k', 'BOOLEAN')
    m.operation, m.object, m.solver = op, b, coz
    ev = a.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    V = np.array([tuple(p.co) for p in me.vertices]).reshape(-1, 3)
    F = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    b_._sil(a)
    b_._sil(b)
    return V, F


def birles(ks, ad):
    """Katıları birleştirir. Dokunan (ortak yüzlü) katılar 5 mikron şişirilerek kaynar."""
    ks = sorted(ks, key=lambda k: -b_._hacim(*k))
    V, F = ks[0]
    for i, (v, f) in enumerate(ks[1:]):
        h0, h = b_._hacim(V, F), b_._hacim(v, f)
        for ek, coz in ((.0005, 'MANIFOLD'), (.0011, 'MANIFOLD'), (.0023, 'MANIFOLD')):
            r = bool_((V, F), (b_._sisir(v, f, ek) if ek else v, f), 'UNION', coz)
            if len(r[1]) and b_._kapali(r[1]) and max(h0, h) * .999 - 1e-4 <= b_._hacim(*r) <= (h0 + h) * 1.05 + 1e-3:
                V, F = r
                break
        else:
            UYARI.append('%s: %d. katı (%.2f cm³) birleştirilemedi' % (ad, i + 2, h))
    return V, F


def birles_voksel(ks, h=.02):
    """Ikinci yol: katilarin birlesimi 0,2 mm vokselle (OpenVDB) yeniden orulur. Her zaman kapali cikar; keskin kenar en cok 0,1-0,2 mm yuvarlanir."""
    Vs, Fs, n = [], [], 0
    for v, f in ks:
        Vs.append(v)
        Fs.append(np.array(list(_tri(v, f))) + n)
        n += len(v)
    g = openvdb.FloatGrid.createLevelSetFromPolygons(np.vstack(Vs).astype('f4'), triangles=np.vstack(Fs).astype('u4'), transform=openvdb.createLinearTransform(h), halfWidth=3)
    p, t3, q4 = g.convertToPolygons(0.0, .03)
    F = [tuple(int(i) for i in f[::-1]) for f in t3] + [tuple(int(i) for i in f[::-1]) for f in q4]
    a = b_._mesh_ob('_a', p.astype(float), F, [], [0] * len(F))
    m = a.modifiers.new('k', 'DECIMATE')                      # duz yerlerde ucgen azalt; bicim 0,02 mm mertebesinde kalir
    m.ratio = min(1, max(.12, 20000 / max(1, len(F))))
    ev = a.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    V, F2 = np.array([tuple(c.co) for c in me.vertices]).reshape(-1, 3), [tuple(c.vertices) for c in me.polygons]
    ev.to_mesh_clear()
    b_._sil(a)
    return (V, F2) if kenar_acik(V, F2) == 0 else (p.astype(float), F)


UYARI = []


def sil(p, e, r, L, seg=24):
    e = Vector(e).normalized()
    u = e.orthogonal().normalized()
    w = e.cross(u)
    p = Vector(p)
    v = np.array([tuple(p + e * z + (u * math.cos(2 * math.pi * k / seg) + w * math.sin(2 * math.pi * k / seg)) * r) for z in (0, L) for k in range(seg)])
    f = [tuple(range(seg - 1, -1, -1)), tuple(range(seg, 2 * seg))] + [(k, (k + 1) % seg, seg + (k + 1) % seg, seg + k) for k in range(seg)]
    return v, f


def kutu(x0, x1, s0, s1, t):
    v = np.array([(x, s - HL, 7.1 - t + z) for z in (0, t) for x, s in ((x0, s0), (x1, s0), (x1, s1), (x0, s1))])
    return v, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def B(p):
    return Vector((p[0], p[1] - HL, p[2]))


def et_kalan(bv, k):
    """Kesicinin (dışbükey) içinde kalan etin oranı: içindeki 160 noktadan kaçı parçanın içinde."""
    rs = np.random.RandomState(7)
    v = np.asarray(k[0], float)
    c = v.mean(0)
    w = rs.dirichlet(np.full(4, .5), 160)
    q = c + .9 * (np.einsum('ij,ijk->ik', w, v[rs.randint(0, len(v), (160, 4))]) - c)
    return sum(kopuk_ada._icinde(bv, u) for u in q) / len(q)


def deliksil(V, F, kes, ad):
    """Kesicileri tek tek çıkarır. Bir delik ancak kesicinin içi gerçekten boşaldıysa açılmış sayılır; başka kesiciyle zaten boşalmışsa yeniden kesilmez."""
    n = 0
    for k in kes:
        if np.any(k[0].min(0) > V.max(0)) or np.any(k[0].max(0) < V.min(0)):
            continue
        kb = BVHTree.FromPolygons(k[0].tolist(), k[1])
        bv = BVHTree.FromPolygons(V.tolist(), F)
        if not bv.overlap(kb) and not kopuk_ada._icinde(bv, k[0].mean(0)):
            continue
        if et_kalan(bv, k) == 0:
            n += 1
            continue
        for ek, coz in ((0, 'MANIFOLD'), (.0007, 'MANIFOLD'), (.0017, 'MANIFOLD'), (.004, 'MANIFOLD'), (.0007, 'EXACT'), (.0017, 'EXACT')):
            r = bool_((V, F), (b_._sisir(k[0], k[1], ek) if ek else k[0], k[1]), 'DIFFERENCE', coz)
            if not len(r[1]) or not b_._kapali(r[1]) or not .5 * b_._hacim(V, F) < b_._hacim(*r) < b_._hacim(V, F) * 1.002:
                continue
            if et_kalan(BVHTree.FromPolygons(r[0].tolist(), r[1]), k) < .02:
                V, F = r
                n += 1
                break
        else:
            UYARI.append('%s: bir delik açılamadı @ %s, içinde %%%d et kaldı' % (ad, np.round(k[0].mean(0) + (0, HL, 0), 1), round(100 * et_kalan(bv, k))))
    for v, f, _m in b_._adalar(V, F, [0] * len(F)):        # ters yonlu ada = dis yuze acilmayan bosluk: kesici etin icinde kalmis, vida / pim giremez
        if b_._hacim(v, f) > -.001:
            continue
        c = v.mean(0)
        if any(np.all(c > k[0].min(0) - .02) and np.all(c < k[0].max(0) + .02) for k in kes):
            UYARI.append('%s: delik etin içinde kaldı @ %s' % (ad, np.round(c + (0, HL, 0), 1)))
    return V, F, n


def ucgen(V, F):
    return np.array([(p[0], p[i], p[i + 1]) for p in _tri(V, F) for i in range(1, len(p) - 1)])


def _tri(V, F):
    from mathutils.geometry import tessellate_polygon
    for p in F:
        if len(p) <= 3:
            yield p
        else:
            t = tessellate_polygon([[Vector(V[i]) for i in p]])
            if len(t) != len(p) - 2:
                yield from ((p[0], p[i], p[i + 1]) for i in range(1, len(p) - 1))
                continue
            n = np.zeros(3)
            for i in range(1, len(p) - 1):
                n += np.cross(V[p[i]] - V[p[0]], V[p[i + 1]] - V[p[0]])
            top = sum(np.cross(V[p[b]] - V[p[a]], V[p[c]] - V[p[a]]) for a, b, c in t) @ n      # yon butun cokgen icin tek: tek tek cevirmek ince ucgenlerde kenar actiriyordu
            for a, b, c in t:
                yield (p[a], p[b], p[c]) if top >= 0 else (p[c], p[b], p[a])


def don(yuk):
    """yuk yönünü +z'ye getiren dönüş (3x3)"""
    return np.array(Vector(yuk).rotation_difference(Vector((0, 0, 1))).to_matrix())


def olcum(V, T):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    n = np.cross(b - a, c - a)
    A = np.linalg.norm(n, axis=1)
    return n / np.maximum(A, 1e-12)[:, None], A / 2, (a + b + c) / 3


def destek_alani(V, T, R):
    n, A, c = olcum(V, T)
    n, c = n @ R.T, c @ R.T
    z = (V @ R.T)[:, 2]
    yer = c[:, 2] < z.min() + .03
    return float(A[(n[:, 2] < -.72) & ~yer].sum() * 100), float(A[(n[:, 2] < -.9) & yer].sum() * 100)      # mm²


def yon_sec(ad, V, T):
    for rx, y in YON:
        if re.search(rx, ad):
            return y
    en, olc_ = None, {y: destek_alani(V, T, don(y)) for y in ((0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0))}
    yeter = min(TABAN_AZ, .5 * max(t for _d, t in olc_.values()))
    for y, (d, t) in olc_.items():
        R = don(y)
        q = V @ R.T
        h = float(np.ptp(q[:, 2])) * 10
        en_dar = min(np.ptp(q[:, 0]), np.ptp(q[:, 1])) * 10
        puan = d - .5 * t + h * 4 + (400 if h > 4 * max(en_dar, 8) else 0) + (3000 if t < yeter else 0)
        if en is None or puan < en[0]:
            en = (puan, y)
    return en[1]


def ince(V, T):
    """En ince duvar (mm): yüz merkezlerinden içeri ışın; alanın en ince %1'i atılarak (pah ucu, delik kenarı)."""
    n, A, c = olcum(V, T)
    bv = BVHTree.FromPolygons(V.tolist(), T.tolist())
    k = np.nonzero(A > .002)[0]
    if len(k) > 5000:
        k = np.random.default_rng(1).choice(k, 5000, replace=False)
    out = []
    for i in k:
        h = bv.ray_cast(Vector(c[i] - n[i] * 1e-4), Vector(-n[i]), 5)
        if h[0] is not None and h[1].dot(Vector(n[i])) < -.8:
            out.append((h[3] * 10, A[i]))
    if not out:
        return 0.0
    out.sort()
    w = np.cumsum([q[1] for q in out])
    return out[int(np.searchsorted(w, w[-1] * .01))][0]


def adalar(V, F):
    return [(v, f) for v, f, _m in b_._adalar(V, F, [0] * len(F)) if abs(b_._hacim(v, f)) > .004]


KOPUK = []


def ada_denetle(n, ada, atilan):
    """ada: basilacak adalar, atilan: basilmayacak kucuk adalar. Beklenmeyen kopukluk KOPUK'a yazilir."""
    bek = next((k for r, k, _n in ADA if re.search(r, n)), 1)
    if len(ada) != bek:
        KOPUK.append('%s: %d ada, beklenen %d' % (n, len(ada), bek))
    for q in atilan:
        if b_._hacim(*q) * 1000 > KIRINTI.get(n, 15):
            KOPUK.append('%s: havada kalan %s' % (n, ada_yeri(q, ada[0])))


def ada_yeri(q, ana=None):
    """Adanin aractaki kutusu (x, s, z cm) ve ana parcaya uzakligi (mm)."""
    v = q[0]
    lo, hi = v.min(0), v.max(0)
    s = 'x %.2f…%.2f s %.2f…%.2f z %.2f…%.2f  %4.0f mm³' % (lo[0], hi[0], lo[1] + HL, hi[1] + HL, lo[2], hi[2], b_._hacim(*q) * 1000)
    return s if ana is None else s + '  ana parçaya %.2f mm' % yakin(q, ana)


def yakin(q, ana):
    """Adanin ana parcaya uzakligi (mm)"""
    a = BVHTree.FromPolygons([Vector(p) for p in ana[0]], [list(p) for p in ana[1]])
    return min(a.find_nearest(Vector(p))[3] for p in q[0]) * 10


def bol(V, F, R, ad):
    """Tablaya sığmayanı en uzun ekseninde ortadan böler (derz: iki Ø3,3 pim deliği baski.md'de)."""
    q = V @ R.T
    olc = np.ptp(q, axis=0) * 10
    lim = np.array(TABLA) - (0, 0, 0)
    if olc[2] <= lim[2] and (max(olc[0], olc[1]) <= 220 or _capraz(q)):
        return [(V, F)]
    if ad in BOL:                                              # derzin yeri elle: modelde duz ve az yuklu kesit
        e, m = np.array(BOL[ad][0], float), BOL[ad][1] - (HL if BOL[ad][0][1] else 0)
    else:
        ek = int(np.argmax(olc - lim))
        e = R[ek]
        m = (q[:, ek].min() + q[:, ek].max()) / 2
    out = []
    o_ = Vector(e) * m
    u = Vector(e).orthogonal().normalized()
    w = Vector(e).cross(u)
    for sg in (1, -1):
        d = Vector(e) * sg
        kose = [o_ + u * a * 80 + w * b * 80 + d * z for z in (0, 80) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        kf = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        kv = np.array([tuple(p) for p in kose])
        if b_._hacim(kv, kf) < 0:
            kf = [p[::-1] for p in kf]
        kes = (kv, kf)
        if ad in DERZ_CEP:
            x0, x1, s0, s1 = DERZ_CEP[ad]
            cv = np.array([(x, s - HL, z) for z in (0, 30) for x, s in ((x0, s0), (x1, s0), (x1, s1), (x0, s1))])
            kes = bool_(kes, (cv, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]), 'UNION' if sg > 0 else 'DIFFERENCE')
        r = bool_((V, F), kes, 'DIFFERENCE')
        for v_, f_ in adalar(*r):
            if abs(b_._hacim(v_, f_)) < .06 and abs(b_._hacim(V, F)) > 1:            # derzde kalan 60 mm3'ten kucuk kirinti basilmaz
                UYARI.append('%s: derzde %.0f mm³ kırıntı atıldı' % (ad.rstrip('+'), abs(b_._hacim(v_, f_)) * 1000))
                if abs(b_._hacim(v_, f_)) > .015:
                    KOPUK.append('%s: derzin kestigi parca %s' % (ad.rstrip('+'), ada_yeri((v_, f_))))
            else:
                out += bol(v_, f_, R, ad + '+') if len(ad) - len(ad.rstrip('+')) < 3 else [(v_, f_)]
    if not ad.endswith('+'):
        UYARI.append('%s: tablaya sığmadı (%s mm), %d parçaya bölündü' % (ad, ' × '.join('%.0f' % x for x in olc), len(out)))
    return out


def _capraz(q):
    for a in range(0, 90, 5):
        r = math.radians(a)
        x, y = q[:, 0] * math.cos(r) - q[:, 1] * math.sin(r), q[:, 0] * math.sin(r) + q[:, 1] * math.cos(r)
        if np.ptp(x) * 10 <= 218 and np.ptp(y) * 10 <= 218:
            return a or True
    return False


def yaz(yol, V, T, R):
    q = V @ R.T
    c = _capraz(q) if max(np.ptp(q[:, 0]), np.ptp(q[:, 1])) * 10 > 218 else 0
    if c and c is not True:
        r = math.radians(c)
        q = q @ np.array(((math.cos(r), math.sin(r), 0), (-math.sin(r), math.cos(r), 0), (0, 0, 1)))
    q = (q - (*((q.min(0) + q.max(0)) / 2)[:2], q[:, 2].min())) * 10
    a, b, c_ = q[T[:, 0]], q[T[:, 1]], q[T[:, 2]]
    n = np.cross(b - a, c_ - a)
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    kay = np.zeros(len(T), dtype=[('d', '<f4', 12), ('o', '<u2')])
    kay['d'] = np.hstack([n, a, b, c_])
    with open(yol, 'wb') as f:
        f.write(b'Zifyr mm'.ljust(80) + struct.pack('<I', len(T)) + kay.tobytes())
    return np.ptp(q, axis=0)


def kenar_acik(V, F):
    yon = {}
    for p in F:
        for a, b in zip(p, p[1:] + p[:1]):
            yon[(a, b)] = yon.get((a, b), 0) + 1
    return sum(1 for (a, b), k in yon.items() if yon.get((b, a), 0) != k)


def denetle(yol):
    """Yazılan dosyayı geri okur: kaynaşık köşelerle her kenar iki üçgende mi, hacim artı mı."""
    d = open(yol, 'rb').read()
    n = struct.unpack('<I', d[80:84])[0]
    a = np.frombuffer(d[84:], dtype=[('d', '<f4', 12), ('o', '<u2')], count=n)['d'][:, 3:].reshape(-1, 3)
    _u, ix = np.unique(np.round(a, 4), axis=0, return_inverse=True)
    t = ix.reshape(-1, 3)
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    yon = {}
    for p, q in np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]).tolist():
        yon[(p, q)] = yon.get((p, q), 0) + 1
    acik = sum(1 for (p, q), k in yon.items() if yon.get((q, p), 0) != k)
    v = a.reshape(-1, 3, 3).astype(float)
    return acik, float(np.einsum('ij,ij->i', v[:, 0], np.cross(v[:, 1], v[:, 2])).sum() / 6)


def belge(satir):
    """baski.md'deki isaretli bolumleri yeniler."""
    p = os.path.join(KOK, 'baski.md')
    t = open(p, encoding='utf-8').read()
    vir = lambda x, n=1: ('%.*f' % (n, x)).replace('.', ',')

    def koy(t, ad, ic):
        return re.sub(r'(<!-- %s -->\n).*?(<!-- /%s -->)' % (ad, ad), lambda m: m.group(1) + ic + '\n' + m.group(2), t, flags=re.S)
    top = ['| Takım | Dosya | Gram (T) | Süre (T) |', '|---|---|---|---|']
    for tk in [q[0] for q in TAKIM]:
        q = [s for s in satir if s['takim'] == tk]
        if q:
            top.append('| `%s` | %d | %.0f | %.0f saat |' % (tk, len(q), sum(s['gram'] for s in q), sum(s['dk'] for s in q) / 60))
    top.append('| **Toplam** | %d | %.0f | %.0f saat |' % (len(satir), sum(s['gram'] for s in satir), sum(s['dk'] for s in satir) / 60))
    t = koy(t, 'toplam', '\n'.join(top))
    tab, son = [], ''
    for s in satir:
        if s['takim'] != son:
            son = s['takim']
            tab += ['', '**%s** (%s)' % (son, s['malzeme']), '', '| Parça | Ölçü mm | Duvar mm | Yukarı | Taban cm² | Destek cm² | Gram | Süre |', '|---|---|---|---|---|---|---|---|']
        tab.append('| `%s`%s | %s | %s | %s | %s%s | %s | %s | %d dk |' % (s['ad'], '' if s['acik_kenar'] == 0 else ' (*)', ' × '.join('%.0f' % x for x in s['olcu']), vir(s['duvar']), s['yukari'], vir(s['taban_mm2'] / 100), ' (kenarlık)' if s['taban_mm2'] < TABAN_AZ else '',
                                                              '–' if s['destek_mm2'] < 20 else vir(s['destek_mm2'] / 100), vir(s['gram']), s['dk']))
    t = koy(t, 'tablo', '\n'.join(tab[1:]) + '\n\n(*) örgüde açık ya da kendi içine binen kenar var; dilimleyicinin onarımından geçir, önizlemeye bak.')
    A = json.load(open(os.path.join(HERE, '..', 'out', 'anchors.json')))
    br = (A.get('iskelet') or {}).get('borular') or []
    if br:
        t = koy(t, 'boru', '| Boru | Adet | Kesim boyu mm |\n|---|---|---|\n' + '\n'.join('| %s | 2 | %s |' % (b['ad'], vir(b['boy_mm'])) for b in br) + '\n| **Toplam** | %d | %.0f + kesim payı |' % (2 * len(br), 2 * sum(b['boy_mm'] for b in br)))
    open(p, 'w', encoding='utf-8').write(t)


def payda(n):
    return zlib.crc32(n.encode()) % PAY[1] == PAY[0]


def main():
    t0 = time.time()
    MJ = json.load(open(os.environ.get('BAT_BAGLANTI') or os.path.join(HERE, '..', 'moduller.json')))
    TUT = MJ['tutucular']
    KAT = json.load(open(os.path.join(HERE, '..', 'out', 'anchors.json'), encoding='utf-8'))['elektronik']['kat']
    OBJ = {o.name: o for c in bpy.data.collections['zifyr'].children if c.name[:1].isdigit() for o in c.all_objects if o.type == 'MESH'}
    ust = {t['parca']: t['karsi'] for t in TUT if t.get('butunlesik')}

    def kok(n):
        g = set()
        while n in ust and n not in g:
            g.add(n)
            n = ust[n]
        return n
    uye = {}
    for n in OBJ:
        uye.setdefault(kok(n), []).append(n)
    metal = {}
    for n, o in OBJ.items():                                # vidalar ve gömülü metal: kesici
        mats = [m.name if m else '' for m in o.data.materials] or ['']
        ks = []
        if n.startswith('vida_') or n in ('finaxle_L', 'finaxle_R'):
            ks = [(b_._sisir(v, f, .02), f) for v, f, _m in b_._parcalar(o) if b_._kapali(f)]
        else:
            for v, f, m in b_._parcalar(o):
                if re.search('magnet', mats[m[0]]) and b_._kapali(f):
                    ks.append((b_._sisir(v, f, .01), f))
                elif re.search('steel', mats[m[0]]) and re.match('^(frame_|carrier_)', n) and b_._kapali(f):       # gömülü konum pimi / makara: sıkı
                    ks.append((b_._sisir(v, f, .003), f))
        metal[n] = [(v, f if b_._hacim(v, f) > 0 else [p[::-1] for p in f]) for v, f in ks if len(f) >= 4]
    _say, kopuk_ = kopuk_ada.tara({n: o for n, o in OBJ.items() if payda(kok(n)) and (not SUZ or re.search(SUZ, kok(n)))}, TUT)      # delik açılmadan önce: kopuk göbek küçükse delikle birlikte yok olur, adalar() göremez
    KOPUK.extend(k['neden'] for k in kopuk_)
    YUVA = {}
    for q in yuvalar(OBJ, TUT):
        YUVA.setdefault(q['karsi'], []).append(q)
    satir = []
    ekt = {e[0]: e[1] for e in EK}
    uye.update({n: [] for n in ekt})
    for takim, rx, mal in TAKIM:
        os.makedirs(os.path.join(CIKTI, takim), exist_ok=True)
        for n in sorted(uye):
            if not (re.search(rx, n) or takim == ekt.get(n)) or (SUZ and not re.search(SUZ, n)) or not payda(n):
                continue
            ks = [k for u in uye[n] for k in kati(OBJ[u])] if n not in ekt else [kutu(*next(e[2] for e in EK if e[0] == n))]
            if not ks:
                UYARI.append('%s: plastik katısı yok' % n)
                continue
            u0_ = len(UYARI)
            V, F = birles(ks, n)
            ham, eksik = ks, UYARI[u0_:]
            del UYARI[u0_:]
            lo, hi = V.min(0) - .3, V.max(0) + .3
            kes = [k for ad, q in metal.items() for k in q if np.all(k[0].max(0) > lo) and np.all(k[0].min(0) < hi)
                   and (ad.startswith('vida_') or ad.startswith('finaxle') or ad in uye[n]) and ad not in {q['vida'] for q in YUVA.get(n, ()) if q['tur'] == 'kendi'}]      # plastiğe kendi dişini açan vida: yalnız ön delik
            for q in YUVA.get(n, ()):
                kes.append(sil(q['p'] - q['e'] * .02, q['e'], q['r'], q['L'] + .02))
            for t in TUT:
                if t['tur'] == 'pim' and t['parca'] in uye[n]:   # pim karşı parçada durur; burada boşluklu delik
                    d_ = re.search(r'D([\d,.]+)', t['olcu'])
                    r = float(d_.group(1).replace(',', '.')) / 20 if d_ else .15
                    e = Vector(t['eksen']).normalized()
                    kes.append(sil(B(t['nokta']) - e * .05, e, r + .015, .55))
                    kes.append(sil(B(t['nokta']) + e * .05, -e, r + .015, .45))
                    ilk = next((q for q in TUT if q['tur'] == 'pim' and q['parca'] == t['parca']), t)
                    if n.startswith('body_') and ilk is not t and 'konum' in t['olcu']:      # panelin ikinci pimi yarik: iki pim dogrultusunda +-0,5 mm (baski cekmesi)
                        w = B(t['nokta']) - B(ilk['nokta'])
                        w = (w - e * w.dot(e)).normalized()
                        kes += [sil(B(t['nokta']) + w * k_ - e * .5, e, r + .015, 1.0) for k_ in (-.05, -.025, .025, .05)]
            if n == 'deck_plate':                                  # vidasi bugun takili olmayan somun yerleri (ses amfisi, bos modul yeri): levhayi boydan boya gecer
                for q in KAT['somun']:
                    kes.append(sil(B((*q['p'], q.get('z', KAT['z']) + .05)), Vector((0, 0, -1)), SOMUN[q['olcu']][0], .45))
            if n.startswith('body_post_'):                        # içinden M3 gijon: iki uçta somun
                x, y = (V.min(0)[:2] + V.max(0)[:2]) / 2
                z0, z1 = V[:, 2].min(), V[:, 2].max()
                kes += [sil((x, y, z0 - .1), (0, 0, 1), .165, z1 - z0 + .2), sil((x, y, z0 - .1), (0, 0, 1), SOMUN['M3'][0], SOMUN['M3'][1] + .1)]
            en = None
            for yol_ in ('kati', 'voksel'):                           # iki yol; acik kenari ve acilamayan deligi az olan secilir
                u0 = len(UYARI)
                try:
                    v0, f0 = (V, F) if yol_ == 'kati' else birles_voksel(ham)
                    if not len(f0):
                        continue
                    v0, f0, nd = deliksil(v0, f0, kes, n)
                except Exception as h:
                    print('  %s %s: %s' % (n, yol_, h))
                    continue
                ek_uy = (eksik if yol_ == 'kati' else []) + UYARI[u0:]
                del UYARI[u0:]
                puan = len(ek_uy) * 10 + kenar_acik(v0, f0) + (0 if abs(b_._hacim(v0, f0)) > .8 * abs(b_._hacim(V, F)) or yol_ != 'kati' else 1e4)
                if en is None or puan < en[0]:
                    en = (puan, v0, f0, nd, ek_uy, yol_)
                if puan == 0:
                    break
            _p, V, F, nd, ek_uy, yol_ = en
            UYARI.extend(ek_uy)
            ada = sorted(adalar(V, F), key=lambda q: -b_._hacim(*q))
            if len(ada) > 1:
                for q in ada:
                    print('  ADA %-22s %s' % (n, ada_yeri(q, None if q is ada[0] else ada[0])))
            if n.startswith('body_') and len(ada) > 1 and min(yakin(q, ada[0]) for q in ada[1:]) < .15:      # flans kabuga 0,1 mm kala bitiyor: ayni panelin iki katmani, 0,1 mm sisirilip kaynatilir
                h0 = sum(abs(b_._hacim(*q)) for q in ada)
                ana = max(range(len(ham)), key=lambda i: abs(b_._hacim(*ham[i])))      # kabuk oldugu gibi kalir (delik agizlari kapanmasin), oteki katilar siser
                for ek, h in ((.010, .02), (.012, .02), (.010, .015), (.014, .02), (.012, .015)):      # voksel birlesimi bazen ana parcayi yitirir (hacim duser): o sonuc alinmaz, siradaki pay denenir
                    v0, f0 = birles_voksel([(v if i == ana else b_._sisir(v, f, ek), f) for i, (v, f) in enumerate(ham)], h)
                    if not len(f0):
                        continue
                    u0 = len(UYARI)
                    v0, f0, nd0 = deliksil(v0, f0, kes, n)
                    a0 = sorted(adalar(v0, f0), key=lambda q: -b_._hacim(*q))
                    print("  KAYNAK %s pay %.3f voksel %.3f: %d ada, hacim %.2f, uyari %s" % (n, ek, h, len(a0), sum(b_._hacim(*q) for q in a0) / h0, UYARI[u0:] or "yok"))
                    if len(a0) == 1 and len(UYARI) == u0 and .9 < b_._hacim(*a0[0]) / h0 < 1.25:
                        V, F, nd, ada, yol_ = v0, f0, nd0, a0, 'voksel, kaynak'
                        break
                    del UYARI[u0:]
            tum = ada
            if len(ada) > 1:                                           # ana parçadan kopuk < 60 mm³ kalıntı (küçük parçada %3) basılmaz; ada_denetle bildirir
                esik = .06 if b_._hacim(*ada[0]) > 1 else .03 * b_._hacim(*ada[0])
                ada = [q for q in ada if b_._hacim(*q) >= esik]
            ada_denetle(n, ada, tum[len(ada):])
            atilan = b_._hacim(V, F) - sum(b_._hacim(*q) for q in ada)
            if atilan > .01:
                UYARI.append('%s: %.0f mm³ kırıntı atıldı' % (n, atilan * 1000))
            i = 0
            for v, f in ada:
                T = ucgen(v, f)
                R = don(yon_sec(n, v, T))
                for v2, f2 in bol(v, f, R, n):
                    i += 1
                    T2 = ucgen(v2, f2)
                    ad = n if len(ada) == 1 and i == 1 and len(f2) == len(f) else '%s_%d' % (n, i)
                    yol = os.path.join(CIKTI, takim, ad + '.stl')
                    olc = yaz(yol, v2, T2, R)
                    acik, hac = denetle(yol)
                    for h_ in (.02, .023, .017, .026) if acik else ():        # yuvarlamada kapanmayan kenar: yalniz bu parca vokselle yeniden orulur, kapanana kadar baska adimla
                        v3, f3 = birles_voksel([(v2, f2)], h_)
                        if not len(f3) or not .9 < abs(b_._hacim(v3, f3)) / max(1e-9, abs(b_._hacim(v2, f2))) < 1.1:
                            continue
                        T3 = ucgen(v3, f3)
                        olc3 = yaz(yol, v3, T3, R)
                        a3, h3 = denetle(yol)
                        if a3 < acik:
                            v2, f2, T2, olc, acik, hac, yol_ = v3, f3, T3, olc3, a3, h3, 'voksel'
                        if not acik:
                            break
                        yaz(yol, v2, T2, R)
                    d, tb = destek_alani(v2, T2, R)
                    _n, A, _c = olcum(v2, T2)
                    cm3 = hac / 1000
                    cid, dol = AYAR.get(takim, (5, .50))                       # baski.md “Ayarlar” ile aynı
                    kabuk = min(cm3, A.sum() * .04 * cid * .5)                 # iki yüzü sayılan ince levhada hacmi aşmaz
                    g = (kabuk + (cm3 - kabuk) * dol) * YOGUN[mal]
                    dk = g / 14 * 60 + olc[2] / .2 * .06 + 3                   # ≈ 14 g/saat, katman değişimi (T)
                    if d > 150:
                        g *= 1.12
                        dk *= 1.2
                    y = next((k for k in ((0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)) if np.allclose(don(k), R)), None)
                    satir.append(dict(takim=takim, ad=ad, nesne=n, malzeme=mal, olcu=[round(float(x), 1) for x in olc], sigar=bool(olc[0] <= 220 and olc[1] <= 220 and olc[2] <= 250),
                                      duvar=round(ince(v2, T2), 2), hacim_cm3=round(cm3, 2), gram=round(g, 1), dk=round(dk), destek_mm2=round(d), taban_mm2=round(tb), acik_kenar=acik,
                                      yontem=yol_, yukari={(0, 0, 1): 'üst', (0, 0, -1): 'alt', (1, 0, 0): 'sol yan', (-1, 0, 0): 'sağ yan', (0, 1, 0): 'arka', (0, -1, 0): 'ön'}[y], ucgen=len(T2),
                                      kb=round(os.path.getsize(yol) / 1024)))
            print('BASKI %-24s %3d katı %2d delik %d ada (%s, puan %d)' % (n, len(ks), nd, len(ada), yol_, _p), flush=True)
    if SUZ and not os.environ.get('BAT_BASKI'):                    # yalniz bazi parcalar yenilendi: listedeki satirlari yerlerine yaz
        p_ = os.path.join(CIKTI, 'parcalar.json')
        J = json.load(open(p_, encoding='utf-8'))
        yeni = {s['nesne'] for s in satir}
        sira = [t[0] for t in TAKIM]
        J['parcalar'] = sorted([s for s in J['parcalar'] if s['nesne'] not in yeni] + satir, key=lambda s: (sira.index(s['takim']), s['nesne'], s['ad']))
        json.dump(J, open(p_, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
        belge(J['parcalar'])
    if not SUZ:
        json.dump(dict(tabla=TABLA, parcalar=satir, uyari=UYARI), open(os.path.join(CIKTI, 'parcalar.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    if not SUZ and not os.environ.get('BAT_BASKI'):
        belge(satir)
    for s in satir:
        print('%-13s %-26s %5.0f×%4.0f×%4.0f  duvar %.2f  %6.1f g %4d dk  destek %5d taban %5d  %-7s açık %d%s' % (s['takim'], s['ad'], *s['olcu'], s['duvar'], s['gram'], s['dk'], s['destek_mm2'], s['taban_mm2'], s['yukari'], s['acik_kenar'], '' if s['sigar'] else '  SIĞMIYOR'))
    for u in UYARI:
        print('UYARI', u)
    if ACIK:
        print('AÇIK katı:', ACIK[:20])
    print('BASKI: %d dosya, %.0f g, %.0f saat, %.1f MB, %.0f sn' % (len(satir), sum(s['gram'] for s in satir), sum(s['dk'] for s in satir) / 60, sum(s['kb'] for s in satir) / 1024, time.time() - t0))
    kap = {n for n in uye if n in ekt or any(re.search(r, n) for _t, r, _m in TAKIM)}
    print('KAPSAM DIŞI:', ' '.join(sorted(n for n in uye if n not in kap and not re.match('^(vida_|kb_|fis_|spiral_|klips_|park_klips|LED|led_dot|insert_)', n))))


main()
for k_ in KOPUK:
    print('KOPUK', k_)
KAPALI = [u for u in UYARI if 'delik açılamadı' in u or 'delik etin içinde' in u]
for u in KAPALI:
    print('DELIK', u)
print('ADA DENETIMI:', 'KALDI (%d)' % len(KOPUK) if KOPUK else 'GECTI')
print('DELIK DENETIMI:', 'KALDI (%d)' % len(KAPALI) if KAPALI else 'GECTI')
sys.stdout.flush()
print('KATI DENETIMI:', 'KALDI: kapanmayan katı atıldı, parça eksik basılır' if ACIK else 'GECTI')
sys.stdout.flush()
if KOPUK or KAPALI or ACIK:
    sys.exit(1)
