"""Sarj istasyonu: araci sasi tabanindan tasir, tekerler boslukta kalir. Arac modeline GIRMEZ; tools/fiziki_stl.py uretir.

Koordinat: montaj.blend dunyasi (cm; y burundan kuyruga, y = s - 29,05), z = 0 masa. Arac YUK kadar kalkar: istasyon z = arac z + YUK.
Her parca bir islem listesidir: ('+' | '-', ilkel). Ilkel:
  kutu    (x0, x1, y0, y1, z0, z1)
  silindir (merkez, yaricap, boy, eksen x | y | z, [kenar sayisi])
  loft    (alt halka, ust halka): esit sayida 3B nokta; kirik yuzeyler bununla
Tabla kendi duzleminde cizilir, YER ile yerine egilir. BASKI: STL'nin tablaya yatirilisi.
FIS KOLU AYRI MODULDUR (KOLUN): stand_yatak + kol + uc + tutamak. Baglanti yuzu fiziki_olcu.KOL_YUZ; stand_direk ile garajin kol_duvar parcasi ayni yuzu tasir."""
import math

import fiziki_olcu as fo
import numpy as np

from mathutils import Matrix, Vector

YUK = 4.0                         # aracin kalkma payi: teker alti 40 mm; suspansiyon 20 mm sarksa (T) 20 mm kalir
TABAN = 1.20 + YUK                # sasi alt yuzu
PED = .20                         # TPU ped
UST = TABAN - PED                 # ayaklarin ust yuzu
PORT_Y, PORT_Z = 22.83, 10.61     # charge_port ekseni ve burun ucu (arac z)
N = PORT_Z + YUK                  # fisin oturma yuzu
_K = fo.KOL_YUZ
YUZ_Y, YUZ_Z = _K['s'] - 29.05, _K['z'] + YUK      # baglanti yuzu ve ortasi (stand yuksekliginde)
MIL = (0.0, YUZ_Y + _K['mil']['ds'], YUZ_Z + _K['mil']['dz'])      # kolun mili: 28,6 / 9,6. FISTEN 50 mm ALCAK: acik kapak port ekseninin ustune geldigi icin uc duz inemez, arkadan egik gelir (eski mil 18,1'deydi: one, kapaga gidiyordu)
ACIK = 60.0                       # kolun arkaya yatma acisi (derece): agirligi milin arkasinda, kendiliginden durur
C = 1.2                           # omurga yuksekligi
EN = 4.2                          # omurganin yari eni
CIHAZ = (14.4, 13.5, 3.6)         # denge sarj cihazi, B6AC sinifi (x, y, z); 0,749 kg
KESE = (15.0, 13.0, 1.6)          # bos LiPo kesesi 23 x 30 cm, dorde katli (T)
RIHTIM_Y, RIHTIM_Z, EGIM = 33.8, 5.42, 12.1      # cihaz tablasinin on alt kenari ve egimi
BOS = .25                         # kol dayaktayken tutamagin altindaki bosluk
KENAR = .12                       # kose kirigi

# ---- ilkeller ----


def _halka(x0, x1, y0, y1, z, k):
    return [(x0 + k, y0, z), (x1 - k, y0, z), (x1, y0 + k, z), (x1, y1 - k, z), (x1 - k, y1, z), (x0 + k, y1, z), (x0, y1 - k, z), (x0, y0 + k, z)]


def kama(a, b, za, zb, ka=.8, kb=.5):
    """Koseleri kirik iki dikdortgen arasi (x0, x1, y0, y1)."""
    return (_halka(*a, za, ka), _halka(*b, zb, kb))


def yan(pts, x0, x1):
    """(y, z) cokgeni x boyunca."""
    return ([(x0, *p) for p in pts], [(x1, *p) for p in pts])


def dik(pts, z0, z1):
    """(x, y) cokgeni z boyunca."""
    return ([(*p, z0) for p in pts], [(*p, z1) for p in pts])


def _ayna(k):
    if len(k) == 6:
        return (-k[1], -k[0], *k[2:])
    if len(k) == 2:
        return tuple([(-x, y, z) for x, y, z in h] for h in k)
    return ((-k[0][0], *k[0][1:]), *k[1:])


def _iki(op, k):
    return [(op, k), (op, _ayna(k))]


def _yarik(y0, n=3, x=2.9, en=1.0, adim=2.3, egik=.45, z=(-1, 3)):
    """Uc egik hiz cizgisi: omurgayi hafifletir."""
    return [('-', dik([(-x, y0 + i * adim), (x, y0 + i * adim + 2 * x * egik), (x, y0 + i * adim + 2 * x * egik + en), (-x, y0 + i * adim + en)], *z)) for i in range(n)]


