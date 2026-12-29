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


HIZ = 1.4                        # sinyalin çakışı, saniyede


def evre(now, t0=None):
    """Çakışın evresi (0…1). t0: elle sinyalin başı; ışık basıldığı anda yanar, üç çakış tam üç olur."""
    return ((now - (t0 or 0.0)) * HIZ) % 1.0


class ElleSinyal:
    """Gerçek sürüş kipinde sinyal kolu (gercek-surus.md). Kısa dokunuş üç çakış; basılı tutmak ya da o yana dönmek sinyali
    dönüş bitene dek açık tutar. Aynı yana yeniden basmak söndürür, öteki yan yerine geçer. Direksiyona ve motora dokunmaz."""
    UC, BASILI_S = 3, 0.35

    def __init__(self):
        self.yon, self.t0 = 0, None
        self._bas = self._kal = self._dondu = None
        self._dondu_t = None

    def sondur(self):
        self.__init__()

    def bas(self, now, yon):
        if yon == self.yon and self._kal:
            return self.sondur()
        self.sondur()
        self.yon, self.t0, self._bas = yon, now, now

    def birak(self, now):
        if self._bas is not None:
            self._kal = self._kal or now - self._bas >= self.BASILI_S
            self._bas = None

    def adim(self, now, s):
        """s: Sinyal.adim ile aynı direksiyon. Dönüş: −1, 0, 1."""
        if not self.yon:
            return 0
        if self._bas is not None and now - self._bas >= self.BASILI_S:      # bırakma iletisi kaybolsa da kural aynı
            self._kal = True
        ic = s * self.yon
        if ic < Sinyal.AC:
            self._dondu_t = None
        elif self._dondu_t is None:
            self._dondu_t = now
        elif now - self._dondu_t >= Sinyal.TUT_S:
            self._dondu = self._kal = True
        if self._dondu and ic < Sinyal.KAPAT or not self._kal and self._bas is None and now - self.t0 >= self.UC / HIZ:
            self.sondur()
        return self.yon


class Selektor:
    """Uzun far kırpması: basılı tutuldukça ön bant tam yanar. Far zaten açıksa basınca bir an kısılıp yeniden parlar, yoksa fark edilmezdi.
    Bırakma iletisi kaybolursa EN_UZUN_S sonra kendiliğinden söner. Farın kendi ayarını değiştirmez."""
    KIS_S, EN_UZUN_S = 0.15, 3.0

    def __init__(self):
        self.t0 = None

    def tut(self, now, basili):
        self.t0 = None if not basili else self.t0 if self.acik(now) else now

    def acik(self, now):
        return self.t0 is not None and now - self.t0 < self.EN_UZUN_S

    def far(self, now, far):
        """Dönüş: o an ön ışıkta kullanılacak far değeri."""
        return not (far and now - self.t0 < self.KIS_S) if self.acik(now) else far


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
