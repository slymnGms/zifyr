# -*- coding: utf-8 -*-
"""Operasyon kipi (../operasyon.md): evdeki av işaretleri (21–30) hedef olur; telsiz görevi ve sebebini söyler, araç gürültü puanını tutar.

Araca hiç dokunmaz: sürücü kendi sürer; asistan, hız sınırları ve STOP her zamanki gibi çalışır. Görev hızlı ya da sert sürmeyi
ödüllendirebilir ama hiçbir sınırı açmaz. Hedef okutma kuralı av.py ile aynıdır: yakında ve kısa süre arka arkaya görülmeli.

Gürültü 0–100'dür, hızdan ve motor yükünden hesaplanır; mikrofon dinlenmez. Eşikler TAHMİNDİR, araç yürüyünce ayarlanacak.
Sözler notlar/hikaye.md ile çelişmez: her emrin bir sebep satırı vardır, tek bir görevde o satır boştur ve doğru cevap "Hayır"dır."""
import collections
import logging
import math
import random
import time
from pathlib import Path

import gizlilik
import kalici
from av import EN_COK, KARE, OKU_M, PENCERE_S, TABAN
from saha import Zincir

log = logging.getLogger("zifyr")

GOR_S = 0.6                              # hedef bu kadar yakın zamanda görüldüyse "görünüyor"
HIZ_REF, AKIM_BOS, AKIM_REF, GAZ_REF = 2.0, 0.9, 10.0, 0.4      # m/sn, A, A, gaz payı: gürültüyü 100'e götüren değerler
ESIK, ARTIS, INIS, SUZ_S = 35.0, 0.5, 8.0, 0.5       # duyulma: eşiğin üstündeki her puan saniyede 0,5 ekler, altında saniyede 8 düşer
SURE_S = 900.0                           # süresiz görev de unutulup açık kalmasın
TELSIZ, ZIFYR = "Telsiz", "Zifyr"

# kit: görevin istediği kit (None: hepsi). sirali: hedefleri araç seçer. isaretle: durup İşaretle'ye basılır. iz: duyulursa görev biter
GOREV = {
    "devriye": {"ad": "Devriye", "kit": None, "hedef": 3, "sirali": False, "isaretle": False, "sure": None, "iz": False,
                "sebep": "Sokak güvenli mi, önce sen bak.", "basla": "Üç nokta var. Sırasını sen seç.", "bitti": "Sokak temiz. Ekip geçiyor."},
    "kurye": {"ad": "Kurye", "kit": "hiz", "hedef": 4, "sirali": True, "isaretle": False, "sure": 180.0, "iz": False,
              "sebep": "İlaç gecikirse işe yaramaz.", "basla": "Dört durak, üç dakika. Kimseye değme.", "bitti": "İlaç yerinde."},
    "yol": {"ad": "Yol aç", "kit": "guc", "hedef": 3, "sirali": True, "isaretle": True, "sure": None, "iz": False,
            "sebep": "Enkazın arkasında yaralı var.", "basla": "Üç engeli işaretle, ekip arkandan geliyor.", "bitti": "Yol açık. Yaralı çıkıyor."},
    "gozetleme": {"ad": "Gözetleme", "kit": "gizlilik", "hedef": 3, "sirali": False, "isaretle": True, "sure": None, "iz": True,
                  "sebep": "İçeride kaç kişi var, bilmeden kimse girmesin.", "basla": "Yavaş git. Duyulursan görev biter.", "bitti": "Üç nokta da görüldü. Kimse duymadı."},
    "satir": {"ad": "Boş satır", "kit": None, "hedef": 1, "sirali": True, "isaretle": True, "sure": None, "iz": False,
              "sebep": None, "basla": "Hedefi işaretle.", "bitti": "Anlaşıldı. Hedef işaretlenmedi."},
}
KIT_ISTER = {"guc": "Bu görev Güç kiti ister", "hiz": "Bu görev Hız kiti ister", "gizlilik": "Bu görev Gizlilik kiti ister"}


