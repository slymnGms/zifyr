# -*- coding: utf-8 -*-
"""Göz ile yarış alanı arasındaki yol (garaj-sozlesme.md § 7): garajın verdiği hat, pit ile oda haritasının eşlenmesi ve hattı izleme.

Hat gaz ya da direksiyon değildir, yalnız nereden geçileceğidir: araç yerini kendi oda işaretlerinden (oda.py) bilir, kendi sürer. Yer belirsizse
ya da hattan 15 cm saparsa durur. Hız, otomatik fren, düşme ve STOP kuralları öbür kiplerle aynıdır.

Garajın eksenleri: x, y metre, y SOLA, yön derece, + SOLA. Buradaki hesap oda.py'nin eksenlerindedir: y SAĞA, yön rad, + sağa."""
import math

from kip_ortak import aci, kis

ADIM = 0.02
SAPMA_M, SAPMA_ACI = 0.15, math.radians(30)
HATA_M = 0.15                                                # yer bundan belirsizse sürülmez (2σ); rota.py'de 0,25
ESLEME_M, ESLEME_ARA = 0.06, 1.0                             # ortak işaretlerin en büyük artığı; en uzak ikisinin en az arası
EN_UZUN_M, EN_COK_PARCA = 60.0, 32


def sayi(x, en=60.0):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and abs(x) <= en


def eslestir(garaj, oda):
    """garaj: [[no, x, y]], oda: {no: (x, y, …)}. Dönüş: (dx, dy, dönüş) pit (y sağa çevrilmiş) → oda ya da None."""
    G = {}
    for q in garaj if isinstance(garaj, list) and len(garaj) <= 12 else ():
        if not (isinstance(q, list) and len(q) == 3 and all(sayi(v, 100) for v in q)):
            return None
        G[int(q[0])] = (q[1], -q[2])
    O = {int(n): q for n, q in (oda or {}).items()}
    N = [n for n in G if n in O]
    if len(N) < 2 or max(math.dist(G[a], G[b]) for a in N for b in N) < ESLEME_ARA:
        return None
    gx, gy = (sum(G[n][i] for n in N) / len(N) for i in (0, 1))
    ox, oy = (sum(O[n][i] for n in N) / len(N) for i in (0, 1))
    s = c = 0.0
    for n in N:
        a, b, u, v = G[n][0] - gx, G[n][1] - gy, O[n][0] - ox, O[n][1] - oy
        c += a * u + b * v
        s += a * v - b * u
    f = math.atan2(s, c)
    e = (ox - gx * math.cos(f) + gy * math.sin(f), oy - gx * math.sin(f) - gy * math.cos(f), f)
    if max(math.dist(uygula(e, (*G[n], 0.0))[:2], O[n][:2]) for n in N) > ESLEME_M:
        return None                                          # işaretlerden biri taşınmış ya da garajın ölçüsü yanlış
    return e


def uygula(e, q):
    c, s = math.cos(e[2]), math.sin(e[2])
    return e[0] + q[0] * c - q[1] * s, e[1] + q[0] * s + q[1] * c, aci(q[2] + e[2])


def geri_al(e, q):
    c, s = math.cos(e[2]), math.sin(e[2])
    x, y = q[0] - e[0], q[1] - e[1]
    return x * c + y * s, -x * s + y * c, aci(q[2] - e[2])


