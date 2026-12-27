#!/usr/bin/env python3
"""BEYİN KARTI: Pi 5'in 40 pinli başlığına oturan, hazır araç kitinin tek kartı (belge: ../beyin-karti-sema.md).

    python3 -B elektrik/beyin/beyin_devre.py           denetler; güvenli durum ve güç hesabı yazar
    python3 -B elektrik/beyin/beyin_devre.py --yaz     beyin_devre.csv ve beyin_devre.net.json yazar

'NC' = bilerek boş bacak. dnp = yeri var, dizilmez. LED: 1 anot, 2 katot. MOSFET SOT-23: 1 kapı, 2 kaynak, 3 savak."""
import csv, json, os, re, sys
from collections import defaultdict
BU = os.path.dirname(os.path.abspath(__file__)); KOK = os.path.join(BU, '..')
sys.path[:0] = [BU, os.path.join(KOK, 'bolge')]
from bolge_devre import ESP_GND, ESP_GPIO, Kart
from beyin_parca import PARCA
EN, BOY = 65, 71                                                             # mm; Pi ekseni: x = px, y = 71 − py (py 56'dan sonrası araç fişlerinin çıkıntısı)

# Pi 5 başlığı: yalnız sözleşmedeki uçlar bağlı. 27 / 28 (HAT kimliği), 1 / 17 (Pi'nin 3,3 V'u) ve öbür GPIO'lar boş.
PI_GND = (6, 9, 14, 20, 25, 30, 34, 39)
PI = {2: 'V5_PI', 4: 'V5_PI', 8: 'PI_TX', 10: 'PI_RX', 16: 'PI_RST', 18: 'PI_BOOT', **{n: 'GND' for n in PI_GND}}
# ESP32: yazılımdaki ad → (GPIO, ağ). Bacaklar zone_m_tek ile aynı; test pinler.h ile karşılaştırır.
ESP = {'STEER': (40, 'STEER_3V'), 'ESC': (41, 'ESC_3V'), 'DRIVE_EN': (47, 'DRV_IO'), 'KALP': (37, 'KALP'), 'SDA': (14, 'SDA_G'), 'SCL': (15, 'SCL_G'), 'GNSS_TX': (17, 'GPS_TX_G'), 'GNSS_RX': (18, 'GPS_RX_G'), 'HALL': (39, 'HALL_G'),
       'CAN_RX': (2, 'CAN_RX'), 'USB_DN': (19, 'USB_DN'), 'USB_DP': (20, 'USB_DP'), 'BOOT': (0, 'IO0')}
ISIK = {'FAR': 7, 'STOP': 8, 'SOL': 11, 'SAG': 13, 'GERI': 16}                # sade.h varsayılanları
YAZILIMDA_BOS = {'CAN_TX': 'alıcı-verici yok', 'KILL': 'GÜÇ KARTI yok', 'CHG_PRESENT': 'iç direnç yukarı çeker = fiş yok'}


