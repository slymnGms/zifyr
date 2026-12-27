# -*- coding: utf-8 -*-
"""Işık paketleri: aracın bütün ışık görünümü tek adla saklanır ve tek dokunuşla gelir (sürüş, karşılama, şarj ışığı).

Paket yalnız görünümü değiştirir. Fren, sinyal, dörtlü, geri ve uyarı ışıkları LightShow'un "acil" yolundadır; paketteki "safety"
her zaman açıktır, kapatılamaz. Paket ışığı uyarıya benzemesin diye denetle_gorunum() rengi ve efekti düzeltir."""
import copy

import arac_adi

EN_COK = 12
SARJ = {"kapali": None, "beyaz": (1.0, 0.9, 0.8), "kirmizi": (1.0, 0.03, 0.01), "yesil": (0.0, 0.8, 0.25)}
_ON, _ARKA = "#fff1e0", "#ff1408"


def _z(fx, color, level=1.0, on=True):
    return {"on": on, "fx": fx, "color": color, "level": level}


# ad: ekranda görünür; leds: LED_PRESETS adı ya da {bölge: ayar}
HAZIR = [
    {"id": "standart", "ad": "Standart", "alt": "Işıklar sürüşe göre değişir", "bright": 1.0, "leds": "auto", "selam": True, "sarj": "beyaz"},
    {"id": "sade", "ad": "Sade", "alt": "Hepsi sabit ve kısık", "bright": 0.7, "leds": "steady", "selam": False, "sarj": "kapali"},
    {"id": "gece", "ad": "Gece", "alt": "Yerde beyaz, arkada kısık kırmızı", "bright": 0.6, "selam": True, "sarj": "beyaz", "leds": {
        "v": _z("auto", _ON), "intake": _z("auto", "#ff6000"), "hood": _z("solid", _ON, 0.2), "gill": _z("solid", _ON, 0.3),
        "sill": _z("solid", _ON, 0.7), "fin": _z("solid", _ARKA, 0.3), "tail": _z("auto", _ARKA)}},
    {"id": "kor", "ad": "Kor", "alt": "Yanlarda yavaş kırmızı nefes", "bright": 0.8, "selam": True, "sarj": "kirmizi", "leds": {
        "v": _z("auto", _ON), "intake": _z("auto", "#ff6000"), "hood": _z("breath", _ARKA, 0.5), "gill": _z("breath", _ARKA, 0.5),
        "sill": _z("breath", _ARKA, 0.9), "fin": _z("breath", _ARKA, 0.9), "tail": _z("auto", _ARKA)}},
    {"id": "kuyruk", "ad": "Kuyruk", "alt": "Önde parlak beyaz, arkada tek kırmızı çizgi", "bright": 1.0, "selam": True, "sarj": "beyaz", "leds": {
        "v": _z("auto", "#ffffff"), "intake": _z("auto", "#ff6000"), "hood": _z("solid", "#ffffff", 0.5), "gill": _z("solid", _ON, 0.0, False),
        "sill": _z("solid", _ON, 0.0, False), "fin": _z("solid", _ARKA, 0.0, False), "tail": _z("auto", _ARKA)}},
    {"id": "gizli", "ad": "Gizli", "alt": "Yalnız arka bant, kısık", "bright": 0.5, "leds": "stealth", "selam": False, "sarj": "kapali"},
]


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def denetle_gorunum(u, sabit):
    """u: sanitize_led_user'dan geçmiş ayar. sabit: varsayılan renkler. Dönüş: (düzeltilmiş ayar, düzeltildi mi).
    Önde beyaza, arkada kırmızıya yakın renk kalır: aracın yönü ve freni gece de belli olsun. Çakan efekt dörtlüye benzer, nefese döner.
    Mavi ile kırmızı birlikte akmaz: resmî araç ışığını andırmasın."""
    u = copy.deepcopy(u)
    once = copy.deepcopy(u)
    u.update(power=True, safety=True, px={})
    z = u["zones"]
    r, g, b = _rgb(z["v"]["color"])
    if min(r, g, b) < 0.5 * max(r, g, b, 0.01):
        z["v"]["color"] = sabit["v"]
    r, g, b = _rgb(z["tail"]["color"])
    if r < 0.5 or g > 0.35 * r or b > 0.35 * r:
        z["tail"]["color"] = sabit["tail"]
    z["intake"]["color"] = sabit["intake"]                   # uyarı bölgesi
    mavi = any(q["on"] and _rgb(q["color"])[2] > 0.5 and _rgb(q["color"])[0] < 0.4 for q in z.values())
    for q in z.values():
        if q["fx"] in ("blink", "cycle") or mavi and q["fx"] in ("chase", "scan"):
            q["fx"] = "breath"
    return u, any(u[k] != once[k] for k in ("safety", "zones", "px"))


class Paketler:
    def __init__(self, sanitize, hazir_leds, varsayilan):
        """sanitize(d): sanitize_led_user; hazir_leds: LED_PRESETS; varsayilan: bölge renkleri."""
        self.sanitize, self.renk = sanitize, varsayilan
        self.hazir = []
        for h in HAZIR:
            zones = hazir_leds[h["leds"]]["zones"] if isinstance(h["leds"], str) else h["leds"]
            preset = h["leds"] if isinstance(h["leds"], str) else "custom"
            u, _ = denetle_gorunum(sanitize({"zones": zones, "bright": h["bright"], "preset": preset}), varsayilan)
            self.hazir.append({**h, "leds": u})

    def denetle(self, L):
        """Diskten okunan kendi paketleri; bozuk satır atılır."""
        out = []
        for x in L if isinstance(L, list) else []:
            if isinstance(x, dict) and isinstance(x.get("id"), str) and x.get("sarj") in SARJ and arac_adi.duzelt(x.get("ad"))[0]:
                u, _ = denetle_gorunum(self.sanitize(x.get("leds")), self.renk)
                out.append({"id": x["id"], "ad": arac_adi.duzelt(x["ad"])[0], "leds": u, "selam": x.get("selam") is True, "sarj": x["sarj"]})
        return out[:EN_COK]

    def bul(self, kendi, kimlik):
        return next((x for x in self.hazir + kendi if x["id"] == kimlik), None)

    @staticmethod
    def ayni(u, paket):
        """Şu anki görünüm bu paketin mi (telefondan sonradan değiştirildiyse değil)?"""
        return all(u[k] == paket["leds"][k] for k in ("zones", "bright", "safety", "px"))

    def yeni(self, kendi, ad, user, selam, sarj):
        """Şu anki görünümden yeni paket. Dönüş: (paket, düzeltildi mi, hata)."""
        ad, hata = arac_adi.duzelt(ad)
        if hata:
            return None, False, hata
        if not ad:
            return None, False, "Pakete bir ad ver"
        if any(x["ad"].casefold() == ad.casefold() for x in self.hazir + kendi):
            return None, False, "Bu adda bir paket var"
        if len(kendi) >= EN_COK:
            return None, False, f"En çok {EN_COK} paket saklanır, önce birini sil"
        no = 1 + max((int(x["id"][1:]) for x in kendi if x["id"][1:].isdigit()), default=0)
        u, duzeltildi = denetle_gorunum(user, self.renk)
        u["preset"] = "custom"
        return {"id": f"k{no}", "ad": ad, "leds": u, "selam": bool(selam), "sarj": sarj if sarj in SARJ else "kapali"}, duzeltildi, None
