# -*- coding: utf-8 -*-
"""Olay anında kendiliğinden kare (../cekimler.md): atlama, yeni en yüksek hız ve yeni en iyi tur. cekim_bag.py bağlar.

Varsayılan KAPALI. Açıkken yakalanan her an ekranda söylenir, sürüş özetinde durur. Araca komut vermez, kurgu yapmaz: RAM'de dönen
son saniyelerden bir fotoğraf ve kısa klip ayırır. Eşikler tahmindir, araçta ölçülecek."""
import collections
import math

UCUS_G, UCUS_S = 0.45, 0.12                                  # toplam ivme bu kadar düşük ve bu kadar sürerse teker yerde değildir (≈ 2 cm'lik atlama)
EN_UZUN_UCUS_S = 1.0                                         # daha uzunu atlama değil düşmedir ya da sensör bozuktur
EN_AZ_HIZ = 0.8                                              # araç elde taşınırken ya da dururken sayılmaz (m/sn)
REKOR_EN_AZ, REKOR_PAY, REKOR_DUS = 2.0, 1.03, 0.9           # rekor: eskisinden %3 hızlı; tepe geçince (hız %10 düşünce) bildirilir
SONRA_S, KLIP_S = 2.5, 8.0                                   # olaydan sonra beklenen; klibin boyu
ARA_S, EN_COK = 6.0, 12                                      # iki klip arası; bir sürüşte en çok
ADLAR = {"atlama": "Atlama", "hiz": "Yeni en yüksek hız", "tur": "Yeni en iyi tur"}


def tr(x, k=1):
    return f"{x:.{k}f}".replace(".", ",")


class Yakala:
    def __init__(self, acik=False, rekor=0.0):
        self.acik, self.rekor = acik, rekor
        self.tepe = self.tepe_t = 0.0
        self.ucus = self.ucus_v = None
        self.bekleyen = collections.deque()                  # (çekilecek an, olay anı, tür, metin)
        self.son_t, self.turlar = -1e9, 0
        self.surus, self.liste = None, []                    # bu sürüşün yakaladıkları: sürüş özetinde görünür
        self.v = 0.0

    def ayarla(self, acik):
        self.acik = acik
        self.bekleyen.clear()
        self.tepe, self.ucus = 0.0, None

    def _olay(self, t, tur, metin):
        if self.acik and t - self.son_t >= ARA_S and len(self.liste) + len(self.bekleyen) < EN_COK:
            self.son_t = t
            self.bekleyen.append((t + SONRA_S, t, tur, metin))

    def imu(self, t, o):
        """Her hareket sensörü örneğinde."""
        if not self.acik:
            return
        try:
            a = math.sqrt(o["ax"] ** 2 + o["ay"] ** 2 + o["az"] ** 2)
        except (KeyError, TypeError):
            return
        if a < UCUS_G:
            if self.ucus is None:
                self.ucus, self.ucus_v = t, abs(self.v)
        elif self.ucus is not None:
            sure, v, self.ucus = t - self.ucus, self.ucus_v, None
            if UCUS_S <= sure <= EN_UZUN_UCUS_S and v >= EN_AZ_HIZ:
                self._olay(t, "atlama", f"{tr(sure, 2)} sn havada")

    def adim(self, now, p, surus_no):
        """Dönüş: çekilecek an (t, tür, metin) ya da None. Sürüş döngüsünden."""
        self.v = p.v
        if surus_no != self.surus:                           # START: yeni sürüş
            self.surus, self.liste, self.turlar = surus_no, [], 0
        if not self.acik:
            return None
        self._hiz(now, p)
        self._tur(now, p)
        if self.bekleyen and now >= self.bekleyen[0][0]:
            return self.bekleyen.popleft()[1:]
        return None

    def _hiz(self, now, p):
        kayan = p.speed_src not in ("wheel", "sim") or p.yardim.h.m["patinaj"].on or self.ucus is not None      # boşa dönen teker rekor olmaz
        v = 0.0 if kayan else p.v
        if kayan:
            self.tepe = 0.0
        elif v > max(self.tepe, REKOR_EN_AZ, self.rekor * REKOR_PAY):
            self.tepe, self.tepe_t = v, now
        elif self.tepe and v < self.tepe * REKOR_DUS:
            self.rekor, self.tepe = self.tepe, 0.0
            self._olay(self.tepe_t, "hiz", f"{tr(self.rekor * 3.6)} km/sa")

    def _tur(self, now, p):
        T = list(p.isaret.tur.turlar) if p.isaret else []
        n, self.turlar = self.turlar, len(T)
        if len(T) > max(n, 1) and T[-1] < min(T[:-1]):       # ilk tur kıyaslanacak tur değildir
            self._olay(now, "tur", f"{tr(T[-1] / 1000, 2)} sn")
