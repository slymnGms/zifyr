# -*- coding: utf-8 -*-
"""
demet.py - kablo demeti araclari (elektronik, sasi, isiklar ve kablolar modulleri ortak kullanir).

  soket(g, ad, tip, p, a, u)   kart uzerine soket cizer ve kaydeder: agiz merkezi p, takma ekseni a (soketten
                               disari, birim), fisin "yukari" ekseni u. Kayit anchors.json'a 'soketler' olarak yazilir.
  Demet(coll, grup, S)         bir katmanin kablolari: .kablo() fis + duz kuyruk + koseleri yuvarlatilmis yol,
                               .klips(), .spiral(), .denetle() (gecis / hizalama / komsu mesafesi tablolari)
  engeller(moduller)           out/<modul>.blend dosyalarindan carpisma agaci (BVH) + ucgen -> nesne adi

Olculer cm. Fis olculeri gercek parcalardan (JST-XH/SH/SM, USB-A/C, servo, XT30).

v3 (v2/src/demet.py'den kopyalandi, burada gelisir):
  * bukulme yaricapi >= 5 x cap ve fis arkasi duz kuyruk >= 1.5 cm denetimde HATA sayilir
  * Demet.kablo kuyrugu kendisi uzatir (kose yayi kuyruktan yemesin), parcalara bolunebilir (hareketli parcalar)
  * Demet.sarmal: iki nokta arasinda esneyen sarmal kablo (rig'de STRETCH_TO baglantisi)
  * Engel.sonda / Engel.dikey: isin ve dikey bosluk sondasi; Engel.serbest
  * kablo - yabanci fis govdesi carpismasi da denetlenir
"""
import bpy
import bmesh
import math
import os
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import ortak as o
from ortak import G

# ----------------------------------------------------------------------------
# Fis / soket olculeri
#   kes  : fis govdesi kesiti (genislik = a x u ekseni, kalinlik = u ekseni)
#   ins  : soketin icine giren boy (takma derinligi)
#   L    : agizdan disarida kalan govde boyu
#   bot  : daralan makaron boyu
# ----------------------------------------------------------------------------
def _xh(n):
    return dict(kes=(.25 * (n - 1) + .47, .45), ins=.62, L=.36, bot=.40, mat='jst', sok=(.25 * (n - 1) + .59, .80, .60))


FIS = {
    'xh2': _xh(2), 'xh3': dict(_xh(3), aci=(.97, .68, .45)),      # aci: dik fisin uc ince teli govdenin ustunde tek tek yana kirilir (yan modul karti)
    'xh4': _xh(4), 'xh5': _xh(5), 'xh6': _xh(6), 'xh8': _xh(8),
    'sh4': dict(kes=(.58, .20), ins=.30, L=.15, bot=.28, mat='jst', sok=(.70, .43, .30)),
    # kilitli JST GH, 1,25 mm. aci: kisa ince teller fisin hemen arkasinda tek tek 90 derece kirilir, makaronla baglanir (kamera ve motor karti)
    **{'gh%d' % n: dict(kes=(.125 * n + .28, .32), ins=.30, L=.25, bot=.30, mat='jst', sok=(.125 * n + .40, .60, .41), kabuk=(.125 * n + .28, .32), aci=(.125 * n + .28, .55 if n < 8 else .60, .36), bot_k=1.2) for n in (2, 3, 4, 5, 8, 10, 15)},
    # ortak fisin (gh15, gh10) bir kabloya dusen 5 gozu: bloklar yan yana tek govde olur
    'gh5p': dict(kes=(.62, .32), ins=.30, L=.25, bot=.30, mat='jst', kabuk=(.62, .32), aci=(.62, .55, .36), bot_k=1.2),
    'ph4': dict(kes=(.80, .30), ins=.35, L=.20, bot=.30, mat='jst', sok=(.92, .45, .42)),
    'servo': dict(kes=(.76, .25), ins=.62, L=.78, bot=.0, mat='chip', pin=3),
    'dp4': dict(kes=(1.02, .25), ins=.62, L=.78, bot=.0, mat='chip', pin=4),      # 4'lu dupont (HC-SR04)
    'sm2': dict(kes=(.78, .63), ins=1.40, L=1.00, bot=.40, mat='jst', sok=(.80, 2.10, .65)),
    'xt60': dict(kes=(1.58, .82), ins=.80, L=1.60, bot=.50, mat='xt60', sok=(1.60, 1.20, .84)),
    'vh3': dict(kes=(1.17, .68), ins=.75, L=.50, bot=.45, mat='jst', sok=(1.36, .95, .85)),     # JST-VH 3.96 mm, 10 A
    'vh2': dict(kes=(.78, .68), ins=.75, L=.50, bot=.45, mat='jst', sok=(.97, .95, .85)),
    'xt30': dict(kes=(1.00, .50), ins=.55, L=1.05, bot=.50, mat='xt60', sok=(1.02, 1.60, .52)),
    'sm3': dict(kes=(1.03, .63), ins=1.40, L=1.00, bot=.40, mat='jst', sok=(1.05, 2.10, .65)),
    'usb_a': dict(kes=(1.60, .72), ins=1.15, L=2.20, bot=.60, mat='chip', kabuk=(1.20, .45),
                  aci=(1.50, .95, .68)),          # acili govde: (genislik, derinlik, kalinlik)
    'usb_c': dict(kes=(.95, .50), ins=.65, L=1.80, bot=.60, mat='chip', kabuk=(.83, .25),
                  aci=(1.05, .85, .55), sok=(.90, .73, .32)),
    'mf6': dict(kes=(1.0, .72), ins=.7, L=.55, bot=.40, mat='jst', sok=(1.15, .95, .85)),     # Molex Micro-Fit 3.0 2x3
    'mf10': dict(kes=(1.6, .72), ins=.7, L=.55, bot=.40, mat='jst', sok=(1.75, .95, .85)),    # Molex Micro-Fit 3.0 2x5
    'bmi8': dict(kes=(2.2, 1.0), ins=.9, L=.4, bot=.0, mat='jst', sok=(2.3, 1.15, .44)),      # Molex Mini-Fit BMI 2x4 (kor gecme)
    # 3. tur (elektrik/netlist.json aileleri). sok = (genislik, derinlik, yukseklik) kart basligi; kes = fis govdesi kesiti
    'mf8': dict(kes=(1.30, .72), ins=.7, L=.55, bot=.40, mat='jst', sok=(1.40, .95, 1.05)),     # Micro-Fit 3.0 2x4
    'nf8d': dict(kes=(1.05, .66), ins=.6, L=.55, bot=.35, mat='chip', sok=(1.15, .90, .86), kabuk=(1.05, .66), aci=(1.05, .80, .66)),    # Nano-Fit 2x4 (anahtar A siyah)
    'nf8e': dict(kes=(1.05, .66), ins=.6, L=.55, bot=.35, mat='nylon', sok=(1.15, .90, .86)),   # Nano-Fit 2x4 (anahtar B dogal)
    'nf6d': dict(kes=(.80, .66), ins=.6, L=.55, bot=.35, mat='chip', sok=(.90, .90, .86)),      # Nano-Fit 2x3 (A)
    'nf6e': dict(kes=(.80, .66), ins=.6, L=.55, bot=.35, mat='nylon', sok=(.90, .90, .86)),     # Nano-Fit 2x3 (B)
    'nf8': dict(kes=(2.05, .45), ins=.6, L=.55, bot=.35, mat='chip', sok=(2.15, .90, .62)),     # Nano-Fit 1x8
    'nf7': dict(kes=(1.80, .45), ins=.6, L=.55, bot=.35, mat='chip', sok=(1.90, .90, .62)),
    'nf5': dict(kes=(1.30, .45), ins=.6, L=.55, bot=.35, mat='chip', sok=(1.40, .90, .62)),
    'nf4': dict(kes=(1.05, .45), ins=.6, L=.55, bot=.35, mat='chip', sok=(1.15, .90, .62), kabuk=(1.05, .45), aci=(1.05, .80, .45)),
    'nf3': dict(kes=(.80, .45), ins=.6, L=.55, bot=.35, mat='chip', sok=(.90, .90, .62), kabuk=(.80, .45), aci=(.80, .80, .45)),      # aci: yan kartin dik fisi, teller fisin arkasinda yana kirilir
    'nf4d': dict(kes=(.55, .66), ins=.6, L=.55, bot=.35, mat='chip', sok=(.65, .90, .86)),      # Nano-Fit 2x2
    'mfv2': dict(kes=(.70, .45), ins=.6, L=.60, bot=.40, mat='jst', sok=(1.02, .70, .64), kabuk=(.70, .45), aci=(.70, .90, .50)),      # Micro-Fit 1x2 dik (kamera kartinin 12 V'u)
    'nf2': dict(kes=(.55, .45), ins=.6, L=.55, bot=.35, mat='chip', sok=(.65, .90, .62)),
    'ph2': dict(kes=(.50, .30), ins=.35, L=.20, bot=.30, mat='jst', sok=(.59, .45, .42)),
    'ph3': dict(kes=(.70, .30), ins=.35, L=.20, bot=.30, mat='jst', sok=(.79, .45, .42)),
    'ph5': dict(kes=(1.10, .30), ins=.35, L=.20, bot=.30, mat='jst', sok=(1.19, .45, .60), kabuk=(1.10, .30), aci=(1.10, .60, .34)),     # acil durdurma fisi (ANA KART X10), dik
    'ph6': dict(kes=(1.30, .30), ins=.35, L=.20, bot=.30, mat='jst', sok=(1.39, .45, .42), kabuk=(1.30, .30), aci=(1.30, .60, .34)),     # genisleme fisi (F_EK, R_EK). aci: teller govdenin hemen arkasinda tek tek 90 derece kirilir, makaronla baglanir
    'rj45': dict(kes=(1.17, .82), ins=1.2, L=.95, bot=.50, mat='chip', kabuk=(1.17, .82), aci=(1.35, 1.20, 1.00)),      # ag fisi; acili govde (T)
    'mermi': dict(kes=(.5, .5), ins=.6, L=1.0, bot=.4, mat='gold'),                            # 4 mm mermi fis (motor fazi)
    'vida': dict(ins=.45, bot=.0),
    'lehim': dict(ins=.0, bot=.40),
}


