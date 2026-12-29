#!/usr/bin/env python3
"""ZONE_F, ZONE_R, park sensörü kartı ve 4 modül kartının devresi, bacak bacak (belge: ../bolge-kartlari-sema.md).

    python3 -B elektrik/bolge/bolge_devre.py           denetler, özet + hesap + alan yazar
    python3 -B elektrik/bolge/bolge_devre.py --yaz     bolge_devre.csv (parça listesi) ve bolge_devre.net.json (ağlar) yazar

'NC' = bilerek boş bacak. dnp = yeri var, başlangıçta dizilmez (opsiyon)."""
import csv, json, math, os, re, sys
from collections import defaultdict
BU = os.path.dirname(os.path.abspath(__file__)); KOK = os.path.join(BU, '..')
sys.path[:0] = [BU, KOK]
import denetim, vpark_onerisi
from parcalar import KILIF, PARCA


class Kart:
    def __init__(s, ad, en, boy, kal=1.6):
        s.ad, s.en, s.boy, s.kal, s.P, s._say = ad, en, boy, kal, {}, defaultdict(int)

    def p(s, ref, deger, bacak, not_='', dnp=False, yuz='on'):
        assert ref not in s.P, (s.ad, ref)
        s.P[ref] = dict(deger=deger, bacak={str(k): v for k, v in bacak.items()}, not_=not_, dnp=dnp, yuz=yuz)

    def iki(s, harf, deger, a, b, **k):
        s._say[harf] += 1
        s.p('%s%d' % (harf, s._say[harf]), deger, {1: a, 2: b}, **k)

    def R(s, v, a, b, **k): s.iki('R', v, a, b, **k)
    def C(s, v, a, b='GND', **k): s.iki('C', v, a, b, **k)

    def atla(s, harf, n): s._say[harf] += n      # sökülen parçanın numarası boş kalır: öbürlerinin karttaki adı ve yeri değişmez

    def fis(s, ref, deger, hatlar, **k): s.p(ref, deger, dict(enumerate(hatlar.split(), 1)), **k)

    def aglar(s):
        a = defaultdict(list)
        for r, q in s.P.items():
            for b, n in q['bacak'].items():
                if n != 'NC': a[n].append((r, b))
        return a


# ------------------------------------------------------------------ ortak bloklar
# ESP32-S3-MINI-1 bacak ↔ GPIO (Espressif veri sayfası v1.7, tablo 3-1)
ESP_GPIO = {0: 4, 1: 5, 2: 6, 3: 7, 4: 8, 5: 9, 6: 10, 7: 11, 8: 12, 9: 13, 10: 14, 11: 15, 12: 16, 13: 17, 14: 18, 15: 19, 16: 20, 17: 21, 18: 22, 19: 23, 20: 24, 21: 25, 26: 26,
            47: 27, 33: 28, 34: 29, 48: 30, 35: 31, 36: 32, 37: 33, 38: 34, 39: 35, 40: 36, 41: 37, 42: 38, 45: 41, 46: 44}
ESP_GND = [1, 2, 42, 43] + list(range(46, 66))


def esp(k, V3, gpio):
    """gpio: {GPIO: ağ}; yazılmayan GPIO bacağı NC (yazılım giriş + aşağı çekme yapar)."""
    b = {n: 'GND' for n in ESP_GND}
    b.update({pad: gpio.get(g, 'NC') for g, pad in ESP_GPIO.items()})
    b.update({3: V3, 39: 'TXD0', 40: 'RXD0', 45: 'EN', ESP_GPIO[0]: 'IO0'})
    k.p('U1', 'ESP32-S3-MINI-1-N8', b)
    k.R('10k', V3, 'EN'); k.C('1u', 'EN'); k.R('10k', V3, 'IO0'); k.C('22u 10V', V3); k.C('100n', V3)
    k.fis('J_PROG', 'TC 1x6', '%s GND TXD0 RXD0 EN IO0' % V3, not_='programlama delikleri; başlık dizilmez')


def can(k, V3):
    k.p('U2', 'SN65HVD230DR', {1: 'CAN_TX', 2: 'GND', 3: V3, 4: 'CAN_RX', 5: 'NC', 6: 'CANL', 7: 'CANH', 8: 'CAN_RS'}, '5 = Vref çıkışı')
    k.C('100n', V3); k.R('0', 'CAN_RS', 'GND', not_='0 Ω = tam hız; 10k = eğim denetimi'); k.R('10k', V3, 'CAN_TX', not_='sıfırlamada hat çekinik kalsın')
    k.p('RT1', '120', {1: 'CANH', 2: 'CANL'}, 'hat sonu'); k.p('D1', 'PESD2CAN', {1: 'CANH', 2: 'CANL', 3: 'GND'})


# Çıkış ayarı: Vout = 1 V × (1 + 100k / RFBB)
BUCK = {'U_5F': dict(parca='LM61480RPHR', v=5.1, i=8, i_yuk=5.95, rfbb=24.3, L=4.7, bobin='XAL7070-472MEC', isat=15.2, irms=10.5, dcr=14.26),
        'U_5R': dict(parca='LM61495RPHR', v=5.1, i=10, i_yuk=6.7, rfbb=24.3, L=3.3, bobin='XAL7070-332MEC', isat=19.4, irms=11.5, dcr=9.42),
        'U_6R': dict(parca='LM62460RPHR', v=6.0, i=6, i_yuk=4.3, rfbb=20.0, L=4.7, bobin='XAL7070-472MEC', isat=15.2, irms=10.5, dcr=14.26)}
FSW = 400e3


def buck_hesap(ad, vmax=12.6):
    """SNVSBZ4A denklem 5 ve 6 (400 kHz)."""
    b = BUCK[ad]; v = 1 + 100 / b['rfbb']
    dalga = (vmax - v) * v / (vmax * FSW * b['L'] * 1e-6)
    return dict(v=v, dalga=dalga, oran=dalga / b['i'], Lmin=v / (FSW * .6 * b['i']) * 1e6, tepe=b['i_yuk'] + dalga / 2, bobin_W=b['i_yuk'] ** 2 * b['dcr'] / 1000)


