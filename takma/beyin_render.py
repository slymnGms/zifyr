# -*- coding: utf-8 -*-
"""Beyin kartlı kutunun görselleri:  Blender -b -P beyin_render.py -- <görsel,görsel|hepsi> <genişlik> <örnek> <kart.glb> [klasör]
kart.glb KiCad'den gelir (depoya konmaz):
    kicad-cli pcb export glb --include-tracks --include-pads --include-soldermask --include-silkscreen --subst-models -o kart.glb elektrik/beyin/kicad/beyin.kicad_pcb
KiCad'de modeli olmayan parçalar (düşürücü, ESP32, fişler, sigortalar) burada çizilir. Çizimdir; hiçbir parça basılmadı ya da sipariş edilmedi."""
import ast
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import olcu as o                                                                # noqa: E402
import beyin_olcu as b                                                          # noqa: E402
import takma as t                                                               # noqa: E402
import beyin_takma as bt                                                        # noqa: E402
import model as mo                                                              # noqa: E402
import beyin_zarf as z                                                          # noqa: E402
from gercek import malzeme, sahne, soketler, hazir                              # noqa: E402
from gercek.alet import Y, dort, tasi, dondur, yuvar                                   # noqa: E402
from gercek.kablo import egri                                                   # noqa: E402

arg = sys.argv[sys.argv.index("--") + 1:]
KART = arg[3]
CIK = arg[4] if len(arg) > 4 else os.path.join(o.BURASI, "onizleme")
CM = Matrix.Scale(.1, 4)
_a = ast.parse(open(os.path.join(o.BURASI, "render_takma.py"), encoding="utf-8").read())
exec(compile(ast.Module([q for q in _a.body if isinstance(q, ast.FunctionDef) and q.name in ("petg", "yap", "havsa", "imbus", "fis_govde")], []), "render_takma.py", "exec"))

t.temizle()
P = t.hepsi()
SIYAH, GRI, KIRMIZI = petg("petg_siyah", (.022, .023, .025), .52), petg("petg_gri", (.060, .063, .068), .55), petg("petg_kirmizi", (.50, .018, .012), .45)    # noqa: F821
for ad, m in (("beyin_alt", GRI), ("beyin_kapak", SIYAH), ("beyin_izgara", KIRMIZI)):
    P[ad].data.materials.clear()
    P[ad].data.materials.append(m)
PI = mo._kur("pi5", Matrix.Translation((0, 0, b.PI_UST - o.PI_UST)) @ mo.PI_M, mo.pi5.kart, mo.pi5.sogutucu)

# ---- KiCad kartı: metre → mm, (x, −y) → kutu
once = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=KART)
yeni = [q for q in bpy.data.objects if q not in once]
bpy.context.view_layer.update()
ag = [q for q in yeni if q.type == "MESH"]
kose = [q.matrix_world @ Vector(c) for q in ag for c in q.bound_box]
levha = max(ag, key=lambda q: q.dimensions.x * q.dimensions.y)
K = [levha.matrix_world @ Vector(c) for c in levha.bound_box]
x0, y1, z1 = min(q.x for q in K) * 1000, max(q.y for q in K) * 1000, max(q.z for q in K) * 1000
M = Matrix.Translation((-71, 0, b.KART_UST - z1)) @ dondur(90) @ Matrix.Translation((-x0, -y1, 0)) @ Matrix.Scale(1000, 4)
KP = []
for q in ag:
    me = q.data.copy()
    me.transform(M @ q.matrix_world)
    n = bpy.data.objects.new("kk_%d" % len(KP), me)
    bpy.context.scene.collection.objects.link(n)
    KP.append(n)
for q in yeni:
    bpy.data.objects.remove(q)
print("kart parçası:", len(KP))

KIC = Matrix.Translation((-71, 0, b.KART_UST)) @ dondur(90) @ Matrix.Diagonal((1, 1, 1, 1))       # KiCad (x, −y, z) → kutu


def orta(ref):
    x, y, a, alt = z.YER[ref]
    q = z.Y.s.geo(ref, a, alt)[2][0]
    return x + (q[0] + q[2]) / 2, y + (q[1] + q[3]) / 2


