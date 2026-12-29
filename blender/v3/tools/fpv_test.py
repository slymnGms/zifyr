"""FPV kaput modulu denetimi (src/fpv.py): carpma, kaputun acilmasi ve sokulmesi, koltuk gorusu, on kamera, kapali govde.
    BAT_FPV=pi|takim BAT_OUT=.../out-fpv-<tur> Blender -b --python-exit-code 1 -P tools/fpv_test.py      (once tools/fpv_kit.sh)
Modul dosyalarini okur (out-fpv-*/<modul>.blend). Cikis kodu 1: hata. Ozet: BAT_OUT/fpv_test.json"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

V3 = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(V3, 'src'))
import siralama               # noqa: E402,F401
import fpv                    # noqa: E402
import ortak as o             # noqa: E402

TOL = .03                     # cm: olagan testlerdeki 0,3 mm
KAPUT = ('body_hood_nose', 'fpv_cam', 'hinge_tongue_nose', 'miknatis_hood_nose')
hata, oz = [], dict(tur=fpv.TUR)
P = {}
for m in o.ORDER:
    yol = os.path.join(o.OUT_DIR, m + '.blend')
    if not os.path.exists(yol):
        continue
    with bpy.data.libraries.load(yol) as (src, dst):
        dst.objects = list(src.objects)
    for ob in dst.objects:
        if ob is None or ob.type != 'MESH' or not ob.data.polygons or ob.name.startswith('LED_'):
            continue
        MW = ob.matrix_basis.copy() if ob.parent is None else ob.matrix_world.copy()
        v = [MW @ q.co for q in ob.data.vertices]
        f = [tuple(p.vertices) for p in ob.data.polygons]
        P[ob.name.split('.')[0]] = (v, f, [min(q[i] for q in v) for i in range(3)], [max(q[i] for q in v) for i in range(3)])
BV = {}


def bvh(ad):
    if ad not in BV:
        BV[ad] = BVHTree.FromPolygons(P[ad][0], P[ad][1])
    return BV[ad]


def yakinlar(lo, hi, pay=.1):
    return [n for n, (_v, _f, a, b) in P.items() if all(lo[i] - pay < b[i] and a[i] < hi[i] + pay for i in range(3))]


def yer(q):
    return tuple(round(c, 2) for c in (q.x, q.y + o.HL, q.z))


def girme(v, f, t, ad, M=None):
    """v,f parcasinin ad'a girme derinligi: kesisen yuzlerin kose ve ortalarindan ad'in icinde kalan en derin nokta."""
    w = [M @ q for q in v] if M else v
    ov = BVHTree.FromPolygons(w, f).overlap(bvh(ad))
    if not ov:
        return 0.0, None
    en, nk = 0.0, None
    for a, (av, af, B) in (('a', (w, f, bvh(ad))), ('b', (P[ad][0], P[ad][1], BVHTree.FromPolygons(w, f)))):
        for i in {q[0 if a == 'a' else 1] for q in ov}:
            ks = [av[k] for k in af[i]]
            for q in ks + [sum(ks, Vector()) / len(ks)]:
                h = B.find_nearest(q)
                if h[0] is not None and (q - h[0]).dot(h[1]) < 0 and h[3] > en:
                    en, nk = h[3], yer(q)
    return en, nk


# ---- 1) kitin parcalari baska hicbir seye girmez (bilinen gecmeler disinda)
BIZ = [n for n in P if n.startswith(('fpv_', 'vida_fpv_', 'kb_fpv_', 'fis_fpv_'))]
IZIN = [('kb_fpv_', 'fpv_'), ('kb_fpv_', 'fis_fpv'), ('kb_fpv_guc', 'ana_kart'), ('kb_fpv_guc', 'K_BEYIN'), ('fis_fpv_cam', 'pi5'), ('vida_fpv', 'fpv_'), ('fpv_anten', 'fpv_verici'), ('fpv_cam', 'body_hood_nose'),
        ('vida_iskelet', 'fpv_yatak')]


def izinli(a, b):
    return any((a.startswith(x) and y in b) or (b.startswith(x) and y in a) for x, y in IZIN)


for ad in BIZ:
    v, f, lo, hi = P[ad]
    for n in yakinlar(lo, hi):
        if n == ad or izinli(ad, n):
            continue
        d, nk = girme(v, f, None, n)
        if d > TOL:
            hata.append('%s <-> %s: %.1f mm ic ice, yer %s' % (ad, n, d * 10, nk))
# ---- 2) kaput 0 - 55 derece doner; sonra yukari sokulur: duran hicbir seye 0,3 mm'den derin girmez
eks, yon = o.lid_axis('hood_nose')
duran = [n for n in P if n not in KAPUT]
OL = json.load(open(os.path.join(V3, 'moduller.json')))
taban = {}
en_yakin, yakin = 9.9, {}
for a in list(range(0, 56, 5)):
    R = Matrix.Translation(eks) @ Matrix.Rotation(math.radians(a), 4, yon) @ Matrix.Translation(-eks)
    for ad in ('body_hood_nose', 'fpv_cam'):
        w = [R @ q for q in P[ad][0]]
        lo, hi = [min(q[i] for q in w) for i in range(3)], [max(q[i] for q in w) for i in range(3)]
        for n in yakinlar(lo, hi):
            if n in KAPUT or n.startswith('body_'):                 # govdeyle olan kenar degismedi: olagan modelin montaj_test'i olcer
                continue
            if n.startswith('fpv_') or n.startswith(('vida_fpv', 'kb_fpv')):
                B = BVHTree.FromPolygons(w, P[ad][1])
                m_ = min((h[3], yer(h[0])) for h in [B.find_nearest(q) for q in P[n][0]] + [bvh(n).find_nearest(q) for q in w])
                en_yakin = min(en_yakin, m_[0])
                yakin[(ad, n)] = min(yakin.get((ad, n), (9, 0)), (round(m_[0] * 10, 1), a, m_[1]))
            d, nk = girme(P[ad][0], P[ad][1], None, n, R)
            if a == 0:
                taban[(ad, n)] = d
            if d > max(TOL, taban.get((ad, n), 0) + .005):
                hata.append('kaput %d derece: %s <-> %s %.1f mm, yer %s' % (a, ad, n, d * 10, nk))
oz['kaput_acilirken_en_yakin_mm'] = round(en_yakin * 10, 1)
for q_, m_ in sorted(yakin.items(), key=lambda q: q[1][0])[:6]:
    print('  yakin %s <-> %s: %.1f mm, %d derece, %s' % (*q_, *m_))
if en_yakin < .05:
    hata.append('kaput kapali ya da acilirken modulun icine 0,5 mm\'den yakin: %.2f mm' % (en_yakin * 10))
for k in range(1, 13):
    T = Matrix.Translation(Vector((0, -.4 * k, .5 * k)))
    for ad in ('body_hood_nose', 'fpv_cam'):
        w = [T @ q for q in P[ad][0]]
        lo, hi = [min(q[i] for q in w) for i in range(3)], [max(q[i] for q in w) for i in range(3)]
        for n in yakinlar(lo, hi):
            if n in KAPUT or n.startswith('body_'):
                continue
            d, nk = girme(P[ad][0], P[ad][1], None, n, T)
            if d > max(TOL, taban.get((ad, n), 0) + .005):
                hata.append('kaput sokulurken (%d mm): %s <-> %s %.1f mm, yer %s' % (5 * k, ad, n, d * 10, nk))
# ---- 3) koltuk gorusu: kadrajin altinda kaput cizgisi, pencere hicbir kenari kesmez, on yol acik
g = fpv.GOZ[fpv.TUR]
th, tv = math.tan(math.radians(g['yatay'] / 2)), math.tan(math.radians(g['dikey'] / 2))
p0 = o.P(0, g['s'] + g['tepe'], g['z'])
nesne = {n: bvh(n) for n in P if n not in ('fpv_kamera', 'fpv_cam')}
NX, NY = 48, 36
say, iz = {}, {}
for i in range(-NX, NX + 1):
    for j in range(-NY, NY + 1):
        d = Vector((th * i / NX, -1, tv * j / NY)).normalized()
        en, kim = 1e9, None
        for n, b in nesne.items():
            h = b.ray_cast(p0, d, 200)
            if h[0] is not None and h[3] < en:
                en, kim, nk = h[3], n, h[0]
        if kim:
            k = kim if not kim.startswith('body_hood_nose') else ('kaput' if nk.y + o.HL < fpv.DIS[0][1] + .05 else 'PENCERE')
            say[k] = say.get(k, 0) + 1
            iz.setdefault(k, []).append((i, j))
top = (2 * NX + 1) * (2 * NY + 1)
oz['koltuk_gorusu_yuzde'] = {k: round(100 * v / top, 1) for k, v in sorted(say.items(), key=lambda q: -q[1])}
orta = [j for i, j in iz.get('kaput', []) if i == 0]
if orta:
    oz['kaput_cizgisi_ufkun_alti_derece'] = round(-math.degrees(math.atan(tv * max(orta) / NY)), 1)
gorunen = sum(v for k, v in say.items() if k.startswith(('kaput', 'body_')))
oz['kaput_payi_yuzde'] = round(100 * gorunen / top, 1)
if say.get('PENCERE'):
    r = iz['PENCERE']
    hata.append('pencere kenari kadraja giriyor: %d isin, x %d..%d (%d), z %d..%d (%d)' % (len(r), min(i for i, _ in r), max(i for i, _ in r), NX, min(j for _, j in r), max(j for _, j in r), NY))
if not 8 <= oz['kaput_payi_yuzde'] <= 35:
    hata.append('kaput payi %.1f %% (8-35 beklenir)' % oz['kaput_payi_yuzde'])
if any(j >= 0 for k, r in iz.items() for _, j in r if k != 'PENCERE'):
    hata.append('ufkun ustunde engel: %s' % [k for k, r in iz.items() if any(j >= 0 for _, j in r)])
# ---- 4) yukseklik, bakis yuksekligi, kapali govde
en_ust = max(q.z for q in P['body_hood_nose'][0])
oz.update(goz_yuksekligi_cm=round(g['z'], 1), gercek_boyda_m=round(g['z'] * 8 / 100, 2), cikinti_mm=round(10 * (en_ust - o.hood_z(0, 11.1)), 1), tepe_z=round(en_ust, 2), arac_tepesi_z=round(max(b[2] for n, (_v, _f, _a, b) in P.items() if n.startswith(('body_', 'fin', 'estop'))), 2))
for ad in ('body_hood_nose',):
    v, f = P[ad][:2]
    k = {}
    for p in f:
        for a, b in zip(p, p[1:] + p[:1]):
            k[(a, b)] = k.get((a, b), 0) + 1
    acik = sum(k.get((b, a), 0) != n for (a, b), n in k.items())
    if acik:
        hata.append('%s: %d acik kenar' % (ad, acik))
oz['hata'] = hata
json.dump(oz, open(os.path.join(o.OUT_DIR, 'fpv_test.json'), 'w'), ensure_ascii=False, indent=1)
for k, v in oz.items():
    if k != 'hata':
        print('FPV %s: %s' % (k, v))
for h in hata:
    print('  KALDI', h)
print('FPV TESTI (%s): %s' % (fpv.TUR, 'KALDI (%d)' % len(hata) if hata else 'GECTI'))
sys.exit(1 if hata else 0)
