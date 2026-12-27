# -*- coding: utf-8 -*-
"""30 saniyelik ortak sürüş: rölanti → kalkış ve vitesler → gaz kesme → yeniden gaz → kayma → fren → duruş. Testler ve tools/ses_ornek.py kullanır."""

VMAX = 6.0                                                   # m/sn: kipin tavanı


def _ara(t, noktalar):
    for (t0, a), (t1, b) in zip(noktalar, noktalar[1:]):
        if t < t1:
            return a + (b - a) * (t - t0) / (t1 - t0) if t > t0 else a
    return noktalar[-1][1]


GAZ = ((0, 0), (3, 0), (3.15, 1), (11.4, 1), (11.5, 0), (14.5, 0), (14.6, 0.75), (17.5, 0.75), (17.7, 0), (20.5, 0), (20.6, 0.9), (22.2, 0.9), (22.3, 0), (30, 0))
KAYMA = ((0, 0), (20.6, 0), (20.9, 0.8), (22.3, 0.75), (22.7, 0), (30, 0))


def surus(dt, sn=30.0):
    """[(t, gaz 0…1, hız m/sn, kayma 0…1, fren)]"""
    v, L = 0.0, []
    for i in range(int(sn / dt)):
        t = i * dt
        g = _ara(t, GAZ)
        a = (-3.2 if t < 25.5 else -4.0) if t >= 22.9 else min(3.0, (g * VMAX * 1.12 - v) / 2.6) if g > 0.02 else -0.45 - 0.12 * v
        v = max(0.0, v + a * dt)
        L.append((t, g, v, _ara(t, KAYMA), 22.9 < t < 26 and v > 0.02))
    return L
