# -*- coding: utf-8 -*-
"""Fan ve soğutma eğilimi: aynı yükte ve hava sıcaklığında kartlar eskisinden sıcak mı, fan aynı güçte daha mı yavaş? Belge: ../saglik-gecmisi.md § 1.

Bir ölçüm = bir dakika boyunca oturmuş akım ve sıcaklık. Kartın GİRİŞ HAVASININ üstüne çıktığı fark (°C) yazılır; hava sensörü yoksa yalnız fan devri.
Tıkalı filtre sıcaklığı, yıpranan fan devri değiştirir: ikisi ayrı söylenir, hangi parça olduğu iddia edilmez. Fanı yönetmez."""
import statistics

from egilim import Olcer, kiyas, sayi

# Eşiklerin hepsi TAHMİN (T): gerçek araçta ilk on sürüşten sonra yeniden bakılacak
PENCERE_S, ORNEK_S, BOSLUK_S = 60.0, 1.0, 3.0
AKIM_DILIM = (3.0, 8.0, 15.0)                                # A: bu sınırların böldüğü dört yük dilimi ayrı karşılaştırılır
ISI_OYNAMA, AKIM_OYNAMA = 3.0, 4.0                           # pencerede en çok sıcaklık (°C) ve akım çeyrek açıklığı (A)
FAN_EN_AZ = 0.30                                             # bu gücün altında devir karşılaştırılmaz: fan yeni kalkıyordur
FAN_PENCERE = 10                                             # bir sürüşün fan sayısı için ölçüm (sn)
HAVA_FARK = 8.0                                              # °C: bundan farklı havadaki sürüşler karşılaştırılmaz
SICAK_C, SICAK_ORAN = 6.0, 1.2                               # uyarı: en az 6 °C VE %20 daha çok ısınma
YAVAS = 0.8                                                  # uyarı: aynı güçte devrin %80'i ve altı
KARTLAR = {"F": "Ön kart", "M": "Ana kart", "R": "Arka kart", "Pi": "Raspberry Pi"}


def dilim(a):
    return str(sum(a >= x for x in AKIM_DILIM))


