# -*- coding: utf-8 -*-
"""Pil sağlık karnesi: iç direnç, kapasite ve hücre farkı kestirimi, pil başına geçmiş. Belge: ../olcum-kaydi.md § 3.

Yalnız okur ve kaydeder. Pil korumasına (Battery, koruma_pil.py) ve kalan süre hesabına (pil_sure.py) hiçbir değer vermez.
Direnç: gaz değişince akım sıçrar, gerilim çöker; R = −ΔV / ΔI, 0,25 sn arayla iki ham ölçümden. Ölçüm güç kartındadır: bulunan
sayı pil + kablo + fişin toplamıdır, mutlak değeri şarj cihazınınkinden büyük çıkar. Bu yüzden karne sayıya değil DEĞİŞİME bakar.
Yeterli ve tutarlı ölçüm yoksa sayı verilmez (None). Her pilin etiketinde bir kod vardır:
telefon etiketi okuyunca o pilin geçmişi açılır
(../saglik-gecmisi.md § 2). Şişme ve darbe ölçülemez; "pil sağlam" hiçbir yerde denmez."""
import collections
import logging
import math
import re
import secrets
import statistics

from kalici import Kalici

log = logging.getLogger("zifyr")
# Eşiklerin hepsi TAHMİN: gerçek pilde ilk on sürüşten sonra yeniden bakılacak
SICRAMA_A, ARA_S = 4.0, 0.6                                  # en küçük akım sıçraması; iki ölçüm arası en çok süre
EN_AZ_SICRAMA, DAGILMA = 12, 0.4                             # bir sürüşün sayılması için: sıçrama sayısı, çeyrekler arası / ortanca
YUZDE_ALT = 20                                               # boşa yakın pilde direnç kendiliğinden yükselir: sayılmaz
SURUS_GEREK = 3                                              # sayı gösterilmesi için sürüş; eğilim için bunun iki katı
SICAK_FARK = 7.0                                             # °C: bundan farklı sıcaklıktaki sürüşler karşılaştırılmaz
ARTIYOR, COK = 1.3, 1.6                                      # ilk sürüşlere göre direnç oranı
DINLEN_S, DINLEN_A = 20.0, 1.5                               # bu kadar süre bu akımın altında: gerilim oturmuş sayılır
KAP_YUZDE = 40                                               # kapasite için iki dinlenme arasındaki en az doluluk farkı
KAP_GEREK = 2
EN_COK_KAYIT, EN_COK_PIL = 200, 10
KOD_HARF, KOD_BOY = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789", 8    # etikette elle de okunur: I, O, 0, 1 yok
KOD = re.compile(f"[{KOD_HARF}]{{{KOD_BOY}}}")
AD_BOY = 24
YAZ_MAH = 200                                                # pil araç açıkken sökülürse en çok bu kadarı geçmişe girmez


def yeni_kod():
    return "".join(secrets.choice(KOD_HARF) for _ in range(KOD_BOY))


def ad_duzelt(ad):
    return " ".join("".join(c for c in ad if c.isprintable()).split())[:AD_BOY] if isinstance(ad, str) else ""


def _denetle(d):
    sayi = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)      # noqa: E731
    if not isinstance(d["aktif"], int) or not d["piller"]:
        raise ValueError("piller")
    for p in d["piller"]:
        if not isinstance(p["no"], int) or not all(sayi(x["r"]) and (x["c"] is None or sayi(x["c"])) for x in p["surus"]) \
                or not all(sayi(x["mah"]) for x in p["kap"]):
            raise ValueError("pil")
        # Etiketten önceki kayıtlarda yoktur. Etiket yazdırılınca diske geçer (etiket()).
        p.setdefault("kod", yeni_kod())
        for k, v in (("ad", ""), ("mah", 0.0), ("dusuk", None), ("sicak", None)):
            p.setdefault(k, v)
        if not KOD.fullmatch(p["kod"]) or p["ad"] != ad_duzelt(p["ad"]) or not sayi(p["mah"]) or not all(p[k] is None or sayi(p[k]) for k in ("dusuk", "sicak")):
            raise ValueError("etiket")
    if len({p["kod"] for p in d["piller"]}) != len(d["piller"]):
        raise ValueError("kod")
    if d["aktif"] not in [p["no"] for p in d["piller"]]:
        raise ValueError("aktif")
    return d


