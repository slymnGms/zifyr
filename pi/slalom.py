# -*- coding: utf-8 -*-
"""Madalya hedefli slalom (../surus-dinamigi.md § 3): başlangıç levhasından bitiş levhasına süre, devrilen koni başına +2 sn, üç hedef.

Araca hiçbir komut vermez. Geçiş anını tur sayacının hesabı (tur.Gecis) bulur. Koniyi araç görmez: cezayı sürücü elle ekler.
Hedefler sürücünün kendi en iyisinden çıkar ve koşu başlarken sabitlenir; ilk geçerli koşu yalnız ölçüttür."""
import math
import threading

import tur
from kalici import Kalici

CEZA_S = 2.0
KAT = {"altin": 1.0, "gumus": 1.05, "bronz": 1.12}            # en iyinin katı
EN_COK_S, EN_COK_KONI, GECMIS = 300.0, 30, 20


def _denetle(v):
    for x in v["kosu"]:
        if not (isinstance(x["sure"], (int, float)) and math.isfinite(x["sure"]) and x["sure"] > 0 and type(x["koni"]) is int and 0 <= x["koni"] <= EN_COK_KONI):
            raise ValueError("kosu")
    return v


def toplam(x):
    return round(x["sure"] + CEZA_S * x["koni"], 2)