def buck(k, ad, vin, vout, V3, dnp=False, ce=True):
    b = BUCK[ad]; n = lambda x: ad + '_' + x; o = dict(dnp=dnp)
    k.p(ad, b['parca'], {1: 'GND', 2: vin, 3: n('RB'), 4: n('CB'), 5: vout, 6: n('VCC'), 7: n('FB'), 8: 'GND', 9: n('RT'), 10: n('PG'), 11: 'GND', 12: n('VCC'), 13: vin, 14: vin, 15: 'GND', 16: n('SW')},
        '11 SPSP = GND (yayılı saat kapalı), 12 SYNC/MODE = VCC (FPWM), 13 EN = giriş', **o)
    k.p('L_' + ad, b['bobin'], {1: n('SW'), 2: vout}, **o)
    for _ in range(2):
        k.C('10u 50V', vin, **o); k.C('470n 50V', vin, **o)
    for _ in range(5): k.C('22u 25V', vout, **o)
    if ce: k.p('CE_' + ad, '220u 16V', {1: vout, 2: 'GND'}, 'polimer değil, alüminyum', **o)
    k.R('0', n('RB'), n('CB'), **o); k.C('100n 50V', n('CB'), n('SW'), **o); k.C('100n', vout, **o); k.C('1u', n('VCC'), **o)
    k.R('100k 1%', vout, n('FB'), **o); k.R('24k3 1%' if b['rfbb'] == 24.3 else '20k 1%', n('FB'), 'GND', **o)
    k.C('15p', vout, n('FF'), **o); k.R('4k99 1%', n('FF'), n('FB'), **o); k.R('40k2 1%', n('RT'), 'GND', not_='400 kHz', **o); k.R('100k', n('PG'), V3, **o)


def buck33(k, vin, V3):
    k.p('U_3', 'TPS62162DSGR', {1: 'GND', 2: vin, 3: vin, 4: 'GND', 5: 'GND', 6: V3, 7: 'U_3_SW', 8: 'NC', 9: 'GND'}, 'sabit 3,3 V: FB = AGND; 8 = PG (açık savak)')
    k.p('L_U_3', '2u2 bobin', {1: 'U_3_SW', 2: V3}); k.C('10u 16V', vin); k.C('22u 10V', V3)


def ntc(k, V3): k.R('10k 1%', V3, 'NTC0'); k.p('RN1', 'ABNTC-0603-103J-3950F-T', {1: 'NTC0', 2: 'GND'}, 'B3950; düşürücünün dibinde'); k.C('100n', 'NTC0')
def tampon(k, V5, kapi):
    """74AHCT125: kapi = 4 × (giriş ağı, çıkış ağı) ya da None (boş kapı: giriş GND, OE = VCC → çıkış kapalı)."""
    b = {14: V5, 7: 'GND'}
    for (oe, a, y), g in zip(((1, 2, 3), (4, 5, 6), (10, 9, 8), (13, 12, 11)), kapi):
        b.update({oe: 'GND', a: g[0], y: g[1]} if g else {oe: V5, a: 'GND', y: 'NC'})
        if g: k.R('100k', g[0], 'GND', not_='sıfırlamada giriş boşta kalmasın')
    k.p('U3', 'SN74AHCT125PWR', b); k.C('100n', V5)


def park_hat(k, V3, gpio_ag, hat): k.R('220', gpio_ag, hat); k.R('4k7', V3, hat)
def park_hatlari(k, V3):
    """Bir yandaki iki sensör tek telde: PARK_x1 = 1 ve 2, PARK_x3 = 3 ve 4 (../park-hatti.md). PARK1 ve PARK3 uçları boş."""
    for i in (0, 2): park_hat(k, V3, 'P%d_G' % i, 'PARK_%s%d' % (k.ad[-1], i + 1)); k.atla('R', 2)
def ledcikis(k, y, hat): k.R('330', y, hat)
def kapak(k, V3, g, hat): k.R('10k', V3, hat); k.R('1k', hat, g); k.C('100n', g)
def servo(k, g, hat): k.R('100k', g, 'GND'); k.R('220', g, hat, not_='3,3 V darbe (T)')
def tani(k, vbat, V5, V3):
    """Kart üstü tanı ışıkları (pi/bolge/src/tani.h). LED: 1 = anot, 2 = katot. En sonda çağrılır: direnç numaraları kaymasın."""
    for i, (renk, ohm, kay, n) in enumerate((('yeşil', '10k', vbat, '12 V var'), ('yeşil', '2k2', V5, '5 V var'), ('yeşil', '1k', V3, '3,3 V var'), ('sarı', '1k', 'TANI_V', 'veri'), ('kırmızı', '2k2', 'TANI_A', 'arıza')), 1):
        k.p('LD%d' % i, 'LED ' + renk, {1: 'LD%d_A' % i, 2: 'GND'}, n); k.R(ohm, kay, 'LD%d_A' % i)


def genisleme(k, V5, V3, fis='NF 2x4 L', **a):
    """Sensör demetinin fişi (bolge-kartlari-sema.md § 10): zemin sensörü, kızılötesi alıcı ve dört park sensörü. Kendi I2C ve UART hattı: bozuk sensör kartın öbür işlerini tutamaz. Göz sırası: ../park-hatti.md. tani()'den sonra çağrılır."""
    z = k.ad[-1]; h = lambda x: '%s_%s' % (z, x); v = 'V5_EK' + z
    k.fis(z + '_EK', fis, ' '.join((v, 'GND', h('EKSDA'), 'VPARK_' + z, 'PARK_%s1' % z, 'PARK_%s3' % z, h('EKSCL'), h('EKRX'))), not_='sensör demeti; 4. göz 12 V (VPARK), sinyaller 3,3 V', **a)
    k.p('PTC2', 'PTC 0,5 A 1206', {1: V5, 2: v}, 'genişleme fişi 5 V'); k.C('10u 16V', v)
    for x in ('SDA', 'SCL', None, 'RX'):
        if x: k.R('100', 'EK%s_G' % x, h('EK' + x))
        else: k.atla('R', 1)      # TX'in fişte gözü kalmadı
    k.R('4k7', V3, 'EKSDA_G'); k.R('4k7', V3, 'EKSCL_G')


