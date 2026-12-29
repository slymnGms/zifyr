#!/usr/bin/env python3
"""GÜÇ KARTI devresi, bacak bacak: guc-karti-sema.md § 2'nin makine tarafından okunan hâli. KiCad şeması ve kartı bundan üretilecek.

    python3 elektrik/kicad/guc_devre.py          denetler, özet yazar
    python3 elektrik/kicad/guc_devre.py --yaz    guc_devre.csv (parça listesi) ve guc_devre.net.json (ağlar) yazar

Bir bacağın ağı 'NC' ise bilerek boştur. Bağ parçaları (NT*) ayrı çekilen toprakları tek noktada birleştirir."""
import csv, json, os, sys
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


def guc_n(ref, g, s, d):
    p(ref, 'CSD18510Q5B', 'SON5x6', {1: s, 2: s, 3: s, 4: g, 5: d, 6: d, 7: d, 8: d})


def guc_p(ref, g, s, d):
    p(ref, 'DMP4015SPS-13', 'PowerDI5060-8', {1: s, 2: s, 3: s, 4: g, 5: d, 6: d, 7: d, 8: d})


# ---- toprak: yıldız nokta J_BAT eksi ucu
for i, n in enumerate(('GND', 'ESC_N', 'CHG_N', 'SGND'), 1):
    p('NT%d' % i, 'bağ', 'NetTie', {1: 'BAT_N', 2: n}, 'yalnız J_BAT-2 dibinde')
# ---- 2.11 fişler
p('J_BAT', 'XT60PW-M', 'XT60PW', {1: 'BAT_P', 2: 'BAT_N'})
p('J_BAL', 'S4B-XH-A', 'XH-4', {1: 'CELL_BN', 2: 'CELL_B1', 3: 'CELL_B2', 4: 'CELL_BP'})
p('J_ESC', 'XT60PW-F', 'XT60PW', {1: 'ESC_P', 2: 'ESC_N'})
p('K_MOTOR', 'SM08B-GHS-TB', 'GH-8', {1: 'V3_MOT', 2: 'GND', 3: 'SDA_M', 4: 'SCL_M', 5: 'HALL', 6: 'GND', 7: 'ESC_PWM_S', 8: 'ESC_SG', 9: 'GND'}, 'motor bölge kartına tek kablo; 9 = gövde tutma pedi')
p('J_NTC', 'SM02B-GHS-TB', 'GH-2', {1: 'NTC_PIL', 2: 'SGND', 3: 'SGND'}, '3 = gövde tutma pedi')
p('J_STEER', 'servo 1x3', 'Pin1x3', {1: 'GND', 2: 'V6_SRV', 3: 'STEER_PWM_S'}, '2 = V6_S, RS2 şöntünden sonra')
p('J_ESC_SW', 'SM03B-GHS-TB', 'GH-3', {1: 'ESC_SW_A', 2: 'NC', 3: 'ESC_SW_B', 4: 'GND'}, '3 gözlü: 2 gözlü J_NTC ile karışmasın; 4 = gövde tutma pedi')
p('X0', '15-24-7240', 'MiniFitBMI-24', {1: 'VBAT', 2: 'VBAT', 13: 'VBAT', 14: 'VBAT', 3: 'GND', 9: 'GND', 15: 'GND', 21: 'GND', 4: 'SGND', 5: 'SDA', 6: 'HALL', 7: 'ESC_PWM', 8: 'PWR_KILL_N',
   10: 'BAL_BN', 11: 'BAL_B1', 12: 'CHG_P', 16: 'V3_ANA', 17: 'SCL', 18: 'STEER_PWM', 19: 'PWR_BTN', 20: 'CHG_PRESENT_N', 22: 'CHG_N', 23: 'BAL_B2', 24: 'BAL_BP'})
