#!/usr/bin/env python3
"""KAMERA KARTI yerleşimi: kilif.json + ../kamera_devre.py → kamera_yerles.json.   python3 kamera_yer.py [tohum sayısı]
KiCad ekseni: üstten bakış, x aracın sağ yanından soluna, y arkadan (Pi tarafı) öne. Bütün parçalar üst yüzde, fişler dik.
Arama ve sınama ../../bolge/kicad/bolge_yer.py'nindir. Fişler, çoklayıcı ve düşürücü elle konur."""
import importlib.util, json, os, sys
from concurrent.futures import ProcessPoolExecutor
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [BU, os.path.join(BU, '..')]
BOLGE = os.path.join(BU, '..', '..', 'bolge', 'kicad'); sys.path.append(BOLGE)


def kopya(ad):
    """Bölge kartlarının betiğinin AYRI bir kopyası: ayarları değişince asıl modül ve testleri etkilenmez."""
    q = importlib.util.spec_from_file_location('kamera_' + ad, os.path.join(BOLGE, ad + '.py')); m = importlib.util.module_from_spec(q); y = list(sys.path); q.loader.exec_module(m); sys.path[:] = y; return m


T = kopya('bolge_yer')
import kamera_devre as D
from kamera_parca import PARCA
T.BU = BU; T.KL = json.load(open(os.path.join(BU, 'kilif.json')))
T.YUK.update({'R0402': .4, 'C0402': .55, 'SOT-23-5': 1.45, 'SOT-23-6': 1.45, 'QFN-36': 1.0, 'SRP6060FA': 6.0, 'SO-8EP': 1.7, 'XTAL 3225': .9, 'GH-5 dik': 4.3, 'GH-10 dik': 4.3, 'GH-15 dik': 4.3, 'MF 1x2 dik': 9.9})      # fişler ve kristal (T)
VIDA = [(2.3, 2.3), (50.7, 2.3), (2.0, 19.0), (51.0, 19.0)]                   # M2, başı Ø 3,8; fişler ön kenarda sıra sıra durduğundan öndeki ikisi geride
HX, HY = 16.3, 10.9                                                          # çoklayıcı
FX = {'ON': 6.0, 'SAG': 12.25, 'SOL': 18.5, 'ARKA': 32.4}; FY = 25.5           # kamera uçlarının orta bacağı; ön, sağ ve sol ortak fişte (J_KAM), adım 6,25
EX = {'ON': 5.775, 'SAG': 11.625, 'SOL': 17.35, 'ARKA': 31.775}               # ESD’lerin ortası
PIX = 12.85                                                                  # J_PI
ESD_Y = 19.7
yerles = T.yerles


def denetle(s, y):
    """Ortak denetim; elle konan kenar parçalarında (KENARDA) kart kenarına 0,1 mm, vida başına (r 1,9) 0,1 mm yeter."""
    h = [q for q in T.denetle(s, y) if not (q.startswith('yer ya da') and q.split()[4] in s.KENARDA)]
    for r in s.KENARDA:
        x, z, a, alt = y[r]; k = s.geo(r, a, alt)[0]; k = (x + k[0], z + k[1], x + k[2], z + k[3])
        if k[0] < 0 or k[1] < 0 or k[2] > s.EN or k[3] > s.BOY: h.append('karttan taşıyor: ' + r)
        h += ['vida başına değiyor: ' + r for vx, vy in s.VIDA if ((max(k[0] - vx, vx - k[2], 0)) ** 2 + max(k[1] - vy, vy - k[3], 0) ** 2) ** .5 < 2.0]
    return h


