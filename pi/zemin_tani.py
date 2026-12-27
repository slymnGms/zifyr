# -*- coding: utf-8 -*-
"""Zemini titreşimden tanıma (../kendi-surus.md): halı, parke ya da asfalt. Uygun sürüş karakterini ÖNERİR, kendisi değiştirmez.

Dikey ivmenin iki bandına bakılır: yavaş salınım (halının tüyü, yolun dalgası) ve hızlı titreşim (asfaltın tanesi). İkisi de hızla
büyüdüğü için hıza bölünür. Baştaki izler TAHMİNDİR (T); sahibi "bu halı" deyip birkaç metre sürünce o zeminin izi araçta ölçülenle
değişir. Islak ya da tozlu zemini ayıramaz: titreşim tutuşu göstermez. Bu yüzden Kaygan seçiliyken daha hızlı bir karakter hiç
önerilmez; Halı'dan Normal'e geçiş de yalnız iki zemin de araçta öğretildiyse önerilir."""
import collections
import math

from kalici import Kalici

ZEMIN = {"hali": "hali", "parke": "kaygan", "asfalt": "normal"}         # zemin: önerilen karakter
DIKKAT = {"normal": 0, "eco": 0, "hali": 1, "kaygan": 2}     # büyüğü daha temkinli (karakter.py asistan değerleri)
FABRIKA = {"hali": (-2.75, -2.65), "parke": (-2.75, -3.45), "asfalt": (-1.60, -2.70)}      # (T) ln(hızlı / (v + 0,2)), ln(yavaş / (v + 0,2)), g
SACILMA = 0.25                                               # bir ölçümün olağan sapması (ln)
V, OYNAMA = (0.5, 3.0), 0.5                                  # m/sn; pencerede en çok hız farkı
DILIM = (1.2, 2.0)                                           # öğretilen iz bu hız dilimlerinde ayrı saklanır
PENCERE_S, OTUR_S = 1.5, 0.4
YAVAS_HZ, ARA_HZ = 1.5, 9.0
UZAK, ORAN = 3.0, 0.6                                        # en yakın iz bundan uzaksa ya da ikinciye bu kadar yakınsa: belirsiz
SON, COGUNLUK = 5, 4
OGREN_N, OGREN_S = 8, 120.0


def _denetle(v):
    iz = {}
    for ad, d in v["iz"].items():
        if ad not in ZEMIN:
            raise ValueError("zemin")
        iz[ad] = {str(int(k)): [float(x) for x in q] for k, q in d.items()}
        if not iz[ad] or not all(k in ("0", "1", "2") and len(q) == 2 and all(math.isfinite(x) and -12 < x < 3 for x in q) for k, q in iz[ad].items()):
            raise ValueError("iz")
    return {"iz": iz}


