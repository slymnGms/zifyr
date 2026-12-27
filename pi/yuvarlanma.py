# -*- coding: utf-8 -*-
"""Yuvarlanma sınaması: araç 1 m/sn'den boşa bırakılınca kaç metre gider? Belge: ../teshis.md § 1.

Bu modül araca HİÇ KOMUT VERMEZ: aracı sürücü sürer, burası izler; hız sınırı, asistan ve STOP her zamanki gibi işler.
zemin.py'nin "Yuvarlanma" ölçümü fren hesabı için ivme bulur; burası aynı zeminde yapılan sınamaları aylar arasında karşılaştırır:
kısalan yol sıkışan rulman, sürten fren ya da yanlış dişli boşluğu demektir. Eğim sonucu bozduğu için dört sürüşün ikisi ters yönedir."""
import logging
import math

from hiz_sabit import hiz_siniri, teker_olculuyor
from kalici import Kalici
from zemin import Zemin

log = logging.getLogger("zifyr")
G = 9.81
V_BAS, V_KALK = 1.0, 1.1                                     # m/sn: ölçüm V_BAS'ta başlar; araç en az V_KALK'ta boşa bırakılmış olmalı
N = 4                                                        # iki yöne ikişer sürüş
BEKLE_S, GECMIS, GUN = 180.0, 60, 86400
EN_AZ_GUN = 14                                               # bundan yeni ölçümle karşılaştırılmaz: "geçen ay" sayılmaz
SINIR = (15, 35)                                             # % sürtünme artışı: belirgin, çok
EGIM_EN_COK, SACILMA = 1.5, 0.25                             # derece; aynı yöndeki iki sürüşün farkı / ortalama
ZEMIN = {"beton": "Beton", "parke": "Parke", "asfalt": "Asfalt", "hali": "Halı"}


def _denetle(v):
    return [{"no": int(x["no"]), "zemin": str(x["zemin"]), "saat": None if x["saat"] is None else float(x["saat"]), "yol": float(x["yol"]),
             "ivme": float(x["ivme"]), "egim": float(x["egim"]), "tek_yon": bool(x["tek_yon"]), "guvenilir": bool(x["guvenilir"])}
            for x in v["gecmis"] if x["zemin"] in ZEMIN and x["yol"] > 0 and x["ivme"] > 0][-GECMIS:]


def hesapla(yollar, yonler):
    """yollar: V_BAS'tan duruncaya kadar gidilen yol (m), sırayla bir ileri bir geri yön. yonler: her sürüşteki yön (rad) ya da None."""
    a = [V_BAS ** 2 / (2 * d) for d in yollar]
    ort = sum(a) / len(a)
    iki = [sum(a[i::2]) / len(a[i::2]) for i in (0, 1)]
    egim = math.degrees(math.asin(min(1.0, abs(iki[0] - iki[1]) / 2 / G)))
    sac = max(max(a[i::2]) - min(a[i::2]) for i in (0, 1)) / ort
    # Ters yöne dönüldü mü: jiroskop açı farkını biliyorsa bakılır, bilmiyorsa sürücünün sözü geçerli
    tek = any(None not in (p, q) and math.cos(q - p) > 0 for p, q in zip(yonler, yonler[1:]))
    return {"yol": round(V_BAS ** 2 / (2 * ort), 2), "ivme": round(ort, 3), "egim": round(egim, 1), "tek_yon": tek,
            "guvenilir": sac <= SACILMA and egim <= EGIM_EN_COK and not tek}


def kiyasla(son, gecmis):
    """Aynı zeminde, 30 gün öncesine en yakın güvenilir ölçümle fark. Dönüş: {"durum", "fark", "gun", "yol"} ya da neden yapılamadığı."""
    if not son["guvenilir"]:
        return {"durum": "guvenilmez"}
    if son["saat"] is None:
        return {"durum": "tarihsiz"}
    aday = [x for x in gecmis if x["zemin"] == son["zemin"] and x["guvenilir"] and x["saat"] is not None and x["no"] != son["no"]
            and son["saat"] - x["saat"] >= EN_AZ_GUN * GUN]
    if not aday:
        return {"durum": "yok"}
    e = min(aday, key=lambda x: abs(son["saat"] - x["saat"] - 30 * GUN))
    fark = round(100 * (son["ivme"] / e["ivme"] - 1))
    return {"durum": "cok" if fark > SINIR[1] else "artti" if fark > SINIR[0] else "azaldi" if fark < -SINIR[0] else "sabit",
            "fark": fark, "gun": round((son["saat"] - e["saat"]) / GUN), "yol": e["yol"]}