EK_GPIO = lambda son: {35: 'EKSDA_G', 36: 'EKSCL_G', son: 'EKRX_G'}      # hem MINI-1'de hem ilk denemedeki DevKitC-1'de bacağa çıkan uçlar; 26, 33, 34 yalnız MINI-1'de, boş bırakıldı; 37 (EK_TX) boş: fişte gözü yok


def girisler(k, vbat, vpark):
    k.p('D2', 'SMBJ16A', {1: vbat, 2: 'GND'}); k.C('100n 50V', vbat)
    k.p('PTC1', 'MF-MSMF050-2', {1: vbat, 2: vpark}, 'park sensörü V+'); k.C('10u 50V', vpark)


# ------------------------------------------------------------------ ZONE_F
X9 = 'V3_F GND F_SDA F_SCL GND PWR_BTN BTN_LED GND USB_DP USB_DN GND NC'      # 2×6 kart–kart: 180° dönükse 3,3 V pimi tıpalı deliğe denk gelir


def zone_f():
    k = Kart('ZONE_F', 70, 45); V5, V3 = 'V5_F', 'V3_F'
    A = dict(yuz='arka')      # bütün kablolar alt yüzde, kenardan dışarı bakar; üst yüzde yalnız burun panelinin soketi (burun-istif.md)
    k.fis('X1', '43045-0800', 'VBAT_F GND CANH PWR_BTN VBAT_F GND CANL NC', not_='8 = DRIVE_EN: bölge kartı kullanmıyor', **A)
    k.fis('X9', 'SSW 2x6', X9, not_='BURUN kartı üstüne oturur; 12. delik tıpalı (PK-06-N): panel ters takılamaz'); k.fis('F_L1', 'NF 1x5 yatık', 'V5_F V5_F GND GND LED_V', **A)
    k.fis('F_E1', 'servo 1x3', 'GND V5_F KALKAN_PWM', dnp=True, **A); k.p('PTC3', 'PTC 0,5 A 1206', {1: V5, 2: 'V5_NIS'}, 'tabanca telinde kısa devre 26 AWG’yi yakmasın: 5 V düşürücü 8–10 A verebilir'); k.fis('F_E5', 'NF 2x3 L yatık', 'V5_NIS GND IR_TX NC NC AIM', **A); k.fis('F_LID', 'NF 1x2', 'LID_BURUN GND', dnp=True, **A)
    girisler(k, 'VBAT_F', 'VPARK_F'); buck(k, 'U_5F', 'VBAT_F', V5, V3); buck33(k, V5, V3)
    esp(k, V3, {1: 'CAN_TX', 2: 'CAN_RX', 9: 'NTC0', 4: 'LED0_G', 11: 'SRV0_G', 12: 'AIM_G', 13: 'IR_G', 42: 'TANI_V', 47: 'TANI_A', 15: 'BTN0', 16: 'BTNLED_G', 17: 'LID0_G', 5: 'F_SDA', 6: 'F_SCL',
                7: 'P0_G', 10: 'P2_G', 19: 'DN_G', 20: 'DP_G', **EK_GPIO(38)})
    can(k, V3); ntc(k, V3); tampon(k, V5, [('LED0_G', 'LED0_Y'), ('SRV0_G', 'SRV0_Y'), None, None])
    ledcikis(k, 'LED0_Y', 'LED_V'); k.R('220', 'SRV0_Y', 'KALKAN_PWM')
    k.R('100k', 'IR_G', 'GND'); k.R('100', 'IR_G', 'IR_TX'); k.R('100k', 'AIM_G', 'GND'); k.R('100', 'AIM_G', 'AIM')
    k.p('D3', 'BAT54', {1: 'BTN0', 2: 'NC', 3: 'PWR_BTN'}, 'anot GPIO15 ucunda'); k.R('10k', V3, 'BTN0'); k.R('150', 'BTNLED_G', 'BTN_LED')
    k.R('4k7', V3, 'F_SDA'); k.R('4k7', V3, 'F_SCL'); k.R('22', 'DP_G', 'USB_DP'); k.R('22', 'DN_G', 'USB_DN'); kapak(k, V3, 'LID0_G', 'LID_BURUN')
    park_hatlari(k, V3)
    tani(k, 'VBAT_F', V5, V3); genisleme(k, V5, V3, **A)
    return k


