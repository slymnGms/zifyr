"""Atolye takimi: cevirmeli tamir sehpasi, vida tepsisi, kit paneli askisi. Olcu ve islem dili: aksesuar_ortak.py"""
import math

from aksesuar_ortak import B, C, F, K, OLCU, P, pahli, vurgu, yazi

# ---------------- tamir sehpasi ----------------
# Yuk yolu: sasi plakasi -> 6 x M3 (alt kizagin 4, ceki yuvasinin 2 deligi) -> iki eyer -> 20 x 20 x 2 aluminyum kutu profil -> iki uc kol -> iki ayak.
# Kolun ucundaki kare gobek agirlik merkezi hizasindadir; ayagin ustu acik yuvasina 0 / 90 / 180 / 270 derecede oturur. Kaldir, cevir, birak.
ZC = OLCU['kutle']['z']                                   # agirlik merkezi yuksekligi
Z0 = OLCU['sasi'][0][2]                                   # sasi alt yuzu
PR = 2.0                                                  # profil
SE = dict(plaka=.52, ust=Z0 - .02, pay=.02, duvar=.40, alt=.40, gobek=1.8, yaka=2.45, kol_y=(29.65, 32.65), cep=2.2, h=20.0, ayak_y=(32.95, 34.55), en=10.0)
PZ1 = SE['ust'] - SE['plaka']                             # profilin ust yuzu
PZ = PZ1 - PR / 2 - SE['pay']
PROFIL_BOY = 2 * (SE['kol_y'][0] + SE['cep']) - .1
VIDA = OLCU['vida']


def _eyer(y0, y1, yari, vidalar):
    k = SE
    ic, dis = PR / 2 + k['pay'], PR / 2 + k['pay'] + k['duvar']
    p = [B('+', -yari, yari, y0, y1, k['ust'] - k['plaka'], k['ust']), B('+', -dis, dis, y0, y1, PZ - ic - k['alt'], k['ust'] - .1),
         B('-', -ic, ic, y0 - 1, y1 + 1, PZ - ic, PZ + ic)]
    for x, y in vidalar:                                                                      # havsa basli M3, basi profilin ustunde kalir
        p += [C('-', (x, y, 0), .17, 4), C('-', (x, y, PZ1 + .16), .33, .36, r1=.15), C('-', (x, y, PZ1 - 2.09), .34, 4.2)]
    return p


def eyer_on():
    v = [q for a, q in VIDA.items() if a.startswith('vida_kizak')]
    y0, y1 = min(q[1] for q in v), max(q[1] for q in v)
    p = _eyer(y0 - .9, y1 + .9, 2.75, v)
    return p + [C('-', (0, (y0 + y1) / 2, PZ), .21, 9, 'x')]                                   # M4: aracin profil boyunca kaymasini keser


def eyer_arka():
    v = [q for a, q in VIDA.items() if a.startswith('vida_ceki')]
    return _eyer(v[0][1] - 4.2, v[0][1] + .72, 2.4, v)


def sehpa_kol(vur=False):
    """On uc (y < 0) koordinatinda; arkada ayni parca 180 derece doner. Ic yuzu tablada, gobek yukari basilir."""
    k = SE
    a, b = k['kol_y']
    n = lambda y0, y1, p0, p1=None: F('+', (0, 0, ZC), (1, 0, 0), (0, 0, 1), (0, -1, 0), p0, y0, y1, p1)       # noqa: E731
    y, g = vurgu((0, -b, 1.6), (-1, 0, 0), (0, 0, 1), (0, -1, 0), 2.2, w=.3, ara=.34)
    if vur:
        return g
    ic = PR / 2 + k['pay']
    ga, ya = k['gobek'], k['yaka']
    p = [P('+', [(-1.7, PZ - 1.6), (1.7, PZ - 1.6), (2.1, PZ - 1.2), (2.1, .6), (ya, 2.2), (ya, ZC + ya - .5), (ya - .5, ZC + ya), (-ya + .5, ZC + ya), (-ya, ZC + ya - .5), (-ya, 2.2), (-2.1, .6), (-2.1, PZ - 1.2)], -b, -a, 'y')]
    kare = lambda q: [(-q, -q), (q, -q), (q, q), (-q, q)]                                        # noqa: E731
    p += [n(b - .1, b + 2.2, kare(ga)), n(b + 2.0, b + 2.55, kare(ga), kare(ya)), n(b + 2.55, b + 2.85, kare(ya))]                      # gobek ve 45 derece acilan dis yaka
    p += [B('-', -ic, ic, -a - k['cep'], -a + 1, PZ - ic, PZ + ic), C('-', (0, -a - 1.1, PZ), .21, 9, 'x')]
    return p + y


