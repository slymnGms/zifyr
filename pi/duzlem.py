# -*- coding: utf-8 -*-
"""Dışbükey çokgenlerle düzlem hesabı: kesme, çıkarma, birleşik çevre. Kaplama şablonu kullanır (kaplama.py). Yalnız standart kütüphane.

Çokgen: [(x, y), …], saat yönünün tersine, mm. Yarı düzlem: (a, b, c) → a·x + b·y ≤ c içeridir."""
import math

EPS = 1e-7
YAPIS = 0.03                                                 # mm: bundan yakın iki köşe aynı köşedir (şablon verisi 0,01 mm yuvarlı)


def alan(p):
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1])) / 2


def kes(p, h):
    """Dışbükey p'nin h içinde kalan parçası ([] = hiç)."""
    a, b, c = h
    d = [a * x + b * y - c for x, y in p]
    if max(d) <= EPS:
        return p
    if min(d) >= -EPS:
        return []
    out = []
    for i, q in enumerate(p):
        k = (i + 1) % len(p)
        if d[i] <= 0:
            out.append(q)
        if d[i] < 0 < d[k] or d[k] < 0 < d[i]:
            t = d[i] / (d[i] - d[k])
            out.append((q[0] + (p[k][0] - q[0]) * t, q[1] + (p[k][1] - q[1]) * t))
    return out if len(out) > 2 else []


def ayir(p, prizma):
    """p'yi dışbükey bölgeye (yarı düzlem listesi) göre ayırır → (içeride kalan ya da [], [dışarıda kalan parçalar])."""
    dis, ic = [], p
    for a, b, c in prizma:
        d = kes(ic, (-a, -b, -c))
        if d and alan(d) > 1e-6:
            dis.append(d)
        ic = kes(ic, (a, b, c))
        if not ic:
            return [], [p]                                   # hiç değmiyor: parçalanmadan kalsın
    return (ic, dis) if alan(ic) > 1e-6 else ([], [p])


def cikar(parcalar, prizma):
    return [x for p in parcalar for x in ayir(p, prizma)[1]]


def _kutu(p):
    return min(x for x, _ in p), min(y for _, y in p), max(x for x, _ in p), max(y for _, y in p)


def cevre(parcalar):
    """Üst üste binmeyen komşu parçaların ortak çevresi: kapalı halkalar (dış çevre saat yönünün tersine, delik saat yönünde).
    Komşu iki parçanın ortak kenarı ters yönlerde iki kez geçer ve silinir; kalan kenarlar çevredir."""
    kare, no = {}, []

    def kose(x, y):
        i, j = math.floor(x / YAPIS), math.floor(y / YAPIS)
        for a in (i - 1, i, i + 1):
            for b in (j - 1, j, j + 1):
                for k in kare.get((a, b), ()):
                    if math.hypot(no[k][0] - x, no[k][1] - y) <= YAPIS:
                        return k
        kare.setdefault((i, j), []).append(len(no))
        no.append((x, y))
        return len(no) - 1
    kenar = []
    for p in parcalar:
        q = [kose(x, y) for x, y in p]
        s = [k for i, k in enumerate(q) if k != q[i - 1]]
        if len(s) > 2:
            kenar += zip(s, s[1:] + s[:1])
    # Bir kenarın üstüne düşen köşede kenar bölünür (parçalar uç uca değil, yan yana da değebilir)
    BOY = 4.0
    izgara = {}
    for k, (x, y) in enumerate(no):
        izgara.setdefault((math.floor(x / BOY), math.floor(y / BOY)), []).append(k)
    say = {}
    for a, b in kenar:
        (x0, y0), (x1, y1) = no[a], no[b]
        L = math.hypot(x1 - x0, y1 - y0)
        ara = []
        for i in range(math.floor((min(x0, x1) - YAPIS) / BOY), math.floor((max(x0, x1) + YAPIS) / BOY) + 1):
            for j in range(math.floor((min(y0, y1) - YAPIS) / BOY), math.floor((max(y0, y1) + YAPIS) / BOY) + 1):
                for k in izgara.get((i, j), ()):
                    if k in (a, b):
                        continue
                    dx, dy = no[k][0] - x0, no[k][1] - y0
                    t = (dx * (x1 - x0) + dy * (y1 - y0)) / L
                    if 0 < t < L and abs(dx * (y1 - y0) - dy * (x1 - x0)) / L <= YAPIS:
                        ara.append((t, k))
        zincir = [a, *(k for _, k in sorted(ara)), b]
        for u, v in zip(zincir, zincir[1:]):
            if say.get((v, u)):
                say[v, u] -= 1
            else:
                say[u, v] = say.get((u, v), 0) + 1
    cik = {}
    for (u, v), n in say.items():
        for _ in range(n):
            cik.setdefault(u, []).append(v)
    halka = []
    for bas in list(cik):
        while cik.get(bas):
            yol, u = [bas], bas
            while cik.get(u):
                L = cik[u]
                if len(L) > 1 and len(yol) > 1:              # iki halka bir köşede değiyor: en sola dönen kendi halkasını kapatır
                    px, py = no[yol[-2]]
                    x, y = no[u]
                    g = math.atan2(y - py, x - px)
                    L.sort(key=lambda k: (math.atan2(no[k][1] - y, no[k][0] - x) - g + math.pi) % (2 * math.pi))
                u = L.pop()
                if u == bas:
                    break
                yol.append(u)
            p = sadelestir([no[k] for k in yol])
            if len(p) > 2 and abs(alan(p)) > 0.05:           # sayısal kırıntı
                halka.append(p)
    return halka


def sadelestir(p, pay=0.01):
    """Doğru üstündeki ara köşeler gider."""
    i = 0
    while len(p) > 3 and i < len(p):
        (x0, y0), (x, y), (x1, y1) = p[i - 1], p[i], p[(i + 1) % len(p)]
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-9 or abs((x - x0) * (y1 - y0) - (y - y0) * (x1 - x0)) / L < pay and (x - x0) * (x1 - x0) + (y - y0) * (y1 - y0) >= 0:
            p = p[:i] + p[i + 1:]
            i = max(0, i - 1)
        else:
            i += 1
    return p


def icinde(m, h):
    ic = False
    for (x0, y0), (x1, y1) in zip(h, h[1:] + h[:1]):
        if (y0 > m[1]) != (y1 > m[1]) and m[0] < (x1 - x0) * (m[1] - y0) / (y1 - y0) + x0:
            ic = not ic
    return ic


def ayikla(parcalar, en_az_alan=60.0, en_az_en=1.5):
    """Birbirine değen parçaları adalara toplar; küçük ya da iplik gibi ince ada kesilemez, atılır. Dönüş: kalan parçaların sıra no'ları."""
    kalan = []
    for h in cevre(parcalar):
        a = alan(h)
        if a >= en_az_alan and 2 * a / sum(math.dist(p, q) for p, q in zip(h, h[1:] + h[:1])) >= en_az_en:
            kalan.append((_kutu(h), h))
    out = []
    for i, p in enumerate(parcalar):
        x, y = sum(x for x, _ in p) / len(p), sum(y for _, y in p) / len(p)
        if any(k[0] <= x <= k[2] and k[1] <= y <= k[3] and icinde((x, y), h) for k, h in kalan):
            out.append(i)
    return out
