# -*- coding: utf-8 -*-
"""pi5.py - Raspberry Pi 5 (8 GB) ve resmi Active Cooler. Yerlesim pi5_veri.py; kart dokusu doku/pi5_ust.png (yollar temsili). Yerel mm, z = 0 kart ust yuzu."""
import math
import random
from mathutils import Matrix
from . import kilif as K
from . import pi5_veri as V
from .alet import Y, dort, daire, yuvar, serit, cer, tasi, dondur, YANK
from .kart import levha
from .soketler import usb_c_soket, usb_a_agiz

T = 1.6


def _hdmi():
    """Mikro HDMI (D tipi) yuva, agiz -y'ye."""
    y = Y()
    with y.it(K.EKS_EY):
        k = yuvar([(-3.3, 1.5), (-3.3, -.5), (-2.4, -1.5), (2.4, -1.5), (3.3, -.5), (3.3, 1.5)], .25, 3)
        y.canak(k, -8.0, 0, .28, -7.4, 'sac', b=.06)
        y.prizma(dort(4.2, .6, .1, 1, (0, -.1)), -7.4, -.8, 'lcp_siyah', 0, .08)
    for s in (-1, 1):
        for q in (1.4, 6.2):
            y.kutu((s * 3.35, q, -1.55), (.3, 1.1, .8), 'sac', .05)
    return y


def _fpc(n, L):
    """0,5 mm FPC yuva, mandali yukari acilir; uzun ekseni y. Bej govde, kahve mandal."""
    y = Y()
    y.prizma(dort(2.9, L, .15, 2), .05, 3.6, 'renk:.56,.44,.28,.45', .05, .1)
    y.prizma(dort(1.15, L - .5, .2, 2, (-.55, 0)), 3.5, 4.1, 'renk:.10,.055,.03,.42', .05, .15)
    y.kutu((.62, 0, 3.61), (.55, L - 2.4, .06), 'delik', .01)
    for i in range(n):
        yy = (i - (n - 1) / 2) * .5
        y.kutu((1.75, yy, .12), (.9, .2, .16), 'kalay', .02)
        y.kutu((.62, yy, 3.6), (.45, .16, .1), 'altin', .01)
    for s in (-1, 1):
        y.kutu((-.2, s * (L / 2 + .25), .15), (1.8, .7, .25), 'kalay', .04)
    return y


def _sh(n, M):
    """JST SH dik yuva (1,0 mm)."""
    y = Y()
    with y.it(M):
        L = n * 1.0 + 2
        y.canak(dort(L, 2.9, .2, 2), .05, 4.2, .45, 1.2, 'lcp_beyaz', b=.06)
        for i in range(n):
            y.kutu(((i - (n - 1) / 2), 0, 2.0), (.3, .3, 2.6), 'altin', .04)
            y.kutu(((i - (n - 1) / 2), -1.8, .12), (.3, .8, .18), 'kalay', .02)
        for s in (-1, 1):
            y.kutu((s * (L / 2 + .1), .4, .15), (.6, 1.6, .25), 'kalay', .04)
    return y


def _usb(renk):
    """Ust uste iki USB-A; agizlar +x'e, y merkezde."""
    y = Y()
    x1 = 3.4                                             # agiz (kart kenarindan 3 mm disari)
    with y.it(K.EKS_X):
        y.prizma(dort(14.6, 16.0, .35, 3, (0, 8.0)), -14.0, x1 - 1.0, 'sac', .15, .1)
        y.canak(dort(14.7, 16.1, .5, 3, (0, 8.0)), x1 - 1.2, x1, .55, x1 - .9, 'sac', b=.1)
    for z in (4.2, 11.8):
        usb_a_agiz(y, tasi(x1 - .1, 0, z) @ K.EKS_X, renk)
    for s in (-1, 1):                                    # yan yay pencereleri + kart kilidi
        for z in (4.2, 11.8):
            y.kutu((-3.2, s * 7.36, z), (5.0, .16, 2.0), 'sac', .05)
            y.kutu((-6.0, s * 7.34, z), (.5, .16, 2.4), 'delik', .01)
        for x in (-10.0, -2.0):
            y.kutu((x, s * 7.35, -1.3), (1.8, .35, 3.2), 'sac', .05)
    y.kutu((-6, 0, 16.03), (9.0, .35, .08), 'delik', .01)
    return y


