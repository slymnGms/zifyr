# -*- coding: utf-8 -*-
"""
ortak.py - Zifyr v3 icin tek dogruluk kaynagi: hazir sasi olculeri (KIT), govde kesitleri, isik/pencere
tanimlari, malzemeler ve mesh yardimcilari. Diger moduller yalniz buradan okur.

Birim: 1 Blender birimi = 1 cm. Burun -Y, sol +X, Z yukari. "s" = burundan geriye cm; Blender Y = s - HL.
v3'te govde tablolari gercek cm'dir (v2'deki BZ kaydirmasi yok): P() ve Q() aynidir.

v2 -> v3: 1:10 TT-02 sinifi (dingil 257, iz 152, teker 68) yerine 1:8 GT sinifi hazir sasi (dingil 329, iz 265,
teker 100 x 43). Govde ayni kesit mantigiyla yeniden olceklendi: en x1.68, yukseklik x1.5, teker cevresi x1.5,
bel bolgesi x1.16 (dingil mesafesi kadar). Serit, cam, sonar, kabuk gibi gercek parcalar olceklenmedi.

wheel_clearance (teker boslugu; sayisal dogrulama govde.py sonunda yazdirilir, out/anchors.json'a girer):
    teker 100 x 43 mm (R 5.0), iz 265 -> teker merkezi x = 13.25, dis yuz 15.40, ic yuz 11.10
    sasi alti yerden 12 mm; yagli amortisor (16 mm govde, ~22 mm mil stroku, kol orani ~0.6 -> tekerde ~37 mm
    toplam hareket). Yukari hareketi sasinin yere degmesi sinirlar: 12 mm + yatis/lastik ezilmesi 4 mm => BUMP = 1.6
    sikismada lastik tepesi z = 10.0 + 1.6 = 11.6 -> camurluk ic tavani >= 11.8
    tam kirma 28 derece (servo siniri; yazilim siniri 24), kingpin x = 11.0 (teker merkezinden 22.5 mm iceride):
        ic kose x = 11.0 + 0.1*cos28 - 5.0*sin28 = 8.74  (sasi, kat ve ic perde bu bolgede |x| < 8.4 kalir)
        ileri/geri uzanim 5.0*cos28 + 4.4*sin28 = 6.48 -> s = 6.1 .. 19.1 (davlumbaz arka duvari s = 19.45)
        dis kose x = 11.0 + 4.4*cos28 + 5.0*sin28 = 17.2 -> lastik kirmada kemer acikligindan disari tasar
"""
import bpy
import bmesh
import json
import math
import os
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

V3_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.environ.get("BAT_OUT") or os.path.join(V3_DIR, "out")          # deneme derlemesi: BAT_OUT=/gecici/out
PREVIEW_DIR = os.environ.get("BAT_PREVIEW") or os.path.join(V3_DIR, "previews")
ANCHOR_FILE = os.path.join(OUT_DIR, "anchors.json")
V2_OUT = os.path.join(os.path.dirname(V3_DIR), "v2", "out")      # yalniz karsilastirma renderi icin, salt okunur

LAYERS = {'sasi': "1_Sasi", 'elektronik': "2_Elektronik", 'isiklar': "3_Isiklar",
          'govde': "4_Govde", 'kablolar': "5_Kablolar", 'eklentiler': "6_Eklentiler", 'iskelet': "7_Iskelet"}
ORDER = ['sasi', 'elektronik', 'isiklar', 'govde', 'eklentiler', 'iskelet', 'kablolar']

# ----------------------------------------------------------------------------
# HAZIR SASI (KIT): butun sasi olculeri bu blokta. Baska bir kit icin yalniz burayi degistir.
# Varsayilan: Hobao Hyper GTS-e sinifi 1:8 GT yol sasisi (kisa sasi; satici verisi: dingil 329, en 310,
# on iz 265). Kyosho Inferno GT2 (dingil 360, iz 262/265, teker 97 x 40) icin wheelbase'i 36.0 yapmak ve
# govde bel bolgesini 3.1 cm uzatmak gerekir (WAIST_ADD).
# ----------------------------------------------------------------------------
KIT = dict(
    name="1:8 GT 4WD saft tahrikli (Hobao Hyper GTS-e sinifi)",
    wheelbase=32.9,       # dingil mesafesi
    track=26.5,           # iz (teker ortasindan teker ortasina), on = arka
    tyre_d=10.0,          # 100 mm GT lastik (sinifin en buyugu: 90-97 mm lastikler de sigar)
    tyre_w=4.3,
    hex=1.7,              # 17 mm alti kose
    kingpin_off=2.25,     # kingpin, teker merkezinden bu kadar iceride
    steer_max=28.0,       # servo/mekanik sinir (derece); yazilim siniri 24
    ride=1.2,             # sasi alti - yer
    plate_t=0.3,          # 3 mm aluminyum sasi plakasi
    plate_hw=6.5,         # plakanin orta bolumdeki yari genisligi (yan korumalar haric)
    guard_hw=7.5,         # plastik yan korumalarin dis kenari
    bump=1.6,             # tekerin yukari hareketi (sikisma)
    droop=1.4,            # asagi hareket (bilgi; bosluk hesabina girmez)
    shock_len=8.3,        # goz-goz amortisor boyu, yatik GT amortisoru
    shock_bore=1.6,       # 16 mm govde
    diff_z=3.6,           # on/arka diferansiyel ve orta saft ekseni yuksekligi
    # Hazir parcalarin uretici olculeri (2026-12-23, alisveris-listesi.md):
    motor=(4.2, 7.49),    # 4074 fircasiz O42 x 74,9 (cap, boy)
    esc=(6.0, 4.8, 4.04),  # 60 x 48 x 40,4 (en, boy, yukseklik). Cizim 40,4'un fani icerip icermedigini yazmiyor: fan dahil cizildi (sasi.py)
    lipo=(4.7, 13.8, 3.5),  # 3S 5000 mAh sert kasa 138 x 47 x 35
    servo=(4.0, 2.0, 4.05),  # 40 x 20 x 40,5
)

# Baska sasi: BAT_SASI=<ad> -> sasiler/<ad>.json icindeki "kit" alanlari yukaridaki degerlerin ustune yazilir.
# Secilmezse ya da hobao-gtse ise hicbir sey degismez. Ciktisi ayri klasore gider (out-<ad>), ana modeli ezmez.
SASI = os.environ.get('BAT_SASI') or 'hobao-gtse'
with open(os.path.join(V3_DIR, 'sasiler', SASI + '.json'), encoding='utf-8') as _f:
    _kit = json.load(_f)['kit']
if set(_kit) - set(KIT):
    raise ValueError('sasiler/%s.json: bilinmeyen alan %s' % (SASI, sorted(set(_kit) - set(KIT))))
KIT.update({k: tuple(v) if isinstance(v, list) else v for k, v in _kit.items()})
if SASI != 'hobao-gtse':
    os.environ.setdefault('BAT_OUT', os.path.join(V3_DIR, 'out-' + SASI))
    OUT_DIR = os.environ['BAT_OUT']
    os.environ.setdefault('BAT_PREVIEW', os.path.join(OUT_DIR, 'previews'))
    PREVIEW_DIR = os.environ['BAT_PREVIEW']

# ----------------------------------------------------------------------------
# Olculer (cm)
# ----------------------------------------------------------------------------
WAIST_ADD = 0.0         # daha uzun dingilli kit icin bel bolgesine eklenecek boy (simdilik tablolar 32.9'a gore)
LENGTH = 57.6
HL = LENGTH / 2.0
BZ = 0.0
FRONT_AXLE_S = 12.6
REAR_AXLE_S = FRONT_AXLE_S + KIT['wheelbase']      # 45.5
WHEEL_R = KIT['tyre_d'] / 2.0
WHEEL_W = KIT['tyre_w']
WHEEL_X = KIT['track'] / 2.0                       # 13.25
KINGPIN_X = WHEEL_X - KIT['kingpin_off']           # 11.0
BUMP = KIT['bump']
STEER_MAX = KIT['steer_max']
TUB_Z = KIT['ride']     # sasi plakasi alti
TUB_TOP = TUB_Z + KIT['plate_t']                   # 1.5: sasi plakasi ustu
SH = KIT['diff_z']
FLOOR_Z = 1.5           # govde alt kenari
CROWN = 0.0534
TOP_Z = 15.68           # yuzgec ucu
SKIN = 0.30             # kabuk kalinligi
DECK_Z = 7.4            # elektronik kati ust yuzu (3 mm levha)
DECK_S = (20.0, 39.3)   # katin tam genislikteki orta bolumu
DECK_HW = 11.5
DECK_FRONT = (15.6, 7.8)    # on dil: (baslangic s, yari genislik) - on tekerlerin arasinda
DECK_REAR = (43.4, 9.4)    # arka dil: (bitis s, yari genislik)
POSTS = [(3.4, 13.9), (-3.4, 13.9), (2.9, 44.3), (-2.9, 44.3)]   # govde direkleri (x, s); govdenin icinde biter
RELIEF = 0.15           # teker ustunde kabuk icten bu kalinliga inceltilir (teker yuvasi icten kazanilir)
RELIEF_X = (10.3, 10.7)     # on / arka: onde tam direksiyonda lastigin ic yanagi burun dudaginin altina giriyor (10,7'de 1,5 mm)
ARKA_KAY = round(REAR_AXLE_S - 45.5, 4)       # baska dingil: arka teker yuvasi (inceltme, davlumbaz) aksla birlikte kayar
RELIEF_S = ((6.4, 19.2), (39.9 + ARKA_KAY, 51.1 + ARKA_KAY))
ARCH = {'F': dict(s=FRONT_AXLE_S, a=5.9, top=11.35), 'R': dict(s=REAR_AXLE_S, a=5.45, top=10.8)}
ARCH_X = 10.0           # kemer yalniz |x| > ARCH_X yuzlerinde acilir
LINER = {'F': dict(s0=6.6, s1=19.45, xin=8.55, zc=8.7), 'R': dict(s0=39.75 + ARKA_KAY, s1=51.22 + ARKA_KAY, xin=9.8, zc=9.0)}

