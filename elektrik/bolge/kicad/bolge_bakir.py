"""ZONE_F ve ZONE_R bakırı: önce planlanan güç alanları, onları birleştiren delikler, bakırsız bölgeler. bolge_yol.py (çizici) ve bolge_kart.py (KiCad) buradan okur. mm, KiCad ekseni (x = u, y = BOY − v).

Kat düzeni (4 kat): F parçalar, sinyal, güç · 1 = kesintisiz GND · 2 = V3 düzlemi + VBAT (ZONE_F'de V5 de) yaması · B güç alanları, sinyal, GND. ZONE_F dış 1 oz, iç 0,5 oz; ZONE_R dış 2 oz, iç 1 oz."""
import json, math, os
import bolge_yer as T
from functools import lru_cache


def d(x0, y0, x1, y1): return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# (ağ, katlar, çokgen, öncelik, sinyale: 0 açık, 2–9 pahalı, 255 kapalı)
ALAN = {'F': [
    ('GND', '1', d(.4, .4, 69.6, 44.6), 10, 255), ('GND', 'FB', d(.4, .4, 69.6, 44.6), 0, 0), ('V3_F', '2', d(.4, .4, 69.6, 44.6), 1, 3),
    ('VBAT_F', '2', [(43.2, 17), (48, 17), (48, 22.2), (62.4, 22.2), (62.4, 26.9), (48, 26.9), (48, 34), (43.2, 34)], 20, 9),
    ('VBAT_F', 'F', d(43.7, 16.9, 46.5, 24), 21, 9), ('VBAT_F', 'F', d(43.7, 25.65, 47.2, 34), 21, 9),
    ('U_5F_SW', 'F', [(38.5, 21.3), (40.9, 21.3), (41.7, 24.15), (46, 24.15), (46, 25.45), (41.7, 25.45), (40.9, 28.3), (38.5, 28.3)], 30, 255),
    ('V5_F', 'F', d(31.3, 16, 36.5, 33.4), 22, 9),
    ('V5_F', '2', [(9, 13.3), (16.4, 13.3), (16.4, 21), (30.8, 21), (30.8, 16.2), (37.1, 16.2), (37.1, 33.4), (31.6, 33.4), (31.6, 35.4), (29, 35.4), (29, 33), (30.8, 31.2), (30.8, 28.4), (14, 28.4), (12.4, 26), (12.4, 19.3), (9, 19.3)], 21, 40),
    # B: çıkış kondansatörlerinden solda F_L1'e, U_5F'nin iki delik öbeği arasındaki koridordan sağa ve arkadaki CE'ye, F_E1'e
    ('V5_F', 'B', [(9, 13.3), (16.4, 13.3), (16.4, 21), (30.8, 21), (30.8, 16.2), (37.1, 16.2), (37.1, 24), (46.8, 24), (46.8, 6.8), (57, 6.8), (57, 9.4), (50.9, 9.4), (50.9, 25.7), (37.1, 25.7), (37.1, 33.4), (30.8, 33.4), (30.8, 28.4), (14, 28.4), (12.4, 26), (12.4, 19.3), (9, 19.3)], 22, 5),
    ('V5_F', 'F', d(52.6, 3, 57.2, 9.3), 22, 5),
], 'R': [
    ('GND', '1', d(.4, .4, 79.6, 46.6), 10, 255), ('GND', 'FB', d(.4, .4, 79.6, 46.6), 0, 0), ('V3_R', '2', d(.4, .4, 79.6, 46.6), 1, 3),
    ('VBAT_R', '2', [(28.9, 4.6), (50.4, 4.6), (50.4, 17.2), (37.4, 17.2), (37.4, 45), (28.9, 45)], 20, 9),
    ('VBAT_R', 'F', [(37.7, 9.1), (45.5, 9.1), (45.5, 14.2), (51, 14.2), (51, 17.4), (43.9, 17.4), (43.9, 11), (37.7, 11)], 21, 9),
    ('VBAT_R', 'F', [(29.6, 9.1), (35.9, 9.1), (35.9, 11), (29.6, 11)], 21, 9), ('VBAT_R', 'F', d(29.5, 30.7, 36, 38), 21, 9), ('VBAT_R', 'F', d(29.5, 39, 33, 46), 21, 9),
    ('U_5R_SW', 'F', [(36.15, 9.1), (37.45, 9.1), (37.45, 12.4), (40.2, 14.1), (40.2, 16.8), (33.4, 16.8), (33.4, 14.1), (36.15, 12.4)], 30, 255),
    ('U_6R_SW', 'F', [(24.2, 34.9), (26.6, 34.9), (28.4, 37.75), (32.3, 37.75), (32.3, 39.05), (28.4, 39.05), (26.6, 41.9), (24.2, 41.9)], 30, 255),
    ('V5_R', 'F', [(28.6, 19.2), (45.2, 19.2), (45.2, 23.9), (28.6, 23.9)], 22, 5), ('V5_R', 'F', d(37.2, 27.2, 40.9, 32.9), 22, 9), ('V5_R', 'F', d(52.3, 17.5, 57.4, 21), 22, 9), ('V5_X4L', 'F', [(50, 26.2), (52, 26.2), (52, 23.75), (63.2, 23.75), (63.2, 25.6), (56.2, 25.6), (56.2, 28), (50, 28)], 23, 9), ('V5_R', 'F', d(4.8, 11.7, 8.5, 17), 22, 9),
    ('V5_R', 'B', [(28.6, 17.4), (52, 17.4), (56, 15.7), (56, 7.9), (71, 7.9), (71, 12.4), (68, 12.4), (68, 21.1), (47, 21.1), (43, 25.1), (43, 30.2), (28.6, 30.2)], 22, 5), ('V5_R', 'B', [(1.5, 11.6), (8.5, 11.6), (8.5, 17.4), (30, 17.4), (30, 19.9), (1.5, 19.9)], 23, 40),
    ('V6_R', 'F', d(17, 30.2, 21.8, 46.4), 23, 6), ('V6_R', 'B', [(16.8, 34), (22, 34), (22, 43.3), (43.4, 43.3), (43.4, 26.1), (49.5, 26.1), (49.5, 28.1), (48.4, 29.5), (48.4, 43.3), (59.5, 43.3), (59.5, 28), (63, 24.4), (79.4, 24.4), (79.4, 27.2), (73, 27.2), (67.5, 31.5), (67.5, 46.5), (16.8, 46.5)], 23, 4), ('V6_R', 'F', d(59, 31.8, 63.4, 37), 23, 6),
]}
# Çiziciye: bu dikdörtgende iç kat 2 sinyale kapalı. ZONE_F: X9'un 3,3 V bacağının çevresi. ZONE_R'nin üst kenarındaki dar V3 dili: içinden sinyal geçince R6 ve R17'nin 3,3 V'u adada kalıyordu
KAPALI = {'F': [('V3_F', (28.6, .4, 32.4, 14.2))], 'R': [('V3_R', (30.2, .4, 60.0, 4.5)), ('V3_R', (18.5, 18.5, 36, 25)), ('V3_R', (25.5, .4, 30.2, 18.5))]}
# Çiziciye: sinyale kapalı alana (düşürücünün SW alanı) delik açmanın bedeli. ZONE_R'de 60 yetmiyordu: kit pedleri eklenince araya giren sinyal deliği SW alanını daraltıp akımı 7 A/mm'ye sıkıştırdı. ZONE_F eski değerle çizildi
DELIK_BEDEL = {'F': 60, 'R': 600}
# Çiziciye: burası bu ağın, sinyal geçirme (ağ, kat, dikdörtgen, bedel). ZONE_R: X2'nin iki GND ucu 6,6 A dönüşünü taşır, çevresinden yol geçince arka yüzde tek ısı köprüsü kalıyordu
AYRILAN = {'F': [('U_5F_SW', 'F', (40.6, 22.9, 42.5, 26.7), 255), ('V5_F', 'B', (35.3, 24, 46.7, 25.7), 60), ('V5_F', 'B', (46.8, 9.5, 50.8, 25.7), 30), ('V5_F', 'B', (12, 21.2, 31, 28.2), 40), ('V5_F', 'B', (9, 15.3, 16.4, 21.2), 40)],      # ZONE_F: 5 V şeridi, U_5F'nin iki delik öbeği arasındaki koridordan (altından geçince delikler şeridi kesiyordu)
           'R': [('GND', 'B', (44.0, 11.4, 50.4, 14.6), 60)]}
