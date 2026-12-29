# -*- coding: utf-8 -*-
"""
kilif.py - gercek kilif bicimleri. Birim mm; yerel cerceve KiCad ayak izininki: x saga, y YUKARI (KiCad y'nin tersi), z karttan yukari.
Her fonksiyon bir Y doldurur; ayni parca bir kez kurulur, kopyalari agi paylasir. Olculer uretici cizimlerindeki anma degerleridir.
"""
import math
from mathutils import Matrix
from .alet import Y, dort, daire, yuvar, iceri, serit, cer, tasi, dondur, YANK, PI

EKS_X = cer((0, 0, 0), (0, 1, 0), (0, 0, 1))        # yerel z -> dunya +x ; kesit x->y, y->z
EKS_Y = cer((0, 0, 0), (-1, 0, 0), (0, 0, 1))       # yerel z -> dunya +y ; kesit x->-x, y->z
EKS_EY = cer((0, 0, 0), (1, 0, 0), (0, 0, 1))       # yerel z -> dunya -y ; kesit x->x, y->z


# ---------------------------------------------------------------- lehim
def lehim_ped(y, cx, cy, w, h, ux, uy, uw, uh, z, k=4, m='lehim'):
    """SMD lehim yakasi: ped (cx, cy, w, h) uzerinden uc (ux, uy, uw, uh) kenarina z yuksekligine icbukey tirmanir."""
    hal = []
    for i in range(k + 1):
        t = i / k
        f = t ** .55                                       # icbukey: once hizla iceri, sonra yukari
        zz = .012 + (z - .012) * t ** 2.1
        W, H = w * .97 * (1 - f) + uw * f, h * .97 * (1 - f) + uh * f
        X, Yy = cx * (1 - f) + ux * f, cy * (1 - f) + uy * f
        hal.append([(p[0], p[1], zz) for p in dort(W, H, min(W, H) * .22, 2, (X, Yy))])
    y.loft([[(p[0], p[1], 0) for p in dort(w * .985, h * .985, min(w, h) * .2, 2, (cx, cy))]] + hal, m)


def lehim_tht(y, rp, rb, L, z0, yon=-1, k=20, m='lehim', kx=1.0):
    """Delikli bacak lehimi: rp ped yaricapi, rb bacak yaricapi, L bacagin karttan cikan boyu. yon -1: kartin alti."""
    n = 6
    hz = min(L * .72, rp * .95)
    pts = []
    for i in range(n + 1):
        t = i / n
        r = rb * 1.03 + (rp * .95 - rb * 1.03) * (1 - t) ** 2.4
        pts.append((r, hz * t + .01))
    M = tasi(0, 0, z0) @ (Matrix.Scale(-1, 4, (0, 0, 1)) if yon < 0 else Matrix.Identity(4)) @ Matrix.Diagonal((kx, 1, 1, 1))
    if yon < 0:                                             # aynalama yuz yonunu bozar: 180 derece dondur
        M = tasi(0, 0, z0) @ dondur(180, 'X') @ Matrix.Diagonal((kx, 1, 1, 1))
    y.don(pts, m, k=k, M=M)


# ---------------------------------------------------------------- iki uclu parcalar
CHIP = {'0603': (1.6, .8, .45, .30), '0805': (2.0, 1.25, .5, .40), '1206': (3.2, 1.6, .55, .5), '1210': (3.2, 2.5, 2.3, .5), '1812': (4.5, 3.2, .6, .5), '2512': (6.35, 3.2, .6, .6), '0402': (1.0, .5, .35, .22)}


def direnc(kod, yazi=''):
    L, W, H, e = CHIP[kod]
    y = Y()
    y.kutu((0, 0, H / 2), (L - .02, W, H * .82), 'seramik_beyaz', .02)
    y.kutu((0, 0, H * .92), (L - 2 * e * .8, W * .94, H * .12), 'direnc_siyah', .02)
    for s in (-1, 1):
        prof = dort(W + .02, H, .05, 2)
        y.prizma([(p[0], p[1], p[2], p[3]) for p in prof], -e / 2, e / 2, 'kalay', .03, .03, M=tasi(s * (L / 2 - e / 2), 0, H / 2) @ EKS_X)
    if yazi:
        y.yazi(yazi, W * .52, 'baski_beyaz', tasi(0, 0, H * .98), en=(L - 2 * e) * .86, z=.006)
    return y


