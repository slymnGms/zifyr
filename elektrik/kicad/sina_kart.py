#!/usr/bin/env python3
"""KiCad'den geri okunan padler (kart.py'nin yazdığı json) ile yerlestir.py'nin hesabı: yer VE ağ aynı mı?   python3 sina_kart.py pad.json"""
import json, os, sys
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BU)
import yerlestir as T
b = json.load(open(sys.argv[1])); y = json.load(open(os.path.join(BU, 'yerles.json')))['yer']; kotu = []; n = 0
for r, (x, z, a, alt) in y.items():
    h = [(q[1] + x, q[2] + z, q[0] if q[0] not in (None, 'NC') else '') for q in T.geo(r, a, alt)[1]]; g = [(q[2], q[3], q[1]) for q in b[r]]; n += len(h)
    if len(h) != len(g) or any(not any(abs(i[0] - j[0]) < .02 and abs(i[1] - j[1]) < .02 and i[2] == j[2] for j in g) for i in h): kotu.append(r)
print('%d pad karşılaştırıldı, tutmayan parça: %s' % (n, kotu or 'yok')); sys.exit(bool(kotu))