# ------------------------------------------------------------------ ZONE_R
def zone_r():
    k = Kart('ZONE_R', 80, 47); V5, V3 = 'V5_R', 'V3_R'; A = dict(yuz='arka')
    k.fis('X2', '43045-0800', 'VBAT_R GND CANH NC VBAT_R GND CANL NC', not_='4 = PWR_BTN, 8 = DRIVE_EN: kullanılmıyor', **A); k.fis('R_L4', 'NF 1x5 yatık', 'V5_R V5_R GND GND LED_S')
    for s in 'LR':
        k.fis('X4' + s, 'NF 2x3 %s yatık' % s, 'V6_R GND FIN_PWM_%s V5_X4%s GND LED_F%s' % (s, s, s), **A)
        k.p('F_X4' + s, '0451002.MRL', {1: V5, 2: 'V5_X4' + s}); k.p('CE_X4' + s, '220u 16V D6,3', {1: 'V5_X4' + s, 2: 'GND'}, 'yüzgeç LED kondansatörü; Ø 8 sığmıyor')
    k.fis('R_E2', 'servo 1x3', 'GND V6_R FREN_PWM', dnp=True); k.fis('R_E8', 'servo 1x3', 'GND V6_R KAPAK_PWM', dnp=True)
    k.fis('R_LID', 'NF 1x3', 'LID_SERVIS GND LID_SARJ', dnp=True); k.fis('R_TC', 'NF 2x2 L', 'V3_R GND R_SDA R_SCL', dnp=True)
    girisler(k, 'VBAT_R', 'VPARK_R'); buck(k, 'U_5R', 'VBAT_R', V5, V3); buck33(k, V5, V3); buck(k, 'U_6R', 'VBAT_R', 'V6_R', V3, dnp=True, ce=False)
    k.p('CE_V6', '470u 16V', {1: 'V6_R', 2: 'GND'}, 'U_6R’nin toplu kondansatörü de bu; ayrı 220 µF sığmıyor', dnp=True)
    esp(k, V3, {1: 'CAN_TX', 2: 'CAN_RX', 9: 'NTC0', 4: 'LED0_G', 5: 'LED1_G', 6: 'LED2_G', 11: 'SRV0_G', 12: 'SRV1_G', 13: 'SRV2_G', 10: 'SRV3_G', 15: 'LID0_G', 42: 'TANI_V', 47: 'TANI_A', 16: 'LID1_G',
                17: 'R_SDA', 18: 'R_SCL', 38: 'P0_G', 40: 'P2_G', 19: 'USB_DN', 20: 'USB_DP', **EK_GPIO(14), 33: 'KIT0_G', 34: 'KIT1_G'})
    k.fis('TP_USB', 'ölçüm pedi x3', 'USB_DP USB_DN GND', not_='USB fişi yok; ilk yükleme J_PROG ya da bu pedlerden')
    can(k, V3); ntc(k, V3); tampon(k, V5, [*(('LED%d_G' % i, 'LED%d_Y' % i) for i in range(3)), None])      # 4. kapı ve GPIO21 boş: şarj halkası stop bandının ucundan beslenir
    for i, h in enumerate(('LED_S', 'LED_FL', 'LED_FR')): ledcikis(k, 'LED%d_Y' % i, h)
    for i, h in enumerate(('FREN_PWM', 'FIN_PWM_L', 'FIN_PWM_R', 'KAPAK_PWM')): servo(k, 'SRV%d_G' % i, h)
    k.R('4k7', V3, 'R_SDA'); k.R('4k7', V3, 'R_SCL'); kapak(k, V3, 'LID0_G', 'LID_SERVIS'); kapak(k, V3, 'LID1_G', 'LID_SARJ')
    park_hatlari(k, V3)
    tani(k, 'VBAT_R', V5, V3); genisleme(k, V5, V3, 'NF 2x4 L yatık', **A)
    k.fis('R_KIT', 'lehim pedi x3', 'GND KIT_A KIT_B', not_='kit tanıma: araç tarafındaki iki manyetik anahtar (reed) toprağa çeker; ESP32 dahili yukarı çekme, okuma ters')
    k.R('1k', 'KIT0_G', 'KIT_A'); k.R('1k', 'KIT1_G', 'KIT_B')
    return k


# ------------------------------------------------------------------ park sensörü (12 adet, Ø15 mm)
def park():
    k = Kart('PARK', 15, 15, .8); A = dict(yuz='arka')
    k.fis('J1', 'lehim pedi x3', 'VPLUS GND HAT', not_='3 telli kuyruk', **A)
    k.p('BZ1', 'UTR-1440K-TT-R', {1: 'OUTA', 2: 'OUTB'}, 'ön yüz; elle lehim')
    k.p('U1', 'TUSS4470TRTJR', {1: 'OUT3', 2: 'GND', 3: 'NCS', 4: 'SCLK', 5: 'SDI', 6: 'SDO', 7: 'IO1', 8: 'IO2', 9: 'VOUT', 10: 'V33', 11: 'INN', 12: 'INP', 13: 'GND', 14: 'GND', 15: 'OUTA', 16: 'OUTB',
        17: 'VDRV', 18: 'FLT', 19: 'OUT4', 20: 'VPWR', 21: 'GND'}, '21 = alt ped', **A)
    k.p('U2', 'STM32C011F6U6TR', {1: 'ADR', 2: 'V33', 3: 'GND', 4: 'NRST', 5: 'VOUT', 6: 'SCLK', 7: 'SDI', 8: 'NC', 9: 'NCS', 10: 'OUT4', 11: 'SDO', 12: 'OUT3', 13: 'IO2', 14: 'NC', 15: 'NC', 16: 'SWDIO', 17: 'SWCLK',
        18: 'HAT_M', 19: 'IO1', 20: 'NC'}, 'HAT = PB6: USART1_TX tek telli seri ya da TIM1_CH3, açık savak, 5 V’a dayanıklı (DS13866 Rev 5, tablo 12 ve 15); ADR = PC15 (LSE takılı değil, sıradan giriş), dahili yukarı direnç açılır', **A)
    k.p('U3', 'TPS70933DRVR', {1: 'V33', 2: 'NC', 3: 'GND', 4: 'VPLUS', 5: 'NC', 6: 'VPLUS', 7: 'GND'}, **A)
    o = A
    k.C('1u 25V', 'VPLUS', **o); k.C('2u2 10V', 'V33', **o); k.R('10', 'VPLUS', 'VPWR', **o); k.C('100n 50V', 'VPWR', **o); k.C('2u2 25V', 'VDRV', **o); k.C('10n 0402', 'V33', **o); k.C('100n 0402', 'V33', **o)
    k.R('200 1/4W', 'OUTA', 'INP_R', **o); k.C('330p 50V 0402', 'INP_R', 'INP', **o); k.C('100n 0402', 'INN', **o); k.C('15n 0402', 'FLT', **o); k.C('100n 0402', 'NRST', **o)
    k.R('10k 0402', 'V33', 'NCS', **o); k.R('10k 0402', 'V33', 'IO1', not_='açılışta sürücü kapalı', **o); k.R('100 0402', 'HAT', 'HAT_M', **o)
    k.R('0 0402', 'ADR', 'GND', not_='adres: boş = A (F1 F3 R1 R3 ve yanlar), dizili = B (F2 F4 R2 R4); ../park-hatti.md', dnp=True, **o)
    k.fis('TP_SWD', 'ölçüm pedi x3 küçük', 'SWDIO SWCLK NRST', **A)
    return k


