#!/usr/bin/env python3
"""Çizicinin eşsiz bıraktığı Q3_S deliklerine elle bulunan eşler. yol.py'den SONRA, kart.py'den önce bir kez çalışır.
Yerler bu yerleşime özeldir: yol.py yeniden çizerse KiCad denetimi tutmayabilir, o zaman yeniden bakılır."""
import json, os
f = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'yollar.json'); Y = json.load(open(f))
DEL = [['Q3_S', 38.4, 43.0], ['Q3_S', 37.25, 47.7]]
YOL = [['Q3_S', 2, 37.8, 43.0, 38.4, 43.0, .5], ['Q3_S', 2, 37.0, 46.6, 37.25, 46.85, .5], ['Q3_S', 2, 37.25, 46.85, 37.25, 47.7, .5], ['Q3_S', 3, 37.1, 47.5, 37.25, 47.7, .5]]
assert ['Q3_S', 37.8, 43.0] in Y['delik'] and ['Q3_S', 37.0, 46.6] in Y['delik'], 'yollar değişmiş: elle ekler geçersiz'
Y['delik'] += [q for q in DEL if q not in Y['delik']]; Y['yol'] += [q for q in YOL if q not in Y['yol']]; json.dump(Y, open(f, 'w')); print('elle:', len(DEL), 'delik')