def kur():
    k = Kart('BEYİN KARTI', EN, BOY); p, R, C = k.p, k.R, k.C
    # ---- giriş: fiş → sigorta → ters bağlantı MOSFET'i → darbe emici → düşürücü
    k.fis('J_PIL', 'S2P-VH', 'VBAT GND', not_='2S–4S LiPo')
    p('F1', '5A yuvalı', {1: 'VBAT', 2: 'VBAT_F'}); p('Q1', 'AOD4185', {1: 'QG', 2: 'VBAT_F', 3: 'VIN'}, 'ters bağlantı: savak pilde, kaynak yükte'); p('D1', 'BZX84C12', {1: 'QG', 2: 'NC', 3: 'VIN'}, 'kapı gerilimi ≤ 12 V'); R('100k', 'QG', 'GND')
    p('D2', 'SMBJ18A', {1: 'VIN', 2: 'GND'}, '1 katot'); p('CE1', '100u 35V', {1: 'VIN', 2: 'GND'}, 'uzun pil kablosunun çınlaması'); C('10u 50V', 'VIN'); C('10u 50V', 'VIN'); C('100n 50V', 'VIN')
    p('U1', 'D42V55F5', {'VIN': 'VIN', 'GND': 'GND', 'VOUT': 'V5_BUCK', 'EN': 'NC', 'PG': 'NC', 'VRP': 'NC'}, 'pimlerle lehimlenen hazır düşürücü')
    # ---- 5 V: ideal diyot → Pi pinleri. USB-C takılıysa akım düşürücüye geri gitmez
    p('U2', 'LM74700QDBVRQ1', {1: 'VCAP', 2: 'GND', 3: 'V5_BUCK', 4: 'V5_PI', 5: 'DG', 6: 'V5_BUCK'}); C('100n', 'VCAP', 'V5_BUCK'); p('Q2', 'AO4430', {**{n: 'V5_BUCK' for n in (1, 2, 3)}, 4: 'DG', **{n: 'V5_PI' for n in (5, 6, 7, 8)}}, 'kaynak düşürücüde')
    C('22u 10V', 'V5_BUCK'); C('22u 10V', 'V5_PI'); C('22u 10V', 'V5_PI')
    p('J_PI', '2x20 uzun soket', {n: PI.get(n, 'NC') for n in range(1, 41)}, 'kartın altında; uçlar üstten lehimlenir')
    p('U3', 'TLV1117LV33', {1: 'GND', 2: 'V3', 3: 'V5_PI'}, '2 = kulak'); C('1u', 'V5_PI'); C('22u 10V', 'V3')
    # ---- ESP32 ve Pi hattı
    g = {q[0]: q[1] for q in ESP.values()}; g.update({v: 'L_%s_IO' % a for a, v in ISIK.items()}); b = {n: 'GND' for n in ESP_GND}; b.update({pad: g.get(x, 'NC') for x, pad in ESP_GPIO.items()}); b.update({3: 'V3', 39: 'TXD0', 40: 'RXD0', 45: 'EN'})
    p('U4', 'ESP32-S3-MINI-1-N8', b); R('10k', 'V3', 'EN'); C('1u', 'EN'); R('10k', 'V3', 'IO0'); C('22u 10V', 'V3'); C('100n', 'V3')
    R('1k', 'PI_TX', 'RXD0', not_='bir taraf enerjisizken akım ≤ 3,3 mA'); R('1k', 'TXD0', 'PI_RX'); R('10k', 'RXD0', 'V3', not_='Pi’nin seri hattı açılana kadar 1; Pi 0 sürünce 0,3 V')
    for q, ag, ic in (('Q3', 'PI_RST', 'EN'), ('Q4', 'PI_BOOT', 'IO0')): p(q, 'BSS138', {1: ag, 2: 'GND', 3: ic}, 'Pi’de 1 = etkin'); R('100k', ag, 'GND', not_='Pi kapalı ya da açılırken etkisiz')
    k.fis('K_RST', 'PTS810', 'EN GND', not_='kapak kapalıyken de basılır'); k.fis('K_BOOT', 'PTS810', 'IO0 GND')
    R('10k', 'CAN_RX', 'V3', not_='CAN alıcısı yok: hat çekinik'); k.fis('J_SERVIS', 'servis 1x6', 'V3 GND USB_DN USB_DP EN IO0', dnp=True, not_='kurtarma: ESP32’nin kendi USB’si; 5 V bağlı değil')
    # ---- bekçi + sürüş izni (ANA KART ile aynı mantık)
    p('U5', 'SN74LVC1G123DCTR', {1: 'GND', 2: 'KALP', 3: 'V3', 4: 'GND', 5: 'KALP_Q', 6: 'WD_C', 7: 'WD_RC', 8: 'V3'}); C('100n', 'V3'); R('47k', 'WD_RC', 'V3'); C('4u7 10V', 'WD_C', 'WD_RC', not_='≈ 0,22 sn (T)'); R('100k', 'KALP', 'GND')
    p('Q5', 'BSS138', {1: 'KALP_Q', 2: 'DRV_IO', 3: 'OE_N'}, 'atış varken ve GPIO 47 = 0 iken açar'); R('10k', 'DRV_IO', 'V3'); R('10k', 'OE_N', 'V3'); R('100k', 'KALP_Q', 'GND')
    p('U6', 'SN74AHCT125PWR', {1: 'OE_N', 2: 'STEER_3V', 3: 'STEER_Y', 4: 'OE_N', 5: 'ESC_3V', 6: 'ESC_Y', 7: 'GND', 8: 'NC', 9: 'GND', 10: 'V5_PI', 11: 'NC', 12: 'GND', 13: 'V5_PI', 14: 'V5_PI'}); C('100n', 'V5_PI')
    for n in ('ESC', 'STEER'): R('10k', n + '_3V', 'GND'); R('220', n + '_Y', n + '_S'); R('100k', n + '_S', 'GND')
    k.fis('J_ESC', 'servo yatık 1x3', 'GND BEC ESC_S', not_='BEC’li ESC: araç içi 5–8,4 V buradan gelir'); k.fis('J_YON', 'servo yatık 1x3', 'GND BEC STEER_S', not_='servo gücünü BEC’ten alır; kartın 5 V’una bağlı değil')
    # ---- lamba bölümü (istenmezse dizilmez)
    p('F2', '1A sigorta', {1: 'BEC', 2: 'BEC_L'}); p('JP1', 'lehim köprüsü', {1: 'BEC_L', 2: 'LAMBA'}, 'AÇIK gelir; lambalar BEC’ten beslenecekse lehimlenir')
    for i, a in enumerate(ISIK): q = 'Q%d' % (6 + i); p(q, 'AO3400A', {1: 'L_%s_G' % a, 2: 'GND', 3: 'L_' + a}); R('220', 'L_%s_IO' % a, 'L_%s_G' % a); R('100k', 'L_%s_G' % a, 'GND')
    k.fis('J_LAMBA', '105314-1208', 'LAMBA LAMBA L_FAR L_STOP L_SOL L_SAG L_GERI GND', not_='siyah; kanal ≤ 0,5 A, toplam ≤ 1 A')
    # ---- genişleme
    p('PTC1', 'PTC 0,5 A 1206', {1: 'V5_PI', 2: 'V5_EK'}); C('10u 16V', 'V5_EK'); k.fis('J_EK', '105314-2208', 'V5_EK GND V3 SDA SCL GPS_TX GPS_RX HALL', not_='doğal renk; GPS_TX = ESP32 çıkışı')
    for n in ('SDA', 'SCL', 'GPS_TX', 'GPS_RX', 'HALL'): R('100', n + '_G', n)
    for n in ('SDA_G', 'SCL_G', 'HALL_G'): R('4k7', 'V3', n)
    R('10k', 'V3', 'GPS_RX_G')
    # ---- ışıklar
    p('LD1', 'LED yeşil', {1: 'LD1_A', 2: 'GND'}, '5 V var'); R('2k2', 'V5_PI', 'LD1_A'); p('LD2', 'LED kırmızı', {1: 'LD2_A', 2: 'KALP_Q'}, 'ESP32 durdu; açılışta da yanar'); R('2k2', 'V3', 'LD2_A')
    return k


