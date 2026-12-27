# -*- coding: utf-8 -*-
"""Zifyr bölüm süreleri ve olası en iyi tur (../tur-araclari.md). Kamera ve sunucu bilmez; zamanı dışarıdan alır.

Kural benzetimdekiyle aynıdır (Unity pistindeki Yaris.cs): tur bölümlere ayrılır, her bölümün en iyisi tutulur; olası en iyi tur
bunların toplamıdır. Gerçek araçta pist bilinmediği için sınırlar iki yoldan gelir:
  * yol    : her tur kendi uzunluğunun eşit parçalarına ayrılır (patinaj yolu uzatsa da parça sayısı değişmez)
  * isaret : 13–17 numaralı levhalar; geçiş anını başlangıç çizgisindeki hesap (tur.Gecis) bulur, ikinci bir kural yoktur
Bir turda sınır bulunamadıysa o bölüm None'dur, tahmin edilmez. Hiç ölçülmemiş bölüm varken toplam verilmez."""
import tur

ISARET = (13, 14, 15, 16, 17)
SAYI = (3, 6)                                                # eşit yolda en az ve en çok bölüm
ORNEK_S = 0.05
EN_COK_ORNEK = 36000                                         # yarım saat süren "tur": bellek büyümesin


def ara(X, Y, x):
    """Artan X üzerinde x'teki Y (doğrusal). Aralık dışında None."""
    if not X or x < X[0] or x > X[-1]:
        return None
    a, b = 0, len(X) - 1
    while b - a > 1:
        m = (a + b) // 2
        a, b = (m, b) if X[m] <= x else (a, m)
    if X[b] == X[a]:
        return Y[a]
    return Y[a] + (Y[b] - Y[a]) * (x - X[a]) / (X[b] - X[a])


def ileri(yol):
    """Geri kaymalar düzleştirilmiş, hiç azalmayan yol."""
    out, en = [], float("-inf")
    for y in yol:
        en = max(en, y)
        out.append(en)
    return out


def es_yol(T, Y, t0, t1, n):
    """Turun n eşit yol parçasının süreleri (sn). T, Y: turu saran örnekler (an, kat edilen yol). Ölçülemezse n tane None."""
    y0, y1 = ara(T, Y, t0), ara(T, Y, t1)
    if y0 is None or y1 is None or y1 - y0 < 1.0:
        return [None] * n
    U = [(y, t) for t, y in zip(T, ileri(Y))]
    X, Z = [], []
    for y, t in U:                                           # duran araçta yol aynı kalır: o yola ilk varılan an geçerlidir
        if not X or y > X[-1]:
            X.append(y)
            Z.append(t)
    an = [t0] + [ara(X, Z, y0 + (y1 - y0) * i / n) for i in range(1, n)] + [t1]
    return [None if a is None or b is None or b < a else b - a for a, b in zip(an, an[1:])]


def isaret_sirasi(turlar):
    """Levhaların pistteki sırası: her levhanın turun neresinde (0…1) görüldüğünün ortalaması. turlar: [(t0, t1, {no: an})]"""
    yer = {}
    for t0, t1, g in turlar:
        for no, t in g.items():
            yer.setdefault(no, []).append((t - t0) / (t1 - t0))
    return sorted(yer, key=lambda n: sum(yer[n]) / len(yer[n]))


def isaretten(t0, t1, gecis, sira):
    """Levhalar arasındaki süreler. Görülmeyen levhanın iki yanındaki bölüm de None olur."""
    an = [t0] + [gecis.get(no) for no in sira] + [t1]
    return [None if a is None or b is None or b < a else b - a for a, b in zip(an, an[1:])]


def ozetle(turlar):
    """turlar: [[bölüm süreleri]]. Dönüş: (her bölümün en iyisi, toplam). Eksik bölüm varsa toplam None."""
    if not turlar:
        return [], None
    en = [min((x for x in s if x is not None), default=None) for s in zip(*turlar)]
    return en, None if None in en else sum(en)


