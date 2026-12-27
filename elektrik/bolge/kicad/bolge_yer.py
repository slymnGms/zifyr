#!/usr/bin/env python3
"""ZONE_F ve ZONE_R yerleşimi, gerçek KiCad kılıflarıyla: kilif.json + ../bolge_devre.py → zone_f_yerles.json, zone_r_yerles.json.   python3 bolge_yer.py F|R [tohum sayısı]

KiCad ekseni: x = u, y = BOY − v; u, v = 3D modelin kart ekseni (blender/v3/doku/kartlar.json). ZONE_F üstten (kablo fişleri alt yüzde), ZONE_R bileşen (ön) yüzünden bakış.
Fişler, vidalar ve dış hat modelden (MODEL); gerçek gövdeyle sığmayanlar SAPMA'da. Düşürücüler elle: BLOK (TI SNVSBZ4A bölüm 11). Gerisini yerles() arar.
Kural: içerideki yatık fişin gövdesi, takma yolu, lastik ucu ve kablosu altında alçak parça (fis_alti; ana/kicad/ana_yerlestir.py'deki kuralın aynısı, iki yüz için); dik fişin çevresinde parmak payı (PARMAK)."""
import json, math, os, random, sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import numpy as np
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [BU, os.path.join(BU, '..')]
import bolge_devre as BD
from parcalar import PARCA
H, PAY = .25, .05                                                            # ızgara; komşu çevreler arası ek pay
KL = json.load(open(os.path.join(BU, 'kilif.json')))
# Gövde yüksekliği, mm (katalog ya da T)
YUK = {'R0603': .55, 'C0603': .95, 'LED0603': 1.1, 'C0805': 1.45, 'R1206': .65, '1210': 2.8, '1812': 1.3, '2410': 2.7, 'SMB': 2.6, 'SOT-23': 1.2, 'SOIC-8': 1.8, 'TSSOP-14': 1.2, 'WSON-8 2x2': .8, 'VQFN-HR-16': 1.1, 'XAL7070': 7.2, '4x4 bobin': 2.1, 'D6,3 SMD': 8.0, 'D8 SMD': 10.5, 'D10 SMD': 10.5,
       'ESP32-S3-MINI-1': 2.55, 'delik 1x6': .1, 'ped-mini': .1, '43045-0812': 10.5, '43045-0800': 10.5, 'NF 1x5': 8.6, 'NF 2x4 L': 8.6, 'NF 1x5 yatık': 6.2, 'NF 2x3 L yatık': 8.6, 'NF 2x3 R yatık': 8.6, 'B3B-XH-A': 7.0, 'B4B-XH-A': 7.0, 'S3B-XH-A': 6.1, 'S4B-XH-A': 6.1, 'SSW 2x6': 8.51, 'B2B-PH-K-S': 6.0, 'B3B-PH-K-S': 6.0, 'B4B-PH-K-S': 6.0, 'B6B-PH-K-S': 6.0, 'servo 1x3': 8.5}
PARMAK_MM = 3.0                                                              # dik fişin 3 mm çevresinde en çok parça yüksekliği (T)
KUYRUK = 1.0                                                                 # delikli bacağın öbür yüzde bırakılan boyu; ZONE_R'nin orta şeridinde perdeye 1,4 mm var → yan keskiyle kesilir (T)
# İçerideki yatık fişler: (fiş eni, ağızdan taşan boy, takma yolu, eksenin karttan yüksekliği, fişin altı, kablo demeti çapı). Kaynak: blender/v3/src/demet.py FIS (T) ve netlist.json demet_cap_mm; test ikisini karşılaştırır.
FIS_OLCU = {'43045-0800': (13.0, 5.5, 7.0, 5.25, 1.65, 4.6), 'S3B-XH-A': (9.7, 3.6, 6.2, 3.0, .75, 2.0), 'NF 2x3 L yatık': (8.0, 5.5, 6.0, 4.3, 1.0, 3.3), 'NF 2x3 R yatık': (8.0, 5.5, 6.0, 4.3, 1.0, 3.3)}
FIS_PAY, KABLO_PAY = .25, .2                                                 # ana_yerlestir.py ile aynı


def donus(x, y, a, alt=0):
    if alt: x = -x
    t = math.radians(a); c, s = round(math.cos(t), 6), round(math.sin(t), 6); return x * c + y * s, -x * s + y * c


