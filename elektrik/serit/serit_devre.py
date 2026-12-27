#!/usr/bin/env python3
"""PI ŞERİDİ: ana araçta Pi 5'in 40 pinli başlığına, 16 mm yukarıya oturan L kart (belge: ../pi-seridi-sema.md).

    python3 -B elektrik/serit/serit_devre.py           denetler; hat ve güç hesabını yazar
    python3 -B elektrik/serit/serit_devre.py --yaz     serit_devre.csv ve serit_devre.net.json yazar

'NC' = bilerek boş bacak. LED: 1 anot, 2 katot. MOSFET SOT-23: 1 kapı, 2 kaynak, 3 savak."""
import csv, json, math, os, sys
from collections import defaultdict
BU = os.path.dirname(os.path.abspath(__file__)); KOK = os.path.join(BU, '..')
sys.path[:0] = [BU, os.path.join(KOK, 'bolge'), os.path.join(KOK, 'beyin')]
from bolge_devre import BUCK, FSW, Kart
from beyin_devre import PI_GND
from serit_parca import PARCA
EN, BOY = 65, 30                                                             # mm; Pi ekseni: x = px, y = 56,5 − py
BANT, AYAK = 13.0, 29.5                                                      # L: başlık boyunca bandın eni, microSD ucundaki ayağın eni
PI = {2: 'V5_PI', 4: 'V5_PI', 8: 'PI_TX', 10: 'PI_RX', 16: 'PI_RST', 18: 'PI_BOOT', **{n: 'GND' for n in PI_GND}}      # beyin kartıyla aynı sözleşme
# K_BEYIN, iki ucunda aynı numara. Ağ adları şeridin ucundan: KB_TX = Pi'nin gönderdiği
KABLO = {1: 'VBAT_PI', 2: 'KB_TX', 3: 'KB_RX', 4: 'GND', 5: 'KB_RST', 6: 'KB_BOOT'}


def kur():
    k = Kart('PI ŞERİDİ', EN, BOY); p, R, C = k.p, k.R, k.C; n = lambda x: 'U1_' + x
    p('K_BEYIN', 'NF 2x3 yatık', KABLO, 'ANA KART’tan 12 V, GND ve dört hat')
    p('D1', 'SMBJ18A', {1: 'VBAT_PI', 2: 'GND'}, '1 katot; ters bağlantıda iletir, ANA KART’taki F8 atar')
    # ---- 5 V: ZONE_F'deki LM61480 bloğu. PG 5 V’a çekilir (şeritte 3,3 V yok; yalnız ölçüm ucu), 220 µF alüminyum yerine polimer tantal
    p('U1', 'LM61480RPHR', {1: 'GND', 2: 'VBAT_PI', 3: n('RB'), 4: n('CB'), 5: 'V5_BUCK', 6: n('VCC'), 7: n('FB'), 8: 'GND', 9: n('RT'), 10: n('PG'), 11: 'GND', 12: n('VCC'), 13: 'VBAT_PI', 14: 'VBAT_PI', 15: 'GND', 16: n('SW')}, '11 = GND (yayılı saat kapalı), 12 = VCC (FPWM), 13 EN = giriş')
    p('L1', 'XAL7070-472MEC', {1: n('SW'), 2: 'V5_BUCK'})
    for _ in range(2): C('10u 50V', 'VBAT_PI'); C('470n 50V', 'VBAT_PI')
    for _ in range(5): C('22u 25V', 'V5_BUCK')
    R('0', n('RB'), n('CB')); C('100n 50V', n('CB'), n('SW')); C('100n', 'V5_BUCK'); C('1u', n('VCC')); R('100k 1%', 'V5_BUCK', n('FB')); R('24k3 1%', n('FB'), 'GND'); C('15p', 'V5_BUCK', n('FF')); R('4k99 1%', n('FF'), n('FB')); R('40k2 1%', n('RT'), 'GND', not_='400 kHz')
    # ---- ideal diyot → Pi'nin 5 V pinleri: tezgâhta USB-C de takılıysa akım düşürücüye geri gitmez
    p('U2', 'LM74700QDBVRQ1', {1: 'VCAP', 2: 'GND', 3: 'V5_BUCK', 4: 'V5_PI', 5: 'DG', 6: 'V5_BUCK'}); C('100n', 'VCAP', 'V5_BUCK')
    p('Q1', 'AO4430', {**{i: 'V5_BUCK' for i in (1, 2, 3)}, 4: 'DG', **{i: 'V5_PI' for i in (5, 6, 7, 8)}}, 'kaynak düşürücüde')
    p('CE1', '150u 6V3', {1: 'V5_PI', 2: 'GND'}, '1 = artı'); C('22u 10V', 'V5_PI'); C('22u 10V', 'V5_PI'); p('D2', 'SMBJ5.0A', {1: 'V5_PI', 2: 'GND'}, '1 katot')
    p('J_PI', '2x20 soket 16 mm', {i: PI.get(i, 'NC') for i in range(1, 41)}, 'kartın altında; uçlar üstten lehimlenir')
    # ---- seri hat ve iki kumanda hattı. ANA KART'ta da hat başına 1 kΩ var
    R('1k', 'PI_TX', 'KB_TX', not_='bir taraf enerjisizken akım sınırı'); R('1k', 'KB_RX', 'PI_RX')
    for q, ag, ic in (('Q2', 'PI_RST', 'KB_RST'), ('Q3', 'PI_BOOT', 'KB_BOOT')): p(q, 'BSS138', {1: ag, 2: 'GND', 3: ic}, 'Pi’de 1 = etkin'); R('100k', ag, 'GND', not_='Pi kapalı ya da açılırken etkisiz')
    p('LD1', 'LED yeşil', {1: 'LD1_A', 2: 'GND'}, 'Pi’nin 5 V’u var'); R('2k2', 'V5_PI', 'LD1_A'); R('100k', n('PG'), 'V5_BUCK', not_='PG yalnız ölçüm için')
    return k


