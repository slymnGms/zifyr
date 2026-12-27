# -*- coding: utf-8 -*-
"""Sallanarak kurtulma (../kendi-surus.md): takılan araç kısa ileri geri hamlelerle kendini çukurdan ya da halı kenarından çıkarır.

Yalnız düğme basılıyken. Hamle sayısı, süresi, yolu ve akımı sınırlıdır; gaz Hız 1 ve geri vites tavanını aşmaz. İki yönde de yer yoksa,
zemin kaybolmuşsa ya da bir sensör ölçmüyorsa başlamaz.

Takılı teker ile kopuk teker sensörü aynı görünür (gaz var, darbe yok; duyu_kaybi.py ikisine de "kopuk" der). Bu kip o hâlde de açılır,
çünkü asıl işi odur. Karşılığında gövdenin hızını ivmeölçerden ayrıca izler: teker duruyor görünürken gövde yürürse gaz o anda kesilir."""
from isaret_kip import ileri_tavan
from kip_ortak import Kip, kis, yol_bak

HAMLE = 6                                                    # en çok hamle (ileri ve geri ayrı sayılır)
HAMLE_S, DURAN_S = 1.2, 0.45                                 # bir hamlenin en uzun süresi; teker hiç dönmüyorsa gaz bu kadar verilir
KESTIRIM_M = 0.28                                            # duyu_kaybi.YOL_M'den (0,35) önce bırak: kopuk sayılmasın
CIKTI_M = 0.20                                               # başladığı yerden bu kadar uzaklaşan araç kurtulmuştur (çukurun içinde salınan araç uzaklaşmaz)
HIZ_KES, GOVDE_KES = 0.30, 0.20                              # m/sn: teker bundan hızlıyken gaz yok; teker dururken gövde bu hıza varırsa sensör ölçmüyor
YER_M = 0.55                                                 # iki yönde de boş olması gereken yol: hamle + yuvarlanma + asistanın 25 cm'si
AKIM_A = 25.0                                                # GÜÇ KARTI'nın sürekli sınırı 30 A
DINLEN_S = 20.0                                              # iki deneme arasında motor ve kart soğur
KALKIS_S = 0.15                                              # gaz bu sürede tavana çıkar
ONERI_S = 20.0


