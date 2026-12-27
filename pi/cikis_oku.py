# -*- coding: utf-8 -*-
"""Takılınca çıkış oku (../isaretle-surus.md): asistan aracı durdurunca on iki sensöre bakıp en açık yönü ve direksiyonu gösterir.

Yalnız gösterir, aracı yürütmez. Sensörler arasında görülmeyen yerler vardır: ekran "açık görünüyor" der, söz vermez.
Ölçmeyen sensörün baktığı yön önerilmez."""
import math

DIR = (0.0, -0.5, 0.5, -1.0, 1.0)                            # + sağ; önce düz: eşitlikte az direksiyon kazanır
EN_AZ_M, GORUR_M, YAN_M = 0.60, 1.5, 0.08
BEKLE_S = 0.4


class CikisOku:
    def __init__(self):
        self.ok, self.neden = None, None                     # {"yon": 1 | -1, "dir": −1…1, "yer": m} ya da None
        self._t, self._yol, self.var = None, 0.0, False

    def hesapla(self, p):
        """Dönüş: (ok ya da None, neden ya da None). Pilot'un asistan durumunu değiştirmez."""
        pa, birim, g = p.pa, list(p.sonar.units.values()), p.cfg["geometry"]
        saklanan = pa.near, pa.hits, pa.points
        yan = {y: p.clearance(y) for y in ("left", "right")}
        en, kor = None, True
        try:
            for yon, grup in ((1, "front"), (-1, "rear")):
                if not p.sonar.var(grup) or p.sonar.unknown(grup) or p.dusme.kesik[yon]:
                    continue
                kor = False
                for s in DIR:
                    # Dönerken uçlar yana taşar: iki yan da açık olmalı
                    if s and any(d is not None and d < YAN_M or p.sonar.unknown(y) for y, d in yan.items()):
                        continue
                    d = pa.path_dist(birim, s * math.radians(g["max_steer_deg"]), yon)
                    d = GORUR_M if d is None else min(GORUR_M, d)
                    if d >= EN_AZ_M and (en is None or d > en["yer"] + 0.10):
                        en = {"yon": yon, "dir": s, "yer": round(d, 2)}
        finally:
            pa.near, pa.hits, pa.points = saklanan
        if en:
            return en, None
        return None, "Park sensörleri ölçmüyor" if kor else "Açık yön görünmüyor, aracı elle çek"

    def adim(self, now, dt, p):
        """Asistan durdurduysa ok çıkar; araç 25 cm gidince ya da yol açılınca kalkar."""
        takildi = p.assist and p.pa.stage in ("brake", "stop") and abs(p.v) < 0.05 and not p.locked and p.power.drive_ok
        if takildi:
            self._t = now if self._t is None else self._t
            if now - self._t > BEKLE_S:
                self.var, self._yol = True, 0.0
        else:
            self._t = None
        if self.var:
            self._yol += abs(p.v) * dt
            if self._yol > 0.25 or p.locked or not p.power.drive_ok or not takildi and p.pa.stage == "free" and p.sonar.direction > 0:
                self.var = False
            elif abs(p.v) < 0.05:                            # yürürken ok yer değiştirmesin
                self.ok, self.neden = self.hesapla(p)

    def ozet(self):
        return {"ok": self.ok, "neden": self.neden} if self.var else None
