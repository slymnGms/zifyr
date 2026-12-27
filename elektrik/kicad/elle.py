#!/usr/bin/env python3
"""Çizicinin eşsiz bıraktığı Q3_S deliklerine elle bulunan eşler. yol.py'den SONRA, kart.py'den önce bir kez çalışır.
Yerler bu yerleşime özeldir: yol.py yeniden çizerse KiCad denetimi tutmayabilir, o zaman yeniden bakılır."""
import json, os
f = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'yollar.json'); Y = json.load(open(f))
DEL = [['Q3_S', 37.1, 53.9]]                               # 37.8, 42.9'daki tek delik yalnız R140'a gider (kapı direnci, akım yok)
YOL = [['Q3_S', 0, 37.8, 53.9, 37.1, 53.9, .5], ['Q3_S', 3, 37.8, 53.9, 37.1, 53.9, .5]]
assert ['Q3_S', 37.8, 53.9] in Y['delik'], 'yollar değişmiş: elle ekler geçersiz'
Y['delik'] += [q for q in DEL if q not in Y['delik']]; Y['yol'] += [q for q in YOL if q not in Y['yol']]; json.dump(Y, open(f, 'w')); print('elle:', len(DEL), 'delik')