def sehpa_ayak(vur=False):
    """A bicimli dik levha, yatik basilir. Yuva ustten acik; iki bacak dibinde taban citasina gecer."""
    k = SE
    z0 = ZC - k['h']
    g_, e = k['gobek'] + .02, k['en']
    y, g = vurgu((0, -k['ayak_y'][1], ZC - 3.7), (-1, 0, 0), (0, 0, 1), (0, -1, 0), 1.7, w=.3, ara=.34)
    if vur:
        return g
    u = ZC + 1.0
    p = [P('+', [(-e, z0), (-e + 3.4, z0), (-e + 4.4, z0 + 3.2), (e - 4.4, z0 + 3.2), (e - 3.4, z0), (e, z0), (e, z0 + 1.6), (4.6, ZC - 3.2), (4.6, u - .5), (4.1, u), (-4.1, u), (-4.6, u - .5), (-4.6, ZC - 3.2), (-e, z0 + 1.6)],
            -k['ayak_y'][1], -k['ayak_y'][0], 'y')]
    p += [P('-', [(-g_, ZC - g_), (g_, ZC - g_), (g_, u - .6), (g_ + .6, u + .1), (-g_ - .6, u + .1), (-g_, u - .6)], -40, 0, 'y')]           # agzi pahli yuva: gobek kendi yolunu bulur
    p += [P('-', [(-4.3, z0 + 5.0), (4.3, z0 + 5.0), (1.9, ZC - 5.4), (-1.9, ZC - 5.4)], -40, 0, 'y')]                                      # hafifletme
    for s in (1, -1):                                                                        # yarim gecme: citanin yarigiyla kenetlenir
        p.append(B('-', *sorted((s * (e - 2.6), s * (e - .96))), -40, 0, z0 - .1, z0 + 1.2))
    return p + y


def sehpa_cita():
    """Taban citasi: levhayi one arkaya devrilmekten tutar. Bir ayakta iki tane."""
    k = SE
    z0, yc = ZC - k['h'], -sum(k['ayak_y']) / 2
    x0, x1 = k['en'] - 2.58, k['en'] - .98
    p = [P('+', [(yc - 8.5, z0), (yc + 8.5, z0), (yc + 8.5, z0 + .8), (yc + 2.2, z0 + 2.4), (yc - 2.2, z0 + 2.4), (yc - 8.5, z0 + .8)], x0, x1)]
    e = (k['ayak_y'][1] - k['ayak_y'][0]) / 2 + .015
    return p + [B('-', 0, 20, yc - e, yc + e, z0 + 1.18, z0 + 3)]


# ---------------- vida ve parca tepsisi ----------------
TE = dict(en=21.0, boy=16.4, h=2.9, dis=.16, ara=.12, d=.14, dudak=.35, pay=.03, pah=.12, sut=4, sat=3)


