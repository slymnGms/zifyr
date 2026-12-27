"""Zifyr çizgi takibi: yerdeki bandı ön kamerayla bulur ve yavaşça izler. Ayrıntı: ../isaret-ve-takip.md

  * CizgiBulucu : gri görüntü → bant parçaları (tanıma sürecinde çalışır; OpenCV'yi yalnız o yükler)
  * zincir()    : parçalardan aracın izlediği bandı seçer (kesişmede düz gider, kısa kopmaları atlar)
  * Cizgi       : gaz ve direksiyon isteği; güvenlik kuralları ve hız denetimi takip.Takip ile ortak

Kamera yerden 5,2 cm yüksekte: burnun ilk 7 cm'si hiç görünmez, 60 cm'den ötesinde bir piksel 1,5 cm'yi geçer."""
import math

from takip import Takip, kis

VARSAYILAN = {
    "bant_m": 0.025,            # bant genişliği
    "renk": "koyu",             # koyu: açık zeminde siyah bant | acik: koyu zeminde beyaz bant
    "hiz_mps": 0.5,             # düz yolda hız; virajda azalır
    "gaz_tavan": 0.15,
    "kayip_s": 0.3, "bekle_s": 2.0, "yavasla_mps2": 0.8, "onay_s": 1.2,
    "bakis_m": 0.62,            # arka akstan bakış noktası (burnun 16,5 cm önü): kamera burnun ilk 7 cm'sini görmez
    "yakinsama_m": 0.25,        # yandaki sapmayı kabaca bu kadar yolda kapat
    "kopma_m": 0.18,            # bantta bundan uzun boşluk "çizgi bitti" sayılır
    "dur_pay_m": 0.12,          # görülen son noktaya burun bu kadar kala dur
}
HIZ_TAVAN = 0.8                 # ayarla da bunun üstüne çıkmaz (yürüme hızının altı)
X0, X1, ADIM, YAN, HUCRE = 0.07, 0.60, 0.01, 0.36, 0.0025      # kuşbakışı alan: burundan ileri, satır, ± yan, hücre (m)


