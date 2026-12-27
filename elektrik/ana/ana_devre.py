#!/usr/bin/env python3
"""ANA KART devresi, bacak bacak (guc_devre.py ile aynı biçim). Açıklama ve kaynaklar: ../ana-kart-sema.md

    python3 -B elektrik/ana/ana_devre.py            denetler, güvenli durumları hesaplar, özet yazar
    python3 -B elektrik/ana/ana_devre.py --yaz      ana_devre.csv (parça listesi) ve ana_devre.net.json (ağlar) yazar
    python3 -B elektrik/ana/ana_devre.py --deneme   ilk deneme (delikli kart) bağlantı tablosunu basar

Bir bacağın ağı 'NC' ise bilerek boştur. Değeri 'DNP' ile başlayan parça dizilmez, yeri durur."""
import csv, json, os, re, sys
from collections import defaultdict
BU = os.path.dirname(os.path.abspath(__file__))
P = {}


def p(ref, deger, kilif, bacak, not_=''):
    assert ref not in P, ref
    P[ref] = dict(deger=deger, kilif=kilif, bacak={str(k): v for k, v in bacak.items()}, not_=not_)


_say = defaultdict(int)


def iki(harf, deger, a, b, kilif='0603', not_=''):
    _say[harf] += 1
    ref = '%s%d' % (harf, 100 + _say[harf]); p(ref, deger, kilif, {1: a, 2: b}, not_); return ref


R = lambda v, a, b, k='0603', n='': iki('R', v, a, b, k, n)
C = lambda v, a, b, k='0603', n='': iki('C', v, a, b, k, n)


def nfet(ref, g, s, d, ad='BSS138'):
    p(ref, ad, 'SOT-23', {1: g, 2: s, 3: d})


# ---- ESP32-S3-DevKitC-1 (N8R2) sokette. Bacak sırası: Espressif kullanıcı kılavuzu v1.1, J1 ve J3
J1 = ['3V3', '3V3', 'RST', 4, 5, 6, 7, 15, 16, 17, 18, 8, 3, 46, 9, 10, 11, 12, 13, 14, '5V', 'G']
J3 = ['G', 'TX', 'RX', 1, 2, 42, 41, 40, 39, 38, 37, 36, 35, 0, 45, 48, 47, 21, 20, 19, 'G', 'G']
GPIO = {1: 'CAN_TX', 2: 'CAN_RX', 4: 'LED_K_3V', 5: 'LED_YL_3V', 6: 'LED_YR_3V', 7: 'FAN_PWM', 8: 'TACH_IO', 9: 'NTC0', 10: 'NTC1', 11: 'PARK_SFL_IO', 12: 'KILL_IO', 13: 'LID0',
        14: 'SDA', 15: 'SCL', 16: 'PARK_SRL_IO', 17: 'GNSS_RX_IO', 18: 'GNSS_TX_IO', 19: 'USB_ESP_DN', 20: 'USB_ESP_DP', 21: 'PARK_SRR_IO', 35: 'SU_L_IO', 36: 'SU_R_IO', 37: 'KALP',
        38: 'PARK_SFR_IO', 39: 'HALL_IO', 40: 'STEER_3V', 41: 'ESC_3V', 42: 'CHG_IO', 47: 'DRV_IO', 48: 'LID1', 0: 'ESP_BOOT'}
YASAK = {0: 'açılış ayarı', 3: 'açılış ayarı', 45: 'açılış ayarı', 46: 'açılış ayarı', 19: 'USB', 20: 'USB', 43: 'UART0 (konsol)', 44: 'UART0 (konsol)', **{g: 'flash / PSRAM' for g in range(26, 33)}, 33: 'sekizli PSRAM', 34: 'sekizli PSRAM'}
SARTLI = {35: 'N8R8 / N16R8’de dolu', 36: 'N8R8 / N16R8’de dolu', 37: 'N8R8 / N16R8’de dolu', 38: 'DevKitC-1 v1.1’de RGB LED', 48: 'DevKitC-1 v1.0’da RGB LED'}
_esp = {'3V3': 'V3_ANA', '5V': 'V5_M', 'G': 'GND', 'RST': 'ESP_EN', 'TX': 'ESP_TXD0', 'RX': 'ESP_RXD0'}
_ad = lambda x: _esp[x] if isinstance(x, str) else GPIO.get(x, 'NC')
p('U1', 'ESP32-S3-DevKitC-1-N8R2', 'DEVKITC1', {**{'J1-%d' % (i + 1): _ad(x) for i, x in enumerate(J1)}, **{'J3-%d' % (i + 1): _ad(x) for i, x in enumerate(J3)}}, 'sokette; J3-19 / J3-20 karta çekilmez (USB, modülün kendi soketi)')
p('K_USB', 'modülün “USB” soketi', 'MODULDE', {1: 'NC', 2: 'USB_ESP_DN', 3: 'USB_ESP_DP', 4: 'GND'}, 'ayrı parça değil; kabloda VBUS teli kesik')
PAD = {x: ('J1-%d' if j is J1 else 'J3-%d') % (i + 1) for j in (J1, J3) for i, x in enumerate(j) if not isinstance(x, str)}     # GPIO → modül bacağı

# ---- X0 ve toprak
p('X0', '15-24-6242', 'MiniFitBMI-24', {1: 'VBAT', 2: 'VBAT', 13: 'VBAT', 14: 'VBAT', 3: 'GND', 9: 'GND', 15: 'GND', 21: 'GND', 4: 'SGND', 5: 'SDA', 6: 'HALL', 7: 'ESC_PWM', 8: 'PWR_KILL_N',
   10: 'BAL_BN', 11: 'BAL_B1', 12: 'CHG_P', 16: 'V3_ANA', 17: 'SCL', 18: 'STEER_PWM', 19: 'PWR_BTN', 20: 'CHG_PRESENT_N', 22: 'CHG_N', 23: 'BAL_B2', 24: 'BAL_BP'}, 'ALT yüzde')
