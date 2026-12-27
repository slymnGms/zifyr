# -*- coding: utf-8 -*-
"""Araç kurulumu: yeni aracın profilini yazar, tekerler havadayken yapılan denemeleri yürütür. Belge: araclar/README.md.

Sihirbazın açtığı profilde "kurulum" bölümü vardır. Direksiyon, gaz yönü ve durma sınamaları tamam olmadan Pilot gazı açmaz.
Kayıt yalnız sunucunun kendi gördüğü denemeden sonra yazılır: istemci "tamam" diyemez, ancak sunucunun sorduğu soruyu cevaplar.
Her kayıt o andaki ayarın imzasını taşır; direksiyon, yön, kart ya da motor sürücüsü ayarı değişince ilgili kayıt geçersiz olur.
Bölümü olmayan profiller (Zifyr dahil) bu dosyadan hiç etkilenmez."""
import copy
import json
import logging
import math
import re
import secrets
import time

from arac import AD, ZIFYR
from bakim import Hata
from beyin_bagi import SERIT, hat, kart
from isik_sade import GOREV

log = logging.getLogger("zifyr")
DIREKSIYON = ("orta", "donus", "sol", "sag")
DURMA = ("stop", "telefon", "rst", "usb", "sinyal")
ADIMLAR = (*DIREKSIYON, "yon", *DURMA)
KEZ = {"rst": 2, "usb": 2, "sinyal": 2}                      # ilk-acilis.md § 8: üç zorunlu sınama ikişer kez
UART_SUS_S, UART_SUS_SURE_S = 2.0, 1.5                       # seri hatta kopma sınaması: bu kadar döndükten sonra Pi bu süre susar
GAZ = 0.12                                                   # ilk deneme tavanı; Pilot ayrıca kendi tavanına kırpar
RAMPA_S, DOLU_S = 0.6, 1.0                                   # gaz yavaş açılır; bu kadar dönmeden deneme sayılmaz
SUS_S = 0.5                                                  # telefondan ses kesilince nötr (zifyr.WS_TIMEOUT ile aynı)
SURE_S = {"yon": 8.0, "stop": 15.0}                          # basılı tutmanın üst sınırı
SURE_VARSAYILAN_S = 25.0
HAVADA_S, CEVAP_S = 600.0, 900.0
ADIM_US, DONUS_US, DEGIS_S = 5, 150, 0.12
SINIR = {"orta": (1400, 1600), "sol": (150, 400), "sag": (150, 400)}      # ayar.py ile aynı aralık
ANAHTAR = {"orta": "steer_center_us", "sol": "steer_left_us", "sag": "steer_right_us"}
TETIK = {"yon": "birak", "stop": "stop", "telefon": "sessiz", "rst": "kart", "usb": "kart", "sinyal": "birak"}
OLCEKLER = ("1:5", "1:8", "1:10", "1:12", "1:14", "1:16", "1:18", "1:24")
HARF = str.maketrans("çğıöşüâîûÇĞİIÖŞÜ", "cgiosuaiucgiiosu")

# ölçü: (ekrandaki adı, en az cm, en çok cm)
OLCU = {"aks": ("Aks arası", 5, 100), "genislik": ("Genişlik", 6, 100), "on": ("Ön çıkıntı", 0, 50), "arka": ("Arka çıkıntı", 0, 50),
        "teker": ("Teker çapı", 2, 30)}
BOS_PARCA = {"kamera": True, "on": 0, "arka": 0, "teker": False, "miknatis": 4, "imu": False, "pil": False, "mah": 5000,
             "far": False, "fren": False, "sinyal": False, "geri": False,
             "beyin": False}                                # beyin kartı: ESP32 kablosuz, Pi'nin 40'lı ucunda (bolge/beyin-bagi.md)
LAMBA = ("far", "fren", "sinyal", "geri")                    # isik_sade.py: tek karttan sürülen lambalar
BOS_OLCU = {"aks": 25.7, "genislik": 19.0, "on": 8.8, "arka": 8.5, "teker": 6.5}      # yalnız önizleme: ölçülmeden araca geçilmez