def seramik(kod, yuk=None, renk='seramik_kahve'):
    L, W, H, e = CHIP[kod]
    H = yuk or {'0603': .8, '0805': 1.25, '1210': 2.5, '0402': .5}.get(kod, H)
    y = Y()
    y.kutu((0, 0, H / 2), (L - .06, W - .03, H - .03), renk, .05)
    for s in (-1, 1):
        y.prizma(dort(W, H, .09, 3), -e / 2, e / 2, 'kalay', .06, .06, M=tasi(s * (L / 2 - e / 2), 0, H / 2) @ EKS_X)
    return y


def sigorta_2410(yazi=''):
    """Littelfuse 451 sinifi: 6,1 x 2,69 x 2,69 mm seramik kare govde, uclari kare kapak."""
    y = Y()
    L, W = 6.1, 2.69
    y.kutu((0, 0, W / 2), (L - .3, W - .16, W - .16), 'seramik_beyaz', .08)
    for s in (-1, 1):
        y.prizma(dort(W, W, .28, 4), 0, 1.5, 'kalay', .08, .16, M=tasi(s * (L / 2 - 1.5), 0, W / 2) @ (EKS_X if s > 0 else dondur(180) @ EKS_X))
    if yazi:
        y.yazi(yazi, .8, 'baski_siyah', tasi(0, 0, W - .08), en=2.5)
    return y


def ptc(yazi=''):
    L, W, H, e = CHIP['1812']
    y = Y()
    y.kutu((0, 0, .5), (L, W, .8), 'ptc_yesil', .04)
    for s in (-1, 1):
        y.kutu((s * (L / 2 - .25), 0, .5), (.52, W + .01, .9), 'kalay', .05)
    if yazi:
        y.yazi(yazi, .8, 'baski_beyaz', tasi(0, 0, .9), en=2.8, z=.006)
    return y


def sma(kod, yazi=''):
    """DO-214: J bacakli diyot. katot bandi -x ucunda (KiCad ped 1 = K)."""
    L, W, H, sp, bw = {'SMA': (4.3, 2.6, 2.2, 5.0, 1.45), 'SMB': (4.45, 3.6, 2.3, 5.4, 2.0), 'SMC': (6.9, 5.9, 2.4, 7.95, 3.0)}[kod]
    y = Y()
    zm = H * .5
    y.prizma(iceri(dort(L, W, .12, 2), 0), zm, H, 'epoksi', 0, .06, konik=.13)
    y.prizma(dort(L, W, .12, 2), .12, zm, 'epoksi', .14, 0)
    y.prizma(dort(.55, W - .5, .04), H, H + .006, 'baski_gri', M=tasi(-L / 2 + .75, 0, 0))
    for s in (-1, 1):
        p = serit([(L / 2 - .1, zm), (sp / 2 - .02, zm), (sp / 2 - .02, .1), (L / 2 - .9, .1)], .2, .18)
        y.prizma(yuvar(p, .02), -bw / 2, bw / 2, 'kalay', .03, .03, M=(dondur(180) if s < 0 else Matrix.Identity(4)) @ YANK)
    if yazi:
        y.yazi(yazi, W * .26, 'lazer', tasi(.35, 0, H), en=L - 1.9)
    return y


def sod323(yazi=''):
    y = Y()
    y.prizma(dort(1.7, 1.25, .06, 2), .06, .5, 'epoksi', .05, 0)
    y.prizma(dort(1.7, 1.25, .06, 2), .5, .95, 'epoksi', 0, .04, konik=.06)
    y.prizma(dort(.28, 1.05, .02), .95, .956, 'baski_gri', M=tasi(-.5, 0, 0))
    for s in (-1, 1):
        p = serit([(.8, .5), (1.0, .5), (1.08, .07), (1.32, .07)], .11, .1)
        y.prizma(yuvar(p, .01), -.16, .16, 'kalay', .01, .01, M=(dondur(180) if s < 0 else Matrix.Identity(4)) @ YANK)
    if yazi:
        y.yazi(yazi, .5, 'lazer', tasi(.15, 0, .95), en=.9)
    return y


