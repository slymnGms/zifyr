#!/usr/bin/env python3
"""Gerçek KiCad kılıflarıyla yerleşim: kilif.json + guc_devre.py + yer.py → yerles.json.   python3 elektrik/kicad/yerlestir.py [tohum sayısı]

Kurallar: kılıf çevreleri (0,25 mm pay dahil) çakışmaz; kart kenarına 0,4 mm; üst ve alt yükseklik 3D modelden (yerlesim/bosluk.json, braket çerçevesi dahil);
delikli bacakların altı öbür yüzde de boş kalır. Koordinat KiCad: x sağa, y aşağı, mm; aracın önü altta."""
import json, math, os, random, sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import numpy as np
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [BU, os.path.join(BU, '..', 'yerlesim')]
import guc_devre as G
import yer
import yerlesim as Y
EN, BOY, H = 60.0, 99.0, .25
KL = json.load(open(os.path.join(BU, 'kilif.json')))
YUK = {'0603': .9, '0805': 1.3, '1210': 2.7, '2512': .8, '1812': 1.0, '2410': 2.7, '4026': 3.25, 'SMC': 2.6, 'SMB': 2.5, 'SMA': 2.4, 'SOD-323': 1.1, 'SOT-23': 1.15, 'SOT-23-5': 1.15, 'SOT-23-8': 1.1, 'TSOT-23-8': 1.1, 'SOT-363': 1.1, 'SC-70-5': 1.1,
       'VSSOP-8': 1.1, 'VSSOP-10': 1.1, 'TSSOP-16': 1.2, 'SOP-4': 2.3, 'WSON-12': .8, 'WSON-8': .8, 'SON5x6': 1.1, 'PowerDI5060-8': 1.1, 'XAL7070': 7.0, 'TestPad': .1, 'TelDelik': 6.0, 'VQFN-16': 1.0, 'D8x15-yatık': 8.2, 'D8x11.5-dik': 11.8, 'NetTie': .05, 'GH-2': 4.3, 'GH-8': 4.3, 'GH-3': 4.3}
VIDA = [(x - 17, 371 - s) for x, s in Y.VIDA]
#        ref: (x, y, açı) — bacak 1'in yeri; fiş ağızları: J_BAT/J_BAL/J_NTC sola, ötekiler aşağı (öne)
SABIT = {'X0': (32.75, 83.9, 90), 'F1': (16.25, 78.75, 0), 'W1': (48.6, 33.2, 0), 'W2': (16.7, 8.7, 0), 'F3': (44.3, 75.15, 0), 'F0': (39.2, 6.5, 0), 'J_BAT': (9.4, 11.9, 90), 'J_BAL': (9.6, 22.9, 270), 'J_NTC': (3.1, 37.15, 270),
         'J_STEER': (14.5, 94.9, 270), 'K_MOTOR': (26.5, 95.9, 0), 'J_ESC': (42.6, 89.6, 180),
         # güç katı elle: dört paralel MOSFET iki yüzde simetrik, kaynakları (ESC_P) ortada x ≈ 45'te buluşur; dağılırlarsa akım eşit bölünmez. Şönt F0'ın yanında.
         'Q2A': (41.4, 84.0, 0, 1), 'Q2B': (48.4, 84.0, 180, 1), 'Q2C': (48.4, 84.0, 0, 0), 'Q2D': (41.4, 84.0, 180, 0), 'RS1': (47.95, 17.75, 90, 1)}