R('10', 'ESC_SG', 'GND'); R('100', 'ESC_PWM', 'ESC_PWM_S'); R('2k2', 'ESC_PWM_S', 'GND', n='acil durdurma düğmesinin kontağından ≈ 2 mA geçirir (en az 1 mA ister)'); R('100', 'STEER_PWM', 'STEER_PWM_S'); R('10k', 'STEER_PWM_S', 'GND')
# ---- 2.1 pil girişi
p('F0', '0498060.M 60 A', 'MIDI', {1: 'BAT_P', 2: 'BAT_F'}); p('RS1', 'CSS4J-4026R-L500F', '4026', {1: 'BAT_F', 2: 'RS_P', 3: 'RS_N', 4: 'P'}, '0,5 mΩ; 2–3 ölçüm ucu')
p('D1', 'SMCJ16A', 'SMC', {1: 'P', 2: 'BAT_N'}); C('10u 50V', 'P', 'GND', '1210'); C('10u 50V', 'P', 'GND', '1210'); C('100n', 'P', 'GND')
p('U1', 'INA226AIDGSR', 'VSSOP-10', {1: 'GND', 2: 'V3_ANA', 3: 'TP_ALERT', 4: 'SDA', 5: 'SCL', 6: 'V3_ANA', 7: 'GND', 8: 'V_ON', 9: 'INA_N', 10: 'INA_P'})
C('100n', 'V3_ANA', 'GND'); R('10', 'RS_P', 'INA_P'); R('10', 'RS_N', 'INA_N'); C('100n', 'INA_P', 'INA_N')
R('1k', 'P', 'P_AO'); C('1u 50V', 'P_AO', 'GND', '0805')
# ---- 2.2 aç / kapa
p('U2', 'LTC2954ITS8-2', 'TSOT-23-8', {1: 'P_AO', 2: 'PB_N', 3: 'U2_ONT', 4: 'GND', 5: 'TP_INT', 6: 'U2_EN_N', 7: 'U2_PDT', 8: 'KILL_N'})
C('100n', 'P_AO', 'GND'); R('5k1', 'PWR_BTN', 'PB_N'); C('100n', 'PB_N', 'GND'); p('D4', 'PESD5V0S1BA', 'SOD-323', {1: 'PWR_BTN', 2: 'GND'}, 'çift yönlü')
C('33n', 'U2_ONT', 'GND'); C('820n', 'U2_PDT', 'GND', '0805'); R('1k', 'PWR_KILL_N', 'KILL_N'); R('100k', 'KILL_N', 'GND'); C('1n', 'KILL_N', 'GND')
nfet('Q5', 'Q5_G', 'P', 'V_ON', 'DMP4065S-7'); R('470k', 'Q5_G', 'P'); R('150k', 'Q5_G', 'U2_EN_N'); R('100k', 'V_ON', 'GND')
# ---- 2.3 elektronik dalı
p('F1', '0287020 20 A', 'ATO-yatık-3550', {1: 'P', 2: 'EV_F'}); guc_n('Q1A', 'Q1A_G', 'EV_F', 'Q1_D'); guc_n('Q1B', 'Q1B_G', 'VBAT', 'Q1_D')
p('U3', 'LM74800QDRRRQ1', 'WSON-12', {1: 'Q1A_G', 2: 'EV_F', 3: 'Q1_D', 4: 'Q1_D', 5: 'U3_OV', 6: 'U3_EN', 7: 'GND', 8: 'Q1B_G', 9: 'VBAT', 10: 'Q1_D', 11: 'U3_CAP', 12: 'Q1_D', 13: 'NC'}, '13 = alt pad (RTN): boşta')
R('0', 'U3_OV', 'GND'); R('DNP', 'U3_OV', 'Q1_D', n='boş yer'); R('56k 1%', 'V_ON', 'U3_EN', n='düşük gerilim kesmesi: 7,5 V altında kapatır, 8,1 V üstünde açar'); R('10k 1%', 'U3_EN', 'GND'); R('1k', 'Q1B_G', 'Q1B_RC'); C('47n', 'Q1B_RC', 'GND')
C('100n', 'Q1_D', 'GND'); C('470n', 'U3_CAP', 'Q1_D'); p('D5', 'SMBJ16A', 'SMB', {1: 'VBAT', 2: 'GND'}); C('10u 50V', 'VBAT', 'GND', '1210'); C('100n', 'VBAT', 'GND')
# ---- 2.4 çekiş dalı
nfet('Q6', 'Q6_G', 'V_ON', 'V_ESC_ON', 'DMP4065S-7'); R('100k', 'Q6_G', 'V_ON'); R('33k', 'Q6_G', 'Q8_D'); nfet('Q8', 'CHG_PRESENT_N', 'Q8_S', 'Q8_D'); R('2k2', 'V_ESC_ON', 'GND', '0805')
p('D2', 'B140-13-F', 'SMA', {1: 'OND_K', 2: 'V_ESC_ON'}, '1 = katot'); R('47 2W', 'OND_K', 'OND_R', '2512'); R('47 2W', 'OND_K', 'OND_R', '2512'); p('PTC1', '1812L020PR', '1812', {1: 'OND_R', 2: 'ESC_P'})
p('U4', 'LM74502DDFR', 'SOT-23-8', {1: 'U4_EN', 2: 'GND', 3: 'NC', 4: 'U4_VCAP', 5: 'P', 6: 'Q2_G', 7: 'GND', 8: 'U4_SRC'})
R('100k', 'ESC_P', 'U4_EN'); R('27k', 'U4_EN', 'GND'); C('470n', 'U4_EN', 'GND'); p('D3', 'BAT54', 'SOT-23', {1: 'U4_EN', 2: 'NC', 3: 'V_ESC_ON'}); C('1u 25V', 'U4_VCAP', 'P'); C('100n', 'P', 'GND')
for h in 'ABCD':
    guc_n('Q2' + h, 'Q2%s_G' % h, 'ESC_P', 'P'); R('4R7', 'Q2_G', 'Q2%s_G' % h)
