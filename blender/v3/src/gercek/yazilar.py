# -*- coding: utf-8 -*-
"""
yazilar.py - parcalarin ustundeki yazilar. Kural: yalniz kaynagi olan yazi; bulunamayan BOS kalir (BILINMEYEN listesi belgeye girer).
Kaynak: TI 'Package Option Addendum -> Part marking', Diodes 'Marking Information'. Tarih / parti kodu bilerek basilmaz (uydurma olurdu).
"""
CIP = {     # parca no: (satirlar, kaynak)
    'CSD18510Q5B': (['CSD18510'], 'TI csd18510q5b'),
    'INA226AIDGSR': (['226'], 'TI ina226'),
    'ADS1115IDGS': (['BOGI'], 'TI ads1115'),
    'TLV7042DGKR': (['7042'], 'TI tlv7042'),
    'LM74800QDRRRQ1': (['L74800'], 'TI lm7480-q1'),
    'LM74502DDFR': (['LM502'], 'TI lm74502'),
    'LM62460RPHR': (['L62460'], 'TI lm62460'),
    'LM61480RPHR': (['L61480'], 'TI lm61495'),
    'LM61495RPHR': (['L61495'], 'TI lm61495'),
    'TPS70933DBVR': (['SDG'], 'TI tps709'),
    'BQ294700DSGR': (['700'], 'TI bq2947'),
    'TCA9534PWR': (['PW534'], 'TI tca9534'),
    'SN65HVD230DR': (['VP230'], 'TI sn65hvd230'),
    'SN74AHCT125PWR': (['HB125'], 'TI sn74ahct125'),
    'TPS62162DSGR': (['QUC'], 'TI tps62162'),
    'DMP4015SPS-13': (['P4015SP'], 'Diodes DMP4015SPS'),
    'DMP4065S-7': (['P65'], 'Diodes DMP4065S'),
    'DMG2305UX-7': (['23X'], 'Diodes DMG2305UX'),
    'BSS8402DW-7-F': (['KNP'], 'Diodes BSS8402DW'),
    'LTC2954ITS8-2': (['LTCNK'], 'ADI 2954fb siparis tablosu (arama ozeti)'),
    'BSS138': (['SS'], 'onsemi bss138-d'),
    'AO3400A': (['X0'], 'dagitici ozeti'),
    'USBLC6-2SC6': (['UL26'], 'ST usblc6-2'),
}
E96 = [100, 102, 105, 107, 110, 113, 115, 118, 121, 124, 127, 130, 133, 137, 140, 143, 147, 150, 154, 158, 162, 165, 169, 174, 178, 182, 187, 191, 196,
       200, 205, 210, 215, 221, 226, 232, 237, 243, 249, 255, 261, 267, 274, 280, 287, 294, 301, 309, 316, 324, 332, 340, 348, 357, 365, 374, 383, 392, 402,
       412, 422, 432, 442, 453, 464, 475, 487, 499, 511, 523, 536, 549, 562, 576, 590, 604, 619, 634, 649, 665, 681, 698, 715, 732, 750, 768, 787, 806, 825, 845, 866, 887, 909, 931, 953, 976]


def ohm(d):
    """'22k6 1%' -> 22600.0 ; anlasilmazsa None"""
    import re
    m = re.match(r'^(\d+)(?:([RkM])(\d*))?(?:\s|$)', d)
    if not m:
        return None
    k = {'R': 1, 'k': 1e3, 'M': 1e6, None: 1}[m.group(2)]
    return float(m.group(1) + '.' + (m.group(3) or '0')) * k


def direnc(d):
    """Direnc ustundeki kod DEGERDEN hesaplanir (IEC 60062): genel deger 3 hane, 3 anlamli haneli deger EIA-96. %0,1 ince film: yazisiz."""
    if '0,1%' in d:
        return ''
    v = ohm(d)
    if v is None:
        return ''
    if v == 0:
        return '000'
    if v < 10:
        return ('%.1f' % v).replace('.', 'R')
    us = 0
    w = v
    while w >= 100:
        w /= 10
        us += 1
    if abs(w - round(w)) < 1e-6 and '1%' not in d:
        return '%d%d' % (round(w), us)
    while w < 100:
        w *= 10
        us -= 1
    w = round(w)
    if w in E96:
        return '%02d%s' % (E96.index(w) + 1, {-2: 'Y', -1: 'X', 0: 'A', 1: 'B', 2: 'C', 3: 'D', 4: 'E'}[us])
    return ''

PARCA_YAZI = {       # tumdevre disi parcalar
    'SMCJ16A': 'GEP',            # Vishay 88394
    'SMBJ16A': 'LP',             # Vishay 88392
    'B140-13-F': 'B140',         # Diodes (ikinci el kopya)
    '1812L020PR': 'LF020',       # Littelfuse (ikinci el kopya)
    '0498060.M': '60',           # Littelfuse MIDI 498
    'RS1': ['CSS4J-4026R', 'L500 1%'],      # Bourns CSS4J-4026 s. 2
}
