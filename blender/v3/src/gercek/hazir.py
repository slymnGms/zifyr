# -*- coding: utf-8 -*-
"""hazir.py - hazir moduller: ESP32-S3-DevKitC-1, Pololu 2866, GY-521, 5 V dusurucu, GNSS, kamera. Yerel mm, z = 0 modul kartinin ust yuzu. Yazi yalniz kaynagi olan."""
import math
from . import hazir_veri as H
from . import kilif as K
from .alet import Y, dort, daire, yuvar, iceri, tasi, dondur
from .kart import levha
from .soketler import usb_c_soket, klemens


def _levha(y, ad, V, maske, t=1.6, r=0.0, yuzey='altin'):
    dl = [(x, V['H'] - q, (1.0 if c < 2.2 else 1.3), True) for x, q, c, _k in V['tht']] + [(x, V['H'] - q, c - 1.4, True) for x, q, c in V.get('delik', ())]
    with y.it(tasi(0, V['H'], 0)):
        levha(y, V['W'], V['H'], dl, ('kart:%s_ust:%s:%s' % (ad, maske, yuzey), 'kart:%s_alt:%s:%s' % (ad, maske, yuzey)), t=t, r=r, kaplama=yuzey)


def _dizi(y, noktalar, ne):
    for x, q in noktalar:
        y.kat(ne, tasi(x, q, 0))


def esp_modul(y, W=18.0, L=25.5, kalkan=(15.8, 17.6), yazi=('ESP32-S3-WROOM-1',), h=3.1):
    """WROOM-1 / MINI-1: siyah tasiyici, baski anten, kalkan kutu. y yukari = anten."""
    y.prizma(dort(W, L, .1, 1), .05, .85, 'renk:.012,.012,.013,.5', .02, .02)
    ky = -L / 2 + .7 + kalkan[1] / 2
    y.prizma(dort(kalkan[0], kalkan[1], .5, 3, (0, ky)), .8, h, 'kalkan', 0, .22)
    y0, x0 = ky + kalkan[1] / 2 + 1.2, -W / 2 + 1.4                     # ters F anten: maske altinda bakir yol
    b = 'renk:.055,.048,.040,.42'
    ust = L / 2 - .6
    n = 6 if W > 17 else 5
    ad = (W - 3.2) / n
    for i in range(n):
        x = x0 + i * ad
        y.kutu((x, (y0 + ust) / 2, .855), (.5, ust - y0, .03), b, .004)
        y.kutu((x + ad / 2, ust if i % 2 == 0 else y0, .855), (ad + .5, .5, .03), b, .004)
    for i, t in enumerate(yazi):
        y.yazi(t, 1.05, 'renk:.14,.14,.14,.55', tasi(0, ky + kalkan[1] * .26 - 2.4 * i, h), en=kalkan[0] * .82)


def devkit(y):
    """ESP32-S3-DevKitC-1 (v1.1 olcu cizimi); USB kenari y = 0."""
    _levha(y, 'devkit', H.DEVKIT, 'siyah')
    with y.it(tasi(12.7, 62.74 + 6.3 - 12.75, 0)):
        esp_modul(y, yazi=('ESPRESSIF', 'ESP32-S3-WROOM-1'))
        for i in range(14):
            for s in (-1, 1):
                K.lehim_ped(y, s * 9.2, -12.0 + 1.27 * i, 1.0, .85, s * 8.9, -12.0 + 1.27 * i, .5, .8, .6, 3)
    for x in (6.0, 19.3):
        y.kat(usb_c_soket(), tasi(x, 0, 1.62) @ dondur(180))
    for x in (7.5, 17.6):                                            # BOOT / RST dugmeleri
        y.prizma(dort(4.2, 3.2, .3, 2, (x, 14)), .05, 1.7, 'sac', .05, .1)
        y.don([(.95, 1.7), (.95, 2.3), (.8, 2.45), (0, 2.45)], 'pbt_siyah', 20, M=tasi(x, 14, 0))
        for s in (-1, 1):
            y.kutu((x + s * 2.6, 14, .12), (1.1, .9, .2), 'kalay', .03)
    y.prizma(dort(5, 5, .3, 2, (7.5, 29)), .05, 1.5, 'lcp_beyaz', .05, .1)      # RGB LED
    y.don([(2.0, 1.51), (1.9, 1.42), (0, 1.40)], 'opal', 24, M=tasi(7.5, 29, 0))
    y.kat(K.qfn(4, 4, .85, (), None, [(s * 1.9, -1.5 + .5 * i, .3, .22) for s in (-1, 1) for i in range(7)]), tasi(13.6, 20.4, 0))
    y.kat(K.marti('SOT-23-5'), tasi(13.6, 36, 0))
    for i in range(6):
        for q, rn in ((25.5, 0), (32.8, 1)):
            if not (q > 30 and 5 < 9 + 1.6 * i < 10.6):
                y.kat(K.direnc('0402', '') if (i + rn) % 2 else K.seramik('0402'), tasi(9.0 + 1.6 * i, q, 0) @ dondur(90))
    for x in (1.27, 24.13):                                          # altta igne sirasi + siyah gövde
        with y.it(tasi(x, 8.0 + 2.54 * 10.5, -1.6) @ dondur(180, 'X') @ dondur(90)):
            y.kat(K.baslik(22, 1, ust=2.2))
        for i in range(22):
            with y.it(tasi(x, 8.0 + 2.54 * i, 0)):
                K.lehim_tht(y, .85, .32, 1.2, 0, 1, k=12)


