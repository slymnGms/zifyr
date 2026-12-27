# -*- coding: utf-8 -*-
"""Müzikli ışık gösterisi: telefon parçayı çalar, araç o parça için hazırlanmış ışık dizisini aynı anda oynatır (../isik-paketleri.md).

Ses telefonda kalır; araca yalnız dizi gelir: olay = [başlangıç ms, süre ms, bölge no, tür, parlaklık %].
Eş zaman: telefon aracın saatini birkaç soruyla ölçer ve "parçanın başı aracın saatiyle şu andaydı" der, iki saniyede bir yineler.
Ses kesilir ya da telefon giderse gösteri söner.

Çakma sınırı iki yerde durur: temizle() diziyi yüklerken süzer; Gosteri oynatırken aracın kendi saatiyle yeniden sayar, saat
sıçrasa ya da gösteri art arda başlatılsa da saniyede üç parlak çakma geçilmez. Uyarı bölgesi (burnun altı) gösteride kullanılmaz."""
import math

from isik_anlam import BEYAZ, KIRMIZI, _kat, _sinir

BOLGE = (("v",), ("hood", "gill"), ("sill",), ("fin",), ("tail",))       # sıra static/gosteri-cekirdek.js ile aynı
RENK = (BEYAZ, BEYAZ, KIRMIZI, KIRMIZI, KIRMIZI)             # önde beyaz, arkada kırmızı: gösteride de aracın yönü belli
TIP = ("vur", "sabit", "akis", "nefes")
EN_COK, EN_UZUN = 5000, 600_000
EN_KISA, ARA, BIRLIK = 120, 360, 80                          # ms: en kısa olay, iki çakma arası, bu kadar yakın başlayanlar tek çakma
TABAN = 0.05                                                 # olay yokken kalan ışık
SESSIZ_S, GECIS_S = 5.0, 0.5
KAYMA, SICRAMA, HIZ = 0.025, 0.4, 0.1                        # saat farkı: altı yok sayılır, üstü atlanır, arası %10 hızla kapatılır


def _tam(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def temizle(dizi):
    """Dönüş: (olaylar, süre ms, atılan olay sayısı) ya da ValueError."""
    if not isinstance(dizi, dict) or not _tam(dizi.get("sure")) or not 1000 <= dizi["sure"] <= EN_UZUN or not isinstance(dizi.get("olay"), list):
        raise ValueError("dizi")
    ham = []
    for x in dizi["olay"][:EN_COK]:
        if not (isinstance(x, list) and len(x) == 5 and all(_tam(x[i]) for i in (0, 1, 2, 4)) and x[2] in range(len(BOLGE)) and x[3] in TIP):
            raise ValueError("olay")
        if 0 <= x[0] < dizi["sure"] and x[1] >= EN_KISA:
            ham.append((int(x[0]), int(min(x[1], 10_000)), int(x[2]), x[3], _sinir(x[4] / 100, 0.1, 1.0)))
    out, biter, grup = [], [0] * len(BOLGE), -10_000
    for x in sorted(ham):
        if x[0] < biter[x[2]] or BIRLIK < x[0] - grup < ARA:
            continue
        if x[0] - grup >= ARA:
            grup = x[0]
        biter[x[2]] = x[0] + x[1]
        out.append(x)
    return out, int(dizi["sure"]), len(dizi["olay"]) - len(out)


def duzey(tip, x, sure, yer):
    """Olayın bir pikseldeki parlaklığı 0…1. x: olay içindeki ms; yer: pikselin bölge içindeki yeri 0…1."""
    k = x / sure
    if tip == "vur":
        return min(1.0, x / 20) * (1 - k) ** 2
    if tip == "sabit":
        return min(1.0, x / 60, (sure - x) / min(150, sure / 3))
    if tip == "nefes":
        return math.sin(math.pi * k) ** 2
    d = abs(yer - (k * 1.6 - 0.3)) / 0.3                     # akış: önden arkaya bir kez geçer
    return 0.5 + 0.5 * math.cos(math.pi * d) if d < 1 else 0.0


class Gosteri:
    def __init__(self):
        self.olay, self.sure, self.kim = [], 0, None
        self.acik, self.neden = False, None
        self._bas = self._hedef = self._son = self._t = self._ilk = 0.0
        self._sira, self._etkin, self._grup = 0, {}, -1e9    # _etkin: olay sırası → gösterilsin mi

    def yukle(self, kim, dizi):
        olay, sure, atilan = temizle(dizi)
        self.acik = False
        self.olay, self.sure, self.kim = olay, sure, kim
        return atilan

    def basla(self, kim, bas, now):
        """bas: parçanın 0. saniyesinin aracın saatindeki yeri."""
        if kim != self.kim or not self.olay or not _tam(bas) or not -5 < now - bas < self.sure / 1000:
            return False
        self.acik, self.neden = True, None
        self._bas = self._hedef = bas
        self._son = self._t = self._ilk = now
        self._sira, self._etkin = 0, {}
        return True

    def zaman(self, kim, bas, now):
        if self.acik and kim == self.kim and _tam(bas):
            self._son, self._hedef = now, bas
            if abs(bas - self._bas) > SICRAMA:
                self._bas, self._sira = bas, 0

    def dur(self, neden=None):
        self.acik, self.neden = False, neden

    def adim(self, now, engel):
        if not self.acik:
            return
        dt, self._t = min(0.1, max(0.0, now - self._t)), now
        fark = self._hedef - self._bas
        if abs(fark) > KAYMA:
            self._bas += _sinir(fark, -HIZ * dt, HIZ * dt)
        if engel:
            self.dur(engel)
        elif now - self._son > SESSIZ_S:
            self.dur("telefon bağlantısı kesildi")
        elif (now - self._bas) * 1000 >= self.sure:
            self.dur()

    def _suren(self, now):
        """Şu an süren olaylar. Yeni başlayanın çakma sınırına sığıp sığmadığı bir kez, aracın saatiyle kararlaştırılır."""
        ms = (now - self._bas) * 1000
        while self._sira < len(self.olay) and self.olay[self._sira][0] + 10_000 < ms:
            self._sira += 1
        simdi = {}
        for i in range(self._sira, len(self.olay)):
            x = self.olay[i]
            if x[0] > ms:
                break
            if ms < x[0] + x[1]:
                izin = self._etkin.get(i)
                if izin is None:
                    ara = (now - self._grup) * 1000
                    izin = ara <= BIRLIK + 20 or ara >= ARA - 20         # 50 Hz döngünün bir karelik payı
                    if ara >= ARA - 20:
                        self._grup = now
                simdi[i] = izin
        self._etkin = simdi
        return [(self.olay[i], ms - self.olay[i][0]) for i, izin in simdi.items() if izin]

    def ciz(self, out, px, now, parlak):
        suren = {x[2]: (x, ms) for x, ms in self._suren(now)}
        k, yeni = _sinir((now - self._ilk) / GECIS_S), list(out)
        for n, q in enumerate(px):
            b = next((i for i, z in enumerate(BOLGE) if q[0] in z), None)
            if b is None:
                continue
            g = TABAN
            if b in suren:
                x, ms = suren[b]
                g = max(g, x[4] * duzey(x[3], ms, x[1], abs(q[4]) if q[0] == "tail" else q[3]))
            c = _kat(RENK[b], g * parlak)
            yeni[n] = c if k >= 1 else tuple(o + (y - o) * k for o, y in zip(out[n], c))
        return yeni
