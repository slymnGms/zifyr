#!/usr/bin/env python3
"""Motor bölge kartı (MOTOR), genişleme modülü (MODUL) ve IR tabancası (IR_TABANCA) devreleri; üç kamera kartı kam_devre.py'de, beş modül kartının (PARK, YAN_L, YAN_R, BURUN, PORT) devresi ../bolge/bolge_devre.py'dedir.   python3 -B elektrik/modul/modul_devre.py [--yaz]
--yaz: modul_devre.net.json (on bir kartın ağları) ve modul_devre.csv (parça listesi). Kart üretilmedi, uzman gözü bekliyor."""
import csv, json, os, sys
from collections import defaultdict
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(BU, '..', 'bolge')]
import bolge_devre as BD
from parcalar import KILIF, PARCA, e
Kart = BD.Kart
KILIF.update({'VSSOP-10': (6.3, 3.6, 0), 'GH-8Y': (14.6, 6.5, 0), 'NF 1x2Y': (12.1, 6.5, 1), 'SOT-23-5': (4.2, 3.5, 0), 'Pin 1x7': (18.3, 2.6, 1), 'Minicast': (6, 5, 1), 'LED 5 mm': (6.5, 6.5, 1), 'ped x4': (9, 3, 1)})
for a in (('AP2112K-3.3', 'AP2112K-3.3TRG1', 'SOT-23-5', None, 'Diodes; bacak sırası bilinen: 1 VIN, 2 GND, 3 EN, 4 NC, 5 VOUT; veri sayfasından bakılacak [?]'), ('M24C02', 'M24C02-WMN6TP', 'SOIC-8', None, 'ST; adresi E0–E2 ile seçilir. 24LC02B seçilmesin: E uçlarına bakmaz, 0x50–0x57’nin hepsini tutar'),
          ('TSOP38238', 'TSOP38238', 'Minicast', None, 'Vishay; 1 OUT, 2 GND, 3 VS; veri sayfasından bakılacak [?]'), ('modül deliği 1x7', '(delik) 2,54 mm', 'Pin 1x7', 0, 'hazır algılayıcı modülü ya da tel'), ('AO3400A', 'AO3400A', 'SOT-23', None, '1 G, 2 S, 3 D; kapı 2,5 V’ta açar; veri sayfasından bakılacak [?]'),
          ('TSAL6200', 'TSAL6200', 'LED 5 mm', None, 'Vishay 940 nm, 5 mm, sürekli en çok 100 mA; veri sayfasından bakılacak [?]'), ('LED 5 mm kırmızı', '5 mm kırmızı, Vf ≈ 2 V (T)', 'LED 5 mm', .1, 'genel'), ('91 1206', 'kalın film 91 Ω 1 % 1/4 W', '1206', .03, 'genel; fiyat (T)'), ('tel pedi x4', '(ped)', 'ped x4', 0, 'F_E5 kablosunun ucu', )): e(*a)
PARCA['tel pedi x4']['fis'] = 'xh'                                            # netlist'te F_E5'in ailesi; bu uçta fiş yok, tel lehimlenir


e('ADS1115', 'ADS1115IDGSR', 'VSSOP-10', None, 'TI; GÜÇ KARTI’ndakiyle aynı yonga', bacak=10); e('SM08B-GHS-TB', 'SM08B-GHS-TB', 'GH-8Y', None, 'JST, yatık, kilitli', fis='gh'); e('75k', 'kalın film 75k', '0603', .02, 'genel; fiyat (T)'); e('10k 0,1%', '10k 0,1 % 25 ppm', '0603', .1, 'genel; fiyat (T)')
e('NF 1x2 yatık', '105313-1202', 'NF 1x2Y', None, 'yatık; DigiKey: 28 Aralık 2026’da 11.900 adet', fis='nanofit_1')


import kam_devre as KD


