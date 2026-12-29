"""KAMERA KARTI parça listesi: değer → (üretici no, kılıf, USD ya da None, kaynak). Ortak parçalar ../bolge/parcalar.py ve ../serit/serit_parca.py'den.
Stok ve fiyat 28 Aralık 2026'da DigiKey'in arama sayfasından okundu (özet okuma: sipariş gününde yeniden bakılır). Hiçbiri sipariş edilmedi."""
import os, sys
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(BU, '..', 'bolge'), os.path.join(BU, '..', 'serit')]
from parcalar import PARCA as _B
from serit_parca import PARCA as _S
_G = 'genel; fiyat (T)'
PARCA = {
    'USB2514B': ('USB2514B-AEZC-TR', 'QFN-36', 2.49, 'DigiKey, stok 12.167; dört portlu USB 2.0 çoklayıcı. Eşi TUSB2514BRHHR (TI): bacak düzeni aynı, dört değer değişir (kamera-karti-sema.md 3)'),
    'AP64350': ('AP64350SP-13', 'SO-8EP', 1.79, 'Diodes DS41976; 3,8–40 V → 3,5 A, alttan lehimli, JEDEC 45 °C/W; DigiKey, stok 41.463. TI LMR33630 bacak bacağa eş DEĞİLDİR'),
    '5.6uH': ('SRP6060FA-5R6M', 'SRP6060FA', 1.67, 'Bourns; en çok 15,8 mΩ, doyma 10 A, 6,6 × 6,4 × 6,0 mm; DigiKey, stok 2.860'),
    'AP2171W': ('AP2171WG-7', 'SOT-23-5', .41, 'Diodes, DigiKey, stok 45.946; 1 A akım sınırlı anahtar, EN yüksekte açar. Eşi TPS2051CDBVR (28 Aralık’ta stok 0)'),
    'TPS2069D': ('TPS2069DDBVR', 'SOT-23-5', .72, 'TI; 1,5 A akım sınırlı, EN yüksekte açar, 85 °C’de en çok 106 mΩ. Yalnız ön kamerada (42 cm kablo). DigiKey, stok 2.917; yerine AP2171W aynen oturur ama düşüm 17 mV artar, %3 sınırı aşılır'),
    'AP2112K-3.3': ('AP2112K-3.3TRG1', 'SOT-23-5', None, 'Diodes; 1 VIN, 2 GND, 3 EN, 4 NC, 5 VOUT'),
    '24 MHz': ('24 MHz, 3,2 × 2,5 mm, CL 12 pF, ± 50 ppm ya da iyisi', 'XTAL 3225', .4, 'dört uçlu; 1 ve 3 kristal, 2 ve 4 toprak; markası siparişte seçilir (T)'),
    'GH-5 dik': ('BM05B-GHS-TBT', 'GH-5 dik', .40, 'JST GH 1,25 mm, kilitli, 1 A; DigiKey, stok 47.808. Karşısı GHR-05V-S + SSHL-002T-P0.2 (26–30 AWG)'),
    'GH-10 dik': ('BM10B-GHS-TBT', 'GH-10 dik', .70, 'JST GH 1,25 mm, kilitli, 1 A; fiyat (T), stok bakılmadı. Karşısı GHR-10V-S + SSHL-002T-P0.2'),
    'GH-15 dik': ('BM15B-GHS-TBT', 'GH-15 dik', .95, 'JST GH 1,25 mm, kilitli, 1 A; fiyat (T), stok bakılmadı. Karşısı GHR-15V-S + SSHL-002T-P0.2'),
    'MF 1x2 dik': ('43650-0215', 'MF 1x2 dik', .91, 'Molex Micro-Fit 3.0, kilitli; karşısı 43645-0200 + 43030. DigiKey, stok 43.726'),
    'BAT54 tek': ('BAT54-7-F', 'SOT-23', .04, 'Diodes, LCSC C106920; 1 anot, 3 katot'), 'SMBJ18A': _S['SMBJ18A'], 'SMBJ5.0A': _S['SMBJ5.0A'], 'USBLC6-2SC6': ('USBLC6-2SC6', 'SOT-23-6', .36, _B['USBLC6-2SC6']['kay']), 'LED yeşil': _S['LED yeşil'], '10u 50V': _S['10u 50V'],
}
for _d, _k in (('100n 50V', 'C0603'), ('22u 10V', 'C0805'), ('100n 0402', 'C0402')): _q = _B[_d]; PARCA[_d] = (_q['no'], _k, _q['usd'], _q['kay'] or _G)
for _d, _n, _k in (('1u 0402', 'X5R 1 µF 10 V', 'C0402'), ('15p 0402', 'C0G 15 pF 50 V', 'C0402'), ('47p 0402', 'C0G 47 pF 50 V', 'C0402'), ('3n3 0402', 'X7R 3,3 nF 50 V', 'C0402'), ('4u7 0603', 'X5R 4,7 µF 10 V', 'C0603'), ('10k 0402', 'kalın film 10k', 'R0402'), ('100k 0402', 'kalın film 100k', 'R0402'), ('1M 0402', 'kalın film 1M', 'R0402'), ('2k2 0402', 'kalın film 2k2', 'R0402'),
                   ('12k 1% 0402', 'kalın film 12k 1 %', 'R0402'), *((v + ' 1% 0402', 'kalın film %s 1 %%' % v, 'R0402') for v in ('118k', '21k5', '200k', '15k'))): PARCA[_d] = (_n, _k, .03, _G)
