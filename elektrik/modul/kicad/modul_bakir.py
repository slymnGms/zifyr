"""Modül kartlarının planlı bakırı: güç alanları, birleştiren delikler. Kart iki katlı (F, B). modul_yol.py, modul_kart.py ve testler buradan okur. mm, KiCad ekseni."""
import modul_yer as Y
B = Y.kopya('bolge_bakir'); B.T = Y.T; d, icinde, padler = B.d, B.icinde, B.padler
ayna = lambda ps, e=45: [(e - x, y) for x, y in ps]
GND = lambda s: [('GND', k, d(.35, .35, s.EN - .35, s.BOY - .35), 0, 0) for k in s.TOPRAK]
_yan = lambda v, ps: [(v, 'F', ps, 20, 40), (v, 'B', ps, 20, 40)]
# (ağ, kat, çokgen, öncelik, sinyale bedel: 0 açık, 255 kapalı)
ALAN = {ad: GND(Y.kart(ad)) for ad in Y.ADLAR}
ALAN['YAN_L'] += [('V5_X3L', 'F', [(28.4, .9), (35.8, .9), (35.8, 3.45), (31, 3.45), (31, 17.5), (28.4, 17.5)], 20, 40), ('V5_X3L', 'B', d(28.4, 3.9, 31, 17.5), 20, 40)]      # arkada yalnız sol şerit: GND bacaklarının çevresi açık kalsın
ALAN['YAN_R'] += _yan('V5_X3R', ayna([(28.4, 17.5), (28.4, 8.5), (35.8, 8.5), (35.8, 11.05), (31, 11.05), (31, 17.5)]))
P_ = [(10.6, 6.2), (14.95, 6.2), (14.95, 8.7), (18.2, 8.7), (18.2, 13.5), (42.7, 13.5), (42.7, 22.0), (38.3, 22.0), (38.3, 16.9), (12.6, 16.9), (12.6, 9.0), (10.6, 9.0)]
ALAN['PORT'] += [('CHG_P', 'F', P_, 30, 255), ('CHG_N', 'F', d(23.9, 4.1, 37.2, 10.2), 30, 255), ('CHG_N', 'B', [(23.9, 4.1), (36, 4.1), (36, 6.4), (43, 6.4), (43, 9.3), (28.5, 9.3), (28.5, 8.3), (23.9, 8.3)], 30, 60)]
DELIK = {'PORT': [('CHG_N', x, y) for x in (31.8, 33, 34.2, 35.4) for y in (6.9, 8.1)], 'YAN_L': [('V5_X3L', x, y) for x in (29.1, 30.3) for y in (4.5, 6.2, 11)] + [('GND', x, 14.2) for x in (31.7, 32.5, 33.3)], 'YAN_R': [('V5_X3R', x, y) for x in (45 - 29.1, 45 - 30.3) for y in (11.2, 12.4)] + [('GND', x, 14.2) for x in (11.7, 12.5, 13.3)]}


def dikis(ad): return DELIK.get(ad, [])