# ------------------------------------------------------------------ modül kartları
def yan(s, p1, p2):
    """İki yan sensör tek 1×4 fişte (P1), veri telleri ayrı."""
    k = Kart('YAN_' + s, 45, 18); v = 'V5_X3' + s
    k.fis('X3' + s, 'NF 2x4 %s yatık' % s, '%s GND LED_Y%s %s %s GND VPARK_M %s' % (v, s, p1, v, p2)); k.fis('Y%s_P1' % s, 'NF 1x4', 'VPARK_M GND %s %s' % (p1, p2))
    k.fis('Y%s_LED' % s, 'lehim pedi x3', '%s GND LED_Y%s_S' % (v, s)); k.R('330', 'LED_Y' + s, 'LED_Y%s_S' % s); k.p('CE1', '220u 16V', {1: v, 2: 'GND'}); k.C('100n', v); k.C('10u 50V', 'VPARK_M')
    return k


def burun():
    k = Kart('BURUN', 60, 24.5)      # 22 mm + arka sağ köşede 2,5 mm’lik kulak: dikme deliği kenara 1,5 mm düşüyordu
    k.fis('X9', 'TSW 2x6', X9, yuz='arka', not_='erkek başlık kartın altında, ZONE_F’nin soketine iner; 12. pim kesik'); k.fis('J_OLED', 'SSD1306 0,91"', 'GND V3_F F_SCL F_SDA', not_='hazır modül; bacak sırası modülden modüle değişir [?]')
    k.fis('J_DUGME', 'ana düğme (LED’li)', 'PWR_BTN GND BTN_LED GND', not_='1–2 anahtar, 3 LED artı, 4 LED eksi'); k.C('100n', 'V3_F')
    k.p('J_USB', 'USB4105-GF-A', {'A1': 'GND', 'A12': 'GND', 'B1': 'GND', 'B12': 'GND', 'A4': 'VBUS', 'A9': 'VBUS', 'B4': 'VBUS', 'B9': 'VBUS', 'A5': 'CC1', 'B5': 'CC2', 'A6': 'USB_DP', 'B6': 'USB_DP', 'A7': 'USB_DN', 'B7': 'USB_DN',
        'A8': 'NC', 'B8': 'NC', 'S': 'GND'}, 'VBUS aracı beslemez')
    k.R('5k1', 'CC1', 'GND'); k.R('5k1', 'CC2', 'GND'); k.p('U1', 'USBLC6-2SC6', {1: 'USB_DP', 2: 'GND', 3: 'USB_DN', 4: 'USB_DN', 5: 'VBUS', 6: 'USB_DP'}); k.C('100n', 'VBUS')
    return k


def port():
    k = Kart('PORT', 52, 23.4); h = 'CHG_P BAL_BP BAL_B2 BAL_B1 BAL_BN CHG_N NC CHG_PRESENT_N'
    k.fis('X5', 'NF 1x8 yatık', h, yuz='arka'); k.fis('PORT_FIS', 'Adafruit 5470', h, not_='9 pim, 8 hat: CHG_P ve CHG_N çift pim; 7. hattın pimi yok'); k.fis('R_HALKA', 'lehim pedi x3', 'V5_R GND LED_RING', not_='stop bandından gelen halka kuyruğu')
    k.p('PTC1', 'PTC 0,5 A 1206', {1: 'V5_R', 2: 'V5_HALKA'}, 'halkada kısa devre stop lambasının 5 V’unu düşürmesin')
    for i in range(1, 9):
        k.p('LD%d' % i, 'WS2812B-2020', {1: 'D%d' % i if i < 8 else 'NC', 2: 'GND', 3: 'D%d' % (i - 1) if i > 1 else 'LED_RING', 4: 'V5_HALKA'}); k.C('100n 0402', 'V5_HALKA')
    k.C('10u 16V', 'V5_HALKA')
    return k


def kartlar():
    return {k.ad: k for k in (zone_f(), zone_r(), park(), yan('L', 'PARK_SFL', 'PARK_SRL'), yan('R', 'PARK_SRR', 'PARK_SFR'), burun(), port())}


# ------------------------------------------------------------------ denetim
# yonga: (besleme bacakları, toprak bacakları, giriş bacakları)
YONGA = {'ESP32-S3-MINI-1-N8': ('3', '1 2 42 43', '4 45'), 'SN65HVD230DR': ('3', '2', '1 8'), 'SN74AHCT125PWR': ('14', '7', '1 2 4 5 9 10 12 13'), 'TPS62162DSGR': ('2', '1 4 9', '3 5 6'),
         'LM61480RPHR': ('2 14', '1 8 15', '7 9 11 12 13'), 'TUSS4470TRTJR': ('10 20', '2 13 14 21', '3 4 5 7 8 11 12'), 'STM32C011F6U6TR': ('2', '3', '4 5 10 11 12'), 'TPS70933DRVR': ('6', '3 7', '4'),
         'SHT40-AD1B-R2': ('3', '4', '2'), 'USBLC6-2SC6': ('5', '2', ''), 'WS2812B-2020': ('4', '2', '3')}