R('100', 'Q2_G', 'Q2_RC'); C('47n', 'Q2_RC', 'GND'); R('22', 'U4_SRC', 'ESC_P'); R('2M2', 'Q2_G', 'ESC_P')
for k in ('D8x11.5-dik',) * 2:                                            # dik: yatıklar gerçek kılıflarla sığmıyor (12 mm sınır); ESC_P bakırı ESC_N düzleminin üstünden arkaya gider
    C('470u 25V', 'ESC_P', 'ESC_N', k); C('10u 50V', 'ESC_P', 'ESC_N', '1210')
# ---- 2.5 direksiyon 5,4 V
p('F4', '0451004.MRL 4 A', '2410', {1: 'VBAT', 2: 'V6S_IN'})
p('U5', 'LM62460RPHR', 'VQFN-16', {1: 'GND', 2: 'V6S_IN', 3: 'U5_RB', 4: 'U5_CB', 5: 'V6_S', 6: 'U5_VCC', 7: 'U5_FB', 8: 'GND', 9: 'U5_RT', 10: 'U5_PG', 11: 'GND', 12: 'U5_VCC', 13: 'V6S_IN', 14: 'V6S_IN', 15: 'GND', 16: 'U5_SW'})
for _ in range(2):
    C('10u 50V', 'V6S_IN', 'GND', '1210'); C('470n 50V', 'V6S_IN', 'GND')
R('0', 'U5_RB', 'U5_CB'); C('100n', 'U5_CB', 'U5_SW'); C('100n', 'V6_S', 'GND'); C('1u', 'U5_VCC', 'GND'); R('100k 1%', 'V6_S', 'U5_FB'); R('22k6 1%', 'U5_FB', 'GND'); C('15p', 'V6_S', 'U5_FF'); R('4k99', 'U5_FF', 'U5_FB')
R('40k2', 'U5_RT', 'GND'); R('10k', 'U5_PG', 'V3_ANA'); p('L1', 'XAL7070-472', 'XAL7070', {1: 'U5_SW', 2: 'V6_S'})
for _ in range(4):
    C('47u 16V', 'V6_S', 'GND', '1210')