DUZLEM = {'F': {'GND', 'V3_F', 'VBAT_F', 'V5_F'}, 'R': {'GND', 'V3_R', 'VBAT_R'}}                      # iç katta düzlemi olan ağlar
OZ = {'F': (.035, .0175), 'R': (.07, .035)}                                                            # dış, iç bakır kalınlığı mm

# Dikiş delikleri: (ağ, dikdörtgen, ara mm, en çok). Yer uygunsa konur (ped, başka ağ ve komşu delik aralığı sınanır).
# Ara: kendi iç düzlemine inenlerde 0,8; ötekilerde 1,4 mm, yoksa delik sırası iç 2'deki V3 ya da VBAT düzlemini duvar gibi keser.
DIKIS = {'F': [
    ('VBAT_F', (43.7, 20.6, 46.5, 22.7), .8, 6), ('VBAT_F', (43.7, 28.2, 47.2, 34.1), .8, 10),
    ('GND', (41, 17, 43.7, 24), 1.4, 8), ('GND', (41, 25.6, 43.7, 32.6), 1.4, 8), ('GND', (46.5, 16.8, 49.3, 17.6), 1.4, 2), ('GND', (46.5, 20.2, 49.3, 21.4), 1.4, 2),
    ('V5_F', (32.9, 16.8, 33.8, 33.2), .8, 18), ('V5_F', (52.8, 7, 56.9, 9.2), .9, 6), ('GND', (29.9, 16.8, 31.5, 32.8), 1.4, 11), ('GND', (46.3, 1, 50, 2.6), 1.4, 3),
    ('GND', (16.7, 10, 17.7, 15.4), 1.4, 4), ('GND', (22.7, 10, 23.7, 15.4), 1.4, 4)],
 'R': [
    ('VBAT_R', (44, 9.3, 45.4, 14.6), .8, 8), ('VBAT_R', (29.6, 9.1, 36, 11.4), .8, 7), ('VBAT_R', (29.4, 30.4, 36, 36.4), .8, 10), ('VBAT_R', (29.4, 40.5, 33, 44.7), .8, 6),
    ('GND', (29.6, 11.4, 36, 13.9), 1.4, 6), ('GND', (37.6, 11.4, 44, 13.9), 1.4, 6), ('GND', (26.6, 30.5, 29.7, 37.6), 1.4, 6), ('GND', (26.6, 39.2, 29.7, 46.3), 1.4, 6), ('GND', (28.7, 23.8, 45, 25.4), 1.65, 10), ('GND', (15.6, 30.4, 17.2, 46.3), 1.4, 9),
    ('V5_R', (37.6, 21.4, 45, 22.5), 1.4, 6), ('V5_R', (28.7, 21.4, 37.4, 22.5), 1.65, 6), ('V5_R', (37.3, 27.4, 40.8, 30), 1.4, 5), ('V5_R', (52.4, 17.6, 57.3, 20.9), 1.4, 6), ('V5_R', (5.6, 13.7, 8.5, 16.9), 1.4, 5),
    ('V6_R', (18.4, 34.2, 19.6, 46.3), 1.4, 9), ('V6_R', (59.6, 35.2, 63.2, 36.9), 1.4, 5), ('GND', (51.4, 35.2, 55, 36.8), 1.4, 3), ('GND', (18, 10, 19, 15.4), 1.4, 4), ('GND', (24, 10, 25, 15.4), 1.4, 4)]}