# ---------------------------------------------------------------- marti kanadi bacakli kiliflar
MARTI = {  # govde x, govde y, yukseklik, uctan uca, adim, bacak eni, pim sayisi, tek yan pimleri (y sirasi) ; bacaklar +-x'te
    'SOT-23': (1.3, 2.9, 1.0, 2.4, .95, .42, 3), 'SOT-23-5': (1.6, 2.9, 1.1, 2.8, .95, .40, 5), 'SOT-23-6': (1.6, 2.9, 1.1, 2.8, .95, .40, 6), 'SOT-23-8': (1.6, 2.9, 1.0, 2.8, .65, .30, 8), 'TSOT-23-8': (1.6, 2.9, .85, 2.8, .65, .30, 8),
    'SC-70-5': (1.25, 2.0, .95, 2.1, .65, .22, 5), 'SC70-6': (1.25, 2.0, .95, 2.1, .65, .22, 6), 'VSSOP-8': (3.0, 3.0, .95, 4.9, .65, .30, 8), 'VSSOP-10': (3.0, 3.0, .95, 4.9, .5, .22, 10),
    'TSSOP-16': (4.4, 5.0, 1.0, 6.4, .65, .24, 16), 'TSSOP-14': (4.4, 5.0, 1.0, 6.4, .65, .24, 14), 'SOIC-8': (3.9, 4.9, 1.6, 6.0, 1.27, .41, 8), 'SSOP-8': (2.8, 2.95, 1.1, 4.0, .65, .24, 8), 'SOP-4': (4.4, 4.3, 2.0, 6.8, 2.54, .4, 4)}


def pim_y(kod):
    """[(yan, y)] pim 1'den baslayarak (sol ust, asagi; sonra sag alt, yukari)."""
    n, a = MARTI[kod][6], MARTI[kod][4]
    if n == 3:
        return [(-1, .95), (-1, -.95), (1, 0)]
    if n == 5:
        return [(-1, a), (-1, 0), (-1, -a), (1, -a), (1, a)]
    m = n // 2
    s = [a * ((m - 1) / 2 - i) for i in range(m)]
    return [(-1, v) for v in s] + [(1, v) for v in s[::-1]]


def marti(kod, satir=(), don_yazi=0):
    bx, by, H, sp, ad, bw, n = MARTI[kod]
    y = Y()
    zm, t = H * .52, min(.15, H * .15)
    y.prizma(dort(bx, by, .06, 2), H * .1, zm, 'epoksi', H * .06, 0, M=None)
    y.prizma(dort(bx, by, .06, 2), zm, H, 'epoksi', 0, .04, konik=H * .07)
    ust = H
    if n > 3 and kod not in ('SOT-23-5', 'SC70-6', 'SC-70-5', 'SOT-23-6'):                      # 1. pim cukuru
        r = min(bx, by) * .075
        y.don([(r, 0), (r * .75, -.004), (0, -.006)][::-1], 'epoksi_cukur', 16, M=tasi(-bx / 2 + H * .07 + r * 2.1, by / 2 - H * .07 - r * 2.1, ust + .008))
    uz = max(.28, (sp - bx) / 2 * .5)
    for yan, yy in pim_y(kod):
        p = serit([(bx / 2 - .15, zm), (bx / 2 + (sp - bx) * .16, zm), (sp / 2 - uz, t / 2 + .015), (sp / 2, t / 2 + .015)], t, t * 1.5)
        y.prizma(yuvar(p, .012), yy - bw / 2, yy + bw / 2, 'kalay', .015, .015, M=(dondur(180) if yan < 0 else Matrix.Identity(4)) @ YANK @ tasi(0, 0, -2 * yy if yan > 0 else 0))
    if satir:
        dar = kod in ('SOT-23', 'SOT-23-5', 'SOT-23-6', 'SOT-23-8', 'TSOT-23-8', 'SC70-6', 'SC-70-5')
        M0 = dondur(90 if dar else don_yazi)
        en = (by if dar else bx) * .74
        hh = min((bx if dar else by) * (.36 if len(satir) == 1 else .24), en * .36)
        for i, s in enumerate(satir):
            y.yazi(s, hh, 'lazer', tasi(0, 0, ust) @ M0 @ tasi(0, ((len(satir) - 1) / 2 - i) * hh * 1.45, 0), en=en)
    return y


def qfn(w, h, H, satir=(), yaz_h=None, pedler=(), aci=0, metal='kalay'):
    """Kenar pedli yassi kilif (SON / QFN). pedler: govde altindan kenara cikan uclar [(x, y, w, h)] yerel."""
    y = Y()
    y.prizma(dort(w, h, .05, 1), .02, H, 'epoksi', .0, .025)
    for x, yy, pw, ph in pedler:
        y.kutu((x, yy, .1), (pw, ph, .2), metal, .02)
    r = min(w, h) * .055
    y.don([(0, 0), (r, .003)], 'epoksi_cukur', 16, M=tasi(-w / 2 + r * 2.6, h / 2 - r * 2.6, H + .003))
    if satir:
        hh = yaz_h or min(h * .17, .8)
        for i, s in enumerate(satir):
            y.yazi(s, hh, 'lazer', tasi(0, 0, H) @ dondur(aci) @ tasi(0, ((len(satir) - 1) / 2 - i) * hh * 1.5, 0), en=(w if aci % 180 == 0 else h) * .8)
    return y


