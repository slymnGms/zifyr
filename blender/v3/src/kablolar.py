# -*- coding: utf-8 -*-
"""
kablolar.py - 5_Kablolar (3. tur): kablo demeti bastan. Liste elektrik/netlist.json'dan (opsiyonu kapali fis uretilmez).

Uc sinif (mimari-tur3.md § 5):
  saha   kb_saha_*      arac ustunde takilan / iki modul arasinda giden: X1 X2 X3L X3R X4L X4R X5 X6 X7 U1 U2.
                        X1, X2, U1, U2, X5 sol boyuna kirisin altindaki kablo kanalinda (tutucu.KANAL), sabit seritlerde.
  modul  kb_<modul>_*   tezgahta modulun icinde kalan: LED, park sensoru, IR tabancasi, fan, kat ici (GPS, Pi 5 V, USB).
  sasi   kb_sasi_* / kb_pil_*   pil, denge, ESC gucu, 3 motor fazi, direksiyon, ESC sinyali, hall, pil NTC.
Yol: uclar gercek soketlerden (anchors.json -> soketler) eksenel cikar; aradaki yol engel haritasinda (butun moduller,
BVH) izgara uzerinde A* ile bulunur, sonra dogru parcalara indirgenir. Denetim (demet.Demet.denetle): parcadan gecis,
kablo-kablo, kablo-fis, fis carpismasi, bukulme >= 5 x cap, fis arkasi duz kuyruk >= 1.5 cm.
"""
import heapq
import json
import math
import os
import random
import sys

from mathutils.bvhtree import BVHTree
from mathutils import Vector
from mathutils.kdtree import KDTree

import demet
import moduller
import ortak as o
import tutucu as tt
from iskelet_olcu import LON, TR, XL
from demet import Demet, Engel
from ortak import Q

Xv, Yv, Zv = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
HARIC = ('wheel', 'kb_', 'fis_', 'klips_', 'spiral_', 'park_klips_', 'kit_')      # kit_: kit tanima yuvasi kablolarin altinda kalir; engel sayilinca U2 baska yol bulup R_P2'nin kuyrugunu kisaltiyordu. Kablolara degmedigini tools/kit_yuva_test.py olcer
MODS = ['sasi', 'elektronik', 'isiklar', 'govde', 'eklentiler', 'iskelet', 'alt_taban', 'havalandirma', 'park', 'ekler', 'kaplama']
SOKULUR = ('body_deck', 'body_airbrake', 'body_hood', 'body_hood_nose', 'body_service_R', 'body_charge_flap', 'kanal_kapak', 'filtre_kaseti')
PIL_HACIM = dict(x=(-6.9, -2.2), s=(19.6, 33.7), z=(5.5, 11.0))        # pil (y -9.2..4.9) + ustu: kaput agzina kadar
NETLIST = os.path.join(o.V3_DIR, "..", "..", "elektrik", "netlist.json")
# kanal seritleri (x, z): alt sira X1 / X2 + U1, ust sira U2 + X5
# fis arkasi duz kuyrugu 1,5 cm'den kisa olan uclar (cm). Tek istisna: on kameranin SH1.0 fisi asagi bakar, fisten burun alt paneline 25 mm var;
# 15 mm kuyruk + 11,5 mm yay sigmiyor. SH1.0 ucunda dort ayri ince tel vardir (kilif daha geride baslar), 10 mm yeter. Kamera kablosu gelince olc.
KISA_KUYRUK = {'cam_front_usb': 1.0}
X7_KLIPS = (.55, 33.05, 12.86)                           # X7'nin kaputtaki klipsi (x, s, z): esneyen bolum burada baslar
SERIT = {'X1': (7.47, 9.33), 'X2': (7.92, 9.36), 'U1': (7.92, 9.24), 'X5': (7.42, 9.32)}
TUR = {'X': 'bus', 'U': 'usb', 'K_USB': 'usb', 'P': 'sonar', 'L': 'led', 'J_BAT': 'power', 'J_ESC': 'power', 'K_PI': 'power', 'K_USBC': 'power', 'K_BEYIN': 'power',
       'M_': 'motor', 'SRV': 'pwm', 'STEER': 'pwm', 'ESCS': 'pwm', 'E1': 'pwm', 'E2': 'pwm'}


def tur_of(ad):
    for k in ('K_USBC', 'K_USB', 'K_PI', 'K_BEYIN', 'J_BAT', 'J_ESC'):
        if ad == k:
            return TUR[k]
    if ad.startswith('M_'):
        return 'motor'
    if ad[0] in 'XU':
        return TUR[ad[0]]
    son = ad.split('_')[-1]
    if son.startswith('P') and son[1:].isdigit():
        return 'sonar'
    if 'L' in son and ('LED' in son or son[0] == 'L'):
        return 'led'
    if son in ('STEER', 'ESCS', 'SRV', 'E1', 'E2', 'E8'):
        return 'pwm'
    return 'i2c'