class Yuvarlanma:
    def __init__(self, dizin, saat=lambda: None):
        self.saat = saat
        self.kayit = Kalici(dizin, "yuvarlanma", _denetle)
        self.gecmis = self.kayit.veri or []
        self.durum, self.neden, self.zemin = "bos", None, None       # bos | hazir | gecersiz | bitti
        self._sifirla(0.0)

    def _sifirla(self, now):
        self.yollar, self.yonler, self.son_t = [], [], now
        self._olc, self._once, self._bos = None, None, False

    # ---- koşullar ----
    def kosullar(self, p, now):
        o = []
        ekle = lambda ad, ok, iyi, kotu: o.append({"ad": ad, "tamam": bool(ok), "yazi": iyi if ok else kotu})      # noqa: E731
        ekle("Teker sensörü", teker_olculuyor(p, now, 0.3), "Ölçüyor", "Veri gelmiyor")
        ust, ad = hiz_siniri(p, False)
        if p.park and p._park_auto:                          # ileri gidince kendiliğinden kapanır
            ust, ad = 99.0, "park modu, ileri gidince kapanır"
        ekle("Hız sınırı", ust >= V_KALK + 0.05, ad, "En az 4,2 km/sa gerekir, hız modunu yükselt")
        h = p.yardim.h
        e = max(abs(h.yokus), abs(h.yan)) if h.taze(now) else None
        ekle("Düz zemin", e is None or e <= 3, "Eğim ölçülemiyor" if e is None else "Düz", "Araç eğik duruyor")
        ekle("Araç duruyor", abs(p.v) < 0.05, "Evet", "Önce dur")
        k = Zemin._engel(p)
        ekle("Sürüşe hazır", k is None, "Evet", k or "")
        return o

    # ---- komutlar ----
    def basla(self, zemin, onay, p, now):
        """Dönüş: None ya da başlamama nedeni."""
        if zemin not in ZEMIN:
            return "Önce zemini seç"
        if onay is not True:
            return "Önce alanın boş olduğunu onayla"
        o = p.olcumler
        if self.durum == "hazir" or p.olcucu is not None or p.konfor.olcum.durum in ("hazir", "suruyor") or o and o.zemin.durum == "hazir":
            return "Başka bir ölçüm sürüyor"
        for k in self.kosullar(p, now):
            if not k["tamam"]:
                return f"{k['ad']}: {k['yazi']}"
        self._sifirla(now)
        self.durum, self.neden, self.zemin = "hazir", None, zemin
        return None

    def iptal(self, neden=None):
        if self.durum == "hazir":
            self.durum, self.neden = "gecersiz" if neden else "bos", neden
            self._olc = None

    def sil(self):
        self.gecmis = []
        self.durum = "bos" if self.durum == "bitti" else self.durum
        self.kayit.yaz({"gecmis": []})

    # ---- izleme (50 Hz) ----
    def adim(self, now, p):
        if self.durum != "hazir":
            return
        neden = ("STOP’a basıldı" if p.locked else "Araç kapandı" if not p.power.drive_ok else "Sürüş kilitlendi" if p.service or p.zone_hold
                 else "Süre doldu" if now - self.son_t > BEKLE_S else None if teker_olculuyor(p, now, 0.5) else "Teker hızı ölçülemiyor")
        if neden:
            p.notice = (f"Yuvarlanma sınaması bitti: {neden}", now)
            return self.iptal(neden)
        v, bos = p.v, abs(p.out_t) < 0.005 and p.esc_fwd
        once, self._once = self._once, (now, v)
        if self._olc is None:
            if not bos:
                self._bos = False
            elif not self._bos:                              # gaz yeni bırakıldı: yeterince hızlı mıydı?
                self._bos = True
                self._uygun = v >= V_KALK
                if not self._uygun and v > 0.5:
                    p.notice = ("Biraz daha hızlan, sonra gazı bırak", now)
            if self._bos and self._uygun and once and once[1] >= V_BAS > v:
                self._uygun = False
                self._olc = {"d": 0.0, "t": now, "yon": p.yardim.h.donus_top if p.yardim.h.taze(now) else None, "dur": 0.0}
            return
        dt = now - once[0]
        self._olc["d"] += max(0.0, (v + once[1]) / 2) * dt
        if not bos or abs(p.out_s) > 0.15:
            self._olc = None
            p.notice = ("Sayılmadı: direksiyonu düz tut" if bos else "Sayılmadı: araç durana kadar gaza ve frene dokunma", now)
            return
        self._olc["dur"] = self._olc["dur"] + dt if abs(v) < 0.05 else 0.0
        if self._olc["dur"] >= 0.25:
            self._ekle(now, p)
        elif now - self._olc["t"] > 30:
            self._olc = None                                 # yokuş aşağı gidiyor: durmuyor
            p.notice = ("Araç durmuyor, zemin eğimli olabilir", now)

    def _ekle(self, now, p):
        self.yollar.append(self._olc["d"])
        self.yonler.append(self._olc["yon"])
        self._olc, self.son_t, n = None, now, len(self.yollar)
        if n < N:
            p.notice = (f"Yuvarlanma {n} / {N} ölçüldü. Dön ve ters yöne sür", now)
            return
        s = {"no": max([x["no"] for x in self.gecmis] + [0]) + 1, "zemin": self.zemin, "saat": self.saat(), **hesapla(self.yollar, self.yonler)}
        self.gecmis = (self.gecmis + [s])[-GECMIS:]
        self.kayit.yaz({"gecmis": self.gecmis})
        self.durum = "bitti"
        p.notice = ("Yuvarlanma sınaması tamamlandı", now)
        log.info("Yuvarlanma sınaması bitti: %s", s)

    def ozet(self, p, now):
        son = self.gecmis[-1] if self.durum == "bitti" and self.gecmis else None
        return {"durum": self.durum, "neden": self.neden, "n": len(self.yollar), "gerek": N, "secili": self.zemin, "zeminler": ZEMIN,
                "kosul": self.kosullar(p, now), "sonuc": son and {**son, "kiyas": kiyasla(son, self.gecmis)},
                "gecmis": self.gecmis[:-21:-1], "hata": bool(self.kayit.hata)}
