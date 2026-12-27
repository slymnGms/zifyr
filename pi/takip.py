"""Zifyr "beni takip et" denetleyicisi: işaretin yerinden gaz ve direksiyon isteği üretir. Sunucu, kamera ve donanım bilmez.

Çizgi takibi (cizgi.py) aynı durum ve hız denetimini kullanır. Çıkışı bir İSTEKTİR: Pilot.apply() onu da kilit, asistan ve hız sınırından geçirir; buradaki hiçbir şey onları aşamaz.
Geri vites hiç kullanılmaz. Eksi gaz yalnız ileri giderken frendir ve 0,25 m/sn altında verilmez (ESC geri vitese geçmesin)."""
import collections
import math

VARSAYILAN = {
    "isaret": 1,
    "mesafe_m": 1.5,            # burundan işarete korunan uzaklık; park sensörü menzili de 1,5 m
    "hiz_mps": 1.2,             # yürüme hızı sınırı
    "gaz_tavan": 0.15,          # gaz isteğinin üst sınırı; Garaj modunun sınırından büyük yazılsa da onu aşamaz
    "kayip_s": 0.3,             # bu kadar süre görünmeyen işaret "kayıp": yumuşak duruş başlar
    "bekle_s": 2.0,             # bu sürede yeniden görünürse takip sürer, görünmezse kip kapanır
    "donus_kazanc": 1.8,        # işareti görüşün ortasında tutmak için düz izleme yayından daha çok kır
    "yavasla_mps2": 1.2,        # yumuşak duruş ivmesi
    "ac_yakin_m": 0.9, "ac_uzak_m": 3.0,     # kip yalnız işaret bu aralıktayken açılır
    "onay_s": 1.2,              # telefonda basılı tutma süresi
}


def kis(x, a, b):
    return max(a, min(b, x))