def _onyukleme(z):
    """C_BOOT'un SW ucu: yonganın altından, VIN2 (2) ile RBOOT (3) arasından geçen kısa yol (TI SNVSBZ4A 11.1); çizici bunu arka kattan dolaştırıyordu."""
    return {ad + '_SW': [('F', [(q['x'] + a, q['y'] + b) for a, b in (T.donus(x, y, q['a']) for x, y in ((0, -.01), (-3.76, -.01), (-3.96, .19), (-3.96, 1.2), (-4.4, 1.62), (-4.8, 1.62)))], .2)] for ad, q in T.kart(z).BLOKLAR.items()}


ELLE = {z: _onyukleme(z) for z in 'FR'}                                      # elle çizilen yollar: kart → {ağ: [(kat, noktalar, en)]}


def icinde(p, x, y):
    c = False
    for a, b in zip(p, p[1:] + p[:1]):
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]: c = not c
    return c


def padler(z):
    """(ref, ağ ya da None, x0, y0, x1, y1, delik, kat maskesi, ped adı)"""
    s = T.kart(z)
    with open(os.path.join(T.BU, s.dosya + '_yerles.json')) as f: yer = json.load(f)['yer']
    for r, (x, y, a, alt) in yer.items():
        for ag, px, py, w, h, dl, no in s.geo(r, a, alt)[1]:
            if not no and not dl: continue
            yield r, None if ag == 'NC' else ag, x + px - w / 2, y + py - h / 2, x + px + w / 2, y + py + h / 2, dl, 15 if dl else (8 if alt else 1), no


