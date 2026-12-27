# -*- coding: utf-8 -*-
"""Takma setinin geometri testi:  Blender -b -P test_takma.py   (çıkış kodu 0 = geçti)
Önce takma.py çalışmış olmalı: stl/ içindeki dosyalar da bugünkü ölçülerle karşılaştırılır. Gerçek baskı ve gerçek parça denenmedi."""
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
import takma as t                                                               # noqa: E402
import zarf as z                                                                # noqa: E402

say = hata = 0


def bak(ad, tamam, ek=""):
    global say, hata
    say += 1
    if not tamam:
        hata += 1
        print("HATA  %s  %s" % (ad, ek))


def bm_(ob_or_me):
    bm = bmesh.new()
    bm.from_mesh(getattr(ob_or_me, "data", ob_or_me))
    return bm


def hacim(me):
    bm = bm_(me)
    v = bm.calc_volume(signed=True)
    bm.free()
    return v


def kesisim(a, b):
    """iki kapalı katının ortak hacmi, mm³"""
    A, B = [[(min(v.co[i] for v in q.data.vertices), max(v.co[i] for v in q.data.vertices)) for i in range(3)] for q in (a, b)]
    if any(A[i][1] <= B[i][0] + 1e-4 or B[i][1] <= A[i][0] + 1e-4 for i in range(3)):
        return 0.0
    m = a.modifiers.new("t", "BOOLEAN")
    m.operation, m.object, m.solver = "INTERSECT", b, "MANIFOLD"
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(a.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    a.modifiers.clear()
    return abs(hacim(me)) if me.polygons else 0.0


def temiz(ad, a, b, izin=.02):
    v = kesisim(a, b)
    bak(ad, v <= izin, "ortak hacim %.2f mm³" % v)


def kopya(ob, M):
    y = bpy.data.objects.new("kopya", ob.data.copy())
    y.data.transform(M)
    bpy.context.scene.collection.objects.link(y)
    return y


def en_ince(ob, n=6000):
    """Yüzeyden içeri ışın: karşı yüze uzaklık. Yalnız karşılıklı (±25°) yüzler sayılır; pah ve kenar uçları duvar değildir."""
    bm = bm_(ob)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    ag = BVHTree.FromBMesh(bm)
    r, yuz = random.Random(1), list(bm.faces)
    alan = [f.calc_area() for f in yuz]
    sec = r.choices(yuz, alan, k=n) + yuz                                     # küçük yüzler de en az bir kez
    en = (99, None)
    for f in sec:
        a, b, c = (v.co for v in f.verts)
        if f.calc_area() < .02:
            continue
        u, w = r.random(), r.random()
        if u + w > 1:
            u, w = 1 - u, 1 - w
        p = a + (b - a) * u + (c - a) * w
        q, nn, _i, d = ag.ray_cast(p - f.normal * 1e-3, -f.normal)
        if q is not None and nn.dot(f.normal) < -math.cos(math.radians(25)) and d < en[0]:
            en = (d + 1e-3, tuple(round(v, 1) for v in p))
    bm.free()
    return en


t.temizle()
P = t.hepsi()
print("parça: %d" % len(P))

# ---- 1. her parça: kapalı, tek gövde, tablaya sığar, ince yer yok, STL güncel
for ad, ob in P.items():
    bm = bm_(ob)
    bak(ad + " kapalı yüzey", all(len(e.link_faces) == 2 for e in bm.edges) and all(len(v.link_faces) > 2 for v in bm.verts), str(sum(len(e.link_faces) != 2 for e in bm.edges)))
    bak(ad + " hacim artı", bm.calc_volume(signed=True) > 100)
    gor, yig, ada = set(), [], 0
    for v in bm.verts:
        if v.index in gor:
            continue
        ada += 1
        yig = [v]
        while yig:
            q = yig.pop()
            if q.index not in gor:
                gor.add(q.index)
                yig += [e.other_vert(q) for e in q.link_edges]
    bak(ad + " tek gövde", ada == 1, "%d ada" % ada)
    bm.free()
    me = t.tablaya(ob.data, ad)
    b = [max(v.co[i] for v in me.vertices) for i in range(3)]
    bak(ad + " tablaya sığar", 2 * b[0] <= o.TABLA and 2 * b[1] <= o.TABLA and b[2] <= 250, str(b))
    taban = sum(p.area for p in me.polygons if p.normal.z < -.99 and abs(p.center.z) < .01)
    bak(ad + " tablaya düz oturur", taban > 60, "%.0f mm²" % taban)
    d, yer = en_ince(ob)
    print("  %-20s en ince %.2f mm %s, tabla yüzü %.0f mm²" % (ad, d, yer, taban))
    bak(ad + " duvar", d >= o.EN_INCE - .01, "%.2f mm %s" % (d, yer))
    yol = os.path.join(o.BURASI, "stl", ad + ".stl")
    if os.path.exists(yol):
        once = set(bpy.data.objects)
        bpy.ops.wm.stl_import(filepath=yol, forward_axis="Y", up_axis="Z")
        s = (set(bpy.data.objects) - once).pop()
        bak(ad + " STL güncel", abs(hacim(s) - hacim(me)) < .002 * hacim(me) + .5 and all(abs(x - y) < .02 for x, y in zip(s.dimensions, [2 * b[0], 2 * b[1], b[2]])), "takma.py'yi yeniden çalıştır")
        bpy.data.objects.remove(s)
    else:
        bak(ad + " STL var", False)

# ---- 2. parçalar birbirine ve elektroniğe girmez
alt, kap, izg, tab = P["kutu_alt"], P["kutu_kapak"], P["izgara"], P["taban"]
KUTU = {"alt": alt, "kapak": kap, "izgara": izg, "taban": tab}
el = {"pi_" + k: v for k, v in z.pi5().items()}
el.update({"dus_" + k: v for k, v in z.dusurucu().items()})
temiz("alt × kapak", alt, kap)
temiz("kapak × ızgara", kap, izg)
temiz("alt × taban", alt, tab)
for a, g in KUTU.items():
    for k, e in el.items():
        temiz("%s × %s" % (a, k), g, e)
for tur in o.ESP_EN:
    esp = z.esp32(tur)
    ay = [P["esp_ayak_%s_%s" % (u, tur)] for u in ("usb", "anten")]
    temiz("ayaklar birbirine %s" % tur, *ay)
    for a in ay:
        for b, g in KUTU.items():
            temiz("%s × %s" % (a.name, b), a, g)
        for k, e in {**esp, **el}.items():
            temiz("%s × %s" % (a.name, k), a, e)
    for k, e in esp.items():
        for b, g in {**KUTU, **el}.items():
            temiz("esp%s %s × %s" % (tur, k, b), e, g)

# ---- 3. kart gerçekten taşınıyor: altına 0,3 mm indirilince ayağa değer
in_ = Matrix.Translation((0, 0, -.3))
bak("Pi dört ayağa oturur", kesisim(alt, kopya(el["pi_kart"], in_)) > 5)
bak("düşürücü raya oturur", kesisim(alt, kopya(el["dus_kart"], in_)) > 20)
for tur in o.ESP_EN:
    k = kopya(z.esp32(tur)["kart"], in_)
    for u in ("usb", "anten"):
        bak("ESP32 %s ayağına oturur %s" % (u, tur), kesisim(P["esp_ayak_%s_%s" % (u, tur)], k) > 5)
        y = kopya(z.esp32(tur)["kart"], Matrix.Translation((0, 0, .6)))
        bak("ESP32 %s tırnağı tutar %s" % (u, tur), kesisim(P["esp_ayak_%s_%s" % (u, tur)], y) > .1)

# ---- 4. fişler: takılı fiş ve takma yolu boş; açıklığın karşısında kapak yok
fis = z.fisler()
for k, f in fis.items():
    for b, g in KUTU.items():
        temiz("fiş %s × %s" % (k, b), f, g)
ad = list(fis)
for i, a in enumerate(ad):                                                                   # yan yana iki fiş birlikte takılı
    for b in ad[i + 1:]:
        temiz("fiş %s × fiş %s" % (a, b), fis[a], fis[b])

# ---- 5. montaj: kapak yukarıdan düz iner, Pi düz iner, vidalara tornavida ulaşır
esp = z.esp32("28")
for h in (.5, 2, 4, 6, 8, 10, 13, 16, 20, 25):
    M = Matrix.Translation((0, 0, h))
    kk = kopya(kap, M)
    for k, e in {**el, **{"esp_" + q: v for q, v in esp.items()}, "alt": alt}.items():
        temiz("kapak %g mm yukarıda × %s" % (h, k), kk, e)
    for k in ("pi_kart", "pi_microsd", "pi_usbc", "pi_usb2", "pi_ethernet"):
        temiz("%s %g mm yukarıda × alt" % (k, h), kopya(el[k], M), alt)
vid = z.vidalar()
for k, v in vid.items():
    for b, g in {**KUTU, "ayak": P["kamera_ayak"], "cerceve": kopya(P["kamera_cerceve"], t.kamera_yer(0)), **({"esp1": P["esp_ayak_usb_28"], "esp2": P["esp_ayak_anten_28"]} if k.startswith("esp") else {})}.items():
        if k.startswith("mil") != (b in ("ayak", "cerceve")):
            continue
        temiz("vida %s × %s" % (k, b), v, g)
for i in range(4):
    bak("kapak ve taban vidası %d çarpışmaz" % i, kesisim(vid["kapak%d" % i], vid["taban%d" % i]) == 0)
for k, v in z.tornavida().items():
    for b, g in {"alt": alt, **{q: e for q, e in el.items() if q not in ("pi_kart",)}}.items():
        temiz("tornavida %s × %s" % (k, b), v, g)

# ---- 6. hava: üfleç ağzı ve sıcak hava çıkışı
def acik(ob, x0, x1, y0, y1, yon, uz, adim=.5):
    """Işık geçen alan (mm²): verilen dikdörtgende ızgara ışınları."""
    bm = bm_(ob)
    ag = BVHTree.FromBMesh(bm)
    bm.free()
    n, x = 0, x0
    while x < x1:
        y = y0
        while y < y1:
            p = Vector((x, y, 27)) if yon == "z" else Vector((o.IC["x0"] + 3, x, y))
            if ag.ray_cast(p, Vector((0, 0, 1)) if yon == "z" else Vector((-1, 0, 0)), uz)[0] is None:
                n += 1
            y += adim
        x += adim
    return n * adim * adim


cx, cy = o.IZGARA
emis = acik(izg, cx - 20, cx + 20, cy - 21, cy + 21, "z", 10)
cikis = acik(kap, -54, -6, 2, 18.5, "z", 10)
dus = acik(kap, -123, -97, 27, 80, "z", 10) + acik(kap, 16, 80, 12, 27, "x", 10)
print("hava: üfleç ağzı %.0f mm² (soğutucunun deliği 346), Pi çıkışı %.0f, düşürücü %.0f" % (emis, cikis, dus))
bak("ızgara üfleci kısmıyor", emis >= 1.3 * 346, "%.0f mm²" % emis)
bak("Pi sıcak hava çıkışı", cikis >= 250, "%.0f mm²" % cikis)
bak("düşürücü havası", dus >= 600, "%.0f mm²" % dus)

# ---- 7. kamera: bütün eğimlerde boş; mercek önü açık; topuz döner
ayk = P["kamera_ayak"]
for a in range(o.EGIM[0], o.EGIM[1] + 1, 5):
    c = kopya(P["kamera_cerceve"], t.kamera_yer(a))
    temiz("çerçeve %d° × ayak" % a, c, ayk)
    for k, e in z.kamera(a).items():
        temiz("kamera %s %d° × çerçeve" % (k, a), e, c)
        temiz("kamera %s %d° × ayak" % (k, a), e, ayk)
    koni = t.sil(0, 0, o.KAM["mercek"] - .5, 60, 7.2, 7.2 + 44 * math.tan(math.radians(o.KAM["goz"] / 2)))
    koni.data.transform(t.kamera_yer(a))
    temiz("görüş %d° × ayak" % a, koni, ayk)
    temiz("görüş %d° × çerçeve" % a, koni, c)
for s in (-1, 1):
    for a in range(0, 60, 15):
        temiz("topuz %d° × ayak" % a, kopya(P["kamera_topuz"], z.topuz_yer(s) @ Matrix.Rotation(math.radians(a), 4, "Z")), ayk)

def icinde(ag, p):
    """ışın kaç yüz geçiyor: tek sayıysa nokta katının içinde"""
    n, y = 0, Vector((.213, .137, 1)).normalized()
    while True:
        q = ag.ray_cast(p, y)[0]
        if q is None:
            return n % 2 == 1
        n, p = n + 1, q + y * 1e-4


m = o.MIL_VIDA
gir = m["boy"] - m["yuva"] - m["rondela"] - o.AYAK["kol"] - o.AYAK["bosluk"]
bak("mil vidası somuna yeter, dibe vurmaz", 4.0 <= gir <= m["delik"], "%.1f mm girer" % gir)

# ---- 8. gerçekçi elektronik modelleri (blender/v3) de duvarın içine girmez
import model as mo                                                              # noqa: E402
for ad_, ob in mo.elektronik().items():
    for b, g in {**KUTU, "ayak1": P["esp_ayak_usb_25"], "ayak2": P["esp_ayak_anten_25"]}.items():
        bm = bm_(g)
        ag = BVHTree.FromBMesh(bm)
        bm.free()
        ic, nok = 0, []
        for v in ob.data.vertices:
            if (ag.find_nearest(v.co, 3)[3] or 0) > .2 and icinde(ag, v.co):
                ic += 1
                nok.append(tuple(round(c, 1) for c in v.co))
        bak("model %s × %s" % (ad_, b), ic == 0, "%d nokta içeride %s" % (ic, nok[:6]))

print("TAKMA TESTİ: %d denetim, %d hata" % (say, hata))
sys.stdout.flush()
os._exit(bool(hata))
