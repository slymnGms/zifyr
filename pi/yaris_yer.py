# -*- coding: utf-8 -*-
"""Kısa süreli yer hesabı: teker yolu ve dönüşten aracın yeri, yanında duran levhaların o çerçevedeki yeri. pit.py, sanal_pist.py ve
tur_rakip.py kullanır. Çerçeve sürüşün başıdır (x ileri, y sağ, m; açı + sağa); birkaç metre için yeterlidir, haritaya bağlı değildir."""
import collections
import math

EN_AZ_PX, YAN_M = 17, 2.0                                    # bundan küçük görünen ya da yanda uzakta duran levha sayılmaz


class Yer:
    def __init__(self, burun_m):
        self.burun, self.D, self.x, self.y, self.a = burun_m, 0.0, 0.0, 0.0, 0.0
        self.gecmis = collections.deque(maxlen=250)          # 5 sn: tanıma 0,1 sn geriden gelir

    def yol(self, t, ds, dth):
        m = self.a + dth / 2
        self.D += ds
        self.x, self.y, self.a = self.x + ds * math.cos(m), self.y + ds * math.sin(m), self.a + dth
        self.gecmis.append((t, self.D, self.x, self.y, self.a))

    def an(self, t):
        """t anındaki (D, x, y, a)."""
        for g in reversed(list(self.gecmis)):
            if g[0] <= t:
                return g[1:]
        return self.D, self.x, self.y, self.a

    def dunya(self, f, r, poz=None):
        """Burundan f ileri, r sağdaki nokta → (X, Y)."""
        _, x, y, a = poz or (0, self.x, self.y, self.a)
        f += self.burun
        return x + f * math.cos(a) - r * math.sin(a), y + f * math.sin(a) + r * math.cos(a)

    def araca(self, X, Y):
        """(X, Y) → burundan (ileri, sağ)."""
        dx, dy, c, s = X - self.x, Y - self.y, math.cos(self.a), math.sin(self.a)
        return dx * c + dy * s - self.burun, -dx * s + dy * c


class Levha:
    """Yolun yanında dik duran, yüzü gelen araca bakan levha. Çizgisi, levhadan geçen ve sürüş yönüne dik doğrudur."""

    def __init__(self, X, Y, a, px, t):
        self.X, self.Y, self.a, self.px, self.n, self.t = X, Y, a, px, 1, t

    def kat(self, X, Y, a, px, t):
        """Yakından görülen daha kesindir."""
        k = 0.5 if px >= self.px else 0.2
        self.X, self.Y = self.X + k * (X - self.X), self.Y + k * (Y - self.Y)
        self.a += k * math.remainder(a - self.a, math.tau)
        self.px, self.n, self.t = max(self.px, px), self.n + 1, t

    def kalan(self, yer):
        """(burnun çizgiye uzaklığı: geçince eksi, burnun levhanın ne kadar solunda olduğu), m."""
        N = yer.dunya(0.0, 0.0)
        dx, dy, c, s = self.X - N[0], self.Y - N[1], math.cos(self.a), math.sin(self.a)
        return dx * c + dy * s, -dx * s + dy * c


def gor(yer, t, b):
    """Tanınan işaret → (X, Y, sürüş yönü, px) ya da None (arkası, yanı, yatık, küçük ya da kare kenarında)."""
    if b.get("kenarda") or b["px"] < EN_AZ_PX:
        return None
    f, r = -b["n"][0], -b["n"][1]                            # doğru sürüş yönü: yüzün baktığının tersi
    L = math.hypot(f, r)
    if L < 0.7 or f / L < 0.5 or b["x"] <= 0 or abs(b["y"]) > YAN_M:
        return None
    p = yer.an(t)
    return (*yer.dunya(b["x"], b["y"], p), p[3] + math.atan2(r, f), b["px"])