class ZeminTani:
    def __init__(self, dizin, ts=0.01):
        self.ts = ts
        self.olculur = ts <= 0.011                           # 20 Hz'lik USB kutusu hızlı titreşimi göremez (mekanik.py ile aynı)
        self.a = tuple(1 - math.exp(-2 * math.pi * f * ts) for f in (YAVAS_HZ, ARA_HZ))
        self.kayit = Kalici(dizin, "zemin-tani", _denetle)
        self.iz = (self.kayit.veri or {"iz": {}})["iz"]
        self.yavas = self.orta = 0.0
        self.v, self.uygun, self.ogrenen, self.sustur, self._guc = 0.0, False, None, None, None
        self._pencere()
        self._unut()

    def _pencere(self):
        self.n, self.sure, self.h2, self.l2, self.vt, self.en_az, self.en_cok = 0, 0.0, 0.0, 0.0, 0.0, math.inf, 0.0

    def _unut(self):
        self.son, self.tur, self.kesin = collections.deque(maxlen=SON), None, False

    # ---- sürüş döngüsü ----
    def adim(self, now, p):
        g, self._guc = self._guc, p.power.state
        if g not in (None, "off") and self._guc == "off":    # araç kapandı: başka yerde açılabilir
            self._unut()
            self.sustur = None
        h, self.v = p.yardim.h, abs(p.v)
        self.uygun = (self.olculur and not p.yardim.bozuk and h.taze(now) and p.speed_src != "model" and V[0] <= self.v < V[1] and abs(h.vdot) < 1.0
                      and abs(math.degrees(h.wz)) < 40 and not h.kesik and not h.m["patinaj"].on and not h.m["savrulma"].on)
        if self.ogrenen and now - self.ogrenen["t"] > OGREN_S:
            self.ogrenen = None

    def ornek(self, _t, s):
        """surucu_yardim.imu_dinle: her IMU örneği (100 Hz). Süzgeçler hep yürür, ölçüm yalnız uygunken toplanır."""
        az = s.get("az")
        if not isinstance(az, (int, float)) or not math.isfinite(az):
            return
        az -= 1.0
        self.yavas += (az - self.yavas) * self.a[0]
        self.orta += (az - self.orta) * self.a[1]
        if not self.uygun:
            return self._pencere() if self.sure else None
        self.sure += self.ts
        if self.sure < OTUR_S:
            return
        self.en_az, self.en_cok = min(self.en_az, self.v), max(self.en_cok, self.v)
        if self.en_cok - self.en_az > OYNAMA:
            return self._pencere()
        self.n += 1
        self.h2 += (az - self.orta) ** 2
        self.l2 += (self.orta - self.yavas) ** 2
        self.vt += self.v
        if self.sure >= OTUR_S + PENCERE_S:
            v = self.vt / self.n
            q = tuple(math.log(max(1e-5, math.sqrt(x / self.n)) / (v + 0.2)) for x in (self.h2, self.l2))
            self._pencere()
            self.sure = OTUR_S
            self._olcum(v, q)

    # ---- karar ----
    @staticmethod
    def dilim(v):
        return sum(v >= x for x in DILIM)

    def _uzaklik(self, ad, v, q):
        d, k = self.iz.get(ad), self.dilim(v)
        iz = d[min(d, key=lambda x: abs(int(x) - k))] if d else FABRIKA[ad]
        return math.dist(q, iz) / SACILMA

    def bak(self, v, q):
        """Tek ölçümün zemini ya da None (belirsiz)."""
        L = sorted((self._uzaklik(ad, v, q), ad) for ad in ZEMIN)
        return L[0][1] if L[0][0] < UZAK and L[0][0] < ORAN * L[1][0] else None

    def _olcum(self, v, q):
        if (o := self.ogrenen) is not None:
            o["n"].append((self.dilim(v), q))
            if len(o["n"]) >= OGREN_N:
                self._ogrendi(o)
            return
        self.son.append(self.bak(v, q))
        for ad in {*self.son}:
            if self.son.count(ad) >= COGUNLUK and ad != self.tur:
                self.tur, self.sustur = ad, None
        self.kesin = self.tur in self.iz and len(self.iz) > 1

    def _ogrendi(self, o):
        d = {}
        for k in {k for k, _ in o["n"]}:
            L = [q for i, q in o["n"] if i == k]
            d[str(k)] = [round(sum(q[j] for q in L) / len(L), 3) for j in (0, 1)]
        self.iz = {**self.iz, o["ad"]: d}
        self.ogrenen = None
        self._unut()
        self.kayit.yaz({"iz": self.iz})

    def oneri(self, secili):
        """Önerilen karakter ya da None."""
        if self.tur is None or self.tur == self.sustur or secili not in DIKKAT:
            return None
        k = ZEMIN[self.tur]
        fark = DIKKAT[k] - DIKKAT[secili]
        return k if fark > 0 or fark < 0 and secili != "kaygan" and self.kesin else None

    # ---- telefondan ----
    def ogren(self, ad, now):
        """Dönüş: başlayamadıysa neden."""
        if not self.olculur:
            return "Bu hareket sensörü titreşimi ölçemiyor"
        if not isinstance(ad, str) or ad not in ZEMIN:
            return "Geçersiz istek"
        self.ogrenen = {"ad": ad, "n": [], "t": now}
        self._pencere()
        return None

    def sil(self):
        self.iz, self.ogrenen = {}, None
        self._unut()
        self.kayit.yaz({"iz": {}})

    def ozet(self, secili):
        o = self.ogrenen
        return {"olculur": self.olculur, "tur": self.tur, "kesin": self.kesin, "oneri": self.oneri(secili), "ogretilen": sorted(self.iz),
                "ogreniyor": None if o is None else {"ad": o["ad"], "pay": round(len(o["n"]) / OGREN_N, 2)}}
