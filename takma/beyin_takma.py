# -*- coding: utf-8 -*-
"""BEYİN KARTI kutusu: alt gövde (kulaklı), kapak, kırmızı ızgara. Kabloyla bağlanan set takma.py'dedir; kamera ayağı ikisinde ortaktır.
    Blender -b -P beyin_takma.py            → stl/beyin_*.stl (baskı yönünde)
Basılmadı, gerçek parçayla denenmedi."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import olcu as o                                                                # noqa: E402
import beyin_olcu as b                                                          # noqa: E402
import takma as t                                                               # noqa: E402
from takma import altigen, cikar, dort, ekle, kutu, pahli, pencere_x, pencere_y, prizma, sil, yuvarla, loft, daire       # noqa: E402

I = b.IC
D = dict(x0=I["x0"] - b.DUVAR, x1=I["x1"] + b.DUVAR, y0=I["y0"] - b.DUVAR, y1=I["y1"] + b.DUVAR)
GEC, ORTA = o.GECIS["M3"] / 2, (D["y0"] + D["y1"]) / 2
VIDA = [o.pi(*q) for q in o.PI.DELIK]
M25 = 2.9                                                                       # M2.5 geçiş deliği


def _agizlar():
    """Alt gövde ve kapaktan aynı kesikler çıkar. USB-C'nin penceresi YOK: Pi'nin gücü karttan gelir, iki besleme birden takılmasın."""
    k = [pencere_y(-py - en / 2, -py + en / 2, b.PI_UST - .8, b.PI_UST + h, I["y1"] - 1, D["y1"] + 1) for py, en, h in o.USB]
    zy = b.PI_UST + 1.6
    k += [pencere_x(px - en / 2, px + en / 2, zy - h / 2, zy + h / 2, I["x1"] - 1, D["x1"] + 1, 1.5) for px, en, h in o.YAN[1:]]
    k.append(pencere_y(o.SD_X - o.SD_EN / 2, o.SD_X + o.SD_EN / 2, 3.4, b.AYRIM + .01, D["y0"] - 1, I["y0"] + 1, .01))      # microSD
    k.append(pencere_y(-22.0, -11.0, b.AYRIM - .01, b.AYRIM + 5.2, D["y0"] - 1, I["y0"] + 1, .01))                          # Pi'nin güç düğmesi
    return k


def _pano(pay):
    return kutu(D["x0"] - (3 if pay else 0), I["x0"] + pay, b.PANO["y0"] - pay, b.PANO["y1"] + pay, 1 if not pay else 0, b.PANO["z"] + pay)


def alt():
    g = pahli(D["x0"], D["x1"], D["y0"], D["y1"], 0, b.AYRIM, 5, alt=.8)
    g = ekle(g, pahli(D["x0"] - b.KULAK["x"], D["x1"] + b.KULAK["x"], D["y0"] + 1.6, D["y1"] - 1.6, 0, b.KULAK["z"], 7, ust=.8, alt=.6))
    g = cikar(g, pahli(I["x0"], I["x1"], I["y0"], I["y1"], b.TABAN, 40, 1.5))
    g = ekle(g, _pano(0), *[loft([(daire(x, y, r), z) for r, z in ((4.8, 1), (4.8, b.TABAN + .4), (3.5, b.TABAN + 1.7), (3.5, b.PI_Z))]) for x, y in VIDA])
    k = [sil(x, y, 1.7, b.PI_Z + 1, o.SOMUN["M2.5"] / 2) for x, y in VIDA]
    k += [kutu(-44, -14, y - 1.5, y + 1.5, -1, 4, 1.4) for y in (12, 18, 24, 30, 36, 42, 48, 54)]                            # Pi'nin altı
    k += [pencere_x(y - 1.6, y + 1.6, b.PI_UST + 1.5, b.KART_Z - 2.5, D["x0"] - 1, I["x0"] + 1, 1.5) for y in range(8, 60, 6)]        # sıcak hava: iki kart arası
    for s in (-1, 1):                                                           # kulaklar: M3 yarıkları, ortada 20 mm cırt bant
        x = (D["x0"] if s < 0 else D["x1"]) + s * (b.KULAK["x"] - 5.6)
        k += [kutu(x - GEC, x + GEC, ORTA + q * b.KULAK["ara"] / 2 - b.KULAK["yarik"] / 2, ORTA + q * b.KULAK["ara"] / 2 + b.KULAK["yarik"] / 2, -1, 9, GEC - .01) for q in (-1, 1)]
        k.append(kutu(x - 2, x + 2, ORTA - 11, ORTA + 11, -1, 9, 1.5))
    for y in (5.0, 25.4, 35.1, 45.0, 56.4):                                     # araç kablolarının bağ yarıkları: çekme yükü fişe gitmesin
        k += [kutu(D["x0"] - 3.3, D["x0"] - 1.7, y - 2, y + 2, -1, 9, .8)]
    return t.bitir(cikar(g, *k, *_agizlar()), "beyin_alt")


def _izgara_vida():
    z = b.IZGARA
    return [(z["x0"] - 2.9, 44.0), (z["x1"] + 2.9, 40.0)]


def kapak():
    g = pahli(D["x0"], D["x1"], D["y0"], D["y1"], b.AYRIM, b.UST, 5, ust=1.4)
    g = cikar(g, pahli(I["x0"], I["x1"], I["y0"], I["y1"], 0, b.IC_Z, 1.5))
    rx, ry = b.RST
    g = ekle(g, sil(rx, ry, b.KART_UST + b.DUGME + .4, b.IC_Z + .5, 2.0))        # RST: esneyen dilin altındaki parmak
    k = [_pano(.25)]
    for y0, y1 in b.PENCERE:
        k.append(kutu(D["x0"] - 1, I["x0"] + 1, y0, y1, b.KART_UST - 1, b.KART_UST + b.PENCERE_Z))
    for x, y in VIDA:
        k += [sil(x, y, 20, 60, M25 / 2), sil(x, y, b.UST - 1.5, b.UST + .05, 1.4, 2.75)]
    z = b.IZGARA
    k.append(prizma(yuvarla([(z["x0"], z["y0"]), (z["x1"], z["y0"]), (z["x1"], z["y1"]), (z["x0"], z["y1"])], 3), 30, 60))
    k += [sil(x, y, 30, 60, o.GECIS["M2"] / 2) for x, y in _izgara_vida()] + [sil(x, y, b.UST - 1.0, b.UST + .05, 1.15, 2.15) for x, y in _izgara_vida()]
    # RST dili: 1,6 mm kalın, 6 mm enli, 19 mm uzun; kökü USB tarafında
    k += [kutu(rx - 3, rx + 3, ry + 2.2, ry + 17.5, b.IC_Z - 1, b.IC_Z + .8, 0)]
    k += [kutu(rx + s * 3.4 - .4, rx + s * 3.4 + .4, ry - 3.4, ry + 16.5, 30, 60) for s in (-1, 1)] + [kutu(rx - 3.8, rx + 3.8, ry - 3.4, ry - 2.6, 30, 60)]
    k += [sil(*b.BOOT, 30, 60, 1.3), sil(*b.DURDU, 30, 60, 1.25)]                # BOOT'a iğne girer; kırmızı DURDU ışığı görünür
    k += [kutu(x - 1.6, x + 1.6, 5.5, 25.5, 30, 60, 1.5) for x in (-40, -34, -28, -22, -16)]                                   # düşürücünün üstü, emişe de yardım eder
    k += [pencere_y(x - 1.6, x + 1.6, b.PI_UST + (7 if x > -25 else 1.8), b.KART_Z - 2.0, D["y0"] - 1, I["y0"] + 1, 1.5) for x in range(-66, -3, 6)]    # sıcak hava: microSD yanı
    k += [pencere_x(y - 1.6, y + 1.6, b.PI_UST + 7.6, b.KART_Z - 1.0, I["x1"] - 1, D["x1"] + 1, 1.5) for y in range(5, 82, 6)]                          # ve HDMI yanı
    return t.bitir(cikar(g, *k, *_agizlar()), "beyin_kapak")


def izgara():
    """Tek kırmızı parça: petekli emiş ağzı, içeriden oturur, iki M2 vidayla tutulur."""
    z, h = b.IZGARA, 2.6
    f = [(z["x0"] - 5.4, z["y0"] - 1.9), (z["x1"] + 5.4, z["y0"] - 1.9), (z["x1"] + 5.4, z["y1"] + 1.9), (z["x0"] - 5.4, z["y1"] + 1.9)]
    g = ekle(prizma(yuvarla(f, 4), b.IC_Z - h, b.IC_Z), prizma(dort(z["x0"] + .2, z["x1"] - .2, z["y0"] + .2, z["y1"] - .2, 2.8), b.IC_Z - 1, b.UST))
    cx, cy, adim, duz, k = (z["x0"] + z["x1"]) / 2, (z["y0"] + z["y1"]) / 2, 7.5, 5.8, []
    for i in range(-9, 10):
        for j in range(-3, 4):
            x, y = cx + adim * (i + j / 2), cy + adim * j * math.sqrt(3) / 2
            if z["x0"] + 1.8 + duz / 2 <= x <= z["x1"] - 1.8 - duz / 2 and z["y0"] + 1.8 + duz / math.sqrt(3) <= y <= z["y1"] - 1.8 - duz / math.sqrt(3):
                k.append(prizma(altigen(x, y, duz, math.pi / 6), 25, 60))
    k += [sil(x, y, 25, b.IC_Z + .01, o.SOMUN["M2"] / 2, k=20) for x, y in _izgara_vida()]
    return t.bitir(cikar(g, *k), "beyin_izgara")


t.YAP = {"beyin_alt": alt, "beyin_kapak": kapak, "beyin_izgara": izgara}
t.BASKI = {"beyin_kapak": t.TERS}

if __name__ == "__main__":
    t.temizle()
    t.yaz(sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(o.BURASI, "stl"))
    print("kutu %.1f × %.1f × %.1f mm (kulaklarla %.1f)" % (D["x1"] - D["x0"], D["y1"] - D["y0"], b.UST, D["x1"] - D["x0"] + 2 * b.KULAK["x"]))
