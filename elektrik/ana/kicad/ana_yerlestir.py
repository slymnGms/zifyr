#!/usr/bin/env python3
"""ANA KART yerleşimi, gerçek KiCad kılıflarıyla: kilif.json + ana_devre.py + ana_yer.py → yerles.json.   python3 ana_yerlestir.py [tohum sayısı]

KiCad ekseni: x = u, y = 120 − v (u, v: ana_yer.py; v = 0 kartın önü, çizimde ALTTA). Üstten bakış.
Fiş, vida, X0 ve ESP32 yerleri 3D modelden (MODEL: kart çizilmeden önceki yerler). Gerçek kılıfla sığmayan üç yer SAPMA'da; model artık bu karttan okur (blender/v3/src/ana_pcb.py).
Bütün SMD parçalar üst yüzde; altta yalnız X0. Yükseklik sınırları ana_yer.py'den (KOL, KABLO_ALTI) ve sağ kenardaki kablo kanalından."""
import json, math, os, random, sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import numpy as np
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [BU, os.path.join(BU, '..')]
import ana_devre as G
import ana_yer as Y
EN, BOY, H = 90.0, 120.0, .25
KL = json.load(open(os.path.join(BU, 'kilif.json')))
YUK = {**{k: v[2] for k, v in Y.K.items()}, 'NanoFit-RA-2': 6.2, 'NanoFit-RA-2x3': 8.6}

# Ağız ortası (u, v) ve baktığı yön, 3D modelin çizim öncesi hâli (24 Aralık 2026). ESP32: USB ucunun ortası. X0: gövde ortası.
MODEL = {'X1': (74.5, 0, 'on'), 'X3L': (60, 0, 'on'), 'X3R': (27, 0, 'on'), 'X6': (44, 17, 'on'), 'K_GPS': (5, 27.5, 'on'), 'X7': (79.5, 20, 'arka'), 'X5': (36, 112, 'arka'), 'X2': (80.5, 120, 'arka'), 'K_PI': (5.5, 120, 'arka'), 'U1': (61, 120, 'arka'), 'X0': (62, 88.2, 'alt')}
SAPMA = {   # ref: (du, dv, neden). Modeldeki gövde kutuları gerçek kılıftan kısaydı.
    'X7': (0, 4.8, 'X1 ve X7 uçları üst üste geliyor: 43045 ağızdan 12,7 mm, 105313 ise 11,5 mm derin; modelde 9,5 ve 9'),
    'K_PI': (6.2, 0, 'S2P-VH uçları kenardan 13,4 mm içeride: (4, 104) vidasının başına biniyor'),
    'U1': (0, -3.6, 'ESP32’nin sağ başlığı X2 gövdesine giriyor: 43045-0800 gerçekte 16,2 mm geniş, modelde 14')}
DERIN = {'MicroFit-RA-8': (4.5, 8.92), 'NanoFit-RA-2x4': (3.75, 12.88), 'NanoFit-RA-2x3': (2.5, 12.88), 'NanoFit-RA-7': (7.5, 10.38), 'NanoFit-RA-5': (5, 10.38), 'NanoFit-RA-8': (8.75, 10.38), 'NanoFit-RA-2': (1.25, 10.38), 'GH-4': (0, 3.0), 'VH-2': (1.98, 13.4)}   # 1. bacaktan: sıra ortası, ağız


def fis_yer(ref, u, v, yon):
    """Ağız ortasından 1. bacağın KiCad yeri ve açısı."""
    k = G.P[ref]['kilif']; o, d = DERIN[k]; y = BOY - v; nano = k.startswith('Nano')
    if yon == 'on': return (u + o, y - d, 270) if nano else (u + o, y - d, 180) if k[:2] == 'Mi' else (u - o, y - d, 0)
    return (u - o, y + d, 90) if nano else (u - o, y + d, 0) if k[:2] == 'Mi' else (u + o, y + d, 180)


SABIT = {}
for _r, (_u, _v, _y) in MODEL.items():
    _d = SAPMA.get(_r, (0, 0))
    if _r in ('X0', 'U1'): continue
    SABIT[_r] = tuple(round(q, 3) for q in fis_yer(_r, _u + _d[0], _v + _d[1], _y)) + (0,)
