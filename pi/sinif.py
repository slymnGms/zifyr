# -*- coding: utf-8 -*-
"""Sınıf modu (../egitim.md): öğretmen sırayı, süreyi ve hızı yönetir; öğrenci kendi telefonundan blok programı gönderir, araç birer birer çalıştırır.

Çocuk verisi tutulmaz: ad sorulmaz, takma adı araç verir; her şey bellektedir, sınıf kapanınca ya da araç kapanınca silinir, günlüğe yazılmaz.
Öğrenci (yetki.OGRENCI) süremez, aracı açamaz, START veremez: yalnız program gönderir ve kendi sırasını görür. STOP herkese açıktır.
Programı öğretmen, düğmeyi basılı tutarak çalıştırır (kosu.py)."""
import hmac
import secrets

from blok import HIZ, denetle
from yetki import OGRENCI, Hata, Oturum

EN_COK, SURE_SN = 32, 3 * 3600           # öğrenci sayısı, sınıfın en uzun süresi
SURELER = (15, 30, 60, 120)              # bir programın süresi (sn)
RENK = ("Mavi", "Yeşil", "Sarı", "Turuncu")
HAYVAN = ("Tilki", "Baykuş", "Yunus", "Kaplumbağa", "Kirpi", "Sincap", "Penguen", "Kartal")


class Sinif:
    def __init__(self, y, sec=secrets):
        self.y, self.sec = y, sec
        self.kod = self.bitis = None
        self.ogrenci, self.sira = {}, []                     # Oturum → {"ad", "program", "durum", "sonuc"}; sıradakiler (Oturum)
        self.sure, self.hiz, self.calisan = 30, "yavas", None

    @property
    def acik(self):
        return self.kod is not None

    # ---- öğretmen ----
    def ac(self):
        if not self.acik:
            self.kod, self.bitis = f"{self.sec.randbelow(10 ** 6):06d}", self.y.saat() + SURE_SN

    def kapat(self):
        self.kod = self.bitis = None
        for o in list(self.ogrenci):
            self.y.bitir(o, "sinif")
        self.ogrenci, self.sira = {}, []

    def ayar(self, sure=None, hiz=None):
        if sure is not None:
            if isinstance(sure, bool) or sure not in SURELER:
                return "Süreyi listeden seç."
            self.sure = sure
        if hiz is not None:
            if not isinstance(hiz, str) or hiz not in HIZ:
                return "Hızı listeden seç."
            self.hiz = hiz

    def bul(self, kimlik):
        return next((o for o in self.ogrenci if o.kimlik == kimlik), None)

    def cikar(self, kimlik):
        o = self.bul(kimlik)
        if o is None:
            return "Bu öğrenci listede yok."
        self.y.bitir(o, "cikarildi")
        self._temizle()

    def one_al(self, kimlik):
        o = self.bul(kimlik)
        if o not in self.sira:
            return "Bu öğrencinin sırada programı yok."
        self.sira.remove(o)
        self.sira.insert(0, o)

    def siradan_al(self, kimlik):
        o = self.bul(kimlik)
        if o not in self.sira:
            return "Bu öğrencinin sırada programı yok."
        self.geri_cek(o)

    def basla(self, kimlik=None):
        """Sıradaki (ya da seçilen) program → (Oturum, program) ya da None. Sonucu bitti() yazar."""
        self._temizle()
        o = self.bul(kimlik) if kimlik else self.sira[0] if self.sira else None
        if o not in self.sira:
            return None
        self.sira.remove(o)
        self.calisan = o
        self.ogrenci[o].update(durum="calisiyor", sonuc=None)
        return o, self.ogrenci[o]["program"]

    def bitti(self, o, sonuc):
        self.calisan = None
        if o in self.ogrenci:
            self.ogrenci[o].update(durum="bitti", sonuc=sonuc)

    # ---- öğrenci ----
    def katil(self, kod, ip):
        y = self.y
        if y.sinir.dolu(ip):
            raise Hata("cok", "Çok fazla deneme oldu. Bir dakika bekle.", 429)
        self._temizle()
        temiz = "".join(c for c in str(kod)[:32] if c in "0123456789")
        if not self.acik or not hmac.compare_digest(temiz, self.kod):
            y.sinir.yanlis(ip)
            raise Hata("yanlis", "Kod yanlış ya da sınıf kapalı. Öğretmenin ekranındaki koda bak.", 403)
        if len(self.ogrenci) >= EN_COK:
            raise Hata("dolu", f"Sınıf dolu, en çok {EN_COK} öğrenci katılır.", 409)
        var = {d["ad"] for d in self.ogrenci.values()}
        ad = self.sec.choice([a for a in (f"{r} {h}" for r in RENK for h in HAYVAN) if a not in var])
        o = Oturum(OGRENCI, y.arac, ad=ad, kamera=False, bitis=self.bitis)
        self.ogrenci[o] = {"ad": ad, "program": None, "durum": "bos", "sonuc": None}
        return y._ekle(o), o

    def gonder(self, o, d):
        """Yeni program eskisinin yerini alır; sıradaki yeri değişmez."""
        k = self.ogrenci.get(o)
        if k is None:
            raise Hata("yok", "Sınıf kapandı.", 409)
        if o is self.calisan:
            raise Hata("calisiyor", "Programın şu an çalışıyor. Bitince yenisini gönder.", 409)
        k.update(program=denetle(d), durum="sirada", sonuc=None)
        if o not in self.sira:
            self.sira.append(o)

    def geri_cek(self, o):
        if o in self.sira:
            self.sira.remove(o)
            self.ogrenci[o].update(durum="bos", program=None)

    # ---- durum ----
    def _temizle(self):
        if self.acik and self.y.saat() >= self.bitis:
            self.kapat()
        for o in [x for x in self.ogrenci if not self.y.gecerli(x)]:
            self.ogrenci.pop(o)
            if o in self.sira:
                self.sira.remove(o)

    def ozet(self):
        self._temizle()
        if not self.acik:
            return {"acik": False}
        yer = {o: i + 1 for i, o in enumerate(self.sira)}
        return {"acik": True, "kod": self.kod, "sure": self.sure, "hiz": self.hiz, "sureler": SURELER,
                "ogrenciler": [{"id": o.kimlik, "ad": d["ad"], "durum": d["durum"], "yer": yer.get(o), "blok": say(d["program"]), "program": d["program"] if o in yer else None, "sonuc": d["sonuc"]}
                               for o, d in sorted(self.ogrenci.items(), key=lambda x: yer.get(x[0], 99))]}

    def ben(self, o):
        self._temizle()
        d = self.ogrenci.get(o)
        if d is None:
            return {"acik": False}
        return {"acik": True, "ad": d["ad"], "durum": d["durum"], "yer": self.sira.index(o) + 1 if o in self.sira else None, "sonuc": d["sonuc"], "sure": self.sure, "hiz": self.hiz}


def say(program):
    def n(liste):
        return sum(1 + n(b.get("ic", ())) + n(b.get("degilse", ())) for b in liste)
    return n(program["bloklar"]) if program else 0