def _goz(i):
    k = TE
    w = (k['en'] - 2 * k['dis'] - (k['sut'] - 1) * k['ara']) / k['sut']
    b = (k['boy'] - 2 * k['dis'] - (k['sat'] - 1) * k['ara']) / k['sat']
    c, r = i % k['sut'], i // k['sut']
    x0, y1 = -k['en'] / 2 + k['dis'] + c * (w + k['ara']), k['boy'] / 2 - k['dis'] - r * (b + k['ara'])
    return x0, x0 + w, y1 - b, y1


def tepsi(ilk=1):
    """12 goz; numara montaj adimidir (ilk = 1 ya da 13). Arka egim hem numarayi tasir hem vidayi parmaga getirir."""
    k = TE
    en, by, h, s = k['en'] / 2, k['boy'] / 2, k['h'], k['dis'] + k['pay']
    r = lambda q: pahli(en - q, k['pah'], by - q)                                                 # noqa: E731
    p = [K('+', r(s), 0, r(s), k['dudak'] + .05), K('+', r(s), k['dudak'] + .04, r(0), k['dudak'] + .24), K('+', r(0), k['dudak'] + .23, r(0), h)]
    p.append(K('-', r(k['dis']), h - k['dudak'] - .02, r(k['dis']), h + 1))                       # ustteki tepsinin ayagi buraya oturur
    d, eg, q = k['d'], 1.15, math.sqrt(.5)
    for i in range(12):
        x0, x1, y0, y1 = _goz(i)
        dik = lambda c: [(x0 + c, y0 + c), (x1 - c, y0 + c), (x1 - c, y1 - c), (x0 + c, y1 - c)]    # noqa: E731
        p += [K('-', dik(.25), d, dik(0), .62), K('-', dik(0), .61, dik(0), h)]                   # dip kenari egimli: vida kosede kalmaz
    for i in range(12):
        x0, x1, y0, y1 = _goz(i)
        zk, sinir = .53, lambda a, m: max(-m, min(m, a))                                       # ayak hizasinda egim dis duvardan tasmaz: alttaki tepsiye degerdi
        yk = y1 - eg + (zk - d + .01) * (eg + .05) / (eg + .01)
        yb = sinir(y1 + .05, by - s - .01)
        p.append(P('+', [(yb, d - .01), (y1 - eg, d - .01), (yk, zk), (yb, zk)], sinir(x0 - .05, en - s - .01), sinir(x1 + .05, en - s - .01)))
        p.append(P('+', [(y1 + .05, zk - .01), (yk - .01, zk - .01), (y1 + .05, d + eg)], x0 - .05, x1 + .05))
        p += yazi('+', str(ilk + i), ((x0 + x1) / 2, y1 - eg / 2 + .02, d + eg / 2 + .02), (1, 0, 0), (0, q, q), (0, -q, q), 1.0, -.03, .08, w=.19)
    return p


def tepsi_kapak(vur=False):
    k = TE
    en, by, s = k['en'] / 2, k['boy'] / 2, k['dis'] + k['pay']
    y, g = vurgu((7.6, 0, .22), (1, 0, 0), (0, 1, 0), (0, 0, 1), 2.6, w=.42, ara=.42)
    if vur:
        return g
    r = lambda q: pahli(en - q, k['pah'], by - q)                                                       # noqa: E731
    p = [K('+', r(0), 0, r(0), .22), K('+', r(s), -.30, r(s), .05), K('-', r(s + .16), -1, r(s + .16), 0)]
    return p + yazi('-', 'ZIFYR', (-.6, 0, .22), (1, 0, 0), (0, 1, 0), (0, 0, 1), 2.6, -.07, .2) + y


# ---------------- kit paneli askisi ----------------
# Tek kol iki vidayla duvara; paneller iki kolun TPU taragina dik dizilir. Kollarin arasi panele gore secilir, kol sayisi kite gore artar.
AS = dict(boy=20.0, kal=1.0, dis=2.0)


