#!/usr/bin/env python3
"""BEYİN KARTI yerleşimi: kilif.json + ../beyin_devre.py → beyin_yerles.json.   python3 beyin_yer.py [tohum sayısı]
KiCad ekseni: x = px (Pi 5'in microSD kenarından), y = 71 − py. Araç fişleri üst kenarda (y = 0), Pi'nin USB-C / HDMI kenarı altta.
Arama ve sınama ../../bolge/kicad/bolge_yer.py'nindir; burada ölçüler, elle konan parçalar ve fan deliği var. Bütün parçalar üst yüzde; Pi başlığının soketi kartın altındadır."""
import importlib.util, json, math, os, sys
from concurrent.futures import ProcessPoolExecutor
BU = os.path.dirname(os.path.abspath(__file__)); BOLGE = os.path.join(BU, '..', '..', 'bolge', 'kicad'); sys.path[:0] = [BU, os.path.join(BU, '..')]; sys.path.append(BOLGE)


def kopya(ad):
    """Bölge kartlarının betiğinin AYRI bir kopyası: ayarları değiştirilince asıl modül (ve onun testleri) etkilenmez."""
    q = importlib.util.spec_from_file_location('beyin_' + ad, os.path.join(BOLGE, ad + '.py')); m = importlib.util.module_from_spec(q); y = list(sys.path); q.loader.exec_module(m); sys.path[:] = y; return m


T = kopya('bolge_yer')
import beyin_devre as D
from beyin_parca import PARCA
T.BU = BU; T.KL = json.load(open(os.path.join(BU, 'kilif.json')))
T.YUK.update({'SOT-23-6': 1.45, 'SSOP-8': 1.3, 'SOT-223': 1.8, 'TO-252': 2.4, 'Nano2 yuva': 4.0, 'VH 1x2 yatık': 7.7, 'NF 2x4 yatık': 8.6, 'servo yatık': 2.6, 'Pololu 5571': 11.5, 'Pi 2x20': 3.5, 'köprü': .1, 'düğme': 2.5})
FAN = (46.9, 38.0, 12.5)                                                     # soğutucu fanının ağzı Ø 21 (px 46,9 py 33); kartta Ø 25 delik
VIDA = [(3.5, 67.5), (61.5, 67.5), (3.5, 18.5), (61.5, 18.5)]               # Pi 5'in dört deliği
J1 = (8.37, 19.77)                                                            # başlığın 1. pini
yerles, YUK, PAY = T.yerles, T.YUK, T.PAY


def denetle(s, y): return [h for h in T.denetle(s, y) if not (h.startswith('yer ya da') and h.split()[4] in s.KENARDA)]       # kenardaki fişler ve anten kart kenarına dayanır