class Hat:
    """Bir görevin hattı. nokta: (x, y, yön, egri) pit ekseninde ama y sağa; egri: yönün gidilen metre başına değişimi. geri: geri başladığı metre ya da None."""

    def __init__(self, d, is_, k_max):
        """d: {"bas": [x, y, yön°], "parca": [[boy, dönüş°], …]}; boy eksi: geri. Geçersizse ValueError."""
        bas, parca = (d.get("bas"), d.get("parca")) if isinstance(d, dict) else (None, None)
        if not (isinstance(bas, list) and len(bas) == 3 and sayi(bas[0]) and sayi(bas[1]) and sayi(bas[2], 360) and isinstance(parca, list) and 0 < len(parca) <= EN_COK_PARCA):
            raise ValueError("hat")
        x, y, a = bas[0], -bas[1], -math.radians(bas[2])
        self.nokta, self.geri, artik, yol = [], None, 0.0, 0.0
        for q in parca:
            if not (isinstance(q, list) and len(q) == 2 and sayi(q[0], 20) and sayi(q[1], 200)) or abs(q[0]) < 0.001:
                raise ValueError("hat")
            boy, im = abs(q[0]), 1 if q[0] > 0 else -1
            k = -math.radians(q[1]) / boy                    # yönün metre başına değişimi, + sağa
            if abs(k) > k_max or im < 0 and is_ == "cik" or im > 0 and self.geri is not None:
                raise ValueError("hat")                      # dönülemeyecek kadar dar, çıkarken geri ya da geriden sonra yine ileri
            if im < 0 and self.geri is None:
                if not self.nokta:
                    raise ValueError("hat")
                self.geri = yol
            u = artik
            while u < boy:
                t = a + k * u / 2
                w = u * (math.sin(k * u / 2) / (k * u / 2) if abs(k * u) > 1e-6 else 1.0) * im
                self.nokta.append((x + w * math.cos(t), y + w * math.sin(t), aci(a + k * u), k))
                u += ADIM
            artik = u - boy
            t, w = a + k * boy / 2, boy * (math.sin(k * boy / 2) / (k * boy / 2) if abs(k * boy) > 1e-6 else 1.0) * im
            x, y, a, yol = x + w * math.cos(t), y + w * math.sin(t), aci(a + k * boy), yol + boy
            if yol > EN_UZUN_M:
                raise ValueError("hat")
        self.boy, self.son = yol, (x, y, a)
        if self.boy < 0.5 or is_ == "gir" and self.geri is None:
            raise ValueError("hat")
        self.s, self.e, self.th, self.esleme = 0.0, 0.0, 0.0, None

    def yeri(self, yer, ilk=False):
        """yer: oda eksenlerinde (x, y, yön). Hattaki metreyi ilerletir; yan sapma e (+ sağda) ve yön hatası. False: hattan çıktı."""
        q = geri_al(self.esleme, yer)
        i0 = round(self.s / ADIM)
        g = None if self.geri is None else round(self.geri / ADIM)
        aralik = range(len(self.nokta)) if ilk else range(max(0, i0 - 15), min(len(self.nokta), i0 + 40))
        en = (9e9, None)
        for i in aralik:
            if g is not None and (i >= g) != (i0 >= g):      # ileri ve geri parça üst üste biner
                continue
            n = self.nokta[i]
            if abs(aci(q[2] - n[2])) < math.radians(60):
                en = min(en, (math.hypot(n[0] - q[0], n[1] - q[1]), i))
        if en[1] is None:
            return False
        n = self.nokta[en[1]]
        c, s, im = math.cos(n[2]), math.sin(n[2]), -1 if g is not None and en[1] >= g else 1
        ileri = ((q[0] - n[0]) * c + (q[1] - n[1]) * s) * im
        s_ = kis(en[1] * ADIM + kis(ileri, -ADIM, ADIM), 0.0, self.boy)
        self.s = s_ if ilk else max(self.s, s_)
        self.e, self.th = -(q[0] - n[0]) * s + (q[1] - n[1]) * c, aci(q[2] - n[2])
        if g is not None and im > 0 and self.geri - s_ < 0.03:      # son noktayı biraz aşabilir: yan sapma ölçülür, boyuna fark sayılmaz
            return abs(self.e) <= SAPMA_M and abs(self.th) <= SAPMA_ACI
        return en[0] <= SAPMA_M + ADIM and abs(self.th) <= SAPMA_ACI

    def dir(self, L, maks, v):
        """Direksiyon −1…1: hattın eğriliği + sapmayı 35 cm'de söndüren düzeltme."""
        i = min(len(self.nokta) - 1, int(self.s / ADIM) + (4 if v > 0.05 else 1))
        im = -1 if self.geri is not None and self.s >= self.geri else 1
        if im > 0 and self.geri is not None:
            i = min(i, int(self.geri / ADIM) - 1)
        k = im * self.nokta[i][3] - 8.0 * self.e - 5.6 * im * math.sin(self.th)
        return kis(math.atan(k * L) / maks, -1.0, 1.0)

    def viraj(self):
        i = int(self.s / ADIM)
        return any(abs(n[3]) > 0.4 for n in self.nokta[i:i + 30:5])
