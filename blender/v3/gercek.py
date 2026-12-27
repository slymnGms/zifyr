# -*- coding: utf-8 -*-
"""
Gercekci elektronik katmani: out/montaj.blend -> out/montaj_gercek.blend (yalniz yakin cizim; web modeli ve testler eski montaji kullanir).
    Blender -b out/montaj.blend -P gercek.py
"""
import os
import sys
import time
import bpy
KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(KOK, 'src'))
import gercek     # noqa: E402

t = time.time()
s = gercek.uygula()
yol = os.path.join(KOK, 'out', 'montaj_gercek.blend')
bpy.ops.wm.save_as_mainfile(filepath=yol, compress=True)
print('GERCEK toplam %d ucgen, %d nesne, %.1f s, %.1f MB' % (sum(s.values()), len(s), time.time() - t, os.path.getsize(yol) / 1e6))