class AlanHatasi(Hata):
    """Form alanına yazılacak hata: {alan: cümle}"""

    def __init__(self, alanlar):
        super().__init__("İşaretli alanları düzelt.", 400)
        self.alanlar = alanlar


# ---------- profil ----------
def kisa_ad(ad):
    """Dosya adı: "Kırmızı Kamyon" → kirmizi-kamyon"""
    return re.sub(r"[^a-z0-9]+", "-", ad.translate(HARF).lower()).strip("-")[:40].strip("-")


def sayi(v, birim):
    """Elle yazılan uzunluk → cm. Virgül, nokta, boşluk ve sonuna yazılan birim kabul edilir. Okunamazsa None."""
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        return None
    m = re.fullmatch(r"([+-]?\d*(?:[.,]\d+)?|\d+[.,])(cm|mm)?", re.sub(r"\s", "", str(v)).lower())
    if not m or not re.search(r"\d", m.group(1)):
        return None
    birim, ham = m.group(2) or birim, m.group(1)
    if birim == "mm" and re.fullmatch(r"\d[.,]\d{3}", ham):  # 1.250 mm: binlik ayırıcı
        ham = re.sub("[.,]", "", ham)
    x = float(ham.replace(",", "."))
    return round(x / 10 if birim == "mm" else x, 3) if math.isfinite(x) else None


def _tr(x):
    return f"{x:g}".replace(".", ",")


def olcu_oku(d, birim, surus):
    """Form → {ad: cm}. surus False: teker çapı sorulmaz."""
    if birim not in ("cm", "mm") or not isinstance(d, dict):
        raise Hata("Birim cm ya da mm olmalı.", 400)
    out, hata, k = {}, {}, 10 if birim == "mm" else 1
    for a, (_, lo, hi) in OLCU.items():
        if a == "teker" and not surus:
            continue
        x = sayi(d.get(a), birim)
        if x is None:
            hata[a] = "Bir sayı yaz, örneğin 25,7."
        elif not lo <= x <= hi:
            hata[a] = f"{_tr(lo * k)} ile {_tr(hi * k)} {birim} arasında olmalı."
            if birim == "cm" and lo <= x / 10 <= hi:
                hata[a] += " Milimetre ölçtüysen üstten mm’yi seç."
            elif birim == "mm" and lo <= x * 10 <= hi:
                hata[a] += " Santimetre ölçtüysen üstten cm’yi seç."
        else:
            out[a] = x
    if "teker" in out and "aks" in out and out["teker"] >= out["aks"]:
        hata["teker"] = "Teker çapı aks arasından küçük olmalı."
    if hata:
        raise AlanHatasi(hata)
    return out


def parca_oku(d, surus):
    """Takılı parçalar. Yalnız bugünkü yazılımın tek kartla okuyabildikleri."""
    p = dict(BOS_PARCA)
    for k, v in (d if isinstance(d, dict) else {}).items():
        if k in p:
            p[k] = v
    if not all(isinstance(p[k], bool) for k in ("kamera", "teker", "imu", "pil", "beyin", *LAMBA)):
        raise Hata("Parça seçimi okunamadı.", 400)
    if any(isinstance(p[k], bool) or not isinstance(p[k], int) or p[k] not in (0, 1, 2) for k in ("on", "arka")):
        raise Hata("Önde ve arkada en çok iki mesafe sensörü olabilir.", 400)
    if not surus:
        if not p["kamera"]:
            raise AlanHatasi({"kamera": "Yalnız kameralı araçta kamera gerekli."})
        return dict(BOS_PARCA)
    if (p["on"] or p["arka"]) and any(p[k] for k in LAMBA):  # isik_sade.denetle ile aynı kural
        raise Hata("Mesafe sensörü ile lamba tek kartta birlikte çalışmaz, ikisi aynı pinleri kullanır. Birini kapat.", 400)
    if p["beyin"] and (p["on"] or p["arka"]):              # beyin_bagi.denetle ile aynı kural
        raise Hata("Beyin kartının yazılımı mesafe sensörü okumaz. Birini kapat.", 400)
    hata = {}
    for a, lo, hi, soz in (("miknatis", 1, 60, "Bir turdaki darbe sayısı 1 ile 60 arasında olmalı."), ("mah", 300, 20000, "Pil kapasitesi 300 ile 20.000 mAh arasında olmalı.")):
        if not p["teker" if a == "miknatis" else "pil"]:
            p[a] = BOS_PARCA[a]
            continue
        x = re.sub(r"\s|(?<=\d)[.,](?=\d{3}$)", "", str(p[a])).replace(",", ".")
        try:
            x = float(x)
        except ValueError:
            x = math.nan
        if not lo <= x <= hi:
            hata[a] = soz
        else:
            p[a] = int(x) if x == int(x) else x
    if hata:
        raise AlanHatasi(hata)
    return p


