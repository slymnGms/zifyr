# -*- coding: utf-8 -*-
"""Sürücüye göre denge (../surus-dinamigi.md § 5): yarışta sürücü başına daha düşük hız tavanı ya da geç kalkış.

Yarış: araçtaki tur oturumu ya da kalkış ışığı. Zifyr Yarış'ta payı ve bekletmeyi yarış sunucusu verir (yaris/sunucu/etkinlik.py), burası
karışmaz: iki ceza üst üste binmesin. Değerler profilin içinde değil ayrı dosyadadır (profil.py kuralı: güvenlik değeri profile yazılmaz) ve
yalnız aşağı iner. Yarış başlayınca donar: ne ayar ne profil değişikliği süren yarışı etkiler. Ekranda açıkça yazar."""
import re

from viraj import Kademe

TAVAN = (1.0, 0.9, 0.8, 0.7, 0.6, 0.5)
GECIKME = (0, 1, 2, 3, 5)                                    # sn
YOK = {"tavan": 1.0, "gecikme": 0}


class Denge:
    ad, oz = "denge", "surucu_dengesi"

    def __init__(self, d):
        self.d, self.ayar, self.donuk, self.k = d, {}, None, Kademe()

    def ayarla(self, a):
        """a: saklanan bütün tablo {profil: {"tavan", "gecikme"}} ya da tek değişiklik {"kim", "tavan", "gecikme"}."""
        yeni = {**self.ayar, a["kim"]: a} if "kim" in a else a
        if self.donuk is not None or self.yaris():
            return "Yarış sürerken değişmez"
        if len(yeni) > 40:
            return "Ayar kabul edilmedi"
        t = {}
        for kim, x in yeni.items():
            if not isinstance(kim, str) or not re.fullmatch(r"[0-9a-f]{8}", kim) or not isinstance(x, dict):
                return "Ayar kabul edilmedi"
            tv, g = x.get("tavan", 1.0), x.get("gecikme", 0)
            if isinstance(tv, bool) or isinstance(g, bool) or tv not in TAVAN or g not in GECIKME:
                return "Ayar kabul edilmedi"
            if (tv, g) != (1.0, 0):
                t[kim] = {"tavan": float(tv), "gecikme": int(g)}
        self.ayar = t

    def yaris(self):
        m = self.d.p.isaret
        return bool(m and (m.tur.acik or m.ek.kalkis.acik))

    def gecerli(self):
        """Şu an kim için ne geçerli: yarışta donmuş değer, değilse seçili profilinki."""
        if self.donuk is not None:
            return self.donuk
        pr = self.d.p.kumanda.profil
        ad = next((q["ad"] for q in pr.liste if q["id"] == pr.aktif), None)
        return {"kim": pr.aktif, "ad": ad, **YOK, **(self.ayar.get(pr.aktif) or {})}

    def adim(self, p, now, dt):
        if self.yaris():
            self.donuk = self.donuk or self.gecerli()
        elif self.donuk is not None and now >= self._bekle_son():      # kalkış bitti: geç kalkış süresi dolmadan çözülmez
            self.donuk = None

    def _bekle_son(self):
        """Geç kalkışın bittiği an; kalkış ışığı sönmemişse −sonsuz."""
        m = self.d.p.isaret
        k = m.ek.kalkis if m else None
        if k is None or k.durum not in ("sondu", "bitti") or self.donuk is None:
            return float("-inf")
        return k.sonme + self.donuk["gecikme"]

    def bekleme(self, now):
        return max(0.0, self._bekle_son() - now)

    def gaz(self, out, p, now, dt):
        g = self.donuk
        if out <= 0.02:
            self.k.birak()
            return out
        if g and self.bekleme(now) > 0:
            self.k.birak()
            return 0.0
        ust = g["tavan"] * p.cfg["modes"][p.mode_i]["limit"] if g and g["tavan"] < 1.0 else 1.0
        return self.k.gaz(out, ust, p.out_t, dt)             # yarış gaz basılıyken biterse tavan bir anda açılmaz

    def ozet(self, now):
        g = self.gecerli()
        return {"yaris": self.donuk is not None, "kim": g["kim"], "ad": g["ad"], "tavan": g["tavan"], "gecikme": g["gecikme"], "bekle": round(self.bekleme(now), 1)}

    def detay(self, now):
        return {"kisiler": [{"id": q["id"], "ad": q["ad"], **YOK, **(self.ayar.get(q["id"]) or {})} for q in self.d.p.kumanda.profil.liste]}