KART = kur(); P = KART.P
AKIM = {'VBAT_PI': 2.9, 'V5_BUCK': 5.0, 'V5_PI': 5.0, 'U1_SW': 5.0}            # A; giriş: 5 A çıkışta, 9,9 V pilde


def denetle(P=P):
    h = []; a = defaultdict(list); [a[n].append((r, b)) for r, q in P.items() for b, n in q['bacak'].items() if n != 'NC']; var = lambda ags, deger=None: any(set(q['bacak'].values()) == set(ags) and deger in (None, q['deger']) for q in P.values())
    for n, L in a.items():
        if len({r for r, _ in L}) < 2: h.append('tek parçalı ağ: ' + n)
    for r, q in P.items():
        if q['deger'] not in PARCA: h.append('parça listesinde yok: %s %s' % (r, q['deger']))
        if len(q['bacak']) > 1 and len(set(q['bacak'].values())) == 1: h.append('kısa devre parça: ' + r)
    j = P['J_PI']['bacak']
    for n in range(1, 41):
        if j[str(n)] != PI.get(n, 'NC'): h.append('Pi pini %d: %s, beklenen %s' % (n, j[str(n)], PI.get(n, 'NC')))
    if {int(b): n for b, n in P['K_BEYIN']['bacak'].items()} != KABLO: h.append('K_BEYIN sırası')
    for ag in ('PI_RST', 'PI_BOOT'):
        if not var((ag, 'GND'), '100k'): h.append('direnç eksik: %s – GND' % ag)
    for x, y in (('PI_TX', 'KB_TX'), ('KB_RX', 'PI_RX')):
        if not var((x, y), '1k'): h.append('seri direnç eksik: %s – %s' % (x, y))
    for q in P.values():                                                      # 12 V yalnız düşürücünün girişinde; düşürücü çıkışı Pi'ye yalnız ideal diyottan gider
        s = set(q['bacak'].values())
        if {'V5_BUCK', 'V5_PI'} <= s and q['deger'] not in ('LM74700QDBVRQ1', 'AO4430'): h.append('ideal diyot atlanmış')
        if 'VBAT_PI' in s and s & {'V5_PI', 'PI_TX', 'PI_RX', 'PI_RST', 'PI_BOOT'}: h.append('12 V Pi hattına değiyor')
    q = P['Q1']['bacak']
    if {q[i] for i in '123'} != {'V5_BUCK'} or {q[i] for i in '5678'} != {'V5_PI'}: h.append('ideal diyot ters')
    for ag, d in (('VBAT_PI', 'SMBJ18A'), ('V5_PI', 'SMBJ5.0A')):
        if not any(v['deger'] == d and v['bacak'] == {'1': ag, '2': 'GND'} for v in P.values()): h.append('darbe emici eksik ya da ters: ' + ag)
    return h


