#!/usr/bin/env python3
"""KAMERA KARTI: dört USB kameranın tek toplandığı kart, Pi 5'in hemen önünde (belge: ../kamera-karti-sema.md).

    python3 -B elektrik/kamera/kamera_devre.py           denetler; güç hesabını yazar
    python3 -B elektrik/kamera/kamera_devre.py --yaz     kamera_devre.csv ve kamera_devre.net.json yazar

Ön kamera karttan düz geçer, Pi'de kendi USB portuna gider. Arka, sol ve sağ kamera çoklayıcıdan (U1) ikinci porta gider. Kameraların 5 V'u karttadır, Pi'den çekilmez.
'NC' = bilerek boş bacak. LED: 1 anot, 2 katot."""
import csv, json, os, sys
from collections import defaultdict
BU = os.path.dirname(os.path.abspath(__file__)); KOK = os.path.join(BU, '..')
sys.path[:0] = [BU, os.path.join(KOK, 'bolge')]
from bolge_devre import Kart
from kamera_parca import PARCA
EN, BOY = 53, 29                                                             # mm; üstten bakış, 0,0 sağ arka köşe (Pi tarafı), y öne artar
# kamera → (fiş, çoklayıcı portu ya da None = düz geçiş, anahtar, ESD)
KAMERA = {'SAG': ('J_KAM', 1, 'U4', 'D3'), 'SOL': ('J_KAM', 2, 'U5', 'D4'), 'ARKA': ('J_ARKA', 3, 'U6', 'D5'), 'ON': ('J_KAM', None, 'U7', 'D6')}
DN = {1: (1, 2), 2: (3, 4), 3: (6, 7)}                                       # U1: port → (D−, D+) bacağı
PWR, OCS = {1: 12, 2: 16, 3: 18}, {1: 13, 2: 17, 3: 19}
ORTAK = {'SOL': 0, 'SAG': 5, 'ON': 10}                                     # ortak fişte (J_KAM) her kameranın beşlisinin başı
FIS = '1 = ekran, 2 = GND, 3 = D+, 4 = D−, 5 = 5 V'                        # bu sırayla bütün USB çiftleri üst katta, deliksiz ve çaprazlanmadan çizilir


def uclar(ad):
    """Bir kameranın beş ucu, sırayla: ekran, GND, D+, D−, 5 V."""
    c = 'D%d' % KAMERA[ad][1] if KAMERA[ad][1] else 'ON'; return 'GND', 'GND', c + '_P', c + '_N', 'V5_' + ad


