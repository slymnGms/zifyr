# -*- coding: utf-8 -*-
"""
13_YanKamera: sol ve sag yan aynanin kameralari (zifyr/dikiz-ayna.md "Yan aynalar").

Kamera: Raspberry Pi Camera Module 3 Wide (kart 25 x 24, delikler 21 x 12,5 O2,2, toplam 12,4 mm). Yuva M-YAN tasiyicisinin ust rayina
DISTAN iki M2 ile vidalanir; panelde elektrik yok, yalniz yuvanin gectigi pencere acilir (bosalt.py, YAN_KAM); pencerenin arkasi panelden sonra tipayla kapanir. Serit kablo (yana bukulmez: donuslerde duz katlanir) Pi'nin
kamera girisine gider: sol CAM/DISP 0, sag CAM/DISP 1. Yol noktalari bos hacimde aranip buraya yazildi; yer degisirse denetim satirini oku.

YER, pi/yan_kamera.py VARSAYILAN["yer"] ile aynidir (testi: pi/tests/test_yan_kamera.py). Modeli kapatmak icin: BAT_YAN_KAMERA=0
"""
import math
import os

from mathutils import Matrix, Vector

import bpy
import iskelet as isk
import moduller
import ortak as o
import tasiyici
import tutucu as tt
from ortak import G, Q, X, Y, Z

ACIK = os.environ.get('BAT_YAN_KAMERA', '1') != '0'
YER = dict(x=14.0, y=9.8, z=6.6, yon=55.0, egim=12.0, fov=102.0)      # cm: x disa, y yerden, z akslarin ortasindan one; yon duz arkadan disa, egim asagi (derece)
S = (o.FRONT_AXLE_S + o.REAR_AXLE_S) / 2 - YER['z']                    # merceğin s'i
KART = dict(w=2.5, h=2.4, t=.10, on=.86, boy=1.24, delik=(1.05, (-.99, .26)))      # on: mercek ucundan kart on yuzune; delik z'leri kart merkezine gore
MERCEK_Z = .02                                                         # mercek ekseni kart merkezinden
DUVAR, ARKA = .12, 1.46                                                # yuva cidari; arka kapagin dis yuzu (mercek ucundan)
HX, HZ, KOSE = 1.42, 1.38, .32                                         # yuva dis yari olculeri, pah
RAY_VIDA = (23.75, 25.1)                                             # rayin dis yuzune iki M2'nin s'i
PABUC = (22.6, 25.48)
RAY_Z = 8.95
TIPA = (23.3, 25.46)                                                 # tipanin s araligi: onu yuva kapatir

# Serit kablo yana bukulmez ve burulmaz. Yolu yalniz uc seyden kurulur: duz parca, duz katlama (iki duz parca ust uste, FAY arayla), kalinlik yonunde donus (R >= R_BUK).
# KAT: katlama noktalari (disa x, s), kameradan Pi'ye. 1 yuvanin arkasinda; 2 orta askinin arkasinda, borunun altindan ice; 3 borunun ic yaninda arkaya; 4 Pi'nin CAM/DISP yuvasi hizasinda.
# Z: parcalarin yuksekligi. Sagda ilk parcanin ic kenari bos modul kutusunun (elektronik.YEDEK_KUTU, z 10,2'ye kadar) disina 5 mm sarkar, ustunden gecer: kutu bos kalir (tools/bos_yer_test.py).
KAT = [(11.24, 20.52), (10.42, 32.6), (6.10, 32.6), (6.10, 38.63)]
KAT_ZZ = {'L': (9.97, 10.33, 10.50), 'R': (9.97, 10.33, 10.52)}        # birinci katlama, ray boyu, Pi'ye giden son parca
KABLO = 50.0                                                           # cm: alinan kablo; artani akordeon olur
R_BUK, KALIN, FAY = .5, .03, .05                                       # serbest donus en az 5 mm (T); serit kalinligi; ust uste iki katin eksen araligi
HW, HW_PI = .80, .575                                                  # yari genislik: 16 mm, Pi fisinde 11,5 mm
AKOR = (34.45, 37.45)                                                  # akordeonun sigdigi s araligi (tepsi)
PI_UC = {'L': (1.28, 38.63), 'R': (.66, 38.63)}                        # CAM/DISP 0 ve 1 yuvalarinin (x, s) ortasi: Pi 5 cizimi
PI_Z = tt.KAT_Z + .56