def cerceve(a, u):
    """Soket eksen takimi (3x3, sutunlar): X = a x u, Y = a (disari), Z = u."""
    a = Vector(a).normalized()
    x = a.cross(Vector(u))
    x.normalize()
    z = x.cross(a)
    return Matrix((x, a, z)).transposed()


SOKETLER = {}
_AKTIF = [SOKETLER]


def yeni_kayit():
    """Modul basina soket kaydi (anchors.json'a 'soketler' olarak yazilir)."""
    _AKTIF[0] = {}
    return _AKTIF[0]


def soket(g, ad, tip, p, a, u, ciz=True, kayit=None, govde=None):
    """g'nin yerel koordinatlarinda soket; dunya koordinatlariyla kaydedilir. govde: (en, derinlik[, yukseklik]) cm, FIS'teki kutunun yerine (cizilmis PCB'nin gercek kilifi)."""
    p, a, u = Vector(p), Vector(a).normalized(), Vector(u).normalized()
    R = cerceve(a, u)
    sp = FIS[tip]
    if ciz:
        def bx(c, size, m):
            g.box(p + R @ Vector(c), size, m, rot=R)
        if 'sok' in sp and not tip.startswith(('usb', 'xt', 'sm')):
            w, d, h = (*govde, sp['sok'][2])[:3] if govde else sp['sok']
            bx((0, -d / 2, 0), (w, d, h), 'jst')
            bx((0, -.012, 0), (w - .14, .03, h - .16), 'chip')
        elif tip == 'usb_c':
            w, d, h = sp['sok']
            bx((0, -d / 2, 0), (w, d, h), 'silver')
            bx((0, -.012, 0), (w - .1, .03, h - .1), 'chip')
        elif tip == 'usb_a':
            bx((0, -.012, 0), (1.25, .03, .5), 'chip')
            bx((0, -.3, -.1), (1.1, .6, .12), 'pcb_blue')
        elif tip in ('servo', 'dp4'):
            n = sp['pin']
            bx((0, -.62 - .125, 0), (.254 * n, .25, .25), 'chip')
            for i in range(n):
                bx((.254 * (i - (n - 1) / 2), -.36, 0), (.064, .72, .064), 'gold')
        elif tip in ('xt30', 'xt60'):
            w, d, h = sp['sok']
            bx((0, -d / 2, 0), (w, d, h), 'xt60')
            bx((0, -.012, 0), (w - .16, .03, h - .14), 'chip')
            for i in (-1, 1):
                bx((.25 * i, -d - .12, 0), (.2, .24, .2), 'gold')
        elif tip in ('sm3', 'sm2'):
            w, d, h = sp['sok']
            bx((0, -d / 2, 0), (w, d, h), 'jst')
            bx((0, -.012, 0), (w - .16, .03, h - .16), 'chip')
            bx((0, -d * .45, h / 2 + .04), (.3, .5, .08), 'jst')              # kilit dili
        elif tip == 'lehim':
            bx((0, -.03, 0), (.3, .06, .3), 'silver')
        elif tip == 'vida':
            bx((0, -.38, 0), (.5, .76, .8), 'term_green')
            g.cyl(p + R @ Vector((0, -.38, .41)), .14, .04, 'steel', d=R @ Vector((0, 0, 1)), seg=8)
    Mw = g.M.to_3x3()
    rec = dict(tip=tip, p=[round(c, 4) for c in g.M @ p], a=[round(c, 4) for c in (Mw @ a).normalized()],
               u=[round(c, 4) for c in (Mw @ u).normalized()], host=g.name)
    if govde:
        rec['sok'] = [round(c, 4) for c in (*govde, sp['sok'][2])[:3]]
    (_AKTIF[0] if kayit is None else kayit)[ad] = rec
    return rec


# ----------------------------------------------------------------------------
# Yol: koseleri yuvarlatilmis poliline
# ----------------------------------------------------------------------------
def yuvarla(pts, R, adim=math.radians(10), bilgi=None):
    """pts koselerini R yaricapli yaylarla yuvarlatir (R: sayi ya da ic kose basina liste); sigmayan kosede
    yaricap kuculur. (yogun nokta listesi, kullanilan en kucuk yaricap) doner. bilgi verilirse:
    bilgi['duz'] = (bas, son) uclardaki duz boy, bilgi['dar'] = [(kose no, istenen, olan)]."""
    P = [Vector(p) for p in pts]
    Rl = list(R) if isinstance(R, (list, tuple)) else None
    Q, keep = [P[0]], [0]
    for k, p in enumerate(P[1:], 1):
        if (p - Q[-1]).length > 1e-4:
            Q.append(p)
            keep.append(k)
    # ayni dogru uzerindeki ara noktalari at (duz devam ya da geri donus): kose yaricapini kisitlamasinlar
    degisti = True
    while degisti and len(Q) > 2:
        degisti = False
        for i in range(1, len(Q) - 1):
            a_ = (Q[i] - Q[i - 1]).normalized().angle((Q[i + 1] - Q[i]).normalized(), 0.0)
            if a_ < math.radians(1.0) or a_ > math.radians(179.0):
                del Q[i], keep[i]
                degisti = True
                break
    P = Q
    n = len(P)
    if bilgi is not None:
        bilgi['duz'] = (uzunluk(P), uzunluk(P))
        bilgi['dar'] = []
    if n < 3:
        return P, 99.0
    seg = [(P[i + 1] - P[i]).length for i in range(n - 1)]
    # kose basina istenen teget boyu; iki kosenin paylastigi parcada sigmiyorsa ikisi de orantili kisalir
    acilar, t0s = [0.0] * n, [0.0] * n
    for i in range(1, n - 1):
        acilar[i] = (P[i] - P[i - 1]).normalized().angle((P[i + 1] - P[i]).normalized(), 0.0)
        Ri = Rl[min(keep[i] - 1, len(Rl) - 1)] if Rl else R
        t0s[i] = Ri * math.tan(acilar[i] / 2)
    ts = list(t0s)
    for j in range(n - 1):
        need = t0s[j] + t0s[j + 1]
        if need > seg[j] - 1e-6 and need > 0:
            f = max(seg[j] - 1e-4, 0.0) / need
            ts[j] = min(ts[j], t0s[j] * f)
            ts[j + 1] = min(ts[j + 1], t0s[j + 1] * f)
    out = [P[0]]
    rmin = 99.0
    ilk, son = None, None
    for i in range(1, n - 1):
        d1 = (P[i] - P[i - 1]).normalized()
        d2 = (P[i + 1] - P[i]).normalized()
        th = acilar[i]
        Ri = Rl[min(keep[i] - 1, len(Rl) - 1)] if Rl else R
        t = max(ts[i], 1e-4)
        r = t / math.tan(th / 2)
        if r < Ri - 1e-3 and bilgi is not None:
            bilgi['dar'].append((keep[i], round(Ri, 2), round(r, 2)))
        rmin = min(rmin, r)
        a = P[i] - d1 * t
        b = P[i] + d2 * t
        if ilk is None:
            ilk = uzunluk(out + [a])
        son = b
        nrm = d1.cross(d2)
        if nrm.length < 1e-8:
            out.append(P[i])
            continue
        nrm.normalize()
        c = a + nrm.cross(d1) * r
        k = max(2, int(math.ceil(th / adim)))
        for j in range(k + 1):
            out.append(c + Matrix.Rotation(th * j / k, 3, nrm) @ (a - c))
    out.append(P[-1])
    Q = [out[0]]
    for p in out[1:]:
        if (p - Q[-1]).length > 1e-4:
            Q.append(p)
    if bilgi is not None and ilk is not None:
        bilgi['duz'] = (ilk, (P[-1] - son).length)
    return Q, rmin