def kur():
    k = Kart('KAMERA', EN, BOY); p, R, C = k.p, k.R, k.C
    # ---- 12 V girişi ve 5 V
    p('J_GUC', 'MF 1x2 dik', {1: 'VBAT_PI', 2: 'GND'}, 'ANA KART’taki K_PI fişinden; sigortası F8')
    p('D1', 'SMBJ18A', {1: 'VBAT_PI', 2: 'GND'}, '1 katot; ters bağlantıda iletir, F8 atar')
    p('U2', 'AP64350', {1: 'BOOT', 2: 'VBAT_PI', 3: 'NC', 4: 'RT', 5: 'FB', 6: 'COMP', 7: 'GND', 8: 'SW', 9: 'GND'}, '3 (EN) boş = açık; 9 = alt pad, ısıyı toprak katlarına verir')
    C('10u 50V', 'VBAT_PI'); C('100n 50V', 'VBAT_PI'); C('100n 50V', 'BOOT', 'SW'); p('L1', '5.6uH', {1: 'SW', 2: 'V5_KAM'})
    for _ in range(3): C('22u 10V', 'V5_KAM')
    R('118k 1% 0402', 'V5_KAM', 'FB'); R('21k5 1% 0402', 'FB', 'GND', not_='0,8 V × (1 + 118 / 21,5) = 5,19 V'); C('3n3 0402', 'COMP_R')
    p('D2', 'SMBJ5.0A', {1: 'V5_KAM', 2: 'GND'}, '1 katot; düşürücü kısa devre olursa kameraları korur')
    p('LD1', 'LED yeşil', {1: 'LD1_A', 2: 'GND'}, 'kameraların 5 V’u var'); R('2k2 0402', 'V5_KAM', 'LD1_A')
    # ---- 3,3 V ve çoklayıcı
    p('U3', 'AP2112K-3.3', {1: 'V5_KAM', 2: 'GND', 3: 'V5_KAM', 4: 'NC', 5: 'V33'}); C('1u 0402', 'V5_KAM'); C('4u7 0603', 'V33')
    b = {n: 'V33' for n in (5, 10, 15, 23, 29, 36)}
    b.update({1: 'D1_N', 2: 'D1_P', 3: 'D2_N', 4: 'D2_P', 6: 'D3_N', 7: 'D3_P', 8: 'DIS4', 9: 'DIS4', 11: 'GND', 12: 'PWR1', 13: 'OC1', 14: 'CRFILT', 16: 'PWR2', 17: 'OC2', 18: 'PWR3', 19: 'OC3', 20: 'NC', 21: 'NC', 22: 'KUR', 24: 'KUR', 25: 'HS_IND', 26: 'RST', 27: 'VBUS_DET',
              28: 'SUSP', 30: 'UP_N', 31: 'UP_P', 32: 'XO', 33: 'XI', 34: 'PLLFILT', 35: 'RBIAS', 37: 'GND'})
    p('U1', 'USB2514B', b, '4. port kapalı: 8 ve 9 yukarı çekili')
    for _ in range(6): C('100n 0402', 'V33')
    C('100n 0402', 'CRFILT', not_='en çok 100 nF (DS00001692C s. 14)'); C('100n 0402', 'PLLFILT', not_='en çok 100 nF'); R('12k 1% 0402', 'RBIAS', 'GND')
    R('10k 0402', 'V33', 'RST'); C('1u 0402', 'RST', not_='≈ 10 ms; en az 3 ms gerekir'); R('10k 0402', 'KUR', 'GND', not_='CFG_SEL0 ve NON_REM1 = 0'); R('100k 0402', 'HS_IND', 'GND', not_='CFG_SEL1 = 0'); R('100k 0402', 'SUSP', 'GND', not_='NON_REM0 = 0'); R('10k 0402', 'V33', 'DIS4')
    p('Y1', '24 MHz', {1: 'XI', 2: 'GND', 3: 'XO', 4: 'GND'}); C('15p 0402', 'XI'); C('15p 0402', 'XO'); R('1M 0402', 'XI', 'XO')
    # ---- Pi'ye iki USB hattı: 5 V telleri yalnız “Pi açık” bilgisi, kart buradan beslenmez
    p('J_PI', 'GH-10 dik', {str(i): n for i, n in enumerate(('ON_N', 'ON_P', 'GND', 'UP_P', 'UP_N', 'GND', 'GND', 'PI1_5V', 'GND', 'PI2_5V'), 1)}, 'tek fişte iki hat: ön kameranınki 1, 2, 3, 6, 8; çoklayıcınınki 4, 5, 7, 9, 10')
    R('100k 0402', 'PI2_5V', 'VBUS_DET'); R('100k 0402', 'VBUS_DET', 'GND', not_='2,5 V: çoklayıcı ancak Pi açıkken bağlanır')
    R('10k 0402', 'PI1_5V', 'EN_ON'); R('100k 0402', 'EN_ON', 'GND', not_='ön kamera Pi’nin portuyla açılır')
    # ---- kameralar
    p('J_KAM', 'GH-15 dik', {str(g + i): h for ad, g in ORTAK.items() for i, h in enumerate(uclar(ad), 1)}, 'ortak fiş: 1–5 sol, 6–10 sağ, 11–15 ön; her beşlide ' + FIS)
    for ad, (fis, port, u, d) in KAMERA.items():
        n, q = ('D%d_N' % port, 'D%d_P' % port) if port else ('ON_N', 'ON_P'); v = 'V5_' + ad
        if ad not in ORTAK: p(fis, 'GH-5 dik', dict(enumerate(uclar(ad), 1)), FIS)
        p(u, 'TPS2069D' if ad == 'ON' else 'AP2171W', {1: v, 2: 'GND', 3: 'OC%d' % port if port else 'NC', 4: 'PWR%d' % port if port else 'EN_ON', 5: 'V5_KAM'}, ('akım sınırı ve yazılımdan kapatıp açma' if port else 'akım sınırı') + ('; uzun kablo buradan çıkar, direnci düşük olan yonga' if ad == 'ON' else ''))
        p(d, 'USBLC6-2SC6', {1: n, 2: 'GND', 3: q, 4: q, 5: v, 6: n}, 'ESD; hatlar içinden düz geçer')
        C('22u 10V', v)
        if port: R('100k 0402', 'PWR%d' % port, 'GND', not_='sıfırlamada kamera kapalı')
    # ---- düşürücünün ayar parçaları (sonda: öbürlerinin numarası değişmesin)
    R('200k 1% 0402', 'RT', 'GND', not_='500 kHz; boş kalmaz'); R('15k 1% 0402', 'COMP', 'COMP_R', not_='30–36 µF etkin çıkış için; yük adımı masada denenir'); C('47p 0402', 'COMP')
    for u in ('U4', 'U5', 'U6', 'U7'): C('1u 0402', 'V5_KAM', not_=u + ' girişinin dibinde: kısa devre kesilirken gerilim sıçramasın')
    p('D7', 'BAT54 tek', {1: 'RST', 2: 'NC', 3: 'V33'}, '3,3 V düşünce RST de düşer: kısa kesintide çoklayıcı yeniden sıfırlanır')
    return k