def _sonar(parca, geo):
    """Sensörler ana kartın PARK0…3 girişlerine sırayla bağlanır: önce öndekiler."""
    out, yan = [], round(geo["body_half_m"] * 0.6, 3)
    for yon, f, a in (("on", geo["front_m"], 0.0), ("arka", -geo["rear_m"], 180.0)):
        n = parca[yon]
        for i in range(n):
            r = 0.0 if n == 1 else (-yan, yan)[i]
            out.append({"id": f"{'O' if yon == 'on' else 'A'}{i + 1}", "zone": "M", "ch": len(out), "f": round(f, 3), "r": r, "a": a})
    return out


def profil(girdi, eski=None):
    """Sihirbaza girilenlerden araç profili. eski: dosyadaki hâli; ölçülen değerler, yönler ve sınama kaydı korunur."""
    eski, surus = eski or {}, girdi["sinif"] == "A"
    p, o = girdi.get("parca") or dict(BOS_PARCA), girdi.get("olcu") or BOS_OLCU
    m = lambda a: o.get(a, BOS_OLCU[a]) / 100                # noqa: E731
    geo = {"wheelbase_m": round(m("aks"), 4), "front_m": round(m("aks") + m("on"), 4), "rear_m": round(m("arka"), 4),
           "half_width_m": round(m("genislik") / 2 + 0.05, 4), "body_half_m": round(m("genislik") / 2, 4), "max_steer_deg": 25, "v_full_mps": 8.0}
    for a in ("max_steer_deg", "v_full_mps"):                # elle ya da --olc ile ölçülmüş olabilir
        geo[a] = (eski.get("geometry") or {}).get(a, geo[a])
    d = {"_not": "Araç kurulumu ekranında yazıldı (README.md). kurulum bölümünü elle değiştirme: durma sınamalarının kaydıdır.",
         "kimlik": {"ad": girdi["ad"], "sinif": girdi["sinif"], "olcek": girdi["olcek"]},
         "donanim": {"kartlar": ["M"] if surus else [], "kamera": {"on": p["kamera"], "arka": False}, "teker_hizi": p["teker"], "imu": p["imu"],
                     "gps": False, "pil_olcumu": p["pil"], "sarj": False, "isik": [k for k in LAMBA if p.get(k)]},
         "drive": "car" if surus else "yok"}
    if surus:
        # Uçlar dardan başlar, direksiyon adımında açılır; steer_range_us açılabilecek en geniş uçtur (ayar.py)
        d.update({"steer_center_us": 1500, "steer_range_us": 400, "steer_left_us": 150, "steer_right_us": 150, "steer_invert": False,
                  "esc_neutral_us": 1500, "esc_range_us": 500, "esc_invert": False, "esc_ac": "elle"})
        d.update({k: eski[k] for k in tuple(d) if k.startswith(("steer_", "esc_")) and k in eski})
        d["esp32"] = {"wheel_d_m": round(m("teker"), 4), "pulses_per_rev": p["miknatis"]}
        can = {k: v for k, v in (eski.get("can") or {}).items() if k != "hat"}
        if p.get("beyin"):
            can["hat"] = "uart"
        if can or "can" in eski:
            d["can"] = can
    d["geometry"], d["sonars"] = geo, _sonar(p, geo) if surus else []
    d.update(camera="auto", rear_camera="")
    if p["pil"]:
        d.update(battery_cells=3, battery_mah=p["mah"], shunt_ohm=eski.get("shunt_ohm", 0.0005))
    if p["kamera"]:
        d["konfor"] = eski.get("konfor") or {"cizgi": {"kalibre": False, "on": {"y": 0.12, "z": 0.10, "egim": 7.0, "fov": 66.0}}}
    if isinstance(eski.get("isik_cikis"), dict) and d["donanim"]["isik"]:     # elle yazılmış pinlerden yalnız takılı lambalarınki kalır
        if c := {k: v for k, v in eski["isik_cikis"].items() if k.startswith("_") or any(k in GOREV[g] for g in d["donanim"]["isik"])}:
            d["isik_cikis"] = c
    d["olculdu"] = eski.get("olculdu", {})
    k = eski.get("kurulum") if isinstance(eski.get("kurulum"), dict) else {}
    d["kurulum"] = {"surum": 1, "adim": adim(girdi), "girdi": girdi, "adimlar": k.get("adimlar", {}) if surus else {}}
    return {**{a: v for a, v in eski.items() if a not in d and a not in ("esp32", "isik_cikis", "konfor", "battery_cells", "battery_mah", "shunt_ohm")
               and not a.startswith(("steer_", "esc_"))}, **d}