KART = kur(); P = KART.P
# Kartın her ağından geçen en büyük sürekli akım (A): yerleşim ve yol genişliği buradan
AKIM = {'VBAT': 4.0, 'VBAT_F': 4.0, 'VIN': 4.0, 'V5_BUCK': 5.0, 'V5_PI': 5.0, 'V3': .4, 'V5_EK': .5, 'BEC': 1.0, 'BEC_L': 1.0, 'LAMBA': 1.0, **{'L_' + a: .5 for a in ISIK}}
RAY = {'GND', 'VBAT', 'VIN', 'V5_BUCK', 'V5_PI', 'V3', 'BEC'}


def yazilim():
    """pinler.h: ZONE_M + ortak bölüm → {ad: gpio}; sade.h → varsayılan lamba uçları."""
    s = open(os.path.join(KOK, '..', 'pi', 'bolge', 'pinler.h'), encoding='utf-8').read(); o = s.split('#if defined(ZONE_F)')[0] + s.split('#elif defined(ZONE_M)')[1].split('#elif defined(ZONE_R)')[0]
    return {a: int(v) for a, v in re.findall(r'^\s*#define\s+PIN_(\w+)\s+(\d+)', o, re.M)}


def denetle(P=P, pin=None):
    h = []; a = defaultdict(list); [a[n].append((r, b)) for r, q in P.items() for b, n in q['bacak'].items() if n != 'NC']
    for n, L in a.items():
        if len({r for r, _ in L}) < 2 and n not in (): h.append('tek parçalı ağ: ' + n)
    for r, q in P.items():
        if q['deger'] not in PARCA: h.append('parça listesinde yok: %s %s' % (r, q['deger']))
        if len(q['bacak']) > 1 and len(set(q['bacak'].values())) == 1: h.append('kısa devre parça: ' + r)
    j = P['J_PI']['bacak']                                                   # sözleşme
    for n, bek in {2: 'V5_PI', 4: 'V5_PI', 8: 'PI_TX', 10: 'PI_RX', 16: 'PI_RST', 18: 'PI_BOOT', 1: 'NC', 17: 'NC', 27: 'NC', 28: 'NC'}.items():
        if j[str(n)] != bek: h.append('Pi pini %d: %s, beklenen %s' % (n, j[str(n)], bek))
    if sum(v == 'GND' for v in j.values()) < 8: h.append('Pi başlığında GND eksik')
    e = P['U4']['bacak']; pin = yazilim() if pin is None else pin
    for ad, (g, n) in ESP.items():
        if e[str(ESP_GPIO[g])] != n: h.append('ESP32 %s: GPIO %d ağı %s' % (ad, g, e[str(ESP_GPIO[g])]))
        if ad not in ('USB_DN', 'USB_DP', 'BOOT') and pin.get(ad) != g: h.append('pinler.h: %s = %s, kartta GPIO %d' % (ad, pin.get(ad), g))
    for ad, g in pin.items():
        if ad in ('KILL', 'CHG_PRESENT', 'CAN_TX') and e[str(ESP_GPIO[g])] != 'NC': h.append('boş kalmalı: ' + ad)
    if e[str(ESP_GPIO[46])] != 'NC': h.append('GPIO 46 açılışta boşta kalmalı')
    for ag, ohm_, ne in (('DRV_IO', '10k', 'V3'), ('RXD0', '10k', 'V3'), ('EN', '10k', 'V3'), ('IO0', '10k', 'V3'), ('PI_RST', '100k', 'GND'), ('PI_BOOT', '100k', 'GND')):
        if not any(q['deger'] == ohm_ and set(q['bacak'].values()) == {ag, ne} for q in P.values()): h.append('direnç eksik: %s – %s' % (ag, ne))
    for q, ag in (('K_RST', 'EN'), ('K_BOOT', 'IO0')):
        if set(P.get(q, {'bacak': {}})['bacak'].values()) != {ag, 'GND'}: h.append('düğme eksik: ' + q)
    for v in P.values():                                                      # servo ve lamba hiçbir yolla kartın 5 V'una bağlı değil
        s = set(v['bacak'].values())
        if s & {'BEC', 'BEC_L', 'LAMBA'} and s & {'V5_PI', 'V5_BUCK', 'V3', 'VIN'}: h.append('BEC kartın beslemesine değiyor')
    for r, arti in (('U5', 'V3'), ('U6', 'V5_PI'), ('U4', 'V3'), ('U3', 'V5_PI')):
        if not any(x[0] == 'C' and set(q['bacak'].values()) == {arti, 'GND'} for x, q in P.items()): h.append('kapasitörsüz: ' + r)
    return h


