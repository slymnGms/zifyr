#!/usr/bin/env python3
"""GÜÇ KARTI yerleşim denemesi: guc-karti-sema.md'deki bütün parçalar karta sığıyor mu?

    python3 elektrik/yerlesim/yerlesim.py            bütün durumlar (≈ 1 dk), sonuc.json yazar
    python3 elektrik/yerlesim/ciz.py 4 acik 0.8 x.png  bir yerleşimi çizer

Yöntem: parçalar büyükten küçüğe, bağlı olduğu parçalara en yakın boş yere konur; sıra ve konum rastgele değiştirilip tekrarlanır.
Sınar: çakışma, kart kenarı, üst ve alt yükseklik (bosluk.json: 3D modelden, 1 mm aralıkla), vida ve delikli parça bacakları.
SINAMAZ: bakır yolların çizilebilirliği, ısı, girişim. Aralık büyüdükçe yol için kalan yer artar; ölçüt odur.
Koordinat: mm, X = araç x × 10, S = araç s × 10 (3D modelle aynı).
"""
import json, os, random, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
BU = os.path.dirname(os.path.abspath(__file__))
H = .25                                                     # ızgara
X0, S0, NX, NS = 7.0, 262.0, int(85 / H), int(130 / H)

# ad: (en X, boy S, yükseklik) : lehim yüzeyi dahil dış ölçü; THT parçalar yalnız üstte
K = {'5x6': (6.2, 5.4, 1.1), '4026': (10.2, 6.8, 1.0), 'XAL': (7.5, 7.7, 7.0), 'SMC': (8.1, 6.2, 2.6), 'SMB': (5.6, 3.9, 2.5), 'SMA': (5.3, 2.9, 2.4),
     '1812': (5.0, 3.5, 1.0), '1210': (3.8, 2.8, 2.7), '2512': (7.0, 3.4, .8), '2410': (7.0, 3.2, 2.7), 'SOT23': (3.0, 2.6, 1.15), 'SOT363': (2.2, 2.3, 1.1),
     'SOD323': (2.8, 1.4, 1.1), '0805': (2.6, 1.4, 1.3), '0603': (2.2, 1.0, .9), 'WSON12': (3.3, 3.3, .8), 'SOT8': (3.0, 3.0, 1.1), 'VQFN16': (3.9, 2.9, 1.0),
     'WSON8': (2.4, 2.4, .8), 'VSSOP8': (5.1, 3.1, 1.1), 'VSSOP10': (5.1, 3.1, 1.1), 'TSSOP16': (6.6, 5.1, 1.2), 'SOP4': (7.0, 4.4, 2.3), 'TP': (1.2, 1.2, .1)}
SABIT = {  # ad: (X0, X1, S0, S1, yükseklik, alttaki bacak alanı)
    'X0': (39.5, 54.5, 280.5, 339.9, 11.4, (42.0, 52.0, 281.5, 338.9)),
    'F0': (35.7, 76.7, 354.5, 366.5, 10, [(35.7, 46.7, 354.5, 366.5), (65.7, 76.7, 354.5, 366.5)]),
    'J_BAT': (17, 29, 351.5, 367.5, 8.4, (17, 29, 351.5, 367.5)), 'J_BAL': (17, 25, 337.8, 351.2, 6, (17, 25, 337.8, 351.2)), 'J_NTC': (17, 21.5, 332, 337.9, 5, (17, 21.5, 332, 337.9)),
    'J_ESC': (55, 71, 272, 284, 8.4, (55, 71, 272, 284)), 'J_ESCS': (43.6, 51.4, 272, 276.5, 5, (43.6, 51.4, 272, 276.5)), 'J_HALL': (33, 43.9, 272, 280, 6, (33, 43.9, 272, 280)),
    'J_STEER': (25.4, 33, 272, 281, 5, (25.4, 33, 272, 281)),
    'F1': (17.2, 39, 281.8, 302.5, 7, (28.5, 39, 284, 300.5)), 'F3': (55.2, 75, 290, 302.7, 7, (55.2, 65.2, 291, 301.7))}