KART = kur(); P = KART.P
AKIM = {'VBAT_PI': 1.3, 'V5_KAM': 2.2, 'SW': 2.2, 'V33': .17, **{'V5_' + a: .5 for a in KAMERA}}       # A; giriş 9,9 V pilde
CIFT = [('D1_N', 'D1_P'), ('D2_N', 'D2_P'), ('D3_N', 'D3_P'), ('UP_N', 'UP_P'), ('ON_N', 'ON_P')]


def denetle(P=P):
    h = []; a = defaultdict(list); [a[n].append((r, b)) for r, q in P.items() for b, n in q['bacak'].items() if n != 'NC']
    var = lambda ags, d=None: any(set(q['bacak'].values()) == set(ags) and d in (None, q['deger']) for q in P.values())
    for n, L in a.items():
        if len({r for r, _ in L}) < 2 and not (n == 'DIS4'): h.append('tek parçalı ağ: ' + n)
    for r, q in P.items():
        if q['deger'] not in PARCA: h.append('parça listesinde yok: %s %s' % (r, q['deger']))
        if len(q['bacak']) > 1 and len(set(q['bacak'].values())) == 1: h.append('kısa devre parça: ' + r)
    u = P['U1']['bacak']
    if sorted(map(int, u)) != list(range(1, 38)): h.append('U1: 37 ucun hepsi yazılmamış')
    if any(u[str(i)] != 'V33' for i in (5, 10, 15, 23, 29, 36)) or u['37'] != 'GND': h.append('U1 beslemesi')
    if (u['30'], u['31']) != ('UP_N', 'UP_P'): h.append('U1 yukarı hat ters')
    for x, y, d in (('RBIAS', 'GND', '12k 1% 0402'), ('CRFILT', 'GND', '100n 0402'), ('PLLFILT', 'GND', '100n 0402'), ('KUR', 'GND', '10k 0402'), ('HS_IND', 'GND', '100k 0402'), ('SUSP', 'GND', '100k 0402'), ('V33', 'DIS4', '10k 0402')):
        if not var((x, y), d): h.append('eksik: %s – %s %s' % (x, y, d))
    for ad, (fis, port, sw, esd) in KAMERA.items():
        f, s, e = P[fis]['bacak'], P[sw]['bacak'], P[esd]['bacak']; n, q = (u[str(DN[port][0])], u[str(DN[port][1])]) if port else ('ON_N', 'ON_P')
        if [f[str(ORTAK.get(ad, 0) + i)] for i in range(1, 6)] != ['GND', 'GND', q, n, 'V5_' + ad]: h.append('kamera fişi: ' + ad)
        if s['1'] != 'V5_' + ad or s['5'] != 'V5_KAM' or s['2'] != 'GND': h.append('kamera anahtarı: ' + ad)
        if port and (s['4'], s['3']) != (u[str(PWR[port])], u[str(OCS[port])]): h.append('kamera anahtarı yanlış porta bağlı: ' + ad)
        if {e['1'], e['6']} != {n} or {e['3'], e['4']} != {q} or e['2'] != 'GND': h.append('ESD: ' + ad)
    j = P['J_PI']['bacak']
    if [j[i] for i in ('4', '5', '7', '9', '10')] != ['UP_P', 'UP_N', 'GND', 'GND', 'PI2_5V']: h.append('çoklayıcının Pi hattı')
    if [j[i] for i in '12368'] != ['ON_N', 'ON_P', 'GND', 'GND', 'PI1_5V']: h.append('ön kamera düz geçmiyor')
    for r, q in P.items():                                                    # 12 V yalnız girişte; Pi'nin 5 V'u hiçbir yükü beslemez
        s = set(q['bacak'].values())
        if 'VBAT_PI' in s and s - {'VBAT_PI', 'GND'} and r != 'U2': h.append('12 V başka hatta değiyor: ' + r)
        if s & {'PI1_5V', 'PI2_5V'} and r[0] not in 'JR': h.append('Pi’nin 5 V’u yük besliyor: ' + r)
    for ag, d in (('VBAT_PI', 'SMBJ18A'), ('V5_KAM', 'SMBJ5.0A')):
        if not any(v['deger'] == d and v['bacak'] == {'1': ag, '2': 'GND'} for v in P.values()): h.append('darbe emici eksik ya da ters: ' + ag)
    return h


