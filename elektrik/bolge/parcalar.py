"""Parça listesi: değer → üretici numarası, kılıf, yaklaşık birim fiyat (USD, 1 adet, 2026-12-23), kaynak. None / '[?]' = bulunamadı ya da seçilmedi."""
# kılıf: (en, boy mm, delikli mi); avlu payı dahil kaba değer (T)
KILIF = {'0402': (1.9, 1.0, 0), '0603': (3.0, 1.5, 0), '0805': (3.5, 2.0, 0), '1206': (4.6, 2.3, 0), '1210': (4.6, 3.2, 0), '1812': (6.0, 4.0, 0), '2410': (7.5, 3.6, 0), 'SMB': (6.8, 4.4, 0), 'SOT-23': (3.6, 3.4, 0), 'SOT-23-6': (3.6, 3.4, 0),
         'SOIC-8': (7.0, 5.5, 0), 'TSSOP-14': (7.0, 5.6, 0), 'WSON-8 2x2': (3, 3, 0), 'WSON-6 2x2': (2.6, 2.6, 0), 'VQFN-HR-16': (5.0, 4.6, 0), 'XAL7070': (8.5, 8.2, 0), '4x4 bobin': (4.6, 4.6, 0), 'D8 SMD': (9.6, 9.0, 0), 'D6,3 SMD': (7.6, 7.0, 0), 'D10 SMD': (11.6, 11, 0),
         'ESP32-S3-MINI-1': (16.4, 21.5, 0), 'WQFN-20': (4.6, 4.6, 0), 'UFQFPN-20': (3.6, 3.6, 0), 'DFN-4': (2.2, 2.2, 0), '2020': (2.8, 2.6, 0), 'UTR Ø14,4': (0, 0, 0), 'ped': (5, 2, 0), 'ped-mini': (4, 1.2, 0), 'manyetik': (36, 8, 1), 'NF 1x8Y': (22.4, 12.6, 1), 'ped-küçük': (4.1, 1.5, 0), 'USB-C': (10, 8.5, 1),
         'delik 1x6': (15.5, 2.6, 1), 'MF 2x4': (14, 10.5, 1), 'NF 1x2': (6.5, 6.2, 1), 'NF 1x3': (9, 6.2, 1), 'NF 1x4': (11.5, 6.2, 1), 'NF 2x2': (6.5, 8.6, 1), 'NF 1x4Y': (11.5, 10.7, 1), 'NF 1x5': (14, 6.2, 1), 'NF 1x7': (19, 6.2, 1), 'NF 1x8': (21.5, 6.2, 1), 'NF 2x3': (9, 8.6, 1), 'NF 2x4': (11.5, 8.6, 1), 'XH-3': (9.9, 5.8, 1), 'XH-3Y': (9.9, 11.6, 1), 'XH-4Y': (12.4, 11.6, 1), 'SSW 2x6': (15.8, 5.2, 1), 'TSW 2x6': (15.8, 5.2, 1), 'NF 1x5Y': (13.5, 11.5, 1), 'NF 2x3Y': (8.5, 13.8, 1), 'NF 2x4Y': (11.0, 13.8, 1), 'MF 2x4Y': (16.2, 13.0, 1), 'XH-4': (12.4, 5.8, 1),
         'PH-2': (5.9, 4.5, 1), 'PH-3': (7.9, 4.5, 1), 'PH-4': (9.9, 4.5, 1), 'PH-6': (13.9, 4.5, 1), 'Pin 1x3': (7.6, 2.6, 1), 'OLED': (38, 12, 0), 'düğme': (13, 13, 1)}
PARCA = {}


def e(deger, no, kilif, usd=None, kay='', **k): PARCA[deger] = dict(no=no, kilif=kilif, usd=usd, kay=kay, **k)