def ek_parca(y):
    with y.it(KIC):
        ux, uy = orta("U1")                                                     # Pololu D42V55F5: sade çizim (T)
        y.prizma(dort(25.4, 25.4, .4, 2, (ux, -uy)), 2.6, 4.2, "renk:.010,.055,.028,.38", .05, .05)
        y.prizma(dort(12.6, 12.6, .8, 3, (ux - 4.5, -uy + 1)), 4.2, 10.6, "demir_tozu", .1, .4)
        for i, (dx, dy) in enumerate(((5, 9), (9.3, 9), (5, -9), (9.3, -9), (-9, -9.3), (-4, -9.3))):
            y.prizma(dort(3.2, 2.5, .2, 2, (ux + dx - 1, -uy + dy)), 4.2, 6.6, "renk:.30,.20,.12,.5", .05, .1)
        for s in (0, 1):
            for i in range(6):
                y.prizma(dort(.64, .64, .05, 1, (ux + 8.9 + s * 2.54, -uy - 7.6 + i * 2.54)), -2.2, 5.2, "altin", .05, .1)
        ex, ey, ea, _ = z.YER["U4"]
        with y.it(tasi(ex, -ey, 0) @ dondur(180)):
            hazir.esp_modul(y, W=15.4, L=20.5, kalkan=(14.0, 14.0), yazi=("ESPRESSIF", "ESP32-S3-MINI-1"), h=2.4)
        for ref, tip, w, h, d in (("J_PIL", "vh2", 7.9, 7.6, 11.5), ("J_LAMBA", "nf8d", 11.0, 8.4, 11.5), ("J_EK", "nf8e", 11.0, 8.4, 11.5)):
            cx, _ = orta(ref)
            y.kat(soketler.baslik_soket((w / 10, d / 10, h / 10), tip), tasi(cx, 0, h / 2 + .1))
        for ref, en, boy in (("F1", 5.0, 10.6), ("F2", 6.1, 2.7)):
            cx, cy = orta(ref)
            y.prizma(dort(en, boy, .3, 2, (cx, -cy)), .1, 3.4 if ref == "F1" else 2.7, "pbt_siyah" if ref == "F1" else "lcp_beyaz", .1, .2)
        for ref in ("K_RST", "K_BOOT"):
            cx, cy = orta(ref)
            y.prizma(dort(3.2, 4.2, .3, 2, (cx, -cy)), .05, 1.7, "sac", .05, .1)
            y.don([(.95, 1.7), (.95, 2.4), (.8, 2.5), (0, 2.5)], "pbt_siyah", 20, M=tasi(cx, -cy, 0))
        y.prizma(dort(50.8, 5.0, .2, 2, (32.5, -18.5)), -17.6, -1.65, "pbt_siyah", .1, .1)                 # uzun soket
        for i in range(20):
            for s in (0, 1):
                y.don([(.75, 0), (.32, .9), (.3, 3.0), (0, 3.1)], "kalay", 12, M=tasi(8.37 + 2.54 * i, -19.77 + 2.54 * s, .03))


def ara(y):
    for i, (x, q) in enumerate(bt.VIDA):
        for z0, h in ((b.PI_UST, 16.0), (b.KART_UST, 12.0)):
            y.prizma(yuvar([(x + u, q + v) for u, v in t.altigen(0, 0, 5.0, t.math.pi / 6)], .1), z0, z0 + h, "altin" if "pirinc" not in malzeme.T else "pirinc", .2, .2)


def vida(y):
    for x, q in bt.VIDA:
        with y.it(tasi(x, q, b.UST - .12)):
            y.don([(1.25, -5), (1.25, -1.4), (2.5, 0), (1.0, -.02), (.9, -1.0), (0, -1.0)], "celik_siyah", 28)
    for x, q in bt._izgara_vida():
        with y.it(tasi(x, q, b.UST - .12)):
            y.don([(1.0, -3), (1.0, -1), (1.95, 0), (.8, -.02), (.7, -.7), (0, -.7)], "celik_siyah", 20)


S = "kablo:silikon:"