# Direksiyon regülatörü elle (TI yerleşim örneği): U5 altta, SW ucu yukarı (−y) çıkar; 470 nF'lar 1/2 ve 14/15 bacaklarına bitişik, 10 µF'lar hemen dışında. L1 üstte, SW padi U5'in tam üstünde;
# çıkış kondansatörleri L1'in V6_S padinin önünde, iki yüzde.
UX, UY = 21.0, 25.6
SABIT.update({'U5': (UX, UY, 0, 1), 'L1': (UX - 2.41, UY + .05, 180, 0), 'C126': (UX + 3.1, UY - 1.15, 90, 1), 'C128': (UX - 3.1, UY - 1.15, 90, 1), 'C125': (UX + 5.6, UY - 1.6, 90, 1), 'C127': (UX - 5.6, UY - 1.6, 90, 1),
              'C133': (14.7, 32.6, 270, 0), 'C134': (18.2, 32.6, 270, 0), 'C135': (14.7, 33.6, 270, 1), 'C136': (18.2, 33.6, 270, 1),
              'C137': (10.0, 43.5, 270, 0), 'C123': (41.6, 19.4, 90, 0), 'C121': (53.3, 19.4, 90, 0), 'Q3A': (41.875, 43.625, 0, 0), 'Q3B': (38.625, 57.875, 90, 1), 'Q3C': (39.375, 65.125, 90, 1), 'J_ESC_SW': (41.85, 35.0, 0, 0),
              'NT1': (16.2, 18.7, 270, 0), 'F4': (22.9, 53.1, 270, 1), 'NT2': (13.55, 11.8, 0, 0), 'NT3': (9.55, 18.0, 0, 0), 'NT4': (6.25, 17.25, 180, 0), 'U1': (57.3, 16.8, 90, 1), 'U3': (16.5, 73.6, 180, 1),
              'Q1A': (17.05, 85.05, 270, 1), 'Q1B': (21.7, 78.75, 0, 1),
              # U5'in küçük parçaları: önyükleme (R134, C129) 3/4 bacağının, VCC kondansatörü 12'nin, RT ve geri besleme 7/9'un dibinde; anahtarlama ağları birkaç mm kalır
              'R134': (24.5, 27.95, 90, 1), 'C129': (26.1, 27.95, 270, 1), 'C131': (17.1, 27.3, 0, 1), 'R138': (20.9, 30.05, 90, 1), 'R136': (22.5, 30.05, 90, 1),
              'R135': (24.1, 31.6, 270, 1), 'R137': (21.7, 32.4, 180, 1), 'C132': (21.7, 34.05, 0, 1)})
# Direksiyon akımı: şönt servo fişinin dibinde, ölçer tam altında; elle konur
SABIT.update({'RS2': (10.4, 91.95, 0, 0), 'U11': (17.45, 90.3, 0, 1), 'C157': (13.51, 90.4, 270, 1)})
SABIT = {r: (*v, 0)[:4] for r, v in SABIT.items()}
# küçük parçanın sahibi: ortak ağlarındaki (GND dahil) bacakların dibine konur
SAHIP = {r: u for u, rs in {'RS1': 'C101 C102 C103 D1', 'U1': 'C104 R106 R107 C105', 'U2': 'C106 C107 C108 C109 C110 C111 R110 R111 R109', 'U3': 'R115 R116 R117 R118 C113 C114', 'Q1B': 'R119 C112', 'X0': 'C115 C116 D5',
         'U4': 'R125 R126 C117 C118 C119 R132 D3', 'Q5': 'R112 R113 R114', 'U5': 'R134 C129 C130 C131 R135 R136 C132 R137 R138', 'D6': 'C138', 'Q14': 'C140 R147 R148', 'U7': 'C142 C143 C144 C145 C146 R153 R154 R155 R156',
         'U6': 'C147 C148 R157 R158 R159 R160 Q16', 'U8': 'C149 C150 C151 C152 C153 R165 R168 R172', 'U9': 'C154', 'U10': 'C155 C156', 'J_STEER': 'R104 R105', 'K_MOTOR': 'R101 R102 R103', 'J_ESC': 'C122 C124', 'Q3A': 'R140', 'Q3C': 'R142', 'Q2A': 'R127', 'Q2B': 'R128', 'Q2C': 'R129', 'Q2D': 'R130'}.items() for r in rs.split()}