def adim(girdi):
    return "parca" if "parca" not in girdi else "olcu" if "olcu" not in girdi else "sinama"


# ---------- sınama kaydı ----------
def imza(cfg, ad):
    """Denemenin geçerli olduğu ayar. Biri değişirse kayıt düşer."""
    c, e = cfg, [cfg[k] for k in ("esc_neutral_us", "esc_range_us", "esc_invert", "esc_ac")]
    v = {"orta": [c["steer_center_us"]], "donus": [c["steer_invert"]],
         "sol": [c["steer_center_us"], c.get("steer_left_us") or c["steer_range_us"], c["steer_invert"]],
         "sag": [c["steer_center_us"], c.get("steer_right_us") or c["steer_range_us"], c["steer_invert"]]}.get(ad, e)
    return json.dumps([v, sorted(c["donanim"]["kartlar"]), c["leds"].get("transport"), c["can"].get("interface"), c["pca_channels"],
                       *(["uart"] if hat(c) == "uart" else [])], sort_keys=True)     # USB'li kayıtların imzası değişmesin


def kart_yok(p):
    """Ana kart susmuş mu? USB kopunca port hemen düşer; kalp atışının süresi beklenmez."""
    z = p.zones
    if z is None:
        return True
    b = z.board
    return b is not None and (b.port is None or b.fault is not None) or not z.z["M"]["online"]


