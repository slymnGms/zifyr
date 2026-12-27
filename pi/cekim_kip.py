# -*- coding: utf-8 -*-
"""Süren çekimler: parkta zaman atlama ve yola göre hızlandırılmış video (../cekimler.md). cekim_bag.py kullanır.

İkisi de yalnız kare toplar, araca hiçbir komut vermez. adim() sürüş döngüsünden çağrılır: dosya yok, bekleme yok."""

ARALIK = (5, 15, 60)                                         # zaman atlama: iki kare arası (sn)
PARK_FPS, YOL_FPS = 24, 30
PARK_EN_COK_S = 3 * 3600                                     # pil payı: açık Pi birkaç watt çeker
PARK_PIL = 35                                                # % · altında başlamaz, inince biter (eve dönecek pay)
KAMERA_SUS = 3                                               # bu kadar aralık boyunca yeni kare gelmezse biter
ADIM_M = 0.10                                                # yol videosu: bu kadar yolda bir kare
YOL_BOS_S = 600.0                                            # araç bu kadar kıpırdamazsa yol videosu biter
EN_AZ_KARE = 12


class Kip:
    tur, fps = "", 0

    def __init__(self, isci):
        self.isci, self.kap, self.t0, self.kare_n = isci, None, 0.0, 0

    @property
    def acik(self):
        return self.kap is not None

    def _ac(self, now, **ek):
        self.kap, self.t0, self.kare_n = {}, now, 0
        self.isci.ver(self.isci.ac, self.kap, self.tur, {"fps": self.fps, **ek})

    def bitir(self, neden=None, **ek):
        """neden None: sahibi bitirdi."""
        if self.kap is None:
            return
        k, self.kap = self.kap, None
        self.isci.ver(self.isci.kapat_cekim, k, self.fps, EN_AZ_KARE, {"bitis": neden, **ek})
        if neden and not k.get("hata"):
            self.isci.soyle(f"Çekim bitti: {neden}")

    def _yaz(self, jpeg, sira):
        """sira: videonun kaçıncı karesi."""
        k = self.kap                                         # öbür iş parçacığı bu arada bitirmiş olabilir
        if k is not None and self.isci.kare(k, sira / self.fps, jpeg):
            self.kare_n += 1


class Park(Kip):
    tur, fps = "park", PARK_FPS

    def engel(self, p):
        b = p.battery
        if abs(p.v) > 0.05 or abs(p.out_t) > 0.02 or abs(p.inp["t"]) > 0.02:
            return "Önce aracı durdur"
        if not getattr(b, "takili", True):
            return None                                      # pil ölçümü olmayan araç: yalnız süre sınırı
        if b.state in ("low", "cutoff") or b.stop or b.pct is not None and b.pct <= PARK_PIL:
            return f"Pil %{PARK_PIL} üstünde olmalı"
        return None

    def basla(self, now, p, cam, ad, aralik):
        if e := self.engel(p):
            return e
        self.cam, self.ad, self.aralik, self.son, self.sus = cam, ad, aralik, None, 0
        self.sonraki = now
        self._ac(now, kamera=ad, aralik=aralik)
        return None

    def adim(self, now, p):
        if self.kap is None:
            return
        if self.kap.get("hata"):
            return self.bitir("diske yazılamadı")
        if self.engel(p):
            return self.bitir("pil azaldı" if abs(p.v) <= 0.05 and abs(p.out_t) <= 0.02 and abs(p.inp["t"]) <= 0.02 else "araç hareket etti")
        if p.power.state in ("stopping", "shut"):
            return self.bitir("araç kapatıldı")
        if now - self.t0 >= PARK_EN_COK_S:
            return self.bitir("3 saat doldu")
        if now < self.sonraki:
            return
        self.sonraki = max(self.sonraki + self.aralik, now)
        f = self.cam.frame
        if f is None or f is self.son:                       # donmuş görüntü videoya girmesin
            self.sus += 1
            if self.sus >= KAMERA_SUS:
                self.bitir("kameradan görüntü gelmiyor")
            return
        self.son, self.sus = f, 0
        self._yaz(f, self.kare_n)

    def ozet(self, now):
        return {"acik": True, "kare": self.kare_n, "sure": int(now - self.t0), "aralik": self.aralik, "kamera": self.ad} if self.acik else {"acik": False}


class Yol(Kip):
    """Kare zamanı yerine gidilen yol: her ADIM_M için videoda bir kare. Araç kameranın yetişemeyeceği kadar hızlıysa
    (30 kare/sn'de 3 m/sn üstü) aradaki yerlere önceki kare konur: video yine yolla aynı hızda ilerler, yalnız biraz kesikli olur."""
    tur, fps = "yol", YOL_FPS

    def engel(self, p):
        if p.speed_src not in ("wheel", "sim"):
            return "Teker hızı ölçülmüyor"
        return None if p.power.drive_ok else "Önce aracı başlat"

    def basla(self, now, p):
        if e := self.engel(p):
            return e
        self.yol, self.k, self.atlanan, self.t, self.hareket_t = 0.0, -1, 0, now, now
        self._ac(now)
        return None

    def adim(self, now, p):
        if self.kap is None:
            return
        dt, self.t = max(0.0, min(0.2, now - self.t)), now
        if p.v > 0.03:                                       # geri giderken yol ilerlemez, kare alınmaz
            self.yol += p.v * dt
            self.hareket_t = now
        if self.kap.get("hata"):
            self.bitir("diske yazılamadı")
        elif not p.power.drive_ok:
            self.bitir("araç kapatıldı")
        elif self.engel(p):
            self.bitir("teker hızı okunamıyor")
        elif now - self.hareket_t > YOL_BOS_S:
            self.bitir("araç 10 dakikadır duruyor")

    def kare(self, jpeg):
        """Kamera iş parçacığından, her yeni karede."""
        if self.kap is None:
            return
        k = int(self.yol / ADIM_M + 1e-6)
        if k > self.k:
            self.atlanan += k - self.k - 1 if self.k >= 0 else 0
            self.k = k
            self._yaz(jpeg, k)

    def bitir(self, neden=None):
        if self.kap is not None:
            super().bitir(neden, m=round(self.yol, 1), atlanan=self.atlanan)

    def ozet(self, now):
        return {"acik": True, "kare": self.kare_n, "m": round(self.yol, 1), "seyrek": self.atlanan > self.kare_n * 0.2} if self.acik else {"acik": False}