AGIR = {**{a: 3 for a in ('RS_P', 'RS_N', 'INA_P', 'INA_N', 'U5_FB', 'U5_FF', 'U5_RT', 'U5_CB', 'U5_RB', 'U5_VCC', 'Q2_G', 'U3_CAP', 'NTC_PIL', 'TH_C', 'TH_H')}}
# güç geçiş deliklerine ve kalın bakıra ayrılan yer (iki yüz): ESC_N → NT2, NT1'in GND yanı, şöntün P padi, U5'in SW çıkışı, 10 µF'ların V6S_IN ucu, V6_S dikişi, Q2 → J_ESC arası
YASAK = [(46.2, 30.8, 51, 35.6), (15.0, 6.5, 18.6, 13.2), (15.0, 13.0, 18.9, 16.9), (19.2, 18.3, 24.2, 20.3), (21, 47.2, 25, 49.4), (43.5, 9.4, 52.3, 25.6), (19.4, 20.6, 22.6, 22.9), (13.6, 20.2, 17.2, 21.7), (24.8, 20.2, 28.4, 21.7), (13.0, 28.6, 20.0, 30.4), (43.4, 86.6, 47.6, 91), (9, 88.3, 21, 89.8), (38.3, 12.9, 40.4, 18.4), (13, 35.8, 20, 37.2), (11.4, 16.9, 15.4, 19.8)]
PAY = .25                                                                   # küçük parçaların çevresine ek yol payı (her yana)
GUCLU = {'P', 'ESC_P', 'BAT_F', 'EV_F', 'Q1_D', 'VBAT', 'V6S_IN', 'V6_S', 'U5_SW', 'CHG_P', 'Q3_S', 'Q3_M', 'CHG_F'}
ZEMIN = {'GND'}                                                              # iç katman düzlemi: her yerden geçiş deliğiyle


def kilif(ref):
    q = G.P[ref]; k = q['kilif']
    if k == 'NetTie': k = ref
    if k == 'XT60PW': k += '-M' if ref == 'J_BAT' else '-F'
    if k in ('0603', '0805'): k = ('R' if ref[0] == 'R' else 'C') + k
    return KL[k]


def donus(x, y, a, alt):
    if alt: x = -x                                                           # KiCad: alt yüze çevirince ayna
    t = math.radians(a); c, s = round(math.cos(t), 6), round(math.sin(t), 6); return x * c + y * s, -x * s + y * c


def geo(ref, a, alt):
    k = kilif(ref); x0, y0, x1, y1 = k['kutu']; ks = [donus(x, y, a, alt) for x in (x0, x1) for y in (y0, y1)]
    kutu = (min(q[0] for q in ks), min(q[1] for q in ks), max(q[0] for q in ks), max(q[1] for q in ks)); ters = defaultdict(list)
    for no, ag in G.P[ref]['bacak'].items(): ters[k['es'].get(no, no)].append(ag)
    pad = []
    for no, x, y, w, h, d in k['pad']:
        px, py = donus(x, y, a, alt); 
        if a % 180: w, h = h, w
        ag = ters.get(no, [None])[0] if no else None; pad.append((ag, px, py, w, h, d))
    return kutu, pad


def yukseklik():
    """yerlesim.py'nin yükseklik haritası, KiCad ızgarasında: [y][x]. Sabit fişler çıkarılmış; onları gerçek kılıfla biz koyarız."""
    eski = dict(Y.SABIT); Y.SABIT.clear(); ust, alt, _, _ = Y.durum_kur(4, (0, 0), 'acik'); Y.SABIT.update(eski)
    ny, nx = int(BOY / H), int(EN / H); x = np.arange(nx); i = ((17 + H * (x + .5) - Y.X0) / Y.H).astype(int); s = 371 - H * (np.arange(ny) + .5); j = ((s - Y.S0) / Y.H).astype(int)
    U, A = ust[np.ix_(j, i)].copy(), alt[np.ix_(j, i)].copy(); yy, xx = np.mgrid[0:ny, 0:nx] * H + H / 2
    for vx, vy in VIDA:
        r = np.hypot(xx - vx, yy - vy) < 3.6; U[r] = A[r] = -1
    for x0, y0, x1, y1 in YASAK:
        r = (xx > x0) & (xx < x1) & (yy > y0) & (yy < y1); U[r] = A[r] = -1
    return U, A


def kapat(M, x0, y0, x1, y1):
    M[max(0, int(math.floor(y0 / H + 1e-6))):max(0, int(math.ceil(y1 / H - 1e-6))), max(0, int(math.floor(x0 / H + 1e-6))):max(0, int(math.ceil(x1 / H - 1e-6)))] = -1


