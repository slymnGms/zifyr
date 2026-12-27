# -*- coding: utf-8 -*-
"""Ultrasonik oda izi (../kendi-surus.md): araç sürülürken park sensörlerinin gördüğü yüzeyleri yola ekleyip kaba bir oda taslağı çizer.

Plan değil taslaktır: koni geniş olduğu için duvar kalın, köşe yuvarlak çıkar. Oda konumu biliniyorsa onun eksenlerinde çizilir, yoksa
teker ve jiroskopla (kayar). Ev planı kişisel veridir: yalnız araçta durur, ekrandan silinir, hiçbir yere gönderilmez."""
import math

import kalici

GOZ_M = 0.05
EN_COK, EN_AZ_VURUS, EN_COK_BOS = 6000, 2, 60000
EN_UZAK_M, EN_YAKIN_M = 1.0, 0.08                            # uzak yankının yeri çok belirsiz
EN_HIZLI = 1.2


def denetle(v):
    n = [[int(a), int(b)] for a, b in v["nokta"]]
    if not n or any(abs(q) > 4000 for p in n for q in p):
        raise ValueError("oda taslağı geçersiz")
    b = [[int(q) for q in s] for s in v.get("bos") or ()]     # eski taslakta yoktur
    if any(len(s) != 3 or s[1] > s[2] or any(abs(q) > 4000 for q in s) for s in b):
        raise ValueError("oda taslağının boş yerleri geçersiz")
    return {"nokta": n[:EN_COK], "oda": v.get("oda") is True, "bos": b[:EN_COK]}


def satirlar(gozler):
    """Göz kümesi → [[y, ilk x, son x]]: boş yer binlerce gözdür, satır satır saklanır."""
    out = []
    for y, x in sorted((y, x) for x, y in gozler):
        if out and out[-1][0] == y and out[-1][2] == x - 1:
            out[-1][2] = x
        else:
            out.append([y, x, x])
    return out


class OdaIzi:
    def __init__(self, dizin):
        self.kayit = kalici.Kalici(dizin, "oda-taslagi", denetle)
        self.v = self.kayit.veri
        self.ciziyor, self.oda, self.izle_t = False, False, -1e9
        self.goz, self.yol, self.son, self.bos = {}, [], None, set()      # bos: sensörün boş gördüğü ya da aracın geçtiği gözler (pist_mimari.py)

    def basla(self, oda):
        """oda: aracın yeri oda haritasında biliniyor mu."""
        self.ciziyor, self.oda, self.goz, self.yol, self.son, self.bos = True, oda, {}, [], None, set()

    def bitir(self):
        if not self.ciziyor:
            return "Önce çizmeye başla"
        n = self.noktalar()
        if len(n) < 10:
            return "Daha yeterince duvar görülmedi, biraz daha sür"
        self.ciziyor, self.v = False, {"nokta": n, "oda": self.oda, "bos": satirlar(self.bos)}
        self.kayit.yaz(self.v)
        self.goz, self.yol, self.bos = {}, [], set()
        return None

    def vazgec(self):
        self.ciziyor, self.goz, self.yol, self.bos = False, {}, [], set()

    def sil(self):
        self.vazgec()
        self.v = None
        for y in self.kayit.yuva:
            y.unlink(missing_ok=True)

    def adim(self, yer, birimler, v):
        """yer: (x, y, yön) ya da None (oda konumu kayboldu: o arada çizilmez)."""
        if not self.ciziyor or yer is None or not 0.03 < abs(v) < EN_HIZLI:
            return
        x, y, th = yer
        if self.son and math.hypot(x - self.son[0], y - self.son[1]) < 0.04:
            return                                           # duran araç aynı yeri doldurmasın
        self.son = (x, y)
        self.yol.append((round(x, 2), round(y, 2)))
        del self.yol[:-600]
        if len(self.bos) < EN_COK_BOS:
            self.bos |= {self._goz(x + f * math.cos(th) - r * math.sin(th), y + f * math.sin(th) + r * math.cos(th)) for f in (0.0, 0.1, 0.2, 0.3) for r in (-0.1, -0.05, 0.0, 0.05, 0.1)}
        for u in birimler:
            a = th + math.radians(u["a"])
            sx, sy = x + u["f"] * math.cos(th) - u["r"] * math.sin(th), y + u["f"] * math.sin(th) + u["r"] * math.cos(th)
            d = u["d"] if u["st"] == "ok" else None
            # Sensörün ekseni boyunca yankıdan önceki yer boştur: gelip geçen birinin ya da yanlış yankının izi silinir
            bos = min(EN_UZAK_M, d if d is not None else EN_UZAK_M if u["st"] == "clear" else 0.0) - 0.15
            for i in range(int(max(0.0, bos) / GOZ_M)):
                k = self._goz(sx + i * GOZ_M * math.cos(a), sy + i * GOZ_M * math.sin(a))
                if len(self.bos) < EN_COK_BOS:
                    self.bos.add(k)
                if k in self.goz:
                    self.goz[k] -= 1
                    if self.goz[k] <= 0:
                        del self.goz[k]
            if d is not None and EN_YAKIN_M < d < EN_UZAK_M:
                k = self._goz(sx + d * math.cos(a), sy + d * math.sin(a))
                if k in self.goz or len(self.goz) < EN_COK:
                    self.goz[k] = min(12, self.goz.get(k, 0) + 1)

    @staticmethod
    def _goz(x, y):
        return round(x / GOZ_M), round(y / GOZ_M)

    def noktalar(self):
        """Görülen gözler. Komşusu olmayan tek vuruş yanlış yankı sayılır."""
        g = self.goz
        return [[a, b] for (a, b), n in g.items()
                if n >= EN_AZ_VURUS or any((a + i, b + j) in g for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j)]

    def ozet(self, now):
        o = {"durum": "ciziyor" if self.ciziyor else "var" if self.v else "bos", "oda": self.oda if self.ciziyor else bool(self.v and self.v["oda"]), "goz": GOZ_M}
        if now - self.izle_t < 3.0:                          # yalnız ekranı açıkken yollanır
            o["nokta"] = (self.noktalar() if self.ciziyor else self.v["nokta"] if self.v else [])[:1500]
            o["yol"] = self.yol[::max(1, len(self.yol) // 150)]
        return o