def son5x6(satir=()):
    """SON 5x6 guc MOSFET'i (TI Q5B / PowerDI5060): 1-4 sol, akitici sag; bacaklar -+x."""
    y = Y()
    H = 1.0
    y.prizma(dort(5.75, 4.9, .08, 1), .02, H, 'epoksi', 0, .06, konik=.05)
    for i in range(4):
        yy = 1.905 - 1.27 * i
        y.kutu((-2.86, yy, .13), (.42, .42, .25), 'kalay', .03)
        y.kutu((2.86, yy, .13), (.42, .46, .25), 'kalay', .03)
    y.don([(0, 0), (.24, .004)], 'epoksi_cukur', 20, M=tasi(-2.25, 1.8, H + .003))
    for i, s in enumerate(satir):
        y.yazi(s, .72, 'lazer', tasi(.05, .25 - i * 1.1, H), en=4.4)
    return y


def xal(yazi=''):
    """Coilcraft XAL7070: preslenmis demir tozu govde, iki alt ped; 7,5 x 7,2 x 7,0 mm."""
    y = Y()
    y.prizma(dort(7.5, 7.2, .35, 3), .12, 7.0, 'demir_tozu', .12, .22)
    for s in (-1, 1):
        y.kutu((s * 2.41, 0, .1), (1.75, 6.2, .2), 'kalay', .03)
        y.kutu((s * 3.74, 0, .8), (.12, 3.2, 1.4), 'kalay', .03)
    if yazi:
        y.yazi(yazi, 1.6, 'baski_beyaz', tasi(0, 0, 7.0), en=5.5)
    return y


def polimer(d=8.0, H=11.5, satir=()):
    """Dik polimer aluminyum kondansator: kilifsiz kutu, kaucuk tapa, bukulu bogaz. Eksi yan +y'de boya dilimi yok: kutuya basili."""
    y = Y()
    R = d / 2
    y.don([(0, .05), (R * .92, .05), (R * .92, .5)], 'kauçuk', 40)
    y.don([(R * .86, .35), (R - .12, .4), (R, .62), (R, 1.15), (R - .22, 1.55), (R - .30, 1.8), (R - .22, 2.05), (R, 2.45), (R, H - .55), (R - .06, H - .25), (R - .28, H - .05), (R - .55, H)] + [(R - .75, H - .12), (0, H - .12)],
          'al', 48, keskin=60)
    for i, s in enumerate(satir):
        y.yazi(s, 1.35, 'baski_siyah', tasi(0, 1.4 - i * 2.2, H - .12), en=d * .62)
    p = [(R * .93 * math.cos(a), R * .93 * math.sin(a)) for a in [math.radians(200 + 140 * i / 14) for i in range(15)]]
    q = [(a * .74, b * .74 - .0) for a, b in p][::-1]
    y.prizma(yuvar([(a * .85, b * .85) for a, b in p] + [(a * .85, b * .85) for a, b in q], .02), H - .118, H - .112, 'baski_siyah')
    return y


def elko_smd(d=8.0, H=10.2, satir=('220', '16V')):
    """V-chip aluminyum elektrolitik: siyah kare taban (iki kosesi kesik), kutu, eksi yarim ay."""
    y = Y()
    a = d + .3
    y.prizma(yuvar([(-a / 2, -a / 2 + 1.4), (-a / 2 + 1.4, -a / 2), (a / 2, -a / 2), (a / 2, a / 2), (-a / 2 + 1.4, a / 2), (-a / 2, a / 2 - 1.4)], .2, 2), .05, .75, 'pbt_siyah', .05, .1)
    R = d / 2
    y.don([(R * .8, .7), (R - .1, .8), (R, 1.0), (R, 1.5), (R - .2, 1.85), (R - .2, 2.05), (R, 2.4), (R, H - .5), (R - .06, H - .2), (R - .3, H - .02), (R - .5, H), (0, H)], 'al', 48, keskin=60)
    n = 22
    p = [(R * .9 * math.cos(t), R * .9 * math.sin(t)) for t in [math.radians(118 + 124 * i / n) for i in range(n + 1)]]
    y.prizma(yuvar(p, .02), H, H + .008, 'baski_siyah')
    for i, s in enumerate(satir):
        y.yazi(s, d * .16, 'baski_siyah', tasi(d * .12, d * .12 - i * d * .24, H), en=d * .5)
    for s in (-1, 1):
        y.kutu((s * (a / 2 + .1), 0, .12), (1.6, .9, .2), 'kalay', .03)
    return y


