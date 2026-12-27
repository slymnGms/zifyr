# -*- coding: utf-8 -*-
"""Işık ekleri (surus-konforu.md § 6–7): dönüş sinyalinin kuralı ve karşılama ışığı. Çizim LightShow.frame'dedir."""
import isik_karakter


SUS_S = 1.2                      # ani frenin üç çakışından sonra bu süre dolmadan başka çakma başlamaz: birlikte de saniyede üçü geçmez


def bip_isik(now, bip):
    """Park bibinin stop bandındaki ışığı. Ses engele yaklaştıkça sıklaşır; ışık saniyede üçü geçmez (ışığa duyarlı nöbet eşiği)."""
    if bip == 0:
        return True
    sure = max(bip + 0.07, 0.35)
    return now % sure < sure * 0.45


class Sinyal:
    """Direksiyondan dönüş sinyali: −1 sol, 0 yok, 1 sağ. Her modda ve her hızda aynı kural.
    s: ekrandaki ince ayar eğrisinden geçmiş direksiyon (−1…1, 1 = 24°). Küçük düzeltmeler sinyal yakmaz:
    açılma ve kapanma eşiği ayrıdır, açılmak için kısa bir süre tutmak gerekir, açılınca en az bir tam akış görünür."""
    AC, KAPAT, TUT_S, EN_AZ_S = 0.35, 0.20, 0.15, 0.75

    def __init__(self):
        self.yon, self._aday, self._t, self._acildi = 0, 0, 0.0, 0.0

    def adim(self, now, s):
        aday = (1 if s > 0 else -1) if abs(s) >= self.AC else 0
        if aday != self._aday:
            self._aday, self._t = aday, now
        if self.yon and s * self.yon < self.KAPAT and (now - self._acildi >= self.EN_AZ_S or aday == -self.yon):
            self.yon = 0
        if aday and aday != self.yon and now - self._t >= self.TUT_S:
            self.yon, self._acildi = aday, now
        return self.yon


class Selam:
    """Telefon bağlanınca bir kez kısa ışık. Son telefon ayrılalı bekleme_s geçmediyse yinelenmez (Wi-Fi kopup dönmesi,
    ekranın kilitlenmesi). engel: sürüş ya da uyarı var; o bağlantının selamı atlanır, sürerken gelirse kesilir."""
    SURE = isik_karakter.SELAM_SN

    def __init__(self, acik=True, bekleme_s=600.0):
        self.acik, self.bekleme_s = acik, bekleme_s
        self._son, self._t0 = None, None                     # bir telefonun bağlı görüldüğü son an; selamın başı

    def bagli(self, now):
        self._son = now

    def baglandi(self, now, engel):
        ilk = self._son is None or now - self._son >= self.bekleme_s
        self._son = now
        if self.acik and ilk and not engel:
            self._t0 = now
            return True
        return False

    def an(self, now, engel):
        """Selamın kaçıncı saniyesi; yoksa None."""
        if self._t0 is None:
            return None
        if engel or not self.acik or now - self._t0 >= self.SURE:
            self._t0 = None
            return None
        return now - self._t0


class Bul:
    """Aracı bul: sürüş ekranındaki düğmeye basılınca ön ve arka bant üç kez yanıp söner (ekrandaki çizimle aynı ritim).
    engel: araç yürüyor ya da gaz veriliyor; o zaman başlamaz, başlamışsa kesilir."""
    SURE = 1.15

    def __init__(self):
        self._t0 = None

    def baslat(self, now, engel):
        if engel:
            return False
        self._t0 = now
        return True

    def an(self, now, engel):
        """Çakışın kaçıncı saniyesi; yoksa None."""
        if self._t0 is None:
            return None
        if engel or now - self._t0 >= self.SURE:
            self._t0 = None
            return None
        return now - self._t0


def bul_parlaklik(x, bolge):
    """0 ya da 1: 0,18 sn sönük, 0,18 sn yanık, üç kez; son yanış süre bitene dek kalır."""
    if bolge not in ("v", "tail"):
        return 0.0
    return 1.0 if int(x / 0.18) in (1, 3, 5, 6) else 0.0
