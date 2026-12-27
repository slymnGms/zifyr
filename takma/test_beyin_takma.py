# -*- coding: utf-8 -*-
"""Beyin kartlı kutunun geometri testi:  Blender -b -P test_beyin_takma.py   (çıkış kodu 0 = geçti)
Yardımcılar test_takma.py ile aynıdır; kart ve parçaları KiCad yerleşiminden okunur. Gerçek baskı ve gerçek parça denenmedi."""
import ast
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import olcu as o                                                                # noqa: E402
import beyin_olcu as b                                                          # noqa: E402
import takma as t                                                               # noqa: E402
import beyin_takma as bt                                                        # noqa: E402
import beyin_zarf as z                                                          # noqa: E402

say = hata = 0
_a = ast.parse(open(os.path.join(o.BURASI, "test_takma.py"), encoding="utf-8").read())
exec(compile(ast.Module([q for q in _a.body if isinstance(q, ast.FunctionDef) and q.name != "acik"], []), "test_takma.py", "exec"))      # bak, bm_, hacim, kesisim, temiz, kopya, en_ince, icinde

t.temizle()
P = t.hepsi()

# ---- 1. parçalar basılabilir
for ad, ob in P.items():
    bm = bm_(ob)
    bak(ad + " kapalı yüzey", all(len(e.link_faces) == 2 for e in bm.edges))
    bak(ad + " hacim artı", bm.calc_volume(signed=True) > 100)
    gor, ada = set(), 0
    for v in bm.verts:
        if v.index not in gor:
            ada, yig = ada + 1, [v]
            while yig:
                q = yig.pop()
                if q.index not in gor:
                    gor.add(q.index)
                    yig += [e.other_vert(q) for e in q.link_edges]
    bak(ad + " tek gövde", ada == 1, "%d ada" % ada)
    bm.free()
    me = t.tablaya(ob.data, ad)
    B = [max(v.co[i] for v in me.vertices) for i in range(3)]
    taban = sum(p.area for p in me.polygons if p.normal.z < -.99 and abs(p.center.z) < .01)
    d, yer = en_ince(ob)
    print("  %-14s en ince %.2f mm %s, tabla yüzü %.0f mm²" % (ad, d, yer, taban))
    bak(ad + " tablaya oturur", taban > 60 and 2 * max(B[:2]) < o.TABLA)
    bak(ad + " duvar", d >= o.EN_INCE - .01, "%.2f mm %s" % (d, yer))
    yol = os.path.join(o.BURASI, "stl", ad + ".stl")
    if os.path.exists(yol):
        once = set(bpy.data.objects)
        bpy.ops.wm.stl_import(filepath=yol, forward_axis="Y", up_axis="Z")
        s = (set(bpy.data.objects) - once).pop()
        bak(ad + " STL güncel", abs(hacim(s) - hacim(me)) < .002 * hacim(me) + .5 and all(abs(x - y) < .02 for x, y in zip(s.dimensions, [2 * B[0], 2 * B[1], B[2]])), "beyin_takma.py'yi yeniden çalıştır")
        bpy.data.objects.remove(s)
    else:
        bak(ad + " STL var", False)

# ---- 2. ölçüler karttan
Y = z.Y
for ad, bek in (("K_RST", b.RST), ("K_BOOT", b.BOOT), ("LD2", b.DURDU)):
    bak(ad + " kapaktaki yerinde", math.dist(z.KY(*z.YER[ad][:2]), bek) < .3, str(z.KY(*z.YER[ad][:2])))
bak("vidalar", all(min(math.dist(z.KY(*q), v) for v in bt.VIDA) < .01 for q in Y.VIDA))
bak("üfleç deliği", math.dist(z.KY(*Y.FAN[:2]), o.IZGARA) < .2)

