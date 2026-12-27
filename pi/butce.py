# -*- coding: utf-8 -*-
"""Sanal enerji bütçesi (../surus-dinamigi.md § 4): tur başına sınırlı güçlü gaz hakkı. Oyundur, gerçek pille ilgisi yoktur.

Bir alt hız modunun sınırını aşan gaz haktan yer; yumuşak gaz ve gaz kesip yavaşlama hakkı doldurur. Hak bitince tavan bir kademe
iner. Yalnız kısar. Hız ölçülmüyorken harcama sürer ama dolum durur: ölçülmeyen hareket ödül getirmez."""
from viraj import Kademe

HAK = {"kapali": 0, "az": 8, "orta": 15, "cok": 25}           # sn: bir alt modun üstünde tam gaz
EN_ALT = 0.75                                                # en düşük modun bir altı yoktur: sınırının bu kadarı
DOLUM, DOLUM_BOS = 0.2, 0.4                                  # sn başına dolan hak: yumuşak gazda, gaz kesikken
YUR_MPS = 0.5                                                # duran araç dolmaz
AC = 0.2                                                     # biten hak bu oranda dolunca kademe geri açılır: sınırda titremesin


class Butce:
    ad, oz = "butce", "enerji_butcesi"

    def __init__(self, d):
        self.d, self.k, self.ayar = d, Kademe(), {"hak": "kapali"}
        self.kalan, self.bitti, self.tur = 0.0, False, None

    def ayarla(self, a):
        if a.get("hak") not in HAK:
            return "Ayar kabul edilmedi"
        self.ayar = {"hak": a["hak"]}
        self.doldur()

    def doldur(self):
        self.kalan, self.bitti = float(HAK[self.ayar["hak"]]), False

    @staticmethod
    def kademe(p):
        """(seçili modun sınırı, bir alt kademe)"""
        m = p.cfg["modes"]
        ust = m[p.mode_i]["limit"]
        return ust, m[p.mode_i - 1]["limit"] if p.mode_i else ust * EN_ALT

    def gaz(self, out, p, now, dt):
        hak = HAK[self.ayar["hak"]]
        if not hak:
            self.k.birak()
            return out
        no = self.d.tur_no()
        if no != self.tur:
            if no is not None:                               # yeni tur, yeni hak
                self.doldur()
            self.tur = no
        ust, alt = self.kademe(p)
        x = out if out > 0.02 else 0.0
        if x > alt and not self.bitti:
            self.kalan -= (x - alt) / max(0.01, ust - alt) * dt
            if self.kalan <= 0:
                self.kalan, self.bitti = 0.0, True
        elif x <= alt + 0.005 and p.v > YUR_MPS and self.d.guvenilir():
            self.kalan = min(hak, self.kalan + (DOLUM if x else DOLUM_BOS) * dt)
            self.bitti = self.bitti and self.kalan < AC * hak
        if not x:
            self.k.birak()
            return out
        return self.k.gaz(out, alt if self.bitti else 1.0, p.out_t, dt)

    def ozet(self, now):
        hak = HAK[self.ayar["hak"]]
        return {**self.ayar, "sn": hak, "oran": round(self.kalan / hak, 2) if hak else None, "bitti": self.bitti, "tur": self.tur is not None}
