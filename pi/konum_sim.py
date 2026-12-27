# -*- coding: utf-8 -*-
"""Gürültülü sahte sensörler: --sim ve testler için. Gerçek (bilinen) hareketten IMU, teker hızı ve GPS ölçümü üretir.
Gürültü değerleri TAHMİNDİR (MPU-6050 ve M8N veri sayfaları mertebesinde, motor titreşimi eklenmiş); araçta ölçülünce güncellenecek."""
import math
import os
import random

G = 9.81
ZEMIN = {"hali": (0.06, 0.14), "parke": (0.09, 0.02), "asfalt": (0.27, 0.05)}      # TAHMİN: (titreşim, salınım) g, hız başına
SENARYOLAR = ("devril", "carp", "savrul", "egim", "uydu", "kacik")


class SahteArac:
    def __init__(self, dingil_m, tohum=1, titresim_g=0.25, jiro_dps=1.5, jiro_kayma_dps=0.4, gps_beyaz_m=0.4, gps_kayan_m=1.5,
                 lat=41.0090, lon=28.9800, psi=0.3, gps_hz=5):
        self.rnd = random.Random(tohum)
        self.tit, self.jg, self.bz, self.gb, self.gk = titresim_g, jiro_dps, jiro_kayma_dps, gps_beyaz_m, gps_kayan_m
        self.L, self.lat, self.lon, self.gps_ara = dingil_m, lat, lon, 1.0 / gps_hz
        self.x = self.y = self.v = 0.0
        self.psi, self.t = psi, 0.0
        self.yatma = self.yokus = 0.0                    # gerçek duruş (rad): + sağa yatık, + burun yukarı
        self.kayma_wz = 0.0                              # direksiyondan bağımsız ek dönüş (rad/sn, + sol)
        self.sapma_rad = 0.0                             # servo ortasının gerçek kaçıklığı (rad, + sağ)
        self.vurus = []                                  # sıradaki yatay darbe örnekleri: (boy g, yan g)
        self.uydu, self.hdop, self.gps_var = 11, 0.9, True
        self.dengesiz = float(os.environ.get("ZIFYR_SIM_DENGESIZ") or 0)      # dengesiz teker: 5 m/sn'de bu kadar g (mekanik.py denemesi)
        self.zemin, self._dalga = os.environ.get("ZIFYR_SIM_ZEMIN"), 0.0        # hali | parke | asfalt (zemin_tani.py denemesi)
        self.puruz = None                                # yolun bozuk yerleri: f(x, y) → pürüz (mm); sarsinti.py denemesi
        self.teker_m, self.teker_tur = math.pi * 0.1, 0.0
        self.sapma = [self.rnd.gauss(0, gps_kayan_m), self.rnd.gauss(0, gps_kayan_m)]
        self._g_t = 0.0
        self.sen, self.sen_t = None, 0.0

    def imu(self, v, delta, dt=0.01, yatma=None, yokus=None):
        """Gerçek hareketi dt ilerletir, bir IMU örneği döndürür (Attitude çıktısıyla aynı alanlar)."""
        yatma = self.yatma if yatma is None else yatma
        yokus = self.yokus if yokus is None else yokus
        delta += self.sapma_rad
        # sınırlı yanal tutuş: ≈ 1,1 g
        w = -v * math.tan(delta) / self.L
        if abs(v) > 0.3:
            w = max(-1.1 * G / abs(v), min(1.1 * G / abs(v), w))
        w += self.kayma_wz
        ax, ay = (v - self.v) / dt / G, v * (w - self.kayma_wz) / G
        wx, wy = (yatma - self.yatma) / dt, -(yokus - self.yokus) / dt
        self.yatma, self.yokus, self.v = yatma, yokus, v
        self.psi += w * dt
        self.x += v * math.cos(self.psi) * dt
        self.y += v * math.sin(self.psi) * dt
        self.t += dt
        if self.vurus:
            k = self.vurus.pop(0)
            ax, ay = ax + k[0], ay + k[1]
        n = lambda s: self.rnd.gauss(0, s)               # noqa: E731
        tit = self.tit * min(1.0, 0.1 + abs(v) / 2)      # titreşim hızla artar
        self.teker_tur += v * dt / self.teker_m
        den = self.dengesiz * (v / 5) ** 2 if self.dengesiz else 0.0          # merkezkaç kuvveti hızın karesiyle artar
        if self.puruz and (h := self.puruz(self.x, self.y)):                  # tekerin 1,5 katında bir dalga: yerin ivmesi hızın karesiyle artar
            k = 1.5 * 2 * math.pi
            den_yol = h / 1000 * (k * v / self.teker_m) ** 2 / G * math.sin(k * self.teker_tur)
        else:
            den_yol = 0.0
        if self.zemin in ZEMIN:                              # hızlı titreşim ve yavaş salınım, ikisi de hızla büyür
            hizli, yavas = (q * (0.2 + abs(v)) for q in ZEMIN[self.zemin])
            self._dalga += (self.rnd.gauss(0, 2.2 * yavas) - self._dalga) * 0.3
            den_yol, tit_z = den_yol + self._dalga, hizli
        else:
            tit_z = tit
        kirp = lambda q, s: max(-s, min(s, q))           # noqa: E731
        ux, uy, uz = math.sin(yokus), math.cos(yokus) * math.sin(yatma), math.cos(yokus) * math.cos(yatma)
        return {"ax": kirp(ax + ux + n(tit), 4), "ay": kirp(ay + uy + 0.4 * den * math.sin(2 * math.pi * self.teker_tur) + n(tit), 4),
                "az": kirp(uz + den_yol + den * math.cos(2 * math.pi * self.teker_tur) + n(tit_z), 4),
                "gx": kirp(math.degrees(wx) + n(self.jg), 500), "gy": kirp(math.degrees(wy) + n(self.jg), 500),
                "gz": kirp(math.degrees(w) + self.bz + n(self.jg), 500)}

    def gps(self):
        """Sırası geldiyse GPS alanları, değilse None. Hata = yavaş kayan sapma + beyaz gürültü."""
        if self.t - self._g_t < self.gps_ara - 1e-9:
            return None
        dt, self._g_t = self.t - self._g_t, self.t
        a = math.exp(-dt / 60)
        kat = self.hdop / 0.9
        self.sapma = [s * a + self.rnd.gauss(0, self.gk * math.sqrt(1 - a * a)) for s in self.sapma]
        if not self.gps_var:
            return {"fix": 0, "sats": 2, "hdop": None}
        x, y = (p + kat * (s + self.rnd.gauss(0, self.gb)) for p, s in zip((self.x, self.y), self.sapma))
        hiz = max(0.0, abs(self.v) + self.rnd.gauss(0, 0.1))
        yon = self.psi + (math.pi if self.v < 0 else 0) + self.rnd.gauss(0, 0.15 / max(0.3, hiz))
        return {"fix": 1, "sats": self.uydu, "hdop": self.hdop, "lat": self.lat + math.degrees(y / 6371008.8),
                "lon": self.lon + math.degrees(x / (6371008.8 * math.cos(math.radians(self.lat)))),
                "gspd": hiz, "course": (90 - math.degrees(yon)) % 360}

    # ---- --sim'de elle denenen durumlar ----
    def senaryo(self, ad):
        if ad not in SENARYOLAR:
            raise ValueError(ad)
        if ad == "kacik":                                # aç / kapa: direksiyon ortası 1,2° sağa kaçık
            self.sapma_rad = 0.0 if self.sapma_rad else math.radians(1.2)
            return
        self.sen, self.sen_t = ad, 0.0
        if ad == "carp":
            self.vurus = [(-3.5, 0.6)] * 5

    def senaryo_adim(self, dt):
        """Dönüş: (yatma, yokuş) hedefi ya da (None, None)."""
        if self.sen is None:
            return None, None
        self.sen_t += dt
        t, ad = self.sen_t, self.sen
        rampa = lambda ac, sure, bek: ac * max(0.0, min(1.0, t / sure, (bek + 2 * sure - t) / sure))      # noqa: E731
        self.kayma_wz = 3.5 if ad == "savrul" and t < 0.8 else 0.0
        self.uydu, self.hdop = (4, 6.0) if ad == "uydu" and t < 20 else (11, 0.9)
        if t > 25 or (ad != "uydu" and t > 12):
            self.sen = None
        if ad == "devril":
            return rampa(math.radians(170), 0.6, 8), 0.0
        if ad == "egim":
            return 0.0, rampa(math.radians(28), 1.0, 6)
        return 0.0, 0.0
