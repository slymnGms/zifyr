# -*- coding: utf-8 -*-
"""Işıkla yazı: karanlıkta uzun pozlama yapan telefonun önünden geçen aracın yan ışıkları havada yazı bırakır (../cekimler.md).

Resim yere sabittir: her ışık, o an bulunduğu yerin (yol + kendi yeri) sütununu gösterir. Hız değişse de yazı bozulmaz.
Kalem orta solungaçtır: 5 mm aralıklı 6 ışık = 6 satır. Eşik ve yüzgeç altına ve üstüne düz çizgi çeker.
Burada donanım yok. Araca komut vermez; yalnız ışığı değiştirir ve hız tavanını düşürür. Ölçüler: assets/model/zifyr_v3.json (cm)."""

import colorsys
import math

SUTUN_M = 0.015                                              # bir sütun: ışık hattı 25-30 kare/sn, 0,35 m/sn hızda her sütuna bir kare yetişir
HIZ_MPS = 0.35
KALKIS = 0.08                                                # duran aracı yürütmeye yetecek gaz payı: tahmin, gerçek araçta ölçülecek
BAS_M = 0.25                                                 # yazıdan önce boş yol: araç hızlansın, telefon pozlamaya başlasın
SON_KARANLIK_S = 4.0                                         # yazı bitip araç durunca ışıklar bu kadar daha söner kalır: poz bozulmasın
BEKLE_S = 180.0                                              # hazırken kıpırdamazsa vazgeçer
EN_COK = 14                                                  # harf
SATIR = 6
GILL_Z, SILL_Z, FIN_Z = (0.035, -0.002), 0.062, -0.155       # aracın ortasından öne (m); solungaç: en alt ışık ve ışık başına değişim
RENK = {"kirmizi": (1.0, 0.08, 0.03), "beyaz": (1.0, 0.9, 0.8), "mavi": (0.05, 0.25, 1.0), "yesil": (0.05, 1.0, 0.2), "gokkusagi": None}
DESEN = {"dalga": "Dalgalı çizgi", "nabiz": "Kalp atışı", "kalp": "Kalpler", "serit": "Kesik çizgi"}

# 4 sütunluk harfler: 5 satır, üstten alta. Noktalı harf üstteki, kuyruklu harf alttaki 6. satırı kullanır.
_H = {
    "A": "0110 1001 1111 1001 1001", "B": "1110 1001 1110 1001 1110", "C": "0111 1000 1000 1000 0111", "D": "1110 1001 1001 1001 1110",
    "E": "1111 1000 1110 1000 1111", "F": "1111 1000 1110 1000 1000", "G": "0111 1000 1011 1001 0111", "H": "1001 1001 1111 1001 1001",
    "I": "1 1 1 1 1", "J": "0001 0001 0001 1001 0110", "K": "1001 1010 1100 1010 1001", "L": "1000 1000 1000 1000 1111",
    "M": "10001 11011 10101 10001 10001", "N": "1001 1101 1011 1001 1001", "O": "0110 1001 1001 1001 0110", "P": "1110 1001 1110 1000 1000",
    "Q": "0110 1001 1001 1010 0101", "R": "1110 1001 1110 1010 1001", "S": "0111 1000 0110 0001 1110", "T": "11111 00100 00100 00100 00100",
    "U": "1001 1001 1001 1001 0110", "V": "10001 10001 01010 01010 00100", "W": "10001 10001 10101 11011 10001", "X": "1001 1001 0110 1001 1001",
    "Y": "10001 01010 00100 00100 00100", "Z": "1111 0010 0100 1000 1111", "0": "0110 1001 1001 1001 0110", "1": "010 110 010 010 111",
    "2": "1110 0001 0110 1000 1111", "3": "1110 0001 0110 0001 1110", "4": "1001 1001 1111 0001 0001", "5": "1111 1000 1110 0001 1110",
    "6": "0110 1000 1110 1001 0110", "7": "1111 0001 0010 0100 0100", "8": "0110 1001 0110 1001 0110", "9": "0110 1001 0111 0001 0110",
    " ": "000 000 000 000 000", "!": "1 1 1 0 1", "?": "1110 0001 0110 0000 0100", ".": "0 0 0 0 1", "-": "000 000 111 000 000", "♥": "01010 11111 11111 01110 00100"}
_NOKTA = {"İ": ("I", "1"), "Ö": ("O", "1001"), "Ü": ("U", "1001"), "Ğ": ("G", "0110")}
_KUYRUK = {"Ç": ("C", "0010"), "Ş": ("S", "0010")}


def yavas(limit, v, hiz, tam_mps):
    """Gaz tavanı: duran araç kalkabilsin, hiz'a yaklaştıkça gaz kesilsin. Verilen tavanı yükseltmez."""
    k = min(1.0, max(0.0, (hiz * 1.3 - abs(v)) / (hiz * 0.6)))
    return min(limit, max(hiz / max(0.1, tam_mps), KALKIS) * k)


def temizle(s):
    """Yazılabilen harfler, Türkçe büyük."""
    s = str(s).replace("i", "İ").replace("ı", "I").upper()
    return "".join(h for h in " ".join(s.split()) if h in _H or h in _NOKTA or h in _KUYRUK)[:EN_COK]


def _harf(h):
    if h in _NOKTA:
        a, ust = _NOKTA[h]
        return [ust] + _H[a].split()
    if h in _KUYRUK:
        a, alt = _KUYRUK[h]
        return _H[a].split() + [alt]
    s = _H[h].split()
    return ["0" * len(s[0])] + s


