# -*- coding: utf-8 -*-
"""Komut kartları: yolun kenarına dik konan basılı kartlar ekransız bir programdır (../egitim.md).

Araç yavaşça düz gider, ön kamera kartı tanır, kartın durduğu yere gelince komutu yapar ve yine düz gider. Kartın yeri görüldüğü anda
hesaplanıp akılda tutulur: araç yaklaşınca kart görüntüden çıkar. Kart yere yatırılmaz; kamera yerden 5 cm yüksektedir, yatık kartı okuyamaz.
Sürüş kosu.py'dedir: basılı onay, asistan, hız tavanı ve süre sınırı blok programıyla aynıdır."""
import collections
import math
import threading

from blok import Bitti, Kosucu

KART = {90: ("Sağa dön", {"b": "don", "yon": "sag", "derece": 90}), 91: ("Sola dön", {"b": "don", "yon": "sol", "derece": 90}),
        92: ("3 saniye bekle", {"b": "bekle", "sn": 3}), 93: ("Işığı yak", {"b": "isik", "renk": "beyaz"}), 94: ("Işığı söndür", {"b": "sondur"}),
        95: ("Yavaş git", {"b": "hiz", "hiz": "yavas"}), 96: ("Orta hızda git", {"b": "hiz", "hiz": "orta"}), 97: ("Bitir", {"b": "dur"})}
EN_COK = 8                               # bir koşuda yapılan kart
BOS_M = 3.0                              # bu kadar yol kart görmezse biter
AYNI_M, ESKI_M = 0.40, 0.60              # aynı numaranın iki görüntüsü tek karttır; yapılmış kartın yanındaki görüntü de odur
YAN_M = 0.9                              # daha yandaki kart bu yola ait değil


class KartKosucu(Kosucu):
    def __init__(self, tavan_mps, burun_m, hiz_ust="orta"):
        super().__init__({"bloklar": []}, tavan_mps, hiz_ust)
        self.burun, self.kartlar, self.yapilanlar = burun_m, [], []
        self._gelen, self._kilit = collections.deque(maxlen=30), threading.Lock()
        self._iz = collections.deque(maxlen=40)              # (an, x, y, açı): kare işlenene dek araç yürür
        self._akis = self._surus()

    def gor(self, t, bul):
        """Tanıma iş parçacığından: t anındaki karede görülen işaretler (x burundan ileri, y sağa)."""
        q = [(b["no"], b["x"], b["y"]) for b in bul or () if b["no"] in KART]
        if q:
            with self._kilit:
                self._gelen.append((t, q))

    def adim(self, o, t):
        r = super().adim(o, t)
        self.t = t
        self._isle()                                         # dönerken ve beklerken de: yeni kart o sırada görünür
        return r

    def _isle(self):
        self._iz.append((self.t, self.x, self.y, self.aci))
        with self._kilit:
            gelen, self._gelen = list(self._gelen), collections.deque(maxlen=30)
        for t, q in gelen:
            _, x, y, a = min(self._iz, key=lambda i: abs(i[0] - t))
            for no, kx, ky in q:
                f = kx + self.burun
                X, Y = x + f * math.cos(a) - ky * math.sin(a), y + f * math.sin(a) + ky * math.cos(a)
                e = min((k for k in self.kartlar if k["no"] == no), key=lambda k: math.hypot(k["x"] - X, k["y"] - Y), default=None)
                if e and math.hypot(e["x"] - X, e["y"] - Y) < (ESKI_M if e["bitti"] else AYNI_M):
                    if not e["bitti"]:
                        e.update(x=(e["x"] + X) / 2, y=(e["y"] + Y) / 2, n=e["n"] + 1)
                else:
                    self.kartlar.append({"no": no, "x": X, "y": Y, "n": 1, "bitti": False})

    def _yer(self, k):
        """Karta kalan: (burundan ileri, yana)."""
        dx, dy = k["x"] - self.x, k["y"] - self.y
        return dx * math.cos(self.aci) + dy * math.sin(self.aci) - self.burun, dy * math.cos(self.aci) - dx * math.sin(self.aci)

    def _siradaki(self):
        """Komutu yapılacak kart: burnun hizasına gelen. Yolun ortasındaki dönüş kartında, dönecek yer kalsın diye daha erken."""
        for k in self.kartlar:
            if k["bitti"] or k["n"] < 2:
                continue
            ileri, yan = self._yer(k)
            onde = abs(yan) < 0.35
            pay = 0.95 if onde and KART[k["no"]][1]["b"] == "don" else 0.55 if onde else 0.15
            if abs(yan) <= YAN_M and -0.5 < ileri <= pay:
                return k
        return None

    def _surus(self):
        yield from self._dur_bekle()
        bas, yon0 = self.gidilen, self.aci
        self._basla(1)
        while True:
            k = self._siradaki()
            if k:
                k["bitti"] = True
                ad, blok = KART[k["no"]]
                self.no = k["no"]
                self.yapilanlar.append(k["no"])
                if blok["b"] == "bekle":
                    yield from self._dur_bekle()
                yield from self.blok(blok)
                self.no = None
                if self.not_ and blok["b"] == "don":         # dönemedi: düz gidip başka karta uymasın
                    raise Bitti(self.not_)
                if len(self.yapilanlar) >= EN_COK:
                    yield from self._dur_bekle()
                    raise Bitti("Sekiz kart tamamlandı", True)
                bas, yon0 = self.gidilen, self.aci
                self._basla(1)
                continue
            self._hareket(1)
            if self._engelde(1, 0.40):
                yield from self._dur_bekle()
                raise Bitti("Önü kapalı, durdu")
            if self.gidilen - bas > BOS_M:
                yield from self._dur_bekle()
                raise Bitti("3 metre boyunca kart görülmedi")
            yield self._gaz(self.hiz, 1), max(-0.4, min(0.4, -2.0 * math.remainder(self.aci - yon0, math.tau)))