def ornekle(pts, adim):
    """Poliline uzerinde esit aralikli noktalar."""
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        L = (b - a).length
        k = max(1, int(L / adim))
        for j in range(k):
            out.append(a.lerp(b, j / k))
    out.append(pts[-1])
    return out


def uzunluk(pts):
    return sum((b - a).length for a, b in zip(pts[:-1], pts[1:]))


def capraz(pts, esik=15.0):
    """Ustten bakista (x-s) arac eksenlerinden `esik` dereceden cok sapan boy: (toplam, en uzun kesintisiz, 3 derece ile esik arasi)."""
    top = uzun = seri = egik = 0.0
    for a, b in zip(pts[:-1], pts[1:]):
        dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
        L = math.hypot(dx, dy)
        if L < 1e-6:
            continue                                       # dik inis: ustten bakista boyu yok, seriyi de bolmez
        ac = math.degrees(math.atan2(min(dx, dy), max(dx, dy)))
        if ac > esik:
            top += L
            seri += L
            uzun = max(uzun, seri)
        else:
            seri = 0.0
            egik += L if ac > 3.0 else 0.0
    return top, uzun, egik


def kaydir(pts, yan=0.0, dz=0.0):
    """Yatay duzlemde paralel yol: her nokta gidis yonunun soluna 'yan' kadar (acili birlesim), dz kadar yukari.
    Demet icindeki komsu kablolar icin (es merkezli koseler)."""
    P = [Vector(p) for p in pts]
    out = []
    for i, p in enumerate(P):
        a = (p - P[i - 1]) if i else (P[1] - p)
        b = (P[i + 1] - p) if i < len(P) - 1 else (p - P[i - 1])
        a.z = b.z = 0.0
        if a.length < 1e-6:
            a = b.copy()
        if b.length < 1e-6:
            b = a.copy()
        a.normalize()
        b.normalize()
        na, nb = Vector((-a.y, a.x, 0)), Vector((-b.y, b.x, 0))
        m = na + nb
        if m.length < 1e-6:
            m = na
        m.normalize()
        k = 1.0 / max(m.dot(na), .35)
        out.append(p + m * (yan * k) + Vector((0, 0, dz)))
    return out


def paralel(pts, n0):
    """Poliline boyunca n0'dan baslayan paralel tasimali yan eksenler (her nokta icin tegete dik birim vektor)."""
    out, nrm = [], Vector(n0)
    for i in range(len(pts)):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)])
        if t.length > 1e-9:
            t.normalize()
            nrm = nrm - t * nrm.dot(t)
            if nrm.length < 1e-6:
                nrm = t.orthogonal()
            nrm.normalize()
        out.append(nrm.copy())
    return out


def cevrel(a, b, c):
    """Uc noktadan gecen cemberin yaricapi (dogrusal ise buyuk sayi)."""
    A, B, C = (b - c).length, (a - c).length, (a - b).length
    al = (b - a).cross(c - a).length
    return 1e6 if al < 1e-9 else A * B * C / (2 * al)


def boru(bm, pts, r, k=8, mi=0):
    """Poliline boyunca daire kesit (paralel tasimali cerceve)."""
    t0 = (pts[1] - pts[0]).normalized()
    nrm = t0.cross(Vector((0, 0, 1)))
    if nrm.length < 1e-4:
        nrm = t0.cross(Vector((1, 0, 0)))
    nrm.normalize()
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            t = t0
        elif i == len(pts) - 1:
            t = (pts[i] - pts[i - 1]).normalized()
        else:
            t = ((pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized())
            if t.length < 1e-6:
                t = (pts[i + 1] - pts[i])
            t.normalize()
        nrm = (nrm - t * nrm.dot(t))
        if nrm.length < 1e-6:
            nrm = t.orthogonal()
        nrm.normalize()
        b = t.cross(nrm)
        rings.append([bm.verts.new(p + (nrm * math.cos(2 * math.pi * j / k) + b * math.sin(2 * math.pi * j / k)) * r)
                      for j in range(k)])
    for a, b in zip(rings[:-1], rings[1:]):
        for j in range(k):
            f = bm.faces.new((a[j], a[(j + 1) % k], b[(j + 1) % k], b[j]))
            f.smooth = True
            f.material_index = mi
    for ring in (rings[0], rings[-1]):
        f = bm.faces.new(ring)
        f.material_index = mi


def kutu_bm(bm, c, R, size):
    Mx = Matrix.Translation(c) @ R.to_4x4() @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=Mx)


def sarmal_nokta(A, B, rc, tur, adim=24, giris=.35):
    """A -> B ekseninde rc yaricapli, 'tur' sarimli sarmal; uclarda eksene donen kisa giris."""
    A, B = Vector(A), Vector(B)
    ax = (B - A)
    L = ax.length
    ax.normalize()
    u = ax.orthogonal().normalized()
    v = ax.cross(u)
    n = max(8, int(tur * adim))
    pts = [A.copy()]
    for i in range(n + 1):
        f = i / n
        ph = 2 * math.pi * tur * f
        k = min(1.0, f * tur / giris, (1 - f) * tur / giris)          # uclarda yaricap 0'dan buyur
        pts.append(A + ax * (L * (.06 + .88 * f)) + (u * math.cos(ph) + v * math.sin(ph)) * (rc * k))
    pts.append(B.copy())
    return pts


