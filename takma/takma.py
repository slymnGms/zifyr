# -*- coding: utf-8 -*-
"""Takma seti: Pi 5 + ESP32 + düşürücü kutusu, taban levhası, eğimi ayarlanan kamera ayağı. Birim mm, ölçüler olcu.py'de.
    Blender -b -P takma.py            → stl/*.stl (baskı yönünde, tablaya oturmuş)
Basılmadı, gerçek parçayla denenmedi."""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import olcu as o                                                                # noqa: E402

R = math.radians


# ---------------------------------------------------------------- katı kurucu
def _nesne(ad, bm):
    me = bpy.data.meshes.new(ad)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(ad, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def yuvarla(pts, r, k=8):
    """Dışbükey ya da içbükey çokgenin köşelerini yuvarlar."""
    out, n = [], len(pts)
    for i in range(n):
        p, a, b = Vector(pts[i]), Vector(pts[i - 1]), Vector(pts[(i + 1) % n])
        ri = r[i] if isinstance(r, (list, tuple)) else r
        d0, d1 = (a - p).normalized(), (b - p).normalized()
        yari = d0.angle(d1) / 2
        if ri < 1e-6 or yari > math.pi / 2 - 1e-3:
            out.append(tuple(p))
            continue
        t = min(ri / math.tan(yari), (a - p).length * .49, (b - p).length * .49)
        ri = t * math.tan(yari)
        c = p + (d0 + d1).normalized() * ri / math.sin(yari)
        v0, v1 = p + d0 * t - c, p + d1 * t - c
        a0, aci = math.atan2(v0.y, v0.x), 0
        aci = (math.atan2(v1.y, v1.x) - a0 + math.pi) % (2 * math.pi) - math.pi
        out += [(c.x + ri * math.cos(a0 + aci * j / k), c.y + ri * math.sin(a0 + aci * j / k)) for j in range(k + 1)]
    return out


def dort(x0, x1, y0, y1, r=0.0, k=8):
    return yuvarla([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], r, k)


def daire(x, y, r, k=40, a0=0.0):
    return [(x + r * math.cos(a0 + 2 * math.pi * i / k), y + r * math.sin(a0 + 2 * math.pi * i / k)) for i in range(k)]


def altigen(x, y, duz, a0=0.0):
    """duz: karşılıklı iki kenar arası"""
    return daire(x, y, duz / math.sqrt(3), 6, a0)


def loft(katlar, M=None):
    """katlar: [(çokgen, z)], hepsi aynı nokta sayısında."""
    bm = bmesh.new()
    H = [[bm.verts.new((x, y, z)) for x, y in p] for p, z in katlar]
    n = len(H[0])
    bm.faces.new(H[0][::-1])
    bm.faces.new(H[-1])
    for a, b in zip(H, H[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    ob = _nesne("k", bm)
    if M:
        ob.data.transform(M)
    return ob


def prizma(p, z0, z1, M=None):
    return loft([(p, z0), (p, z1)], M)


def pahli(x0, x1, y0, y1, z0, z1, r, ust=0.0, alt=0.0):
    k = []
    if alt:
        k.append((dort(x0 + alt, x1 - alt, y0 + alt, y1 - alt, r - alt), z0))
    k.append((dort(x0, x1, y0, y1, r), z0 + alt))
    k.append((dort(x0, x1, y0, y1, r), z1 - ust))
    if ust:
        k.append((dort(x0 + ust, x1 - ust, y0 + ust, y1 - ust, r - ust), z1))
    return loft(k)


def kutu(x0, x1, y0, y1, z0, z1, r=0.0):
    return prizma(dort(x0, x1, y0, y1, r), z0, z1)


def sil(x, y, z0, z1, r, r2=None, k=40):
    return loft([(daire(x, y, r, k), z0), (daire(x, y, r if r2 is None else r2, k), z1)])


X_YON = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))          # yerel (x, y, z) → (y, z, x): kesit y-z düzleminde, boy x
Y_YON = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))         # yerel (x, y, z) → (x, −z, y)


