# -*- coding: utf-8 -*-
"""Araç ve kanepe altı bakış (../cekimler.md): farı yakar, hız tavanını düşürür. Büyütme, ölçek ve not telefondadır (surus-alt.js).
Araca hareket komutu vermez. Bitince far eski hâline döner; bu arada far elle değiştirildiyse son söz kişinindir."""
import math

HIZ_MPS = 0.4
BOS_S = 600.0                                                # araç bu kadar kıpırdamazsa kendiliğinden biter (far pil yer)


def geometri(k, burun_m):
    """isaret.VARSAYILAN["kamera"] → telefondaki ölçeğin beklediği: yükseklik, eğim, yatay görüş açısı, kameradan burna uzaklık."""
    return {"y": k["yukseklik_m"], "egim": k["egim_deg"], "fov": round(math.degrees(2 * math.atan(k["en"] / 2 / k["fx"])), 1), "burun": round(burun_m - k["ileri_m"], 3)}


class AltBakis:
    def __init__(self):
        self.acik, self.v = False, 0.0

    def basla(self, now, p):
        if self.acik:
            return
        self.acik, self.t, self.v = True, now, 0.0
        self.oto, self.far = p.konfor.far.acik, p.head
        p.konfor.far_elle()
        p.head = True

    def bitir(self, p):
        if not self.acik:
            return
        self.acik = False
        if p.head and not p.konfor.far.acik:
            p.head = self.far
            if self.oto:
                p.konfor._far_oto(True)

    def adim(self, now, p):
        """Dönüş: kendiliğinden bittiyse nedeni."""
        if not self.acik:
            return None
        self.v = p.v
        if abs(p.v) > 0.03:
            self.t = now
        if p.power.drive_ok and now - self.t < BOS_S:
            return None
        self.bitir(p)
        return "Altı bakış kapandı, far eski hâline döndü"
