# -*- coding: utf-8 -*-
"""Yasak bölge ve sanal duvar (../kendi-surus.md): oda haritasına çizilen alana girince gaz Hız 1 tavanına iner, ekran uyarır.

Yalnız oda konumu bilinirken çalışır (oda.py). GÜVENLİK DUVARI DEĞİLDİR: yer santimlerce şaşabilir, işaret görünmezse hiç bilinmez;
merdiven için düşme sensörünün yerine geçmez. Kendi giden kipler çizilen yere girmez."""
import math

import kalici

EN_COK, DUVAR_M = 12, 0.35                                   # duvara bu kadar yaklaşınca uyarı başlar
EN_KISA_M, EN_UZAK_M = 0.2, 50.0


def nokta_parca(x, y, a, b):
    """Noktanın doğru parçasına uzaklığı."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / max(1e-9, dx * dx + dy * dy)))
    return math.hypot(x - a[0] - t * dx, y - a[1] - t * dy)


def icinde(x, y, n):
    ic, j = False, len(n) - 1
    for i in range(len(n)):
        (xi, yi), (xj, yj) = n[i], n[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            ic = not ic
        j = i
    return ic


def uzaklik(b, x, y):
    """Bölgeye uzaklık (m): alanın içinde 0, duvarda iki yandan da artı."""
    n = b["nokta"]
    if b["tur"] == "duvar":
        return nokta_parca(x, y, *n)
    return 0.0 if icinde(x, y, n) else min(nokta_parca(x, y, n[i - 1], n[i]) for i in range(len(n)))


def dogrula(tur, nokta):
    """Dönüş: [[x, y], …] ya da ValueError."""
    n = [[round(float(x), 2), round(float(y), 2)] for x, y in nokta]
    if any(isinstance(q, bool) for p in nokta for q in p) or not all(math.isfinite(q) and abs(q) <= EN_UZAK_M for p in n for q in p):
        raise ValueError("nokta geçersiz")
    if tur == "alan" and len(n) == 2:                        # iki karşı köşe
        (a, b), (c, d) = n
        if min(abs(a - c), abs(b - d)) < EN_KISA_M:
            raise ValueError("alan çok küçük")
        n = [[a, b], [c, b], [c, d], [a, d]]
    if not (tur == "duvar" and len(n) == 2 and math.dist(*n) >= EN_KISA_M or tur == "alan" and 3 <= len(n) <= 8):
        raise ValueError("biçim geçersiz")
    return n


def denetle(v):
    return {"bolge": [{"tur": b["tur"], "nokta": dogrula(b["tur"], b["nokta"])} for b in v["bolge"]][:EN_COK]}


class Yasak:
    """durum: bos (bölge yok) | bilinmiyor (yer bilinmiyor) | disarda | icerde (alanın içinde ya da duvarın dibinde)"""

    def __init__(self, dizin):
        self.kayit = kalici.Kalici(dizin, "yasak-bolge", denetle)
        self.v = self.kayit.veri or {"bolge": []}
        self.durum, self.tur = "bos" if not self.v["bolge"] else "bilinmiyor", None
        self._son_icerde = False

    @property
    def var(self):
        return bool(self.v["bolge"])

    @property
    def kisik(self):
        return self.durum == "icerde" or self._son_icerde

    def adim(self, yer, burun_m):
        """yer: (x, y, yön, hata) ya da None. Burun, araç ortası ve arka aks sınanır; hata kadar erken girilmiş sayılır."""
        if not self.var:
            self.durum, self.tur, self._son_icerde = "bos", None, False
            return
        if yer is None:                                      # içerideyken yer kaybolursa sınır kalkmaz: çıktığı görülmedi
            self.durum = "bilinmiyor"
            return
        x, y, th, hata = yer
        en = None
        for b in self.v["bolge"]:
            esik = min(0.25, hata) + (DUVAR_M if b["tur"] == "duvar" else 0.0)
            for f in (0.0, burun_m / 2, burun_m):
                if uzaklik(b, x + f * math.cos(th), y + f * math.sin(th)) <= esik:
                    en = b["tur"]
        self.durum, self.tur, self._son_icerde = ("icerde" if en else "disarda"), en or self.tur, bool(en)

    def yol(self, yer, kappa, yon, en_cok, burun_m, arka_m, yari_m):
        """Bu yayla gidilirse bölgeye kadar kalan yol (m); girilmiyorsa en_cok."""
        if not self.var or yer is None:
            return en_cok
        x, y, th = yer[:3]
        f = burun_m if yon > 0 else -arka_m
        for i in range(int(en_cok / 0.05) + 1):
            for r in (-yari_m, 0.0, yari_m):
                X, Y = x + f * math.cos(th) - r * math.sin(th), y + f * math.sin(th) + r * math.cos(th)
                if any(uzaklik(b, X, Y) <= (0.05 if b["tur"] == "duvar" else 0.0) for b in self.v["bolge"]):
                    return i * 0.05
            x, y, th = x + yon * 0.05 * math.cos(th), y + yon * 0.05 * math.sin(th), th + yon * 0.05 * kappa
        return en_cok

    # ---- telefondan ----
    def ekle(self, tur, nokta):
        """Dönüş: neden eklenemedi ya da None."""
        if len(self.v["bolge"]) >= EN_COK:
            return f"En çok {EN_COK} bölge çizilir, önce birini sil"
        try:
            n = dogrula(tur, nokta)
        except (TypeError, ValueError, KeyError):
            return "Çizim çok küçük ya da geçersiz, yeniden dene"
        self.v["bolge"].append({"tur": tur, "nokta": n})
        self.kayit.yaz(self.v)
        return None

    def sil(self, i=None):
        """i: sırası; None: hepsi."""
        if i is None:
            self.v["bolge"].clear()
        elif isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(self.v["bolge"]):
            self.v["bolge"].pop(i)
        else:
            return
        self.kayit.yaz(self.v)

    def ozet(self):
        return {"durum": self.durum, "tur": self.tur, "kisik": self.kisik, "bolge": [[b["tur"], b["nokta"]] for b in self.v["bolge"]]}
