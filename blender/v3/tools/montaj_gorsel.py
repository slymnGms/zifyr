#!/usr/bin/env python3
"""montaj_gorsel.py - adim gorsellerine oklari ve numara balonlarini cizer, JPEG olarak kaydeder.

    python3 tools/montaj_gorsel.py <girdi klasoru (adim_XX.png + .json)> <cikti klasoru>

Girdiyi tools/montaj_adimlari.py uretir. Cikti: adim_XX.jpg (1600 x 1000, beyaz zemin).
"""
import glob
import json
import math
import os
import sys
from PIL import Image, ImageDraw, ImageFont

SRC, DST = sys.argv[1], sys.argv[2]
INK, OK = (28, 30, 36), (214, 40, 40)
SS = 2                                           # 2x ciz, kucult: puruzsuz kenar


def font(px):
    for p in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, px)
    return ImageFont.load_default()


def ok_ciz(d, a, b, w=7, renk=OK):
    ax, ay, bx, by = a[0] * SS, a[1] * SS, b[0] * SS, b[1] * SS
    L = math.hypot(bx - ax, by - ay)
    if L < 14 * SS:                               # cok kisa ok okunmaz: en az 14 px
        if L < 1:
            return
        k = 14 * SS / L
        ax, ay = bx - (bx - ax) * k, by - (by - ay) * k
        L = 14 * SS
    ux, uy = (bx - ax) / L, (by - ay) / L
    h = min(L * 0.55, 20 * SS)
    hw = h * 0.5
    mx, my = bx - ux * h, by - uy * h
    d.line([ax, ay, mx, my], fill=(255, 255, 255), width=(w + 5) * SS // 2 * 2 // 2)
    d.polygon([(bx + ux * 3 * SS, by + uy * 3 * SS), (mx - uy * (hw + 3 * SS), my + ux * (hw + 3 * SS)),
               (mx + uy * (hw + 3 * SS), my - ux * (hw + 3 * SS))], fill=(255, 255, 255))
    d.line([ax, ay, mx, my], fill=renk, width=w * SS // 2)
    d.polygon([(bx, by), (mx - uy * hw, my + ux * hw), (mx + uy * hw, my - ux * hw)], fill=renk)


def balon(d, p, no, f, yerler, r=17):
    x, y = p[0] * SS, p[1] * SS
    R = r * SS
    for _ in range(40):                           # ust uste binen balonlari kaydir
        if all(math.hypot(x - q[0], y - q[1]) > 2.1 * R for q in yerler):
            break
        x += R * 0.9
        y -= R * 0.55
    yerler.append((x, y))
    d.ellipse([x - R - 2 * SS, y - R - 2 * SS, x + R + 2 * SS, y + R + 2 * SS], fill=(255, 255, 255))
    d.ellipse([x - R, y - R, x + R, y + R], fill=INK)
    t = str(no)
    bb = d.textbbox((0, 0), t, font=f)
    d.text((x - (bb[0] + bb[2]) / 2, y - (bb[1] + bb[3]) / 2), t, font=f, fill=(255, 255, 255))


os.makedirs(DST, exist_ok=True)
for jp in sorted(glob.glob(os.path.join(SRC, "adim_*.json"))):
    J = json.load(open(jp, encoding="utf-8"))
    im = Image.open(jp[:-5] + ".png").convert("RGB")
    W, H = im.size
    big = im.resize((W * SS, H * SS), Image.LANCZOS)
    d = ImageDraw.Draw(big)
    f = font(19 * SS)
    yerler = []
    for o in J["oklar"]:
        ok_ciz(d, o["a"], o["b"], w=(12 if o["tur"] == "grup" else 7))
    for o in J["oklar"]:
        if o.get("no"):
            balon(d, o["a"], o["no"], f, yerler)
    for b in J["balon"]:
        balon(d, b["p"], b["no"], f, yerler)
    out = big.resize((W, H), Image.LANCZOS)
    out.save(os.path.join(DST, "adim_%02d.jpg" % J["no"]), quality=86, optimize=True, progressive=True)
    print("adim_%02d.jpg  %s" % (J["no"], J["baslik"]))