@lru_cache(None)
def dikis(z):
    """Planlanan delikler: [(ağ, x, y)]"""
    s = T.kart(z); P = list(padler(z)); o = []; ELLEK = ELLE.get(z, {})
    def bos(ag, x, y):
        if not (.8 < x < s.EN - .8 and .8 < y < s.BOY - .8) or any(math.hypot(x - vx, y - vy) < 3.6 for vx, vy in s.VIDA) or (s.ANTEN[0] - .4 < x < s.ANTEN[2] + .4 and s.ANTEN[1] - .4 < y < s.ANTEN[3] + .4): return False
        for r, a, x0, y0, x1, y1, dl, k, no in P:
            m = math.hypot(max(x0 - x, x - x1, 0), max(y0 - y, y - y1, 0)) - .3
            if m < (.1 if a == ag and not dl else .24): return False
        for n, L in ELLEK.items():
            for _, ps, en in L:
                if any(math.dist((x, y), (a[0] + (b[0] - a[0]) * i / 20, a[1] + (b[1] - a[1]) * i / 20)) < .53 + en / 2 for a, b in zip(ps, ps[1:]) for i in range(21)): return False
        if any(math.hypot(x - q[1], y - q[2]) < (.75 if q[0] == ag else .87) for q in o): return False
        for n, _, p, _, sin in ALAN[z]:                                       # başka ağın kapalı alanı (SW) içinde ya da dibinde olmasın
            if n != ag and sin == 255 and n != 'GND' and any(icinde(p, x + dx, y + dy) for dx in (-.55, 0, .55) for dy in (-.55, 0, .55)): return False
        return ag == 'GND' or all(any(n == ag and set(kat) & set('FB') and icinde(p, x + dx, y + dy) for n, kat, p, _, _ in ALAN[z]) for dx in (-.2, .2) for dy in (-.2, .2))
    for ag, (x0, y0, x1, y1), ara, cok in DIKIS[z]:
        n = 0; X = [x0 + .1 * i for i in range(int((x1 - x0) * 10) + 1)]; Y = [y0 + .1 * i for i in range(int((y1 - y0) * 10) + 1)]; onc = []
        for y in Y:
            for x in X:
                if n < cok and all(math.hypot(x - a, y - b) >= ara - 1e-6 for a, b in onc) and bos(ag, x, y): o.append((ag, round(x, 2), round(y, 2))); onc.append((x, y)); n += 1
    return o


DEGMEZ, DOLU = {'F': [(k, r, no) for r, nos in (('F_L1', '34'), ('X9', ('2', '5', '8', '11')), ('J_PROG', '2'), ('F_E1', '1'), ('F_LID', '2'), ('F_E5', '2'), ('F_EK', '2')) for no in nos for k in 'FB'], 'R': [('B', 'X4L', '2'), ('B', 'X4L', '5'), ('B', 'R_E8', '1'), ('B', 'R_E2', '1'), ('B', 'R_EK', '2'), ('F', 'R_EK', '2'), ('F', 'X4R', '5'), ('B', 'X4R', '5'), ('B', 'X4R', '2'), ('B', 'R_TC', '2'), ('F', 'C35', '2'), ('F', 'R_TC', '2'), ('F', 'X2', '6'), ('F', 'X2', '2'), ('F', 'C34', '2'), ('F', 'R_L4', '3'), ('F', 'R_L4', '4'), ('F', 'X4L', '2'), ('F', 'X4L', '5')]}, {'F': [('U1', '*'), ('R5', '2'), ('U2', '2'), ('U3', '*'), ('RN1', '2'), ('LD3', '*'), ('C18', '*')], 'R': [('U1', '*'), ('U3', '*'), ('CE_U_5R', '*'), ('C14', '2'), ('R24', '*'), ('R28', '*'), ('R30', '*'), ('C13', '*')]}                                        # GND ısı köprüsü istisnaları
