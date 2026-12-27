# -*- coding: utf-8 -*-
"""Müziği dinleyen ışık (../arac-sesi.md): telefonun mikrofonu ortamdaki müziği dinler, duran aracın ışıkları vuruşa göre oynar.

Araca ses gelmez: telefon saniyede en çok 20 kez üç düzey (bas, orta, tiz: 0…100) ve "vuruş oldu" bilgisini yollar.
Çakma sınırı araçtadır: parlak vuruşlar arasında en az ARA_S vardır (saniyede üçten az), düzeyler ise yavaş değişir. Uyarı bölgesi
(burnun altı) kullanılmaz. Yalnız duran araçta çalışır; ne zaman duracağına isik_merkez.py karar verir."""
import math

from isik_anlam import _kat, _sinir
from isik_gosteri import BOLGE, RENK, TABAN

ARA_S = 0.36                                                 # iki vuruş çakması arası (isik_gosteri.ARA ile aynı sınır)
SONUM_S = 0.30                                               # vuruşun sönmesi
YAVAS = 0.8                                                  # düzeyler saniyede en çok bu kadar değişir: çakma sayılmaz
SUS_S, GECIS_S = 2.0, 0.5                                    # telefondan haber gelmezse kapanır; yumuşak giriş
ILK_S = 1.0                                                  # açılırken sönen eski ışık da bir çakmadır: ilk vuruş bir saniye bekler
BANT = (1, 2, 0, 1, 0)                                       # BOLGE sırasıyla: hangi bölge hangi düzeyi izler
VURAN = (False, True, True, False, True)                     # vuruşta parlayan bölgeler


class MuzikIsik:
    def __init__(self):
        self.acik, self.kim, self.neden = False, None, None
        self.duzey, self._hedef = [0.0] * 3, [0.0] * 3
        self._vur, self._son, self._t, self._ilk = -1e9, 0.0, 0.0, 0.0

    def ac(self, kim, now):
        self.acik, self.kim, self.neden = True, kim, None
        self.duzey, self._hedef = [0.0] * 3, [0.0] * 3
        self._son = self._t = self._ilk = now                # _vur kalır: kapatıp açmak çakma sınırını sıfırlamasın

    def dur(self, neden=None):
        self.acik, self.neden = False, neden

    def veri(self, kim, v, vur, now):
        """Dönüş: ileti geçerliydi mi."""
        if not self.acik or kim != self.kim or not isinstance(v, list) or len(v) != 3:
            return False
        if any(not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) for x in v):
            return False
        self._hedef, self._son = [_sinir(x / 100) for x in v], now
        if vur is True and now - self._vur >= ARA_S and now - self._ilk >= ILK_S:
            self._vur = now
        return True

    def adim(self, now, engel):
        if not self.acik:
            return
        dt, self._t = min(0.1, max(0.0, now - self._t)), now
        self.duzey = [d + _sinir(h - d, -YAVAS * dt, YAVAS * dt) for d, h in zip(self.duzey, self._hedef)]
        if engel:
            self.dur(engel)
        elif now - self._son > SUS_S:
            self.dur("telefondan haber gelmiyor")

    def ciz(self, out, px, now, parlak):
        k, yeni = _sinir((now - self._ilk) / GECIS_S), list(out)
        x = (now - self._vur) / SONUM_S
        vur = min(1.0, (now - self._vur) / 0.02) * (1 - x) ** 2 if 0 <= x < 1 else 0.0
        for n, q in enumerate(px):
            b = next((i for i, z in enumerate(BOLGE) if q[0] in z), None)
            if b is None:
                continue
            g = max(TABAN, 0.45 * self.duzey[BANT[b]], vur if VURAN[b] else 0.0)
            c = _kat(RENK[b], g * parlak)
            yeni[n] = c if k >= 1 else tuple(o + (y - o) * k for o, y in zip(out[n], c))
        return yeni