SABIT['X0'] = (64.75, 54.9, 270, 1)                                         # 1. bacak u 64,75, v 65,1: GÜÇ KARTI'nın X0-1'inin tam üstü
SABIT['U1'] = (61, round(BOY - (55.06), 3), 180, 0)                          # J1 sağda (u 72,43), J3 solda; 1. bacaklar anten ucunda; 22. bacak USB ucundan 8 mm (ölçü çizimi)
VIDA = [(u, BOY - v) for u, v in Y.VIDA]; DELIK_8 = (22, BOY - 88.2); DELIK_56 = [(44, BOY - 91.6), (76.6, BOY - 91.6)]
ANTEN = (51.5, 45.5, 70.5, 53.4)                                             # u0, v0, u1, v1: modülün anteni (son 6 mm) ve 2 mm önü; hiçbir katta bakır, üstte parça yok
AYAK = [(k[0], k[2], k[1], k[3]) for k in Y.KOL if k[4] == 0]                # söküm kolunun karta basan yerleri: parça ve yol yok
KANAL = (87, 90, 2.0)                                                        # sağ kenardaki kablo kanalının altı karttan 2,3 mm yukarıda (tutucu.KANAL z 9,00; kart üstü 8,77 cm)
# Büyük parçalar elle: (x, y, açı, alt)
f_ = lambda u, v, a: (u, BOY - v, a, 0)
SABIT.update({'U_5K': f_(30.85, 39.3, 0), 'U_5M': f_(21.75, 60.25, 0),
              'F7': f_(13.7, 23.4 + 3.35, 0), 'F5': f_(13.7, 16.05 + 3.35, 0), 'F8': f_(11.4, 95.5 + 3.35, 0), 'F10': f_(6.0, 85.0, 270), 'F6': f_(57.0, 43.4, 0),
              'U6': f_(57.5, 34.6, 270), 'C105': f_(27.9, 75.2, 0), 'C108': f_(19.0, 75.2, 0), 'X8L': (*fis_yer('X8L', 10.8, 0, 'on'), 0), 'X8R': (*fis_yer('X8R', 17.6, 0, 'on'), 0), 'K_BEYIN': (*fis_yer('K_BEYIN', 20.6, 120, 'arka'), 0),
              'U7': f_(52.0, 2.6, 0), 'U8': f_(72.7, 47.5, 90), 'RT1': f_(84.8, 45.4, 90),
              'F_X7': (74.25, 79.1, 90, 0), 'F_X3R': f_(28.86, 17.8, 270), 'F_X3L': f_(32.62, 17.8, 270), 'Q5': f_(31.0, 23.35, 0), 'D5': f_(30.75, 26.95, 0), 'C103': f_(36.2, 2.7, 0),
              'U4': (76.6, 17.3, 270, 0), 'D4': (76.6, 23.1, 270, 0), 'R104': (81.2, 23.9, 0, 0)})      # CAN: gövde yolun dibinde, koruma diyotu bacakların önünde (ana_bakir.ELLE)
SABIT['X10'] = (31.25, 30.0, 270, 0)                                         # acil durdurma fişi, dik (üstten takılır): Ø 8 kılavuz deliği ile söküm kolunun ayağı arasındaki boş yer
for _i in range(5): SABIT['LD%d' % (_i + 1)] = f_(86.3, 75.0 - 5.6 * _i, 0)     # tanı ışıkları sağ kenarda, 3D modeldeki yer
SABIT = {r: (round(v[0], 3), round(v[1], 3), v[2], v[3]) for r, v in SABIT.items()}
SAHIP = {r: u for u, rs in {'X0': 'C101 C102 R101 C115', 'F_PKM': 'C103', 'U_5K': 'C104 C106 D_5K', 'U_5M': 'C107 C109 D_5M', 'U1': 'C110 C111 C120 C121 C122 C123 R102', 'U4': 'C112 R103 D4 R104', 'U5': 'C113 C114 R108 R109', 'U2': 'C116 R118 R120 R122', 'U3': 'C117',
         'U6': 'C118', 'Q5': 'R129 R130', 'X6': 'C119 D5 D6 U12 D9 D10 R175 R176', 'Q1': 'Q2 R106', 'Q2': 'Q6 R174', 'LD1': 'R154', 'LD2': 'R155', 'LD3': 'R156', 'LD4': 'R157', 'LD5': 'R158', 'F5': 'LD6 R159', 'F6': 'LD7 R160', 'F7': 'LD8 R161', 'F8': 'LD9 R162', 'F10': 'LD10 R163', 'X10': 'R169 R170 R171 D7', 'U9': 'C125 R172 C124', 'U10': 'C126 Q6', 'U11': 'C127 C128', 'U12': 'C129 C130', 'X5': 'D8',
         'X3L': 'R133 R134 R135 R136', 'X3R': 'R137 R138 R139 R140', 'K_GPS': 'R143 R144 R145 U11', 'X8L': 'R148', 'X8R': 'R151', 'K_BEYIN': 'R164 R165 R166 R167'}.items() for r in rs.split()}