# ----------------------------------------------------------------------------
# Engeller: diger katmanlarin geometrisi
# ----------------------------------------------------------------------------
class Engel:
    def __init__(self, moduller, haric=()):
        vs, fs, self.adlar = [], [], []
        for m in moduller:
            path = os.path.join(o.OUT_DIR, m + ".blend")
            if not os.path.exists(path):
                continue
            with bpy.data.libraries.load(path, link=False) as (src, dst):
                dst.objects = list(src.objects)
            for ob in dst.objects:
                if ob is None:
                    continue
                if ob.type == 'MESH' and not any(ob.name.startswith(h) for h in haric):
                    me, M, b = ob.data, ob.matrix_world, len(vs)
                    vs += [M @ v.co for v in me.vertices]
                    for p in me.polygons:
                        fs.append([b + i for i in p.vertices])
                        self.adlar.append(ob.name)
                me = ob.data if ob.type == 'MESH' else None
                bpy.data.objects.remove(ob)
                if me is not None and me.users == 0:
                    bpy.data.meshes.remove(me)
        self._vs, self._fs = vs, fs
        self.bvh = BVHTree.FromPolygons(vs, fs) if fs else None

    def hacim(self, ad, lo, hi, adim=.1):
        """Yasak hacim (bos kalmasi gereken kutu): ic dilimleriyle birlikte engel agacina eklenir; icine giren kablo / fis
        denetimde 'GECIS ... x <ad>' olarak cikar. lo, hi: Blender koordinatlarinda kose noktalari."""
        vs, fs = self._vs, self._fs

        def dort(a, b, c, d):
            n = len(vs)
            vs.extend([Vector(a), Vector(b), Vector(c), Vector(d)])
            fs.append([n, n + 1, n + 2, n + 3])
            self.adlar.append(ad)
        x = lo[0]
        while x <= hi[0] + 1e-6:
            dort((x, lo[1], lo[2]), (x, hi[1], lo[2]), (x, hi[1], hi[2]), (x, lo[1], hi[2]))
            x += adim
        y = lo[1]
        while y <= hi[1] + 1e-6:
            dort((lo[0], y, lo[2]), (hi[0], y, lo[2]), (hi[0], y, hi[2]), (lo[0], y, hi[2]))
            y += adim
        self.bvh = BVHTree.FromPolygons(vs, fs)

    def yakin(self, p, d):
        if self.bvh is None:
            return None
        h = self.bvh.find_nearest(p, d)
        if h[0] is None:
            return None
        return h[3], self.adlar[h[2]]

    def serbest(self, p, r):
        """p merkezli r yaricapli kure bos mu?"""
        return self.yakin(Vector(p), r) is None

    def sonda(self, p, yon=(0, 0, 1), maks=60.0):
        """p'den yon dogrultusunda ilk engel: (mesafe, nesne adi, nokta) ya da (None, '-', None)."""
        if self.bvh is None:
            return None, '-', None
        h = self.bvh.ray_cast(Vector(p), Vector(yon).normalized(), maks)
        if h[0] is None:
            return None, '-', None
        return h[3], self.adlar[h[2]], h[0]

    def dikey(self, p):
        """Dikey bosluk sondasi: p'nin ustundeki ve altindaki ilk yuzey.
        dict(ust=z, ust_ad, alt=z, alt_ad, bosluk=ust-alt) (yoksa None)."""
        p = Vector(p)
        du, nu, pu = self.sonda(p, (0, 0, 1))
        dd, nd, pd = self.sonda(p, (0, 0, -1))
        return dict(ust=(pu.z if pu else None), ust_ad=nu, alt=(pd.z if pd else None), alt_ad=nd,
                    bosluk=((pu.z - pd.z) if pu and pd else None))

    def tavan(self, x, s, z0, pay=.3):
        """(x, s) noktasinda z0'dan yukari ilk yuzeyin 'pay' kadar altindaki nokta."""
        d, _n, hp = self.sonda(o.Q(x, s, z0), (0, 0, 1))
        return o.Q(x, s, (hp.z - pay) if hp else z0 + 1.0)

    def duvar(self, s, z, x0, sg, pay=.3):
        """(x0, s, z)'den sg yonunde (+1 sol, -1 sag) ilk yuzeyin 'pay' kadar icindeki nokta."""
        d, _n, hp = self.sonda(o.Q(x0, s, z), (sg, 0, 0))
        return o.Q((hp.x - sg * pay) if hp else x0 + sg * 1.0, s, z)


# ----------------------------------------------------------------------------
# Demet
# ----------------------------------------------------------------------------
KUYRUK_MIN = 1.5          # fis arkasi duz kuyruk (cm)
YARICAP_ORAN = 5.0        # bukulme yaricapi / kablo capi


PENCERE = []                                           # (merkez, yaricap, parca adi on eki): sonradan kesilen pencere; oradaki degme sayilmaz, kesilmis hali sozlesme_test'te olculur
ORTAK = {'KAM_ORTAK': ('KAM_ORTAK_ON', 'KAM_ORTAK_SAG', 'KAM_ORTAK_SOL'), 'KAM_USB': ('KAM_USB_1', 'KAM_USB_2')}      # ortak fis -> kablo basina bes gozu, kart ekseninde (u) soldan saga: J_KAM 180 derece donuk (gozler 11-15 on, 6-10 sag, 1-5 sol); J_PI 1-5 / 6-10 bolgesi
CATAL = {}                                             # {iki kablo kodu} -> catalin basladigi nokta