def denetle(v):
    r = v.get("rekor") or {}
    return {"rekor": {k: max(0, min(100, x)) for k, x in r.items() if k in GOREV and type(x) is int}}


def gurultu(v, akim, gaz):
    """0–100. akim None: ölçülmüyor, motor yükü gazdan kestirilir."""
    yuk = abs(gaz) / GAZ_REF if akim is None else (akim - AKIM_BOS) / AKIM_REF
    return 100 * min(1.0, 0.6 * min(1.0, abs(v) / HIZ_REF) + 0.4 * max(0.0, min(1.0, yuk)))


class Operasyon:
    """durum: kapali | suruyor | basarili | basarisiz"""

    def __init__(self, pilot, dizin=None, saat=None, rastgele=None):
        self.p, self.saat = pilot, saat or time.monotonic
        self.karistir = (rastgele or random.SystemRandom()).shuffle
        self.kayit = kalici.Kalici(Path(dizin), "operasyon", denetle) if dizin else None
        self.rekor = dict(((self.kayit and self.kayit.veri) or {"rekor": {}})["rekor"])
        self.durum, self.ad, self.neden, self.puan, self.yeni_rekor = "kapali", None, None, None, False
        self.sira, self.ara, self.hedef = [], [], None       # sira: görevin hedefleri; ara: tamamlananlar
        self.bas = self.son = 0.0
        self.anlik = self.iz = self._top = self._top_s = 0.0
        self.soz, self.soz_no = collections.deque(maxlen=6), 0
        self._gor, self._son, self.hata = {}, {}, False
        pilot.isaret.dinleyen = Zincir(pilot.isaret.dinleyen, self)
        adim = pilot.yardim.adim

        def a(now, dt, p):
            adim(now, dt, p)
            self._koru(self.adim, self.saat(), dt)
        pilot.yardim.adim = a

    def _koru(self, f, *x):
        """Oyunun hatası sürüşü durdurmaz: görev kapanır."""
        if self.hata:
            return
        try:
            f(*x)
        except Exception:
            self.hata = True
            self.durum, self.neden = "kapali", "Operasyon kipi hata verdi, aracı yeniden başlat"
            log.exception("Operasyon kipi hata verdi, kapatıldı")

    @property
    def acik(self):
        return self.durum == "suruyor"

    @property
    def g(self):
        return GOREV[self.ad]

    def _de(self, kim, metin):
        self.soz_no += 1
        self.soz.append({"no": self.soz_no, "kim": kim, "metin": metin})

    # ---- görev ----
    def engel(self, ad, now):
        """Görevin başlayamama nedeni ya da None."""
        p, t, g = self.p, self.p.isaret.tanici, GOREV[ad]
        if self.hata:
            return "Operasyon kipi hata verdi, aracı yeniden başlat"
        if p.gizlilik and p.gizlilik.acik:
            return gizlilik.KAPALI
        if (t.hata or t.kamera is None) and (n := t.neden(now)):
            return n
        if g["kit"] and p.kit != g["kit"]:
            return KIT_ISTER[g["kit"]]
        if p.isaret.ek.av.acik:
            return "Önce işaret avını bitir"
        if p.isaret.aktif:
            return f"Önce şunu bitir: {p.isaret.aktif.ad}"
        return None

    def basla(self, ad):
        if not isinstance(ad, str) or ad not in GOREV:
            return "İstek anlaşılmadı"
        now = self.saat()
        if self.acik:
            return "Önce süren görevi bitir"
        if n := self.engel(ad, now):
            return n
        self.ad, self.durum, self.neden, self.puan, self.yeni_rekor = ad, "suruyor", None, None, False
        L = list(range(1, self.g["hedef"] + 1))              # evdeki ilk işaretler: beşlik takım bütün görevlere yeter
        if self.g["sirali"]:
            self.karistir(L)
        self.sira, self.ara, self.hedef, self.bas = L, [], L[0], now
        self.anlik = self.iz = self._top = self._top_s = 0.0
        self._gor, self._son = {}, {}
        self.soz.clear()
        self._de(TELSIZ, self.g["basla"])
        self._de(ZIFYR, "Sebep?")
        self._de(TELSIZ, self.g["sebep"] or "Sebep satırı boş.")
        return None

    def _bitir(self, now, tamam, neden=None):
        self.durum, self.neden, self.son = "basarili" if tamam else "basarisiz", neden, now
        if not tamam:
            return
        g, ort = self.g, self._top / self._top_s if self._top_s else 0.0
        pay = 1 - (now - self.bas) / g["sure"] if g["sure"] else 1 - ort / 100
        self.puan = round(60 + 40 * max(0.0, min(1.0, pay)))
        self.yeni_rekor = self.puan > self.rekor.get(self.ad, -1)
        if self.yeni_rekor:
            self.rekor[self.ad] = self.puan
            if self.kayit:
                self.kayit.yaz({"rekor": self.rekor})
        self._de(TELSIZ, g["bitti"])

    def birak(self, neden=None):
        if self.acik:
            self.durum, self.neden = "kapali", neden

    def sec(self, no):
        """Sırayı sürücü (ya da mürettebat) belirler; sıralı görevde hedef değişmez."""
        if not self.acik:
            return "Süren görev yok"
        if self.g["sirali"]:
            return "Bu görevde sıra belli"
        if type(no) is not int or no not in self.sira or no in self.ara:
            return "Bu hedef listede yok"
        self.hedef = no
        self._gor.clear()                                    # yeni hedef baştan okutulur
        return None

    def gorunen(self, now):
        """Şimdiki hedef görünüyorsa uzaklığı (m), yoksa None."""
        t, x = self._son.get(self.hedef, (-1e9, None))
        return x if now - t < GOR_S else None

    def isaretle(self):
        now = self.saat()
        if not self.acik or not self.g["isaretle"]:
            return "Süren görev yok" if not self.acik else "Bu görevde işaretleme yok"
        if not self._okundu(now):
            return "Hedefe yaklaş, kamera görsün"
        if abs(self.p.v) > 0.05:
            return "İşaretlemek için dur"
        if self.g["sebep"] is None:
            self._de(ZIFYR, "İşaretlendi.")
            self._bitir(now, False, "Sebep satırı boştu. Sormadan işaretledin.")
        else:
            self._tamam(now)
        return None

    def hayir(self):
        """Sebebi yazılmamış emre verilecek cevap."""
        if not self.acik or self.g["sebep"] is not None:
            return "Süren görev yok" if not self.acik else "Bu emrin sebebi yazılı"
        now = self.saat()
        if not self._okundu(now):
            return "Önce hedefi gör, sonra karar ver"
        self._de(ZIFYR, "Hayır.")
        self._bitir(now, True)
        return None

    # ---- kamera (isaret_kip iş parçacığı) ----
    def gerekli(self, now):
        return self.acik

    def kare(self, t, bul, now):
        self._koru(self._kare, t, bul)

    def _kare(self, t, bul):
        if not self.acik:
            return
        for q in bul or []:
            no = q["no"] - TABAN
            if not 1 <= no <= EN_COK or no not in self.sira:
                continue
            x = math.hypot(q["x"], q["y"])
            if self._son.get(no, (None,))[0] == t and self._son[no][1] <= x:      # aynı karede iki tane: yakını
                continue
            self._son[no] = (t, x)
            if no == self.hedef and x <= OKU_M:
                g = self._gor.setdefault(no, [])
                if not g or t > g[-1]:
                    g.append(t)
                while t - g[0] > PENCERE_S:
                    g.pop(0)

    def _okundu(self, now):
        g = self._gor.get(self.hedef, [])
        return len(g) >= KARE and now - g[-1] < GOR_S

    # ---- sürüş döngüsü ----
    def adim(self, now, dt):
        if not self.acik:
            return
        p, g = self.p, self.g
        if p.gizlilik and p.gizlilik.acik:
            return self.birak(gizlilik.KAPALI)
        if p.isaret.ek.av.acik:
            return self.birak("İşaret avı başladı")
        if g["kit"] and p.kit != g["kit"]:
            return self.birak(KIT_ISTER[g["kit"]])
        ham = gurultu(p.v, p.battery.a_ham if p.battery.takili else None, p.out_t)
        self.anlik += (ham - self.anlik) * min(1.0, dt / SUZ_S)
        if abs(p.v) > 0.05:                                  # duran aracın sessizliği ortalamayı düzeltmesin
            self._top, self._top_s = self._top + self.anlik * dt, self._top_s + dt
        self.iz = max(0.0, min(100.0, self.iz + ((self.anlik - ESIK) * ARTIS if self.anlik > ESIK else -INIS) * dt))
        if g["iz"] and self.iz >= 100:
            return self._bitir(now, False, "Duyuldun")
        if now - self.bas > (g["sure"] or SURE_S):
            return self._bitir(now, False, "Süre doldu")
        if not g["isaretle"] and self._okundu(now):
            self._tamam(now)

    def _tamam(self, now):
        self.ara.append(self.hedef)
        kalan = [n for n in self.sira if n not in self.ara]
        self._gor.clear()
        if not kalan:
            return self._bitir(now, True)
        self.hedef = kalan[0]
        self._de(ZIFYR, f"{len(self.ara)} tamam, {len(kalan)} kaldı.")

    # ---- telefon ----
    def mesaj(self, d):
        i = d.get("is")
        f = {"basla": lambda: self.basla(d.get("gorev")), "sec": lambda: self.sec(d.get("no")), "isaretle": self.isaretle, "hayir": self.hayir,
             "birak": self.birak, "kapat": self._kapat}.get(i if isinstance(i, str) else None)
        return {"type": "operasyon", "hata": f() if f else "İstek anlaşılmadı"}

    def _kapat(self):
        """Sonucu kapat: görev listesine dön."""
        if not self.acik:
            self.durum, self.neden = "kapali", None

    def ozet(self):
        now = self.saat()
        d = {"durum": self.durum, "neden": self.neden, "gorevler": [
            {"id": k, "ad": g["ad"], "kit": g["kit"], "sebep": g["sebep"], "hedef": g["hedef"], "sure": g["sure"], "rekor": self.rekor.get(k), "engel": None if self.acik else self.engel(k, now)} for k, g in GOREV.items()]}
        if self.durum == "kapali":
            return d
        g, x = self.g, self.gorunen(now)
        return {**d, "gorev": self.ad, "ad": g["ad"], "sebep": g["sebep"], "sirali": g["sirali"], "isaretle": g["isaretle"], "sesli": g["iz"],
                "hedefler": [{"no": n, "tamam": n in self.ara} for n in self.sira], "hedef": self.hedef if self.acik else None, "uzak": None if x is None else round(x, 1),
                "okundu": self.acik and self._okundu(now), "sure": round((now if self.acik else self.son) - self.bas), "kalan": max(0, math.ceil(g["sure"] - (now - self.bas))) if g["sure"] and self.acik else None,
                "gurultu": round(self.anlik), "iz": round(self.iz), "puan": self.puan, "yeniRekor": self.yeni_rekor, "telsiz": list(self.soz)}

    def close(self):
        if self.kayit:
            self.kayit.kapat()


def kur(app, pilot, sim):
    import olcum_kaydi
    if not pilot.oz["operasyon_kipi"]["acik"] or pilot.isaret is None:
        return None
    o = pilot.operasyon = Operasyon(pilot, olcum_kaydi.klasor(sim).parent)
    oku = pilot.telemetry
    pilot.telemetry = lambda: {**oku(), "operasyon": o.ozet()}

    async def kapat(app):
        o.close()
    app.on_cleanup.append(kapat)
    return o