def _birlesim(y, alt, y1=1.51):
    """3 cm yarim bindirme (y1: vidadan sonrasi); iki M4x12 ustten, somun alttan gomulu. alt: bu parca bindirmenin alt yarisi."""
    p = [('-', (-9, 9, y - 1.51, y + y1, .59 if alt else -.1, 1.4 if alt else .61))]
    for x in (-3.0, 3.0):
        p.append(('-', ((x, y, .6), .22, 3, 'z')))
        if alt:
            p.append(('-', ((x, y, .1), .41, .56, 'z', 6)))                                  # M4 somun, agiz 7 mm: 3,8 mm derin
    return p


HARF = {'Z': [[(0, 1), (.78, 1), (0, 0), (.78, 0)]], 'I': [[(.1, 0), (.1, 1)]], 'F': [[(0, 0), (0, 1), (.7, 1)], [(0, .52), (.55, .52)]],      # ZIFYR: elektrik/kicad/tarz.py ile ayni
        'Y': [[(0, 1), (.4, .5), (.8, 1)], [(.4, .5), (.4, 0)]], 'R': [[(0, 0), (0, 1), (.58, 1), (.75, .82), (.75, .66), (.58, .48), (0, .48)], [(.34, .48), (.76, 0)]],
        'A': [[(0, 0), (.4, 1), (.8, 0)], [(.15, .34), (.65, .34)]], 'J': [[(.6, 1), (.6, .2), (.42, 0), (.18, 0), (0, .2)]],
        'D': [[(0, 0), (0, 1), (.5, 1), (.75, .75), (.75, .25), (.5, 0), (0, 0)]], 'N': [[(0, 0), (0, 1), (.7, 0), (.7, 1)]],
        'B': [[(0, 0), (0, 1), (.55, 1), (.7, .84), (.7, .68), (.55, .53), (0, .53)], [(.55, .53), (.75, .37), (.75, .17), (.58, 0), (0, 0)]],
        'U': [[(0, 1), (0, .2), (.2, 0), (.5, 0), (.7, .2), (.7, 1)]],
        'Ş': [[(.7, .85), (.55, 1), (.18, 1), (0, .84), (0, .68), (.15, .54), (.55, .46), (.7, .32), (.7, .16), (.55, 0), (.15, 0), (0, .15)], [(.35, 0), (.35, -.26)]]}
HARF_EN = {'I': .2, ' ': .35}


def yazi(m, h, kalin, yer):
    """Kazinmis yazi, ortali. yer(u, v) -> 3B nokta cifti (yuzeyin disi, dibi)."""
    en = lambda c: HARF_EN.get(c, .78)                                                      # noqa: E731
    u, p, k = -(sum(en(c) + .3 for c in m) - .3) * h / 2, [], kalin / 2
    for c in m:
        for yol in HARF.get(c, ()):
            for (a, b), (c_, d) in zip(yol, yol[1:]):
                a, b, c_, d = u + a * h, b * h, u + c_ * h, d * h
                L = math.hypot(c_ - a, d - b)
                e, f = (c_ - a) / L * k, (d - b) / L * k
                q = [yer(*w) for w in ((a - e + f, b - f - e), (c_ + e + f, d + f - e), (c_ + e - f, d + f + e), (a - e - f, b - f + e))]
                p.append(('-', ([w[0] for w in q], [w[1] for w in q])))
        u += (en(c) + .3) * h
    return p


# ---- parcalar ----


def on():
    p = [('+', kama((-10.9, 10.9, -15.6, -9.4), (-10.9, 10.9, -15.6, -9.4), 0, .5, 1.6, 1.6)), ('+', kama((-10.9, 10.9, -15.6, -9.4), (-10.2, 10.2, -14.8, -10.1), .5, C, 1.6, 1.4)),
         ('+', (-EN, EN, -11.0, 1.5, 0, C))]
    p += _iki('+', kama((3.6, 10.0, -14.7, -10.2), (3.0, 8.0, -13.55, -10.9), C - .1, UST, .9, .25))      # iki kirik yuzlu ayak; ortasi alt kizaga bos
    p += _iki('+', (6.2, 7.7, -13.55, -13.30, UST - .3, UST + PED + .35))                                    # on dayama: orta alt panelin on kenari
    return p + _birlesim(0, True) + _yarik(-9.2, 2)


def arka():
    p = [('+', kama((-10.9, 10.9, 9.2, 15.4), (-10.9, 10.9, 9.2, 15.4), 0, .5, 1.6, 1.6)), ('+', kama((-10.9, 10.9, 9.2, 15.4), (-10.4, 10.4, 9.9, 14.7), .5, C, 1.6, 1.4)),
         ('+', (-EN, EN, -1.5, 19.0, 0, C))]
    p += _iki('+', kama((4.0, 10.3, 10.0, 14.6), (3.3, 10.15, 10.9, 13.55), C - .1, UST, .9, .25))
    p += _iki('+', (6.6, 9.4, 13.30, 13.55, UST - .3, UST + PED + .35))                   # arka dayama
    p += _iki('+', (9.85, 10.15, 11.3, 13.1, UST - .3, UST + PED + .35))                  # yan dayama
    return p + _birlesim(0, False) + _birlesim(17.5, True) + _yarik(2.0, 2)


