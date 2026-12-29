#!/usr/bin/env python3
"""ESC gücünün bağımsız kesilmesi ve şarj algısının sertleştirilmesi: bütün köşelerin hesabı.   python3 -B elektrik/kesme_hesap.py
Parça değerleri devrelerden okunur (guc_devre.py, ana_devre.py), sınırlar üreticilerin veri sayfalarından. Hesaptır: kart yapılmadı, ölçülmedi. test_kesme.py sınırları sınar.

BSS138 (onsemi BSS138-D): VGS(th) 0,8 / 1,3 / 1,5 V, 1 mA'de; −2 mV/°C; IGSS 100 nA. BAV99 (Vishay 86378): VF ≤ 0,715 V 1 mA'de; IR ≤ 30 µA 150 °C 25 V'ta.
BAS116: VF ≤ 0,9 V 1 mA'de, IR ≤ 5 nA 25 °C, 80 nA 150 °C, 75 V'ta. SN74AHCT125: 4,5 V'ta VOH ≥ 3,8 V 8 mA'de → çıkış direnci en çok ≈ 90 Ω. SN74LVC3G14 (SCES367): 3 V'ta VT+ 1,2–2,2 V, VT− 0,6–1,3 V."""
import math, os, sys
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(BU, 'kicad'), os.path.join(BU, 'ana')]
import ana_devre as A
import guc_devre as G

KAT = {'R': 1, 'k': 1e3, 'M': 1e6, 'n': 1e-9, 'u': 1e-6, 'p': 1e-12}


def sayi(s):
    s = s.split()[0]
    for h, k in KAT.items():
        if h in s: a, b = s.split(h); return float((a or '0') + '.' + (b or '0')) * k
    return float(s)


def deger(M, tip, a, b):
    """İki ağ arasındaki tek R ya da C."""
    L = [q['deger'] for r, q in M.P.items() if r[0] == tip and r[1].isdigit() and sorted(map(str, q['bacak'].values())) == sorted((a, b))]; assert len(L) == 1, (a, b, L); return sayi(L[0])


# ---- darbe algılayıcı
C1, C2, RB = deger(G, 'C', 'PULS_A', 'PULS_B'), deger(G, 'C', 'PULS_OK', 'GND'), deger(G, 'R', 'PULS_OK', 'GND')
R_SERI = deger(A, 'R', 'ESC_PWM_T', 'ESC_PWM_HAM'); R_YUK = 1 / (1 / (deger(G, 'R', 'ESC_PWM', 'ESC_PWM_S') + 1 / (1 / deger(G, 'R', 'ESC_PWM_S', 'GND') + 1 / 10e3)) + 1 / deger(A, 'R', 'ESC_PWM', 'GND'))      # 10 kΩ: motor bölge kartının gaz hattındaki direnci
Q17_ACIK = 1.5 + .002 * 35 + .05                                            # −10 °C'de eşik + 1 mA eğrisinin payı; Q17'den yalnız ≈ 0,1 mA geçer
Q17_KAPALI = .8 - .002 * 60 - .23                                           # 85 °C'de eşik; akım 1 mA'den 5 µA'e inene kadar 2,3 kat × 100 mV


def algilayici(v5, r_u3, vf, tol, i_sizinti, yuksek=1e-3, periyot=20e-3):
    """Oturmuş hâl: (kapının en alçağı, en yükseği). C1 yükünü C2'ye paylaştırır, arada C2 1 MΩ'dan boşalır."""
    vp = v5 * R_YUK / (R_YUK + R_SERI + r_u3); c1, c2, r = C1 * (2 - tol), C2 * tol, RB * .99; v0 = 0.
    for _ in range(500):
        tepe = max(v0, (c1 * (vp - 2 * vf) + c2 * v0) / (c1 + c2)); v0 = max(0., (tepe + i_sizinti * r) * math.exp(-(periyot - yuksek) / (r * c2)) - i_sizinti * r)
    return v0, tepe


def kesilme(v, c, r, i=0.): return r * c * math.log((v + i * r) / (Q17_KAPALI + i * r)) if v > Q17_KAPALI else 0.