YONGA['LM61495RPHR'] = YONGA['LM62460RPHR'] = YONGA['LM61480RPHR']
YASAK = {0, 3, 45, 46, 19, 20, 26}
# pinler.h adı → aynı kartın fişinde ulaşması gereken hat (None: kart içi, ağ adı ayrıca denetlenir)
UC = {'ZONE_F': dict(CAN_TX='CAN_TX', CAN_RX='CAN_RX', NTC0='NTC0', LED0='LED_V', SERVO0='KALKAN_PWM', LASER='AIM', IR_TX='IR_TX', MASTER='PWR_BTN', BTN_LED='BTN_LED', LID0='LID_BURUN', TANI_VERI='LD4_A', TANI_ARIZA='LD5_A', SDA='F_SDA', SCL='F_SCL', EK_SDA='F_EKSDA', EK_SCL='F_EKSCL', EK_RX='F_EKRX',
                     PARK0='PARK_F1', PARK2='PARK_F3'),
      'ZONE_R': dict(CAN_TX='CAN_TX', CAN_RX='CAN_RX', NTC0='NTC0', LED0='LED_S', LED1='LED_FL', LED2='LED_FR', SERVO0='FREN_PWM', SERVO1='FIN_PWM_L', SERVO2='FIN_PWM_R', SERVO3='KAPAK_PWM', LID0='LID_SERVIS', TANI_VERI='LD4_A', TANI_ARIZA='LD5_A',
                     LID1='LID_SARJ', SDA='R_SDA', SCL='R_SCL', EK_SDA='R_EKSDA', EK_SCL='R_EKSCL', EK_RX='R_EKRX', KIT0='KIT_A', KIT1='KIT_B', PARK0='PARK_R1', PARK2='PARK_R3')}
BOS_GPIO = {('ZONE_R', 'FAN0_PWM'), ('ZONE_R', 'FAN0_TACH'),                 # yedek fan: fişi yok
            *((z, p) for z in ('ZONE_F', 'ZONE_R') for p in ('PARK1', 'PARK3', 'EK_TX'))}      # sade kablo düzeni: iki park sensörü tek telde, EK fişinde TX gözü yok
BOS_FIS = {('ZONE_F', 'X1', 'DRIVE_EN'), ('ZONE_R', 'X2', 'DRIVE_EN'), ('ZONE_R', 'X2', 'PWR_BTN')}   # hat kartta kullanılmıyor
RAY = re.compile(r'^(GND|VBAT|V5|V6|V3|VPARK|VPLUS|VPWR|VDRV|VBUS)')


def oku_pinler(metin=None):
    """pinler.h → {kart: {ad: GPIO}}"""
    if metin is None:
        with open(os.path.join(KOK, '..', 'pi', 'bolge', 'pinler.h')) as c: metin = c.read()
    metin = re.sub(r'(?ms)^#if defined\(HAT_UART\)$.*?^#endif$', '', metin)      # beyin kartı: yalnız hazır kartta (ZONE_M + ILK_DENEME) derlenir, bu kartlarda yok
    ortak, blok, son = {}, {}, None
    for s in metin.splitlines():
        m = re.match(r'#(?:el)?if defined\((ZONE_\w)\)', s)
        if m: son = blok[m[1]] = {}
        elif re.match(r'#(else|endif)', s): son = None if blok else son
        m = re.match(r'\s*#define PIN_(\w+)\s+(-?\d+)', s)
        if m and int(m[2]) >= 0: (ortak if son is None else son)[m[1]] = int(m[2])
    return {z: {**ortak, **b} for z, b in blok.items()}


def oku_netlist(kur=True):
    """netlist.json, açık kurulumlar (yapilar) uygulanmış; opsiyonların hepsi yerinde. kur=False: dosyanın kendisi."""
    with open(os.path.join(KOK, 'netlist.json')) as c: n = json.load(c)
    for y in n['yapilar'].values():
        if kur and y['acik']: denetim.yapi_kur(n, y)
    return n


def ulas(k, bas, gec):
    """bas ağından 2 bacaklı parçalarla (gec(parça) doğruysa), tampon kapısı ve diyotla ulaşılan ağlar; raylardan geçmez."""
    gor, kuy, ag = {bas}, [bas], k.aglar()
    while kuy:
        for r, b in ag[kuy.pop()]:
            q = k.P[r]; B = q['bacak']; yeni = []
            if q['deger'] == 'SN74AHCT125PWR': yeni = [B[y] for a, y in (('2', '3'), ('5', '6'), ('9', '8'), ('12', '11')) if a == b]
            elif q['deger'] == 'BAT54': yeni = [B['3'], B['1']]
            elif len(B) == 2 and gec(r, q): yeni = list(B.values())
            for n in yeni:
                if n not in gor and n != 'NC' and not RAY.match(n): gor.add(n); kuy.append(n)
    return gor


def beslenen(k):
    """Fişten gelen raylardan (ZONE_*: yalnız pil hattından) sigorta, bobin, ≤ 10 Ω direnç ve düşürücülerle beslenen ağlar."""
    v = {n for r, q in k.P.items() if q['deger'] in FISLER for n in q['bacak'].values() if RAY.match(n) and n != 'GND'} | ({'VBUS'} if k.ad == 'BURUN' else set())
    if k.ad.startswith('ZONE'): v = {'VBAT_' + k.ad[-1]}
    while True:
        y = set()
        for r, q in k.P.items():
            B = q['bacak']; d = q['deger']
            if d in ('LM61480RPHR', 'LM61495RPHR', 'LM62460RPHR') and B['2'] in v: y.add(B['16'])
            if d == 'TPS62162DSGR' and B['2'] in v: y.add(B['7'])
            if d == 'TPS70933DRVR' and B['6'] in v: y.add(B['1'])
            if len(B) == 2 and (r[:2] in ('L_', 'F_') or r[:3] == 'PTC' or (r[0] == 'R' and d in ('0', '10'))) and set(B.values()) & v: y |= set(B.values()) - {'GND', 'NC'}
        if y <= v: return v
        v |= y


FISLER = {d for d, q in PARCA.items() if q.get('fis')}