RIHTIM_VIDA = 29.3                # rihtim bindirmesinin vidasi: yuzun onunde, tornavida ustten girer


def _yuz(y0, y1):
    """Baglanti yuzunun kirik koseli bicimi, y0..y1 arasi."""
    a, b, k = _K['en'] / 2, _K['boy'] / 2, _K['kirik']
    q = [(-a + k, -b), (a - k, -b), (a, -b + k), (a, b - k), (a - k, b), (-a + k, b), (-a, b - k), (-a, -b + k)]
    return ('+', tuple([(x, y, YUZ_Z + w) for x, w in q] for y in (y0, y1)))


def _pencere(y0, y1):
    q = _K['pencere']
    return ('-', (-q['x'], q['x'], y0, y1, YUZ_Z + q['w'][0], YUZ_Z + q['w'][1]))


def yuz_erkek():
    """Ara parcanin yuz tarafi: govde, iki pim, iki vida deligi, yandan surulen somun yariklari. Standda ve garajda AYNI."""
    v, n, m = _K['vida'], _K['somun'], _K['pim']
    p = [_yuz(YUZ_Y, YUZ_Y + _K['erkek_kal'])]
    p += _iki('+', (m['x'] - m['yari'], m['x'] + m['yari'], YUZ_Y - m['boy'], YUZ_Y + .1, YUZ_Z + m['w'] - m['yari'], YUZ_Z + m['w'] + m['yari']))
    p += _iki('-', ((v['x'], YUZ_Y + .7, YUZ_Z + v['w']), v['r'], 1.5, 'y'))
    return p + _iki('-', (v['x'] - .41, _K['en'] / 2 + .1, YUZ_Y + n['d0'], YUZ_Y + n['d1'], YUZ_Z + v['w'] - n['yari'], YUZ_Z + v['w'] + n['yari']))


def direk():
    """Standin ara parcasi: modulu 40 mm yukari tasir."""
    p = [('+', (-EN, EN, 16.0, 33.5, 0, C)), ('+', kama((-9.6, 9.6, 24.6, 33.5), (-9.6, 9.6, 24.6, 33.5), 0, .5, 2.2, 2.2)),
         ('+', kama((-9.6, 9.6, 24.6, 33.5), (-8.8, 8.8, 25.4, 32.7), .5, C, 2.2, 2.0))]
    kn = [(25.8, 1.0), (31.8, 1.0), (33.0, 3.0), (33.0, 6.5), (YUZ_Y, 6.5), (YUZ_Y, 5.2), (28.9, 5.2)]      # iki kanat: geri yatik, yataginkiyle ayni cizgide
    p += _iki('+', ([(1.2, *q) for q in kn], [(2.75 - .11 * q[1], *q) for q in kn]))
    p += [('+', ([(-2.0, YUZ_Y, 3.6), (2.0, YUZ_Y, 3.6), (2.0, 33.0, 3.6), (-2.0, 33.0, 3.6)], [(-2.9, YUZ_Y, 5.6), (2.9, YUZ_Y, 5.6), (2.9, 33.0, 5.6), (-2.9, 33.0, 5.6)])),
          ('+', (-1.3, 1.3, 31.9, 33.0, 1.0, 5.6)), ('-', (-.9, .9, 31.8, 33.1, 1.3, 2.5))]      # kanatlari baglayan sirt; kablo onunden iner, altindan rihtima gecer
    p += _iki('-', (.95, 1.18, 31.3, 33.1, 3.0, 3.35))                                       # kelepce yarigi
    return p + yuz_erkek() + _birlesim(17.5, False) + _birlesim(RIHTIM_VIDA, True, 4.3)


def yatak():
    """Fis kolu modulunun govdesi: mil, on ve arka dayak, kablo kelepcesi, baglanti yuzu. Kol buna baglidir; standdan garaja modul butun gecer."""
    x, y, z = MIL
    v, m = _K['vida'], _K['pim']
    f, a = YUZ_Y - _K['flans'], m['yari'] + m['pay']
    p = [_yuz(f, YUZ_Y)]
    kn = [(f + .2, YUZ_Z - 2.0), (f + .2, 9.75), (30.0, 10.7), (27.5, 10.7), (26.7, 9.9), (27.0, 8.3), (29.1, YUZ_Z - 2.0)]
    p += _iki('+', ([(1.2, *q) for q in kn], [(2.75 - .11 * q[1], *q) for q in kn]))
    p += [('+', (-1.3, 1.3, 26.9, 27.55, 9.0, 9.88)), ('+', (-1.3, 1.3, 29.95, f + .1, 8.6, 9.42))]      # kolun on ve arka dayagi
    p += [('-', (-.5, .5, 26.0, 27.7, 8.5, 11)), ('-', ((0, y, z), .22, 9, 'x')), _pencere(f - .1, YUZ_Y + .1)]      # on dayakta kablo gecidi, M4 mil
    p += _iki('-', ((v['x'], YUZ_Y, YUZ_Z + v['w']), v['r'], 3, 'y'))
    p += _iki('-', (m['x'] - a, m['x'] + a, YUZ_Y - m['boy'] - .05, YUZ_Y + .1, YUZ_Z + m['w'] - a, YUZ_Z + m['w'] + a))
    p += _iki('-', (.62, .97, f - .1, YUZ_Y + .1, 7.55, 7.90)) + [('-', (-.97, .97, YUZ_Y - .2, YUZ_Y + .1, 7.55, 7.90))]      # kelepce: gerilmeyi modul alir, bagi yuze tasmaz
    return p