def cerceve(sg):
    """Yerel +Y kameranin ICINE (bakisin tersi), X yatay, Z yukari; sifir mercek ucu."""
    a, e = math.radians(YER['yon']), math.radians(YER['egim'])
    f = Vector((sg * math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), -math.sin(e)))      # model: arka = +Y
    y = -f
    x = y.cross(Z).normalized()
    z = x.cross(y)
    return Matrix((x, y, z)).transposed().to_4x4(), Q(sg * YER['x'], S, YER['y'])


def sekiz(hx, hz, k, y):
    return [Vector((a, y, b)) for a, b in ((hx - k, -hz), (hx, -hz + k), (hx, hz - k), (hx - k, hz), (-hx + k, hz), (-hx, hz - k), (-hx, -hz + k), (-hx + k, -hz))]


def halka(g, d0, d1, t, m):
    """Iki sekizgen kesit arasinda ince cidar: her kenar ayri disbukey parca (bosalt parca parca keser)."""
    def ic(p, y):
        q = Vector((p.x, 0, p.z))
        return Vector((p.x * (1 - t / abs(q.x) if abs(q.x) > t else 1), y, p.z * (1 - t / abs(q.z) if abs(q.z) > t else 1)))
    for i in range(8):
        j = (i + 1) % 8
        g.loft([d0[i], d0[j], ic(d0[j], d0[j].y), ic(d0[i], d0[i].y)], [d1[i], d1[j], ic(d1[j], d1[j].y), ic(d1[i], d1[i].y)], m)


def kamera(coll, sd, M):
    g = G('yan_kamera_' + sd, coll, M)
    k, on = KART, KART['on']
    g.box((0, on + k['t'] / 2, -MERCEK_Z), (k['w'], k['t'], k['h']), 'pcb_green')
    g.box((0, (on + .30) / 2 + .02, 0), (.86, on - .30, .86), 'chip')              # odak motorlu mercek govdesi
    g.cyl((0, .17, 0), .36, .34, 'chip', d=Y, seg=24)
    g.cyl((0, -.004, 0), .24, .012, 'lens', d=Y, seg=20)
    g.box((0, on + k['t'] + .13, -.92), (2.1, .26, .52), 'chip')                    # 15 pimli FPC yuvasi: arka yuzde, alt kenarda
    o.disari(g.done(), 14.5)                                                        # yan panelin penceresinden bilerek tasar (olculen 13,8)


def yuva(coll, sd, sg, M, ray):
    """On yuzu merceğe acik, arkaya dogru genisleyen govde + rayin dis yuzune oturan pabuc."""
    C = 'plastic'
    g = G('yan_yuva_' + sd, coll, M)
    on, tam, arka = sekiz(.72, .66, .18, .10), sekiz(HX, HZ, KOSE, .80), sekiz(HX, HZ, KOSE, ARKA - DUVAR)
    halka(g, on, tam, DUVAR, C)
    halka(g, tam, arka, DUVAR, C)
    for i in range(24):                                                             # merceğin cevresindeki on yuz: O7,6 delikli
        a, b = 2 * math.pi * i / 24, 2 * math.pi * (i + 1) / 24

        def dis(t):
            c, s_ = math.cos(t), math.sin(t)
            r = min(.70 / max(abs(c), 1e-6), .64 / max(abs(s_), 1e-6), (.70 + .64 - .18) / (abs(c) + abs(s_)))
            return c * r, s_ * r
        pts = [(.38 * math.cos(a), .38 * math.sin(a)), dis(a), dis(b), (.38 * math.cos(b), .38 * math.sin(b))]
        g.loft([Vector((p, .06, q)) for p, q in pts], [Vector((p, .16, q)) for p, q in pts], C)
    for sx in (-1, 1):                                                              # dort direk: kart on yuzune dayanir
        for dz in KART['delik'][1]:
            g.cyl((sx * KART['delik'][0], KART['on'] - .16, dz - MERCEK_Z), .20, .32, C, d=Y, seg=10)
    g.M = Matrix.Identity(4)
    # pabuc: rayin dis yuzunde 2 mm levha; yuvanin alt ic kosesine iki kaburga ile baglanir
    p0, p1 = Q(0, PABUC[0], RAY_Z), Q(0, PABUC[1], RAY_Z)
    a_, b_ = ray(PABUC[0]), ray(PABUC[1])
    alt, ust = -.33, .72
    dis_ = lambda q, x, dz: Vector((x, q.y, q.z + dz))
    g.loft([dis_(p0, a_, alt), dis_(p1, b_, alt), dis_(p1, b_, ust), dis_(p0, a_, ust)],
           [dis_(p0, a_ + sg * .2, alt), dis_(p1, b_ + sg * .2, alt), dis_(p1, b_ + sg * .2, ust), dis_(p0, a_ + sg * .2, ust)], C)
    for lx, lz in ((1.24, -1.14), (.9, -HZ + .08)):                                 # kapagin alt vidasina ve kenarina girmesin; yuvanin icinden (kameranin fisi, serit) gecmesin
        u = M @ Vector((lx * sg, .95, lz))
        s_ = min(max(o.s_of(u), PABUC[0] + .15), PABUC[1] - .15)
        k_ = Q(ray(s_) + sg * .1, s_, RAY_Z + ust - .12)
        g.bar(k_, u, .3, .22, C)
    o.disari(g.done(), 17.5)                                                        # olculen 16,7; govdenin en dis cizgisini (16,2 cm) asmaz
    for i, s_ in enumerate(RAY_VIDA):
        x_ = ray(s_)
        tt.bagla(coll, 'v_yankam_%s_%d' % (sd, i + 1), 'yan_yuva_' + sd, 'carrier_side_' + sd, Q(x_, s_, RAY_Z), -X * sg, 'M2x5', 'tezgah', t=.2)