class Rota:
    """Engel haritasinda izgara A* + dogru parcalara indirgeme. Daha once cekilen kablolar da engeldir."""

    def __init__(self, eng, h=.25):
        self.e, self.h = eng, h
        self.d = {}
        self.hash = {}
        self.rmax = .1
        self.kpts, self.kd = [], None
        self.fpts, self.fkd, self.kendi = [], None, ()
        self.delik = []                                   # (merkez, yaricap, parca adi on eki): cozucunun gectigi, acilmasi istenen delikler

    def cell(self, p):
        h = self.h
        return (int(round(p.x / h)), int(round(p.y / h)), int(round(p.z / h)))

    def pos(self, c):
        return Vector(c) * self.h

    def dist(self, c):
        v = self.d.get(c)
        if v is None:
            hh = self.e.bvh.find_nearest(self.pos(c), .7)
            v = self.d[c] = hh[3] if hh[0] is not None else .7
        return v

    def kablo_yakin(self, p, r):
        """p'ye, r yaricapli yeni kablo icin, onceki kablolara olan en kucuk aciklik (negatif = carpisma)."""
        k = int(math.ceil((r + self.rmax + .06) / self.h))
        c = self.cell(p)
        en = 9.0
        for dx in range(-k, k + 1):
            for dy in range(-k, k + 1):
                for dz in range(-k, k + 1):
                    for q, r2 in self.hash.get((c[0] + dx, c[1] + dy, c[2] + dz), ()):
                        en = min(en, (q - p).length - r - r2)
        return en

    def ekle(self, pts, r):
        self.rmax = max(self.rmax, r)
        for p in demet.ornekle(pts, .08):
            self.hash.setdefault(self.cell(p), []).append((p.copy(), r))
            self.kpts.append((p.copy(), r))
        self.kd = KDTree(len(self.kpts))
        for i, (q, _r) in enumerate(self.kpts):
            self.kd.insert(q, i)
        self.kd.balance()

    def fisler(self, S):
        """Butun soketlere takili duz fis govdelerinin (govde + makaron) ornek noktalari: baska kablonun fisi de engeldir."""
        for ad, s_ in S.items():
            sp = demet.FIS.get(s_['tip'])
            if not sp or 'kes' not in sp or s_['tip'].startswith('usb'):
                continue
            Rm = demet.cerceve(Vector(s_['a']), Vector(s_['u']))
            w, h = sp['kes']
            L = sp['L'] + sp.get('bot', 0.0) * .5
            nx, ny, nz = max(1, int(w / .15)), max(1, int(L / .15)), max(1, int(h / .15))
            for i in range(nx + 1):
                for j in range(ny + 1):
                    for k in range(nz + 1):
                        self.fpts.append((Vector(s_['p']) + Rm @ Vector((w * (i / nx - .5), L * j / ny, h * (k / nz - .5))), ad))
            y_ = L                                        # fisin arkasindaki duz kuyruk (15 mm) o fisin kendi kablosuna ayrilir: baska kablo icinden gecemez
            while y_ <= sp['L'] + demet.KUYRUK_MIN + .05:
                for dx_, dz_ in ((0, 0), (.12, 0), (-.12, 0), (0, .12), (0, -.12)):
                    self.fpts.append((Vector(s_['p']) + Rm @ Vector((dx_, y_, dz_)), ad))
                y_ += .15
        self.fkd = KDTree(len(self.fpts))
        for i, (q, _a) in enumerate(self.fpts):
            self.fkd.insert(q, i)
        self.fkd.balance()

    def kablo_ac(self, p, r):
        """kablo_yakin'in hizli hali (KD agaci)."""
        if self.kd is None:
            return 9.0
        en = 9.0
        for co, i, d in self.kd.find_range(p, r + self.rmax + .12):
            en = min(en, d - r - self.kpts[i][1])
        return en

    def olcum(self, P, R, r, ka, kb):
        """Yol olcumu: (yaricap/kuyruk acigi cm, carpisma, maliyet). Carpisma denetimle ayni olcute gore (yuvarlatilmis
        egri, uclarda .3 cm haric), ama biraz daha siki (parca: r - .005, kablo: 0)."""
        n = len(P)
        t = [0.0] * n
        for i in range(1, n - 1):
            u, v = P[i] - P[i - 1], P[i + 1] - P[i]
            t[i] = 9.0 if (u.length < 1e-4 or v.length < 1e-4) else R * math.tan(min(u.angle(v), 3.05) / 2)
        acik = 0.0
        for i in range(n - 1):
            ger = t[i] + t[i + 1] + (ka if i == 0 else 0.0) + (kb if i == n - 2 else 0.0)
            acik += max(0.0, ger - (P[i + 1] - P[i]).length)
        dense, _rm = demet.yuvarla(P, R)
        smp = demet.ornekle(dense, .06)                    # denetim .08 ile ornekler: ince duvar kenari arada kalmasin
        carp, yum = 0.0, 0.0
        for p in smp[5:len(smp) - 5]:
            hh = self.e.bvh.find_nearest(p, r + .12)
            if hh[0] is not None and any((p - c_).length < rd_ and self.e.adlar[hh[2]].startswith(on_) for c_, rd_, on_ in self.delik):
                hh = (None,)                              # acilmasi istenen gecit deligi (denetim deligi GORMEZ: delik acilana kadar GECIS yazar)
            if hh[0] is not None:
                if hh[3] < r - .005:
                    carp += ((r - hh[3]) + .05) * .6
                yum += r + .12 - hh[3]
            if self.fkd is not None:
                for co, i, d in self.fkd.find_range(p, r + .03):
                    if self.fpts[i][1] not in self.kendi:
                        carp += .06
                        break
            ky = self.kablo_ac(p, r)
            if ky < 0.0:
                carp += .05 - ky
            elif ky < .08:
                yum += .08 - ky
        return acik, carp, 60.0 * acik + 60.0 * carp + .25 * yum + demet.uzunluk(dense)

    def gevset(self, P, Da, Db, ka, kb, R, r, don=(), tur=500, tohum=0, kutu=None):
        """Yaricap / kuyruk / carpisma kosullarini saglayan en kisa yolu arar (rastgele tirmanma). P[0], P[-1] fis cikislari;
        P[1], P[-2] fis eksenleri uzerinde kayar; `don` noktalar (kanal seridi) yerinde kalir; aradakiler serbest.
        Tohumlar: verilen yol, 2 koseli (tek yay / S) ve 3 koseli yollar. (yol, acik, carpisma) doner."""
        rnd = random.Random(tohum)
        P = [Vector(p) for p in P]
        don = [Vector(p) for p in don]
        Ea, Eb = P[0], P[-1]

        def donuk(Q, j):
            return any((Q[j] - q).length < 1e-4 for q in don)
        adaylar = [P]
        if not don:
            d = (Eb - Ea).length
            for fa, fb in ((1.0, 1.0), (1.6, 1.0), (1.0, 1.6), (2.2, 2.2), (3.0, 1.2), (1.2, 3.0)):
                Ta, Tb = Ea + Da * (ka + R * .6 * fa), Eb + Db * (kb + R * .6 * fb)
                adaylar.append([Ea, Ta, Tb, Eb])
                M = (Ta + Tb) / 2
                for _ in range(3):
                    adaylar.append([Ea, Ta, M + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * max(1.0, d * .4), Tb, Eb])
        puan = sorted(((self.olcum(Q, R, r, ka, kb), i) for i, Q in enumerate(adaylar)), key=lambda q: q[0][2])
        en = None
        for (olc0, i0) in puan[:3]:
            Q, olc = adaylar[i0], olc0
            for it in range(tur):
                if olc[0] < 1e-4 and olc[1] < 1e-6 and it > tur * .5:
                    break
                n = len(Q)
                N = list(Q)
                sec = rnd.random()
                sg = rnd.choice((.08, .2, .5, 1.2))
                if sec < .12 and n < 8:                       # nokta ekle
                    j = rnd.randrange(1, n - 2) if n > 3 else 1
                    if n > 3 and donuk(Q, j) and donuk(Q, j + 1):
                        continue
                    N.insert(j + 1, (Q[j] + Q[j + 1]) / 2 + Vector((rnd.gauss(0, sg), rnd.gauss(0, sg), rnd.gauss(0, sg))))
                elif sec < .22 and n > 4:                     # nokta sil
                    j = rnd.randrange(2, n - 2)
                    if donuk(Q, j):
                        continue
                    del N[j]
                else:
                    j = rnd.randrange(1, n - 1)
                    if donuk(Q, j):
                        continue
                    if j == 1:
                        a = max(ka, (Q[1] - Ea).dot(Da) + rnd.gauss(0, sg))
                        N[1] = Ea + Da * a
                    elif j == n - 2:
                        b = max(kb, (Q[j] - Eb).dot(Db) + rnd.gauss(0, sg))
                        N[j] = Eb + Db * b
                    else:
                        N[j] = Q[j] + Vector((rnd.gauss(0, sg), rnd.gauss(0, sg), rnd.gauss(0, sg)))
                o2 = self.olcum(N, R, r, ka, kb)
                if o2[2] < olc[2] - 1e-6:
                    Q, olc = N, o2
            if en is None or olc[2] < en[1][2]:
                en = (Q, olc)
            if olc[0] < 1e-4 and olc[1] < 1e-6:
                break
        return en[0], en[1][0], en[1][1]

    def bos(self, p, r, uclar, pay=.07):
        for u, ser in uclar:
            if (p - u).length < ser:
                return True
        hh = self.e.bvh.find_nearest(p, r + pay)
        if hh[0] is not None:
            return False
        return self.kablo_yakin(p, r) > .04

    def dogru(self, a, b, r, uclar):
        n = max(1, int((b - a).length / .08))
        return all(self.bos(a + (b - a) * (i / n), r, uclar) for i in range(n + 1))

    def yol(self, a, b, r, ser=(1.0, 1.0), pay=.08, sinir=160000, kutu=6.0):
        """a -> b arasi ara noktalar (a ve b haric). Bulunamazsa []."""
        a, b = Vector(a), Vector(b)
        uclar = ((a, ser[0]), (b, ser[1]))
        if self.dogru(a, b, r, uclar):
            return []
        ca, cb = self.cell(a), self.cell(b)
        lo = [min(ca[i], cb[i]) - int(kutu / self.h) for i in range(3)]
        hi = [max(ca[i], cb[i]) + int(kutu / self.h) for i in range(3)]
        h = self.h
        KOM = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))

        def gecer(c):
            p = self.pos(c)
            for u, s_ in uclar:
                if (p - u).length < s_:
                    return 1.5
            dd = self.dist(c)
            if dd < r + pay:
                return None
            ky = self.kablo_yakin(p, r)
            if ky < .05:
                return None
            return 1.0 + (.5 if dd < r + .3 else 0.0)
        ac = [(0.0, 0.0, ca, -1)]
        gel = {(ca, -1): (0.0, None)}
        say = 0
        bit = None
        while ac and say < sinir:
            f, gcost, c, yon = heapq.heappop(ac)
            if gel.get((c, yon), (1e9,))[0] < gcost - 1e-9:
                continue
            if c == cb:
                bit = (c, yon)
                break
            say += 1
            for i, dv in enumerate(KOM):
                n = (c[0] + dv[0], c[1] + dv[1], c[2] + dv[2])
                if any(n[j] < lo[j] or n[j] > hi[j] for j in range(3)):
                    continue
                w = gecer(n) if n != cb else 1.0
                if w is None:
                    continue
                g2 = gcost + w + (0.0 if (i == yon or yon < 0) else 2.5)
                if g2 < gel.get((n, i), (1e9,))[0]:
                    gel[(n, i)] = (g2, (c, yon))
                    hf = abs(n[0] - cb[0]) + abs(n[1] - cb[1]) + abs(n[2] - cb[2])
                    heapq.heappush(ac, (g2 + hf, g2, n, i))
        if bit is None:
            return None
        hucre = []
        k = bit
        while k is not None:
            hucre.append(k[0])
            k = gel[k][1]
        hucre.reverse()
        pts = [a] + [self.pos(c) for c in hucre[1:-1]] + [b]
        # dogru parcalara indir (en uzak gorunen noktaya atla)
        out, i = [pts[0]], 0
        while i < len(pts) - 1:
            j = len(pts) - 1
            while j > i + 1 and not self.dogru(pts[i], pts[j], r, uclar):
                j -= 1
            out.append(pts[j])
            i = j
        return out[1:-1]

    def duzelt(self, pts, R, r, uclar, kor=()):
        """Kose yaricapi sigmayan kisa parcalari gider: koseyi sil, iki koseyi birlestir ya da S donusunu uzat (koseleri komsu
        parcalar boyunca kaydir). Fis kuyruk noktalari (1, n-2) ve `kor` noktalari yerinde kalir."""
        pts = [Vector(p) for p in pts]
        kor = [Vector(p) for p in kor]

        def sabit(P, j):
            return j <= 1 or j >= len(P) - 2 or any((P[j] - q).length < 1e-4 for q in kor)

        def olc(P):
            n = len(P)
            nd = [0.0] * n
            for i in range(1, n - 1):
                u, v = P[i] - P[i - 1], P[i + 1] - P[i]
                nd[i] = 9.0 if (u.length < 1e-4 or v.length < 1e-4) else R * math.tan(min(u.angle(v), 3.0) / 2)
            bad, top = [], 0.0
            for i in range(n - 1):
                ac = (P[i + 1] - P[i]).length - nd[i] - nd[i + 1]
                if ac < -1e-3:
                    bad.append((ac, i))
                    top -= ac
            return bad, top
        for _ in range(120):
            bad, top = olc(pts)
            if not bad:
                break
            n = len(pts)
            ilerle = False
            for ac, i in sorted(bad):
                aday = []
                for j in (i, i + 1):
                    if not sabit(pts, j):
                        aday.append(pts[:j] + pts[j + 1:])
                if not sabit(pts, i) and not sabit(pts, i + 1):
                    aday.append(pts[:i] + [(pts[i] + pts[i + 1]) / 2] + pts[i + 2:])
                for dl in (.3, .6, 1.0, 1.5, 2.2, 3.0, 4.0):
                    for mb, mc in ((1, 1), (1, 0), (0, 1)):
                        if (mb and (sabit(pts, i) or i < 1)) or (mc and (sabit(pts, i + 1) or i + 2 > n - 1)):
                            continue
                        P = list(pts)
                        if mb:
                            L = (pts[i - 1] - pts[i]).length
                            if L < .1:
                                continue
                            P[i] = pts[i] + (pts[i - 1] - pts[i]) * (min(dl, L - .05) / L)
                        if mc:
                            L = (pts[i + 2] - pts[i + 1]).length
                            if L < .1:
                                continue
                            P[i + 1] = pts[i + 1] + (pts[i + 2] - pts[i + 1]) * (min(dl, L - .05) / L)
                        aday.append(P)
                puan = sorted(((olc(P)[1], k_) for k_, P in enumerate(aday)), key=lambda q: q[0])
                for t2, k_ in puan:
                    if t2 >= top - 1e-4:
                        break
                    P = aday[k_]
                    if all(self.dogru(P[m], P[m + 1], r, uclar) for m in range(max(0, i - 2), min(len(P) - 1, i + 3))):
                        pts = P
                        ilerle = True
                        break
                if ilerle:
                    break
            if not ilerle:
                break
        return pts


