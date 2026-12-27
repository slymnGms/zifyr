# -*- coding: utf-8 -*-
"""Zifyr işaret avı: odaya dağıtılan numaralı işaretler istenen sırayla bulunup kameraya okutulur, süre tutulur.

Araca hiç dokunmaz: sürücü kendi sürer, asistan ve STOP her zamanki gibi çalışır (../tur-araclari.md).
Okutma kuralı: işaret okuma uzaklığının içinde ve kısa süre arka arkaya görülmeli; geçerken göze takılan işaret sayılmaz."""
import random

TABAN, EN_AZ, EN_COK = 20, 3, 10                             # 21 → 1. av işareti … 30 → 10.
OKU_M, KARE, PENCERE_S = 1.5, 3, 0.6
YANLIS_ARA_S = 3.0                                           # aynı yanlış işaret bu kadar gözden kaybolmadan yeniden sayılmaz
EN_COK_S = 900.0                                             # unutulursa kamera tanıması açık kalmasın
IPUCU_HARF = 60
NOLAR = range(TABAN + 1, TABAN + EN_COK + 1)


def ipucu_temiz(d):
    """{"3": "koltuğun arkası"} → {3: "…"}; bilinmeyen numara ve yazı olmayan değer atılır."""
    out = {}
    for k, v in (d if isinstance(d, dict) else {}).items():
        if isinstance(v, str) and str(k).isdigit() and 1 <= int(k) <= EN_COK and (m := " ".join(v.split())[:IPUCU_HARF].strip()):
            out[int(k)] = m
    return out


class Av:
    """durum: kapali | suruyor | bitti"""

    def __init__(self, rastgele=None, kayit=None):
        self.karistir = (rastgele or random.SystemRandom()).shuffle
        self.kayit = kayit                                   # kalici.Kalici: rekorlar ve son ayar; yoksa yalnız bellekte
        v = kayit.veri if kayit and isinstance(kayit.veri, dict) else {}
        self.rekor = {k: x for k, x in (v.get("rekor") or {}).items() if isinstance(x, int)}
        self.ipucu, self.adet, self.karisik = ipucu_temiz(v.get("ipucu")), 5, True
        if isinstance(v.get("adet"), int):
            self.adet = max(EN_AZ, min(EN_COK, v["adet"]))
        self.karisik = v.get("karisik") is not False
        self.durum, self.sira, self.ara = "kapali", [], []
        self.neden = self.olay = None
        self.bas = self.sure = 0.0
        self.yanlis, self.no, self.onceki, self.olay_no = 0, 0, None, 0
        self._gor, self._son, self._yanlis_t = {}, {}, {}

    @property
    def acik(self):
        return self.durum == "suruyor"

    @property
    def hedef(self):
        return self.sira[len(self.ara)] if self.acik else None

    def ayarla(self, adet=None, karisik=None, ipucu=None):
        if self.acik:
            return
        if isinstance(adet, int) and not isinstance(adet, bool):
            self.adet = max(EN_AZ, min(EN_COK, adet))
        if isinstance(karisik, bool):
            self.karisik = karisik
        if isinstance(ipucu, dict):
            self.ipucu = ipucu_temiz(ipucu)
        self._sakla()

    def _sakla(self):
        if self.kayit:
            self.kayit.yaz({"rekor": self.rekor, "ipucu": {str(k): v for k, v in self.ipucu.items()}, "adet": self.adet, "karisik": self.karisik})

    def baslat(self, now):
        self.sira = list(range(1, self.adet + 1))
        if self.karisik:
            self.karistir(self.sira)
        self.durum, self.bas, self.ara, self.yanlis, self.olay, self.neden = "suruyor", now, [], 0, None, None
        self._gor, self._son, self._yanlis_t = {}, {}, {}
        self.no += 1

    def birak(self, neden=None):
        if self.acik:
            self.durum, self.neden = "kapali", neden

    def kapat(self):
        """Sürücü bitirdi ya da sonucu kapattı: hazırlık ekranına dön."""
        self.durum, self.neden = "kapali", None

    def _bildir(self, tur, no):
        self.olay_no += 1
        self.olay = {"sira": self.olay_no, "tur": tur, "no": no}

    def kare(self, t, bul):
        """İşlenen her kare; t: karenin çekildiği an."""
        if not self.acik or bul is None:
            return
        gorulen = {}
        for q in bul:
            no = q["no"] - TABAN
            if no in self.sira and (no not in gorulen or q["x"] < gorulen[no]):
                gorulen[no] = q["x"]
        for no, x in gorulen.items():
            self._son[no] = (t, x)
            if x > OKU_M:
                continue
            g = self._gor.setdefault(no, [])
            g.append(t)
            while t - g[0] > PENCERE_S:
                g.pop(0)
            if len(g) < KARE:
                continue
            if no == self.hedef:
                g.clear()
                self._bulundu(t, no)
                return                                       # aynı karedeki öteki işaret yeni sıranın kuralıyla bakılmayı bekler
            if no in self.sira[:len(self.ara)]:              # zaten okutulmuş: yanlış sayılmaz
                continue
            if t - self._yanlis_t.get(no, float("-inf")) > YANLIS_ARA_S:
                self.yanlis += 1
                self._bildir("yanlis", no)
            self._yanlis_t[no] = t

    def _bulundu(self, t, no):
        self.ara.append(t - self.bas)
        self._yanlis_t.clear()
        if len(self.ara) < len(self.sira):
            h = self.hedef
            self._yanlis_t[no] = t
            self._gor.pop(h, None)                           # yeni hedef baştan okutulur: önceki kareleri sayılmaz
            return self._bildir("bulundu", no)
        self.sure, self.durum = self.ara[-1], "bitti"
        k, ms = f"{len(self.sira)}{'k' if self.karisik else 's'}", round(self.sure * 1000)
        self.onceki = self.rekor.get(k)
        if self.onceki is None or ms < self.onceki:
            self.rekor[k] = ms
            self._sakla()
        self._bildir("bitti", no)

    def adim(self, now, neden=None):
        if not self.acik:
            return
        if neden:
            self.birak(neden)
        elif now - self.bas > EN_COK_S:
            self.birak("15 dakika doldu")

    def ozet(self, now):
        o = {"durum": self.durum, "no": self.no, "adet": self.adet, "karisik": self.karisik, "neden": self.neden, "olay": self.olay, "yanlis": self.yanlis,
             "rekor": self.rekor.get(f"{self.adet}{'k' if self.karisik else 's'}")}
        if self.durum == "kapali":
            return {**o, "ipucu": {str(k): v for k, v in self.ipucu.items()}}
        ms = [round(x * 1000) for x in self.ara]
        o.update(bulunan=len(ms), toplam=len(self.sira), sure=round((now - self.bas if self.acik else self.sure) * 1000))
        if self.acik:
            t, x = self._son.get(self.hedef, (None, None))
            o.update(hedef=self.hedef, ipucuYazi=self.ipucu.get(self.hedef), uzak=round(x, 1) if t is not None and now - t < 0.6 else None,
                     gorulduS=None if t is None or now - t < 0.6 else round(now - t))
        else:
            o.update(ara=[{"no": n, "ms": b - a} for n, a, b in zip(self.sira, [0] + ms, ms)], onceki=self.onceki)
        return o
