#!/usr/bin/env python3
"""PI ŞERİDİ yerleşimi: kilif.json + ../serit_devre.py → serit_yerles.json.   python3 serit_yer.py [tohum sayısı]
KiCad ekseni: x = px (Pi 5'in microSD kenarından), y = 56,5 − py; üstten bakış. Kart L biçimli: başlık boyunca 65 × 13 mm bant, microSD ucunda 29,5 × 17 mm ayak.
Arama ve sınama ../../bolge/kicad/bolge_yer.py'nindir. Güç yolu elle konur; bütün parçalar üst yüzde, Pi'nin soketi altta."""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [BU, os.path.join(BU, '..')]; sys.path.append(os.path.join(BU, '..', '..', 'beyin', 'kicad'))
import importlib.util
BOLGE = os.path.join(BU, '..', '..', 'bolge', 'kicad'); sys.path.append(BOLGE)


def kopya(ad):
    """Bölge kartlarının betiğinin AYRI bir kopyası: ayarları değişince asıl modül ve testleri etkilenmez."""
    q = importlib.util.spec_from_file_location('serit_' + ad, os.path.join(BOLGE, ad + '.py')); m = importlib.util.module_from_spec(q); y = list(sys.path); q.loader.exec_module(m); sys.path[:] = y; return m


T = kopya('bolge_yer')
import serit_devre as D
from serit_parca import PARCA
T.BU = BU; T.KL = json.load(open(os.path.join(BU, 'kilif.json')))
T.YUK.update({'SOT-23-6': 1.45, '7343-31': 3.1, 'NF 2x3 yatık': 8.6, 'Pi 2x20': 2.0})      # Pi 2x20: üstte kesilmiş soket uçları (T)
VIDA = [(3.5, 4.0), (61.5, 4.0)]                                             # Pi 5'in başlık yanındaki iki deliği
J1 = (8.37, 5.27)                                                             # başlığın 1. pini
FAN = (46.9, 23.5, 10.5)                                                     # soğutucu fanının ağzı (px 46,9 py 33): bandın altında kalmaz
UX, UY = 21.4, 19.9                                                          # LM61480
# (rol, x, y, açı), yongaya göre. ZONE_F'deki blok; çıkış kondansatörleri bobinin üstünde değil iki yanında
BLOK = [('C1', -5.64, -1.5, 90), ('C2', -3.07, -1.55, 90), ('C3', 5.64, -1.5, 90), ('C4', 3.07, -1.55, 90), ('R1', -3.12, 1.6, 270), ('C10', -4.8, 2.4, 90), ('L1', 0, -8.15, 90),
        ('C5', -5.99, -11.05, 90), ('C6', -5.99, -6.3, 270), ('C7', 5.99, -11.05, 90), ('C8', 5.99, -6.3, 270), ('C9', -10.0, -3.1, 270), ('C12', -2.3, 4.75, 270), ('R3', -.72, 4.4, 270), ('R5', .86, 4.4, 270), ('R2', -1.5, 7.85, 90), ('R4', .1, 7.85, 90), ('C13', 1.7, 7.85, 270), ('C11', -4.0, 5.55, 270), ('R11', 2.44, 4.4, 270)]
yerles, YUK, PAY = T.yerles, T.YUK, T.PAY


def denetle(s, y): return [h for h in T.denetle(s, y) if not (h.startswith('yer ya da') and h.split()[4] in s.KENARDA)]       # fişin ağzı kart kenarına dayanır


class Serit(T.Kart):
    def __init__(s):
        s.z = 'S'; s.ad = 'PI ŞERİDİ'; s.dosya = 'serit'; s.G = D.KART; s.EN, s.BOY = float(D.EN), float(D.BOY); s.P = s.G.P; s._on = {}; s.VIDA = VIDA
        s.SABIT, s.BLOKLAR, s.YATIK, s.SAHIP, s.MODEL = {}, {}, {}, {}, {}; s.SINIR, s.DIK = [], []; s.BOS = [(9.3, 19.3, 14.0, 22.2), (28.5, 21, 30, 30)]; s.AKIM = D.AKIM; s.GUCLU = set(s.AKIM); s.ZEMIN = {'GND'}; s.AGIR = {'VCAP': 3, 'DG': 3}
        s.ANTEN = (D.AYAK - .35, D.BANT - .35, s.EN + 1, s.BOY + 1)          # L'nin boş köşesi: hiçbir katta bakır, parça yok (ad bölge betiklerinden)
        k = s.koy; k('J_PI', *J1, 0); k('K_BEYIN', 7.37, s.BOY - 12.88, 270); k('U1', UX, UY, 0); [k(r, UX + x, UY + y, a) for r, x, y, a in BLOK]; s.BLOKLAR['U1'] = dict(x=UX, y=UY, a=0)
        k('D1', 11.75, 26.0, 270); k('Q1', 10.6, 10.45, 90); k('U2', 5.25, 9.9, 90); k('CE1', 35.6, 9.75, 0); k('D2', 44.2, 9.75, 0); s.KENARDA = ['K_BEYIN']; s.MODEL = {'K_BEYIN': None}
        g, b = s.grup, s.bul; g('U2', *b('VCAP', 'V5_BUCK')); g('CE1', 'C15', 'C16'); g('J_PI', *b('PI_TX', 'KB_TX'), *b('KB_RX', 'PI_RX'), 'Q2', 'Q3'); g('Q2', *b('PI_RST', 'GND')); g('Q3', *b('PI_BOOT', 'GND')); g('LD1', *b('V5_PI', 'LD1_A'))

    def dis(s, k=1.5):
        E, B, a, b = s.EN, s.BOY, float(D.AYAK), D.BANT; return [(k, 0), (E - k, 0), (E, k), (E, b - k), (E - k, b), (a + 1, b), (a, b + 1), (a, B - k), (a - k, B), (k, B), (0, B - k), (0, k)]

    def kl(s, ref): return PARCA[s.P[ref]['deger']][1]


T.KARTLAR['S'] = s = Serit(); T.KENAR = {'LD1'}
def bir(i): return yerles(('S', i, 14))


if __name__ == '__main__':
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 24; print('elle konanlar:', '\n  '.join(denetle(s, {r: list(v) for r, v in s.SABIT.items()})) or 'temiz')
    with ProcessPoolExecutor(6) as p: S = sorted(p.map(bir, range(N)), key=lambda q: q['puan'])
    e = S[0]; print([(q['tohum'], q['puan'], len(q['kalan'])) for q in S[:8]]); print('sığmayan', e['kalan'], 'denetim', denetle(s, e['yer']) or 'temiz')
    with open(os.path.join(BU, 'serit_yerles.json'), 'w') as f: json.dump(e, f, ensure_ascii=False, indent=0)
    sys.exit(bool(e['kalan']))