C('470u 25V', 'V6_S', 'GND', 'D8x11.5-dik')                              # dik: U5'in çıkışına yakın yatık yer yok
# ---- 2.6 şarj yolu
guc_p('Q3A', 'Q3AB_G', 'Q3_S', 'CHG_P'); guc_p('Q3B', 'Q3AB_G', 'Q3_S', 'Q3_M'); guc_p('Q3C', 'Q3C_G', 'Q3_M', 'CHG_F'); p('F3', '0297005 5 A', 'MINI-yatık-3549', {1: 'CHG_F', 2: 'P'})
R('100k', 'Q3AB_G', 'Q3_S'); R('33k', 'Q3AB_G', 'Q9_D'); R('100k', 'Q3C_G', 'Q3_M'); R('33k', 'Q3C_G', 'Q12_D'); p('D6', 'SMBJ16A', 'SMB', {1: 'CHG_P', 2: 'CHG_N'}); C('100n', 'CHG_P', 'CHG_N')
nfet('Q9', 'GATE_OK', 'GND', 'Q9_D'); R('220k', 'V33C', 'GATE_OK'); C('1u', 'GATE_OK', 'GND'); nfet('Q10', 'CHG_PRESENT_N', 'GND', 'GATE_OK'); nfet('Q11', 'CHG_KES', 'GND', 'GATE_OK'); R('100k', 'CHG_KES', 'GND')
nfet('Q12', 'OV_OK', 'Q13_D', 'Q12_D'); nfet('Q13', 'V33C', 'GND', 'Q13_D'); R('2M2', 'CELL_BP', 'OV_OK'); R('2M2', 'OV_OK', 'GND'); C('1n', 'OV_OK', 'GND'); nfet('Q14', 'OV_OUT', 'GND', 'OV_OK'); R('100k', 'OV_OUT', 'GND')
R('1M', 'V33A', 'CHG_PRESENT_N'); C('1n', 'CHG_PRESENT_N', 'GND'); p('D7', 'PESD15VL1BA', 'SOD-323', {1: 'CHG_PRESENT_N', 2: 'GND'}, 'çift yönlü, 15 V, ≤ 50 nA')
nfet('Q7', 'V33C_G', 'V33A', 'V33C', 'DMG2305UX-7'); R('1M', 'V33C_G', 'V33A'); p('D8', 'BAS116', 'SOT-23', {1: 'V33C_G', 2: 'NC', 3: 'CHG_PRESENT_N'}, 'Schottky OLMAZ: sıcakta sızar, 1 MΩ’luk hattı düşürür, sürerken ESC kesilir'); nfet('Q15', 'Q15_G', 'GND', 'V33C_G'); R('100k', 'V_ON', 'Q15_G'); R('100k', 'Q15_G', 'GND')
# ---- 2.7 hücre aşırı gerilimi
p('U7', 'BQ294700DSGR', 'WSON-8', {1: 'U7_VDD', 2: 'U7_VDD', 3: 'U7_V3', 4: 'U7_V2', 5: 'U7_V1', 6: 'CELL_BN', 7: 'U7_CD', 8: 'OV_OUT', 9: 'CELL_BN'}, '9 = alt pad')
R('100', 'CELL_BP', 'U7_VDD'); C('100n', 'U7_VDD', 'CELL_BN'); R('1k', 'CELL_BP', 'U7_V3'); R('1k', 'CELL_B2', 'U7_V2'); R('1k', 'CELL_B1', 'U7_V1'); C('100n', 'U7_V3', 'U7_V2'); C('100n', 'U7_V2', 'U7_V1'); C('100n', 'U7_V1', 'CELL_BN'); C('100n', 'U7_CD', 'CELL_BN')
for n in ('BP', 'B2', 'B1', 'BN'):
    p('F_' + n, '0451001.MRL 1 A', '2410', {1: 'CELL_' + n, 2: 'BAL_' + n})