# LED: 8 mm COB adreslenebilir serit, 160 piksel/m (6.25 mm adim). Piksel sayilari isiklar.py'de serit
# uzunluklarindan hesaplanir ve anchors.json'a yazilir.
PX_PER_CM = 1.6
LED_ADIM = 1 / PX_PER_CM      # 6,25 mm: seridin gercek piksel adimi (esnetilmez)
# kablo renkleri ve yaricaplari (cm): index.html WIRE tablosunun renkleri, gercek kablo kalinliklari
WIRE = {'power': (0xe5484d, 0.17), 'motor': (0xf59e0b, 0.25), 'pwm': (0xfacc15, 0.10), 'i2c': (0x34d399, 0.09),
        'sonar': (0x60a5fa, 0.09), 'usb': (0xc084fc, 0.15), 'led': (0x22d3ee, 0.10),
        'bus': (0xf2f2f2, 0.30)}       # omurga: 3S guc cifti + bukumlu CAN cifti + uyandirma teli, orgu kilifli gevsek demet

X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
Z = Vector((0, 0, 1))
FWD, BACK, UP, OUTX = -Y, Y, Z, X


def P(x, s, z):
    return Vector((x, s - HL, z))


Q = P


def s_of(p):
    return p.y + HL


def mx(p):
    return Vector((-p.x, p.y, p.z))


def mxq(q):
    return [mx(p) for p in reversed(q)]