# ---- 3. hiçbir şey birbirine girmez
KUTU = {"alt": P["beyin_alt"], "kapak": P["beyin_kapak"], "izgara": P["beyin_izgara"]}
el = {**{"pi_" + k: v for k, v in z.pi5().items()}, **{"kart_" + k: v for k, v in z.kart().items()}, **{"ara_" + k: v for k, v in z.ara_parca().items()}}
temiz("alt × kapak", KUTU["alt"], KUTU["kapak"])
temiz("kapak × ızgara", KUTU["kapak"], KUTU["izgara"])
for a, g in KUTU.items():
    for k, e in el.items():
        temiz("%s × %s" % (a, k), g, e)
for k, e in el.items():
    if k[:3] in ("pi_", "ara"):
        for q in ("kart_kart", "kart_soket"):
            temiz("%s × %s" % (k, q), e, el[q])
    if k[:4] == "ara_":
        for q, w in el.items():
            if q[:3] == "pi_" or q[:5] == "kart_":
                temiz("%s × %s" % (k, q), e, w)
sog = max(v.co.z for v in el["pi_sogutucu"].data.vertices)
print("soğutucu ile kart arası %.1f mm, en yüksek parça ile kapak arası %.1f mm" % (b.KART_Z - sog, b.IC_Z - b.KART_UST - max(Y.s.yuk(r) for r in z.YER)))
bak("soğutucu payı", b.KART_Z - sog >= 1.5)
bak("anten önünde metal ara parça yok", all(abs(y - 35) > 15 for x, y in bt.VIDA if x > -10))

# ---- 4. fişler ve kapak: araç kabloları takılıyken kapak düz kalkar
fis = z.fisler()
for k, f in fis.items():
    for a, g in KUTU.items():
        temiz("fiş %s × %s" % (k, a), f, g)
L = list(fis)
for i, a in enumerate(L):
    for c in L[i + 1:]:
        temiz("fiş %s × fiş %s" % (a, c), fis[a], fis[c])
kablo = {k: v for k, v in fis.items() if k[:2] == "J_"}
for h in (.5, 2, 4, 6, 8, 10, 14, 18, 24, 30):
    M = Matrix.Translation((0, 0, h))
    kk = kopya(KUTU["kapak"], M)
    for k, e in {**el, **kablo, "alt": KUTU["alt"]}.items():
        temiz("kapak %g mm yukarıda × %s" % (h, k), kk, e)
    for k in [q for q in el if q[:3] == "pi_"]:
        temiz("%s %g mm yukarıda × alt" % (k, h), kopya(el[k], M), KUTU["alt"])
    temiz("kart %g mm yukarıda × alt" % h, kopya(el["kart_kart"], M), KUTU["alt"])
    for k in ("usbc",):
        pass
usbc = t.pencere_x(11.2 - 5, 11.2 + 5, b.PI_UST, b.PI_UST + 3.2, 1.0, 20, 1)
bak("USB-C kapalı", kesisim(KUTU["alt"], usbc) + kesisim(KUTU["kapak"], usbc) > 50)
for k, v in z.vidalar().items():
    for a, g in KUTU.items():
        temiz("vida %s × %s" % (k, a), v, g)
bak("Pi dört ayağa oturur", kesisim(KUTU["alt"], kopya(el["pi_kart"], Matrix.Translation((0, 0, -.3)))) > 5)

# ---- 5. RST: dil esner, parmak düğmenin tam üstünde
uc = t.sil(*b.RST, b.KART_UST + b.DUGME, b.KART_UST + b.DUGME + .6, 1.2)
bak("RST parmağı düğmeye 0,4 mm", .3 < kesisim(KUTU["kapak"], uc) / (math.pi * 1.44) + .2 < .6)
en, kal, boy, sehim = 6.0, 1.6, 18.0, .4 + .25
kuv = 3 * 2000 * (en * kal ** 3 / 12) * sehim / boy ** 3
ger = 1.5 * kal * 2000 * sehim / boy ** 2
print("RST dili: %.1f N + düğmenin 1,6 N'u, dipte %.0f MPa (PETG E = 2000 MPa varsayıldı)" % (kuv, ger))
bak("RST dili", kuv < 3 and ger < 15)
bak("BOOT iğne deliği", all(kesisim(g, t.sil(*b.BOOT, b.KART_UST + 3, 60, 1.0)) == 0 for g in KUTU.values()))


