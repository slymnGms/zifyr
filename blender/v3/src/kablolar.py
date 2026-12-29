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
import hashlib
import heapq
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils.bvhtree import BVHTree
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

import demet
import ek_klips
import kablo_duzeni as kd
import elektronik
import moduller
import ortak as o
import tasiyici
import tutucu as tt
from iskelet_olcu import LON, TR, XL
from demet import Demet, Engel
from ortak import Q

Xv, Yv, Zv = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
HARIC = ('wheel', 'kb_', 'fis_', 'klips_', 'spiral_', 'park_klips_', 'kit_')      # kit_: kit tanima yuvasi kablolarin altinda kalir; engel sayilinca U2 baska yol bulup R_P2'nin kuyrugunu kisaltiyordu. Kablolara degmedigini tools/kit_yuva_test.py olcer
MODS = ['sasi', 'elektronik', 'isiklar', 'govde', 'eklentiler', 'iskelet', 'alt_taban', 'havalandirma', 'park', 'ekler', 'kaplama', 'yan_kamera']
SOKULUR = ('body_deck', 'body_airbrake', 'body_hood', 'body_hood_nose', 'body_service_R', 'body_charge_flap', 'kanal_kapak', 'filtre_kaseti')
PIL_HACIM = dict(x=(-6.9, -2.2), s=(19.6, 33.7), z=(5.5, 11.0))        # pil (y -9.2..4.9) + ustu: kaput agzina kadar
NETLIST = os.path.join(o.V3_DIR, "..", "..", "elektrik", "netlist.json")
# kanal seritleri (x, z)
# fis arkasi duz kuyrugu 1,5 cm'den kisa olan uclar (cm). Tek istisna: on kameranin SH1.0 fisi asagi bakar, fisten burun alt paneline 25 mm var;
# 15 mm kuyruk + 15 mm yay sigmiyor. Kamera kablolarinin ucunda dort ayri ince tel vardir (kilif 8 mm geride baslar). Kamera kablosu gelince olc.
KISA_KUYRUK = {'ZF_X1': 1.35, 'pi_usb0': 1.3, 'cam_front_usb': .8, 'KAM_ARKA': .8, 'KAM_ORTAK_ON': .8, 'cam_sol_usb': 1.0, 'cam_sag_usb': 1.0}      # KAM_ARKA: tavana 34 mm var
X7_KLIPS = (.55, 33.05, 12.86)                           # X7'nin kaputtaki klipsi (x, s, z): esneyen bolum burada baslar
SERIT = {'X1': (7.47, 9.33), 'X2': (7.92, 9.36), 'X5': (7.42, 9.32)}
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
    if ad in ('K_ON', 'K_ARKA', 'K_SAG', 'K_SOL', 'K_USB1', 'K_USB2', 'K_KAM', 'K_ETH'):
        return 'usb'
    son = ad.split('_')[-1]
    if son in ('PL', 'PR') or son.startswith('P') and son[1:].isdigit():
        return 'sonar'
    if 'L' in son and ('LED' in son or son[0] == 'L'):
        return 'led'
    if son in ('STEER', 'ESCS', 'SRV', 'E1', 'E2', 'E8'):
        return 'pwm'
    return 'i2c'


SICAK = ((('motor_4074', 'esc', 'body_'), .4), (('center_shafts', 'steering', 'tierod_'), 1.4))      # (parcalar, kablo yuzeyinden istenen bosluk cm): sicak / sokulen, donen / hareketli