def sil_x(y, z, x0, x1, r, r2=None, k=40):
    return loft([(daire(y, z, r, k), x0), (daire(y, z, r if r2 is None else r2, k), x1)], X_YON)


def pencere_y(x0, x1, z0, z1, y0, y1, r=1.0):
    """y duvarını delen köşesi yuvarlak pencere"""
    return prizma(dort(x0, x1, z0, z1, r), -y1, -y0, Y_YON)


def pencere_x(y0, y1, z0, z1, x0, x1, r=1.0):
    return prizma(dort(y0, y1, z0, z1, r), x0, x1, X_YON)


def _bool(a, isler, op):
    for b in isler:
        m = a.modifiers.new("b", "BOOLEAN")
        m.operation, m.object, m.solver = op, b, "MANIFOLD"
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(a.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    a.modifiers.clear()
    a.data = me
    for b in isler:
        bpy.data.objects.remove(b)
    return a


def ekle(a, *b):
    return _bool(a, b, "UNION")


def cikar(a, *b):
    return _bool(a, b, "DIFFERENCE")


def bitir(ob, ad):
    """Eşdüzlem kırıntıları temizler; ad verir."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(ob.data)
    bm.free()
    ob.name = ob.data.name = ad
    return ob


# ---------------------------------------------------------------- kutu
I = o.IC
D = dict(x0=I["x0"] - o.DUVAR, x1=I["x1"] + o.DUVAR, y0=I["y0"] - o.DUVAR, y1=I["y1"] + o.DUVAR)
SOM = o.SOMUN["M3"] / 2


def _agizlar():
    """Fiş ve kablo açıklıkları: alt gövde ile kapaktan aynı kesikler çıkar, birleşince tek pencere olur."""
    k = []
    for py, en, h in o.USB:                                                     # +y: fiş ağızları duvarla aynı hizada
        k.append(pencere_y(-py - en / 2, -py + en / 2, o.PI_UST - .8, o.PI_UST + h, I["y1"] - 1, D["y1"] + 1))
    e = o.ESP
    k.append(pencere_y(e["x"] - 15, e["x"] + 15, 21.9, 30.0, I["y1"] - 1, D["y1"] + 1, 2.0))        # iki USB-C yan yana, kopya karta da yeter
    for px, en, h in o.YAN:                                                     # +x: USB-C ve iki mikro HDMI
        k.append(pencere_x(px - en / 2, px + en / 2, o.YAN_Z - h / 2, o.YAN_Z + h / 2, I["x1"] - 1, D["x1"] + 1, 1.5))
    k.append(pencere_y(o.SD_X - o.SD_EN / 2, o.SD_X + o.SD_EN / 2, 3.4, o.AYRIM + .01, D["y0"] - 1, I["y0"] + 1, .01))      # microSD
    k.append(pencere_y(-22.0, -11.0, o.AYRIM - .01, 13.6, D["y0"] - 1, I["y0"] + 1, .01))      # güç düğmesi ve durum ışığı
    for x, en in o.KABLO:
        k.append(pencere_y(x - en / 2, x + en / 2, 3.9, 13.4, D["y0"] - 1, I["y0"] + 1, 2.0))
    return k


def _omuz(pay):
    """Kulenin yanındaki duvar parçası alt gövdeyle birlikte yükselir: kapakta kâğıt gibi incelen kenar kalmaz."""
    q = []
    for x, y in o.KULE:
        a, b = (I["x1"] - pay, x) if x > 0 else (x, I["x0"] + pay)
        c, d = (D["y0"] + 1, y + o.KULE_R + pay) if y < 0 else (y - o.KULE_R - pay, D["y1"] - 1)
        q.append((a, b, c - (3 if y < 0 and pay else 0), d + (3 if y > 0 and pay else 0)))
    return q


def alt_govde():
    g = pahli(D["x0"], D["x1"], D["y0"], D["y1"], 0, o.AYRIM, 5, alt=.8)
    kule = [sil(x, y, 0, o.KULE_Z, o.KULE_R) for x, y in o.KULE] + [kutu(*q, 1, o.KULE_Z) for q in _omuz(0)]
    g = ekle(g, *kule)
    ic = pahli(I["x0"], I["x1"], I["y0"], I["y1"], o.TABAN, 40, 1.5)
    g = cikar(g, ic, kutu(I["x0"], I["x1"], I["y0"], I["y1"], o.AYRIM, 40))       # ayrımın üstünde kule kapağın iç köşesine girmez
    # Pi ayakları
    g = ekle(g, *[loft([(daire(*o.pi(px, py), r), z) for r, z in ((4.6, 1), (4.6, o.TABAN), (3.4, o.TABAN + 1.8), (3.4, o.PI_Z))]) for px, py in o.PI.DELIK])
    # ESP32 ayaklarının vida yatakları
    e = o.ESP
    g = ekle(g, *[sil(e["x"], e["y"] - v, 1, o.TABAN + 3, 4.6) for v in (12, 49)])
    # düşürücü rayları: kart kenarından tutar, kablo bağı köprünün altından geçer
    d = o.DUS
    y0, y1 = d["y0"], d["y0"] + d["boy"]
    ray = []
    for s in (-1, 1):
        a, b, c = d["en"] / 2 - 3.5, d["en"] / 2 + .4, d["en"] / 2 + 2.3
        kes = [(a, o.TABAN - 1), (c, o.TABAN - 1), (c, d["z"] + 2.6), (b, d["z"] + 2.6), (b, d["z"]), (a, d["z"])]
        p = [(d["x"] + s * u, z) for u, z in kes]
        ray.append(prizma(p, -y1, -y0, Y_YON))
        for ya, yb in ((y0 - 2.4, y0 - .4), (y1 + .4, y1 + 2.4)):              # uç dayamaları
            ray.append(kutu(*sorted((d["x"] + s * a, d["x"] + s * c)), ya, yb, o.TABAN - 1, d["z"] + 1.4))
            ray.append(kutu(*sorted((d["x"] + s * a, d["x"] + s * c)), min(ya, yb) if ya > y0 else yb - .1, ya + .1 if ya > y0 else yb + .5, o.TABAN - 1, d["z"]))
    g = ekle(g, *ray)
    bag = [y1 - v for v in o.DUS_BAG]
    g = cikar(g, *[pencere_y(d["x"] - 17, d["x"] + 17, o.TABAN, o.TABAN + 2.2, y - 2.6, y + 2.6, .01) for y in bag])
    # kablo çıkışlarının arkasında bağ köprüleri: çekme yükü lehime gitmesin
    kopru = [kutu(x + s * 6.2 - 4, x + s * 6.2 + 4, 4.0, 11.0, 1, o.TABAN + 4.6, 1.0) for x, _ in o.KABLO for s in (-1, 1)]
    g = ekle(g, *kopru)
    g = cikar(g, *[kutu(x - 11.5, x + 11.5, 5.7, 9.3, o.TABAN, o.TABAN + 2.4) for x, _ in o.KABLO])
    # delikler
    k = [sil(*o.pi(px, py), 1.9, o.PI_Z + 1, o.SOMUN["M2.5"] / 2) for px, py in o.PI.DELIK]
    k += [sil(e["x"], e["y"] - v, -1, 12, SOM) for v in (12, 49)]
    for x, y in o.KULE:
        k += [sil(x, y, -1, 5.5, SOM), sil(x, y, 7.2, o.KULE_Z + 1, SOM)]
    # tabandan hava: düşürücünün ve Pi'nin altı
    k += [kutu(d["x"] - 8, d["x"] + 8, y - 1.5, y + 1.5, -1, 4, 1.4) for y in (36, 41, 46, 62, 67, 72)]
    k += [kutu(-44, -14, y - 1.5, y + 1.5, -1, 4, 1.4) for y in (22, 28, 34, 40, 46, 52, 58)]
    return bitir(cikar(g, *k, *_agizlar()), "kutu_alt")


VIDA_IZGARA = [(o.IZGARA[0] + 23.6 * math.cos(R(a)), o.IZGARA[1] + 23.6 * math.sin(R(a))) for a in (30, 150, 270)]


def kapak():
    g = pahli(D["x0"], D["x1"], D["y0"], D["y1"], o.AYRIM, o.UST, 5, ust=1.4)
    g = ekle(g, *[loft([(daire(x, y, o.KULE_R), o.AYRIM), (daire(x, y, o.KULE_R), o.UST - 1.4), (daire(x, y, o.KULE_R - 1.4), o.UST)]) for x, y in o.KULE])
    g = cikar(g, pahli(I["x0"], I["x1"], I["y0"], I["y1"], 0, o.IC_Z, 1.5))
    k = [kutu(I["x0"], I["x1"], I["y0"], I["y1"], 0, o.KULE_Z + .2)] + [sil(x, y, 0, o.KULE_Z + .2, o.KULE_R + .25) for x, y in o.KULE] + [kutu(*q, 0, o.KULE_Z + .2) for q in _omuz(.25)]        # alt gövdenin kulesi buraya girer
    for x, y in o.KULE:
        k += [sil(x, y, 0, 40, o.GECIS["M3"] / 2), sil(x, y, o.UST - 1.65, o.UST + .05, 1.6, 3.25)]
    cx, cy = o.IZGARA
    k.append(prizma(altigen(cx, cy, 41.0), 20, 40))                                           # üfleç ağzı (ızgara ayrı parça)
    k += [sil(x, y, 20, 40, o.GECIS["M2"] / 2) for x, y in VIDA_IZGARA]
    k += [sil(x, y, o.UST - 1.0, o.UST + .05, 1.15, 2.15) for x, y in VIDA_IZGARA]
    # sıcak hava: Pi soğutucusunun kanat ucu ve düşürücünün üstü
    k += [prizma(yuvarla([(x - 1.6, 3.5), (x + 1.6, 3.5), (x + 1.6, 17), (x - 1.6, 17)], 1.5), 20, 40) for x in range(-51, -8, 6)]
    k += [prizma(yuvarla([(-122, y - 1.6), (-98, y - 1.6), (-98, y + 1.6), (-122, y + 1.6)], 1.5), 20, 40) for y in range(30, 79, 6)]
    k += [pencere_x(y - 1.6, y + 1.6, 14, 25, D["x0"] - 1, I["x0"] + 1, 1.5) for y in range(20, 75, 6)]
    e = o.ESP
    k.append(kutu(e["x"] - 9.5, e["x"] + 9.5, e["y"] - 17, e["y"] - 11, 20, 40, 2.8))         # BOOT ve RST'ye uç sokulur
    return bitir(cikar(g, *k, *_agizlar()), "kutu_kapak")


def izgara():
    """Üflecin emdiği ağız: altıgen petek, içeriden oturur, üç M2 vidayla tutulur. Toz birikince sökülür."""
    cx, cy = o.IZGARA
    flans = [(x, y) for x, y in daire(cx, cy, 28.5, 6, R(30))]
    g = ekle(prizma(yuvarla(flans, 4), o.IC_Z - 3.2, o.IC_Z), prizma(altigen(cx, cy, 40.6), o.IC_Z - 1, o.UST))
    adim, duz = 7.6, 5.8
    k = []
    for i in range(-3, 4):
        for j in range(-3, 4):
            x, y = adim * (i + j / 2), adim * j * math.sqrt(3) / 2
            if max(abs(x * math.cos(R(a)) + y * math.sin(R(a))) for a in (0, 60, 120)) < 15.2 + 1e-6:
                k.append(prizma(altigen(cx + x, cy + y, duz, R(30)), 20, 40))
    k += [sil(x, y, 20, o.IC_Z + .01, o.SOMUN["M2"] / 2, k=20) for x, y in VIDA_IZGARA]
    return bitir(cikar(g, *k), "izgara")


# ---------------------------------------------------------------- ESP32 ayakları
def esp_ayak(uc, tur):
    """Yerel eksen: u karta dik (ortası 0), v USB kenarından antene; sonra kutuya taşınır. İğneler ve fişleri iki sıranın altında serbest kalır."""
    e, W = o.ESP, o.ESP_EN[tur]
    z0, zk = o.TABAN + 3, e["z"]
    dis, zt = W / 2 + .25, zk + e["kart"] + .2
    p = []
    if uc == "usb":
        p.append(kutu(-8, 8, .4, 18, z0, z0 + 2.8))                                         # vidalı taban
        p.append(kutu(-dis + 1.45, dis - 1.45, .4, 6.0, z0, zk))                            # kartın oturduğu takoz
        p.append(kutu(-dis - 1.8, dis + 1.8, .4, 6.0, z0, z0 + 3))
        for s in (-1, 1):                                                                   # esneyen yanak ve tırnak
            tirnak = [(dis, z0), (dis + 1.8, z0), (dis + 1.8, zt + 2.2), (dis + .9, zt + 2.2), (dis - .75, zt + .5), (dis - .75, zt), (dis, zt)]
            p.append(prizma([(s * u, z) for u, z in tirnak], -6.0, -.4, Y_YON))
            p.append(kutu(*sorted((s * (W / 2 - 1.35), s * (dis + 1.8))), -2.0, -.2, z0, zt + 1.0))        # kart dışarı kaymasın
            p.append(kutu(*sorted((s * dis, s * (dis + 1.8))), -.3, .5, z0, zt + 1.0))
        slot = (8.8, 15.2)
    else:
        L = e["boy"]
        p.append(kutu(-8, 8, 42.0, L + 2.2, z0, z0 + 2.8))
        p.append(kutu(-8.5, 8.5, 55.5, L - .1, z0, zk))
        p.append(kutu(-W / 2, W / 2, L + .2, L + 2.2, z0, z0 + 3))
        p.append(kutu(-8.5, 8.5, L - .2, L + 2.2, z0, zk - .2))
        p.append(kutu(-8.5, 8.5, L + .2, L + 2.2, z0, zk + 1.3))                            # modülün taşan ucu bunun üstünde
        for s in (-1, 1):
            tirnak = [(L + .2, z0), (L + 2.2, z0), (L + 2.2, zt + 2.2), (L + 1.2, zt + 2.2), (L - .5, zt + .5), (L - .5, zt), (L + .2, zt)]
            a, b = sorted((s * 9.9, s * (W / 2)))
            p.append(prizma(tirnak, a, b, X_YON))
        slot = (43.7, 53.9)
    g = ekle(p[0], *p[1:])
    g = cikar(g, kutu(-GEC, GEC, slot[0], slot[1], 0, 40, GEC - .01))
    g.data.transform(Matrix.Translation((e["x"], e["y"], 0)) @ Matrix.Rotation(math.pi, 4, "Z"))
    return bitir(g, "esp_ayak_%s_%s" % (uc, tur))


GEC = o.GECIS["M3"] / 2


# ---------------------------------------------------------------- taban levhası
def taban():
    """Kutunun altına dört vidayla gelir, şasiye kendisi bağlanır: M3 yarığı, kablo bağı, 20 mm cırt bant ya da çift taraflı bant."""
    x0, x1 = o.KULE[2][0] - o.KULE_R - o.LEV["kulak"], o.KULE[0][0] + o.KULE_R + o.LEV["kulak"]
    y0, y1 = o.KULE[1][1] - o.KULE_R, o.KULE[0][1] + o.KULE_R
    z = o.LEV["z"]
    g = pahli(x0, x1, y0, y1, -z, 0, 7, ust=.8, alt=.6)
    k = []
    for x, y in o.KULE:
        k += [sil(x, y, -z - 1, 1, GEC), sil(x, y, -z - .05, -z + 1.65, 3.25, 1.6)]
    for x in (x0 + 5.6, x1 - 5.6):
        for y in (o.KULE[1][1] + 11, o.KULE[0][1] - 11):
            k.append(kutu(x - GEC, x + GEC, y - 8, y + 8, -z - 1, 1, GEC - .01))
        m = (y0 + y1) / 2
        k.append(kutu(x - 2, x + 2, m - 11, m + 11, -z - 1, 1, 1.5))
    k.append(kutu(o.DUS["x"] - 9, o.DUS["x"] + 9, 31, 76, -z - 1, 1, 4))
    for a in (-88, -47):                                                                     # hafiflik; kenarlarda bant için düz yüzey kalır
        k.append(kutu(a, a + 34, 18, 65, -z - 1, 1, 6))
    return bitir(cikar(g, *k), "taban")


# ---------------------------------------------------------------- kamera: ayak + çerçeve + topuz
def kamera_cerceve():
    """Yerel eksen (kamera_yer() dünyaya taşır): x yana, y yukarı, z merceğin baktığı yön; z = 0 kartın ön yüzü, x = y = 0 mercek ekseni."""
    c, k = o.CER, o.KAM
    h, ic = c["dis"] / 2, k["kart"] / 2 + c["pay"]
    g = loft([(dort(-h, h, -h, h, 4), -k["arka"]), (dort(-h, h, -h, h, 4), c["on"] - 1.6), (dort(-h + 1.6, h - 1.6, -h + 1.6, h - 1.6, 2.4), c["on"])])
    g = ekle(g, sil_x(0, c["mil_z"], -c["mil_x"], c["mil_x"], 3.7))
    kes = [prizma(dort(-ic, ic, -ic, ic, .6), -20, 0), prizma(dort(-7.95, 7.95, -7.95, 7.95, 1), -1, 20)]
    kes += [kutu(-10.5, 10.5, -2.8, 2.8, -1, 2.9, 1.0)]                                      # mercek yuvasının vida kulakları
    kes += [kutu(-6.0, 6.0, -40, -7, -20, 20)]                                               # kablo fişi aşağı çıkar
    d = k["delik"] / 2
    kes += [sil(sx * d, sy * d, -1, 5.6, o.SOMUN["M2"] / 2, k=20) for sx in (-1, 1) for sy in (-1, 1)]
    for s in (-1, 1):
        a, b = sorted((s * (c["mil_x"] + 1), s * (c["mil_x"] - o.MIL_VIDA["delik"])))
        kes.append(sil_x(0, c["mil_z"], a, b, SOM))
    return bitir(cikar(g, *kes), "kamera_cerceve")


def kamera_yer(derece=0.0):
    """Çerçevenin yerel ekseninden ayağın eksenine: +y ileri, +z yukarı, mil z = AYAK.mil. Artı derece yukarı bakar."""
    M = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))                    # x → −x, y → z, z → y
    return Matrix.Translation((0, 0, o.AYAK["mil"])) @ Matrix.Rotation(R(derece), 4, "X") @ M @ Matrix.Translation((0, 0, -o.CER["mil_z"]))


def kamera_ayak():
    a, c = o.AYAK, o.CER
    x0 = c["mil_x"] + a["bosluk"]
    x1 = x0 + a["kol"]
    g = pahli(-a["en"] / 2, a["en"] / 2, -a["arka"], a["on"], 0, a["taban"], 6, ust=.8)
    p = []
    kol = yuvarla([(-19, a["taban"] - 1), (9.5, a["taban"] - 1), (6.4, a["mil"] + 1), (5.0, a["mil"] + 6.8), (-5.0, a["mil"] + 6.8), (-6.4, a["mil"] + 1)], [0, 0, 6, 4, 4, 6])
    for s in (-1, 1):
        p.append(prizma(kol, *sorted((s * x0, s * x1)), X_YON))
        for y in (-14.5, 5.5):                                                                # dış payandalar
            pay = [(s * (x1 - .5), a["taban"] - 1), (s * (x1 + 5), a["taban"] - 1), (s * (x1 + 5), a["taban"]), (s * (x1 - .5), a["taban"] + 9)]
            p.append(prizma(pay, -y - 1.2, -y + 1.2, Y_YON))
    g = ekle(g, *p)
    k = [sil_x(0, a["mil"], -40, 40, GEC)]
    k.append(kutu(-12, 12, -14, 5, -1, 10, 4))                                               # orta boşluk: kablo buradan arkaya döner
    k.append(kutu(-8, 8, -26 - GEC, -26 + GEC, -1, 10, GEC - .01))                           # M3 yarığı
    for s in (-1, 1):
        k += [sil(s * 27.5, y, -1, 10, GEC) for y in (-28.0, -11.0, 6.0)]
        k += [kutu(s * 15.5 - 1.5, s * 15.5 + 1.5, -30, -22, -1, 10, 1.2)]                   # kablo bağı
    return bitir(cikar(g, *k), "kamera_ayak")


def topuz():
    """Kırmızı eğim topuzu: M3 × 16 imbus başlı vida içine çekilir ve yapıştırılır. Yerel eksen z; z = 0 kola değen yüz."""
    n, k = 120, []
    p = [(9.0 + .55 * math.cos(6 * 2 * math.pi * i / n)) for i in range(n)]
    cev = lambda t: [((q - t) * math.cos(2 * math.pi * i / n), (q - t) * math.sin(2 * math.pi * i / n)) for i, q in enumerate(p)]        # noqa: E731
    g = loft([(daire(0, 0, 5.2, n), 0), (daire(0, 0, 5.2, n), 1.6), (cev(0), 3.0), (cev(0), 8.4), (cev(1.1), 9.5)])
    k += [sil(0, 0, -1, 20, GEC), sil(0, 0, o.MIL_VIDA["yuva"], 20, 2.95)]
    return bitir(cikar(g, *k), "kamera_topuz")


# ---------------------------------------------------------------- set ve baskı yönü
YAP = {"kutu_alt": alt_govde, "kutu_kapak": kapak, "izgara": izgara, "taban": taban, "kamera_ayak": kamera_ayak, "kamera_cerceve": kamera_cerceve,
       "kamera_topuz": topuz, **{"esp_ayak_%s_%s" % (u, t): (lambda u=u, t=t: esp_ayak(u, t)) for u in ("usb", "anten") for t in ("25", "28")}}
TERS = Matrix.Rotation(math.pi, 4, "X")
BASKI = {"kutu_kapak": TERS, "kamera_cerceve": TERS, "kamera_topuz": TERS}                                        # düz yüzü tablaya; ötekiler durduğu gibi basılır


def temizle():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def hepsi():
    return {ad: f() for ad, f in YAP.items()}


def tablaya(me, ad):
    me = me.copy()
    me.transform(BASKI.get(ad, Matrix.Identity(4)))
    b = [min(v.co[i] for v in me.vertices) for i in range(3)], [max(v.co[i] for v in me.vertices) for i in range(3)]
    me.transform(Matrix.Translation((-(b[0][0] + b[1][0]) / 2, -(b[0][1] + b[1][1]) / 2, -b[0][2])))
    return me


def yaz(yer):
    os.makedirs(yer, exist_ok=True)
    for ad, ob in hepsi().items():
        me = tablaya(ob.data, ad)
        t = bpy.data.objects.new("stl", me)
        bpy.context.scene.collection.objects.link(t)
        bpy.ops.object.select_all(action="DESELECT")
        t.select_set(True)
        bpy.context.view_layer.objects.active = t
        bpy.ops.wm.stl_export(filepath=os.path.join(yer, ad + ".stl"), export_selected_objects=True, global_scale=1.0, forward_axis="Y", up_axis="Z")
        b = [max(v.co[i] for v in me.vertices) - min(v.co[i] for v in me.vertices) for i in range(3)]
        bm = bmesh.new()
        bm.from_mesh(me)
        print("STL %-20s %6.1f × %5.1f × %4.1f mm  %6.1f cm³" % (ad, *b, bm.calc_volume() / 1000))
        bm.free()
        bpy.data.objects.remove(t)


if __name__ == "__main__":
    temizle()
    yaz(sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(o.BURASI, "stl"))