def aski_kol(vur=False):
    """Duvar y = 0, kol -y'ye uzanir; yan yatik basilir. Ust yuzunde dilsiz duz sirt: TPU tarak ustten oturur, ucta kalkik burun tutar."""
    k = AS
    e, L = k['kal'] / 2, k['boy']
    y, g = vurgu((e, -15.2, -.62), (0, 1, 0), (0, 0, 1), (1, 0, 0), .7, w=.2, ara=.24)
    if vur:
        return g
    p = [P('+', [(0, -4.9), (-.55, -4.9), (-.9, -3.9), (-L, -.8), (-L - .8, 1.3), (-L - .8, 2.2), (-L - .3, 2.2), (-L + .2, 0), (-.7, 0), (-.7, 3.2), (0, 3.2)], -e, e)]
    p.append(P('-', [(-1.7, -.9), (-1.7, -2.75), (-12.5, -.9)], -e - .1, e + .1))                    # hafifletme: kol kiris gibi calisir
    for z in (2.2, -3.3):                                                                     # duvar vidasi O4, basi one gomulu
        p += [C('-', (0, 0, z), .22, 4, 'y'), C('-', (0, -5.45, z), .40, 10, 'y')]
    return p + y


def aski_tarak():
    """TPU kilif: kolun ustune oturur, V dislerin dibi panelin kenarini tutar. Panel sert plastige hic degmez."""
    k = AS
    e, L = k['kal'] / 2, k['boy'] - .4
    p = [B('+', -e - .14, e + .14, -L, -.8, -.45, .8), B('-', -e - .005, e + .005, -L - 1, 0, -2, 0)]
    n = int((L - 1.2) / k['dis'])
    for i in range(n):
        c = -1.9 - i * k['dis']
        p.append(P('-', [(c - .78, .9), (c - .10, .2), (c + .10, .2), (c + .78, .9)], -2, 2))
    return p


def aski_levha(ad='GÜÇ', vur=False):
    """Kit adi: iki kolun arasina, duvara. Yazi oyuk; uc egik cizgi kirmizi."""
    y, g = vurgu((3.6, 0, .30), (1, 0, 0), (0, 1, 0), (0, 0, 1), 1.5, w=.26, ara=.3)
    if vur:
        return g
    h = min(1.5, 6.4 / (1.0 * len(ad)))
    p = [K('+', pahli(5.0, .5, 1.3), 0, pahli(5.0, .5, 1.3), .30)]
    return p + yazi('-', ad, (-1.0, -.05 if ad != 'HIZ' else 0, .30), (1, 0, 0), (0, 1, 0), (0, 0, 1), h, -.10, .2) + y


PARCALAR = {
    'sehpa_eyer_on': dict(f=eyer_on, taban='-z', adet=1), 'sehpa_eyer_arka': dict(f=eyer_arka, taban='-z', adet=1), 'sehpa_kol': dict(f=sehpa_kol, taban='-y', adet=2, vurgu=3),
    'sehpa_ayak': dict(f=sehpa_ayak, taban='y', adet=2, vurgu=3), 'sehpa_cita': dict(f=sehpa_cita, taban='z', adet=4),
    'tepsi_01_12': dict(f=tepsi, taban='z', adet=1), 'tepsi_13_24': dict(f=lambda: tepsi(13), taban='z', adet=1), 'tepsi_kapak': dict(f=tepsi_kapak, taban='-z', adet=1, vurgu=3),
    'aski_kol': dict(f=aski_kol, taban='-x', adet=20, vurgu=3), 'aski_tarak_TPU95A': dict(f=aski_tarak, taban='-z', adet=20, tpu=True),
    'aski_levha_guc': dict(f=lambda vur=False: aski_levha('GÜÇ', vur), taban='z', adet=1, vurgu=3), 'aski_levha_hiz': dict(f=lambda vur=False: aski_levha('HIZ', vur), taban='z', adet=1, vurgu=3),
    'aski_levha_gizlilik': dict(f=lambda vur=False: aski_levha('GİZLİLİK', vur), taban='z', adet=1, vurgu=3),
}
