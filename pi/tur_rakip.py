# -*- coding: utf-8 -*-
"""Zaman kaydırmalı yarış, tek araçta (../yaris/zaman-kaydirmali-yaris.md): kayıtlı bir tur rakip olur. Araç yerini haritada bilmez;
ekranda yalnız "ne kadar öndesin" vardır. Yol tekerden, turun başı 10 numaralı levhadan gelir. Aracı hiç etkilemez.

Paylaşılan dosyada konum, tarih ve kimlik yoktur (yaris/sunucu/kayitli_tur.py). Rakibi yalnız araç sahibi seçer ya da yükler."""
from yaris import kayitli_tur as kt

BOY_FARKI = 0.12                                             # tur boyu bundan çok ayrıysa başka bir pisttir


def paketle(ad, T):
    """tur_kiyas.Kayit.ornekle çıktısı → paylaşılacak kayıt."""
    n = len(T["an"]) - 1
    adim = n // kt.NOKTA
    return kt.kur(ad, [(i / n, z) for i, z in enumerate(T["an"])], T["yol_m"], T["iz"][::adim] if T.get("iz") else None)


class Rakip:
    ad = "rakip"

    def __init__(self, pilot, yer, ayar=None, saat=None):
        self.p, self.yer, self.saat, self.kayit = pilot, yer, saat, None
        if ayar and ayar.get("kayit"):
            self.kayit = kt.temizle(ayar["kayit"])
        self._sifirla()

    def _sifirla(self):
        self.bas, self.D0, self.boy, self.son, self.baska = None, 0.0, None, None, False

    def sec(self, kayit):
        try:
            self.kayit = None if kayit is None else kt.temizle(kayit)
        except kt.Bozuk as h:
            return str(h)
        self._sifirla()

    def adim(self, now, dt):
        t = self.p.isaret.tur
        if not self.kayit or not t.acik or t.bas is None:
            if self.bas is not None:
                self._sifirla()
            return
        if t.bas != self.bas:                                # yeni tur: çizginin geçildiği andaki yol
            D = self.yer.an(t.bas)[0]
            if self.bas is not None and t.turlar:
                boy = D - self.D0
                self.baska = abs(boy - self.kayit["yol_m"]) > BOY_FARKI * self.kayit["yol_m"]
                self.boy, self.son = None if self.baska else boy, None if self.baska else t.turlar[-1] - self.kayit["sure_ms"]
            self.bas, self.D0 = t.bas, D

    def ozet(self, now):
        r = self.kayit
        if not r:
            return None
        o = {"ad": r["ad"], "sure": r["sure_ms"], "yol": r["yol_m"], "son": self.son, "baska": self.baska, "fark": None, "ben": None, "o": None}
        if self.bas is not None and not self.baska and not self.p.isaret.tur.borc:
            d = kt.durum(r, (self.yer.D - self.D0) / (self.boy or r["yol_m"]), now - self.bas)
            o.update(ben=d["ben"], o=d["o"], fark=d["fark_s"])
        return o
