#!/usr/bin/env python3
"""On modül kartının yerleşimi: kilif.json + ../modul_devre.py → <kart>_yerles.json.   python3 modul_yer.py [KART …] [-n tohum sayısı]
KiCad ekseni, ön yüzden bakış: x = modeldeki kart x'i, y = BOY − modeldeki y (blender/v3/doku/kartlar.json); BURUN: ZONE_F'nin ekseninden (5, 7.5) kaydırılmış.
Fişler, delikler, ışıklar elle (gerekçeleri yanında); küçük parçaları ../../bolge/kicad/bolge_yer.py'nin araması koyar. PARK'ın bütün devresi arka yüzdedir: arama aynalı kartta yapılır, sonra çevrilir."""
import importlib.util, json, math, os, sys
from concurrent.futures import ProcessPoolExecutor
BU = os.path.dirname(os.path.abspath(__file__)); BOLGE = os.path.join(BU, '..', '..', 'bolge', 'kicad'); sys.path[:0] = [BU, os.path.join(BU, '..'), BOLGE]


def kopya(ad):
    """Bölge betiğinin AYRI kopyası: ayarları değişince asıl modül ve testleri etkilenmez."""
    q = importlib.util.spec_from_file_location('modul_' + ad, os.path.join(BOLGE, ad + '.py')); m = importlib.util.module_from_spec(q); y = list(sys.path); q.loader.exec_module(m); sys.path[:] = y; return m


T = kopya('bolge_yer')
import bolge_yer as ASIL
import modul_devre as D
from parcalar import PARCA
T.BU = BU; T.KL = json.load(open(os.path.join(BU, 'kilif.json'))); T.KENAR = set()
T.YUK = {**{k: 1.5 for k in T.KL}, 'D8 SMD': 10.2, 'NF 2x4 yatık': 8.6, 'NF 1x8 yatık': 6.2, 'NF 1x5 yatık': 6.2, 'NF 1x4 yatık': 6.2, 'NF 1x2 yatık': 6.2, 'SM08B-GHS-TB': 4.3, 'NF 1x3': 10.0, 'NF 1x4': 10.0, 'NF 2x4 L': 10.0, '1210': 2.8, 'Minicast': 7.0, 'USB4105-GF-A': 3.3, 'Adafruit 5470': 5.8, 'SMB': 2.6, 'SRP6060FA': 6.0, '43650-0200': 6.2, 'tel 1x11': .1, 'tel 2x4': .1, 'tel 2x4 üst': .1}      # gövde; takılı kablonun payı ayrı. 1,5 = küçük parçaların üst sınırı
ADLAR = ('PARK', 'YAN_L', 'YAN_R', 'BURUN', 'PORT', 'MODUL', 'MOTOR', 'KAM_FIS', 'KAM_YUVA', 'KAM_UST'); YUKLER = {'KAM_FIS': {'VBAT_PI': 1.6, 'V5_KAM': 2.8, 'SW': 2.8, 'V5_SAG': .5, 'V5_ARKA': .5}, 'KAM_YUVA': {'V5_KY': 1.0, 'V5_ON': .5, 'V5_SOL': .5}, 'KAM_UST': {'V5_ON': .5, 'V5_SOL': .5}, 'YAN': {'V5_X3L': 2.2, 'V5_X3R': 2.2, 'VPARK_M': .04}, 'PORT': {'CHG_P': 3, 'CHG_N': 3, 'BAL_BP': .5, 'BAL_B2': .5, 'BAL_B1': .5, 'BAL_BN': .5, 'V5_R': .48, 'V5_HALKA': .48}, 'MODUL': {'V5': .35}, 'MOTOR': {}, 'BURUN': {}, 'PARK': {}}
TOHUM = {'PARK': [4]}      # sıkışık kart: yolların tamamı çizilebilen yerleşim (17 aday içinde denendi), en kısa bağlantılı olan değil
SONRA = {'PARK': {'R6': [12.6, 4.2, 0, 1]}}      # aramadan sonra elle konan: adres direncine aramayla yer açılınca yolların hepsi çizilemiyordu (24 yerleşim denendi)
KOSE = 1.5; U1_PARK, U2_PARK = (5.2, 7.8, 180), (10.4, 7.4, 180)


