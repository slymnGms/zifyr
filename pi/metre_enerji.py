# -*- coding: utf-8 -*-
"""Metre başına enerji (../surus-dinamigi.md § 7): hız modu, karakter ve lastiğe göre Wh/km; motor ve elektronik payı ayrı; menzil tahmini.

Yalnız ölçer. Elektroniğin gücü araç dururken okunur ve sürerken aynı kaldığı varsayılır: pay bir TAHMİNDİR. Teker hızı ölçülmüyorken,
pil şarj olurken ya da ölçüm bayatken hiçbir şey sayılmaz. 200 metreden kısa yolun sonucu verilmez."""
import math

from kalici import Kalici

LASTIK = ("yol", "toprak", "drift")
OLCUM_M = 200.0
DUR_S, BOS_W_S = 3.0, 10.0                                   # bu kadar durduktan sonra okunur; ortalamanın süresi
BOS_W = (0.5, 40.0)                                          # elektronik için akla yakın aralık


def _sayi(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x >= 0


def _denetle(v):
    if v["lastik"] not in LASTIK or v["bos_w"] is not None and not _sayi(v["bos_w"]) or not isinstance(v["satir"], dict):
        raise ValueError("enerji")
    for k, x in v["satir"].items():
        if k.count("|") != 2 or len(x) != 3 or not all(map(_sayi, x)):
            raise ValueError("satir")
    return v


class MetreEnerji:
    ad, oz = "enerji", "metre_enerji"

    def __init__(self, d):
        self.d = d
        self.kayit = Kalici(d.dizin, "metre-enerji", _denetle) if d.dizin else None
        v = (self.kayit and self.kayit.veri) or {"lastik": LASTIK[0], "bos_w": None, "satir": {}}
        self.lastik, self.bos_w, self.satir = v["lastik"], v["bos_w"], v["satir"]
        self.durgun, self.kirli_m, self.silinen = 0.0, 0.0, None

    def _anahtar(self, p):
        return f"{p.mode_i}|{p.karakter.secili}|{self.lastik}"

    def adim(self, p, now, dt):
        b = p.battery
        if b.a is None or b.a <= 0 or not b.v or now - b._t_prev > 2.0 or p.power.state == "off":
            self.durgun = 0.0
            return
        w = b.a * b.v
        if abs(p.v) < 0.03 and p.out_t == 0.0 and self.d.guvenilir():
            self.durgun += dt
            if self.durgun > DUR_S and BOS_W[0] <= w <= BOS_W[1]:      # motorun akımı ortalamadan çıksın diye beklenir
                self.bos_w = w if self.bos_w is None else self.bos_w + (w - self.bos_w) * min(1.0, dt / BOS_W_S)
                if self.kirli_m > 20:
                    self.kaydet()
            return
        self.durgun = 0.0
        if not self.d.guvenilir() or self.bos_w is None or abs(p.v) < 0.03 and abs(p.out_t) <= 0.02:
            return
        x = self.satir.setdefault(self._anahtar(p), [0.0, 0.0, 0.0])
        x[0] += w * dt / 3600
        x[1] += abs(p.v) * dt
        x[2] += min(w, self.bos_w) * dt / 3600
        self.kirli_m += abs(p.v) * dt
        if self.kirli_m > 250:
            self.kaydet()

    def kaydet(self):
        self.kirli_m = 0.0
        if self.kayit:
            self.kayit.yaz({"lastik": self.lastik, "bos_w": self.bos_w, "satir": {k: [round(q, 4) for q in x] for k, x in self.satir.items() if x[1] > 0}})

    def emir(self, ne, g):
        if ne == "lastik":
            if g.get("lastik") not in LASTIK:
                return "Ayar kabul edilmedi"
            if not self.d.p.kumanda.hareketsiz():
                return self.d.DUR
            self.lastik = g["lastik"]
        elif ne == "sil":
            self.silinen, self.satir = self.satir, {}
        elif ne == "geri" and self.silinen is not None:
            for k, x in self.silinen.items():                # silmeden sonra ölçülen de kalır
                self.satir[k] = [a + b for a, b in zip(x, self.satir.get(k, (0, 0, 0)))]
            self.silinen = None
        else:
            return "İstek anlaşılmadı"
        self.kaydet()

    @staticmethod
    def sonuc(x):
        """Wh/km (= metre başına mWh) ve elektroniğin payı; yol kısaysa None."""
        return {"wh_km": round(x[0] / x[1] * 1000, 1), "elektronik": round(x[2] / x[1] * 1000, 1)} if x[1] >= OLCUM_M else {"wh_km": None, "elektronik": None}

    def menzil(self, wh_km):
        """Kalan pille bu tüketimde gidilecek yol (m) ya da None. Dipteki yedek sayılmaz."""
        p = self.d.p
        if not wh_km or p.pil.kalan is None or not p.battery.v:
            return None
        return round(max(0.0, p.pil.kalan - p.pil.c["rezerv_yuzde"] / 100 * p.pil.mah) / 1000 * p.battery.v / wh_km * 1000, -1)

    def ozet(self, now):
        x = self.satir.get(self._anahtar(self.d.p), (0.0, 0.0, 0.0))
        s = self.sonuc(x)
        return {"lastik": self.lastik, "wh_km": s["wh_km"], "menzil": self.menzil(s["wh_km"]), "yol": round(x[1]), "gerek": round(OLCUM_M)}

    def detay(self, now):
        ad = [m["name"] for m in self.d.p.cfg["modes"]]
        l = []
        for k, x in self.satir.items():
            m, kr, la = k.split("|")
            if m.isdigit() and int(m) < len(ad) and x[1] >= 1:
                s = self.sonuc(x)
                l.append({"mod": ad[int(m)], "karakter": kr, "lastik": la, "yol": round(x[1]), **s, "menzil": self.menzil(s["wh_km"]), "simdi": k == self._anahtar(self.d.p)})
        return {"satir": sorted(l, key=lambda s: (s["wh_km"] is None, s["wh_km"] or -s["yol"])), "bos_w": self.bos_w and round(self.bos_w, 1),
                "geri": self.silinen is not None, "lastikler": list(LASTIK), "pil": self.d.p.battery.takili}

    def kapat(self):
        self.kaydet()
        if self.kayit:
            self.kayit.kapat()