def denetle(K=None, net=None, pinler=None, yaz=False):
    K = K or kartlar(); h = []; say = defaultdict(int)
    n, oneri = vpark_onerisi.uygula(net or oku_netlist()); pinler = pinler or oku_pinler()
    for k in K.values():
        ag = k.aglar()
        for a, l in ag.items():
            if len(l) < 2: h.append('TEK %s: %s yalnız %s' % (k.ad, a, l[0]))
        for r, q in k.P.items():
            B = q['bacak']; d = q['deger']
            if d not in PARCA: h.append('PARCA %s %s: %s listede yok' % (k.ad, r, d)); continue
            if PARCA[d]['kilif'] not in KILIF: h.append('KILIF %s %s' % (k.ad, d))
            if len(B) > 1 and len(set(B.values())) == 1: h.append('KISA %s %s: bütün bacaklar %s' % (k.ad, r, B['1']))
            if PARCA[d].get('bacak') and len(B) != PARCA[d]['bacak']: h.append('BACAK %s %s: %d bacak, kılıfta %d' % (k.ad, r, len(B), PARCA[d]['bacak']))
        # yonga: besleme, toprak, boşta giriş
        v = beslenen(k)
        for r, q in k.P.items():
            if q['deger'] not in YONGA: continue
            bes, gnd, gir = (x.split() for x in YONGA[q['deger']]); B = q['bacak']; say['yonga'] += 1
            for b in bes:
                if B[b] not in v: h.append('BESLEME %s %s-%s: %s beslenmiyor' % (k.ad, r, b, B[b]))
                elif not any(x[0] == 'C' and 'GND' in k.P[x]['bacak'].values() for x, _ in ag[B[b]]): h.append('KONDANSATOR %s %s-%s: %s' % (k.ad, r, b, B[b]))
            for b in gnd:
                if B[b] != 'GND': h.append('TOPRAK %s %s-%s: %s' % (k.ad, r, b, B[b]))
            for b in gir:
                a = B[b]; surer = [x for x, y in ag.get(a, []) if x != r and x[0] != 'C'] or a in ('GND', *v) or [x for x, y in ag.get(a, []) if x == r and y != b]
                if a == 'NC' or (not surer and not (q['deger'].startswith(('STM32', 'TUSS')) and a in ('NRST', 'INN', 'INP'))): h.append('BOSTA %s %s-%s: %s' % (k.ad, r, b, a))
                elif q['deger'] == 'SN74AHCT125PWR' and a not in ('GND', *v) and not any(x[0] == 'R' and set(k.P[x]['bacak'].values()) & {'GND', *v} for x, _ in ag[a]): h.append('BOSTA %s %s-%s: %s sıfırlamada boşta' % (k.ad, r, b, a))
    # GPIO ↔ pinler.h, uçtan uca
    for z in ('ZONE_F', 'ZONE_R'):
        k = K[z]; B = k.P['U1']['bacak']; beklenen = {}
        for ad, g in pinler[z].items():
            say['gpio'] += 1; a = B[str(ESP_GPIO[g])]; beklenen[g] = ad
            if g in YASAK: h.append('YASAK %s: PIN_%s = GPIO%d' % (z, ad, g))
            if (z, ad) in BOS_GPIO:
                if a != 'NC': h.append('GPIO %s: %s yedek, %s bağlı' % (z, ad, a))
            elif ad not in UC[z]: h.append('GPIO %s: PIN_%s tanınmıyor' % (z, ad))
            elif a == 'NC' or UC[z][ad] not in ulas(k, a, lambda r, q: r[0] == 'R' and r[:2] != 'RT'): h.append('GPIO %s: PIN_%s (GPIO%d, %s) %s hattına ulaşmıyor' % (z, ad, g, a, UC[z][ad]))
        for g, pad in ESP_GPIO.items():
            if B[str(pad)] != 'NC' and g not in beklenen and g not in (0, 19, 20): h.append('GPIO %s: GPIO%d %s bağlı ama pinler.h’de yok%s' % (z, g, B[str(pad)], ' (YASAK)' if g in YASAK else ''))
        for ad in UC[z]:
            if ad not in pinler[z]: h.append('GPIO %s: PIN_%s pinler.h’de yok' % (z, ad))
    # fişler ↔ netlist.json (öneri uygulanmış hâli)
    for f in n['fisler']:
        for uc in 'ab':
            z = f[uc]['kart']
            if 'ayrilir' in f[uc]: continue                               # kablodan ayrılan kol: kartta kendi fişi yok, ayrıldığı fiş denetlenir
            if z.startswith('PARK_'): kart, ref, es = 'PARK', 'J1', {1: 'VPLUS', 2: 'GND', 3: 'HAT', 4: 'HAT'}      # çift kablo: 3. ve 4. tel iki ayrı sensörün HAT ucuna
            elif z == 'PORT_HALKA': kart, ref, es = 'PORT', 'R_HALKA', None
            elif z in K: kart, ref, es = z, f['ad'], None
            else: continue
            q = K[kart].P.get(ref)
            if not q: h.append('FIS %s: %s yok' % (kart, ref)); continue
            say['fis'] += 1
            if len(q['bacak']) != len({es[p['no']] for p in f[uc]['pimler']} if es else f[uc]['pimler']): h.append('FIS %s %s: pim sayısı' % (kart, ref))
            if z in K and kart != 'PARK' and PARCA[q['deger']].get('fis') != f['aile']: h.append('AILE %s %s: %s, netlist %s' % (kart, ref, PARCA[q['deger']].get('fis'), f['aile']))
            for p in f[uc]['pimler']:
                a = q['bacak'].get(str(p['no'])); bek = es[p['no']] if es else p['hat']; say['pim'] += 1
                if es: a = es[p['no']] if es[p['no']] in q['bacak'].values() else None
                if (kart, ref, p['hat']) in BOS_FIS: bek = 'NC'
                if bek == 'BOS': bek = p.get('kartta', 'NC')      # telsiz göz: kart ucunda hat varsa netlist adını yazar
                if a != bek and not (a == bek + '_S' and f['aile'] == 'lehim'): h.append('FARK %s %s-%d: devrede %s, netlist %s' % (kart, ref, p['no'], a, bek))
    # CAN
    ohm = [(k.ad, r) for k in K.values() for r, q in k.P.items() if set(q['bacak'].values()) == {'CANH', 'CANL'} and r[0] == 'R']
    if sorted(a for a, _ in ohm) != sorted(n['can']['sonlandirma']) or len(ohm) != 2: h.append('CAN: sonlandırma %s, netlist %s' % ([a for a, _ in ohm], n['can']['sonlandirma']))
    for a, r in ohm:
        if K[a].P[r]['deger'] != str(n['can']['ohm']) or K[a].P[r]['dnp']: h.append('CAN %s: %s' % (a, K[a].P[r]['deger']))
    # düşürücüler ↔ netlist
    el = {e['ad']: e for e in n['elemanlar']}
    for ad, b in BUCK.items():
        c = buck_hesap(ad)
        if el[ad]['parca'] not in b['parca'] or el[ad]['A'] != b['i']: h.append('REGULATOR %s: %s %s A' % (ad, el[ad]['parca'], el[ad]['A']))
        if abs(c['v'] / el[ad]['v'] - 1) > .01: h.append('REGULATOR %s: %.3f V, netlist %s V' % (ad, c['v'], el[ad]['v']))
        if b['L'] < c['Lmin'] or c['tepe'] > b['isat'] or b['i_yuk'] > b['irms'] or b['i_yuk'] > .9 * b['i']: h.append('REGULATOR %s: bobin / akım sınırı' % ad)
    if yaz:
        print('%d fiş ucu, %d pim, %d GPIO, %d yonga karşılaştırıldı; %d hata' % (say['fis'], say['pim'], say['gpio'], say['yonga'], len(h)))
        print('netlist.json’a uygulanmamış öneri: %d satır (vpark_onerisi.py)' % len(oneri))
    return h