def ciz(tur, yazi=""):
    """6 satırlık resim, üstten alta "01" dizileri."""
    if tur == "yazi":
        r = [""] * SATIR
        for h in temizle(yazi):
            r = [a + b + "0" for a, b in zip(r, _harf(h))]
        return [a[:-1] for a in r]
    if tur == "kalp":
        k = ["0110110", "1111111", "1111111", "0111110", "0011100", "0001000"]
        return [(a + "0000") * 9 for a in k]
    n = 100
    if tur == "dalga":
        y = [round(2.5 - 2.5 * math.sin(i * math.tau / 25)) for i in range(n)]
    elif tur == "nabiz":
        bir = [4] * 12 + [3, 3, 4, 4, 0, 5, 4, 4, 4, 3, 3, 4, 4]
        y = (bir * 4)[:n]
    else:                                                    # serit
        return ["".join("1" if (i + s) % 12 < 7 else "0" for i in range(n)) for s in range(SATIR)]
    # dik inişlerde boşluk kalmasın: iki sütun arası doldurulur
    r = [[0] * n for _ in range(SATIR)]
    for i in range(n):
        a, b = y[i], y[min(n - 1, i + 1)]
        for s in range(min(a, b), max(a, b) + 1):
            r[s][i] = 1
    return ["".join(map(str, s)) for s in r]


def _gok(o):
    return colorsys.hsv_to_rgb(o * 0.85, 1.0, 1.0)


class Yazi:
    """hazir → yaziyor → bitti → kapalı. yol: başladığından beri işaretli yol; resim yere sabit kalsın diye geri gidiş düşülür."""

    def __init__(self):
        self.durum, self.haber = "kapali", None
        self.ayarla({})

    def ayarla(self, d):
        t = d.get("tur")
        self.ayar = {"tur": t if t in DESEN or t == "yazi" else "yazi", "yazi": temizle(d.get("yazi") or "Zifyr"), "renk": d.get("renk") if d.get("renk") in RENK else "kirmizi",
                     "cizgi": d.get("cizgi") is True}
        self.resim = ciz(self.ayar["tur"], self.ayar["yazi"])
        return self.ayar

    @property
    def boy(self):
        return len(self.resim[0]) * SUTUN_M

    @property
    def acik(self):
        return self.durum != "kapali"

    def basla(self, now):
        self.durum, self.yol, self.v, self.t, self.dur_t, self.haber = "hazir", 0.0, 0.0, now, None, None

    def bitir(self, neden=None):
        self.durum, self.haber = "kapali", neden

    def adim(self, now, v):
        """v: ölçülen hız. Dönüş: bu adımda kendiliğinden kapandıysa True."""
        if not self.acik:
            return False
        dt, self.t = max(0.0, min(0.2, now - self.t)), now
        self.v, self.yol = v, self.yol + v * dt
        yuruyor = abs(v) > 0.03
        if yuruyor or self.dur_t is None:
            self.dur_t = now
        if self.durum == "hazir" and yuruyor:
            self.durum = "yaziyor"
        elif self.durum == "yaziyor" and self.yol > BAS_M + self.boy - FIN_Z:
            self.durum = "bitti"
        if self.durum == "bitti" and now - self.dur_t > SON_KARANLIK_S:
            self.bitir("Işıkla yazı bitti")
        elif now - self.dur_t > BEKLE_S:
            self.bitir("Işıkla yazı kapandı, araç uzun süredir duruyor")
        return not self.acik

    def tavan(self, limit, tam_mps):
        if not self.acik:
            return limit
        return yavas(limit, self.v, HIZ_MPS, tam_mps)

    def _renk(self, sutun):
        c = RENK[self.ayar["renk"]]
        return c if c else _gok(sutun / max(1, len(self.resim[0]) - 1))

    def isik(self, out, px, mesgul, parlak):
        """LightShow.frame çıktısı → yeni kare. mesgul: fren, sinyal, dörtlü, pil ya da arıza ışığı gösteriliyor: yan ışıklar
        dışında hiçbirine dokunulmaz. Değilse poz temiz çıksın diye öbür ışıklar da söner; stop hep kısık yanar."""
        if not self.acik:
            return out
        yeni, n = list(out), len(self.resim[0])
        for k, (zone, side, i, t, _u) in enumerate(px):
            if zone not in ("gill", "sill", "fin"):
                if not mesgul and zone in ("v", "intake", "hood"):
                    yeni[k] = (0.0, 0.0, 0.0)
                continue
            yeni[k] = (0.0, 0.0, 0.0)
            if self.durum != "yaziyor":
                continue
            if zone == "gill":
                if i != 1:
                    continue
                s = round(t * SATIR - 0.5)                   # alttan üste
                z, satir = GILL_Z[0] + GILL_Z[1] * s, SATIR - 1 - s
            else:
                if not self.ayar["cizgi"]:
                    continue
                if t > (0.05 if zone == "sill" else 0.04):   # tek ışık yeter: bölgenin öndeki ilk ışığı çizgiyi çeker
                    continue
                z, satir = SILL_Z if zone == "sill" else FIN_Z, None
            c = int((self.yol + z - BAS_M) // SUTUN_M)
            if not 0 <= c < n:
                continue
            # Sağ yandan bakana araç sağa gider: önce yazının solu. Sol yandan bakana sola gider: önce yazının sağı.
            c = c if side > 0 else n - 1 - c
            if satir is None or self.resim[satir][c] == "1":
                yeni[k] = tuple(x * parlak for x in self._renk(c))
        return yeni

    def ozet(self):
        return {"durum": self.durum, "oran": round(min(1.0, max(0.0, (self.yol - BAS_M) / self.boy)), 2) if self.acik else 0,
                "hizli": self.durum == "yaziyor" and self.v > HIZ_MPS * 1.3, "cm": round(self.boy * 100), "yol_cm": round((BAS_M + self.boy) * 100) + 60}
