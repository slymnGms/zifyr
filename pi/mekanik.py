# -*- coding: utf-8 -*-
"""Titreşimden mekanik uyarı: gevşek teker, eğik mil, dengesizlik. Belge: ../olcum-kaydi.md § 4.

Yalnız okur ve "kontrol et" der; gaza, frene, direksiyona hiçbir değer vermez. Neyin bozuk olduğunu bilmez, iddia da etmez.
Yöntem: ivmenin TEKERİN HER TURUNDA yinelenen payı ayıklanır (zaman değil dönüş açısı üstünden Fourier). Bozuk zemin bütün
frekanslara yayılır: iki yandaki frekansların gücü çıkarılınca geriye yalnız dönen parçanın izi kalır. Mutlak sayı anlamsızdır (IMU'nun
yeri, lastik, gövde); aynı hız diliminde, araç sağlamken alınan ize göre DEĞİŞİME bakılır. Saat ve örnekler dışarıdan verilir."""
import collections
import logging
import math
import statistics

from kalici import Kalici

log = logging.getLogger("zifyr")
# Eşiklerin hepsi TAHMİN (T): gerçek araçta ilk beş sürüşten sonra yeniden bakılacak
PENCERE_TUR = 12                                             # bir ölçüm: tekerin 12 turu (Ø 100 mm'de 3,8 m)
KOMSU = (-0.45, -0.3, 0.3, 0.45)                             # zemin gürültüsünün okunduğu komşu dönüş katları
DILIM = tuple(range(2, 10))                                  # hız dilimleri: 2–3 … 9–10 m/sn
F_EN_COK = 38.0                                              # Hz: kartın IMU süzgeci 44 Hz'te keser
OYNAMA, DONUS_DPS = 0.20, 40.0                               # pencerede en çok hız oynaması; düz gidiş sınırı
TEMEL_GEREK, OGREN_SURUS = 40, 5                             # bir dilimin sağlam izi için ölçüm; iz bu kadar sürüşte öğrenilir
SIMDI_GEREK = 12                                             # karar için bu sürüşte, aynı dilimde
EMIN = 4.0                                                   # fark, ölçümün kendi belirsizliğinin bu kadar katını geçmeden uyarı yok
KAT, PAY_G = 2.0, 0.03                                       # uyarı: sağlam izin iki katı VE en az 0,03 g fazlası
GECMIS = 60
AD = {"teker": "Teker turuyla yinelenen titreşim", "mil": "Orta mil turuyla yinelenen titreşim"}


def _denetle(d):
    sayi = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)      # noqa: E731
    if type(d["surus"]) is not int or not isinstance(d["gecmis"], list) or set(d["temel"]) != set(AD):
        raise ValueError("mekanik")
    for k in d["temel"].values():
        if not all(h.isdigit() and l and all(map(sayi, l)) for h, l in k.items()):
            raise ValueError("temel")
    if d["uyari"] is not None and (d["uyari"]["ad"] not in AD or not sayi(d["uyari"]["kat"]) or not sayi(d["uyari"]["guc"]) or type(d["uyari"]["hiz"]) is not int):
        raise ValueError("uyari")
    if not all(sayi(x["kat"]) for x in d["gecmis"]):
        raise ValueError("gecmis")
    return d


class Pencere:
    """Tekerin n turu boyunca seçilen dönüş katlarının genliği. Toplamlar yürüyerek alınır: örnek başına iş sabittir."""

    def __init__(self, katlar, n=PENCERE_TUR):
        self.katlar, self.n = katlar, n
        self.sifirla()

    def sifirla(self):
        self.tur = self.agirlik = self.t = 0.0
        self.top = [[0.0] * 4 for _ in self.katlar]          # yan ve dikey ivmenin cos / sin toplamları
        self.en_az, self.en_cok = math.inf, 0.0

    def ekle(self, dt, v, tur_m, ay, az):
        """Dönüş: pencere dolduysa (ortalama hız, [kat başına genlik² g²]), değilse None."""
        dtur = v * dt / tur_m
        self.tur += dtur
        self.t += dt
        self.en_az, self.en_cok = min(self.en_az, v), max(self.en_cok, v)
        if self.en_cok - self.en_az > OYNAMA * self.en_cok:
            self.sifirla()
            return None
        w = (0.5 - 0.5 * math.cos(2 * math.pi * min(1.0, self.tur / self.n))) * dtur      # Hann: yer çekimi payı komşulara sızmasın
        self.agirlik += w
        az -= 1.0
        for k, s in zip(self.katlar, self.top):
            a = 2 * math.pi * k * self.tur
            c, i = w * math.cos(a), w * math.sin(a)
            s[0] += ay * c
            s[1] += ay * i
            s[2] += az * c
            s[3] += az * i
        if self.tur < self.n:
            return None
        o = 4 / self.agirlik ** 2
        sonuc = self.tur * tur_m / self.t, [o * sum(x * x for x in s) for s in self.top]
        self.sifirla()
        return sonuc