R('10', 'SGND', 'GND', n='yıldız GÜÇ KARTI’nda; güç dönüşü ölçüm toprağına kaymasın')
C('10u 50V', 'VBAT', 'GND', '1210'); C('100n 50V', 'VBAT', 'GND')
# ---- sigortalar ve hazır düşürücüler
for ref, b in (('F5', 'VBAT_F'), ('F6', 'VBAT_R'), ('F7', 'M5K_IN'), ('F8', 'VBAT_PI'), ('F10', 'M5_IN')):
    p(ref, 'mini bıçak 5 A', 'KEY3568', {1: 'VBAT', 2: b}, 'servo opsiyonu açılınca 10 A' if ref == 'F6' else '')
p('F9', '1812L050/30PR', '1812', {1: 'VBAT', 2: 'VBAT_FAN'})
p('F_PKM', 'MF-MSMF050-2', '1812', {1: 'VBAT', 2: 'VPARK_M'}, 'yan park sensörleri; ön ve arka kendi kartından'); C('10u 50V', 'VPARK_M', 'GND', '1210')
for ref, gir, cik in (('U_5K', 'M5K_IN', 'V5_K'), ('U_5M', 'M5_IN', 'V5_M')):
    p(ref, 'D24V90F5', 'POL2866', {'VIN': gir, 'GND': 'GND', 'VOUT': cik, 'EN': 'NC'}, 'EN boş = açık (modülde yukarı çekili)')
    C('10u 50V', gir, 'GND', '1210'); C('470u 10V', cik, 'GND', 'D8x11.5'); C('10u 25V', cik, 'GND', '1206'); p('D_' + ref[2:], 'SMBJ5.0A', 'SMB', {1: cik, 2: 'GND'}, 'modül kısa devre olursa sigortayı attırır (T)')
p('F_X7', '0451005.MRL', '2410', {1: 'V5_K', 2: 'V5_X7'})
for y in 'LR':
    p('F_X3' + y, '0451003.MRL', '2410', {1: 'V5_M', 2: 'V5_X3' + y})
C('10u 10V', 'V3_ANA', 'GND', '0805'); C('100n', 'V3_ANA', 'GND')
# ---- fişler
for ref, vb in (('X1', 'VBAT_F'), ('X2', 'VBAT_R')):
    p(ref, '43045-0800', 'MicroFit-RA-8', {1: vb, 5: vb, 2: 'GND', 6: 'GND', 3: 'CANH', 7: 'CANL', 4: 'PWR_BTN', 8: 'DRIVE_EN'})
p('X3L', '105314-1208', 'NanoFit-RA-2x4', {1: 'V5_X3L', 5: 'V5_X3L', 2: 'GND', 6: 'GND', 3: 'LED_YL', 4: 'PARK_SFL', 7: 'VPARK_M', 8: 'PARK_SRL'}, 'anahtar A, siyah')
p('X3R', '105314-2208', 'NanoFit-RA-2x4', {1: 'V5_X3R', 5: 'V5_X3R', 2: 'GND', 6: 'GND', 3: 'LED_YR', 4: 'PARK_SRR', 7: 'VPARK_M', 8: 'PARK_SFR'}, 'anahtar B, doğal')
p('X5', '105313-1208', 'NanoFit-RA-8', {1: 'CHG_P', 2: 'BAL_BP', 3: 'BAL_B2', 4: 'BAL_B1', 5: 'BAL_BN', 6: 'CHG_N', 7: 'NC', 8: 'CHG_PRESENT_N'})
p('X6', '105313-1207', 'NanoFit-RA-7', {1: 'VBAT_FAN', 2: 'FAN_DRN', 3: 'GND', 4: 'FAN_TACH', 5: 'V3_ANA', 6: 'SDA', 7: 'SCL'})
p('X7', '105313-1205', 'NanoFit-RA-5', {1: 'V5_X7', 2: 'V5_X7', 3: 'GND', 4: 'GND', 5: 'LED_K'})
for y in 'LR':
    p('X8' + y, 'DNP 105313-1202', 'NanoFit-RA-2', {1: 'SU_' + y, 2: 'GND'}, 'opsiyon su')
