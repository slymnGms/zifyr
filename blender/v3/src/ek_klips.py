"""MODUL taban kartinin kablo tutuculari (yalniz BAT_OPSIYON=...,ek_modul): kitle basilan dort kablo klipsi.

Olagan modelde uretilmez. Tasiyicilarin kendi eyerleri kullanilmaz: kart sonradan takilir, kat levhasi ve iskelet o gun coktan basilmistir.
Ucu gecme, biri vidali; yapistirma yok, aractaki parcalar degismez:
  klips_ek_1  T0 burun koprusunun egik kolu (5 x 5 mm), alttan
  klips_ek_2  sag ust on boru (O 6 mm), iceriden: borunun disinda davlumbaza 1 mm kalir, agiz o yana bakar
  klips_ek_3  katin sag on askisi (9 x 8 mm dikme), distan; X3R'nin altindan sarar
  klips_ek_4  kat levhasindaki bos modul deligi (x -77,5, s 218,5): M2,5 insert ve vida
Olculer cm. Kopca payi: agiz 0,4 mm / yan dar, yanak 1,2 mm.
"""
from mathutils import Matrix, Vector

import elektronik
import iskelet_olcu as isk
import moduller
import ortak as o
import tutucu as tt
from ortak import G, Q, X, Z

C = 'petg_frame'
T, PAY, DIS = .12, .02, .04                        # yanak kalinligi, bosluk, kopca disi (yan basina)
SAG = -1


def _eyer(g, p, yon, d, r, kok, w=.30, h=.24):
    """Ustu acik U yatak (demet.klips ile ayni olcu) + yataktan tabana kol. d: yataktan tabana dogru yon."""
    yon = yon.normalized()
    dn = (d - yon * d.dot(yon)).normalized()
    side = yon.cross(dn).normalized()
    R = Matrix((side, yon, -dn)).transposed()
    c, en = 2 * r + .02, .32
    for sg in (-1, 1):
        g.box(p + side * sg * (c / 2 + .045) + dn * .03, (.07, en, c + .08), C, rot=R)
        g.box(p + side * sg * (c / 2 + .045 - c * .06) - dn * (c / 2 + .035), (.07 + c * .12, en, .07), C, rot=R)       # agiz dudagi
    g.box(p + dn * (c / 2 + .10), (c + .16, en, .18), C, rot=R)
    a = p + dn * (c / 2 + .15)               # kol egik gelir: kosesi yataga tasmasin
    if (kok - a).length > .05:
        g.bar(a, kok, w, h, C)
    return dn


def _kanal(g, M, en, yari, alt, ust, boru=0.0):
    """Yerel eksende (x: cubuk boyu, y: yanaklar arasi, z: agiza dogru) U kanal ve iki kopca disi. yari: cubugun yari genisligi, alt / ust: yuzleri."""
    R = M.to_3x3()
    k = lambda y0, y1, z0, z1: g.box(M @ Vector((0, (y0 + y1) / 2, (z0 + z1) / 2)), (en, y1 - y0, z1 - z0), C, rot=R)
    yi, tep = yari + PAY, (ust + PAY + .12) if not boru else .31
    dis = DIS if not boru else boru + PAY - .26                       # boruda agiz 5,2 mm: O 6 boru gecerken yanaklar 0,4'er mm acilir
    k(-yi - T, yi + T, alt - PAY - T, alt - PAY)
    for sg in (-1, 1):
        a, b = sorted((sg * yi, sg * (yi + T)))
        k(a, b, alt - PAY - T, tep)
        a, b = sorted((sg * (yi - dis - (PAY if not boru else 0)), sg * (yi + T)))
        k(a, b, (ust + PAY) if not boru else .19, tep)


