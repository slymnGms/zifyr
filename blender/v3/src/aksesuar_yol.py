"""Yol takimi: teker takozu, koni, kapi, park isareti ayagi. Olcu ve islem dili: aksesuar_ortak.py"""
import math

from aksesuar_ortak import B, C, F, K, KART, OLCU, P, pahli, vurgu

# ---------------- teker takozu ----------------
# Bir takim iki parca: A (kovan + disli mandal) ve B (disli cubuk). Yan yana duran iki kama tekeri iki yandan sarar, cubuk lastigin DISINDAN gecer.
# Koordinat: sol on tekerin aksi y = 0; sag tekerde ayni takim 180 derece doner. z = 0 yer.
T = OLCU['teker']['FL']
TABAN = .10                       # altina yapisan TPU taban
TK = dict(x0=T['x'][0] + .3, x1=T['x'][1] + .05, r=T['r'] + .06, h=2.3, burun=1.33, sirt=4.72, dip=5.3, cubuk=(16.02, 16.50), cz=(.22, .98), adim=.20, dis=.11)


def _kama(s):
    """Lastige uyan oyuk yuzlu kama; s = +1 A yani (+y), -1 B yani."""
    k = TK
    a0, a1 = math.asin(k['burun'] / k['r']), math.acos((T['r'] - k['h']) / k['r'])
    yay = [(k['r'] * math.sin(a), T['r'] - k['r'] * math.cos(a)) for a in (a0 + (a1 - a0) * i / 16 for i in range(17))]
    p = [(k['burun'], TABAN), *yay, (k['sirt'], k['h']), (k['dip'], TABAN)]
    return P('+', [(s * y, z) for y, z in p], k['x0'], k['x1'])


def _sirt(s):
    """Kamanin arka yuzunde vurgu cercevesi: (orta, u, v, n)."""
    k = TK
    dy, dz = k['dip'] - k['sirt'], k['h'] - TABAN
    L = math.hypot(dy, dz)
    return ((k['x0'] + k['x1']) / 2, s * (k['sirt'] + k['dip']) / 2, (k['h'] + TABAN) / 2), (1, 0, 0), (0, -s * dy / L, dz / L), (0, s * dz / L, dy / L)


def takoz_a(vur=False):
    k = TK
    y, g = vurgu(*_sirt(1), 1.3)
    if vur:
        return g
    c0, c1 = k['cubuk']
    z = TABAN
    p = [_kama(1), B('+', k['x1'] - .03, c0 - .04, 1.9, k['dip'], z, 1.25)]                       # ic duvar: kamaya bagli
    for a, b in ((1.9, 2.5), (4.6, k['dip'])):                                                  # iki kemer: cubuk altindan gecer
        p += [B('+', c1 + .05, c1 + .50, a, b, z, 1.25), B('+', c0 - .2, c1 + .50, a, b, k['cz'][1] + .05, 1.25)]
    p += [B('+', c1 + .20, c1 + .40, 2.75, 4.7, z, 1.0), P('+', [(c1 - .07, 3.015), (c1 + .25, 2.76), (c1 + .25, 3.05), (c1 - .07, 3.05)], z, 1.0, 'z')]     # yayli mandal: tabladan kalkar, yana esner
    p += [B('+', c1 + .30, c1 + .85, 2.75, 2.98, z, 1.0)]                                       # tirnak kulagi: disa cekince birakir
    return p + y


def takoz_b(vur=False):
    k = TK
    y, g = vurgu(*_sirt(-1), 1.3)
    if vur:
        return g
    c0, c1 = k['cubuk']
    p = [_kama(-1), B('+', k['x1'] - .03, c1, -k['dip'], -3.7, TABAN, 1.25), B('+', c0, c1, -3.8, 5.9, *k['cz'])]
    n = int((5.5 - 1.0) / k['adim'])
    for i in range(n):                                                                         # testere dis: iceri kayar, geri donmez
        a = .88 + i * k['adim']
        p.append(P('-', [(c1 + .02, a), (c1 + .02, a + k['adim']), (c1 - k['dis'], a + k['adim'] - .02)], 0, 1.3, 'z'))
    return p + [P('-', [(c1 + .02, 5.6), (c1 + .02, 6.0), (c0 + .2, 6.0)], 0, 1.3, 'z')] + y


def takoz_taban(s=1):
    k = TK
    return [B('+', k['x0'], k['x1'], *sorted((s * k['burun'], s * k['dip'])), 0, TABAN)]


# ---------------- koni: slalom, isaret ayagi ve kapi ayagi (tek parca, uc is) ----------------
KO = dict(alt=7.0, ust=2.6, h=11.0, et=.13, etek=.30, yaka=7.6, yarik=5.0, pah=.28)