class Sallan(Kip):
    kaynak, ad = "sallan", "Sallanarak kurtulma"
    kopuk_olur = True                                        # isaret_kip.engeller: yukarıdaki açıklama
    HIZ = HIZ_KES

    def __init__(self, cfg, dizi):
        super().__init__(cfg, dizi)
        self.akim_a = min(AKIM_A, cfg["akim_koruma"]["surekli_a"])
        self.bitti_t = self.oneri_t = -1e9
        self.hamle, self.zorlandi, self._takili = 0, False, 0.0

    # ---- koşullar ----
    @staticmethod
    def _yer(p):
        """İki yönde de yer var mı: ilk neden ya da None."""
        for yon, grup, bosluk, dar in ((1, "front", "Önde zemin yok", "Önde yer yok"), (-1, "rear", "Arkada zemin yok", "Arkada yer yok")):
            if p.sonar.unknown(grup):
                return "Park sensörü ölçmüyor: " + ", ".join(p.sonar.unknown(grup))
            if p.dusme.kesik[yon]:
                return bosluk
            d, c = yol_bak(p, 0.0, yon), p.clearance(grup)
            if min(9.0 if d is None else d, 9.0 if c is None else c) < YER_M:
                return dar
        return None

    def ozel(self, now, p):
        if not p.yardim.h.taze(now) or p.yardim.bozuk:
            return "Hareket sensörü ölçmüyor"
        if p.dusme.kesik[1] or p.dusme.kesik[-1]:
            return "Önde zemin yok" if p.dusme.kesik[1] else "Arkada zemin yok"
        return None

    def engel(self, now, p):
        if now - self.bitti_t < DINLEN_S:
            return "Motor dinleniyor, biraz bekle"
        return self._yer(p)

    # ---- takıldı mı? ----
    def izle(self, now, dt, p):
        """Sürücü gaz veriyor, engel yok, teker dönmüyor: ekran bu kipi önerir."""
        ws = p.esp.wheel_speed() if p.esp else None
        zorluyor = (p.source in ("ws", "pad") and abs(p.out_t) > 0.05 and (p.out_t > 0 or not p.esc_fwd) and ws is not None and ws < 0.02
                    and p.pa.stage not in ("brake", "stop"))
        self._takili = self._takili + dt if zorluyor else 0.0
        K = self.a.m.aktif
        if self._takili > 0.6:
            self.oneri_t = now
        elif ws is not None and ws > 0.1 and K is not self:
            self.oneri_t = -1e9

    # ---- aç / kapat ----
    def ac(self, now):
        super().ac(now)
        self.hamle, self.zorlandi, self.tepe, self.yon = 0, False, False, 1
        self.konum, self.isaret, self.durdu = 0.0, 1, True
        self._hazirla(now)

    def kapat(self, neden, hemen=False, tamam=False):
        if self.acik:
            if self.hamle:
                self.bitti_t = self.a.saat()
            if tamam:
                self.oneri_t = -1e9
        super().kapat(neden, hemen, tamam)

    def _hazirla(self, now):
        self.evre, self.evre_t = "bekle", now
        self.govde = self.govde_en = self.teker_en = self.durgun = 0.0

    # ---- çevrim ----
    def sur(self, now, dt, v, engel):
        p = self.a.p
        ws = p.esp.wheel_speed() or 0.0
        if engel:
            return self.kapat("Önde engel var" if self.yon > 0 else "Arkada engel var")
        if now - self.bas_t < 0.5:                           # kip_ortak.ONAY_S: araç daha kıpırdamaz
            self.evre_t = now
            return 0.0, 0.0
        # Teker sensörü yönü bilmez: gazla giden araç o yöne, durup kendiliğinden yeniden yürüyen araç geldiği yöne gider
        if self.evre == "it" and abs(p.out_t) > 0.02:
            self.isaret = self.yon
        elif self.durdu and ws >= 0.03:
            self.isaret = -self.isaret
        self.durdu = ws < 0.03
        self.konum += self.isaret * ws * dt
        self.durgun = self.durgun + dt if self.durdu else 0.0
        if abs(self.konum) >= CIKTI_M and self.govde_en >= 0.4 * self.teker_en:      # gövde de tekerle birlikte hızlandı
            return self.kapat("Kurtuldu", tamam=True)
        if self.evre == "bekle":
            # Geriden ileri: tepede duran araç zaten ileri yuvarlanır, beklemeden itilir. İleriden geri: ESC geri vitesi yalnız duran
            # tekerde verir. Darbesiz geçen hesap yolu da sıfırlanmalı: birikirse sensör kopuk sayılır
            if (self.tepe and self.yon > 0 or self.durgun > 0.3) and (p.kayip.yol < 0.05 or abs(p.kayip.v) < 0.05 or p.kayip.kopuk and abs(p.v) < 0.05):
                if self.hamle >= HAMLE:
                    return self.kapat("Kurtulamadı, aracı elle kaldır")
                if n := self._yer(p):
                    return self.kapat(n)
                self._hazirla(now)
                self.hamle, self.evre = self.hamle + 1, "it"
            return 0.0, 0.0
        g = self.yon * p.yardim.h.g_boy * 9.81
        self.govde = max(0.0, self.govde + g * dt)
        self.govde_en, self.teker_en = max(self.govde_en, self.govde), max(self.teker_en, ws)
        if ws < 0.02 and self.teker_en < 0.02 and self.govde > GOVDE_KES:
            return self.kapat("Tekerlek hız sensörü ölçmüyor")
        sure = now - self.evre_t
        a = p.battery.a_ham
        if a is not None and abs(a) > self.akim_a:
            self.zorlandi = True
            return self._birak(now)
        if sure > HAMLE_S or p.kayip.yol > KESTIRIM_M or self.durgun > (0.06 if self.teker_en > 0.05 else DURAN_S):      # tepeye varıp durdu ya da hiç dönmedi
            return self._birak(now)
        return (0.0 if ws > HIZ_KES else kis(sure / KALKIS_S, 0.2, 1.0)), 0.0

    def _birak(self, now):
        """Hamle bitti: gaz kesilir, yön değişir. Sallanmanın gücü buradan gelir, araç geri yuvarlanırken öbür yöne itilir."""
        self.tepe = self.teker_en > 0.05 and (self.a.p.esp.wheel_speed() or 0.0) < 0.03
        self.yon = -self.yon
        self.evre, self.evre_t, self.durgun = "bekle", now, 0.0
        if abs(self.konum) >= CIKTI_M:                       # buraya geldiyse gövde yürümedi: teker boşa döndü
            self.konum = 0.0
        return 0.0, 0.0

    def _gaz(self, dt, v, pay):
        """Hız denetimi yok: takılı tekerde hız hep sıfırdır. pay: o yöndeki tavanın payı."""
        p = self.a.p
        return self.yon * pay * (ileri_tavan(p, self.tavan) if self.yon > 0 else min(self.tavan, self.geri_tavan(p)))

    def ozet(self, now, engel):
        return {**super().ozet(now, engel), "hamle": self.hamle, "say": HAMLE, "oneri": not self.acik and now - self.oneri_t < ONERI_S, "zorlandi": self.zorlandi}