def koy(ref, x, y, a, alt, M, yer_, agp):
    kutu, pad = geo(ref, a, alt); kapat(M[alt], kutu[0] + x, kutu[1] + y, kutu[2] + x, kutu[3] + y)
    for ag, px, py, w, h, d in pad:
        if d: kapat(M[1 - alt], px + x - w / 2 - .25, py + y - h / 2 - .25, px + x + w / 2 + .25, py + y + h / 2 + .25)
        if ag and ag != 'NC': agp[ag].append((px + x, py + y))
    yer_[ref] = (round(x, 3), round(y, 3), a, alt)


def dene(tohum):
    R = random.Random(tohum); M = list(yukseklik()); yer_, agp, kalan = {}, defaultdict(list), []; ny, nx = M[0].shape
    for r, (x, y, a, alt) in SABIT.items(): koy(r, x, y, a, alt, M, yer_, agp)
    bas = yer.yerler(); boy = 0.
    alan = lambda r: (lambda k: (k[2] - k[0]) * (k[3] - k[1]))(kilif(r)['kutu'])
    say = defaultdict(int)
    for q in G.P.values():
        for n in set(q['bacak'].values()): say[n] += 1
    BUYUK = [r for r in G.P if r not in SABIT and (alan(r) > 14 or r[:2] == 'NT')]; KUC = [r for r in G.P if r not in SABIT and r not in BUYUK]
    BUYUK.sort(key=lambda r: -(1e4 if r[:2] == 'NT' else 0) - (600 if G.P[r]['kilif'][:2] == 'D8' else 0) - (80 if G.P[r]['kilif'] in ('4026', 'SON5x6', 'VQFN-16') else 0) - alan(r) * R.uniform(.75, 1.3))
    gy, gx = np.mgrid[0:ny, 0:nx] * H
    while BUYUK or KUC:
        if BUYUK: ref = BUYUK.pop(0)
        else:                                                                # küçükler: en çok komşusu yerleşmiş, en az seçeneği olan ağdan
            ref = max(KUC, key=lambda r: sum(1 / say[n] for n in set(G.P[r]['bacak'].values()) if n in agp and n not in ZEMIN) + (.3 if r[0] == 'C' else 0) + R.uniform(0, .15)); KUC.remove(ref)
        q = G.P[ref]; h = YUK[q['kilif']]; en = None; tht = any(p[5] for p in kilif(ref)['pad']); b0 = bas.get(ref)
        for alt in ((0,) if tht or ref[:2] == 'NT' else (0, 1)):
            I = np.zeros((ny + 1, nx + 1), np.int32); I[1:, 1:] = np.cumsum(np.cumsum(M[alt] < h, 0), 1)
            if tht: J = np.zeros((ny + 1, nx + 1), np.int32); J[1:, 1:] = np.cumsum(np.cumsum(M[1 - alt] < 1.9, 0), 1)
            for a in (0, 90, 180, 270):
                kutu, pad = geo(ref, a, alt); w = max(1, math.ceil((kutu[2] - kutu[0]) / H - 1e-6)); l = max(1, math.ceil((kutu[3] - kutu[1]) / H - 1e-6))
                bos = (I[l:, w:] - I[:-l, w:] - I[l:, :-w] + I[:-l, :-w]) == 0; ox, oy = gx[:bos.shape[0], :bos.shape[1]] - kutu[0], gy[:bos.shape[0], :bos.shape[1]] - kutu[1]
                if tht:
                    for ag, px, py, pw, ph, d in pad:
                        i0 = int((px - kutu[0] - pw / 2) / H); j0 = int((py - kutu[1] - ph / 2) / H); u, v = math.ceil(pw / H), math.ceil(ph / H); jj, ii = np.nonzero(bos)
                        t = (J[jj + j0 + v, ii + i0 + u] - J[jj + j0, ii + i0 + u] - J[jj + j0 + v, ii + i0] + J[jj + j0, ii + i0]) > 0; bos[jj[t], ii[t]] = False
                if not bos.any(): continue
                jj, ii = np.nonzero(bos); X, YY = ox[jj, ii], oy[jj, ii]; c = np.zeros(len(X)); gor = set()
                for ag, px, py, *_ in pad:
                    if not ag or ag == 'NC' or ag in ZEMIN or ag not in agp or ag in gor: continue
                    gor.add(ag); hed = agp[ag]; hed = hed if len(hed) < 12 else R.sample(hed, 12); m = np.min([np.abs(X + px - hx) + np.abs(YY + py - hy) for hx, hy in hed], 0); c += m * (3 if ag in GUCLU else 1)
                if b0: c += .35 * (np.abs(X + (kutu[0] + kutu[2]) / 2 - b0[0]) + np.abs(YY + (kutu[1] + kutu[3]) / 2 - b0[1])) + (0 if bool(alt) == b0[4] else 2)
                if ref[:2] == 'NT': hx, hy = agp['BAT_N'][0]; c += 6 * (np.abs(X - hx) + np.abs(YY - hy))
                c += np.array([0.]) if not tohum else np.random.default_rng(tohum + len(yer_)).uniform(0, 1.2, len(c)); k = int(c.argmin())
                if en is None or c[k] < en[0]: en = (c[k], X[k], YY[k], a, alt)
        if en is None: kalan.append(ref); continue
        boy += en[0]; koy(ref, float(en[1]), float(en[2]), en[3], en[4], M, yer_, agp)
    bosluk = [int((m > .8).sum() * H * H) for m in M]
    return dict(tohum=tohum, kalan=kalan, yol=round(boy), bos=bosluk, yer=yer_)