# ------------------------------------------------------------------ alan, panel, parça listesi
def alan(k):
    """Yüz başına avlu alanı / kullanılabilir alan. Delikli fişin öbür yüzünde lehim payı 0,6 katı sayılır (T)."""
    top = dict(on=0, arka=0)
    for q in k.P.values():
        w, b, delikli = KILIF[PARCA[q['deger']]['kilif']]; o = 'arka' if q['yuz'] == 'on' else 'on'
        top[q['yuz']] += w * b
        if delikli: top[o] += .6 * w * b
    kul = math.pi * 7.5 ** 2 - 6 if k.ad == 'PARK' else k.en * k.boy - (4 * 36 if k.ad.startswith('ZONE') else 2 * 25)
    return top, kul


PANEL = dict(en=94, boy=82, ray=5, ara=2, kart=[('YAN_L', 1, 7), ('YAN_R', 48, 7), ('BURUN', 1, 27), ('PORT', 1, 53.5)])


def panel_denetle(K):
    h, q = [], [(a, x, y, x + K[a].en, y + K[a].boy) for a, x, y in PANEL['kart']]
    for i, (a, x0, y0, x1, y1) in enumerate(q):
        if x0 < 0 or x1 > PANEL['en'] or y0 < PANEL['ray'] or y1 > PANEL['boy'] - PANEL['ray']: h.append('PANEL %s taşıyor' % a)
        for b, u0, v0, u1, v1 in q[:i]:
            if x0 < u1 + PANEL['ara'] and u0 < x1 + PANEL['ara'] and y0 < v1 + PANEL['ara'] and v0 < y1 + PANEL['ara']: h.append('PANEL %s ile %s çakışıyor' % (a, b))
    return h


def liste(K):
    a = defaultdict(lambda: dict(adet=0, dnp=0, yer=[]))
    for k in K.values():
        for r, q in k.P.items():
            s = a[q['deger']]; kat = 12 if k.ad == 'PARK' else 1
            s['dnp' if q['dnp'] else 'adet'] += kat; s['yer'].append(k.ad + ':' + r)
    return a


if __name__ == '__main__':
    K = kartlar(); h = denetle(K, yaz=True) + panel_denetle(K); print('\n'.join(h) or 'HATA YOK')
    for ad in BUCK:
        c = buck_hesap(ad); print('%s: %.3f V, dalga %.2f A (%%%d), Lmin %.2f µH, bobin tepe %.1f A, bobin kaybı %.2f W' % (ad, c['v'], c['dalga'], 100 * c['oran'], c['Lmin'], c['tepe'], c['bobin_W']))
    for k in K.values():
        t, kul = alan(k); print('%-7s ön %4.0f mm² (%%%d), arka %4.0f mm² (%%%d), kullanılabilir %4.0f, parça %d' % (k.ad, t['on'], 100 * t['on'] / kul, t['arka'], 100 * t['arka'] / kul, kul, len(k.P)))
    L = liste(K); f = sum(s['adet'] * (PARCA[d]['usd'] or 0) for d, s in L.items()); print('fiyatı bilinen parçalar: %.0f USD; fiyatı bulunamayan: %s' % (f, ', '.join(d for d in L if PARCA[d]['usd'] is None)))
    if '--yaz' in sys.argv:
        with open(os.path.join(BU, 'bolge_devre.csv'), 'w', newline='') as c:
            w = csv.writer(c); w.writerow('deger uretici_no kilif takilan opsiyon_yeri birim_usd kaynak yerler'.split())
            for d, s in sorted(L.items()): w.writerow([d, PARCA[d]['no'], PARCA[d]['kilif'], s['adet'], s['dnp'], '[?]' if PARCA[d]['usd'] is None else PARCA[d]['usd'], PARCA[d]['kay'], ' '.join(s['yer'])])
        with open(os.path.join(BU, 'bolge_devre.net.json'), 'w') as c:
            json.dump({k.ad: dict(olcu_mm=[k.en, k.boy, k.kal], parca=k.P, ag={a: ['%s-%s' % x for x in l] for a, l in sorted(k.aglar().items())}) for k in K.values()}, c, ensure_ascii=False, indent=1)
    sys.exit(1 if h else 0)
