# -*- coding: utf-8 -*-
"""Takma setinin görselleri:  Blender -b -P render_takma.py -- <görsel,görsel|hepsi> <genişlik> <örnek> [klasör]
Elektronik modelleri ve ışık projeninkiyle aynıdır (blender/v3/src/gercek). Çizimdir; hiçbir parça basılmadı."""
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import olcu as o                                                                # noqa: E402
import takma as t                                                               # noqa: E402
import model as mo                                                              # noqa: E402
import zarf as z                                                                # noqa: E402
from gercek import malzeme, sahne                              # noqa: E402
from gercek.alet import Y, dort, tasi, dondur                                   # noqa: E402
from gercek.kablo import egri                                                   # noqa: E402

arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["hepsi", "1200", "64"]
YER = arg[3] if len(arg) > 3 else os.path.join(o.BURASI, "onizleme")
CM = Matrix.Scale(.1, 4)
ALTI = -o.LEV["z"]


def petg(ad, renk, puruz, katman="Z"):
    """Mat PETG: 0,2 mm katman izi ve ince kenar yuvarlaması"""
    m = bpy.data.materials.new(ad)
    m.use_nodes = True
    n, L = m.node_tree.nodes, m.node_tree.links.new
    b = n["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*renk, 1)
    b.inputs["Roughness"].default_value = puruz
    kr = n.new("ShaderNodeBevel")
    kr.samples = 6
    kr.inputs[0].default_value = .035
    tc, w, ns, bp = (n.new("ShaderNode" + q) for q in ("TexCoord", "TexWave", "TexNoise", "Bump"))
    w.bands_direction, w.wave_profile = katman, "SIN"
    w.inputs["Scale"].default_value = 15.7                                     # bir dalga ≈ 0,2 mm
    w.inputs["Distortion"].default_value = .25
    ns.inputs["Scale"].default_value = 6
    r = n.new("ShaderNodeMapRange")
    r.inputs[3].default_value, r.inputs[4].default_value = puruz - .07, puruz + .08
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = .22, .002
    L(tc.outputs["Object"], w.inputs["Vector"])
    L(tc.outputs["Object"], ns.inputs["Vector"])
    L(ns.outputs[0], r.inputs[0])
    L(r.outputs[0], b.inputs["Roughness"])
    L(w.outputs[1], bp.inputs["Height"])
    L(kr.outputs[0], bp.inputs["Normal"])
    L(bp.outputs[0], b.inputs["Normal"])
    return m


t.temizle()
P = t.hepsi()
SIYAH, GRI, KIRMIZI = petg("petg_siyah", (.022, .023, .025), .52), petg("petg_gri", (.060, .063, .068), .55), petg("petg_kirmizi", (.50, .018, .012), .45)
RENK = {"taban": GRI, "kamera_ayak": SIYAH, "kamera_topuz": KIRMIZI, "esp_ayak_usb_25": GRI, "esp_ayak_anten_25": GRI}
for ad, ob in P.items():
    ob.data.materials.clear()
    ob.data.materials.append(RENK.get(ad, SIYAH))
E = mo.elektronik()
KAM_YER = Matrix.Translation((62, 48, ALTI)) @ dondur(-90)                      # kutunun yanında, +x'e bakar
EGIM = 12
KAM = mo.kamera(EGIM)
P["kamera_cerceve"].data.transform(t.kamera_yer(EGIM))
P["kamera_topuz2"] = z_ = bpy.data.objects.new("kamera_topuz2", P["kamera_topuz"].data.copy())
bpy.context.scene.collection.objects.link(z_)
P["kamera_topuz"].data.transform(z.topuz_yer(1))
P["kamera_topuz2"].data.transform(z.topuz_yer(-1) @ dondur(11))


def yap(ad, f):
    y = Y()
    f(y)
    ob = bpy.data.objects.new(ad, y.ag(ad))
    bpy.context.scene.collection.objects.link(ob)
    return ob


def imbus(y, M, d=3.0, L=8, bas=5.5, h=3.0):
    with y.it(M):
        y.don([(d / 2, -L), (d / 2, 0), (bas / 2, 0), (bas / 2, h - .3), (bas / 2 - .3, h), (1.45, h), (1.25, h - 1.6), (0, h - 1.6)], "celik_siyah", 28)


def havsa(y, M, L=8):
    with y.it(M):
        y.don([(1.5, -L), (1.5, -1.7), (3.0, 0), (1.25, -.02), (1.1, -1.2), (0, -1.2)], "celik_siyah", 28)


def vida_kapak(y):
    for x, q in o.KULE:
        havsa(y, tasi(x, q, o.UST - .1), 25)
    for x, q in t.VIDA_IZGARA:
        with y.it(tasi(x, q, o.UST - .12)):
            y.don([(1.0, -5), (1.0, -1), (1.95, 0), (.8, -.02), (.7, -.7), (0, -.7)], "celik_siyah", 20)


def vida_ic(y):
    for q in o.PI.DELIK:
        imbus(y, tasi(*o.pi(*q), o.PI_UST), 2.5, 6, 4.5, 2.5)
    for v in (12, 49):
        imbus(y, tasi(o.ESP["x"], o.ESP["y"] - v, o.TABAN + 5.85))


def vida_kam(y):
    for s in (-1, 1):
        imbus(y, z.topuz_yer(s) @ tasi(0, 0, o.MIL_VIDA["yuva"] + .1), 3, 12)


V = {"kapak": yap("vida_kapak", vida_kapak), "ic": yap("vida_ic", vida_ic), "kam": yap("vida_kam", vida_kam)}
S = "kablo:silikon:"
SY, KI, BE = S + ".012,.012,.013", S + ".45,.012,.010", "kablo:pvc:.02,.02,.022"


def fis_govde(y, p, yon, en, h, boy):
    """Kablo fişinin kauçuk gövdesi; p: ağız, yon: dışarı"""
    x = Vector(yon).normalized()
    yan = Vector((0, 0, 1)).cross(x)
    M = Matrix((yan, Vector((0, 0, 1)), x)).transposed().to_4x4()
    M.translation = Vector(p)
    with y.it(M):
        y.prizma(dort(en, h, 1.6, 4), 0, boy, "pvc_kalip", .3, .8)
        y.don([(2.6, boy - .2), (2.3, boy + 6), (1.9, boy + 8)], "pvc_kalip", 20)


def bag(y, x, q):
    """Kablo bağı: köprünün altından geçip iki teli sarar"""
    z0 = o.TABAN
    yol = [(x - 4.6, q, z0 + 1.0), (x, q, z0 + .9), (x + 4.6, q, z0 + 1.0), (x + 5.2, q, z0 + 4), (x + 3.4, q, z0 + 8.4), (x, q, z0 + 9.2), (x - 3.4, q, z0 + 8.4), (x - 5.2, q, z0 + 4), (x - 4.6, q, z0 + 1.0)]
    y.tel(egri(yol, 6), .75, "naylon_siyah" if "naylon_siyah" in malzeme.T else "pbt_siyah", 8)


def kablolar(y):
    dx, dy, dz = o.DUS["x"], o.DUS["y0"], o.DUS["z"] + 5
    for i, (u, c) in enumerate(((-7.8 - 2.5, SY), (-7.8 + 2.5, KI), (7.8 - 2.5, SY), (7.8 + 2.5, KI))):      # pil girişi ve 5 V çıkışı
        x0 = dx + u
        x1 = dx + (-6.2 if i < 2 else 6.2) + (-1.5 if i % 2 == 0 else 1.5)
        son = [(x1 - 3, -22, 8.0), (x1 - 13, -52, 2.0), (x1 - 40, -76, -1.5)] if i < 2 else [(x1 + 4, -20, 6.5), (x1 + 34, -31, -.5), (x1 + 88, -33 - i, -1.5), (30 + 1.6 * i, -22 - i, 1.0), (47, 4 + 1.6 * (i - 2.5), 9.0), (36, 11.3 + .8 * (i - 2.5), o.YAN_Z), (22, 11.3 + .6 * (i - 2.5), o.YAN_Z)]
        y.tel(egri([(x0, dy + 3, dz), (x0, dy - 3, dz - .5), (x1, 10, 9.2), (x1, 7.5, 8.8), (x1, 0, 8.6), (x1, -6, 8.6)] + son, 8), 1.35, c, 12)
    fis_govde(y, (1.4, 11.3, o.YAN_Z), (1, 0, 0), 11.4, 6.6, 19)
    for s in (-1, 1):
        bag(y, dx + s * 6.2, 7.5)
    # ESP32 ↔ Pi USB kablosu
    e = o.ESP
    ez = e["z"] + e["kart"] + 1.62
    fis_govde(y, (e["x"] - 6.6, e["y"] + 1.3, ez), (0, 1, 0), 11.4, 6.6, 19)
    fis_govde(y, (-47.0, 88.3, o.PI_UST + 4.3), (0, 1, 0), 15, 7, 27)
    y.tel(egri([(e["x"] - 6.6, 110, ez), (e["x"] - 6.6, 118, ez), (e["x"] - 1, 134, ez - 4), (-64, 140, 16), (-51, 135, o.PI_UST + 5), (-47, 124, o.PI_UST + 4.3), (-47, 114, o.PI_UST + 4.3)], 8), 1.9, BE, 14)
    # ESP32'den ESC, servo ve lambalara
    for i, c in enumerate((".75,.42,.02", ".45,.012,.010", ".012,.012,.013", ".60,.58,.54", ".02,.10,.42", ".02,.20,.05")):
        xx = -82 + (i // 3) * 12 + (i % 3 - 1) * 1.7
        kay = 1 if i >= 3 else -1
        sx = e["x"] + kay * 11.43
        v = 12 + 5.08 * (i % 3)
        y.tel(egri([(sx, 32 + v * .4, 6.2), (sx, 26, 5.0), (xx, 14, 8.2), (xx, 7.5, 8.4), (xx, 0, 8.4), (xx + kay * 1, -14, 8.0), (xx + kay * 7, -40, 0.5), (xx + kay * 20 + i * 2, -78, -2.5)], 8), .75, "kablo:pvc:" + c, 10)
    for x in (-82, -70):
        bag(y, x, 7.5)


def kam_kablo(y):
    M = KAM_YER @ t.kamera_yer(EGIM)
    son = [M @ Vector((0, -13, 2.2)), M @ Vector((0, -17.5, 1.2))]
    A = [KAM_YER @ Vector(p) for p in ((0, -9, 7), (0, -24, 6.6), (0, -40, 6))]
    for i in range(4):
        k = Vector((0, (i - 1.5) * 1.05, 0))
        y.tel(egri([son[0] + k, son[1] + k] + [a + k for a in A[:2]] + [A[2] + k * .9], 8), .48, "kablo:pvc:" + (".012,.012,.013", ".02,.20,.05", ".60,.58,.54", ".45,.012,.010")[i], 8)
    with y.it(M @ tasi(0, -11.6, 0)):
        y.prizma(dort(5.2, 3.6, .3, 2, (0, -1.2)), .3, 4.2, "lcp_beyaz", .1, .1)


def kam_usb(y):
    A = [KAM_YER @ Vector(p) for p in ((0, -24, 6.6), (0, -40, 6))]
    y.tel(egri([A[0], A[1], Vector((8, 60, 4)), Vector((9, 100, 2)), Vector((-8, 130, 6)), Vector((-29, 124, o.PI_UST + 12)), Vector((-29.1, 114, o.PI_UST + 12))], 8)[6:], 1.8, BE, 14)
    fis_govde(y, (-29.1, 88.3, o.PI_UST + 12), (0, 1, 0), 15, 7, 27)


KAB, KKAB, KUSB = yap("kablolar", kablolar), yap("kam_kablo", kam_kablo), yap("kam_usb", kam_usb)
KAMSET = [P[k] for k in ("kamera_ayak", "kamera_cerceve", "kamera_topuz", "kamera_topuz2")] + [KAM, V["kam"]]
ASIL = {ob.name: ob.data.copy() for ob in list(P.values()) + list(E.values()) + list(V.values()) + [KAM, KAB, KKAB, KUSB]}
KUT, ICI = ["kutu_alt", "taban"], ["m_pi5", "m_esp32", "m_dusurucu", "esp_ayak_usb_25", "esp_ayak_anten_25", "vida_ic"]
USTU = ["kutu_kapak", "izgara", "vida_kapak"]
KSET = [ob.name for ob in KAMSET]
# ad: (nesneler, {ad: kaydırma mm}, hedef mm, bakış, kadraj cm, en/boy, dünya)
G = {
    "01_set": (KUT + ICI + USTU + KSET + ["kablolar", "kam_kablo", "kam_usb"], {}, (-30, 36, 6), (.95, -.95, .82), 27, 1.5, .45),
    "02_kapak_acik": (KUT + ICI + ["kablolar"], {}, (-60, 38, 6), (.12, -1, 1.35), 27, 1.5, .45),
    "03_fis_yani": (KUT + ICI + USTU, {}, (-62, 42, 12), (.55, 1, .42), 24, 1.6, .5),
    "04_patlatma": (KUT + ICI + USTU, {"taban": -26, "kutu_kapak": 62, "izgara": 88, "vida_kapak": 104, "m_pi5": 26, "m_esp32": 32, "m_dusurucu": 22, "esp_ayak_usb_25": 9, "esp_ayak_anten_25": 9, "vida_ic": 44}, (-62, 42, 44), (.75, -1, .52), 33, 1.15, .5),
    "05_kamera": (KSET + ["kam_kablo"], {}, (62, 48, 16), (1, -.75, .45), 11.5, 1.35, .5),
    "06_microsd_yani": (KUT + ICI + USTU, {}, (-62, 42, 10), (-.55, -1, .5), 24, 1.6, 1.1),
}
sc = bpy.context.scene
kalici = set(sc.objects)
os.makedirs(YER, exist_ok=True)
for ad in (list(G) if arg[0] == "hepsi" else arg[0].split(",")):
    ns, kay, hedef, yon, k, eb, dunya = G[ad]
    for ob in list(sc.objects):
        if ob not in kalici:
            bpy.data.objects.remove(ob)
    for ob in kalici:
        ob.hide_render = ob.name not in ns
        if ob.name in ASIL:
            me = ASIL[ob.name].copy()
            me.transform(CM @ Matrix.Translation((0, 0, kay.get(ob.name, 0))) @ (KAM_YER if ob.name in KSET else Matrix.Identity(4)))
            ob.data = me
    c = Vector(hedef) * .1
    w = int(arg[1])
    sahne.cycles(w, int(w / eb), int(arg[2]))
    sahne.studyo(c, k * .55, dunya=dunya, zemin=(ALTI + min(kay.values(), default=0)) * .1 - .002)
    d = Vector(yon).normalized()
    sahne.kamera(c + d * k * 85 / 36, c, lens=85, f=18 if k > 12 else 14)
    sahne.cek(os.path.join(YER, ad + ".jpg"), 88)