p('K_GPS', 'S4B-PH-K-S', 'PH-4', {1: 'V3_ANA', 2: 'GND', 3: 'GNSS_TX', 4: 'GNSS_RX'})
p('K_PI', 'S2P-VH', 'VH-2', {1: 'VBAT_PI', 2: 'GND'})
# ---- CAN (TI SN65HVD230, SLOS346O § 11)
p('U4', 'SN65HVD230DR', 'SOIC-8', {1: 'CAN_TX', 2: 'GND', 3: 'V3_ANA', 4: 'CAN_RX', 5: 'NC', 6: 'CANL', 7: 'CANH', 8: 'CAN_RS'})
C('100n', 'V3_ANA', 'GND'); R('10k', 'CAN_TX', 'V3_ANA', n='ESP32 sıfırlanırken hat çekinik'); R('10k', 'CAN_RS', 'GND', n='≈ 15 V/µs eğim'); R('DNP 120', 'CANH', 'CANL', '1206', 'araçta BOŞ: hattın ortası; yalnız masada')
p('D4', 'PESD1CAN', 'SOT-23', {1: 'CANH', 2: 'CANL', 3: 'GND'})
# ---- sürüş izni: DRV_IO düşük VE kalp atışı var VE şarj fişi yok → OE_N düşük. Üçü seri; biri eksikse 10 kΩ kapatır
R('10k', 'DRV_IO', 'V3_ANA'); R('10k', 'OE_N', 'V3_ANA'); nfet('Q1', 'KALP_OK', 'IZIN_1', 'OE_N'); nfet('Q2', 'CHG_PRESENT_N', 'DRV_IO', 'IZIN_1')
R('10k', 'DRIVE_EN', 'V3_ANA'); p('D3', 'BAT54', 'SOT-23', {1: 'DRIVE_EN', 2: 'NC', 3: 'OE_N'}, 'X1 / X2 kablosunda DRIVE_EN toprağa değerse bu kartın tamponu açılmaz')
# ---- bekçi: KALP (GPIO 37) her döngüde değişir; durursa ≈ 0,2 sn sonra izin düşer (TI SN74LVC1G123, SCES586E)
p('U5', 'SN74LVC1G123DCTR', 'SSOP-8', {1: 'GND', 2: 'KALP', 3: 'V3_ANA', 4: 'GND', 5: 'KALP_Q', 6: 'WD_C', 7: 'WD_RC', 8: 'V3_ANA'})
C('100n', 'V3_ANA', 'GND'); R('47k', 'WD_RC', 'V3_ANA'); C('4u7 10V', 'WD_C', 'WD_RC', '0805', 'tw ≈ R × C = 0,22 sn (T)'); R('100k', 'KALP', 'GND'); R('1k', 'KALP_Q', 'KALP_OK'); R('100k', 'KALP_OK', 'GND')
p('JP1', 'DNP lehim köprüsü', 'JP', {1: 'V3_ANA', 2: 'KALP_OK'}, 'yalnız yazılım gelene kadar masada: bekçiyi atlar')
# ---- şarj fişi algısı: hat 1 MΩ ile GÜÇ KARTI'ndan beslenir; yalnız MOSFET kapısı görür, kart kapalıyken yüklemez
R('10M', 'CHG_PRESENT_N', 'GND', n='X0-20 kopuksa “fiş takılı” sayılır: sürüş kapalı'); nfet('Q3', 'CHG_PRESENT_N', 'GND', 'CHG_TAKILI'); R('100k', 'CHG_TAKILI', 'V3_ANA'); nfet('Q4', 'CHG_TAKILI', 'GND', 'CHG_IO'); R('10k', 'CHG_IO', 'V3_ANA')
# ---- güç kesme: 1 kΩ + 1 µF, GPIO 12'nin açılıştaki 60 µs'lik düşük darbesini yutar (LTC2954 KILL̅ 30 µs'de tetiklenir)
R('10k', 'PWR_KILL_N', 'V3_ANA'); R('1k', 'KILL_IO', 'PWR_KILL_N'); C('1u 16V', 'PWR_KILL_N', 'GND')
# ---- 5 V tamponlar (TI SN74AHCT125)
p('U2', 'SN74AHCT125PWR', 'TSSOP-14', {1: 'GND', 2: 'LED_K_3V', 3: 'LED_K_5V', 4: 'GND', 5: 'LED_YL_3V', 6: 'LED_YL_5V', 7: 'GND', 8: 'LED_YR_5V', 9: 'LED_YR_3V', 10: 'GND', 11: 'NC', 12: 'GND', 13: 'V5_M', 14: 'V5_M'})
p('U3', 'SN74AHCT125PWR', 'TSSOP-14', {1: 'OE_N', 2: 'STEER_3V', 3: 'STEER_PWM', 4: 'OE_N', 5: 'ESC_3V', 6: 'ESC_PWM', 7: 'GND', 8: 'NC', 9: 'GND', 10: 'V5_M', 11: 'NC', 12: 'GND', 13: 'V5_M', 14: 'V5_M'})
C('100n', 'V5_M', 'GND'); C('100n', 'V5_M', 'GND')
for n in ('K', 'YL', 'YR'):
    R('10k', 'LED_%s_3V' % n, 'GND'); R('33', 'LED_%s_5V' % n, 'LED_' + n, n='330 Ω modül kartında')
for n in ('STEER', 'ESC'):
    R('10k', n + '_3V', 'GND'); R('100k', n + '_PWM', 'GND', n='asıl 10 kΩ GÜÇ KARTI’nda')
# ---- I2C, IMU
R('2k2', 'SDA', 'V3_ANA'); R('2k2', 'SCL', 'V3_ANA')
p('U6', 'GY-521', 'GY521', {1: 'V3_ANA', 2: 'GND', 3: 'SCL', 4: 'SDA', 5: 'NC', 6: 'NC', 7: 'GND', 8: 'NC'}, 'VCC GND SCL SDA XDA XCL AD0 INT; AD0 = GND → 0x68'); C('100n', 'V3_ANA', 'GND')
# ---- fan
p('Q5', 'AO3400A', 'SOT-23', {1: 'FAN_G', 2: 'GND', 3: 'FAN_DRN'}); R('100', 'FAN_PWM', 'FAN_G'); R('100k', 'FAN_G', 'GND'); p('D5', 'SS14', 'SMA', {1: 'VBAT_FAN', 2: 'FAN_DRN'}, '1 = katot'); C('100n 50V', 'VBAT_FAN', 'GND')
R('10k', 'FAN_TACH', 'V3_ANA'); R('1k', 'FAN_TACH', 'TACH_IO'); C('1n', 'TACH_IO', 'GND')
# ---- sensör girişleri
for n in ('SFL', 'SRL', 'SRR', 'SFR'):
    R('4k7', 'PARK_' + n, 'V3_ANA'); R('100', 'PARK_' + n, 'PARK_%s_IO' % n)
R('4k7', 'HALL', 'V3_ANA'); R('1k', 'HALL', 'HALL_IO'); C('10n', 'HALL_IO', 'GND')
R('100', 'GNSS_TX', 'GNSS_TX_IO'); R('100k', 'GNSS_TX', 'V3_ANA'); R('100', 'GNSS_RX_IO', 'GNSS_RX')
for i, n in ((0, 'kart'), (1, 'kat üstü hava; takılmazsa hat 3,3 V = “yok”')):
    R('10k', 'NTC%d' % i, 'V3_ANA'); p('RT%d' % i, 'NTC 10k B3950' + ' telli' * i, '0603' if i == 0 else 'telli', {1: 'NTC%d' % i, 2: 'GND'}, n); C('100n', 'NTC%d' % i, 'GND')
for i, y in enumerate('LR'):
    R('1M', 'SU_' + y, 'V3_ANA'); R('10k', 'SU_' + y, 'SU_%s_IO' % y)
    R('100k', 'LID%d' % i, 'V3_ANA'); p('U%d' % (7 + i), 'DNP DRV5032FADBZR', 'SOT-23', {1: 'V3_ANA', 2: 'LID%d' % i, 3: 'GND'}, 'opsiyon kapak_algi')
# ---- tanı ışıkları: pin ve yazılım istemez. LED: 1 = anot, 2 = katot
def isik(ref, renk, ohm_, arti, eksi, n=''):
    p(ref, 'LED ' + renk, '0603', {1: ref + '_A', 2: eksi}, n); R(ohm_, arti, ref + '_A')