class Sogutma(Olcer):
    AD = "sogutma"

    def __init__(self, dizin, saat=lambda: None, pi_isi=lambda: None, kusur=None):
        """kusur: yalnız benzetim. {"filtre": ısınma katı, "fan": devir katı}"""
        self.pi_isi, self.kusur = pi_isi, kusur or {}
        super().__init__(dizin, saat)

    def satir_denetle(self, s):
        if not all(sayi(x) for k in s["isi"].values() for x in k.values()) or not all(sayi(x) for l in s["fan"].values() for x in l) \
                or not (s["hava"] is None or sayi(s["hava"])) or not {*s["isi"], *s["fan"]} <= set(KARTLAR):
            raise ValueError("sogutma")

    def sifirla(self):
        self.pencere, self.son, self.n = [], None, 0
        self.isi, self.fan, self.havalar = {}, {}, []
        self.hava_var = None                                 # None: daha bakılmadı

    # ---- izleme ----
    def olc(self, now, p):
        if self.son is not None and now - self.son < ORNEK_S:
            return
        ara, self.son = None if self.son is None else now - self.son, now
        if p.zones is None:
            return
        o = self.oku(p)
        for ad, (guc, devir) in o["fan"].items():
            if guc >= FAN_EN_AZ:                             # devir güçle doğru orantılı sayılır (T); aynı eğride kaldığı için kayma küçüktür
                self.fan.setdefault(ad, [[] for _ in devir])
                for l, d in zip(self.fan[ad], devir):
                    l.append(d / guc)
        self.hava_var = o["hava"] is not None
        if o["hava"] is None or o["a"] is None or ara is None or ara > BOSLUK_S:
            self.pencere = []
            return
        self.pencere.append(o)
        if len(self.pencere) * ORNEK_S >= PENCERE_S:
            self._olcum(self.pencere)
            self.pencere = []

    def oku(self, p):
        """Şu anki {"hava", "a", "isi": {kart: °C}, "fan": {kart: (güç 0…1, [devir])}}; susan kart hiç yer almaz."""
        z = {k: v for k, v in p.zones.z.items() if v["online"]}
        hava = z["M"].get("air") if "M" in z and p.zones.ops.get("sht40") else None      # giriş havası ANA KART'ta (zifyr.AIR_IN_ZONE)
        isi = {k: v["temp"] for k, v in z.items() if v["temp"] is not None}
        if (c := self.pi_isi()) is not None:
            isi["Pi"] = c
        f, d = self.kusur.get("filtre", 1.0), self.kusur.get("fan", 1.0)
        if hava is not None:
            isi = {k: hava + (c - hava) * f for k, c in isi.items()}
        return {"hava": hava, "a": p.battery.a_ham, "isi": isi,
                "fan": {k: (v["fan"] / 255, [r * d for r in v["rpm"]]) for k, v in z.items() if v["fan"] is not None and v["rpm"]}}

    def _olcum(self, w):
        a = [o["a"] for o in w]
        c = statistics.quantiles(a, n=4)
        if c[2] - c[0] > AKIM_OYNAMA:
            return
        hava, d = statistics.fmean(o["hava"] for o in w), dilim(statistics.fmean(a))
        for ad in KARTLAR:
            t = [o["isi"].get(ad) for o in w]
            if None in t or max(t) - min(t) > ISI_OYNAMA:
                continue
            self.isi.setdefault(ad, {}).setdefault(d, []).append(statistics.fmean(t) - hava)
            self.n += 1
        self.havalar.append(hava)

    def oturum(self):
        isi = {ad: {d: round(statistics.median(l), 1) for d, l in k.items()} for ad, k in self.isi.items()}
        fan = {ad: [round(statistics.median(l)) for l in k] for ad, k in self.fan.items() if len(k[0]) >= FAN_PENCERE}
        if not isi and not fan:
            return None
        return {"hava": round(statistics.fmean(self.havalar), 1) if self.havalar else None, "isi": isi, "fan": fan}

    # ---- karne ----
    @staticmethod
    def _benzer(s, son):
        h = [x["hava"] for x in son if x["hava"] is not None]
        return s["hava"] is not None and len(h) == len(son) and abs(s["hava"] - statistics.fmean(h)) <= HAVA_FARK

    def kartlar(self):
        s, l = self.d["surus"], []
        for ad, yazi in KARTLAR.items():
            isi = [kiyas(s, lambda x, d=d: x["isi"].get(ad, {}).get(d), self._benzer) for d in sorted({d for x in s for d in x["isi"].get(ad, {})})]
            var = [k for k in isi if k["durum"] == "var"]
            if var:                                          # en çok kötüleşen yük dilimi konuşur
                e = max(var, key=lambda k: k["fark"])
                isi_k = {**e, "sonuc": "sicak" if e["fark"] >= SICAK_C and e["son"] >= SICAK_ORAN * e["ilk"] else "sabit"}
            else:
                isi_k = next((k for k in isi if k["durum"] == "kosul"), None) or min(isi, key=lambda k: k["kalan"], default=None)
            n = max((len(x["fan"].get(ad, ())) for x in s), default=0)
            fan = [kiyas(s, lambda x, i=i: x["fan"][ad][i] if len(x["fan"].get(ad, ())) > i and x["fan"][ad][i] > 0 else None) for i in range(n)]
            for k in fan:
                if k["durum"] == "var":
                    k["sonuc"] = "yavas" if k["oran"] <= YAVAS else "sabit"
            if isi_k or fan:
                l.append({"ad": yazi, "isi": isi_k, "fan": fan})
        return l

    def karne(self):
        k = self.kartlar()
        return {**self.ortak(), "kartlar": k, "hava": self.hava_var, "simdi": self.n,
                "uyari": any((x["isi"] or {}).get("sonuc") == "sicak" or any(f.get("sonuc") == "yavas" for f in x["fan"]) for x in k)}