class Kurulum:
    """Pilot'un sorduğu nesne. Yalnız profilinde "kurulum" bölümü olan araçta kurulur; bozuk bölüm "bitmedi" sayılır."""

    def __init__(self, cfg, sim):
        self.cfg, self.sim = cfg, sim
        k = cfg.get("kurulum")
        k = k if isinstance(k, dict) else {}
        a = k.get("adimlar")
        self.taslak = k.get("adim") != "sinama"
        self.adimlar = {ad: dict(x) for ad, x in (a if isinstance(a, dict) else {}).items() if ad in ADIMLAR and isinstance(x, dict)}
        self.gerekli = ADIMLAR if cfg["drive"] == "car" else ()
        self.yaz = lambda adimlar, ek: None                  # kurulum_web bağlar: profile yazar
        self.kaydet = lambda degerler: None                  # kurulum_web bağlar: direksiyon değerlerini ayar.py'ye yazar
        self.tarih = lambda: time.strftime("%Y-%m-%d")
        self.is_ = self.bekleyen = self.son = self.havada = None
        self.goruldu = {}                                    # direksiyon adımı → tekerde gösterilen değer
        self.surum, self._onbellek = 0, (None, ())

    # ---- kayıt ----
    def gecerli(self, ad):
        x = self.adimlar.get(ad)
        kez = x.get("kez") if x else None
        return bool(x and not x.get("olmadi") and isinstance(kez, int) and kez >= KEZ.get(ad, 1) and x.get("imza") == imza(self.cfg, ad)
                    and (self.sim or x.get("benzetim") is False))         # benzetimde geçen sınama gerçek aracı açmaz

    def eksik(self):
        c = self.cfg
        k = (self.surum, *(c.get(a) for a in ("steer_center_us", "steer_left_us", "steer_right_us", "steer_range_us", "steer_invert", "esc_neutral_us",
                                              "esc_range_us", "esc_invert", "esc_ac")), str(c["donanim"]["kartlar"]), c["leds"].get("transport"),
             c["can"].get("interface"), hat(c), str(c["pca_channels"]))
        if self._onbellek[0] != k:
            self._onbellek = (k, (("olcu",) if self.taslak else ()) + tuple(a for a in self.gerekli if not self.gecerli(a)))
        return self._onbellek[1]

    def engel(self):
        return "araç kurulumu bitmedi" if self.eksik() else None

    def _kayit(self, ad, motor, ek=None):
        x, i = self.adimlar.get(ad) or {}, imza({**self.cfg, **(ek or {})}, ad)
        n = x["kez"] if x.get("imza") == i and x.get("benzetim") is self.sim and not x.get("olmadi") and isinstance(x.get("kez"), int) else 0
        self._koy({**self.adimlar, ad: {"tarih": self.tarih(), "kez": n + 1, "sistem": TETIK.get(ad, "gosterdi"), "motor" if ad in DURMA else "sonuc": motor,
                                        "imza": i, "benzetim": self.sim}}, ek)
        self.son = {"ad": ad, "neden": "tamam"}

    def _koy(self, adimlar, ek=None):
        """Önce dosya, sonra bellek: yazılamayan sonuç sayılmaz."""
        try:
            self.yaz(adimlar, ek or {})
        except (OSError, ValueError) as exc:
            log.error("kurulum kaydı yazılamadı: %s", exc)
            raise Hata("Sonuç kaydedilemedi. Kartta yer var mı bak, sonra yeniden dene.") from None
        self.adimlar = adimlar
        self.cfg.update(ek or {})
        self.surum += 1

    def sifirla(self):
        self.bitir("birak", time.monotonic())
        self.bekleyen = self.son = self.havada = None
        self.goruldu = {}
        self._koy({})

    # ---- hazırlık ----
    def hazirla(self, p, oturum, ne, now):
        if not self.eksik() or self.taslak:
            raise Hata("Bu araçta bekleyen sınama yok.")
        if ne == "havada":
            self.havada = (oturum, now + HAVADA_S)
        elif ne == "indi":
            self.bitir("birak", now)
            self.havada = None
        elif ne == "baslat":
            p.set_power(True)
        elif ne == "kilit":
            p.set_lock(False)
        else:
            raise Hata("İstek biçimi yanlış.", 400)

    def neden(self, p, oturum, now):
        """Deneme şu an neden yapılamaz: (cümle, düzeltecek düğme ya da None); yapılabiliyorsa None."""
        if self.havada is None or self.havada[0] is not oturum or now >= self.havada[1]:
            return "Önce tekerlerin havada olduğunu onayla.", "havada"
        if p.ariza is None and p.zones is not None and kart_yok(p):
            return ("Ana kart yanıt vermiyor. K_BEYIN kablosuna bak, birkaç saniye bekle." if hat(self.cfg) == "uart" and kart(self.cfg) is SERIT else
                    "Beyin kartı yanıt vermiyor. Karta güç geldiğine bak, birkaç saniye bekle." if hat(self.cfg) == "uart" else
                    "Ana kart bağlı değil. USB kablosunu tak, birkaç saniye bekle."), None
        if p.locked and not p.ariza:
            return "STOP basılı, araç kilitli.", "kilit"
        if not p.power.drive_ok and p.power.state == "off" and not p.ariza:
            return "Araç kapalı.", "baslat"
        if e := p.engel_nedeni(now, kurulum=False):
            return f"Şu an denenemez: {e}.", None
        if p.zones is None or not p.zones.drive_enabled():
            return "Ana kart sürüş çıkışını açmadı. Birkaç saniye bekle.", None
        return None

    # ---- basılı tut ----
    def bas(self, p, oturum, d, now):
        """İlk istek denemeyi başlatır, sonrakiler sürdürür. Biten denemenin anahtarı bir daha işe yaramaz: geç gelen istek motoru döndürmez."""
        a = self.is_
        if d.get("token") is not None:
            n = d.get("n")
            if a and a["token"] == d["token"] and a["oturum"] is oturum and isinstance(n, int) and not isinstance(n, bool) and n > a["n"]:
                a["n"], a["son"] = n, now
            return
        ad, yon = d.get("ad"), d.get("yon", 0)
        if ad not in self.gerekli or yon not in (-1, 0, 1) or isinstance(yon, bool):
            raise Hata("İstek biçimi yanlış.", 400)
        if a:
            raise Hata("Başka bir deneme sürüyor. Düğmeyi bırak, yeniden bas.")
        e = self.eksik()
        if self.taslak or ad not in e:
            raise Hata("Bu adım tamam.")
        if any(x in e for x in self.gerekli[:self.gerekli.index(ad)]):
            raise Hata("Önce sıradaki adımı bitir.")
        if m := self.neden(p, oturum, now):
            raise Hata(m[0])
        self.bekleyen = self.son = None
        self.is_ = {"token": secrets.token_urlsafe(9), "ad": ad, "yon": yon, "oturum": oturum, "t0": now, "son": now, "n": 0, "degis": -1.0,
                    "v_en": 0.0, "durgun": None, "olculdu": False}
        log.warning("Araç kurulumu, tekerler havada: %s", ad)

    def birak(self, token, now):
        if self.is_ and self.is_["token"] == token:
            self.bitir("birak", now)

    def bitir(self, neden, now):
        a, self.is_ = self.is_, None
        if not a:
            return
        if a.get("kart") is not None:                        # susturma denemeyle biter: nötr paketi hemen gitsin
            a["kart"].sus(0.0)
        ad, sure = a["ad"], now - a["t0"]
        if ad in ANAHTAR:
            self.goruldu[ad] = self.cfg[ANAHTAR[ad]]
            self.son = None if neden in ("birak", "sure") else {"ad": ad, "neden": neden}
        elif neden == TETIK.get(ad, "birak") and sure >= (0.3 if ad == "donus" else 2.0 if ad == "sinyal" else DOLU_S):
            self.bekleyen = {"token": a["token"], "ad": ad, "t": now, "v_en": a["v_en"]}
            if a["olculdu"]:
                self._olculdu(ad)
        else:
            self.son = {"ad": ad, "neden": "kisa" if neden == TETIK.get(ad, "birak") else neden}

    def _olculdu(self, ad):
        self.bekleyen = None
        try:
            self._kayit(ad, "olculdu")
        except Hata as h:
            self.son = {"ad": ad, "neden": "yazilamadi", "metin": h.metin}

    @staticmethod
    def _hiz(p):
        """Gerçek teker hızı (m/sn); sensör yoksa ya da susuyorsa None. Benzetimin hızı ölçüm sayılmaz."""
        return None if p.esp is None or p.esp.sim else p.esp.wheel_speed()

    def cikis(self, p, now):
        """Pilot her çevrimde sorar: (gaz, direksiyon). Deneme yoksa nötr."""
        a, b = self.is_, self.bekleyen
        if b and b["ad"] in ("stop", "telefon") and b["v_en"] > 0.15 and now - b["t"] < 5.0 and (v := self._hiz(p)) is not None and v < 0.03:
            self._olculdu(b["ad"])
        if not a:
            return 0.0, 0.0
        ad = a["ad"]
        if ad == "usb" and hat(self.cfg) == "uart" and (r := self._uart_kopma(p, a, now)) is not None:
            if r:
                self.bitir(r, now)
                return 0.0, 0.0
            return GAZ, 0.0
        neden = ("kart" if kart_yok(p) else "stop" if p.locked else "sessiz" if now - a["son"] > SUS_S else
                 "engel" if p.engel_nedeni(now, kurulum=False) or not p.zones.drive_enabled() else
                 "sure" if now - a["t0"] > SURE_S.get(ad, SURE_VARSAYILAN_S) else None)
        if neden:
            self.bitir(neden, now)
            return 0.0, 0.0
        if ad in ANAHTAR:
            if a["yon"] and now - a["degis"] >= DEGIS_S:
                (lo, hi), k = SINIR[ad], ANAHTAR[ad]
                a["degis"] = now
                self.cfg[k] = int(max(lo, min(hi, self.cfg[k] + ADIM_US * a["yon"])))
            return 0.0, {"orta": 0.0, "sol": -1.0, "sag": 1.0}[ad]
        if ad == "donus":
            return 0.0, -min(1.0, DONUS_US / (self.cfg.get("steer_left_us") or self.cfg["steer_range_us"]))
        if (v := self._hiz(p)) is not None:
            a["v_en"] = max(a["v_en"], v)
            if ad == "sinyal" and a["v_en"] > 0.15 and v < 0.03:      # gaz sabitken teker durdu: tel çekilmiş
                a["durgun"] = a["durgun"] or now
                a["olculdu"] = a["olculdu"] or now - a["durgun"] > 0.3
            else:
                a["durgun"] = None
        return GAZ * min(1.0, (now - a["t0"]) / RAMPA_S), 0.0

    def _uart_kopma(self, p, a, now):
        """Seri hatta çekilecek kablo yok (şeritte K_BEYIN Pi'nin beslemesidir de): tekerler dönerken Pi kalp atışını ve sürüş paketini keser, gaz komutunu kesmez. Kart 0,6 sn'de çıkışı
        kendisi kapatmalı; bunu kartın kendi raporu söyler. Dönüş: None (sıra gelmedi), "" (susuyor, bekle) ya da biten denemenin nedeni."""
        b = p.zones.board if p.zones else None
        if a.get("sus") is None:
            if now - a["t0"] < RAMPA_S + UART_SUS_S or kart_yok(p) or p.locked or now - a["son"] > SUS_S or p.engel_nedeni(now, kurulum=False):
                return None
            a["sus"], a["kart"] = now, b
            if b is not None:
                b.sus(UART_SUS_SURE_S)
            return ""
        if now - a["son"] > SUS_S or p.locked:
            neden = "stop" if p.locked else "sessiz"
        elif b is None:                                      # benzetim: kart yok, yalnız akış denenir (kayıt "benzetim" sayılır)
            neden = "kart" if now - a["sus"] >= 0.7 else ""
        elif b.fault is not None or b.port is None:          # sınama kesintisi değil, gerçek kopma
            neden = "koptu"
        else:
            neden = "kart" if b.surus_kapali() else "kesmedi" if now - a["sus"] >= UART_SUS_SURE_S else ""
        return neden

    # ---- kullanıcının gördüğü ----
    def cevap(self, d, now):
        ad, c = d.get("ad"), d.get("cevap")
        if self.is_:
            raise Hata("Önce düğmeyi bırak.")
        if ad in ANAHTAR:                                    # değer tekerde gösterilmeden onaylanamaz
            e = self.eksik()
            if c != "tamam" or self.goruldu.get(ad) != self.cfg[ANAHTAR[ad]] or ad not in e or any(x in e for x in self.gerekli[:self.gerekli.index(ad)]):
                raise Hata("Önce düğmeyi basılı tutup tekerlere bak.")
            self.kaydet({f"direksiyon.{ad}": self.cfg[ANAHTAR[ad]]})
            return self._kayit(ad, "onay")
        b = self.bekleyen
        if not b or b["ad"] != ad or d.get("token") != b["token"] or now - b["t"] > CEVAP_S:
            raise Hata("Bu denemenin süresi geçti. Yeniden dene.")
        izinli = {"donus": ("sola", "saga", "yok"), "yon": ("ileri", "geri", "cevir", "yok")}.get(ad, ("durdu", "donuyor"))
        if c not in izinli:
            raise Hata("İstek biçimi yanlış.", 400)
        if c == izinli[0]:
            self._kayit(ad, "onay")
        elif c in ("saga", "cevir"):
            k = "steer_invert" if ad == "donus" else "esc_invert"
            self._koy(self.adimlar, {k: not self.cfg[k]})
            self.son = {"ad": ad, "neden": "cevrildi"}
        elif c == "donuyor":
            self._koy({**self.adimlar, ad: {"tarih": self.tarih(), "kez": 0, "olmadi": True, "imza": imza(self.cfg, ad), "benzetim": self.sim}})
            self.son = {"ad": ad, "neden": "donuyor"}
        else:
            self.son = {"ad": ad, "neden": c}
        self.bekleyen = None

    def ozet(self, p, oturum, now):
        e, a, b = self.eksik(), self.is_, self.bekleyen
        m = self.neden(p, oturum, now) if e and not self.taslak and self.gerekli else None
        return {"bitti": not e, "siradaki": e[0] if e else None,
                "adimlar": [{"ad": x, "tamam": self.gecerli(x), "kez": k.get("kez", 0) if k.get("imza") == imza(self.cfg, x) and (self.sim or not k.get("benzetim")) else 0,
                             "gerek": KEZ.get(x, 1), "tarih": k.get("tarih"), "motor": k.get("motor"), "olmadi": bool(k.get("olmadi"))}
                            for x in self.gerekli for k in (self.adimlar.get(x) or {},)],
                **({"hat": "uart", "tur": kart(self.cfg).tur} if hat(self.cfg) == "uart" else {}),
                "engel": m and m[0], "eylem": m and m[1], "havada": bool(self.havada and self.havada[0] is oturum and now < self.havada[1]),
                "aktif": a and a["token"], "bekleyen": b and {"ad": b["ad"], "token": b["token"]}, "son": self.son,
                "degerler": {x: self.cfg[k] for x, k in ANAHTAR.items()} if self.gerekli else None,
                "gosterildi": [x for x, v in self.goruldu.items() if v == self.cfg[ANAHTAR[x]]], "gaz": round(100 * min(GAZ, p._ilk_tavan("ileri")))}


