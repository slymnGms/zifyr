# -*- coding: utf-8 -*-
"""Kamerada sanal pist (../sanal-pist.md): 81–84 numaralı levhalar 1–4. kapıdır. Telefon kapıyı, oku ve engeli kamera görüntüsüne çizer.

Çizim yalnız görülen kapıya bağlıdır: levha GORUNME_S'den uzun görülmediyse kapı ekrandan kalkar. Kapıdan geçiş, levha görüşten çıktıktan
sonra tekerden hesaplanır. Aracı hiç etkilemez: gaz() yoktur. Önde gerçek bir şey varken sanal engel çizilmez, kapı soluklaşır:
sahte engel gerçeği örtmesin."""
import math

from yaris_yer import Levha, gor

NO = (81, 82, 83, 84)
EN_M, BOY_M = 1.2, 0.6                                       # kapının genişliği ve yüksekliği; levha sağ direktir
GORUNME_S, UNUT_M = 0.8, 5.0
ENGEL = {"ileri": 1.3, "yan": 0.3, "en": 0.4, "boy": 0.25}   # kapının ortasından; tek kapıda sağda, çift kapıda solda
CEZA_S, GERCEK_M = 2.0, 1.5                                  # ölçülen gerçek engel bundan yakınsa sanal engel çizilmez
GOVDE_M = 0.163


class SanalPist:
    ad = "sanal"

    def __init__(self, pilot, yer, ayar=None, saat=None):
        self.p, self.yer, self.saat = pilot, yer, saat
        self.engel, self.en_iyi, self.sira, self.olay = True, None, 0, None
        if ayar:
            self.ayarla(ayar)
        self.birak()

    def ayarla(self, d):
        if not isinstance(d.get("engel"), bool):
            return "Ayar kabul edilmedi"
        self.engel = d["engel"]

    def birak(self):
        self.acik, self.kapi, self.engeller = False, {}, []
        self.bas = self.son = self.fark = self.beklenen = None
        self.turlar, self.sayi, self.ceza, self.gecersiz = 0, None, 0.0, False

    def ac(self):
        self.birak()
        self.acik, self.en_iyi = True, None

    def _de(self, yazi):
        self.sira, self.olay = self.sira + 1, yazi

    def gerekli(self, now):
        return self.acik

    def kare(self, t, bul, now):
        if not self.acik:
            return
        for b in bul:
            if b["no"] in NO and (q := gor(self.yer, t, b)):
                L = self.kapi.get(b["no"])
                if L is None or math.hypot(q[0] - L.X, q[1] - L.Y) > 1.0:
                    self.kapi = {**self.kapi, b["no"]: Levha(*q, t)}
                else:
                    L.kat(*q, t)

    # ---- geçiş ----
    def adim(self, now, dt):
        if not self.acik:
            return
        for no, L in list(self.kapi.items()):
            k, yan = L.kalan(self.yer)
            if k > UNUT_M or k < -1.0:
                self.kapi = {n: q for n, q in self.kapi.items() if n != no}
            elif k <= 0 and L.n >= 2:
                self.kapi = {n: q for n, q in self.kapi.items() if n != no}
                self._gec(NO.index(no) + 1, 0.0 < yan < EN_M, L, now)
        for e in list(self.engeller):
            f, r = self.yer.araca(e["X"], e["Y"])
            if f < -0.6 or f > 4.0:
                self.engeller.remove(e)
            elif -0.3 < f < ENGEL["en"] / 2 and abs(r) < ENGEL["en"] / 2 + GOVDE_M:
                self.engeller.remove(e)
                if self.bas is not None:
                    self.ceza += CEZA_S
                    self._de("Sanal engele çarptın, +2 sn")

    def _gec(self, i, icinden, L, now):
        if not icinden:
            if self.bas is not None:
                self.gecersiz = True
            self._de(f"{i}. kapının dışından geçtin")
            return
        if self.engel:
            self.engeller = [*self.engeller, self._engel(i, L)][-3:]
        if i == 1:
            self._tur(now)
            self.beklenen = 2
        elif self.bas is not None:
            if i != self.beklenen:
                self.gecersiz = True
                self._de(f"{i}. kapı sırasından önce geldi")
            else:
                self._de(f"{i}. kapı")
            self.beklenen = i + 1

    def _tur(self, now):
        if self.bas is not None:
            sayi = (self.beklenen or 2) - 1                  # bu turda geçilen son kapı
            if self.sayi and sayi != self.sayi:
                self.gecersiz = True
            if self.gecersiz:
                self._de("Tur sayılmadı, kapı atlandı")
            else:
                self.sayi, self.turlar = sayi, self.turlar + 1
                self.son = round((now - self.bas + self.ceza) * 1000)
                self.fark = None if self.en_iyi is None else self.son - self.en_iyi
                self.en_iyi = self.son if self.en_iyi is None else min(self.en_iyi, self.son)
                self._de(f"Tur {self.turlar} bitti")
        else:
            self._de("Tur 1 başladı")
        self.bas, self.ceza, self.gecersiz = now, 0.0, False

    @staticmethod
    def _engel(i, L):
        c, s = math.cos(L.a), math.sin(L.a)
        y = -EN_M / 2 + (ENGEL["yan"] if i % 2 else -ENGEL["yan"])      # levhanın sağına göre
        return {"X": L.X + ENGEL["ileri"] * c - y * s, "Y": L.Y + ENGEL["ileri"] * s + y * c, "a": L.a}

    # ---- ekran ----
    def onde_gercek(self):
        d = self.p.clearance("front")
        return self.p.pa.stage != "free" or d is not None and d < GERCEK_M

    def ozet(self, now):
        if not self.acik:
            return {"acik": False, "engel": self.engel}
        gercek, a0 = self.onde_gercek(), self.yer.a
        yer = lambda X, Y, a: [round(q, 2) for q in self.yer.araca(X, Y)] + [round(math.degrees(math.remainder(a - a0, math.tau)))]      # noqa: E731
        kapi, engel = [], []
        for no, L in sorted(self.kapi.items()):
            if L.n < 2 or now - L.t > GORUNME_S:
                continue
            i = NO.index(no) + 1
            kapi.append([i, *yer(L.X, L.Y, L.a)])
            if self.engel and not gercek:
                e = self._engel(i, L)
                engel.append(yer(e["X"], e["Y"], e["a"]))
        k = self.p.isaret.ayar["kamera"]                     # çizim, işareti tanıyan mercekle geri düşürülür
        kam = {"f": round(k["fx"] / k["en"], 4), "oran": round(k["boy"] / k["en"], 4), "y": k["yukseklik_m"], "egim": k["egim_deg"], "z": round(k["ileri_m"] - self.yer.burun, 4)}
        return {"acik": True, "engel": self.engel, "kam": kam, "neden": self.p.isaret.tanici.neden(now), "kapi": kapi, "engeller": engel, "gercek": gercek,
                "olcu": [EN_M, BOY_M, ENGEL["en"], ENGEL["boy"]], "beklenen": self.beklenen if self.sayi is None or (self.beklenen or 0) <= self.sayi else 1,
                "sure": None if self.bas is None else round((now - self.bas + self.ceza) * 1000), "ceza": self.ceza,
                "tur": self.turlar, "son": self.son, "en_iyi": self.en_iyi, "fark": self.fark, "sira": self.sira, "olay": self.olay}