def kapak(coll, sd, sg, M):
    """Arka kapak: iki capraz M2 x 10 hem kapagi hem karti yuvanin direklerine ceker. Ortasinda serit yarigi."""
    g = G('yan_kapak_' + sd, coll, M)
    a, b = ARKA - DUVAR, ARKA
    ust, hx = HZ - .02, HX - .02
    alt = HZ - .11                                                                  # altta pabucun kaburgalari var
    ic = hx - .16                                                                   # arac tarafinda pabuc levhasi var
    g.loft(*[[Vector((x, y, z)) for x, z in ((-hx, .1), (hx, .1), (hx, ust - KOSE), (hx - KOSE, ust), (-hx + KOSE, ust), (-hx, ust - KOSE))] for y in (a, b)], 'plastic')
    g.loft(*[[Vector((x * sg, y, z)) for x, z in ((-hx, -alt + KOSE), (-hx + KOSE, -alt), (-.72, -alt), (ic, -.38), (ic, -.22), (-hx, -.22))] for y in (a, b)], 'plastic')
    for sx in (-1, 1):
        d_ = ic if sx == sg else hx
        g.box((sx * (d_ + hx - .46) / 2, (a + b) / 2, -.06), (d_ - hx + .46, b - a, .38), 'plastic')
    arka = KART['on'] + KART['t']
    n = M.to_3x3() @ -Y
    for i, (sx, dz) in enumerate(((-sg, KART['delik'][1][0]), (sg, KART['delik'][1][1]))):
        q = Vector((sx * KART['delik'][0], 0, dz - MERCEK_Z))
        k_ = Vector((math.copysign(.7071, q.x), 0, -.7071)) if i == 0 else Vector()      # alttaki burc yuvanin pahli kosesine bakar: o yani duz
        hal = [Vector((.18 * math.cos(t), 0, .18 * math.sin(t))) for t in (math.pi * n_ / 8 for n_ in range(16))]
        hal = [h + q - k_ * max(0.0, h.dot(k_) - .12) for h in hal]
        g.loft([h + Y * arka for h in hal], [h + Y * a for h in hal], 'plastic')     # kapaktan karta dayama burcu
        p = M @ Vector((q.x, arka, q.z))
        tt.bagla(coll, 'v_yankam_%s_%d' % (sd, i + 3), 'yan_kapak_' + sd, 'yan_kamera_' + sd, p, n, 'M2x10', 'tezgah', t=ARKA - arka)      # burc karta, kart direge basar; vida direkte tutunur
        o.disari(bpy.data.objects['vida_yankam_%s_%d' % (sd, i + 3)], (9, 4)[i])
    o.disari(g.done(), 11.5)
    moduller.tutucu('g_yan_kamera_' + sd, 'gecme', 'yan_kamera_' + sd, 'yan_yuva_' + sd, (p.x, o.s_of(p), p.z), n, 'dort direk ile kapak burclari arasinda', 'tezgah')