def build(coll):
    moduller.sifirla()
    anch = o.anchors_load()
    S = {}
    for m in MODS:
        S.update(anch.get(m, {}).get('soketler', {}))
    eng = Engel(MODS, haric=HARIC)
    # pil cikis hacmi: pil kaput agzindan one egik cikar; ustundeki hacim (pil ust yuzunden kaputa) bos kalir: kart, kablo, klips yok
    pl, ph = Q(PIL_HACIM['x'][0], PIL_HACIM['s'][0], PIL_HACIM['z'][0]), Q(PIL_HACIM['x'][1], PIL_HACIM['s'][1], PIL_HACIM['z'][1])
    eng.hacim('PIL_CIKIS_HACMI', pl, ph)
    if not moduller.OPSIYON['hava_freni']:                # sabit hava freni vidasinin arkadan gelen tornavida yolu: kablo ve klips girmez
        fx_, fs_, fz_ = tt.FREN_VIDA
        eng.hacim('ALET_YOLU_FREN', Q(fx_ - .34, fs_ + .1, fz_ - .34), Q(fx_ + .34, 53.0, fz_ + .34))
    # arka yaylar tam sikismada (susp = 1) disa ve yukari tasar: olculen zarf (z >= 8,4'te |x| <= 7,30; z >= 8,7'de <= 7,07; tepe 9,35) + 1 mm
    for sg_ in (1, -1):
        # yay s 46,7 eksenli, yaricapi 11 mm: uc dilimlerde (eksenden 7..12 mm) disa tasma 4,5 mm daha az
        for (sa, sb), dx_ in (((45.5, 46.0), -.45), ((46.0, 47.4), 0.0), ((47.4, 47.9), -.45)):
            for (xa, xb), (za, zb) in (((6.0, 7.40), (7.5, 8.75)), ((6.0, 7.17), (8.75, 9.5))):
                x0_, x1_ = sorted((sg_ * xa, sg_ * (xb + dx_)))
                eng.hacim('YAY_SIKISMA_' + ('RL' if sg_ > 0 else 'RR'), Q(x0_, sa, za), Q(x1_, sb, zb))
    def pede(p_):
        """Lehimli / serbest ucu en yakin gercek parca yuzeyine oturtur (4 mm icindeyse): tel havada bitmez, pedin ustunde biter."""
        p_ = Vector(p_)
        en_ = None
        for loc_, nor_, idx_, dist_ in eng.bvh.find_nearest_range(p_, .4):
            if not eng.adlar[idx_].startswith(('PIL_CIKIS', 'YAY_SIKISMA', 'ALET_YOLU')) and (en_ is None or dist_ < en_[1]):
                en_ = (loc_.copy(), dist_)
        return en_[0] if en_ is not None else p_

    def pede_uc(uc):
        """Serbest uc (nokta, yon | yonler): nokta pede oturur; yuzeye yatik cikis yonu yuzeyden en az 27 derece kaldirilir."""
        p0 = Vector(uc[0])
        p1 = pede(p0)
        hh = eng.bvh.find_nearest(p1, .05)
        nrm = None
        if hh[0] is not None and (p1 - p0).length > 1e-4:
            nrm = (p0 - p1).normalized()                  # yuzeyden disari: eski (havadaki) uca dogru
        elif hh[0] is not None:
            nrm = hh[1].normalized()

        def kaldir(a_):
            a_ = Vector(a_).normalized()
            if nrm is None:
                return a_
            if nrm.dot(a_) < -.2 and (p1 - p0).length <= 1e-4:
                return a_                                 # normal yonu belirsiz (uc zaten yuzeyde): dokunma
            e_ = a_.dot(nrm)
            return (a_ + nrm * (.5 - e_)).normalized() if e_ < .45 else a_
        yon_ = uc[1]
        yon_ = [kaldir(v_) for v_ in yon_] if isinstance(yon_, (list, tuple)) and not isinstance(yon_, Vector) else kaldir(yon_)
        return (p1, yon_) + tuple(uc[2:])
    for s_ in S.values():
        if s_['tip'] in ('lehim', 'vida'):
            s_['p'] = tuple(pede(s_['p']))
    rota = Rota(eng)
    rota.fisler(S)
    with open(NETLIST, encoding='utf-8') as f:
        NL = json.load(f)
    if moduller.SERIT:                                    # Pi seridi: K_PI, K_USBC, K_USB duser, K_BEYIN gelir (elektrik/denetim.py ile ayni kural)
        sys.path.insert(0, os.path.dirname(NETLIST))
        import denetim
        denetim.yapi_kur(NL, NL['yapilar']['pi_seridi'])
    OPS = moduller.OPSIYON
    FIS = {f['ad']: f for f in NL['fisler'] if 'opsiyon' not in f or any(OPS.get(k_) for k_ in ([f['opsiyon']] if isinstance(f['opsiyon'], str) else f['opsiyon']))}
    D = {}

    def dm(grup):
        if grup not in D:
            D[grup] = Demet(coll, grup, S)
        return D[grup]
    A_ = anch
    hata_yol = []
    KAYIT = []

    KUY = {}

    def cikis(uc, r, R):
        """Ucun (E, D, kuyruk sonu noktasi): soket ise fis geometrisinden, degilse serbest nokta."""
        if isinstance(uc[0], str):
            s = S[uc[0]]
            sp = demet.FIS[s['tip']]
            p, a = Vector(s['p']), Vector(s['a'])
            lehim = s['tip'] in ('lehim', 'vida')
            L = 0.0 if lehim else sp['L']
            kmin = KISA_KUYRUK.get(uc[0], demet.KUYRUK_MIN)
            kuy = (.4 if lehim else kmin + sp.get('bot', 0.0)) + .15
            KUY[uc[0]] = .45 if lehim else max(kmin + .03, sp.get('bot', 0.0) + .5)
            if len(uc) > 1 and uc[1]:                    # acili fis: kablo fisin yanindan cikar
                Rm = demet.cerceve(a, Vector(s['u']))
                w, d_, h_ = sp['aci']
                loc = {'x+': Vector((1, 0, 0)), 'x-': Vector((-1, 0, 0)), 'z+': Vector((0, 0, 1)), 'z-': Vector((0, 0, -1))}[uc[1]]
                E = p + Rm @ (loc * ((w / 2) if uc[1][0] == 'x' else (h_ / 2)) + Vector((0, d_ / 2, 0)))
                Dv = (Rm @ loc).normalized()
                return E, Dv, E + Dv * (kuy + R * 1.2)
            return p + a * L, a, p + a * (L + kuy + R * 1.2)
        p, a = Vector(uc[0]), Vector(uc[1]).normalized()
        return p, a, p + a * (.4 + R * 1.05)

    def cek(grup, kod, A, B, via=(), sinif='modul', kanalda=False, r=None, etiket=None, bol=(), ad=None, kuy=(None, None), muaf=None, ser=(1.1, 1.1), sabit=None, tohum=None, cikis_yolu=None, cikis_don=0, ped=True, cift=None, duz_b=.45, Rk=None, Rs=None):
        if grup == 'saha':                               # saha kablosu, kat ucundan (yoksa sahibi modulden) cikar: dugum kb_<modul>_<ad>. X6 fanin, X7 kaput seridinin kendi teli: modulle birlikte sokulur
            grup = {'X4L': 'arka', 'X4R': 'arka', 'X6': 'hava', 'X7': 'kaput'}.get(kod, 'kat')
        f = FIS.get(kod)
        if f is None and kod in NL_AD:
            return None                                  # opsiyonu kapali
        kb = (f or {}).get('kablo') or {}
        r = r or (kb.get('demet_cap_mm', 2.5) / 20.0)
        kind = tur_of(kod)
        Rlim = kb['bukulme_mm'] / 10.0 if kb.get('bukulme_mm') else 2 * demet.YARICAP_ORAN * r      # elektrik/fisler.md 'Bukulme' sutunu
        Rlim = Rs or Rlim                                # Rs: kablonun kaputa sabit bolumunun siniri; hareketli bolum Rk ile kose kose verilir ve ayrica olculur
        R = Rlim * 1.03 + (cift or 0)                    # cift tel: ic taraftaki tel de sinirin ustunde kalsin
        r_tel, r = r, r + (cift or 0)                    # cozucu ve aralik olcumu iki telin dis zarfiyla
        if ped:
            A, B = [uc if isinstance(uc[0], str) else pede_uc(uc) for uc in (A, B)]
        for uc in (A, B):
            if isinstance(uc[0], str) and uc[0] not in S:
                print("KABLO %s: soket yok: %s" % (kod, uc[0]))
                return None
        if any(not isinstance(u[0], str) and isinstance(u[1], (list, tuple)) for u in (A, B)):      # serbest (lehimli) uc icin aday cikis yonleri: en iyisi secilir
            ya = A[1] if (not isinstance(A[0], str) and isinstance(A[1], (list, tuple))) else [None]
            yb = B[1] if (not isinstance(B[0], str) and isinstance(B[1], (list, tuple))) else [None]
            en = None
            rota.kendi = tuple(u[0] for u in (A, B) if isinstance(u[0], str))
            for da_ in ya:
                for db_ in yb:
                    A2 = A if da_ is None else (A[0], da_)
                    B2 = B if db_ is None else (B[0], db_)
                    Ea, Da, Pa = cikis(A2, r, R)
                    Eb, Db, Pb = cikis(B2, r, R)
                    ka0 = KUY.get(A2[0], .45) if isinstance(A2[0], str) else .45
                    kb0 = KUY.get(B2[0], .45) if isinstance(B2[0], str) else .45
                    yy, a_, c_ = rota.gevset([Ea, Ea + Da * (ka0 + .05), Eb + Db * (kb0 + .05), Eb], Da, Db, ka0, kb0, R, r, tohum=kod, tur=300)
                    pu_ = 60 * a_ + 60 * c_ + demet.uzunluk(yy)
                    if en is None or pu_ < en[0]:
                        en = (pu_, A2, B2, yy)
            A, B = en[1], en[2]
            tohum = en[3][2:-2]
        Ea, Da, Pa = cikis(A, r, R)
        Eb, Db, Pb = cikis(B, r, R)
        dur = [Pa] + [Vector(v) for v in via] + [Pb]
        ara = []
        for i in range(0 if (sabit is not None or tohum is not None) else len(dur) - 1):
            sr = (ser[0] if i == 0 else (1.3 if kanalda else .15), ser[1] if i == len(dur) - 2 else (1.3 if kanalda else .15))
            if kanalda and len(dur) - 4 <= i < len(dur) - 2:
                yol = []                                  # kanal ici duz serit
            else:
                yol = rota.yol(dur[i], dur[i + 1], r, ser=sr)
                if yol is None:
                    hata_yol.append(kod)
                    print("KABLO %s: yol bulunamadi (%s -> %s); duz cekildi" % (kod, [round(c, 1) for c in dur[i]], [round(c, 1) for c in dur[i + 1]]))
                    yol = []
            ara += [dur[i]] + yol
        ka_ = KUY.get(A[0], .45) if isinstance(A[0], str) else .45
        kb_ = KUY.get(B[0], .45) if isinstance(B[0], str) else duz_b      # duz_b: serbest ucun onunde duz kalacak boy (etiket yeri)
        if sabit is not None:
            ara = [Vector(v) for v in sabit]
        elif tohum is not None:                          # elle verilen baslangic yolu (kose noktalari): cozucu buradan gevsetir
            ara = [Ea + Da * (ka_ + .05)] + [Vector(v) for v in tohum] + [Eb + Db * (kb_ + .05)]
        else:
            ara.append(dur[-1])
            ara = rota.duzelt([Ea] + ara + [Eb], R, r, ((Ea, ser[0] + R), (Eb, ser[1] + R)) + tuple((Vector(v), 1.3) for v in via), kor=via[-3:-1] if kanalda else via)[1:-1]
        if cikis_yolu is not None and kanalda:           # kanal seridinden sonraki yol elle tohumlanir (A* yolu yerine)
            j_ = max(j for j, q in enumerate(ara) if (q - Vector(via[-2])).length < 1e-4)
            ara = ara[:j_ + 1] + [Vector(v) for v in cikis_yolu] + [Eb + Db * (kb_ + .05)]
        tam = [Ea] + ara + [Eb]
        rota.kendi = tuple(u[0] for u in (A, B) if isinstance(u[0], str))
        ol = rota.olcum(tam, R, r, ka_, kb_)
        if sabit is None and (ol[0] > 1e-4 or ol[1] > 1e-6):
            don = list(via[-3:-1]) if kanalda else []          # kanal seridinin iki ucu yerinde kalir; giris / cikis serbest
            don += list(cikis_yolu[:cikis_don]) if cikis_yolu else []
            yeni, ac_, cp_ = rota.gevset(tam, Da, Db, ka_, kb_, R, r, don=don, tohum=kod)
            for dn in (1, 2, 3, 4, 5):
                if ac_ < 1e-4 and cp_ < 1e-6:
                    break
                y2, a2, c2 = rota.gevset(yeni, Da, Db, ka_, kb_, R, r, don=don, tohum="%s/%d" % (kod, dn), tur=2500 if dn < 3 else 6000)
                if 60 * a2 + 60 * c2 < 60 * ac_ + 60 * cp_:
                    yeni, ac_, cp_ = y2, a2, c2
            print("  GEVSET %-7s acik %.2f -> %.2f cm, carpisma %.2f -> %.2f, kose %d -> %d" % (kod, ol[0], ac_, ol[1], cp_, len(tam) - 2, len(yeni) - 2))
            ara = yeni[1:-1]
        elif sabit is not None and (ol[0] > 1e-4 or ol[1] > 1e-6):
            print("  SABIT  %-7s acik %.2f cm, carpisma %.2f" % (kod, ol[0], ol[1]))
        kuy = tuple(KISA_KUYRUK.get(u[0]) if v is None and isinstance(u[0], str) else v for u, v in zip((A, B), kuy))
        d_ = dm(grup)
        d_.kablo(kod, kind, A, B, ara=ara, r=r_tel, R=Rk or R, Rlim=Rlim, cift=cift, etiket=etiket, bol=bol, ad=ad or (f or {}).get('not', kod), kuy=kuy, muaf=muaf)
        k = d_.kablolar[-1]
        print("  KOSE %-7s %s" % (kod, " ".join("(%.1f,%.1f,%.1f)" % (q.x, o.s_of(q), q.z) for q in k['kose'])))
        k['duzhat'] = sabit is not None and len(sabit) == 0
        rota.ekle(k['pts'], r)
        KAYIT.append((grup, kod, sinif, kanalda, k, A, B, f))
        return k
    NL_AD = {f['ad'] for f in NL['fisler']}
    KN = tt.KANAL
    ks0, ks1 = KN['on']['s'][0], KN['arka']['s'][1]

    def serit(kod, s_gir, s_cik, agiz=True):
        """Kanal seridi: ic (acik) yandan capraz giris + serit + ucundan duz cikis."""
        x, z = SERIT[kod]
        yn = 1 if s_cik > s_gir else -1
        return ([Q(KN['on']['x'][0] - .9, s_gir - yn * 2.5, z)] if agiz else []) + [Q(x, s_gir, z), Q(x, s_cik, z), Q(x, s_cik + yn * .5, z)]

    def sp(ad):
        p = Vector(S[ad]['p'])
        return p.x, o.s_of(p), p.z
    def usb_var(ad, yon):
        Rm = demet.cerceve(Vector(S[ad]['a']), Vector(S[ad]['u']))
        return max(('x+', 'x-'), key=lambda v: (Rm @ Vector((1 if v == 'x+' else -1, 0, 0))).dot(yon))
    # ===================================================================== SASI
    # guc uclari: iki AYRI 12 AWG silikon tel (her biri O4,5 mm): yaricap kurali tek telin capina gore (demet degil)
    CIFT = .30                                           # arti ve eksi tel eksenleri merkez hattin 3 mm iki yaninda: teller arasi 1,5 mm bosluk (XT60 pim araligi 7,2 mm)
    jb = sp('GUC_JBAT')
    # pil ucu: paketin arka ust kenarindan cikan KENDI esnek teli (lehim pedi degil; uc paket yuzeyinden 0,8 mm acikta baslar); cikis yonu serbest: fis eksenine tek yayla (>= 36,5 mm) baglanan yon secilir
    cek('pil', 'J_BAT', (Q(-5.3, 33.95, 5.1), [Vector(v) for v in ((.15, .66, .73), (.1, .7, .7), (.2, .62, .76), (.17, .72, .67), (.12, .6, .79), (.22, .68, .7), (0, .866, .5), (.2, .85, .5))]),
        ('GUC_JBAT',), sinif='sasi', r=.225, ped=False, cift=CIFT)
    cek('pil', 'J_BAL', (Q(-4.0, 33.75, 5.0), Yv), ('GUC_JBAL',), sinif='sasi')
    cek('pil', 'J_NTC', (Q(-3.2, 33.75, 5.0), Yv), ('GUC_JNTC',), sinif='sasi')
    je, ep = sp('GUC_JESC'), sp('esc_pwr')
    cek('sasi', 'J_ESC', ('esc_pwr',), ('GUC_JESC',), sinif='sasi', r=.225, sabit=[Q(ep[0], 18.0, ep[2]), Q(je[0], 18.0, je[2])], cift=CIFT)
    for kod, a_, b_ in (('M_A', 'esc_motor0', 'motor_tab0'), ('M_B', 'esc_motor1', 'motor_tab1'), ('M_C', 'esc_motor2', 'motor_tab2')):
        cek('sasi', kod, (a_,), (b_,), sinif='sasi', ser=(1.4, 1.4))
    cek('sasi', 'J_ESCS', ('GUC_JESCS',), ('esc_signal',), sinif='sasi')
    cek('sasi', 'J_STEER', ('GUC_JSTEER',), ('servo_lead',), sinif='sasi')
    cek('sasi', 'J_HALL', ('GUC_JHALL',), ('hall',), sinif='sasi', sabit=[Q(4.8, 24.78, 7.27), Q(3.0, 24.02, 6.87), Q(.68, 27.7, 6.86), Q(-.96, 35.89, 6.98), Q(-1.35, 35.95, 5.02)])      # kat levhasinin ALTINDAN, diferansiyelin sabit ust plakasina yatik (plaka donen disliyi orter), arkadan sensore iner
    # ===================================================================== SAHA: kanal
    x1 = sp('ANA_X1')
    f1 = sp('ZF_X1')
    # cikis tohumu: klips U1'in park klipsinin takma yoluna girmesin (montaj_test)
    cek('saha', 'X1', ('ANA_X1',), ('ZF_X1',), via=serit('X1', 16.2, ks0 + 1.4, agiz=False), sinif='saha', kanalda=True,
        cikis_yolu=[Q(7.47, 10.0, 9.62), Q(8.05, f1[1], f1[2])], cikis_don=2)      # kanaldan duz cikar, asagi inerken ZONE_F'nin sol kenarina doner
    p2 = sp('ZR_X2')
    cek('saha', 'X2', ('ANA_X2',), ('ZR_X2',), via=serit('X2', KN['arka']['s'][0] + 3.9, ks1 + .1), sinif='saha', kanalda=True,
        cikis_yolu=[Q(7.72, p2[1], p2[2])], cikis_don=1)               # yayin disindan, kanal hizasinda inip tek 90 derece yayla fise
    p5 = sp('PORT_X5')
    cek('saha', 'X5', ('ANA_X5',), ('PORT_X5',), via=serit('X5', KN['arka']['s'][0] + 4.3, ks1 + .1), sinif='saha', kanalda=True,
        cikis_yolu=[Q(7.4, 47.3, 9.3), Q(7.9, 49.4, 8.8)], cikis_don=1)      # yay (sikisinca disa yatar) gecilene kadar kanal hizasinda; sonra arka kirisin ALTINDAN port fisine
    pu = sp('pi_usb0')
    cek('saha', 'U1', ('pi_usb0', usb_var('pi_usb0', -Yv)), ('cam_front_usb',), via=serit('U1', pu[1] - 4.2, ks0 - .1), sinif='saha', kanalda=True,
        cikis_yolu=[Q(7.95, 9.35, 8.72), Q(4.3, 7.9, 2.3), Q(0, 2.3, 1.6), Q(0, 2.2, 2.9)], cikis_don=1)      # ZONE_F'nin ve fislerinin ALTINDAN kameraya: one bakan fislerin onu acik kalir
    cek('saha', 'U2', ('pi_usb2', usb_var('pi_usb2', Yv)), ('cam_rear_usb',), sinif='saha')       # arka kanal parcasi kuleden once biter: U2 kanala girmez
    # ===================================================================== SAHA: kanalsiz
    cek('saha', 'X3L', ('ANA_X3L',), ('YL_X3',), sinif='saha')
    cek('saha', 'X3R', ('ANA_X3R',), ('YR_X3',), sinif='saha')
    # X4: yuzgec fisi (eklentiler.py) davlumbazin ICINDE, ZONE_R disinda: kablo davlumbaz ic yan duvarini (|x| 9,75) gecmek zorunda.
    # Duvarda gecit yarigi ISTENIYOR (govde.py; merkez |x| 9,75, s 49,7, z 10,8; 17 x 8 mm, ust kenara acik U): cozucu oradan gecer,
    # denetim yarik acilana kadar 'GECIS X4L/X4R x liner' yazmaya devam eder.
    for sg_ in (1, -1):
        rota.delik.append((Q(sg_ * 9.75, 49.7, 10.8), .7, 'liner_R'))
    cek('saha', 'X4L', ('ZR_X4L',), ('ZL_X4',), sinif='saha',
        tohum=[Q(5.6, 49.9, 6.6), Q(7.7, 50.5, 7.4), Q(7.7, 50.6, 10.7), Q(9.9, 49.7, 10.8)])        # ZONE_R -> kuyruk kesitinin ic yani -> panel agzi -> yuzgec cekirdegi alti
    cek('saha', 'X4R', ('ZR_X4R',), ('ZR_X4_R',), sinif='saha')
    # X6: fanin kendi teli. On perdenin gecidinden (hava_tipa, O3,4 mm delik) dik gecer
    from havalandirma import GECIT
    cek('saha', 'X6', ('ANA_X6',), ('fan_emis',), sinif='saha', tohum=[Q(3.6, 19.0, 8.9), Q(GECIT['x'], 17.3, GECIT['z']), Q(GECIT['x'], 14.2, GECIT['z']), Q(4.6, 12.7, 9.6)])
    # X7: orta kaput (acilir). Tek kablo: LED seridinin ucu (LED_KAPUT) -> kaputun ic yuzunde sabit U (yaricap >= 22 mm = 5 x cap) -> klips (mentese
    # ekseninin 7,5 mm onunde, eksene paralel) -> esneyen bolum (yaricap >= 44 mm = 10 x cap) -> ANA_X7. Kaput acilinca klipsteki yon degismez, ~12 mm yukselir.
    # Esneyen bolum (KOSE listesi: yaricap 44,2 mm): ANA_X7 -> tirmanirken sokum kolunun disina 0,8 mm acilir -> ESP32 modulunun ustunden
    # ve mentese dilinin altindan (2,8 mm) gecip mentese ekseni boyunca klipse. Dinlenmedeki kola aralik 0,17 mm; kol 10 dereceden sonra bu esnek kabloyu yukari iter.
    lk, a7 = sp('LED_KAPUT'), sp('ANA_X7')
    ks_ = X7_KLIPS[1]
    X7_SABIT = [(lk[0] - .8, lk[1], lk[2]), (lk[0] - 2.1, ks_ - 4.47, lk[2]), (-2.45, ks_ - 4.47, 12.74), (-2.45, ks_, 12.86)]
    X7_YOL = [(1.87, 33.05, 12.86), (3.13, 32.80, 12.78), (4.02, 32.46, 12.62), (4.78, 32.04, 12.33), (5.44, 31.57, 11.89), (5.96, 31.03, 11.34),
              (6.31, 30.44, 10.74), (6.49, 29.76, 10.14), (6.53, 29.00, 9.63), (6.50, 28.14, 9.26), (6.45, 27.24, 9.08)]
    assert (Vector(a7) - Vector((6.45, 24.68, 9.08))).length < .02, 'ANA_X7 yeri degisti: X7_YOL yeniden hesaplanmali'
    kx7 = FIS['X7']['kablo']
    R7, R7s = kx7['bukulme_mm'] / 10, kx7['sabit_bukulme_mm'] / 10
    x7 = cek('saha', 'X7', ('LED_KAPUT',), ('ANA_X7',), sinif='saha', etiket='hood', bol=[(Q(1.05, ks_, X7_KLIPS[2]), None)], sabit=[Q(*p) for p in X7_SABIT + X7_YOL],
             Rs=R7s, Rk=[R7s * 1.01] * (1 + len(X7_SABIT)) + [R7 * 1.03] * (len(X7_YOL) + 1))
    x7['bolum'] = [('mentese', demet.yuvarla([Q(*X7_KLIPS)] + [Q(*p) for p in X7_YOL] + [x7['pts'][-1]], R7 * 1.03)[1], R7)]
    print("  X7 mentese bolumu: en kucuk yaricap %.2f cm (sinir %.2f), sabit bolum %.2f cm (sinir %.2f)" % (x7['bolum'][0][1], R7, x7['rmin'], R7s))
    # ===================================================================== MODUL ICI
    def nokta(mod, ad):
        v = A_.get(mod, {}).get(ad)
        return Vector(v) if v is not None else None
    h0, h3 = nokta('isiklar', 'led_head0'), nokta('isiklar', 'led_head3')
    if h0 is not None:
        cek('on', 'F_L1', ('ZF_FL1',), (h0, Yv))
    for i in (1, 2, 3, 4):
        cek('on', 'F_P%d' % i, ('ZF_FP%d' % i,), ('park_F%d' % i,))
    cek('on', 'F_E5', ('ZF_FE5',), ('ir_gun',))
    if OPS['kalkan'] and 'srv_shield' in S:
        cek('on', 'F_E1', ('ZF_FE1',), ('srv_shield',))
    if h3 is not None:
        sg3 = -1 if h3.x > 0 else 1
        # stop bandinin bas ucu tasiyici kolu + tampon + davlumbaz arasinda kapali (her yonde aciklik <= 1 mm, kablo O3,2): tel bas pedine lehimlenir,
        # seridin arkasindan 12 mm iceri gelir ve oradaki cepten (aciklik 3,3 mm) asagi-iceri cikar
        # yol: ZONE_R sol ust kenari -> davlumbazin ic yaninda arkaya doner -> davlumbaz ile tampon arasindan disari-yukari, seride cikar (yol elle: cozucu davlumbazin icinden gecen kisayola kaciyor)
        uc4, yn4 = pede_uc((h3 + Vector((sg3 * 1.2, 0, .45)), Vector((sg3 * .81, -.3, -.5))))
        yn4 = Vector(yn4).normalized()
        cek('arka', 'R_L4', ('ZR_RL4',), (uc4, yn4),
            sabit=[Q(8.094, 48.99, 7.65), Q(9.779, 48.814, 6.904), Q(8.766, 48.634, 3.634), Q(7.988, 52.404, 3.491), Q(10.281, 52.615, 8.232), Q(10.833, 52.594, 9.507)]
            if OPS['yuzgec_servo'] else                                      # servo ve itme teli olagan yolu kapatir: servonun altindan, tampon ile tel arasindan
            [Q(7.332, 48.99, 7.65), Q(8.268, 48.862, 7.391), Q(9.544, 49.756, 6.969), Q(9.486, 51.324, 7.231), Q(10.314, 52.717, 8.164), Q(11.536, 51.763, 9.49), uc4 + yn4 * .801], ped=False,
            kuy=(None, .17) if OPS['yuzgec_servo'] else (None, None))         # servoda lehim ucunun duz boyu 1,7 mm: son kivrim ancak boyle 5 x cap'ta kalir
    for i in (1, 2, 3, 4):
        pr_ = Vector(S['park_R%d' % i]['p'])
        cek('arka', 'R_P%d' % i, ('ZR_RP%d' % i,), (pr_, Vector((-1 if pr_.x > 0 else 1, 0, 0))) if i in (1, 4) else ('park_R%d' % i,),
            duz_b=2.2 if i == 1 else .45)      # R_P1 etiketinin tek gorunen yeri sensorun onu: orada kablo duz gelsin
    cp_ = nokta('elektronik', 'port_led')
    if cp_ is not None:
        cek('arka', 'R_HALKA', (nokta('isiklar', 'led_halka'), Vector((0, -1, -.8))), (cp_, Vector((-1, 0, .3))))      # stop bandindan halka kuyrugu: iki ucu lehimli
    if OPS['hava_freni'] and 'srv_airbrake' in S:
        cek('arka', 'R_E2', ('ZR_RE2',), ('srv_airbrake',))
    if OPS['yuzgec_servo']:                               # servo teli X4 kuyruk fisinin 1-3. pinlerine (fisin arkasinda X4 kablosunun yaninda biter)
        for sg_, sd in ((1, 'L'), (-1, 'R')):
            if 'srv_fin_' + sd in S:
                cek('yuzgec_' + sd, 'Z%s_SRV' % sd, ('srv_fin_' + sd,), (Q(sg_ * 10.9, 49.1, 10.75), Xv * -sg_), ped=False)
    for sd, p1, p2 in (('L', 'SFL', 'SRL'), ('R', 'SRR', 'SFR')):
        for kd_, pn_ in (('Y%s_P1' % sd, p1), ('Y%s_P2' % sd, p2)):
            # sensor arkasindaki lehim ucu: tel pedden capraz cikar (yari iceri, yari karta dogru); dik cikis 90 derece donus ister, yer yok
            ps_, as_ = Vector(S['park_' + pn_]['p']), Vector(S['park_' + pn_]['a'])
            yk_ = Vector(S[kd_]['p']) - ps_
            yk_ = Vector((0, math.copysign(1, yk_.y), 0))
            cek('yan_' + sd, kd_, (kd_, usb_var(kd_, -yk_)), (ps_, (as_ + yk_ * 1.2).normalized()))
        ly = nokta('isiklar', 'led_yan_' + sd)
        if ly is not None:
            cek('yan_' + sd, 'Y%s_LED' % sd, ('Y%s_LED' % sd,), (ly - Vector((math.copysign(.3, ly.x), 0, 0)), Yv))
    cek('kat', 'K_GPS', ('ANA_KGPS',), ('GPS_K',), sabit=[])            # 4 cm duz hat: iki fis ayni eksende karsilikli
    if moduller.SERIT:
        cek('kat', 'K_BEYIN', ('ANA_KBEYIN',), ('SERIT_K',))
    if not moduller.SERIT:
        cek('kat', 'K_PI', ('ANA_KPI',), ('P5_IN',))
        cek('kat', 'K_USBC', ('P5_OUT',), ('pi_usbc', usb_var('pi_usbc', Yv)))         # 90 derece USB-C fis, kablo Pi kenari boyunca arkaya, U ile klemense
        cek('kat', 'K_USB', ('pi_usb1', 'z+'), ('ANA_USB',))
    if OPS['ses']:
        cek('kat', 'K_SPK', ('SES_SPK',), ('spk',))
        cek('kat', 'K_SES', ('PI40',) if moduller.SERIT else (Q(-3.2, 43.18, 8.25), Vector((0, .5, .87))), ('SES_K',))
    # ucuz algilayicilar (algilayici.py). Genisleme fisinden once zemin moduludur; kizilotesi alicinin uc teli modulun pedlerinden devam eder
    if OPS['dusme']:
        cek('on', 'F_EK', ('ZF_FEK',), ('zemin_on',))
        cek('arka', 'R_EK', ('ZR_REK', 'z-'), ('zemin_arka',))
        if OPS['ir_alici']:
            cek('on', 'F_IR', ('zemin_on_ir',), ('ir_alici_on',), r=.10)
            cek('arka', 'R_IR', ('zemin_arka_ir',), ('ir_alici_arka',), r=.10)
    elif OPS['ir_alici']:
        cek('on', 'F_EK', ('ZF_FEK',), ('ir_alici_on',))
        cek('arka', 'R_EK', ('ZR_REK', 'z-'), ('ir_alici_arka',))
    if OPS['isi']:
        cek('kat', 'X6_ISI', (Q(sp('ANA_X6')[0] + .235, sp('ANA_X6')[1] - 2.0, sp('ANA_X6')[2]), Vector((.6, -.8, 0))), ('ISI_K',), r=.115, ped=False)      # X6'nin 3, 5, 6, 7. gozlerindeki dort tel: fis arkasinda fan telinden ayrilir
        cek('sasi', 'J_ISIE', ('ISI_E',), ('ntc_esc',), sinif='sasi')
        # katin on yarigindan iner, levhanin ALTINDAN arkaya gider: kat kalkinca yalniz fis cekilir
        cek('sasi', 'J_ISIM', ('ISI_M',), ('ntc_motor',), sinif='sasi', tohum=[Q(8.85, 28.3, 8.81), Q(7.9, 28.4, 7.5), Q(7.9, 30.2, 6.5), Q(7.9, 33.6, 5.3), Q(6.0, 36.6, 5.8), Q(4.7, 43.05, 6.1)])
    # ===================================================================== klipsler
    # Kural: 6 cm'den uzun her serbest kablo parcasinda (kanal ici haric) en cok ~5 cm'de bir klips. Klips yalniz kablonun KENDI modulunun
    # sabit tasiyicisina (saha kablosunda iskelet / kanal / tasiyici) oturur; direk yuzeye dik iner ve ucunun (2 x 2 mm) dort kosesi ayni yuzeye
    # 0,3 mm icinde degmedikce klips konmaz (yay, mil, motor, sokulur panel, baska modul, pil cikis hacmi: yasak).
    KLIPS_ADIM = 5.0
    KLIPS_DIREK = 3.0                                     # klips govdesi + direk boyu en cok 30 mm (baski tasiyicida direkli eyer)
    EV = {'on': ('carrier_front',), 'arka': ('carrier_rear',), 'yan_L': ('carrier_side_L',), 'yan_R': ('carrier_side_R',), 'kaput': ('body_hood',),
          'hava': ('fan_govdesi', 'kopru_kanali', 'on_perde'), 'kat': ('deck_plate',), 'yuzgec_L': ('carrier_fin_L',), 'yuzgec_R': ('carrier_fin_R',),      # hava modulunde eyer kanalin kendi baski parcasi
          'sasi': ('chassis_plate', 'battery_tray', 'guc_braket', 'side_guards', 'shock_tower'),      # sasi / pil kablosunun eyeri SASI parcasinda (deck_plate govdenin: govde kalkinca kablo kopardi)
          'pil': ('battery_tray', 'chassis_plate', 'guc_braket')}                                # pil kablosu: dudaksiz acik yuva (pil her gun cikar)
    KLIPS_EGIK = 4.5                                      # duz oturma yuzeyi yoksa: tasiyicidan egik cikan baskili direk (en cok 45 mm, ucu yuzeye gomulur)
    SAHA_EV = ('frame_nodes', 'frame_hoops', 'frame_sills', 'frame_nose', 'frame_kulak', 'kanal_govde', 'carrier_front', 'carrier_rear',
               'carrier_side', 'carrier_fin', 'deck_plate')
    SANAL = ('PIL_CIKIS', 'YAY_SIKISMA', 'ALET_YOLU')
    ESNEK = {'X7': X7_KLIPS}                              # servis yayi: bu noktadaki klipsten sonrasi kaputla birlikte esner, klipslenmez

    def kanal_ici(p):
        s_ = o.s_of(p)
        return any(kd['x'][0] - .15 <= p.x <= kd['x'][1] + .15 and kd['s'][0] - .3 <= s_ <= kd['s'][1] + .3 and kd['z'][0] - .15 <= p.z <= kd['z'][1] + .25
                   for kd in KN.values())

    def pil_hacminde(p):
        s_ = o.s_of(p)
        H = PIL_HACIM
        return H['x'][0] - .3 <= p.x <= H['x'][1] + .3 and H['s'][0] - .3 <= s_ <= H['s'][1] + .3 and H['z'][0] - .3 <= p.z <= H['z'][1]

    # tornavida yollari: her vidanin basindan geriye 80 mm, O6 mm; eyer bu silindirlere giremez
    ALET = []
    for m_ in A_.values():
        for t_ in ((m_.get('baglanti') or {}).get('tutucular') or []) if isinstance(m_, dict) else []:
            if t_.get('tur') == 'vida' and t_.get('nokta') and t_.get('eksen'):
                ALET.append((Q(*t_['nokta']), -Vector(t_['eksen']).normalized()))

    def alet_yolunda(p, pay):
        for a_, d_ in ALET:
            w_ = p - a_
            if (w_).length > 8.6:
                continue
            u_ = w_.dot(d_)
            if -.3 < u_ < 8.0 and (w_ - d_ * u_).length < .3 + pay:
                return True
        return False

    def boru_yolunda(p):
        """Iskeletin karbon borulari arkadan eksenel surulur: boru ucunun arkasindaki silindirde eyer olamaz."""
        return o.s_of(p) > LON[-1][0] - .4 and abs(abs(p.x) - XL) < TR + .35 and abs(p.z - LON[-1][1]) < TR + .5

    FIN_T = [BVHTree.FromPolygons(eng._vs, [f_ for f_, a_ in zip(eng._fs, eng.adlar) if a_ == 'carrier_fin_' + y_]) for y_ in 'LR']

    def yuzgec_yolunda(p, pay):
        """Yuzgec tasiyicisi iskelete en son, 8 cm yukaridan dik iner: eyer onun ustundeki sutunda olamaz."""
        return any(t_.ray_cast(p + Vector((dx, dy, .4)), -Zv, 8.4)[0] is not None for t_ in FIN_T
                   for dx in (-pay, 0, pay) for dy in (-pay, 0, pay))

    SASI_MOD = ('M-SASI', 'PIL')
    _mod = {}

    def modul(ad):
        if ad not in _mod:
            _mod[ad] = moduller.modul_of(ad)
        return _mod[ad]

    def takma_yolunda(p, pay, ev):
        """Eyerin parcasi yerine USTTEN iner (iskelet + moduller sasiye; braket / koruma sasi plakasina). Eyerin ustundeki 10 cm'lik
        sutunda daha once takilmis sasi parcasi varsa (amortisor basi, diferansiyel...) eyer inerken ona carpar."""
        me = modul(ev)
        sasi = ev == 'chassis_plate'                      # sasinin kendi eyeri: yalniz ustune sonradan inen diferansiyelin altinda olamaz
        if sasi:
            pay -= .13
        for dx, dy in ((0, 0), (pay, 0), (-pay, 0), (0, pay), (0, -pay)):
            o_, yol_ = p + Vector((dx, dy, .02)), 0.0
            while yol_ < 10.0:
                h_ = eng.bvh.ray_cast(o_, Zv, 10.0 - yol_)
                if h_[0] is None:
                    break
                ad_ = eng.adlar[h_[2]]
                if sasi and not ad_.startswith(('center_diff', 'diff_')):
                    yol_ += h_[3] + 1e-3
                    o_ = h_[0] + Zv * 1e-3
                    continue
                if ad_ != ev and not ad_.startswith(('klips_', 'kb_', 'fis_') + tuple(SANAL)) and modul(ad_) in SASI_MOD and (me not in SASI_MOD or ad_ != 'chassis_plate'):
                    return True
                yol_ += h_[3] + 1e-3
                o_ = h_[0] + Zv * 1e-3
        return False

    PI_T = BVHTree.FromPolygons(eng._vs, [f_ for f_, a_ in zip(eng._fs, eng.adlar) if a_ == 'pi5'])

    def pi_yolunda(p, pay=.2):
        """Pi 5 kat levhasina arkadan 8 cm kayarak gelir (yol_payi.YOL): eyerin diregi bu hacimde olamaz, yoksa kesilir ve bas havada kalir."""
        return any(PI_T.ray_cast(p + Vector((dx, pay, dz)), Vector((0, -1, 0)), 8.0 + pay)[0] is not None for dx in (-pay, 0, pay) for dz in (-pay, 0, pay))

    KLIPS_KOD = [None]                                    # NTC kablolarinda z 6,4'ten yukarida eyer yok: kat levhasi oraya ustten iner

    def kart_yolunda(p):
        """GUC KARTI braketine ustten iner: kartin izinde ve cevresindeki 4 mm'de kart duzeyinden yukarida eyer olamaz."""
        G_ = tt.GUC
        return G_['x'][0] - .4 <= p.x <= G_['x'][1] + .4 and G_['s'][0] - .8 <= o.s_of(p) <= G_['s'][1] + .4 and p.z > G_['z'] - .4

    def klips_yeri(p, yon, r, evler, egik=False):
        """p'de kabloya dik yonlerde en yakin uygun yuzey: (mesafe, yon vektoru, parca, en buyuk taban araligi) ya da None.
        egik: yuzey diregin eksenine dik olmak zorunda degil (direk tasiyiciyla tek baski, ucu yuzeye gomulur)."""
        if pil_hacminde(p) or alet_yolunda(p, r + .12) or (evler == EV['sasi'] and KLIPS_KOD[0] in ('J_ISIE', 'J_ISIM') and (kart_yolunda(p) or p.z > 6.4)) or (KLIPS_KOD[0] == 'K_SES' and p.z > 9.0):      # K_SES: T3 kirisinin altinda eyer yok
            NEDEN['alet'] = NEDEN.get('alet', 0) + 1
            return None
        lim = KLIPS_EGIK if egik else KLIPS_DIREK
        kom = eng.bvh.find_nearest(p, r + .075)           # yatak duvarlari (r + 0,6 mm) icin yer
        u = yon.orthogonal().normalized()
        v = yon.cross(u).normalized()
        en = None
        yonler = [u * math.cos(2 * math.pi * i / 48) + v * math.sin(2 * math.pi * i / 48) for i in range(48)]
        yak = None                                        # kendi tasiyicisinin en yakin noktasina dogru (izgara yonleri ince cubugu kacirabilir)
        for loc_, nor_, idx_, dist_ in eng.bvh.find_nearest_range(p, lim):
            if eng.adlar[idx_].startswith(evler) and (yak is None or dist_ < yak[1]):
                yak = (loc_.copy(), dist_)
        if yak is not None:
            dy = yak[0] - p
            dy = dy - yon * dy.dot(yon)
            if dy.length > 1e-3:
                yonler.insert(0, dy.normalized())
        for d in yonler:
            hh = eng.bvh.ray_cast(p, d, lim)
            if hh[0] is not None and kom[0] is not None and (kom[0] - p).normalized().dot(d) > -.5:
                NEDEN['yatak'] = NEDEN.get('yatak', 0) + 1      # yatagin yan duvari / tabani komsu parcaya girerdi (yalniz acik agiz tarafi yakin olabilir)
                continue
            if hh[0] is None or hh[3] < r + .08:
                NEDEN['bos' if hh[0] is None else 'yakin'] = NEDEN.get('bos' if hh[0] is None else 'yakin', 0) + 1
                continue
            ad_ = eng.adlar[hh[2]]
            if ad_.startswith(SANAL) or not ad_.startswith(evler) or (ad_ == 'side_guards' and KLIPS_KOD[0] in ('J_ISIE', 'J_ISIM')) or pil_hacminde(hh[0]) or abs(hh[1].dot(d)) < (.3 if egik else .8):
                nd_ = 'egik' if ad_.startswith(evler) else 'baska:' + ad_
                NEDEN[nd_] = NEDEN.get(nd_, 0) + 1
                continue
            side = yon.cross(d).normalized()
            fark = 0.0
            for sa, sb in ((-.08, -.08), (.08, -.08), (-.08, .08), (.08, .08)):          # direk ucu 2 x 2 mm
                h2 = eng.bvh.ray_cast(p + side * sa + yon * sb, d, lim + .8)
                if h2[0] is None or eng.adlar[h2[2]] != ad_:
                    fark = 9.0
                    break
                fark = max(fark, abs(h2[3] - hh[3]))
            if fark > (.6 if egik else .03):
                NEDEN['kose'] = NEDEN.get('kose', 0) + 1
                continue
            if any(boru_yolunda(p + d * (hh[3] * i_ / 8)) for i_ in range(9)):
                NEDEN['boru'] = NEDEN.get('boru', 0) + 1
                continue
            if not ad_.startswith('carrier_fin') and any(yuzgec_yolunda(p + d * (hh[3] * i_ / 4), r + .25) for i_ in range(5)):
                NEDEN['yuzgec'] = NEDEN.get('yuzgec', 0) + 1
                continue
            if any(alet_yolunda(p + d * (hh[3] * i_ / 8), .16) for i_ in range(9)):      # direk de tornavida yolunun disinda
                NEDEN['alet'] = NEDEN.get('alet', 0) + 1
                continue
            if ad_ == 'deck_plate' and not -4.4 < hh[0].x < 8.0 and min(o.s_of(p), o.s_of(hh[0])) - .45 < 37.27 < max(o.s_of(p), o.s_of(hh[0])) + .45:      # levhanin baski derzi (tools/baski.py BOL): eyer ikiye bolunur; pil agzinda derz eyerin cevresinden dolasir (DERZ_CEP)
                NEDEN['derz'] = NEDEN.get('derz', 0) + 1
                continue
            if ad_ == 'deck_plate' and any(pi_yolunda(p + d * (hh[3] * i_ / 8)) for i_ in range(9)):
                NEDEN['pi'] = NEDEN.get('pi', 0) + 1
                continue
            if any(takma_yolunda(p + d * (hh[3] * i_ / 2), r + .2, ad_) for i_ in range(3)):
                NEDEN['takma'] = NEDEN.get('takma', 0) + 1
                continue
            if en is None or hh[3] < en[0]:
                en = (hh[3], d * hh[3], ad_, fark, hh[0].copy())
        return en
    def plakada(q, r):
        """q, orta diferansiyelin SABIT karbon ust plakasina yatiyor mu (plaka donen ana disliyi orter; aralik en cok 0,8 mm)?"""
        h = eng.bvh.ray_cast(q, Vector((0, 0, -1)), r + .08)
        return h[0] is not None and eng.adlar[h[2]] == 'center_diff' and h[0].z > 6.6 and h[1].z > .9
    # kablo etiketinin tek bos yeri (a fisinden cm): klips buraya konmaz. R_L4'te kablonun baska her yerinde etiket vidaya, davlumbaza ya da komsu eyere giriyor
    # X6_ISI: klips ortada durunca 8 cm'lik kabloda gorunur tek yer kapaniyordu
    # X3R: eyer GPS modulunun inis yolunda, X4L: arka tasiyicinin ve kulagin icinde kaliyordu
    ETIKET_BOS = {'R_L4': (3.3, 5.4), 'X6_ISI': (3.2, 5.4), 'X3R': (1.6, 3.8), 'X4L': (4.4, 6.8)}
    klips_rapor, klips_max, klips_egik = [], 0.0, []
    EYER_P = []
    NEDEN = {}
    KIT_YUZEY = ('chassis_plate', 'side_guards')
    for grup, kod, sinif, kanalda, k, A, B, f in KAYIT:
        if k['L'] < 6.0:
            continue
        # X3L'nin eyeri cemberden sarkarsa cember borulara inerken boruya carpiyor (montaj_test): kat levhasina kurulur
        evler = ('body_hood',) if kod in ESNEK else (tuple(e_ for e_ in SAHA_EV if (e_ != 'carrier_fin' or kod.startswith('X4')) and (kod, e_) != ('X3L', 'frame_hoops')) + (('fan_govdesi', 'on_perde') if kod == 'X6' else ()) if sinif == 'saha' else EV.get(grup, ()))      # yuzgec takimi ayri takilir: yalniz kendi kablosunu tutar
        smp = demet.ornekle(k['pts'], .25)
        n = len(smp)
        yol_ = [0.0]
        for q0, q1 in zip(smp, smp[1:]):
            yol_.append(yol_[-1] + (q1 - q0).length)
        ser = [kanal_ici(q) for q in smp] if kanalda else [plakada(q, k['r']) for q in smp] if kod == 'J_HALL' else [False] * n
        if kod == 'J_HALL' and any(ser):                  # plakaya yatan kisim boyunca yapisir: kayda plakaya en yakin nokta gecer
            js_ = [j for j in range(n) if ser[j]]
            q_ = min((smp[j] for j in js_), key=lambda q: eng.bvh.ray_cast(q, Vector((0, 0, -1)), 1.0)[3])
            moduller.tutucu('k_J_HALL_plaka', 'yapistirma', 'kb_sasi_J_HALL', 'center_diff', [round(q_.x, 3), round(o.s_of(q_), 3), round(q_.z - k['r'], 3)], [0, 0, -1],
                            'kablo diferansiyelin ust plakasina yatik yapistirilir (%d mm); plaka donen disliyi orter' % round((yol_[js_[-1]] - yol_[js_[0]]) * 10), 'tezgah')
            print("  PLAKA J_HALL %.1f cm yatik" % (yol_[js_[-1]] - yol_[js_[0]]))
        esn_ = min(range(n), key=lambda j: (smp[j] - Q(*ESNEK[kod])).length) if kod in ESNEK else None
        if esn_ is not None:
            ser = [j > esn_ + 5 for j in range(n)]
        # serbest parcalar: [i0, i1] (uclar fis / lehim ya da kanal agzi: ikisi de destek)
        parcalar, i = [], 0
        while i < n:
            if ser[i]:
                i += 1
                continue
            j = i
            while j + 1 < n and not ser[j + 1]:
                j += 1
            parcalar.append((i, j))
            i = j + 1
        destek, konan, bos = [], 0, []
        KLIPS_KOD[0] = kod
        for i0_, i1_ in parcalar:
            Lp = yol_[i1_] - yol_[i0_]
            if Lp < 6.0:
                continue
            yerler = [i0_, i1_]
            gec = {}                                      # ornek no -> klips yeri (bir kez hesaplanir)

            def yer_(j, egik=False):
                if (j, egik) not in gec:
                    yon_ = (smp[j + 1] - smp[j - 1]).normalized()
                    gec[(j, egik)] = (yon_, klips_yeri(smp[j], yon_, k['r'], evler, egik))
                return gec[(j, egik)]
            while True:                                   # en uzun desteksiz araligi, ortasina en yakin uygun yere klips koyarak bol
                yerler.sort()
                ar = sorted(((yol_[b_] - yol_[a_], a_, b_) for a_, b_ in zip(yerler, yerler[1:])), reverse=True)
                kondu = False
                for boy, a_, b_ in ar:
                    if boy <= KLIPS_ADIM:
                        break
                    orta = (yol_[a_] + yol_[b_]) / 2 if grup != 'pil' else yol_[b_] - 2.5      # pil teli: klips, bosta bekleyen fis ucuna yakin
                    eb_ = ETIKET_BOS.get(kod, (0, 0))
                    if esn_ is not None and konan == 0:       # ilk klips esneyen bolumun basinda
                        orta = yol_[esn_]
                    aday = [j for j in range(a_ + 1, b_) if 1 <= j < n - 1 and min(yol_[j] - yol_[a_], yol_[b_] - yol_[j]) >= 1.2 and not eb_[0] < yol_[j] < eb_[1]]
                    sira_ = sorted(aday, key=lambda j: abs(yol_[j] - orta))
                    for j, eg_ in [(j, False) for j in sira_] + [(j, True) for j in sira_]:
                        if any((smp[j] - q_).length < k['r'] + .5 for q_ in EYER_P):      # baska kablonun eyeri: iki yatak ic ice girmesin
                            continue
                        yon, yer = yer_(j, eg_)
                        if yer is None:
                            continue
                        dist, ay, ad_, fark, hit = yer
                        nm = D[grup].klips(smp[j], yon, 2 * k['r'], 2 * k['r'], ay, taban=(.2, .2), gom=(fark + .03) if eg_ else .025, dudak=grup != 'pil',
                                            pul=(hit, eng.bvh.find_nearest(hit)[1]) if ad_ in KIT_YUZEY else None)      # direk tasiyiciyla tek baski: ucu yuzeye 0,25 mm gomulu (egri yuzeyde aralik kalmaz)
                        dn_ = ay.normalized()                 # kokun yan yuzunun yuzeye girdigi nokta: iki parcanin bulustugu cizgi
                        ys_ = smp[j] + yon.cross(dn_).normalized() * .1
                        h3 = eng.bvh.ray_cast(ys_, dn_, dist + 1.0)
                        h3 = h3[0] if h3[0] is not None else hit
                        ara_ = [round(h3.x, 3), round(o.s_of(h3), 3), round(h3.z, 3)]
                        # baskili eyer: tasiyicinin KENDI parcasi (ayri takilmaz; kablo acik agizdan bastirilir)
                        if ad_ in KIT_YUZEY:              # hazir kitin aluminyum plakasi / yan korumasi: eyer ona BASILAMAZ, ayri basilir ve yapistirilir
                            moduller.tutucu('k_' + nm, 'yapistirma', nm, ad_, [round(c, 3) for c in (hit.x, o.s_of(hit), hit.z)], [0, 0, -1],
                                            'ayri baski: tabani %s yuzeyine epoksiyle yapisir (direk %d mm)' % ('plaka' if ad_ == 'chassis_plate' else 'yan koruma', round(dist * 10)), 'tezgah')
                        else:
                            moduller.tutucu('k_' + nm, 'yapistirma', nm, ad_, [round(c, 2) for c in (hit.x, o.s_of(hit), hit.z)],
                                            [round(c, 3) for c in ay.normalized()], 'tek baski: %s parcasinin kendi kablo eyeri (direk %d mm%s)' % (ad_, round(dist * 10), ', egik kok' if eg_ else ''), 'tezgah',
                                            butunlesik=True, arayuz=ara_)
                        if eg_:
                            klips_egik.append(nm)
                        else:
                            klips_max = max(klips_max, fark)
                        konan += 1
                        EYER_P.append(smp[j].copy())
                        EYER_P.append(smp[j] + ay * .5)
                        yerler.append(j)
                        kondu = True
                        break
                    if kondu:
                        break
                if not kondu:
                    break
            yerler.sort()
            bos.append(max(yol_[b_] - yol_[a_] for a_, b_ in zip(yerler, yerler[1:])))
        if bos:
            klips_rapor.append((kod, sinif, round(k['L'], 1), konan, round(max(bos), 1), sorted(NEDEN.items(), key=lambda kv: -kv[1])[:4]))
        NEDEN.clear()
    print("KLIPS: %d baskili eyer; duz oturanlarda taban kosesi-yuzey en buyuk aralik %.2f mm (sinir 0.30); egik koklu (yuzeye gomulu) %d: %s" % (sum(r_[3] for r_ in klips_rapor), klips_max * 10, len(klips_egik), " ".join(klips_egik)))
    for kod, sinif, L_, nk_, bos_, ned_ in klips_rapor:
        print("  KLIPS %-7s %-5s %5.1f cm  klips %d  en uzun desteksiz aralik %4.1f cm%s" % (
            kod, sinif, L_, nk_, bos_, ("  UZUN (oturacak yuzey yok: %s)" % ", ".join("%s %d" % kv for kv in ned_)) if bos_ > 6.0 else ""))
    # lehimli / serbest uclar: uc noktasi gercek bir parcanin yuzeyinde mi (ped)?
    uc_rapor = []
    for grup, kod, sinif, kanalda, k, A, B, f in KAYIT:
        for harf, uc in (('A', A), ('B', B)):
            if (kod, harf) == ('J_BAT', 'A'):
                continue                                  # pil paketinin kendi cikis teli: ped yok
            if isinstance(uc[0], str):
                s_ = S[uc[0]]
                if s_['tip'] not in ('lehim', 'vida'):
                    continue
                pu_ = Vector(s_['p'])
            else:
                pu_ = Vector(uc[0])
            en_ = None
            for loc_, nor_, idx_, dist_ in eng.bvh.find_nearest_range(pu_, 1.5):
                if not eng.adlar[idx_].startswith(SANAL) and (en_ is None or dist_ < en_[0]):
                    en_ = (dist_, eng.adlar[idx_])
            uc_rapor.append((kod, harf, en_[0] if en_ else 9.0, en_[1] if en_ else '-', (round(pu_.x, 2), round(o.s_of(pu_), 2), round(pu_.z, 2))))
    kotu = [u_ for u_ in uc_rapor if u_[2] > .03]
    print("LEHIM UCLARI: %d uc; pedi gercek yuzeyde (<= 0.3 mm) %d, acikta %d" % (len(uc_rapor), len(uc_rapor) - len(kotu), len(kotu)))
    for kod, harf, d_, ad_, yer_u in kotu:
        print("  LEHIM %-7s uc %s  en yakin parca %-20s %.1f mm  (x,s,z) %s" % (kod, harf, ad_, d_ * 10, yer_u))
    for d_ in D.values():
        d_.bitir()
    # ===================================================================== denetim
    tum = Demet.__new__(Demet)
    tum.grup = '+'.join(D)
    tum.kablolar = [k for d_ in D.values() for k in d_.kablolar]
    tum.fisler = [f for d_ in D.values() for f in d_.fisler]

    def ray(ad, kd):
        return (ad, tuple(Q(kd['x'][0], kd['s'][0], kd['z'][0])), tuple(Q(kd['x'][1], kd['s'][1], kd['z'][1])))
    tum.raylar = [ray('kanal ' + ad, kd) for ad, kd in KN.items()]
    rap = tum.denetle(eng)
    for k in rap['kablo']:
        print("  KABLO %-7s %-6s %5.1f cm  cap %.1f mm  Rmin %s cm (%s x cap)  kuyruk %s" % (
            k['kod'], k['tur'], k['uzunluk_cm'], k['cap_mm'], k['en_kucuk_yaricap_cm'], k['yaricap_cap_orani'], k['kuyruk_cm']))
    # ===================================================================== baglanti kaydi (fisler + kablolar)
    def uc_kayit(uc, grup, kod, harf):
        if isinstance(uc[0], str):
            s = S[uc[0]]
            p = Vector(s['p'])
            return (s.get('host', ''), (round(p.x, 2), round(o.s_of(p), 2), round(p.z, 2)), tuple(round(c, 3) for c in s['a'])), "fis_%s_%s_%s" % (grup, kod, harf)
        p, a = Vector(uc[0]), Vector(uc[1]).normalized()
        hh = (None, None, None, 9.0)
        for h_ in eng.bvh.find_nearest_range(p, 3.0):
            if h_[3] < hh[3] and not eng.adlar[h_[2]].startswith(('vida_', 'insert_', 'klips_')):
                hh = h_
        return (eng.adlar[hh[2]] if hh[0] is not None else '', (round(p.x, 2), round(o.s_of(p), 2), round(p.z, 2)), tuple(round(c, 3) for c in a)), None
    PARK_DOLU = list(EYER_P)

    def park_klips(kod, harf, uc):
        """Saha kablosu ucunun bekleme yeri: fisin 12 mm onunde, en yakin iskelet borusuna gecen klips."""
        if not isinstance(uc[0], str):
            return None
        s_ = S[uc[0]]
        m = Vector(s_['p']) + Vector(s_['a']) * 1.2
        en = None
        for loc, nor, idx, dist in sorted(eng.bvh.find_nearest_range(m, 12.0), key=lambda h_: h_[3]):
            if not eng.adlar[idx].startswith(('frame_tubes', 'frame_nodes', 'frame_hoops', 'frame_sills', 'frame_nose', 'kanal_govde')):
                continue
            c_ = loc + nor * .22                           # klips govdesi 5 x 5 x 4,4 mm: cevresinde 1,5 mm bosluk (baska parca, eyer, oteki park klipsi, tornavida yolu yok)
            if any(eng.adlar[i_] != eng.adlar[idx] and not eng.adlar[i_].startswith(tuple(SANAL)) for _l, _n, i_, _d in eng.bvh.find_nearest_range(c_, .5)):
                continue
            gk_ = loc + nor * (.22 if abs(nor.z) > .7 else .25)
            if (kod, harf) == ('X4L', 'A') and any(h_[0] is not None and eng.adlar[h_[2]] == eng.adlar[idx] and (q_ - h_[0]).dot(h_[1]) < -.01
                   for q_ in (gk_ + Vector((dx, dy, dz)) for dx in (-.25, .25) for dy in (-.25, .25) for dz in (-.22, .22)) for h_ in (eng.bvh.find_nearest(q_),)):
                continue                                   # R_L4 eyeri ~7 mm kayinca bu klips egik yuze kayiyor: eksenlere paralel govdenin kosesi tasiyiciya girmesin
            if any((c_ - q_).length < .9 for q_ in PARK_DOLU) or alet_yolunda(c_, .4):
                continue
            bosmu = not any((c_ + nor * d_ - q_).length < .55 for q_ in PARK_DOLU for d_ in (1.0, 1.5, 2.0, 2.5, 3.0)) and not any(
                not eng.adlar[i_].startswith(tuple(SANAL)) for d_ in (.8, 1.3, 1.8, 2.3, 2.8, 3.3) for _l, _n, i_, _d in eng.bvh.find_nearest_range(c_ + nor * d_, .38))
            if en is None or bosmu:                        # once takma yolu (borudan disari 3 cm) da bos olan yer
                en = (loc.copy(), nor.copy(), eng.adlar[idx], dist)
            if bosmu:
                break
        if en is None:
            print("PARK KLIPSI yok: %s-%s (12 cm icinde iskelet borusu yok)" % (kod, harf))
            return None
        loc, nor, kr, dist = en
        PARK_DOLU.append(loc + nor * .22)
        nm = "park_klips_%s_%s" % (kod, harf)
        g_ = o.G(nm, coll)
        g_.box(loc + nor * (.22 if abs(nor.z) > .7 else .25), (.5, .5, .44), 'plastic')
        g_.done()
        moduller.tutucu('pk_%s_%s' % (kod, harf), 'gecme', nm, kr, (loc.x, o.s_of(loc), loc.z), tuple(-nor), 'boruya gecen park klipsi', 'tezgah')
        return [round(loc.x, 2), round(o.s_of(loc), 2), round(loc.z, 2)]
    sinif_cm, sinif_n = {}, {}
    for grup, kod, sinif, kanalda, k, A, B, f in KAYIT:
        (ua, fa), (ub, fb) = uc_kayit(A, grup, kod, 'A'), uc_kayit(B, grup, kod, 'B')
        pka, pkb = (park_klips(kod, 'A', A), park_klips(kod, 'B', B)) if sinif == 'saha' else (None, None)
        smp = k['pts']
        park = smp[max(0, len(smp) - 1 - int(3.0 / max(1e-3, k['L'] / max(1, len(smp)))))]
        fd = moduller.fis(kod, ua, ub, (f or {}).get('aile', 'lehim'), (f or {}).get('pim', 0), (f or {}).get('takma', 'tezgah'), sinif=sinif,
                          fis_a=fa, fis_b=fb)
        if pka:
            fd['a']['park'] = pka
        if pkb:
            fd['b']['park'] = pkb
        if kod == 'J_BAL':                                # pil takilirken denge fisi KENDI eyerinin (klips_pil_1) yaninda bekler: soketin yaninda tutacak klips yok
            fd['b']['park'] = [-2.6, 34.6, 6.9]
        moduller.kablo(kod, sinif, kanalda, k['L'], dugum=["^kb_%s_%s(_\\d+)?(__\\w+)?$" % (grup, kod), "^fis_%s_%s_[AB](__\\w+)?$" % (grup, kod)], modul_grup=grup, a=ua[0], b=ub[0],
                       cap_mm=round(k['r'] * 20, 1), park=[round(park.x, 2), round(o.s_of(park), 2), round(park.z, 2)])
        sinif_cm[sinif] = sinif_cm.get(sinif, 0.0) + k['L']
        sinif_n[sinif] = sinif_n.get(sinif, 0) + 1
    hareket, baglar = {}, []
    for d_ in D.values():
        hareket.update(d_.hareket)
        baglar += d_.baglar
    mod_uzun = sorted(((round(k['L'], 1), kod) for g_, kod, sn, kn, k, A, B, f in KAYIT if sn == 'modul'), reverse=True)
    ozet = dict(kablo=sinif_n, cm={k_: round(v, 1) for k_, v in sinif_cm.items()}, toplam_cm=rap['duzen']['toplam_cm'],
                saha={kod: round(k['L'], 1) for g_, kod, sn, kn, k, A, B, f in KAYIT if sn == 'saha'},
                kanalda=[kod for g_, kod, sn, kn, k, A, B, f in KAYIT if kn],
                modul_en_uzun=mod_uzun[:6], modul_8cm_ustu=[kod for L_, kod in mod_uzun if L_ > 8.0],
                sasi={kod: round(k['L'], 1) for g_, kod, sn, kn, k, A, B, f in KAYIT if sn == 'sasi'},
                yol_bulunamadi=hata_yol, kanal_ici_kablo=len([1 for r_ in KAYIT if r_[3]]))
    print("OZET kablo %s, cm %s; saha %s; modul ici en uzun %s; sasi %s; yol bulunamayan %s" % (
        ozet['kablo'], ozet['cm'], ozet['saha'], ozet['modul_en_uzun'], ozet['sasi'], hata_yol))
    say = {g_: dict(kablo=len(d_.kablolar), fis=len([f for f in d_.fisler if f['tip'] not in ('lehim', 'vida')]),
                    uc=len([f for f in d_.fisler if f['tip'] in ('lehim', 'vida')])) for g_, d_ in D.items()}
    o.anchors_save('kablolar', dict(denetim=rap, sayim=say, hareket=hareket, baglar=baglar, montaj={}, ozet=ozet, baglanti=moduller.kayit()))