def motor():
    """Motor bölgesinin sensörlerini toplar, GÜÇ KARTI'na tek kablo gider. ADS1115 adresi 0x49 (ADDR = VDD); 0x48 GÜÇ KARTI'nda."""
    k = Kart('MOTOR', 48, 26); k.fis('K_MOTOR', 'SM08B-GHS-TB', 'V3_ANA GND SDA SCL HALL GND ESC_PWM ESC_SG', not_='GÜÇ KARTI; gaz hattındaki 100 Ω orada'); k.fis('J_ESCS', 'NF 1x5 yatık', 'ESC_SG ESC_BEC ESC_PWM NTC_E GND', not_='ESC: gaz sinyali ve sıcaklık')
    k.fis('J_HALL', 'NF 1x4 yatık', 'V3_ANA GND HALL NTC_M', not_='hız sensörü; 4. göz motor sıcaklığı (isteğe bağlı), kablodan ayrılan kol')
    k.p('U1', 'ADS1115', {1: 'V3_ANA', 2: 'NC', 3: 'GND', 4: 'AIN_M', 5: 'AIN_E', 6: 'AIN_B', 7: 'GND', 8: 'V3_ANA', 9: 'SDA', 10: 'SCL'}, 'adres 0x49')
    for n, a in (('NTC_M', 'AIN_M'), ('NTC_E', 'AIN_E')): k.R('10k 0,1%', 'V3_ANA', n, not_='sensör yoksa ya da kopuksa uç 3,3 V’ta kalır: yazılım “yok” sayar'); k.R('1k', n, a, not_='kabloya düşen darbede yonga girişini korur'); k.C('100n', a)
    k.R('100k', 'ESC_BEC', 'AIN_B', not_='BEC hiçbir yeri beslemez; yalnız ölçülür'); k.R('75k', 'AIN_B', 'GND', not_='7,4 V → 3,17 V'); k.C('100n', 'AIN_B')
    k.R('10k', 'ESC_PWM', 'ESC_SG', not_='K_MOTOR çıkarsa gaz hattı 0’da kalır'); k.C('10u 16V', 'V3_ANA'); k.C('100n', 'V3_ANA'); k.C('100n', 'V3_ANA', not_='hız sensörünün dibinde')
    return k


def modul():
    """Takılan modülün taban kartı: F_EK ya da R_EK'e giden kablo, 3,3 V, kimlik belleği (0x50), ESD, hazır algılayıcı için 1×7 delik."""
    k = Kart('MODUL', 34, 22); k.fis('J_EK', 'NF 2x4 L', 'V5 GND SDA NC NC NC SCL RX', not_='F_EK / R_EK ile bire bir; 4. göz 12 V park beslemesi, 5 ve 6 park verisi: burada boş. RX modülden karta'); k.fis('J_MOD', 'modül deliği 1x7', 'V33 GND SDA SCL NC RX V5')
    k.p('U1', 'AP2112K-3.3', {1: 'V5', 2: 'GND', 3: 'V5', 4: 'NC', 5: 'V33'}, '3,3 V’tan sürekli en çok 0,15 A (ısı, T)'); k.p('U2', 'M24C02', {1: 'GND', 2: 'GND', 3: 'GND', 4: 'GND', 5: 'SDA', 6: 'SCL', 7: 'WP', 8: 'V33'}, 'kimlik belleği, adres 0x50')
    k.p('D1', 'USBLC6-2SC6', {1: 'SDA', 2: 'GND', 3: 'SCL', 4: 'SCL', 5: 'V33', 6: 'SDA'}, 'ESD'); k.p('D2', 'USBLC6-2SC6', {1: 'RX', 2: 'GND', 3: 'NC', 4: 'NC', 5: 'V33', 6: 'RX'}, 'ESD')
    k.C('10u 16V', 'V5'); k.C('1u 25V', 'V5'); k.C('10u 16V', 'V33'); k.C('100n', 'V33'); k.C('100n', 'V33'); k.R('10k', 'V33', 'WP', not_='bellek yazmaya kapalı'); k.fis('TP_WP', 'ölçüm pedi x3', 'WP GND V33', not_='yazarken 1–2 köprülenir')
    k.p('IR1', 'TSOP38238', {1: 'IR_OUT', 2: 'GND', 3: 'IR_VS'}, 'istenirse kızılötesi alıcı', dnp=True); k.p('D3', 'BAT54', {1: 'RX', 2: 'NC', 3: 'IR_OUT'}, 'katot alıcı çıkışında: hat yalnız aşağı çekilir', dnp=True); k.R('100', 'V33', 'IR_VS', dnp=True); k.C('1u', 'IR_VS', dnp=True)
    return k


def ir():
    """IR_TABANCA: F_E5'in modül ucu. Yalnız şema; yerleşimi istenmedi (modelde 13 × 17 × 1,2 mm)."""
    k = Kart('IR_TABANCA', 17, 13, 1.2); k.fis('F_E5', 'tel pedi x4', 'V5_NIS GND IR_TX AIM', not_='kablo lehimli; fiş ZONE_F tarafında')
    k.p('Q1', 'AO3400A', {1: 'IR_TX', 2: 'GND', 3: 'IR_K'}, 'kapı serisi 100 Ω ZONE_F’de'); k.R('100k', 'IR_TX', 'GND', not_='tel koparsa kapalı'); k.p('D1', 'TSAL6200', {1: 'IR_A', 2: 'IR_K'}, '1 anot, 2 katot; 12 mm merceğin odağında'); k.R('91 1206', 'V5_NIS', 'IR_A'); k.R('91 1206', 'V5_NIS', 'IR_A')
    k.p('Q2', 'AO3400A', {1: 'AIM', 2: 'GND', 3: 'AIM_K'}); k.R('100k', 'AIM', 'GND'); k.p('D2', 'LED 5 mm kırmızı', {1: 'AIM_A', 2: 'AIM_K'}, 'nişan ışığı; lazer değil'); k.R('330', 'V5_NIS', 'AIM_A')
    k.C('10u 16V', 'V5_NIS'); k.C('100n', 'V5_NIS'); return k


