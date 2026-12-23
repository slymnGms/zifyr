#!/usr/bin/env python3
"""Dört bakır katını yan yana çizer (üst, iç 1, iç 2, alt; hepsi üstten bakış).   python3 kicad/katlar.py dok.json katlar.png"""
import json, sys
from PIL import Image, ImageDraw
D = json.load(open(sys.argv[1])); S = 20; Z = (25, 28, 26)
R = {'GND': (70, 120, 80), 'ESC_N': (60, 110, 220), 'P': (220, 60, 50), 'ESC_P': (240, 150, 40), 'BAT_P': (200, 40, 140), 'BAT_F': (240, 90, 140), 'BAT_N': (90, 190, 220), 'VBAT': (230, 210, 60), 'V6_S': (150, 90, 220), 'V6S_IN': (190, 140, 250), 'Q1_D': (140, 200, 60), 'EV_F': (250, 190, 150), 'U5_SW': (255, 255, 255)}
g, y = 60 * S // 2, 99 * S // 2; im = Image.new('RGB', (4 * g + 60, y), (12, 12, 14)); P = lambda p: [(a * S, b * S) for a, b in p]
for l in range(4):
    a = Image.new('RGB', (60 * S, 99 * S), Z); q = ImageDraw.Draw(a)
    for n, d in sorted(D.items(), key=lambda t: t[0] != 'GND'):
        for k, dis, ic in d['alan']:
            if k == l: q.polygon(P(dis), fill=R.get(n, (170,) * 3)); [q.polygon(P(h), fill=Z) for h in ic]
    for n, d in D.items():
        c = R.get(n, (170,) * 3)
        for k, x0, y0, x1, y1, w in d['yol']:
            if k == l: q.line(P([(x0, y0), (x1, y1)]), fill=c, width=int(w * S)); [q.ellipse([(x - w / 2) * S, (v - w / 2) * S, (x + w / 2) * S, (v + w / 2) * S], fill=c) for x, v in ((x0, y0), (x1, y1))]
        for r, no, ks, x0, y0, x1, y1, dl in d['pad']:
            if l in ks: q.rectangle(sum(P([(x0, y0), (x1, y1)]), ()), fill=c)
        for x, v, dl in d['delik']: q.ellipse([(x - .3) * S, (v - .3) * S, (x + .3) * S, (v + .3) * S], fill=c); q.ellipse([(x - .15) * S, (v - .15) * S, (x + .15) * S, (v + .15) * S], fill=(0, 0, 0))
    im.paste(a.resize((g, y), Image.LANCZOS), (l * (g + 20), 0))
im.save(sys.argv[2])