# braket tablasındaki açıklıklar (X0, X1, S0, S1); blender/v3/src/sasi.py 'guc_braket' ile aynı
PENCERE = [(29.5, 59.5, 272.5, 322), (41, 53.5, 322, 332), (24.5, 29.5, 272.5, 282), (18.5, 25.5, 283.5, 303), (18.5, 25.5, 318, 322), (59.5, 70.5, 273.5, 284.5), (59.5, 75, 292, 303), (63.5, 75, 318, 323.5)]
VIDA = [(21, 276), (74.1, 286.3), (57.5, 345), (72, 345), (36, 326), (61, 321)]


def parcalar():
    P = []

    def e(ad, kilif, bag, adet=1, guc=0, ust=False, sirk=0):
        for i in range(adet):
            P.append(dict(ad=ad + (str(i + 1) if adet > 1 else ''), k=kilif, bag=bag, guc=guc, ust=ust))
    # güç yolu
    e('RS1', '4026', [('F0', 3), ('J_BAT', 1)], guc=1); e('D1', 'SMC', [('RS1', 2)], guc=1); e('CP', '1210', [('RS1', 2)], 2); e('CPs', '0603', [('RS1', 1)])
    e('Q2', '5x6', [('J_ESC', 3), ('RS1', 2)], 4, guc=1); e('CE', '1210', [('J_ESC', 2)], 2)
    P.append(dict(ad='CB1', wh=(8.4, 18, 8.2), bag=[('J_ESC', 1), ('Q21', 1)], guc=0, ust=True, bacak=1)); P.append(dict(ad='CB2', wh=(8.4, 18, 8.2), bag=[('J_ESC', 1), ('Q21', 1)], guc=0, ust=True, bacak=1))
    e('Q1', '5x6', [('F1', 2), ('X0', 2)], 2, guc=1); e('DV', 'SMB', [('X0', 1), ('Q11', 1)]); e('CV', '1210', [('X0', 1), ('Q11', 1)])
    e('Q3', '5x6', [('F3', 2), ('X0', 1)], 3); e('DC', 'SMB', [('X0', 2)]); e('CDC', '0603', [('DC', 2)])
    e('L1', 'XAL', [('F1', 1), ('J_STEER', 2)]); e('F4', '2410', [('L1', 1), ('X0', 1)]); e('U5', 'VQFN16', [('L1', 4)]); e('CI', '1210', [('U5', 4)], 2); e('CIs', '0603', [('U5', 4)], 2)
    e('CO', '1210', [('L1', 3), ('J_STEER', 1)], 4); P.append(dict(ad='CB3', wh=(8.4, 18, 8.2), bag=[('J_STEER', 1), ('L1', 1)], guc=0, ust=True, bacak=1)); e('R5', '0603', [('U5', 3)], 10); e('RST', '0603', [('J_STEER', 2)], 2)
    # denetleyiciler
    e('U1', 'VSSOP10', [('RS1', 3)]); e('R1', '0603', [('U1', 3)], 4)
    e('U3', 'WSON12', [('Q11', 2), ('Q12', 2)]); e('RU3', '0603', [('U3', 3)], 9)
    e('U4', 'SOT8', [('Q22', 3)]); e('RU4', '0603', [('U4', 3)], 12); e('RG', '0603', [('Q21', 1), ('Q22', 1), ('Q23', 1), ('Q24', 1)], 4); e('D3', 'SOT23', [('U4', 2)])
    e('Q6', 'SOT23', [('U4', 1), ('Q5', 1)]); e('Q8', 'SOT23', [('Q6', 2)]); e('RQ6', '0603', [('Q6', 2)], 3); e('D2', 'SMA', [('Q6', 1)]); e('RPD', '2512', [('D2', 1), ('J_ESC', 1)], 2); e('PTC1', '1812', [('RPD1', 2)])
    e('U2', 'SOT8', [('X0', 1), ('Q5', 1)]); e('RU2', '0603', [('U2', 3)], 10); e('C820', '0805', [('U2', 3)]); e('ES1', 'SOD323', [('X0', 2)]); e('Q5', 'SOT23', [('RS1', 1), ('X0', 1)]); e('RQ5', '0603', [('Q5', 3)], 3)
    e('U10', 'SOT23', [('U2', 2)]); e('CU10', '0805', [('U10', 3)], 2); e('RC1', '0805', [('U10', 2)], 2)
    # şarj mantığı
    e('U7', 'WSON8', [('J_BAL', 3)]); e('RU7', '0603', [('U7', 3)], 9); e('FB', '2410', [('J_BAL', 2), ('X0', 1)], 4)
    e('QB', 'SOT23', [('Q32', 2), ('U6', 1)], 6); e('RQB', '0603', [('QB1', 1), ('Q32', 1)], 12); e('QV', 'SOT23', [('U10', 1), ('X0', 1)], 3); e('RQV', '0603', [('QV1', 2)], 5); e('ES2', 'SOD323', [('X0', 2)])
    e('U6', 'VSSOP8', [('J_NTC', 1), ('QB1', 1)]); e('RU6', '0603', [('U6', 3)], 8); e('Q16', 'SOT23', [('U6', 1), ('U8', 1)])
    e('U8', 'VSSOP10', [('J_BAL', 1), ('X0', 1)]); e('QD', 'SOT363', [('U8', 1), ('J_BAL', 1)], 3); e('RU8', '0603', [('U8', 2)], 15)
    e('U9', 'TSSOP16', [('X0', 1), ('U8', 1)]); e('RU9', '0603', [('U9', 2)], 11); e('K1', 'SOP4', [('U9', 1)]); e('RK', '0603', [('K1', 2)]); P.append(dict(ad='J_ESCSW', wh=(5.9, 4.5, 5), bag=[('J_ESCS', 2)], guc=0, ust=True, bacak=2))
    e('RSG', '0603', [('J_ESCS', 2)], 3); e('TP', 'TP', [('U9', 1)], 12)
    for p in P:
        if 'wh' not in p:
            p['wh'] = K[p['k']]
    return P