def pololu(y):
    """Pololu D24V90F5 (2866): yesil kart, iki elektrolitik, kalkanli bobin."""
    _levha(y, 'pololu', H.POL, 'yesil')
    y.prizma(dort(10.4, 10.0, .6, 3, (20.3, 10.6)), .1, 5.0, 'demir_tozu', .1, .3)
    for x, q in ((10.0, 11.4), (31.4, 8.2)):
        y.kat(K.elko_smd(6.3, 5.9, ()), tasi(x, q, 0) @ dondur(90))
    y.kat(K.son5x6(), tasi(27.4, 15.9, 0))
    y.kat(K.qfn(4, 4, .9, (), None, [(s * 1.9, -1.2 + .6 * i, .3, .25) for s in (-1, 1) for i in range(5)]), tasi(33.5, 16.0, 0) @ dondur(90))
    for i in range(5):
        for q in (3.4, 5.2):
            y.kat(K.seramik('0805') if q < 4 and i > 2 else (K.seramik('0603') if i % 2 else K.direnc('0603')), tasi(6 + 2.2 * i + .3, q, 0) @ dondur(90)) if q < 4 else None
    for i in range(6):
        with y.it(tasi(1.5, 16.5 - 2.54 * i, 0)):
            K.lehim_tht(y, .95, .32, 1.6, 0, 1, k=14)


def gy521(y):
    _levha(y, 'gy521', H.GY, 'mavi')
    y.kat(K.qfn(4, 4, .9, (), None, [(s * 1.9, -1.25 + .5 * i, .3, .24) for s in (-1, 1) for i in range(6)]), tasi(11.6, 9.0, 0))      # yonga yazisi: modulde dogrulanamadi
    y.kat(K.marti('SOT-23-5'), tasi(5.6, 8.6, 0) @ dondur(90))
    for i in range(4):
        y.kat(K.seramik('0603') if i % 2 else K.direnc('0603'), tasi(8.5 + 2.0 * i - .8, 13.9, 0) @ dondur(90))
    for i in range(8):
        with y.it(tasi(1.6 + 2.54 * i, 1.4, 0)):
            K.lehim_tht(y, .85, .32, 1.4, 0, 1, k=14)


def hcw(y, klemensler):
    """5 V dusurucu (63 x 27 mm, HCW-P715 adayi): genel gorunum; gercek modul gorulmedi, yazisiz."""
    _levha(y, 'hcw', H.HCW, 'mavi')
    y.prizma(dort(13, 13, .8, 3, (13.5, 35.5)), .1, 9.0, 'demir_tozu', .1, .4)
    for x, q in ((10.5, 8.8), (7.2, 48.4)):
        y.kat(K.elko_smd(8.0, 9.5, ()), tasi(x, q - 1, 0) @ dondur(90))
    with y.it(tasi(10.5, 19.6, 0)):                                      # TO-263 guc yongasi
        y.prizma(dort(10, 9, .2, 1, (0, .8)), .1, 4.4, 'epoksi', .05, .1, konik=.2)
        y.kutu((0, 6.0, .65), (9.6, 2.2, 1.2), 'kalay', .1)
        for i in range(5):
            y.kutu(((i - 2) * 1.7, -5.3, .3), (.8, 3.4, .5), 'kalay', .08)
    for i in range(3):
        y.kat(K.seramik('0805') if i % 2 else K.direnc('0805'), tasi(18.4 + 2.4 * i, 25.5, 0) @ dondur(90))
    for x in klemensler:
        y.kat(klemens(2, 5.0, L=8.2, H=9.4), tasi(x, 63.0, 0))