def _kare(a):
    return pahli(a, a * KO['pah'])


def koni_yari(z):
    return KO['alt'] + (KO['ust'] - KO['alt']) * z / KO['h']


def koni(vur=False):
    k = KO
    al = math.atan2(k['alt'] - k['ust'], k['h'])
    z = 2.9
    y, g = vurgu((0, -koni_yari(z), z), (1, 0, 0), (0, math.sin(al), math.cos(al)), (0, -math.cos(al), math.sin(al)), 2.6, w=.42, ara=.42)
    if vur:
        return g
    e = k['et']
    p = [K('+', _kare(k['yaka']), 0, _kare(k['yaka']), k['etek']), K('+', _kare(k['alt']), 0, _kare(k['ust']), k['h'])]
    p.append(F('+', (0, -koni_yari(z) + e, z), (1, 0, 0), (0, math.sin(al), math.cos(al)), (0, -math.cos(al), math.sin(al)), [(-2.0, -1.6), (2.0, -1.6), (2.0, 1.6), (-2.0, 1.6)], -.13, .02))      # vurgu yuvasinin arkasinda et
    ic = lambda q: _kare(koni_yari(q) - e)                                                       # noqa: E731
    p.append(K('-', ic(-.01), -.01, ic(k['h'] + .01), k['h'] + .01))
    p.append(B('-', -9, 9, -(KART / 2 + .015), KART / 2 + .015, k['yarik'], k['h'] + 1))          # isaret levhasi yarigi: levha x boyunca
    return p + y


def direk_yuva():
    """Koninin agzina oturan tapa; O12 direk icinden gecip yere basar."""
    a = koni_yari(KO['h']) - KO['et'] - .03
    h = KO['h']
    return [K('+', _kare(KO['ust'] + .15), h, _kare(KO['ust'] - .05), h + .35), K('+', _kare(a), h - 4.0, _kare(a), h + .1), C('-', (0, 0, h), DIREK / 2 + .02, 10)]


DIREK = 1.2                       # O12 mm ahsap cubuk
KAPI = dict(aralik=66.0, h=42.0)  # iki direk arasi (eksenden), ust cubugun ekseni


def kapi_kose():
    """Dik ve yatay cubugu birlestiren dirsek; yatik basilir. Dik cubuk x = 0, yatay +x yonune."""
    z, r = KAPI['h'], DIREK / 2 + .015
    p = [P('+', [(-1.0, z - 4.2), (1.0, z - 4.2), (1.0, z - 1.9), (1.9, z - 1.0), (4.2, z - 1.0), (4.2, z + 1.0), (0.2, z + 1.0), (-1.0, z - .2)], -.95, .95, 'y')]
    return p + [C('-', (0, 0, z - 2.9), r, 4.0), C('-', (2.95, 0, z), r, 4.0, 'x')]


# ---------------- park isareti ayagi: sayfanin alt kenari yere degsin diye yarigi tabandan acik ----------------
PA = dict(duvar=.5, en=2.9, h=7.0, dip=6.0, tepe=.9)


def park_ayak(vur=False):
    """Sayfanin sag kenari x = 0; ayak -x'e dogru sayfayi en kadar tutar. Duvari (x > 0) tablada basilir."""
    k = PA
    y, g = vurgu((k['duvar'], -2.6, 1.6), (0, 1, 0), (0, 0, 1), (1, 0, 0), 1.6)
    if vur:
        return g
    p = [P('+', [(-k['dip'], 0), (k['dip'], 0), (k['dip'], .5), (k['tepe'], k['h']), (-k['tepe'], k['h']), (-k['dip'], .5)], -k['en'], k['duvar'])]
    p += [P('-', [(s * 4.6, .5), (s * 1.0, .5), (s * 1.0, 4.4)], -k['en'] - 1, 0) for s in (1, -1)]      # hafifletme
    return p + [B('-', -k['en'] - 1, 0, -(KART / 2 + .015), KART / 2 + .015, -1, k['h'] + 1)] + y


PARCALAR = {
    'takoz_a': dict(f=takoz_a, taban='z', adet=2, vurgu=3), 'takoz_b': dict(f=takoz_b, taban='z', adet=2, vurgu=3),
    'takoz_taban_TPU95A': dict(f=takoz_taban, taban='z', adet=4, tpu=True),
    'koni': dict(f=koni, taban='z', adet=6, vurgu=3), 'direk_yuva': dict(f=direk_yuva, taban='-z', adet=2), 'kapi_kose': dict(f=kapi_kose, taban='y', adet=2),
    'park_ayak': dict(f=park_ayak, taban='-x', adet=2, vurgu=3),
}