class Demet:
    def __init__(self, coll, grup, S):
        self.coll, self.grup, self.S = coll, grup, S
        self.gler = {}
        self.nk = 0
        self.kablolar = []
        self.fisler = []
        self.hareket = {}          # nesne adi -> rig etiketi
        self.baglar = []           # sarmal / esnek baglantilar (rig'de kurulur)

    def gp(self, etiket=None, kod=None):
        """Fis nesnesi kablo basina ayridir (fis_<grup>_<kod>): montaj animasyonu ve kilavuz her fisi tek tek gosterir."""
        g = self.gler.get((etiket, kod))
        if g is None:
            ad = "fis_" + self.grup + ("_" + kod if kod else "") + ("__" + etiket if etiket else "")
            g = self.gler[(etiket, kod)] = G(ad, self.coll)
            if etiket:
                self.hareket[ad] = etiket
        return g

    # ---- fis -------------------------------------------------------------
    def fis(self, ad, kod, r, var=None, tip=None, etiket=None):
        """ad soketine fis takar. var: None duz; 'x+','x-','z+','z-' acili cikis yonu (soket eksenlerinde).
        Kablo cikis noktasi ve yonunu doner."""
        s = self.S[ad]
        tip = tip or s['tip']
        sp = FIS[tip]
        p, a, u = Vector(s['p']), Vector(s['a']), Vector(s['u'])
        R = cerceve(a, u)
        g = self.gp(etiket, kod.replace('-', '_'))      # fis_<grup>_<KOD>_<A|B>: her fis ayri nesne (montaj animasyonu tek tek takar)
        kutular = []

        def bx(c, size, m, say=True):
            g.box(p + R @ Vector(c), size, m, rot=R)
            if say:
                kutular.append((p + R @ Vector(c), R, Vector(size)))
        if tip == 'vida':
            g.rod(p - a * sp['ins'], p + a * .12, r * .8, 'silver', seg=8)
            E, D = p + a * .12, a
        elif tip == 'lehim':
            E, D = p.copy(), a
            g.rod(E - D * .02, E + D * .4, max(r * 1.5, r + .04), 'w_black', seg=10, r2=r + .02)   # lehim ustu makaron
        elif var is None:
            w, h = sp['kes']
            if tip.startswith('usb'):
                kw, kh = sp['kabuk']
                bx((0, -sp['ins'] / 2 + .01, 0), (kw, sp['ins'], kh), 'silver', say=False)
                bx((0, sp['L'] / 2, 0), (w, sp['L'], h), sp['mat'])
            else:
                bx((0, -sp['ins'] / 2 + .01, 0), (w, sp['ins'], h), sp['mat'], say=False)
                bx((0, sp['L'] / 2, 0), (w, sp['L'], h), sp['mat'])
            E, D = p + a * sp['L'], a
        else:
            kw, kh = sp.get('kabuk', sp['kes'])
            w, d, h = sp['aci']
            bx((0, -sp['ins'] / 2 + .01, 0), (kw, sp['ins'], kh), 'silver' if tip.startswith('usb') else sp['mat'], say=False)
            bx((0, d / 2, 0), (w, d, h), sp['mat'])
            loc = {'x+': Vector((1, 0, 0)), 'x-': Vector((-1, 0, 0)), 'z+': Vector((0, 0, 1)), 'z-': Vector((0, 0, -1))}[var]
            off = (w / 2) if var[0] == 'x' else (h / 2)
            E, D = p + R @ (loc * off + Vector((0, d / 2, 0))), (R @ loc).normalized()
        bot = sp['bot'] if tip != 'lehim' else 0.0
        if bot > 0:
            rb = max(r * sp.get('bot_k', 1.7), r + .05)      # GH: govde 4,3 mm, kalin makaron karta degerdi
            g.rod(E - D * .02, E + D * bot, rb, 'w_black', seg=10, r2=r + .02)       # daralan makaron
            # makaron kutusu fis govdesiyle AYNI eksenlerde (rastgele donuk kare, kartin ustunde yatan fiste kosesiyle karta giriyordu)
            kutular.append((E + D * bot / 2, R if var is None else cerceve(D, D.orthogonal()), Vector((rb * 1.6, bot, rb * 1.6))))
        eb = (bot if tip != 'lehim' else .4) + .15
        g.rod(E + D * eb, E + D * (eb + .32), r + .035, 'label_w', seg=10)             # etiket makaronu
        self.fisler.append(dict(kod=kod, soket=ad, tip=tip + (':' + var if var else ''), host=s.get('host', ''), grup=self.grup,
                                eksen=a.copy(), govde=(R.col[1].copy() if tip not in ('vida', 'lehim') else a.copy()),
                                kutular=kutular, cikis=(E.copy(), D.copy()), etiket=etiket))
        return E, D

    # ---- kablo -----------------------------------------------------------
    def kablo(self, kod, kind, uc0, uc1, ara=(), r=None, R=None, kuy=(None, None), ad=None, bol=(), etiket=None,
              etiket1=None, muaf=None, tel=None, Rlim=None, cift=None):
        """uc: ('soket_adi', var) | ('soket_adi',) | (nokta, yon) fissiz serbest uc.
        ara: ara noktalar. kuy: uclarda fisten sonra istenen duz kuyruk (None: fisli ucta 1.5, lehim/vida/serbest .4).
        bol: [(nokta, rig_etiketi), ...] yolu bu noktalara en yakin yerden boler; sonraki parca o etiketle
        (hareketli parcaya bagli) ayri nesne olur. etiket: ilk parcanin (ve A fisinin) etiketi; etiket1: B fisi."""
        r = r or o.WIRE[kind][1]
        # tel: kilifsiz, gevsek bukumlu cok telli demette tek telin yaricapi; bukulme kurali o zaman tel capina uygulanir
        R = R or 2 * YARICAP_ORAN * (tel or r)
        son_et = etiket1 if etiket1 is not None else (bol[-1][1] if bol else etiket)
        ends, fisli = [], []
        for i, uc in enumerate((uc0, uc1)):
            if isinstance(uc[0], str):
                tip = (uc[2] if len(uc) > 2 and uc[2] else self.S[uc[0]]['tip'])
                E, D = self.fis(uc[0], "%s-%s" % (kod, 'AB'[i]), r, uc[1] if len(uc) > 1 else None,
                                uc[2] if len(uc) > 2 else None, etiket if i == 0 else son_et)
                fisli.append(tip not in ('lehim', 'vida'))
            else:
                E, D = Vector(uc[0]), Vector(uc[1]).normalized()
                fisli.append(False)
            ends.append((E, D))
        (E0, D0), (E1, D1) = ends
        ist = [kuy[i] if kuy[i] is not None else (KUYRUK_MIN if fisli[i] else .4) for i in (0, 1)]
        k0, k1 = ist
        bilgi = {}
        for _ in range(6):
            pts = [E0, E0 + D0 * k0] + [Vector(p) for p in ara] + [E1 + D1 * k1, E1]
            dense, rmin = yuvarla(pts, R, bilgi=bilgi)
            d0, d1 = bilgi['duz']
            if d0 >= ist[0] - 1e-3 and d1 >= ist[1] - 1e-3:
                break
            k0 += max(0.0, ist[0] - d0) + .01
            k1 += max(0.0, ist[1] - d1) + .01
        # parcalara bol
        kes = [0]
        for q, _et in bol:
            q = Vector(q)
            kes.append(min(range(len(dense)), key=lambda j: (dense[j] - q).length))
        kes.append(len(dense) - 1)
        etiketler = [etiket] + [e for _q, e in bol]
        obs = []
        yan = None
        if cift:                                         # iki AYRI tel (arti / eksi): eksenleri merkez hattin iki yaninda cift kadar; yan eksen fisin genislik ekseni, yol boyunca paralel tasinir
            sk = next((self.S[u[0]] for u in (uc0, uc1) if isinstance(u[0], str)), None)
            n0 = Vector(sk['a']).cross(Vector(sk['u'])) if sk else Vector((1, 0, 0))
            if sk is not None and not isinstance(uc0[0], str):      # cerceve B ucundan geriye tasinir
                yan = paralel(dense[::-1], n0)[::-1]
            else:
                yan = paralel(dense, n0)
            # iki yayin birlestigi yerde ust uste dusen noktalar: yana kaydirilan ic tel orada geri adim atar, boru burusur
            kal = [0]
            for j in range(1, len(dense)):
                if all((dense[j] - dense[kal[-1]] + (yan[j] - yan[kal[-1]]) * (sg * cift)).dot(dense[j] - dense[kal[-1]]) > 0 for sg in (1, -1)) and (dense[j] - dense[kal[-1]]).length > .04:
                    kal.append(j)
            if kal[-1] != len(dense) - 1:
                kal[-1 if len(kal) > 1 else len(kal):] = [len(dense) - 1]
            assert not bol, 'cift telli kablo bolunmez: ' + kod
            dense, yan = [dense[j] for j in kal], [yan[j] for j in kal]
            kes = [0, len(dense) - 1]
            for sg in (1, -1):                           # her telin kendi bukulme yaricapi (ic taraftaki tel daha dar doner)
                q = [p_ + n_ * (sg * cift) for p_, n_ in zip(dense, yan)]
                for j in range(4, len(q) - 4):
                    rmin = min(rmin, cevrel(q[j - 4], q[j], q[j + 4]))
                kir = [j for j in range(1, len(q) - 1) if (q[j] - q[j - 1]).normalized().dot((q[j + 1] - q[j]).normalized()) < .8]
                assert not kir, '%s: tel %d noktada kirik ya da geri donuyor' % (kod, len(kir))
        for i in range(len(kes) - 1):
            seg = dense[kes[i]:kes[i + 1] + 1]
            if len(seg) < 2:
                continue
            bm = bmesh.new()
            if cift:
                ys = yan[kes[i]:kes[i + 1] + 1]
                for sg in (1, -1):
                    boru(bm, [p_ + n_ * (sg * cift) for p_, n_ in zip(seg, ys)], r)
            else:
                boru(bm, seg, r)
            nm = "kb_%s_%s" % (self.grup, kod) + ("" if i == 0 else "_%d" % i)
            me = bpy.data.meshes.new(nm)
            bm.to_mesh(me)
            bm.free()
            me.materials.append(o.mat('w_' + kind))
            ob = bpy.data.objects.new(nm, me)
            self.coll.objects.link(ob)
            if etiketler[i]:
                self.hareket[ob.name] = etiketler[i]
            obs.append(ob)
        if cift:                                         # denetimde zarf: iki telin dis cizgisi; bukulme kurali tek tel capina
            tel, r = r, r + cift
        self.kablolar.append(dict(kod=kod, kind=kind, r=r, Rlim=Rlim or 2 * YARICAP_ORAN * (tel or r), pts=dense, kose=[p.copy() for p in pts], L=uzunluk(dense), rmin=rmin, ad=ad or kod, R=R,
                                  duz=(d0, d1), kuy=tuple(kuy), fisli=tuple(fisli), dar=list(bilgi['dar']), muaf=muaf,
                                  uclar=(uc0[0] if isinstance(uc0[0], str) else None,
                                         uc1[0] if isinstance(uc1[0], str) else None)))
        if tel:
            self.kablolar[-1]['tel'] = tel
        if cift:
            self.kablolar[-1]['teller'] = [[p_ + n_ * (sg * cift) for p_, n_ in zip(dense, yan)] for sg in (1, -1)]
        return obs[0] if len(obs) == 1 else obs

    def sarmal(self, kod, kind, A, B, r, rc, tur, pa, pb, ad=None, esnek=True):
        """A (pa etiketli parcada) ile B (pb) arasinda sarmal kablo; rig'de A'dan B'ye esneyen baglanti olur.
        Fabrikada sarilmis hazir parca: 5 x cap kurali sarimlara uygulanmaz (denetimde 'sarmal' diye gecer)."""
        pts = sarmal_nokta(A, B, rc, tur)
        bm = bmesh.new()
        boru(bm, pts, r, k=6)
        nm = "kb_%s_%s" % (self.grup, kod)
        me = bpy.data.meshes.new(nm)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(o.mat('w_' + kind))
        ob = bpy.data.objects.new(nm, me)
        self.coll.objects.link(ob)
        self.baglar.append(dict(ob=nm, A=[round(c, 4) for c in A], B=[round(c, 4) for c in B], pa=pa, pb=pb, esnek=esnek))
        A, B = Vector(A), Vector(B)
        self.kablolar.append(dict(kod=kod, kind=kind, r=rc + r, pts=[A, B], L=uzunluk(pts), rmin=99.0, ad=ad or kod, R=0,
                                  duz=(9, 9), kuy=(None, None), fisli=(False, False), dar=[], muaf='sarmal', uclar=(None, None),
                                  tel=r, eksen=(A, B)))
        return ob

    # ---- klips / spiral ---------------------------------------------------
    def klips(self, p, yon, w, h, ayak, mat='plastic2', taban=None, gom=0.0, dudak=True, pul=None, zmin=None):
        """Kablo eyeri: p demet merkezi, yon demet yonu, w x h demet zarfi, ayak: yuzeye dogru vektor (boyu = mesafe).
        taban verilirse BASKILI eyer: tasiyicinin kendi parcasi olan direk + ustu acik U yatak (kablo acik agizdan bastirilir, iki dudak tutar);
        gom: egik yuzeyde diregin yuzeye gomulen payi. dudak=False: dudaksiz acik yuva (pil kablosu: pil her gun cikar, kablo kaldirilip alinir).
        pul: (nokta, normal) hazir (basilmayan) parcaya YAPISTIRILAN eyerin O8 x 1,2 mm tabani."""
        self.nk += 1
        g = G("klips_%s_%d" % (self.grup, self.nk), self.coll)          # her klips ayri nesne (3. tur: bir dugum = bir modul)
        p, yon, ayak = Vector(p), Vector(yon).normalized(), Vector(ayak)
        dn = ayak.normalized()
        side = yon.cross(dn)
        side.normalize()
        R = Matrix((side, yon, -dn)).transposed()
        t = .05
        if not taban:
            g.box(p - dn * (h / 2 + t / 2), (w + 2 * t + .02, .32, t), mat, rot=R)              # ust kusak
        for sg in (-1, 1):
            g.box(p + side * sg * (w / 2 + t / 2 + .01), (t, .32, h + .02), mat, rot=R)
            if taban and dudak:                           # agiz dudagi: demet capinin %18'i kadar iceri
                g.box(p + side * sg * (w / 2 + .01 - w * .09 + t / 2) - dn * (h / 2 + t / 2), (w * .18 + t, .32, t), mat, rot=R)
        L = max(ayak.length - h / 2, .04)
        if taban:                                         # yatak tabani 1 mm tabla + ince direk (ucu yuzeye oturur / gomulur)
            g.box(p + dn * (h / 2 + min(L, .1) / 2), (w + 2 * t + .02, .32, min(L, .1)), mat, rot=R)
            g.box(p + dn * (h / 2 + (L + gom) / 2), (taban[0], taban[1], L + gom), mat, rot=R)
        else:
            g.box(p + dn * (h / 2 + L / 2), (w + 2 * t + .3, .42, L), mat, rot=R)               # taban / ayak
        if pul:
            pn_ = Vector(pul[1]).normalized()
            g.cyl(Vector(pul[0]) + pn_ * .06, .4, .12, mat, d=pn_, seg=14)
        if zmin is not None:                              # egik yatagin alt kosesi levhanin alt yuzunden tasmaz
            for v_ in g.bm.verts:
                v_.co.z = max(v_.co.z, zmin)
        g.done()
        return g.name

    def spiral(self, pts, rb, ad, adim=.42, tel=.035, mat='w_black', zmin=None):
        """Demet zarfinin ustunde spiral sargi."""
        pts = ornekle(yuvarla(pts, 6 * rb)[0], .06)
        t0 = (pts[1] - pts[0]).normalized()
        nrm = t0.orthogonal().normalized()
        hel, s = [], 0.0
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            nrm = (nrm - t * nrm.dot(t)).normalized()
            b = t.cross(nrm)
            if i:
                s += (p - pts[i - 1]).length
            ph = 2 * math.pi * s / adim
            hel.append(p + (nrm * math.cos(ph) + b * math.sin(ph)) * (rb + tel))
            if zmin is not None and hel[-1].z < zmin + tel:      # zemine oturan sargi: alt yarisi yassilir (tabanin altina tasmaz)
                hel[-1].z = zmin + tel
        bm = bmesh.new()
        boru(bm, hel, tel, k=4)
        me = bpy.data.meshes.new("spiral_%s_%s" % (self.grup, ad))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(o.mat(mat))
        self.coll.objects.link(bpy.data.objects.new(me.name, me))

    def kilif(self, parca, ad, et=.03):
        """Demetin ince orgu kilifi: [(orta cizgi, zarf yaricapi)]; her catal arasi ayri boru, uclari daralan makaron."""
        bm = bmesh.new()
        for hat, rb in parca:
            hat = ornekle(hat, .25)
            boru(bm, hat, rb + et * .5, k=12)
        me = bpy.data.meshes.new("spiral_%s_%s" % (self.grup, ad))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(o.mat('w_black'))
        self.coll.objects.link(bpy.data.objects.new(me.name, me))

    def oluk(self, pts, yonler, dipler, r, kokler=(), mat='plastic2'):
        """Tasiyiciyla tek baski, kablonun kivrimini izleyen ustu acik U oluk. yonler: tabana dogru birim vektorler (agiz ters yonde); dipler: her noktada
        govdenin (sol, orta, sag) alt siniri; kokler: (ornek no, yuzeye giden vektor, yuzeyin egiklik payi). Dudaklar 2 cm'de bir, klips() ile ayni oran."""
        self.nk += 1
        g = G("klips_%s_%d" % (self.grup, self.nk), self.coll)
        n, w, d_ = len(pts), 2 * r + .02, .10
        ys = [(Vector(pts[min(i + 1, n - 1)]) - Vector(pts[max(i - 1, 0)])).normalized() for i in range(n)]
        sd = [y.cross(a).normalized() for y, a in zip(ys, yonler)]

        def supur(kesit):
            hal = [[g.bm.verts.new(q) for q in kesit(i)] for i in range(n)]
            m = len(hal[0])
            f = [g.bm.faces.new((a[k], a[(k + 1) % m], b[(k + 1) % m], b[k])) for a, b in zip(hal, hal[1:]) for k in range(m)]
            f += [g.bm.faces.new(hal[0][::-1]), g.bm.faces.new(hal[-1])]
            for q in f:
                q.material_index = g.mi(mat)
            bmesh.ops.recalc_face_normals(g.bm, faces=f)

        def u_(i):
            p, a, s = Vector(pts[i]), yonler[i], sd[i]
            L, _o, R = dipler[i]
            dis = w / 2 + d_
            return [p - s * dis + a * L, p - s * dis - a * r, p - s * (w / 2) - a * r, p - s * (w / 2) + a * (r + .01), p + s * (w / 2) + a * (r + .01), p + s * (w / 2) - a * r, p + s * dis - a * r, p + s * dis + a * R]
        supur(u_)
        for i, v, fark in kokler:                         # kok: tabandan yuzeye 3 x 3 mm; yuzey yakinsa govdenin icinde kalir
            v = Vector(v)
            b_ = v.normalized()
            y_ = (ys[i] - b_ * ys[i].dot(b_)).normalized()
            a0, a1 = r + .03, v.length + fark + .08              # yuzeye 0,8 mm gomulur: tek baski
            if a1 > a0:
                g.box(Vector(pts[i]) + b_ * ((a0 + a1) / 2), (.3, .3, a1 - a0), mat, rot=Matrix((y_.cross(b_), y_, b_)).transposed())
        L = [0.0]
        for a, b in zip(pts, pts[1:]):
            L.append(L[-1] + (Vector(b) - Vector(a)).length)
        k = max(2, int(L[-1] / 2.0) + 1)
        for j in range(k):
            i = min(range(n), key=lambda i: abs(L[i] - (.2 + (L[-1] - .4) * j / (k - 1))))
            for sg in (-1, 1):
                g.box(Vector(pts[i]) + sd[i] * sg * (w / 2 - w * .09 + d_ / 2) - yonler[i] * (r + .02), (w * .18 + d_, .32, .06), mat, rot=Matrix((sd[i], ys[i], -yonler[i])).transposed())
        g.done()
        return g.name

    def bitir(self):
        for g in self.gler.values():
            g.done()

    # ---- denetim ----------------------------------------------------------
    def denetle(self, engel, tol=0.02, yaz=True):
        """Gecis (kablo parcanin icinden geciyor mu), kablo-kablo, kablo-fis, fis hizasi/carpismasi, yaricap, kuyruk."""
        rapor = dict(gecis=[], kablo_kablo=[], kablo_fis=[], fis=[], yaricap=[], kuyruk=[])

        def yer(pp):
            return [round(pp.x, 2), round(o.s_of(pp), 2), round(pp.z, 2)]
        # kablo - parca
        for k in self.kablolar:
            if k['muaf'] == 'mil_ici':                 # bilerek bir parcanin deliginden gecen kablo (ici bos mentese pimi)
                continue
            atla = int(.30 / .08)
            kotu = {}
            rr = k['tel'] if k.get('teller') else k['r']      # cift tel: her tel kendi ekseni ve kendi capiyla olculur (zarf kuresi ucta kendi govdesine degerdi)
            for hat in (k.get('teller') or [k['pts']]):
                smp = ornekle(hat, .08)
                for p in smp[atla:len(smp) - atla]:
                    h = engel.yakin(p, rr)
                    if h and h[0] < rr - tol and not any((p - c_).length < q_ and h[1].startswith(a_) for c_, q_, a_ in PENCERE):
                        e = kotu.setdefault(h[1], [0, 9.0, p])
                        e[0] += 1
                        if h[0] - rr < e[1]:
                            e[1], e[2] = h[0] - rr, p
            for nm, (cnt, dep, pp) in kotu.items():
                rapor['gecis'].append(dict(kablo=k['kod'], parca=nm, nokta=cnt, derinlik_mm=round(-dep * 10, 1), yer=yer(pp)))
        # kablo - kablo
        allp = []
        for i, k in enumerate(self.kablolar):
            for p in ornekle(k['pts'], .10):
                allp.append((p, i))
        kd = KDTree(len(allp))
        for j, (p, i) in enumerate(allp):
            kd.insert(p, j)
        kd.balance()
        seen = {}
        rmax = max([k['r'] for k in self.kablolar] + [.1])
        for p, i in allp:
            ki = self.kablolar[i]
            for (co, j, d) in kd.find_range(p, ki['r'] + rmax + .05):
                i2 = allp[j][1]
                if i2 <= i:
                    continue
                k2 = self.kablolar[i2]
                if d < ki['r'] + k2['r'] - tol - .01:
                    ca_ = CATAL.get(frozenset((ki['kod'], k2['kod'])))
                    if ca_ is not None and (p - ca_).length < 1.2:      # ayni tellerin catali: basladigi yerde bilerek ust uste
                        continue
                    key = (ki['kod'], k2['kod'])
                    if d - ki['r'] - k2['r'] < seen.get(key, (9, None))[0]:
                        seen[key] = (d - ki['r'] - k2['r'], p)
        for (a, b), (dep, pp) in seen.items():
            rapor['kablo_kablo'].append(dict(a=a, b=b, derinlik_mm=round(-dep * 10, 1), yer=yer(pp)))
        # fisler
        trees = []
        for f in self.fisler:
            bm = bmesh.new()
            for c, R, size in f['kutular']:
                kutu_bm(bm, c, R, Vector((max(size[0] - .03, .01), max(size[1] - .03, .01), max(size[2] - .03, .01))))
            bmesh.ops.triangulate(bm, faces=bm.faces[:])
            pts = [v.co.copy() for v in bm.verts]
            for fc in bm.faces:
                pts.append(fc.calc_center_median())
            for e in bm.edges:
                pts.append((e.verts[0].co + e.verts[1].co) / 2)
            trees.append((BVHTree.FromBMesh(bm) if bm.faces else None, pts))
            bm.free()
        # kablo - yabanci fis govdesi
        for k in self.kablolar:
            smp = ornekle(k['pts'], .08)
            for i, f in enumerate(self.fisler):
                if f['kod'].rsplit('-', 1)[0] == k['kod'] or trees[i][0] is None:
                    continue
                en = None
                for p in smp:
                    h = trees[i][0].find_nearest(p, k['r'])
                    if h[0] is not None and h[3] < k['r'] - tol - .01 and (en is None or h[3] < en[0]):
                        en = (h[3], p)
                if en:
                    rapor['kablo_fis'].append(dict(kablo=k['kod'], fis=f['kod'], derinlik_mm=round((k['r'] - en[0]) * 10, 1), yer=yer(en[1])))
        for i, f in enumerate(self.fisler):
            tr, pts = trees[i]
            hata = math.degrees(f['govde'].angle(f['eksen'], 0.0))
            carp = set()
            if tr is not None and engel.bvh is not None:
                for a, b in tr.overlap(engel.bvh):
                    if not any(engel.adlar[b].startswith(a_) and any((p - c_).length < q_ for p in pts) for c_, q_, a_ in PENCERE):
                        carp.add(engel.adlar[b])
            komsu, kad = 99.0, '-'
            for j, g in enumerate(self.fisler):
                if j == i or trees[j][0] is None:
                    continue
                if tr is not None and tr.overlap(trees[j][0]):
                    carp.add('fis ' + g['kod'])
                for p in pts:
                    h = trees[j][0].find_nearest(p, komsu)
                    if h[0] is not None and h[3] < komsu:
                        komsu, kad = h[3], 'fis ' + g['kod']
            parca, pad = 99.0, '-'
            for p in pts:
                h = engel.bvh.find_nearest(p, min(parca, 3.0)) if engel.bvh is not None else (None,) * 4
                if h[0] is not None and engel.adlar[h[2]] != f['host'] and h[3] < parca:
                    parca, pad = h[3], engel.adlar[h[2]]
            rapor['fis'].append(dict(kod=f['kod'], soket=f['soket'], tip=f['tip'], eksen_hatasi=round(hata, 2),
                                     komsu_fis_mm=round(komsu * 10, 1) if komsu < 90 else None, komsu_fis=kad,
                                     komsu_parca_mm=round(parca * 10, 1) if parca < 90 else None, komsu_parca=pad,
                                     carpisma=sorted(carp)))
        # yaricap ve kuyruk (v3: hata)
        rapor['kablo'] = []
        for k in self.kablolar:
            cap = 2 * k.get('tel', k['r'])
            oran = (k['rmin'] / cap) if k['rmin'] < 90 else None
            if k['muaf'] is None and oran is not None and k['rmin'] < k['Rlim'] - .005:      # sinir: elektrik/fisler.md 'Bukulme' (kablo basina)
                rapor['yaricap'].append(dict(kablo=k['kod'], oran=round(oran, 2), yaricap_cm=round(k['rmin'], 2), sinir_cm=round(k['Rlim'], 2), kose=k['dar']))
            for ad_, rm_, sin_ in k.get('bolum', ()):      # kablonun ayri sinirli bolumu (or. mentesede esneyen parca)
                if rm_ < sin_ - .005:
                    rapor['yaricap'].append(dict(kablo=k['kod'] + ' ' + ad_, oran=round(rm_ / cap, 2), yaricap_cm=round(rm_, 2), sinir_cm=round(sin_, 2), kose=[]))
            for i in (0, 1):
                en_az = min(KUYRUK_MIN, k['kuy'][i]) if k['kuy'][i] is not None else KUYRUK_MIN       # kisa kuyruk yalniz kablolar.KISA_KUYRUK'ta yazili uclarda
                if k['fisli'][i] and k['duz'][i] < en_az - .005 and not k.get('duzhat'):       # duz hat (donus yok): kuyruk kurali anlamsiz
                    rapor['kuyruk'].append(dict(kablo=k['kod'], uc='AB'[i], kuyruk_cm=round(k['duz'][i], 2)))
            rapor['kablo'].append(dict(kod=k['kod'], tur=k['kind'], uzunluk_cm=round(k['L'], 1), cap_mm=round(cap * 10, 1),
                                       en_kucuk_yaricap_cm=(round(k['rmin'], 2) if k['rmin'] < 90 else None),
                                       yaricap_cap_orani=(round(oran, 1) if oran is not None else None),
                                       kuyruk_cm=[round(min(k['duz'][i], 99), 2) if k['fisli'][i] else None for i in (0, 1)],
                                       muaf=k['muaf'], uclar=k['uclar'], ad=k['ad'], sinir_cm=round(k['Rlim'], 2)))
        # duzen: (1) kose noktalari arasindaki duz parcalarin arac eksenlerine (x, s, z) acisi; en yakin eksenden
        # >= 15 derece sapan parcalarin uzunlugu "capraz" sayilir. (2) ray disi: kablo yolunun hicbir rayin
        # (self.raylar: [(ad, alt_kose, ust_kose)] eksenlere paralel kutular) icinde olmayan uzunlugu; en uzun kesintisiz
        # ray disi parca da verilir. Ek olarak "egik": eksenden 3 dereceden fazla sapan butun parcalar (esik alti dahil).
        raylar = getattr(self, 'raylar', [])
        dz = dict(capraz_cm=0.0, egik_cm=0.0, ray_disi_cm=0.0, ray_disi_dik_cm=0.0, ray_disi_yatay_cm=0.0, en_uzun_ray_disi_cm=0.0,
                  en_uzun_yatay_ray_disi_cm=0.0, toplam_cm=0.0, kablo=[])

        def rayda(p):
            for _ad, lo, hi in raylar:
                if all(lo[i] - .02 <= p[i] <= hi[i] + .02 for i in range(3)):
                    return True
            return False
        for k in self.kablolar:
            cap_, parcalar, egik_ = 0.0, [], 0.0
            kk = k.get('kose') or []
            for i in range(len(kk) - 1):
                d = kk[i + 1] - kk[i]
                if d.length < 1e-4:
                    continue
                ac = math.degrees(math.acos(min(1.0, max(abs(c) for c in d) / d.length)))
                if ac >= 3.0:
                    egik_ += d.length
                if ac >= 15.0:
                    cap_ += d.length
                    parcalar.append([round(d.length, 2), round(ac, 1)] + yer((kk[i] + kk[i + 1]) / 2))
            smp = ornekle(k['pts'], .05)
            dis, enu, cur, dik_, yat_, cury, enuy = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
            for i in range(1, len(smp)):
                dv = smp[i] - smp[i - 1]
                l_ = dv.length
                if raylar and not rayda((smp[i] + smp[i - 1]) / 2):
                    dis += l_
                    cur += l_
                    enu = max(enu, cur)
                    if abs(dv.z) >= .707 * l_:                 # dik inis / cikis (kose yayinin dik yarisi dahil)
                        dik_ += l_
                        cury = 0.0
                    else:                                      # ray disinda yatay giden parca (serbest aciklik)
                        yat_ += l_
                        cury += l_
                        enuy = max(enuy, cury)
                else:
                    cur = cury = 0.0
            dz['capraz_cm'] += cap_
            dz['egik_cm'] += egik_
            dz['ray_disi_cm'] += dis
            dz['ray_disi_dik_cm'] += dik_
            dz['ray_disi_yatay_cm'] += yat_
            dz['en_uzun_yatay_ray_disi_cm'] = max(dz['en_uzun_yatay_ray_disi_cm'], enuy)
            dz['en_uzun_ray_disi_cm'] = max(dz['en_uzun_ray_disi_cm'], enu)
            dz['toplam_cm'] += k['L']
            dz['kablo'].append(dict(kod=k['kod'], uzunluk_cm=round(k['L'], 1), capraz_cm=round(cap_, 2), egik_cm=round(egik_, 2), capraz=parcalar,
                                    ray_disi_cm=round(dis, 2), ray_disi_dik_cm=round(dik_, 2), ray_disi_yatay_cm=round(yat_, 2),
                                    en_uzun_ray_disi_cm=round(enu, 2), en_uzun_yatay_ray_disi_cm=round(enuy, 2)))
        for key in ('capraz_cm', 'egik_cm', 'ray_disi_cm', 'ray_disi_dik_cm', 'ray_disi_yatay_cm', 'en_uzun_ray_disi_cm', 'en_uzun_yatay_ray_disi_cm', 'toplam_cm'):
            dz[key] = round(dz[key], 2)
        rapor['duzen'] = dz
        hata = (len(rapor['gecis']) + len(rapor['kablo_kablo']) + len(rapor['kablo_fis']) + len(rapor['yaricap']) +
                len(rapor['kuyruk']) + sum(1 for e in rapor['fis'] if e['carpisma'] or e['eksen_hatasi'] > .5))
        rapor['hata'] = hata
        if yaz:
            g = self.grup
            print("DEMET %s: %d kablo, %d fis govdesi, %d lehim/klemens ucu" % (
                g, len(self.kablolar), len([f for f in self.fisler if f['tip'] not in ('lehim', 'vida')]),
                len([f for f in self.fisler if f['tip'] in ('lehim', 'vida')])))
            for e in rapor['gecis']:
                print("  GECIS %-8s x %-22s %3d nokta, %.1f mm  (x,s,z) %s" % (e['kablo'], e['parca'], e['nokta'], e['derinlik_mm'], e['yer']))
            for e in rapor['kablo_kablo']:
                print("  KABLO-KABLO %s x %s  %.1f mm  (x,s,z) %s" % (e['a'], e['b'], e['derinlik_mm'], e['yer']))
            for e in rapor['kablo_fis']:
                print("  KABLO-FIS %s x fis %s  %.1f mm  (x,s,z) %s" % (e['kablo'], e['fis'], e['derinlik_mm'], e['yer']))
            for e in rapor['fis']:
                if e['carpisma']:
                    print("  FIS CARPISMA %-8s (%s) x %s" % (e['kod'], e['soket'], ", ".join(e['carpisma'])))
            for e in rapor['yaricap']:
                print("  YARICAP %-8s %.2f x cap (%.2f cm, sinir %.2f)  koseler (no, istenen, olan): %s" % (e['kablo'], e['oran'], e['yaricap_cm'], e['sinir_cm'], e['kose']))
            for e in rapor['kuyruk']:
                print("  KUYRUK %-8s uc %s  %.2f cm" % (e['kablo'], e['uc'], e['kuyruk_cm']))
            for e in dz['kablo']:
                if e['capraz_cm'] > .005 or e['egik_cm'] > .005:
                    print("  DUZEN %-6s capraz(>=15) %.2f cm  egik(>=3) %.2f cm  %s" % (e['kod'], e['capraz_cm'], e['egik_cm'], e['capraz']))
            for e in dz['kablo']:
                if e['ray_disi_yatay_cm'] > 1.0:
                    print("  RAYDISI %-6s yatay %.1f cm (en uzun %.1f)  dik %.1f cm  / %.1f cm" % (
                        e['kod'], e['ray_disi_yatay_cm'], e['en_uzun_yatay_ray_disi_cm'], e['ray_disi_dik_cm'], e['uzunluk_cm']))
            print("  DUZEN toplam: capraz %.2f cm, egik %.2f cm, ray disi %.1f cm (dik inis/cikis %.1f + yatay %.1f; en uzun yatay %.1f cm) / %.0f cm kablo, %d ray" % (
                dz['capraz_cm'], dz['egik_cm'], dz['ray_disi_cm'], dz['ray_disi_dik_cm'], dz['ray_disi_yatay_cm'], dz['en_uzun_yatay_ray_disi_cm'],
                dz['toplam_cm'], len(raylar)))
            print("  %s: %d hata (gecis %d, kablo-kablo %d, kablo-fis %d, fis %d, yaricap %d, kuyruk %d)" % (
                g, hata, len(rapor['gecis']), len(rapor['kablo_kablo']), len(rapor['kablo_fis']),
                sum(1 for e in rapor['fis'] if e['carpisma'] or e['eksen_hatasi'] > .5), len(rapor['yaricap']), len(rapor['kuyruk'])))
        return rapor