isik('LD1', 'yeşil', '10k', 'VBAT', 'GND', '12 V var'); isik('LD2', 'yeşil', '2k2', 'V5_M', 'GND', '5 V var'); isik('LD3', 'yeşil', '1k', 'V3_ANA', 'GND', '3,3 V var')
isik('LD4', 'sarı', '270', 'V3_ANA', 'CAN_RX', 'veri: CAN hattında her baskın bitte yanar; U4 çıkışı 8 mA’ya kadar çeker, 270 Ω’un altına inilmez')
isik('LD5', 'kırmızı', '2k2', 'V3_ANA', 'KALP_Q', 'beyin durdu: bekçi yongası atış almıyor; açılışta da yanar')
for i, (f, b) in enumerate((('F5', 'VBAT_F'), ('F6', 'VBAT_R'), ('F7', 'M5K_IN'), ('F8', 'VBAT_PI'), ('F10', 'M5_IN')), 6):
    isik('LD%d' % i, 'kırmızı', '22k', 'VBAT', b, f + ' attı: sağlamken iki ucu aynı gerilimde, sönük')
for i, n in enumerate(('VBAT', 'V5_K', 'V5_M', 'V3_ANA', 'OE_N', 'KALP_OK', 'CHG_TAKILI', 'PWR_KILL_N', 'GND'), 1):
    p('TP%d' % i, n, 'TestPad', {1: n})
# ---- Pi şeridi (../pi-seridi-sema.md, opsiyon pi_seridi): K_PI ve K_USB'nin yerine tek kablo. İkisi de kartta durur; hangisi takılırsa o çalışır, aynı anda ikisi takılmaz.
# Adlar Pi'den bakışla: KB_TX = Pi'nin yolladığı. 1 kΩ'lar yanlış takılan ya da kesilen teldeki akımı sınırlar; sürücü transistörler şeritte.
p('K_BEYIN', '105314-1206', 'NanoFit-RA-2x3', {1: 'VBAT_PI', 2: 'KB_TX', 3: 'KB_RX', 4: 'GND', 5: 'KB_RST', 6: 'KB_BOOT'}, 'opsiyon pi_seridi; anahtar A, siyah. Modülün R7 direnci sökülmeden RX hattı çalışmaz')
R('1k', 'KB_TX', 'ESP_RXD0'); R('1k', 'ESP_TXD0', 'KB_RX'); R('1k', 'KB_RST', 'ESP_EN'); R('1k', 'KB_BOOT', 'ESP_BOOT')
R('10k', 'ESP_RXD0', 'V3_ANA', n='modülün R7’si sökülünce ve kablo yokken hat boşta kalmasın')

AKIM = {'VBAT': 13.9, 'GND': 13.9, 'VBAT_F': 2.7, 'VBAT_R': 3.7, 'M5K_IN': 2.1, 'M5_IN': 2.9, 'VBAT_PI': 2.8, 'V5_K': 3.4, 'V5_X7': 3.4, 'V5_M': 4.8, 'V5_X3L': 2.2, 'V5_X3R': 2.2, 'CHG_P': 3, 'CHG_N': 3, 'BAL_BP': .5, 'BAL_B2': .5, 'BAL_B1': .5, 'BAL_BN': .5, 'V3_ANA': .5, 'VBAT_FAN': .25, 'VPARK_M': .08, 'FAN_DRN': .25}   # A, netlist bütçesi

# değer: (üretici, üretici numarası, birim USD ya da None, kaynak). Fiyatlar arama kopyalarından, tarihsiz; None = okunamadı
MPN = {'ESP32-S3-DevKitC-1-N8R2': ('Espressif', 'ESP32-S3-DevKitC-1-N8R2', 12.7, 'Direnc, 652 TL (alisveris-listesi.md, 2 adet 1.304,10 TL); kopya kart, bacak sırası denetlenecek'),
       '15-24-6242': ('Molex', '15-24-6242', 3.85, 'TestEquity (20’lik); Farnell 4,90 GBP'), 'mini bıçak 5 A': ('Littelfuse', '0297005.WXNV', .10, 'LCSC C151093'), '1812L050/30PR': ('Littelfuse', '1812L050/30PR', .12, 'LCSC C151168'), 'MF-MSMF050-2': ('Bourns', 'MF-MSMF050-2', None, 'DigiKey 662816; fiyat okunamadı'),
       'D24V90F5': ('Pololu', '2866', 36.82, 'pololu.com, “Rationed”'), '0451005.MRL': ('Littelfuse', '0451005.MRL', .26, 'LCSC C48467'), '0451003.MRL': ('Littelfuse', '0451003.MRL', .26, 'LCSC C13982'),
       'SMBJ5.0A': ('Littelfuse', 'SMBJ5.0A', .12, 'LCSC C83333'), '43045-0800': ('Molex', '43045-0800', 1.06, 'Octopart'), '105314-1208': ('Molex', '105314-1208', None, 'DigiKey 6131620, RS 122-5090; 0,38 µm altın'), '105314-2208': ('Molex', '105314-2208', None, 'Heilind; doğal renk, 0,38 µm altın'),
       '105314-1206': ('Molex', '105314-1206', None, 'şeritteki soketle aynı parça; 0,38 µm altın'),
       '105313-1208': ('Molex', '105313-1208', None, 'RS 078-7377'), '105313-1207': ('Molex', '105313-1207', None, 'DigiKey 6164228; 0,38 µm altın'), '105313-1205': ('Molex', '105313-1205', None, 'DigiKey 6164227; 0,38 µm altın'),
       'S4B-PH-K-S': ('JST', 'S4B-PH-K-S', None, ''), 'S2P-VH': ('JST', 'S2P-VH', None, ''), 'SN65HVD230DR': ('TI', 'SN65HVD230DR', .72, 'LCSC C12084'), 'PESD1CAN': ('Nexperia', 'PESD1CAN,215', .20, 'LCSC C15771; yeni tasarıma önerilmiyor notu var'),
       'BSS138': ('onsemi', 'BSS138', .07, 'LCSC C52895 (guc-karti-sema.md)'), 'BAT54': ('Diodes', 'BAT54-7-F', .04, 'LCSC C106920 (guc-karti-sema.md)'), 'SN74LVC1G123DCTR': ('TI', 'SN74LVC1G123DCTR', .48, 'LCSC C123302; bir LCSC sayfasında yeni tasarıma önerilmiyor notu var'),
       'SN74AHCT125PWR': ('TI', 'SN74AHCT125PWR', .19, 'LCSC C36365'), 'GY-521': ('modül', 'MPU-6050 modülü', 4.1, 'Robotistan 211,88 TL (alisveris-listesi.md)'), 'AO3400A': ('AOS', 'AO3400A', .08, 'LCSC C20917'),
       'LED yeşil': ('Kingbright', 'APTD1608LCGCK', None, 'LCSC C5342733; 570 nm, 1,9 V, 8 mcd / 2 mA'), 'LED sarı': ('Kingbright', 'APTD1608LSYCK/J3-PF', None, 'DigiKey 5177506; 590 nm, 1,85 V, 55 mcd / 2 mA'), 'LED kırmızı': ('Kingbright', 'APTD1608LSURCK', .31, 'DigiKey 7043092, LCSC C5342734; 630 nm, 1,75 V, 110 mcd / 2 mA'),
       'SS14': ('[?]', 'SS14 sınıfı, 1 A 40 V', None, ''), 'NTC 10k B3950': ('Sunlord', 'SDNT1608X103F3950FTF', .02, 'LCSC C279936'), 'NTC 10k B3950 telli': ('TDK', 'B57861S0103F040', .48, 'LCSC C209896; B 3988, GÜÇ KARTI ile aynı parça'), '10u 50V': ('Murata', 'GRM32ER71H106KA12L', .28, 'LCSC C77102 (guc-karti-sema.md)'), '470u 10V': ('Panasonic', 'EEU-FR1C471', None, '16 V, Ø 8 × 11,5, ara 3,5 mm, 56 mΩ, 950 mA; LCSC C242145')}


