# -*- coding: utf-8 -*-
"""Mesafe koruyan sabitleme (../kendi-surus.md): hız sabitleme açıkken öndekine yaklaşınca yavaşlar, önü açılınca seçilen hıza döner.

Yalnız hız hedefini İNDİRİR; gaz verir ya da keser, hiç frenlemez. Fren asistanındır ve asistan frenlerse sabitleme eskisi gibi bırakır.
Park sensörü 1,5 m görür: bu yüzden 5 km/sa üstünde açılmaz. Direksiyon ve sorumluluk sürücüdedir."""
import logging

from kip_ortak import kis, yol_bak

log = logging.getLogger("zifyr")
EN_COK_KMSA = 5.0
DUR_M, ZAMAN_S = 0.60, 0.50                                  # bırakılan ara: 60 cm + 0,5 sn'lik yol
BEKLE_S = 2.0                                                # durunca bu kadar bekler, sonra bırakır: araç kendiliğinden geç kalkmasın
KALK_MPS = 0.05


class MesafeKoru:
    def __init__(self):
        self.acik = False                                    # sürücünün seçimi: sabitleme mesafe korusun mu
        self.konvoy = None                                   # konvoy.Konvoy: öndeki Zifyr'in söyledikleri
        self.birak()

    def birak(self):
        self.d = self.ref = self.vl = self._d0 = self.dur_t = None
        self.izliyor, self.neden = False, None               # neden: sabitlemeyi bıraktıran cümle

    def hedef(self, p, set_v, dt, now):
        """Dönüş: bu turdaki hız hedefi (m/sn), seçilen hızdan büyük olamaz. Buradaki bir hata gazı keser ve sabitlemeyi bıraktırır."""
        try:
            return self._hedef(p, set_v, dt, now)
        except Exception:
            log.exception("mesafe koruma hata verdi, sabitleme bırakılıyor")
            self.neden = "Mesafe koruma hata verdi"
            return 0.0

    def _hedef(self, p, set_v, dt, now):
        d = yol_bak(p, p.out_s, 1)
        o = self.konvoy.oncu(now) if self.konvoy else None
        if d is None:
            self.d = self.vl = self._d0 = None
            ref = set_v
        else:
            if self._d0 is None:
                self._d0, self.vl = d, p.v                   # yeni görüldü: öndekinin hızı henüz bilinmiyor
            hiz = (d - self._d0) / 0.2                       # gecikmeli değerle fark: süzülmüş türev
            self._d0 += (d - self._d0) * min(1.0, dt / 0.2)
            self.vl += (kis(p.v + hiz, 0.0, 3.0) - self.vl) * min(1.0, dt / 0.2)
            self.d = d
            vl = min(self.vl, o["v"]) if o else self.vl
            ref = vl + 0.9 * (d - DUR_M - ZAMAN_S * vl)
        if o and o["fren"]:  # öndeki frene bastığını söyledi: sensör görmeden gazı kes
            ref = min(ref, 0.5 * o["v"])
        ref = kis(ref, 0.0, set_v)
        if ref < (0.25 if self.ref == 0.0 else 0.12):        # sürünme hızını teker sensörü ölçemez: dur, belirgin yer açılınca kalk
            self.ref = 0.0
        else:
            self.ref = ref if self.ref is None or ref < self.ref else min(ref, max(0.2, self.ref + 0.6 * dt))
        self.izliyor = self.ref < 0.97 * set_v
        if p.v < KALK_MPS and self.ref == 0.0:
            self.dur_t = self.dur_t or now
            if now - self.dur_t > BEKLE_S:
                self.neden = "Öndeki durdu, hazır olunca yeniden aç"
        elif self.ref > 0.0 and p.v > 0.2:
            self.dur_t = None
        return self.ref

    def ozet(self):
        return {"acik": self.acik, "izliyor": self.izliyor, "d": None if self.d is None else round(self.d, 2)}