def duvar():
    """GARAJIN ara parcasi (kol_duvar): kirise asilir, yuzu kirisin altina ve one tasir. Stand yuksekliginde cizilir; garajda GARAJ_YER ile 40 mm iner."""
    w = fo.KOL_DUVAR
    y1, z, a, b = w['s'] - 29.05, w['z'] + YUK, w['en'] / 2, YUZ_Z - _K['boy'] / 2
    k, ust = .8, z + 1.0
    p = yuz_erkek() + [('+', (-2.9, 2.9, YUZ_Y + 1.5, y1 - .1, YUZ_Z - 2.0, YUZ_Z + 2.0))]
    h = [(-a + k, b), (a - k, b), (a, b + k), (a, ust - k), (a - k, ust), (-a + k, ust), (-a, ust - k), (-a, b + k)]
    p.append(('+', tuple([(x, y, q) for x, q in h] for y in (y1 - .5, y1))))
    p += _iki('+', yan([(YUZ_Y + 1.5, YUZ_Z + 1.9), (y1 - .4, YUZ_Z + 1.9), (y1 - .4, 14.0)], 2.1, 2.8))      # iki kaburga, kolun iki yaninda
    r = w['vida']['r']
    for q in (z, z - w['guc']):                                                             # ust sira: standart; alt sira: Guc kiti (parca 20 mm yukselir)
        for s_ in (1, -1):
            x = s_ * w['vida']['x']
            p += [('-', (x - r, x + r, y1 - 1, y1 + 1, q - w['ayar'], q + w['ayar']))] + [('-', ((x, y1, q + t * w['ayar']), r, 2, 'y')) for t in (1, -1)]
    return p + [_pencere(YUZ_Y - .1, y1 + .1)]


KOL = [(23.15, 16.25), (23.15, 16.85), (23.5, 17.15), (26.6, 17.3), (28.3, 15.6), (29.5, 10.2), (29.35, 9.2), (28.6, 8.7), (27.8, 9.1), (27.55, 9.9), (26.9, 9.9), (26.6, 14.9), (25.6, 16.25)]


def kol():
    x, y, z = MIL
    return [('+', yan(KOL, -1.12, 1.12)), ('-', ((0, y, z), .22, 3, 'x')),
            ('-', (-.55, .55, 23.5, 24.5, 16, 18)),                                          # uc yarigi: boyun her yone 2 mm yuzer
            ('-', yan([(24.9, 16.1), (24.9, 16.8), (26.2, 16.85), (27.25, 15.0), (27.5, 9.0), (26.7, 9.0), (26.3, 14.9), (25.4, 16.1)], -.45, .45))]      # kablo olugu altta


def uc():
    """Yuzer uc, Adafruit 5470 cizimine gore (govde 34 x 6, flans 36 x 8, yukseklik 5,8 + pim 1,5 mm). Kapak y = 22,60 onunde z = 11,46'dan (arac) baslar:
    uc onde fisin kendi biciminden tasmaz (on duvar yok; fis yanlardan ve arkadan yapisir), teller hemen geriye yatar, govde ancak kapagin arkasinda yukselir.
    Pimlerin ucu lehimden once 0,8 mm'ye kirpilir."""
    y = PORT_Y
    p = [('+', yan([(22.56, N + .12), (y + .54, N + .12), (y + .67, N + .54), (24.9, N + .54), (24.9, N + 1.14), (24.6, N + 1.34), (23.05, N + 1.34), (22.68, N + .75), (22.56, N + .60)], -1.97, 1.97)),
         ('-', (-1.83, 1.83, y - .43, y + .43, N, N + .335)), ('-', (-1.73, 1.73, y - .33, y + .33, N, N + .60)),
         ('-', yan([(22.76, N + .55), (22.76, N + .71), (23.0, N + 1.01), (24.05, N + 1.01), (24.05, N + .69), (23.3, N + .69), (23.16, N + .55)], -1.5, 1.5)),
         ('-', (.36, .95, 23.9, 25.1, N + .69, N + 1.01)), ('-', (-.95, -.36, 23.9, 25.1, N + .69, N + 1.01)),      # teller vida direginin iki yanindan cikar
         ('+', (-.36, .36, 23.62, 24.5, N + .60, N + 1.2))]
    p += _iki('-', dik([(2.1, 23.7), (2.1, 25.1), (1.15, 25.1)], N, N + 2))
    return p + [('--', ((0, 24.0, N + 1.0), .13, 1.1, 'z'))]