ohm = lambda s: float(re.match(r'^(\d+)([kM]?)(\d*)', s)[1] + '.' + (re.match(r'^(\d+)([kM]?)(\d*)', s)[3] or '0')) * {'': 1, 'k': 1e3, 'M': 1e6}[re.match(r'^(\d+)([kM]?)(\d*)', s)[2]]


def coz(gpio=(), pi=(), kalp=False, v3=3.3, v5=5., ilk=0.):
    """Durgun gerilimler (ana_devre.coz'un küçüğü): dirençler + BSS138 / AO3400A (eşik 1,5 V) + tampon. gpio / pi: {no: 0/1} sürülen uçlar; ötekiler boşta."""
    ray = {'GND': 0, 'V3': v3, 'V5_PI': v5, 'BEC': 6.}; ag = sorted({n for q in P.values() for n in q['bacak'].values()} - {'NC'} - set(ray)); V = {**{n: ilk for n in ag}, **ray}
    kay = [(P['U4']['bacak'][str(ESP_GPIO[g])], 1 / 30, v3 * d) for g, d in dict(gpio).items()] + [(PI[n], 1 / 30, 3.3 * d) for n, d in dict(pi).items()] + ([('KALP_Q', 1 / 30, v3 * kalp)] if v3 else [])
    for _ in range(20):
        kol = [(q['bacak']['1'], q['bacak']['2'], 1 / ohm(q['deger'])) for r, q in P.items() if re.match(r'R\d', r)]; s = list(kay)
        for q in P.values():
            if q['deger'] in ('BSS138', 'AO3400A'):
                g, a, d = (q['bacak'][i] for i in '123')
                if V[g] - min(V[a], V[d]) > 1.5: kol.append((a, d, 1 / 6))
        b = P['U6']['bacak']
        for oe, i, o in (('1', '2', '3'), ('4', '5', '6')):
            if v5 and V[b[oe]] < 2: s.append((b[o], 1 / 30, v5 if V[b[i]] > .8 else 0))
        y = dict(V)
        for _ in range(3000):                                                  # Gauss-Seidel yeter: ağ küçük
            en = 0
            for n in ag:
                T = [(c, y[w]) for u, v, c in kol for w, m in ((u, v), (v, u)) if m == n] + [(c, v) for m, c, v in s if m == n]
                if T: t = sum(c * v for c, v in T) / sum(c for c, _ in T); en = max(en, abs(t - y[n])); y[n] = t
            if en < 1e-6: break
        if all(abs(y[n] - V[n]) < 1e-3 for n in ag): return y
        V = y
    raise RuntimeError('kararlı durum yok')


