# -*- coding: utf-8 -*-
"""Rotayı öğret, tekrar etsin (../kendi-surus.md): elle sürülen yol oda haritasının eksenlerinde saklanır, araç onu yavaşça yeniden sürer.

Yer, oda işaretlerinden gelir (oda.py): işaretler sapmayı sıfırladığı için oda öğretilmeden rota öğretilemez. Yalnız ileri gidilen yol
saklanır. Tekrarda asistan zorunludur; ortam değişmişse araç engelde durur, yolu kendisi değiştirmez."""
import math

import kalici
from kip_ortak import Kip, aci, kis

ADIM_M, EN_UZUN_M, EN_KISA_M = 0.05, 60.0, 1.0
KAPALI_M, KAPALI_ACI = 0.5, math.radians(35)                 # sonu başına bu kadar yakınsa turdur
BAS_M, BAS_ACI = 0.35, math.radians(35)                      # tekrar, aracın yanında durduğu yerden başlar
SAPMA_M = 0.35
HATA_M = 0.25                                                # yer bundan belirsizse sürülmez (oda.ozet: 2σ)
BAK_M = 0.45                                                 # izlenen nokta bu kadar ileride


def denetle(v):
    n = [[float(x) for x in q] for q in v["nokta"]]
    if not EN_KISA_M / ADIM_M * 0.5 <= len(n) <= EN_UZUN_M / ADIM_M + 2 or any(len(q) != 3 or not all(math.isfinite(x) for x in q) for q in n):
        raise ValueError("rota geçersiz")
    return {"nokta": n, "tur": v["tur"] is True}