def tipa(coll, sd, sg, ray, yuz):
    """Panelin penceresinde pabucun onunde kalan aciklik: panelden SONRA distan bastirilan tipa. Dis yuzu kabukla bir, vida baslarini orter; ayagi pabuca oturur."""
    def dis(s_, z, d):
        return yuz.ray_cast(Q(sg * 30, s_, z), -X * sg)[0] - X * sg * d
    g = G('yan_tipa_' + sd, coll)
    z0, z1, n = RAY_Z - .31, RAY_Z + .70, 8
    ss = [TIPA[0] + (TIPA[1] - TIPA[0]) * i / n for i in range(n + 1)]
    for a, b in zip(ss, ss[1:]):
        for c, d in ((z0, (z0 + z1) / 2), ((z0 + z1) / 2, z1)):
            for k in (((a, c), (b, c), (b, d)), ((a, c), (b, d), (a, d))):          # ucgen: kabuk burada duzlem degil
                g.loft([dis(*q, .02) for q in k], [dis(*q, .14) for q in k], 'body')
    s_, z = sum(RAY_VIDA) / 2, RAY_Z + .2
    u = Q(ray(s_) + sg * .2, s_, z)                                                 # iki vida basinin arasinda ayak
    w = dis(s_, z, .1)
    g.box((u + w) / 2, (abs(w.x - u.x), .5, .6), 'body')
    g.done()
    moduller.tutucu('g_yan_tipa_' + sd, 'gecme', 'yan_tipa_' + sd, 'yan_yuva_' + sd, (u.x, s_, z), -X * sg, 'distan bastirilir, bir damla silikon', 'arac')


def yuvarla(nok, r):
    """(h, z) kirik cizgisinin koselerini r yaricapli yayla yuvarlar. r: kose basina yaricap (0: keskin kat)."""
    out = [Vector(nok[0])]
    for i in range(1, len(nok) - 1):
        a, b, c = Vector(nok[i - 1]), Vector(nok[i]), Vector(nok[i + 1])
        u, v = (b - a), (c - b)
        d = math.acos(max(-1.0, min(1.0, u.normalized().dot(v.normalized()))))
        if r[i] <= 0 or d < 1e-4:
            out.append(b)
            continue
        t = r[i] * math.tan(d / 2)
        if t > u.length + 1e-6 or t > v.length + 1e-6:
            raise ValueError('yan kamera seridi: %s kosesine %.1f mm yaricap sigmiyor' % (tuple(round(q, 2) for q in b), r[i] * 10))
        p0, u, v = b - u.normalized() * t, u.normalized(), v.normalized()
        n = Vector((-u.y, u.x)) * (1 if u.x * v.y - u.y * v.x > 0 else -1)
        m, k = p0 + n * r[i], max(2, math.ceil(math.degrees(d) / 9))
        for q in range(k + 1):
            f = d * q / k
            out.append(m - n * (r[i] * math.cos(f)) + u * (r[i] * math.sin(f)))
    out.append(Vector(nok[-1]))
    return [p for i, p in enumerate(out) if i == 0 or (p - out[i - 1]).length > 1e-5]


def parca(g, p0, u, cz, hw, k0, k1):
    """Bir duz gidis: p0'dan yatay u yonunde. cz: (h, z) orta cizgisi; hw(i): yari genislik; k0, k1: bas ve son kenarin egimi (katlama cizgisi, h / yan)."""
    w = Vector((-u.y, u.x, 0))
    n = len(cz)
    kes = []
    for i, c in enumerate(cz):
        a = (cz[i] - cz[i - 1]).normalized() if i else (cz[1] - cz[0]).normalized()
        b = (cz[i + 1] - cz[i]).normalized() if i < n - 1 else a
        t = a + b
        t = t.normalized() if t.length > 1e-4 else a
        q = KALIN / 2 / max(.5, abs(t.dot(a)))                                      # gonye: kalinlik donuste korunur
        nn = Vector((-t.y, t.x)) * q
        e = k0 if i == 0 else k1 if i == n - 1 else 0.0

        def nk(y, sg_, c=c, nn=nn, e=e):
            z = c + nn * sg_
            return p0 + u * (z.x + y * e) + w * y + Z * z.y
        h = hw(i)
        kes.append([nk(-h, -1), nk(h, -1), nk(h, 1), nk(-h, 1)])
    for a, b in zip(kes, kes[1:]):
        g.loft(a, b, 'label_w')
    return sum((b - a).length for a, b in zip(cz, cz[1:]))