AGIR = {**{n: 3 for n in ('V3_GPS', 'V3_X6', 'SDA_X', 'SCL_X', 'ESTOP_OK', 'KILIT')}, 'WD_C': 4, 'WD_RC': 4, 'CANH': 3, 'CANL': 3, 'OE_N': 1.5}
# İçerideki yatık fişler: ağız kart kenarında değil, fiş kartın üstünde ilerler. Ölçüler 3D modelin fişleri (blender/v3/src/demet.py FIS, (T)); test ikisini karşılaştırır.
# kılıf: (fiş eni, fişin ağızdan taşan boyu, takma yolu, eksenin karttan yüksekliği, fişin altı, kablo demeti çapı)
FIS_OLCU = {'NanoFit-RA-7': (18.0, 5.5, 6.0, 3.1, .85, 3.1), 'NanoFit-RA-8': (20.5, 5.5, 6.0, 3.1, .85, 3.7), 'NanoFit-RA-5': (13.0, 5.5, 6.0, 3.1, .85, 4.4), 'GH-4': (7.8, 2.5, 3.0, 2.05, .45, 2.3), 'VH-2': (7.8, 5.0, 7.5, 4.25, .85, 2.4)}
FIS_PAY, KABLO_PAY, DUZ = .25, .2, 15.0                                      # yükseklik payı (gövde, kablo); fiş arkasındaki düz kablo (öne bakanlarda kart kenarına kadar)


def fis_alti():
    """[(fiş, ne, (u0, v0, u1, v1), izin verilen en çok yükseklik)]: fiş gövdesi (oturmuş ve takılırken geçtiği yol), lastik uç, düz kablo. Ağzı kart kenarında olan fiş karta binmez."""
    L = []
    for r, (u, v, yon) in MODEL.items():
        k = G.P[r]['kilif']; du, dv = SAPMA.get(r, (0, 0))[:2]; u, v = u + du, v + dv
        if k not in FIS_OLCU or not 0 < v < BOY: continue
        en, boy, yol, eks, alt, cap = FIS_OLCU[k]; s = -1 if yon == 'on' else 1; las = max(cap * .85, cap / 2 + .5)          # lastik ucun yarıçapı: demet.fis
        def ek(ne, w, a, b, h): p = sorted((v + s * a, v + s * b)); L.append((r, ne, (max(0, u - w), max(0, p[0]), min(EN, u + w), min(BOY, p[1])), round(h, 3)))
        ek('gövde', en / 2 + .5, 0, boy + .5, min(.5, alt - FIS_PAY)); ek('takma yolu', en / 2 + .5, 0, boy + yol + .5, alt - FIS_PAY); ek('lastik uç', las + .5, boy, boy + 3.5 + .5, eks - .8 * las - KABLO_PAY); ek('kablo', cap / 2 + 1, boy, v if yon == 'on' else boy + DUZ, eks - cap / 2 - KABLO_PAY)
    return [q for q in L if q[2][1] < q[2][3]]


def yuk(ref):
    """Karttan yükseklik (T). 0603 direnç kondansatörden ve ışıktan alçak; ışık Kingbright APTD1608, en çok 1,1 mm."""
    k = G.P[ref]['kilif']; return .55 if k == '0603' and ref[0] == 'R' else 1.1 if ref[:2] == 'LD' else YUK[k]


GUCLU = {'VBAT', 'VBAT_F', 'VBAT_R', 'M5K_IN', 'M5_IN', 'VBAT_PI', 'V5_K', 'V5_X7', 'V5_M', 'V5_X3L', 'V5_X3R', 'CHG_P', 'CHG_N'}
ZEMIN = {'GND', 'V3_ANA'}                                                    # iç katman düzlemi: delikle inilir
PAY = .25
# Yola ayrılan yer (üst): u0, v0, u1, v1
BOS = [(86.9, 77.8, 90, 101), (87.9, 26, 90, 78), (71.0, 25.8, 90, 27.7), (71.0, 12.5, 72.4, 27), (79.4, 94.5, 89.5, 107)]      # CAN çifti ve sağ dar geçit (izin hatları, VBAT_R)


