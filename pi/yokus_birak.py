# -*- coding: utf-8 -*-
"""Yokuşta bırakma uyarısı (../kendi-surus.md): eğimde duran araç kayabilir, park freni yoktur. Yalnız söyler, araca komut vermez.

duruyor: eğimde durdu, gaz bırakık → "tekere takoz koy". kayiyor: gaz yokken teker dönmeye başladı. Araç elle itilirken de
"kayıyor" der, teker ikisini ayıramaz. Kilit ve STOP uyarıyı susturmaz; araç o hâlde de kayar."""

UYAR, BITIR = 3.5, 2.5                                       # derece. Boşta yavaşlama 0,7 m/sn² ise araç ≈ 4°'de kendiliğinden yürür (T)
DUR_S = 1.0
TEKRAR_S = 4.5                                               # ekrandaki bildirim 4 sn durur
DURUYOR = "Yokuşta duruyor, araç kendini tutamaz: tekere takoz koy"
KAYIYOR = "Araç yokuşta kayıyor, tekere takoz koy"


class YokusBirak:
    def __init__(self):
        self._sifirla()

    def _sifirla(self):
        self.durum, self.derece = None, 0.0                  # None | duruyor | kayiyor
        self.durus = self.yuru = self.kayan = 0.0
        self.soz_t = -1e9

    def adim(self, now, dt, p):
        h, v = p.yardim.h, abs(p.v)
        if p.yardim.bozuk or not h.taze(now) or h.m["devrilme"].on or abs(p.inp["t"]) > 0.05 or abs(p.out_t) > 0.02:
            return self._sifirla() if self.durum or self.durus or self.yuru else None
        e = abs(h.yokus)
        if self.durum != "kayiyor" and e < (BITIR if self.durum else UYAR):
            return self._sifirla()
        self.derece = h.yokus
        self.durus = self.durus + dt if v < 0.02 else 0.0
        self.yuru = self.yuru + dt if v > 0.03 else 0.0
        if self.durum is None:
            if self.durus >= DUR_S:
                self.durum = "duruyor"
        elif self.durum == "duruyor" and self.yuru >= 0.06:
            self.durum, self.soz_t, self.kayan = "kayiyor", -1e9, self.yuru * v
        elif self.durum == "kayiyor":
            self.kayan += v * dt
            if self.durus >= 0.5:
                self.durum = "duruyor"
                self.soz_t = now - TEKRAR_S + 1.0
        if self.durum == "kayiyor" and now - self.soz_t >= TEKRAR_S:
            p.notice, self.soz_t = (KAYIYOR, now), now
        elif self.durum == "duruyor" and self.soz_t < now - 1e6 and (not p.notice or now - p.notice[1] >= 4.0):      # bir kez, başka bildirimin üstüne yazmadan
            p.notice, self.soz_t = (DURUYOR, now), now

    def ozet(self):
        if self.durum is None:
            return None
        return {"durum": self.durum, "derece": round(abs(self.derece)), "yon": "arka" if self.derece > 0 else "on", "kayan": round(self.kayan, 2)}