def algila():
    o = {}
    # C2 küçükse (tol < 1) dalgalanma en çok; sızıntı kapıyı ve üst diyotu birlikte alır: 85 °C'de 0,1 + 0,3 µA (T)
    o['kapi_enaz'] = min(algilayici(4.75, 90, vf, t, i)[0] for vf, i in ((.80, .1e-6), (.60, .4e-6)) for t in (.8, .9, 1., 1.1, 1.2))
    tep = max(algilayici(5.25, 10, .45, t, 0, y)[1] for t in (.8, 1., 1.2) for y in (1e-3, 2e-3)); o['kapi_encok'] = tep
    o['kesme_encok'] = kesilme(tep, C2 * 1.2, RB * 1.01); o['kesme_enaz'] = kesilme(o['kapi_enaz'], C2 * .8, RB * .99, .4e-6)
    # Hat 5 V'ta takılı: iki kapasitör birlikte boşalır; akım azaldıkça üst diyot 0,45 → 0,2 V'a iner ve yük ekler
    o['takili_encok'] = kesilme(5.25 - .45 - .2, (C1 + C2) * 1.2, RB * 1.01)
    return o


# ---- düğme zinciri
def dugme():
    r1, r2, v = deger(A, 'R', 'V3_ANA', 'V3_ESTOP'), deger(A, 'R', 'ESTOP_OK', 'GND'), 3.15
    return dict(estop_ok=v * r2 * .99 / (r2 * .99 + r1 * 1.01), nc_b_mA=3.15 / (r1 + r2) * 1e3, nc_a_mA=4.75 / (R_YUK + R_SERI + 90) * 1e3, kisa_mA=3.45 / r1 * 1e3)


# ---- şarj algısı
S47, R1M, R10M = deger(G, 'R', 'V3_ANA', 'SERT_A'), deger(G, 'R', 'V33A', 'CHG_PRESENT_N'), deger(A, 'R', 'CHG_PRESENT_N', 'GND')


def hat(kir, acik, v3=3.2, vf0=.55, is_=0.):
    """CHG_PRESENT_N gerilimi. kir: porttan GND'ye direnç. Diyot: vf0 = 10 µA'deki gerilim, 60 mV/onluk."""
    g = 1 / R10M + 1 / kir + 1 / R1M; a, b = 0., 3.6
    for _ in range(40):
        v = (a + b) / 2; i = 0.
        if acik:
            x, y = 0., v3 / S47
            for _ in range(40):
                i = (x + y) / 2
                if v3 - i * S47 - vf0 - .06 * math.log10(max(i, 1e-12) / 1e-5) > v: x = i
                else: y = i
        if i + 3.27 / R1M - is_ - v * g > 0: a = v
        else: b = v
    return v


def algi():
    o = dict(kirsiz=hat(1e12, True), kir_470k=hat(470e3, True, 3.15, .65, 1e-6), kir_470k_eski=hat(470e3, False, is_=1e-6))
    o['sinir_kir'] = next(k * 1e3 for k in range(40, 400, 5) if hat(k * 1e3, True, 3.15, .65, 1e-6) > Q17_ACIK)          # bundan küçük kir direnci sürüşü keser
    o['sinir_fis'] = next(k * 250. for k in range(80, 1, -1) if hat(k * 250., True, 3.45, .40) < Q17_KAPALI)             # bundan küçük temas direnci kesin fiş
    o['ek_akim_uA'] = (3.45 - .4) / S47 * 1e6; return o


if __name__ == '__main__':
    a, d, c = algila(), dugme(), algi()
    print('Q17: açık sayılması için ≥ %.2f V, kapalı sayılması için ≤ %.2f V' % (Q17_ACIK, Q17_KAPALI))
    print('PULS_OK (50 Hz, 1 ms): en az %.2f V, en çok %.2f V' % (a['kapi_enaz'], a['kapi_encok'])); print('darbe kesilince Q17 kapanır: %.0f–%.0f ms; hat 5 V’ta takılırsa en çok %.2f sn' % (a['kesme_enaz'] * 1e3, a['kesme_encok'] * 1e3, a['takili_encok']))
    print('ESTOP_OK en az %.2f V; NC-A %.1f mA, NC-B %.1f mA; V3_ESTOP kısa devrede en çok %.0f mA' % (d['estop_ok'], d['nc_a_mA'], d['nc_b_mA'], d['kisa_mA']))
    print('CHG_PRESENT_N, araç açık: temiz %.2f V, 470 kΩ kirle %.2f V (eski devrede %.2f V)' % (c['kirsiz'], c['kir_470k'], c['kir_470k_eski'])); print('sürüşü kesen kir < %.0f kΩ; kesin algılanan fiş < %.1f kΩ; ek akım %.0f µA (yalnız araç açık, fiş takılı)' % (c['sinir_kir'] / 1e3, c['sinir_fis'] / 1e3, c['ek_akim_uA']))