class Mekanik:
    def __init__(self, dizin, tur_m, mil_kat, ts=0.01, saat=lambda: None):
        """tur_m: tekerin bir turda aldığı yol; mil_kat: orta milin teker turu başına dönüşü (bilinmiyorsa None); ts: IMU örnek aralığı."""
        self.tur_m, self.ts, self.saat = tur_m, ts, saat
        self.kat = {"teker": 1.0, **({"mil": mil_kat} if mil_kat else {})}
        self.olculur = ts <= 0.011                           # 20 Hz'lik USB kutusu bu frekansları göremez
        self.kuyruk = collections.deque(maxlen=200)          # surucu_yardim.py her IMU örneğini buraya da bırakır
        self.dinle = None                                    # sarsinti.py aynı örnekleri buradan alır: f(dt, örnek, hız)
        self.p = Pencere([m + k for m in self.kat.values() for k in (0.0, *KOMSU)])
        self.kayit = Kalici(dizin, "mekanik", _denetle)
        self.d = self.kayit.veri or self._yeni()
        self.an = self._guc = None
        self._surus_sifirla()

    @staticmethod
    def _yeni():
        return {"surus": 0, "temel": {k: {} for k in AD}, "uyari": None, "gecmis": []}

    def _surus_sifirla(self):
        self.p.sifirla()
        self.simdi = {k: {} for k in AD}                     # dilim → son ölçümler
        self.soylendi, self.n = False, 0

    def ogreniyor(self):
        tamam = any(len(l) >= TEMEL_GEREK for l in self.d["temel"]["teker"].values())
        return self.d["surus"] < OGREN_SURUS or not tamam

    # ---- izleme (sürüş döngüsü) ----
    def adim(self, now, p):
        g, self._guc = self._guc, p.power.state
        if g not in (None, "off") and self._guc == "off":
            self.surus_bitti()
        h = p.yardim.h if p.yardim else None
        uygun = (self.olculur and h is not None and not p.yardim.bozuk and p.speed_src != "model" and DILIM[0] <= p.v < DILIM[-1] + 1
                 and abs(math.degrees(h.wz)) < DONUS_DPS and not h.kesik and not h.m["patinaj"].on and not h.m["savrulma"].on)
        while self.kuyruk:
            self.ornek(*self.kuyruk.popleft(), p.v, uygun)
        bos = not p.notice or now - p.notice[1] >= 4.0       # ekrandaki başka bir bildirimin üstüne yazma
        if self.d["uyari"] and not self.soylendi and self.d["uyari"]["yeni"] and bos:
            self.soylendi, self.d["uyari"]["yeni"] = True, False
            p.notice = ("Titreşim arttı, dur ve tekerleri kontrol et", now)

    def ornek(self, t, s, v, uygun=True):
        ara, self.an = None if self.an is None else t - self.an, t
        if ara is None or not -0.25 < ara < 0.25:
            self.p.sifirla()
            return
        dt = max(0.2 * self.ts, self.ts + 0.1 * (ara - self.ts))       # USB örnekleri toplu gelir (hareket.py ile aynı)
        self.an = t - ara + dt
        if self.dinle:
            self.dinle(dt, s, v)
        if not uygun:
            self.p.sifirla()
            return
        r = self.p.ekle(dt, v, self.tur_m, s["ay"], s["az"])
        if r:
            self._olcum(*r)

    def _olcum(self, v, guc):
        dilim, b = int(v), 1 + len(KOMSU)
        self.n += 1
        for i, (ad, kat) in enumerate(self.kat.items()):
            if (kat + KOMSU[-1]) * v / self.tur_m > F_EN_COK:
                continue
            g = guc[i * b:(i + 1) * b]
            x = g[0] - statistics.fmean(g[1:])               # zeminin payı çıkar; işaretli kalır ki ortalaması yukarı kaymasın
            self.simdi[ad].setdefault(dilim, collections.deque(maxlen=TEMEL_GEREK)).append(x)
            self._karar(ad, dilim)

    @staticmethod
    def _guc_se(l):
        """(ortalama genlik², onun standart hatası). Bozuk zeminde hata büyür, karar kendiliğinden gecikir."""
        return statistics.fmean(l), statistics.stdev(l) / math.sqrt(len(l))

    def _kiyas(self, ad, dilim):
        """{kat, artti, normal}; ölçüm yetmiyorsa None. İkisi de False: fark var mı yok mu belli değil."""
        t, s = self.d["temel"][ad].get(str(dilim), ()), self.simdi[ad].get(dilim, ())
        if len(t) < TEMEL_GEREK or len(s) < SIMDI_GEREK:
            return None
        (tg, th), (g, h) = self._guc_se(t), self._guc_se(s)
        iz, simdi = math.sqrt(max(0.0, tg)), math.sqrt(max(0.0, g))
        ust = math.sqrt(max(0.0, tg + 2 * th))               # sağlam izin olabilecek en büyük değeri: sınır ona göre
        sinir = max(KAT * ust, ust + PAY_G) ** 2
        return {"kat": round(min(99.0, simdi / max(iz, PAY_G / 2)), 1), "guc": g, "hata": h,
                "artti": g - EMIN * h > sinir, "normal": g + 2 * h < sinir}

    def _karar(self, ad, dilim):
        k, u = self._kiyas(ad, dilim), self.d["uyari"]
        if k is None:
            return
        kat = k["kat"]
        if k["artti"] and (u is None or u["ad"] == ad and u["hiz"] == dilim and kat > u["kat"]):
            if u is None:
                log.warning("titreşim arttı: %s, %d–%d m/sn, %.1f kat", ad, dilim, dilim + 1, kat)
            self.d["uyari"] = {"ad": ad, "hiz": dilim, "kat": kat, "guc": k["guc"], "saat": self.saat(), "yeni": u["yeni"] if u else True}
        elif u and u["ad"] == ad and u["hiz"] == dilim and (
                k["normal"] or k["guc"] + EMIN * k["hata"] < u["guc"] / 4):          # genlik uyarıdakinin yarısının altında
            log.info("titreşim eski düzeyine döndü: %s", ad)
            self.d["uyari"] = None

    # ---- sürüş sonu ----
    def surus_bitti(self):
        """Öğrenme sürüyorsa bu sürüşün ölçümleri sağlam ize girer. Uyarı veren sürüşten iz öğrenilmez."""
        if not self.n:
            self._surus_sifirla()
            return False
        if self.ogreniyor() and self.d["uyari"] is None:
            for ad, d in self.simdi.items():
                for dilim, l in d.items():
                    t = self.d["temel"][ad].setdefault(str(dilim), [])
                    if len(t) < TEMEL_GEREK:
                        t.extend([float(f"{x:.3g}") for x in l][:TEMEL_GEREK - len(t)])
        self.d["surus"] += 1
        k = [x["kat"] for ad, d in self.simdi.items() for h in d if (x := self._kiyas(ad, h)) and (x["artti"] or x["normal"])]
        if k:
            self.d["gecmis"] = (self.d["gecmis"] + [{"saat": self.saat(), "kat": max(k), "uyari": self.d["uyari"] is not None}])[-GECMIS:]
        self._surus_sifirla()
        self.kayit.yaz(self.d)
        return True

    # ---- sahibin işleri ----
    def kontrol(self):
        """Tekerlere bakıldı: uyarı kalkar, iz aynı kalır. Titreşim sürerse yeni sürüşte yeniden uyarır."""
        self.d["uyari"] = None
        self._surus_sifirla()
        self.kayit.yaz(self.d)

    def yeni_iz(self):
        """Lastik, jant ya da aktarma değişti: iz baştan öğrenilir, geçmiş kalır."""
        self.d = {**self._yeni(), "gecmis": self.d["gecmis"]}
        self._surus_sifirla()
        self.kayit.yaz(self.d)

    def karne(self):
        satir = []
        for ad in AD:
            for h in sorted({int(x) for x in self.d["temel"][ad]} | set(self.simdi[ad])):
                k, t = self._kiyas(ad, h), self.d["temel"][ad].get(str(h), ())
                satir.append({"ad": ad, "hiz": h, "temel": len(t) >= TEMEL_GEREK, "n": len(self.simdi[ad].get(h, ())),
                              "kat": k["kat"] if k and k["artti"] else None,
                              "sonuc": None if k is None else "artti" if k["artti"] else "normal" if k["normal"] else "belirsiz"})
        u = self.d["uyari"]
        return {"durum": "olculmez" if not self.olculur else "artti" if u else "ogreniyor" if self.ogreniyor() else "izliyor",
                "uyari": u and {k: u[k] for k in ("ad", "hiz", "kat", "saat")}, "surus": self.d["surus"], "gerek": OGREN_SURUS, "simdi": SIMDI_GEREK,
                "satir": satir, "gecmis": list(reversed(self.d["gecmis"]))[:20], "kayit": self.kayit.durum, "yazHata": self.kayit.hata is not None}

    def kapat(self):
        self.surus_bitti()
        return self.kayit.kapat()