class M(T.Kart):
    def __init__(s, ad):
        s.z = s.ad = ad; s.dosya = ad.lower(); s.G = D.kartlar()[ad]; s.EN, s.BOY = float(s.G.en), float(s.G.boy); s.P = s.G.P; s._on = {}; s.AKIM = YUKLER[ad[:3] if ad[:3] == 'YAN' else ad]; s.GUCLU = set(s.AKIM); s.ZEMIN = {'GND'}; s.AGIR = {}
        s.SABIT, s.BLOKLAR, s.YATIK, s.SAHIP, s.MODEL = {}, {}, {}, {}, {}; s.SINIR, s.DIK, s.BOS, s.VIDA = [], [], [], []; s.ANTEN = (-9, -9, -9, -9); s.GOLGE = None; s.AYNA = ad == 'PARK'; s.DELIK = 'M2'; s.TOPRAK, s.KATLAR = 'FB', 4 if ad == 'PARK' or ad[:3] == 'KAM' else 2; s.INCE = ad == 'PARK'; s.KURAL = (.15, .15, .45, .2) if ad == 'PARK' else (.2, .2, .6, .3)      # yol, aralık, delik dışı, matkap
        {'P': s.park, 'Y': s.yan, 'B': s.burun, 'O': s.port, 'M': s.modul, 'MO': s.motor, 'KAM_FIS': s.kam_fis, 'KAM_YUVA': s.kam_yuva, 'KAM_UST': s.kam_ust}[ad if ad[:3] == 'KAM' else 'O' if ad == 'PORT' else 'MO' if ad == 'MOTOR' else ad[0]]()

    def kl(s, ref):
        d = s.P[ref]['deger']; k = PARCA[d]['kilif']
        if s.ad.startswith('YAN') and ref.endswith('_LED'): return 'ped guc'
        if d.startswith('NF 2x4') and d != 'NF 2x4 L': return 'NF 2x4 yatık'
        if d == 'NF 1x8 yatık': return d
        if ref[:2] == 'LD' and k == '0603': return 'LED0603'
        return d if d in T.KL else k if k in T.KL else ('C' if ref[0] == 'C' else 'R') + k

    def geo(s, ref, a, alt=0):
        r = super().geo(ref, a, alt)
        return (r[0], [(n, x, y, -.6, -.6, d, no) for n, x, y, w, h, d, no in r[1]], r[2]) if ref == 'BZ1' and alt else r      # aynalı aramada öbür yüzün yüzey pedi yer kaplamaz

    def dis(s):
        """Kartın dış hattı."""
        if s.ad == 'PARK': return [(7.5 + 7.5 * math.cos(math.radians(t)), 7.5 + 7.5 * math.sin(math.radians(t))) for t in range(0, 360, 5)]
        E, B, k = s.EN, s.BOY, KOSE
        if s.ad == 'BURUN': return [(k, 0), (KULAK - k, 0), (KULAK, k), (KULAK, 2.5), (E - k, 2.5), (E, 2.5 + k), (E, B - k), (E - k, B), (k, B), (0, B - k), (0, k)]
        return [(k, 0), (E - k, 0), (E, k), (E, B - k), (E - k, B), (k, B), (0, B - k), (0, k)]

    def dik(s, ref, x, y, a=0, alt=0): s.fis_dik(ref, x, s.BOY - y, a, alt); s.MODEL[ref] = None

    def park(s):
        """Ø15; ön yüzde yalnız dönüştürücü. Kuyruk pedi modeldeki yerinde (merkezden 4,2 mm yukarıda)."""
        s.koy('BZ1', 7.5, 7.5, 0, 0 if not s.AYNA else 1); s.koy('J1', 7.5, 2.1, 0); s.TOPRAK = 'F12B'; r = 7.5 - .2
        for i in range(150):
            y = (i + .5) / 10 - 7.5; w = math.sqrt(max(0, r * r - y * y)); s.BOS += [(0, i / 10, 7.5 - w, (i + 1) / 10), (7.5 + w, i / 10, 15, (i + 1) / 10)]
        g = s.grup; g('U1', *[r for r in s.P if r[0] in 'CR' and set(s.P[r]['bacak'].values()) & {'VPWR', 'VDRV', 'INP', 'INP_R', 'INN', 'FLT'}]); s.koy('U1', *U1_PARK); g('U3', 'C1', 'C2'); s.koy('U2', *U2_PARK); g('U2', 'C7', 'C10'); s.AGIR.update(INP=3, INP_R=2, INN=3, FLT=2, VDRV=3, OUTA=2, OUTB=2, VPWR=2)

    def yan(s):
        """Fişler modeldeki yerde. İki yan sensör tek dik fişte (kablo yukarı takılır, sonra yana kırılır): Nano-Fit 1×4’ün uzun kenarı ön kenar boyunca, kilidi açık yanda."""
        L = s.ad[-1] == 'L'; X = (lambda x: x) if L else (lambda x: 45 - x); a = 'LR'['LR'.index(s.ad[-1])]; k = 1 if L else -1
        s.VIDA = [(41.5, 15.2), (3.5, 9.0)] if L else [(41.5, 9.0), (3.5, 15.2)]; s.fis_yatik('X3' + a, X(45), 18 - 6, k, 0); s.MODEL['X3' + a] = None
        s.dik('Y%s_P1' % a, X(16.3), 14.3, 90)
        s.koy('Y%s_LED' % a, X(32.5), 16.1, 0 if L else 180); s.koy('CE1', X(13.2), 6.2, 0 if L else 180); s.grup('X3' + a, 'C1', 'R1', 'C2')
        s.BOS = [(min(X(28), X(31)), 0, max(X(28), X(31)), 18), (0, 0, 5, 6) if L else (40, 0, 45, 6), (min(X(31.2), X(33.8)), 13.6, max(X(31.2), X(33.8)), 14.75)]

    def burun(s):
        """ZONE_F'nin üstünde: üç dikme deliği ve X9'un on iki pimi ZONE_F'nin KiCad kartındaki yerlerden hesaplanır."""
        F = ASIL.kart('F'); s.DELIK = 'M2,5'; s.VIDA = [(x - 5, y - 7.5) for x, y in F.VIDA[4:]]; kx, ky, ka, _ = F.SABIT['X9']; H = {q[6]: (kx + q[1] - 5, ky + q[2] - 7.5) for q in F.geo('X9', ka, 0)[1]}; tam = None
        for a in (0, 90, 180, 270):
            q = {p[6]: p[1:3] for p in s.geo('X9', a, 1)[1]}; dx, dy = H['1'][0] - q['1'][0], H['1'][1] - q['1'][1]
            if all(math.dist((q[n][0] + dx, q[n][1] + dy), H[n]) < .02 for n in H): tam = (dx, dy, a, 1)
        assert tam, 'X9: hiçbir dönüşte pimler ZONE_F ile çakışmıyor'; s.koy('X9', *tam); s.SOKET = H
        s.koy('J_OLED', 2.1, 18.0, 90); s.koy('J_DUGME', 42.6, 22.9, 0); s.koy('J_USB', 60 - 3.73 + .5, 13.45, 90); s.OLED, s.DUGME = (.5, 12, 38.5, 24), (45, 14.5, 6.2)
        s.BOS = [(0, 0, KULAK + .3, 2.5), (KULAK, 0, 60, 2.8), s.OLED, (38.6, 8.1, 51.4, 20.9)]; s.MODEL = {'X9': None}; s.grup('J_USB', 'U1', 'R1', 'R2', 'C2'); s.grup('J_OLED', 'C1'); s.AGIR.update(USB_DP=2, USB_DN=2)

    def port(s):
        """Port ekseni (20,5; 7,2) ve delikler modelden. X5'in gerçek gövdesi 11,8 mm derin: LED ve vidaya çarpmasın diye kart 47,5 → 52 mm. Uçtaki LED'ler çeyrek dönük."""
        s.VIDA = [(36.0, 19.2), (5.0, 19.2)]; s.fis_yatik('X5', 52, s.BOY - 11.7, 1, 1); s.koy('PORT_FIS', 20.5, 7.2, 0); s.koy('R_HALKA', 14.5, 21.9, 0); s.MODEL = {'X5': None, 'PORT_FIS': None}
        for i, (x, y, a) in enumerate(((-10, 4.6, 180), (-18.6, 0, 90), (-10, -4.6, 0), (0, -4.6, 0), (10, -4.6, 0), (18.6, 0, 270), (10, 4.6, 180), (0, 4.6, 180)), 1): s.koy('LD%d' % i, 20.5 + x, 7.2 + y, a); s.grup('LD%d' % i, 'C%d' % i)
        s.BOS = [(3.0, 3.7, 38.0, 10.7), (12.4, 9, 18.7, 17.3), (12.4, 13.3, 44, 17.3), (37.8, 13, 44, 23.4)]; s.TOPRAK = 'FB'

    def modul(s): s.VIDA = [(3, 3), (31, 19)]; s.dik('J_EK', 16.5, 5.3, 90); s.koy('J_MOD', 13.5, 20.2, 0); s.MODEL['J_MOD'] = None; s.grup('U1', 'C1', 'C2', 'C3'); s.grup('U2', 'C4', 'R1', 'C5'); s.grup('IR1', 'R2', 'C6', 'D3'); s.AGIR['IR_OUT'] = 2


    def motor(s):
        """Kart ESC ile motorun arasında dik durur: x = 0 ESC yanı, x = 48 motor yanı, y = 0 üst kenar. Her fiş gideceği yere bakar, kablolar karşılaşmaz."""
        s.DELIK = 'M2,5'; s.VIDA = [(4, 22.4), (17, 3.2), (24, 22.4)]; s.fis_yatik('J_ESCS', 0, s.BOY - 9.5, -1, 0); s.fis_yatik('J_HALL', 48, s.BOY - 6.4, 1, 0); s.koy('K_MOTOR', 27.5, 3.1, 180); s.MODEL = {r: None for r in ('J_ESCS', 'J_HALL', 'K_MOTOR')}
        s.AGIR.update(AIN_M=2, AIN_E=2, AIN_B=2); g = s.grup; g('U1', *[r for r in s.P if r[0] in 'CR' and set(s.P[r]['bacak'].values()) & {'AIN_M', 'AIN_E', 'AIN_B'}]); g('J_HALL', 'C6')


    def kam_fis(s):
        """Bütün yerler elle. x: aracın sağından soluna, y: arkadan öne (fişlerin ağzı y = 36). Modelin 34 × 36 mm’si; ağızların yeri ../../kam-kartlari-sema.md’de modelle karşılaştırılır.
        USB çiftleri çaprazlanmasın diye tel sırası, ESD ve fişler aynı sıradadır."""
        s.VIDA = [(2.3, 2.3), (31.7, 2.3)]; k = s.koy; s.TOPRAK = 'FB'
        for r, *q in (('K_PI', 6.5, 27.03, 180), ('K_SAG', 20.1, 25.62, 270), ('K_KAM', 31.75, 23.12, 270), ('K_ARKA', 6.6, 10.25, 90), ('J_KAMB', 20.0, 17.1, 180), ('U1', 21.9, 9.0, 0), ('L1', 29.9, 8.3, 0), ('C1', 18.9, 2.3, 0), ('C2', 23.9, 2.3, 0), ('C3', 17.3, 8.6, 270), ('C4', 21.9, 5.3, 0),
                      ('C5', 28.4, 13.9, 270), ('C6', 30.55, 13.9, 270), ('C7', 32.7, 13.9, 270), ('R4', 18.9, 12.95, 270), ('C8', 20.2, 12.95, 90), ('R3', 21.3, 12.95, 270), ('C9', 22.4, 12.95, 270), ('R2', 23.5, 12.95, 270), ('R1', 24.6, 12.95, 90), ('D2', 29.5, 13.6, 0, 1), ('LD1', 2.4, 7.5, 0), ('R5', 2.4, 9.3, 0),
                      ('D4', 7.85, 13.75, 90), ('Q2', 14.0, 13.9, 0), ('C13', 10.75, 13.9, 270), ('C12', 16.65, 13.4, 270), ('D3', 18.85, 22.1, 90), ('Q1', 9.0, 20.7, 180), ('C11', 8.8, 23.65, 180), ('C10', 6.3, 21.2, 90), ('D1', 2.8, 21.7, 90)): k(r, *q)

    def kam_yuva(s):
        """Taban: K_KAM alt yüzde, ağzı arka kenarda (y = 0); vidalar modelden. J_UST üst kartın J_ALT’ının tam altındadır: üst kartın köşesi tabanda (0, 14)."""
        s.VIDA = [(25.7, 3.5), (5.7, 3.5)]; s.TOPRAK = 'FB'; s.koy('K_KAM', 18.95, 12.88, 270, 1); s.koy('J_UST', 6.9, 16.6, 0); s.MODEL = {'K_KAM': None, 'J_UST': None}
        for r, *q in (('Q2', 5.5, 23.2, 180), ('C3', 9.0, 24.0, 90), ('C4', 2.0, 21.5, 270), ('Q1', 15.0, 21.5, 0), ('C1', 18.3, 21.0, 270), ('C2', 11.6, 21.5, 270)): s.koy(r, *q)

    def kam_ust(s):
        """Üst yüzde yalnız iki dik yuva, alt yüzde tel pedleri ve ESD. Yuvaların kılavuzları içe bakar: arada 9 mm boş yer kalır."""
        s.TOPRAK = 'FB'; s.koy('K_ON', 12.23, 2.15, 0); s.koy('K_SOL', 1.67, 9.65, 180); s.koy('J_ALT', 6.9, 2.6, 0, 1); s.koy('D1', 9.0, 8.8, 90, 1); s.koy('D2', 4.8, 8.8, 90, 1); s.MODEL = {'K_ON': None, 'K_SOL': None}