def tutamak():
    """TEK KIRMIZI PARCA: uca vidalanir, kol yariginin ustunden tutar. Ters giden bir sey varsa bunu kaldir: fis ayrilir, sarj kesilir."""
    a = N + 2.59 + BOS                                                                       # kolun ust yuzunden BOS kadar yukarida: fis otururken kol yuk bindirmez, arac 2 mm alcalsa da (garaj) fis oturur
    return [('+', (-.35, .35, 23.7, 24.3, N + 1.34, a + .1)), ('+', kama((-.95, .95, 23.25, 25.1), (-.95, .95, 23.25, 25.1), a, a + .35, .25, .25)),
            ('+', kama((-.95, .95, 23.25, 25.1), (-.62, .62, 23.5, 24.85), a + .35, a + 1.15, .25, .2)),
            ('-', ((0, 24.0, a), .17, 5, 'z')), ('-', ((0, 24.0, a + 1.0), .31, 1.7, 'z'))]


def _kes(y0, z0, h=1.5, n=3, x=(8.0, 8.8)):
    e = .5
    return [('-', yan([(y0 + .85 * i, z0), (y0 + .85 * i + .42, z0), (y0 + .85 * i + .42 + h * e, z0 + h), (y0 + .85 * i + h * e, z0 + h)], *x)) for i in range(n)]


def rihtim():
    """Sarj cihazinin ayagi: tabla ustte egik, bos LiPo kesesi altta. Sergilerken iki vidayla ayrilir."""
    y0, y1 = RIHTIM_Y, RIHTIM_Y + 14.4
    z1 = RIHTIM_Z - 14.4 * math.tan(math.radians(EGIM))
    p = [('+', (-EN, EN, RIHTIM_VIDA - 1.5, y0 + .3, 0, C)), ('+', (-8.65, 8.65, y0, y1, 0, .4)), ('+', (-8.65, 8.65, y0, y0 + .5, 0, 3.0)), ('+', (-6.0, 6.0, y1 - .3, y1, 0, .65))]
    p += _iki('+', yan([(y0, 0), (y1, 0), (y1, z1), (y0, RIHTIM_Z)], 8.05, 8.65))
    p += _birlesim(RIHTIM_VIDA, False, 4.25) + [('-', (-1.6, 1.6, y0 - .1, y0 + .6, 1.4, 2.4)), ('-', dik([(-5.5, 36), (3.5, 40.0), (3.5, 41.4), (-5.5, 37.4)], -1, 1)),
                                  ('-', dik([(-5.5, 39.2), (3.5, 43.2), (3.5, 44.6), (-5.5, 40.6)], -1, 1))]
    for sg in (1, -1):
        for yy in (.75, 13.0):                                                              # M3 dis acan delik, tablaya dik
            h = [tuple([tuple(YER['stand_tabla'] @ Vector((sg * 8.35 + .13 * math.cos(math.radians(a)), yy + .13 * math.sin(math.radians(a)), z))) for a in range(0, 360, 20)]) for z in (-1.1, .3)]
            p.append(('-', (list(h[0]), list(h[1]))))
        p += yazi('ZIFYR', .95, .17, lambda u, v, s=sg: ((s * 8.75, 38.35 + s * u, 1.45 + v), (s * 8.58, 38.35 + s * u, 1.45 + v)))
    p += [q for q in _kes(41.9, 1.1, 1.35)] + [('-', _ayna(q[1])) for q in _kes(41.9, 1.1, 1.35)]
    return p


def tabla():
    """Cihaz tablasi, kendi duzleminde: y = 0 direk tarafi. Yanlar ve alt acik (fan, fisler); on dudak kablo taragi."""
    a, b = CIHAZ[0] / 2 + .15, CIHAZ[1] + .45                                                # yan ve arka dudagin ic yuzu
    p = [('+', (-8.65, 8.65, 0, 15.4, 0, .35)), ('+', (-7.6, 7.6, 0, .3, .3, 1.3))]
    p += _iki('+', (a, a + .25, .2, 2.4, .3, 1.1)) + _iki('+', (a, a + .25, 11.6, b + .2, .3, 1.1)) + _iki('+', (5.2, a + .1, b, b + .2, .3, .9))
    p += [('-', (x - .3, x + .3, -.1, .4, .75, 1.5)) for x in (-5.2, -2.6, 0, 2.6, 5.2)]
    p += [('-', dik([(-5.6, 2.0 + 2.1 * i), (5.6, 3.6 + 2.1 * i), (5.6, 4.5 + 2.1 * i), (-5.6, 2.9 + 2.1 * i)], -1, 1)) for i in range(4)]
    p += [('-', ((sg * 8.35, yy, 0), .17, 3, 'z')) for sg in (1, -1) for yy in (.75, 13.0)]
    return p + yazi('ŞARJDA BAŞINDA DUR', .72, .15, lambda u, v: ((-u, 15.12 - v, .45), (-u, 15.12 - v, .27)))