def kilif(ref):
    k = G.P[ref]['kilif']
    if k in ('0603', '0805', '1206'): k = ('LED' if ref[:2] == 'LD' else 'C' if ref[0] == 'C' else 'R') + k
    return KL[k]


def donus(x, y, a, alt):
    if alt: x = -x
    t = math.radians(a); c, s = round(math.cos(t), 6), round(math.sin(t), 6); return x * c + y * s, -x * s + y * c


def _kutu(k, a, alt):
    x0, y0, x1, y1 = k; ks = [donus(x, y, a, alt) for x in (x0, x1) for y in (y0, y1)]; return min(q[0] for q in ks), min(q[1] for q in ks), max(q[0] for q in ks), max(q[1] for q in ks)


_on = {}


def geo(ref, a, alt=0):
    """(çevre kutusu, [(ağ, x, y, en, boy, delik, ped adı)], çevre parçaları)"""
    if (ref, a, alt) in _on: return _on[ref, a, alt]
    k = kilif(ref); ters = {k['es'].get(no, no): ag for no, ag in G.P[ref]['bacak'].items()}; pad = []
    for no, x, y, w, h, d in k['pad']:
        px, py = donus(x, y, a, alt)
        if a % 180: w, h = h, w
        pad.append((ters.get(no) if no else None, px, py, w, h, d, no))
    _on[ref, a, alt] = r = (_kutu(k['kutu'], a, alt), pad, [_kutu(q, a, alt) for q in k['parca']]); return r


def dilim(x0, y0, x1, y1): return slice(max(0, int(math.floor(y0 / H + 1e-6))), max(0, int(math.ceil(y1 / H - 1e-6)))), slice(max(0, int(math.floor(x0 / H + 1e-6))), max(0, int(math.ceil(x1 / H - 1e-6))))


def yukseklik(bos=True):
    """Üst yüzde serbest yükseklik, KiCad ızgarası [y][x]; -1: parça konmaz. bos: yola ayrılan yerler de kapalı mı."""
    ny, nx = int(BOY / H), int(EN / H); U = np.full((ny, nx), 18.); yy, xx = np.mgrid[0:ny, 0:nx] * H + H / 2
    al = lambda u0, v0, u1, v1: dilim(u0, BOY - v1, u1, BOY - v0)
    def en_cok(u0, v0, u1, v1, h): q = U[al(u0, v0, u1, v1)]; q[:] = np.minimum(q, h)
    for u0, u1, v0, v1, h in Y.KOL: en_cok(u0, v0, u1, v1, h if h else -1)
    dv = SAPMA['X7'][1]
    for u0, u1, v0, v1, h in Y.KABLO_ALTI: en_cok(u0, v0, u1, v1, h)
    k = Y.KABLO
    for u0, u1, v0, v1 in ((34.5, 53.5, 17 - k, 17), (72.5, 86.5, 20 + dv, 20 + dv + k), (0, 10, 27.5 - k, 27.5), (25.2, 46.8, 112, 120)): en_cok(u0, v0, u1, v1, 3)
    en_cok(KANAL[0], 6.5, KANAL[1], 100, KANAL[2]); en_cok(48.3, 53.7, 73.7, 116.4, 6)      # kanal; ESP32 modülünün altı
    for _, _, q, h in fis_alti(): en_cok(*q, h)
    for r in (ANTEN, *(BOS if bos else ())): U[al(*r)] = -1
    for vx, vy in VIDA: U[np.hypot(xx - vx, yy - vy) < 3.5] = -1
    for (x, y), r in [(DELIK_8, 4.6)] + [(p, 3.1) for p in DELIK_56]: U[np.hypot(xx - x, yy - y) < r] = -1
    U[:2] = U[-2:] = -1; U[:, :2] = U[:, -2:] = -1; return U                    # kenardan 0,5 mm


def pedler(yer_, ref): x, y, a, alt = yer_[ref]; return [(q[0], q[1] + x, q[2] + y) for q in geo(ref, a, alt)[1] if q[0] and q[0] != 'NC']


