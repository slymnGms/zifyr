# -*- coding: utf-8 -*-
"""Araç adı: telefonda, davette, videoda ve burun panelinin ekranında görünür (../isik-paketleri.md). Profil dosyası değişmez."""
import re
import unicodedata

EN_UZUN, EKRAN_BAYT, EKRAN_SN = 20, 28, 8.0                  # burun ekranının satırı 28 bayt UTF-8 (ZoneLink.display)
PLAKA = re.compile(r"^\d{2}[\s.-]*[A-ZÇĞİÖŞÜ]{1,3}[\s.-]*\d{2,5}$")


def duzelt(ad):
    """Dönüş: (düzeltilmiş ad, hata cümlesi). Boş ad: profildeki ada dönülür."""
    if not isinstance(ad, str):
        return None, "Ad okunamadı"
    ad = "".join(c for c in unicodedata.normalize("NFC", ad) if c.isspace() or unicodedata.category(c)[0] in "LMNPZ")      # simge ve denetim karakteri yok
    ad = re.sub(r"\s+", " ", ad).strip()
    if not ad:
        return "", None
    if len(ad) > EN_UZUN:
        return None, f"Ad en çok {EN_UZUN} karakter olabilir"
    if not any(c.isalpha() for c in ad):
        return None, "Adda en az bir harf olsun"
    if PLAKA.match(ad.replace("i", "İ").upper()):
        return None, "Gerçek plakaya benzeyen ad kullanılmaz, başka bir ad yaz"
    return ad, None


def ekran_satiri(ad):
    """Burun ekranına sığan hâli; harf ortasından kesilmez."""
    return ad.encode("utf-8")[:EKRAN_BAYT].decode("utf-8", "ignore").rstrip()
