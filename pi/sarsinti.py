# -*- coding: utf-8 -*-
"""Yol sarsıntı haritası (../surus-dinamigi.md § 6): sürülen yolun hangi yeri bozuk? Yalnız okur, sürüşe karışmaz.

Çözümleyici mekanik.py'nin Pencere'sidir, aynı örnekler oradan gelir. Orada tekerin kendi turu (kat 1, 2) aranır, zemin atılır; burada
tersine teker turunun arasındaki katlara (1,5 ve 2,5) bakılır: dört turluk pencerede tekerin kendi titreşimi tam sıfıra düşer,
geriye yol kalır. İvme hızın karesiyle büyür; pürüz boyuna (mm) çevrilince yavaş ve hızlı geçişler karşılaştırılabilir.
Pürüz bir TAHMİNDİR (lastik ve amortisörün ardından ölçülür). Yer, teker ve jiroskoptan hesaplanır: yol uzadıkça kayar."""
import collections
import math

from kalici import Kalici
from mekanik import F_EN_COK, Pencere
from olcum_kaydi import Iz, olcumler

TUR_N = 4                                                    # pencere: tekerin dört turu (1,26 m); yarım pencere kaydırılmış ikinci dizi arayı örter
KAT = (1.5, 2.5)
V_EN_AZ = 1.5                                                # m/sn: daha yavaşta sensörün gürültüsü yoldan büyük
ESIK_MM = (0.6, 1.5)                                         # TAHMİN: altı düz, arası pürüzlü, üstü bozuk
SURUS, NOKTA, EN_AZ_NOKTA = 10, 1500, 5


def _denetle(v):
    for s in v["surus"]:
        if not all(len(n) == 3 and all(isinstance(q, (int, float)) and math.isfinite(q) for q in n) for n in s["n"]) or not math.isfinite(s["yol"]):
            raise ValueError("sarsinti")
    return v


class Sarsinti:
    ad, oz = "sarsinti", "sarsinti_haritasi"

    def __init__(self, d):
        self.d = d
        m = self.m = getattr(d.p.olcumler, "mekanik", None)
        self.kayit = Kalici(d.dizin, "sarsinti", _denetle) if d.dizin else None
        self.surus = list(((self.kayit and self.kayit.veri) or {"surus": []})["surus"])
        self.silinen, self._guc = None, None
        mil = m.kat.get("mil") if m else None
        self.kat = [k for k in KAT if not mil or abs(k - mil) >= 0.5] or [KAT[0]]
        self._yeni()
        if m and m.olculur:
            m.dinle = self.ornek

    def _yeni(self):
        self.iz, self.son, self.n = Iz(), collections.deque(maxlen=200), []
        self.p, self.ikinci, self.koptu, self.uygun = [Pencere(self.kat, TUR_N) for _ in range(2)], False, False, False

    def adim(self, p, now, dt):
        g, self._guc = self._guc, p.power.state
        if g not in (None, "off") and self._guc == "off":
            self.bitir()
        if not self.m or not self.m.olculur or self.koptu:
            return
        if not self.d.guvenilir():                           # yer artık bilinmiyor: haritanın kalanı uydurma olurdu
            self.koptu, self.uygun = len(self.n) > 0 or self.iz.yol > 1.0, False
            return
        o = olcumler(p, now)
        self.iz.adim(now, o["v"], o["odo"], o["donme"])
        if not self.son or self.iz.yol - self.son[-1][0] > 0.05:
            self.son.append((self.iz.yol, self.iz.x, self.iz.y))
        h = p.yardim.h
        self.uygun = bool(h and not p.yardim.bozuk and self.iz.jiro and p.v >= V_EN_AZ and not h.kesik and not h.m["patinaj"].on and not h.m["savrulma"].on)

    def ornek(self, dt, s, v):
        """mekanik.Mekanik'ten, her IMU örneğinde. Yalnız dikey ivme: viraj yan ivmeyi zaten değiştirir."""
        if not self.uygun:
            self._bosalt()
            return
        ilk, iki = self.p
        for q in (ilk, iki) if self.ikinci else (ilk,):
            once = q.tur
            r = q.ekle(dt, v, self.m.tur_m, 0.0, s["az"])
            if r:
                self._olc(*r)
            elif q.tur < once:                               # hız çok oynadı, pencere atıldı
                self._bosalt()
                return
        if not self.ikinci and ilk.tur >= TUR_N / 2:
            self.ikinci = True

    def _bosalt(self):
        for q in self.p:
            q.sifirla()
        self.ikinci = False

    def _olc(self, v, guc):
        tur_m = self.m.tur_m
        h2 = [g * (9.81 / (2 * math.pi * k * v / tur_m) ** 2) ** 2 for k, g in zip(self.kat, guc) if k * v / tur_m <= F_EN_COK]
        orta = self.iz.yol - TUR_N * tur_m / 2
        yer = min(self.son, key=lambda q: abs(q[0] - orta), default=None)
        if h2 and yer and len(self.n) < NOKTA:
            self.n.append([round(yer[1], 2), round(yer[2], 2), round(1000 * math.sqrt(sum(h2) / len(h2)), 2)])

    def _surus(self):
        return {"saat": self.d.duvar(), "yol": round(self.iz.yol, 1), "n": self.n, "eksik": self.koptu}

    def bitir(self):
        if len(self.n) >= EN_AZ_NOKTA:
            self.surus = (self.surus + [self._surus()])[-SURUS:]
            self._yaz()
        self._yeni()

    def _yaz(self):
        if self.kayit:
            self.kayit.yaz({"surus": self.surus})

    def emir(self, ne, g):
        if ne == "sil":
            self.silinen, self.surus = self.surus, []
            self._yeni()
        elif ne == "geri" and self.silinen is not None:
            self.surus, self.silinen = (self.silinen + self.surus)[-SURUS:], None
        else:
            return "İstek anlaşılmadı"
        self._yaz()

    def ozet(self, now):
        return {"nokta": len(self.n), "bozuk_yer": sum(x[2] >= ESIK_MM[1] for x in self.n), "koptu": self.koptu, "olculur": bool(self.m and self.m.olculur)}

    def detay(self, now):
        l = ([{**self._surus(), "simdi": True}] if self.n else []) + list(reversed(self.surus))
        return {"surusler": l, "esik": ESIK_MM, "geri": self.silinen is not None}

    def kapat(self):
        self.bitir()
        if self.kayit:
            self.kayit.kapat()
