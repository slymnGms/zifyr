# -*- coding: utf-8 -*-
"""Anahtarla ve baş hareketiyle sürüş (../erisim.md). İkisi de basılı tutunca gider, bırakınca durur; kip_ortak.Kip'ten türer.

Çıkış yine bir İSTEKTİR: Pilot.command'dan girer; kilit, otomatik fren, düşme, çocuk modu ve STOP üstündedir. Durduran her neden araçta
sınanır, telefona güvenilmez: basış sürekli yinelenmezse (NABIZ_S), en uzun basış dolarsa, yüz kaybolursa ya da baş çok dönerse kip KAPANIR.
Yeniden başlamak için anahtarın bırakıldığı görülmeli (erisim.py): takılı kalan anahtar aracı bir kez, en çok en uzun basış kadar yürütür."""
from kip_ortak import Kip, kis

YON = {"ileri": (1, 0.0), "sol": (1, -0.7), "sag": (1, 0.7), "geri": (-1, 0.0)}      # (gidiş, direksiyon [+ sağ])
EN_UZUN = (5, 10, 20)                                        # sn; sahibin seçebildikleri. Başka değer yok
ENGEL_S = 0.4                                                # asistan bu kadar süre frende kalırsa kip kapanır; ilk an önceki yönün freni sayılmasın
YUZ_S = 0.4                                                  # yüz bu kadar görünmezse dur
OLU, TAM, COK = 7.0, 28.0, 45.0                              # baş açısı (derece): ortadaki boşluk, tam direksiyon, "başka yere bakıyor"
ORTA = 10.0                                                  # kalkarken baş bundan az dönük olmalı
DIR_HIZ = 2.0                                                # direksiyonun en hızlı değişimi (tam sapma / sn)


def bas_direksiyon(a):
    """Baş açısından (derece, + sağa) direksiyon isteği −1…1."""
    return kis((abs(a) - OLU) / (TAM - OLU), 0.0, 1.0) * (1 if a > 0 else -1)


class Basili(Kip):
    HIZ, HIZ_DONUS = 0.5, 0.35                               # m/sn (1,8 ve 1,3 km/sa); gaz ayrıca Hız 1 sınırındadır
    surucu = True                                            # aracı sürücü yürütüyor: "kendi gidiyor" ışığı yanmaz (isik_merkez.py)
    en_uzun = EN_UZUN[1]

    def ac(self, now):
        super().ac(now)
        self.s, self._engel = 0.0, 0.0

    def bak(self, now, engel, dt):
        """Kapattıysa True."""
        self._engel = self._engel + dt if engel and self.durum == "suruyor" else 0.0
        if now - self.bas_t > self.en_uzun:
            self.kapat("En uzun basış doldu, bırakıp yeniden bas")
        elif self._engel > ENGEL_S:
            self.kapat("Önünde engel var" if self.yon > 0 else "Arkanda engel var")
        return not self.acik

    def ozet(self, now, engel):
        return {**super().ozet(now, engel), "kalan": round(max(0.0, self.en_uzun - (now - self.bas_t)), 1) if self.acik else None}


class Anahtar(Basili):
    kaynak, ad = "anahtar", "Anahtarla sürüş"
    secili = "ileri"

    def sec(self, yon):
        """Basmadan önce, engeller sorulmadan: arka sensör yalnız geri giderken aranır."""
        self.secili = yon
        self.yon = YON[yon][0]

    def sur(self, now, dt, v, engel):
        if self.bak(now, engel, dt):
            return None
        s = YON[self.secili][1]
        return self.HIZ_DONUS if s or self.yon < 0 else self.HIZ, s


class Bas(Basili):
    kaynak, ad = "bas", "Baş hareketiyle sürüş"
    aci_, yuz_t = 0.0, -1e9

    def ornek(self, now, a):
        """Telefondan her karede: açı (derece, + sağa) ya da yüz yoksa None. Yalnız son değer tutulur, hiçbir yere yazılmaz."""
        if a is not None:
            self.aci_, self.yuz_t = a, now

    def engel(self, now, p):
        if now - self.yuz_t > YUZ_S:
            return "Yüzün görünmüyor"
        return "Önce karşıya bak" if abs(self.aci_) > ORTA else None

    def sur(self, now, dt, v, engel):
        if self.bak(now, engel, dt):
            return None
        if now - self.yuz_t > YUZ_S:
            return self.kapat("Yüzün görünmüyor")
        if abs(self.aci_) > COK:
            return self.kapat("Başını çok çevirdin")
        self.s += kis(bas_direksiyon(self.aci_) - self.s, -DIR_HIZ * dt, DIR_HIZ * dt)
        return self.HIZ - (self.HIZ - self.HIZ_DONUS) * abs(self.s), self.s
