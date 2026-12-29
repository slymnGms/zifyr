#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
kart_ciz.py - KiCad cizimi OLMAYAN kartlarin katman dokusu (R bakir, G maske acikligi, B baski, A pasta). Sistem python3 + Pillow.
    python3 src/gercek/kart_ciz.py pi5 | yan | hava | port | kaput | moduller | hepsi
Pedler, delikler ve yazilar yerlesim verisinden; IC YOLLAR TEMSILIDIR (modul kartlarinin PCB'si henuz cizilmedi, Pi'nin yollari yayimlanmiyor; GUC KARTI, ANA KART, ZONE_F ve ZONE_R gercek PCB'den gelir: kicad_cikar.py).
"""
import heapq
import math
import os
import random
import sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DOKU = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'doku')
YON = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]


class Kart:
    """y YUKARI (parca cercevesi); goruntu satiri H - y."""

    def __init__(s, W, H, ppm=36, izgara=.25):
        s.W, s.H, s.k, s.g = W, H, ppm, izgara
        b = (int(W * ppm), int(H * ppm))
        s.yol, s.ped, s.maske, s.baski, s.past = (Image.new('L', b, 0) for _ in range(5))
        s.dy, s.dp, s.dm, s.db, s.dq = (ImageDraw.Draw(i) for i in (s.yol, s.ped, s.maske, s.baski, s.past))
        s.nx, s.ny = int(W / izgara) + 1, int(H / izgara) + 1
        s.dolu = bytearray(s.nx * s.ny)
        s.via = []

    def P(s, x, y):
        return x * s.k, (s.H - y) * s.k

    def _dort(s, d, x, y, w, h, r, renk=255):
        a, b = s.P(x - w / 2, y + h / 2)
        c, e = s.P(x + w / 2, y - h / 2)
        d.rounded_rectangle([a, b, c, e], r * s.k, fill=renk)

    def kapat(s, x, y, w, h, pay=.2):
        g = s.g
        for j in range(max(0, int((y - h / 2 - pay) / g)), min(s.ny, int((y + h / 2 + pay) / g) + 2)):
            for i in range(max(0, int((x - w / 2 - pay) / g)), min(s.nx, int((x + w / 2 + pay) / g) + 2)):
                s.dolu[j * s.nx + i] = 1

    def smd(s, x, y, w, h, pasta=True):
        s._dort(s.dp, x, y, w, h, min(w, h) * .2)
        s._dort(s.dm, x, y, w + .08, h + .08, min(w, h) * .2)
        if pasta:
            s._dort(s.dq, x, y, w * .9, h * .9, min(w, h) * .2)
        s.kapat(x, y, w, h)

    def tht(s, x, y, cap, kare=False):
        s._dort(s.dp, x, y, cap, cap, .1 if kare else cap / 2)
        s._dort(s.dm, x, y, cap + .1, cap + .1, .1 if kare else cap / 2)
        s.kapat(x, y, cap, cap)

    def gecis(s, x, y, r=.25):
        s.via.append((x, y))
        a, b = s.P(x, y)
        q = r * s.k
        s.dy.ellipse([a - q, b - q, a + q, b + q], fill=255)

    def metin(s, t, x, y, boy, aci=0, hiza='mm'):
        f = ImageFont.load_default(boy * s.k * 1.38)
        x0, y0, x1, y1 = f.getbbox(t)
        im = Image.new('L', (x1 - x0 + 4, y1 - y0 + 4), 0)
        ImageDraw.Draw(im).text((2 - x0, 2 - y0), t, font=f, fill=255)
        im = im.rotate(aci, expand=True, resample=Image.BICUBIC)
        a, b = s.P(x, y)
        kx = {'l': 0, 'm': .5, 'r': 1}[hiza[0]]
        s.baski.paste(255, (int(a - im.width * kx), int(b - im.height / 2)), im)

    def cizgi(s, pts, w=.12):
        s.db.line([s.P(*p) for p in pts], fill=255, width=max(1, int(w * s.k)), joint='curve')

    def cerceve(s, x, y, w, h, g=.12):
        s.cizgi([(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2), (x - w / 2, y - h / 2)], g)

    def rota(s, a, b, w=.15, sinir=26000):
        """45 derece kurallı A*; bulamazsa False."""
        g, nx = s.g, s.nx
        A, B = [(int(round(p[0] / g)), int(round(p[1] / g))) for p in (a, b)]
        h = lambda i, j: max(abs(i - B[0]), abs(j - B[1])) + .414 * min(abs(i - B[0]), abs(j - B[1]))
        ac = [(h(*A), 0.0, A, None, None)]
        gel = {}
        while ac and len(gel) < sinir:
            _f, c, n, o_, yon = heapq.heappop(ac)
            if n in gel:
                continue
            gel[n] = o_
            if n == B:
                yo = [n]
                while gel[yo[-1]] is not None:
                    yo.append(gel[yo[-1]])
                for i, j in yo:
                    for di in (-1, 0, 1):
                        for dj in (-1, 0, 1):
                            if 0 <= i + di < nx and 0 <= j + dj < s.ny and (di == 0 or dj == 0):
                                s.dolu[(j + dj) * nx + i + di] = 1
                s.dy.line([s.P(i * g, j * g) for i, j in yo], fill=255, width=max(2, int(w * s.k)), joint='curve')
                return True
            for k, (dx, dy, m) in enumerate(YON):
                i, j = n[0] + dx, n[1] + dy
                if not (2 <= i < nx - 2 and 2 <= j < s.ny - 2) or (i, j) in gel:
                    continue
                if s.dolu[j * nx + i] and abs(i - A[0]) + abs(j - A[1]) > 6 and abs(i - B[0]) + abs(j - B[1]) > 6:
                    continue
                cc = c + m + (0 if yon in (None, k) else .6)
                heapq.heappush(ac, (cc + h(i, j), cc, (i, j), n, k))
        return False

    def dik_via(s, n, r):
        """Bos dokum alanlarina toprak gecisleri."""
        for _ in range(n):
            x, y = r.uniform(1, s.W - 1), r.uniform(1, s.H - 1)
            if not s.dolu[int(y / s.g) * s.nx + int(x / s.g)]:
                s.gecis(x, y, .22)
                s.kapat(x, y, .3, .3)

    def yaz(s, ad, dokum=True, bosluk=.2):
        iz = ImageChops.lighter(s.yol, s.ped)
        if dokum:                                             # toprak dokumu: yollardan ve pedlerden 0,2 mm uzak
            q = int(bosluk * s.k)
            dis = iz
            for _ in range(max(1, q // 2)):
                dis = dis.filter(ImageFilter.MaxFilter(5))
            do = ImageChops.invert(dis.point(lambda v: 255 if v > 100 else 0))
            ke = Image.new('L', do.size, 0)
            m = int(.4 * s.k)
            if getattr(s, 'dis', None):
                ImageDraw.Draw(ke).polygon([s.P(*p) for p in s.dis], fill=255)
                ImageDraw.Draw(ke).line([s.P(*p) for p in s.dis + s.dis[:2]], fill=0, width=2 * m)
            else:
                ImageDraw.Draw(ke).rectangle([m, m, do.width - m, do.height - m], fill=255)
            iz = ImageChops.lighter(iz, ImageChops.multiply(do, ke))
        d = ImageDraw.Draw(iz)
        for x, y in s.via:
            a, b = s.P(x, y)
            r = .14 * s.k
            d.ellipse([a - r, b - r, a + r, b + r], fill=110)
        yol = os.path.join(DOKU, ad + '.png')
        Image.merge('RGBA', (iz, s.maske, s.baski, s.past)).save(yol, optimize=True)
        print(ad, iz.size, os.path.getsize(yol) // 1024, 'KB')


UC = {'0402': (.5, .55, .6), '0603': (.8, .8, .9), '0805': (.95, 1.0, 1.3)}      # ped merkezi, en, boy


def kucuk_ped(k, tur, x, y, a):
    """Doner: iki ucun yeri."""
    c, w, h = UC[tur]
    dx, dy = (c, 0) if a % 180 == 0 else (0, c)
    if a % 180:
        w, h = h, w
    for s in (-1, 1):
        k.smd(x + s * dx, y + s * dy, w, h)
    return [(x - dx, y - dy), (x + dx, y + dy)]


def pi5():
    import pi5_veri as V
    r = random.Random(7)
    for yuz in ('ust', 'alt'):
        k = Kart(V.W, V.H)
        for x, y in V.DELIK:
            k.tht(x, y, 6.0)
        for x, y in V.DELIK_SOG:
            k.kapat(x, y, 4, 4)
        for i in range(20):
            for j in range(2):
                k.tht(32.5 - 24.13 + 2.54 * i, 52.5 + (j - .5) * 2.54, 1.6, i == 0 and j == 0)
        for i in range(2):
            for j in range(2):
                k.tht(61.5 + (i - .5) * 2.54, 9.5 + (j - .5) * 2.54, 1.6)
        uc = []
        if yuz == 'ust':
            for n, (x, y, w, h, _z) in V.CIP.items():
                if n in ('pmic',):
                    for i in range(10):
                        for s in (-1, 1):
                            for a, b, c, d in ((x + s * w / 2, y - 2 + i * .45, .8, .25), (x - 2 + i * .45, y + s * h / 2, .25, .8)):
                                k.smd(a, b, c, d)
                                uc.append((a + (s * .7 if c > d else 0), b + (s * .7 if d > c else 0)))
                k.kapat(x, y, w if n != 'phy' else 8, h if n != 'phy' else 8, .1)
                m = int(w / .8)
                for i in range(m):
                    for s in (-1, 1):
                        uc.append((x - w / 2 + (i + .5) * w / m, y + s * (h / 2 + .45)))
                        uc.append((x + s * (w / 2 + .45), y - h / 2 + (i + .5) * h / m))
            for t, x, y, a in V.kucukler():
                if t in UC:
                    uc += kucuk_ped(k, t, x, y, a)
                else:
                    w = {'bobin': 2.8, 'bobin2': 1.9, 'son': 2, 'sot': 2.2, 'xtal': 2.2}[t]
                    k.smd(x - w * .38, y, w * .3, w * .8)
                    k.smd(x + w * .38, y, w * .3, w * .8)
            for n, (x, y, w, h) in V.FIS.items():
                if n in ('gpio', 'poe'):
                    continue
                k.kapat(x, y, w, h, .1)
            for n in ('cam1', 'cam0'):
                x, y = V.FIS[n][:2]
                for i in range(22):
                    k.smd(x + 1.9, y - 5.25 + .5 * i, 1.0, .28)
                    uc.append((x + 2.7, y - 5.25 + .5 * i))
            x, y = V.FIS['pcie'][:2]
            for i in range(16):
                k.smd(x + 1.9, y - 3.75 + .5 * i, 1.0, .28)
                uc.append((x + 2.8, y - 3.75 + .5 * i))
            for t, x, y, b, a in V.YAZI:
                k.metin(t, x, y, b, a)
                w = len(t) * b * .7
                k.kapat(x, y, b if a else w, w if a else b, -.1)
            for t, y in V.BELLEK:
                k.metin(t, 44.8, y, .75, 0, 'lm')
                k.cerceve(43.7, y, .9, .8, .08)
            for n in ('soc', 'ram', 'rp1', 'pmic'):
                x, y, w, h, _z = V.CIP[n]
                for a in (-1, 1):
                    for b in (-1, 1):
                        X, Yy = x + a * (w / 2 + .3), y + b * (h / 2 + .3)
                        k.cizgi([(X - a * 1.0, Yy), (X, Yy), (X, Yy - b * 1.0)])
            for i in range(3):                                # ahududu: kucuk amblem
                for j in range(3 - (i == 2)):
                    a, b = k.P(16.0 + j * .62 + (i == 2) * .31, 33.5 - i * .6)
                    k.db.ellipse([a - 11, b - 11, a + 11, b + 11], outline=255, width=4)
            k.db.polygon([k.P(16.6, 34.0), k.P(15.8, 35.0), k.P(16.5, 34.8), k.P(16.9, 35.0)], fill=255)
        else:
            for _ in range(110):
                x, y = r.uniform(18, 66), r.uniform(4, 47)
                if not k.dolu[int(y / k.g) * k.nx + int(x / k.g)]:
                    uc += kucuk_ped(k, '0402', x, y, r.choice((0, 90)))
            k.metin('Raspberry Pi 5', 44, 24, 2.2, 180)
            for i in range(9):
                k.smd(4.0 + 1.1 * i * .8, 38.5 - i * 1.1 if False else 34 - i * 1.1, 1.2, .6)
        r.shuffle(uc)
        ok = 0
        kal = list(uc)
        while len(kal) > 1:
            a = kal.pop()
            adt = sorted(range(len(kal)), key=lambda i: math.dist(a, kal[i]))
            adt = [i for i in adt if 3 < math.dist(a, kal[i]) < 22][:3]
            if not adt:
                continue
            i = r.choice(adt)
            b = kal.pop(i)
            if k.rota(a, b, .13, 5000):
                ok += 1
                for q in (a, b):
                    if r.random() < .4:
                        k.gecis(*q, .22)
        k.dik_via(260, r)
        print('pi5', yuz, 'yol', ok, '/', len(uc) // 2)
        k.yaz('pi5_' + yuz)



# ================================================================ devre listesinden kart (ANA KART, bolge ve modul kartlari)
import json                                                       # noqa: E402
ELK = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(DOKU))), 'elektrik')      # zifyr/elektrik
# iki uclular: ped merkezi, en, boy ; dis olcu (en, boy)
IKI = {'0402': (.5, .55, .6, 1.9, 1.0), '0603': (.8, .8, .9, 2.5, 1.2), '0805': (.95, 1.0, 1.3, 3.0, 1.7), '1206': (1.5, 1.1, 1.8, 4.3, 2.1), '1210': (1.5, 1.15, 2.6, 4.3, 3.0), '1812': (2.1, 1.2, 3.3, 5.6, 3.8),
       '2410': (2.6, 2.0, 2.9, 7.5, 3.4), 'SMA': (2.0, 2.3, 1.7, 6.4, 3.0), 'SMB': (2.2, 2.2, 2.3, 6.8, 4.2), '7343': (3.1, 2.4, 2.6, 8.7, 4.6), 'XAL7070': (2.41, 1.9, 6.4, 7.9, 7.6), 'BOBIN4': (1.5, 1.0, 3.4, 4.4, 4.2), 'ELKO8': (3.1, 3.4, 1.6, 9.9, 8.7), 'ELKO6': (2.5, 3.0, 1.6, 8.0, 7.0), 'ELKO10': (4.0, 4.0, 2.5, 12.1, 10.4)}
MRT = {'SOT-23': (2.4, .95, 3, 3.1, 3.2), 'SOT-23-6': (2.8, .95, 6, 3.6, 3.2), 'SOIC-8': (6.0, 1.27, 8, 6.8, 5.2), 'TSSOP-14': (6.4, .65, 14, 7.2, 5.3), 'SSOP-8': (4.0, .65, 8, 4.8, 3.2)}
TUR = {'WSON-8 2x2': 'DSG', 'WSON-6 2x2': 'DSG', 'VQFN-HR-16': 'HR16', '4x4 bobin': 'BOBIN4', 'D8 SMD': 'ELKO8', 'D6,3 SMD': 'ELKO6', 'D10 SMD': 'ELKO10', 'ESP32-S3-MINI-1': 'MINI1', 'D8x11.5': 'ELKO_TH', 'POL2866': 'POL', 'GY521': 'GY521',
       'KEY3568': 'BICAK', 'telli': 'TELLI', 'TestPad': 'TP', '2020': 'WS2020', 'SSW 2x6': 'SOK2X6',
       'C0603': '0603', 'R0603': '0603', 'LED0603': '0603', 'C0805': '0805', '7343-31': '7343'}


def pedler(t):
    """[(pin, x, y, w, h, delik)] ; parca yereli, 0 derece."""
    if t in IKI:
        c, w, h = IKI[t][:3]
        return [('1', -c, 0, w, h, 0), ('2', c, 0, w, h, 0)]
    if t in ('SOD-323', 'SOD-523'):
        c, w, h = {'SOD-323': (1.05, .6, .45), 'SOD-523': (.7, .6, .7)}[t]
        return [('1', -c, 0, w, h, 0), ('2', c, 0, w, h, 0)]
    if t == 'SC-70-5':
        return [(str(i + 1), -.838, .65 - .65 * i, 1.025, .35, 0) for i in range(3)] + [('4', .838, -.65, 1.025, .35, 0), ('5', .838, .65, 1.025, .35, 0)]
    if t == 'PH-5':                                              # JST B5B-PH-K, dik: bacaklarin ortasina gore
        return [(str(i + 1), -4 + 2.0 * i, 0, 1.2, 1.75, .75) for i in range(5)]
    if t in MRT:
        sp, ad, n = MRT[t][:3]
        w, h = .95, min(ad * .6, .9)
        x = sp / 2 - .2
        if n == 3:
            return [('1', -x, .95, w, .7, 0), ('2', -x, -.95, w, .7, 0), ('3', x, 0, w, .7, 0)]
        m = n // 2
        sol = [(str(i + 1), -x, ad * ((m - 1) / 2 - i), w, h, 0) for i in range(m)]
        return sol + [(str(m + i + 1), x, -ad * ((m - 1) / 2 - i), w, h, 0) for i in range(m)]
    if t == 'DSG':
        return [(str(i + 1), -.95, .75 - .5 * i, .5, .26, 0) for i in range(4)] + [(str(8 - i), .95, .75 - .5 * i, .5, .26, 0) for i in range(4)] + [('9', 0, 0, .9, 1.6, 0)]
    if t == 'HR16':
        return [(str(i + 1), -1.6, 1.5 - .5 * i, .6, .26, 0) for i in range(7)] + [(str(i + 8), -1.0 + .5 * i, -1.9, .26, .5, 0) for i in range(4)] + [('12', .6, -.9, 1.6, .8, 0), ('13', .6, .3, 1.6, .8, 0)] + [(str(14 + i), 0.2 + .5 * i, 1.9, .26, .5, 0) for i in range(3)]
    if t == 'MINI1':                                             # ESP32-S3-MINI-1 15,4 x 20,5: 0,85 adim cevre pedleri (alt 15, yanlar 15)
        r = [(str(1 + i), -7.0, 3.2 - .85 * i, .8, .4, 0) for i in range(15)] + [(str(16 + i), -5.95 + .85 * i, -9.55, .4, .8, 0) for i in range(15)]
        return r + [(str(31 + i), 7.0, -8.7 + .85 * i, .8, .4, 0) for i in range(15)]
    if t == 'ELKO_TH':
        return [('1', -1.75, 0, 1.6, 1.6, .8), ('2', 1.75, 0, 1.6, 1.6, .8)]
    if t == 'POL':                                               # Pololu 2866: 6 delikli kenar
        return [(str(i + 1), -18.8, 6.35 - 2.54 * i, 1.8, 1.8, 1.0) for i in range(6)]
    if t == 'GY521':
        return [(str(i + 1), -8.89 + 2.54 * i, -6.6, 1.7, 1.7, 1.0) for i in range(8)]
    if t == 'BICAK':
        return [(str(1 + (s > 0)), s * 4.96, q, 2.8, 2.8, 1.78) for s in (-1, 1) for q in (1.7, -1.7)]      # Keystone 3568, KiCad kilifi
    if t == 'TELLI':
        return [('1', -1.27, 0, 1.5, 1.5, .8), ('2', 1.27, 0, 1.5, 1.5, .8)]
    if t == 'TP':
        return [('1', 0, 0, 1.5, 1.5, 0)]
    if t == 'SOK2X6':                                            # 2,54 mm disi baslik, KiCad kilifinin sirasi
        return [(str(i + 1), 1.27 - 2.54 * (i % 2), 6.35 - 2.54 * (i // 2), 1.7, 1.7, 1.0) for i in range(12)]
    if t == 'WS2020':
        return [('1', .9, .55, .6, .6, 0), ('2', .9, -.55, .6, .6, 0), ('3', -.9, -.55, .6, .6, 0), ('4', -.9, .55, .6, .6, 0)]
    raise KeyError(t)


def dis_olcu(t):
    if t in IKI:
        return IKI[t][3:]
    if t in MRT:
        return MRT[t][3:]
    return {'DSG': (2.8, 2.5), 'HR16': (4.4, 4.8), 'MINI1': (15.8, 20.9), 'ELKO_TH': (8.6, 8.6), 'POL': (40.6, 20.3), 'GY521': (21, 16), 'BICAK': (20, 8), 'TELLI': (5, 3), 'TP': (1.7, 1.7), 'WS2020': (2.6, 2.3)}[t]


def dondur(x, y, a):
    c, s = round(math.cos(math.radians(a)), 9), round(math.sin(math.radians(a)), 9)
    return x * c - y * s, x * s + y * c


def soket_pinleri(sk):
    """Soket pinlerinin karta indigi noktalar (kart yereli x, y) ve yuz. soketler.baslik_soket ile ayni kural."""
    t = sk['tip']
    a = t[:2]
    if t == 'nokta':
        return [tuple(sk['p'][:2])], 'ust', None
    if a not in ('xh', 'ph', 'vh', 'sh', 'mf', 'nf'):
        return [], 'ust', None
    ad, ig = {'xh': (2.5, .64), 'ph': (2.0, .5), 'vh': (3.96, 1.14), 'sh': (1.0, .3), 'mf': (3.0, .64), 'nf': (2.5, .6)}[a]
    n = int(''.join(c for c in t[2:] if c.isdigit()))
    cift = a == 'mf' or t[-1] in 'de'
    m, sr = (n // 2, 2) if cift else (n, 1)
    A, U = sk['a'], sk['u']
    Xv = [A[1] * U[2] - A[2] * U[1], A[2] * U[0] - A[0] * U[2], A[0] * U[1] - A[1] * U[0]]
    w, d, h = sk['sok']
    dik = abs(A[2]) > .7
    out = []
    for j in range(sr):
        for i in range(m):
            x, z = (i - (m - 1) / 2) * ad, (j - (sr - 1) / 2) * (3.0 if a == 'mf' else 2.5)
            q = (0.0, z) if dik else (-d + 1.2 + (ad * j if sr > 1 else 0), 0.0)
            if not dik and abs(Xv[2]) > .7:                     # govde yan yatik (pin sirasi karta dik): ayaklar agiz ekseninde siralanir
                q = (-d + 1.2 + ad * i, 0.0)
            out.append(tuple(sk['p'][k] + Xv[k] * x + A[k] * q[0] + U[k] * q[1] for k in (0, 1)))
    # govdenin kart ustundeki izi
    ks = [[sk['p'][k] + Xv[k] * sx * w / 2 + (U[k] * sz * h / 2 if dik else A[k] * yy) for k in (0, 1)] for sx in (-1, 1) for sz, yy in ((-1, -d), (1, 0))]
    iz = (min(p[0] for p in ks), min(p[1] for p in ks), max(p[0] for p in ks), max(p[1] for p in ks))
    return out, ('alt' if sk['p'][2] < -.8 else 'ust'), iz


# ---------------------------------------------------------------- Zifyr tarzi: kirik kenar, hiz cizgileri, altin imza (yalniz kendi kartlarimiz)
HARF = {'Z': [[(0, 1), (.78, 1), (0, 0), (.78, 0)]], 'I': [[(.1, 0), (.1, 1)]], 'F': [[(0, 0), (0, 1), (.7, 1)], [(0, .52), (.55, .52)]],
        'Y': [[(0, 1), (.4, .5), (.8, 1)], [(.4, .5), (.4, 0)]], 'R': [[(0, 0), (0, 1), (.58, 1), (.75, .82), (.75, .66), (.58, .48), (0, .48)], [(.34, .48), (.76, 0)]]}


def imza(k, cx, cy, h, dik=False, ayna=False):
    """ZIFYR yazisi: maske acikligindan gorunen altin kapli bakir. h: harf boyu mm."""
    en = {'Z': 1.12, 'I': .52, 'F': 1.02, 'Y': 1.12, 'R': 1.0}
    top = sum(en[c] for c in 'ZIFYR') - .24
    x0 = -top / 2

    def yer(x, y):
        x += (y - .5) * .22
        x, y = (-x if ayna else x) * h, (y - .5) * h
        return k.P(cx - y, cy + x) if dik else k.P(cx + x, cy + y)
    for c in 'ZIFYR':
        for yol in HARF[c]:
            q = [yer(x0 + a, b) for a, b in yol]
            for d in (k.dp, k.dm):
                d.line(q, fill=255, width=max(2, int(.17 * h * k.k)), joint='curve')
        x0 += en[c]
    for i in range(3):                                           # sagda incelen uc hiz cizgisi (harflerden belirgin egik)
        a, w = top / 2 + .42 + .40 * i, .26 - .07 * i
        q = [yer(a + u, v) for u, v in ((-w / 2, .0), (w / 2, .0), (w / 2 + .42, .72), (-w / 2 + .42, .72))]
        for d in (k.dp, k.dm):
            d.polygon(q, fill=255)
    return (top + 2.9) * h


def bos_yer(d, g, W, H, oran, hs):
    """En buyuk harf boyu icin bos dikdortgen: (cx, cy, h, dik)."""
    ny, nx = len(d), len(d[0])
    T = [[0] * (nx + 1)]
    for j in range(ny):
        a, t = [0], 0
        for i in range(nx):
            t += d[j][i]
            a.append(T[-1][i + 1] + t)
        T.append(a)
    for h in hs:
        for dik in (False, True):
            w2, h2 = ((h * 1.5, h * oran) if dik else (h * oran, h * 1.5))
            a, b = int(w2 / g) + 1, int(h2 / g) + 1
            en = None
            for j in range(int(1.6 / g), ny - b - int(1.6 / g), 2):
                for i in range(int(1.6 / g), nx - a - int(1.6 / g), 2):
                    if T[j + b][i + a] - T[j][i + a] - T[j + b][i] + T[j][i] == 0:
                        m = abs((i + a / 2) * g - W / 2) + abs((j + b / 2) * g - H / 2)
                        if en is None or m < en[0]:
                            en = (m, (i + a / 2) * g, (j + b / 2) * g, h, dik)
            if en:
                return en[1:]
    return None


def kenar(dolu, g, W, H, delik):
    """Dis olcu icinde kalan kirik kenar: pahli koseler + bos kenarlarda sig, 45 derece girintiler."""
    ny, nx = len(dolu['ust']), len(dolu['ust'][0])
    var = lambda i, j: any(dolu[z][min(ny - 1, max(0, j))][min(nx - 1, max(0, i))] for z in dolu)
    c = 2.2
    for x, y, d in delik:
        m = min(x, W - x) + min(y, H - y)
        c = min(c, max(.6, m - (d / 2 + 1.35) * 1.414)) if m < 14 else c
    B = 1.3
    q = int((B + .5) / g)

    def girinti(n, f, boy):
        """kenar boyunca en uzun bos aralik"""
        en, a = (0, 0), None
        for i in range(n + 1):
            b = i < n and not any(f(i, k) for k in range(q))
            if b and a is None:
                a = i
            if not b and a is not None:
                if (i - a) > en[1] - en[0]:
                    en = (a, i)
                a = None
        x0, x1 = max(en[0] * g + 1, c + 2.5), min(en[1] * g - 1, boy - c - 2.5)
        if x1 - x0 < 7:
            return []
        if x1 - x0 > boy * .42:
            m, w = (x0 + x1) / 2, boy * .42
            x0, x1 = m - w / 2, m + w / 2
        return [(x0, 0), (x0 + B, B), (x1 - B, B), (x1, 0)]
    alt = girinti(nx, lambda i, k: var(i, k), W)
    sag = girinti(ny, lambda i, k: var(nx - 1 - k, i), H)
    ust = girinti(nx, lambda i, k: var(i, ny - 1 - k), W)
    sol = girinti(ny, lambda i, k: var(k, i), H)
    return [(c, 0)] + alt + [(W - c, 0), (W, c)] + [(W - b, a) for a, b in sag] + [(W, H - c), (W - c, H)] + [(a, H - b) for a, b in ust[::-1]] + [(c, H), (0, H - c)] + [(b, a) for a, b in sol[::-1]] + [(0, c)]


def hiz_cizgisi(k, dolu, g, yon=1, ara=False):
    """Karti capraz gecen, incelen beyaz baski cizgileri; ped, yazi ve parca altinda kesilir.
    ara: sik dizilmis kartta cizginin yeri taranir (en cok gorunen yer) ve parcalar arasindaki dar bosluklara cizilmez; yoksa kirpintilari ped golgesi gibi durur."""
    W, H = k.W, k.H
    bos = Image.new('L', (len(dolu[0]), len(dolu)))
    bos.putdata([0 if v else 255 for r in dolu[::-1] for v in r])
    if ara:
        n = int(3.5 / g) | 1
        bos = bos.filter(ImageFilter.MinFilter(n)).filter(ImageFilter.MaxFilter(n))
    bos = bos.filter(ImageFilter.MinFilter(3))
    x_ = None
    if ara:
        def alan(x, yo):
            im = Image.new('L', bos.size, 0)
            ky = H * .58 * yo
            q = [(x, 0), (x + 8.9, 0), (x + 8.9 + ky * .35, H * .35), (x + 8.9 + ky * .5, H * .5), (x + 8.9 + ky, H), (x + ky, H), (x + ky * .5, H * .5), (x + ky * .35, H * .35)]
            ImageDraw.Draw(im).polygon([(a / g, (H - b) / g) for a, b in q], fill=255)
            return ImageChops.multiply(im, bos).histogram()[255]
        _a, x_, yon = max((alan(x, yo), x, yo) for x in range(int(-W), int(2 * W)) for yo in (1, -1))
    im = Image.new('L', k.baski.size, 0)
    d = ImageDraw.Draw(im)
    x = W * (.60 if yon > 0 else .40) if x_ is None else x_
    olc = min(1.0, max(.45, min(W, H) / 45))
    for w, b in ((1.5, .8), (1.0, .8), (.65, .8), (.4, .8), (.22, .8), (.12, 0)):
        w, b = w * olc, b * olc
        kay = H * .58 * yon
        q = [(x, 0), (x + w, 0), (x + w + kay * .35, H * .35), (x + w + kay * .35 + kay * .15, H * .5), (x + w + kay, H), (x + kay, H), (x + kay * .5, H * .5), (x + kay * .35, H * .35)]
        d.polygon([k.P(*p) for p in q], fill=255)
        x += (w + b)
    bos = bos.resize(im.size, Image.NEAREST)
    yas = ImageChops.lighter(k.maske, k.baski)
    for _ in range(max(1, int(.3 * k.k) // 2)):
        yas = yas.filter(ImageFilter.MaxFilter(5))
    ke = Image.new('L', im.size, 0)
    ImageDraw.Draw(ke).polygon([k.P(*p) for p in k.dis], fill=255)
    ImageDraw.Draw(ke).line([k.P(*p) for p in k.dis + k.dis[:2]], fill=0, width=int(1.4 * k.k))
    im = ImageChops.multiply(ImageChops.multiply(im, bos), ImageChops.multiply(ImageChops.invert(yas), ke))
    k.baski = ImageChops.lighter(k.baski, im)
    k.db = ImageDraw.Draw(k.baski)


def devre(ad, V, parca, ag, eslem, baslik, sabit=None, yasak=(), delik=(), ppm=26, sessiz=(), extra=None, tht=(), cift_yuz=True, cizgi_ara=()):
    """V: kartlar.json kaydi. parca: {ref: dict(tur, deger, yuz)} ; ag: {ag: [ref-pin]} ; eslem: {soket adi: ref}. sabit: {ref: (x, y, aci)}.
    Doner / yazar: doku/<ad>_ust.png, _alt.png, doku/<ad>.json."""
    r = random.Random(11)
    W, H = V['W'], V['H']
    g = .25
    nx, ny = int(W / g), int(H / g)
    dolu = {y: [bytearray(nx) for _ in range(ny)] for y in ('ust', 'alt')}

    def kapa(yz, x0, y0, x1, y1):
        for j in range(max(0, int(y0 / g)), min(ny, int(math.ceil(y1 / g)))):
            a, b = max(0, int(x0 / g)), min(nx, int(math.ceil(x1 / g)))
            if b > a:
                dolu[yz][j][a:b] = b'\1' * (b - a)

    def bos(yz, x0, y0, x1, y1):
        if x0 < .6 or y0 < .6 or x1 > W - .6 or y1 > H - .6:
            return False
        a, b = int(x0 / g), int(math.ceil(x1 / g))
        return all(not any(dolu[yz][j][a:b]) for j in range(int(y0 / g), min(ny, int(math.ceil(y1 / g)))))
    for x, y, c in V['delik']:
        for yz in dolu:
            kapa(yz, x - c, y - c, x + c, y + c)
    for q in yasak:
        kapa(*q)
    pin = {}                                                    # (ref, pin) -> (x, y, yuz, tht)
    sp = {}
    for sad, sk in V['soket'].items():
        ps, yz, iz = soket_pinleri(sk)
        sp[sad] = (ps, yz, iz)
        if iz:
            kapa(yz, iz[0] - .3, iz[1] - .3, iz[2] + .3, iz[3] + .3)
        for i, p in enumerate(ps):
            pin[(sk['ref'], sk['pin']) if sk['tip'] == 'nokta' else (eslem.get(sad, sad), str(i + 1))] = (*p, yz, True)
            kapa('alt' if yz == 'ust' else 'ust', p[0] - 1, p[1] - 1, p[0] + 1, p[1] + 1)
    komsu = {}
    for a, l in ag.items():
        if a in ('GND', 'SGND') or a in sessiz:
            continue
        for q in l:
            rf, pn = q.split('-', 1)
            komsu.setdefault(rf, []).append((a, pn))
    agp = {a: [tuple(q.split('-', 1)) for q in l] for a, l in ag.items()}      # 'U1-J3-5' -> ('U1', 'J3-5')
    yer = {}

    def koy(rf, x, y, a, yz):
        t = parca[rf]['tur']
        w, h = dis_olcu(t)
        if a % 180:
            w, h = h, w
        kapa(yz, x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        yer[rf] = (round(x, 2), round(y, 2), a, yz)
        for pn, px, py, pw, ph, dl in pedler(t):
            if yz == 'alt':
                px = -px
            qx, qy = dondur(px, py, a if yz == 'ust' else -a)
            pin.setdefault((rf, pn), (x + qx, y + qy, yz, bool(dl)))
            if dl:
                for z2 in dolu:
                    kapa(z2, x + qx - 1, y + qy - 1, x + qx + 1, y + qy + 1)
    ISIK = ('12V', '5V', '3V3', 'VERI', 'ARIZA', 'F5', 'F6', 'F7', 'F8', 'F10')      # LD1..LD10; anlamlari elektrik/ana-kart-sema.md, bolge-kartlari-sema.md
    isik_yazi = []

    def isik_adi(rf):
        if not parca[rf]['deger'].startswith('LED '):
            return
        x, y, a, yz = yer[rf]
        t = ISIK[int(rf[2:]) - 1]
        w, (pw, ph) = len(t) * .42, ((.6, 1.25) if a % 180 else (1.25, .6))
        for o in (1.0, .8):                                      # sigmazsa daha kucuk harf
            for dx, dy in ((0, ph + .65), (0, -ph - .65), (pw + .3 + w * o, 0), (-pw - .3 - w * o, 0), (w * o - pw, ph + .55), (pw - w * o, ph + .55), (w * o - pw, -ph - .55), (pw - w * o, -ph - .55)):
                q = (yz, x + dx - w * o, y + dy - .45 * o, x + dx + w * o, y + dy + .45 * o)
                if bos(*q):
                    kapa(*q)
                    isik_yazi.append((t, x + dx, y + dy, yz, 1.05 * o))
                    return
        print('ISIK ADI SIGMADI', rf, t)
    yanina = {rf: q for rf, q in (sabit or {}).items() if isinstance(q, str)}      # sigorta isigi: kendi sigortasina en yakin, adinin da sigdigi bos yer
    sabit = {rf: q for rf, q in (sabit or {}).items() if rf not in yanina}
    for rf, (x, y, a) in (sabit or {}).items():                 # elle verilen tani isigi delige denk gelmesin
        if parca[rf]['deger'].startswith('LED '):
            for q in [q[:3] for q in V['delik']] + [q[:3] for q in delik]:
                assert math.dist((x, y), q[:2]) > q[2] / 2 + 1.5, '%s %s delik ustunde %s' % (ad, rf, q)
    for rf, (x, y, a) in sorted(sabit.items(), key=lambda q: parca[q[0]]['deger'].startswith('LED ')):
        if parca[rf]['deger'].startswith('LED '):               # elle verilen tani isigi baska parcanin ustune gelmesin
            assert bos('ust', x - .7, y - .4, x + .7, y + .4), '%s %s dolu yerde' % (ad, rf)
        koy(rf, x, y, a, 'ust')
    for rf, (x, y, a) in (sabit or {}).items():                 # tani isigi adi (sabit yerliler): yerlesim baslamadan ayrilir
        isik_adi(rf)
    for rf, hedef in yanina.items():
        hx, hy, ha, _z = yer[hedef]
        hw, hh = dis_olcu(parca[hedef]['tur'])[::-1 if ha % 180 else 1]
        w, h = dis_olcu(parca[rf]['tur'])
        yb = .42 * len(ISIK[int(rf[2:]) - 1])
        en = None
        for a in (0, 90):
            w2, h2 = (h / 2, w / 2) if a else (w / 2, h / 2)
            for j in range(int(H / g)):
                for i in range(int(W / g)):
                    x, y = i * g, j * g
                    m = math.hypot(max(0, abs(x - hx) - hw / 2), max(0, abs(y - hy) - hh / 2)) + .02 * math.dist((x, y), (hx, hy))
                    if (en is None or m < en[0]) and bos('ust', x - w2 - .1, y - h2 - .1, x + w2 + .1, y + h2 + .1) and (
                            any(bos('ust', x - yb, y + q - .45, x + yb, y + q + .45) for q in (h2 + .6, -h2 - .6)) or any(bos('ust', x + q - yb, y - .45, x + q + yb, y + .45) for q in (w2 + .25 + yb, -w2 - .25 - yb))):
                        en = (m, x, y, a)
        assert en, '%s %s yanina sigmadi' % (rf, hedef)
        print('%s %s yaninda: %.1f mm uzakta (%.1f, %.1f)' % (rf, hedef, *en[:3]))
        koy(rf, *en[1:], 'ust')
        isik_adi(rf)
    kalan = [rf for rf in parca if rf not in yer]
    kalan.sort(key=lambda rf: -dis_olcu(parca[rf]['tur'])[0] * dis_olcu(parca[rf]['tur'])[1])
    disari = []
    while kalan:
        # once buyukler; kucuklerde yerlesmis komsusu en cok olan
        def puan(rf):
            w, h = dis_olcu(parca[rf]['tur'])
            return (0, -w * h) if w * h > 12 else (1, -sum(1 for a, _p in komsu.get(rf, ()) if any(k in pin and k[0] != rf for k in agp[a])))
        kalan.sort(key=puan)
        rf = kalan.pop(0)
        w, h = dis_olcu(parca[rf]['tur'])
        hd = [pin[k][:2] for a, _p in komsu.get(rf, ()) for k in agp[a] if k in pin and k[0] != rf]
        if hd:
            cx, cy = sum(p[0] for p in hd) / len(hd), sum(p[1] for p in hd) / len(hd)
            if len(hd) > 3:
                cx, cy = min(hd, key=lambda p: math.dist(p, (cx, cy)))
        else:
            cx, cy = W / 2, H / 2
        eniyi = None
        for yz in (('ust', 'alt') if cift_yuz else ('ust',)):
            for a in (0, 90):
                w2, h2 = (h, w) if a else (w, h)
                y = h2 / 2 + .7
                while y < H - h2 / 2 - .6:
                    x = w2 / 2 + .7
                    while x < W - w2 / 2 - .6:
                        d = math.dist((x, y), (cx, cy)) + (400 if yz == 'alt' else 0)
                        if (eniyi is None or d < eniyi[0]) and bos(yz, x - w2 / 2 - .25, y - h2 / 2 - .25, x + w2 / 2 + .25, y + h2 / 2 + .25):
                            eniyi = (d, x, y, a, yz)
                        x += .5
                    y += .5
        if eniyi is None:
            disari.append(rf)
            continue
        _d, x, y, a, yz = eniyi
        if parca[rf]['tur'] not in IKI and r.random() < .3:
            a += 180
        koy(rf, x, y, a, yz)
        isik_adi(rf)
    # ---- dokular
    kt = {yz: Kart(W, H, ppm, .25) for yz in ('ust', 'alt')}
    for yz, k in kt.items():
        for x, y, c in V['delik']:
            k.tht(x, y, c + 2.4)
    for x, y, c in [q[:3] for q in delik] + [(q[0], q[1], q[3]) for q in tht]:
        for yz in dolu:
            kapa(yz, x - c / 2 - .4, y - c / 2 - .4, x + c / 2 + .4, y + c / 2 + .4)
    if os.environ.get('HARITA'):
        json.dump({z: [list(q) for q in dolu[z]] for z in dolu}, open(os.environ['HARITA'], 'w'))
    for t, x, y, b, a, z in baslik:                             # baski yazisi pedin, deligin ya da parcanin ustune gelmesin
        if not bos(z, x - len(t) * b * .36, y - b * .5, x + len(t) * b * .36, y + b * .5):
            print('YAZI DOLU YERDE', ad, z, t)
        kapa(z, x - len(t) * b * .45, y - b, x + len(t) * b * .45, y + b)
    dis = kenar(dolu, g, W, H, V['delik'])
    im = {}
    for yz, k in kt.items():
        k.dis = dis
        for i in range(len(dis)):                                # girintiler: yol gecmez
            (xa, ya), (xb, yb) = dis[i - 1], dis[i]
            k.kapat((xa + xb) / 2, (ya + yb) / 2, abs(xa - xb) + .8, abs(ya - yb) + .8)
        e = bos_yer(dolu[yz], g, W, H, 7.6, [q / 4 for q in range(32, 5, -1)])
        if e:
            cx, cy, h, dik = e
            u = imza(k, cx, cy, h, dik, yz == 'alt')
            w2, h2 = (h * 1.3, u) if dik else (u, h * 1.3)
            k.kapat(cx, cy, w2, h2)
            kapa(yz, cx - w2 / 2, cy - h2 / 2, cx + w2 / 2, cy + h2 / 2)
            im[yz] = h
    dl = [[x, y, c, True] for x, y, c in V['delik']] + [list(q) for q in delik]
    pr = []                                                     # yonlendirme icin ped yarim enleri
    for sad, (ps, yz, iz) in sp.items():
        a = V['soket'][sad]['tip'][:2]
        if a == 'no':
            continue
        c = {'xh': 1.0, 'ph': .8, 'vh': 1.7, 'sh': .5, 'mf': 1.05, 'nf': 1.2}.get(a, 1)
        for i, p in enumerate(ps):
            dl.append([p[0], p[1], c, True])
            for k in kt.values():
                k.tht(p[0], p[1], c + .8, i == 0)
        if iz:
            x0, y0, x1, y1 = iz
            kt[yz].cerceve((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0 + .4, y1 - y0 + .4)
    for q in tht:                                               # [x, y, delik, ped, kare]
        dl.append([q[0], q[1], q[2], True])
        for k in kt.values():
            k.tht(q[0], q[1], q[3], bool(q[4]))
    for rf, (x, y, a, yz) in yer.items():
        t = parca[rf]['tur']
        for pn, px, py, w, h, d in pedler(t):
            if yz == 'alt':
                px = -px
            a2 = a if yz == 'ust' else -a
            qx, qy = dondur(px, py, a2)
            if a % 180:
                w, h = h, w
            if d:
                dl.append([x + qx, y + qy, d, True])
                for k in kt.values():
                    k.tht(x + qx, y + qy, w, pn == '1')
            else:
                kt[yz].smd(x + qx, y + qy, w, h)
        w, h = dis_olcu(t)
        if a % 180:
            w, h = h, w
        if t not in ('0402', '0603', '0805', '1206', 'TP', 'WS2020', 'POL', 'GY521'):
            kt[yz].cerceve(x, y, w, h, .10)
        if w * h > 14 or t in MRT:                              # referans yazisi: bos yere, altinda ya da ustunde
            for dx, dy in ((0, h / 2 + .75), (0, -h / 2 - .75), (w / 2 + 1.2, 0), (-w / 2 - 1.2, 0)):
                bw = len(rf) * .45
                if bos(yz, x + dx - bw, y + dy - .5, x + dx + bw, y + dy + .5):
                    kt[yz]._yaz_bekle = getattr(kt[yz], '_yaz_bekle', []) + [(rf, x + dx, y + dy)]
                    kapa(yz, x + dx - bw, y + dy - .5, x + dx + bw, y + dy + .5)
                    break
    ok = top = 0
    guc = lambda a: a.startswith(('VBAT', 'V5', 'V3', 'V6', 'VPARK', 'CHG_P', 'CHG_N', 'SW'))
    for a, l in sorted(agp.items(), key=lambda q: (guc(q[0]), len(q[1]))):
        P = [pin[k] for k in l if k in pin]
        if a in ('GND', 'SGND'):
            for p in P:
                if not p[3]:
                    kt[p[2]].gecis(p[0] + r.choice((-.9, .9)), p[1] + r.choice((-.5, .5)), .24)
            continue
        bag, kal = P[:1], P[1:]
        while kal:
            q = min(kal, key=lambda q: min(math.dist(q[:2], b[:2]) for b in bag))
            b = min(bag, key=lambda b: math.dist(q[:2], b[:2]))
            kal.remove(q)
            bag.append(q)
            top += 1
            kn = .5 if guc(a) else .18
            yzl = [z for z in ('ust', 'alt') if (q[3] or q[2] == z) and (b[3] or b[2] == z)]
            bitti = False
            for z in yzl:
                if kt[z].rota(b[:2], q[:2], kn, 16000):
                    bitti = True
                    break
            if not bitti:                                       # oteki yuzden: iki uca gecis
                z = 'alt' if (yzl or ['ust'])[0] == 'ust' else 'ust'
                if kt[z].rota(b[:2], q[:2], kn, 16000):
                    bitti = True
                    for e in (b, q):
                        if not e[3]:
                            for k in kt.values():
                                k.gecis(e[0], e[1], .26)
            ok += bitti
    for yz, k in kt.items():
        for t, x, y in getattr(k, '_yaz_bekle', ()):
            _yaz(k, yz, t, x, y, 1.0, 0)
        for t, x, y, b, a, z in baslik:
            if z == yz:
                _yaz(k, yz, t, x, y, b, a)
        for t, x, y, z, b in isik_yazi:
            if z == yz:
                _yaz(k, yz, t, x, y, b, 0)
        for sad, (ps, z, iz) in sp.items():                     # soket adi, govdenin yaninda
            if iz and z == yz:
                x0, y0, x1, y1 = iz
                rf = eslem.get(sad, sad)
                for x, y in ((((x0 + x1) / 2), y1 + .95), (((x0 + x1) / 2), y0 - .95), (x1 + 1.9, (y0 + y1) / 2), (x0 - 1.9, (y0 + y1) / 2)):
                    if bos(yz, x - len(rf) * .5, y - .6, x + len(rf) * .5, y + .6):
                        _yaz(k, yz, rf, x, y, 1.25, 0)
                        break
        hiz_cizgisi(k, dolu[yz], g, 1 if yz == 'ust' else -1, yz in cizgi_ara)
        k.dik_via(int(W * H / 28), r)
        k.yaz(ad + '_' + yz)
    json.dump(dict(W=W, H=H, dis=[[round(a, 3), round(b, 3)] for a, b in dis], delik=[[round(float(v), 3) if not isinstance(v, bool) else v for v in q] for q in dl],
                   parca=[dict(ref=rf, tur=parca[rf]['tur'], deger=parca[rf]['deger'], x=x, y=y, aci=a, yuz=yz) for rf, (x, y, a, yz) in yer.items()], disari=disari),
              open(os.path.join(DOKU, ad + '.json'), 'w', encoding='utf-8'), indent=0, ensure_ascii=False)
    print('%-8s imza %s, kenar %d kose, parca %d, sigmayan %s, baglanti %d / %d' % (ad, im, len(dis), len(yer), disari, ok, top))


def _yaz(k, yz, t, x, y, b, a):
    """Alt yuz yazisi, dokuda aynali durur (dogru okunmasi icin)."""
    if yz == 'ust':
        return k.metin(t, x, y, b, a)
    e = k.baski
    k.baski = Image.new('L', e.size, 0)
    k.metin(t, k.W - x, y, b, a)
    m = k.baski.transpose(Image.FLIP_LEFT_RIGHT)
    k.baski = ImageChops.lighter(e, m)
    k.db = ImageDraw.Draw(k.baski)


def _oku():
    return json.load(open(os.path.join(DOKU, 'kartlar.json'), encoding='utf-8'))


def _bolge(z, kart_ad, es, baslik, ad=None, sabit=None, atla=(), **k):
    d = json.load(open(os.path.join(ELK, 'bolge', 'bolge_devre.net.json'), encoding='utf-8'))[z]
    sys.path.insert(0, os.path.join(ELK, 'bolge'))
    import parcalar
    V = _oku()[kart_ad]
    parca = {}
    for rf, p in d['parca'].items():
        kl = parcalar.PARCA[p['deger']]['kilif'] if p['deger'] in parcalar.PARCA else ''
        tur = TUR.get(kl, kl)
        if p['dnp'] or rf in es.values() or rf in atla or tur not in list(IKI) + list(MRT) + list(TUR.values()):
            continue
        parca[rf] = dict(tur=tur, deger=p['deger'], yuz=p['yuz'])
    devre(ad or z.lower(), V, parca, d['ag'], es, baslik, sabit, **k)


def _kicad_yer(ad, H, atla=()):
    """KiCad yerlesimi (elektrik/modul/kicad/<ad>_yerles.json) -> sabit yerler, kart yereli (y yukari)."""
    d = json.load(open(os.path.join(ELK, 'modul', 'kicad', ad + '_yerles.json'), encoding='utf-8'))['yer']
    return {rf: (x, H - y, a % 360) for rf, (x, y, a, arka) in d.items() if not arka and rf not in atla}


def port():
    V = _oku()['port_karti']
    cx, cy = 20.5, 16.2                                         # port ekseni (kart yereli); parca yerleri KiCad ciziminden
    sb = _kicad_yer('port', 23.4, ('X5', 'PORT_FIS', 'R_HALKA'))
    tht = [[cx + 2.2 * (i - 4), cy, .9, 1.6, i == 0] for i in range(9)]
    assert V
    _bolge('PORT', 'port_karti', {'PORT_X5': 'X5'}, [('PORT', 23.0, 3.0, 1.2, 0, 'ust')], sabit=sb, tht=tht, yasak=[('ust', cx - 17.5, cy - 3.2, cx + 17.5, cy + 3.2)])


# ================================================================ hazir modul kartlari (gorunum: uretici sayfalari; yollar temsili)
def _modul(ad, W, H, tht, yazi, smd=(), delik=(), ppm=36, n=60, cizgi=(), kapali=()):
    r = random.Random(ad)
    for yz in ('ust', 'alt'):
        k = Kart(W, H, ppm)
        for x, y, c in delik:
            k.tht(x, y, c)
        for x, y, c, kr in tht:
            k.tht(x, y, c, kr)
        uc = [(q[0], q[1]) for q in tht]
        for q in kapali:
            k.kapat(*q)
        if yz == 'ust':
            for x, y, w, h in smd:
                k.smd(x, y, w, h)
                uc.append((x, y))
            for q in cizgi:
                k.cerceve(*q)
        for t, x, y, b, a, z in yazi:
            if z == yz:
                _yaz(k, yz, t, x, y, b, a)
        r.shuffle(uc)
        for i in range(0, min(n, len(uc) - 1), 2):
            if math.dist(uc[i], uc[i + 1]) < 26:
                k.rota(uc[i], uc[i + 1], r.choice((.16, .16, .4)), 5000)
        k.dik_via(int(W * H / 14), r)
        k.yaz(ad + '_' + yz)


def moduller():
    from hazir_veri import DEVKIT, POL, GY, HCW, GPS, KAM
    for ad, m in (('devkit', DEVKIT), ('pololu', POL), ('gy521', GY), ('hcw', HCW), ('gps', GPS), ('kam', KAM)):
        _modul(ad, **m)


HEPSI = ['pi5', 'port', 'moduller']

if __name__ == '__main__':
    for a in (HEPSI if sys.argv[1:] == ['hepsi'] else sys.argv[1:] or ['pi5']):
        globals()[a]()