class Slalom:
    ad, oz = "slalom", "slalom"

    def __init__(self, d):
        self.d, self.kilit = d, threading.RLock()            # tanıma iş parçacığı ile sürüş döngüsü
        self.kayit = Kalici(d.dizin, "slalom", _denetle) if d.dizin else None
        self.kosu = list(((self.kayit and self.kayit.veri) or {"kosu": []})["kosu"])      # yeniden eskiye değil: eskiden yeniye
        self.durum, self.neden, self.t0, self.koni = "kapali", None, None, 0      # kapali | hazir | kosu | bitti | gecersiz
        self.hedef, self.sonuc, self.gecis, self.silinen = None, None, {}, None

    @property
    def acik(self):
        return self.durum in ("hazir", "kosu")

    def _levha(self):
        """(başlangıç, bitiş) levha numaraları; tanımlı değilse None."""
        m = self.d.p.isaret
        g = {ad: sorted(int(n) for n, q in m.ayar["isaretler"].items() if q["gorev"] == ad) for ad in ("baslangic", "bolum")} if m else {}
        return (g["baslangic"][0], g["bolum"][0]) if g and all(g.values()) else None

    def en_iyi(self):
        return min(map(toplam, self.kosu), default=None)

    def engel(self, now, acarken=True):
        p = self.d.p
        m = p.isaret
        if not self._levha():
            return "Başlangıç ve bitiş işareti tanımlı değil"
        if p.locked:
            return "Araç kilitli"
        if e := p.engel_nedeni(now):
            return ("İ" if e[0] == "i" else e[0].upper()) + e[1:]
        if n := m.ek._surucu_degil():
            return n
        if not self.d.guvenilir():
            return "Tekerlek hız sensörü ölçmüyor"
        if acarken:
            if m.tur.acik:
                return "Önce tur oturumunu bitir"
            if m.ek.av.acik:
                return "Önce işaret avını bitir"
            if m.tanici.kamera is None or m.tanici.hata:     # boştayken kare okunmaz: eski kare engel değildir (tur oturumuyla aynı)
                return m.tanici.neden(now)
            if not p.kumanda.hareketsiz():
                return self.d.DUR
        return None

    # ---- sürüş döngüsü ve tanıma ----
    def adim(self, p, now, dt):
        if not self.acik:
            return
        with self.kilit:
            for g in self.gecis.values():
                g.yol(now, p.v)
            n = self.engel(now, False)
            if n and (self.durum == "kosu" or p.locked or not self.d.guvenilir()):
                self.durum, self.neden = "gecersiz", n
            elif self.durum == "kosu" and now - self.t0 > EN_COK_S:
                self.durum, self.neden = "gecersiz", "Bitiş işareti görülmedi"

    def kare(self, t, bul, simdi):
        with self.kilit:
            if not self.acik:
                return
            for ad, g in self.gecis.items():
                for x in g.kare(t, bul, simdi):
                    if x["yon"] != 1 or x["geri"]:
                        continue
                    if ad == "bas" and self.durum == "hazir":
                        self.durum, self.t0 = "kosu", x["t"]
                    elif ad == "bit" and self.durum == "kosu" and x["t"] - self.t0 > 0.5:
                        self.durum, self.sonuc = "bitti", {"sure": round(x["t"] - self.t0, 2), "koni": self.koni, "saat": self.d.duvar(), "belirsizlik": round(x["belirsizlik_s"], 2)}
                        self._sakla()

    def _sakla(self):
        """Biten koşuyu geçmişe koyar. Ceza sonradan değişirse aynı nesne değişir. En iyi koşu listeden hiç düşmez."""
        if not any(x is self.sonuc for x in self.kosu):
            self.kosu.append(self.sonuc)
        while len(self.kosu) > GECMIS:
            en = min(self.kosu, key=toplam)
            self.kosu.remove(next(x for x in self.kosu if x is not en))
        if self.kayit:
            self.kayit.yaz({"kosu": self.kosu})

    # ---- sahibin işleri ----
    def emir(self, ne, g):
        now = self.d.saat()
        with self.kilit:
            if ne == "basla":
                if n := self.engel(now):
                    return n
                bas, bit = self._levha()
                S = self.d.p.isaret.tur
                self.gecis = {"bas": tur.Gecis(S.c, {bas: "baslangic"}, S.tan), "bit": tur.Gecis(S.c, {bit: "baslangic"}, S.tan)}
                en = self.en_iyi()
                self.hedef = en and {k: round(en * x, 2) for k, x in KAT.items()}
                self.durum, self.neden, self.t0, self.koni, self.sonuc = "hazir", None, None, 0, None
            elif ne == "koni":
                if self.durum not in ("kosu", "bitti") or g.get("ek") not in (1, -1) or isinstance(g["ek"], bool):
                    return "Ceza yalnız koşu sırasında ya da hemen sonrasında yazılır"
                self.koni = max(0, min(EN_COK_KONI, self.koni + g["ek"]))
                if self.durum == "bitti":
                    self.sonuc["koni"] = self.koni
                    self._sakla()
            elif ne == "bitir":
                self.durum, self.neden = "kapali", None
            elif ne == "sil":
                if self.acik:
                    return "Önce koşuyu bitir"
                self.silinen, self.kosu = self.kosu, []
                self.durum, self.sonuc = "kapali", None
                self._yaz()
            elif ne == "geri" and self.silinen is not None:
                self.kosu, self.silinen = (self.silinen + self.kosu)[-GECMIS:], None
                self._yaz()
            else:
                return "İstek anlaşılmadı"

    def _yaz(self):
        if self.kayit:
            self.kayit.yaz({"kosu": self.kosu})

    def madalya(self):
        """Bu koşunun sonucu: altin | gumus | bronz | yok; ölçüt koşusunda "ilk"."""
        if self.durum != "bitti":
            return None
        if not self.hedef:
            return "ilk"
        t = toplam(self.sonuc)
        return next((k for k in KAT if t <= self.hedef[k] + 1e-9), "yok")

    def ozet(self, now):
        with self.kilit:
            s = self.sonuc if self.durum == "bitti" else None
            return {"durum": self.durum, "neden": self.neden, "koni": self.koni, "sure": s["sure"] if s else round(max(0.0, now - self.t0), 1) if self.durum == "kosu" else None,
                    "toplam": toplam(s) if s else None, "hedef": self.hedef, "madalya": self.madalya(), "en_iyi": self.en_iyi()}

    def detay(self, now):
        with self.kilit:
            return {"engel": None if self.acik else self.engel(now), "levha": self._levha(), "ceza": CEZA_S, "geri": self.silinen is not None,
                    "gecmis": [{"saat": x.get("saat"), "sure": x["sure"], "koni": x["koni"], "toplam": toplam(x)} for x in reversed(self.kosu)]}

    def kapat(self):
        if self.kayit:
            self.kayit.kapat()