def serit(coll, sd, sg, M):
    """Serit kablonun yolu (KAT, KAT_ZZ). Kameranin yuvasinda kart arkasindan yukari cikip kapagin yarigindan doner; Pi'ye yandan gelip asagi donerek girer: fisin boyu s yonunde, serit burulmaz."""
    zf, zr, zp = KAT_ZZ[sd]
    bas, kose, cik = (M @ Vector(q) for q in ((0, KART['on'] + KART['t'] + .28, -1.0), (0, KART['on'] + KART['t'] + .28, -.06), (0, ARKA + .10, -.06)))
    f0 = M.to_3x3() @ Y
    f0 = Vector((f0.x, f0.y, 0)).normalized()
    F = [Q(sg * x, s, 0) for x, s in KAT]
    F[0] = Vector((bas.x, bas.y, 0)) + f0 * (F[0] - Vector((bas.x, bas.y, 0))).dot(f0)      # ilk katlama tam cikis ekseninde
    px, ps = PI_UC[sd]
    uc = [Vector((bas.x, bas.y, 0))] + F + [Q(px, ps, 0)]
    yon = [(b - a).normalized() for a, b in zip(uc, uc[1:])]
    boy = [(b - a).length for a, b in zip(uc, uc[1:])]
    h = lambda p: ((Vector((p.x, p.y, 0)) - uc[0]).dot(f0), p.z)
    # her parca: (h, z) koseleri ve kose yaricaplari. Katlamalarin iki yaninda 1 cm duz
    s_h = lambda i, s: abs(s - o.s_of(uc[i])) / abs(yon[i].y)                     # s'den parca boyuna
    x_h = lambda i, x: abs(abs(uc[i].x) - x) / abs(yon[i].x)
    P = [
        ([h(bas), h(kose), h(cik), (h(cik)[0] + .42, zf), (boy[0], zf)], [0, .22, R_BUK, R_BUK, 0]),
        ([(0, zf + FAY), (s_h(1, 20.97), zf + FAY), (s_h(1, 21.58), zr - .08), (s_h(1, 23.2), zr - .08), (s_h(1, 24.4), zr), (boy[1], zr)], [0, R_BUK, R_BUK, 1.5, 1.5, 0]),      # kutunun kenarindan once yukselir; panelin alcak yerinden (s 22-23) 0,8 mm asagidan gecer
        ([(0, zr + FAY), (boy[2], zr + FAY)], [0, 0]),
        None,
        ([(0, zp + FAY), (boy[4], zp + FAY), (boy[4], PI_Z + .25)], [0, R_BUK, 0]),
    ]
    say = lambda q: sum((b - a).length for a, b in zip(q, q[1:]))
    z3 = zr + 2 * FAY
    a_, b_ = s_h(3, AKOR[0]), s_h(3, AKOR[1])
    sabit = sum(say(yuvarla(*q)) for q in P if q) + boy[3]
    kat = max(1, math.ceil((KABLO - sabit) / (2 * (b_ - a_))))                     # kac Z kat
    lp = (KABLO - sabit) / (2 * kat) - FAY                                         # bir katin boyu: toplam tam kablo boyu
    m0 = (a_ + b_ - lp) / 2
    k = [(0, z3), (m0 + lp, z3)]
    for i in range(kat):
        z = z3 + FAY * (2 * i + 1)
        k += [(m0 + lp, z), (m0, z), (m0, z + FAY), (m0 + lp if i < kat - 1 else boy[3] - .95, z + FAY)]
    ust = k[-1][1]
    k += [(boy[3], zp)] if abs(ust - zp) < 1e-3 else [(boy[3] - .85, zp), (boy[3], zp)]
    P[3] = (k, [0] * len(k))
    g = G('kb_yan_%s_kamera' % sd, coll)
    top = 0.0
    cizgi = []
    for i, (kk, r) in enumerate(P):
        cz = yuvarla(kk, r)

        def egim(a, b, u):                                                          # katlama cizgisi a ile b yonlerinin aciortayi; u parcasinin kenarinda h / yan
            c = (a + b).normalized()
            return c.dot(u) / c.dot(Vector((-u.y, u.x, 0)))
        k0 = egim(yon[i - 1], yon[i], yon[i]) if i else 0.0
        k1 = egim(yon[i], yon[i + 1], yon[i]) if i < 4 else 0.0
        hw = lambda j: HW
        if i == 4:                                                                  # Pi ucu dar: 16 mm'den 11,5 mm'ye son 2 cm'de iner
            L = boy[4]
            cz[1:1] = [Vector((L - 2.2, cz[0].y)), Vector((L - 1.6, cz[0].y))]
            hw = lambda j: HW if j <= 1 else HW_PI
        top += parca(g, uc[i], yon[i], cz, hw, k0, k1)
        cizgi += [uc[i] + yon[i] * c.x + Z * c.y for c in cz]
        if i < 4:                                                                   # katin sirti: iki duz parcayi katlama cizgisinde birlestirir
            c = (yon[i] + yon[i + 1]).normalized()
            d = (yon[i] - yon[i + 1]).normalized() * KALIN
            yy = HW / abs(c.dot(Vector((-yon[i].y, yon[i].x, 0))))
            z0, z1 = cz[-1].y - KALIN / 2, cz[-1].y + FAY + KALIN / 2
            g.loft([uc[i + 1] + c * q + Z * z for q, z in ((-yy, z0), (yy, z0), (yy, z1), (-yy, z1))],
                   [uc[i + 1] + c * q + d + Z * z for q, z in ((-yy, z0), (yy, z0), (yy, z1), (-yy, z1))], 'label_w')
    o.disari(g.done(), 4.5)                                                         # yuvanin icindeki ucu
    g = G('fis_kat_cam_%s' % sd, coll)                                              # Pi'deki 22 pimli yuva
    g.box(Q(px, ps, PI_Z + .2), (.32, 1.35, .40), 'chip')
    g.done()
    moduller.tutucu('g_yan_serit_' + sd, 'gecme', 'kb_yan_%s_kamera' % sd, 'yan_kamera_' + sd, (bas.x, o.s_of(bas), bas.z), (0, 0, -1), 'FPC mandali, iki ucta', 'arac')
    moduller.tutucu('g_yan_cam_' + sd, 'gecme', 'fis_kat_cam_%s' % sd, 'pi5', (px, ps, PI_Z), (0, 0, -1), 'Pi kartinda sabit yuva', 'hazir')
    klips(coll, sd, sg, uc[1] + yon[1] * s_h(1, KLIPS_S), zr)
    tepsi(coll, sd, sg, z3, ust, m0, lp, o.s_of(uc[3]))
    print('YAN KAMERA %s serit: yol %.1f cm + akordeon %d x 2 x %.1f cm = %.1f cm; 4 duz katlama, en kucuk donus %.0f mm (yuvanin icinde 2,2 mm)' % (
        sd, sabit, kat, lp, top, R_BUK * 10))
    return round(top, 1), round(sabit, 1), cizgi