def kablolar(y):
    """Araç kabloları tek kenardan çıkar, kulaktaki yarıklara bağlanır."""
    kes = {"vh": (.79, .82), "nf": (1.10, .86)}
    with y.it(KIC):
        for ref, tip in (("J_PIL", "vh2"), ("J_LAMBA", "nf8d"), ("J_EK", "nf8e")):
            cx, _ = orta(ref)
            f, L = soketler.fis(dict(kes=kes[tip[:2]], ins=.5, L=1.1), tip)
            y.kat(f, tasi(cx, 0, 4.3))
            renk = [S + ".012,.012,.013", S + ".45,.012,.010"] if tip == "vh2" else ["kablo:pvc:" + c for c in (".45,.012,.010", ".60,.58,.54", ".55,.30,.02", ".02,.10,.42", ".02,.20,.05", ".012,.012,.013", ".45,.012,.010", ".30,.05,.30")]
            for i, (dx, dz) in enumerate(L):
                p = Vector((cx + dx, 10.8, 4.3 + dz))
                hx = cx + dx * .55
                y.tel(egri([p, p + Vector((0, 4, 0)), Vector((hx, 21, 0 + dz * .5)), Vector((hx, 31, -18 + dz * .6)), Vector((hx + 1, 47, -23.6 + dz * .4)), Vector((hx + 4 + i * .3, 78, -24 + dz * .3))], 8), 1.45 if tip == "vh2" else .75, renk[i], 12)
        for ref in ("J_ESC", "J_YON"):
            cx, _ = orta(ref)
            f, L = soketler.fis_servo(dict(pin=3, kes=(.76, .25), ins=.0, L=1.4))
            y.kat(f, tasi(cx, -8.0, 1.4))
            for i, (dx, dz) in enumerate(L):
                p = Vector((cx + dx, 6, 1.4))
                hx = cx + dx * .6
                y.tel(egri([p, p + Vector((0, 4, 0)), Vector((hx, 18, -3)), Vector((hx, 30, -18)), Vector((hx, 48, -23.7)), Vector((hx - 3, 78, -24.2))], 8), .7, "kablo:pvc:" + (".012,.012,.013", ".45,.012,.010", ".60,.58,.54")[i], 10)


EK, ARA, VID, KAB = yap("ek_parca", ek_parca), yap("ara", ara), yap("vida", vida), yap("kablolar", kablolar)    # noqa: F821
HEP = list(P.values()) + [PI, EK, ARA, VID, KAB] + KP
ASIL = {q.name: q.data.copy() for q in HEP}
KN = [q.name for q in KP] + ["ek_parca"]
UST_ = ["beyin_kapak", "beyin_izgara", "vida"]
ICI = ["beyin_alt", "m_pi5", "ara"] + KN
KAY = {"m_pi5": 24, "beyin_kapak": 104, "beyin_izgara": 128, "vida": 146, "ara": 42, **{k: 62 for k in KN}}
G = {
    "07_beyin_set": (ICI + UST_ + ["kablolar"], {}, (-42, 42, 14), (-1, -.85, .85), 20, 1.4, .5),
    "08_beyin_kart_takili": (ICI + ["kablolar"], {}, (-42, 40, 16), (-.75, -.75, 1.25), 18, 1.35, .5),
    "09_beyin_patlatma": (["beyin_alt", "m_pi5"] + KN + UST_, KAY, (-36, 42, 84), (-1, -.8, .45), 29, .8, .5),
    "10_beyin_pi_yani": (ICI + UST_, {}, (-36, 42, 18), (.95, .8, .55), 17, 1.4, .5),
    "11_beyin_kart": (KN, {}, (-36, 32, 24), (-.55, -.5, 1.2), 12.5, 1.25, .6),
}
sc = bpy.context.scene
kalici = set(sc.objects)
os.makedirs(CIK, exist_ok=True)
for ad in (list(G) if arg[0] == "hepsi" else arg[0].split(",")):
    ns, kay, hedef, yon, k, eb, dunya = G[ad]
    for ob in list(sc.objects):
        if ob not in kalici:
            bpy.data.objects.remove(ob)
    alt_ = 1e9
    for ob in kalici:
        ob.hide_render = ob.name not in ns
        me = ASIL[ob.name].copy()
        me.transform(CM @ Matrix.Translation((0, 0, kay.get(ob.name, 0))))
        ob.data = me
        if ob.name in ns:
            alt_ = min(alt_, min((v.co.z for v in me.vertices), default=9))
    c = Vector(hedef) * .1
    w = int(arg[1])
    sahne.cycles(w, int(w / eb), int(arg[2]))
    sahne.studyo(c, k * .55, dunya=dunya, zemin=alt_ - .002)
    d = Vector(yon).normalized()
    sahne.kamera(c + d * k * 85 / 36, c, lens=85, f=18)
    sahne.cek(os.path.join(CIK, ad + ".jpg"), 88)