class Rota:
    """Engel haritasinda izgara A* + dogru parcalara indirgeme. Daha once cekilen kablolar da engeldir."""

    def __init__(self, eng, h=.25):
        self.e, self.h = eng, h
        self.d = {}
        self.hash = {}
        self.rmax = .1
        self.kpts, self.kd = [], None
        self.fpts, self.fkd, self.kendi = [], None, ()
        self.kardes = {}                                  # ayni kilif ucundan ayrilan oteki kollar: kod -> nokta
        self.kol = None                                   # (kablo, nokta): cekilen kol o kablonun o noktasindan ayrilir, 1,1 cm boyunca ust uste binebilir
        self.kat = [Vector()]                             # demet govdesi: ust uste dizili uyelerin eksenden kaymalari da olculur
        self.gizli = set()                                # demet kolu cekilirken kendi seridi ve demetin zarfi engel sayilmaz
        self.eksen = False                                # acikken cozucu ustten bakista eksenden sapan boyu da azaltir (demet.capraz)
        self.esik = 15.0                                  # M_A'da 13: uzun hafif egik parcasi 15 derece sinirinin ustune yapisiyordu, olcumde bir o yana bir bu yana dusuyordu
        self.sicak = None                                 # SICAK parcalarin agaci (yalniz eksen kipi)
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
                    for q, r2, kd_ in self.hash.get((c[0] + dx, c[1] + dy, c[2] + dz), ()):
                        if not self.kolda(q, kd_):
                            en = min(en, (q - p).length - r - r2)
        return en

    def kolda(self, q, kod):
        return kod in self.gizli or kod in self.kardes and (q - self.kardes[kod]).length < 1.1 or self.kol is not None and kod == self.kol[0] and (q - self.kol[1]).length < 1.1

    def ekle(self, pts, r, kod=None):
        self.rmax = max(self.rmax, r)
        for p in demet.ornekle(pts, .08):
            self.hash.setdefault(self.cell(p), []).append((p.copy(), r, kod))
            self.kpts.append((p.copy(), r, kod))
        self.kd = KDTree(len(self.kpts))
        for i, (q, _r, _k) in enumerate(self.kpts):
            self.kd.insert(q, i)
        self.kd.balance()

    def fisler(self, S):
        """Butun soketlere takili duz fis govdelerinin (govde + makaron) ornek noktalari: baska kablonun fisi de engeldir."""
        for ad, s_ in S.items():
            sp = demet.FIS.get(s_['tip'])
            if ad in demet.ORTAK or not sp or 'kes' not in sp or s_['tip'].startswith('usb'):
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
            if kd.YENI and ad in kd.YUKARI:               # kablosu fisten yukari cikar (acili arka kapak): pay da yukarida
                self.fpts += [(Vector(s_['p']) + Rm @ Vector((dx_, sp['L'] * .5 + dy_, h / 2 + .15 * n_)), ad) for n_ in range(int((demet.KUYRUK_MIN + .5) / .15)) for dx_, dy_ in ((0, 0), (.12, 0), (-.12, 0), (0, .12), (0, -.12))]
                continue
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
            if not self.kolda(self.kpts[i][0], self.kpts[i][2]):
                en = min(en, d - r - self.kpts[i][1])
        return en

    def neye(self, P, R, r, cp):
        """Cozulemeyen yolda neye degdigini yazar."""
        ad = {}
        for p in demet.ornekle(demet.yuvarla(P, R)[0], .06)[5:-5] if cp > 1e-6 else ():
            hh = self.e.bvh.find_nearest(p, r - .005)
            for a_ in ([self.e.adlar[hh[2]]] if hh[0] is not None else []) + [self.kpts[i][2] for _c, i, d_ in (self.kd.find_range(p, r + self.rmax) if self.kd else ()) if d_ < r + self.kpts[i][1] and not self.kolda(self.kpts[i][0], self.kpts[i][2])]                     + [self.fpts[i][1] for _c, i, _d in (self.fkd.find_range(p, r + .03) if self.fkd else ()) if self.fpts[i][1] not in self.kendi]:
                ad.setdefault(str(a_), p)
        for a_, p in ad.items():
            print("    DEGEN %s (%.1f,%.1f,%.1f)" % (a_, p.x, o.s_of(p), p.z))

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
        smp = [q + k_ for k_ in self.kat for q in demet.ornekle(dense, .06)]                    # denetim .08 ile ornekler: ince duvar kenari arada kalmasin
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
        eks = 0.0
        if self.eksen:
            top, uzun, egik = demet.capraz(demet.yuvarla(P, R, adim=math.radians(4))[0], self.esik)
            eks = 25.0 * max(0.0, uzun - 1.3) + 1.5 * top + .6 * egik
            if self.sicak is None:
                self.sicak = [(BVHTree.FromPolygons(self.e._vs, [f_ for f_, n_ in zip(self.e._fs, self.e.adlar) if n_.startswith(on_)]), pay_) for on_, pay_ in SICAK]
            for p in smp[5:len(smp) - 5]:                 # duzelen kablo sicak, donen ve sokulen parcaya yaklasmasin
                for ag_, pay_ in self.sicak:
                    hh = ag_.find_nearest(p, r + pay_)
                    if hh[0] is not None:
                        eks += 1.5 * (r + pay_ - hh[3])
        return acik, carp, 60.0 * acik + 60.0 * carp + .25 * yum + demet.uzunluk(dense) + eks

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
        if not don and not self.eksen:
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
                if olc[0] < 1e-4 and olc[1] < 1e-6 and it > tur * .5 and not self.eksen:
                    break
                n = len(Q)
                N = list(Q)
                sec = rnd.random()
                sg = rnd.choice((.08, .2, .5, 1.2))
                if self.eksen and sec > .7 and n > 3:         # koseyi komsusuyla ayni x'e, s'ye ya da z'ye getir: parca eksene oturur
                    j = rnd.randrange(1, n - 1)
                    if donuk(Q, j):
                        continue
                    k, e = j + rnd.choice((-1, 1)), rnd.randrange(3)
                    v = Q[j].copy()
                    v[e] = Q[k][e]
                    if j in (1, n - 2):                       # fisin eksenindeki nokta yalniz eksen boyunca kayar
                        U, Dv, kk = (Ea, Da, ka) if j == 1 else (Eb, Db, kb)
                        v = U + Dv * max(kk, (v - U).dot(Dv))
                    N[j] = v
                elif sec < .12 and n < 8:                     # nokta ekle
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
    def eng_kutu(ad):                                     # engel agacindaki parcanin kutusu (sahnede olmayabilir: moduller ayri dosyadan yuklenir)
        vs_ = [eng._vs[i_] for f_, a_ in zip(eng._fs, eng.adlar) if a_ == ad for i_ in f_]
        assert vs_, ad + ' engel agacinda yok'
        return [f(v[i] for v in vs_) for f in (min, max) for i in range(3)]
    kf_ = eng_kutu('kapak_f0')                            # sigorta kapagi parmakla acilir: ustunden gecen kablo 2 mm acikta kalir (tools/kaplama_test.py)
    if kf_:
        k0_, k1_ = kf_[:3], kf_[3:]
        eng.hacim('ALET_YOLU_SIGORTA', Vector((k0_[0] - .22, k0_[1] - .22, k1_[2] - .35)), Vector((k1_[0], k1_[1] + .22, k1_[2] + .23)))
    if not moduller.OPSIYON['hava_freni']:                # sabit hava freni vidasinin arkadan gelen tornavida yolu: kablo ve klips girmez
        fx_, fs_, fz_ = tt.FREN_VIDA
        eng.hacim('ALET_YOLU_FREN', Q(fx_ - .34, fs_ + .1, fz_ - .34), Q(fx_ + .34, 53.0, fz_ + .34))
    for ad_, lo_, hi_ in kd.BOS if kd.YENI else ():       # pilin egik cikarken supurdugu ust on hacim; sag arka aksin suspansiyon payi
        eng.hacim(ad_, Q(*lo_), Q(*hi_))
    # arka yaylar tam sikismada (susp = 1) disa ve yukari tasar: olculen zarf (z >= 8,4'te |x| <= 7,30; z >= 8,7'de <= 7,07; tepe 9,35) + 1 mm
    for sg_ in (1, -1):
        # yay s 46,7 eksenli, yaricapi 11 mm: uc dilimlerde (eksenden 7..12 mm) disa tasma 4,5 mm daha az
        for (sa, sb), dx_ in (((45.5, 46.0), -.45), ((46.0, 47.4), 0.0), ((47.4, 47.9), -.45)):
            for (xa, xb), (za, zb) in (((6.0, 7.40), (7.5, 8.75)), ((6.0, 7.17), (8.75, 9.5))):
                x0_, x1_ = sorted((sg_ * xa, sg_ * (xb + dx_)))
                eng.hacim('YAY_SIKISMA_' + ('RL' if sg_ > 0 else 'RR'), Q(x0_, sa, za), Q(x1_, sb, zb))
    if kd.YENI:
        kd.kanallar(coll, eng)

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
    if moduller.KAMERA:
        sys.path.insert(0, os.path.dirname(NETLIST))
        import denetim
        denetim.yapi_kur(NL, NL['yapilar']['kamera_karti'])
    if kd.YENI:
        if NL['yapilar']['kablo_sade']['acik']:
            denetim.yapi_kur(NL, NL['yapilar']['kablo_sade'])
        kd.netlist(NL)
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
    # Cozulmus yollar kayitlidir (blender/v3/kablo_yol.json, depoda). Ucu, kesiti ve kose tarifi ayni kalan kablo oradan sabit cizilir;
    # kayitli yol gercek agla bir kez olculur, engel degisip yolu kapattiysa yalniz o kablo yeniden cozulur. BAT_KABLO=K_ON,X3L ya da hepsi: zorla yeniden coz
    YOL_J = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'kablo_yol.json')
    TEK = set(filter(None, os.environ.get('BAT_KABLO', '').split(',')))
    YOLLAR = json.load(open(YOL_J)) if os.path.exists(YOL_J) else {}
    ARA_J = os.path.join(o.OUT_DIR, 'kablo_yol_ara.json')     # ara kayit: yarida kesilen derleme cozdugu yollari yitirmez; derleme bitince silinir
    if os.path.exists(ARA_J):
        YOLLAR.update(json.load(open(ARA_J)))
    ARA = {}
    DONUK, COZULEN = [], []

    def ozet(*v):
        """Yolun girdilerinin ozeti (soket yeri, kesit, yaricap, tohum): degisirse yol yeniden cozulur."""
        def duz(q):
            if isinstance(q, dict):
                return [[k_, duz(q[k_])] for k_ in sorted(q)]
            if isinstance(q, str) or q is None or isinstance(q, (bool, int)):
                return q
            if isinstance(q, float):
                return round(q, 3) + 0.0
            return [duz(w_) for w_ in q]
        return hashlib.md5(json.dumps(duz(v)).encode()).hexdigest()[:12]

    def kayitli(ad, oz, *kodlar):
        y_ = YOLLAR.get(ad)
        return y_ if y_ and y_['oz'] == oz and not TEK & ({'hepsi'} | set(kodlar)) else None

    def ayni_olcu(ol, y_):
        return ol[0] <= y_['ol'][0] + 1e-4 and ol[1] <= y_['ol'][1] + 1e-6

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

    def cek(grup, kod, A, B, via=(), sinif='modul', kanalda=False, r=None, etiket=None, bol=(), ad=None, kuy=(None, None), muaf=None, ser=(1.1, 1.1), sabit=None, tohum=None, giris_yolu=None, cikis_yolu=None, cikis_don=0, ped=True, cift=None, duz_a=.45, duz_b=.45, Rk=None, Rs=None, son=None, eksen=False, yeni_coz=False):
        """eksen: ustten bakista on-arka / sag-sol eksene paralel yol istenir; tohum dik koseli verilir."""
        ilk_ = {k_: v_ for k_, v_ in locals().items() if k_ in cek.__code__.co_varnames[:cek.__code__.co_argcount]}
        if grup == 'saha':                               # saha kablosu, kat ucundan (yoksa sahibi modulden) cikar: dugum kb_<modul>_<ad>. X6 fanin, X7 kaput seridinin kendi teli: modulle birlikte sokulur
            grup = {'X4L': 'arka', 'X4R': 'arka', 'X6': 'hava', 'X7': 'kaput', 'X10': 'iskelet'}.get(kod, 'kat')
        f = FIS.get(kod)
        if f is None and kod in NL_AD:
            return None                                  # opsiyonu kapali
        elde_, kanal_ = sabit is not None, kanalda
        uc_oz = lambda u_: [list(u_), {k_: v_ for k_, v_ in S[u_[0]].items() if k_ in ('p', 'a', 'u', 'tip')}, KISA_KUYRUK.get(u_[0])] if isinstance(u_[0], str) and u_[0] in S else list(u_)
        oz_ = ozet(uc_oz(A), uc_oz(B), (f or {}).get('kablo') or {}, r, via, tohum, son, cikis_yolu, cikis_don, cift, duz_b if duz_a == .45 else [duz_a, duz_b], Rk, Rs, ped, kanalda, SERITLER.get(kod) or kd.KSER.get(kod), *(['eksen3', giris_yolu] if eksen else []))
        don_ = None if elde_ or yeni_coz else kayitli(kod, oz_, kod)
        if don_:
            sabit = [Vector(q) for q in don_['ara']]
            A, B = [(Vector(u_[0]), Vector(u_[1])) if len(u_) == 2 else v_ for u_, v_ in zip(don_['uc'], (A, B))]
            ped, kanalda, tohum = False, False, None
        dm_ = (SERITLER.get(kod) or kd.KSER.get(kod)) if not elde_ else None      # kablo bir demetin uyesi: seridin koseleri yerinde kalir, tohum onceki, son sonraki yoldur
        rota.gizli = {dm_[0], (dm_[0], kod)} if dm_ else set()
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
            rota.eksen = eksen
            for da_ in ya:
                for db_ in yb:
                    A2 = A if da_ is None else (A[0], da_)
                    B2 = B if db_ is None else (B[0], db_)
                    Ea, Da, Pa = cikis(A2, r, R)
                    Eb, Db, Pb = cikis(B2, r, R)
                    ka0 = KUY.get(A2[0], .45) if isinstance(A2[0], str) else .45
                    kb0 = KUY.get(B2[0], .45) if isinstance(B2[0], str) else .45
                    yy, a_, c_ = rota.gevset([Ea, Ea + Da * (ka0 + .05), Eb + Db * (kb0 + .05), Eb], Da, Db, ka0, kb0, R, r, tohum=kod, tur=1500 if eksen else 300)
                    pu_ = rota.olcum(yy, R, r, ka0, kb0)[2] if eksen else 60 * a_ + 60 * c_ + demet.uzunluk(yy)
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
        ka_ = KUY.get(A[0], .45) if isinstance(A[0], str) else duz_a      # duz_a: ortak kablodan ayrilan kol zaten o yonde gelir, ek duz boy istemez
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
        if giris_yolu is not None and kanalda:
            j_ = min(j for j, q in enumerate(ara) if (q - Vector(via[-3])).length < 1e-4)
            ara = [Ea + Da * (ka_ + .05)] + [Vector(v) for v in giris_yolu] + ara[j_:]
        tam = [Ea] + ara + [Eb]
        rota.kendi = tuple(u[0] for u in (A, B) if isinstance(u[0], str))
        rota.eksen = eksen
        ol = rota.olcum(tam, R, r, ka_, kb_)
        if don_ and not ayni_olcu(ol, don_):             # kayitli yolun onune bir sey gelmis: yalniz bu kablo yeniden cozulur
            print("  YOL %s kapandi: acik %.2f -> %.2f cm, carpisma %.3f -> %.3f" % (kod, don_['ol'][0], ol[0], don_['ol'][1], ol[1]))
            rota.neye(tam, R, r, ol[1])
            rota.gizli, rota.eksen = set(), False
            return cek(**dict(ilk_, yeni_coz=True))
        if sabit is None and (eksen or ol[0] > 1e-4 or ol[1] > 1e-6):
            don = list(via[-3:-1]) if kanalda else []          # kanal seridinin iki ucu yerinde kalir; giris / cikis serbest
            don += list(cikis_yolu[:cikis_don]) if cikis_yolu else []
            don += dm_[1] if dm_ else []
            yeni, ac_, cp_ = rota.gevset(tam, Da, Db, ka_, kb_, R, r, don=don, tohum=kod, tur=5000 if eksen else 500)
            for dn in (1, 2, 3, 4, 5):
                if ac_ < 1e-4 and cp_ < 1e-6:
                    break
                y2, a2, c2 = rota.gevset(yeni, Da, Db, ka_, kb_, R, r, don=don, tohum="%s/%d" % (kod, dn), tur=2500 if dn < 3 else 6000)
                if 60 * a2 + 60 * c2 < 60 * ac_ + 60 * cp_:
                    yeni, ac_, cp_ = y2, a2, c2
            print("  GEVSET %-7s acik %.2f -> %.2f cm, carpisma %.2f -> %.2f, kose %d -> %d" % (kod, ol[0], ac_, ol[1], cp_, len(tam) - 2, len(yeni) - 2))
            rota.neye(yeni, R, r, cp_)
            ara = yeni[1:-1]
        elif sabit is not None and (ol[0] > 1e-4 or ol[1] > 1e-6):
            print("  SABIT  %-7s acik %.2f cm, carpisma %.2f" % (kod, ol[0], ol[1]))
        rota.eksen = False
        if eksen:
            print("  EKSEN %-7s capraz %.2f cm, en uzun %.2f cm, egik %.2f cm%s" % ((kod,) + demet.capraz(demet.yuvarla([Ea] + ara + [Eb], R, adim=math.radians(4))[0]) + ('' if don_ else '  (yeni)',)))
        rota_son = [list(rota.olcum([Ea] + ara + [Eb], R, r, ka_, kb_)[:2])] if not don_ else None
        kuy = tuple(KISA_KUYRUK.get(u[0]) if v is None and isinstance(u[0], str) else v for u, v in zip((A, B), kuy))
        d_ = dm(grup)
        d_.kablo(kod, kind, A, B, ara=ara, r=r_tel, R=Rk or R, Rlim=Rlim, cift=cift, etiket=etiket, bol=bol, ad=ad or (f or {}).get('not', kod), kuy=kuy, muaf=muaf)
        k = d_.kablolar[-1]
        print("  KOSE %-7s %s" % (kod, " ".join("(%.1f,%.1f,%.1f)" % (q.x, o.s_of(q), q.z) for q in k['kose'])), flush=True)
        k['duzhat'] = elde_ and len(sabit) == 0
        rota.ekle(k['pts'], r, kod)
        rota.gizli = set()
        if not elde_:
            (DONUK if don_ else COZULEN).append(kod)
        if not elde_ and not don_:
            YOLLAR[kod] = dict(oz=oz_, ol=rota_son[0], ara=[list(q) for q in ara], uc=[[0] if isinstance(u[0], str) else [list(u[0]), list(u[1])] for u in (A, B)])
            ARA[kod] = YOLLAR[kod]
            with open(ARA_J, 'w') as f_:
                json.dump(ARA, f_)
        KAYIT.append((grup, kod, sinif, kanal_, k, A, B, f))
        return k
    NL_AD = {f['ad'] for f in NL['fisler']}
    SERITLER, HATLAR = {}, []                             # kod -> (demet adi, serit koseleri); demetler
    KILIF = .05                                           # demet zarfinin ustunde kilif ve pay

    def tasi_(o_, u, v):
        """Kesit vektorunu u yonunden v yonune kosenin ekseni cevresinde dondurur (burulma yok)."""
        ek = u.cross(v)
        return o_.copy() if ek.length < 1e-6 else Matrix.Rotation(u.angle(v), 3, ek.normalized()) @ o_

    def demet_hatti(ad, grup, uyeler, bas, bit, tohum=(), kilif=True, r=None, sabit=False, eksen=False):
        """Ayni yere giden kablolarin ortak govdesi. uyeler: {kod: ((yan, ust), (bas cm, bit cm | None))}, yan / ust: govde ekseninden kayma; ilk uye bastan sona gider.
        bas, bit: (nokta, gidis yonu). Govde kilifiyla birlikte tek kalin kablo gibi cozulur; her uyenin seridi koselerde eksene paralel tasinir."""
        kodlar = [q for q in uyeler if q in FIS]
        r_ = r or max(FIS[q]['kablo']['demet_cap_mm'] / 20 for q in kodlar)
        rb = max(math.hypot(*uyeler[q][0]) for q in kodlar) + r_ + KILIF
        dizi = not kilif and all(not uyeler[q][0][0] for q in kodlar)      # ust uste dizili demet: zarf daire degil, dar ve yuksek; uyeler ayri ayri olculur
        rz = r_ + .03 if dizi else rb
        R_ = max((FIS[q]['kablo'].get('bukulme_mm') or 0) / 10 or 2 * demet.YARICAP_ORAN * r_ for q in kodlar) * (1.12 if eksen else 1.03)
        rota.kat = [Vector((0, 0, uyeler[q][0][1])) for q in kodlar] if dizi else [Vector()]
        Rg = R_ + max(abs(uyeler[q][0][0]) if dizi else math.hypot(*uyeler[q][0]) for q in kodlar)                        # govde ekseni: kosenin icindeki uye de kendi yaricap sinirinda kalir
        (A0, D0), (B0, D1) = [(Vector(p_), Vector(y_).normalized()) for p_, y_ in (bas, bit)]
        rota.kendi = tuple(q for v_ in demet.ORTAK.values() for q in v_)
        rota.eksen = eksen
        oz_ = ozet(uyeler, bas, bit, tohum, sabit, r_, rb, Rg, *(['eksen3'] if eksen else []))
        don_ = kayitli('demet:' + ad, oz_, *kodlar)
        P = [Vector(q) for q in don_['ara']] if don_ else None
        if P and not ayni_olcu(rota.olcum(P, Rg, rz, .6, .6), don_):
            P = None
        (DONUK if P else COZULEN).append('demet:' + ad)
        if P is None:
            P, ac_, cp_ = [A0, A0 + D0 * .7] + [Vector(q) for q in tohum] + [B0 - D1 * .7, B0], 9.0, 9.0
            for dn in range(5):
                y2, a2, c2 = rota.gevset(P, D0, -D1, .6, .6, Rg, rz, don=tohum if sabit else (), tohum="%s/%d" % (ad, dn), tur=1200)
                if a2 + c2 < ac_ + cp_:
                    P, ac_, cp_ = y2, a2, c2
                if ac_ < 1e-4 and cp_ < 1e-6:
                    break
            print("  HAT %-7s acik %.2f cm, carpisma %.2f, boy %.1f cm: %s" % (ad, ac_, cp_, demet.uzunluk(P), " ".join("(%.1f,%.1f,%.1f)" % (q.x, o.s_of(q), q.z) for q in P)), flush=True)
            rota.neye(P, Rg, rz, cp_)
            YOLLAR['demet:' + ad] = dict(oz=oz_, ol=list(rota.olcum(P, Rg, rz, .6, .6)[:2]), ara=[list(q) for q in P])
        rota.kat, rota.eksen = [Vector()], False
        P = [q for i, q in enumerate(P) if i in (0, len(P) - 1) or (P[i] - P[i - 1]).normalized().angle((P[i + 1] - P[i]).normalized(), 0) > 1e-3]
        yon = [(b_ - a_).normalized() for a_, b_ in zip(P, P[1:])]
        yer = [0.0]
        for a_, b_ in zip(P, P[1:]):
            yer.append(yer[-1] + (b_ - a_).length)
        sag = yon[0].cross(Zv).normalized()
        ust = sag.cross(yon[0]).normalized()

        def paralel_(kay, t0, t1):
            """Eksenden `kay` kadar kaymis serit, t0..t1 arasi."""
            of, ser_ = sag * kay[0] + ust * kay[1], []
            for i in range(1, len(P)):
                if yer[i - 1] <= t0 < yer[i]:
                    ser_.append(P[i - 1] + yon[i - 1] * (t0 - yer[i - 1]) + of)
                if t1 <= yer[i] + 1e-6:
                    return ser_ + [P[i - 1] + yon[i - 1] * (t1 - yer[i - 1]) + of]
                of2 = tasi_(of, yon[i - 1], yon[i])      # kosede iki kaymis dogrunun kesisimi: eksen boyu bilesen kalir, duzlem ici bilesen gonye olur
                ek = yon[i - 1].cross(yon[i]).normalized()
                n0, n1 = of - ek * of.dot(ek), of2 - ek * of2.dot(ek)
                if t0 < yer[i]:
                    ser_.append(P[i] + ek * of.dot(ek) + ((n0 + n1) / (1 + n0.normalized().dot(n1.normalized())) if n0.length > 1e-6 else Vector()))
                of = of2
        ara_ = {q: (uyeler[q][1][0], min(uyeler[q][1][1] or 99, yer[-1])) for q in kodlar}
        yv_ = lambda P_, R0: demet.yuvarla(P_, R0)[0] if len(P_) > 2 else P_
        for kod in kodlar:
            ser_ = paralel_(uyeler[kod][0], *ara_[kod])
            SERITLER[kod] = (ad, ser_)
            rota.ekle(yv_(ser_, R_), r_, (ad, kod))
        if not dizi:
            for i_ in range(8):                          # zarf ince cizgilerle: tek kalin engel butun komsu aramalarini yavaslatirdi
                w_ = math.pi * i_ / 4
                rota.ekle(yv_(paralel_(((rb - .1) * math.cos(w_), (rb - .1) * math.sin(w_)), 0, yer[-1]), .5), .1, ad)
        bol_ = sorted({v for w_ in ara_.values() for v in w_})
        parca = []                                        # (uyeler, orta cizgi, zarf yaricapi): her catal arasi
        for t0, t1 in zip(bol_, bol_[1:]):
            ic = [q for q in kodlar if ara_[q][0] <= t0 + 1e-6 and ara_[q][1] >= t1 - 1e-6]
            if len(ic) > 1:
                m_ = [(min(uyeler[q][0][i] for q in ic) + max(uyeler[q][0][i] for q in ic)) / 2 for i in (0, 1)] if len(ic) == 2 else (0, 0)
                parca.append((ic, demet.ornekle(yv_(paralel_(m_, t0, t1), Rg), .1), max(math.dist(uyeler[q][0], m_) for q in ic) + r_))
        HATLAR.append(dict(ad=ad, grup=grup, kod=kodlar, parca=parca, kilif=kilif, L=yer[-1]))
    KN = dict(tt.KANAL, sag=kd.KANAL_SAG) if kd.YENI else tt.KANAL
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
    # pil ucu: paketin arka ust kenarindan cikan KENDI esnek teli (lehim pedi degil; uc paket yuzeyinden 0,8 mm acikta baslar); cikis yonu serbest: egik yukari cikar, yukselirken doner (ustten bakista capraz kisa kalir)
    cek('pil', 'J_BAT', (Q(-5.3, 33.95, 5.1), Vector((.2, .85, .5))),
        ('GUC_JBAT',), sinif='sasi', r=.225, ped=False, cift=CIFT, eksen=True,
        tohum=[Q(-5.1, 35.0, 5.7), Q(-4.6, 35.5, 6.3), Q(-4.0, 35.9, 6.9), Q(-3.1, 36.0, 7.3), Q(-2.1, 36.3, 7.5)])
    cek('pil', 'J_BAL', (Q(-4.0, 33.75, 5.0), Vector((0, .5, .87))), ('GUC_JBAL',), sinif='sasi', eksen=True, tohum=[Q(-4.0, 34.4, 7.3)])
    cek('pil', 'J_NTC', (Q(-3.2, 33.75, 5.0), Yv), ('GUC_JNTC',), sinif='sasi')
    je, ep = sp('GUC_JESC'), sp('esc_pwr')
    cek('sasi', 'J_ESC', ('esc_pwr',), ('GUC_JESC',), sinif='sasi', r=.225, sabit=[Q(ep[0], 18.0, ep[2]), Q(je[0], 18.0, je[2])], cift=CIFT)
    mt_ = [Vector(S['motor_tab%d' % i]['p']) for i in range(3)]
    demet_hatti('FAZ', 'sasi', {'M_B': ((0, 0), (0, None)), 'M_A': ((0, -.47), (1.0, None)), 'M_C': ((0, .47), (0, None))},      # yan yana degil ust uste: motor uclari da oyle dizili
                (Q(5.5, 31.6, 3.8), Yv), (mt_[1] + Vector(S['motor_tab1']['a']) * 3.0, Yv), tohum=[Q(5.5, 33.2, 3.85), Q(6.35, 34.6, 3.9)], kilif=False, r=.225, eksen=True)
    for kod, a_, b_ in (('M_A', 'esc_motor0', 'motor_tab0'), ('M_B', 'esc_motor1', 'motor_tab1'), ('M_C', 'esc_motor2', 'motor_tab2')):
        rota.esik = 13.0 if kod == 'M_A' else 15.0
        cek('sasi', kod, (a_,), (b_,), sinif='sasi', ser=(1.4, 1.4), eksen=True, tohum={'M_A': [Q(3.4, 26.9, 3.2), Q(4.2, 28.2, 3.25), Q(4.8, 31.1, 3.3), Q(5.45, 32.1, 3.3)], 'M_B': [Q(4.45, 27.5, 3.3), Q(5.5, 31.0, 3.8)], 'M_C': [Q(5.5, 27.5, 3.2), Q(5.5, 30.0, 4.27)]}[kod])
    rota.esik = 15.0
    if kd.YENI:                                           # uc faz tek yassi kilifta, motor ucunda tek fis govdesi (3 x 4 mm mermi, ~22 x 9 mm, T)
        g_ = o.G('fis_sasi_FAZ_B', coll)
        g_.box((mt_[0] + mt_[2]) / 2 - Yv * 1.12, (.88, 1.90, 2.20), 'xt60')
        g_.done()
        bm_ = bmesh.new()
        hat_ = demet.ornekle(next(h_ for h_ in HATLAR if h_['ad'] == 'FAZ')['parca'][0][1], .3)
        hal_ = []
        for i_, p_ in enumerate(hat_):
            y_ = (hat_[min(i_ + 1, len(hat_) - 1)] - hat_[max(i_ - 1, 0)]).normalized()
            n_ = y_.cross(Zv).normalized()
            u_ = n_.cross(y_)
            hal_.append([bm_.verts.new(p_ + n_ * (.245 * math.cos(a_)) + u_ * (.245 * math.sin(a_) + math.copysign(.47, math.sin(a_)))) for a_ in ((k_ + .5) * math.pi / 8 for k_ in range(16))])
        for a_, b_ in zip(hal_, hal_[1:]):
            for k_ in range(16):
                bm_.faces.new((a_[k_], a_[(k_ + 1) % 16], b_[(k_ + 1) % 16], b_[k_]))
        me_ = bpy.data.meshes.new('spiral_sasi_FAZ')
        bm_.to_mesh(me_)
        bm_.free()
        me_.materials.append(o.mat('w_black'))
        coll.objects.link(bpy.data.objects.new('spiral_sasi_FAZ', me_))
        f_ = (mt_[0] + mt_[2]) / 2 - Yv * 1.12
        moduller.tutucu('f_faz_govde', 'gecme', 'fis_sasi_FAZ_B', 'kb_sasi_M_A', (f_.x, o.s_of(f_), f_.z), (0, 1, 0), 'uc mermi fisi tutan tek govde', 'tezgah')
        h_ = hat_[len(hat_) // 2]
        moduller.tutucu('f_faz_kilif', 'gecme', 'spiral_sasi_FAZ', 'kb_sasi_M_A', (h_.x, o.s_of(h_), h_.z), (0, 1, 0), 'uc faz telinin ortak kilifi', 'tezgah')
    # motor bolge karti (guc_braket'in sol duvarinda): ESC, hiz sensoru, sicakliklar; GUC KARTI'na tek kablo
    cek('sasi', 'K_MOTOR', ('GUC_KMOTOR',), ('MOT_K', max(('x+', 'x-'), key=lambda v: (demet.cerceve(Vector(S['MOT_K']['a']), Vector(S['MOT_K']['u'])) @ Vector((1 if v == 'x+' else -1, 0, 0))).dot(-Yv))), sinif='sasi', eksen=True, tohum=[Q(4.35, 23.5, 7.0), Q(8.77, 23.5, 6.3)])
    cek('sasi', 'J_ESCS', ('MOT_ESCS',), ('esc_signal',), sinif='sasi', eksen=True, **(dict(tohum=[Q(8.86, 24.55, 5.2)], son=[Q(.92, 24.55, 6.6)]) if 'J_ESCS' in kd.KSER else dict(tohum=[Q(8.86, 24.75, 5.1), Q(7.2, 24.75, 5.2), Q(5.8, 24.75, 6.6), Q(.92, 24.75, 6.6)])))
    # direksiyon: donen orta milin (ust yuzu z 4,2) ustunden 2 cm yukarida gecer, mil bitene kadar yandan 1 cm acikta iner; iki yaninda birer eyer. Elle yol: cozucu mile dogru kisaltiyordu
    cek('sasi', 'J_STEER', ('GUC_JSTEER',), ('servo_lead',), sinif='sasi', eksen=True, sabit=[Q(2.9, 23.2, 6.6), Q(-1.68, 23.2, 6.6), Q(-1.68, 21.45, 5.7), Q(-1.68, 20.1, 3.75)] if 'J_STEER' in kd.KSER else [Q(2.9, 23.42, 6.92), Q(1.5, 23.42, 6.7), Q(-1.68, 23.42, 5.75), Q(-1.68, 21.45, 5.55), Q(-1.68, 20.1, 3.75)])
    cek('sasi', 'J_HALL', ('MOT_HALL',), ('hall',), sinif='sasi', eksen=True, tohum=[Q(8.86, 36.45, 5.4), Q(6.9, 36.45, 5.5), Q(5.4, 36.45, 6.5), Q(-1.35, 36.45, 6.5)])
    # ===================================================================== SAHA: kanal
    x1 = sp('ANA_X1')
    f1 = sp('ZF_X1')
    # cikis tohumu: klips U1'in park klipsinin takma yoluna girmesin (montaj_test)
    cek('saha', 'X1', ('ANA_X1',), ('ZF_X1',), via=serit('X1', 16.2, ks0 + 1.4, agiz=False), sinif='saha', kanalda=True,
        cikis_yolu=[Q(7.47, 10.25, 9.6), Q(8.0, f1[1], f1[2])], cikis_don=2)      # kanaldan duz cikar, asagi inerken ZONE_F'nin sol kenarina doner
    p2 = sp('ZR_X2')
    cek('saha', 'X2', ('ANA_X2',), ('ZR_X2',), via=serit('X2', KN['arka']['s'][0] + 3.9, ks1 + .1), sinif='saha', kanalda=True,
        cikis_yolu=[Q(7.72, p2[1], p2[2])], cikis_don=1)               # yayin disindan, kanal hizasinda inip tek 90 derece yayla fise
    p5 = sp('PORT_X5')
    cek('saha', 'X5', ('ANA_X5',), ('PORT_X5',), via=serit('X5', KN['arka']['s'][0] + 3.3, ks1 + .1), sinif='saha', kanalda=True, eksen=True,
        giris_yolu=[Q(2.1, 37.5, 10.4), Q(7.42, 37.5, 10.4)], cikis_yolu=[Q(7.42, 47.3, 9.32), Q(7.42, p5[1], 9.4)], cikis_don=1)      # yay (sikisinca disa yatar) gecilene kadar kanal hizasinda; sonra arka kirisin ALTINDAN port fisine
    KAM_CATAL = 7.6                                       # K_SAG'in ortak govdeden ayrildigi yer (govde basindan, cm)
    # kameralar: dordu de Pi'nin onundeki kamera kartindan (kamera-karti-sema.md). Fisler dik; teller fisin arkasinda yana kirilir
    def iyi_cikis(ad, uc_, kod):
        """Dik fisin dort yaninin hangisinden cikan kablo en temiz ve en kisa yolu verir?"""
        r_, R_ = FIS[kod]['kablo']['demet_cap_mm'] / 20, FIS[kod]['kablo']['bukulme_mm'] / 10 * 1.03
        rota.kendi, en_ = (ad,), None
        B2 = uc_ if isinstance(uc_[0], str) else pede_uc(uc_)
        Eb, Db, _p = cikis(B2, r_, R_)
        for v_ in ('x+', 'x-', 'z+', 'z-'):
            Ea, Da, _p = cikis((ad, v_), r_, R_)
            yy, a_, c_ = rota.gevset([Ea, Ea + Da * (KUY[ad] + .05), Eb + Db * .5, Eb], Da, Db, KUY[ad], .45, R_, r_, tohum=kod + v_, tur=900)
            pu_ = 60 * a_ + 60 * c_ + demet.uzunluk(yy)
            if en_ is None or pu_ < en_[0]:
                en_ = (pu_, v_, yy[2:-2])
        return en_[1], en_[2]
    yv_u = lambda ad, yon: (ad, max(('x+', 'x-', 'z+', 'z-'), key=lambda v: (demet.cerceve(Vector(S[ad]['a']), Vector(S[ad]['u'])) @ Vector({'x': (1, 0, 0), 'z': (0, 0, 1)}[v[0]]) * (1 if v[1] == '+' else -1)).dot(yon)))
    KARDES = {}
    KOL = {}                                              # ortak demetten ayrilan kol -> a ucunun baglandigi ana kablo

    def kol(grup, ana, kod, hedef, yer, r, tohum=None, sabit=None, son=None, eksen=False):
        """`ana` kablosundan ayrilan kol. yer: ana kablonun basindan cm, ya da ona en yakin nokta."""
        gr_, k_ = next((q[0], q[4]) for q in KAYIT if q[1] == ana)
        pts = demet.ornekle(k_['pts'], .1)
        if isinstance(yer, Vector):
            i_ = min(range(8, len(pts) - 8), key=lambda j: (pts[j] - yer).length)
        else:
            i_ = min(int(yer / .1), len(pts) - 8)
        q_, y_ = pts[i_], (pts[i_ + 1] - pts[i_ - 1]).normalized()
        demet.CATAL[frozenset((ana, kod))] = q_.copy()
        KOL[kod] = 'kb_%s_%s' % (gr_, ana)
        for kr_, (an_, qk_) in KARDES.items():            # ayni kilif ucundan ayrilan kollar tek catal
            if an_ == ana and (qk_ - q_).length < 1.0:
                demet.CATAL[frozenset((kr_, kod))] = (q_ + qk_) / 2
                rota.kardes[kr_] = (q_ + qk_) / 2
        KARDES[kod] = (ana, q_.copy())
        rota.kol = (ana, q_)
        cek(grup, kod, (q_, y_), hedef, sinif='sasi' if grup == 'sasi' else 'modul', r=r, ped=False, eksen=eksen, **(dict(duz_a=.05, kuy=(.04, None)) if eksen else {}), **({'sabit': sabit} if sabit else {'tohum': tohum, 'son': son}))
        rota.kol, rota.kardes = None, {}
    cek('saha', 'X3L', ('ANA_X3L',), ('YL_X3',), sinif='saha',
        **(dict(tohum=[Q(4.5, 18.0, 9.2), Q(8.1, 19.6, 8.5), Q(9.15, 21.4, 8.8)], son=[Q(10.35, 30.7, 10.5), Q(8.1, 33.0, 11.7), Q(11.4, 36.3, 8.3)]) if 'X3L' in kd.KSER else      # ana ve ek borunun altindan disa cikar, ek siranin kanalindan arkaya gider, kat askisinin disindan karta iner
           dict(tohum=[Q(4.5, 13.7, 9.2), Q(8.2, 19.9, 8.2), Q(10.1, 30.8, 10.8), Q(8.7, 32.9, 11.7), Q(11.4, 36.3, 8.3)] if kd.YENI else None)))
    cek('saha', 'X3R', ('ANA_X3R',), ('YR_X3',), sinif='saha', **(dict(tohum=[Q(1.20, 18.00, 9.20), Q(-3.51, 18.80, 10.51), Q(-7.40, 19.23, 10.15), Q(-8.30, 21.86, 10.16)], son=[Q(-8.27, 34.87, 9.97), Q(-12.77, 38.11, 6.87)]) if 'X3R' in kd.KSER else dict(
        tohum=None if tasiyici.YAN_KAM is None else [Q(1.2, 18.0, 9.2), Q(-2.9, 18.9, 10.2), Q(-7.7, 19.6, 10.2), Q(-8.4, 22.5, 10.6), Q(-10.0, 30.3, 11.0), Q(-9.4, 33.0, 11.2), Q(-11.4, 36.3, 8.3)])))
    if moduller.KAMERA and kd.YENI:
        # modul (kat levhasinin altinda) -> sag kanalin icinde dumduz tek 8'li kablo -> yuva karti; kameralar oradan 4'lu fislerle ayrilir
        Zv_ = Vector((0, 0, 1))
        cek('kat', 'K_KAM', ('KAMF_ORTAK',), ('KAMY_ORTAK',), sabit=[])
        cek('saha', 'K_ON', yv_u('KAMY_ON', -Yv), ('cam_front_usb',), sinif='saha',      # yukseltilmis yuvadan on bolmenin yan duvarini duz asar
            tohum=[Q(-8.1, 16.3, 9.45), Q(-8.0, 12.6, 9.2), Q(-7.9, 9.2, 9.0), Q(-6.3, 6.2, 4.2), Q(-3.7, 4.0, 2.7), Q(-1.2, 3.1, 1.3), Q(0, 2.3, 2.2)])
        cek('saha', 'K_SOL', yv_u('KAMY_SOL', -Yv), ('cam_sol_usb',), sinif='saha',      # one cikar, pilin onunden karsiya
            tohum=[Q(-7.6, 18.5, 9.5), Q(-7.1, 15.1, 8.2), Q(5.7, 20.4, 10.8), Q(8.4, 21.7, 10.1), Q(9.9, 22.5, 9.4)])
        cek('saha', 'K_SAG', yv_u('KAMF_SAG', Zv_), ('cam_sag_usb',), sinif='saha',      # modulden yukari, bos modul yerinin ustunden one; kameraya arkadan gelir, geri donus halkasi yok
            **(dict(tohum=[Q(-7.87, 37.0, 9.7)], son=[Q(-8.1, 21.7, 9.7)]) if 'K_SAG' in kd.KSER else dict(tohum=[Q(-7.8, 35.6, 9.4), Q(-7.9, 31.0, 9.5), Q(-8.0, 25.0, 9.5), Q(-8.9, 22.8, 9.5)])))
        cek('saha', 'K_ARKA', yv_u('KAMF_ARKA', Zv_), ('cam_rear_usb',), sinif='saha',
            tohum=[Q(-7.6, 37.4, 10.2), Q(-8.0, 40.5, 10.0), Q(-5.3, 44.3, 8.9), Q(-5.1, 46.5, 7.6), Q(-4.9, 48.6, 6.0), Q(-4.0, 50.9, 5.0), Q(-1.8, 51.7, 4.3), Q(-.5, 51.7, 3.6)])      # arka sag aksin ustunden
    elif moduller.KAMERA:
        yn_ = lambda ad, yon: (ad, max(('x+', 'x-', 'z+', 'z-'), key=lambda v: (demet.cerceve(Vector(S[ad]['a']), Vector(S[ad]['u'])) @ Vector({'x': (1, 0, 0), 'z': (0, 0, 1)}[v[0]]) * (1 if v[1] == '+' else -1)).dot(yon)))
        ko_ = Vector(S['KAM_ORTAK_SAG']['p'])
        demet_hatti('KAM', 'kat', {'K_ON': ((.16, -.09), (0, None)), 'K_SOL': ((-.16, -.09), (0, None)), 'K_SAG': ((0, .19), (0, KAM_CATAL))},
                    (Q(-8.75, 32.5, 9.4), Vector((.4, -.92, 0))), (Q(-7.56, 20.9, 9.5), -Yv), tohum=[Q(-7.4, 29.6, 9.4)])      # uc kablo tek fisten tek kilifta one; sag kamera ayrilir, on ve sol birlikte surer
        cek('saha', 'K_ON', yn_('KAM_ORTAK_ON', -Yv), ('cam_front_usb',), sinif='saha',
            son=[Q(-7.8, 16.0, 9.2), Q(-7.7, 10.5, 7.9), Q(-3.7, 4.0, 2.4), Q(-1.2, 3.2, 1.4)])      # sagdan one: pil cikis hacminin disindan, ZONE_F'nin sagindan asagi, tamponun arkasindan kameraya
        cek('saha', 'K_ARKA', ('KAM_ARKA',), ('cam_rear_usb',), sinif='saha',      # fisten dik yukari
            tohum=[Q(-6.8, 36.2, 12.3), Q(-6.1, 38.7, 10.9), Q(-5.6, 43.5, 7.8), Q(-4.6, 47.6, 6.2), Q(-4.3, 50.9, 5.2), Q(-1.8, 51.7, 4.3), Q(-.5, 51.7, 3.6)])      # kit yuvasinin (s 50,2-51,2, z 4,1) ARKASINDAN iner; arka sag aksin USTUNDEN: aks suspansiyonla 1 cm yukselir
    # ===================================================================== SAHA: kanalsiz
    # X4: yuzgec fisi (eklentiler.py) davlumbazin ICINDE, ZONE_R disinda: kablo davlumbaz ic yan duvarini (|x| 9,75) gecmek zorunda.
    # Duvarda gecit yarigi ISTENIYOR (govde.py; merkez |x| 9,75, s 49,7, z 10,8; 17 x 8 mm, ust kenara acik U): cozucu oradan gecer,
    # denetim yarik acilana kadar 'GECIS X4L/X4R x liner' yazmaya devam eder.
    for sg_ in (1, -1):
        rota.delik.append((Q(sg_ * 9.75, 49.7, 10.8), .7, 'liner_R'))
    cek('saha', 'X4L', ('ZR_X4L',), ('ZL_X4',), sinif='saha',
        tohum=[Q(5.6, 49.9, 6.6), Q(7.9, 50.8, 6.7), Q(7.1, 49.3, 11.3), Q(10.1, 49.7, 10.8)])        # ZONE_R -> kuyruk kesitinin ic yani -> panel agzi -> yuzgec cekirdegi alti
    cek('saha', 'X4R', ('ZR_X4R',), ('ZR_X4_R',), sinif='saha')
    # X6: fanin kendi teli. On perdenin gecidinden (hava_tipa, O3,4 mm delik) dik gecer
    from havalandirma import GECIT
    cek('saha', 'X6', ('ANA_X6',), ('fan_emis',), sinif='saha', tohum=[Q(3.6, 19.0, 8.9), Q(GECIT['x'], 17.3, GECIT['z']), Q(GECIT['x'], 14.2, GECIT['z']), Q(4.6, 12.7, 9.6)])
    # X10: acil durdurma dugmesinin iki kontagi. Dugmenin uclarina lehimli, iskeletle gelir; T2 kirisinin altindan gecip ana karta ustten takilir
    cek('saha', 'X10', ('ANA_X10',), ('estop_uc',), sinif='sasi')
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

    def park_cift(grup, kod, fis_, yakin_, uzak_, kol, pay=2.6):
        """Iki park sensoru tek fis: ana kablo yakin sensore gider, kol fisten `pay` cm sonra ayrilir."""
        k_ = cek(grup, kod, (fis_,), yakin_)
        yol_, q_ = 0.0, k_['pts'][-1]
        for a_, b_ in zip(k_['pts'], k_['pts'][1:]):
            boy_ = (b_ - a_).length
            if yol_ + boy_ >= pay:
                yo_ = (b_ - a_).normalized()
                q_ = a_ + yo_ * (pay - yol_)
                break
            yol_ += boy_
        demet.CATAL[frozenset((kod, kol))] = q_.copy()
        KOL[kol] = 'kb_%s_%s' % (grup, kod)
        rota.kol = (kod, q_)
        cek(grup, kol, (q_, yo_), uzak_, r=.11, ped=False)
        rota.kol = None
    if kd.YENI:                                           # uc on fis tek 8'lide: govde zemin sensorune gider, dort park sensoru kollardan
        # tek gorunur ana hat: govde fisten burnun ortasina iner, sensor sirasinin arkasinda saga uzanir; F_P1 ve F_P4 ayni hattin sol ve sag devamidir.
        # Yakindaki sensorler hattan yalniz kisa ucla ayrilir
        if 'F_P1' in kd.KSER:                             # F_P1 kanalda; F_P4 sagda serbest: kanali K_ON'u yolundan itiyordu
            cek('on', 'F_EK', ('ZF_FEK',), ('zemin_on',), tohum=[Q(.2, 9.1, 1.9), Q(-2.2, 7.7, 3.2), Q(-4.3, 6.6, 4.4), Q(-4.5, 4.9, 6.5), Q(-5.5, 2.7, 5.7)])
            kol('on', 'F_EK', 'F_P1', ('park_F1',), Q(.2, 8.6, 3.0), .13, tohum=[Q(.2, 6.35, 4.2)], son=[Q(9.6, 6.4, 4.8), Q(10.8, 6.3, 3.7)])
            kol('on', 'F_P1', 'F_PL', ('park_F2',), Q(3.0, 6.35, 5.1), .11, tohum=[Q(4.3, 6.3, 5.0), Q(4.4, 3.8, 3.7)])
            kol('on', 'F_EK', 'F_P4', ('park_F4',), Q(-3.6, 7.8, 4.1), .13, tohum=[Q(-5.3, 7.2, 5.0), Q(-8.2, 7.0, 4.7), Q(-10.8, 6.4, 3.6)])
            kol('on', 'F_EK', 'F_PR', ('park_F3',), Q(-3.4, 7.1, 3.9), .11, tohum=[Q(-4.4, 6.8, 4.6), Q(-5.3, 6.1, 4.7), Q(-4.4, 4.1, 4.4), Q(-4.3, 2.8, 3.4)])
        else:
            cek('on', 'F_EK', ('ZF_FEK',), ('zemin_on',), tohum=[Q(.2, 9.1, 1.4), Q(-2.5, 8.2, 3.3), Q(-4.9, 7.3, 5.0), Q(-4.8, 6.0, 5.6), Q(-4.9, 5.2, 6.1), Q(-5.5, 2.7, 6.3)])
            kol('on', 'F_EK', 'F_P1', ('park_F1',), Q(.1, 9.0, 4.1), .13, tohum=[Q(.3, 9.0, 2.4), Q(2.9, 8.2, 3.4), Q(5.3, 7.2, 4.9), Q(8.2, 7.0, 4.7), Q(10.8, 6.4, 3.6)])
            kol('on', 'F_P1', 'F_PL', ('park_F2',), Q(3.6, 7.8, 4.0), .11, tohum=[Q(5.0, 7.0, 4.6), Q(4.7, 5.0, 4.0), Q(4.4, 3.1, 3.4)])
            kol('on', 'F_EK', 'F_P4', ('park_F4',), Q(-3.6, 7.8, 4.1), .13, tohum=[Q(-5.3, 7.2, 5.0), Q(-8.2, 7.0, 4.7), Q(-10.8, 6.4, 3.6)])
            kol('on', 'F_EK', 'F_PR', ('park_F3',), Q(-3.4, 7.1, 3.9), .11, tohum=[Q(-4.4, 6.8, 4.6), Q(-5.3, 6.1, 4.7), Q(-4.4, 4.1, 4.4), Q(-4.3, 2.8, 3.4)])
    else:
        park_cift('on', 'F_PL', 'ZF_FPL', ('park_F2',), ('park_F1',), 'F_P1')
        park_cift('on', 'F_PR', 'ZF_FPR', ('park_F3',), ('park_F4',), 'F_P4')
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
    if kd.YENI:
        dis_ = lambda u_, sg_: (Vector(S['park_R%d' % u_]['p']), Vector((sg_, 0, 0)))
        if 'R_EK' in kd.KSER:                             # kanal: ana hat ve R_P1 kuyrugun ortasindan sola; sagdaki iki kol fisin yaninda ayrilir
            cek('arka', 'R_EK', ('ZR_REK',), ('zemin_arka',), tohum=[Q(-7.0, 49.9, 6.8), Q(-7.0, 51.0, 4.4), Q(-4.2, 51.85, 5.0)], son=[Q(2.0, 52.1, 6.4)])
            kol('arka', 'R_EK', 'R_P4', dis_(4, 1), 1.9, .13, tohum=[Q(-8.3, 50.4, 6.1), Q(-10.0, 51.7, 6.1)])
            kol('arka', 'R_EK', 'R_PR', ('park_R3',), Q(-6.3, 50.1, 6.6), .11, tohum=[Q(-6.8, 50.5, 6.4), Q(-6.8, 51.2, 6.1)])
            kol('arka', 'R_EK', 'R_P1', dis_(1, -1), Q(-.4, 51.85, 6.4), .13, tohum=[], son=[Q(7.0, 51.0, 5.6), Q(8.6, 50.7, 5.8), Q(10.0, 51.7, 6.1)])
            kol('arka', 'R_P1', 'R_PL', ('park_R2',), Q(3.0, 51.85, 6.4), .11, tohum=[Q(4.2, 51.2, 5.6), Q(5.4, 50.4, 5.8), Q(6.7, 50.3, 6.1)])
        else:
            cek('arka', 'R_EK', ('ZR_REK',), ('zemin_arka',))
            kol('arka', 'R_EK', 'R_P4', dis_(4, 1), 1.9, .13, tohum=[Q(-8.3, 50.4, 6.1), Q(-10.0, 51.7, 6.1)])
            kol('arka', 'R_EK', 'R_PR', ('park_R3',), Q(-6.3, 50.1, 6.6), .11, tohum=[Q(-6.8, 50.5, 6.4), Q(-6.8, 51.2, 6.1)])
            kol('arka', 'R_EK', 'R_P1', dis_(1, -1), Q(-1.2, 51.5, 6.2), .13, sabit=[Q(3.5, 51.0, 6.0), Q(6.0, 50.5, 5.9), Q(8.2, 50.5, 5.9), Q(9.8, 51.7, 6.1)])
            kol('arka', 'R_P1', 'R_PL', ('park_R2',), Q(3.6, 51.0, 6.0), .11, tohum=[Q(5.0, 50.4, 6.2), Q(6.8, 50.0, 6.3)])
    for sg_, kod_, fis_, y_, u_, pay_ in () if kd.YENI else ((-1, 'R_PL', 'ZR_RPL', 2, 1, 2.0), (1, 'R_PR', 'ZR_RPR', 3, 4, 2.6)):
        park_cift('arka', kod_, fis_, ('park_R%d' % y_,), (Vector(S['park_R%d' % u_]['p']), Vector((sg_, 0, 0))), 'R_P%d' % u_, pay=pay_)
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
        if kd.YENI:                                       # iki sensor tek 4'lu fis: govde bir sensore, kol obur yone
            ucu_ = []
            for pn_ in (p1, p2):
                ps_, as_ = Vector(S['park_' + pn_]['p']), Vector(S['park_' + pn_]['a'])
                ucu_.append((ps_, (as_ + Vector((0, math.copysign(1, S['Y%s_P1' % sd]['p'][1] - ps_.y), 0)) * 1.2).normalized()))
            v_, t_ = iyi_cikis('Y%s_P1' % sd, ucu_[0], 'Y%s_P1' % sd)
            cek('yan_' + sd, 'Y%s_P1' % sd, ('Y%s_P1' % sd, v_), ucu_[0], tohum=t_)
            kol('yan_' + sd, 'Y%s_P1' % sd, 'Y%s_P2' % sd, ucu_[1], 2.0, .11)
        for kd_, pn_ in () if kd.YENI else (('Y%s_P1' % sd, p1), ('Y%s_P2' % sd, p2)):
            # sensor arkasindaki lehim ucu: tel pedden capraz cikar (yari iceri, yari karta dogru); dik cikis 90 derece donus ister, yer yok
            ps_, as_ = Vector(S['park_' + pn_]['p']), Vector(S['park_' + pn_]['a'])
            yk_ = Vector(S[kd_]['p']) - ps_
            yk_ = Vector((0, math.copysign(1, yk_.y), 0))
            uc_ = (ps_, (as_ + yk_ * 1.2).normalized())
            if tasiyici.YAN_KAM is None:
                cek('yan_' + sd, kd_, (kd_, usb_var(kd_, -yk_)), uc_)
            elif kd_ in FIS:                              # kart 180 derece donuk: on sensorun fisi arkada, arkaninki onde; iki kablo caprazlasir
                v_, t_ = iyi_cikis(kd_, uc_, kd_)
                cek('yan_' + sd, kd_, (kd_, v_), uc_, tohum=t_)
        ly = nokta('isiklar', 'led_yan_' + sd)
        if ly is not None:
            sl_ = S['Y%s_LED' % sd]
            ic_ = -Xv * math.copysign(1, ly.x)
            cek('yan_' + sd, 'Y%s_LED' % sd, ('Y%s_LED' % sd,) if tasiyici.YAN_KAM is None else (Vector(sl_['p']), [Vector(sl_['a']), ic_, ic_ - Zv * .7, ic_ + Zv * .7, ic_ - Yv * .7]), (ly - Vector((math.copysign(.3, ly.x), 0, 0)), Yv))
    cek('kat', 'K_GPS', ('ANA_KGPS',), ('GPS_K',), sabit=[])            # 4 cm duz hat: iki fis ayni eksende karsilikli
    if moduller.SERIT:
        cek('kat', 'K_BEYIN', ('ANA_KBEYIN',), ('SERIT_K',), eksen=True, tohum=[Q(.56, 37.6, 9.3), Q(-3.91, 36.9, 10.1)])
    if moduller.KAMERA and kd.YENI:
        cek('kat', 'K_PI', ('ANA_KPI',), ('KAM_GUC', 'z+'), eksen=True, **(dict(tohum=[Q(-.33, 37.55, 9.05)], son=[Q(-6.41, 36.95, 8.85)]) if 'K_PI' in kd.KSER else dict(tohum=[Q(-.33, 37.4, 9.0), Q(-6.41, 37.0, 9.0)])))
        cek('kat', 'K_ETH', ('pi_eth', 'x-'), ('KAM_ETH', 'z+'), tohum=[Q(4.8, 45.0, 8.6), Q(2.4, 42.5, 11.4), Q(-3.5, 39.0, 11.2), Q(-5.2, 37.6, 10.4), Q(-5.2, 36.8, 9.2)])      # USB fislerinin arkasindan doner, K_BEYIN ve K_PI'nin ustunden asar
    elif moduller.KAMERA:
        cek('kat', 'K_PI', ('ANA_KPI',), yn_('KAM_GUC', Xv))
        ku_ = Vector(S['KAM_USB']['p'])
        demet_hatti('USB', 'kat', {'K_USB2': ((.11, -.11), (0, None)), 'K_USB1': ((-.11, .11), (0, None))},
                    (Q(-9.0, 41.5, 8.95), Vector((.35, .94, 0))), (Q(-6.05, 43.03, 9.6), Vector((.96, 0, .29))), tohum=[Q(-8.35, 43.25, 9.0)])
        cek('kat', 'K_USB1', yn_('KAM_USB_1', Yv), ('pi_usb0', usb_var('pi_usb0', -Yv)), son=[Q(-4.9, 42.9, 9.8), Q(.6, 39.5, 10.0), Q(1.8, 38.75, 10.0), Q(3.71, 36.44, 13.1), Q(4.78, 37.5, 8.38)])
        cek('kat', 'K_USB2', yn_('KAM_USB_2', Yv), ('pi_usb2', usb_var('pi_usb2', Yv)), son=[Q(-3.3, 45.0, 8.8), Q(1.6, 46.0, 8.6), Q(4.7, 47.0, 8.4)])
        for kd_, sk_, sg_ in (('K_SAG', 'KAM_ORTAK_SAG', -1), ('K_SOL', 'KAM_ORTAK_SOL', 1)):
            if 'cam_%s_usb' % kd_[2:].lower() in S:
                cek('saha', kd_, yn_(sk_, -Yv), ('cam_%s_usb' % kd_[2:].lower(),), sinif='saha',      # sol: sag seritten one iner, GPS'in onunden karsiya gecer (ANA KART'in sigortalari acik kalir)
                    son=[Q(-7.2, 19.0, 10.5), Q(-5.6, 18.6, 10.9), Q(6.1, 20.8, 10.9), Q(9.8, 22.6, 9.6)] if sg_ > 0 else [Q(-7.9, 25.2, 9.6), Q(-7.8, 21.6, 9.9)])      # kamera govdenin icinde, fisi iceri-arkaya bakar
    if not moduller.SERIT:
        cek('kat', 'K_PI', ('ANA_KPI',), ('P5_IN',))
        cek('kat', 'K_USBC', ('P5_OUT',), ('pi_usbc', usb_var('pi_usbc', Yv)))         # 90 derece USB-C fis, kablo Pi kenari boyunca arkaya, U ile klemense
        cek('kat', 'K_USB', ('pi_usb1', 'z+'), ('ANA_USB',))
    if OPS['ses']:
        cek('kat', 'K_SPK', ('SES_SPK',), ('spk',), tohum=[Q(-7.1, 39.6, 7.82), Q(-8.4, 36.3, 7.78)])      # kamera kartinin altindan
        cek('kat', 'K_SES', ('PI40',) if moduller.SERIT else (Q(-3.2, 43.18, 8.25), Vector((0, .5, .87))), ('SES_K',))
    # ucuz algilayicilar (algilayici.py). Genisleme fisinden once zemin moduludur; kizilotesi alicinin uc teli modulun pedlerinden devam eder
    if OPS['dusme']:
        fek_ = next(q[4] for q in KAYIT if q[1] == 'F_EK') if kd.YENI else cek('on', 'F_EK', ('ZF_FEK',), ('zemin_on',))
        if moduller.EK_MODUL and fek_ and 'EK_J' in S:    # MODUL taban karti (yalniz yer denemesi): ayni bes tel F_EK demetinin sag bukumunden catallanir (I2C ortak)
            q1_ = min(fek_['pts'], key=lambda q: (q - Q(-4.0, 5.3, 6.1)).length)
            demet.CATAL[frozenset(('EK_J', 'F_EK'))] = q1_.copy()
            cek('on', 'EK_J', (q1_, Vector((-.8, .5, .3))), ('EK_J', 'x-'), r=.125, ped=False,       # sag ust borunun yani (soldaki X1'in aynasi), sonra X3R'nin ustunden modulun fisine onden. Yayin 6 mm disindan gecer; dort klips tutar: ucu gecme, biri vidali (ek_klips.py)
                sabit=[Q(*v) for v in ((-4.8, 5.7, 6.3), (-6.1, 8.0, 7.3), (-7.45, 10.5, 9.35), (-7.5, 18.0, 9.35), (-7.75, 19.4, 9.6), (-9.7, 21.6, 8.97))])
        if not kd.YENI:
            cek('arka', 'R_EK', ('ZR_REK',), ('zemin_arka',))
        if OPS['ir_alici']:
            cek('on', 'F_IR', ('zemin_on_ir',), ('ir_alici_on',), r=.10)
            cek('arka', 'R_IR', ('zemin_arka_ir',), ('ir_alici_arka',), r=.10)
    elif OPS['ir_alici']:
        cek('on', 'F_EK', ('ZF_FEK',), ('ir_alici_on',))
        cek('arka', 'R_EK', ('ZR_REK',), ('ir_alici_arka',))
    if OPS['isi']:
        # ESC'nin sicaklik uclari J_ESCS kabugunun 4 ve 5. gozunden: fisin arkasinda gaz kablosundan ayrilir
        k_ = next(q[4] for q in KAYIT if q[1] == 'J_ESCS')
        nk_ = demet.ornekle(k_['pts'], .1)
        i_ = min(range(1, len(nk_) - 1), key=lambda j: (nk_[j] - Q(2.7, 24.85, 6.5)).length)      # gaz kablosuyla birlikte ESC'nin ucuna kadar gider, sensorun hizasinda ayrilir
        q_ = nk_[i_]
        demet.CATAL[frozenset(('J_ESCS', 'J_ISIE'))] = q_.copy()
        KOL['J_ISIE'] = 'kb_sasi_J_ESCS'
        rota.kol = ('J_ESCS', q_)
        cek('sasi', 'J_ISIE', (q_, nk_[i_ + 1] - nk_[i_ - 1]), ('ntc_esc',), sinif='sasi', ped=False, eksen=True, duz_a=.05, kuy=(.04, None), tohum=[Q(1.35, 25.1, 6.3), Q(1.35, 25.1, 4.25)])
        rota.kol = None
        if kd.YENI:
            # motorla faz kablolari arasindaki dik bosluktan (x 5,6): motor yuzeyine 8 mm
            kol('sasi', 'J_HALL', 'J_ISIM', ('ntc_motor',), Q(6.98, 36.45, 6.0), .095, sabit=[Q(5.6, 36.5, 6.1), Q(5.6, 43.0, 5.9)], eksen=True)
        else:
            cek('sasi', 'J_ISIM', ('MOT_ISIM',), ('ntc_motor',), sinif='sasi')
    # ===================================================================== klipsler
    # Kural: 6 cm'den uzun her serbest kablo parcasinda (kanal ici haric) en cok ~5 cm'de bir klips. Klips yalniz kablonun KENDI modulunun
    # sabit tasiyicisina (saha kablosunda iskelet / kanal / tasiyici) oturur; direk yuzeye dik iner ve ucunun (2 x 2 mm) dort kosesi ayni yuzeye
    # 0,3 mm icinde degmedikce klips konmaz (yay, mil, motor, sokulur panel, baska modul, pil cikis hacmi: yasak).
    KLIPS_ADIM = 5.0
    TABAN_T = BVHTree.FromPolygons(eng._vs, [f_ for f_, n_ in zip(eng._fs, eng.adlar) if n_ != 'chassis_plate'])
    KLIPS_DIREK = 3.0                                     # klips govdesi + direk boyu en cok 30 mm (baski tasiyicida direkli eyer)
    EV = {'on': ('carrier_front',), 'arka': ('carrier_rear',), 'yan_L': ('carrier_side_L',), 'yan_R': ('carrier_side_R',), 'kaput': ('body_hood',),
          'hava': ('fan_govdesi', 'kopru_kanali', 'on_perde'), 'kat': ('deck_plate',), 'iskelet': ('estop_braket', 'frame_nodes'), 'yuzgec_L': ('carrier_fin_L',), 'yuzgec_R': ('carrier_fin_R',),      # hava modulunde eyer kanalin kendi baski parcasi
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

    # sonradan takilan parcanin girdigi hacim (x0, x1, s0, s1, z0, z1): eyer ve diregi orada olamaz, yoksa parca takilirken ona carpar (montaj_test, bos_yer_test)
    YK = elektronik.YEDEK_KUTU
    GIRME = [(YK['x'][0] - .25, YK['x'][1] + .25, YK['s'][0] - .25, YK['s'][1] + .25, YK['z'][0] - .05, YK['z'][1] + .1),      # bos modul yeri
             (-1.8, 2.1, 49.6, 57.0, 1.5, 7.0)]                                                                       # park kamerasi braketiyle arkadan-alttan girer
    AK_ = eng_kutu('ana_kart')                            # ana kart kata ustten iner
    GIRME.append((AK_[0] - .2, AK_[3] + .2, AK_[1] + o.HL - .25, AK_[4] + o.HL + .25, 7.4, 11.0))
    ZO_ = eng_kutu('zemin_on')                            # on zemin sensoru yerine alttan cikar
    GIRME.append((ZO_[0] - .35, ZO_[3] + .35, ZO_[1] + o.HL - .35, ZO_[4] + o.HL + .35, ZO_[2] - 5.0, ZO_[5] + .35))
    YAN_GIRME = []
    for h_ in 'LR':                                       # yan kart, tezgahta tasiyicisina icten disa surulur: yalniz tasiyicinin kendi eyerlerini ilgilendirir
        YK_ = eng_kutu('yan_karti_' + h_)
        YAN_GIRME.append((YK_[0] - (3.0 if h_ == 'L' else .1), YK_[3] + (.1 if h_ == 'L' else 3.0), YK_[1] + o.HL - .3, YK_[4] + o.HL + .3, YK_[2] - .3, YK_[5] + .3))
    SERIT_T = BVHTree.FromPolygons(eng._vs, [f_ for f_, a_ in zip(eng._fs, eng.adlar) if a_ == 'pi_serit']) if 'pi_serit' in eng.adlar else None

    ISKELET_T = BVHTree.FromPolygons(eng._vs, [f_ for f_, a_ in zip(eng._fs, eng.adlar) if a_.startswith(('frame_tubes', 'frame_hoops', 'frame_nodes'))])
    BORU_T = BVHTree.FromPolygons(eng._vs, [f_ for f_, a_ in zip(eng._fs, eng.adlar) if a_.startswith('frame_tubes')])

    def iskelet_yolunda(p, ev, pay):
        """Kat alttan kalkar (9 cm), cember ve kulaklar borulara ustten oturur (8 cm): eyer iki halde de alttan / ustten gelirken iskelete carpmamali."""
        kat = ev == 'deck_plate'
        if not kat and not ev.startswith(('frame_hoops', 'frame_kulak' if kd.YENI else 'frame_kulak_yan')):
            return False
        if kd.YENI and ev.startswith(('frame_kulak', 'frame_hoops')) and BORU_T.find_nearest(p, pay + .06)[0] is not None:      # kulak ve cember borunun cevresinde: eyer boruya degmesin
            return True
        agac, yon_, boy = (ISKELET_T, Vector((0, 0, -1)), 9.0) if kat else (BORU_T, Zv, 8.0)
        return any(agac.ray_cast(p + Vector((dx, dy, 0)), yon_, boy)[0] is not None for dx in (-pay, 0, pay) for dy in (-pay, 0, pay))

    def serit_yolunda(p, pay=.4):
        """Pi seridi Pi'nin ustune 6 cm yukaridan dik iner: eyer onun ustundeki sutunda olamaz."""
        return SERIT_T is not None and any(SERIT_T.ray_cast(p + Vector((dx, dy, .1)), Vector((0, 0, -1)), 6.0)[0] is not None for dx in (-pay, 0, pay) for dy in (-pay, 0, pay))

    def girme_yolunda(p, ev=''):
        s_ = o.s_of(p)
        if kd.YENI and ev == 'carrier_side_R' and p.x > -9.2:      # sag yan modul iskeletten sonra takilir: iceri uzanan eyer boyuna boruya girer
            return True
        return any(a_ < p.x < b_ and c_ < s_ < d_ and e_ < p.z < f_ for a_, b_, c_, d_, e_, f_ in GIRME + (YAN_GIRME if ev.startswith('carrier_side') else []))

    def gps_yolunda(q):
        """GNSS modulu ustten iner: ayak izinin ustunde eyer durmaz (yol_payi eyeri keser, kopuk kirinti kalir)."""
        if kd.YENI and 6.3 < q.x < 7.7 and 17.6 < o.s_of(q) < 18.8 and 8.2 < q.z < 10.3:      # kanal kapaginin surulme yolu
            return True
        return q.z > 8.9 and abs(q.x - elektronik.GPS_C[0]) < elektronik.GPS_D + .65 and abs(o.s_of(q) - elektronik.GPS_C[1]) < elektronik.GPS_D + .65
    def KL_KOD(*kodlar):
        """Eyeri aranan kablo (demette: uyelerden biri) bu kodlardan mi?"""
        return any(q in kodlar for q in KLIPS_KOD[0])
    KLIPS_KOD = [()]                                    # NTC kablolarinda z 6,4'ten yukarida eyer yok: kat levhasi oraya ustten iner

    def kart_yolunda(p):
        """GUC KARTI braketine ustten iner: kartin izinde ve cevresindeki 4 mm'de kart duzeyinden yukarida eyer olamaz."""
        G_ = tt.GUC
        return G_['x'][0] - .4 <= p.x <= G_['x'][1] + .4 and G_['s'][0] - .8 <= o.s_of(p) <= G_['s'][1] + .4 and p.z > G_['z'] - .4

    def evde(ad, evler):
        """Eyer bu parcaya oturabilir mi? Ek yan boru cemberlerin icinden arkadan surulur: ustune eyer konmaz."""
        return ad.startswith(evler) and ad != 'frame_tubes_sira'

    def klips_yeri(p, yon, r, evler, egik=False):
        """p'de kabloya dik yonlerde en yakin uygun yuzey: (mesafe, yon vektoru, parca, en buyuk taban araligi) ya da None.
        egik: yuzey diregin eksenine dik olmak zorunda degil (direk tasiyiciyla tek baski, ucu yuzeye gomulur)."""
        if pil_hacminde(p) or alet_yolunda(p, r + .12) or (evler == EV['sasi'] and KL_KOD('J_ISIE', 'J_ISIM') and (kart_yolunda(p) or p.z > 6.4)) or (KL_KOD('K_SES') and p.z > 9.0):      # K_SES: T3 kirisinin altinda eyer yok
            NEDEN['alet'] = NEDEN.get('alet', 0) + 1
            return None
        if any(eng.adlar[i_].startswith(('spring_', 'shock_F', 'shock_R')) for _l, _n, i_, _d in eng.bvh.find_nearest_range(p, r + .65)):
            NEDEN['yay'] = NEDEN.get('yay', 0) + 1        # amortisor calisirken yay yana yatar: eyer 6 mm uzakta durur (sozlesme_test)
            return None
        if KL_KOD('K_SOL') and (p - Q(7.6, 21.3, 10.35)).length < .9:      # eyer on halkanin borusuna giriyordu (montaj_test)
            NEDEN['girme'] = NEDEN.get('girme', 0) + 1
            return None
        lim = KLIPS_EGIK if egik else KLIPS_DIREK
        kom = eng.bvh.find_nearest(p, r + .075)           # yatak duvarlari (r + 0,6 mm) icin yer
        if KL_KOD('M_A', 'M_B', 'M_C') and r > .4:         # ust uste dizili demet: kesit dar ve yuksek, zarf dairesi yandaki duvari bosuna yakin gosterir
            kom = min((eng.bvh.find_nearest(p + Zv * k_, .225 + .12) for k_ in (-.47, 0, .47)), key=lambda q: 9.0 if q[0] is None else q[3])
        u = yon.orthogonal().normalized()
        v = yon.cross(u).normalized()
        en = None
        ny_ = 240 if KL_KOD('J_STEER') else 48            # direksiyon kablosunun tutundugu braket kolu 1,6 mm kalin: seyrek yonler kaciriyordu
        yonler = [u * math.cos(2 * math.pi * i / ny_) + v * math.sin(2 * math.pi * i / ny_) for i in range(ny_)]
        yak = None                                        # kendi tasiyicisinin en yakin noktasina dogru (izgara yonleri ince cubugu kacirabilir)
        for loc_, nor_, idx_, dist_ in eng.bvh.find_nearest_range(p, lim):
            if evde(eng.adlar[idx_], evler) and (yak is None or dist_ < yak[1]):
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
            if ad_.startswith(SANAL) or not evde(ad_, evler) or (ad_ == 'side_guards' and KL_KOD('J_ISIE', 'J_ISIM', 'M_A', 'M_B', 'M_C')) or pil_hacminde(hh[0]) or abs(hh[1].dot(d)) < (.3 if egik else .8):
                nd_ = 'egik' if evde(ad_, evler) else 'baska:' + ad_
                NEDEN[nd_] = NEDEN.get(nd_, 0) + 1
                continue
            if ad_ == 'center_diff' and not (hh[0].z > 6.7 and hh[1].z > .9):      # yalniz sabit ust plakanin ustu, donen disli degil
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
            if kd.YENI and ad_ == 'chassis_plate' and hh[0].x > 2.6 and 28.0 < o.s_of(hh[0]) < 42.0 and TABAN_T.find_nearest(hh[0] + Zv * .10, .215)[0] is not None:      # sasi kablo yolu: diregin dibinde 3 mm'lik tabana yer kalsin
                NEDEN['taban'] = NEDEN.get('taban', 0) + 1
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
            if (ad_.startswith('frame_kulak_') and not kd.YENI or ad_ == 'carrier_side_R') and KL_KOD('K_SAG', 'K_ON', 'K_SOL') or any(gps_yolunda(p + d * (hh[3] * i_ / 12)) for i_ in range(13)) or (KL_KOD('K_ON') and ad_ == 'carrier_front' and p.z < 2.4) or (egik and hh[3] > 2.6 and KL_KOD('K_ARKA', 'R_EK')) or any(
                    girme_yolunda(p + d * (hh[3] * i_ / 12), ad_) for i_ in range(12)):      # kulak boruya gecerken eyeri boruya, on tasiyicinin alcak eyeri alt panele, uzun egik direk arka tasiyicinin kesigine geliyor
                NEDEN['girme'] = NEDEN.get('girme', 0) + 1
                continue
            if serit_yolunda(p) or ad_ == 'deck_plate' and any(pi_yolunda(p + d * (hh[3] * i_ / 8)) for i_ in range(9)):
                NEDEN['pi'] = NEDEN.get('pi', 0) + 1
                continue
            if any(takma_yolunda(p + d * (hh[3] * i_ / 2), r + .2, ad_) for i_ in range(3)) or any(iskelet_yolunda(p + d * (hh[3] * i_ / 4), ad_, r + .2 if not i_ else .15) for i_ in range(5 if kd.YENI and ad_.startswith(('frame_kulak', 'frame_hoops')) else 4)) or kd.YENI and ad_.startswith(('frame_kulak', 'frame_hoops')) and BORU_T.find_nearest(hh[0] + d * (fark + .05), .18)[0] is not None:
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
    # X3R: eyer GPS modulunun inis yolunda, X4L: arka tasiyicinin ve kulagin icinde kaliyordu
    ETIKET_BOS = {'R_L4': (3.3, 5.4), 'X3R': (1.6, 3.8), 'X4L': (4.4, 6.8)}
    # elle yer: dar yuzeye (4 mm) ceyrek santimlik adimla rastlanmiyor. X4L: yuzgec tasiyicisinin duz ust kenari (x 8,2-8,4, z 10,05), kablo 5 mm ustunden gecer; (x, s, z), parca
    ELLE = {'X4L': ((8.00, 49.64, 10.41), 'carrier_fin_L')}
    if kd.YENI:                                           # J_HALL: guc braketinin arka dikmesi (x 7,33-7,72, 4 mm genis yuz), diregi one bakar
        ELLE['J_HALL'] = ((7.52, 36.45, 5.88), 'guc_braket', -Yv)
    TERCIH = {'M_B': [(5.1, 30.1, 3.6), (6.3, 36.4, 3.9), (5.5, 32.95, 3.8)], 'J_STEER': [(-1.4, 23.0, 5.8)], 'J_BAL': [(-.4, 34.4, 7.4)]} if kd.YENI else {}      # demette ilk eyer: uc fazin birlestigi yer
    klips_rapor, klips_max, klips_egik = [], 0.0, []
    EYER_P, DIREK_P, ORTAK_K = [], [], []
    EYERLER, IKIZ = [], []                                # konan eyerler (dugum, yatak merkezi, diregin yonu, tasiyici, yatak yaricapi, kod); ortak kelepceye giren kablolar
    KABLO_NOK = [(q[1], q[4]['r'], demet.ornekle(q[4]['pts'], .25)) for q in KAYIT] if kd.YENI else []

    def ikiz_yeri(p, yon, r, evler, kod):
        """Yakindaki bir eyerin diregine ikinci yatak: (eyer, kol vektoru) ya da None. Yeni direk gerekmez; kol en cok 30 mm (KLIPS_DIREK), komsu yatagin agzini kapatmaz."""
        en = None
        for ey_ in EYERLER:
            nm_, pe_, ae_, ad_, re_, ke_ = ey_
            v_ = pe_ - p
            L_ = v_.length
            if ke_ == kod or not evde(ad_, evler) or not r + re_ + .16 < L_ < r + re_ + 2.6 or abs(v_.dot(yon)) > .13 or (-v_ / L_).dot(-ae_) > .35 or en and L_ > en[2]:
                continue
            v_ = v_ - yon * v_.dot(yon)
            kol_ = v_ * ((v_.length - re_ - .035) / v_.length)
            d_ = v_.normalized()
            if kod in ('K_SAG', 'K_ON', 'K_SOL') and ad_ == 'carrier_side_R':      # klips_yeri ile ayni kural: kol, parca takilirken boruya geliyor
                continue
            if pil_hacminde(p) or alet_yolunda(p, r + .12) or gps_yolunda(p) or serit_yolunda(p) or boru_yolunda(p) or girme_yolunda(p, ad_) or takma_yolunda(p, r + .2, ad_) or iskelet_yolunda(p, ad_, r + .2):
                continue
            yakin_ = eng.bvh.find_nearest(p, r + .14)
            if yakin_[0] is not None or any(eng.bvh.find_nearest(p + kol_ * (i_ / 6), .15)[0] is not None for i_ in range(1, 6)):
                continue
            if any(k_ not in (kod, ke_) and any((p + kol_ * (i_ / 6) - q_).length < rk_ + (.18 if i_ else r + .10) for i_ in range(7) for q_ in nk_ if (q_ - p).length < 3) for k_, rk_, nk_ in KABLO_NOK):
                continue
            if any((p - q_).length < r + .3 for q_ in EYER_P if (q_ - pe_).length > .6):
                continue
            en = (ey_, kol_, L_)
        return en
    YOLDA = []
    NEDEN = {}
    KIT_YUZEY = ('chassis_plate', 'side_guards', 'center_diff')
    o.anchors_save('kablo_orta', {q[1]: [[round(c, 3) for c in tuple(p_)] for p_ in q[4]['pts']] for q in KAYIT})      # modelin kendi koordinatinda kesin orta cizgi: tools/kablo_orta.py
    ONDER = {h_['kod'][0]: h_ for h_ in HATLAR}           # demetin bastan sona giden uyesi: ortak eyerler onun boyunca konur, oteki uyelere destek sayilir
    DESTEK = {}                                           # kod -> ortak eyerlerin kendi uzerindeki noktalari

    def demette(kod, p):
        """Kablo bu noktada bir demetin icinde mi? -> (uyeler, eksen noktasi, zarf yaricapi) ya da None."""
        for h_ in HATLAR:
            for ic_, hat_, rz_ in sorted(h_['parca'], key=lambda q: -len(q[0])) if kod in h_['kod'] else ():      # catalda kalabalik parca: eyer hepsini tutar
                if kod in ic_:
                    q_ = min(hat_, key=lambda q: (q - p).length)
                    if (q_ - p).length < rz_ and q_ not in (h_['parca'][0][1][0], h_['parca'][-1][1][-1]):
                        uy_ = [min(kp_[4]['pts'], key=lambda q: (q - q_).length) - q_ for kp_ in KAYIT if kp_[1] in ic_]
                        return ic_, q_, rz_ + (KILIF if h_['kilif'] else 0.0), uy_, KILIF if h_['kilif'] else 0.0
        return None
    OLUK = []                                             # (dugum, kod, boy, en uzun kok, tasiyici, kok sayisi)
    OLUK_LIM = os.environ.get('BAT_OLUK', '1') != '0'

    # oluk konmaz: tasiyici yerine takilirken komsusuna degiyor (montaj_test 'yol' olcutunun buldugu yerler): (tasiyici, x, s, z, yaricap cm)
    OLUK_YASAK = [('carrier_rear', 7.33, 51.89, 6.97, .6), ('carrier_rear', 7.15, 49.51, 8.89, .75), ('carrier_rear', 10.45, 51.9, 8.85, .8), ('deck_plate', 3.65, 18.9, 9.3, .95),
                  ('frame_nodes', -7.76, 15.17, 9.01, .8), ('frame_kulak_yuzgec', 7.37, 49.81, 7.62, .9), ('carrier_side_R', -12.12, 34.56, 8.15, .75), ('carrier_front', -5.21, 1.9, 6.07, .75), ('carrier_front', 4.9, 8.9, 9.08, .6),
                  ('frame_nodes', 7.68, 9.07, 10.05, .5)]             # son satir: yalniz kok (cemberin kesilen kosesi, kok kopuk kaliyor)
    KOK_ARA, KOK_UC, YON_N = 6.5, 2.2, 24                  # iki kok arasi ve kokten sonra bosta uzanan en cok boy (cm); agiz yonu adaylari

    def oluk_yerleri(grup, kod, r, smp, yol_, ser, evler):
        """Kabloyu izleyen, tasiyiciyla tek baski kablo olugu (tava): kollar arasinda kopru gibi uzanir, tasiyiciya koklerle iner; [(ilk, son ornek)] doner."""
        n = len(smp)
        if not kd.YENI or not OLUK_LIM or grup in ('pil', 'sasi') or kod in ESNEK or kod in ONDER or kod == 'EK_J' or yol_[-1] < 3.0:
            return []
        ev_ = tuple(e_ for e_ in evler if e_ not in KIT_YUZEY and not e_.startswith('frame_tubes'))
        KLIPS_KOD[0] = (kod,)
        eb_ = ETIKET_BOS.get(kod, (0, 0))
        oteki = [(rk_, q_) for k_, rk_, nk_ in KABLO_NOK if k_ != kod for q_ in nk_]
        kdo = KDTree(len(oteki))
        for i_, (_r, q_) in enumerate(oteki):
            kdo.insert(q_, i_)
        kdo.balance()
        yon = [(smp[min(j + 1, n - 1)] - smp[max(j - 1, 0)]).normalized() for j in range(n)]
        ned, kok = {}, {}
        aday = [j for j in range(1, n - 1) if not ser[j] and min(yol_[j], yol_[-1] - yol_[j]) >= .9 and not eb_[0] < yol_[j] < eb_[1] and not demette(kod, smp[j])]
        for j in aday:
            y_ = klips_yeri(smp[j], yon[j], r, ev_, True)
            if y_ is not None:
                kok[j] = y_

        def engel(j, ad):
            """Oluk govdesi (duvar ve taban) j'de neye takilir? Agiz yonunden bagimsiz."""
            p = smp[j]
            if any(eng.adlar[i_] != ad and not eng.adlar[i_].startswith(SANAL) for _l, _n, i_, _d in eng.bvh.find_nearest_range(p, r + .19)):
                return 'komsu'
            if any(d_ < r + oteki[i_][0] + .17 for _c, i_, d_ in kdo.find_range(p, r + .6)):
                return 'kablo'
            if rota.fkd is not None and rota.fkd.find_range(p, r + .24):
                return 'fis'
            if pil_hacminde(p) or alet_yolunda(p, r + .14) or gps_yolunda(p) or serit_yolunda(p) or boru_yolunda(p) or KL_KOD('K_SES') and p.z > 9.0:
                return 'alet'
            if girme_yolunda(p, ad) or takma_yolunda(p, r + .2, ad) or iskelet_yolunda(p, ad, r + .2) or not ad.startswith('carrier_fin') and yuzgec_yolunda(p, r + .25) or ad == 'deck_plate' and pi_yolunda(p):
                return 'takma'
            if ad == 'deck_plate' and not -4.4 < p.x < 8.0 and abs(o.s_of(p) - 37.27) < .45:
                return 'derz'
            if any(eng.adlar[i_].startswith(('spring_', 'shock_F', 'shock_R')) for _l, _n, i_, _d in eng.bvh.find_nearest_range(p, r + .65)):
                return 'yay'
            if any(ad.startswith(e_) and (p - Q(x_, s_, z_)).length < y_ for e_, x_, s_, z_, y_ in OLUK_YASAK if y_ > .5):
                return 'yol'
            if abs(p.x) < 4.05 + r + .3 and 50.2 - r - .3 < o.s_of(p) < 51.15 + r + .3 and 1.96 - r - .3 < p.z < 4.1 + r + .3:
                return 'kit'                              # kit tanima yuvasi (kit_yuva.py) sonradan kurulur, engel agacinda yok (HARIC): kutusu elle
            if any((p - q_).length < r + .5 for q_ in EYER_P):
                return 'eyer'
            return None

        # agiz yonleri: kablo boyunca burulmadan tasinan catki
        cat = [None] * n
        cat[0] = yon[0].orthogonal().normalized()
        for j in range(1, n):
            v = cat[j - 1] - yon[j] * cat[j - 1].dot(yon[j])
            cat[j] = v.normalized()
        yn_ = lambda j, m: cat[j] * math.cos(2 * math.pi * m / YON_N) + yon[j].cross(cat[j]) * math.sin(2 * math.pi * m / YON_N)
        agz = {}

        def agiz(j, m):
            if (j, m) not in agz:
                a = yn_(j, m)
                bos_ = True
                for sg in (-.7, 0, .7):
                    h_ = eng.bvh.ray_cast(smp[j] + yon[j].cross(a) * (sg * r), -a, r + .45)
                    if h_[0] is not None and not eng.adlar[h_[2]].startswith(SANAL):
                        bos_ = False
                agz[(j, m)] = bos_
            return agz[(j, m)]

        def diz(js, ad):
            """js: ardisik temiz ornekler. Agiz yonlerini en az burulmayla secer; [(j, yon)] ya da kisa parcalar."""
            out, on, iz = [], None, []
            def kapat():
                if iz:
                    m = min(iz[-1][1], key=lambda q: iz[-1][1][q][0])
                    yol = []
                    for j_, tb in reversed(iz):
                        yol.append((j_, m))
                        m = tb[m][1]
                    out.append(yol[::-1])
            for j in js:
                tb = {}
                for m in range(YON_N):
                    if not agiz(j, m):
                        continue
                    a = yn_(j, m)
                    c = 0.0
                    if j in kok and kok[j][2] == ad:
                        c = .25 * (1 - a.dot(kok[j][1].normalized())) / (.4 + kok[j][0])      # yuzey yakinsa taban oraya baksin
                    if on is None:
                        tb[m] = (c, None)
                    else:
                        g_ = [(on[q][0] + .12 * abs(w_), q) for w_ in (-1, 0, 1) for q in ((m + w_) % YON_N,) if q in on]
                        if g_:
                            b_ = min(g_)
                            tb[m] = (b_[0] + c, b_[1])
                if not tb and on is not None:
                    kapat()
                    iz, on = [], None
                    continue
                if not tb:
                    ned['agiz'] = ned.get('agiz', 0) + 1
                    continue
                iz.append((j, tb))
                on = tb
            kapat()
            return out
        dolu_, parca = set(), []
        while True:
            en = None
            for ad in {q[2] for q in kok.values()}:
                tem = []
                for j in aday:
                    if j in dolu_:
                        continue
                    e_ = engel(j, ad)
                    if e_:
                        ned[e_] = ned.get(e_, 0) + 1
                    else:
                        tem.append(j)
                dz, on = [], None
                for j in tem:
                    if on is not None and j == on + 1:
                        dz[-1].append(j)
                    else:
                        dz.append([j])
                    on = j
                for js in dz:
                    for yl in diz(js, ad):
                        # koklar: en ucuz dizi. Kok, agizdan cikmaz; diregi komsu kablodan ve parcadan uzak (klips_yeri + burada kablo)
                        kk = []
                        for q, (j, m) in enumerate(yl):
                            if j in kok and kok[j][2] == ad and kok[j][1].normalized().dot(yn_(j, m)) > -.2:
                                v = kok[j][1]
                                if any(ad.startswith(e_) and (smp[j] + v * (i_ / 8) - Q(x_, s_, z_)).length < y_ for e_, x_, s_, z_, y_ in OLUK_YASAK for i_ in range(9)):
                                    continue
                                if any(d_ < oteki[k_][0] + .19 for i_ in range(1, 9) for _c, k_, d_ in kdo.find_range(smp[j] + v * (i_ / 8), .6) if (v * (i_ / 8)).length > r + .1):
                                    continue
                                if any((smp[j] + v * (i_ / 8) - q0_.lerp(q1_, j_ / 8)).length < .4 for q0_, q1_, e0_ in DIREK_P if e0_ != ad for i_ in range(9) for j_ in range(9)):
                                    continue
                                kk.append((q, kok[j][0]))
                        if not kk:
                            continue
                        Y = lambda q: yol_[yl[q][0]]
                        tb = {}                               # q -> (puan, onceki): puan = kapsanan boy - kok bedeli
                        for q, d_ in kk:
                            bas_ = min(KOK_UC, Y(q) - Y(0))
                            tb[q] = (bas_ - .5 - .35 * d_, None)
                            for q0 in tb:
                                if q0 != q and Y(q) - Y(q0) <= KOK_ARA:
                                    v_ = tb[q0][0] + Y(q) - Y(q0) - .5 - .35 * d_
                                    if v_ > tb[q][0]:
                                        tb[q] = (v_, q0)
                        q = max(tb, key=lambda q: tb[q][0] + min(KOK_UC, Y(len(yl) - 1) - Y(q)))
                        puan = tb[q][0] + min(KOK_UC, Y(len(yl) - 1) - Y(q))
                        ks = [q]
                        while tb[ks[0]][1] is not None:
                            ks.insert(0, tb[ks[0]][1])
                        a_ = next(q for q in range(len(yl)) if Y(ks[0]) - Y(q) <= KOK_UC + 1e-6)
                        b_ = max(q for q in range(len(yl)) if Y(q) - Y(ks[-1]) <= KOK_UC + 1e-6)
                        if Y(b_) - Y(a_) >= 1.2 and (en is None or puan > en[0]):
                            en = (puan, ad, yl[a_:b_ + 1], [q - a_ for q in ks])
            if en is None:
                break
            _p, ad, yl, ks = en
            a_ = [yn_(j, m) for j, m in yl]
            for _ in range(4):
                a_ = [(a_[max(i - 1, 0)] + a_[i] * 2 + a_[min(i + 1, len(a_) - 1)]).normalized() for i in range(len(a_))]
            a_ = [(v - yon[j] * v.dot(yon[j])).normalized() for v, (j, _m) in zip(a_, yl)]
            dip = []
            for v, (j, _m) in zip(a_, yl):                    # yuzey 6 mm'den yakinsa govde dolu iner; degilse taban
                s_ = yon[j].cross(v).normalized()
                hh = [eng.bvh.ray_cast(smp[j] + s_ * (sg * (r + .11)), v, r + .6) for sg in (-1, 0, 1)]
                dip.append(tuple(h_[3] + .03 if h_[0] is not None and eng.adlar[h_[2]] == ad and h_[3] > r + .09 else r + .12 for h_ in hh))
            kv = [(q, kok[yl[q][0]][1], kok[yl[q][0]][3]) for q in ks]
            nm = D[grup].oluk([smp[j] for j, _m in yl], a_, dip, r, kokler=kv)
            j0 = yl[ks[len(ks) // 2]][0]
            hit, v = kok[j0][4], kok[j0][1].normalized()
            h3 = hit                                          # arayuz: kokun yan yuzunun tasiyiciya girdigi nokta (kok 3 mm genis)
            for sg_ in (1, -1):
                hh_ = eng.bvh.ray_cast(smp[j0] + yon[j0].cross(v).normalized() * (.14 * sg_), v, kok[j0][0] + 1.0)
                if hh_[0] is not None and eng.adlar[hh_[2]] == ad and abs(hh_[3] - kok[j0][0]) < .3:
                    h3 = hh_[0]
                    break
            L_ = yol_[yl[-1][0]] - yol_[yl[0][0]]
            moduller.tutucu('k_' + nm, 'yapistirma', nm, ad, [round(c, 2) for c in (hit.x, o.s_of(hit), hit.z)], [round(c, 3) for c in v],
                            'tek baski: %s parcasinin kendi kablo olugu (%d mm, %d kok)' % (ad, round(L_ * 10), len(ks)), 'tezgah', butunlesik=True, arayuz=[round(h3.x, 3), round(o.s_of(h3), 3), round(h3.z, 3)])
            OLUK.append((nm, kod, L_, max(kok[yl[q][0]][0] for q in ks), ad, len(ks)))
            for i_, (j, _m) in enumerate(yl):
                EYER_P.append(smp[j].copy())
            for q in ks:
                DIREK_P.append((smp[yl[q][0]].copy(), smp[yl[q][0]] + kok[yl[q][0]][1], ad))
            i0, i1 = yl[0][0], yl[-1][0]
            dolu_ |= set(range(i0 - 3, i1 + 4))
            parca.append((i0, i1))
        print("  OLUK %-7s %4.1f / %4.1f cm, %d parca; girmeyen: %s" % (kod, sum(yol_[b] - yol_[a] for a, b in parca), yol_[-1], len(parca), ' '.join('%s %d' % q for q in sorted(ned.items(), key=lambda q: -q[1]))))
        return parca

    for grup, kod, sinif, kanalda, k, A, B, f in sorted(KAYIT, key=lambda q: (q[1] != 'J_STEER', q[1] not in ONDER, q[1] == 'F_P4')):      # direksiyon once: eyer yerini komsu kablo kapmasin
        if k['L'] < 6.0:
            continue
        # X3L'nin ve K_SOL'un eyeri cemberden sarkarsa cember borulara inerken boruya carpiyor (montaj_test): kat levhasina kurulur
        evler = ('body_hood',) if kod in ESNEK else (tuple(e_ for e_ in SAHA_EV if (e_ != 'carrier_fin' or kod.startswith('X4')) and (kod, e_) not in (('X3L', 'frame_hoops'), ('K_SOL', 'frame_hoops'))) + (('fan_govdesi', 'on_perde') if kod == 'X6' else ()) if sinif == 'saha' else EV.get(grup, ()))      # yuzgec takimi ayri takilir: yalniz kendi kablosunu tutar
        if kd.YENI and kod in ('X3R', 'K_SAG'):           # sagda pil cikis hacmi ile yan panel arasinda baska yuzey yok: karbon boruya yapisan ayri kelepce
            evler = evler + ('frame_tubes',)
        if kd.YENI and kod in ('J_BAL', 'J_NTC'):         # plaka fislerin hemen altinda, sabit: kisa ayri kelepce
            evler = evler + ('center_diff',)
        if kod == 'K_ETH':                                # Pi'nin ustunden asar: iskelet dugumu ve cemberi de tutar
            evler = ('deck_plate', 'frame_nodes', 'frame_hoops')
        smp = demet.ornekle(k['pts'], .25 if kod != 'J_HALL' else .05)
        n = len(smp)
        yol_ = [0.0]
        for q0, q1 in zip(smp, smp[1:]):
            yol_.append(yol_[-1] + (q1 - q0).length)
        ser = [kanal_ici(q) for q in smp] if kanalda or kod == 'K_KAM' else [plakada(q, k['r']) for q in smp] if kod == 'J_HALL' else [kd.kanalda_mi(kod, q) for q in smp]
        if kod == 'J_HALL' and any(ser):                  # plakaya yatan kisim boyunca yapisir: kayda plakaya en yakin nokta gecer
            js_ = [j for j in range(n) if ser[j]]
            q_ = min((smp[j] for j in js_), key=lambda q: eng.bvh.ray_cast(q, Vector((0, 0, -1)), 1.0)[3])
            moduller.tutucu('k_J_HALL_plaka', 'yapistirma', 'kb_sasi_J_HALL', 'center_diff', [round(q_.x, 3), round(o.s_of(q_), 3), round(q_.z - k['r'], 3)], [0, 0, -1],
                            'kablo diferansiyelin ust plakasina yatik yapistirilir (%d mm); plaka donen disliyi orter' % round((yol_[js_[-1]] - yol_[js_[0]]) * 10), 'tezgah')
            print("  PLAKA J_HALL %.1f cm yatik" % (yol_[js_[-1]] - yol_[js_[0]]))
        esn_ = min(range(n), key=lambda j: (smp[j] - Q(*ESNEK[kod])).length) if kod in ESNEK else None
        if esn_ is not None:
            ser = [j > esn_ + 5 for j in range(n)]
        olk_ = oluk_yerleri(grup, kod, k['r'], smp, yol_, ser, evler)
        for a_, b_ in olk_:
            for j in range(a_, b_ + 1):
                ser[j] = True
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
        KLIPS_KOD[0] = (kod,)
        dem_ = {j: v_ for j in range(n) for v_ in [demette(kod, smp[j])] if v_}
        ort_ = {min(range(n), key=lambda j: (smp[j] - p_).length) for p_ in DESTEK.get(kod, ())}      # demetin eyerleri bu kabloyu da tutar
        en_bos = max([yol_[q[1]] - yol_[q[0]] for q in parcalar] or [0])
        if en_bos < (5.05 if olk_ else 6.0) and (en_bos > 5.0 or os.environ.get('BAT_BOS')):
            print('  ARALIK %-7s en uzun desteksiz %.1f cm (oluklar arasi ya da oluksuz)' % (kod, en_bos))
        for i0_, i1_ in parcalar:
            Lp = yol_[i1_] - yol_[i0_]
            if Lp < (5.05 if olk_ else 6.0):                  # oluklarin arasinda kalan bosluk da 5 cm sinirina uyar
                continue
            yerler = [i0_, i1_] + [j for j in ort_ if i0_ < j < i1_]
            if kod == 'EK_J':                             # sonradan takilan modulun kablosu: kendi klipsleri, tasiyicinin eyeri yok
                hz_ = ek_klips.koy(coll, k, k['r'], smp, yol_)
                yerler += hz_
                konan += len(hz_)
                evler = ()
            gec = {}                                      # ornek no -> klips yeri (bir kez hesaplanir)

            def yer_(j, egik=False):
                if (j, egik) not in gec:
                    yon_ = (smp[j + 1] - smp[j - 1]).normalized()
                    KLIPS_KOD[0] = tuple(dem_[j][0]) if j in dem_ else (kod,)
                    gec[(j, egik)] = (yon_, klips_yeri(dem_[j][1], yon_, dem_[j][2], evler, egik) if j in dem_ else klips_yeri(smp[j], yon_, k['r'], evler, egik))
                return gec[(j, egik)]
            elle_ = None
            if kod in ELLE:
                hed_ = Q(*ELLE[kod][0])
                elle_ = min(range(i0_ + 1, i1_), key=lambda j: (smp[j] - hed_).length)
                yon_ = (smp[elle_ + 1] - smp[elle_ - 1]).normalized()
                for a_ in range(-30, 31, 3):              # asagi bakan dik yonlerden tasiyicinin duz ustune en ortadan inen
                    d0_ = ELLE[kod][2] if len(ELLE[kod]) > 2 else -Zv
                    d_ = (d0_ - yon_ * d0_.dot(yon_)).normalized()
                    d_ = (Matrix.Rotation(math.radians(a_), 3, yon_) @ d_)
                    h_ = eng.bvh.ray_cast(smp[elle_], d_, 1.2)
                    if h_[0] is not None and eng.adlar[h_[2]] == ELLE[kod][1] and h_[1].dot(-d0_) > .9 and ((elle_, True) not in gec or abs(a_) < gec[(elle_, True)][2]):
                        gec[(elle_, True)] = (yon_, (h_[3], d_ * h_[3], ELLE[kod][1], .12, h_[0].copy()), abs(a_))
                if (elle_, True) in gec:
                    gec[(elle_, True)] = gec[(elle_, True)][:2]
                else:
                    elle_ = None
                    print("  KLIPS UYARI: %s elle yeri tutmuyor" % kod)
            plan_ = None
            tercih_ = [min(range(i0_ + 1, i1_), key=lambda j: (smp[j] - Q(*p_)).length) for p_ in TERCIH.get(kod, ())]
            if kd.YENI and grup != 'pil' and kod not in ESNEK and kod not in ELLE and kod not in SERITLER and kod != 'EK_J':
                # en az tutucu: uygun yerler arasinda, iki tutus arasi KLIPS_ADIM'i asmayan en ucuz dizi (yeni direk 1, komsunun diregi 0,2; asan aralik cok pahali)
                eb_, ag_ = ETIKET_BOS.get(kod, (0, 0)), {}
                for j in range(max(i0_ + 1, 1), min(i1_, n - 1)):
                    if min(yol_[j] - yol_[i0_], yol_[i1_] - yol_[j]) < 1.2 or eb_[0] < yol_[j] < eb_[1] or j in ort_:
                        continue
                    if ikiz_yeri(smp[j], (smp[j + 1] - smp[j - 1]).normalized(), k['r'], evler, kod):
                        ag_[j] = .2
                        continue
                    for eg_ in (False, True):
                        yon_, y_ = yer_(j, eg_)
                        if y_ is None or any((smp[j] - q_).length < k['r'] + .5 for q_ in EYER_P) or any((smp[j] + y_[1] * (i_ / 8) - q0_.lerp(q1_, j_ / 8)).length < .4 for q0_, q1_, e0_ in DIREK_P if e0_ != y_[2] for i_ in range(9) for j_ in range(9)):
                            continue
                        ag_[j] = 1.0 + .02 * y_[0] + (.1 if eg_ else 0)
                        break
                for j in tercih_:                         # istenen yere en yakin uygun ornek (4 mm icinde) one gecer
                    for q_ in sorted((q_ for q_ in ag_ if (smp[q_] - smp[j]).length < .4), key=lambda q_: abs(q_ - j))[:1]:
                        ag_[q_] -= 30.0
                dug_ = sorted(set(ag_) | set(yerler))
                en_iyi = {dug_[0]: (0.0, None)}
                for b_ in dug_[1:]:
                    en_iyi[b_] = min((en_iyi[a_][0] + ag_.get(b_, 0.0) + max(0.0, yol_[b_] - yol_[a_] - KLIPS_ADIM) * 20 + .001 * (yol_[b_] - yol_[a_]) ** 2, a_) for a_ in dug_ if a_ < b_)
                plan_, b_ = set(), dug_[-1]
                while b_ is not None:
                    plan_.add(b_)
                    b_ = en_iyi[b_][1]
            while True:                                   # en uzun desteksiz araligi, ortasina en yakin uygun yere klips koyarak bol
                yerler.sort()
                ar = sorted(((yol_[b_] - yol_[a_], a_, b_) for a_, b_ in zip(yerler, yerler[1:])), reverse=True)
                kondu = False
                for boy, a_, b_ in ar:
                    if boy <= KLIPS_ADIM:
                        break
                    esit_ = math.ceil(boy / (KLIPS_ADIM * .96))      # demet uyesinde aralik esit bolunur: en az eyer
                    orta = (yol_[a_] + yol_[b_]) / 2 if kod not in SERITLER and grup != 'pil' and not kd.YENI else yol_[a_] + boy * (esit_ // 2) / esit_ if grup != 'pil' else yol_[b_] - 2.5      # pil teli: klips, bosta bekleyen fis ucuna yakin
                    if tercih_ and a_ < tercih_[0] < b_:
                        orta = yol_[tercih_.pop(0)]
                    eb_ = ETIKET_BOS.get(kod, (0, 0))
                    if esn_ is not None and konan == 0:       # ilk klips esneyen bolumun basinda
                        orta = yol_[esn_]
                    aday = [j for j in range(a_ + 1, b_) if 1 <= j < n - 1 and min(yol_[j] - yol_[a_], yol_[b_] - yol_[j]) >= 1.2 and not eb_[0] < yol_[j] < eb_[1] and (j not in dem_ or kod in ONDER)]      # demetin icinde tek kabloya eyer konmaz
                    if plan_ is not None:
                        aday = [j for j in aday if j in plan_]
                    sira_ = sorted(aday, key=lambda j: abs(yol_[j] - orta))
                    adim_ = [(j, False) for j in sira_] + [(j, True) for j in sira_]
                    if elle_ is not None and a_ < elle_ < b_:
                        adim_, elle_ = [(elle_, True)], None
                    if kd.YENI and grup != 'pil' and kod not in ESNEK:      # once ortak kelepce: komsu kablonun diregine ikinci yatak
                        for j in sira_:
                            if j in dem_:
                                continue
                            ik_ = ikiz_yeri(smp[j], (smp[j + 1] - smp[j - 1]).normalized(), k['r'], evler, kod)
                            if ik_ is None:
                                continue
                            nm_ = ik_[0][0]
                            gec_ = D[grup].klips(smp[j], smp[j + 1] - smp[j - 1], 2 * k['r'], 2 * k['r'], ik_[1], taban=(.2, .2))
                            D[grup].nk -= 1
                            a1_, a2_ = bpy.data.objects[nm_], bpy.data.objects[gec_]
                            if not BVHTree.FromPolygons([v_.co for v_ in a1_.data.vertices], [q_.vertices for q_ in a1_.data.polygons]).overlap(
                                    BVHTree.FromPolygons([v_.co for v_ in a2_.data.vertices], [q_.vertices for q_ in a2_.data.polygons])):
                                bpy.data.objects.remove(a2_)      # kol komsu yataga degmiyor: tek baski olmaz
                                continue
                            bk_ = bmesh.new()
                            bk_.from_mesh(a1_.data)
                            bk_.from_mesh(a2_.data)
                            bk_.to_mesh(a1_.data)
                            bk_.free()
                            bpy.data.objects.remove(a2_)
                            IKIZ.append((nm_, kod))
                            ORTAK_K.append((nm_, (ik_[0][5], kod)))
                            EYER_P.append(smp[j].copy())
                            yerler.append(j)
                            kondu = True
                            break
                        if kondu:
                            break
                    for j, eg_ in adim_:
                        po_, rz_ = dem_[j][1:3] if j in dem_ else (smp[j], k['r'])      # demette eyer demetin zarfina gore
                        if any((po_ - q_).length < rz_ + .5 for q_ in EYER_P):      # baska kablonun eyeri: iki yatak ic ice girmesin
                            continue
                        yon, yer = yer_(j, eg_)
                        if yer is None:
                            continue
                        dist, ay, ad_, fark, hit = yer
                        if any((po_ + ay * (i_ / 8) - q0_.lerp(q1_, j_ / 8)).length < .4 for q0_, q1_, e0_ in DIREK_P if e0_ != ad_ for i_ in range(9) for j_ in range(9)):      # ayri parcalarin eyer direkleri kesismesin (ayni parcadakiler tek baskidir)
                            continue
                        en_, yk_ = [2 * (max(abs(u_.dot(v_)) for u_ in dem_[j][3]) + k['r'] + dem_[j][4]) if j in dem_ else 2 * rz_ for v_ in (yon.cross(ay).normalized(), ay.normalized())]      # yatak demetin gercek kesitine gore
                        yolda = kd.YENI and ad_ == 'chassis_plate' and grup == 'sasi' and hit.x > 2.6 and 28.0 < o.s_of(hit) < 42.0      # motor - ESC arasi: ayri klips yerine tek parca kablo yolu
                        nm = D['iskelet' if ad_.startswith('frame_tubes') else grup].klips(po_, yon, en_, yk_, ay, taban=(.2, .2), gom=(fark + .03) if eg_ else .025, dudak=grup != 'pil',
                                            pul=(hit, eng.bvh.find_nearest(hit)[1]) if (ad_ in KIT_YUZEY or ad_.startswith('frame_tubes')) and not yolda else None, zmin=tt.KAT_Z - .28 if ad_ == 'deck_plate' and po_.z > tt.KAT_Z - .15 else None)      # direk tasiyiciyla tek baski: ucu yuzeye 0,25 mm gomulu (egri yuzeyde aralik kalmaz)
                        dn_ = ay.normalized()                 # kokun yan yuzunun yuzeye girdigi nokta: iki parcanin bulustugu cizgi
                        ys_ = po_ + yon.cross(dn_).normalized() * .1
                        h3 = eng.bvh.ray_cast(ys_, dn_, dist + 1.0)
                        h3 = h3[0] if h3[0] is not None else hit
                        ara_ = [round(h3.x, 3), round(o.s_of(h3), 3), round(h3.z, 3)]
                        # baskili eyer: tasiyicinin KENDI parcasi (ayri takilmaz; kablo acik agizdan bastirilir)
                        if yolda:
                            YOLDA.append((nm, hit.copy()))
                        elif ad_.startswith('frame_tubes'):
                            moduller.tutucu('k_' + nm, 'yapistirma', nm, ad_, [round(c, 3) for c in (hit.x, o.s_of(hit), hit.z)], [round(c, 3) for c in ay.normalized()],
                                            'ayri baski: tabani karbon boruya epoksiyle yapisir (direk %d mm)' % round(dist * 10), 'tezgah')
                        elif ad_ in KIT_YUZEY:            # hazir kitin aluminyum plakasi / yan korumasi: eyer ona BASILAMAZ, ayri basilir ve yapistirilir
                            moduller.tutucu('k_' + nm, 'yapistirma', nm, ad_, [round(c, 3) for c in (hit.x, o.s_of(hit), hit.z)], [0, 0, -1],
                                            'ayri baski: tabani %s yuzeyine epoksiyle yapisir (direk %d mm)' % ({'chassis_plate': 'plaka', 'center_diff': 'diferansiyelin sabit ust plakasi'}.get(ad_, 'yan koruma'), round(dist * 10)), 'tezgah')
                        else:
                            moduller.tutucu('k_' + nm, 'yapistirma', nm, ad_, [round(c, 2) for c in (hit.x, o.s_of(hit), hit.z)],
                                            [round(c, 3) for c in ay.normalized()], 'tek baski: %s parcasinin kendi kablo eyeri (direk %d mm%s)' % (ad_, round(dist * 10), ', egik kok' if eg_ else ''), 'tezgah',
                                            butunlesik=True, arayuz=ara_)
                        if eg_:
                            klips_egik.append(nm)
                        else:
                            klips_max = max(klips_max, fark)
                        konan += 1
                        if os.environ.get('BAT_KLIPS_DOK'):
                            print("    EYER %s %s (%.1f,%.1f,%.1f) %s %.1f cm" % (kod, nm, po_.x, o.s_of(po_), po_.z, ad_, dist))
                        if not yolda and grup != 'pil':
                            EYERLER.append((nm, po_.copy(), dn_.copy(), ad_, max(en_, yk_) / 2 + .06, kod))
                        EYER_P.append(po_.copy())
                        EYER_P.append(po_ + ay * .5)
                        DIREK_P.append((po_.copy(), po_ + ay, ad_))
                        for u_ in dem_[j][0] if j in dem_ else ():
                            if u_ != kod:
                                DESTEK.setdefault(u_, []).append(po_.copy())
                        if j in dem_:
                            ORTAK_K.append((nm, dem_[j][0]))
                        yerler.append(j)
                        kondu = True
                        break
                    if kondu:
                        break
                if not kondu:
                    break
            yerler.sort()
            if kod in os.environ.get('BAT_KLIPS_DOK', '').split(','):      # deneme: en uzun araligin her yerinde eyer neden konmadi
                _b, a_, b_ = max((yol_[b_] - yol_[a_], a_, b_) for a_, b_ in zip(yerler, yerler[1:]))
                for j in range(a_ + 1, b_, 2):
                    if 1 <= j < n - 1:
                        NEDEN.clear()
                        gec.clear()
                        y_ = yer_(j, True)[1]
                        print("    YOK %s (%.1f,%.1f,%.1f) %s %s" % (kod, smp[j].x, o.s_of(smp[j]), smp[j].z, y_ and y_[2], sorted(NEDEN.items(), key=lambda kv: -kv[1])[:7]))
            bos.append(max(yol_[b_] - yol_[a_] for a_, b_ in zip(yerler, yerler[1:])))
            if kod in SERITLER:
                print("  TUTMA %-7s %s" % (kod, ' '.join('%.1f%s(%.1f,%.1f,%.1f)' % (yol_[j], '*' if j in ort_ or j in dem_ else '', smp[j].x, o.s_of(smp[j]), smp[j].z) for j in yerler)))
        if bos:
            klips_rapor.append((kod, sinif, round(k['L'], 1), konan, round(max(bos), 1), sorted(NEDEN.items(), key=lambda kv: -kv[1])[:4]))
        NEDEN.clear()
    if YOLDA:                                             # sasi kablo yolu: plakaya yapisan tek taban + kablolarin yataklari (plakaya oluk acilmaz)
        bm_ = bmesh.new()
        for nm, _h in YOLDA:
            ob_ = bpy.data.objects[nm]
            bm_.from_mesh(ob_.data)
            bpy.data.objects.remove(ob_)
        ay_ = sorted((h_ for _n, h_ in YOLDA), key=lambda q: q.y)
        def kutu_(a_, b_, w_, z0_, z1_, uc=.3):
            y_ = (b_ - a_).normalized()
            n_ = Vector((y_.y, -y_.x, 0))
            v_ = [bm_.verts.new(Vector((c_.x, c_.y, 0)) + n_ * (sg_ * w_ / 2) + Zv * z_) for z_ in (z0_, z1_) for c_ in (a_ - y_ * uc, b_ + y_ * uc) for sg_ in (-1, 1)]
            for q_ in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
                bm_.faces.new([v_[i_] for i_ in q_])
        dz_ = ay_[0].z
        print('  YATAK', ' '.join('(%.2f,%.2f)' % (q.x, o.s_of(q)) for q in ay_))
        kisa_ = [ay_[0]] + [q for p, q in zip(ay_, ay_[1:]) if (q - p).length > .35]

        def dik_(a_, b_, w_):
            """Iki yatak arasinda dik koseli taban: 1 mm izgarada, donusu pahali en kisa yol; bulunamazsa None."""
            h_ = .1
            hc = lambda q: (round((q.x - a_.x) / h_), round((q.y - a_.y) / h_))
            nk = lambda c: Vector((a_.x + c[0] * h_, a_.y + c[1] * h_, dz_))
            bos = {}

            def acik(c):
                if c not in bos:
                    bos[c] = TABAN_T.find_nearest(nk(c) + Zv * .10, w_ * .7071 + (.06 if w_ > .3 else .003))[0] is None
                return bos[c]
            son_ = hc(b_)
            ac, gel = [(0.0, (0, 0), -1)], {((0, 0), -1): (0.0, None)}
            while ac:
                g, c, y = heapq.heappop(ac)
                if c == son_:
                    iz = [(c, y)]
                    while gel[iz[-1]][1] is not None:
                        iz.append(gel[iz[-1]][1])
                    iz = [q[0] for q in iz[::-1]]
                    ks = [iz[0]] + [q for p, q, r in zip(iz, iz[1:], iz[2:]) if (q[0] - p[0], q[1] - p[1]) != (r[0] - q[0], r[1] - q[1])] + [iz[-1]]
                    return [nk(q) for q in ks]
                if g > gel[(c, y)][0] + 1e-9:
                    continue
                for i_, (dx, dy) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
                    n_ = (c[0] + dx, c[1] + dy)
                    if not (min(0, son_[0]) - 30 <= n_[0] <= max(0, son_[0]) + 30 and min(0, son_[1]) - 10 <= n_[1] <= max(0, son_[1]) + 10) or not acik(n_) and n_ != son_:
                        continue
                    g2 = g + h_ + (.6 if y not in (-1, i_) else 0.0)
                    if g2 < gel.get((n_, i_), (1e9,))[0] - 1e-9:
                        gel[(n_, i_)] = (g2, (c, y))
                        heapq.heappush(ac, (g2, n_, i_))
            return None
        for a_, b_ in zip(kisa_, kisa_[1:]):               # cevreye degmeyen en genis taban
            w_, d_ = next(((w_, y_) for w_ in (.8, .6, .45, .3) for y_ in [dik_(a_, b_, w_)] if y_), (0, ()))
            if not d_:
                print("  SASI YOLU: s %.1f..%.1f arasinda tabana yer yok" % (o.s_of(a_), o.s_of(b_)))
            for p_, q_ in zip(d_, d_[1:]):
                print("  SASI YOLU (%.2f,%.1f) -> (%.2f,%.1f) en %.1f mm" % (p_.x, o.s_of(p_), q_.x, o.s_of(q_), w_ * 10))
                kutu_(p_, q_, w_, dz_, dz_ + .12, uc=w_ / 2)
        bmesh.ops.recalc_face_normals(bm_, faces=bm_.faces)
        me_ = bpy.data.meshes.new('sasi_kablo_yolu')
        bm_.to_mesh(me_)
        T_ = BVHTree.FromBMesh(bm_)
        bm_.faces.ensure_lookup_table()
        mr_ = [f_.calc_center_median() for f_ in bm_.faces]
        bm_.free()
        me_.materials.append(o.mat('plastic2'))
        coll.objects.link(bpy.data.objects.new('sasi_kablo_yolu', me_))
        moduller.tutucu('k_sasi_yolu', 'yapistirma', 'sasi_kablo_yolu', 'chassis_plate', [round(c, 3) for c in (kisa_[0].x, o.s_of(kisa_[0]), dz_)], [0, 0, -1], 'tek baski kablo yolu: tabani plakaya yapisir, plakaya oluk acilmaz', 'tezgah')
        dg_ = [(eng.adlar[j_], mr_[i_]) for i_, j_ in T_.overlap(eng.bvh)]
        print("SASI YOLU: %d yatak tek parcada; s %.1f..%.1f; degdigi: %s" % (len(YOLDA), o.s_of(kisa_[0]), o.s_of(kisa_[-1]), sorted({a_ for a_, _c in dg_})), *["%s (%.2f,%.2f,%.2f)" % (a_, c_.x, o.s_of(c_), c_.z) for a_, c_ in dg_ if a_ != 'chassis_plate'][:4])
    print("OLUK: %d parca, %.1f cm, %d kok; en uzun kok %.1f mm" % (len(OLUK), sum(q[2] for q in OLUK), sum(q[5] for q in OLUK), 10 * max([q[3] for q in OLUK] or [0])))
    print("IKIZ YATAK: %d kablo yeri komsu eyerin direginde: %s" % (len(IKIZ), " ".join("%s:%s" % q for q in IKIZ)))
    print("TUTUCU: ayri ya da tasiyiciyla tek baski %d + sasi yolundaki %d yatak (tek parca)" % (sum(r_[3] for r_ in klips_rapor) - len(YOLDA), len(YOLDA)))
    print("KLIPS: %d baskili eyer; duz oturanlarda taban kosesi-yuzey en buyuk aralik %.2f mm (sinir 0.30); egik koklu (yuzeye gomulu) %d: %s" % (sum(r_[3] for r_ in klips_rapor), klips_max * 10, len(klips_egik), " ".join(klips_egik)))
    for h_ in HATLAR:
        print("  DEMET %-4s %s  %.1f cm, %s; ortak eyer %s" % (h_['ad'], ' | '.join('+'.join(ic_) + ' %.1f cm O%.1f mm' % (demet.uzunluk(hat_), 20 * rz_) for ic_, hat_, rz_ in h_['parca']), h_['L'], 'kilifli' if h_['kilif'] else 'bagli',
                                                             ' '.join(nm for nm, ic_ in ORTAK_K if set(ic_) <= set(h_['kod'])) or 'yok'))
        if h_['kilif']:
            D[h_['grup']].kilif([(hat_, rz_) for ic_, hat_, rz_ in h_['parca']], h_['kod'][0])
    with open(YOL_J, 'w') as f_:                         # kablo basina bir satir: fark okunur kalsin
        gecerli = set(DONUK) | set(COZULEN)
        f_.write('{\n' + ',\n'.join('"%s": %s' % (k_, json.dumps(YOLLAR[k_], sort_keys=True)) for k_ in sorted(YOLLAR) if k_ in gecerli) + '\n}\n')
    if os.path.exists(ARA_J):
        os.remove(ARA_J)
    print("  YOL kayitli %d; yeniden cozulen %d: %s" % (len(DONUK), len(COZULEN), " ".join(COZULEN)))
    KILIFLI = {h_['kod'][0] for h_ in HATLAR if h_['kilif']}      # kilif, demetin bastan sona giden kablosuyla birlikte takilir
    for kod, sinif, L_, nk_, bos_, ned_ in klips_rapor:
        print("  KLIPS %-7s %-5s %5.1f cm  klips %d  en uzun desteksiz aralik %4.1f cm%s" % (
            kod, sinif, L_, nk_, bos_, ("  UZUN (oturacak yuzey yok: %s)" % ", ".join("%s %d" % kv for kv in ned_)) if bos_ > 6.0 else ""))
    # lehimli / serbest uclar: uc noktasi gercek bir parcanin yuzeyinde mi (ped)?
    uc_rapor = []
    for grup, kod, sinif, kanalda, k, A, B, f in KAYIT:
        for harf, uc in (('A', A), ('B', B)):
            if (kod, harf) == ('J_BAT', 'A') or any(kod in c_ for c_ in demet.CATAL) and harf == 'A' and not isinstance(uc[0], str):
                continue                                  # pil paketinin kendi cikis teli ve ortak demetten ayrilan kol: ped yok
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
        if harf == 'A' and kod in KOL:
            return (KOL[kod], (round(p.x, 2), round(o.s_of(p), 2), round(p.z, 2)), tuple(round(c, 3) for c in a)), None
        hh = (None, None, None, 9.0)
        for h_ in eng.bvh.find_nearest_range(p, 3.0):
            if h_[3] < hh[3] and not eng.adlar[h_[2]].startswith(('vida_', 'insert_', 'klips_')):
                hh = h_
        return (eng.adlar[hh[2]] if hh[0] is not None else '', (round(p.x, 2), round(o.s_of(p), 2), round(p.z, 2)), tuple(round(c, 3) for c in a)), None
    PARK_DOLU = list(EYER_P)
    KAT_YOLU = []                                         # kat iskelete alttan asilir: kat eyerlerinin gectigi dikey kuyuda park klipsi durmaz
    for o_ in bpy.data.objects:
        if o_.name.startswith('klips_kat_') and len(o_.data.vertices):
            v_ = [o_.matrix_world @ q_.co for q_ in o_.data.vertices]
            KAT_YOLU.append((min(q_.x for q_ in v_), max(q_.x for q_ in v_), min(q_.y for q_ in v_), max(q_.y for q_ in v_), max(q_.z for q_ in v_)))

    def park_klips(kod, harf, uc):
        """Saha kablosu ucunun bekleme yeri: fisin 12 mm onunde, en yakin iskelet borusuna gecen klips."""
        if not isinstance(uc[0], str):
            return None
        s_ = S[uc[0]]
        m = Vector(s_['p']) + Vector(s_['a']) * 1.2
        en = None
        yuz_ = sorted(eng.bvh.find_nearest_range(m, 12.0), key=lambda h_: h_[3])

        def adaylar():
            yield from yuz_
            ek_ = []                                          # yuzun en yakin noktasi doluysa ayni yuzun 6 mm arali oteki noktalari (oluklar gelince bos yer azaldi)
            for _l, n_, i_, _d in yuz_:
                if eng.adlar[i_].startswith(('frame_', 'kanal_govde')):
                    f_ = [eng._vs[q] for q in eng._fs[i_]]
                    for b_, c_ in zip(f_[1:], f_[2:]):
                        nu_ = min(24, max(2, math.ceil(max((b_ - f_[0]).length, (c_ - f_[0]).length) / .6)))
                        ek_ += [(q_, n_, i_, (q_ - m).length) for u_ in range(1, nu_) for w_ in range(1, nu_ - u_ + 1) for q_ in [f_[0] + (b_ - f_[0]) * ((u_ - .5) / nu_) + (c_ - f_[0]) * ((w_ - .5) / nu_)]]
            yield from sorted((q_ for q_ in ek_ if q_[3] < 12.0), key=lambda h_: h_[3])
        for loc, nor, idx, dist in adaylar():
            if not eng.adlar[idx].startswith(('frame_tubes', 'frame_nodes', 'frame_hoops', 'frame_sills', 'frame_nose', 'kanal_govde')) or eng.adlar[idx] == 'frame_tubes_sira':
                continue
            c_ = loc + nor * .22                           # klips govdesi 5 x 5 x 4,4 mm: cevresinde 1,5 mm bosluk (baska parca, eyer, oteki park klipsi, tornavida yolu yok)
            if any(eng.adlar[i_] != eng.adlar[idx] and not eng.adlar[i_].startswith(tuple(SANAL)) for _l, _n, i_, _d in eng.bvh.find_nearest_range(c_, .5)):
                continue
            gk_ = loc + nor * (.22 if abs(nor.z) > .7 else .25)
            if abs(gk_.x) < 7.9 and 20.5 < o.s_of(gk_) < 37.0 and gk_.z > 9.9 or pil_hacminde(gk_) or (nor.y < -.7 or abs(gk_.x) > 6.0) and 12.0 < o.s_of(gk_) < 16.2 and gk_.z > 9:      # pil egilerek cikarken ust kosesi buradan gecer (pil_yol_test: 2 mm); T1'in onune on perde, yanina davlumbaz sonradan oturur
                continue
            if any(a_ - .35 < gk_.x < b_ + .35 and e_ - .35 < gk_.y < f_ + .35 and gk_.z - .22 < h_ + .1 for a_, b_, e_, f_, h_ in KAT_YOLU):
                continue
            if (kod, harf) == ('X4L', 'A') and any(h_[0] is not None and eng.adlar[h_[2]] == eng.adlar[idx] and (q_ - h_[0]).dot(h_[1]) < -.01
                   for q_ in (gk_ + Vector((dx, dy, dz)) for dx in (-.25, .25) for dy in (-.25, .25) for dz in (-.22, .22)) for h_ in (eng.bvh.find_nearest(q_),)):
                continue                                   # R_L4 eyeri ~7 mm kayinca bu klips egik yuze kayiyor: eksenlere paralel govdenin kosesi tasiyiciya girmesin
            if any((c_ - q_).length < .9 for q_ in PARK_DOLU) or alet_yolunda(c_, .4) or takma_yolunda(c_, .35, eng.adlar[idx]):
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
    # iskelette hic beklemeyen uclar: kamera fisleri kart tarafinda kat levhasi yokken takilir (montaj m05), X6 ve X7 modulune bantli gelir
    PARKSIZ = {('X6', 'A'), ('X6', 'B'), ('X7', 'A'), ('X7', 'B')} | ({(k_, 'A') for k_ in ('K_ON', 'K_SOL', 'K_SAG', 'K_ARKA')} if kd.YENI and moduller.KAMERA else set())

    def uc_turu(kod, harf, uc):
        """fis: sokete takilir. lehim: tezgahta lehimlenir. kendi: parcanin kendi teli. kol: ana kablodan ayrilan kol, demette hazir gelir."""
        if harf == 'A' and kod in KOL:
            return 'kol'
        if not isinstance(uc[0], str):
            return 'kendi' if kod in ('J_BAT', 'J_BAL', 'J_NTC') else 'lehim'
        s_ = S[uc[0]]
        if s_['tip'] not in ('lehim', 'vida') or uc[0].startswith('motor_tab'):      # motor ucu: 4 mm mermi fis
            return 'fis'
        return 'kendi' if s_.get('host', '') in ('esc', 'esc_uclar', 'ntc_motor', 'ntc_esc', 'fan_govdesi', 'servo', 'steering') else 'lehim'
    sinif_cm, sinif_n = {}, {}
    for grup, kod, sinif, kanalda, k, A, B, f in KAYIT:
        (ua, fa), (ub, fb) = uc_kayit(A, grup, kod, 'A'), uc_kayit(B, grup, kod, 'B')
        pka, pkb = (None if (kod, h_) in PARKSIZ else park_klips(kod, h_, u_) for h_, u_ in (('A', A), ('B', B))) if sinif == 'saha' else (None, None)
        smp = k['pts']
        park = smp[max(0, len(smp) - 1 - int(3.0 / max(1e-3, k['L'] / max(1, len(smp)))))]
        fd = moduller.fis(kod, ua, ub, (f or {}).get('aile', 'lehim'), (f or {}).get('pim', 0), (f or {}).get('takma', 'tezgah'), sinif=sinif,
                          fis_a=fa, fis_b=fb)
        for h_, u_ in (('a', A), ('b', B)):
            t_ = uc_turu(kod, h_.upper(), u_)
            if t_ != 'fis':
                fd[h_]['tur'] = t_
                print("  UC %-7s %s %-6s %s" % (kod, h_, t_, S[u_[0]].get('host', '') if isinstance(u_[0], str) else '-'))
        if pka:
            fd['a']['park'] = pka
        if pkb:
            fd['b']['park'] = pkb
        if kod == 'J_BAL':                                # pil takilirken denge fisi KENDI eyerinin (klips_pil_1) yaninda bekler: soketin yaninda tutacak klips yok
            fd['b']['park'] = [-2.6, 34.6, 6.9]
        moduller.kablo(kod, sinif, kanalda, k['L'], **({'bolluk_cm': kd.BOLLUK[kod]} if kod in kd.BOLLUK else {}), dugum=["^kb_%s_%s(_\\d+)?(__\\w+)?$" % (grup, kod), "^fis_%s_%s_[AB](__\\w+)?$" % (grup, kod)] + (["^spiral_%s_%s$" % (grup, kod)] if kod in KILIFLI else []) + (["^(fis|spiral)_sasi_FAZ(_B)?$"] if kod == 'M_A' and kd.YENI else []), modul_grup=grup, a=ua[0], b=ub[0],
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