# ----------------------------------------------------------------------------
# anchors.json: modullerin birbirine verdigi konumlar (kablo uclari, kontrol sonuclari)
# ----------------------------------------------------------------------------
def anchors_load():
    try:
        with open(ANCHOR_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def anchors_save(module, data):
    allv = anchors_load()
    allv[module] = {k: ([round(c, 4) for c in v] if isinstance(v, Vector) else v) for k, v in data.items()}
    os.makedirs(OUT_DIR, exist_ok=True)
    tmp = ANCHOR_FILE + ".yaz"                      # yarim dosya okunmasin: gecici dosya + os.replace
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(allv, f, indent=1, ensure_ascii=False)
    os.replace(tmp, ANCHOR_FILE)


# ----------------------------------------------------------------------------
# Kucuk mesh kurucular
# ----------------------------------------------------------------------------
class MB:
    def __init__(self):
        self.verts = []
        self.index = {}
        self.faces = []
        self.fmat = []

    def v(self, p):
        key = (round(p[0], 4), round(p[1], 4), round(p[2], 4))
        i = self.index.get(key)
        if i is None:
            i = len(self.verts)
            self.verts.append(Vector(p))
            self.index[key] = i
        return i

    def f(self, *pts, mat=0):
        ids = []
        for p in pts:
            i = self.v(p)
            if not ids or ids[-1] != i:
                ids.append(i)
        if len(ids) > 1 and ids[0] == ids[-1]:
            ids.pop()
        if len(set(ids)) >= 3 and len(set(ids)) == len(ids):
            self.faces.append(ids)
            self.fmat.append(mat)

    def prism(self, quad, n, top, bot, mat=0):
        """quad: yuzeydeki cokgen, n: dis normal. top/bot: normal boyunca ofsetler."""
        k = len(quad)
        base = len(self.verts)
        self.verts.extend([Vector(p + n * top) for p in quad])
        self.verts.extend([Vector(p + n * bot) for p in quad])
        fs = [list(range(base, base + k)), list(range(base + 2 * k - 1, base + k - 1, -1))]
        for i in range(k):
            j = (i + 1) % k
            fs.append([base + i, base + k + i, base + k + j, base + j])
        for f in fs:
            self.faces.append(f)
            self.fmat.append(mat)

    def ring(self, inner, outer, n, top, bot, mat=0):
        """iki es kenarli cokgen arasindaki cerceve (duvarlar)."""
        k = len(inner)
        for i in range(k):
            j = (i + 1) % k
            self.prism([inner[i], inner[j], outer[j], outer[i]], n, top, bot, mat)

    def empty(self):
        return not self.faces

    def to_mesh(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        me.update()
        for poly, mi in zip(me.polygons, self.fmat):
            poly.material_index = mi
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        return me

    def to_object(self, name, mats=(), coll=None):
        me = self.to_mesh(name)
        for m in mats:
            me.materials.append(mat(m))
        ob = bpy.data.objects.new(name, me)
        (coll or bpy.context.scene.collection).objects.link(ob)
        return ob


def qnormal(q, hint):
    n = (q[1] - q[0]).cross(q[-1] - q[0])
    if n.length < 1e-9:
        n = (q[2] - q[1]).cross(q[0] - q[1])
    n.normalize()
    if n.dot(hint) < 0:
        n = -n
    return n


def qpt(q, u, v):
    a, b, c, d = q
    return (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v


def sub(q, u0, u1, v0, v1):
    """Dortgenin (a,b,c,d) bilinear alt dortgeni. u: a->b, v: a->d."""
    return [qpt(q, u0, v0), qpt(q, u1, v0), qpt(q, u1, v1), qpt(q, u0, v1)]


def lerp_keys(keys, s):
    if s <= keys[0][0]:
        return keys[0][1]
    for (s0, a), (s1, b) in zip(keys, keys[1:]):
        if s <= s1:
            t = (s - s0) / (s1 - s0)
            return tuple(x + (y - x) * t for x, y in zip(a, b))
    return keys[-1][1]


def off_poly(pts, n, d):
    """Duzlemsel cokgeni kendi duzleminde kenar basina d kadar disari (d<0 iceri) otele."""
    k = len(pts)
    ds = list(d) if isinstance(d, (list, tuple)) else [d] * k
    cen = sum(pts, Vector()) / k
    en = []
    for i in range(k):
        a, b = pts[i], pts[(i + 1) % k]
        m = (b - a).cross(n)
        m.normalize()
        if m.dot(a - cen) < 0:
            m = -m
        en.append(m)
    out = []
    for i in range(k):
        ea, eb, da, db = en[i - 1], en[i], ds[i - 1], ds[i]
        c = ea.dot(eb)
        det = 1 - c * c
        if det < 1e-4:
            out.append(pts[i] + ea * da)
        else:
            out.append(pts[i] + ea * ((da - c * db) / det) + eb * ((db - c * da) / det))
    return out


def circle(c, n, u, r, k=12):
    w = n.cross(u).normalized()
    return [c + (u * math.cos(2 * math.pi * i / k) + w * math.sin(2 * math.pi * i / k)) * r for i in range(k)]


def apply_modifiers(ob):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)
    me.name = ob.name


# ----------------------------------------------------------------------------
# Malzemeler (ad -> tanim); her modul kullandigini kendi .blend'ine yazar
# ----------------------------------------------------------------------------
def _wire_rgb(c):
    return tuple(pow(((c >> sh) & 255) / 255.0, 2.2) for sh in (16, 8, 0))


MATDEF = {
    'body': dict(color=(0.0037, 0.0037, 0.0044), rough=0.85, metal=0.0),        # mat siyah (sRGB #0c0c0e)
    'body_in': dict(color=(0.0060, 0.0060, 0.0068), rough=0.9),
    'pin': dict(color=(0.72, 0.72, 0.70), rough=0.45),
    'magnet': dict(color=(0.80, 0.82, 0.85), rough=0.22, metal=1.0),
    'tire': dict(color=(0.012, 0.012, 0.013), rough=0.85),
    'rim': dict(color=(0.030, 0.032, 0.037), rough=0.38, metal=0.6),
    'rim_lip': dict(color=(0.62, 0.64, 0.68), rough=0.25, metal=1.0),
    'glass': dict(color=(0.020, 0.030, 0.050), rough=0.04, alpha=0.55),
    'white': dict(color=(0.9, 0.92, 0.95), rough=0.3, emit=(0.80, 0.90, 1.0), emit_strength=14.0),
    'white_dim': dict(color=(0.9, 0.92, 0.95), rough=0.3, emit=(0.80, 0.90, 1.0), emit_strength=6.0),
    'red': dict(color=(0.5, 0.05, 0.04), rough=0.3, emit=(1.0, 0.045, 0.03), emit_strength=16.0),
    'cob_pcb': dict(color=(0.86, 0.86, 0.82), rough=0.6),
    'cob_phos': dict(color=(0.93, 0.78, 0.12), rough=0.5),
    'carrier': dict(color=(0.11, 0.11, 0.12), rough=0.6),
    'plastic': dict(color=(0.038, 0.039, 0.043), rough=0.55),
    'plastic2': dict(color=(0.085, 0.088, 0.095), rough=0.45),
    'alu': dict(color=(0.62, 0.64, 0.67), rough=0.32, metal=1.0),
    'steel': dict(color=(0.42, 0.43, 0.45), rough=0.28, metal=1.0),
    'vida_siyah': dict(color=(0.006, 0.006, 0.007), rough=0.8, metal=0.0),      # siyah oksit, mat: panel / yuzgec vidalari (disaridan gorunen baslar parlamaz)
    'brass': dict(color=(0.78, 0.58, 0.22), rough=0.3, metal=1.0),
    'gold': dict(color=(0.85, 0.66, 0.25), rough=0.3, metal=1.0),
    'can': dict(color=(0.30, 0.31, 0.33), rough=0.35, metal=0.9),
    'blue_alu': dict(color=(0.05, 0.16, 0.55), rough=0.3, metal=0.9),
    'spring': dict(color=(0.85, 0.70, 0.08), rough=0.4, metal=0.3),
    'lipo': dict(color=(0.03, 0.05, 0.10), rough=0.4),
    'label': dict(color=(0.85, 0.55, 0.08), rough=0.6),
    'label_w': dict(color=(0.85, 0.85, 0.83), rough=0.6),
    'xt60': dict(color=(0.90, 0.72, 0.05), rough=0.5),
    'velcro': dict(color=(0.03, 0.03, 0.03), rough=0.95),
    'kap_siyah': dict(color=(0.012, 0.0125, 0.0135), rough=0.62),              # Zifyr kapak dili: mat siyah, koyu gri, tek kirmizi, acik gri yazi (kaplama.py)
    'kap_gri': dict(color=(0.075, 0.078, 0.084), rough=0.5),
    'kap_kirmizi': dict(color=(0.42, 0.006, 0.012), rough=0.42),
    'kap_acik': dict(color=(0.62, 0.63, 0.64), rough=0.5),
    'label_kap_acik': dict(color=(0.62, 0.63, 0.64), rough=0.5),                # yapistirma: baskiya girmez
    'label_kap_kirmizi': dict(color=(0.42, 0.006, 0.012), rough=0.42),
    'kap_film': dict(color=(0.014, 0.0145, 0.016), rough=0.38),
    'acrylic': dict(color=(0.55, 0.75, 0.85), rough=0.08, alpha=0.30),
    'nylon': dict(color=(0.88, 0.87, 0.82), rough=0.6),
    'pcb_green': dict(color=(0.02, 0.22, 0.09), rough=0.45),
    'pcb_blue': dict(color=(0.03, 0.10, 0.40), rough=0.45),
    'pcb_purple': dict(color=(0.22, 0.05, 0.32), rough=0.45),
    'pcb_black': dict(color=(0.02, 0.02, 0.025), rough=0.45),
    'pcb_red': dict(color=(0.45, 0.04, 0.04), rough=0.45),
    'chip': dict(color=(0.015, 0.015, 0.018), rough=0.35),
    'silver': dict(color=(0.75, 0.76, 0.78), rough=0.25, metal=1.0),
    'term_green': dict(color=(0.10, 0.45, 0.16), rough=0.5),
    'jst': dict(color=(0.90, 0.89, 0.84), rough=0.5),
    'hdr_y': dict(color=(0.85, 0.70, 0.08), rough=0.5),
    'hdr_r': dict(color=(0.65, 0.05, 0.05), rough=0.5),
    'cap': dict(color=(0.05, 0.07, 0.20), rough=0.4),
    'ceramic': dict(color=(0.78, 0.72, 0.60), rough=0.6),
    'fuse': dict(color=(0.80, 0.25, 0.10), rough=0.3),
    'lens': dict(color=(0.004, 0.004, 0.006), rough=0.12, metal=0.8),
    'mesh': dict(color=(0.55, 0.56, 0.58), rough=0.5, metal=0.9),
    'cone': dict(color=(0.03, 0.03, 0.035), rough=0.8),
    'w_black': dict(color=(0.01, 0.01, 0.012), rough=0.6),
}
for _k, (_c, _r) in WIRE.items():
    MATDEF['w_' + _k] = dict(color=_wire_rgb(_c), rough=0.5, emit=_wire_rgb(_c), emit_strength=0.35)


def mat(name):
    m = bpy.data.materials.get("mat_" + name)
    if m is not None and m.library is None:
        return m
    d = MATDEF[name]
    m = bpy.data.materials.new("mat_" + name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    color = d['color']
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = d.get('rough', 0.5)
    b.inputs["Metallic"].default_value = d.get('metal', 0.0)
    if d.get('emit') is not None:
        b.inputs["Emission Color"].default_value = (*d['emit'], 1.0)
        b.inputs["Emission Strength"].default_value = d.get('emit_strength', 1.0)
    alpha = d.get('alpha', 1.0)
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
    m.diffuse_color = (*color, alpha)
    return m


def disari(ob, mm):
    """Parca kabugun DISINDA gorunmek uzere tasarlandi: en cok bu kadar mm (1000 = sinirsiz: kabugun kendisi gibi bir dis yuz).
    sozlesme_test'in kabuk tasma denetimi bu ozelligi okur; isaretsiz her parca icin sinir 0,1 mm."""
    ob['disari_mm'] = float(mm)
    return ob


class G:
    """Parca kurucu: kutu / silindir / cubuk / prizma ilkelleri, malzeme yuvalariyla tek nesne."""

    def __init__(self, name, coll=None, M=None):
        self.name = name
        self.bm = bmesh.new()
        self.mats = []
        self.M = M if M is not None else Matrix.Identity(4)
        self.coll = coll

    def mi(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def w(self, p):
        return self.M @ Vector(p)

    def _paint(self, verts, m):
        i = self.mi(m)
        fs = set()
        for v in verts:
            fs.update(v.link_faces)
        for f in fs:
            f.material_index = i
        return fs

    def box(self, c, size, m, rot=None):
        Mx = self.M @ Matrix.Translation(Vector(c))
        if rot is not None:
            Mx = Mx @ rot.to_4x4()
        Mx = Mx @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=Mx)
        self._paint(r['verts'], m)

    def cyl(self, c, r, h, m, d=(0, 0, 1), seg=16, r2=None):
        d = Vector(d).normalized()
        R = Z.rotation_difference(d).to_matrix().to_4x4()
        Mx = self.M @ Matrix.Translation(Vector(c)) @ R
        ret = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r,
                                    radius2=r if r2 is None else r2, depth=h, matrix=Mx)
        fs = self._paint(ret['verts'], m)
        if seg >= 10:
            for f in fs:
                if len(f.verts) == 4:
                    f.smooth = True
                else:
                    for e in f.edges:
                        e.smooth = False

    def rod(self, p0, p1, r, m, seg=12, r2=None):
        p0, p1 = Vector(p0), Vector(p1)
        self.cyl((p0 + p1) / 2, r, (p1 - p0).length, m, d=(p1 - p0), seg=seg, r2=r2)

    def bar(self, p0, p1, w, h, m):
        """p0->p1 boyunca dikdortgen kesitli cubuk (w: yana, h: yukari)."""
        p0, p1 = Vector(p0), Vector(p1)
        d = (p1 - p0)
        L = d.length
        d.normalize()
        side = d.cross(Z)
        if side.length < 1e-6:
            side = X.copy()
        side.normalize()
        up = side.cross(d)
        R = Matrix((side, d, up)).transposed()
        self.box((p0 + p1) / 2, (w, L, h), m, rot=R)

    def prism(self, pts, z0, z1, m, plane='xy'):
        """pts: 2B cokgen. plane 'xy' -> z boyunca, 'xz' -> y boyunca, 'yz' -> x boyunca uzatilir."""
        def mk(a, b, h):
            if plane == 'xy':
                return Vector((a, b, h))
            if plane == 'xz':
                return Vector((a, h, b))
            return Vector((h, a, b))
        self.loft([mk(a, b, z0) for a, b in pts], [mk(a, b, z1) for a, b in pts], m)

    def poly(self, pts3, n, t0, t1, m):
        """3B duzlemsel cokgeni normali boyunca t0..t1 arasi kalinlastir."""
        self.loft([p + n * t0 for p in pts3], [p + n * t1 for p in pts3], m)

    def loft(self, a, b, m, yumusak=False):
        lo = [self.bm.verts.new(self.M @ p) for p in a]
        hi = [self.bm.verts.new(self.M @ p) for p in b]
        fs = [self.bm.faces.new(lo), self.bm.faces.new(hi)]
        k = len(a)
        for i in range(k):
            fs.append(self.bm.faces.new((lo[i], lo[(i + 1) % k], hi[(i + 1) % k], hi[i])))
            fs[-1].smooth = yumusak
        if yumusak:
            for e in (*fs[0].edges, *fs[1].edges):
                e.smooth = False
        i = self.mi(m)
        for f in fs:
            f.material_index = i

    def done(self):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(mat(m))
        ob = bpy.data.objects.new(self.name, me)
        (self.coll or bpy.context.scene.collection).objects.link(ob)
        return ob


def frame(origin, xdir, ydir):
    """Yerel eksen takimi: X = xdir, Y = ydir (dik hale getirilir), Z = X x Y."""
    xa = Vector(xdir).normalized()
    ya = Vector(ydir)
    ya = (ya - xa * ya.dot(xa)).normalized()
    za = xa.cross(ya)
    M = Matrix((xa, ya, za)).transposed().to_4x4()
    M.translation = Vector(origin)
    return M


MATDEF.update({
    'reserve': dict(color=(0.95, 0.55, 0.05), rough=0.5, emit=(1.0, 0.55, 0.05), emit_strength=0.8),   # bos yer cercevesi
    'channel': dict(color=(0.16, 0.17, 0.19), rough=0.7),                                             # kablo kanali izi
    'carbon': dict(color=(0.02, 0.02, 0.022), rough=0.3, metal=0.2),
    'red_alu': dict(color=(0.55, 0.03, 0.03), rough=0.3, metal=0.9),
    'opal': dict(color=(0.55, 0.56, 0.58), rough=0.35),
    'ir_glass': dict(color=(0.03, 0.005, 0.01), rough=0.05, metal=0.3),
    'laser': dict(color=(0.6, 0.02, 0.02), rough=0.2, emit=(1.0, 0.03, 0.02), emit_strength=20.0),
    'petg_frame': dict(color=(0.20, 0.21, 0.23), rough=0.55),                                        # iskelet baski dugumleri / kirisler
    'tpu': dict(color=(0.75, 0.30, 0.04), rough=0.8),                                               # TPU conta, rakor (turuncu: cizimde okunur)
    'filter': dict(color=(0.45, 0.47, 0.40), rough=0.95),
    'duct': dict(color=(0.10, 0.22, 0.34), rough=0.6),
    'screen': dict(color=(0.01, 0.02, 0.03), rough=0.15, emit=(0.15, 0.85, 0.55), emit_strength=1.6),
    'led_green': dict(color=(0.05, 0.5, 0.1), rough=0.3, emit=(0.1, 1.0, 0.25), emit_strength=6.0),
    'pcb_zone': dict(color=(0.02, 0.16, 0.22), rough=0.45),
})

# ----------------------------------------------------------------------------
# Govde dis yuzeyi (v2 kesit mantigi, 1:8 sasiye gore; gercek cm)
# ----------------------------------------------------------------------------
# Kesit noktalari (sag yari, +X): C sirt ortasi, P sirt platosu kenari, S omuz, F camurluk ust dis kenari,
# B kusak, R yan panel alti, G esik ustu, U esik alti (govde alt kenari; taban acik)
ZC = [(0.00, (6.67,)), (8.51, (11.03,)), (12.60, (11.78,)), (15.60, (12.00,)), (27.99, (13.43,)),
      (33.80, (13.80,)), (51.35, (11.40,)), (53.90, (10.43,))]
PW = [(0.00, (2.36,)), (12.60, (4.04,)), (27.99, (5.05,)), (33.80, (4.88,)), (51.35, (2.53,)), (53.90, (2.19,))]
SK = [(8.51, (8.93, 11.90)), (12.60, (9.77, 12.15)), (15.60, (9.77, 12.05)), (19.05, (9.43, 11.32)),
      (21.02, (9.43, 11.25)), (27.99, (10.10, 11.48)), (33.80, (10.27, 11.62)), (35.31, (10.10, 11.70)),
      (38.45, (9.77, 11.70)), (45.50, (9.77, 12.26)), (51.35, (6.06, 11.03))]
FK = [(8.51, (15.45, 12.11)), (12.60, (15.70, 12.22)), (15.60, (15.70, 12.11)), (19.05, (14.95, 10.57)),
      (21.02, (12.63, 10.43)), (35.31, (12.63, 10.73)), (38.45, (14.60, 11.18)), (45.50, (15.85, 12.33)),
      (51.35, (14.90, 11.25))]
BK = [(8.51, (16.20, 9.68)), (12.60, (16.30, 10.43)), (15.60, (16.30, 9.98)), (19.05, (16.10, 8.78)),
      (21.02, (13.47, 7.35)), (35.31, (13.47, 8.55)), (38.45, (16.05, 9.23)), (45.50, (16.35, 10.43)),
      (51.35, (16.10, 10.28))]
RK = [(8.51, (16.20, 2.92)), (19.05, (16.20, 2.92)), (21.02, (13.05, 3.75)), (35.31, (13.05, 3.75)),
      (38.45, (15.50, 3.52)), (45.50, (15.85, 3.83)), (51.35, (15.70, 4.42))]
GK = [(8.51, (16.20, 2.55)), (19.05, (16.20, 2.55)), (21.02, (14.15, 3.23)), (35.31, (14.15, 3.23)),
      (38.45, (15.70, 2.55)), (45.50, (15.95, 2.55)), (51.35, (15.80, 3.23))]
UK = [(8.51, (15.70,)), (19.05, (15.70,)), (21.02, (13.56,)), (35.31, (13.56,)), (38.45, (15.30,)),
      (45.50, (15.50,)), (51.35, (15.30,))]
RING_S = [8.51, 12.60, 15.60, 19.05, 21.02, 27.99, 33.80, 35.31, 38.45, 45.50, 51.35]
WAIST_S = (21.02, 35.31)     # bel bolgesi (yan panel duz)
S_END = 51.35                # son kesit; kuyruk bundan sonra


def hood_z(x, s):
    """Sirt platosu uzerinde z (|x| <= plato genisligi)."""
    return lerp_keys(ZC, s)[0] - CROWN * abs(x)


def hood_pt(x, s):
    return P(x, s, hood_z(x, s))


def side_x(z, s):
    """Yan panel (B-R faseti) uzerinde x."""
    bx, bz = lerp_keys(BK, s)
    rx, rz = lerp_keys(RK, s)
    return rx + (z - rz) / (bz - rz) * (bx - rx)


def fb_pt(s, t, sgn=1):
    """Kusak pahi (F-B faseti) uzerinde nokta: t = 0 camurluk kenari, 1 kusak."""
    fx, fz = lerp_keys(FK, s)
    bx, bz = lerp_keys(BK, s)
    return P(sgn * (fx + (bx - fx) * t), s, fz + (bz - fz) * t)


def ring(s):
    zc = lerp_keys(ZC, s)[0]
    pw = lerp_keys(PW, s)[0]
    sx, sz = lerp_keys(SK, s)
    fx, fz = lerp_keys(FK, s)
    bx, bz = lerp_keys(BK, s)
    rx, rz = lerp_keys(RK, s)
    gx, gz = lerp_keys(GK, s)
    ux = lerp_keys(UK, s)[0]
    return [P(0, s, zc), P(pw, s, zc - CROWN * pw), P(sx, s, sz), P(fx, s, fz), P(bx, s, bz),
            P(rx, s, rz), P(gx, s, gz), P(ux, s, FLOOR_Z)]


# burun on yuzu, ustten alta: T-BD V isik bandi, BD-MI kamera cami bandi, MI-SP sensor bandi
# (sonar gozleri, ustte hava girisi isik cizgisi), SP-FL etek. Sutunlar: 0 orta, 1 duz orta faset kenari,
# 2-3 V kanadi, 4 kose pahi sonu.
NOSE_T = [P(0.00, 0.00, 6.67), P(2.36, 0.00, 6.544), P(6.06, 1.59, 6.78), P(10.44, 3.47, 7.05), P(15.95, 6.46, 8.10)]
NOSE_BD = [P(0.00, 0.06, 6.04), P(2.36, 0.06, 5.914), P(6.06, 1.65, 6.15), P(10.44, 3.53, 6.42), P(15.95, 6.41, 7.47)]
NOSE_MI = [P(0.00, 0.19, 4.50), P(3.96, 0.19, 4.50), P(6.57, 1.55, 4.58), P(12.04, 4.44, 4.73), P(15.95, 6.41, 5.10)]
NOSE_SP = [P(0.00, 0.03, 1.61), P(3.99, 0.03, 1.61), P(6.60, 1.39, 1.68), P(12.07, 4.28, 1.83), P(15.95, 6.46, 3.08)]
NOSE_G = P(15.95, 6.46, 2.62)
# etek kisa: sonar tunellerinin alti acik kalir
NOSE_FL = [P(0.00, 0.22, FLOOR_Z), P(3.99, 0.22, FLOOR_Z), P(6.65, 1.61, FLOOR_Z), P(12.12, 4.50, FLOOR_Z)]

TAIL_S = 53.90
_r_end = ring(S_END)


def _corner(z):
    b_, r_ = _r_end[4], _r_end[5]
    k = (b_.z - z) / (b_.z - r_.z)
    q = b_ + (r_ - b_) * k
    return Vector((q.x, q.y + 0.04, q.z))


# kuyruk: T-BD stop bandi rafi, ST-MI iceri cekik ikinci duzlem (ustte park kamerasi cami, altta sonar gozleri),
# MI-DF tampon dudagi
TAIL_T = [P(0.00, TAIL_S, 10.43), P(2.19, TAIL_S, 10.31), P(5.39, TAIL_S, 10.19), P(13.14, TAIL_S, 10.01), _r_end[4]]
TAIL_BD = [P(0.00, TAIL_S - .04, 9.60), P(2.19, TAIL_S - .04, 9.48), P(5.39, TAIL_S - .04, 9.36),
           P(13.14, TAIL_S - .04, 9.18), _corner(9.30)]
TAIL_ST = [P(0.00, 53.12, 9.15), P(2.19, 53.12, 9.15), P(5.39, 53.12, 9.15), P(12.29, 53.12, 8.97), _corner(9.00)]
TAIL_MI = [P(0.00, 53.19, 4.73), P(2.19, 53.19, 4.73), P(5.39, 53.19, 4.73), P(12.29, 53.19, 4.73), _corner(4.73)]
TAIL_DF = [P(0.00, 53.55, 3.98), P(2.36, 53.55, 3.98), P(5.73, 53.55, 3.98), P(12.80, 53.55, 3.98), _r_end[5]]
TAIL_G = _r_end[6]
TAIL_FL = [P(0.00, 51.49, FLOOR_Z), P(2.69, 51.49, FLOOR_Z), P(6.40, 51.49, FLOOR_Z), P(12.97, 51.77, FLOOR_Z)]


def build_surface():
    """Dis yuzey: iki yani da iceren, tabani acik, ucgenlenmis bmesh (normaller disari)."""
    mb = MB()
    rings = [ring(s) for s in RING_S]
    nose_ring = NOSE_T[:4] + [NOSE_T[4], NOSE_SP[4], NOSE_G, NOSE_FL[3]]
    tail_ring = TAIL_T[:4] + [TAIL_T[4], TAIL_DF[4], TAIL_G, TAIL_FL[3]]
    allr = [nose_ring] + rings + [tail_ring]
    n = len(allr)
    for i in range(n - 1):
        a, b = allr[i], allr[i + 1]
        for j in range(7):
            if i == 0 and j == 4:
                col = [NOSE_T[4], NOSE_BD[4], NOSE_MI[4], NOSE_SP[4]]
                for k in range(3):
                    mb.f(b[4], col[k], col[k + 1])
                mb.f(b[4], col[3], b[5])
                continue
            if i == n - 2 and j == 4:
                col = [TAIL_T[4], TAIL_BD[4], TAIL_ST[4], TAIL_MI[4], TAIL_DF[4]]
                for k in range(4):
                    mb.f(a[4], col[k + 1], col[k])
                mb.f(a[4], a[5], col[4])
                continue
            mb.f(a[j], a[j + 1], b[j + 1], b[j])
    rows = [NOSE_T, NOSE_BD, NOSE_MI, NOSE_SP]
    for r0, r1 in zip(rows, rows[1:]):
        for c in range(4):
            mb.f(r0[c], r0[c + 1], r1[c + 1], r1[c])
    for c in range(3):
        mb.f(NOSE_SP[c], NOSE_SP[c + 1], NOSE_FL[c + 1], NOSE_FL[c])
    mb.f(NOSE_SP[3], NOSE_SP[4], NOSE_G, NOSE_FL[3])
    rows = [TAIL_T, TAIL_BD, TAIL_ST, TAIL_MI, TAIL_DF]
    for r0, r1 in zip(rows, rows[1:]):
        for c in range(4):
            mb.f(r0[c], r0[c + 1], r1[c + 1], r1[c])
    for c in range(3):
        mb.f(TAIL_DF[c], TAIL_DF[c + 1], TAIL_FL[c + 1], TAIL_FL[c])
    mb.f(TAIL_DF[3], TAIL_DF[4], TAIL_G, TAIL_FL[3])
    for ids in list(mb.faces):
        mb.f(*[mx(mb.verts[i]) for i in reversed(ids)])
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in mb.verts]
    for ids in mb.faces:
        try:
            bm.faces.new([vs[i] for i in ids])
        except ValueError:
            pass
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    top = max(bm.faces, key=lambda f: f.calc_center_median().z)
    if top.normal.z < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.normal_update()
    open_e = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    bad_e = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    print("SURFACE: verts %d tris %d  acik kenar (alt kenar) %d  hatali kenar %d"
          % (len(bm.verts), len(bm.faces), open_e, bad_e))
    return bm


def bvh_of(bm):
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    return BVHTree.FromBMesh(bm)


# ----------------------------------------------------------------------------
# Hareketli parcalar (eklentiler.md A1-A5; kontrol-sozlesmesi.md). Pivotlar gercek mentese/mil konumlari.
# ----------------------------------------------------------------------------
MECH = dict(
    # A1 yuzgec (v2 bicimi: camurluktan yukselen fasetli kama, govdeye kesintisiz baglanir). Eksenin (sp) onu sabit ve
    # govdenin parcasi; arkasi enine eksen etrafinda doner: fin 0 = park (ust kenar ~7 derece), 1 = en yuksek hiz
    # (~14 derece = kurulum pozu, ust kenar bastan uca duz). Ust kenar 8 derece iceri yatik (v2'deki gibi).
    # Birlesim (2026-12-27): kaide dolu ve arka yuzu duz; ortasindan cikan dil bos bicagin icinde mili tasir (dayanim: tools/yuzgec_test.py).
    # Bicagin burnu kaideye hicbir pozda girmez: iki uc pozda birden kesilir, en dar yerde 0,3 mm (tools/yuzgec_test.py). Mil disaridan gorunmez.
    fin=dict(hx=13.2, s0=41.5, sp=47.9, zA=11.72, zK=13.26, piv_z=12.45, piv_s=48.15, park_deg=7.0, lean=8.0, gap=0.04,
             w=0.95, sM=51.7, wM=1.0, D=(53.4, 0.10), N=(54.9, 13.35), inset=0.04, nose=0.05,
             # mafsal: kaideden cikan dil (dolu et) bos bicagin icinde mili tasir; dil r / hw: goz yaricapi ve yari en, mil r / kor: yaricap ve bicagin dis yaninda
             # delinmeyen et. derz: bicagin burnu ile kaidenin dolu arka yuzu arasi, en yakin pozda
             dil=dict(r=.16, hw=.16, s0=47.40, z0=12.02), mil=dict(r=.06, kor=.045), derz=0.03,
             yarik=dict(on=.17, ar=.17, z=-.11, x=12.95),   # cekirdekteki pim yarigi: pimin iki pozunun onunde / arkasinda ve altinda pay; x: servoda ic yanin acildigi yer
             pin=(12.72, 51.45, 12.05),                 # donen kabugun icindeki itme pimi (x, s, z) - fin = 1 pozu
             hole=(13.15, 51.45), hole_hw=0.32, hole_hs=0.50, riser=(13.15, 51.6), core_s=49.0),         # kaide icine cikan LED kablosu deligi (x, s), yari kenar
    # A2 hava freni: kuyruk guverte paneli, on kenarindan menteseli
    airbrake=dict(s=(45.6, 51.2), hw=7.75, angle=50.0),
    # A3 burun kalkani: on kamera caminin arkasinda dusey kizak
    shield=dict(travel=0.93),
    steer_soft=24.0,
    # Servis kapaklari (2026-12-21 karari). Hepsi "sanal eksenli" gizli menteseyle doner: eksen dis yuzeydeki derz
    # cizgisinin en yuksek noktasindadir, kapagin altindaki yay bicimli dil iskeletteki yay yuvasinda kayar. Eksen
    # derzin ustunde oldugu icin kapak kenari donerken komsusundan uzaklasir (derz acilir, sikismaz); disarida mentese yok.
    hood_nose=dict(s=15.9, angle=55.0),           # burun on kaputu: arka kenarindan menteseli, onu kalkar
    service_v=dict(s=33.8, hood=62.0, deck=62.0),   # orta kaput + guverte: ortak enine eksen, V bicimi acilir
    rear_service=dict(angle=92.0),                # arka servis kapagi: alt kenarindan menteseli, asagi / geriye yatar
    charge_flap=dict(s=(51.2, 52.56), hw=2.19, angle=105.0),    # 2026-12-22: derzler mevcut cizgilerde (on = hava freni arka kenari, yan = x 2,19 faset cizgisi, arka = stop bandi)
    #   # sarj kapagi: hava freninin hemen arkasi, on kenarindan menteseli
)


FIN_T = (57.6, TOP_Z)                             # yuzgec ucu (s, z)


def fin_x(z):
    """Ust kenarin iceri yatikligi: z yukseldikce x azalir (sol taraf icin)."""
    f = MECH['fin']
    return f['hx'] - max(0.0, z - 11.8) * math.tan(math.radians(f['lean']))


def fin_pivot(sgn=1):
    """Donen arka kismin enine ekseni (kesitin orta yuksekliginde; servo, mil ve kablo kabugun icinde kalir)."""
    f = MECH['fin']
    return P(sgn * fin_x(f['piv_z']), f['piv_s'], f['piv_z'])


def fin_pivot_axis(sgn=1):
    return X.copy()


def fin_max_angle():
    """fin = 1 (kurulum) pozunda donen kismin ust kenar egimi [rad]."""
    f = MECH['fin']
    return math.atan2(FIN_T[1] - f['zK'], FIN_T[0] - (f['sp'] + f['gap']))


def fin_fold_angle():
    """fin 1 -> 0 arasinda arka kismin asagi donusu [rad]: park pozunda ust kenar yataydan park_deg yukarida kalir."""
    return fin_max_angle() - math.radians(MECH['fin']['park_deg'])


def fin_rot(sgn, ang):
    """Eksen etrafinda donus matrisi (+ = arka uc yukari)."""
    pv = fin_pivot(sgn)
    return Matrix.Translation(pv) @ Matrix.Rotation(ang, 4, 'X') @ Matrix.Translation(-pv)


def fin_kilit(sgn):
    """Sabit yuzgecin kilit vidasi: cekirdek yariginin tabaninda (pim parkta), eksen dusey."""
    f = MECH['fin']
    pk = fin_rot(sgn, -fin_fold_angle()) @ P(sgn * f['pin'][0], f['pin'][1], f['pin'][2])
    return Vector((sgn * 13.1, (pk.y + P(0, f['pin'][1], 0).y) / 2, pk.z + f['yarik']['z']))


def fin_top(side):
    """Ust kenar noktalari (kurulum = fin 1 pozu): dict(A, K sabit kisim; P, T donen kisim) -> (dis, ic) ciftleri."""
    f = MECH['fin']
    sgn = 1 if side == 'L' else -1

    def pair(s, z, h):
        x = fin_x(z)
        return P(sgn * (x + h), s, z), P(sgn * (x - h), s, z)
    return dict(A=pair(f['s0'], f['zA'], 0.06), K=pair(f['sp'], f['zK'], 0.09),
                P=pair(f['sp'] + f['gap'], f['zK'], 0.09), T=pair(FIN_T[0], FIN_T[1], 0.07))


def fin_led_quads(side):
    """Ust kenar seritleri: [(dortgen, n, hareketli)]. On kisim seridi sabit, arka kisim seridi kabukla doner."""
    t = fin_top(side)
    out = []
    # iki serit derzde uc uca dayanir (aralik = MECH fin gap); piksel sayisi 6 + 15 kalsin diye bicak seridi uctan 3.5 mm once biter
    for a, b, u0, u1, mov in (('A', 'K', 0.42, 1.0, False), ('P', 'T', 0.0, 0.965, True)):
        top = [t[a][0], t[b][0], t[b][1], t[a][1]]
        out.append((sub(top, u0, u1, -0.08, 1.08), qnormal(top, UP), mov))
    return out


def fin_serit(q, mov):
    """Yuzgec ust kenarinda DIK duran seridin ekseni: (a, b, yan yon). q: fin_led_quads dortgeni."""
    a, b, _w = slot_axis(q)
    d, h = (b - a).normalized(), LED_PX['fin'][mov] * LED_ADIM
    a = a + d * (.02 if mov else ((b - a).length - h) / 2)
    return a, a + d * h, qnormal(q, UP).cross(d).normalized()


HINGE_UP = 0.12


def airbrake_pivot():
    a = MECH['airbrake']
    return P(0, a['s'][0], hood_z(0, a['s'][0]) + HINGE_UP)       # mentese ekseni yuzeyin ustunde: kenar komsuya girmez


# ----------------------------------------------------------------------------
# Isik yariklari, camlar, sensor gozleri, servis acikliklari: govde bunlari keser, isiklar doldurur
# ----------------------------------------------------------------------------
TRAY_DEPTH = 1.05      # LED cebi derinligi (dis yuzeyden); arkasi kapak = serit tasiyici
COB_W = 0.27           # COB serit genisligi (RGB-27-5V-160D: 2,7 mm, 160 px/m)
# Serit yalniz 12,5 mm'de bir (2 piksel) kesilir: her parca CIFT piksel. seg -> piksel (hood_arm: onden arkaya kol basina).
# tail_center tek kollu 21: iki kol tek 42 piksellik serittir. ZONE_M karti en cok 128 piksel surer: kaput 56 + yanlar 2 x (3 x 6 + 18).
LED_PX = dict(v_center=8, v_wing=14, v_chamfer=8, intake=6, hood_arm=(4, 6, 6, 6, 6), gill=6, sill=18, fin=(6, 14), tail_center=21, tail_chamfer=4)
F_CENTER_LOW = [mx(NOSE_MI[1]), NOSE_MI[1], NOSE_SP[1], mx(NOSE_SP[1])]
F_WING_LOW = [NOSE_MI[1], NOSE_MI[3], NOSE_SP[3], NOSE_SP[1]]
F_GLASS = [mx(NOSE_BD[1]), NOSE_BD[1], NOSE_MI[1], mx(NOSE_MI[1])]
T_PLANE = [mx(TAIL_ST[2]), TAIL_ST[2], TAIL_MI[2], mx(TAIL_MI[2])]
HOOD_SLOTS = dict(n=5, s0=17.4, pitch=2.15, xw0=2.5, dxw=0.30, sweep=0.52, w=0.36)
GILLS = dict(n=3, s0=22.6, pitch=2.3, zb=4.35, gw=1.0, slant=0.42)
SILL = dict(s=(21.9, 34.5))
GRILLE = dict(s=(30.0, 33.4), x0=2.7, pitch=0.62, w=0.26, n=3)     # sag: hoparlor, sol: fan
LIDAR = dict(s=30.4, r=1.9)                                         # D2 LiDAR yeri (tavanda, plato tepesinde)


def led_slots():
    """Her yarik: name (nesne), quad (dis yuzeyde gorunen ince cizgi), n, mat, chain, kind, depth, bias, seg.
    kind 'face': 2,7 mm serit kabuga paralel, yarigin arkasindaki cepte (ic genislik yarik + 2 mm, dis gorunen 3-4.5 mm).
    kind 'top' : yarigin arkasinda cep icin yer yok (burun ucu, kuyruk rafi); serit ust kabugun ic yuzune yapisir,
                 L kesitli opal isik kilavuzu isigi yariga tasir.
    bias: cebin yariga gore hangi yana buyuyecegi (+1 yukari, -1 asagi, 0 ortali).
    seg/side/idx: piksel sayimi ve zone/pos oznitelikleri icin (side: sol = -1, sag = +1, orta = 0)."""
    T, BD = NOSE_T, NOSE_BD
    out = []

    def add(name, quad, hint, m, chain, mirror=None, n=None, depth=TRAY_DEPTH, kind='face', bias=0, seg='', idx=0,
            side=0, gizli=False):
        nn = n if n is not None else qnormal(quad, hint)
        px = LED_PX[seg][idx] if isinstance(LED_PX[seg], tuple) else LED_PX[seg]
        d = dict(name=name, quad=list(quad), n=nn, mat=m, chain=chain, strip=COB_W, depth=depth, kind=kind, bias=bias,
                 seg=seg, idx=idx, side=side if not mirror else -1, gizli=gizli, px=px)
        out.append(d)
        if mirror:
            out.append(dict(d, name=mirror, quad=mxq(quad), n=mx(nn), side=1))

    # zincir 0 (on): V bandi. Orta fasetin arkasinda kamera ve kalkan var -> 'top'; kanatlar ve pahlar asagi buyuyen cep.
    add('led_v', sub([mx(T[1]), T[1], BD[1], mx(BD[1])], 0, 1, .22, .78), FWD, 'white', 0, kind='top', seg='v_center')
    add('led_v', sub([T[1], T[3], BD[3], BD[1]], 0, 1, .22, .78), FWD, 'white', 0, mirror='led_v', bias=-1, depth=0.8,
        seg='v_wing')
    # kose pahi cebi sig ve kisa: arkasinda on teker var
    add('led_v', sub([T[3], T[4], BD[4], BD[3]], 0, .80, .22, .78), FWD + OUTX, 'white', 0, mirror='led_v', bias=-1,
        depth=0.62, seg='v_chamfer')
    # zincir 1 (kaput): 5 V yarigi, her biri iki kol; sig cep (altinda Pi + baglanti karti var)
    H = HOOD_SLOTS
    for i in range(H['n']):
        sa = H['s0'] + H['pitch'] * i
        xw = H['xw0'] + H['dxw'] * i
        sw, w = H['sweep'] * xw, H['w']
        q = [hood_pt(0, sa), hood_pt(xw, sa + sw), hood_pt(xw, sa + sw + w), hood_pt(0, sa + w)]
        add('led_hood', q, UP, 'white', 1, mirror='led_hood', depth=0.62, seg='hood_arm', idx=i)
    # zincir 2 (yanlar): 3 solungac, esik, yuzgec (yuzgec seridi yarik degil, ust kenara oturur)
    Gl = GILLS
    zb, gw = Gl['zb'], Gl['gw']
    for i in range(Gl['n']):
        s0 = Gl['s0'] + Gl['pitch'] * i
        zt = lerp_keys(BK, s0 + 2.0)[1] - 0.55
        ln = Gl['slant'] * (zt - zb)
        q = [P(side_x(zb, s0), s0, zb), P(side_x(zb, s0), s0 + gw, zb),
             P(side_x(zt, s0 + ln), s0 + gw + ln, zt), P(side_x(zt, s0 + ln), s0 + ln, zt)]
        add('led_gill_L', sub(q, .32, .68, 0, 1), OUTX, 'white_dim', 2, mirror='led_gill_R', seg='gill', idx=i)
    g_, u_ = lerp_keys(GK, 28.0), lerp_keys(UK, 28.0)
    q = [P(g_[0], SILL['s'][0], g_[1]), P(g_[0], SILL['s'][1], g_[1]), P(u_[0], SILL['s'][1], FLOOR_Z),
         P(u_[0], SILL['s'][0], FLOOR_Z)]
    add('led_sill_L', sub(q, 0, 1, .36, .60), OUTX, 'red', 2, mirror='led_sill_R', seg='sill')
    # zincir 3 (arka): stop bandi orta + pahlar ('top': serit kuyruk rafinin altinda) 
    T2, BD2 = TAIL_T, TAIL_BD
    for c in range(3):
        u1 = 0.99 if c == 2 else 1.0
        add('led_tail', sub([T2[c + 1], T2[c], BD2[c], BD2[c + 1]], 1 - u1, 1, .28, .76), BACK, 'red', 3,
            mirror='led_tail', n=BACK.copy(), kind='top', seg='tail_center', idx=c)
    add('led_tail', sub([T2[4], T2[3], BD2[3], BD2[4]], .45, 1.0, .28, .76), BACK + OUTX, 'red', 3, mirror='led_tail',
        kind='top', seg='tail_chamfer')
    # kose ucgeninin kabugun altinda kalan 4 pikseli 2026-12-23'te kalkti (tail_tri [0, 0]): 1'er piksellik parca kesilemiyor
    return out


def tray_geom(slot):
    """'face' cebi: inner = difuzor tablasi / serit boslugu (yarik + 2 mm), outer = cep duvari disi, strip = COB PCB'si."""
    q, n, sw = slot['quad'], slot['n'], slot['strip']
    k = len(q)
    if k == 4:
        L = [(q[(i + 1) % 4] - q[i]).length for i in range(4)]
        long_first = (L[0] + L[2]) >= (L[1] + L[3])
        longs = [i for i in range(4) if (i % 2 == 0) == long_first]
        width = (L[1] + L[3]) / 2 if long_first else (L[0] + L[2]) / 2
        total = max(0.2, sw + 0.10 - width)
        zmid = {i: (q[i].z + q[(i + 1) % 4].z) / 2 for i in longs}
        hi = max(longs, key=lambda i: zmid[i])
        g = {i: total / 2 for i in longs}
        if slot.get('bias'):
            for i in longs:
                up = (i == hi)
                g[i] = (total - 0.05) if up == (slot['bias'] > 0) else 0.05
        # serit cift piksellik parca: yariktan uzunsa cep iki uctan kabugun altina uzar (disaridan gorunmez)
        boy = slot_axis(q)
        tas = (slot['px'] * LED_ADIM - (boy[1] - boy[0]).length) / 2
        uc = max(0.12, tas + 0.07)
        d_in = [g.get(i, uc) for i in range(4)]
        yan = {i: g[i] - (width + sum(g.values()) - sw) / 2 for i in longs}            # serit cebin ortasinda, gercek genisliginde
        d_st = [yan.get(i, tas) for i in range(4)]
    else:
        width = 0.5
        d_in = [0.12] * k
        d_st = [-0.05] * k
    inner = off_poly(q, n, d_in)
    outer = off_poly(q, n, [d + 0.12 for d in d_in])
    strip = off_poly(q, n, d_st)
    return dict(inner=inner, outer=outer, strip=strip, width=width)


def slot_axis(q):
    """Yarik boyunca orta cizgi (a, b) ve gorunen genislik."""
    k = len(q)
    if k == 4:
        L = [(q[(i + 1) % 4] - q[i]).length for i in range(4)]
        if (L[0] + L[2]) >= (L[1] + L[3]):
            return (q[0] + q[3]) / 2, (q[1] + q[2]) / 2, (L[1] + L[3]) / 2
        return (q[0] + q[1]) / 2, (q[3] + q[2]) / 2, (L[0] + L[2]) / 2
    return (q[0] + q[1]) / 2, q[2], 0.35


def top_strip(slot, bvh):
    """'top' yarigi icin serit dortgeni: yarigin arkasinda, ust kabugun ic yuzune yapisik 2,7 mm."""
    q, n = slot['quad'], slot['n']
    if slot['seg'] != 'tail_center':                 # serit cift piksel boyunda, yarigin ortasinda (orta stop bandi tek serit: bolunmez)
        a, b, _w = slot_axis(q)
        k = slot['px'] * LED_ADIM / (b - a).length
        m = (a + b) / 2
        d_ = (b - a).normalized()
        q = [p + d_ * ((p - m).dot(d_) * (k - 1)) for p in q]
    hi = sorted(range(4), key=lambda i: -q[i].z)[:2]
    pts = []
    for d in (0.45, 0.45 + COB_W):
        for i in hi:
            p = q[i] - n * d
            hit = bvh.ray_cast(Vector((p.x, p.y, p.z + 4.0)), -Z)        # ustten: ust kabugu bul (raf altini degil)
            z = (hit[0].z - SKIN - 0.02) if hit[0] is not None else p.z
            pts.append(Vector((p.x, p.y, z)))
    return [pts[0], pts[1], pts[3], pts[2]]


def windows():
    """Kamera camlari: quad (acilan pencere), n, kal = cam kalinligi, mercek = mercek ucunun dis yuzeyden derinligi."""
    hw = 1.75 / (2 * TAIL_ST[2].x)
    return {
        'cam_glass_front': dict(quad=sub(F_GLASS, .27, .73, .30, .88), n=qnormal(F_GLASS, FWD), off=(.3, .3, .45, .3), kal=.1, mercek=.43),     # on cam 1 mm: mercek pencereye yanassin, dusey goruse cerceve girmesin
        'cam_glass_rear': dict(quad=sub(T_PLANE, .5 - hw, .5 + hw, .03, .27), n=qnormal(T_PLANE, BACK), off=(.3, 1, .45, 1), kal=.1, mercek=.60),
    }


def cam_mandallari(ad, K):
    """Kamera cami mandal milleri: [(yan isareti, gobek ust yuzundeki nokta, cam ortasina dogru birim yon)]; eksen = -n (icten disari vidalanir: +n)."""
    w = windows()[ad]
    q, n = w['quad'], w['n']
    u, up = (q[1] - q[0]).normalized(), ((q[0] + q[1]) / 2 - (q[3] + q[2]) / 2).normalized()
    c = sum(q, Vector()) / 4 + up * K['z'] - n * (SKIN + w['kal'] + .02)
    return [(s, c + u * s * K['x'][ad], -u * s) for s in (1, -1)]


def small_windows():
    """Kucuk koyu yariklar (LED dilinde): 4 IR alici (B2), 2 yan ToF (D1), 2 yan kamera (D3), burunda IR tabancasi (B1).
    ad -> dict(quad, n, kind). kind: 'ir' / 'tof' / 'cam' (koyu cam takilir), 'hole' (acik)."""
    out = {}
    # B1 IR tabancasi + nisan LED'i: burunda sabit, orta sonar yariginin solunda ayni sirada koyu pencere (duzlem ~3 derece yukari bakar)
    out['gun'] = dict(quad=sub(F_CENTER_LOW, .822, .961, .26, .745), n=qnormal(F_CENTER_LOW, FWD), kind='ir')
    return out


SONAR_EYE = 1.3        # goz merkezleri +-1.3 cm
SONAR_RECESS = {'FC': 1.0, 'FL': 0.5, 'FR': 0.5, 'R': 0.6}   # goz yuzu dis yuzeyden bu kadar iceride (koyu yarigin dibinde)
SLOT_HW, SLOT_HH, SLOT_CH = 2.20, 0.82, 0.40       # sonar yarigi: 44 x 16.4 mm, uclari pahli
SLAT_Y, SLAT_T = 0.47, 0.09                        # iki ince cita: goz merkezinden +-4.7 mm, 0.9 mm kalin (merkez 8.5 mm acik)
EYE_DROP = 0.09        # goz merkezi yarik merkezinin bu kadar altinda (ustte isik cizgisi var)
SHROUD_D = 0.75        # koyu tunel goz yuzunun bu kadar arkasina (contaya) kadar uzanir
SONAR_V = {'FC': .50, 'FL': .50, 'R': .70}         # yarik merkezinin bant icindeki yuksekligi (0 ust, 1 alt)
SONAR_WING_U = 0.50    # kanat sonarinin kanat boyunca konumu


def in_relief(p):
    s = p.y + HL
    return any(abs(p.x) > x and a < s < b for x, (a, b) in zip(RELIEF_X, RELIEF_S))


def sonar_slots():
    """id -> dict(c yarik merkezi, n bakis yonu, u goz ekseni, w yukari, poly yarik cokgeni, eye goz hattinin merkezi)."""
    out = {}

    def mk(quad, hint, v, uc=.5):
        c = qpt(quad, uc, v)
        u = (qpt(quad, 1, v) - qpt(quad, 0, v)).normalized()
        n = qnormal(quad, hint)
        w = n.cross(u).normalized()
        if w.z < 0:
            w = -w
        a, b, ch = SLOT_HW, SLOT_HH, SLOT_CH
        loc = [(-a + ch, b), (a - ch, b), (a, b - ch), (a, -b + ch), (a - ch, -b), (-a + ch, -b), (-a, -b + ch), (-a, b - ch)]
        return dict(c=c, n=n, u=u, w=w, poly=[c + u * x + w * y for x, y in loc], eye=c - w * EYE_DROP)
    out['FC'] = mk(F_CENTER_LOW, FWD, SONAR_V['FC'])
    out['FL'] = mk(F_WING_LOW, FWD, SONAR_V['FL'], SONAR_WING_U)
    L = out['FL']
    out['FR'] = dict(c=mx(L['c']), n=mx(L['n']), u=mx(L['u']), w=mx(L['w']), poly=mxq(L['poly']), eye=mx(L['eye']))
    out['R'] = mk(T_PLANE, BACK, SONAR_V['R'])
    return out


def sonar_poses():
    return {k: (v['eye'], v['n'], v['u']) for k, v in sonar_slots().items()}


def sonar_slats():
    """Yarik icindeki ince yatay citalar: (dortgen, n). Goz merkezi hizasi acik kalir."""
    out = []
    for sid, s in sonar_slots().items():
        a = SLOT_HW - 0.02
        for sg in (1, -1):
            y = -EYE_DROP + sg * SLAT_Y
            out.append(([s['c'] + s['u'] * x + s['w'] * yy for x, yy in
                         ((-a, y + SLAT_T / 2), (a, y + SLAT_T / 2), (a, y - SLAT_T / 2), (-a, y - SLAT_T / 2))], s['n']))
    return out


def intake_bars():
    """Hava girisi isik cizgisi: on sonar yariklarinin ust kenarinda gorunen 1.1 mm opal cubuk.
    Cubuk, tunel tavanina yapisik 2,7 mm COB seridin altindaki isik kilavuzunun on kenaridir."""
    out = []
    for sid in ('FC', 'FL', 'FR'):
        s = sonar_slots()[sid]
        a, top = SLOT_HW - SLOT_CH - 0.03, SLOT_HH
        mk = lambda y0, y1: [s['c'] + s['u'] * x + s['w'] * y for x, y in ((-a, y1), (a, y1), (a, y0), (-a, y0))]
        out.append(dict(sid=sid, n=s['n'], w=s['w'], bar=mk(top - .11, top), guide=mk(top - .11, top + .005),
                        strip=[s['c'] + s['u'] * x + s['w'] * y for h in (LED_PX['intake'] * LED_ADIM / 2,)
                               for x, y in ((-h, top + .055), (h, top + .055), (h, top + .01), (-h, top + .01))]))
    return out


def service_holes():
    """Govdede acilan diger delikler: (ad, cokgen, n)."""
    out = []
    Gr = GRILLE                                     # eski sonar yariklari kapali (3. tur): park sensorleri modullerde, panelde yalniz O14.4 delik
    for sg in (1, -1):                              # hoparlor izgarasi (sag) + fan/havalandirma (sol)
        for i in range(Gr['n']):
            x = Gr['x0'] + Gr['pitch'] * i
            q = [hood_pt(sg * x, Gr['s'][0]), hood_pt(sg * (x + Gr['w']), Gr['s'][0]),
                 hood_pt(sg * (x + Gr['w']), Gr['s'][1]), hood_pt(sg * x, Gr['s'][1])]
            out.append(('grille', q, UP))
    return out


# ----------------------------------------------------------------------------
# Isik hatlari = parca ayrim cizgileri (2026-12-21): burundaki V far bandinin ve kuyruktaki stop bandinin orta cizgisi.
# Ayrim yuzeyi orta cizgiyi ve arac boyuna eksenini (s) iceren duzlem parcalaridir: z = band_z(tur, |x|).
# ----------------------------------------------------------------------------
def band_keys(kind):
    """[(|x|, z)]: bandin orta cizgisi (ust ve alt siranin ortasi), sutun sutun."""
    rows = (NOSE_T, NOSE_BD) if kind == 'F' else (TAIL_T, TAIL_BD)
    return [((a.x + b.x) / 2, (a.z + b.z) / 2) for a, b in zip(*rows)]


def band_z(kind, x):
    k = band_keys(kind)
    x = abs(x)
    if x <= k[0][0]:
        return k[0][1]
    for (x0, z0), (x1, z1) in zip(k, k[1:]):
        if x <= x1:
            return z0 + (z1 - z0) * (x - x0) / (x1 - x0)
    return k[-1][1]


TAIL_MI_Z = 4.73          # kuyruk ikinci duzleminin alt kirisimi: arka servis kapaginin mentese cizgisi


def lid_axis(name):
    """Kapak eksenleri (nokta, yon). Yon: + donus = kapak acilir (sag el kurali, rig bu yonde dondurur)."""
    if name == 'hood_nose':
        s = MECH['hood_nose']['s']
        z = max(lerp_keys(ZC, s)[0], lerp_keys(SK, s)[1], _surf_z(10.44, s)) + 0.02
        return P(0, s, z), -X                       # onu kalkar
    if name == 'hood_mid':
        s = MECH['service_v']['s']
        return P(0, s, hood_z(0, s) + 0.02), -X
    if name == 'hood_deck':
        s = MECH['service_v']['s']
        return P(0, s, hood_z(0, s) + 0.02), X       # arkasi kalkar
    if name == 'rear_service':
        return Vector((0, TAIL_MI[0].y + 0.02, TAIL_MI_Z)), -X      # ustu geriye / asagi yatar
    if name == 'charge_flap':
        s = MECH['charge_flap']['s'][0]
        return P(0, s, hood_z(0, s) + 0.03), X       # arkasi kalkar
    raise KeyError(name)


def _surf_z(x, s):
    """Omuz - camurluk faseti uzerinde z (S ile F arasi)."""
    sx, sz = lerp_keys(SK, s)
    fx, fz = lerp_keys(FK, s)
    return sz + (fz - sz) * (abs(x) - sx) / (fx - sx)


def arch_poly(key, sgn):
    a = ARCH[key]
    pts = []
    for i in range(13):
        t = math.pi * i / 12
        pts.append(Vector((sgn * WHEEL_X, a['s'] - HL + a['a'] * math.cos(t), WHEEL_R + (a['top'] - WHEEL_R) * math.sin(t))))
    pts.append(Vector((sgn * WHEEL_X, a['s'] - HL - a['a'], -1.0)))
    pts.append(Vector((sgn * WHEEL_X, a['s'] - HL + a['a'], -1.0)))
    return pts


# ----------------------------------------------------------------------------
# Lastik ornek noktalari (bosluk hesabi icin) ve teker pozu
# ----------------------------------------------------------------------------
def wheel_pose(sgn, s_ax, steer_deg=0.0, bump=0.0):
    """Teker merkezinin dunya matrisi: kingpin etrafinda direksiyon, dusey sikisma. Yerel +X = dis yuz."""
    piv = Q(sgn * KINGPIN_X, s_ax, WHEEL_R + bump)
    R = Matrix.Rotation(math.radians(steer_deg), 4, 'Z')
    flip = Matrix.Rotation(math.pi, 4, 'Z') if sgn < 0 else Matrix.Identity(4)
    off = Matrix.Translation(Vector((sgn * (WHEEL_X - KINGPIN_X), 0, 0)))
    return Matrix.Translation(piv) @ R @ off @ flip


def tyre_samples():
    """Lastik dis yuzeyi uzerinde yerel noktalar (eksen X)."""
    h = WHEEL_W / 2
    R = WHEEL_R
    prof = [(R - 1.2, -h), (R - 0.5, -h), (R, -h + 0.5), (R, -0.7), (R, 0.7), (R, h - 0.5),
            (R - 0.5, h), (R - 1.2, h)]
    pts = []
    for k in range(60):
        a = 2 * math.pi * k / 60
        for r, x in prof:
            pts.append(Vector((x, r * math.cos(a), r * math.sin(a))))
    return pts