def sont(satir=()):
    """Bourns CSS4J-4026: 10,06 x 6,60 x 3,04 mm; bakir uclar 0,43 mm ayaga ezilmis, ortasi yukselen Cu-Mn kopru. Akim yonu x; her ucta genis ped + ince olcme dili."""
    y = Y()
    zt = 3.04
    for s in (-1, 1):
        p = serit([(5.03, .23), (3.75, .23), (3.25, 2.0), (1.6, 2.0)], .43, .5, 5)
        M = Matrix.Identity(4) if s > 0 else cer((0, 0, 0), (-1, 0, 0), (0, 1, 0)) @ Matrix.Identity(4)
        for a, b in ((-3.3, 1.4), (2.6, 3.3)):                                    # 4,70 ve 0,70 mm genis ayaklar, arada yarik
            q = [(s * u, v) for u, v in p]
            y.prizma(yuvar(q, .03), -b, -a, 'bakir_kalay', .04, .04, M=YANK)
        y.prizma(dort(2.3, 6.6, .1, 2, (s * 2.35, 0)), 1.5, zt, 'bakir', .08, .12)
        assert M
    n = 10
    kenar = [(-1.2 + 2.4 * i / n, -3.3 + .55 * math.sin(PI * i / n)) for i in range(n + 1)]     # uzun kenarlarda ayar oyugu
    y.prizma(yuvar(kenar + [(-a, -b) for a, b in kenar], .02), 1.5, zt - .01, 'manganin', .05, .10)
    for i, t in enumerate(satir):
        y.yazi(t, .78, 'renk:.03,.025,.02,.7', tasi(0, .75 - i * 1.4, zt), en=6.2, z=.006)
    return y


# ---------------------------------------------------------------- vida, baslik, fis
def vida(d=3.0, bas=5.5, h=3.0, m='celik', L=0):
    """Silindir basli alti kose vida (ISO 4762); bas alti z = 0."""
    y = Y()
    s = d * .83
    R = bas / 2
    y.don([(R - .08, 0), (R, .1), (R, h - .3), (R - .06, h - .1), (R - .3, h)], m, 32, keskin=50)
    alt = [(s / math.sqrt(3) * math.cos(i * PI / 3), s / math.sqrt(3) * math.sin(i * PI / 3)) for i in range(6)]
    ic = yuvar(alt, .03)
    n = len(ic)
    dis = [(( R - .3) * math.cos(math.atan2(p[1], p[0])), (R - .3) * math.sin(math.atan2(p[1], p[0]))) for p in ic]
    a = [y.nokta((q[0], q[1], h), (0, 0, 1)) for q in dis]
    b = [y.nokta((p[0], p[1], h - .12), (0, 0, 1)) for p in ic]
    c = [y.nokta((p[0], p[1], h - .12), (-p[2], -p[3], 0)) for p in ic]
    e = [y.nokta((p[0], p[1], h * .4), (-p[2], -p[3], 0)) for p in ic]
    f = [y.nokta((p[0], p[1], h * .4), (0, 0, 1)) for p in ic]
    y.bag(a, b, m)
    y.bag(c, e, m)
    y.yuz(f, m)
    assert n
    if L:
        y.don([(d / 2 - .25, -L), (d / 2, -L + .25), (d / 2, 0)], m, 20)
    return y


