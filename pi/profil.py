# -*- coding: utf-8 -*-
"""Sürücü profilleri ve kumanda hassasiyeti (kumanda-ve-ekran.md).

Profil yalnız TERCİH taşır (ALANLAR). Hız modu, asistan, tavan, kilit, ilk deneme gibi güvenlik değerleri profile yazılamaz;
bilinmeyen alan reddedilir. Hassasiyet komutu yalnız küçültür: üs 1'in altına inemez, tam basılan kol tam kalır.
Araç hareket ederken ya da kumanda basılıyken profil ve hassasiyet değişmez (kumanda.py hareketsiz)."""
import logging
import re
import secrets
import unicodedata

from kalici import Kalici
from karakter import KARAKTERLER

log = logging.getLogger("zifyr")

HASSASIYET = {"yumusak": 1.8, "orta": 1.35, "tam": 1.0}      # |kol|^üs; tam: profil eklenmeden önceki davranış
EN_COK, AD_UZUN = 6, 24


def _secenek(*izinli):
    def f(x):
        if type(x) is not type(izinli[0]) or x not in izinli:
            raise ValueError(f"geçersiz değer {x!r}")
        return x
    return f


def _duzen(x):
    """Kumandaların yeri telefonda çizilir (surus-duzen.js); araç yalnız adını saklar, tanımayan panel yok sayar."""
    if not isinstance(x, str) or not re.fullmatch(r"[a-z]{2,12}", x):
        raise ValueError("geçersiz düzen")
    return x


# Yeni bir tercih eklemek: buraya denetimini, Kumanda.simdi / Kumanda.uygula'ya okunup yazıldığı yeri ekle.
ALANLAR = {"karakter": _secenek(*KARAKTERLER), "titresim": _secenek(0, 1, 2, 3), "gaz": _secenek(*HASSASIYET),
           "dir": _secenek(*HASSASIYET), "duzen": _duzen, "selam": _secenek(True, False)}
SART = ("karakter", "titresim", "gaz", "dir")


class Hata(Exception):
    """Ekranda gösterilecek ret."""


def ayar_denetle(d):
    if not isinstance(d, dict) or not set(SART) <= set(d):
        raise ValueError("eksik profil")
    fazla = set(d) - set(ALANLAR)
    if fazla:
        raise ValueError(f"profilde olamaz: {', '.join(sorted(map(str, fazla)))}")
    return {k: ALANLAR[k](x) for k, x in d.items()}


def ad_denetle(ad):
    if not isinstance(ad, str):
        raise Hata("Profil adını yaz")
    ad = " ".join("".join(c if unicodedata.category(c)[0] != "C" else " " for c in unicodedata.normalize("NFC", ad)).split())
    if not ad:
        raise Hata("Profil adını yaz")
    if len(ad) > AD_UZUN:
        raise Hata(f"Ad en çok {AD_UZUN} harf olabilir")
    return ad


def _esit(ad):
    return ad.replace("I", "ı").replace("İ", "i").casefold()


def denetle(v):
    """Kayıt dosyasının içeriği. Bozuk tek profil atılır, gerisi kalır."""
    liste = []
    for p in v["liste"]:
        try:
            liste.append({"id": _kimlik(p["id"]), "ad": ad_denetle(p["ad"]), "ayar": ayar_denetle(p["ayar"])})
        except (ValueError, KeyError, TypeError, Hata) as exc:
            log.warning("Kayıtlı bir profil okunamadı, atlandı: %s", exc)
    liste = liste[:EN_COK]
    aktif = v.get("aktif")
    return {"gaz": ALANLAR["gaz"](v["gaz"]), "dir": ALANLAR["dir"](v["dir"]), "liste": liste,
            "aktif": aktif if any(p["id"] == aktif for p in liste) else None}


def _kimlik(x):
    if not isinstance(x, str) or not re.fullmatch(r"[0-9a-f]{8}", x):
        raise ValueError("geçersiz kimlik")
    return x


class Profiller:
    def __init__(self):
        self.gaz = self.dir = "tam"
        self.liste, self.aktif, self.silinen = [], None, None
        self.dosya = None

    def dosya_ac(self, dizin):
        self.dosya = Kalici(dizin, "profil", denetle)
        v = self.dosya.veri
        if v:
            self.gaz, self.dir, self.liste, self.aktif = v["gaz"], v["dir"], v["liste"], v["aktif"]
        return self.dosya.durum

    def kaydet(self):
        if self.dosya:
            self.dosya.yaz({"gaz": self.gaz, "dir": self.dir, "liste": self.liste, "aktif": self.aktif})

    def bul(self, kimlik):
        for p in self.liste:
            if p["id"] == kimlik:
                return p
        raise Hata("Bu profil artık yok")

    def _bos_ad(self, ad, haric=None):
        ad = ad_denetle(ad)
        if any(_esit(p["ad"]) == _esit(ad) and p["id"] != haric for p in self.liste):
            raise Hata(f"“{ad}” adında bir profil var")
        return ad

    def ekle(self, ad, ayar):
        ad = self._bos_ad(ad)
        if len(self.liste) >= EN_COK:
            raise Hata(f"En çok {EN_COK} profil olabilir, önce birini sil")
        p = {"id": secrets.token_hex(4), "ad": ad, "ayar": ayar_denetle(ayar)}
        self.liste.append(p)
        self.aktif = p["id"]
        self.kaydet()
        return p

    def guncelle(self, kimlik, ayar):
        self.bul(kimlik)["ayar"] = ayar_denetle(ayar)
        self.aktif = kimlik
        self.kaydet()

    def adlandir(self, kimlik, ad):
        p = self.bul(kimlik)
        p["ad"] = self._bos_ad(ad, kimlik)
        self.kaydet()

    def sil(self, kimlik):
        p = self.bul(kimlik)
        self.silinen = (self.liste.index(p), p, self.aktif == kimlik)
        self.liste.remove(p)
        if self.aktif == kimlik:
            self.aktif = None
        self.kaydet()
        return p["ad"]

    def geri_al(self):
        if not self.silinen or len(self.liste) >= EN_COK:
            raise Hata("Geri alınacak profil yok")
        yer, p, aktifti = self.silinen
        p["ad"] = self._bos_ad(p["ad"])
        self.liste.insert(yer, p)
        self.aktif = p["id"] if aktifti and self.aktif is None else self.aktif
        self.silinen = None
        self.kaydet()

    # ---- sürüş ----
    def girdi(self, t, s, ileri_fren):
        """Sürücü komutunun eğrisi. ileri_fren: ileri giderken eksi gaz frendir, olduğu gibi geçer. Dönüş hiç büyümez."""
        g, d = HASSASIYET[self.gaz], HASSASIYET[self.dir]
        if g > 1.0 and not (t < 0 and ileri_fren):
            t = (1 if t >= 0 else -1) * abs(t) ** g
        if d > 1.0:
            s = (1 if s >= 0 else -1) * abs(s) ** d
        return t, s