KULAK = 7.5
def kart(ad):
    if ad not in T.KARTLAR: T.KARTLAR[ad] = M(ad)
    return T.KARTLAR[ad]


T.kart = kart


def cevir(s, yer):
    """Aynalı arama → gerçek kart: x ters, yüz ters, açı ters."""
    return {r: [round(s.EN - x, 3), y, -a % 360, 1 - alt] for r, (x, y, a, alt) in yer.items()} if s.AYNA else {r: list(v) for r, v in yer.items()}


def bir(q):
    ad, i = q; T.H = .1 if ad == 'PARK' else .25; s = kart(ad); sak = {r: s.P.pop(r) for r in SONRA.get(ad, ())}
    try: return T.yerles((ad, i, 12))
    finally: s.P.update(sak)


def denetle(s, yer):
    """Aynı yüzde çevre çakışması (USB ve yatık fişin ağzı kart kenarını geçebilir), delikli bacak – öbür yüz, kart dışı ped. Boş liste = temiz."""
    h, L = [], []; ay = [(q, r) for q in s.dis() for r in [0]]
    for r, (x, y, a, alt) in yer.items(): k, pad, par = s.geo(r, a, alt); L.append((r, alt, [(q[0] + x, q[1] + y, q[2] + x, q[3] + y) for q in par], [(x + p[1], y + p[2], p[3], p[4], p[5]) for p in pad if p[6] or p[5]]))
    from matplotlib.path import Path
    P = Path(s.dis())
    for r, alt, K, D_ in L:
        for x, y, w, b, d in D_:
            if not all(P.contains_point((x + i * (w / 2 + .28), y + j * (b / 2 + .28))) for i in (-1, 1) for j in (-1, 1)): h.append('kenar: %s pedi (%.1f, %.1f)' % (r, x, y))
            if any(math.hypot(x - vx, y - vy) < 2.1 + min(w, b) / 2 for vx, vy in s.VIDA): h.append('vida: %s' % r)
    for i, (r, alt, K, D_) in enumerate(L):
        for r2, alt2, K2, D2 in L[i + 1:]:
            if alt == alt2 and any(min(A[2], B[2]) - max(A[0], B[0]) > .01 and min(A[3], B[3]) - max(A[1], B[1]) > .01 for A in K for B in K2) and 'BZ1' not in (r, r2): h.append('çakışma %s %s' % (r, r2))
            if alt != alt2:
                for DD, KK, a_, b_ in ((D_, K2, r, r2), (D2, K, r2, r)):
                    if any(d and q[0] < x + w / 2 and x - w / 2 < q[2] and q[1] < y + b / 2 and y - b / 2 < q[3] for x, y, w, b, d in DD for q in KK): h.append('%s bacağı öbür yüzde %s altında' % (a_, b_))
    return h