def aglar():
    a = defaultdict(list)
    for r, q in P.items():
        for b, n in q['bacak'].items():
            if n != 'NC':
                a[n].append((r, b))
    return a


takili = lambda r: not P[r]['deger'].startswith('DNP')

# ---------------------------------------------------------------- denetim
KEY = {'CAN_TX': 'CAN_TX', 'CAN_RX': 'CAN_RX', 'LED0': 'LED_K_3V', 'LED1': 'LED_YL_3V', 'LED2': 'LED_YR_3V', 'FAN0_PWM': 'FAN_PWM', 'FAN0_TACH': 'TACH_IO', 'NTC0': 'NTC0', 'NTC1': 'NTC1', 'PARK0': 'PARK_SFL_IO', 'PARK1': 'PARK_SRL_IO',
       'PARK2': 'PARK_SRR_IO', 'PARK3': 'PARK_SFR_IO', 'KILL': 'KILL_IO', 'LID0': 'LID0', 'LID1': 'LID1', 'SDA': 'SDA', 'SCL': 'SCL', 'GNSS_TX': 'GNSS_RX_IO', 'GNSS_RX': 'GNSS_TX_IO', 'WET0': 'SU_L_IO', 'WET1': 'SU_R_IO', 'HALL': 'HALL_IO',
       'STEER': 'STEER_3V', 'ESC': 'ESC_3V', 'CHG_PRESENT': 'CHG_IO', 'DRIVE_EN': 'DRV_IO', 'KALP': 'KALP'}      # yazılımdaki ad → kart ağı (GNSS_TX: ESP32'nin çıkışı = modülün RX'i)
YENI = {}                                                                              # GPIO → ağ: devrede olup pinler.h'da henüz olmayanlar
BESLEME = {'U2': ('14', '7', 'V5_M'), 'U3': ('14', '7', 'V5_M'), 'U4': ('3', '2', 'V3_ANA'), 'U5': ('8', '4', 'V3_ANA'), 'U6': ('1', '2', 'V3_ANA'), 'U7': ('1', '3', 'V3_ANA'), 'U8': ('1', '3', 'V3_ANA'), 'U_5K': ('VIN', 'GND', 'M5K_IN'), 'U_5M': ('VIN', 'GND', 'M5_IN')}
GIRIS = {'U2': '1 2 4 5 9 10 12 13', 'U3': '1 2 4 5 9 10 12 13', 'U4': '1 8', 'U5': '1 2 3', 'Q1': '1', 'Q2': '1', 'Q3': '1', 'Q4': '1', 'Q5': '1'}
CIKIS = {('U4', '4'), ('U5', '5'), ('Q3', '3'), ('Q4', '3')}                            # sürekli sürülen (yüksek empedansa düşmeyen) çıkışlar
RAY = {'GND', 'V3_ANA', 'V5_M', 'V5_K', 'VBAT'}


def pinler(yol=os.path.join(BU, '..', '..', 'pi', 'bolge', 'pinler.h')):
    """pinler.h: ortak tanımlar + ZONE_M bölümü → {ad: gpio}"""
    with open(yol, encoding='utf-8') as f: s = f.read()
    ortak = s.split('#if defined(ZONE_F)')[0]; m = s.split('#elif defined(ZONE_M)')[1].split('#elif defined(ZONE_R)')[0]
    return {k: int(v) for k, v in re.findall(r'^\s*#define\s+PIN_(\w+)\s+(-?\d+)', ortak + m, re.M) if int(v) >= 0}


SERIT = {'ESP_RXD0': 'KB_TX', 'ESP_TXD0': 'KB_RX', 'ESP_EN': 'KB_RST', 'ESP_BOOT': 'KB_BOOT'}     # modülün hizmet bacakları → K_BEYIN; yalnız 1 kΩ üzerinden


def serit_uclari(a):
    """UART0, EN ve BOOT fişe yalnız seri dirençle gider; başka parçaya bağlanmaz."""
    h = []
    for ic_, dis in SERIT.items():
        r = {x for x, _ in a[ic_]}; seri = {x for x in r if x[0] == 'R' and set(P[x]['bacak'].values()) == {ic_, dis} and ohm(P[x]['deger']) >= 1e3}; cek = {x for x in r if x[0] == 'R' and set(P[x]['bacak'].values()) == {ic_, 'V3_ANA'}}
        if len(seri) != 1 or r - seri - cek != {'U1'} or {x for x, _ in a[dis]} != seri | {'K_BEYIN'}: h.append('şerit hattı: %s %s, %s %s' % (ic_, sorted(r), dis, sorted({x for x, _ in a[dis]})))
    return h


