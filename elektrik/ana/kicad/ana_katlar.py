#!/usr/bin/env python3
"""ANA KART'ın dört bakır katını yan yana çizer (üst, iç 1, iç 2, alt; hepsi üstten bakış; çizim ../../kicad/katlar.py'den).   python3 ana_katlar.py dok.json katlar.png"""
import json, sys
from PIL import Image, ImageDraw
D = json.load(open(sys.argv[1])); S = 16; Z = (25, 28, 26)
R = {'GND': (70, 120, 80), 'VBAT': (230, 210, 60), 'V3_ANA': (90, 190, 220), 'VBAT_F': (240, 150, 40), 'VBAT_R': (220, 60, 50), 'VBAT_PI': (240, 90, 140), 'M5K_IN': (200, 40, 140), 'M5_IN': (190, 140, 250), 'V5_K': (60, 110, 220), 'V5_X7': (110, 150, 250), 'V5_M': (150, 90, 220), 'V5_X3L': (180, 130, 240), 'V5_X3R': (180, 130, 240), 'CHG_P': (250, 190, 150), 'CHG_N': (140, 200, 60), 'CANH': (255, 255, 255), 'CANL': (255, 255, 255)}
g, y = 90 * S // 2, 120 * S // 2; im = Image.new('RGB', (4 * g + 60, y), (12, 12, 14)); P = lambda p: [(a * S, b * S) for a, b in p]
for l in range(4):
    a = Image.new('RGB', (90 * S, 120 * S), Z); q = ImageDraw.Draw(a)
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