def ped():
    return _iki('+', (3.2, 7.8, -13.2, -11.0, UST, UST + PED))


def ped_arka():
    return _iki('+', (3.6, 9.6, 11.0, 13.2, UST, UST + PED))


YER = {'stand_tabla': Matrix.Translation((0, RIHTIM_Y, RIHTIM_Z)) @ Matrix.Rotation(-math.radians(EGIM), 4, 'X')}
BASKI = {'stand_yatak': Matrix.Rotation(-math.pi / 2, 4, 'X'), 'kol_duvar': Matrix.Rotation(-math.pi / 2, 4, 'X'),
         'stand_kol': Matrix.Rotation(math.pi / 2, 4, 'Y'), 'stand_uc': Matrix.Rotation(math.pi, 4, 'X'), 'stand_tutamak': Matrix.Rotation(math.pi, 4, 'X')}
PARCALAR = dict(stand_on=on, stand_arka=arka, stand_direk=direk, stand_yatak=yatak, stand_kol=kol, stand_uc=uc, stand_tutamak=tutamak, stand_rihtim=rihtim, stand_tabla=tabla, stand_ped_on=ped, stand_ped_arka=ped_arka)
GARAJ = dict(kol_duvar=duvar)                                                                # stand setinde yoktur; ayni STL klasorune yazilir
GARAJ_YER = Matrix.Translation((0, 0, -YUK))                                                 # modul ve kol_duvar garajda: arac tekerlerinin ustunde
KOLLA_DONEN = ('stand_kol', 'stand_uc', 'stand_tutamak')
KOLUN = ('stand_yatak', *KOLLA_DONEN)                                                         # fis kolu modulu
RENK = dict(stand_yatak='gri', stand_uc='gri', stand_kol='gri', stand_tabla='gri', stand_tutamak='kirmizi')      # otekiler mat siyah


def kol_yeri(aci):
    """Kolu aci derece arkaya yatiran donusum (0 = fis portta)."""
    m = Matrix.Translation(MIL)
    return m @ Matrix.Rotation(-math.radians(aci), 4, 'X') @ m.inverted()


# ---- PORT_FIS: sarj fisi ve kablosu (basilmaz, alinir). Arac disi: elektrik/netlist.json PORT_FIS, b ucu SARJ_CIHAZI. ----
# Fis, aractaki portun esi (Adafruit 5470, elektronik.py PORT ile ayni olculer), ters durur: burnu N'de port burnuna degar. Tutucusu stand_uc'un yuvasi.
# Pim i, portun i. pimiyle ayni x'te. 8 numara (CHG_PRESENT_N) kabloya cikmaz: fisin icinde 6'ya (CHG_N) koprulenir, fis takilinca hat 0 V olur
# (elektrik/guc-karti-sema.md). 9 bos.
FIS = dict(flans=(3.60, .80), govde=(3.40, .60), burun=(2.06, .30), z_govde=.10, z_flans=(.22, .32), z_alt=.58, pin=.08, adim=.22, n=9)
FIS_TEL = [   # hat, fis pimi, yaricap (silikon tel, cm (T)), uctan cikis x'i, kolda x'i, renk
    ('CHG_P', 1, .09, -.845, -.355, 'kirmizi'), ('BAL_BP', 2, .055, -.67, -.185, 'gri'), ('BAL_B2', 3, .055, -.545, -.06, 'gri'),
    ('BAL_B1', 4, .055, -.42, .067, 'gri'), ('BAL_BN', 5, .055, .45, .19, 'gri'), ('CHG_N', 6, .09, .67, .355, 'siyah')]      # guc 20 AWG (3 A), denge 26 AWG
TEL_SERBEST = 6.4                 # kolun oluk agzi ile yatak kelepcesi arasindaki tel boyu: kol 0-60 derece donerken gerilmez, bukum hep >= TEL_R
TEL_R = .75                       # en dar bukum yaricapi: 20 AWG silikon telde 4 x cap
TEL_AGIZ = (27.05, 9.9)           # kol dikken oluk agzi (y, z)
TEL_KELEPCE = (30.60, 7.72)       # yatagin flansindaki kelepce
_SERBEST = {}