def denetle(pin=None, nl=None):
    a = aglar(); h = serit_uclari(a); say = 0
    for n, bs in a.items():
        if len(bs) < 2 or (len({r for r, _ in bs}) < 2):
            h.append('tek parçalı ağ: %s %s' % (n, bs))
    for r, q in P.items():
        if len(q['bacak']) > 1 and len(set(q['bacak'].values())) == 1:
            h.append('bütün bacakları aynı ağda: %s' % r)
    if nl is None:
        with open(os.path.join(BU, '..', 'netlist.json'), encoding='utf-8') as f: nl = json.load(f)
    for f in nl['fisler'] + [f for y in nl.get('yapilar', {}).values() for f in y['fisler']]:                                                              # fişler
        for uc in (f.get('a'), f.get('b')):
            if not uc or uc.get('kart') != 'ANA':
                continue
            ay = uc.get('ayrilir')                                                      # kendi fişi yok: teller başka bir fişin gözlerinden ayrılır
            if ay:
                if len(ay['pim']) != len(uc['pimler']) or len(set(ay['pim'])) != len(ay['pim']):
                    h.append('AYRILIR %s: %d tel, %s' % (f['ad'], len(uc['pimler']), ay['pim']))
                for q, no in zip(uc['pimler'], ay['pim']):
                    say += 1; bizim = P.get(ay['fis'], {'bacak': {}})['bacak'].get(str(no))
                    if bizim != q['hat']:
                        h.append('FARK %s-%s: burada %s-%s %s, netlist.json %s' % (f['ad'], q['no'], ay['fis'], no, bizim, q['hat']))
                continue
            if f['ad'] not in P:
                h.append('fiş burada yok: %s' % f['ad']); continue
            onun = {str(q['no']): 'NC' if q.get('hat') in (None, 'BOS') else q['hat'] for q in uc['pimler']}; bizim = P[f['ad']]['bacak']
            for no in sorted(set(onun) | set(bizim), key=int):
                say += 1
                if bizim.get(no) != onun.get(no):
                    h.append('FARK %s-%s: burada %s, netlist.json %s' % (f['ad'], no, bizim.get(no), onun.get(no)))
    for e in nl['elemanlar']:                                                           # sigorta ve düşürücüler
        if e['kart'] == 'ANA':
            b = P['U1' if e['ad'] == 'U_3M' else e['ad']]['bacak'].values() if e['ad'] in P or e['ad'] == 'U_3M' else ()
            if not {e['a'], e['b']} <= set(b):
                h.append('FARK %s: netlist.json %s → %s, burada %s' % (e['ad'], e['a'], e['b'], sorted(set(b))))
    if say < 80:
        h.append('netlist.json karşılaştırması eksik: %d bacak' % say)
    if P['X0']['bacak'] and 'ANA' in nl['can']['sonlandirma']:
        h.append('netlist.json: ANA sonlandırmalı, devrede 120 Ω dizilmez')
    pin = pinler() if pin is None else pin                                             # GPIO'lar
    for ad, liste in (('pinler.h', pin), ('netlist.json esp_pin', nl['esp_pin'])):
        for k in sorted(set(KEY) | set(liste)):
            g = liste.get(k)
            if k not in KEY or g is None:
                h.append('%s: %s yalnız bir tarafta' % (ad, k))
            elif P['U1']['bacak'].get(PAD.get(g)) != KEY[k]:
                h.append('%s: %s = GPIO %s, devrede orada %s' % (ad, k, g, P['U1']['bacak'].get(PAD.get(g))))
    bilinen = set(pin.values()) | set(YENI) | {0, 19, 20}
    for g, b in PAD.items():
        n = P['U1']['bacak'][b]
        if n != 'NC' and g not in bilinen:
            h.append('GPIO %d (%s) yazılımda yok' % (g, n))
        if g in YASAK and n != 'NC' and not (g in (19, 20) and {r for r, _ in a[n]} == {'U1', 'K_USB'}) and not (g == 0 and n == 'ESP_BOOT'):
            h.append('GPIO %d kullanılamaz (%s): %s' % (g, YASAK[g], n))
    for r, (arti, eksi, ray) in BESLEME.items():                                       # besleme ve yanındaki kapasitör
        b = P[r]['bacak']
        if b.get(arti) != ray or b.get(eksi) != 'GND':
            h.append('beslemesiz yonga: %s' % r)
        if not any(x[0] == 'C' and takili(x) and set(P[x]['bacak'].values()) == {ray, 'GND'} for x in P):
            h.append('kapasitörsüz besleme: %s %s' % (r, ray))
    for ray, en_az in (('V3_ANA', 4), ('V5_M', 3)):
        n = sum(x[0] == 'C' and set(P[x]['bacak'].values()) == {ray, 'GND'} for x in P)
        if n < en_az:
            h.append('%s: %d kapasitör, en az %d' % (ray, n, en_az))
    for r in [r for r in P if r[0] in 'UQ' and r not in BESLEME and r not in GIRIS and r != 'U1']:
        h.append('denetim tablosunda yok: %s' % r)
    for r, bs in GIRIS.items():                                                         # boşta giriş: ray, sürekli çıkış ya da direnç ister
        for b in bs.split():
            n = P[r]['bacak'].get(b, 'NC')
            if n in RAY or any(x in CIKIS for x in a.get(n, ())):
                continue
            if n == 'NC' or not ulasir(n):
                h.append('boşta giriş: %s-%s (%s)' % (r, b, n))
    return h


def ulasir(n):
    """Ağ yalnız dizilen dirençlerden bir raya varıyor mu?"""
    gor, sira = {n}, [n]
    while sira:
        x = sira.pop()
        for r, q in P.items():
            if r[0] == 'R' and r[:2] != 'RT' and takili(r) and x in q['bacak'].values():
                for y in q['bacak'].values():
                    if y in RAY:
                        return True
                    if y not in gor:
                        gor.add(y); sira.append(y)
    return False


