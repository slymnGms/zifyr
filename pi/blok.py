# -*- coding: utf-8 -*-
"""Blok programı: çocuğun dizdiği komutların dili ve yorumlayıcısı (../egitim.md). Komut kartları (kart.py) ve sınıf modu (sinif.py) de bunu kullanır.

Program yalnız veridir (JSON); araca kod gönderilmez. Yorumlayıcı ölçüm alır, gaz ve direksiyon isteği verir; aracı kendisi sürmez.
İstek kosu.py üzerinden Python kumandasının yolundan geçer (program.Program.isle): aynı yetki, aynı hız tavanı, aynı STOP.
Web sunucusuna, saate ve Pilot'a bağımlı değildir."""
import math

EN_COK, DERIN, KEZ = 100, 4, (2, 10)     # blok sayısı, iç içe geçme, tekrar
ADIM_SINIR = 1000                        # tekrarlar açılınca çalışacak blok: iç içe tekrar programı bitmez hâle getirmesin
CM, DERECE, SN, ENGEL_CM = (10, 500), (15, 360), (1, 30), (40, 140)
HIZ = {"yavas": 0.30, "orta": 0.50}      # m/sn; ikisi de en düşük kipin (≈ 1,2 m/sn) altında
RENK = {"beyaz": "#ffffff", "kirmizi": "#ff0000", "yesil": "#00ff00", "mavi": "#0000ff", "sari": "#ffc800"}
YAKIN = 0.35                             # m: hareket, asistanın durduğu yerden (≈ 25 cm) önce biter
FREN = 0.45                              # m/sn²: gaz bırakılınca yavaşlama (tahmin; benzetimde ölçüldü)
TAKIL_SN = 3.0                           # gaz varken bu kadar sn yol almazsa program biter


class ProgramHatasi(ValueError):
    """Program çalıştırılamaz; metin ekranda gösterilir."""


def _sayi(b, ad, sinir, ne):
    v = b.get(ad)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not sinir[0] <= v <= sinir[1]:
        raise ProgramHatasi(f"{ne} {sinir[0]} ile {sinir[1]} arasında olmalı.")
    return round(v)


def denetle(d):
    """Dışarıdan gelen program → yalnız bilinen alanları taşıyan kopyası. Bilinmeyen her şey reddedilir."""
    liste = d.get("bloklar") if isinstance(d, dict) else None
    if not isinstance(liste, list):
        raise ProgramHatasi("Program okunamadı.")
    adet = 0

    def gez(liste, derin):
        nonlocal adet
        if not isinstance(liste, list):
            raise ProgramHatasi("Program okunamadı.")
        if derin > DERIN:
            raise ProgramHatasi(f"Bloklar en çok {DERIN} kat iç içe olabilir.")
        out, toplam = [], 0
        for b in liste:
            adet += 1
            if adet > EN_COK:
                raise ProgramHatasi(f"Program en çok {EN_COK} blok olabilir.")
            b = b if isinstance(b, dict) else {}
            tur, y, n = b.get("b"), {"b": b.get("b")}, 1
            if tur in ("ileri", "geri"):
                y["cm"] = _sayi(b, "cm", CM, "Mesafe (cm)")
            elif tur == "don":
                if b.get("yon") not in ("sol", "sag"):
                    raise ProgramHatasi("Dönüş sağa ya da sola olmalı.")
                y["yon"], y["derece"] = b["yon"], _sayi(b, "derece", DERECE, "Dönüş (derece)")
            elif tur == "bekle":
                y["sn"] = _sayi(b, "sn", SN, "Bekleme (sn)")
            elif tur == "engele":
                y["cm"] = _sayi(b, "cm", ENGEL_CM, "Engele kalan (cm)")
            elif tur == "isik":
                if not isinstance(b.get("renk"), str) or b["renk"] not in RENK:
                    raise ProgramHatasi("Işık rengi listeden seçilmeli.")
                y["renk"] = b["renk"]
            elif tur == "hiz":
                if not isinstance(b.get("hiz"), str) or b["hiz"] not in HIZ:
                    raise ProgramHatasi("Hız yavaş ya da orta olmalı.")
                y["hiz"] = b["hiz"]
            elif tur == "tekrar":
                y["kez"] = _sayi(b, "kez", KEZ, "Tekrar")
                y["ic"], n = gez(b.get("ic", []), derin + 1)
                n = 1 + y["kez"] * n
            elif tur == "eger":
                y["cm"] = _sayi(b, "cm", ENGEL_CM, "Engel uzaklığı (cm)")
                y["ic"], a = gez(b.get("ic", []), derin + 1)
                y["degilse"], c = gez(b.get("degilse", []), derin + 1)
                n = 1 + max(a, c)
            elif tur not in ("sondur", "dur"):
                raise ProgramHatasi("Programda bilinmeyen bir blok var.")
            toplam += n
            out.append(y)
        return out, toplam
    out, toplam = gez(liste, 1)
    if not out:
        raise ProgramHatasi("Program boş. Önce bir blok ekle.")
    if toplam > ADIM_SINIR:
        raise ProgramHatasi(f"Tekrarlarla birlikte {toplam} adım oluyor, en çok {ADIM_SINIR}. Tekrar sayısını azalt.")
    return {"bloklar": out}