def hat(v3=3.3, seri_serit=1e3, seri_ana=1e3, cek=10e3, uc=30., fet=3.5):
    """Dört hattın gerilimi ve arıza akımı. seri_ana, cek: ANA KART'ın K_BEYIN dirençleri (../ana/ana_devre.py); EN ve GPIO 0'ı modülün 10 kΩ'u çeker."""
    dusuk = v3 * (seri_serit + seri_ana + uc) / (seri_serit + seri_ana + uc + cek); kum = v3 * (seri_ana + fet) / (seri_ana + fet + cek)
    return dict(rx_dusuk=dusuk, en_dusuk=kum, esik=.25 * v3, geri_mA=v3 / (seri_serit + seri_ana) * 1e3, kisa12_mA=(12.6 - v3) / seri_ana * 1e3, rc_ns=(seri_serit + seri_ana) * 60e-12 * 1e9, bit_ns=1e9 / 921600)


def guc(I=5.0, vin=(9.9, 11.1, 12.6), kart_mV=15., verim=.94, tja=(21.6, 51.3), ta=45.):
    """I: Pi'nin çektiği (A). verim: (T), LM61480 12 → 5 V, 400 kHz grafiği okunamadı; %92–95 bekleniyor. tja: TI SNVSBZ4A, değerlendirme kartı ve JESD 51-7. ta: Pi'nin üstündeki hava (T)."""
    b = BUCK['U_5F']; v = 1 + 100 / b['rfbb']; fet = max(.020, I * .0075 * 1.4); bas = I / 2 * .020 + I / 8 * .020; d = fet + bas + kart_mV / 1000
    dalga = (max(vin) - v) * v / (max(vin) * FSW * b['L'] * 1e-6); kayip = v * I * (1 / verim - 1); bobin = (I ** 2 + dalga ** 2 / 12) * b['dcr'] / 1000; ic = kayip - bobin
    return dict(v=v, V_nom=v - d, V_min=v * .985 - d, fet_mV=fet * 1e3, baslik_mV=bas * 1e3, kart_mV=kart_mV, dusum_mV=d * 1e3, pin_A=I / 2, giris_A={x: v * I / verim / x for x in vin}, dalga=dalga, tepe=I + dalga / 2, kayip_W=kayip, bobin_W=bobin, yonga_W=ic, fet_W=fet * I, yonga_C=[ta + ic * t for t in tja])


def liste():
    d = defaultdict(list); [d[q['deger'], q['dnp']].append(r) for r, q in P.items()]
    for (v, dnp), rs in sorted(d.items(), key=lambda x: (x[0][1], x[1][0][0], x[0][0])): no, kl, usd, kay = PARCA[v]; yield [' '.join(rs), v, no, kl, 0 if dnp or usd == 0 else len(rs), '[?]' if usd is None else usd, kay]


if __name__ == '__main__':
    h = denetle(); L = list(liste()); q = hat(); print('%d öğe, %d ağ, %d bacak' % (len(P), len(KART.aglar()), sum(map(len, KART.aglar().values())))); print('\n'.join(h) or 'denetim temiz')
    print('hat: RX düşük %.2f V, EN / GPIO 0 düşük %.2f V (eşik %.2f), enerjisiz yana %.1f mA, 12 V kısa devrede %.1f mA; RC %.0f ns, bit %.0f ns' % tuple(q[x] for x in ('rx_dusuk', 'en_dusuk', 'esik', 'geri_mA', 'kisa12_mA', 'rc_ns', 'bit_ns')))
    for i in (4., 5.): q = guc(i); print('%g A: Pi’de %.2f V (en kötü %.2f), düşüm %.0f mV, pin %.2f A, giriş %s; kayıp %.2f W (yonga %.2f, bobin %.2f) + diyot %.2f W, yonga %.0f–%.0f °C' % (i, q['V_nom'], q['V_min'], q['dusum_mV'], q['pin_A'], ' '.join('%gV:%.2fA' % x for x in q['giris_A'].items()), q['kayip_W'], q['yonga_W'], q['bobin_W'], q['fet_W'], *q['yonga_C']))
    print('fiyatı bilinenler %.1f USD; fiyatsız satır %d' % (sum(q[4] * q[5] for q in L if q[5] != '[?]'), sum(q[5] == '[?]' for q in L)))
    if '--yaz' in sys.argv:
        with open(os.path.join(BU, 'serit_devre.csv'), 'w', newline='', encoding='utf-8') as f: w = csv.writer(f); w.writerow('ref deger uretici_no kilif takilan birim_usd kaynak'.split()); w.writerows(L)
        with open(os.path.join(BU, 'serit_devre.net.json'), 'w', encoding='utf-8') as f: json.dump(dict(olcu_mm=[EN, BOY, 1.6], bant_mm=BANT, ayak_mm=AYAK, parca=P, ag={n: ['%s-%s' % x for x in q] for n, q in sorted(KART.aglar().items())}), f, ensure_ascii=False, indent=1)
    sys.exit(bool(h))