# ---------------------------------------------------------------- güvenli durum: dirençli ağ çözümü
def ohm(s):
    m = re.match(r'^(\d+)([kM]?)(\d*)', s); return max(float(m[1] + '.' + (m[3] or '0')) * {'': 1, 'k': 1e3, 'M': 1e6}[m[2]], .01)


GUC = [('CHG_PRESENT_N', 1e6, 3.3), ('STEER_PWM', 10e3, 0), ('ESC_PWM', 10e3, 0), ('PWR_KILL_N', 101e3, 0)]     # GÜÇ KARTI tarafındaki dirençler (guc_devre.py): ağ, ohm, öbür uç


def coz(gpio=(), v3=3.3, v5=5.0, kalp=False, sur=(), guc=True, ilk=0.):
    """Durgun gerilimler. gpio: {no: 0 / 1} sürülen pinler, ötekiler yüksek empedans. kalp: U5 çıkışı. sur: {ağ: volt} dıştan zorlanan hat.
    MOSFET eşiği en kötü değer (1,5 V); kapasitörler dolmuş sayılır; hiçbir şeyin sürmediği ağ `ilk` geriliminde kalır; ESP32'nin iç çekme dirençleri yok sayılır."""
    ray = {'GND': 0, 'V3_ANA': v3, 'V5_M': v5, 'V5_K': v5, 'VBAT': 12 if v5 else 0, **dict(sur)}
    V = {**{n: ilk for n in aglar()}, **ray}; kol = [(q['bacak']['1'], q['bacak']['2'], 1 / ohm(q['deger'])) for r, q in P.items() if r[0] == 'R' and r[:2] != 'RT' and takili(r)]
    kay = [(P['U1']['bacak'][PAD[g]], 1 / 30, v3 * d) for g, d in dict(gpio).items()] + ([('KALP_Q', 1 / 30, v3 * bool(kalp))] if v3 else []) + ([(n, 1 / r, v) for n, r, v in GUC] if guc else [])
    fet = [q['bacak'] for r, q in P.items() if q['deger'] in ('BSS138', 'AO3400A')]; ag = [n for n in aglar() if n not in ray]
    for _ in range(12):
        g = kol[:]; s = kay[:]
        for b in fet:
            if V.get(b['1'], 0) - min(V.get(b['2'], 0), V.get(b['3'], 0)) > 1.5:
                g.append((b['2'], b['3'], 1 / 6))
        d = P['D3']['bacak']
        if V.get(d['1'], 0) - V.get(d['3'], 0) > .3:
            s += [(d['1'], .05, V.get(d['3'], 0) + .3)]                                  # sabit düşümlü diyot; katodun akımı ihmal
        for r in ('U2', 'U3'):
            for oe, i, o in (('1', '2', '3'), ('4', '5', '6'), ('10', '9', '8'), ('13', '12', '11')):
                b = P[r]['bacak']
                if v5 and b[o] != 'NC' and V.get(b[oe], 0) < 2:                          # 2 V altı “açık olabilir” sayılır
                    s.append((b[o], 1 / 30, v5 if V.get(b[i], 0) > .8 else 0))
        A = {n: defaultdict(float) for n in ag}; B = {n: 0 for n in ag}
        for x, y, c in g:
            for u, w in ((x, y), (y, x)):
                if u in A:
                    A[u][u] += c
                    if w in A: A[u][w] -= c
                    else: B[u] += c * ray.get(w, 0)
        for n, c, v in s:
            if n in A: A[n][n] += c; B[n] += c * v
        for n in ag: A[n][n] += 1e-12; B[n] += 1e-12 * V[n]
        yeni = dict(ray)
        for i, n in enumerate(ag):                                                       # Gauss yok etme
            for m in ag[i + 1:]:
                if A[m].get(n):
                    k = A[m][n] / A[n][n]; B[m] -= k * B[n]
                    for j, v in list(A[n].items()): A[m][j] -= k * v
                    A[m].pop(n, None)
        for n in reversed(ag):
            yeni[n] = (B[n] - sum(v * yeni[j] for j, v in A[n].items() if j != n and j in yeni)) / A[n][n]
        if all(abs(yeni[n] - V[n]) < 1e-3 for n in ag):
            return yeni
        V = yeni
    raise RuntimeError('kararlı durum yok')


ACIK = {47: 0, 40: 1, 41: 1}                                                             # yazılım sürüşe izin veriyor, iki darbe hattı da yüksek
DURUM = [  # ad, coz() girdisi, beklenen: {ağ: (en az, en çok)}
    ('ESP32 sıfırlanıyor / soket boş', dict(kalp=True), {'OE_N': (2, 3.4), 'DRIVE_EN': (2, 3.4), 'ESC_PWM': (0, .5), 'STEER_PWM': (0, .5), 'FAN_G': (0, .4), 'PWR_KILL_N': (2, 3.4)}),
    ('sürüş açık', dict(gpio=ACIK, kalp=True), {'OE_N': (0, .5), 'DRIVE_EN': (0, .8), 'ESC_PWM': (4, 5.1), 'STEER_PWM': (4, 5.1), 'CHG_IO': (2.5, 3.4)}),
    ('ESP32 takıldı, pinler son hâlinde', dict(gpio=ACIK, kalp=False), {'OE_N': (2, 3.4), 'DRIVE_EN': (2, 3.4), 'ESC_PWM': (0, .5), 'STEER_PWM': (0, .5)}),
    ('şarj fişi takılı, yazılım “sür” diyor', dict(gpio=ACIK, kalp=True, sur={'CHG_PRESENT_N': 0}), {'OE_N': (2, 3.4), 'ESC_PWM': (0, .5), 'CHG_IO': (0, .5)}),
    ('GÜÇ KARTI bağlı değil (X0-20 kopuk)', dict(gpio=ACIK, kalp=True, guc=False), {'OE_N': (2, 3.4), 'ESC_PWM': (0, .5), 'CHG_IO': (0, .5)}),
    ('X1 / X2’de DRIVE_EN toprağa kısa', dict(gpio={**ACIK, 47: 1}, kalp=True, sur={'DRIVE_EN': 0}), {'OE_N': (2, 3.4), 'ESC_PWM': (0, .5)}),
    ('3,3 V yok, 5 V var', dict(v3=0), {'ESC_PWM': (0, .5), 'STEER_PWM': (0, .5)}),
    ('araç kapalı (hat boşta kalmalı)', dict(v3=0, v5=0), {'CHG_PRESENT_N': (2.5, 3.4)}),
    ('Pi kapandı, güç kesiliyor', dict(gpio={12: 0}, kalp=True), {'PWR_KILL_N': (0, .5)})]