def _rj45():
    y = Y()
    with y.it(K.EKS_X):
        y.prizma(dort(16.0, 13.4, .35, 3, (0, 6.7)), -18.3, 1.6, 'sac', .15, .1)
        y.canak(dort(16.1, 13.5, .5, 3, (0, 6.7)), 1.4, 3.0, .5, 1.7, 'sac', b=.1)
        a = yuvar([(-5.9, 2.0), (5.9, 2.0), (5.9, 8.6), (3.1, 8.6), (3.1, 10.2), (1.7, 10.2), (1.7, 11.4), (-1.7, 11.4), (-1.7, 10.2), (-3.1, 10.2), (-3.1, 8.6), (-5.9, 8.6)], .1)
        y.prizma(dort(14.6, 12.2, .2, 1, (0, 6.7)), 1.6, 2.75, 'lcp_siyah', 0, .05)
        y.prizma(a, 2.70, 2.76, 'delik')
        for i in range(8):
            y.prizma(dort(.35, 3.6, .05, 1, ((i - 3.5) * 1.02, 4.2)), 2.7, 2.80, 'altin')
        for s, r in ((-1, 'renk:.10,.42,.08,.3'), (1, 'renk:.75,.42,.05,.3')):
            y.prizma(dort(2.6, 1.7, .2, 1, (s * 5.7, 11.4)), 2.7, 2.85, r, 0, .04)
    for i, t in enumerate(('Trxcom', 'TRJG0926HENL-R', 'China M 2322')):
        y.yazi(t, 1.15, 'renk:.10,.10,.10,.5', tasi(-7.8, 2.2 - 2.1 * i, 13.42), en=13)
    for s in (-1, 1):
        y.kutu((-9.0, s * 8.05, 6.0), (4.5, .16, 2.2), 'sac', .05)
        y.kutu((-6.5, s * 8.02, -1.3), (1.8, .35, 3.2), 'sac', .05)
    return y


def _soc():
    x, yy, w, h, H = V.CIP['soc']
    y = Y()
    y.prizma(dort(w, h, .15, 1), .25, .75, 'renk:.012,.045,.022,.45', .02, .02)      # tasiyici
    y.prizma(dort(w - .5, h - .5, 1.0, 4), .72, 1.35, 'nikel_mat', .05, .12)          # nikel kaplama kapak: kenari basamakli
    y.prizma(dort(w - 3.6, h - 3.6, .9, 4), 1.35, H, 'nikel_mat', .1, .12)
    for i, t in enumerate(('BROADCOM', '2712ZPKFSB00C1T', 'TN2320 P31', 'N818-06 T3')):
        y.yazi(t, 1.5 if i == 0 else 1.0, 'renk:.10,.10,.10,.6', tasi(0, 4.0 - i * 2.35, H), en=11.6)
    return y


def _xtal(w=2.5, h=2.0):
    y = Y()
    y.prizma(dort(w, h, .15, 1), .05, .45, 'seramik_bej', .03, 0)
    y.prizma(dort(w - .25, h - .25, .3, 3), .45, .62, 'kalkan', 0, .05)
    return y


