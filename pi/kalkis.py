# -*- coding: utf-8 -*-
"""Zifyr kalkış ışığı: beş kırmızı sırayla yanar, rastgele bir an sonra söner; gazın araca geldiği ana kadar geçen süre ölçülür.

Araca komut vermez, gazı ne açar ne keser: kalkış gazı aracın o anki hız sınırında kalır, STOP ve bütün engeller önce gelir.
Erken gaz da durdurulmaz, yalnız "erken kalktın" diye yazılır (../tur-araclari.md).

Süreye karışan gecikme: telefondaki gaz araca kablosuz gelir. Araç gidiş dönüşü ölçer (koruma.Baglanti), yarısını düşer ve sonucu
yaklaşık der; ölçemediyse düşmez, bunu da söyler. Araca bağlı kolda kablosuz pay ölçülmez."""
import random

LAMBA, ARALIK_S = 5, 0.8
BEKLE_S = (0.6, 3.0)                                         # beşi de yandıktan sonra sönmeye kadar: tahmin edilemesin
HABER_S = 0.25                                               # telefona sönme anı bu kadar önce bildirilir ki iki ışık birlikte sönsün
SON_S, HAREKET_S = 3.0, 1.5                                  # söndükten sonra gaz ve teker beklenen süre
GAZ = 0.05
ERKEN_S = 0.1                                                # bundan kısa tepkiyi insan veremez: ışığı görmeden basmıştır
KIRMIZI = (1.0, 0.03, 0.0)


class Kalkis:
    """durum: kapali | isik | sondu | bitti. rastgele: sınamada sabitlenir."""

    def __init__(self, rastgele=None, yolla=None):
        self.rg = rastgele or random.SystemRandom().uniform
        self.yolla = yolla or (lambda d: None)               # ekranlara hemen giden ileti (telemetri 0,2 sn'de bir)
        self.durum, self.no, self.sonuc, self.neden = "kapali", 0, None, None
        self.bas = self.sonme = 0.0
        self.haber = False
        self.en_iyi, self.sayi = None, 0

    @property
    def acik(self):
        return self.durum in ("isik", "sondu")

    def baslat(self, now):
        self.durum, self.sonuc, self.neden, self.haber = "isik", None, None, False
        self.no += 1
        self.bas = now + 0.6                                 # düğmeden parmağını çekip gaza geçsin
        self.sonme = self.bas + ARALIK_S * (LAMBA - 1) + self.rg(*BEKLE_S)
        self.yolla({"evre": "isik", "no": self.no, "aralik_ms": round(ARALIK_S * 1000), "bas_ms": 600, "lamba": LAMBA})

    def iptal(self, neden=None):
        if self.acik:
            self.durum, self.neden, self.sonuc = "kapali", neden, None
            self.yolla({"evre": "iptal", "no": self.no})

    def yanan(self, now):
        """Yanan lamba sayısı (0…5)."""
        if self.durum != "isik" or now >= self.sonme:
            return 0
        return max(0, min(LAMBA, int((now - self.bas) / ARALIK_S + 1e-9) + 1)) if now >= self.bas else 0

    def gaz(self, now, t, kaynak, gidis_donus_ms=None):
        """Sürücünün gaz komutu araca ulaştı (Pilot.command'dan, komutun geldiği anda)."""
        if not self.acik or t <= GAZ or (self.sonuc and "tepki_ms" in self.sonuc):
            return
        if now < self.sonme:
            self.sonuc = {"tur": "erken", "once_ms": round((self.sonme - now) * 1000)}
            return self._bitir()
        ham = now - self.sonme
        pay = gidis_donus_ms / 2000 if kaynak == "ws" and gidis_donus_ms is not None else None
        net = max(0.0, ham - (pay or 0.0))
        self.durum = "sondu"
        self.sonuc = {"tur": "erken" if net < ERKEN_S else "tamam", "tepki_ms": round(net * 1000), "ham_ms": round(ham * 1000),
                      "pay_ms": None if pay is None else round(pay * 1000), "kol": kaynak == "pad", "teker_ms": None}
        self._t = now
        if self.sonuc["tur"] == "erken":
            self.sonuc["once_ms"] = None                     # söndükten sonra ama insanın yetişemeyeceği kadar çabuk
            return self._bitir()

    def adim(self, now, v=None, neden=None):
        """Sürüş döngüsünden (50 Hz). v: tekerden ölçülen hız (yoksa None), neden: kalkışı bozan engel."""
        if not self.acik:
            return
        if neden:
            return self.iptal(neden)
        if self.durum == "isik":
            if not self.haber and now >= self.sonme - HABER_S:
                self.haber = True
                self.yolla({"evre": "sonecek", "no": self.no, "kalan_ms": round((self.sonme - now) * 1000)})
            if now >= self.sonme:
                self.durum = "sondu"
        if self.durum != "sondu":
            return
        if self.sonuc is None:
            if now - self.sonme > SON_S:
                self.sonuc = {"tur": "yok"}
                self._bitir()
        else:
            if v is not None and v > 0.1:
                self.sonuc["teker_ms"] = round((now - self._t) * 1000)
            if self.sonuc["teker_ms"] is not None or v is None or now - self._t > HAREKET_S:
                self._bitir()

    def _bitir(self):
        self.durum = "bitti"
        s = self.sonuc
        if s["tur"] == "tamam":
            self.sayi += 1
            s["rekor"] = self.en_iyi is not None and s["tepki_ms"] < self.en_iyi
            self.en_iyi = s["tepki_ms"] if self.en_iyi is None else min(self.en_iyi, s["tepki_ms"])
        self.yolla({"evre": "bitti", "no": self.no})

    def isik(self, out, px, now, engel, parlak=1.0, yon=0):
        """Ön bandı beş parçaya bölüp doldurur; yalnız "v" bölgesine dokunur. engel: kilit, dörtlü ya da uyarı yanıyor:
        onların ışığı olduğu gibi kalır. Arkadaki fren ve burundaki uyarı bölgelerine hiç yazılmaz.
        yon: sinyal verilen taraf (−1 / 1); o yarı sinyalin kalır."""
        if self.durum != "isik" or engel or now >= self.sonme:
            return out
        n = self.yanan(now)
        return [(tuple(c * parlak for c in KIRMIZI) if min(LAMBA - 1, int((q[4] + 1) / 2 * LAMBA)) < n else (0.0, 0.0, 0.0)) if q[0] == "v" and not (yon and q[1] == yon) else c0
                for c0, q in zip(out, px)]

    def ozet(self, now):
        return {"durum": self.durum, "no": self.no, "yanan": self.yanan(now), "lamba": LAMBA, "sonuc": self.sonuc if self.durum == "bitti" else None,
                "neden": self.neden, "en_iyi": self.en_iyi, "sayi": self.sayi}