SUR = {47: 0, 40: 1, 41: 1}
KAPALI = {'ESC_S': (0, .3), 'STEER_S': (0, .3)}; SONUK = {'L_%s_G' % a: (0, .3) for a in ISIK}
DURUM = [('ESP32 sıfırlanıyor', dict(), {'OE_N': (2.4, 3.4), **KAPALI, **SONUK}), ('sürüş açık', dict(gpio=SUR, kalp=True), {'OE_N': (0, .5), 'ESC_S': (4, 5.1), 'STEER_S': (4, 5.1)}),
         ('yazılım takıldı, uçlar son hâlinde', dict(gpio=SUR, kalp=False), {'OE_N': (2.4, 3.4), **KAPALI}), ('atış var, GPIO 47 boşta', dict(gpio={40: 1, 41: 1}, kalp=True), {'OE_N': (2, 3.4), **KAPALI}),
         ('Pi 0 gönderiyor (TX = 0)', dict(pi={8: 0}), {'RXD0': (0, .5)}), ('Pi kapalı ya da açılıyor (uçlar boşta)', dict(), {'EN': (3, 3.4), 'IO0': (3, 3.4), 'RXD0': (3, 3.4), 'OE_N': (2.4, 3.4)}), ('Pi sıfırlıyor (GPIO 23 = 1)', dict(pi={16: 1, 18: 0}), {'EN': (0, .3), 'IO0': (3, 3.4)}),
         ('Pi yüklemeye alıyor (GPIO 23, 24 = 1)', dict(pi={16: 1, 18: 1}), {'EN': (0, .3), 'IO0': (0, .3)}), ('3,3 V yok, 5 V var', dict(v3=0.), KAPALI)]