class Kamera(T.Kart):
    def __init__(s):
        s.z = 'K'; s.ad = 'KAMERA KARTI'; s.dosya = 'kamera'; s.G = D.KART; s.EN, s.BOY = float(D.EN), float(D.BOY); s.P = s.G.P; s._on = {}; s.VIDA = VIDA; s.ANTEN = (-9, -9, -8, -8)
        s.SABIT, s.BLOKLAR, s.YATIK, s.SAHIP, s.MODEL = {}, {}, {}, {}, {}; s.SINIR, s.DIK = [], []; s.AKIM = {**D.AKIM, 'V5_SAG': 1., 'V5_SOL': 1., 'V5_ARKA': 1.}; s.GUCLU = {n for n, a in s.AKIM.items() if a >= .4}; s.ZEMIN = {'GND', 'V33', 'V5_KAM'}
        s.AGIR = {'XI': 4, 'XO': 4, 'FB': 4, 'COMP': 4, 'COMP_R': 3, 'RT': 3, 'PLLFILT': 3, 'CRFILT': 3, 'RBIAS': 3, **{'V5_' + a: 5 if a in ('SAG', 'SOL') else 3 for a in D.KAMERA}}
        # Kameraların 5 V'u 0,5 A taşır; yolları uzun olduğu için 1 A'lik ende çizilir: düşüm 10 mV'un altında kalsın
        # USB çiftlerinin yolu: parça konmaz
        s.BOS = [(0, 0, 5.4, 5.6), (19.8, 6.9, 21.1, 12.9), (10.4, 6.3, 12.8, 10.7), (24.0, 22.2, 27.0, 28.9), (2.6, 6.3, 9.0, 7.5), (2.2, 6.3, 4.1, 15.2), (2.6, 14.6, 5.4, 17.2), (4.3, 15.9, 7.1, 18), (10.2, 14.75, 15.2, 16.0), (10.2, 14.75, 13.1, 18), (15.0, 14.7, 18.8, 18), (16.6, 16.1, 33.2, 17.4), (30.4, 16.1, 33.2, 18), (43.3, 21.8, 45.2, 23.2), (15.0, 21.4, 16.1, 22.7), (9.2, 21.5, 10.2, 22.7), (3.3, 21.8, 4.2, 22.7), (20.7, 21.4, 22.3, 22.5)]
        k = s.koy; k('J_PI', PIX, 3.5, 0); k('J_GUC', 25.4, 3.1, 0); k('U1', HX, HY, 90); k('J_KAM', FX['SAG'], FY, 180); k('J_ARKA', FX['ARKA'], FY, 180)
        for ad, (fis, port, u, d) in D.KAMERA.items(): k(d, EX[ad], ESD_Y, 90)
        k('U7', 22.6, 19.7, 90); k('C29', 20.3, 19.04, 270); k('C24', 26.15, 21.08, 0)                                               # 5 V'u altındaki şeritle ortak fişin öbür ucuna gider (kamera_bakir)
        for u, c, (x, y, a, cx, cy, ca) in zip(('U6', 'U5', 'U4'), ('C28', 'C27', 'C26'), ((40.145, 20.795, 0, 42.8, 20.9, 270), (40.145, 24.545, 0, 42.8, 24.3, 270), (44.295, 17.82, 90, 43.83, 15.21, 0))): k(u, x, y, a); k(c, cx, cy, ca)      # anahtar ve girişindeki 1 µF, 1,6 mm içinde
        k('C21', 45.3, 21.1, 0); k('C22', 39.8, 27.4, 0)                      # çıkış kondansatörleri, planlanan 5 V alanlarının içinde
        k('U2', 30.4, 11.28, 0); k('C1', 24.95, 10.9, 270); k('C2', 26.9, 7.74, 0); k('C3', 29.96, 7.74, 0); k('L1', 37.9, 11.5, 0); k('D1', 34.6, 3.75, 90); k('D2', 45.2, 11.0, 90)
        for r, x in (('C4', 36.95), ('C5', 39.0), ('C6', 41.05)): k(r, x, 17.0, 270)
        # çoklayıcının süzgeçleri, kristali ve düşürücünün geri beslemesi: hepsi bacağının dibinde
        for r, x, y, a in (('C16', 22.18, 10.9, 0), ('C10', 22.18, 9.8, 0), ('C11', 20.45, 13.9, 270), ('C17', 11.65, 12.1, 180), ('R4', 11.65, 13.15, 180), ('C12', 11.65, 14.2, 180), ('Y1', 7.4, 12.5, 90), ('R10', 9.75, 11.3, 90), ('C19', 9.75, 13.6, 270), ('C20', 5.0, 11.4, 270),
                           ('R9', 18.9, 15.1, 180), ('R1', 33.85, 15.02, 90), ('R2', 32.81, 15.02, 90), ('R19', 31.77, 15.02, 270), ('C7', 30.73, 15.02, 90), ('C25', 29.69, 15.02, 90), ('R18', 28.3, 15.02, 90)): k(r, x, y, a)
        s.KENARDA = ['J_PI', 'J_KAM', 'J_ARKA', 'J_GUC', 'D1', 'D3', 'D6', 'C12', 'R9']
        g, b = s.grup, s.bul; g('U2', 'R1', 'R2', 'C7', 'R18', 'R19', 'C25'); g('U3', 'C8', 'C9'); g('U1', 'U3'); [g(q['not_'][:2], r) for r, q in s.P.items() if 'girişinin dibinde' in q['not_']]; g('U1', 'D7'); g('LD1', 'R3'); g('U1', *['C%d' % i for i in range(10, 19)], 'R4', 'R5', 'R6', 'R7', 'R8', 'R9', 'R11', 'R12', 'Y1'); g('Y1', 'C19', 'C20', 'R10')
        for ad, (fis, port, u, d) in D.KAMERA.items(): g(d, u); g(u, *b('V5_' + ad, 'GND'), *(b('PWR%d' % port, 'GND') if port else b('EN_ON', 'GND')))

    def dis(s, k=1.0): return super().dis(k)

    def kl(s, ref): return PARCA[s.P[ref]['deger']][1]


