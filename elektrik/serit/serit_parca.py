"""PI ŞERİDİ parça listesi: değer → (üretici no, kılıf, USD ya da None, kaynak). Ortak parçalar ../bolge/parcalar.py ve ../beyin/beyin_parca.py'den. Fiyat 1 adet, okunduğu günkü; None = okunamadı. Hiçbiri sipariş edilmedi."""
import os, sys
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(BU, '..', 'bolge'), os.path.join(BU, '..', 'beyin')]
from parcalar import PARCA as _B
from beyin_parca import PARCA as _Y
PARCA = {
    '2x20 soket 16 mm': ('2×20 yığma soketi, kart arası 16 mm', 'Pi 2x20', None, 'Raspberry Pi M.2 HAT+ kutusundan çıkan tür; ayrı satılanın üreticisi, numarası ve pin akımı bilinmiyor [?]'),
    'NF 2x3 yatık': ('105314-1206', 'NF 2x3 yatık', None, 'siyah; DigiKey 6131619, 0,38 µm altın; karşısı 105308-1206'),
    'SMBJ18A': _Y['SMBJ18A'],
    'SMBJ5.0A': ('SMBJ5.0A', 'SMB', None, '5,0 V çalışma, en az 6,4 V’ta iletir, 9,2 V kesme; tek yönlü'),
    '150u 6V3': ('T520D157M006ATE025', '7343-31', None, 'https://www.digikey.cn/en/products/detail/kemet/T520D157M006ATE025/818895 ; polimer tantal, 25 mΩ, dalga akımı 0,7 A (tek kaynak: datasheets.com)'),
}
for _d in ('LM74700QDBVRQ1', 'AO4430', 'BSS138'): PARCA[_d] = _Y[_d]
for _d in ('LM61480RPHR', 'XAL7070-472MEC', '10u 50V', '470n 50V', '22u 25V', '100n 50V', '22u 10V', '100n', '1u', '15p', '0', '1k', '2k2', '100k', '100k 1%', '24k3 1%', '4k99 1%', '40k2 1%', 'LED yeşil'):
    _q = _B[_d]; _k = _q['kilif']; _k = ('LED' if _d[:3] == 'LED' else 'C' if _d[-1] == 'V' or _d in ('100n', '1u', '15p') else 'R') + _k if _k in ('0603', '0805') else _k; PARCA[_d] = (_q['no'], _k, _q['usd'], _q['kay'] or 'genel')