def durum_kur(boy_ek=0, en_ek=(0, 0), tabla='acik'):
    d = json.load(open(os.path.join(BU, 'bosluk.json')))
    x = X0 + H * (np.arange(NX) + .5); s = S0 + H * (np.arange(NS) + .5)
    ix = np.clip(np.round(x - d['x0'] * 10).astype(int), 0, 84); js = np.clip(np.round(s - d['s0'] * 10).astype(int), 0, 129)
    ust = np.minimum(np.array(d['ust'])[js][:, ix] - .5, 12.0); alt = np.minimum(np.array(d['alt'])[js][:, ix] - .8, 4.0)
    lev = ust < .9; n1 = int(1.0 / H); g_ = lev.copy()        # kat levhası gövdeyle yukarıdan iner: üst parçalar ondan yana 1 mm uzak
    for i in range(-n1, n1 + 1):
        for j in range(-n1, n1 + 1):
            g_ |= np.roll(np.roll(lev, i, 0), j, 1)
    ust = np.where(g_, np.minimum(ust, 0), ust)
    XX, SS = np.meshgrid(x, s)
    kart = (XX > 17 - en_ek[0]) & (XX < 77 + en_ek[1]) & (SS > 272) & (SS < 367 + boy_ek)
    kenar = (XX > 17.4 - en_ek[0]) & (XX < 76.6 + en_ek[1]) & (SS > 272.4) & (SS < 366.6 + boy_ek)
    tab = (SS < 332.3)                                       # braket tablası karttan 1,4 mm aşağıda: yalnız 0603
    if tabla == 'acik':
        for a, b, c, e_ in PENCERE:
            tab &= ~((XX > a + .3) & (XX < b - .3) & (SS > c + .3) & (SS < e_ - (.3 if e_ < 332 else -1)))
    alt = np.where(tab, np.minimum(alt, 1.0), alt)
    for a, b, c, e_ in ((25.7, 29.3, 264, 332.3), (59.7, 63.3, 264, 332.3), (19.2, 24.8, 329, 368), (71.7, 77, 329, 368), (53.2, 75.8, 340.7, 349.3)):
        m = (XX > a) & (XX < b) & (SS > c) & (SS < e_); alt = np.where(m, np.minimum(alt, (2.7 if c == 264 else 2.1) if tabla == 'acik' else 1.0), alt)      # duvar 3,0 mm, kol ve köprü 2,4 mm (eskiden 1,4)
    ust = np.where(kenar, ust, -1); alt = np.where(kenar, alt, -1)
    for vx, vs in VIDA:
        r = (XX - vx) ** 2 + (SS - vs) ** 2 < 3.4 ** 2; ust[r] = -1; alt[r] = -1
    sab = {}
    for n, v in SABIT.items():
        dy = boy_ek if n in ('F0', 'J_BAT') else 0
        a, b, c, e_, h, bac = v; m = (XX > a) & (XX < b) & (SS > c + dy) & (SS < e_ + dy); ust[m] = -1
        for q in (bac if isinstance(bac, list) else [bac]):
            alt[(XX > q[0]) & (XX < q[1]) & (SS > q[2] + dy) & (SS < q[3] + dy)] = -1
        sab[n] = ((a + b) / 2, (c + e_) / 2 + dy)
    return ust, alt, sab, int(kart.sum()) * H * H