def kart(y, kucuk=True):
    """Pi 5 karti ve uzerindekiler, y'nin gecerli cercevesinde."""
    dl = [(x, V.H - q, 2.7, True) for x, q in V.DELIK] + [(x, V.H - q, 3.0, False) for x, q in V.DELIK_SOG]
    dl += [(32.5 - 24.13 + 2.54 * i, V.H - 52.5 + (j - .5) * 2.54, 1.0, True) for i in range(20) for j in range(2)]
    dl += [(61.5 + (i - .5) * 2.54, V.H - 9.5 + (j - .5) * 2.54, 1.0, True) for i in range(2) for j in range(2)]
    with y.it(tasi(0, V.H, 0)):
        levha(y, V.W, V.H, dl, ('kart:pi5_ust:yesil:altin:.30', 'kart:pi5_alt:yesil:altin:.30'), t=T, r=3.0)
    k = lambda ad, o2, d=0: y.kat(o2, tasi(*(V.FIS[ad] if ad in V.FIS else V.CIP[ad])[:2], 0) @ dondur(d))
    # kilif ve yongalar
    k('soc', _soc())
    x, q, w, h, H = V.CIP['ram']
    k('ram', K.qfn(w, h, H))                                        # bellek yazisi okunamadi: bos
    x, q, w, h, H = V.CIP['rp1']
    k('rp1', K.qfn(w, h, H, ('RP1-C0',), 1.7))
    x, q, w, h, H = V.CIP['pmic']
    k('pmic', K.qfn(w, h, H, ('dialog', 'DA9091'), .85, [(s * 2.9, -1.97 + .438 * i, .4, .22) for s in (-1, 1) for i in range(10)] + [(-1.97 + .438 * i, s * 2.9, .22, .4) for s in (-1, 1) for i in range(10)]))
    k('phy', K.qfn(6, 6, .9), 45)
    x, q, w, h, H = V.CIP['wifi']
    z = Y()
    z.prizma(dort(w, h, .5, 3), .02, H, 'kalkan', .0, .22)
    z.don([(.5, H + .004), (0, H + .004)], 'delik', 14, M=tasi(-w / 2 + 1.6, -h / 2 + 1.6, 0))
    k('wifi', z)
    # yuvalar
    k('usbc', Y())
    y.kat(usb_c_soket(), tasi(11.5, -1.2, 1.62) @ dondur(180))
    for ad in ('hdmi0', 'hdmi1'):
        y.kat(_hdmi(), tasi(V.FIS[ad][0], -1.7, 1.75))
    for ad in ('cam1', 'cam0'):
        k(ad, _fpc(22, 15.5))
    k('pcie', _fpc(16, 10.5))
    k('uart', _sh(3, dondur(0)))
    k('bat', _sh(2, dondur(0)))
    k('fan', _sh(4, dondur(-90)))
    y.kat(_usb('pbt_mavi'), tasi(V.W - .4, V.USB_Y['usb3'], 0))
    y.kat(_usb('lcp_siyah'), tasi(V.W - .4, V.USB_Y['usb2'], 0))
    y.kat(_rj45(), tasi(V.W, V.ETH_Y, 0))
    y.kat(K.baslik(20, 2), tasi(32.5, 52.5, 0))
    for i in range(20):
        for j in range(2):
            with y.it(tasi(32.5 - 24.13 + 2.54 * i, 52.5 + (j - .5) * 2.54, -T)):
                K.lehim_tht(y, .8, .32, 1.5, 0)
    y.kat(K.baslik(2, 2), tasi(61.5, 9.5, 0))
    # guc dugmesi, LED
    x, q = V.FIS['dugme'][:2]
    y.kutu((x + .3, q, .9), (1.9, 4.4, 1.7), 'sac', .1)
    y.kutu((x - 1.0, q, .9), (1.2, 2.2, 1.0), 'lcp_beyaz', .1)
    for yy, r in ((12.4, 'renk:.6,.04,.02,.2'), (14.2, 'renk:.10,.55,.08,.2')):
        y.kutu((.85, yy, .3), (1.4, .8, .55), 'lcp_beyaz', .05)
        y.kutu((.85, yy, .5), (.8, .6, .2), r, .04)
    # kucuk parcalar (temsili)
    r = random.Random(3)
    hz = {}
    for t, x, q, a in (V.kucukler() if kucuk else ()):
        sec = r.random()
        an = (t, sec < (.72 if t == '0402' else .9), sec < .3)
        if an not in hz:
            z = Y()
            if t in K.CHIP:
                L, W, H, e = K.CHIP[t]
                z.kat(K.seramik(t, renk='seramik_kahve' if an[2] else 'seramik_bej') if an[1] else K.direnc(t))
                for s in (-1, 1):
                    K.lehim_ped(z, s * (.5 if t == '0402' else .8), 0, .55 if t == '0402' else .8, W * 1.05, s * (L / 2 - e / 2), 0, e, W, H * .5, 3)
            elif t.startswith('bobin'):
                w = 3.0 if t == 'bobin' else 2.0
                z.prizma(dort(w, w, .3, 3), .05, w * .5, 'demir_tozu', .05, .15)
                for s in (-1, 1):
                    z.kutu((s * w / 2, 0, .2), (.2, w * .7, .35), 'kalay', .04)
            elif t == 'son':
                z.kat(K.qfn(2, 2, .75, (), None, [(s * .95, .75 - .5 * i, .3, .24) for s in (-1, 1) for i in range(4)]))
            elif t == 'sot':
                z.kat(K.marti('SOT-23-5'), dondur(90))
            else:
                z.kat(_xtal())
            hz[an] = z
        y.kat(hz[an], tasi(x, q, 0) @ dondur(a + (180 if r.random() < .5 else 0)))
    # microSD yuvasi + kart (altta)
    with y.it(tasi(0, 28.1, -T) @ dondur(180, 'X')):
        y.prizma(dort(14.2, 12.6, .4, 2, (7.6, 0)), 0, 1.45, 'sac', .05, .1)
        y.kutu((9.5, 0, 1.46), (5.0, 3.0, .06), 'delik', .02)
        y.prizma(dort(9.0, 11.0, .5, 2, (2.8, 0)), .45, 1.15, 'lcp_siyah', .05, .05)
        y.kutu((-1.3, 0, 1.25), (.7, 10.0, .3), 'lcp_siyah', .08)
    return y


