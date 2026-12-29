# -*- coding: utf-8 -*-
"""Garaja yanaşma testlerinin dünyası: As + garaj_hat.Garaj, göz duvarları, lastiği iten bordür, arka kamera ve garajın izin atışı.
Dünya çerçevesi garaj_yanas.py ile aynı: x gözden dışarı (ağız 0), y sağa, yön 0 burun dışarıda. Ölçüler: blender/v3/src/garaj.py, tools/garaj_pit_yol.py."""
import collections
import json
import math
import unittest

import garaj_hat
import garaj_yanas as gy
import isaret
from tests.asistan_ortak import KIM, As
from tests.isaret_ortak import S, bm
from tests.test_park_asistan import olc

BORDUR = {"tek": ((0.32, 0.247), (0.08, 0.164), (-0.424, 0.164), (-0.494, 0.159), (-0.608, 0.159)),
          "pit": ((0.10, 0.247), (-0.16, 0.164), (-0.44, 0.164), (-0.51, 0.159), (-0.62, 0.159))}
YAN = {"tek": ((0.0, 0.24), (-0.775, 0.24)), "pit": ((0.0, 0.276), (-0.10, 0.267), (-0.239, 0.267), (-0.24, 0.248), (-0.825, 0.248))}
DIP = {"tek": 0.775, "pit": 0.825}
KARSI = 1.30                                      # pit yolunun eni
TEKER_Y = 0.154


def ara(L, x):
    """Azalan x'li (x, değer) çizgisi."""
    for (x0, a), (x1, b) in zip(L, L[1:]):
        if x1 <= x <= x0:
            return a + (b - a) * (x0 - x) / (x0 - x1)
    return L[-1][1] if x < L[-1][0] else None


def duvarlar(tip):
    o = [("d", -DIP[tip], -0.30, -DIP[tip], 0.30)]
    for s in (-1, 1):
        L = YAN[tip]
        o += [("d", a[0], s * a[1], b[0], s * b[1]) for a, b in zip(L, L[1:])]
        if tip == "tek":                                     # gövdenin ön yüzü ve şarj kolu
            o.append(("d", 0.0, s * 0.24, 0.0, s * 0.27))
        else:                                                # ayak, komşu gözdeki aracın burnu, karşı sıra
            o += [("d", 0.0, s * 0.276, 0.0, s * 0.324), ("d", -0.10, s * 0.324, -0.10, s * 0.90)]
    if tip == "tek":
        o += [("c", -0.64, 0.0, 0.011), ("d", -0.71, -0.046, -0.71, 0.046)]
    else:
        o.append(("d", KARSI, -1.5, KARSI, 1.5))
    return o


class SahteGoz:
    def __init__(self):
        self.son_ok = -1e9

    def neden(self, now):
        return None if now - self.son_ok < 0.5 else "Kameradan yeni görüntü gelmiyor"

    def close(self):
        pass