# ---- 2.8 sıcaklık penceresi
p('U6', 'TLV7042DGKR', 'VSSOP-8', {1: 'GATE_OK', 2: 'NTC_PIL', 3: 'TH_C', 4: 'SGND', 5: 'NTC_PIL', 6: 'TH_H', 7: 'GATE_OK', 8: 'V33C'}); C('100n', 'V33C', 'SGND')
R('10k 0,1%', 'V33C', 'NTC_PIL'); C('100n', 'NTC_PIL', 'SGND'); R('22k6 0,1%', 'V33C', 'TH_C'); R('46k4 0,1%', 'TH_C', 'TH_H'); R('30k1 0,1%', 'TH_H', 'SGND')
nfet('Q16', 'Q16_G', 'AIN3', 'NTC_PIL'); R('100k', 'V_ON', 'Q16_G'); R('150k', 'Q16_G', 'GND')
# ---- 2.9 ölçüm ve kumanda
p('U8', 'ADS1115IDGS', 'VSSOP-10', {1: 'GND', 2: 'TP_RDY', 3: 'GND', 4: 'AIN0', 5: 'AIN1', 6: 'AIN2', 7: 'AIN3', 8: 'V3_ANA', 9: 'SDA', 10: 'SCL'}); C('100n', 'V3_ANA', 'GND')
for i, (h, ust) in enumerate((('CELL_B1', ('10k 0,1%',)), ('CELL_B2', ('30k 0,1%',)), ('CELL_BP', ('30k 0,1%', '10k 0,1%')))):
    n = 'BOL%d' % i                                                       # BSS8402DW: 1 S1, 2 G1, 3 D2, 4 S2, 5 G2, 6 D1; 1 = N, 2 = P kanal (Diodes DS30380, s. 1)
    p('QD%d' % (i + 1), 'BSS8402DW-7-F', 'SOT-363', {1: 'GND', 2: 'BOL_AC', 3: n, 4: h, 5: n + '_G', 6: n + '_G'})
    R('100k', n + '_G', h)
    if len(ust) == 2:
        R(ust[0], n, n + '_A'); R(ust[1], n + '_A', 'AIN%d' % i)
    else:
        R(ust[0], n, 'AIN%d' % i)
    R('10k 0,1%', 'AIN%d' % i, 'GND'); C('100n', 'AIN%d' % i, 'GND')
