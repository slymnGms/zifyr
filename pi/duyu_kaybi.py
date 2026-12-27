# -*- coding: utf-8 -*-
"""Sürerken kaybolan ölçüm (../koruma.md § 9): gidiş yönü tümden kör kalırsa araç durur, teker darbesi gelmezse hız "bilinmiyor" sayılır.

Yalnız güvenli yana çalışır: gazı hiçbir zaman artırmaz. Sayılar hesapla seçildi, gerçek araçta denenmedi."""

KOR_S = 0.15                 # gidiş yönü bu kadar tümden susarsa yumuşak duruş (kart susması zaten 200 ms sonra "lost" olur)
GAZ_ESIK = 0.05              # bunun altındaki gaz tekeri döndürmeye yetmeyebilir: darbe beklenmez
YOL_M, SURE_S = 0.35, 0.3    # hesaba göre bu kadar yol ve süre darbesiz geçerse tel kopuk sayılır (bizde darbe arası 4,7 cm; seyrek darbeli araçta beş darbelik yol)
KOD_S = 1.0                  # arıza kodu bundan sonra yazılır: ağır kalkışta bir an görünüp sönmesin


class DuyuKaybi:
    def __init__(self, adim_m=0.047):
        self.adim_m = adim_m            # iki darbe arasındaki yol
        self.sabit = 0.0                # okunan hız ne zamandır değişmedi (sn)
        self.yon, self.gordu, self.kor_t = 0, False, 0.0
        self.v = 0.0                    # gazdan kestirilen hız (işaretli); darbe geldikçe ölçülene çekilir
        self.yol = self.sure = 0.0      # son darbeden beri gazla geçen hesap yolu ve süresi
        self.kopuk, self.kopuk_t = False, 0.0
        self._odo = self._ws = None

    # ---- teker hızı ----
    def teker(self, dt, ws, odo, model, out, geri):
        """model(v): bir adım sonraki hesap hızı. Dönüş: ölçülen hıza güvenilir mi? Güvenilmezse hız self.v'dir."""
        self.v = model(self.v)
        # Darbe kanıtı: yol sayacı ilerledi, hız arttı ya da sabit kaldı. Yalnız "hız sıfırdan büyük" yetmez: kopan telde okunan hız
        # adım / geçen süre diye söner. Sabit sayılan süre, sönen hızın 0,01 m/sn değişeceği sürenin iki katıdır
        eski, artti = self._ws or 0.0, odo is not None and self._odo is not None and odo != self._odo
        self.sabit = self.sabit + dt if self._ws is not None and abs(ws - self._ws) < 0.005 else 0.0
        darbe = ws > 0.03 and (artti or ws > eski + 0.005 or self.sabit > max(0.1, 0.02 * self.adim_m / ws ** 2))
        self._ws, self._odo = ws, odo
        if darbe:
            if ws > 0.6 * eski:                               # son darbeyle aynı turda sönmeye başlayan hız kestirimi aşağı çekmesin
                self.v = -ws if geri else ws
            self.yol = self.sure = self.kopuk_t = 0.0
            self.kopuk = False
        elif abs(out) > GAZ_ESIK and (out > 0 or geri):       # ileri giderken eksi gaz frendir, darbe kesilmesi olağandır
            self.yol += abs(self.v) * dt
            self.sure += dt
            if self.yol > max(YOL_M, 5 * self.adim_m) and self.sure > SURE_S:
                self.kopuk = True
        elif not self.kopuk and abs(self.v) < 0.05:           # araç durdu: eski yol birikmesin
            self.yol = self.sure = 0.0
        if self.kopuk:
            self.kopuk_t += dt
        return not self.kopuk

    def teker_yok(self):
        """Ölçüm hiç gelmiyor (kart sustu ya da sensör takılı değil): burada söylenecek bir şey yok."""
        self.yol = self.sure = self.kopuk_t = self.v = 0.0
        self.kopuk, self._odo, self._ws = False, None, None

    # ---- mesafe ----
    def kor(self, dt, yon, tam, yuruyor):
        """tam: gidiş yönünde hiçbir sensör ölçmüyor. Dönüş: araç şimdi durdurulsun mu (kayıp başına bir kez)?"""
        if yon != self.yon:                                   # yön değişti: öbür yön baştan körse bu bir kayıp değildir
            self.yon, self.gordu = yon, False
        if not tam:
            self.gordu, self.kor_t = True, 0.0
            return False
        self.kor_t += dt
        if not self.gordu or self.kor_t < KOR_S:
            return False
        self.gordu = False
        return yuruyor

    def kodlar(self):
        return ["P-031"] if self.kopuk and self.kopuk_t > KOD_S else []