def olustur(cfg, sim):
    """Pilot kurucusu çağırır. Zifyr'de ve bölümü olmayan profilde None: bugünkü davranış."""
    return Kurulum(cfg, sim) if cfg.get("arac", ZIFYR) != ZIFYR and "kurulum" in cfg else None


def girdi_oku(d):
    """1. adım: ad, sınıf, ölçek. Dönüş: (dosya adı, girdi)."""
    ad = re.sub(r"\s+", " ", d["ad"]).strip() if isinstance(d.get("ad"), str) else ""
    kod, hata = kisa_ad(ad), {}
    if not ad or len(ad) > 40 or not AD.fullmatch(kod) or not ad.isprintable():
        hata["ad"] = "Araca bir ad ver: en az bir harf, en çok 40 karakter."
    elif kod == ZIFYR or kod.startswith("ornek-"):
        hata["ad"] = "Bu ad ayrılmış. Başka bir ad yaz."
    if d.get("sinif") not in ("A", "B"):
        hata["sinif"] = "Aracın türünü seç."
    if d.get("olcek") not in OLCEKLER:
        hata["olcek"] = "Ölçeği listeden seç."
    if hata:
        raise AlanHatasi(hata)
    return kod, {"ad": ad, "sinif": d["sinif"], "olcek": d["olcek"]}


def birlestir(girdi, yeni):
    return {**copy.deepcopy(girdi), **yeni}