def sogutucu(y):
    """Raspberry Pi Active Cooler: 63,5 x 42,5 x 13,7 mm; tek parca aluminyum taban + igne kanatlar, uflec. Kanat/uflec yeri foto ve kablo yonunden."""
    z0, z1 = 2.05, 4.3
    ds = [(.5, 7.3), (45.4, 7.3), (45.4, 17.3), (62.2, 17.3), (62.2, 43.2), (64.0, 43.2), (64.0, 49.6), (19.2, 49.6), (19.2, 34.6), (6.8, 34.6), (6.8, 12.8), (.5, 12.8)]
    y.prizma(yuvar(ds, [1.5, 1.5, .8, 1.5, .5, .5, 2, 1.5, .8, 1.5, .8, 1.5], 4), z0 + .5, z1, 'al', .15, .25)
    y.kutu((33.1, 22.8, z0 + .25), (15, 15, .5), 'silikon_ped', .05)
    for x, q in V.DELIK_SOG:                                      # yayli beyaz itme pimleri
        y.don([(1.4, -T - 1.6), (1.75, -T - .2), (1.35, -T), (1.35, z1), (1.35, 9.6), (2.9, 9.8), (2.9, 10.6), (2.5, 11.0), (0, 11.0)], 'naylon_beyaz', 24, M=tasi(x, q, 0))
        yol = [(x + 2.1 * math.cos(a), q + 2.1 * math.sin(a), z1 + .3 + 5.0 * i / 100) for i in range(101) for a in [2 * math.pi * i * 5 / 100]]
        y.tel(yol, .22, 'celik', 8)
    fx, fy = 46.9, 33.0
    def uygun(x, q):
        return 8.0 < x < 60 and 8.3 < q < 48.6 and not (abs(x - fx) < 16.8 and abs(q - fy) < 16.6) and not (x < 21 and q > 33) and not (x > 43.5 and q < 19)
    for i in range(9):                                            # dikdortgen igne kanatlar
        for j in range(12):
            x, q = 9.4 + 3.0 * i, 9.6 + 3.45 * j
            if uygun(x, q) and not (abs(x - 14.5) < 5.2 and abs(q - 27.0) < 4.6):
                y.prizma(dort(1.25, 2.3, .15, 1, (x, q)), z1 - .1, 12.6, 'al', 0, .15, konik=.08)
    y.prizma(dort(9.6, 8.6, .8, 3, (14.5, 27.0)), z1 - .1, z1 + .5, 'al', 0, .12)
    for j in range(4):                                            # amblem (ahududu), kazinmis
        for i in range((2, 3, 2, 1)[j]):
            y.don([(.62, z1 + .52), (0, z1 + .52)], 'renk:.16,.16,.17,.6', 14, M=tasi(14.5 + (i - ((2, 3, 2, 1)[j] - 1) / 2) * 1.45, 28.3 - j * 1.25, 0))
    for s in (-1, 1):
        y.prizma(yuvar([(14.5, 29.6), (14.5 + s * 2.2, 29.9), (14.5 + s * 1.6, 31.0)], .1), z1 + .5, z1 + .52, 'renk:.16,.16,.17,.6')
    # uflec: govde halkasi, kapak, gobek ve kanatlar
    with y.it(tasi(fx, fy, 0)):
        dis = dort(30, 30, 5.0, 6)
        y.canak(dis, z1 - .2, 12.9, 1.1, z1 + .8, 'pbt_siyah', b=.2)
        k = 48                                                    # kapak: ortasi O21 acik
        ic = daire(10.5, k)
        R = [(max(-14.6, min(14.6, p[0] * 9)), max(-14.6, min(14.6, p[1] * 9))) for p in ic]
        a = [y.nokta((q[0], q[1], 13.3), (0, 0, 1)) for q in R]
        b = [y.nokta((p[0], p[1], 13.3), (0, 0, 1)) for p in ic]
        c = [y.nokta((p[0], p[1], 13.3), (-p[2], -p[3], 0)) for p in ic]
        d = [y.nokta((p[0], p[1], 12.3), (-p[2], -p[3], 0)) for p in ic]
        y.bag(a, b, 'pbt_siyah')
        y.bag(c, d, 'pbt_siyah')
        a2 = [y.nokta((q[0], q[1], 13.3), (q[0] / 21, q[1] / 21, 0)) for q in R]
        b2 = [y.nokta((q[0], q[1], 12.5), (q[0] / 21, q[1] / 21, 0)) for q in R]
        y.bag(b2, a2, 'pbt_siyah')
        y.don([(7.4, z1 + 1), (7.4, 11.4), (7.0, 12.0), (0, 12.2)], 'pbt_siyah', 40)
        for i in range(31):
            y.prizma(yuvar(serit([(7.2, 0), (9.6, .5), (12.2, 2.2)], .35, 3), .03), z1 + 1.2, 11.6, 'pbt_siyah', 0, .05, M=dondur(360 / 31 * i))
        for a_ in (45, 165, 285):                                 # uc vida
            y.don([(1.25, 13.3), (1.25, 13.75), (1.0, 13.9), (.45, 13.9), (.45, 13.5), (0, 13.5)], 'celik', 18, M=dondur(a_) @ tasi(14.9 if a_ == 45 else 12.6, 0, 0))
    # kablo: kirmizi mavi siyah sari -> J17
    x1, q1 = V.FIS['fan'][:2]
    from .kablo import egri
    for i, r in enumerate(('.55,.02,.02', '.02,.08,.45', '.015,.015,.016', '.75,.50,.03')):
        o = (i - 1.5) * 1.0
        yol = egri([(61.4, 42.5 + o * .7, 8.0), (65.5, 43.4 + o * .8, 8.4), (67.6 + o * .15, 46.8 + o * .3, 8.6), (66.9, 51.0 + o, 8.2), (x1, q1 + o, 6.4), (x1, q1 + o, 5.0)], 7)
        y.tel(yol, .38, 'kablo:pvc:' + r, 10)
    y.kutu((x1, q1, 3.9), (2.0, 4.7, 2.7), 'lcp_beyaz', .15)
    return y


assert cer and YANK