C('100n', 'AIN3', 'GND')
p('U9', 'TCA9534PWR', 'TSSOP-16', {1: 'GND', 2: 'GND', 3: 'GND', 4: 'CHG_KES', 5: 'BOL_AC', 6: 'U5_PG', 7: 'ESC_VAR', 8: 'GND', 9: 'CHG_VAR', 10: 'ESC_SW_ON', 11: 'U9_P6', 12: 'U9_P7', 13: 'NC', 14: 'SCL', 15: 'SDA', 16: 'V3_ANA'})
C('100n', 'V3_ANA', 'GND'); R('100k', 'BOL_AC', 'GND'); R('100k', 'ESC_P', 'ESC_VAR'); R('39k', 'ESC_VAR', 'GND'); R('100k', 'CHG_P', 'CHG_VAR'); R('39k', 'CHG_VAR', 'GND'); R('100k', 'ESC_SW_ON', 'GND'); R('100k', 'U9_P7', 'GND')
_say['R'] += 1      # numarası atlanan direnç eski BEC bölücüsüydü; sonrakilerin adı değişmesin
R('75k', 'U9_P6', 'GND', n='boş giriş; ESC’nin uyanık olduğu motor bölge kartında ölçülür'); R('330', 'ESC_SW_ON', 'K1_A', n='LED ≈ 6 mA (T); AQY212S en çok 3 mA ister'); p('K1', 'AQY212S', 'SOP-4', {1: 'K1_A', 2: 'GND', 3: 'ESC_SW_A', 4: 'ESC_SW_B'}, 'ESC kendiliğinden açılıyorsa dizilmez')
# ---- 2.10 sürekli 3,3 V
p('U10', 'TPS70933DBVR', 'SOT-23-5', {1: 'P_AO', 2: 'GND', 3: 'NC', 4: 'NC', 5: 'V33A'}); C('1u 50V', 'P_AO', 'GND', '0805'); C('4u7', 'V33A', 'GND', '0805')
# ---- 2.12 direksiyon servosunun akımı: U1'le aynı yonga, adres 0x40 (A0 = A1 = GND). Sona eklendi, eski parçaların numarası değişmesin
p('RS2', '10m 1% 0805', '0805', {1: 'V6_S', 2: 'V6_SRV'}, 'direksiyon şöntü; 2,35 A’de 24 mV ve 55 mW')
p('U11', 'INA226AIDGSR', 'VSSOP-10', {1: 'GND', 2: 'GND', 3: 'NC', 4: 'SDA', 5: 'SCL', 6: 'V3_ANA', 7: 'GND', 8: 'V6_SRV', 9: 'V6_SRV', 10: 'V6_S'}); C('100n', 'V3_ANA', 'GND')
# ---- 2.13 ESC gücü yalnız gaz darbesi varken: darbe algılayıcı + Q17, Q8'in kaynağında seri. Sona eklendi (numaralar kaymasın)
R('100', 'ESC_PWM', 'PULS_A'); C('220n', 'PULS_A', 'PULS_B'); p('D9', 'BAV99', 'SOT-23', {1: 'GND', 2: 'PULS_OK', 3: 'PULS_B'}, '1 = alt diyotun anodu, 2 = üst diyotun katodu, 3 = orta; Schottky OLMAZ: sıcakta sızar')
C('100n', 'PULS_OK', 'GND', n='X7R; büyütme: kesme süresi uzar'); R('1M', 'PULS_OK', 'GND', n='kesme süresini belirler; açık kalırsa kart yazılımı “ESC gücü kesilmedi” der'); nfet('Q17', 'PULS_OK', 'GND', 'Q8_S')
# ---- 2.14 karttan çıkan dallar: 3,3 V akım sınırlı (100–200 mA), I2C seri dirençli ve ESD korumalı
p('U12', 'TPS22945DCKR', 'SC-70-5', {1: 'V3_MOT', 2: 'GND', 3: 'NC', 4: 'V3_ANA', 5: 'V3_ANA'}, 'K_MOTOR-1 toprağa değerse yalnız bu dal kesilir, 80 ms’de bir yeniden dener'); C('1u', 'V3_ANA', 'GND'); C('100n', 'V3_MOT', 'GND')
R('100', 'SDA', 'SDA_M'); R('100', 'SCL', 'SCL_M'); p('D10', 'PESD5V0S2BT', 'SOT-23', {1: 'SDA_M', 2: 'SCL_M', 3: 'GND'})
# ---- 2.15 araç açıkken şarj algısını sertleştirir: porttaki kir ESC'yi kesmesin. Araç kapalıyken diyot ayırır, pil beslemez
R('47k', 'V3_ANA', 'SERT_A'); p('D11', 'BAS116', 'SOT-23', {1: 'SERT_A', 2: 'NC', 3: 'CHG_PRESENT_N'}, 'Schottky OLMAZ: araç kapalıyken 1 MΩ’luk hattı boşaltır')
C('DNP', 'U3_EN', 'GND', n='boş yer: gerekirse düşük gerilim kesmesini süzer')
for n in ('Q1B_G', 'Q2_G', 'Q3AB_G', 'Q3C_G'):
    R('1k', n, n + 'T', n='yalnız ölçüm pedi için: uç kayarsa kapı kısa devre olmaz')
for i, n in enumerate(('TP_ALERT', 'TP_INT', 'TP_RDY', 'P', 'VBAT', 'ESC_P', 'V_ON', 'V33A', 'V33C', 'GATE_OK', 'OV_OK', 'GND', 'Q1B_GT', 'Q2_GT', 'Q3AB_GT', 'Q3C_GT', 'KILL_N', 'V6_S', 'CHG_PRESENT_N', 'U4_EN', 'PULS_OK'), 1):
    p('TP%d' % i, n, 'TestPad', {1: n})
for i in (1, 2):                                                            # motor dönüşüne destek: iki delik arasına 12 AWG silikon tel (bakir.TEL)
    p('W%d' % i, '12 AWG köprü teli ucu', 'TelDelik', {1: 'ESC_N'})
