# -*- coding: utf-8 -*-
"""serit_pcb.py - PI SERIDI'nin cizilmis hali (elektrik/serit/kicad: serit_yerles.json + kilif.json). ana_pcb.py'nin kardesi; olagan kurulumda kullanilir (BAT_YAPI=eski ile degil).

Kart ekseni: x = Pi'nin microSD kenarindan, y = baslik kenarindan (mm). Pi 5'in yerel ekseninde (elektronik.pi5): x = y / 10 - 2,85, y = x / 10 - 4,25 (cm)."""
import json
import os
import sys
_K = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'elektrik', 'serit', 'kicad'))
for _p in (_K, os.path.join(_K, '..')):
    sys.path.insert(0, _p)
import serit_devre as D   # noqa: E402
import serit_yer as T   # noqa: E402

YER = json.load(open(os.path.join(_K, 'serit_yerles.json'), encoding='utf-8'))['yer']
ARA, KART, PAY = 16.0, 1.6, .25                                 # Pi kartinin ustunden seridin altina; kart kalinligi; cevre kutusunun payi
KUYRUK = 1.0                                                    # altta kalan lehim uclari en cok (pi-seridi-sema.md)
VIDA, FAN = T.VIDA, T.FAN
AGIZ = (4.87, float(D.BOY))                                     # K_BEYIN agiz ortasi


def dis():
    """L bicimli kenar: (x0, y0, x1, y1) iki dikdortgen"""
    return [(0, 0, float(D.EN), float(D.BANT)), (0, float(D.BANT), float(D.AYAK), float(D.BOY))]


def parcalar():
    """(ref, x0, x1, y0, y1, yukseklik mm)"""
    out = []
    for r, (x, y, a, _alt) in YER.items():
        k = T.s.geo(r, a, 0)[0]
        out.append((r, x + k[0] + PAY, x + k[2] - PAY, y + k[1] + PAY, y + k[3] - PAY, T.s.yuk(r) if hasattr(T.s, 'yuk') else T.YUK[T.s.kl(r)]))
    return out


def yerel(x, y):
    return y / 10 - 2.85, x / 10 - 4.25


if __name__ == '__main__':
    for p in sorted(parcalar(), key=lambda p: -p[5]):
        print('%-8s x %5.1f-%5.1f  y %5.1f-%5.1f  h %.2f' % p)