def baslik(n, sira=1, adim=2.54, ust=6.0, yatik=False, m='pbt_siyah'):
    """Erkek igne basligi. yatik: igneler -y yonune bakar (servo basligi)."""
    y = Y()
    for i in range(n):
        x = (i - (n - 1) / 2) * adim
        for j in range(sira):
            yy = (j - (sira - 1) / 2) * adim
            if not yatik:
                a = adim / 2 - .02
                q = yuvar([(x - a, yy - a + .5), (x - a + .5, yy - a), (x + a - .5, yy - a), (x + a, yy - a + .5), (x + a, yy + a - .5), (x + a - .5, yy + a), (x - a + .5, yy + a), (x - a, yy + a - .5)], .03)
                y.prizma(q, 0, 2.5, m, .05, .08)
                y.prizma(dort(.64, .64, .05, 1, (x, yy)), 2.5, 2.5 + ust, 'altin', 0, .22)
            else:
                y.kutu((x, -2.75, 1.27), (adim - .04, 2.5, 2.5), m, .12)
                y.prizma(dort(.64, .64, .05, 1, (x, 1.27)), 4.0, 4.0 + ust, 'altin', 0, .22, M=EKS_EY)
                y.prizma(yuvar(serit([(0, -2.6), (0, 1.27), (1.8, 1.27)], .64, .4), .05), x - .32, x + .32, 'altin', .05, .05,
                         M=cer((0, 0, 0), (0, -1, 0), (0, 0, 1)) @ tasi(0, 0, -2 * x if x else 0))
    return y


def jst(n, tip='PH', bacak=3.4):
    """JST yatik baslik S_B-PH-K / S_B-XH-A: agiz -y'ye bakar; pim 1 x = 0'da, pimler +x'e (KiCad ayak izi). Kutu, ust/yan pencere, kalayli igne."""
    y = Y()
    if tip == 'PH':
        a, yan, H, y0, y1, pz, pw, t = 2.0, 1.95, 4.8, -6.25, 1.35, 2.6, .5, .55
    else:
        a, yan, H, y0, y1, pz, pw, t = 2.5, 2.45, 6.1, -9.2, 2.3, 3.4, .64, .75
    L = a * (n - 1)
    x0, x1 = -yan, L + yan
    m = 'pbt_fildisi'
    arka = -1.0 if tip == 'PH' else -2.6                 # arka duvar (ignelerin gectigi perde)
    y.kutu(((x0 + x1) / 2, (y0 + arka) / 2, t / 2 + .05), (x1 - x0, arka - y0, t), m, .1)                         # taban
    for s, x in ((-1, x0 + t / 2), (1, x1 - t / 2)):
        y.kutu((x, (y0 + y1) / 2, H / 2 + .05), (t, y1 - y0, H), m, .1)
    y.kutu(((x0 + x1) / 2, arka - .6, H / 2 + .05), (x1 - x0 - .1, 1.2, H), m, .1)
    kul = (x1 - x0) * (.27 if n > 2 else .24)                # ustte iki kisa tavan: ortasi pencere (fisin sirti gorunur)
    for s in (-1, 1):
        xm = (x0 + kul / 2) if s < 0 else (x1 - kul / 2)
        y.kutu((xm, (y0 + arka) / 2, H - t / 2 + .05), (kul, arka - y0, t), m, .1)
    for i in range(n):
        x = i * a
        y.prizma(dort(pw, pw, .06, 1, (x, pz)), -arka, -y0 - 1.4, 'kalay', 0, .15, M=EKS_EY)
        y.prizma(yuvar(serit([(arka, pz), (0, pz), (0, -bacak)], pw, .5), .05), -pw / 2, pw / 2, 'kalay', .05, .05,
                 M=tasi(x, 0, 0) @ cer((0, 0, 0), (0, 1, 0), (0, 0, 1)))
    return y


def xt60pw(disi=False, yazi=True):
    """AMASS XT60PW: yatik; agiz +y'ye bakar (KiCad ayak izi), + (ped 2) x = 7,2; pahli kose eksi yanda. Erkek: kutu govde icinde iki pim; disi: iki silindirli dil."""
    y = Y()
    m = 'naylon_sari'
    if disi:                                                 # disi ayak izi: arti ped x = -7,2'de
        z = Y()
        _xt60(z, True, yazi)
        y.kat(z, tasi(-7.2, 0, 0))
        return y
    _xt60(y, False, yazi)
    return y