class Bolumler:
    """Tur sayacının yanında yürür: yolu ve bölüm levhalarını biriktirir, tur bitince bölümlerini çıkarır."""

    def __init__(self, sayac, isaretler, sayi=3):
        self.sayac = sayac
        self.no = [int(n) for n, q in isaretler.items() if q["gorev"] == "bolum"]
        self.sayi = max(SAYI[0], min(SAYI[1], int(sayi)))
        self.yontem = "yol"
        self.sifirla()

    def sifirla(self):
        self.gecis = {n: tur.Gecis(self.sayac.c, {n: "baslangic"}, self.sayac.tan) for n in self.no}
        self.T, self.Y, self.D = [], [], 0.0
        self._t = self._bas = None
        self.gorulen, self.bozuk = {}, False
        self.turlar = []                                     # biten turlar: (t0, t1, {no: an}, eşit yol bölümleri), bozuk turda None
        self._sayi = 0

    def ayarla(self, yontem=None, sayi=None):
        """Yalnız oturum kapalıyken: yarıda değişirse eski turların bölümleriyle karşılaştırılamaz."""
        if self.sayac.acik:
            return False
        if yontem in ("yol", "isaret"):
            self.yontem = yontem
        if isinstance(sayi, int) and not isinstance(sayi, bool) and SAYI[0] <= sayi <= SAYI[1]:
            self.sayi = sayi
        return True

    def yol(self, now, v, olculdu=True):
        """Sürüş döngüsünden, tur sayacının yol()'undan sonra. olculdu: hız teker sensöründen mi geliyor."""
        S = self.sayac
        if not S.acik:
            return
        for g in self.gecis.values():
            g.yol(now, v)
        if self._t is not None:
            self.D += v * max(0.0, min(0.2, now - self._t))
        self._t = now
        if not self.T or now - self.T[-1] >= ORNEK_S:
            self.T.append(now)
            self.Y.append(self.D)
        if not olculdu:
            self.bozuk = True
        if S.borc:                                           # ters yönde çizgiyi geçti: turun yolu artık pistin yolu değil
            self.bozuk = True
        if len(self.T) > EN_COK_ORNEK:
            del self.T[:EN_COK_ORNEK // 2], self.Y[:EN_COK_ORNEK // 2]
            self.bozuk = True
        if S.bas != self._bas:
            self._cizgi(S.bas)

    def kare(self, t, bul, simdi):
        """Tanıma iş parçacığından; tur sayacının kare()'inden önce: aynı karede biten turun levhası kaçmasın."""
        if not self.sayac.acik or self.yontem != "isaret":
            return
        for no, g in self.gecis.items():
            for x in g.kare(t, bul, simdi):
                if x["yon"] > 0:
                    self.gorulen.setdefault(no, x["t"])

    def _cizgi(self, bas):
        """Tur sayacının saati yeni tura geçti: biten turu kapat."""
        t0, self._bas = self._bas, bas
        if t0 is not None and bas is not None and bas > t0:
            g = {n: t for n, t in self.gorulen.items() if t0 < t < bas}
            b = None if self.bozuk else es_yol(self.T, self.Y, t0, bas, self.sayi)
            self.turlar.append((t0, bas, g, b))
            self.turlar = self.turlar[-200:]
            self._sayi += 1
            son = self.sureler()[-1]
            self.sayac._yaz({"v": 1, "olay": "bolum", "arac": self.sayac.arac, "oturum": self.sayac.oturum, "tur": self._sayi,
                             "yontem": self.yontem, "sure_ms": [None if x is None else round(x * 1000) for x in son]})
        if bas is not None:                                  # çizgi kestirildiği andan sonra kalanlar yeni turun başıdır
            i = next((i for i, t in enumerate(self.T) if t >= bas), len(self.T))
            i = max(0, i - 1)
            self.T, self.Y = self.T[i:], self.Y[i:]
            self.gorulen = {n: t for n, t in self.gorulen.items() if t >= bas}
        self.bozuk = False

    def sureler(self):
        """Her turun bölümleri. İşaretle bölmede sıra bütün turlardan çıkar: sonradan görülen levha eski turda None yapar."""
        if self.yontem == "yol":
            return [b or [None] * self.sayi for _, _, _, b in self.turlar]
        sira = isaret_sirasi([(a, b, g) for a, b, g, _ in self.turlar])
        return [isaretten(a, b, g, sira) for a, b, g, _ in self.turlar]

    def ozet(self):
        s = self.sureler()
        if self.yontem == "isaret" and s and len(s[0]) < 2:  # hiç levha okunmadı: tek parça bölüm değildir
            s = []
        en, top = ozetle(s)
        ms = lambda x: None if x is None else round(x * 1000)      # noqa: E731
        return {"yontem": self.yontem, "sayi": self.sayi, "son": [ms(x) for x in s[-1]] if s else [], "en_iyi": [ms(x) for x in en], "olasi": ms(top)}