T.KARTLAR['K'] = s = Kamera(); T.KENAR = set()
GIRIS = {r: q['not_'][:2] for r, q in s.P.items() if 'girişinin dibinde' in q['not_']}      # anahtarların giriş kondansatörü


def ped(y, r, ag): return [(q[1] + y[r][0], q[2] + y[r][1]) for q in s.geo(r, y[r][2], y[r][3])[1] if q[0] == ag]
def uzak(y, r): return min(((a - c) ** 2 + (b - d) ** 2) ** .5 for a, b in ped(y, r, 'V5_KAM') for c, d in ped(y, GIRIS[r], 'V5_KAM'))


def bir(i):
    """Arama + giriş kondansatörlerini anahtarın 5. bacağına en yakın boş yere çekme (0,25 mm adım)."""
    e = yerles(('K', i, 14)); y = e['yer']
    if e['kalan']: return e
    for r in GIRIS:
        px, py = ped(y, GIRIS[r], 'V5_KAM')[0]; en, iyi = uzak(y, r), list(y[r]); aday = []
        for i_ in range(-16, 17):
            for j_ in range(-16, 17):
                for a in (0, 90, 180, 270):
                    y[r] = [round(px + i_ * .25, 3), round(py + j_ * .25, 3), a, 0]; u = uzak(y, r)
                    if u < en: aday.append((u, y[r]))
        y[r] = iyi
        for u, v in sorted(aday):
            y[r] = v; k = s.geo(r, v[2], 0)[0]; k = (v[0] + k[0], v[1] + k[1], v[0] + k[2], v[1] + k[3])
            if k[0] < .3 or k[1] < .3 or k[2] > s.EN - .3 or k[3] > s.BOY - .3 or any(k[0] < b[2] and b[0] < k[2] and k[1] < b[3] and b[1] < k[3] for b in s.BOS): continue
            if not denetle(s, y): break
        else: y[r] = iyi
    e['puan'] += 25 * sum(max(0, uzak(y, r) - 1.5) for r in GIRIS); return e


if __name__ == '__main__':
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 24; print('elle konanlar:', '\n  '.join(denetle(s, {r: list(v) for r, v in s.SABIT.items()})) or 'temiz')
    with ProcessPoolExecutor(6) as p: S = sorted(p.map(bir, range(N)), key=lambda q: q['puan'])
    e = S[0]; print([(q['tohum'], q['puan'], len(q['kalan'])) for q in S[:8]]); print('sığmayan', e['kalan'], 'denetim', denetle(s, e['yer']) or 'temiz', {r: round(uzak(e['yer'], r), 1) for r in GIRIS})
    with open(os.path.join(BU, 'kamera_yerles.json'), 'w') as f: json.dump(e, f, ensure_ascii=False, indent=0)
    sys.exit(bool(e['kalan']))