def durumlar():
    h, satir = [], []
    for ad, gir, bek in DURUM:
        v, v2 = coz(**gir), coz(**gir, ilk=gir.get('v3', 3.3))                            # iki uçtan başla: boşta kalan ağ burada ortaya çıkar
        h += ['güvenli durum: %s: %s boşta (%.2f / %.2f V)' % (ad, n, v[n], v2[n]) for n in bek if abs(v[n] - v2[n]) > .05]
        satir.append('%-40s %s' % (ad, ' · '.join('%s %.2f' % (n, v[n]) for n in bek)))
        h += ['güvenli durum: %s: %s = %.2f V, beklenen %.1f–%.1f' % (ad, n, v[n], x, y) for n, (x, y) in bek.items() if not x - .01 <= v[n] <= y]
    return h, satir


# ---------------------------------------------------------------- ilk deneme: hazır modüller, delikli kart (ZONE_M). (GPIO ya da bacak, nereye, not)
DENEME = [('USB', 'Pi 5’in USB-A girişi', 'kartın “USB” yazılı soketi; kartı da besler'), ('5V', 'tampon VCC (14); 9, 10, 12, 13 de sabit', '10 ve 13 5V’a, 9 ve 12 GND’ye. Çıkıştır: düşürücü bağlama'), ('G', 'ortak toprak: tampon 7, CAN modülü, servo ve ESC eksisi', 'en az iki tel'),
          ('3V3', 'CAN modülü 3V3', ''), (1, 'CAN modülü CTX (TX, D)', ''), (2, 'CAN modülü CRX (RX, R)', ''), (47, 'tampon 1OE̅ (1) ve 2OE̅ (4)', '**10 kΩ ile 3V3’e: şart**'),
          (40, 'tampon 1A (2) → 1Y (3) → servo sinyali', '2’de ve 3’te 10 kΩ GND’ye'), (41, 'tampon 2A (5) → 2Y (6) → ESC sinyali', '**5’te ve 6’da 10 kΩ GND’ye: şart**'),
          (14, 'GY-521 SDA', 'modül yoksa 4,7 kΩ ile 3V3’e'), (15, 'GY-521 SCL', 'modül yoksa 4,7 kΩ ile 3V3’e'), (39, 'hall çıkışı', '4,7 kΩ ile 3V3’e; ilk sürüşte boş kalabilir'), (18, 'GPS TX', 'ilk sürüşte boş kalabilir'), (17, 'GPS RX', 'ilk sürüşte boş kalabilir'),
          (42, 'boş', 'şarj fişi; iç direnç yukarı çeker'), (12, 'boş', 'GÜÇ KARTI yok'), (9, 'boş', '`zone_m_ilk` okumaz'), (10, 'boş', '`zone_m_ilk` okumaz')]


def deneme_tablosu():
    s = ['| DevKitC-1 | Nereye | Not |', '|---|---|---|']
    for g, n, t in DENEME:
        b = PAD[g] if g in PAD else {'5V': 'J1-21', 'G': 'J1-22, J3-1', '3V3': 'J1-1', 'USB': 'soket'}[g]
        s.append('| %s (%s) | %s | %s |' % ('`GPIO %d`' % g if g in PAD else '`%s`' % g, b, n, t))
    return '\n'.join(s)


# Devrede bacağı olmayan ama sipariş edilen parçalar
EK = [['F5–F10 yuvası', 'mini bıçak sigorta yuvası', 'KEY3568', 5, 'Keystone', '3568', '', 'LCSC C5249699; karttan 7,37 mm; fiyat okunamadı'], ['U1 soketi', 'dişi başlık 1 × 22, 2,54 mm, 8,5 mm', 'THT', 2, '[?]', '[?]', '', '']]


def liste():
    """Parça listesi: aynı değer + kılıf birleştirilir."""
    d = defaultdict(list)
    for r, q in P.items():
        if q['kilif'] not in ('TestPad', 'MODULDE', 'JP'):
            d[q['deger'], q['kilif']].append(r)
    for (deg, kil), rs in sorted(d.items(), key=lambda x: (x[0][1], x[0][0])):
        u, no, f, k = MPN.get(deg, ('', '', None, ''))
        yield [' '.join(rs), deg, kil, 0 if deg.startswith('DNP') else len(rs), u, no, '' if f is None else f, k]


if __name__ == '__main__':
    if '--deneme' in sys.argv:
        print(deneme_tablosu()); sys.exit()
    a = aglar(); h = denetle(); g, satir = durumlar()
    print('%d öğe (%d dizilir), %d ağ, %d bacak' % (len(P), sum(map(takili, P)), len(a), sum(map(len, a.values()))))
    print('\n'.join(satir)); print('\n'.join(h + g) or 'denetim temiz')
    L = list(liste()) + EK; print('fiyatı bilinen dizilen parçalar: %.0f USD; fiyatsız satır: %d' % (sum(x[3] * x[6] for x in L if x[6] != ''), sum(x[3] > 0 and x[6] == '' for x in L)))
    if '--yaz' in sys.argv:
        with open(os.path.join(BU, 'ana_devre.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f); w.writerow(['ref', 'deger', 'kilif', 'adet', 'uretici', 'uretici_no', 'birim_usd', 'kaynak']); w.writerows(L)
        with open(os.path.join(BU, 'ana_devre.net.json'), 'w', encoding='utf-8') as f: json.dump({n: ['%s-%s' % b for b in bs] for n, bs in sorted(a.items())}, f, ensure_ascii=False, indent=1)
    sys.exit(bool(h + g))
