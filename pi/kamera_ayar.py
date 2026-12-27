# -*- coding: utf-8 -*-
"""Ön kamerayı işaretle ayarlama (../isaretle-surus.md): park işareti (No 2, kâğıdın altı yere değer) önce burundan 1 m, sonra 50 cm öne konur.

Tek uzaklıktan odak bulunur ama yükseklikle eğim birbirinden ayrılamaz; ikinci uzaklık bunu çözer. Sekiz köşenin görüntüdeki yeri, yedi
bilinmeyenli en küçük karelerle oturtulur (odak, yükseklik, eğim; her uzaklıkta işaretin yana kayması ve dönüklüğü). Yalnız standart kitaplık."""
import math

import kalici

ISARET, OLCU_M, ORTA_M = 2, 0.10, 0.10                       # işaretin kenarı ve ortasının yerden yüksekliği
UZAK = (1.0, 0.5)                                            # burundan
KARE, SURE_S = 25, 6.0
SINIR = {"fx": (150, 2000), "yukseklik_m": (0.02, 0.5), "egim_deg": (-10, 60)}
HATA_PX = 0.8


def koseler(f, h, egim, L, yan, don):
    """Kameradan L ileride, yana yan (m) duran dik işaretin dört köşesi (piksel, görüntü ortasından)."""
    c, s, o = math.cos(egim), math.sin(egim), []
    for r, u in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
        x = yan + r * OLCU_M / 2 * math.cos(don)
        i, z = L + r * OLCU_M / 2 * math.sin(don), ORTA_M + u * OLCU_M / 2 - h
        der = i * c - z * s
        o += [f * x / der, f * (-i * s - z * c) / der]
    return o


