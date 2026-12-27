"""BEYİN KARTI parça listesi: değer → (üretici no, kılıf, USD ya da None, kaynak). Ortak parçalar ../bolge/parcalar.py'den. Fiyat 1 adet, okunduğu günkü; None = okunamadı. Hiçbiri sipariş edilmedi."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'bolge'))
from parcalar import PARCA as _B
DK = 'https://www.digikey.com/en/products/detail/'
PARCA = {
    'D42V55F5': ('Pololu 5571', 'Pololu 5571', 47.95, 'https://www.pololu.com/product/5571 ; 5 V ±%3, giriş 5–60 V; oda sıcaklığında ≈ 7,5–7,8 A (üretici grafiği)'),
    '2x20 uzun soket': ('Adafruit 2223', 'Pi 2x20', None, 'https://www.adafruit.com/product/2223 ; 8,5 mm gövde, 10 mm uç; pin akımı yayımlanmamış [?]'),
    'S2P-VH': ('S2P-VH(LF)(SN)', 'VH 1x2 yatık', .163, 'https://www.digikey.ca/en/products/detail/jst-sales-america-inc/S2P-VH/9924227 ; 10 A; karşısı VHR-2N'),
    '5A yuvalı': ('0154005.DRT', 'Nano2 yuva', None, 'https://au.element14.com/littelfuse/0154005-drt/fuse-smd-5a-omni-block-time-delay/dp/9943773 ; gecikmeli, elle değişir'),
    'AOD4185': ('AOD4185', 'TO-252', None, 'https://www.aosmd.com/products/mosfets/p-channel-mosfets-8v-60v/aod4185 ; −40 V, 20 mΩ @ 4,5 V; DigiKey 2353887'),
    'BZX84C12': ('BZX84-C12 (12 V)', 'SOT-23', None, '1 anot, 2 boş, 3 katot; bacak sırası sipariş öncesi bakılacak [?]'),
    'SMBJ18A': ('SMBJ18A', 'SMB', None, '18 V çalışma, 29,2 V kesme; çift yönlüsü https://www.digikey.ca/en/products/detail/littelfuse-inc/SMBJ18CA/285987'),
    '100u 35V': ('EEE-FK1V101XP', 'D6,3 SMD', None, 'https://www.digikey.ca/en/products/detail/panasonic-industry/EEE-FK1V101XP/765288'),
    'LM74700QDBVRQ1': ('LM74700QDBVRQ1', 'SOT-23-6', 1.05, 'https://www.ti.com/product/LM74700-Q1 ; LCSC C2941042'),
    'AO4430': ('AO4430', 'SOIC-8', None, 'https://www.aosmd.com/products/mosfets/low-voltage-mosfets-12v-30v/ao4430 ; 30 V, 7,5 mΩ @ 4,5 V; DigiKey 1855970'),
    'TLV1117LV33': ('TLV1117LV33DCYR', 'SOT-223', None, DK + 'texas-instruments/TLV1117LV33DCYR/2666508 ; giriş en çok 5,5 V'),
    'SN74AHCT125PWR': ('SN74AHCT125PWR', 'TSSOP-14', None, 'LCSC C36365; ANA KART ile aynı'),
    'SN74LVC1G123DCTR': ('SN74LVC1G123DCTR', 'SSOP-8', None, 'LCSC C123302; ANA KART ile aynı'),
    'BSS138': ('BSS138', 'SOT-23', None, 'LCSC C52895; ANA KART ile aynı'), 'AO3400A': ('AO3400A', 'SOT-23', None, 'LCSC C20917; ANA KART ile aynı'),
    'PTC 0,5 A 1206': ('MF-NSMF050-2', 'R1206', None, 'LCSC C75464'),
    '1A sigorta': ('0451001.MRL', '2410', None, DK + 'littelfuse-inc/0451001-MRL/700818'),
    '105314-1208': ('105314-1208', 'NF 2x4 yatık', None, 'DigiKey 6131620, siyah; karşısı 105308-1208'), '105314-2208': ('105314-2208', 'NF 2x4 yatık', None, 'Heilind, doğal renk; anahtarı farklı; karşısı 105308-2208'),
    'PTS810': ('PTS810 SJM 250 SMTR LFS', 'düğme', None, 'https://www.digikey.com/en/products/detail/c-k/Y97LT25B2DBFP/4176610 ; 4,2 × 3,2 × 2,5 mm, 160 gf'),
    'servo yatık 1x3': ('1×3 2,54 mm yatık erkek başlık', 'servo yatık', .1, 'genel; fiyat (T)'), 'lehim köprüsü': ('(ped)', 'köprü', 0, ''), 'servis 1x6': ('(delik)', 'delik 1x6', 0, 'başlık dizilmez'),
    '4u7 10V': ('X7R 4,7 µF', 'C0805', .1, 'genel; fiyat (T)'), '47k': ('kalın film 47k', 'R0603', .02, 'genel; fiyat (T)')}
for _d in ('ESP32-S3-MINI-1-N8', '10u 50V', '22u 10V', '100n', '100n 50V', '1u', '10u 16V', '10k', '100k', '100', '220', '330', '1k', '2k2', '4k7', 'LED yeşil', 'LED kırmızı'):
    _q = _B[_d]; _k = _q['kilif']; _k = ('LED' if _d[:3] == 'LED' else 'C' if _d[-1] == 'V' or _d in ('100n', '1u') else 'R') + _k if _k in ('0603', '0805') else _k; PARCA[_d] = (_q['no'], _k, _q['usd'], _q['kay'] or 'GRM; LCSC C77102')