if __name__ == '__main__':
    a = sys.argv[1:]; n = int(a.pop(a.index('-n') + 1)) if '-n' in a else 12; a = [q for q in a if q != '-n'] or ADLAR
    for ad in a:
        s = kart(ad)
        if ad[:3] == 'KAM':                                                     # her şey elle
            assert set(s.SABIT) == set(s.P), set(s.P) ^ set(s.SABIT); print(ad, '\n  '.join(['denetim:'] + (denetle(s, s.SABIT) or ['temiz'])))
            with open(os.path.join(BU, s.dosya + '_yerles.json'), 'w') as f: json.dump(dict(yer={r: list(v) for r, v in s.SABIT.items()}, puan=0, tohum=0, kalan=[]), f, ensure_ascii=False, indent=0)
            continue
        with ProcessPoolExecutor(6) as p: S = sorted(p.map(bir, [(ad, i) for i in TOHUM.get(ad, range(n))]), key=lambda q: q['puan'])
        e = S[0]; e['yer'] = {**cevir(s, e['yer']), **SONRA.get(ad, {})}; print(ad, [(q['tohum'], q['puan'], len(q['kalan'])) for q in S[:5]], 'sığmayan', e['kalan'], '\n  '.join(['denetim:'] + (denetle(s, e['yer']) or ['temiz'])))
        with open(os.path.join(BU, s.dosya + '_yerles.json'), 'w') as f: json.dump(e, f, ensure_ascii=False, indent=0)