# yongalar
e('ESP32-S3-MINI-1-N8', 'ESP32-S3-MINI-1-N8', 'ESP32-S3-MINI-1', 5.43, 'DigiKey 15295890', bacak=65)
e('SN65HVD230DR', 'SN65HVD230DR', 'SOIC-8', 2.18, 'DigiKey 404367 (bölge sitesi)', bacak=8)
e('SN74AHCT125PWR', 'SN74AHCT125PWR', 'TSSOP-14', None, '', bacak=14)
e('LM61480RPHR', 'LM61480RPHR', 'VQFN-HR-16', 5.08, 'DigiKey 15853851', bacak=16); e('LM61495RPHR', 'LM61495RPHR', 'VQFN-HR-16', 5.83, 'DigiKey 15853821', bacak=16)
e('LM62460RPHR', 'LM62460RPHR', 'VQFN-HR-16', None, 'DigiKey UK 15853869: £3,67', bacak=16); e('TPS62162DSGR', 'TPS62162DSGR', 'WSON-8 2x2', 1.57, 'DigiKey 2833447', bacak=9)
e('TUSS4470TRTJR', 'TUSS4470TRTJR', 'WQFN-20', 3.62, 'alisveris-listesi.md', bacak=21); e('STM32C011F6U6TR', 'STM32C011F6U6TR', 'UFQFPN-20', 1.63, 'LCSC; DigiKey 17075954', bacak=20)
e('TPS70933DRVR', 'TPS70933DRVR', 'WSON-6 2x2', None, '', bacak=7); e('SHT40-AD1B-R2', 'SHT40-AD1B-R2', 'DFN-4', 1.97, 'Future; bacak sırası LCSC sembolünden, veri sayfasından bakılacak [?]', bacak=4); e('USBLC6-2SC6', 'USBLC6-2SC6', 'SOT-23-6', .36, 'DigiKey 1040559', bacak=6)
e('WS2812B-2020', 'WS2812B-2020', '2020', None, 'bacak sırası: Worldsemi V6 V1.2', bacak=4); e('UTR-1440K-TT-R', 'UTR-1440K-TT-R', 'UTR Ø14,4', 9.37, 'alisveris-listesi.md', bacak=2)
# koruma, sigorta, bobin
e('PESD2CAN', 'PESD2CAN,215', 'SOT-23', .20, 'Farnell 1510712 (£0,154 / 100); bacak sırası veri sayfasından bakılacak [?]'); e('BAT54', 'BAT54 (SOT-23, tekli)', 'SOT-23', None, ''); e('SMBJ16A', 'SMBJ16A', 'SMB', None, 'GÜÇ KARTI ile aynı'); e('0451002.MRL', '0451002.MRL', '2410', None, 'GÜÇ KARTI’ndaki 0451 serisi, 2 A')
e('MF-MSMF050-2', 'MF-MSMF050-2', '1812', None, 'DigiKey 662816 (0,5 A tutma, 15 V); fiyat okunamadı'); e('PTC 0,5 A 1206', 'MF-NSMF050-2', '1206', None, 'Bourns, LCSC C75464; 0,5 A tutma, 1 A atma, 13,2 V; 60 °C’de ≈ 0,35 A tutar'); e('XAL7070-472MEC', 'XAL7070-472MEC', 'XAL7070', 4.06, 'Mouser / DigiKey'); e('XAL7070-332MEC', 'XAL7070-332MEC', 'XAL7070', None, 'Coilcraft')
e('2u2 bobin', 'XFL4020-222MEC', '4x4 bobin', .91, 'Coilcraft; 2,2 µH, 23,5 mΩ, doyma 3,1 A (−%10); fiyat Octopart arama alıntısı'); e('ABNTC-0603-103J-3950F-T', 'ABNTC-0603-103J-3950F-T', '0603', .33, 'DigiKey 4211351')
# kondansatör
e('22u 25V', 'GRM32ER71E226KE15L', '1210', .65, 'DigiKey (€0,65)'); e('10u 50V', 'GRM32ER71H106KA12L', '1210'); e('220u 16V', 'EEE-FK1E221P', 'D8 SMD', .85, 'Panasonic FK 25 V, Ø 8 × 10,2, 0,16 Ω, 600 mA; DigiKey 765969 (arama alıntısı). 16 V’luk EEE-FK1C221P Ø 8 × 6,2’dir, kartın pedine uymaz'); e('220u 16V D6,3', 'EEE-FK1C221XP', 'D6,3 SMD', .9, 'Panasonic FK, Ø 6,3 × 7,7, 0,34 Ω, 280 mA; DigiKey 766164 (1,22 CAD)'); e('470u 16V', 'EEE-FK1E471P', 'D10 SMD', None, 'Panasonic FK 25 V, Ø 10 × 10,2, 0,08 Ω, 850 mA; 16 V’luk EEE-FK1C471P Ø 8’dir, kartın pedine uymaz')
_G = 'genel; fiyat (T)'
for d, kl in (('100n', '0603'), ('100n 50V', '0603'), ('470n 50V', '0603'), ('1u', '0603'), ('1u 25V', '0603'), ('15p', '0603'), ('10n', '0402'), ('15n', '0402'), ('330p 50V', '0402'), ('2u2 10V', '0603'), ('2u2 25V', '0603'), ('10u 16V', '0805'), ('22u 10V', '0805')):
    e(d, 'X7R / C0G ' + d, kl, .05 if kl != '0805' else .15, _G)