def kartlar(): K = BD.kartlar(); return {**{a: K[a] for a in ('PARK', 'YAN_L', 'YAN_R', 'BURUN', 'PORT')}, 'MOTOR': motor(), 'MODUL': modul(), 'IR_TABANCA': ir(), **{a: f() for a, f in KD.KAM.items()}}


def ir_hesap(v=5.25, vf=1.2, vfa=1.8):
    """En kötü hâl: V_F düşük, besleme yüksek, MOSFET sürekli açık. A ve W."""
    i = (v - vf) / 45.5; a = (v - vfa) / 330; return dict(ir=i, r_W=i * i * 45.5 / 2, aim=a, toplam=i + a, ort=i * .33 + a)


def denetle(net=None):
    """MODUL ve IR_TABANCA: tek uçlu ağ, bilinmeyen parça, fiş ↔ netlist.json, akım bütçesi. Öteki beş kart: bolge_devre.denetle."""
    n = net or BD.oku_netlist(); h = []; F = {f['ad']: f for f in n['fisler']}
    for k in (motor(), modul(), ir(), *(f() for f in KD.KAM.values())):
        for a, L in k.aglar().items():
            if len(L) < 2: h.append('TEK %s: %s %s' % (k.ad, a, L))
        for r, q in k.P.items():
            if q['deger'] not in PARCA or PARCA[q['deger']]['kilif'] not in KILIF: h.append('PARCA %s %s' % (k.ad, r))
            if len(set(q['bacak'].values())) == 1: h.append('KISA %s %s' % (k.ad, r))
    h += KD.denetle(n); M = motor().P
    for r, u in (('K_MOTOR', 'b'), ('J_ESCS', 'a'), ('J_HALL', 'a')):
        bek = {str(p['no']): 'NC' if p['hat'] == 'BOS' else p['hat'] for p in F[r][u]['pimler']}
        if bek != M[r]['bacak']: h.append('FARK %s: %s' % (r, bek))
        if PARCA[M[r]['deger']]['fis'] != F[r]['aile']: h.append('AILE %s' % r)
    b = ir().P['F_E5']['bacak']; f = F['F_E5']
    for uc in 'ab':                                                           # 6 pimli fişin iki yuvası boştur, telin ucu bu kartta pede lehimlenir: numara değil hat karşılaştırılır
        if sorted(b.values()) != sorted(p['hat'] for p in f[uc]['pimler'] if p['hat'] != 'BOS'): h.append('FARK F_E5 %s' % uc)
    for z in 'FR':
        es = {'V5_EK' + z: 'V5', **{'%s_EK%s' % (z, x): x for x in ('SDA', 'SCL', 'RX')}, 'GND': 'GND', 'BOS': 'NC', 'VPARK_' + z: 'NC', 'PARK_%s1' % z: 'NC', 'PARK_%s3' % z: 'NC'}; B = modul().P['J_EK']['bacak']; f = F[z + '_EK']; assert len(B) == f['pim']
        for p in f['a']['pimler']:
            hat = p.get('kartta', p['hat'])
            if es.get(hat) != B[str(p['no'])]: h.append('FARK %s_EK-%s: %s, modülde %s' % (z, p['no'], hat, B[str(p['no'])]))
    c = ir_hesap(); sinir = F['F_E5']['a']['pimler'][0]['i_max']
    if c['toplam'] > sinir: h.append('AKIM IR %.3f A > %.3f' % (c['toplam'], sinir))
    if c['ir'] > .1 or c['r_W'] > .8 * .25: h.append('GUC IR %s' % c)
    return h


if __name__ == '__main__':
    K = kartlar(); h = denetle() + BD.denetle(); print('\n'.join(h) or 'HATA YOK', ir_hesap())
    if '--yaz' in sys.argv:
        json.dump({k.ad: dict(olcu_mm=[k.en, k.boy, k.kal], parca=k.P, ag={a: ['%s-%s' % x for x in L] for a, L in sorted(k.aglar().items())}) for k in K.values()}, open(os.path.join(BU, 'modul_devre.net.json'), 'w'), ensure_ascii=False, indent=1)
        with open(os.path.join(BU, 'modul_devre.csv'), 'w', newline='') as c:
            w = csv.writer(c); w.writerow('kart kart_adedi deger uretici_no kilif takilan opsiyon_yeri birim_usd kaynak yerler'.split())
            for k in K.values():
                a = defaultdict(list); [a[q['deger'], q['dnp']].append(r) for r, q in k.P.items()]
                for (d, x), L in sorted(a.items()): p = PARCA[d]; w.writerow([k.ad, 12 if k.ad == 'PARK' else 1, d, p['no'], p['kilif'], 0 if x else len(L), len(L) if x else 0, '[?]' if p['usd'] is None else p['usd'], p['kay'], ' '.join(L)])
    sys.exit(bool(h))
