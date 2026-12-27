# -*- coding: utf-8 -*-
"""Işıkla ruh hâli: şaşkın (engelde durunca), yorgun (pil azalınca), mutlu (en iyi turda). Selam zaten var (isik_ek.Selam).

Kurallar (../ozellik-katalogu): az sayıda desen, 2 saniyeden kısa, iki ifade arası en az 20 sn, yalnız duran araçta ve hiçbir uyarı
yokken. Uyarı, sürüş ya da kilit gelirse yarıda kesilir."""
from isik_anlam import RUH

ARA_S, DURUS_S = 20.0, 0.6
SASKIN_S, MUTLU_S = 8.0, 120.0                               # neden bu kadar süre içinde ifadeye dönmezse unutulur
YORGUN_YUZDE, YORGUN_ARA_S = 25, 600.0


class Ruh:
    def __init__(self):
        self.ad, self.t = None, 0.0                          # süren ifade ve başlangıcı
        self.son = -1e9
        self.bekleyen = None                                 # (ad, son geçerlilik anı)
        self._yorgun, self._tur, self._surdu = -1e9, None, False

    def iste(self, ad, now, sure):
        self.bekleyen = (ad, now + sure)

    def _nedenler(self, now, p, yuruyor):
        if yuruyor:
            self._surdu = True
            if p._shown in ("brake", "stop"):
                self.iste("saskin", now, SASKIN_S)
        T = p.isaret.tur.turlar if p.isaret and getattr(p.isaret, "tur", None) else None
        if T is not None:
            if self._tur is not None and len(T) > self._tur and len(T) > 1 and T[-1] == min(T):
                self.iste("mutlu", now, MUTLU_S)
            self._tur = len(T)
        pct = p.battery.pct
        if self._surdu and pct is not None and pct <= YORGUN_YUZDE and self.bekleyen is None and now - self._yorgun > YORGUN_ARA_S:
            self._yorgun = now
            self.iste("yorgun", now, MUTLU_S)

    def adim(self, now, p, yuruyor, durdu, engel, acik):
        """durdu: araç ne zamandır duruyor (an) ya da None; engel(): uyarı ya da başka ışık var mı."""
        if self.ad and (now - self.t > RUH[self.ad] or yuruyor or engel()):
            self.ad = None
        self._nedenler(now, p, yuruyor)
        if self.bekleyen and now > self.bekleyen[1]:
            self.bekleyen = None
        if self.bekleyen and acik and self.ad is None and durdu is not None and now - durdu >= DURUS_S and now - self.son >= ARA_S and not engel():
            self.baslat(self.bekleyen[0], now)
            self.bekleyen = None

    def baslat(self, ad, now):
        self.ad, self.t, self.son = ad, now, now