def guc(i_kam=.5, vin=(9.9, 11.1, 12.6), verim=.92, coklayici=.17, tja=(45., 67.5), ta=45.):
    """i_kam: kamera başına A (USB sınırı 0,5; UVC kamerada 0,2–0,3 beklenir, T). verim: veri sayfası eğrisinde ≈ 0,94, 2 puan pay. tja: JEDEC kartında ve 1,5 katı (kart JEDEC'inkinden küçük, T).
    coklayici: iki üreticinin en yükseği (TI, dört yüksek hızlı aygıt)."""
    v = .8 * (1 + 118 / 21.5); vmin = .792 * (1 + 116.82 / 21.715); vmax = .808 * (1 + 119.18 / 21.285); I = 4 * i_kam + coklayici; L, f = 5.6e-6 * .8, 450e3; dal = (max(vin) - v) * v / (max(vin) * f * L)
    kayip = v * I * (1 / verim - 1); bobin = I * I * .0158; ic = kayip - bobin; ldo = (v - 3.3) * coklayici; hub = 3.3 * coklayici
    kab = lambda boy, awg=134.: 2 * boy * awg / 1000 * i_kam                # 26 AWG 134 mΩ/m, gidiş dönüş
    return dict(v=v, vmin=vmin, vmax=vmax, I=I, giris_A={x: v * I / verim / x for x in vin}, dalga=dal, tepe=I + dal / 2, kayip_W=kayip, yonga_W=ic, yonga_C=[ta + ic * t for t in tja], ldo_W=ldo, hub_W=hub, kamera_V=lambda boy: vmin - i_kam * (.13 + 4 * .02) - kab(boy))


def liste():
    d = defaultdict(list); [d[q['deger'], q['dnp']].append(r) for r, q in P.items()]
    for (v, dnp), rs in sorted(d.items(), key=lambda x: (x[0][1], x[1][0][0], x[0][0])): no, kl, usd, kay = PARCA[v]; yield [' '.join(rs), v, no, kl, 0 if dnp else len(rs), '[?]' if usd is None else usd, kay]


if __name__ == '__main__':
    h = denetle(); L = list(liste()); print('%d öğe, %d ağ, %d bacak' % (len(P), len(KART.aglar()), sum(map(len, KART.aglar().values())))); print('\n'.join(h) or 'denetim temiz')
    for i in (.25, .5): q = guc(i); print('kamera başına %.2f A: toplam %.2f A, 5 V %.2f–%.2f, giriş %s, tepe %.2f A, kayıp %.2f W (yonga %.2f W, %.0f–%.0f °C), 40 cm kablonun ucunda en az %.2f V' % (i, q['I'], q['vmin'], q['vmax'], ' '.join('%gV:%.2fA' % x for x in q['giris_A'].items()), q['tepe'], q['kayip_W'], q['yonga_W'], *q['yonga_C'], q['kamera_V'](.4)))
    print('fiyatı bilinenler %.1f USD; fiyatsız satır %d' % (sum(q[4] * q[5] for q in L if q[5] != '[?]'), sum(q[5] == '[?]' for q in L)))
    if '--yaz' in sys.argv:
        with open(os.path.join(BU, 'kamera_devre.csv'), 'w', newline='', encoding='utf-8') as f: w = csv.writer(f); w.writerow('ref deger uretici_no kilif takilan birim_usd kaynak'.split()); w.writerows(L)
        with open(os.path.join(BU, 'kamera_devre.net.json'), 'w', encoding='utf-8') as f: json.dump(dict(olcu_mm=[EN, BOY, 1.6], parca=P, ag={n: ['%s-%s' % x for x in q] for n, q in sorted(KART.aglar().items())}), f, ensure_ascii=False, indent=1)
    sys.exit(bool(h))
