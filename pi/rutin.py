# -*- coding: utf-8 -*-
"""Hazır rutinler (../erisim.md): birkaç zararsız işi sırayla yapar. "Akşam sürüşü" elle ya da Siri ile, öbür ikisi şarj dolunca ve araç kapanınca.

Rutin gaz veremez, kilidi açamaz, aracı başlatamaz, sınırı yükseltemez: adımlar yalnız RUTIN'deki kapalı listeden seçilir, hepsi komut.py'nin
işidir. Kendiliğinden çalışan iki rutin, sahip adım seçene kadar boştur. Bir adım yapılamazsa öbürleri sürer, nedeni söylenir."""
import time

import komut

RUTIN = {
    "aksam": {"ad": "Akşam sürüşü", "tetik": None, "adim": ("far_ac", "profil", "park_ac"), "ilk": ("far_ac", "park_ac")},
    "sarj": {"ad": "Şarj dolunca", "tetik": "sarj", "adim": ("bul", "pil_goster", "nobet_ac"), "ilk": ()},
    "kapanis": {"ad": "Araç kapanınca", "tetik": "kapanis", "adim": ("kayit_sakla", "far_kapat", "kamp_kapat", "nobet_ac"), "ilk": ()},
}


def denetle(v):
    """Kayıttaki ayar: bilinmeyen rutin ve adım atılır, sıra tablonunkidir."""
    v = v if isinstance(v, dict) else {}
    o = {}
    for k, r in RUTIN.items():
        d = v.get(k) if isinstance(v.get(k), dict) else {}
        sec = d["adim"] if isinstance(d.get("adim"), list) else r["ilk"]
        o[k] = {"adim": [a for a in r["adim"] if a in sec]}
    pr = v["aksam"].get("profil") if isinstance(v.get("aksam"), dict) else None
    o["aksam"]["profil"] = pr if isinstance(pr, str) and len(pr) == 8 else None
    return o


class Rutinler:
    def __init__(self, pilot, ayar=None):
        self.p, self.v = pilot, denetle(ayar)
        self._sarj = self._guc = None

    def _profil(self):
        """Seçilen sürücü profili. Profil daha hızlı bir karakter taşıyorsa eldeki yavaş karakter kalır."""
        p, k = self.p, self.p.karakter
        no = self.v["aksam"]["profil"]
        if no is None:
            return "Önce bir profil seç"
        onceki = k.secili
        r = p.kumanda.isle({"ne": "profil_sec", "id": no})
        if not r["tamam"]:
            return r["metin"]
        if k._ust(k.t[onceki]) < k._ust(k.k):
            k.sec(onceki, time.monotonic())

    def calistir(self, ad):
        """Dönüş: [(adım, yapıldı mı, cümle)] ya da rutin yoksa None."""
        if ad not in RUTIN:
            return None
        o = []
        for a in self.v[ad]["adim"]:
            if a == "profil":
                n = self.p.yok("kumanda", {"ne": "profil_sec"}) or self._profil()
                o.append((a, n is None, n or "Profil seçildi"))
            else:
                o.append((a, *komut.uygula(self.p, a)))
        return o

    def ayarla(self, ad, adim, acik):
        if ad not in RUTIN or adim not in RUTIN[ad]["adim"] or not isinstance(acik, bool):
            return "Ayar kabul edilmedi"
        sec = set(self.v[ad]["adim"]) - {adim} | ({adim} if acik else set())
        self.v[ad]["adim"] = [a for a in RUTIN[ad]["adim"] if a in sec]

    def profil(self, no):
        if no is not None and no not in [x["id"] for x in self.p.kumanda.profil.liste]:
            return "Bu profil artık yok"
        self.v["aksam"]["profil"] = no

    def adim(self):
        """50 Hz. Şarj "sürüyor"dan "doldu"ya, güç "kapanıyor"dan "kapalı"ya geçince bir kez. Dönüş: çalışan rutinin adı ve sonucu ya da None."""
        p = self.p
        sarj, once = (p.charge or {}).get("state"), self._sarj
        guc, guc_once = p.power.state, self._guc
        self._sarj, self._guc = sarj, guc
        for ad, oldu in (("sarj", once == "charging" and sarj in ("full", "limit")), ("kapanis", guc_once == "shut" and guc == "off")):
            if oldu and self.v[ad]["adim"]:
                return ad, self.calistir(ad)
        return None


def ozetle(sonuc):
    """Tek cümlelik sonuç: yapılamayan varsa ilk nedeni."""
    if not sonuc:
        return "Bu rutinde seçili iş yok"
    kotu = [c for _, ok, c in sonuc if not ok]
    return "Rutin tamamlandı" if not kotu else kotu[0]
