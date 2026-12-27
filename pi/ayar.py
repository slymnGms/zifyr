# -*- coding: utf-8 -*-
"""Zifyr bakım ayarları: ekrandan değiştirilebilen TEK liste. Belge: bakim.md.

Burada olmayan hiçbir şey ekrandan değişmez: hız sınırı, asistan, sürüş kilitleri ve zaman aşımları listede yoktur, yedek dosyasıyla da
gelemez. Her alan sayıdır ve güvenli aralığı vardır. Değişiklik iki adımdır: goster() farkı ve tek kullanımlık onayı verir, uygula()
yalnız o onayla yazar. config.json değişmez; fark veri/ayar.*.json içinde durur, fabrika ayarı bu farkı siler."""
import copy
import math
import secrets
import time

from kalici import Kalici

BIRIM = {"km": ("km", 1, 500, 1), "saat": ("saat", 0.5, 200, 0.5), "cevrim": ("çevrim", 1, 200, 1), "gun": ("gün", 1, 730, 1)}
ONAY_SN, GECMIS = 300, 10
BAKIM = {                                # config.json → bakim bunların üstüne yazar
    "yaklasma": 0.8,                     # aralığın bu kadarı dolunca haber ver
    "isler": [
        {"id": "teker", "ad": "Teker somunları", "nasil": "Dört somunu sık, tekerlerde boşluk var mı bak.", "aralik": {"km": 5, "gun": 30}},
        {"id": "disli", "ad": "Dişli boşluğu", "nasil": "Motor dişlisi ile ana dişli arasında kâğıt kalınlığında boşluk bırak.", "aralik": {"km": 20, "saat": 4}},
        {"id": "filtre", "ad": "Filtre yıkama", "nasil": "Filtre kasetini çıkar, ılık suyla yıka, tam kurumadan takma.", "aralik": {"saat": 5, "gun": 60}},
        {"id": "pil", "ad": "Pil iç direnci", "nasil": "Şarj cihazının ölçümünü üç hücre için yaz, öncekiyle karşılaştır.", "aralik": {"cevrim": 10, "gun": 90}},
        {"id": "vida", "ad": "Vida sıkma", "nasil": "Şasi, motor yatağı ve iskelet vidalarını elle kontrol et.", "aralik": {"km": 15, "saat": 3}},
        {"id": "fren", "ad": "Fren", "nasil": "En yavaş modda düz zeminde durma mesafesini ölç, uzadıysa sürme.", "aralik": {"km": 10, "gun": 60}},
    ]}


class AyarHatasi(ValueError):
    """Kullanıcıya gösterilecek ret."""