class Rota(Kip):
    kaynak, ad = "rota", "Rota tekrarı"
    HIZ = 0.40

    def __init__(self, cfg, dizi, dizin):
        super().__init__(cfg, dizi)
        self.kayit = kalici.Kalici(dizin, "rota", denetle)
        self.v = self.kayit.veri
        self.ogreniyor, self.iz, self.bozan = False, [], None
        self.i, self.kalan, self.sapma = 0, 0.0, None

    # ---- öğretme: araç elle sürülür ----
    def ogret(self):
        y = self.a.yer()
        if y is None or y[3] > HATA_M:
            return "Aracın yeri bilinmiyor, bir oda işaretine yaklaş"
        if abs(self.a.p.v) > 0.05:
            return "Önce aracı durdur"
        self.ogreniyor, self.iz, self.bozan = True, [[round(q, 3) for q in y[:3]]], None
        return None

    def izle(self):
        """Her turda: öğretirken yolu toplar."""
        if not self.ogreniyor:
            return
        y = self.a.yer()
        if y is None:
            self.ogreniyor, self.bozan = False, "Öğretme durdu: aracın yeri kayboldu, işaretlerin arasını kısalt"
        elif not self.a.p.esc_fwd and self.a.p.v < -0.05:
            self.ogreniyor, self.bozan = False, "Öğretme durdu: rota yalnız ileri sürülür"
        elif math.hypot(y[0] - self.iz[-1][0], y[1] - self.iz[-1][1]) >= ADIM_M:
            self.iz.append([round(q, 3) for q in y[:3]])
            if len(self.iz) * ADIM_M >= EN_UZUN_M:
                self.bitir()

    def bitir(self):
        if not self.ogreniyor:
            return self.bozan or "Önce öğretmeye başla"
        if len(self.iz) * ADIM_M < EN_KISA_M:
            return "Rota çok kısa, biraz daha sür"
        n = self._yumusat(self.iz)
        a, b = n[0], n[-1]
        self.v = {"nokta": n, "tur": math.dist(a[:2], b[:2]) < KAPALI_M and abs(aci(a[2] - b[2])) < KAPALI_ACI and len(n) * ADIM_M > 3.0}
        self.ogreniyor, self.iz = False, []
        self.kayit.yaz(self.v)
        return None

    @staticmethod
    def _yumusat(iz):
        """İşaret düzeltmesi yeri birkaç santim sıçratır: komşu beş noktanın ortalaması."""
        o = []
        for i in range(len(iz)):
            w = min(2, i, len(iz) - 1 - i)
            q = iz[i - w:i + w + 1]
            o.append([round(sum(p[0] for p in q) / len(q), 3), round(sum(p[1] for p in q) / len(q), 3), iz[i][2]])
        return o

    def vazgec(self):
        self.ogreniyor, self.iz, self.bozan = False, [], None

    def sil(self):
        self.kapat("Rota silindi")
        self.vazgec()
        self.v = None
        for y in self.kayit.yuva:
            y.unlink(missing_ok=True)

    # ---- tekrar ----
    def _yakin(self, y, aralik):
        """(uzaklık, sıra): aralıktaki en yakın, aynı yöne bakan nokta."""
        n = self.v["nokta"]
        en = (9.9, None)
        for i in aralik:
            a, b, th = n[i % len(n)]
            if abs(aci(th - y[2])) < math.radians(60):
                en = min(en, (math.hypot(a - y[0], b - y[1]), i))
        return en

    def engel(self, now, p):
        if not self.v:
            return "Önce bir rota öğret"
        if self.ogreniyor:
            return "Önce öğretmeyi bitir"
        y = self.a.yer()
        d, i = self._yakin(y, range(len(self.v["nokta"])))
        if i is None or d > BAS_M or abs(aci(self.v["nokta"][i][2] - y[2])) > BAS_ACI:
            return "Araç rotanın üstünde değil, rotaya koyup yönüne çevir"
        if not self.v["tur"] and (len(self.v["nokta"]) - 1 - i) * ADIM_M < 0.5:
            return "Rotanın sonundasın, başına dön"
        return None

    def ozel(self, now, p):
        y = self.a.yer()
        if y is None or y[3] > HATA_M:
            return "Aracın yeri belirsiz, bir oda işaretine yaklaş"
        return None

    def ac(self, now):
        super().ac(now)
        self.i = self._yakin(self.a.yer(), range(len(self.v["nokta"])))[1]
        n = len(self.v["nokta"])
        self.son = self.i + n if self.v["tur"] else n - 1    # tur: bir kez dolaşır, başladığı yerde durur
        self.s, self.toplam = 0.0, (self.son - self.i) * ADIM_M

    def sur(self, now, dt, v, engel):
        if engel:
            return self.kapat("Önde engel var")
        y, n = self.a.yer(), self.v["nokta"]
        d, i = self._yakin(y, range(self.i, min(self.son, self.i + 12) + 1))
        if i is None or d > SAPMA_M:
            return self.kapat("Araç rotadan saptı")
        self.i, self.sapma = i, d
        self.kalan = (self.son - i) * ADIM_M
        if self.kalan <= 0.03 + v * 0.05 + v * v / (2 * self.a.p.pa.a["coast_mps2"]):
            return self.kapat("Rota bitti", tamam=True)
        # İleride bir noktaya giden yay (pure pursuit); sona yaklaşınca nokta son yönde uzatılır
        j = min(self.son, i + int(BAK_M / ADIM_M))
        a, b, th = n[j % len(n)]
        ek = BAK_M - (j - i) * ADIM_M
        a, b = a + ek * math.cos(th), b + ek * math.sin(th)
        dx, dy = a - y[0], b - y[1]
        f, r = dx * math.cos(y[2]) + dy * math.sin(y[2]), -dx * math.sin(y[2]) + dy * math.cos(y[2])
        ist = math.atan(self.L * 2 * r / max(0.04, f * f + r * r)) / self.maks
        self.s += kis(kis(ist, -1.0, 1.0) - self.s, -4.0 * dt, 4.0 * dt)
        if self.a.yasak_yol(self.s, 1, 0.3) < 0.3:
            return self.kapat("Yasak bölgenin önünde durdu")
        return min(self.HIZ, max(0.18, math.sqrt(0.5 * self.kalan))), self.s

    def ozet(self, now, engel):
        o = {**super().ozet(now, engel), "ogreniyor": self.ogreniyor, "bozan": self.bozan, "var": bool(self.v), "tur": bool(self.v and self.v["tur"]),
             "boy": round(len(self.iz if self.ogreniyor else self.v["nokta"] if self.v else []) * ADIM_M, 1)}
        if self.acik:
            o.update(kalan=round(self.kalan, 1), toplam=round(self.toplam, 1), sapma=None if self.sapma is None else round(self.sapma, 2))
        return o

    def cizim(self):
        n = self.iz if self.ogreniyor else self.v["nokta"] if self.v else []
        return [[round(q[0], 2), round(q[1], 2)] for q in n[::max(1, len(n) // 150)]]