KLIPS_S = 25.6                                                          # kamera yanindaki tutucu: boruya alttan gecen klips


def klips(coll, sd, sg, p, z):
    """Kameraya yakin tutucu: iskelet borusuna gecer, agzi seridin ic kenarini tutar (yandan surulur). Panele degmez."""
    ad = 'yan_serit_klips_' + sd
    s, C = o.s_of(p), 'petg_frame'
    XL, r, zb = isk.XL, isk.TR, isk.lon_z(s)
    k = lambda x0, x1, z0, z1, en=.8: g.box(Q(sg * (x0 + x1) / 2, s, (z0 + z1) / 2), (x1 - x0, en, z1 - z0), C)
    g = G(ad, coll)
    alt = zb - r - .14
    k(XL - r - .14, XL - r, alt, zb + .12)                                          # iki yanak ve taban: boruyu alttan sarar
    k(XL + r, XL + r + .14, alt, zb + .12)
    k(XL - r - .14, XL + r + .14, alt, zb - r)
    ic = abs(p.x) - HW                                                              # seridin ic kenari
    zu = z + KALIN / 2 + .03
    k(XL + r + .02, ic - .04, min(alt, zu), max(alt + .2, zu + .14))               # kol
    k(ic - .20, ic - .04, z - .115, max(alt + .2, zu + .14))                        # agzin arkasi
    k(ic - .06, ic + .55, zu, zu + .12)                                             # ust dudak
    k(ic - .06, ic + .45, z - .115, z - KALIN / 2 - .02)                            # alt dudak
    g.done()
    moduller.tutucu('g_' + ad, 'gecme', ad, 'frame_tubes', (sg * XL, s, zb - r), (0, 0, 1), 'boruya alttan gecen klips', 'tezgah')