def direnc(ornek):
    """ornek: tek tek R değerleri (ohm). Dönüş: (ortanca, güvenilir mi)."""
    if len(ornek) < 4:
        return None, False
    a, m, u = statistics.quantiles(ornek, n=4)
    return m, len(ornek) >= EN_AZ_SICRAMA and 0.002 < m < 0.3 and (u - a) / m <= DAGILMA


class PilSaglik:
    def __init__(self, dizin, yuzde, hucre, kapasite_mah, saat=lambda: None):
        """yuzde: hücre gerilimi → %. saat(): duvar saati ya da None (ayarlanmamış)."""
        self.yuzde, self.hucre, self.kap, self.saat = yuzde, hucre, kapasite_mah, saat
        self.kayit = Kalici(dizin, "pil_saglik", _denetle)
        self.d = self.kayit.veri or {"aktif": 1, "piller": [self._yeni_pil(1)]}
        self.onayli = False                                  # açılıştan beri hangi pilin takıldığı söylendi mi
        self._sayac_t, self._mah, self._dusuk, self._sicak = None, 0.0, None, None
        self._sifirla()

    def _yeni_pil(self, no):
        return {"no": no, "saat": self.saat(), "surus": [], "kap": [], "kod": yeni_kod(), "ad": "", "mah": 0.0, "dusuk": None, "sicak": None}

    def _sifirla(self):
        self.once = None                                     # (an, V, A)
        self.r = collections.deque(maxlen=400)
        self.c = []
        self.dur_t = self.dolu = self.fark = None            # dolu: ilk oturmuş nokta (%, mAh)
        self.kap_mah = None
        self.t = None

    @property
    def pil(self):
        return next(p for p in self.d["piller"] if p["no"] == self.d["aktif"])

    # ---- izleme ----
    def adim(self, now, p):
        b = p.battery
        v, a = getattr(b, "v_ham", None), b.a_ham
        if v is None or a is None or b._t_prev == self.t:
            if a is None:
                self.once = None
            return
        self.t = b._t_prev
        self._say(b, a)
        if a < -0.1:                                         # şarj: doluluk noktası da geçersiz
            self.once = self.dur_t = self.dolu = None
            return
        o, self.once = self.once, (self.t, v, a)
        if o and self.t - o[0] <= ARA_S and abs(a - o[2]) >= SICRAMA_A and (b.pct or 0) >= YUZDE_ALT:
            self.r.append(-(v - o[1]) / (a - o[2]))
            c = b.ina.batt_temp() if hasattr(b.ina, "batt_temp") and not b.sim else None
            if c is not None:
                self.c.append(c)
        if a > DINLEN_A or abs(p.out_t) > 0.02:
            self.dur_t = None
            return
        self.dur_t = self.t if self.dur_t is None else self.dur_t
        if self.t - self.dur_t >= DINLEN_S:
            self._dinlendi(b, v, a)

    def _say(self, b, a):
        """Etikete yazılanlar: pilden çekilen, en düşük hücre gerilimi, en yüksek sıcaklık. Gerilim yumuşatılmıştır: tek ölçümlük çukur sayılmaz."""
        ara, self._sayac_t = 0.0 if self._sayac_t is None else self.t - self._sayac_t, self.t
        if 0 < ara <= 2.0:
            self._mah += max(0.0, a) * ara / 3.6
        if b.v is not None and a > 0:
            h = min(b.cells) if b.cells else b.v / self.hucre
            self._dusuk = h if self._dusuk is None else min(self._dusuk, h)
        c = b.ina.batt_temp() if hasattr(b.ina, "batt_temp") and not b.sim else None
        if c is not None:
            self._sicak = c if self._sicak is None else max(self._sicak, c)
        if self._mah >= YAZ_MAH:
            self._sakla()
            self.kayit.yaz(self.d)

    def _sakla(self):
        """Sayaçları takılı pile yazar. Dönüş: kayda değer bir şey var mıydı."""
        p, oldu = self.pil, self._mah >= 0.01 * self.kap
        if oldu:
            p["mah"] = round(p["mah"] + self._mah, 1)
            for k, v, f in (("dusuk", self._dusuk, min), ("sicak", self._sicak, max)):
                if v is not None:
                    p[k] = round(v if p[k] is None else f(p[k], v), 2)
            self._mah, self._dusuk, self._sicak = 0.0, None, None
        return oldu

    def _dinlendi(self, b, v, a):
        if b.cells and len(b.cells) > 1:
            self.fark = round(1000 * (max(b.cells) - min(b.cells)))
        m, iyi = direnc(self.r)
        y = self.yuzde((v + a * (m if iyi else 0.0)) / self.hucre)
        if self.dolu is None:
            self.dolu = (y, b.mah)
        elif self.dolu[0] - y >= KAP_YUZDE and b.mah > self.dolu[1]:
            self.kap_mah = (b.mah - self.dolu[1]) / (self.dolu[0] - y) * 100

    # ---- sürüş sonu ----
    def surus_bitti(self):
        """Ölçümler yeterliyse aktif pilin geçmişine bir satır ekler. Dönüş: eklendi mi."""
        m, iyi = direnc(self.r)
        s, pil, oldu, yaz = self.saat(), self.pil, False, self._sakla()
        if iyi:
            pil["surus"] = (pil["surus"] + [{"saat": s, "r": round(1000 * m, 1), "n": len(self.r), "fark": self.fark,
                                             "c": round(statistics.fmean(self.c), 1) if self.c else None}])[-EN_COK_KAYIT:]
            oldu = True
        if self.kap_mah is not None and 0.2 < self.kap_mah / self.kap < 1.5:
            pil["kap"] = (pil["kap"] + [{"saat": s, "mah": round(self.kap_mah)}])[-EN_COK_KAYIT:]
            oldu = True
        dolu = self.dolu if self.kap_mah is None else None   # araç kapanıp açılsa da pil aynı: doluluk noktası sürer
        self._sifirla()
        self.dolu = dolu
        if oldu or yaz:
            self.kayit.yaz(self.d)
        return oldu

    # ---- pil seçimi ----
    def yeni(self):
        """Yeni pil takıldı. Dönüş: None ya da hata."""
        self._sakla()
        bos = next((p for p in self.d["piller"] if not p["surus"] and not p["kap"] and not p["mah"]), None)
        if bos is None:
            if len(self.d["piller"]) >= EN_COK_PIL:
                return f"En çok {EN_COK_PIL} pil izlenir. Kullanmadığın birini sil"
            bos = self._yeni_pil(max(p["no"] for p in self.d["piller"]) + 1)
            self.d["piller"].append(bos)
        return self.sec(bos["no"])

    def sec(self, no):
        if type(no) is not int or no not in [p["no"] for p in self.d["piller"]]:
            return "Bu pil listede yok"
        self.onayli = True
        if no != self.d["aktif"]:
            self._sakla()                                    # şimdiye kadar çekilen, çıkan pile yazılır
            self._mah, self._dusuk, self._sicak = 0.0, None, None
            self.d["aktif"] = no
            self._sifirla()                                  # süren ölçüm öbür pile yazılmasın
            self.kayit.yaz(self.d)
        return None

    def sil(self, no):
        """Pilin geçmişini siler; tek pil kaldıysa boş bir pil bırakır."""
        kalan = [p for p in self.d["piller"] if type(no) is not int or p["no"] != no]
        if len(kalan) == len(self.d["piller"]):
            return "Bu pil listede yok"
        self.d["piller"] = kalan or [self._yeni_pil(no)]
        if self.d["aktif"] == no:
            self.d["aktif"] = self.d["piller"][-1]["no"]
            self._sifirla()
        self.kayit.yaz(self.d)
        return None

    # ---- etiket ----
    def bul(self, kod):
        return next((p for p in self.d["piller"] if p["kod"] == kod), None) if isinstance(kod, str) else None

    def adla(self, no, ad):
        p = next((p for p in self.d["piller"] if p["no"] == no), None)
        if p is None:
            return "Bu pil listede yok"
        p["ad"] = ad_duzelt(ad)
        self.kayit.yaz(self.d)
        return None

    def etiket(self, no):
        """Etikete basılacak kod. Diske de yazılır: yazdırılan kod bir sonraki açılışta değişmesin."""
        p = next((p for p in self.d["piller"] if p["no"] == no), None)
        if p is None:
            return None
        self.kayit.yaz(self.d)
        return p["kod"]

    def kartlar(self):
        """Sağlık geçmişi sayfasındaki pil listesi. Takılı pilde henüz kaydedilmemiş kullanım da sayılır."""
        l = []
        for p in self.d["piller"]:
            son, kap = [x["r"] for x in p["surus"][-SURUS_GEREK:]], [x["mah"] for x in p["kap"][-3:]]
            takili = p["no"] == self.d["aktif"]
            mah = p["mah"] + (self._mah if takili else 0)
            dusuk = min((x for x in (p["dusuk"], self._dusuk if takili else None) if x is not None), default=None)
            l.append({"no": p["no"], "kod": p["kod"], "ad": p["ad"], "takili": takili, "surus": len(p["surus"]), "ilk": p["saat"],
                      "son": next((x["saat"] for x in reversed(p["surus"]) if x["saat"] is not None), None), "dongu": round(mah / self.kap, 1),
                      "dusuk": dusuk and round(dusuk, 2), "sicak": p["sicak"], "egilim": self.egilim(p["surus"]),
                      "direnc": round(statistics.median(son), 1) if len(son) >= SURUS_GEREK else None,
                      "kapasite": round(100 * statistics.median(kap) / self.kap) if len(kap) >= KAP_GEREK else None})
        return l

    # ---- karne ----
    @staticmethod
    def egilim(surus):
        """Son üç sürüşün direnci, benzer sıcaklıktaki ilk üç sürüşünkiyle karşılaştırılır.
        durum: az (yeterli sürüş yok) | sicaklik (benzer sıcaklıkta sürüş yok) | sabit | artiyor | cok"""
        if len(surus) < 2 * SURUS_GEREK:
            return {"durum": "az", "kalan": 2 * SURUS_GEREK - len(surus)}
        son = surus[-SURUS_GEREK:]
        cs = [x["c"] for x in son if x["c"] is not None]
        eski = surus[:-SURUS_GEREK]
        if len(cs) == SURUS_GEREK and max(cs) - min(cs) <= SICAK_FARK:
            c = statistics.fmean(cs)
            eski = [x for x in eski if x["c"] is not None and abs(x["c"] - c) <= SICAK_FARK]
        elif cs:
            eski = []
        else:
            eski = [x for x in eski if x["c"] is None]       # sıcaklık hiç ölçülmüyor: karşılaştırma yapılır, ekranda söylenir
        if len(eski) < SURUS_GEREK:
            return {"durum": "sicaklik"}
        k = statistics.median(x["r"] for x in son) / statistics.median(x["r"] for x in eski[:SURUS_GEREK])
        return {"durum": "cok" if k >= COK else "artiyor" if k >= ARTIYOR else "sabit", "oran": round(100 * (k - 1)), "sicaklik": bool(cs)}

    def karne(self):
        pil, s = self.pil, self.pil["surus"]
        son = [x["r"] for x in s[-SURUS_GEREK:]]
        kap = [x["mah"] for x in pil["kap"][-3:]]
        m = statistics.median(kap) if len(kap) >= KAP_GEREK else None
        fark = next((x["fark"] for x in reversed(s) if x.get("fark") is not None), self.fark)
        return {"no": pil["no"], "piller": [{"no": p["no"], "surus": len(p["surus"])} for p in self.d["piller"]],
                "direnc": {"r": round(statistics.median(son), 1), "bel": max(1.0, round((max(son) - min(son)) / 2, 1))} if len(son) >= SURUS_GEREK else None,
                "surus": len(s), "gerek": SURUS_GEREK, "egilim": self.egilim(s), "fark": fark,
                "kapasite": None if m is None else {"mah": int(round(m, -2)), "yuzde": round(100 * m / self.kap)}, "anma": self.kap,
                "simdi": {"n": len(self.r), "gerek": EN_AZ_SICRAMA}, "gecmis": list(reversed(s))[:20],
                "kayit": self.kayit.durum, "yazHata": self.kayit.hata is not None}

    def kapat(self):
        self.surus_bitti()
        return self.kayit.kapat()