def gps(y, W, Hh):
    """GNSS karti + seramik yama anten (18 x 18 mm, modeldeki olcu)."""
    _levha(y, 'gps', H.GPS, 'mavi')
    c = (W / 2, Hh / 2)
    y.prizma(dort(18, 18, .6, 3, c), .1, 3.9, 'renk:.42,.30,.18,.5', .1, .15)
    y.prizma(yuvar([(c[0] - 6.4, c[1] - 6.4), (c[0] + 6.4, c[1] - 6.4), (c[0] + 6.4, c[1] + 5.0), (c[0] + 5.0, c[1] + 6.4), (c[0] - 6.4, c[1] + 6.4)], .3), 3.9, 3.96, 'al_parlak', 0, .02)
    y.don([(1.3, 3.95), (1.2, 4.12), (.6, 4.3), (0, 4.35)], 'lehim', 20, M=tasi(c[0] + 1.4, c[1] + .8, 0))
    for i in range(5):
        y.kat(K.seramik('0603') if i % 2 else K.direnc('0603'), tasi(6 + 1.9 * i, 27.3, 0) @ dondur(90)) if i < 3 else None


def kamera(y, boy=16.0, r=((4.1, 7.3, 5.6), (7.3, 12.3, 6.2), (0, 4.1, 7.0))):
    """Waveshare OV4689 USB Camera (A): z = 0 kartin on yuzu, mercek +z. r: modeldeki kademeler (mercek ucundan uzaklik, yaricap)."""
    with y.it(tasi(-12.5, -12.5, 0)):
        _levha(y, 'kam', H.KAM, 'yesil')
    y.prizma(dort(15.3, 15.3, .8, 3), .05, 3.7, 'lcp_siyah', .1, .2)
    for s in (-1, 1):
        y.don([(2.2, .05), (2.2, 2.0), (0, 2.0)], 'lcp_siyah', 20, M=tasi(s * 8.0, 0, 0))
        y.don([(1.0, 2.0), (1.0, 2.5), (.8, 2.7), (.3, 2.7), (.3, 2.3), (0, 2.3)], 'celik', 16, M=tasi(s * 8.0, 0, 0))
    z = lambda d: boy - d
    y.don([(6.2, 3.6), (6.2, z(7.3))], 'lcp_siyah', 48)
    for i in range(9):                                                   # M12 dis izi
        y.don([(5.62, z(7.3) + i * .35), (5.85, z(7.3) + i * .35 + .17), (5.62, z(7.3) + i * .35 + .35)], 'celik_siyah', 48, keskin=10)
    y.don([(6.2, z(7.3)), (5.6, z(7.3)), (5.6, z(4.1)), (6.9, z(4.1)), (7.0, z(4.0)), (7.0, z(.35)), (6.7, z(0)), (5.4, z(0)), (4.9, z(.8)), (4.3, z(.9)), (4.0, z(1.5))], 'celik_siyah', 56)
    n = 9
    y.don([(4.1 * math.cos(math.pi / 2 * i / n), z(1.5) + 1.25 * math.sin(math.pi / 2 * i / n)) for i in range(n + 1)], 'cam_mercek', 48, keskin=60)
    y.don([(1.9, z(1.5) + 1.27 * .9), (0, z(.2))], 'cam_mercek', 24)
    for i in range(10):
        y.kat(K.seramik('0402') if i % 3 else K.direnc('0402'), tasi(-7 + 1.5 * i, 9.1, 0) @ dondur(90))
    for sx in (-1, 1):
        for sy in (-1, 1):
            y.don([(1.9, 0), (1.9, .9), (1.5, 1.4), (.6, 1.4), (.6, .8), (0, .8)], 'celik', 24, M=tasi(sx * 10.5, sy * 10.5, 0))
    y.prizma(dort(25, 25, 1.2, 4), -6.1, -1.6, 'lcp_siyah', .5, .05)        # arka kapak: vidalar bunun icinden gecer (elektronik.KAM)
    for sx in (-1, 1):
        for sy in (-1, 1):
            y.don([(1.15, -6.12), (0, -6.12)], 'delik', 20, M=tasi(sx * 10.5, sy * 10.5, 0))


assert daire and iceri and Y and _dizi