def iyilestir(yer_, tohum, tur=5):
    """Her küçük parçayı kaldırıp, ötekiler yerindeyken en ucuz yere yeniden koyar. Maliyet: aynı ağın en yakın bacağına uzaklık + sahibin bacaklarına uzaklık."""
    R = random.Random(tohum); taban = list(yukseklik()); ny, nx = taban[0].shape; ort = [np.zeros((ny, nx), np.int16), np.zeros((ny, nx), np.int16)]; gy, gx = np.mgrid[0:ny, 0:nx] * H
    def yaz(ref, isaret):
        x, y, a, alt = yer_[ref]; kutu, pad = geo(ref, a, alt); e = PAY if ref not in SABIT else 0; ks = [(alt, x + kutu[0] - e, y + kutu[1] - e, x + kutu[2] + e, y + kutu[3] + e)]
        ks += [(1 - alt, px + x - w / 2 - .25, py + y - h / 2 - .25, px + x + w / 2 + .25, py + y + h / 2 + .25) for ag, px, py, w, h, dl in pad if dl]
        for t, x0, y0, x1, y1 in ks: ort[t][max(0, int(math.floor(y0 / H + 1e-6))):max(0, int(math.ceil(y1 / H - 1e-6))), max(0, int(math.floor(x0 / H + 1e-6))):max(0, int(math.ceil(x1 / H - 1e-6)))] += isaret
    def pads(ref):
        x, y, a, alt = yer_[ref]; return [(ag, px + x, py + y) for ag, px, py, *_ in geo(ref, a, alt)[1] if ag and ag != 'NC']
    PD = {r: pads(r) for r in yer_}; [yaz(r, 1) for r in yer_]; oyn = [r for r in yer_ if r not in SABIT and not any(p[5] for p in kilif(r)['pad']) and r[:2] != 'NT']; iz = []
    def maliyet(ref, kutu, pad, X, YY, alt):
        c = np.zeros(len(X)); gor = set(); sah = SAHIP.get(ref); sp = defaultdict(list)
        if sah: [sp[ag].append((x, y)) for ag, x, y in PD[sah]]
        for ag, px, py, *_ in pad:
            if not ag or ag == 'NC' or ag in gor: continue
            gor.add(ag)
            if ag in sp: c += 3 * np.min([np.hypot(X + px - hx, YY + py - hy) for hx, hy in sp[ag]], 0)
            if ag in ZEMIN: continue
            hed = [(x, y) for r2, L in PD.items() if r2 != ref for g, x, y in L if g == ag]
            if hed: c += np.min([np.abs(X + px - hx) + np.abs(YY + py - hy) for hx, hy in hed], 0) * AGIR.get(ag, 2 if ag in GUCLU else 1)
        if sah and alt != yer_[sah][3]: c += 2
        return c
    for t in range(tur):
        R.shuffle(oyn); oyn.sort(key=lambda r: r in SAHIP and t == 0); top = 0.
        for ref in oyn:
            yaz(ref, -1); h = YUK[G.P[ref]['kilif']]; en = None
            for alt in (0, 1):
                I = np.zeros((ny + 1, nx + 1), np.int32); I[1:, 1:] = np.cumsum(np.cumsum((taban[alt] < h) | (ort[alt] > 0), 0), 1)
                for a in (0, 90, 180, 270):
                    kutu, pad = geo(ref, a, alt); w = max(1, math.ceil((kutu[2] - kutu[0] + 2 * PAY) / H - 1e-6)); l = max(1, math.ceil((kutu[3] - kutu[1] + 2 * PAY) / H - 1e-6)); bos = (I[l:, w:] - I[:-l, w:] - I[l:, :-w] + I[:-l, :-w]) == 0
                    if not bos.any(): continue
                    jj, ii = np.nonzero(bos); X = gx[jj, ii] - kutu[0] + PAY; YY = gy[jj, ii] - kutu[1] + PAY; c = maliyet(ref, kutu, pad, X, YY, alt); k = int(c.argmin())
                    if en is None or c[k] < en[0] - 1e-6: en = (c[k], float(X[k]), float(YY[k]), a, alt)
            if en: yer_[ref] = (round(en[1], 3), round(en[2], 3), en[3], en[4]); PD[ref] = pads(ref); top += en[0]
            else: top += 50
            yaz(ref, 1)
        iz.append(round(top))
    return yer_, iz