def durumlar():
    h, s = [], []
    for ad, g, bek in DURUM:
        a, b = coz(**g), coz(**g, ilk=3.)
        h += ['%s: %s boşta (%.2f / %.2f V)' % (ad, n, a[n], b[n]) for n in bek if abs(a[n] - b[n]) > .05] + ['%s: %s = %.2f V' % (ad, n, a[n]) for n, (x, y) in bek.items() if not x - .01 <= a[n] <= y + .01]
        s.append('%-40s %s' % (ad, ' · '.join('%s %.2f' % (n, a[n]) for n in bek if n not in SONUK)))
    return h, s


def guc(I=5.0, pil=(6.6, 7.4, 11.1, 14.8, 16.8), kart_mV=None):
    """Pi başlığındaki en düşük gerilim ve pil akımı. Düşürücü verimi üretici grafiğinden okuma (T); direnç: AO4430 7,5 mΩ × 1,4 (sıcak), LM74700 düzenlemesi ≥ 20 mV, başlık 2 paralel pin × 2 temas × 10 mΩ (T), GND 8 pin."""
    fet = max(.020, I * .0075 * 1.4); bas = I / 2 * .020 + I / 8 * .020; kart = (15 if kart_mV is None else kart_mV) / 1000; d = fet + bas + kart
    return dict(fet_mV=fet * 1e3, baslik_mV=bas * 1e3, kart_mV=kart * 1e3, dusum_mV=d * 1e3, V_nom=5.0 - d, V_min=4.85 - d, pin_A=I / 2, pil_A={v: 5 * I / .93 / v for v in pil}, isi_W=5 * I * (1 / .945 - 1))


def liste():
    d = defaultdict(list); [d[q['deger'], q['dnp']].append(r) for r, q in P.items()]
    for (v, dnp), rs in sorted(d.items(), key=lambda x: (x[0][1], x[1][0][0], x[0][0])): no, kl, usd, kay = PARCA[v]; yield [' '.join(rs), v, no, kl, 0 if dnp or usd == 0 else len(rs), '[?]' if usd is None else usd, kay]


if __name__ == '__main__':
    h = denetle(); g, s = durumlar(); L = list(liste()); print('%d öğe, %d ağ, %d bacak' % (len(P), len(KART.aglar()), sum(map(len, KART.aglar().values())))); print('\n'.join(s)); print('\n'.join(h + g) or 'denetim temiz')
    for i in (3., 5.): q = guc(i); print('%g A: düşüm %.0f mV, Pi’de %.2f V (en kötü %.2f), pin başına %.2f A, düşürücü ısısı %.1f W, pil %s' % (i, q['dusum_mV'], q['V_nom'], q['V_min'], q['pin_A'], q['isi_W'], ' '.join('%gV:%.1fA' % x for x in q['pil_A'].items())))
    print('fiyatı bilinenler %.0f USD; fiyatsız satır %d' % (sum(q[4] * q[5] for q in L if q[5] != '[?]'), sum(q[5] == '[?]' for q in L)))
    if '--yaz' in sys.argv:
        with open(os.path.join(BU, 'beyin_devre.csv'), 'w', newline='', encoding='utf-8') as f: w = csv.writer(f); w.writerow('ref deger uretici_no kilif takilan birim_usd kaynak'.split()); w.writerows(L)
        with open(os.path.join(BU, 'beyin_devre.net.json'), 'w', encoding='utf-8') as f: json.dump(dict(olcu_mm=[EN, BOY, 1.6], parca=P, ag={n: ['%s-%s' % x for x in q] for n, q in sorted(KART.aglar().items())}), f, ensure_ascii=False, indent=1)
    sys.exit(bool(h + g))