class CizgiBulucu:
    def __init__(self, ayar, burun_m=0.455):
        import cv2
        import numpy as np
        self.cv2, self.np, self.c, self.boy = cv2, np, {**VARSAYILAN, **(ayar.get("cizgi") or {})}, None
        self.k, self.burun = ayar["kamera"], burun_m

    def _hazirla(self, W, H):
        """Kuşbakışı hücre → görüntü pikseli tablosu (bir kez)."""
        np, k = self.np, self.k
        self.boy = (W, H)
        self.x = np.arange(X0, X1, ADIM)
        xs = (self.x[:, None] + ADIM * (np.arange(4) + 0.5) / 4).ravel()
        self.y = np.arange(-YAN, YAN + 1e-9, HUCRE)
        X, Y = np.meshgrid(xs + self.burun - k["ileri_m"], self.y, indexing="ij")
        a, h = math.radians(k["egim_deg"]), k["yukseklik_m"]
        z = X * math.cos(a) + h * math.sin(a)
        o = W / k["en"]
        self.u = (k["fx"] * o * Y / z + (W - 1) / 2).astype(np.float32)
        self.v = (k["fy"] * o * (h * math.cos(a) - X * math.sin(a)) / z + (H - 1) / 2).astype(np.float32)
        ic = (self.u >= 0) & (self.u <= W - 1) & (self.v >= 0) & (self.v <= H - 1)
        self.gecer = ic.reshape(len(self.x), 4, -1).all(1)
        self.x = self.x + ADIM / 2

    def bul(self, gri):
        """Banda benzeyen kesintisiz parçalar: [[(x, y), …], …], 1 cm aralıklı (burundan ileri, sağa; m)."""
        np, cv2 = self.np, self.cv2
        if self.boy != (gri.shape[1], gri.shape[0]):
            self._hazirla(gri.shape[1], gri.shape[0])
        g = cv2.remap(gri, self.u, self.v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        g = g.reshape(len(self.x), 4, -1).mean(1)
        w = self.c["bant_m"] / HUCRE
        en, kay = max(1, int(round(0.8 * w)) // 2 * 2 + 1), int(round(1.35 * w))
        o = cv2.blur(g, (en, 1))
        gec = cv2.erode(self.gecer.astype(np.uint8), np.ones((1, en), np.uint8), borderType=cv2.BORDER_CONSTANT, borderValue=0) > 0
        sol, sag = np.roll(o, kay, 1), np.roll(o, -kay, 1)
        gec = gec & np.roll(gec, kay, 1) & np.roll(gec, -kay, 1)
        gec[:, :kay] = gec[:, -kay:] = False
        # İki yanı da bandın tersi tonda olmalı: gölge kenarı ve ışık geçişi tek yanlıdır, burada elenir
        if self.c["renk"] == "acik":
            zemin = np.maximum(sol, sag)
            fark, taban = o - zemin, o
        else:
            zemin = np.minimum(sol, sag)
            fark, taban = zemin - o, zemin
        iyi = gec & (fark > 8) & (fark > 0.18 * np.maximum(taban, 20))
        fark = np.where(iyi, fark, 0)
        tepe = iyi & (fark >= cv2.dilate(fark, np.ones((1, 2 * int(w) + 1), np.uint8)))
        out = []
        for i in np.flatnonzero(tepe.any(1)):
            sec = sorted(np.flatnonzero(tepe[i]), key=lambda j: -fark[i, j])[:4]
            for j in sec:
                a, b = max(0, j - int(w)), j + int(w) + 1
                esik = (o[i, j] + zemin[i, j]) / 2           # tonun yarısındaki kenarlar: genişlik ve orta
                bant = g[i] > esik if self.c["renk"] == "acik" else g[i] < esik
                p = q = j
                while p > a and bant[p - 1]:
                    p -= 1
                while q < b and q + 1 < len(self.y) and bant[q + 1]:
                    q += 1
                if 0.55 * w <= q - p + 1 <= 1.6 * w:
                    out.append([round(float(self.x[i]), 3), round(float(self.y[p] + self.y[q]) / 2, 4), round(float(q - p + 1) * HUCRE, 4)])
        return parcalar(out, self.c["bant_m"])


def _egim(s):
    n = len(s)
    mx, my = sum(q[0] for q in s) / n, sum(q[1] for q in s) / n
    b = sum((q[0] - mx) * (q[1] - my) for q in s) / max(1e-9, sum((q[0] - mx) ** 2 for q in s))
    return b, my + b * (s[-1][0] - mx)


def parcalar(adaylar, en):
    """[[x, y, genişlik], …] → kesintisiz bant parçaları [(x, y), …]. İki bandın birleştiği yer ve lekeler 5 satırı bulmaz ya da fazla
    geniştir, elenir: ortaları yanıltır."""
    satir = {}
    for x, y, g in adaylar:
        satir.setdefault(x, []).append((y, g))
    acik, biten = [], []
    for x in sorted(satir):
        bos = list(satir[x])
        for p in [q for q in acik if x - q[-1][0] > 0.025]:
            acik.remove(p)
            biten.append(p)
        for p in sorted(acik, key=len, reverse=True):
            d = x - p[-1][0]
            b, y0 = _egim(p[-15:]) if len(p) >= 4 else (0.0, p[-1][1])
            c = min(bos, key=lambda q: abs(q[0] - y0 - b * d), default=None)
            if c and abs(c[0] - y0 - b * d) < (0.006 if len(p) >= 4 else 0.004) + (0.4 if len(p) >= 4 else 1.0) * d:
                p.append((x, *c))
                bos.remove(c)
        acik += [[(x, *c)] for c in bos]
    out = []
    for p in biten + acik:
        if len(p) >= 5 and sorted(q[2] for q in p)[len(p) // 2] <= 1.15 * en * math.hypot(1, _egim(p)[0]) + 0.005:
            out.append([q[:2] for q in p])
    return out


def zincir(parca, y0=0.0, egim0=0.0, x0=X0, kapi=0.03, kopma=0.18):
    """Yakından uzağa giderek izlenen bandın noktaları: [(x, y)]. Her boşluktan sonra yeri de yönü de en iyi uyan parça seçilir;
    kesişmede bu, düz devam edendir."""
    z = []
    while True:
        en_iyi = None
        for p in parca:
            d = p[0][0] - x0
            if d < -0.015 or d > kopma + 1e-6:
                continue
            fark, donme = abs(p[0][1] - y0 - egim0 * d), abs(_egim(p[:15])[0] - egim0)
            if fark > (0.012 + min(0.35 * max(d, 0), 0.03) if z else kapi) or donme > 0.4:
                continue
            puan = fark + 0.1 * donme + 0.1 * d
            if en_iyi is None or puan < en_iyi[0]:
                en_iyi = (puan, p)
        if en_iyi is None:
            return z
        z += en_iyi[1]
        x0 = z[-1][0] + 0.001
        egim0, y0 = _egim(z[-15:])


def ilk_zincir(p, kopma=0.18):
    """Kip açılmadan önce: aracın önündeki en uzun, eşitse ortaya en yakın bant."""
    ilk = min((q[0][0] for q in p), default=0)
    hepsi = [zincir(p, q[0][1], _egim(q[:15])[0], q[0][0], 0.001, kopma) for q in p if q[0][0] < ilk + 0.05]
    return max((z for z in hepsi if z), key=lambda z: (round(len(z) / 8), -abs(z[0][1])), default=[])


def uydur(p, x0, genis=0.15):
    """x0 çevresinde ağırlıklı parabol: (y, eğim). Nokta az ya da kısaysa doğru."""
    S = [0.0] * 5
    T = [0.0] * 3
    for x, y in p:
        d = x - x0
        w = 1 / (1 + (d / genis) ** 2)
        for i in range(5):
            S[i] += w * d ** i
        for i in range(3):
            T[i] += w * y * d ** i
    boy = max(q[0] for q in p) - min(q[0] for q in p)
    D = S[0] * (S[2] * S[4] - S[3] ** 2) - S[1] * (S[1] * S[4] - S[2] * S[3]) + S[2] * (S[1] * S[3] - S[2] ** 2)
    if len(p) >= 10 and boy > 0.15 and abs(D) > 1e-12:
        a = (T[0] * (S[2] * S[4] - S[3] ** 2) - S[1] * (T[1] * S[4] - S[3] * T[2]) + S[2] * (T[1] * S[3] - S[2] * T[2])) / D
        b = (S[0] * (T[1] * S[4] - T[2] * S[3]) - T[0] * (S[1] * S[4] - S[2] * S[3]) + S[2] * (S[1] * T[2] - T[1] * S[2])) / D
        return a, b
    D = S[0] * S[2] - S[1] ** 2
    if D < 1e-9:
        return T[0] / S[0], 0.0
    return (T[0] * S[2] - T[1] * S[1]) / D, (S[0] * T[1] - S[1] * T[0]) / D


class Cizgi(Takip):
    """Bakış noktasındaki hız yönü bandın yönüyle çakışsın diye kırar: sabit yarıçaplı virajda bant bakış noktasında ortada kalır."""
    varsayilan, hiz_tavan, kaynak, ad, kayip_yazi = VARSAYILAN, HIZ_TAVAN, "cizgi", "Çizgi takibi", "Çizgi bitti ya da kayboldu"

    def _sifirla(self):
        super()._sifirla()
        self.p, self.uc, self.e = [], None, None             # bandın bilinen noktaları (arka aksa göre), görülen son noktası, sapma

    def ac(self, now, parca):
        self._sifirla()
        f = self.g["front_m"]
        self.p = [(x + f, y) for x, y in ilk_zincir(parca, self.c["kopma_m"])]
        self.uc, self.t_son = self.p[-1][0], now
        self.durum, self.neden = "takip", None

    def uygun(self, parca):
        """Açılabilir mi? Değilse telefonda gösterilecek neden."""
        z = ilk_zincir(parca, self.c["kopma_m"])
        if not z:
            return "Çizgi görünmüyor"
        if z[-1][0] < 0.30:
            return "Çizginin çok azı görünüyor"
        y, b = uydur(z, self.c["bakis_m"] - self.g["front_m"])
        return "Aracı çizginin üstüne, çizgi yönünde koy" if abs(y) > 0.06 or abs(b) > 0.45 else None

    def gor(self, t, parca):
        if not self.acik or t <= max(self.t_son, self.t_gor):
            return
        self.t_gor = t
        f = self.g["front_m"]
        # Kare ≈ 0,1 sn eski: noktaları şimdiki araç çerçevesine taşı
        o, ex, ey = (0.0, 0.0), (1.0, 0.0), (0.0, 1.0)
        for ti, dt, v, k in self.iz:
            if ti > t:
                o, ex, ey = (self._tasi(*q, dt, v, k) for q in (o, ex, ey))
        ex, ey = (ex[0] - o[0], ex[1] - o[1]), (ey[0] - o[0], ey[1] - o[1])

        def geri(X, Y):                                      # şimdiki çerçeve → karenin çerçevesi
            X, Y = X - o[0], Y - o[1]
            return X * ex[0] + Y * ex[1], X * ey[0] + Y * ey[1]
        if not parca or len(self.p) < 3:
            return
        eski = [geri(*q) for q in self.p]
        x0 = min(q[0][0] for q in parca) + f
        y0, b0 = uydur(eski, x0, 0.08)
        z = zincir(parca, y0, b0, x0 - f, 0.03, self.c["kopma_m"])
        if not z:
            return
        yeni = [(o[0] + (x + f) * ex[0] + y * ey[0], o[1] + (x + f) * ex[1] + y * ey[1]) for x, y in z]
        self.p = [q for q in self.p if q[0] < yeni[0][0] - 0.005] + yeni
        self.uc, self.t_son = yeni[-1][0], t

    def adim(self, now, dt, v, delta, engel=False):
        if not self.acik:
            return None
        c, g = self.c, self.g
        kappa = math.tan(delta) / g["wheelbase_m"]
        self.iz.append((now, dt, v, kappa))
        self.p = [q for q in (self._tasi(*q, dt, v, kappa) for q in self.p) if q[0] > 0.35]
        self.uc -= v * dt
        kalan = self.uc - g["front_m"] - c["dur_pay_m"]
        self._gorus(now, biten=kalan <= 0.0 or len(self.p) < 3)
        L = c["bakis_m"]
        if len(self.p) >= 3:
            self.e, b = uydur(self.p, L)
            yon = kis(math.atan(b) + math.atan(self.e / c["yakinsama_m"]), -1.2, 1.2)
            ist = math.atan(g["wheelbase_m"] * math.tan(yon) / L) / math.radians(g["max_steer_deg"])
            if self.durum == "takip" and (v > 0.02 or self.ref > 0.05):
                self.s += kis(kis(ist, -1, 1) - self.s, -4.0 * dt, 4.0 * dt)
        hedef = 0.0
        if self.durum == "takip" and not engel:
            hedef = min(self.hiz * (1 - 0.4 * abs(self.s)), math.sqrt(2 * 0.5 * max(0.0, kalan)))
            if hedef < 0.12:
                hedef = 0.0
        gaz = self._gaz(dt, v, hedef)
        return None if gaz is None else (gaz, self.s)

    def ozet(self):
        return {"durum": self.durum, "neden": self.neden, "hiz": self.hiz,
                "sapma": None if self.e is None or not self.acik else round(self.e, 3)}