def _xt60(y, disi, yazi):
    m = 'naylon_sari'
    cx, H, zc = 3.6, 8.1, 4.2
    W = 15.9
    kes = yuvar([(-W / 2, -H / 2), (W / 2 - 2.4, -H / 2), (W / 2, -H / 2 + 2.4), (W / 2, H / 2 - 2.4), (W / 2 - 2.4, H / 2), (-W / 2, H / 2)], .5, 3)
    with y.it(tasi(cx, 0, zc) @ EKS_Y):
        g0, g1 = (.4, 9.4)
        y.prizma(kes, -2.0, g0 + 1.5, m, .2, .1)
        if not disi:
            y.canak(kes, g0 + 1.5, g1, 1.0, g0 + 2.2, m, b=.15)
            for x in (-3.6, 3.6):
                y.don([(0, 0), (1.75, 0), (1.75, 5.9), (1.45, 6.4), (0, 6.4)][1:], 'altin', 24, M=tasi(x, 0, g0 + 2.2))
        else:
            y.prizma(iceri(kes, 1.05), g0 + 1.5, g1, m, .1, .15)
            for x in (-3.6, 3.6):
                y.don([(2.35, 0), (2.2, .02), (1.8, .02), (1.8, -5)][::-1], 'altin', 24, M=tasi(x, 0, g1))
                y.don([(0, 0), (1.8, 0)], 'delik', 24, M=tasi(x, 0, g1 - 4.5))
    for x in (0, 7.2):                                       # karta inen pim + govde ayaklari
        y.don([(1.0, -3.0), (1.3, -2.7), (1.3, 1.6)], 'altin', 24, M=tasi(x, 0, 0))
    for x in (-3.15, 10.35):
        y.prizma(dort(.5, 1.5, .05, 1, (x, 6.0)), -2.4, .5, 'kalay', .1, 0)
    if yazi:
        y.yazi('XT60', 1.7, 'renk:.62,.36,.008,.42', tasi(cx, 5.6 if disi else 3.6, zc + H / 2 - (1.05 if disi else 0)) @ dondur(180), z=.03)
        for x, s in ((7.2, '-'), (0, '+')) if disi else ((0, '-'), (7.2, '+')):
            y.yazi(s, 1.8, 'renk:.62,.36,.008,.42', tasi(x, .2, zc + H / 2) @ dondur(180), z=.03)


def bmi_disi(n=12, ayak=()):
    """Molex Mini-Fit BMI 42385, dik disi baslik: 57,6 x 9,6 flans, iki sira 5,6'lik hazne; pim 1 (0,0), sira +x'te 4,2 adim, ikinci sira y = +5,5."""
    y = Y()
    a, H, m = 4.2, 11.3, 'pbt_dogal'
    cx, cy = a * (n - 1) / 2, 2.75
    y.prizma(dort(57.6, 9.6, .5, 3, (cx, cy)), .4, 2.44, m, .1, .12)
    for px, py in ayak:                                      # kart kilitleyen plastik ayaklar (kaplamasiz delikler)
        y.don([(0, -2.6), (1.1, -2.6), (1.42, -2.2), (1.42, .5)], m, 20, M=tasi(px, py, 0))
    for j in range(2):
        for i in range(n):
            x, yy = i * a, j * 5.5
            with y.it(tasi(x, yy, 0)):
                kes = dort(3.94, 4.4, .9 if (i + j) % 2 else .64, 1)      # Mini-Fit kutuplama: kare ve pahli hazneler sirayla
                y.canak(kes, 2.4, H, .62, 4.4, m, 'pbt_dogal', b=.08)
                y.prizma(dort(1.6, 1.6, .1, 1), 4.4, H - 2.2, 'kalay', 0, .15)                             # disi kontak kutusu
                y.prizma(dort(1.1, 1.1, .05, 1), H - 2.2, H - 2.19, 'delik')
                y.prizma(dort(1.07, 1.07, .1, 1), -3.3, .5, 'kalay', .25, 0)
        y.kutu((cx, j * 5.5, 4.0), (a * (n - 1), 1.0, 3.2), m, .1)
    return y