def _kutu(k, a, alt):
    x0, y0, x1, y1 = k; ks = [donus(x, y, a, alt) for x in (x0, x1) for y in (y0, y1)]; return min(q[0] for q in ks), min(q[1] for q in ks), max(q[0] for q in ks), max(q[1] for q in ks)


# ---- Düşürücü bloğu, RPH0016 yongası ortada, bobin yukarıda (−y), geri besleme aşağıda. (rol, x, y, açı)
BLOK = [('GIR0', -5.64, -1.5, 90), ('HF0', -3.07, -1.55, 90), ('GIR1', 5.64, -1.5, 90), ('HF1', 3.07, -1.55, 90), ('RB', -3.12, 1.6, 270), ('CB', -4.8, 2.4, 90), ('L', 0, -8.05, 90),
        *[('CIK%d' % i, -6.6 + 3.3 * i, -14.6, 90) for i in range(5)], ('VCC', -2.3, 4.75, 270), ('FBB', -.72, 4.4, 270), ('RT', .86, 4.4, 270), ('PG', 2.44, 4.4, 270), ('FBT', -1.5, 7.85, 90), ('FFR', .1, 7.85, 90), ('FFC', 1.7, 7.85, 270), ('BIAS', -4.0, 5.55, 270)]


def roller(k, ad, vin, vout):
    """Düşürücü parçaları: rol → ref (bolge_devre.buck sırasıyla)."""
    P = list(k.P.items()); P = P[[r for r, _ in P].index(ad):]; n = lambda x: ad + '_' + x; ro = {'IC': ad, 'L': 'L_' + ad}; say = defaultdict(int)
    for r, q in P:
        b = (q['deger'], *q['bacak'].values())
        for rol, bek, kac in (('GIR', ('10u 50V', vin, 'GND'), 2), ('HF', ('470n 50V', vin, 'GND'), 2), ('CIK', ('22u 25V', vout, 'GND'), 5)):
            if b == bek and say[rol] < kac: ro['%s%d' % (rol, say[rol])] = r; say[rol] += 1
        for rol, ag in (('RB', (n('RB'), n('CB'))), ('CB', (n('CB'), n('SW'))), ('VCC', (n('VCC'), 'GND')), ('FBT', (vout, n('FB'))), ('FBB', (n('FB'), 'GND')), ('FFC', (vout, n('FF'))), ('FFR', (n('FF'), n('FB'))), ('RT', (n('RT'), 'GND'))):
            if b[1:] == ag: ro[rol] = r
        if b == ('100n', vout, 'GND'): ro.setdefault('BIAS', r)
        if len(b) == 3 and b[1] == n('PG'): ro['PG'] = r
    assert set(ro) >= {q[0] for q in BLOK}, (ad, ro); return ro


