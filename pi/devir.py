# -*- coding: utf-8 -*-
"""V8'in devir modeli (../arac-sesi.md): gaz ve hızdan devir, yük, ateşleme ve vites. Yalnız standart kitaplık.

Aynı matematik dört yerde koşar: burası (araç), static/ses-motor.js (panel), MotorSesi.swift (telefon), MotorSesi.cs (benzetim). Sayılar
vites.PAKET'tedir ve static/ses/motor.bin ile ötekilere gider; tests/test_motor_ortak.py dördünü aynı sürüşte karşılaştırır. Birini
değiştiren hepsini değiştirir. Gaza dokunmaz: gazı kesen tek şey carpan'dır ve onu yalnız arac_sesi.py, "yapay vites" açıksa kullanır."""
import math

UST = 1.1                                                    # son vitesin tavanı kip hızının üstünde
MARS_S, PARLAMA_S = 0.55, 0.35                               # marş; ilk ateşlemeden sonra devrin yükseldiği süre
KISIK = 0.35                                                 # kesintinin dibinde kalan gaz (carpan)
EN_AZ_MPS, EN_AZ_YUK = 0.4, 0.15                             # bu hız ve gazın altında gaz kesilmez


class Devir:
    """adim() → devir (dev/dk), yuk 0…1, ates 0/1, no (vites), gecti (+1/−1 yalnız geçiş adımında), carpan ≤ 1."""

    def __init__(self, p):
        self.p = p
        self.sifirla()

    def sifirla(self):
        self.devir = self.yuk = self.t = 0.0
        self.mars = -1.0                                     # <0: motor kapalı; yoksa marştan beri geçen sn
        self.no, self.gecti, self.ates, self.carpan, self.sinirda = 1, 0, 0, 1.0, False
        self.g = 9.0                                         # son geçişten beri sn
        self.yon = 0
        self.kes = False                                     # devir kesici şu an kesiyor
        self.gy = 0.0                                        # vites kararının gördüğü gaz: hemen çıkar, yavaş iner (gazı bırakınca vites büyümez)

    def tavan(self, no, vmax):
        o = self.p["oranlar"]
        return UST * vmax * o[no - 1]

    def adim(self, dt, gaz, v, vmax, calis, vitesli=True, fren=False, bosta=False, kesebilir=False):
        """gaz 0…1; v işaretsiz m/sn; vmax seçili kipin tavanı; bosta: vites boşta, gaz yalnız motoru döndürür (dinleme)."""
        p, self.gecti = self.p, 0
        if not calis:
            self.sifirla()
            return
        rol, sin = p["rolanti"], p["sinir"]
        gaz = max(0.0, min(1.0, gaz))
        v, vmax = max(0.0, v), max(0.1, vmax)
        self.t += dt
        self.g += dt
        self.gy = max(gaz, self.gy - 0.7 * dt)
        if self.mars < 0:
            self.mars = 0.0
        self.mars += dt
        if self.mars < MARS_S:                               # marş: silindirler sıkıştırır, ateşleme yok
            self.devir, self.yuk, self.ates, self.carpan = 230.0 + 40.0 * math.sin(self.t * 34.0), 0.0, 0, 1.0
            return

        # Rölanti kendi içinde gezinir: iki yavaş dalga, hiç tam tekrar etmez
        ral = rol * (1 + p["gezinme"] * (0.6 * math.sin(self.t * 5.3) + 0.4 * math.sin(self.t * 13.7 + 1.0)))
        if self.mars < MARS_S + PARLAMA_S:
            ral = rol * 1.9
        n = len(p["oranlar"]) if vitesli else 1
        self.no = min(self.no, n)
        yuk = gaz
        if bosta or not vitesli:
            self.no = 1
        if bosta:
            tek = 0.0
        elif vitesli:
            tek = sin * v / self.tavan(self.no, vmax)
            self._sec(tek / sin, gaz, self.gy, n, fren)
            tek = sin * v / self.tavan(self.no, vmax)
        else:
            tek = rol + 0.9 * (sin - rol) * min(1.0, v / vmax) ** 0.8 if v > 0.05 else 0.0
        self.sinirda = tek > sin
        tek = min(tek, sin)
        kes_s = p["kesinti"]

        if self.yon > 0 and self.g < kes_s:                  # yukarı: ateşleme kesilir, devir yeni vitesin devrine iner
            self.devir += (max(tek, ral) - self.devir) * min(1.0, dt / max(dt, kes_s - self.g + dt))
            yuk, self.ates = 0.0, 0
        elif self.yon < 0 and self.g < 0.2:                  # aşağı: ara gaz, devir yeni vitesin devrine çıkar
            self.devir += (max(tek * 1.04, ral) - self.devir) * min(1.0, dt / 0.045)
            yuk, self.ates = max(gaz, 0.6 if self.g < 0.12 else 0.2), 1
        else:
            self.ates = 1
            # Debriyaj: teker motoru taşıyamayacak kadar yavaşsa kayar; motor gaza göre kendi devrine çıkar, teker yetişince kilitlenir
            if bosta:
                serbest = ral + (1.03 * sin - ral) * gaz ** 0.8 if gaz > 0.02 else ral
            else:
                serbest = ral + (p["kalkis"] * sin - ral) * gaz ** 0.7 if gaz > 0.02 else ral
            if tek >= serbest and not bosta:
                self.devir += (tek - self.devir) * min(1.0, dt / 0.05)
            else:
                self._serbest(dt, serbest, gaz, sin)
                if not bosta and gaz > 0.02:
                    yuk = min(1.0, 0.15 + gaz)
        # Devir kesici: sınırda ateşleme kesilir, devir biraz düşünce döner
        if self.devir >= sin * 0.998:
            self.kes = True
        elif self.devir < sin * 0.965 or (self.sinirda and int(self.t * 13) % 2):
            self.kes = False
        if self.kes:
            self.ates, yuk = 0, 0.0
        self.devir = max(0.35 * rol, min(sin, self.devir))
        self.yuk += (yuk - self.yuk) * min(1.0, dt / (0.012 if yuk > self.yuk else 0.03))      # gaz parmakla birlikte duyulsun
        self._carp(kes_s, kesebilir)

    def _serbest(self, dt, hedef, gaz, sin):
        """Volanın ataleti: gazla yükselir, gaz kesilince sürtünme ve motor freniyle düşer."""
        p, x = self.p, self.devir / sin
        if self.kes:
            hedef = 0.0
        if self.devir < hedef:
            h = p["yukselme"] * (0.35 + 0.65 * gaz) * min(1.0, (hedef - self.devir) / (0.07 * sin) + 0.1)
        else:
            h = -p["dusme"] * (0.35 + x) * min(1.0, (self.devir - hedef) / (0.05 * sin))
        self.devir += h * sin * dt

    def _sec(self, x, gaz, gy, n, fren):
        """x: tekerin bu viteste istediği devrin sınıra oranı. Az gazda erken, tam gazda sınıra yakın geçer."""
        yukari = 0.42 + 0.52 * gy ** 1.3
        asagi = 0.40 if fren else 0.22 + 0.22 * gaz
        if self.no < n and not fren and (x >= yukari and gaz > 0.02 or x >= 0.98) and (self.g >= self.p["ara"] or x >= 0.98 and self.g >= self.p["kesinti"] + 0.12):
            o, k = self.p["oranlar"], self.no + 1            # hız vitesten çabuk artıyorsa vites atlar: yavaş kipte sınırlayıcıda takılmaz
            while k < n and x * o[self.no - 1] / o[k - 1] >= 0.85 * yukari:
                k += 1
            self.no = k
            self._gec(1)
        elif self.no > 1 and x < asagi and self.g >= 0.3:
            self.no -= 1
            self._gec(-1)

    def _gec(self, yon):
        self.gecti, self.yon, self.g = yon, yon, 0.0

    def _carp(self, kes_s, kesebilir):
        """Yapay vites: gazın kısacık azalması. Birden düşer, rampayla döner."""
        self.carpan = 1.0
        if kesebilir and self.yon > 0 and self.g < kes_s:
            x = self.g / kes_s
            self.carpan = KISIK if x < 0.6 else KISIK + (1 - KISIK) * (x - 0.6) / 0.4