class Beyin(T.Kart):
    def __init__(s):
        s.z = 'B'; s.ad = 'BEYİN KARTI'; s.dosya = 'beyin'; s.G = D.KART; s.EN, s.BOY = float(D.EN), float(D.BOY); s.P = s.G.P; s._on = {}; s.VIDA = VIDA
        s.SABIT, s.BLOKLAR, s.YATIK, s.SAHIP, s.MODEL = {}, {}, {}, {}, {}; s.SINIR, s.DIK = [], []; s.AKIM = D.AKIM; s.GUCLU = {n for n, a in s.AKIM.items() if a >= .4}; s.ZEMIN = {'GND', 'V3'}; s.AGIR = {'EN': 2, 'WD_RC': 3, 'WD_C': 3, 'VCAP': 3, 'QG': 2, 'DG': 3}
        k = s.koy; s.fan = FAN
        x = .4
        for r in ('J_PIL', 'F1', 'Q1', 'J_ESC', 'J_YON', 'J_LAMBA', 'J_EK'):    # üst kenar, soldan sağa; ağızlar kart kenarında
            a = 180 if r == 'J_PIL' else 90; g = T._kutu(T.KL[s.kl(r)]['kutu'], a, 0); b = T.KL[s.kl(r)]['govde']; b = T._kutu(b, a, 0) if b else (0, g[1] - .5, 0, 0)
            k(r, x - g[0], -b[1], a); x += g[2] - g[0] + {'Q1': .3, 'J_YON': .3}.get(r, .1)
        s.ust = x; s.MODEL = {r: None for r in ('F1', 'J_PIL', 'J_ESC', 'J_YON', 'J_LAMBA', 'J_EK')}
        k('J_PI', *J1, 0); k('U1', 14.0, 41.9, 0); k('Q2', 10.6, 24.95, 90); k('U2', 16.6, 24.4, 90); k('U4', 35.0, 60.75, 180); s.ANTEN = (26.5, 65.95, 43.5, 71)
        k('K_RST', 62.3, 45.5, 90); k('K_BOOT', 62.3, 52.8, 90); k('LD2', 62.4, 57.0, 0)
        v = s.bul('VIN', 'GND'); C1, C2 = [r for r in v if s.P[r]['deger'] == '10u 50V']; k('D2', 29.35, 41.45, 270); k(C1, 30.2, 35.6, 0); k(C2, 30.2, 47.7, 0); k(next(r for r in v if s.P[r]['deger'] == '100n 50V'), 33.0, 40.3, 270)      # düşürücü girişinin dibi
        s.IMZA = (46.6, 58.2, 64.2, 64.6); s.AD = {'RST': (59.2, 45.5, 90), 'BOOT': (59.2, 52.8, 90), 'DURDU': (57.0, 57.0, 0)}; s.ADK = [(58.4, 43.4, 60, 47.6), (58.4, 50.2, 60, 55.4), (53.8, 56.2, 60.2, 57.8)]; s.BOS = [s.IMZA, *s.ADK, (22.2, 11, 38.6, 12.9), (26.9, 27, 36, 33.7), (20.5, 21, 34, 27.0), (6, 21, 14.6, 28.8), (14.5, 12.0, 21.5, 16.2)]       # güç yolları: parça konmaz
        k('J_SERVIS', 44.65, 69.3, 0); s.KENARDA = ['J_PIL', 'J_ESC', 'J_YON', 'J_LAMBA', 'J_EK', 'U4']
        g = s.grup; b = s.bul; g('U2', *b('VCAP', 'V5_BUCK')); g('Q2', *b('V5_BUCK', 'GND')); g('D2', *b('VIN', 'GND')); g('U1', 'D2'); g('Q1', 'D1', *b('QG', 'GND')); g('J_PI', *b('PI_TX', 'RXD0'), 'Q3', 'Q4')
        g('Q3', *b('PI_RST', 'GND')); g('Q4', *b('PI_BOOT', 'GND')); g('U4', *b('V3', 'EN'), *b('EN', 'GND'), *b('V3', 'IO0'), *b('CAN_RX', 'V3'), *b('RXD0', 'V3'), *b('TXD0', 'PI_RX')); C = b('V3', 'GND'); c = [r for r in C if s.P[r]['deger'] == '100n']
        g('U4', c[0], [r for r in C if s.P[r]['deger'] == '22u 10V'][1]); g('U5', c[1], *b('WD_RC', 'V3'), *b('WD_C', 'WD_RC')); v = b('V5_PI', 'GND'); g('U6', *[r for r in v if s.P[r]['deger'] == '100n']); g('U3', *[r for r in v if s.P[r]['deger'] == '1u'], [r for r in C if s.P[r]['deger'] == '22u 10V'][0]); g('Q2', *[r for r in v if s.P[r]['deger'] == '22u 10V'])
        g('PTC1', *b('V5_EK', 'GND')); g('J_EK', 'PTC1'); g('LD1', *b('V5_PI', 'LD1_A')); g('LD2', *b('V3', 'LD2_A')); g('J_ESC', 'F2'); g('F2', 'JP1')
        for i, a in enumerate(D.ISIK): g('Q%d' % (6 + i), *b('L_%s_IO' % a, 'L_%s_G' % a), *b('L_%s_G' % a, 'GND'))

    def kl(s, ref): return PARCA[s.P[ref]['deger']][1]


T.KARTLAR['B'] = s = Beyin(); _eski = T.yukseklik


def yukseklik(s, yer_, bos=True):
    U = _eski(s, yer_, bos); np = T.np; ny, nx = U.shape; yy, xx = np.mgrid[0:ny, 0:nx] * T.H + T.H / 2; U[np.hypot(xx - FAN[0], yy - FAN[1]) < FAN[2] + .45] = -1; return U


T.yukseklik = yukseklik; T.KENAR = {'LD1', 'LD2'}
def bir(i): return yerles(('B', i, 14))


if __name__ == '__main__':
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 24; print('üst kenar dolu: %.1f / %.0f mm' % (s.ust, s.EN)); h = [q for q in denetle(s, {r: list(v) for r, v in s.SABIT.items()})]; print('elle konanlar:', h or 'temiz')
    with ProcessPoolExecutor(6) as p: S = sorted(p.map(bir, range(N)), key=lambda q: q['puan'])
    e = S[0]; print([(q['tohum'], q['puan'], len(q['kalan'])) for q in S[:8]]); print('sığmayan', e['kalan'], 'denetim', denetle(s, e['yer']) or 'temiz')
    with open(os.path.join(BU, 'beyin_yerles.json'), 'w') as f: json.dump(e, f, ensure_ascii=False, indent=0)
    sys.exit(bool(e['kalan']))