class Kart:
    """Bir bölge kartının yerleşim tanımı."""
    def __init__(s, z):
        s.z = z; s.ad = 'ZONE_' + z; s.dosya = 'zone_' + z.lower(); s.G = BD.zone_f() if z == 'F' else BD.zone_r(); s.EN, s.BOY = float(s.G.en), float(s.G.boy); s.P = s.G.P; s._on = {}
        s.VIDA = [(x, y) for x in (3., s.EN - 3) for y in (3., s.BOY - 3)]; s.SABIT, s.BLOKLAR = {}, {}; s.BOS = []; s.SINIR = []; s.GOLGE = None; s.YATIK = {}; s.SAHIP = {}; s.AGIR = {'CANH': 3, 'CANL': 3}
        (zone_f if z == 'F' else zone_r)(s); s.GUCLU = {n for n, a in s.AKIM.items() if a >= .4}; s.ZEMIN = {'GND', 'V3_' + z}

    def dis(s, k=2.18):
        """Kart kenarı: köşeleri 45° kırık dikdörtgen (modeldeki 2,18 mm; vida başına 0,45 mm kalır). Modelin 1,3 mm'lik kenar girintileri yapılmadı: orada parça ve anten var."""
        E, B = s.EN, s.BOY; return [(k, 0), (E - k, 0), (E, k), (E, B - k), (E - k, B), (k, B), (0, B - k), (0, k)]

    def kl(s, ref):
        d = s.P[ref]['deger']; k = PARCA[d]['kilif']
        return d if d in KL else k if k in KL else ('LED' if ref[:2] == 'LD' else 'C' if ref[0] == 'C' else 'R') + k

    def yuk(s, ref): return YUK[s.kl(ref)]

    def geo(s, ref, a, alt=0):
        """(çevre kutusu, [(ağ, x, y, en, boy, delik, ped adı)], çevre parçaları)"""
        if (ref, a, alt) in s._on: return s._on[ref, a, alt]
        k = KL[s.kl(ref)]; ters = {k['es'].get(no, no): ag for no, ag in s.P[ref]['bacak'].items()}; pad = []
        for no, x, y, w, h, d in k['pad']:
            px, py = donus(x, y, a, alt)
            if a % 180: w, h = h, w
            pad.append((ters.get(no) if no else None, px, py, w, h, d, no))
        s._on[ref, a, alt] = r = (_kutu(k['kutu'], a, alt), pad, [_kutu(q, a, alt) for q in k['parca']]); return r

    def govde(s, ref, yer):
        """Fiş gövdesi, kart ekseninde."""
        x, y, a, alt = yer; q = _kutu(KL[s.kl(ref)]['govde'], a, alt); return x + q[0], y + q[1], x + q[2], y + q[3]

    def fis_alti(s):
        """[(fiş, ne, yüz, (x0, y0, x1, y1), izin verilen en çok yükseklik)], KiCad ekseni. Kablo kart kenarına kadar düz (3D modelde de öyle)."""
        L = []
        for r, (u, v, yon, alt) in s.YATIK.items():
            if s.kl(r) not in FIS_OLCU or not 0 < u < s.EN or abs(yon) == 2: continue      # ağzı kart kenarında: altında kart yok
            en, boy, yol, eks, alt_, cap = FIS_OLCU[s.kl(r)]; las = max(cap * .85, cap / 2 + .5); y = s.BOY - v
            def ek(ne, w, a, b, h):
                p = sorted((u + yon * a, u + yon * b)); q = (max(0, p[0]), max(0, y - w), min(s.EN, p[1]), min(s.BOY, y + w))
                if q[0] < q[2]: L.append((r, ne, alt, q, round(h, 3)))
            ek('gövde', en / 2 + .5, 0, boy + .5, min(.5, alt_ - FIS_PAY)); ek('takma yolu', en / 2 + .5, 0, boy + yol + .5, alt_ - FIS_PAY); ek('lastik uç', las + .5, boy, boy + 4, eks - .8 * las - KABLO_PAY); ek('kablo', cap / 2 + 1, boy, 99, eks - cap / 2 - KABLO_PAY)
        return L

    def koy(s, ref, x, y, a, alt=0): s.SABIT[ref] = (round(x, 3), round(y, 3), a % 360, alt)

    def fis_dik(s, ref, u, v, a, alt=0):
        """Dik fiş: gövde ortası (u, v)."""
        g = _kutu(KL[s.kl(ref)]['govde'], a, alt); s.koy(ref, u - (g[0] + g[2]) / 2, s.BOY - v - (g[1] + g[3]) / 2, a, alt)

    def fis_yatik(s, ref, u, v, yon, alt):
        """Yatık fiş: ağız ortası (u, v); yon ±1: ±u'ya, ±2: ±v'ye bakar."""
        k = s.kl(ref); hed = (yon, 0) if abs(yon) == 1 else (0, -yon // 2)      # KiCad y = BOY − v
        for a in (0, 90, 180, 270):                                           # ağız yönü: Molex Nano-Fit ve pin başlığı +x, S3B +y, Micro-Fit −y (KiCad kılıfı)
            ag = {'43045-0800': (0, -1), 'S3B-XH-A': (0, 1), 'S4B-XH-A': (0, 1)}.get(k, (1, 0)); d = donus(*ag, a, alt)
            if (round(d[0]), round(d[1])) == hed: break
        g = _kutu(KL[k]['govde'], a, alt)
        if abs(yon) == 1: s.koy(ref, u - (g[2] if yon > 0 else g[0]), s.BOY - v - (g[1] + g[3]) / 2, a, alt)
        else: s.koy(ref, u - (g[0] + g[2]) / 2, s.BOY - v - (g[1] if yon > 0 else g[3]), a, alt)

    def blok(s, ad, vin, vout, x, y, a):
        ro = roller(s.G, ad, vin, vout); s.BLOKLAR[ad] = dict(x=x, y=y, a=a, rol=ro, vin=vin, vout=vout); s.koy(ad, x, y, a)
        for rol, dx, dy, da in BLOK: px, py = donus(dx, dy, a); s.koy(ro[rol], x + px, y + py, a + da)

    def grup(s, sahip, *refs):
        for r in refs: s.SAHIP[r] = sahip

    def bul(s, *aglar, deger=None):
        """Verilen ağlara bağlı iki bacaklı parçalar."""
        return [r for r, q in s.P.items() if set(aglar) == set(q['bacak'].values()) and (deger is None or q['deger'] == deger)]


def ortak_gruplar(s, V5, V3, VB, U5):
    g = s.grup; g('U1', *s.bul(V3, 'EN'), *s.bul('EN', 'GND'), *s.bul(V3, 'IO0')); c = s.bul(V3, 'GND', deger='100n'); g('U1', c[0], s.bul(V3, 'GND', deger='22u 10V')[0]); g('U2', c[1], *s.bul('CAN_RS', 'GND'), *s.bul(V3, 'CAN_TX'), 'D1', 'RT1')
    g(U5, 'RN1'); g('RN1', *s.bul('NTC0', 'GND', deger='100n'), *s.bul(V3, 'NTC0')); g('U3', s.bul(V5, 'GND', deger='100n')[1]); g('U_3', 'L_U_3', *s.bul(V5, 'GND', deger='10u 16V')); g('L_U_3', s.bul(V3, 'GND', deger='22u 10V')[1])
    for i in range(4): g('U3', *[r for r, q in s.P.items() if r[0] == 'R' and ('LED%d_Y' % i in q['bacak'].values() or 'SRV0_Y' in q['bacak'].values() or set(q['bacak'].values()) == {'LED%d_G' % i, 'GND'} or (s.z == 'F' and set(q['bacak'].values()) == {'SRV0_G', 'GND'}))])
    for i in range(1, 6): g('LD%d' % i, next(r for r, q in s.P.items() if r[0] == 'R' and 'LD%d_A' % i in q['bacak'].values()))
    ek = s.z + '_EK'; g(ek, *s.bul(V5, 'V5_EK' + s.z), *s.bul('V5_EK' + s.z, 'GND'), *[r for r, q in s.P.items() if r[0] == 'R' and r != 'R_EK' and any(a[:2] == 'EK' for a in q['bacak'].values())])
    g('PTC1', *s.bul('VPARK_' + s.z, 'GND')); s.AGIR.update({'LED%d_Y' % i: 3 for i in range(4)}); s.AGIR.update({'SRV0_Y': 2, 'U_3_SW': 4, 'EN': 2})


def zone_f(s):
    B = s.BOY; s.AKIM = {'VBAT_F': 3.5, 'V5_F': 5.95, 'V5_EKF': .5, 'V3_F': .41, 'VPARK_F': .08, 'U_5F_SW': 6.8, 'U_3_SW': .6}
    # Kablo fişleri alt yüzde, ağızları kart kenarında: (u, v, yön, yüz). Yön ±1: ±u (aracın solu / sağı), −2: −v (aracın önü). Gerekçe: ../../burun-istif.md
    s.MODEL = {'X1': (70.0, 24.45, 1, 1), 'F_P1': (70.0, 10.85, 1, 1), 'F_L1': (0.0, 23.4, -1, 1), 'F_P4': (0.0, 10.95, -1, 1), 'F_P2': (50.5, 0.0, -2, 1), 'F_E5': (35.0, 0.0, -2, 1), 'F_P3': (19.5, 0.0, -2, 1), 'X9': (36.3, 31.3)}
    s.SAPMA = {}
    for r, m in s.MODEL.items():
        if len(m) == 4: s.fis_yatik(r, *m); s.YATIK[r] = m
    s.fis_dik('X9', *s.MODEL['X9'], 90)                                       # burun panelinin soketi: tek üst yüz fişi
    s.fis_dik('F_EK', 37.2, 42.2, 0, 1); s.fis_dik('F_E1', 34.6, 36.9, 90, 1); s.fis_dik('F_LID', 42.6, 36.6, 0, 1)      # alt yüzde dik, aşağı bakar: genişleme ve dizilmeyen seçenekler
    s.VIDA += [(8.5, 11.5), (54.0, 13.5), (55.8, 29.8)]                         # burun panelinin 11 mm dikmeleri: üçgen, 180° dönünce tutmaz
    s.koy('U1', 20.2, 10.25, 0); s.ANTEN = (11.5, 0, 28.9, 5.05)               # modülün anteni arka kenarda, panelin dışında; x0, y0, x1, y1: hiçbir katta bakır, parça yok
    s.blok('U_5F', 'VBAT_F', 'V5_F', 45.3, 24.8, 90); s.koy('CE_U_5F', 51.2, 4.9, 180)      # 10,5 mm'lik kondansatör panelin gölgesinde değil
    s.koy('J_PROG', 26.6, 30.7, 270)                                          # programlama delikleri önde, iki ön fişin arasında: panel takılıyken de iğne girer
    s.GOLGE = (5, 10, 65, 32); s.SINIR = [(*s.GOLGE, 8.0)]                                            # burun paneli 11 mm yukarıda; altından bacak uçları sarkar. Tanı ışıkları (LD*) gölgesine konmaz
    ortak_gruplar(s, 'V5_F', 'V3_F', 'VBAT_F', 'U_5F'); s.DIK = []
    s.BOS = [(14, 42.2, 25, 45), (30, 42.2, 40, 45), (45, 42.2, 56, 45), (60, 32, 70, 37), (0, 32, 7, 37), (0, 20, 8, 24), (62, 14, 70, 19)]      # üst yüzde kenar yazıları
    s.grup('X9', *s.bul('V3_F', 'F_SDA'), *s.bul('V3_F', 'F_SCL'), *s.bul('BTNLED_G', 'BTN_LED'), 'D3'); s.grup('D3', *s.bul('V3_F', 'BTN0'))
    s.grup('U1', *s.bul('DP_G', 'USB_DP'), *s.bul('DN_G', 'USB_DN'))
    s.grup('F_LID', *s.bul('V3_F', 'LID_BURUN'), *s.bul('LID_BURUN', 'LID0_G'), *s.bul('LID0_G', 'GND')); s.grup('D2', *s.bul('VBAT_F', 'GND', deger='100n 50V')); s.grup('X1', 'D2')


def zone_r(s):
    B = s.BOY; s.AKIM = {'VBAT_R': 6.9, 'V5_R': 6.7, 'V5_EKR': .5, 'V6_R': 4.3, 'V3_R': .36, 'VPARK_R': .08, 'V5_X4L': 1.2, 'V5_X4R': 1.2, 'U_5R_SW': 7.9, 'U_6R_SW': 5.1, 'U_3_SW': .6}
    # ağız ortası (u, v), yön (±u), yüz (0 ön, 1 arka). 25 Aralık yerleşimi: araçta takılan fişler (X2, X4L, X4R) arka servis ağzına bakan yüzde;
    # ön yüzde yalnız tezgâhta takılan iki sol kenar fişi (R_L4, R_P1). Aynı ailenin fişleri birbirinin üstünden kablo geçirmez: bolge-kartlari-sema.md 9
    s.MODEL = {'X2': (58.5, 35.5, 1, 1), 'R_L4': (80.0, 33.0, 1, 0), 'X4L': (61.35, 22.4, 1, 1), 'R_P1': (80.0, 11.0, 1, 0), 'R_P2': (59.0, 12.5, 1, 1), 'X4R': (-.5, 36.5, -1, 1), 'R_P3': (.8, 23.2, -1, 1), 'R_P4': (.8, 12.5, -1, 1)}
    s.SAPMA = {}
    for r, (u, v, yon, alt) in s.MODEL.items():
        d = s.SAPMA.get(r, (0, 0)); s.fis_yatik(r, u + d[0], v + d[1], yon, alt); s.YATIK[r] = (u + d[0], v + d[1], yon, alt)
    s.koy('R_E2', 77.8, 23.25, 0); s.koy('R_E8', 74.3, 23.25, 0)            # sol kenarda, R_L4 ile R_P1 arasında; isteğe bağlı servo başlıkları
    s.koy('CE_X4L', 64.1, 24.65, 0); s.koy('F_X4L', 54.4, 22.4, 270); s.koy('CE_V6', 57.2, 33.75, 180); s.koy('CE_U_5R', 42.25, 31.33, 0); s.koy('U2', 60.6, 11.0, 180)      # CE_V6: R_P2'nin bacaklarının sağında; U2 (CAN) X2'nin CAN bacaklarının dibinde
    s.koy('R_LID0', 11.4, 42.45, 270); s.koy('R_LID1', 68.9, 43.7, 0); s.koy('R_KIT', 35.045, 45.745, 0); s.koy('R_TC', 15.45, 23.45, 0)     # dizilmeyen seçenekler; bacakları arka fişlerin gövdesine denk gelmez
    s.fis_dik('R_EK', 65.5, 45.45, 0)                                         # genişleme: üst kenar, gövdesi kenardan 0,7 mm taşar; sol üst köşe vidasından uzak (T)
    s.koy('U1', 21.5, 10.25, 0); s.ANTEN = (12.8, 0, 30.2, 5.05)
    s.blok('U_5R', 'VBAT_R', 'V5_R', 36.8, 9.9, 180); s.blok('U_6R', 'VBAT_R', 'V6_R', 31.0, 38.4, 90)
    ortak_gruplar(s, 'V5_R', 'V3_R', 'VBAT_R', 'U_5R'); s.DIK = ['R_E2', 'R_E8', 'R_LID0', 'R_LID1', 'R_TC', 'R_EK']
    s.SINIR = [(52, 41.5, 66, 47, 4.0)]                                         # USB kablosu (U2) kartın alt kenarında 5 mm önden geçer
    s.grup('R_KIT', *s.bul('KIT0_G', 'KIT_A'), *s.bul('KIT1_G', 'KIT_B'))            # kit tanıma pedleri ve seri dirençleri
    for x in 'LR': s.grup('F_X4' + x, 'CE_X4' + x); s.grup('X4' + x, 'F_X4' + x)
    for i in range(4): s.grup('U1', *[r for r, q in s.P.items() if r[0] == 'R' and set(q['bacak'].values()) == {'SRV%d_G' % i, 'GND'}])
    s.grup('D2', *s.bul('VBAT_R', 'GND', deger='100n 50V')); s.grup('X2', 'D2'); s.grup('U2', 'D1', 'RT1')
    for r, h in (('R_LID0', 'LID_SERVIS'), ('R_LID1', 'LID_SARJ')): i = r[-1]; s.grup(r, *s.bul('V3_R', h), *s.bul(h, 'LID%s_G' % i), *s.bul('LID%s_G' % i, 'GND'))
    s.grup('R_TC', *s.bul('V3_R', 'R_SDA'), *s.bul('V3_R', 'R_SCL'))


KARTLAR = {}


def kart(z):
    if z not in KARTLAR: KARTLAR[z] = Kart(z)
    return KARTLAR[z]


# ---------------------------------------------------------------- yükseklik ve arama
def dilim(x0, y0, x1, y1): return slice(max(0, int(math.floor(y0 / H + 1e-6))), max(0, int(math.ceil(y1 / H - 1e-6)))), slice(max(0, int(math.floor(x0 / H + 1e-6))), max(0, int(math.ceil(x1 / H - 1e-6))))


def yukseklik(s, yer_, bos=True):
    """Bileşen yüzünde serbest yükseklik [y][x]; −1: parça konmaz. yer_: yerleşmiş fişler (dik fişlerin parmak payı için)."""
    ny, nx = int(s.BOY / H), int(s.EN / H); U = np.full((ny, nx), 16.0); yy, xx = np.mgrid[0:ny, 0:nx] * H + H / 2
    def en_cok(x0, y0, x1, y1, h): q = U[dilim(x0, y0, x1, y1)]; q[:] = np.minimum(q, h)
    for _, _, alt, q, h in s.fis_alti():
        if not alt: en_cok(*q, h)
    for *q, h in s.SINIR: en_cok(*q, h)
    for r in s.DIK:
        if r in yer_: g = s.govde(r, yer_[r]); en_cok(g[0] - 3, g[1] - 3, g[2] + 3, g[3] + 3, PARMAK_MM)
    for r in (s.ANTEN, *(s.BOS if bos else ())): U[dilim(*r)] = -1
    for vx, vy in s.VIDA: U[np.hypot(xx - vx, yy - vy) < 2.9] = -1
    U[:1] = U[-1:] = -1; U[:, :1] = U[:, -1:] = -1; return U                    # kenardan 0,25 mm (çevre)


KENAR = {'J_PROG', 'TP_USB', 'R_KIT'}


def yerles(is_):
    """is_: kart, tohum, tur[, kalsın]. kalsın: yerinde duracak parçalar {ad: yer}; yalnız ötekiler yeniden aranır."""
    z, tohum, tur, *kalsin = is_; s = kart(z); s.SABIT = {**(kalsin[0] if kalsin else {}), **s.SABIT}; R = random.Random(tohum); yer_ = {}; taban = yukseklik(s, s.SABIT); ny, nx = taban.shape; dolu = np.zeros((ny, nx), np.int16); gy, gx = np.mgrid[0:ny, 0:nx] * H; arka = np.zeros((ny, nx), bool)
    for r, (x, y, a, alt) in s.SABIT.items():                                 # arka yüzdeki fiş gövdesinin altına ön yüzden delikli bacak inemez
        if alt: arka[dilim(*(p + q for p, q in zip((x, y, x, y), s.geo(r, a, alt)[0])))] = True
    def yaz(ref, isaret):
        x, y, a, alt = yer_[ref]; e = 0 if ref in s.SABIT else PAY; kutu, pad, par = s.geo(ref, a, alt)
        for q in ([] if alt else par): dolu[dilim(x + q[0] - e, y + q[1] - e, x + q[2] + e, y + q[3] + e)] += isaret
        if alt:
            for p in pad: dolu[dilim(x + p[1] - p[3] / 2 - .3, y + p[2] - p[4] / 2 - .3, x + p[1] + p[3] / 2 + .3, y + p[2] + p[4] / 2 + .3)] += isaret
    PD = {}; agp = defaultdict(dict)
    def koy(ref, v):
        yer_[ref] = v; yaz(ref, 1); x, y, a, alt = v; PD[ref] = [(q[0], q[1] + x, q[2] + y) for q in s.geo(ref, a, alt)[1] if q[0] and q[0] != 'NC']
        for n, x, y in PD[ref]: agp[n].setdefault(ref, []).append((x, y))
    def kaldir(ref):
        yaz(ref, -1)
        for n in {q[0] for q in PD[ref]}: agp[n].pop(ref, None)
    for r, v in s.SABIT.items(): koy(r, v)
    oyn = [r for r in s.P if r not in s.SABIT]; alan = lambda r: (lambda k: (k[2] - k[0]) * (k[3] - k[1]))(KL[s.kl(r)]['kutu']); kalan = []
    def eniyi(ref):
        h = s.yuk(ref); I = np.zeros((ny + 1, nx + 1), np.int32); tht = any(p[5] for p in KL[s.kl(ref)]['pad']); en = None; sah = s.SAHIP.get(ref); sp = defaultdict(list)
        I[1:, 1:] = np.cumsum(np.cumsum((taban < h) | (dolu > 0) | (arka if tht else False), 0), 1)
        if sah in PD: [sp[n].append((x, y)) for n, x, y in PD[sah]]
        if getattr(s, 'GOLGE', None) and ref[:2] == 'LD': Q = (taban < h) | (dolu > 0); Q[dilim(*s.GOLGE)] = True; I[1:, 1:] = np.cumsum(np.cumsum(Q, 0), 1)
        for a in (0, 90, 180, 270):
            kutu, pad, _ = s.geo(ref, a); w = math.ceil((kutu[2] - kutu[0] + 2 * PAY) / H - 1e-6); l = math.ceil((kutu[3] - kutu[1] + 2 * PAY) / H - 1e-6); bos = (I[l:, w:] - I[:-l, w:] - I[l:, :-w] + I[:-l, :-w]) == 0
            if not bos.any(): continue
            jj, ii = np.nonzero(bos); X = gx[jj, ii] - kutu[0] + PAY; Z = gy[jj, ii] - kutu[1] + PAY; c = np.zeros(len(X)); gor = set()
            for ag, px, py, *_ in pad:
                if not ag or ag == 'NC' or ag in gor: continue
                gor.add(ag)
                if ag in sp: c += (5 if ref[0] == 'C' and sah[0] == 'U' else 2.5) * np.min([np.hypot(X + px - hx, Z + py - hy) for hx, hy in sp[ag]], 0)
                if ag in s.ZEMIN: continue
                hed = [q for r2, L in agp[ag].items() if r2 != ref for q in L]
                if hed: c += np.min([np.abs(X + px - hx) + np.abs(Z + py - hy) for hx, hy in hed], 0) * s.AGIR.get(ag, 1.5 if ag in s.GUCLU else 1); c += .15 * np.mean([np.abs(X + px - hx) + np.abs(Z + py - hy) for hx, hy in hed], 0)
            if ref in KENAR: m = np.minimum.reduce([X + kutu[0], s.EN - X - kutu[2], Z + kutu[1], s.BOY - Z - kutu[3]]); c += 4 * m
            if ref == 'RN1': u = s.SABIT['U_5' + z]; c += 4 * np.hypot(X - u[0], Z - u[1])
            c += np.random.default_rng(tohum * 977 + len(yer_)).uniform(0, .8, len(c)); k = int(c.argmin())
            if en is None or c[k] < en[0]: en = (float(c[k]), round(float(X[k]), 3), round(float(Z[k]), 3), a, 0)
        return en
    sira = sorted(oyn, key=lambda r: -alan(r) * (3 if s.yuk(r) > 7 else 1) * R.uniform(.8, 1.25) if alan(r) > 6 else 0); buyuk = [r for r in sira if alan(r) > 6]; kucuk = [r for r in sira if alan(r) <= 6]
    while buyuk or kucuk:
        if buyuk: ref = buyuk.pop(0)
        else: ref = max(kucuk, key=lambda r: sum(1 / (1 + len(agp[n])) for n in set(s.P[r]['bacak'].values()) if agp.get(n) and n not in s.ZEMIN) + (.5 if r in s.SAHIP else 0) + R.uniform(0, .1)); kucuk.remove(ref)
        e = eniyi(ref); koy(ref, e[1:]) if e else kalan.append(ref)
    iz = []
    for t in range(tur):
        oyn2 = [r for r in oyn if r in yer_] + kalan; kalan = []; R.shuffle(oyn2); top = 0.
        if t: oyn2.sort(key=lambda r: -alan(r) > -6)
        for ref in oyn2:
            if ref in yer_: kaldir(ref); yer_.pop(ref)
            e = eniyi(ref)
            if e: koy(ref, e[1:]); top += e[0]
            else: kalan.append(ref); top += 100
        iz.append(round(top))
    return dict(tohum=tohum, kalan=kalan, iz=iz, puan=iz[-1] + 1000 * len(kalan), yer=yer_)


def denetle(s, y):
    """Çevre çakışması, yükseklik ve fiş kuralı, yasak yer. Boş liste = temiz."""
    h = []; U = yukseklik(s, y, False); L = []
    if getattr(s, 'GOLGE', None): h += ['tanı ışığı panelin altında: ' + r for r, (x, z, _, _) in y.items() if r[:2] == 'LD' and s.GOLGE[0] < x < s.GOLGE[2] and s.GOLGE[1] < z < s.GOLGE[3]]
    for r, (x, z, a, alt) in y.items():
        kutu, pad, par = s.geo(r, a, alt); L.append((r, alt, [(q[0] + x, q[1] + z, q[2] + x, q[3] + z) for q in par], [(x + p[1], z + p[2], p[3], p[4]) for p in pad if p[5]]))
        if alt and not any(p[5] for p in pad): h.append('arka yüzde SMD: ' + r)
        if not alt and r not in s.MODEL:
            for q in L[-1][2]:
                p = (.25, .25, s.EN - .25, s.BOY - .25) if r in s.DIK else (0, 0, s.EN, s.BOY)      # dik fişin gövdesi kart kenarına dayanabilir; çevre payı taşar
                m = U[dilim(max(q[0] + .05, p[0]), max(q[1] + .05, p[1]), min(q[2] - .05, p[2]), min(q[3] - .05, p[3]))]; e = .1 if r in s.DIK else s.yuk(r)
                if m.size and r != 'U1' and m.min() < e: h.append('yer ya da yükseklik: %s (%.2f mm, serbest %.1f)' % (r, e, m.min()))
    for r, alt, K, D in L:                                                    # ön yüz parçasının bacak ucu arka fişin altında (ya da tersi)
        for fis, ne, yuz, q, m in s.fis_alti():
            if alt != yuz and KUYRUK > m and any(q[0] < x + w / 2 and x - w / 2 < q[2] and q[1] < z + b / 2 and z - b / 2 < q[3] for x, z, w, b in D): h.append('%s bacağı %s fişinin altında (%s, %.2f mm)' % (r, fis, ne, m))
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


if __name__ == '__main__':
    s = kart(sys.argv[1]); n = int(sys.argv[2]) if len(sys.argv) > 2 else 3; kal = []
    if len(sys.argv) > 3:                                                     # bolge_yer.py F 3 R28,R30: eldeki yerleşimde yalnız bu parçaları yeniden yerleştir
        with open(os.path.join(BU, s.dosya + '_yerles.json')) as f: kal = [{r: tuple(v) for r, v in json.load(f)['yer'].items() if r not in sys.argv[3].split(',')}]
    print('sabitler:', '\n  '.join(denetle(s, dict(s.SABIT))) or 'temiz')
    if n:
        with ProcessPoolExecutor(3) as ex: S = sorted(ex.map(yerles, [(s.z, i, 7, *kal) for i in range(n)]), key=lambda q: q['puan'])
        for q in S: print('tohum %d: puan %d sığmayan %s %s' % (q['tohum'], q['puan'], q['kalan'], q['iz']))
        b = S[0]; print('denetim:', denetle(s, b['yer']) or 'TEMİZ')
        with open(os.path.join(BU, s.dosya + '_yerles.json'), 'w') as f: json.dump(b, f, ensure_ascii=False, indent=0)