def tepsi(coll, sd, sg, z, ust, m0, lp, s0):
    """Pi'ye yakin tutucu: akordeonu alttan tasiyan tepsi, orta dugumun ic yuzune bir M2 ile; dugumun altina giren dudak donmesini engeller. Cirt bant iki yariktan gecer (yan_serit_bag)."""
    ad = 'yan_serit_tepsi_' + sd
    C = 'petg_frame'
    a, b = s0 + m0 + .1, s0 + m0 + lp - .1
    xc, xi, xd = KAT[2][0], KAT[2][0] - HW - .03, 7.14                                # xd: frame_nodes_T2'nin ic yuzu
    za, zt = z - KALIN / 2 - .02 - .15, z - KALIN / 2 - .02
    k = lambda x0, x1, s_0, s_1, z0, z1, m=C: g.box(Q(sg * (x0 + x1) / 2, (s_0 + s_1) / 2, (z0 + z1) / 2), (x1 - x0, s_1 - s_0, z1 - z0), m)
    g = G(ad, coll)
    sm = (a + b) / 2 + .35
    y0, y1 = sm - .3, sm + .3                                                       # bandin yariklari: tepsinin iki kenarinda
    k(xi + .12, xd - .28, a, b, za, zt)
    for q0, q1 in ((a, y0), (y1, b)):
        k(xi - .1, xi + .14, q0, q1, za, zt)
        k(xd - .30, xd, q0, q1, za, zt)
    k(xi - .1, xi - .01, 35.32, y0, zt - .01, ust + .03)                                 # ic kenarda alcak siper
    k(xd - .13, xd, 34.45, 35.25, za, 11.3)                                          # dugume dayanan kulak
    k(xd - .02, xd + .45, 34.45, 35.25, 10.44, 10.56)                                # dugumun alt yuzune (z 10,58) giren dudak
    g.done()
    g = G('yan_serit_bag_' + sd, coll)                                              # 5 mm cirt bant
    x0, x1, z0, z1 = xi - .02, xd - .17, za - .05, ust + KALIN / 2 + .02
    for q in ((x0, x1, z0, z0 + .04), (x0, x1, z1, z1 + .04), (x0 - .04, x0, z0, z1 + .04), (x1, x1 + .04, z0, z1 + .04)):
        k(q[0], q[1], sm - .25, sm + .25, q[2], q[3], 'velcro')
    g.done()
    tt.bagla(coll, 'v_yanserit_%s_1' % sd, ad, 'frame_nodes_T2', Q(sg * xd, 34.85, 11.04), X * sg, 'M2x5', 'tezgah', t=.13)
    moduller.tutucu('g_yan_serit_bag_' + sd, 'gecme', 'yan_serit_bag_' + sd, ad, (sg * xc, sm, za), (0, 0, 1), 'cirt bant: akordeonu tepsiye baglar', 'arac')


def build(coll):
    if not ACIK:
        o.anchors_save('yan_kamera', dict(acik=False))
        return
    moduller.sifirla()
    tb = tasiyici.Taban()
    yuz = o.bvh_of(o.build_surface())
    ham = {'acik': True, 'yer': dict(YER)}
    for sd, sg in (('L', 1), ('R', -1)):
        R, p = cerceve(sg)
        M = Matrix.Translation(p) @ R

        def ray(s_, bv=tb.bvh['carrier_side_' + sd], sg=sg):
            h = bv.ray_cast(Q(sg * 14.5, s_, RAY_Z), -X * sg)                       # rayin dis yuzu
            return h[0].x
        kamera(coll, sd, M)
        yuva(coll, sd, sg, M, ray)
        kapak(coll, sd, sg, M)
        tipa(coll, sd, sg, ray, yuz)
        boy, yol, _k = serit(coll, sd, sg, M)
        ham['serit_' + sd], ham['serit_yol_' + sd] = boy, yol
        print('YAN KAMERA %s: ray dis yuzu x %.2f / %.2f, serit yolu %.1f cm (kablo %.0f cm)' % (sd, ray(RAY_VIDA[0]), ray(RAY_VIDA[1]), yol, KABLO))
    ham['baglanti'] = moduller.kayit()
    o.anchors_save('yan_kamera', ham)