def dene(a):
    ek, en, tabla, ara, tohum = a
    R = random.Random(tohum); N = np.random.default_rng(tohum)
    ust, alt, yer, alan = durum_kur(ek, en, tabla)
    P = parcalar(); kur = {}; kalan = []; boy = 0.0
    def anahtar(p):
        return -(p['wh'][0] * p['wh'][1]) * R.uniform(.75, 1.3) - (400 if p['ust'] else 0) - (60 if p['guc'] else 0)
    P.sort(key=anahtar)
    yy, xx = np.mgrid[0:NS, 0:NX]; yy = S0 + H * yy; xx = X0 + H * xx
    cache = {}
    bek = P[:]
    while bek:
        p = next((q for q in bek if any(b in yer for b, _ in q['bag'])), bek[0]); bek.remove(p)
        w, l, h = p['wh']; g = ara + (.6 if p['guc'] else 0); en_iyi = None
        hed = [(yer[b], ag) for b, ag in p['bag'] if b in yer]
        for yuz, M in ((0, ust),) if p['ust'] else ((0, ust), (1, alt)):
            anh = (yuz, h)
            I = np.zeros((NS + 1, NX + 1), np.int32); I[1:, 1:] = np.cumsum(np.cumsum(M < h, 0), 1)
            for ww, ll in ((w, l), (l, w)):
                nw, nl = int(np.ceil((ww + g) / H)), int(np.ceil((ll + g) / H))
                bos = (I[nl:, nw:] - I[:-nl, nw:] - I[nl:, :-nw] + I[:-nl, :-nw]) == 0
                if p.get('bacak'):
                    n2 = int(5 / H); B = np.zeros((NS + 1, NX + 1), np.int32); B[1:, 1:] = np.cumsum(np.cumsum(alt < 1.9, 0), 1)      # bacak ucundaki 5 x 5 mm altta da boş
                    bb = (B[n2:, n2:] - B[:-n2, n2:] - B[n2:, :-n2] + B[:-n2, :-n2]) == 0; bos &= bb[:bos.shape[0], :bos.shape[1]] if n2 <= min(nw, nl) else bos
                if not bos.any():
                    continue
                cx = xx[:bos.shape[0], :bos.shape[1]] + nw * H / 2; cy = yy[:bos.shape[0], :bos.shape[1]] + nl * H / 2
                c = np.zeros_like(cx)
                for (tx, ts), ag in hed:
                    c += ag * (np.abs(cx - tx) + np.abs(cy - ts))
                c = np.where(bos, c + (1.5 if yuz else 0) + (0 if not tohum else N.uniform(0, 1.5, c.shape)), 1e9)
                j = int(c.argmin()); v = c.flat[j]
                if en_iyi is None or v < en_iyi[0]:
                    en_iyi = (v, yuz, j // c.shape[1], j % c.shape[1], nw, nl, ww, ll)
        if en_iyi is None:
            kalan.append(p['ad']); continue
        v, yuz, r, c_, nw, nl, ww, ll = en_iyi
        (alt if yuz else ust)[r:r + nl, c_:c_ + nw] = -1
        if p.get('bacak'):
            n2 = int(5 / H); alt[r:r + n2, c_:c_ + n2] = -1
        ox, os_ = X0 + H * (c_ + nw / 2), S0 + H * (r + nl / 2); yer[p['ad']] = (ox, os_)
        kur[p['ad']] = (round(ox, 2), round(os_, 2), ww, ll, yuz, p['guc']); boy += v / max(1, sum(a_ for _, a_ in p['bag']))
    bosluk = [float((M > 0).sum()) * H * H for M in (ust, alt)]
    return dict(ek=ek, en=en, tabla=tabla, ara=ara, tohum=tohum, kalan=kalan, yol_mm=round(boy), bos_ust=round(bosluk[0]), bos_alt=round(bosluk[1]), alan=alan, kur=kur)


def denetle(r):
    """Bağımsız denetim: konan dikdörtgenler çakışıyor mu, sabit parçaya / vidaya / kenara giriyor mu."""
    h = []; K_ = list(r['kur'].items())
    for i, (n, (x, s, w, l, y, _)) in enumerate(K_):
        for m, (x2, s2, w2, l2, y2, _) in K_[i + 1:]:
            if y == y2 and abs(x - x2) < (w + w2) / 2 + r['ara'] - .01 and abs(s - s2) < (l + l2) / 2 + r['ara'] - .01:
                h.append((n, m))
        if x - w / 2 < 17 - r['en'][0] or x + w / 2 > 77 + r['en'][1] or s - l / 2 < 272 or s + l / 2 > 367 + r['ek']:
            h.append((n, 'kenar'))
        if not y:
            for m, v in SABIT.items():
                d = r['ek'] if m in ('F0', 'J_BAT') else 0
                if x + w / 2 > v[0] and x - w / 2 < v[1] and s + l / 2 > v[2] + d and s - l / 2 < v[3] + d:
                    h.append((n, m))
        for vx, vs in VIDA:
            if (max(0, abs(x - vx) - w / 2) ** 2 + max(0, abs(s - vs) - l / 2) ** 2) ** .5 < 3.2:
                h.append((n, 'vida'))
    return h


DURUM = [(0, (0, 0), 'kapali'), (0, (0, 0), 'acik'), (4, (0, 0), 'kapali'), (4, (0, 0), 'acik'), (5, (0, 0), 'acik')]
if __name__ == '__main__':
    P = parcalar(); print('%d parça + %d sabit; gövde alanı %.0f + %.0f mm²' % (len(P), len(SABIT), sum(p['wh'][0] * p['wh'][1] for p in P), sum((v[1] - v[0]) * (v[3] - v[2]) for v in SABIT.values())))
    sonuc = []; ISLER = [d + (a, t) for d in DURUM for a in (.3, .5, .8, 1.1, 1.4) for t in range(5)]
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 4) - 2)) as ex:
        tum = list(ex.map(dene, ISLER))
    for d in DURUM:
        for a in (.3, .5, .8, 1.1, 1.4):
            q = sorted((r for r in tum if (r['ek'], r['en'], r['tabla'], r['ara']) == (d[0], d[1], d[2], a)), key=lambda r: (len(r['kalan']), r['yol_mm']))
            b = q[0]; sonuc.append(b); hat = denetle(b)
            print('60x%d tabla %-6s aralık %.1f mm: sığmayan en az %d / ort %.1f  yol %d mm  boş üst %d alt %d  denetim %s  %s' % (95 + d[0], d[2], a, len(b['kalan']), sum(len(r['kalan']) for r in q) / len(q), b['yol_mm'], b['bos_ust'], b['bos_alt'], 'TEMİZ' if not hat else hat[:3], b['kalan'][:8]))
    json.dump(sonuc, open(os.path.join(BU, 'sonuc.json'), 'w'), ensure_ascii=False)