def koy(coll, k, r, smp, yol):
    """smp: kablonun cizilen noktalari, yol: birikimli boy. Dondurur: destek noktalarinin sirasi (kablolar.py klips raporu bununla sayar)."""
    n = len(smp)
    teget = lambda j: (smp[min(j + 1, n - 1)] - smp[max(j - 1, 0)]).normalized()
    s_de = lambda s: min(range(1, n - 1), key=lambda j: abs(o.s_of(smp[j]) - s))
    ek = lambda x, z: Matrix(((x[0], 0, z[0], 0), (0, 1, 0, 0), (x[1], 0, z[1], 0), (0, 0, 0, 1)))        # x ve z: model (x, z) duzleminde birim
    def yer(M, p):
        M = M.copy()
        M.translation = p
        return M
    sira = []

    def bitir(no, g, j, karsi, nokta, eksen, not_):
        ad = 'klips_ek_%d' % no
        g.done()
        sira.append(j)
        moduller.tutucu('g_' + ad, 'gecme', ad, karsi, (nokta.x, o.s_of(nokta), nokta.z), tuple(eksen), not_, 'tezgah')

    # 1: T0 koprusunun egik kolu; kol on yanaktan iner
    j = s_de(8.93)
    a, b = Vector((-5.1, 0, isk.ZB0)), Vector((-(isk.XL - .4), 0, isk.lon_z(isk.S_T0)))
    u = (a - b).normalized()                                              # +x yonunde
    M = ek((u.x, u.z), (-u.z, u.x))
    t = (smp[j].x - a.x) / (b.x - a.x)
    c = a + (b - a) * t
    c.y = Q(0, isk.S_T0, 0).y
    M = yer(M, c)
    g = G('klips_ek_1', coll)
    _kanal(g, M, .7, .25, -.25, .25)
    kok = M @ Vector((0, -.28, -.25 - PAY - T * .5))
    _eyer(g, smp[j], teget(j), kok - smp[j], r, kok)
    bitir(1, g, j, 'frame_nodes_T0', M @ Vector((0, 0, -.25)), M.to_3x3() @ Z, 'burun koprusunun egik koluna alttan gecer')

    # 2: on boru; U yatik durur, agzi disa (-x) bakar
    j = s_de(13.35)
    s = o.s_of(smp[j])
    c = Q(SAG * isk.XL, s, isk.lon_z(s))
    g = G('klips_ek_2', coll)
    M = yer(Matrix(((0, 0, -1, 0), (1, 0, 0, 0), (0, -1, 0, 0), (0, 0, 0, 1))), c)      # yerel x -> s, y -> -z, z -> -x
    _kanal(g, M, .7, isk.TR, -isk.TR, isk.TR, boru=isk.TR)
    kok = Q(SAG * isk.XL + isk.TR + PAY + T * .5, s, c.z - .30)
    _eyer(g, smp[j], teget(j), Z, r, kok, w=.30, h=.24)
    bitir(2, g, j, 'frame_tubes_on', Q(SAG * isk.XL + isk.TR, s, c.z), -X, 'O 6 boruya iceriden gecer')

    # 3: kat askisinin dikmesi (x -7,15..-6,25, s 17,65..18,45): distan iceri surulur
    j = s_de(18.05)
    c = Q(-6.70, 18.05, 8.25)
    g = G('klips_ek_3', coll)
    M = yer(Matrix(((0, 0, 1, 0), (0, 1, 0, 0), (-1, 0, 0, 0), (0, 0, 0, 1))), c)     # yerel z -> +x (agiz iceride), yerel x -> asagi
    _kanal(g, M, .6, .40, -.45, .45)
    xk = -7.15 - PAY - T * .5
    g.box(Vector((xk, c.y, (7.95 + smp[j].z + .16) / 2)), (T, .40, smp[j].z + .16 - 7.95), C)
    _eyer(g, smp[j], teget(j), X, r, Vector((xk, smp[j].y, smp[j].z)), w=.32, h=.24)
    bitir(3, g, j, 'frame_nodes', Q(-7.15, 18.05, c.z), X, 'kat askisinin dikmesine distan gecer')

    # 4: bos modul yerinin on deligi: ayak, dikme, eyer
    j = s_de(21.85)
    dx, ds = elektronik.YEDEK_X[1], elektronik.YEDEK_S[0]                   # kablonun altindaki delik (x -9,65) degil: eyer vidanin ustunu kapatir, tornavida girmez
    kz = tt.KAT_Z
    g = G('klips_ek_4', coll)
    x0, x1 = min(dx, smp[j].x) - .30, max(dx, smp[j].x) + .30
    g.box(Q((x0 + x1) / 2, ds, kz + .15), (x1 - x0, .70, .30), C)
    _eyer(g, smp[j], teget(j), -Z, r, Q(smp[j].x, ds, kz + .15), w=.32, h=.32)
    g.done()
    sira.append(j)
    tt.bagla(coll, 'v_ek_3', 'klips_ek_4', 'deck_plate', Q(dx, ds, kz), -Z, 'M2.5x6', 'tezgah', t=.30)
    return sira
