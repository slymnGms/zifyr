# -*- coding: utf-8 -*-
"""Dar yerde çok hamleli dönüş (gezinti.py, ../kendi-surus.md): park sensörlerinin gördüğünden küçük bir harita ve ileri-geri hamle araması.

Hiçbir sınırı gevşetmez: her hamle otomatik frenin KENDİ hesabıyla denenir (park_asistan.path_dist, 25 cm durma payı + PAY). Aranan yol yalnız
direksiyonu ve yönü seçer; giderken durduran yine o anki sensörler, fren ve kenar korumasıdır. Eksenler Olcer ile aynı: x ileri, y sağ, nokta arka aks."""
import collections
import copy
import heapq
import math

HUCRE = 0.05
BAK_M, KONI = 1.5, math.radians(35)
UNUT_M = 4.0                                                 # görülen bu kadar yol sonra unutulur (jiroskop ve teker kayar)
ADIM, ACI = 0.08, math.radians(6)                            # arama adımı, yön karesi
PAY = {1: 0.03, -1: 0.05}                                    # frenin 25 cm'sine eklenen: gidiş hızında durma yolu ve harita hatası
YAN = 0.09                                                   # gövdenin görülen yüzeye en az payı (hücre ortasından)
ACIK_M, UZAK_M = 1.00, 1.45                                  # hedef: frene göre bu kadar, görülen yüzeylere göre bu kadar açık
GERI_EN = 0.8                                                # bir geri hamlenin boyu
# Haritaya bakış: (bundan uzak yankı, en az bu kadar yay aynı yerde buluşmadıkça yüzey sayılmaz). Tek yay açık yolu kapatabilir; önce her şeye
# inanılır, yol çıkmazsa daha seçici bakılır. Atılan yankı freni etkilemez.
BAKIS = ((0.7, 3), (0.35, 6), (0.35, 12))
DON_CEZA, DIR_CEZA = 1.0, 0.1
EN_COK = 2000                                                # denenen duruş


class Harita:
    """Sensör yalnız uzaklık verir: koninin yankıdan yakın içi boştur, yankı yayın üstünde bir yerdedir. Yayın yeri,
    boş görülmemiş hücrelerinden öbür yayların da en çok kestiğidir: duvarın yayları duvarın üstünde buluşur."""

    def __init__(self):
        self.bos, self.yay, self.iz, self._i = {}, {}, [], 0

    @staticmethod
    def _k(x, y):
        return round(x / HUCRE), round(y / HUCRE)

    def ekle(self, o, birimler, adet=2):
        """Her çevrimde sıradaki `adet` sensör: hesap sürüşü aksatmasın."""
        if not self.iz or math.dist(self.iz[-1][:2], (o.x, o.y)) > 0.1:
            self.iz.append((o.x, o.y, o.th, o.toplam))
        for _ in range(min(adet, len(birimler))):
            self._i = (self._i + 1) % len(birimler)
            u = birimler[self._i]
            if u["st"] not in ("ok", "clear"):
                continue
            c, s, d = math.cos(o.th), math.sin(o.th), BAK_M if u["st"] == "clear" else u["d"]
            x, y, a = o.x + u["f"] * c - u["r"] * s, o.y + u["f"] * s + u["r"] * c, o.th + math.radians(u["a"])
            r = 0.04
            while r < d - 0.06:
                n = max(1, math.ceil(2 * (KONI - 0.09) * r / 0.045))
                for i in range(n + 1):
                    b = a - KONI + 0.09 + 2 * (KONI - 0.09) * i / n
                    self.bos[self._k(x + r * math.cos(b), y + r * math.sin(b))] = o.toplam
                r += 0.045
            if u["st"] == "ok" and d < BAK_M:
                n = max(2, math.ceil(2 * KONI * d / 0.045))
                L = {self._k(x + d * math.cos(b), y + d * math.sin(b)) for i in range(n + 1) for b in (a - KONI + 2 * KONI * i / n,)}
                self.yay[u["id"], self._k(o.x, o.y), round(o.th / 0.1)] = o.toplam, L, d

    def dolu(self, o, sira=0):
        """Son UNUT_M içinde görülen yüzeyler [(x, y)]."""
        t, (yakin, az) = o.toplam - UNUT_M, BAKIS[sira]
        self.bos = {k: v for k, v in self.bos.items() if v > t}
        self.yay = {k: v for k, v in self.yay.items() if v[0] > t}
        self.iz = [q for q in self.iz if q[3] > t]
        Y = [([k for k in L if k not in self.bos], d) for _, L, d in self.yay.values()]
        oy = collections.Counter(k for L, _ in Y for k in L)
        D = {k for L, d in Y if L for en in (max(oy[k] for k in L),) if d < yakin or en >= az for k in L if oy[k] >= 0.6 * en}
        return [(k[0] * HUCRE, k[1] * HUCRE) for k in D]