def _serbest(aci):
    """Oluk agzi - kelepce arasi tel: boyu sabit, egilme enerjisi en kucuk egri (y, z). Engeller: kolun gobegi, arka dayak, flans yuzu."""
    if aci in _SERBEST:
        return _SERBEST[aci]
    n, mil, K = 45, np.array(MIL[1:]), np.array(TEL_KELEPCE)
    M = kol_yeri(aci)
    e_, d_ = (M @ Vector((0, *TEL_AGIZ))), (M @ Vector((0, TEL_AGIZ[0] + .03, TEL_AGIZ[1] - 1)))
    E, ds, r = np.array(e_[1:]), TEL_SERBEST / (n - 1), .09
    a0 = math.atan2(d_.z - e_.z, d_.y - e_.y)
    a0 -= 2 * math.pi if a0 > 0 else 0
    a1 = -math.pi / 2
    on_ = [a for a in _SERBEST if a > aci]                                                  # komsu acidan basla: ayni kol, sicrama yok
    th = _SERBEST[min(on_)][1].copy() if on_ else np.interp(np.linspace(0, 1, n - 1), [0, .15, .45, .75, 1], [a0, a0, .2, .3, a1])
    m = v = np.zeros(n - 1)
    it, c = 8000, 600.0
    for i in range(it):
        q = E + np.vstack([[0, 0], np.cumsum(ds * np.stack([np.cos(th), np.sin(th)], 1), 0)])
        k, g = np.diff(np.concatenate([[a0], th, [a1]])) / ds, np.zeros((n, 2))
        g[-1] = 10 * c * (q[-1] - K)
        o_ = q - mil
        l_ = np.linalg.norm(o_, axis=1)
        g -= c * (np.maximum(0, .99 + r - l_) / l_)[:, None] * o_
        g[:, 0] += c * np.maximum(0, q[:, 0] - 30.61)
        g[:, 1] += np.where((q[:, 0] > 29.95 - r) & (q[:, 1] > 8.6 - r) & (q[:, 1] < 9.4), c * (q[:, 1] - 8.6 + r), 0)
        s = np.cumsum(g[::-1], 0)[::-1][1:]
        gt = k[:-1] - k[1:] + ds * (np.cos(th) * s[:, 1] - np.sin(th) * s[:, 0])
        m, v = .9 * m + .1 * gt, .999 * v + .001 * gt * gt
        th = th - .01 * (1 - i / it) * (m / (1 - .9 ** (i + 1))) / (np.sqrt(v / (1 - .999 ** (i + 1))) + 1e-8)
    if np.linalg.norm(q[-1] - K) > .01:
        raise RuntimeError('PORT_FIS teli %s derecede kelepceye yetismiyor' % aci)
    _SERBEST[aci] = (q, th, 1 / np.abs(k).max())
    return _SERBEST[aci]


def _yuvarla(P, adim=8):
    """[(nokta, kose yaricapi)] -> kosesi yuvarlatilmis cizgi."""
    P = [(Vector(p), r) for p, r in P]
    out = [P[0][0]]
    for (a, _), (b, r), (c, _) in zip(P, P[1:], P[2:]):
        u, w = (a - b).normalized(), (c - b).normalized()
        yari = u.angle(w) / 2
        if not r or yari > math.pi / 2 - .01:
            out.append(b)
            continue
        t = r / math.tan(yari)
        if t > min((a - b).length, (c - b).length) + 1e-6:
            raise RuntimeError('PORT_FIS teli: %s kosesine %.1f mm yaricap sigmiyor' % (tuple(round(q, 2) for q in b), r * 10))
        m = b + (u + w).normalized() * (r / math.sin(yari))
        p0, p1 = b + u * t - m, b + w * t - m
        d = p0.angle(p1)
        out += [m + (p0 * math.sin(d * (1 - i / adim)) + p1 * math.sin(d * i / adim)) / math.sin(d) for i in range(adim + 1)]
    return out + [P[-1][0]]


def _boru(L, r, k=8):
    """Cizgi boyunca kapali boru -> (V, F). r: sayi ya da nokta basina liste."""
    r = list(r) if hasattr(r, '__len__') else [r] * len(L)
    tut = [0] + [i for i in range(1, len(L)) if (L[i] - L[i - 1]).length > 1e-4]
    L, r = [L[i] for i in tut], [r[i] for i in tut]
    V, F, n = [], [], None
    for i, p in enumerate(L):
        d = (L[min(i + 1, len(L) - 1)] - L[max(i - 1, 0)]).normalized()
        n = ((n or (Vector((1, 0, 0)) if abs(d.x) < .9 else Vector((0, 0, 1)))))
        n = (n - d * n.dot(d)).normalized()
        b = d.cross(n)
        V += [p + (n * math.cos(2 * math.pi * j / k) + b * math.sin(2 * math.pi * j / k)) * r[i] for j in range(k)]
    for i in range(len(L) - 1):
        F += [(i * k + j, i * k + (j + 1) % k, i * k + k + (j + 1) % k, i * k + k + j) for j in range(k)]
    return V, F + [tuple(range(k))[::-1], tuple(range(len(V) - k, len(V)))]


def fis_x(no):
    return (no - 1 - (FIS['n'] - 1) / 2) * FIS['adim']


