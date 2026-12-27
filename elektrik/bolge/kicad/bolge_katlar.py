#!/usr/bin/env python3
"""Bir bölge kartının dört bakır katını 2 × 2 çizer (üst, iç 1 / iç 2, alt; hepsi önden bakış).   python3 bolge_katlar.py F|R dok.json cikti.png"""
import json, os, sys
from PIL import Image, ImageDraw
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BU)
import bolge_yer as T
s = T.kart(sys.argv[1]); D = json.load(open(sys.argv[2])); S = 24; Z = (25, 28, 26); EN, BOY = int(s.EN * S), int(s.BOY * S)
R = {'GND': (70, 120, 80), 'VBAT': (230, 210, 60), 'V3': (90, 190, 220), 'V5': (70, 110, 235), 'V6': (240, 140, 50), 'VPARK': (170, 140, 90), 'CANH': (255, 255, 255), 'CANL': (255, 255, 255)}
renk = lambda n: (230, 60, 150) if n.endswith('_SW') else (150, 110, 250) if n.startswith('V5_X') else R.get(n, R.get(n.split('_')[0], (170,) * 3) if n[:1] == 'V' else (170,) * 3)
g, y = EN // 2, BOY // 2; im = Image.new('RGB', (2 * g + 20, 2 * y + 20), (12, 12, 14)); P = lambda p: [(a * S, b * S) for a, b in p]
for l in range(4):
    a = Image.new('RGB', (EN, BOY), Z); q = ImageDraw.Draw(a)
    for n, d in sorted(D.items(), key=lambda t: t[0] != 'GND'):
        for k, dis, ic in d['alan']:
            if k == l: q.polygon(P(dis), fill=renk(n)); [q.polygon(P(h), fill=Z) for h in ic]
    for n, d in D.items():
        c = renk(n)
        for k, x0, y0, x1, y1, w in d['yol']:
            if k == l: q.line(P([(x0, y0), (x1, y1)]), fill=c, width=int(w * S)); [q.ellipse([(x - w / 2) * S, (v - w / 2) * S, (x + w / 2) * S, (v + w / 2) * S], fill=c) for x, v in ((x0, y0), (x1, y1))]
        for r, no, ks, x0, y0, x1, y1, dl in d['pad']:
            if l in ks: q.rectangle(sum(P([(x0, y0), (x1, y1)]), ()), fill=tuple(min(255, int(v * 1.25)) for v in c), outline=(15, 15, 15))
        for x, v, dl in d['delik']: q.ellipse([(x - .3) * S, (v - .3) * S, (x + .3) * S, (v + .3) * S], fill=c); q.ellipse([(x - .15) * S, (v - .15) * S, (x + .15) * S, (v + .15) * S], fill=(0, 0, 0))
    im.paste(a.resize((g, y), Image.LANCZOS), ((l % 2) * (g + 20), (l // 2) * (y + 20)))
im.save(sys.argv[3])
