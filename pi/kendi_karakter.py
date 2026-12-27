# -*- coding: utf-8 -*-
"""Kendi karakterini kurma (../surus-dinamigi.md § 12): dört kaydırıcı, adla saklanır.

Hepsi Normal'in üstüne biner ve yalnız yumuşatır: 100 hızlanma ve 100 direksiyon Normal'in kendisidir, daha hızlısı yoktur; en yüksek
hızı değiştirmez. Savrulma düzeltmesi savrulma.py'nin gücünü, bırakma freni birakma.py'nin yavaşlatmasını seçer; ikisinin kendi
koşulları (ölçülmüş fren, çalışan sensör, Hız 1) aynen geçerlidir. Kaygan, Halı ya da Eco seçilince bu karakter kendiliğinden bırakılır."""
import uuid

import profil

ALAN = ("hizlanma", "direksiyon", "savrulma", "birakma")
VARSAYILAN = {"hizlanma": 100, "direksiyon": 100, "savrulma": 0, "birakma": 0}      # Normal
EN_COK = 6
IVME = (1.0, 5.0)                                            # m/sn²: 0 … 99; 100 sınırsız
DIREK = (3.0, 10.0)                                          # tam sapma / sn: 0 … 99; altı kaçış manevrasını geciktirir
BIRAKMA = 2.0                                                # m/sn²: birakma.py "tek" ile aynı üst sınır


def _ara(x, ab):
    return None if x >= 100 else ab[0] + (ab[1] - ab[0]) * x / 100


def denetle(x):
    """Dönüş: temiz karakter ya da ValueError / profil.Hata."""
    o = {"id": profil._kimlik(x["id"]), "ad": profil.ad_denetle(x["ad"])}
    for k in ALAN:
        if type(x[k]) is not int or not 0 <= x[k] <= 100:
            raise ValueError(k)
        o[k] = x[k]
    return o


class KendiKarakter:
    ad, oz = "kendi", "kendi_karakteri"
    EKRAN = {"secili"}

    def __init__(self, d):
        self.d, self.ayar, self.silinen = d, {"secili": None, "liste": []}, None
        self._gaz = self._s = 0.0
        self._s_t = None

    def ayarla(self, a):
        """Kayıttan bütün liste ya da ekrandan {"secili": kimlik | None}."""
        try:
            liste = [denetle(x) for x in a["liste"]][:EN_COK] if "liste" in a else self.ayar["liste"]
        except (KeyError, TypeError, ValueError, profil.Hata):
            return "Ayar kabul edilmedi"
        s = a.get("secili")
        if s is not None and not any(x["id"] == s for x in liste):
            return "Bu karakter artık yok"
        k = self.d.p.karakter
        if s is not None and k.secili != "normal":
            if "liste" in a:                                 # kayıttan okunurken hazır karakter öndedir
                s = None
            else:
                k.sec("normal", self.d.saat())
        self.ayar = {"secili": s, "liste": liste}

    @property
    def simdi(self):
        s = self.ayar["secili"]
        return next((x for x in self.ayar["liste"] if x["id"] == s), None) if s else None

    def emir(self, ne, a):
        if not self.d.p.kumanda.hareketsiz():
            return self.d.DUR
        L = self.ayar["liste"]
        if ne == "kaydet":
            yeni = a.get("id") is None
            try:
                x = denetle({**a, "id": uuid.uuid4().hex[:8] if yeni else a["id"]})
            except profil.Hata as exc:
                return str(exc).replace("Profil adını yaz", "Karaktere bir ad ver")
            except (KeyError, TypeError, ValueError):
                return "Ayar kabul edilmedi"
            if any(y["id"] != x["id"] and profil._esit(y["ad"]) == profil._esit(x["ad"]) for y in L):
                return "Bu adda bir karakter var"
            if yeni and len(L) >= EN_COK:
                return f"En çok {EN_COK} karakter saklanır, önce birini sil"
            if not yeni and not any(y["id"] == x["id"] for y in L):
                return "Bu karakter artık yok"
            n = self.ayarla({"secili": x["id"], "liste": [x if y["id"] == x["id"] else y for y in L] + ([x] if yeni else [])}) if self.d.p.karakter.secili == "normal" else self._normale(x, L, yeni)
        elif ne == "sil":
            x = next((y for y in L if y["id"] == a.get("id")), None)
            if x is None:
                return "Bu karakter artık yok"
            self.silinen = (L.index(x), x)
            n = self.ayarla({"secili": None if self.ayar["secili"] == x["id"] else self.ayar["secili"], "liste": [y for y in L if y is not x]})
        elif ne == "geri":
            if self.silinen is None or len(L) >= EN_COK:
                return "Geri alınacak karakter yok"
            (i, x), self.silinen = self.silinen, None
            n = self.ayarla({"secili": self.ayar["secili"], "liste": L[:i] + [x] + L[i:]})
        else:
            return "İstek anlaşılmadı"
        if not n:
            self.d.sakla()
        return n

    def _normale(self, x, L, yeni):
        self.d.p.karakter.sec("normal", self.d.saat())
        return self.ayarla({"secili": x["id"], "liste": [x if y["id"] == x["id"] else y for y in L] + ([x] if yeni else [])})

    # ---- öbür parçaların sorduğu ----
    def birakma(self):
        """Eklenecek yavaşlatma (m/sn²) ya da None: karakter seçili değil."""
        x = self.simdi
        return None if x is None else BIRAKMA * x["birakma"] / 100

    def savrulma(self):
        x = self.simdi
        return None if x is None else x["savrulma"] / 100

    # ---- sürüş ----
    def adim(self, p, now, dt):
        if self.ayar["secili"] and p.karakter.secili != "normal":      # sürücü hazır bir karaktere geçti
            self.ayar = {**self.ayar, "secili": None}
            self.d.sakla()

    def gaz(self, out, p, now, dt):
        x = self.simdi
        a = _ara(x["hizlanma"], IVME) if x else None
        if a is None or out <= 0.02:
            self._gaz = 0.0
            return out
        self._gaz = min(out, min(self._gaz, max(0.0, p.out_t)) + a / p.cfg["geometry"]["v_full_mps"] * dt)      # asistan kıstıysa oradan sürer
        return self._gaz

    def direksiyon(self, s, p, now, dt):
        """Yalnız açılma yavaşlar; toplama serbest (karakter.py ile aynı kural)."""
        x = self.simdi
        hiz = _ara(x["direksiyon"], DIREK) if x else None
        if hiz is not None and (abs(s) > abs(self._s) or s * self._s < 0):
            bas = self._s if s * self._s > 0 else 0.0
            s = max(bas - hiz * dt, min(bas + hiz * dt, s))
        self._s = s
        return s

    def ozet(self, now):
        x = self.simdi
        return {"secili": self.ayar["secili"], "ad": x and x["ad"]}

    def detay(self, now):
        return {"liste": self.ayar["liste"], "geri": self.silinen is not None, "varsayilan": VARSAYILAN, "en_cok": EN_COK}
