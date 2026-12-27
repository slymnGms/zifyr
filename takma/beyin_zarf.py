# -*- coding: utf-8 -*-
"""Beyin kartlı kutunun içindekiler: Pi 5, kart ve üstündeki bütün parçalar (yerleri elektrik/beyin/kicad/beyin_yerles.json'dan), fişler, ara parçalar, vidalar. Birim mm."""
import json
import math
import os
import sys

from mathutils import Matrix

import olcu as o
import beyin_olcu as b
import beyin_takma as bt
import takma as t
import zarf as z

EL = os.path.join(o.BURASI, "..", "elektrik", "beyin", "kicad")
sys.path.insert(0, EL)
import beyin_yer as Y                                                           # noqa: E402

YER = json.load(open(os.path.join(EL, "beyin_yerles.json")))["yer"]
KY = lambda x, y: (y - 71, x)                                                   # KiCad (x, y) → kutu                  # noqa: E731


def kk(x0, y0, x1, y1, z0, z1):
    return t.kutu(y0 - 71, y1 - 71, x0, x1, z0, z1)


def pi5():
    k = z.pi5()
    for q in k.values():
        q.data.transform(Matrix.Translation((0, 0, b.PI_UST - o.PI_UST)))
    t.bpy.data.objects.remove(k.pop("igneler"))                                # soketin içinde
    return k


def kart():
    x, y, r = Y.FAN
    g = kk(0, 0, 65, 71, b.KART_Z, b.KART_UST)
    k = {"kart": t.cikar(g, t.sil(*KY(x, y), 0, 60, r)), "soket": kk(7.1, 15.9, 57.9, 21.1, b.PI_UST, b.KART_Z)}
    for ref, (px, py, a, alt) in YER.items():
        for i, q in enumerate(Y.s.geo(ref, a, alt)[2]):
            k["%s_%d" % (ref, i)] = kk(px + q[0], max(0, py + q[1]), px + q[2], min(71, py + q[3]), b.KART_UST + .01, b.KART_UST + Y.s.yuk(ref))
    return k


def ara_parca():
    """M2.5 altıköşe pirinç ara parçalar (5 mm anahtar ağzı): 16 mm Pi ile kart, 12 mm kart ile kapak arasında."""
    # düz yüzü soğutucuya bakar
    return {"%s%d" % (a, i): t.prizma(t.altigen(x, y, 5.0, math.pi / 6), z0 + .01, z1 - .01) for i, (x, y) in enumerate(bt.VIDA) for a, z0, z1 in (("alt", b.PI_UST, b.KART_Z), ("ust", b.KART_UST, b.IC_Z))}


def fisler():
    k = {a: q for a, q in z.fisler().items() if a[:3] != "esp" and a[:5] != "kablo" and a != "usbc"}
    for q in k.values():
        q.data.transform(Matrix.Translation((0, 0, b.PI_UST - o.PI_UST)))
    for ref, en, h in (("J_PIL", 8.2, 8.8), ("J_ESC", 7.8, 2.8), ("J_YON", 7.8, 2.8), ("J_LAMBA", 11.0, 9.0), ("J_EK", 11.0, 9.0)):      # (T) dişi fişin gövdesi ve takma yolu; servo fişi iğnelerin üstüne, 8 mm içeri girer
        x, y, a, alt = YER[ref]
        q = Y.s.geo(ref, a, alt)[2][0]
        m = x + (q[0] + q[2]) / 2
        z0 = b.KART_UST + (.1 if h > 5 else -.1)
        k[ref] = t.kutu(-111, -71.05 if h > 5 else -63.0, m - en / 2, m + en / 2, z0, z0 + h)
    return k


def vidalar():
    k = {}
    for i, (x, y) in enumerate(bt.VIDA):
        k["alt%d" % i] = t.sil(x, y, b.PI_Z - 4.4, b.PI_UST, 1.25)
        k["kapak%d" % i] = t.sil(x, y, b.IC_Z, b.UST - 1.6, 1.25)
    return k