for d in '0 10 22 100 150 220 330 1k 2k2 4k7 5k1 10k 100k'.split() + ['10k 1%', '100k 1%', '24k3 1%', '20k 1%', '4k99 1%', '40k2 1%']: e(d, 'kalın film ' + d, '0603', .02, _G)
for d, no, usd, n in (('yeşil', 'APTD1608LCGCK', None, 'LCSC C5342733; 570 nm, 1,9 V, 8 mcd / 2 mA'), ('sarı', 'APTD1608LSYCK/J3-PF', None, 'DigiKey 5177506; 590 nm, 1,85 V, 55 mcd / 2 mA'), ('kırmızı', 'APTD1608LSURCK', .31, 'DigiKey 7043092; 630 nm, 1,75 V, 110 mcd / 2 mA')): e('LED ' + d, no, '0603', usd, 'Kingbright, ' + n)
e('120', 'kalın film 120 Ω 1 % 1/4 W', '1206', .03, _G); e('200 1/4W', '200 Ω, darbe dayanımlı 0805 [?]', '0805')
# fişler (fis = netlist aile adı)
e('43045-0812', '43045-0812', 'MF 2x4', 1.0, 'dağıtıcılarda ≈ 0,76–1,3', fis='microfit_2x4'); e('NF 1x8', '105309-1208', 'NF 1x8', None, 'numara doğrulandı', fis='nanofit_1');
e('NF 1x5', '105309-1205', 'NF 1x5', None, 'RS 066-5831; kaplama doğrulanmadı', fis='nanofit_1'); e('NF 1x7', '105309-1207', 'NF 1x7', None, 'Heilind, Molex sayfası', fis='nanofit_1')
e('NF 2x3 L', '105310-1206', 'NF 2x3', None, 'siyah, doğrulandı', fis='nanofit_2'); e('NF 2x3 R', '105310-2206', 'NF 2x3', None, 'doğal, doğrulandı', fis='nanofit_2'); e('NF 2x4 L', '105310-1208', 'NF 2x4', None, 'netlist.json', fis='nanofit_2'); e('NF 2x4 L yatık', '105314-1208', 'NF 2x4Y', None, 'yatık (90°), siyah; DigiKey 6131620, 0,38 µm altın', fis='nanofit_2'); e('NF 2x4 R', '105310-2208', 'NF 2x4', None, 'doğal; Heilind', fis='nanofit_2')
# ZONE_R kartı araçta DİK durur, iki yanında ≈ 14–16 mm var: kart kenarına ve öbür yüze bakan fişler yatık (90°) gövdelidir
e('43045-0800', '43045-0800', 'MF 2x4Y', None, 'yatık; KiCad kılıfı aynı numara', fis='microfit_2x4'); e('NF 1x5 yatık', '105313-1205', 'NF 1x5Y', None, 'yatık; DigiKey 6164227, 0,38 µm altın', fis='nanofit_1'); e('NF 2x3 L yatık', '105314-1206', 'NF 2x3Y', None, 'yatık, siyah; DigiKey 6131619, 0,38 µm altın', fis='nanofit_2')
e('NF 2x3 R yatık', '105314-2206', 'NF 2x3Y', None, 'yatık, doğal; Molex ve Heilind sayfası', fis='nanofit_2'); e('S3B-XH-A', 'S3B-XH-A', 'XH-3Y', None, 'JST, yatık', fis='xh'); e('S4B-XH-A', 'S4B-XH-A', 'XH-4Y', None, 'JST, yatık', fis='xh')
for d, no, kl, n in (('NF 1x2', '105309-1202', 'NF 1x2', 'DigiKey 6131607'), ('NF 1x3', '105309-1203', 'NF 1x3', 'DigiKey: 28 Aralık 2026’da 12.417 adet'), ('NF 1x4 yatık', '105313-1204', 'NF 1x4Y', 'DigiKey 6131616: 28 Aralık 2026’da 11.804 adet')): e(d, no, kl, None, n, fis='nanofit_1')
e('NF 1x4', '105309-1204', 'NF 1x4', None, 'dik; numara ailesinden (1202, 1203, 1205 doğrulandı), stok bakılmadı [?]', fis='nanofit_1')
e('NF 2x2 L', '105310-1204', 'NF 2x2', None, 'yalnız isteğe bağlı fiş; stok bakılmadı [?]', fis='nanofit_2')
# kart–kart (X9): dişi ZONE_F'de (canlı taraf), erkek BURUN'un altında. Gövde 8,51 (Samtec SSW çizimi, rev. CA) + erkek başlığın yalıtkanı 2,54 = 11,05 mm; ara dikme 11 mm
e('SSW 2x6', 'SSW-106-01-G-D', 'SSW 2x6', None, 'Samtec; 12. deliğe PK-06-N tıpa', fis='baslik'); e('TSW 2x6', 'TSW-106-07-G-D', 'TSW 2x6', None, 'Samtec; 12. pim kesilir', fis='baslik')
for d, kl, f in (('B3B-XH-A', 'XH-3', 'xh'), ('B4B-XH-A', 'XH-4', 'xh'), ('B2B-PH-K-S', 'PH-2', 'ph'), ('B3B-PH-K-S', 'PH-3', 'ph'), ('B4B-PH-K-S', 'PH-4', 'ph'), ('B6B-PH-K-S', 'PH-6', 'ph')): e(d, d, kl, None, 'JST', fis=f)
e('servo 1x3', '1×3 2,54 mm erkek başlık', 'Pin 1x3', .1, _G, fis='servo'); e('manyetik 8', 'PRO6250 sınıfı [?]', 'manyetik', None, 'fisler.md', fis='manyetik'); e('USB4105-GF-A', 'USB4105-GF-A', 'USB-C', .78, 'DigiKey 11198441')
e('lehim pedi x3', '(ped)', 'ped-mini', 0, '', fis='lehim'); e('ölçüm pedi x3', '(ped)', 'ped-mini', 0, ''); e('TC 1x6', '(delik)', 'delik 1x6', 0, ''); e('SSD1306 0,91"', '0,91" SSD1306 128 × 32 I2C modülü', 'OLED', None, 'alisveris-listesi.md'); e('ana düğme (LED’li)', '[?] LED’li basmalı düğme', 'düğme', None, 'alisveris-listesi.md')
# 27 Aralık 2026, modül kartlarının yerleşimi (../modul/kicad): sığmayan 0603'lerin 0402 eşleri ve modeldeki gibi yatık fişler
for d in ('100n', '10k', '100', '0'): e(d + ' 0402', ('X7R ' if d == '100n' else 'kalın film ') + d, '0402', .05 if d == '100n' else .02, _G)
e('10n 0402', 'X7R 10n 50V', '0402', .05, _G); e('15n 0402', 'X7R 15n 50V', '0402', .05, _G); e('330p 50V 0402', 'C0G 330p 50V', '0402', .05, _G); e('ölçüm pedi x3 küçük', '(ped) 1,3 mm aralık', 'ped-küçük', 0, '')
e('NF 2x4 R yatık', '105314-2208', 'NF 2x4Y', None, 'yatık, doğal; numara L’nin (105314-1208) eşi [?]', fis='nanofit_2'); e('NF 1x8 yatık', '105313-1208', 'NF 1x8Y', None, 'yatık; KiCad kılıfı 105313-xx08', fis='nanofit_1')
e('Adafruit 5470', 'Adafruit 5470', 'manyetik', None, '9 pim, 2,2 mm; 8 hat: 1. ve 6. hat çift pim (guc-karti-sema.md § 6.3); pim deliği doğrulanamadı [?]', fis='manyetik')