class GarajDunya(As):
    def __init__(self, tip="tek", bas=(0.8, 0.0, 0.0), kamera_hata=(1.0, 0.0, 0.0), dir_kay=0.0, engel=(), kol=True, koni=35.0, dip_var=True, **kw):
        """kamera_hata: (odak oranı, eğim derece, yana dönüklük derece). dir_kay: direksiyonun orta kaçıklığı (derece). koni: sensörün gerçek yarım açısı."""
        self.tip, self.kh, self.dk = tip, kamera_hata, math.radians(dir_kay)
        D = duvarlar(tip)
        if not kol:
            D = [e for e in D if e[0] != "c" and e[1:] != (-0.71, -0.046, -0.71, 0.046)]
        super().__init__(bas, duvar=D + list(engel), **kw)
        self.sgoz = SahteGoz()
        self.G = self.p.garaj = garaj_hat.Garaj(self.p, self.cfg, self.m, self.a, dizin=self.veri.name, saat=lambda: self.t0, goz=self.sgoz)
        self.dip_var, self.dip_kes = dip_var, None                # garajın dip algılayıcısı; dip_kes: araya giren şey (m)
        self.ilerle, self.dip_yas, self.yigin = None, 40, None     # dip_yas: ölçümün yaşı (ms); yigin: liste ise izinler ağda birikiyor
        self.G.kod, self.G.kenar, self.yanki, self.durum_t = "ABCDEFGHJKLM", True, None, -1.0
        self.ark = {"kenar_uydur": True, "kamera": dict(gy.KAMERA), "isaretler": {str(n): {"gorev": "garaj", "olcu_m": 0.08} for n in range(100, 120)}}
        self.ark_g = {"kamera": {**gy.KAMERA, "fx": 471 * kamera_hata[0], "fy": 471 * kamera_hata[0], "egim_deg": kamera_hata[1]}}
        self.ab = isaret.Bulucu(self.ark, 0.0)
        self.asira, self.at, self.an, self.isaret_var, self.no = collections.deque(), 0.0, 0, True, 100
        self.yol_izin = self.goz_izin = True
        self.izin_var = True
        self.izin_t = 0.0
        o = self.o.adim
        self.o.adim = lambda now, dt: (o(now, dt), self._garaj_dis(now), self.G.adim(now, dt))
        self.G.baglan(garaj_hat.Hat("ABCDEFGHJKLM"))
        if koni != 35.0:
            self.park.set = lambda v, asil=self.park.set: asil({u["id"]: olc(u, self.engeller(self), koni=koni) for u in self.cfg["sonars"]})
        self.esikte = None                                   # huniye girerken gerçek (yan, açı°)
        self.kacti, self.itme = False, 0.0

    # ---- fizik ----
    def fizik(self, dt):
        super().fizik(dt)
        self.yon += self.v * math.tan(self.dk) / self.g["wheelbase_m"] * dt
        self._bordur()
        if self.x < -gy.TIP[self.tip].dayanak:               # arka lastik dayanakta
            self.x, self.v = -gy.TIP[self.tip].dayanak, 0.0

    def _bordur(self):
        """Kural garaj_giris.py ile aynı: bordürü geçen lastik iter, aks yana kaymaz, öteki aks yerinde kalır."""
        L = self.g["wheelbase_m"]
        for _ in range(3):
            for arka in (True, False):
                d = 0.0
                c, s = math.cos(self.yon), math.sin(self.yon)
                for w in (1, -1):
                    for u in (-0.031, 0.0, 0.031):
                        f, r = u + (0.0 if arka else L), w * TEKER_Y
                        X, Y = self.x + f * c - r * s, self.y + f * s + r * c
                        y = ara(BORDUR[self.tip], X)
                        if y is None:
                            continue
                        q = w * Y - y
                        if q > 0 and X > BORDUR[self.tip][0][0] - 0.005:
                            self.kacti = True                # lastik huninin dışına düştü
                        if q > abs(d):
                            d = -w * q
                if d:
                    self.itme += abs(d)
                    if arka:
                        self.y += d
                        self.yon -= d / L
                    else:
                        self.yon += d / L

    # ---- arka kamera ve garaj ----
    def _garaj_dis(self, now):
        if self.G.bakiyor(now) and now - self.at >= 1 / 15:
            self.at, self.an = now, self.an + 1
            self.asira.append((now, self._kare()))
        while self.asira and now - self.asira[0][0] >= 0.08:
            t, im = self.asira.popleft()
            self.sgoz.son_ok = now
            self.G.kare(t, [] if im is None else self.ab.bul(im))
        if self.G.hat and now - self.durum_t >= 0.1:
            self.durum_t = now
            self.yanki = json.loads(self.G.durum_yaz(self.G.hat)[32:])["n"]
        if self.izin_var and now - self.izin_t >= 0.1:
            self.izin_t = now
            g = self.G.gorev
            m = {"tur": "izin", "gorev": g and g["gorev"], "no": self.no, "yol": self.yol_izin, "goz": self.goz_izin, "dip_m": self.dip_m() if self.dip_var else None,
                 "dip_yas_ms": self.dip_yas, "durum_n": self.yanki, "ilerle_m": self.ilerle}
            self.G.hat_mesaj(m, now) if self.yigin is None else self.yigin.append(m)

    def dip_m(self):
        x = gy.TIP[self.tip].dip + min(1.0, self.x - self.g["rear_m"])
        return round(max(0.0, min([q for q in (x, self.dip_kes) if q is not None])), 3)

    def _kare(self):
        if not self.isaret_var:
            return None
        d, yan = gy.TIP[self.tip].isaret
        th = self.yon + math.radians(self.kh[2])
        c, s = math.cos(th), math.sin(th)
        dx, dy = -d - self.x, yan - self.y
        f, r = -(dx * c + dy * s), -(-dx * s + dy * c)       # arkaya bakan çerçeve
        return S.ciz([S.levha(self.no, f, r, 0.06 if self.tip == "tek" else 0.07, 180 - math.degrees(th), 0.08)], self.ark_g, gurultu=4, bulanik=0.5, burun=0.0, tohum=self.an)

    # ---- senaryo ----
    def gorev(self, is_="gir", ad="g-1", **ek):
        self.sur(2.0)                                        # sensörler ve jiroskop sıfırı: araç çoktan açık
        y = self.G.hat_mesaj({"tur": "gorev", "gorev": ad, "is": is_, "no": self.no, "tip": self.tip, **ek}, self.t0)
        if y["tamam"]:
            self.sur(0.2)
        return y

    def bitir(self, sn=125.0, her=None):
        t = self.t0
        while self.G.K.acik and self.t0 - t < sn:
            x = self.x
            self.adim()
            e = self.G.K.esik
            if x > e >= self.x and self.G.K.is_ == "gir":
                self.esikte = self.y, math.degrees(self.yon)
            if her:
                her(self)
        self.sur(1.0)
        return self.G.durum()

    def kapat(self):
        self.G.close()
        super().kapat()


class Taban(unittest.TestCase):
    def kur(self, *a, **kw):
        d = GarajDunya(*a, **kw)
        self.addCleanup(d.kapat)
        return d


__all__ = ["GarajDunya", "Taban", "KIM", "bm", "gy", "garaj_hat"]