def yerles(tohum, tur=7, kilit=None):
    """kilit: yeri korunacak parçalar {ad: (x, y, açı, alt)}."""
    SABIT = {**(kilit or {}), **globals()['SABIT']}; R = random.Random(tohum); taban = yukseklik(); ny, nx = taban.shape; dolu = np.zeros((ny, nx), np.int16); gy, gx = np.mgrid[0:ny, 0:nx] * H; yer_ = {}
    def yaz(ref, isaret):
        x, y, a, alt = yer_[ref]; e = 0 if ref in SABIT else PAY; kutu, pad, par = geo(ref, a, alt)
        for q in ([] if alt else par): dolu[dilim(x + q[0] - e, y + q[1] - e, x + q[2] + e, y + q[3] + e)] += isaret
        if alt: [dolu.__setitem__(dilim(x + p[1] - p[3] / 2 - .25, y + p[2] - p[4] / 2 - .25, x + p[1] + p[3] / 2 + .25, y + p[2] + p[4] / 2 + .25), dolu[dilim(x + p[1] - p[3] / 2 - .25, y + p[2] - p[4] / 2 - .25, x + p[1] + p[3] / 2 + .25, y + p[2] + p[4] / 2 + .25)] + isaret) for p in pad]
    PD = {}; agp = defaultdict(dict)
    def koy(ref, v):
        yer_[ref] = v; yaz(ref, 1); PD[ref] = pedler(yer_, ref)
        for n, x, y in PD[ref]: agp[n].setdefault(ref, []).append((x, y))
    def kaldir(ref):
        yaz(ref, -1)
        for n in {q[0] for q in PD[ref]}: agp[n].pop(ref, None)
    for r, v in SABIT.items(): koy(r, v)
    oyn = [r for r in G.P if r not in SABIT and G.P[r]['kilif'] != 'MODULDE']; alan = lambda r: (lambda k: (k[2] - k[0]) * (k[3] - k[1]))(kilif(r)['kutu']); kalan = []
    def eniyi(ref):
        h = yuk(ref); I = np.zeros((ny + 1, nx + 1), np.int32); I[1:, 1:] = np.cumsum(np.cumsum((taban < h) | (dolu > 0), 0), 1); en = None; sah = SAHIP.get(ref); sp = defaultdict(list)
        if sah in PD: [sp[n].append((x, y)) for n, x, y in PD[sah]]
        for a in (0, 90, 180, 270):
            kutu, pad, _ = geo(ref, a); w = math.ceil((kutu[2] - kutu[0] + 2 * PAY) / H - 1e-6); l = math.ceil((kutu[3] - kutu[1] + 2 * PAY) / H - 1e-6); bos = (I[l:, w:] - I[:-l, w:] - I[l:, :-w] + I[:-l, :-w]) == 0
            if not bos.any(): continue
            jj, ii = np.nonzero(bos); X = gx[jj, ii] - kutu[0] + PAY; Z = gy[jj, ii] - kutu[1] + PAY; c = np.zeros(len(X)); gor = set()
            for ag, px, py, *_ in pad:
                if not ag or ag == 'NC' or ag in gor: continue
                gor.add(ag)
                if ag in sp: c += 2.5 * np.min([np.hypot(X + px - hx, Z + py - hy) for hx, hy in sp[ag]], 0)
                if ag in ZEMIN: continue
                hed = [q for r2, L in agp[ag].items() if r2 != ref for q in L]
                if hed: c += np.min([np.abs(X + px - hx) + np.abs(Z + py - hy) for hx, hy in hed], 0) * AGIR.get(ag, 2 if ag in GUCLU else 1)
                if len(agp[ag]) == 2 and ref not in agp[ag] or len(agp[ag]) > 2: c += .15 * np.mean([np.abs(X + px - hx) + np.abs(Z + py - hy) for hx, hy in hed], 0) if hed else 0
            c += np.random.default_rng(tohum * 977 + len(yer_)).uniform(0, .8, len(c)); k = int(c.argmin())
            if en is None or c[k] < en[0]: en = (float(c[k]), round(float(X[k]), 3), round(float(Z[k]), 3), a, 0)
        return en
    sira = sorted(oyn, key=lambda r: -alan(r) * R.uniform(.8, 1.25) if alan(r) > 9 else 0)
    buyuk = [r for r in sira if alan(r) > 9]; kucuk = [r for r in sira if alan(r) <= 9]
    while buyuk or kucuk:
        if buyuk: ref = buyuk.pop(0)
        else: ref = max(kucuk, key=lambda r: sum(1 / (1 + len(agp[n])) for n in set(G.P[r]['bacak'].values()) if agp.get(n) and n not in ZEMIN) + (.5 if r in SAHIP else 0) + R.uniform(0, .1)); kucuk.remove(ref)
        e = eniyi(ref)
        if e: koy(ref, e[1:])
        else: kalan.append(ref)
    iz = []
    for t in range(tur):
        oyn2 = [r for r in oyn if r in yer_] + kalan; kalan = []; R.shuffle(oyn2); top = 0.
        for ref in oyn2:
            if ref in yer_: kaldir(ref); eski = yer_.pop(ref)
            e = eniyi(ref)
            if e: koy(ref, e[1:]); top += e[0]
            else: kalan.append(ref); top += 100
        iz.append(round(top))
    return dict(tohum=tohum, kalan=kalan, iz=iz, puan=iz[-1] + 1000 * len(kalan), yer=yer_)


