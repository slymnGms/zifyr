#!/usr/bin/env python3
"""Devredeki parçaların kart üstündeki başlangıç yeri: yerlesim/sonuc.json (60 × 99 mm, açık tabla, 0,8 mm) → KiCad koordinatı.

Büyük parçalar adıyla eşlenir. 0603/0805 gibi küçükler burada yer almaz: kart üretilirken bağlı oldukları bacağın dibine konur.
KiCad ekseni: x = X − 17, y = 371 − S (mm). S üstten bakınca YUKARI artar, KiCad'de y aşağı: çevrilmezse kart ayna görüntüsü olur.
Aracın önü çizimde altta. Dönüş: (x, y, en, boy, alt yüz mü)."""
import json, os, sys
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [BU, os.path.join(BU, '..', 'yerlesim')]
import guc_devre as G
import yerlesim as Y
ES = {'RS1': 'RS1', 'D1': 'D1', 'Q2A': 'Q21', 'Q2B': 'Q22', 'Q2C': 'Q23', 'Q2D': 'Q24', 'Q1A': 'Q11', 'Q1B': 'Q12', 'Q3A': 'Q31', 'Q3B': 'Q32', 'Q3C': 'Q33', 'D5': 'DV', 'D6': 'DC', 'L1': 'L1', 'F4': 'F4',
      'U1': 'U1', 'U2': 'U2', 'U3': 'U3', 'U4': 'U4', 'U5': 'U5', 'U6': 'U6', 'U7': 'U7', 'U8': 'U8', 'U9': 'U9', 'U10': 'U10', 'D2': 'D2', 'D3': 'D3', 'D4': 'ES1', 'D7': 'ES2', 'D8': 'QV3', 'PTC1': 'PTC1', 'K1': 'K1', 'J_ESC_SW': 'J_ESCSW',
      'Q5': 'Q5', 'Q6': 'Q6', 'Q8': 'Q8', 'Q7': 'QV1', 'Q15': 'QV2', 'Q9': 'QB1', 'Q10': 'QB2', 'Q11': 'QB3', 'Q12': 'QB4', 'Q13': 'QB5', 'Q14': 'QB6', 'Q16': 'Q16', 'QD1': 'QD1', 'QD2': 'QD2', 'QD3': 'QD3',
      'F_BP': 'FB1', 'F_B2': 'FB2', 'F_B1': 'FB3', 'F_BN': 'FB4', **{'TP%d' % i: 'TP%d' % i for i in range(1, 13)}}
KUCUK = ('0603', '0805')


def grup():
    """1210, 2512 ve yatık kondansatörler devrede numarayla durur; ağına bakıp yerleşimdeki adına bağlar."""
    say = {}; e = {}
    for r, q in G.P.items():
        n = set(q['bacak'].values()); k = q['kilif']
        ad = {('1210', 'P'): 'CP', ('1210', 'VBAT'): 'CV', ('1210', 'ESC_P'): 'CE', ('1210', 'V6S_IN'): 'CI', ('1210', 'V6_S'): 'CO', ('2512', 'OND_K'): 'RPD', ('D8x11.5-dik', 'ESC_P'): 'CB', ('D8x11.5-dik', 'V6_S'): 'CB3'}
        for (kk, nn), t in ad.items():
            if kk == k and nn in n:
                say[t] = say.get(t, 0) + 1; e[r] = t if t in ('CV', 'CB3') else '%s%d' % (t, say[t])
    return e


def yerler():
    r = next(q for q in json.load(open(os.path.join(BU, '..', 'yerlesim', 'sonuc.json'))) if (q['ek'], q['tabla'], q['ara']) == (4, 'acik', .8))
    kur = r['kur']; y = {}
    for ref, ad in {**ES, **grup()}.items():
        x, s, w, l, alt = kur[ad][:5]; y[ref] = (round(x - 17, 2), round(371 - s, 2), w, l, bool(alt))
    for ref, v in Y.SABIT.items():
        ek = r['ek'] if ref in ('F0', 'J_BAT') else 0; y[ref] = (round((v[0] + v[1]) / 2 - 17, 2), round(371 - (v[2] + v[3]) / 2 - ek, 2), round(v[1] - v[0], 2), round(v[3] - v[2], 2), False)
    return y


if __name__ == '__main__':
    y = yerler(); kalan = [r for r, q in G.P.items() if r not in y and q['kilif'] not in KUCUK]
    kullanilan = [*ES.values(), *grup().values()]
    assert len(kullanilan) == len(set(kullanilan)), 'aynı yer iki parçaya verildi'
    print('%d parçanın yeri belli, %d küçük parça bacağının dibine konacak' % (len(y), sum(q['kilif'] in KUCUK for q in G.P.values())))
    print('yeri olmayan:', kalan)