def _sayi(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def isleri_oku(cfg):
    """config.json → bakim.isler, denetlenmiş. Bozuk iş atılır (sunucu bakım listesi yüzünden açılmazlık etmesin)."""
    b = {**copy.deepcopy(BAKIM), **{k: v for k, v in (cfg.get("bakim") or {}).items() if not k.startswith("_")}}
    don, yol = cfg.get("donanim") or {}, cfg.get("drive") != "yok"
    olculur = {"km": don.get("teker_hizi", True), "saat": yol, "cevrim": don.get("pil_olcumu", True)}      # sayacı olmayan aralık bu araçta hiç dolmaz
    isler, gorulen = [], set()
    for x in b["isler"] if isinstance(b["isler"], list) else []:
        try:
            ar = {k: float(v) for k, v in x["aralik"].items() if k in BIRIM and _sayi(v) and v > 0}
            if not yol and {"km", "saat"} & set(ar):          # sürüş aşınması: sürülmeyen araçta iş de yok
                continue
            ar = {k: v for k, v in ar.items() if olculur.get(k, True)}
            if x["id"] in gorulen or not str(x["id"]).isidentifier() or not ar:
                continue
        except (KeyError, TypeError, AttributeError):
            continue
        gorulen.add(x["id"])
        isler.append({"id": x["id"], "ad": str(x.get("ad") or x["id"])[:40], "nasil": str(x.get("nasil", ""))[:160], "aralik": ar})
    y = b.get("yaklasma")
    return {**b, "isler": isler, "yaklasma": y if _sayi(y) and 0.3 <= y <= 0.99 else 0.8}


def alan_listesi(cfg, isler, teker):
    """teker: teker çevresi Pi'de mi hesaplanıyor (eski USB kutusunda kutunun kendi yazılımında)."""
    out = []

    def ekle(k, grup, ad, birim, enaz, encok, adim, taban):
        out.append({"k": k, "grup": grup, "ad": ad, "birim": birim, "enaz": enaz, "encok": encok, "adim": adim, "taban": taban})

    if cfg["drive"] == "car":
        r = int(cfg["steer_range_us"])
        ekle("direksiyon.orta", "direksiyon", "Orta", "µs", 1400, 1600, 5, int(cfg["steer_center_us"]))
        # Uçlar yalnız DARALIR: config'deki yoldan ötesi rotu ve servoyu zorlayabilir
        ekle("direksiyon.sol", "direksiyon", "Sol uç", "µs", min(150, r), r, 5, int(cfg.get("steer_left_us") or r))
        ekle("direksiyon.sag", "direksiyon", "Sağ uç", "µs", min(150, r), r, 5, int(cfg.get("steer_right_us") or r))
    if teker:                                                # hız ve durma yolu buna bağlı: config'dekinin ±%10'u
        c = math.pi * cfg["esp32"]["wheel_d_m"] * 1000
        ekle("teker.cevre", "teker", "Teker çevresi", "mm", math.ceil(c * 0.9), math.floor(c * 1.1), 1, round(c))
    if cfg["leds"].get("transport") == "can":
        for u in cfg["sonars"]:                              # + yön engeli uzak gösterir: payı küçük (durma payı 25 cm)
            ekle(f"park.{u['id']}", "park", u["id"], "cm", -5, 2, 0.5, 0)
    if cfg["donanim"]["imu"]:
        ekle("egim.pitch", "egim", "Burun eğimi sıfırı", "°", -10, 10, 0.1, 0)
        ekle("egim.roll", "egim", "Yan yatma sıfırı", "°", -10, 10, 0.1, 0)
    for i in isler:
        for b, v in i["aralik"].items():
            br, lo, hi, ad = BIRIM[b]
            ekle(f"aralik.{i['id']}.{b}", "aralik", i["ad"], br, min(lo, v), max(hi, v), ad, v)
    return out


class Ayarlar:
    """degerler: yalnız config.json'dan farklı olanlar."""

    def __init__(self, cfg, isler, dizin, teker=True, saat=time.monotonic):
        self.cfg, self.isler, self.saat = cfg, isler, saat
        self.liste = alan_listesi(cfg, isler, teker)
        self.alan = {a["k"]: a for a in self.liste}
        self._cap = cfg["esp32"]["wheel_d_m"]                # yuvarlanmamış taban
        self.surum, self.bekleyen, self.kanca = 0, None, lambda: None
        self.kayit = Kalici(dizin, "ayar", self._denetle)
        v = self.kayit.veri or {}
        self.degerler, self.gecmis = v.get("degerler", {}), v.get("gecmis", [])
        self._cfgye()

    def _denetle(self, v):
        """Diskten gelen de aynı süzgeçten geçer. config.json'dan kalkan ya da artık aralık dışında kalan alan atılır."""
        def suz(d):
            out = {}
            for k, x in d.items():
                try:
                    out.update(self.dogrula({k: x}))
                except AyarHatasi:
                    pass
            return out
        return {"degerler": suz(dict(v["degerler"])), "gecmis": [suz(dict(g)) for g in list(v["gecmis"])[-GECMIS:]]}

    def dogrula(self, d):
        """Alan adı, tür ve aralık denetimi. Dönüş: tabandan farklı olanlar, adıma yuvarlanmış."""
        if not isinstance(d, dict):
            raise AyarHatasi("Ayar biçimi yanlış.")
        out = {}
        for k, v in d.items():
            a = self.alan.get(k) if isinstance(k, str) else None
            if a is None:
                raise AyarHatasi(f"Buradan değiştirilemeyen ayar: {str(k)[:40]}")
            if not _sayi(v):
                raise AyarHatasi(f"{a['ad']}: sayı gir.")
            if not a["enaz"] <= v <= a["encok"]:
                raise AyarHatasi(f"{a['ad']}: {_tr(a['enaz'])} ile {_tr(a['encok'])} {a['birim']} arasında olmalı.")
            v = min(a["encok"], max(a["enaz"], round(round(v / a["adim"]) * a["adim"], 3)))
            if v != a["taban"]:
                out[k] = v
        return out

    def deger(self, k):
        return self.degerler.get(k, self.alan[k]["taban"])

    # ---- önce göster, sonra uygula ----
    def _fark(self, yeni):
        g = lambda d, k: d.get(k, self.alan[k]["taban"])     # noqa: E731
        return [{"k": k, "grup": a["grup"], "ad": a["ad"], "birim": a["birim"], "eski": g(self.degerler, k), "yeni": g(yeni, k)}
                for k, a in self.alan.items() if g(self.degerler, k) != g(yeni, k)]

    def goster(self, degisen, hepsi=False):
        """hepsi: verilmeyen alanlar tabana döner (yedekten yükleme, fabrika ayarı)."""
        temiz = self.dogrula(degisen)
        yeni = temiz if hepsi else {**{k: v for k, v in self.degerler.items() if k not in degisen}, **temiz}
        fark = self._fark(yeni)
        if not fark:
            self.bekleyen = None
            raise AyarHatasi("Değişen bir şey yok.")
        self.bekleyen = {"onay": secrets.token_urlsafe(12), "yeni": yeni, "surum": self.surum, "bitis": self.saat() + ONAY_SN}
        return {"onay": self.bekleyen["onay"], "fark": fark}

    def uygula(self, onay):
        b, self.bekleyen = self.bekleyen, None
        if not b or not isinstance(onay, str) or onay != b["onay"] or b["surum"] != self.surum or self.saat() >= b["bitis"]:
            raise AyarHatasi("Ayar bu arada değişti ya da onayın süresi doldu. Farkı yeniden göster.")
        self.gecmis = (self.gecmis + [self.degerler])[-GECMIS:]
        return self._yerlestir(b["yeni"])

    def geri_al(self):
        if not self.gecmis:
            raise AyarHatasi("Geri alınacak ayar yok.")
        *self.gecmis, onceki = self.gecmis
        return self._yerlestir(onceki)

    def _yerlestir(self, yeni):
        fark = self._fark(yeni)
        self.degerler, self.surum, self.bekleyen = yeni, self.surum + 1, None
        self._cfgye()
        self.kanca()
        self.kayit.yaz({"degerler": self.degerler, "gecmis": self.gecmis})
        return fark

    def _cfgye(self):
        """Tek yazma yeri. cfg sözlükleri yerinde değişir: Pilot, CarDrive, ParkArray ve Esp32Link aynı nesneleri okur."""
        c, d = self.cfg, self.deger
        if "direksiyon.orta" in self.alan:
            c["steer_center_us"], c["steer_left_us"], c["steer_right_us"] = d("direksiyon.orta"), d("direksiyon.sol"), d("direksiyon.sag")
        if "teker.cevre" in self.alan:
            c["esp32"]["wheel_d_m"] = self.degerler["teker.cevre"] / 1000 / math.pi if "teker.cevre" in self.degerler else self._cap
        duz = c["park_sensors"].setdefault("duzelt_sensor_m", {})
        for u in c["sonars"]:
            if f"park.{u['id']}" in self.alan:
                duz[u["id"]] = d(f"park.{u['id']}") / 100
        if "egim.pitch" in self.alan:
            c["nav"].setdefault("egim_sifir", {}).update(pitch=d("egim.pitch"), roll=d("egim.roll"))
        for i in self.isler:
            for b in i["aralik"]:
                i["aralik"][b] = d(f"aralik.{i['id']}.{b}")


def _tr(n):
    return f"{n:g}".replace(".", ",").replace("-", "−")


def direksiyon_us(cfg, s, orta=None, sol=None, sag=None):
    """Direksiyon komutu (−1 sol … +1 sağ) → servo darbesi. CarDrive.set ile aynı kural."""
    r = cfg["steer_range_us"]
    yol = (sag or cfg.get("steer_right_us") or r) if s >= 0 else (sol or cfg.get("steer_left_us") or r)
    return (orta or cfg["steer_center_us"]) + (-s if cfg["steer_invert"] else s) * yol


def direksiyon_ters(cfg, us):
    """Darbe → komut. Kaydedilmemiş aday ayarı denerken kullanılır; sonuç ±1'i aşabilir."""
    d = us - cfg["steer_center_us"]
    d = -d if cfg["steer_invert"] else d
    r = cfg["steer_range_us"]
    return d / ((cfg.get("steer_right_us") or r) if d >= 0 else (cfg.get("steer_left_us") or r))