def denetle(y):
    """Çevre çakışması, yükseklik, yasak yer. Boş liste = temiz."""
    h = []; U = yukseklik(False); L = []
    for r, (x, z, a, alt) in y.items():
        kutu, pad, par = geo(r, a, alt); L.append((r, alt, [(q[0] + x, q[1] + z, q[2] + x, q[3] + z) for q in par], [(x + p[1], z + p[2], p[3], p[4]) for p in pad if p[5]]))
        if r not in MODEL and r[:2] != 'X8' and r != 'K_BEYIN' and not alt:
            for q in L[-1][2]:
                m = U[dilim(q[0] + .05, q[1] + .05, q[2] - .05, q[3] - .05)]
                if m.size and m.min() < yuk(r): h.append('yer ya da yükseklik: %s (%.2f mm, serbest %.2f)' % (r, yuk(r), m.min()))
    for i, (r, alt, K, D) in enumerate(L):
        for r2, alt2, K2, D2 in L[i + 1:]:
            if alt == alt2:
                for A in K:
                    for B in K2:
                        g, v = min(A[2], B[2]) - max(A[0], B[0]), min(A[3], B[3]) - max(A[1], B[1])
                        if g > .01 and v > .01: h.append('çakışma %s %s %.2f × %.2f' % (r, r2, g, v))
            else:
                for rr, DD, KK, oo in ((r, D, K2, r2), (r2, D2, K, r)):
                    if any(k[0] < x + w / 2 and x - w / 2 < k[2] and k[1] < z + q / 2 and z - q / 2 < k[3] for x, z, w, q in DD for k in KK): h.append('%s bacağı öbür yüzde %s altında' % (rr, oo))
    return h


def korunan(eski):
    """Kurala uyan ve yeni sabitlere binmeyen eski yerler; kalanı yeniden aranır."""
    y = {r: tuple(v) for r, v in eski.items() if r not in SABIT}; at = set()
    for h in denetle({**y, **SABIT}): at |= {r for r in y if r in h.replace('(', ' ').split()}
    return {r: v for r, v in y.items() if r not in at}


if __name__ == '__main__':                                                    # python3 ana_yerlestir.py [tohum] [bastan]: varsayılan, yerles.json'daki uygun yerleri korur
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5; print('sabitler:', '\n  '.join(denetle(SABIT)) or 'temiz')
    if n:
        kilit = {} if 'bastan' in sys.argv else korunan(json.load(open(os.path.join(BU, 'yerles.json')))['yer']); print('yeniden aranan:', ' '.join(sorted(set(G.P) - set(kilit) - set(SABIT) - {'K_USB'})))
        with ProcessPoolExecutor(5) as ex: S = sorted(ex.map(yerles, range(n), [7] * n, [kilit] * n), key=lambda s: s['puan'])
        for s in S: print('tohum %d: puan %d sığmayan %s %s' % (s['tohum'], s['puan'], s['kalan'], s['iz']))
        b = S[0]; print('denetim:', denetle(b['yer']) or 'TEMİZ')
        with open(os.path.join(BU, 'yerles.json'), 'w') as f: json.dump(b, f, ensure_ascii=False, indent=0)