class Arama:
    """Dijkstra. adim(n) en çok n duruş dener; bitti olunca yol = [[yön, direksiyon, boy], …] ya da None."""

    def __init__(self, pa, birimler, g, maks, dolu, iz, yer, geri=True, kor=()):
        self.pa, self.P = copy.copy(pa), []                  # frenin kendi hesabı, kopyada: yankı yerleri duruş başına bir kez bulunur
        self.locate, self.pa.locate = pa.locate, lambda U, yon: self.P
        self.g, self.maks, self.dolu, self.iz, self.geri, self.kor = g, maks, dolu, iz, geri, kor
        n, boy = 6, g["front_m"] + g["rear_m"]
        self.daire = [-g["rear_m"] + boy * (i + 0.5) / n for i in range(n)]
        self.r, self.uzak = math.hypot(g["body_half_m"], boy / n / 2), {}      # uzak: hücreden en yakın yüzeye, yakındakiler
        w = math.ceil((self.r + YAN) / HUCRE) + 1
        for x, y in dolu:
            i, j = round(x / HUCRE), round(y / HUCRE)
            for a in range(-w, w + 1):
                for b in range(-w, w + 1):
                    q, k = HUCRE * math.hypot(a, b), (i + a, j + b)
                    if q < self.uzak.get(k, 9.0):
                        self.uzak[k] = q
        self.S = {y: [{k: u[k] for k in ("id", "g", "f", "r", "a")} for u in birimler if u["g"] == ("front" if y > 0 else "rear")] for y in (1, -1)}
        self.kd = {s: math.tan(s * maks) / g["wheelbase_m"] for s in (0.0, -0.5, 0.5, -1.0, 1.0)}
        self.sira, self.gorulen, self.n, self.bitti, self.yol, self.yedek = [], set(), 0, False, None, None
        self.a0 = yer[2]
        self.dugum = [(*yer, 0, 0.0, 0.0, -1)]               # x, y, yön, gidiş yönü, direksiyon, bu yöndeki boy, önceki
        self.sira.append((0.0, 0))

    def _yakin(self, x, y, a):
        c, s = math.cos(a), math.sin(a)
        return [((p - x) * c + (q - y) * s, -(p - x) * s + (q - y) * c) for p, q in self.dolu if abs(p - x) < 2.0 and abs(q - y) < 2.0]

    def _pay(self, x, y, a):
        """Gövdenin görülen yüzeye payı: gövde, orta çizgide art arda dairelerle örtülür."""
        c, s, en = math.cos(a), math.sin(a), 9.0
        for m in self.daire:
            en = min(en, self.uzak.get((round((x + m * c) / HUCRE), round((y + m * s) / HUCRE)), 9.0))
        return en - self.r

    def _olc(self, L, yon):
        """Bu duruşta o yönün sensörleri haritadaki yüzeylerden ne duyardı."""
        o = []
        for u in self.S[yon]:
            a, d = math.radians(u["a"]), BAK_M
            for f, r in L:
                x, y = f - u["f"], r - u["r"]
                if abs(x) < d and abs(y) < d:
                    q = math.hypot(x, y)
                    if q < d and abs((math.atan2(y, x) - a + math.pi) % (2 * math.pi) - math.pi) < KONI:
                        d = q
            o.append({**u, "d": max(0.02, d), "st": "ok" if d < BAK_M else "clear"})
        return o

    def _ark(self, L, s):
        """Direksiyon s ile ileri, gövdenin eninde bir şerit nereye kadar boş (m, burundan; en çok UZAK_M)."""
        g, en, w = self.g, UZAK_M, self.g["body_half_m"] + 0.03
        for f, r in L:
            if s:
                R = 1 / self.kd[s]
                ark, e = abs(R) * math.atan2(f, (R - r) * math.copysign(1, R)), abs(math.hypot(f, r - R) - abs(R))
            else:
                ark, e = f, abs(r)
            if e < w and 0.0 < ark < en + g["front_m"]:
                en = max(0.0, ark - g["front_m"])
        return en

    def _hedef(self, x, y, a, L):
        """Önü ACIK_M açık ve ardı görünen bir duvar değil mi, orası yeni mi? Dönüş: None ya da (yeni mi, direksiyon)."""
        en = None
        for s in (0.0, -0.5, 0.5):
            d = self.pa.path_dist((), s * self.maks, 1)      # eğik duvarı fren geç görür: yüzeyin kendisine de bakılır
            if d is not None and d < ACIK_M or self._ark(L, s) < UZAK_M:
                continue
            r, b = self.g["front_m"] + 0.8, 0.0
            if s:
                b, r = r * self.kd[s] / 2, r * math.cos(r * self.kd[s] / 2)
            p, q = x + r * math.cos(a + b), y + r * math.sin(a + b)
            yeni = all(math.hypot(bx + f * math.cos(th) - p, by + f * math.sin(th) - q) >= 0.35 for bx, by, th, _ in self.iz for f in (0.0, 0.25, self.g["front_m"]))
            if yeni:
                return True, s
            if math.cos(a - self.a0) < 0.5:                  # geçtiği yere ancak dönüp çıkmak için gider
                en = en or (False, s)
        return en

    def adim(self, n):
        son = self.n + n
        while not self.bitti and self.n < son:
            if not self.sira or self.n >= EN_COK:
                self.bitti = True
                self.yol = None if self.yedek is None else self._yaz(*self.yedek)
                return
            self._ac(*heapq.heappop(self.sira))

    def _ac(self, bedel, i):
        pa, (x, y, a, yon, s0, boy, _) = self.pa, self.dugum[i]
        k = round(x / HUCRE), round(y / HUCRE), round(a / ACI) % 60, yon
        if k in self.gorulen:
            return
        self.gorulen.add(k)
        self.n += 1
        L = self._yakin(x, y, a)
        self.P = self.locate(self._olc(L, 1), 1)
        h = self._hedef(x, y, a, L)
        if h and h[0]:
            self.bitti, self.yol = True, self._yaz(i, h[1])
            return
        if h and i and self.yedek is None:
            self.yedek = i, h[1]
        pay = self._pay(x, y, a)
        for yn in (1, -1) if self.geri else (1,):
            if yn < 0:
                self.P = self.locate(self._olc(L, yn), yn)
            for s, kd in self.kd.items():
                ayni = yn == yon
                b = boy + ADIM if ayni else ADIM
                if yn < 0 and b > GERI_EN + 1e-6 or any(q[3] == yn and abs(q[4] - s) < 0.3 and math.hypot(q[0] - x, q[1] - y) < 0.06 and abs(q[2] - a) < 0.12 for q in self.kor):
                    continue
                d = pa.path_dist((), s * self.maks, yn)
                if d is not None and d < pa.a["stop_m"] + PAY[yn] + ADIM:
                    continue
                ds = yn * ADIM
                X, Y, A = x + ds * math.cos(a + ds * kd / 2), y + ds * math.sin(a + ds * kd / 2), a + ds * kd
                if (round(X / HUCRE), round(Y / HUCRE), round(A / ACI) % 60, yn) in self.gorulen:
                    continue
                if self._pay(X, Y, A) < min(YAN, pay - 0.002):      # zaten yakın olan yüzeyden uzaklaşmak serbest
                    continue
                self.dugum.append((X, Y, A, yn, s, b, i))
                heapq.heappush(self.sira, (bedel + ADIM * (1.0 if yn > 0 else 1.3) + (0.0 if ayni or not yon else DON_CEZA) + (0.0 if ayni and s == s0 else DIR_CEZA), len(self.dugum) - 1))

    def _yaz(self, i, s):
        """Hamleler; sonuncusu hedefin açık yönüne doğru, dar yerden çıkana kadar."""
        o = [[1, s, ACIK_M - 0.35]]
        while i > 0:
            *_, yon, s, _, once = self.dugum[i]
            if o[-1][0] == yon and o[-1][1] == s:
                o[-1][2] += ADIM
            else:
                o.append([yon, s, ADIM])
            i = once
        return o[::-1]