class Takip:
    varsayilan, hiz_tavan = VARSAYILAN, 1.4                  # ayarla da yürüme hızının üstüne çıkmaz
    kaynak, ad, kayip_yazi = "takip", "Takip", "İşaret kayboldu"

    def __init__(self, c, geo, taban_limit=0.15):
        self.c, self.g = {**self.varsayilan, **c}, geo
        self.tavan = self.ust = min(self.c["gaz_tavan"], taban_limit)      # ust: Pilot'un o an gerçekten vereceği (isaret_kip.py her turda yazar)
        self.hiz = min(self.c["hiz_mps"], self.hiz_tavan)
        self.durum, self.neden = "kapali", None              # kapali | takip | kayip | duruyor
        self._sifirla()

    def _sifirla(self):
        self.x = self.y = None                               # işaretin arka aksa göre kestirilen yeri (m)
        self.vk, self.t_son = 0.0, -1e9                      # kişinin ileri hızı, son geçerli görüş
        self.ref = self.I = self.s = self.asim = 0.0
        self.iz = collections.deque(maxlen=60)               # (t, dt, v, kappa): kare gecikmesini gidermek için aracın son hareketi
        self.sapma, self.t_gor, self.t_kayip = 0, -1e9, -1e9

    @property
    def acik(self):
        return self.durum != "kapali"

    def ac(self, now, x, y, v=0.0):
        self._sifirla()
        self.x, self.y, self.t_son = x + self.g["front_m"], y, now
        self.durum, self.neden = "takip", None

    def kapat(self, neden, hemen=False):
        """hemen: sürücü devraldı ya da araç kilitlendi. Değilse önce yumuşakça durur, sonra kapanır."""
        if self.durum in ("kapali", "duruyor") and not hemen:
            return
        self.neden = neden or self.neden
        self.durum = "kapali" if hemen else "duruyor"

    @staticmethod
    def _tasi(x, y, dt, v, kappa):
        """Araç dt boyunca ilerleyince duran bir noktanın araca göre yeni yeri."""
        a = v * kappa * dt
        x -= v * dt
        return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)

    def gor(self, t, x, y):
        """Yeni ölçüm: t anında çekilmiş karede işaret burundan x ileride, y sağda."""
        if not self.acik or t <= max(self.t_son, self.t_gor):        # aynı kare her turda yeniden gelir
            return
        self.t_gor = t
        x += self.g["front_m"]
        for ti, dt, v, k in self.iz:                         # ölçümü şimdiye taşı (≈ 0,1 sn eski)
            if ti > t:
                x, y = self._tasi(x, y, dt, v, k)
        if self.x is None:
            self.x, self.y = x, y
        dx, dy = x - self.x, y - self.y
        if math.hypot(dx, dy) > 0.5 and self.sapma < 3:      # bir karede yarım metre sıçrama kişinin hareketi olamaz
            self.sapma += 1
            return
        if self.sapma >= 3:                                  # yer gerçekten değişti: süzgeci yeniden başlat, hızı unut
            self.x, self.y, self.vk = x, y, 0.0
            dx = dy = 0.0
        self.sapma = 0
        ara = kis(t - self.t_son, 0.03, 0.3)
        self.x += 0.45 * dx
        self.y += 0.45 * dy
        self.vk = kis(self.vk + 0.12 * dx / ara, -1.5, 2.5)
        self.t_son = t

    def _gorus(self, now, biten=False):
        """Hedef görünmüyorsa yumuşak duruş (kayip), uzun sürerse kipi kapat. biten: görünen kısım tükendi (çizgi takibi)."""
        kayip = now - self.t_son > self.c["kayip_s"] or biten
        if not kayip or self.durum == "takip":
            self.t_kayip = now
        if self.durum in ("takip", "kayip"):
            self.durum = "kayip" if kayip else "takip"
            if kayip and now - self.t_kayip > self.c["bekle_s"] - self.c["kayip_s"]:
                self.kapat(self.kayip_yazi)

    def _gaz(self, dt, v, hedef):
        """Hız hedefinden gaz (−1…1, Pilot sınırıyla çarpılmamış gerçek çıkış). Yumuşak duruş bittiyse kipi kapatır ve None döner."""
        c, g = self.c, self.g
        if self.ust < self.tavan:                            # kenar koruması gibi bir sınır tavanı indirdi: ulaşılamayan hıza doğru birikme
            hedef = min(hedef, 0.9 * self.ust * g["v_full_mps"])
        yukari, asagi = 0.8 * dt, c["yavasla_mps2"] * dt
        self.ref += kis(hedef - self.ref, -asagi * (2.0 if self.durum == "takip" else 1.0), yukari)
        if self.durum == "duruyor" and v < 0.05 and self.ref < 0.05:
            self.durum = "kapali"
            return None

        # Gaz: ileri besleme + PI; tavan aşılmaz
        self.asim = self.asim + dt if v > self.hiz + 0.35 else 0.0
        if self.asim > 0.3 and self.durum != "duruyor":
            self.kapat("Hız sınırı aşıldı")
        fark = self.ref - v
        if self.ref < 0.05:
            self.I = 0.0
        else:
            self.I = kis(self.I + 0.10 * fark * dt, -0.05, 0.08)
        gaz = kis(self.ref / g["v_full_mps"] + 0.08 * fark + self.I, 0.0, min(self.tavan, self.ust)) if self.ref >= 0.05 else 0.0
        if v > self.hiz + 0.05:
            gaz = 0.0
        if fark < -0.15 and v > 0.25:                        # yavaşlatmak için gaz kesmek yetmiyor: hafif fren
            gaz = -kis(-0.35 * fark, 0.05, 0.30)
        return gaz

    def adim(self, now, dt, v, delta, engel=False):
        """Bir denetim turu. v: ölçülen hız, delta: direksiyon açısı (rad), engel: asistan fren / dur kademesinde.
        Dönüş: (gaz −1…1 [Pilot sınırıyla çarpılmamış gerçek çıkış], direksiyon −1…1) ya da kapalıysa None."""
        if not self.acik:
            return None
        c, g = self.c, self.g
        kappa = math.tan(delta) / g["wheelbase_m"]
        self.iz.append((now, dt, v, kappa))
        self.x, self.y = self._tasi(self.x, self.y, dt, v, kappa)
        kayip = now - self.t_son
        if kayip < c["kayip_s"]:
            self.x += self.vk * dt                           # kişi yürümeye devam ediyor varsay; kayıpken varsayma
        self._gorus(now)

        # Hız hedefi: kişinin hızı + uzaklık farkı; çok yakında 0
        d = self.x - g["front_m"]
        hedef = 0.0
        if self.durum == "takip" and not engel:
            hedef = self.vk + 0.9 * (d - c["mesafe_m"])
            hedef = min(hedef, self.hiz, math.sqrt(2 * 0.8 * max(0.0, d - 0.8)))
            if hedef < 0.12 or (v < 0.05 and d < c["mesafe_m"] + 0.1 and self.vk < 0.25):
                hedef = 0.0                                  # dururken santim santim ilerleme
        gaz = self._gaz(dt, v, hedef)
        if gaz is None:
            return None

        # Direksiyon: işarete giden yay (pure pursuit)
        if v > 0.05 or self.ref > 0.05:
            L2 = max(0.36, self.x ** 2 + self.y ** 2)
            ist = math.atan(g["wheelbase_m"] * c["donus_kazanc"] * 2 * self.y / L2) / math.radians(g["max_steer_deg"])
            if self.durum == "takip":
                self.s += kis(kis(ist, -1, 1) - self.s, -3.0 * dt, 3.0 * dt)
        return gaz, self.s

    def ozet(self):
        d = None if self.x is None or not self.acik else round(max(0.0, self.x - self.g["front_m"]), 2)
        return {"durum": self.durum, "neden": self.neden, "mesafe": d, "hedef": self.c["mesafe_m"], "hiz": self.hiz}
