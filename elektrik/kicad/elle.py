#!/usr/bin/env python3
"""Çizicinin tek bıraktığı güç deliklerine elle bulunan eşler. yol.py'den SONRA, kart.py'den önce bir kez çalışır.
Yerler bu yerleşime özeldir: yol.py yeniden çizerse KiCad denetimi tutmayabilir, o zaman yeniden bakılır."""
import json, os
f = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'yollar.json'); Y = json.load(open(f))
ILK = ['Q3_S', 37.8, 51.8], ['V6S_IN', 19.3, 25.6]          # eşi aranan delikler. 37.8, 42.9'daki tek Q3_S deliği yalnız R140'a gider (kapı direnci, akım yok)
SIL = [['V6S_IN', 19.3, 25.6]]                              # U5'in VIN1 bacağı: 2,9 A tek delikteydi; delik 0,2 mm sağa alındı, soluna eşi kondu
DEL = [['Q3_S', 38.5, 51.35], ['V6S_IN', 19.5, 25.6], ['V6S_IN', 18.92, 25.35]]
YOL = [['Q3_S', 0, 38.5, 51.35, 38.5, 51.1, .5], ['Q3_S', 3, 38.5, 51.35, 38.4, 52.4, .5],
       ['V6S_IN', 3, 19.5, 25.6, 19.5, 25.1, .5], ['V6S_IN', 3, 19.5, 25.6, 19.3, 25.6, .5], ['V6S_IN', 3, 18.92, 25.35, 19.3, 25.15, .5], ['V6S_IN', 2, 18.92, 25.35, 19.3, 25.6, .5], ['V6S_IN', 2, 19.3, 25.6, 19.5, 25.6, .5]]
if DEL[0] not in Y['delik']:
    assert all(q in Y['delik'] for q in ILK), 'yollar değişmiş: elle ekler geçersiz'
    Y['delik'] = [q for q in Y['delik'] if q not in SIL] + DEL; Y['yol'] += YOL; json.dump(Y, open(f, 'w'))
print('elle:', len(DEL), 'delik')