class Bitti(Exception):
    """Program kendi isteğiyle ya da çözülemeyen bir nedenle biter. tamam: hata sayılmaz."""

    def __init__(self, neden, tamam=False):
        super().__init__(neden)
        self.neden, self.tamam = neden, tamam


class Kosucu:
    """adim(ölçüm, t) → (gaz, direksiyon). Ölçüm: program.Program.veri(). Bittiğinde `bitti` = (neden, tamam)."""

    def __init__(self, program, tavan_mps, hiz_ust="orta"):
        self.tavan, self.ust = max(0.1, tavan_mps), HIZ[hiz_ust]
        self.hiz = min(HIZ["yavas"], self.ust)
        self.no, self.isik, self.bitti, self.not_ = None, None, None, None      # çalışan bloğun sırası, istenen ışık ({bölge: …}), sonuç, son not
        self.o, self.t, self.t0 = {}, 0.0, None
        self.x = self.y = self.aci = self.gidilen = 0.0      # programın başladığı yere göre (m, rad; y sağa artı): ekrandaki iz ve kart yerleri
        self._yol = self._yon = None
        self._geri, self._isaret, self._bas_t = False, (0.0, 0.0), 0.0
        self._kat, self.yapilan, self._sira = 0.0, 0, 0
        self._akis = self._kos(program)

    # ---- dış arayüz ----
    def adim(self, o, t):
        if self.bitti:
            return 0.0, 0.0
        if self.t0 is None:
            self.t0 = t
        self._konum(o)
        self.o, self.t = o, t
        try:
            return next(self._akis)
        except StopIteration:
            self.bitti = ("Program bitti", True)
        except Bitti as b:
            self.bitti = (b.neden, b.tamam)
        return 0.0, 0.0

    def _konum(self, o):
        yol, yon = o.get("yol"), o.get("yon")
        d = yol - self._yol if yol is not None and self._yol is not None else 0.0
        a = math.radians(yon - self._yon) if yon is not None and self._yon is not None else 0.0
        self._yol, self._yon = yol if yol is not None else self._yol, yon if yon is not None else self._yon
        self.aci += a
        d = abs(d)
        self.gidilen += d
        if self._geri:
            d = -d
        self.x += d * math.cos(self.aci - a / 2)
        self.y += d * math.sin(self.aci - a / 2)

    # ---- program ----
    def _kos(self, program):
        yield from self._dur_bekle()                         # gaz önce sıfırda görülür (yetki.py nötr kuralı)
        yield from self._dizi(self._numarala(program["bloklar"]))
        yield from self._dur_bekle()

    def _numarala(self, liste):
        """Blokların ekrandaki sırası: yukarıdan aşağı, içtekiler dahil."""
        out = []
        for b in liste:
            b = {**b, "no": self._sira}
            self._sira += 1
            for k in ("ic", "degilse"):
                if k in b:
                    b[k] = self._numarala(b[k])
            out.append(b)
        return out

    def _dizi(self, liste):
        for b in liste:
            self.no = b.get("no")
            self.yapilan += 1
            tur = b["b"]
            if tur == "tekrar":
                for _ in range(b["kez"]):
                    yield from self._dizi(b["ic"])
                    yield 0.0, 0.0                           # boş tekrar bir tur bile sürmezse döngü kilitlenmesin
            elif tur == "eger":
                on = self.o.get("on")
                yield from self._dizi(b["ic"] if on is not None and on * 100 <= b["cm"] else b["degilse"])
            else:
                yield from self.blok(b)

    def blok(self, b):
        tur = b["b"]
        if tur == "ileri":
            yield from self._duz(b["cm"] / 100, 1)
        elif tur == "geri":
            yield from self._duz(b["cm"] / 100, -1)
        elif tur == "engele":
            yield from self._duz(6.0, 1, b["cm"] / 100)
        elif tur == "don":
            yield from self._don(b["derece"], 1 if b["yon"] == "sag" else -1)
        elif tur == "bekle":
            son = self.t + b["sn"]
            while self.t < son:
                yield 0.0, 0.0
        elif tur == "isik":
            self.isik = {k: {"renk": RENK[b["renk"]]} for k in ("on", "kaput")}
            yield 0.0, 0.0
        elif tur == "sondur":
            self.isik = {"on": None, "kaput": None}
            yield 0.0, 0.0
        elif tur == "hiz":
            self.hiz = min(HIZ[b["hiz"]], self.ust)
            yield 0.0, 0.0
        elif tur == "dur":
            yield from self._dur_bekle()
            raise Bitti("Bitir komutunda durdu", True)

    # ---- hareketler ----
    def _gaz(self, hedef, yon):
        """İstenen hız (m/sn) → gaz: önden hesap + ölçülen hıza göre düzeltme. Birim: en düşük kipin payı (−1…1)."""
        v = abs(self.o.get("hiz") or 0.0)
        self._kat = max(-0.15, min(0.25, self._kat + (hedef - v) * 0.04))
        return yon * max(0.12, min(0.6, hedef / self.tavan + self._kat))

    def _engelde(self, yon, ara=YAKIN):
        o, d = self.o, self.o.get("on" if yon > 0 else "arka")
        return d is not None and d <= ara or o.get("asistan") == "stop" and self.t - self._bas_t > 0.6      # ilk anda yazı önceki hareketindir

    def _hareket(self, yon):
        """Hareket boyunca ortak denetim: ölçüm var mı, araç takıldı mı. Her turda çağrılır."""
        if self.o.get("yol") is None or self.o.get("hiz") is None:
            raise Bitti("Araç yolunu ölçemiyor")
        if self.gidilen > self._isaret[0] + 0.03:
            self._isaret = (self.gidilen, self.t)
        elif self.t - self._isaret[1] > TAKIL_SN:
            raise Bitti("Araç ilerlemiyor")

    def _basla(self, yon):
        self._geri, self._kat, self._isaret, self._bas_t = yon < 0, 0.0, (self.gidilen, self.t), self.t

    def _duz(self, m, yon, ara=None):
        """m kadar düz git; önü kapanırsa hareket biter, program sonraki blokla sürer. ara: engele bu kadar kala dur."""
        self._basla(yon)
        bas, yon0 = self.gidilen, self.aci
        while True:
            self._hareket(yon)
            kalan, v = m - (self.gidilen - bas), abs(self.o.get("hiz") or 0.0)
            pay = v * v / (2 * FREN) + 0.02
            if ara is not None and (e := self.o.get("on")) is not None:
                kalan = min(kalan, e - ara)
            if kalan <= pay:
                break
            if self._engelde(yon, YAKIN + pay if ara is None else 0.0):
                self.not_ = "Önü kapalı, durdu" if yon > 0 else "Arkası kapalı, durdu"
                break
            hedef = min(self.hiz, max(0.18, math.sqrt(2 * 0.2 * kalan)))
            sapma = math.remainder(self.aci - yon0, math.tau)
            yield self._gaz(hedef, yon), max(-0.4, min(0.4, -2.0 * sapma * yon))
        yield from self._dur_bekle()

    def _don(self, derece, taraf):
        if self.o.get("yon") is None:
            raise Bitti("Araç dönüşünü ölçemiyor")
        self._basla(1)
        bas, son, tson, hizi = self.aci, self.aci, self.t, 0.0
        while True:
            self._hareket(1)
            donen = math.degrees(self.aci - bas) * taraf
            if self.t > tson:
                hizi += 0.3 * (abs(math.degrees(self.aci - son)) / (self.t - tson) - hizi)
                son, tson = self.aci, self.t
            v = abs(self.o.get("hiz") or 0.0)
            if donen + hizi * v / (2 * FREN) >= derece:       # gaz bırakılınca da dönmeyi sürdürür
                break
            if self._engelde(1, YAKIN):
                self.not_ = "Dönecek yer yok, durdu"
                break
            yield self._gaz(min(self.hiz, 0.35), 1), float(taraf)
        yield from self._dur_bekle(taraf)

    def _dur_bekle(self, s=0.0):
        n, son = 0, self.t + 5.0
        while n < 4:
            yield 0.0, s
            n = n + 1 if abs(self.o.get("hiz") or 0.0) < 0.03 else 0
            if self.t > son:
                raise Bitti("Araç durmadı, yokuşta olabilir")
        self._geri = False