def fis_tel_yolu(i, aci=0, kuyruk=True):
    """i. telin cizgisi: fis pimi > uc > kolun olugu > serbest boy > yatak kelepcesi > (kuyruk) direk > cihazin yani."""
    _, no, r, xu, xk, _ = FIS_TEL[i]
    y, M = PORT_Y, kol_yeri(aci)
    kol_ = _yuvarla([((fis_x(no), y, N + .64), 0), ((fis_x(no), y + .03, N + .70), .03), ((fis_x(no), 23.08, N + .82), .1), ((xu, 23.62, N + .85), .15), ((xu, 25.1, N + .85), .3),
                     ((xk, 26.0, N + .84), .15), ((xk, 26.74, N + .84), TEL_R), ((xk, *TEL_AGIZ), 0)])
    L = [M @ q for q in kol_[:-1]] + [Vector((xk, *q)) for q in _serbest(aci)[0]]
    if not kuyruk:
        return L
    T = YER['stand_tabla']
    j = len(FIS_TEL) - 1 - i                                                                 # 6 en altta doner, 1 en ustte: teller kesismez
    zy = 6.36 + .17 * j + (.04 if i == 0 else 0)
    zt = (T.inverted() @ Vector((0, 33.45, zy))).z
    denge = 0 < i < 5
    yc = 3.25 + (i - 2.5) * .25 if denge else (4.4 if i == 5 else 6.3)
    son = [((xk, 30.60, 1.62), TEL_R), ((xk, 33.45, 1.62), TEL_R), ((xk, 33.45, zy), .4), ((8.45, 33.45, zy), .4), (T @ Vector((8.45, yc, zt)), .4)]
    son.append((T @ Vector((7.6 if denge else 8.0, yc, zt)), 0))
    return L + _yuvarla([(L[-1], 0)] + son)[1:]


def fis_tel_boyu(i):
    L = fis_tel_yolu(i)
    return sum((b - a).length for a, b in zip(L, L[1:]))


def port_fis(aci=0, kuyruk=True):
    """[(ad, renk, V, F)]: fisin govdesi, temaslari, ic koprusu, alti tel ve cihaz ucundaki fisler."""
    M, y, r = kol_yeri(aci), PORT_Y, []

    def ekle(ad, renk, *kat, M_=M):
        V, F = [], []
        for v, f in kat:
            F += [tuple(i + len(V) for i in q) for q in f]
            V += [M_ @ Vector(p) for p in v]
        r.append((ad, renk, V, F))

    def lev(wh, z0, z1, k=8):
        h, a = wh[1] / 2, (wh[0] - wh[1]) / 2
        c = [(a + h * math.cos(t), y + h * math.sin(t)) for t in (-math.pi / 2 + math.pi * i / k for i in range(k + 1))]
        c += [(-a + h * math.cos(t), y + h * math.sin(t)) for t in (math.pi / 2 + math.pi * i / k for i in range(k + 1))]
        n = len(c)
        return [(*p, N + z) for z in (z0, z1) for p in c], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    ekle('port_fis_govde', 'siyah', lev(FIS['burun'], 0, FIS['z_govde'] + .01), lev(FIS['govde'], FIS['z_govde'], FIS['z_alt']), lev(FIS['flans'], *FIS['z_flans']))
    X_ = [fis_x(k + 1) for k in range(FIS['n'])]
    ekle('port_fis_temas', 'pirinc', *[_boru([Vector((x, y, N - .002)), Vector((x, y, N + .01))], .075, 12) for x in X_], *[_boru([Vector((x, y, N + FIS['z_alt'] - .01)), Vector((x, y, N + FIS['z_alt'] + FIS['pin']))], .05, 6) for x in X_])
    ekle('port_fis_kopru', 'siyah', _boru(_yuvarla([((fis_x(6) + .03, y + .03, N + .65), 0), ((fis_x(6) + .10, y + .05, N + .73), .03), ((fis_x(8) - .06, y + .05, N + .73), .03), ((fis_x(8), y + .02, N + .65), 0)]), .025, 6))
    for i, (hat, _, cap, *_, renk) in enumerate(FIS_TEL):
        L = fis_tel_yolu(i, aci, kuyruk)
        ucta = lambda q: (M.inverted() @ q).y < 23.05                                        # noqa: E731  (pime lehimlenen soyulmus uc)
        ekle('port_fis_tel_' + hat, renk, _boru(L, [.035 if k < 40 and ucta(q) else cap for k, q in enumerate(L)]), M_=Matrix.Identity(4))
    if kuyruk:                                                                               # cihazin yaninda: iki 4 mm muz fis + 4'lu denge fisi (JST-XH) (T)
        T = YER['stand_tabla']
        for i in (0, 5):
            p = T.inverted() @ fis_tel_yolu(i)[-1]
            ekle('port_fis_muz_' + FIS_TEL[i][0], FIS_TEL[i][-1], _boru([Vector((CIHAZ[0] / 2 + .01, p.y, p.z)), Vector((8.05, p.y, p.z))], .40, 12), M_=T)
        q = [T.inverted() @ fis_tel_yolu(i)[-1] for i in range(1, 5)]
        y0, y1, z0, z1 = min(p.y for p in q) - .24, max(p.y for p in q) + .24, min(p.z for p in q) - .2, max(p.z for p in q) + .2
        v = [(x, yy, zz) for x in (CIHAZ[0] / 2 + .01, 7.65) for yy in (y0, y1) for zz in (z0, z1)]
        ekle('port_fis_denge', 'gri', (v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]), M_=T)
    return r