def _coz(A, b):
    n = len(b)
    M = [[*A[i], b[i]] for i in range(n)]
    for i in range(n):
        k = max(range(i, n), key=lambda q: abs(M[q][i]))
        if abs(M[k][i]) < 1e-12:
            raise ValueError("çözüm yok")
        M[i], M[k] = M[k], M[i]
        for j in range(n):
            if j != i:
                o = M[j][i] / M[i][i]
                M[j] = [a - o * q for a, q in zip(M[j], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]


def hesapla(olcumler, bas, mercek_m):
    """olcumler: [(burundan uzaklık, dört köşenin 8 sayısı)] (iki uzaklık). mercek_m: merceğin burundan geride kalması.
    Dönüş: ({"fx", "fy", "yukseklik_m", "egim_deg"}, köşe başına hata px)."""
    x = [bas["fx"] / 500, bas["yukseklik_m"], math.radians(bas["egim_deg"])] + [0.0, 0.0] * len(olcumler)
    for i, (u, k) in enumerate(olcumler):
        x[3 + 2 * i] = sum(k[::2]) / 4 / bas["fx"] * (u + mercek_m)

    def fark(x):
        return [b - a for i, (u, k) in enumerate(olcumler) for a, b in zip(koseler(x[0] * 500, x[1], x[2], u + mercek_m, x[3 + 2 * i], x[4 + 2 * i]), k)]
    for _ in range(25):
        e, J = fark(x), []
        for j in range(len(x)):
            y = list(x)
            y[j] += 1e-6
            J.append([(b - a) / 1e-6 for a, b in zip(e, fark(y))])
        A = [[sum(p * q for p, q in zip(a, b)) + (1e-6 if i == j else 0) for j, b in enumerate(J)] for i, a in enumerate(J)]
        d = _coz(A, [-sum(p * q for p, q in zip(a, e)) for a in J])
        x = [p + max(-0.5, min(0.5, q)) for p, q in zip(x, d)]
        if max(map(abs, d)) < 1e-7:
            break
    e = fark(x)
    f = round(x[0] * 500, 1)
    return {"fx": f, "fy": f, "yukseklik_m": round(x[1], 4), "egim_deg": round(math.degrees(x[2]), 2)}, math.sqrt(sum(q * q for q in e) / len(e))


def denetle(v):
    k = {a: float(v[a]) for a in ("fx", "fy", "yukseklik_m", "egim_deg")}
    for a, (alt, ust) in SINIR.items():
        if not alt <= k[a] <= ust:
            raise ValueError(a)
    if not 0.8 < k["fx"] / k["fy"] < 1.25:
        raise ValueError("kamera ayarı")
    return k


class KameraAyar:
    """uygula(kamera, olculdu=True): bulunan (ya da fabrika) değerleri çalışan parçalara verir."""

    def __init__(self, dizin, kamera, burun_m, uygula):
        self.kayit = kalici.Kalici(dizin, "kamera-ayari", denetle)
        self.fabrika, self.kamera, self.uygula = {a: kamera[a] for a in ("fx", "fy", "yukseklik_m", "egim_deg")}, kamera, uygula
        self.mercek = burun_m - kamera["ileri_m"]
        self.izle_t, self.olculen, self.toplanan, self.bas_t = -1e9, [], None, 0.0
        self.sonuc, self.hata, self.gorunur_t = None, None, -1e9
        self.ayarli = self.kayit.veri is not None
        if self.ayarli:
            uygula(self.kayit.veri)

    def gerekli(self, now):
        return self.toplanan is not None or now - self.izle_t < 3.0

    def kare(self, t, bul, now):
        b = next((b for b in bul or [] if b["no"] == ISARET and not b.get("kenarda")), None)
        if b is None:
            return
        self.gorunur_t = now
        if (T := self.toplanan) is not None and len(T) < KARE:
            T.append([q for k in b["k"] for q in k])

    def olc(self, now, duran):
        """Sıradaki uzaklığı ölçmeye başlar. Dönüş: neden başlayamadı ya da None."""
        if self.toplanan is not None:
            return None
        if not duran:
            return "Önce aracı durdur"
        if now - self.gorunur_t > 0.6:
            return "Park işareti görünmüyor"
        if len(self.olculen) >= 2:
            self.olculen = []
        self.sonuc = self.hata = None
        self.toplanan, self.bas_t = [], now
        return None

    def adim(self, now, duran):
        T = self.toplanan
        if T is None:
            return
        if not duran:
            self.toplanan, self.hata = None, "Araç kıpırdadı, bu uzaklığı yeniden ölç"
        elif len(T) >= KARE:
            self.toplanan = None
            self.olculen.append((UZAK[len(self.olculen)], [sorted(q)[len(q) // 2] for q in zip(*T)]))      # ortanca: tek bozuk kare etkilemez
            if len(self.olculen) == 2:
                self._bitir()
        elif now - self.bas_t > SURE_S:
            self.toplanan, self.hata = None, "İşaret yeterince görünmedi, ışığı artır"

    def _bitir(self):
        (_, a), (_, b) = self.olculen
        en = lambda k: math.hypot(k[2] - k[0], k[3] - k[1])      # noqa: E731
        oran = en(b) / max(1.0, en(a)) * (UZAK[1] + self.mercek) / (UZAK[0] + self.mercek)
        try:
            k, px = hesapla(self.olculen, self.fabrika, self.mercek)
            if not 0.94 < oran < 1.06:                       # iki uzaklıktan çıkan odak uyuşmuyor
                raise ValueError("uzaklık")
            if px > HATA_PX:
                raise ValueError("işaret dik değil")
            self.sonuc = denetle(k)
        except (ValueError, ZeroDivisionError, OverflowError):
            self.olculen, self.hata = [], "Ölçüler uyuşmuyor. Uzaklıkları cetvelle ölç, kâğıdı dik tut, baştan başla"

    def kaydet(self):
        if self.sonuc is None:
            return "Önce iki uzaklığı da ölç"
        self.kayit.yaz(self.sonuc)
        self.uygula(self.sonuc)
        self.ayarli, self.sonuc, self.olculen = True, None, []
        return None

    def bastan(self):
        self.olculen, self.toplanan, self.sonuc, self.hata = [], None, None, None

    def fabrikaya(self):
        self.bastan()
        for y in self.kayit.yuva:
            y.unlink(missing_ok=True)
        self.ayarli = False
        self.uygula(self.fabrika, False)

    def ozet(self, now):
        o = lambda k: {"odak": round(k["fx"]), "yukseklik": round(k["yukseklik_m"] * 100, 1), "egim": round(k["egim_deg"], 1)}      # noqa: E731
        return {"adim": len(self.olculen), "olcuyor": None if self.toplanan is None else round(len(self.toplanan) / KARE, 2), "gorunuyor": now - self.gorunur_t < 0.6,
                "hata": self.hata, "sonuc": o(self.sonuc) if self.sonuc else None, "simdi": o(self.kamera), "ayarli": self.ayarli}
