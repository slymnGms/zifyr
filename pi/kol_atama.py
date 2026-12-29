# -*- coding: utf-8 -*-
"""Oyun kolu tuş atama (kumanda-ve-ekran.md). Aynı tablo Pi'ye bağlı kolda (evdev) ve telefondaki kolda (tarayıcı) geçerlidir.

Çubuklar ve tetikler (gaz, fren, direksiyon) atanmaz. Kurallar: en az bir tuş her zaman STOP'tur; bir işlev en çok bir tuşta
olur (STOP birden çok tuşta olabilir). Kayıt bozuksa ya da kurala uymuyorsa varsayılan tablo kullanılır."""
import logging

from kalici import Kalici
from profil import Hata

log = logging.getLogger("zifyr")

# kimlik: (ekrandaki ad, tarayıcıdaki sıra (standard mapping), evdev adları)
TUSLAR = {
    "a": ("A ya da ✕", 0, ("BTN_SOUTH",)), "b": ("B ya da ○", 1, ("BTN_EAST",)),
    "x": ("X ya da □", 2, ("BTN_WEST",)), "y": ("Y ya da △", 3, ("BTN_NORTH",)),
    "lb": ("Sol omuz (LB, L1)", 4, ("BTN_TL",)), "rb": ("Sağ omuz (RB, R1)", 5, ("BTN_TR",)),
    "select": ("Select, View", 8, ("BTN_SELECT",)), "start": ("Start, Menu", 9, ("BTN_START",)),
    "l3": ("Sol çubuğa basma (L3)", 10, ("BTN_THUMBL",)), "r3": ("Sağ çubuğa basma (R3)", 11, ("BTN_THUMBR",)),
    "yukari": ("Yön tuşu yukarı", 12, ("BTN_DPAD_UP",)), "asagi": ("Yön tuşu aşağı", 13, ("BTN_DPAD_DOWN",)),
    "sol": ("Yön tuşu sol", 14, ("BTN_DPAD_LEFT",)), "sag": ("Yön tuşu sağ", 15, ("BTN_DPAD_RIGHT",)),
}
# kimlik: (ad, açıklama). Yeni işlev: buraya, kumanda.py KolTus.calistir'a ve surus-kumanda.js ISLEV'e eklenir.
ISLEVLER = {
    "stop": ("STOP", "Motoru kilitler"), "turbo": ("Turbo", "Basılı tuttukça"), "far": ("Far", "Basılı tutunca selektör"), "asistan": ("Asistan", "Aç, kapat"),
    "sabitle": ("Hız sabitle", "Aç, kapat"),
    "park": ("Park", "Park görünümü"), "kamera": ("Kamera", "Aç, ön ile arkayı değiştir"),
    "baslat": ("Başlat", "Araçtaki kolda aynı tuş aracı kapatır da"),
    "mod_ust": ("Üst hız modu", ""), "mod_alt": ("Alt hız modu", ""),
    "karakter_sonraki": ("Sonraki karakter", ""), "karakter_onceki": ("Önceki karakter", ""),
    "sakla": ("Kaydı sakla", "Son saniyeler"), "ses": ("Motor sesi", "Aç, kapat"), "korna": ("Korna", "Basılı tuttukça çalar"), "dortlu": ("Dörtlü", "Aç, kapat"),
    "sinyal_sol": ("Sol sinyal", "Yalnız Gerçek sürüş açıkken"), "sinyal_sag": ("Sağ sinyal", "Yalnız Gerçek sürüş açıkken"), "bos": ("Boş", ""),
}
VARSAYILAN = {"a": "far", "b": "stop", "x": "kamera", "y": "asistan", "lb": "sabitle", "rb": "turbo", "select": "park", "start": "baslat",
              "l3": "bos", "r3": "bos", "yukari": "mod_ust", "asagi": "mod_alt", "sol": "karakter_onceki", "sag": "karakter_sonraki"}
MICROSOFT = 0x045E


def etkin(tablo, gercek):
    """Gerçek sürüşte omuz tuşları sinyaldir; oradaki işler çubuklara basmaya geçer (boşsa). Sürücü sinyali kendisi bir tuşa verdiyse ya da
    omuzda STOP varsa tablo olduğu gibi kalır. Aynısı surus-kumanda.js ve KolKurali.swift'te; eşlik tests/test_gercek_surus.py ve test_kol_kurali.py."""
    if not gercek or {"sinyal_sol", "sinyal_sag"} & set(tablo.values()) or "stop" in (tablo["lb"], tablo["rb"]):
        return tablo
    t = dict(tablo, lb="sinyal_sol", rb="sinyal_sag")
    for omuz, cubuk in (("lb", "l3"), ("rb", "r3")):
        if tablo[cubuk] == "bos":
            t[cubuk] = tablo[omuz]
    return t


def denetle(v):
    if not isinstance(v, dict) or set(v) != set(TUSLAR):
        raise ValueError("tuş listesi eksik ya da fazla")
    dolu = [i for i in v.values() if i not in ("bos", "stop")]
    if any(not isinstance(i, str) or i not in ISLEVLER for i in v.values()):
        raise ValueError("bilinmeyen işlev")
    if "stop" not in v.values():
        raise ValueError("STOP atanmamış")
    if len(dolu) != len(set(dolu)):
        raise ValueError("bir işlev iki tuşta")
    return {k: v[k] for k in TUSLAR}


class KolAtama:
    def __init__(self):
        self.tablo, self.dosya, self.durum = dict(VARSAYILAN), None, "yeni"

    def dosya_ac(self, dizin):
        self.dosya = Kalici(dizin, "kol-atama", denetle)
        self.durum = self.dosya.durum
        if self.dosya.veri:
            self.tablo = self.dosya.veri
        elif self.durum == "bozuk":
            log.error("Kol ataması okunamadı: varsayılan tuşlar kullanılıyor")
        return self.durum

    def _yaz(self, tablo):
        self.tablo = denetle(tablo)                          # kurala uymayan tablo hiçbir yoldan geçerli olmaz
        self.durum = "tamam"
        if self.dosya:
            self.dosya.yaz(self.tablo)

    def ata(self, tus, islev, tasi=False):
        """Dönüş: None (oldu) ya da işlevin şu an bulunduğu tuş (çakışma; tasi=True ile yinelenirse o tuş boş kalır)."""
        if tus not in TUSLAR or islev not in ISLEVLER:
            raise Hata("Bilinmeyen tuş ya da işlev")
        t = dict(self.tablo)
        if t[tus] == islev:
            return None
        if t[tus] == "stop" and list(t.values()).count("stop") == 1:
            raise Hata("STOP boşta kalamaz. Önce STOP’u başka bir tuşa ver, sonra bunu değiştir.")
        eski = None if islev in ("bos", "stop") else next((k for k, i in t.items() if i == islev), None)
        if eski and not tasi:
            return eski
        if eski:
            t[eski] = "bos"
        t[tus] = islev
        self._yaz(t)
        return None

    def varsayilan(self):
        self._yaz(dict(VARSAYILAN))


def evdev_tuslari(dev, e):
    """evdev kodu → tuş kimliği. Linux'un Xbox sürücüsü X'i BTN_NORTH, Y'yi BTN_WEST diye bildirir; orada ikisi yer değiştirir."""
    o = {getattr(e, ad): k for k, (_, _, adlar) in TUSLAR.items() for ad in adlar if hasattr(e, ad)}
    if getattr(getattr(dev, "info", None), "vendor", None) == MICROSOFT:
        o[e.BTN_NORTH], o[e.BTN_WEST] = "x", "y"
    return o
