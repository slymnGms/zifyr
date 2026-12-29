"""Kamera gorus denetimi: iki kameranin 92 derece kosegen, 16:9 goruntusunden atilan isinlar arac parcalarina carpiyor mu?

Isin tepesi uretici cizimindeki yerdedir: mercek ucunun 3,7 mm arkasi. Fume cam (saydam) ve kameranin kendisi sayilmaz.
Calistirma: Blender -b --python-exit-code 1 -P tools/kamera_gorus.py      (out/<modul>.blend dosyalarini okur)
Not: 92 derecenin kosegen oldugu ve 16:9 dagilimi varsayimdir; kamera gelince olculecek.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import ortak as o     # noqa: E402
import tasiyici       # noqa: E402
import park           # noqa: E402
from mathutils import Vector     # noqa: E402

KOSEGEN, TEPE = 92.0, .37
k = math.tan(math.radians(KOSEGEN / 2)) / math.hypot(16, 9)
TH, TV = 16 * k, 9 * k
kume = park.Kume(park.MODULLER + ['park', 'kablolar'] + (['fpv'] if os.environ.get('BAT_FPV') else []), haric=('camera_', 'cam_glass_'))
hata = 0
for ad, w in o.windows().items():
    M = tasiyici.kam_cerceve(w)
    p = M @ Vector((0, w['mercek'] + TEPE, 0))
    R = M.to_3x3()
    kes, n = {}, 0
    for i in range(-20, 21):
        for j in range(-12, 13):
            d = R @ Vector((TH * i / 20, -1, TV * j / 12))
            # mercek capinin (O14) icindeki kisim kameranin kendisidir; 'camera_' zaten haric
            h = kume.isin(p, d, 150.0)
            n += 1
            if h is not None:
                kes.setdefault(h[2], []).append((i, j))
    say = sum(len(v) for v in kes.values())
    hata += say
    print("KAMERA %s: gorus %.0f x %.0f derece, %d isin, kesilen %d (%.1f %%) %s" % (
        ad, 2 * math.degrees(math.atan(TH)), 2 * math.degrees(math.atan(TV)), n, say, 100.0 * say / n,
        {a: (len(v), 'satir %d..%d' % (min(j for _, j in v), max(j for _, j in v))) for a, v in kes.items()} or ''))
print("KAMERA GORUS: %s" % ('GECTI' if not hata else 'KALDI, %d isin kesiliyor' % hata))
sys.exit(1 if hata else 0)
