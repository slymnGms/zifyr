# -*- coding: utf-8 -*-
"""Direksiyon ve servo sağlığı: servo akımının sürüşten sürüşe değişimi. Belge: ../saglik-gecmisi.md § 3.

İki iz: direksiyon dönerken çekilen akımın ortancası (sürtünme) ve tepelerin ortancaya oranı (dişlide takılma). Yalnız yavaş yuvarlanırken
ölçülür: dururken lastik zemine sürter, hızlıyken yol iter; ikisi de servonun değil yolun yüküdür.
Ölçen parça GÜÇ KARTI’ndadır (U11 INA226, 0x40, 10 mΩ şönt); kart üretilmedi. koruma.servo_akimi.takili false iken bu modül çalışmaz ve "takılı değil" der."""
import collections
import random
import statistics

from egilim import Olcer, kiyas, sayi

# Eşiklerin hepsi TAHMİN (T): servo takılınca, boşta ve yükte ölçülüp yeniden yazılacak
HIZ = (0.3, 2.0)                                             # m/sn: yalnız bu aralıkta
DONUS_S, DONUS_EN_AZ, TUT_EN_COK = 0.3, 0.25, 0.02           # son 0,3 sn'de direksiyonun aldığı yol (−1…+1 ölçeğinde)
EN_AZ, EN_COK = 60, 4000                                     # bir sürüşün sayılması için dönerken ölçüm
A_EN_COK = 8.0                                               # bundan büyüğü ölçüm hatasıdır (yonganın üst ucu 81,92 mV = 8,19 A)
ARTTI, COK = 1.3, 1.6                                        # ilk sürüşlere göre dönerken akım
TAKILMA = 1.4                                                # tepe/ortanca oranının büyümesi


class SahteServo:
    """Benzetim: tutarken 0,15 A, dönerken 0,7 A. surtunme: dönerken kat; takilma: 1/40 örnekte görülen tepenin katı."""

    def __init__(self, surtunme=1.0, takilma=1.0, tohum=1):
        self.s, self.t, self.r = surtunme, takilma, random.Random(tohum)

    def akim(self, donuyor):
        a = 0.7 * self.s if donuyor else 0.15 * self.s
        if donuyor and self.r.random() < 0.08:
            a *= 1.3 * self.t
        return max(0.0, a * self.r.gauss(1, 0.08))


class ServoSaglik(Olcer):
    AD = "servo_saglik"

    def __init__(self, dizin, saat=lambda: None, c=None, volt=None, sahte=None):
        """c: koruma.servo_akimi; volt(): şöntün iki ucu arasındaki gerilim (V) ya da None."""
        self.takili, self.volt, self.sahte = bool(c and c["takili"]), volt, sahte
        self.bolen = c["sont_ohm"] if c else 1.0
        super().__init__(dizin, saat)

    def satir_denetle(self, s):
        if not all(sayi(s[k]) for k in ("don", "tepe", "n")) or not (s["tut"] is None or sayi(s["tut"])):
            raise ValueError("servo")

    def sifirla(self):
        self.iz = collections.deque()                        # (an, direksiyon): son 0,3 sn
        self.don, self.tut = collections.deque(maxlen=EN_COK), collections.deque(maxlen=EN_COK)
        self.olculuyor = False

    def olc(self, now, p):
        if not self.takili:
            return
        self.iz.append((now, p.out_s))
        while now - self.iz[0][0] > DONUS_S + 1e-6:
            self.iz.popleft()
        l = [s for _, s in self.iz]
        yol = sum(abs(b - a) for a, b in zip(l, l[1:]))
        a = self.sahte.akim(yol >= DONUS_EN_AZ) if self.sahte else self._oku()
        self.olculuyor = a is not None
        if a is None or p.locked or not HIZ[0] <= abs(p.v) <= HIZ[1] or now - self.iz[0][0] < DONUS_S - 0.05:
            return
        if yol >= DONUS_EN_AZ:
            self.don.append(a)
        elif yol <= TUT_EN_COK:
            self.tut.append(a)

    def _oku(self):
        v = self.volt() if self.volt else None
        a = None if v is None else v / self.bolen
        return a if a is not None and 0 <= a <= A_EN_COK else None

    def oturum(self):
        if len(self.don) < EN_AZ:
            return None
        m, u = statistics.median(self.don), statistics.quantiles(self.don, n=20)[-1]
        if m <= 0.02:                                        # tel kopuk ya da servo beslemesi bu şöntten geçmiyor
            return None
        return {"don": round(m, 3), "tepe": round(u / m, 2), "tut": round(statistics.median(self.tut), 3) if len(self.tut) >= EN_AZ else None, "n": len(self.don)}

    def karne(self):
        s = self.d["surus"]
        d, t = kiyas(s, lambda x: x["don"]), kiyas(s, lambda x: x["tepe"])
        sonuc = None
        if d["durum"] == "var":
            sonuc = "cok" if d["oran"] >= COK else "artti" if d["oran"] >= ARTTI else "takilma" if t["oran"] >= TAKILMA else "sabit"
        return {**self.ortak(), "takili": self.takili, "olculuyor": self.olculuyor, "don": d, "tepe": t, "sonuc": sonuc,
                "simdi": {"n": len(self.don), "gerek": EN_AZ}, "gecmis": [{k: x[k] for k in ("saat", "don")} for x in s[-20:]],
                "uyari": sonuc in ("cok", "artti", "takilma")}