# ---- 6. hava
def acik(ob, u0, u1, v0, v1, f, yon, uz=8, adim=.5):
    bm = bm_(ob)
    ag = BVHTree.FromBMesh(bm)
    bm.free()
    n, u = 0, u0
    while u < u1:
        v = v0
        while v < v1:
            n += ag.ray_cast(Vector(f(u, v)), Vector(yon), uz)[0] is None
            v += adim
        u += adim
    return n * adim * adim


q = b.IZGARA
emis = acik(KUTU["izgara"], q["x0"] + .5, q["x1"] - .5, q["y0"] + .5, q["y1"] - .5, lambda u, v: (u, v, b.IC_Z - 4), (0, 0, 1))
emis2 = acik(KUTU["kapak"], -43, -13, 4, 27, lambda u, v: (u, v, b.IC_Z - 1), (0, 0, 1))
cikis = (acik(KUTU["kapak"], -70, 0, b.PI_UST + .5, b.KART_Z - .5, lambda u, v: (u, b.IC["y0"] + .5, v), (0, -1, 0)) + acik(KUTU["kapak"], 4, 82, b.PI_UST + 5.5, b.KART_Z - .5, lambda u, v: (b.IC["x1"] - .5, u, v), (1, 0, 0))
         + acik(KUTU["alt"], 4, 62, b.PI_UST + .5, b.KART_Z - .5, lambda u, v: (b.IC["x0"] + .5, u, v), (-1, 0, 0)))
print("hava: ızgara %.0f mm², düşürücü üstü %.0f (soğutucunun ağzı 346; karttaki delik %.0f), sıcak çıkış %.0f" % (emis, emis2, math.pi * 12.5 ** 2, cikis))
bak("emiş", emis >= 1.3 * 346, "%.0f" % emis)
bak("çıkış", cikis >= 1.3 * 346, "%.0f" % cikis)

# ---- 7. gerçekçi Pi modeli duvara girmez
import model as mo                                                              # noqa: E402
E = {"pi5": mo._kur("pi5", Matrix.Translation((0, 0, b.PI_UST - o.PI_UST)) @ mo.PI_M, mo.pi5.kart, mo.pi5.sogutucu)}
for a, g in KUTU.items():
    bm = bm_(g)
    ag = BVHTree.FromBMesh(bm)
    bm.free()
    nok = [tuple(round(c, 1) for c in v.co) for v in E["pi5"].data.vertices if (ag.find_nearest(v.co, 3)[3] or 0) > .2 and icinde(ag, v.co)]
    bak("model pi5 × %s" % a, not nok, str(nok[:6]))

D, D0 = bt.D, t.D
v1, v0 = (D["x1"] - D["x0"]) * (D["y1"] - D["y0"]) * b.UST / 1000, 172.4 * (o.KULE[0][1] - o.KULE[1][1] + 2 * o.KULE_R) * (o.UST + o.LEV["z"]) / 1000
print("kutu %.0f × %.0f × %.0f mm = %.0f cm³; kablolu set levhasıyla %.0f cm³ (%.0f%% küçük); kulaklarla en %.0f mm" % (D["x1"] - D["x0"], D["y1"] - D["y0"], b.UST, v1, v0, 100 * (1 - v1 / v0), D["x1"] - D["x0"] + 2 * b.KULAK["x"]))
print("BEYİN KUTUSU TESTİ: %d denetim, %d hata" % (say, hata))
sys.stdout.flush()
assert random and D0
os._exit(bool(hata))
