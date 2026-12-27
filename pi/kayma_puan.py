# -*- coding: utf-8 -*-
"""Kayma puanı (../surus-dinamigi.md § 9): arkanın kayma açısı, hız ve süreden puan ve seri.

Arka kayma açısı tahmindir: jiroskobun gördüğü dönüş ile direksiyonun vereceği dönüş arasındaki fark, tan(α) = Δω · L / v.
Kameradan ya da GPS'ten doğrulanmaz. Ölçer, sürüşe dokunmaz. Teşvik ters dönmesin diye:
  * asistanı olan araçta puan yalnız asistan açıkken yazılır: kapatmak hiçbir şey kazandırmaz
  * hızın puandaki payı V_COK üstünde artmaz; duvara değince süren seri silinir, yazılmış puan kalır
  * araç kendi çevresinde dönerse (açı > ACI_COK) seri de biter: savrulup kalmak kayma sayılmaz."""
import math

ACI_BAS, ACI_BIT, ACI_COK = 10.0, 6.0, 60.0                  # derece: kayma başlar, biter; üstü spin
DOLU = 8.6                                                   # rad/sn: jiroskop ± 500 °/sn'de dolar, açı artık ölçülemez; araç dönüyordur
V_AZ, V_COK = 1.0, 4.0                                       # m/sn
BAS_S, ZINCIR_S = 0.15, 1.5                                  # bundan kısa kayma sayılmaz; bu ara verilirse seri puana yazılır
KAT_COK, KAT_S = 5, 1.0                                      # her kayma ve her tam saniye katı bir artırır


def aci(wz, delta, v, dingil):
    """Arka kayma açısı (derece, işareti dönüş yönü: + sola savruluyor). wz + sol, delta + sağ. Önden kayan araçta 0."""
    if v < V_AZ:
        return 0.0
    fark = wz + v * math.tan(delta) / dingil                 # beklenen dönüş −v·tanδ/L
    return 0.0 if fark * wz <= 0 else math.degrees(math.atan(fark * dingil / v))


class KaymaPuani:
    ad, oz = "kaymapuani", "kayma_puani"
    EKRAN = set("-")                                       # ekrandan yazılacak ayarı yok

    def __init__(self, d):
        self.d, self.ayar = d, {"eniyi": 0}
        self.toplam = self.zincir = self.sure = self.aci = self.enaci = 0.0
        self.kat, self.kayiyor, self.bitis, self.son = 1, False, None, None
        self._sz, self._bas_s, self._acikti = 0.0, 0.0, False
        self._vurdu = False
        p = d.p
        if p.yardim is not None:
            self.birak = p.yardim.olaylar.abone(self._olay)

    def ayarla(self, a):
        """Yalnız kayıttan: en iyi puan."""
        x = a.get("eniyi")
        if isinstance(x, bool) or not isinstance(x, int) or not 0 <= x < 10 ** 9 or "seviye" in a:
            return "Ayar kabul edilmedi"
        self.ayar = {"eniyi": x}

    def _olay(self, o):
        if o["ad"] == "carpma" or o["ad"] == "devrilme" and o["evre"] == "basladi":
            self._vurdu = True                               # başka iş parçacığından gelebilir: karar adim() içinde

    def engel(self, now=None):
        p = self.d.p
        if p.oz["otomatik_fren"]["acik"] and not p.assist:
            return "Asistan kapalı, puan yazılmıyor"
        if not self.d.guvenilir():
            return "Teker hızı ölçülmüyor"
        if now is not None and not p.yardim.h.taze(now):
            return "Hareket sensörü ölçmüyor"
        return None

    def _bitir(self, neden):
        """neden: yazildi | duvar | spin. Süren seri kapanır."""
        if neden == "yazildi" and self.zincir >= 1:
            self.toplam += self.zincir * self.kat
            if round(self.toplam) > self.ayar["eniyi"]:
                self.ayar = {"eniyi": round(self.toplam)}
                self.d.sakla()
        if self.zincir >= 1 or neden != "yazildi":
            self.son = {"neden": neden, "puan": round(self.zincir * self.kat), "sn": round(self.sure, 1)}
        self.zincir, self.kat, self.sure, self.kayiyor, self.bitis, self._bas_s, self.enaci = 0.0, 1, 0.0, False, None, 0.0, 0.0

    def adim(self, p, now, dt):
        acik = p.power.state == "on"
        if acik and not self._acikti:
            self.toplam, self.son = 0.0, None
            self._bitir("yazildi")
        self._acikti = acik
        h, vurdu, self._vurdu = p.yardim.h, self._vurdu, False
        if vurdu:
            if self.zincir or self.kayiyor:
                self._bitir("duvar")
            return
        if self.engel(now) or not acik or p.v < V_AZ:
            self._sz, self.aci, self.kayiyor, self._bas_s = 0.0, 0.0, False, 0.0
        else:
            v = max(V_AZ, h.vb if h.m["patinaj"].on else p.v)
            self._sz += (aci(h.wz, h.delta, v, h.L) - self._sz) * min(1.0, dt / 0.08)
            self.aci = a = abs(self._sz)
            if a > ACI_COK or a > ACI_BAS and abs(h.wz) > DOLU:
                return self._bitir("spin")
            self._bas_s = self._bas_s + dt if a > ACI_BAS else 0.0
            if not self.kayiyor and self._bas_s >= BAS_S:
                self.kayiyor = True
                if self.zincir:                              # aynı seride yeni kayma
                    self.kat = min(KAT_COK, self.kat + 1)
            elif self.kayiyor and a < ACI_BIT:
                self.kayiyor = False
            if self.kayiyor:
                once = int(self.sure / KAT_S)
                self.sure += dt
                self.zincir += a / 10 * min(v, V_COK) * 10 * dt
                self.enaci, self.bitis = max(self.enaci, a), now
                if int(self.sure / KAT_S) > once:
                    self.kat = min(KAT_COK, self.kat + 1)
        if self.bitis is not None and not self.kayiyor and now - self.bitis > ZINCIR_S:
            self._bitir("yazildi")

    def emir(self, ne, d):
        if ne != "sifirla":
            return "İstek anlaşılmadı"
        self.toplam, self.son = 0.0, None
        self._bitir("yazildi")

    def ozet(self, now):
        return {"puan": round(self.toplam), "eniyi": self.ayar["eniyi"], "zincir": round(self.zincir), "kat": self.kat, "aci": round(self.aci), "kayiyor": self.kayiyor,
                "son": self.son, "engel": self.engel(now)}

    def kapat(self):
        if getattr(self, "birak", None):
            self.birak()