def midi(yazi='60'):
    """Littelfuse MIDI 498 sinifi civatali sigorta + iki pres gecme M5 saplama (Wurth 7461383): delikler arasi 30 mm, ust saplamada."""
    y = Y()
    for s in (-1, 1):
        x = s * 15.0
        with y.it(tasi(x, 0, 0)):                             # saplama govdesi: 4x4 pim, kare taban
            y.prizma(dort(9.6, 9.6, .4, 2), .05, 2.4, 'kalay', .1, .2)
            z = 2.4
            y.prizma(yuvar([(-5.5 if s < 0 else -7.5, -5), (7.5 if s < 0 else 5.5, -5), (7.5 if s < 0 else 5.5, 5), (-5.5 if s < 0 else -7.5, 5)], 1.2, 4), z, z + .8, 'kalay', .05, .05)
            y.don([(5.0, z + .8), (5.0, z + 1.7), (4.8, z + 1.8), (2.6, z + 1.8)], 'nikel', 32)      # pul
            alt = [(4.62 * math.cos(i * PI / 3 + .2), 4.62 * math.sin(i * PI / 3 + .2)) for i in range(6)]
            y.prizma(yuvar(alt, .15), z + 1.8, z + 5.6, 'nikel', .25, .4)
            v = []
            for i in range(9):                                  # M5 dis
                zz = z + 5.4 + i * .4
                v += [(2.25, zz), (2.48, zz + .2)]
            y.don(v + [(2.1, z + 9.2), (0, z + 9.2)], 'nikel', 24, keskin=20)
    y.prizma(dort(16.0, 12.0, .9, 4), 1.2, 8.6, 'pc_siyah', .3, .45)            # PA66-GF25 govde 16 x 12; saplama tabani 2,4 mm yukseltir
    for a in (-1, 1):
        for b in (-1, 1):
            y.don([(1.15, 0), (1.15, .35), (.9, .55), (0, .6)], 'pc_siyah', 20, M=tasi(a * 5.9, b * 4.0, 8.6))
    if yazi:
        y.yazi(yazi, 3.6, 'renk:.75,.52,.03,.5', tasi(0, .8, 8.6), en=9)
        y.yazi('Littelfuse', 1.1, 'pc_siyah', tasi(0, -2.6, 8.6), en=8, z=.05)
    return y


def bicak(tip='ATO', yazi='20'):
    """Yatik bicak sigorta + iki klips (Keystone 3550 / 3549 sinifi). Bicaklar +-y'de, saplama yonu +x (klips karta ped sirasinda), govde -x'te."""
    y = Y()
    if tip == 'ATO':
        W, Lg, K, aci, bw, bt, m = 19.1, 11.8, 5.1, 9.2 / 2 + 2.6, 5.2, .65, 'pc_sari'
    else:
        W, Lg, K, aci, bw, bt, m = 10.9, 9.8, 3.8, 7.5 / 2, 2.8, .8, 'pc_bej'
    zc = 3.1
    with y.it(tasi(0, 0, zc)):
        y.prizma(dort(Lg - 2.2, W * .86, .5, 3, (-Lg / 2 - 1.2, 0)), -K * .36, K * .36, m, .3, .3)
        y.prizma(dort(2.4, W, .5, 3, (-Lg - .1 + 1.2, 0)), -K / 2, K / 2, m, .4, .4)                 # tutma basi
        y.prizma(dort(2.0, W, .4, 3, (-1.0, 0)), -K / 2, K / 2, m, .3, .3)
        for s in (-1, 1):
            y.prizma(yuvar([(-Lg * .72, s * aci - bw / 2), (6.6, s * aci - bw / 2), (7.4, s * aci - bw / 2 + .8), (7.4, s * aci + bw / 2 - .8), (6.6, s * aci + bw / 2), (-Lg * .72, s * aci + bw / 2)], .1), -bt / 2, bt / 2, 'kalay', .05, .05)
        y.prizma(yuvar(serit([(-Lg * .62, -aci), (-Lg * .62, -1.5), (-Lg * .45, 0), (-Lg * .62, 1.5), (-Lg * .62, aci)], .9, .8), .05), -.18, .18, 'kalay', .03, .03)
        if yazi:
            y.yazi(yazi, W * .2, 'baski_beyaz', tasi(-Lg - .1, 0, 0) @ cer((0, 0, 0), (0, -1, 0), (0, 0, 1)), z=.02)
            y.yazi(yazi, 2.6 if tip == 'ATO' else 2.0, 'baski_beyaz', tasi(-Lg + 3.2, 0, K * .36) @ dondur(-90), z=.02)
    return y


def klips(px, t=.8, en=6.4, m='kalay', H=6.0):
    """Tek klips: iki yanagi bicagi ust/alttan sikan bukulmus sac + iki ayak; px: ayaklarin x'i."""
    y = Y()
    zc = 3.1
    x0, x1 = min(px), max(px)
    p = [(x0 + 1.6, zc + 1.6), (x0 + 2.6, zc + .72), (x1 - .8, zc + .72), (x1 + .7, zc + 1.2), (x1 + .7, zc - 1.2), (x1 - .8, zc - .72), (x0 + 2.6, zc - .72), (x0 + 1.6, zc - 1.6)]
    y.prizma(yuvar(serit(p, t * .7, .5), .05), -en / 2, en / 2, m, .08, .08, M=YANK)
    for x in px:
        y.prizma(dort(.7, 1.6, .1, 1, (x, 0)), -3.2, zc - .9, m, .3, .0)
        y.kutu((x, 0, .35), (1.2, 3.2, .7), m, .1)
    return y