AKIM = {'BAT_P': 60, 'BAT_F': 60, 'P': 60, 'ESC_P': 60, 'ESC_N': 60, 'BAT_N': 60, 'EV_F': 20, 'Q1_D': 20, 'VBAT': 20, 'GND': 20, 'V6S_IN': 4, 'V6_S': 4, 'V6_SRV': 4, 'U5_SW': 7, 'CHG_P': 3, 'CHG_N': 3, 'Q3_S': 3, 'Q3_M': 3, 'CHG_F': 3,
        **{t + n: 1 for t in ('CELL_', 'BAL_') for n in ('BP', 'B2', 'B1', 'BN')}}       # A, sürekli tasarım değeri; ötekiler sinyal


def aglar():
    a = defaultdict(list)
    for r, q in P.items():
        for b, n in q['bacak'].items():
            if n != 'NC':
                a[n].append((r, b))
    return a


# netlist.json'da kablonun adı, kartta başka ad taşıyan bacaklar. Değer kartın ağıdır; buradan başka fark hatadır.
AYNI = {('J_STEER', '2'): 'V6_SRV', ('J_STEER', '3'): 'STEER_PWM_S', ('K_MOTOR', '1'): 'V3_MOT', ('K_MOTOR', '3'): 'SDA_M', ('K_MOTOR', '4'): 'SCL_M', ('K_MOTOR', '7'): 'ESC_PWM_S', ('K_MOTOR', '9'): 'GND',      # 100 Ω seri direncin fiş tarafı
        ('J_NTC', '3'): 'SGND', ('J_NTC', '2'): 'SGND'}                                              # ölçüm toprağı; netlist: GND, ikisi J_BAT eksisinde birleşir


def denetle():
    h = []; a = aglar()
    for n, bs in a.items():
        if len({r for r, _ in bs}) < 2:
            h.append('tek parçalı ağ: %s %s' % (n, bs))
    for r, q in P.items():
        ns = set(q['bacak'].values())
        if len(q['bacak']) > 1 and len(ns) == 1:
            h.append('bütün bacakları aynı ağda: %s %s' % (r, ns))
    nl = json.load(open(os.path.join(BU, '..', 'netlist.json')))
    bakilan = 0
    for f in nl['fisler']:                                                  # sistem netlist'i ile fiş fiş karşılaştırma
        for uc in (f.get('a'), f.get('b')):
            if not uc or uc.get('kart') != 'GUC':
                continue
            if f['ad'] not in P:
                h.append('fiş burada yok: %s' % f['ad']); continue
            onun = {str(q['no']): 'NC' if q.get('hat') in (None, 'BOS') else q['hat'] for q in uc['pimler']}; bizim = P[f['ad']]['bacak']
            for no in sorted(set(onun) | set(bizim), key=int):
                bakilan += 1
                if bizim.get(no) != AYNI.get((f['ad'], no), onun.get(no)):
                    h.append('FARK %s-%s: burada %s, netlist.json %s' % (f['ad'], no, bizim.get(no), onun.get(no)))
    if bakilan < 40:
        h.append('netlist.json karşılaştırması eksik: yalnız %d bacak' % bakilan)
    print('netlist.json ile karşılaştırılan fiş bacağı: %d' % bakilan)
    return h


if __name__ == '__main__':
    a = aglar(); h = denetle()
    print('%d parça, %d ağ, %d bacak' % (len(P), len(a), sum(map(len, a.values()))))
    print('\n'.join(h) or 'denetim temiz')
    if '--yaz' in sys.argv:
        with open(os.path.join(BU, 'guc_devre.csv'), 'w', newline='') as f:
            w = csv.writer(f); w.writerow(['ref', 'deger', 'kilif', 'not']); w.writerows([r, q['deger'], q['kilif'], q['not_']] for r, q in P.items())
        json.dump({n: ['%s-%s' % b for b in bs] for n, bs in sorted(a.items())}, open(os.path.join(BU, 'guc_devre.net.json'), 'w'), ensure_ascii=False, indent=1)
