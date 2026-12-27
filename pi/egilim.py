# -*- coding: utf-8 -*-
"""Sürüşten sürüşe değişim: soğutma, direksiyon servosu ve lastik ölçerlerinin ortak tabanı. Belge: ../saglik-gecmisi.md.

Hepsi yalnız okur ve kaydeder; gaza, frene, direksiyona, hiçbir ayara değer vermez. Mutlak sayıya değil değişime bakılır: son üç sürüş,
benzer koşuldaki ilk üç sürüşle karşılaştırılır. Yeterli ölçüm yoksa sonuç yoktur; "sağlam" hiçbir yerde denmez."""
import math
import statistics

from kalici import Kalici

GEREK = 3                                                    # karşılaştırmanın iki yanında da en az bu kadar sürüş
EN_COK = 200


def sayi(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def kiyas(surus, deger, benzer=None):
    """surus: eskiden yeniye. deger(s) → sayı | None. benzer(s, sonlar) → koşul benziyor mu (hava, yük).
    Dönüş: {"durum": "az", "kalan"} | {"durum": "kosul"} (benzer koşulda ilk sürüş yok) | {"durum": "var", "ilk", "son", "oran", "fark"}"""
    s = [x for x in surus if deger(x) is not None]
    if len(s) < 2 * GEREK:
        return {"durum": "az", "kalan": 2 * GEREK - len(s)}
    son, eski = s[-GEREK:], s[:-GEREK]
    if benzer:
        eski = [x for x in eski if benzer(x, son)]
    if len(eski) < GEREK:
        return {"durum": "kosul"}
    i, n = (statistics.median(deger(x) for x in k) for k in (eski[:GEREK], son))
    return {"durum": "var", "ilk": round(i, 3), "son": round(n, 3), "oran": round(n / i, 3) if i else None, "fark": round(n - i, 3)}


class Olcer:
    """Alt sınıf: AD, SURUM, olc(now, p), oturum() → sürüşün satırı ya da None, sifirla(), karne(), satir_denetle(s)."""
    AD = "egilim"

    def __init__(self, dizin, saat=lambda: None):
        self.saat, self._guc = saat, None
        self.kayit = Kalici(dizin, self.AD, self._denetle)
        self.d = self.kayit.veri or {"surus": []}
        self.sifirla()

    def _denetle(self, d):
        if not isinstance(d["surus"], list):
            raise ValueError(self.AD)
        for s in d["surus"]:
            if s["saat"] is not None and not sayi(s["saat"]):
                raise ValueError("saat")
            self.satir_denetle(s)
        return {"surus": d["surus"][-EN_COK:]}

    def adim(self, now, p):
        """Pilot döngüsü (50 Hz). Araç kapanınca (ekrandan ya da pil çıkmadan) sürüş biter."""
        g, self._guc = self._guc, p.power.state
        if g not in (None, "off") and self._guc == "off":
            self.surus_bitti()
        if self._guc != "off":
            self.olc(now, p)

    def surus_bitti(self):
        """Dönüş: geçmişe satır eklendi mi."""
        s = self.oturum()
        self.sifirla()
        if s is None:
            return False
        self.d["surus"] = (self.d["surus"] + [{"saat": self.saat(), **s}])[-EN_COK:]
        self.kayit.yaz(self.d)
        return True

    def bastan(self):
        """Parça değişti: eski sürüşler yeni parçayla karşılaştırılmasın."""
        self.d = {"surus": []}
        self.sifirla()
        self.kayit.yaz(self.d)

    def ortak(self):
        return {"surus": len(self.d["surus"]), "kayit": self.kayit.durum, "yazHata": self.kayit.hata is not None}

    def kapat(self):
        self.surus_bitti()
        return self.kayit.kapat()