def tek(tohum):
    b = dene(tohum)
    if not b['kalan']: b['yer'], b['iz'] = iyilestir(b['yer'], tohum); b['yol'] = b['iz'][-1]
    return b


def denetle(y):
    h = []; K = {r: (geo(r, a, alt), x, z, alt) for r, (x, z, a, alt) in y.items()}; L = list(K.items())
    for i, (r, ((k, p), x, z, alt)) in enumerate(L):
        A = (k[0] + x, k[1] + z, k[2] + x, k[3] + z)
        for r2, ((k2, p2), x2, z2, alt2) in L[i + 1:]:
            B = (k2[0] + x2, k2[1] + z2, k2[2] + x2, k2[3] + z2); g = min(A[2], B[2]) - max(A[0], B[0]); v = min(A[3], B[3]) - max(A[1], B[1])
            if alt == alt2 and g > .01 and v > .01: h.append('çakışma %s %s %.2f × %.2f' % (r, r2, g, v))
            if alt != alt2:                                                   # delikli bacak öbür yüzdeki gövdeye çarpar mı (kaide: fişlerin çevresi geniş çizildiğinden X0–F1 hesapta ayrı)
                for (rr, pp, xx, zz), q in (((r, p, x, z), B), ((r2, p2, x2, z2), A)):
                    if any(d and q[0] < px + xx < q[2] and q[1] < py + zz < q[3] for _, px, py, w, hh, d in pp): h.append('%s bacağı öbür yüzde %s altında' % (rr, r2 if rr == r else r))
    return h


if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    s0 = {}; M = list(yukseklik())
    for r, (x, y, a, alt) in SABIT.items(): koy(r, x, y, a, alt, M, s0, defaultdict(list))
    print('sabit fişler:', denetle(s0) or 'çakışma yok')
    for r in SABIT:
        k, _ = geo(r, SABIT[r][2], SABIT[r][3]); print('  %-8s x %5.1f…%5.1f  y %5.1f…%5.1f' % (r, k[0] + SABIT[r][0], k[2] + SABIT[r][0], k[1] + SABIT[r][1], k[3] + SABIT[r][1]))
    with ProcessPoolExecutor(min(n, 6)) as ex: S = list(ex.map(tek, range(n)))
    S.sort(key=lambda r: (len(r['kalan']), r['yol']))
    for r in S: print('tohum %d: sığmayan %d  yol %d mm  boş üst %d alt %d mm²  %s %s' % (r['tohum'], len(r['kalan']), r['yol'], *r['bos'], r['kalan'][:12], r.get('iz', '')))
    b = S[0]; print('denetim:', denetle(b['yer'])[:12] or 'TEMİZ'); json.dump(b, open(os.path.join(BU, 'yerles.json'), 'w'), ensure_ascii=False, indent=0)
