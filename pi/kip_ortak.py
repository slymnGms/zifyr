# -*- coding: utf-8 -*-
"""Kendi giden kiplerin ortak yanı (../kendi-surus.md): basılı tutma, hız denetimi, takılma ve araç üstünde yol ölçümü.

Kip   : gezinti.py, rota.py ve yer_park.py bundan türer. isaret_kip.IsaretMerkezi'nin kipidir, yani çıkışı bir İSTEKTİR: Pilot.command'dan
        girer; kilit, asistan, düşme, çocuk modu, yardımcı ve STOP onun üstündedir. Yalnız düğme basılıyken gider. Her durma nedeni kipi
        KAPATIR, yeniden başlamak için yeniden basılır.
Olcer : teker sayacı ve jiroskoptan aracın yerel yeri. Eksenler oda.py ile aynı: x ileri, y sağ, yön rad (+ sağa), nokta arka aks."""
import collections
import math

from geri_iz import geri_tavan
from isaret_kip import ileri_tavan

EN_AZ_GAZ = 0.022                                            # Pilot 0,02 altını nötr sayar
NABIZ_S, ONAY_S = 0.4, 0.5                                   # geri_iz.py ile aynı: telefon susunca durma, basınca kıpırdamadan önceki süre
KOR_S = 0.25                                                 # kartın "bilinmiyor" dediği kısa süre: gaz kesik bekler
EGIM = 6.0
DUSME_YOK = "Düşme sensörü yok: merdiveni ve masa kenarını görmez"


def kis(x, a, b):
    return max(a, min(b, x))


def aci(x):
    return (x + math.pi) % (2 * math.pi) - math.pi


def yol_bak(p, s, yon):
    """Direksiyon s (−1…1, + sağ) ile yon'a gidilirse koridordaki ilk engele uzaklık (m) ya da None. Pilot'un asistan durumunu değiştirmez."""
    pa = p.pa
    saklanan = pa.near, pa.hits, pa.points
    try:
        return pa.path_dist(list(p.sonar.units.values()), s * math.radians(p.cfg["geometry"]["max_steer_deg"]), yon)
    finally:
        pa.near, pa.hits, pa.points = saklanan


class Olcer:
    """Jiroskopun sıfırı araç dururken burada ölçülür: hareket.py'nin süzgeci yavaş kalkışta dönüşün bir bölümünü sıfır sanabiliyor."""

    def __init__(self, darbe_m, L, maks):
        self.darbe_m, self.L, self.maks = darbe_m, L, maks
        self.x = self.y = self.th = 0.0
        self.toplam = 0.0                                    # gidilen yol, yönsüz
        self._odo, self._pay, self._yon, self._don = None, 0.0, 1, None
        self._duran, self._b, self._b_t, self._ilk = 0.0, 0.0, 0.0, collections.deque()

    def _yol(self, p, dt):
        """Darbeler arasını hız doldurur; sayacı bir darbeden çok geçemez."""
        dv, yon = abs(p.v) * dt, 1 if p.esc_fwd else -1
        if yon != self._yon:
            self._yon, self._pay = yon, self.darbe_m - self._pay      # mıknatıs aynı yerden geri geçer
        odo = (getattr(p.esp, "d", None) or {}).get("odo")
        once, self._odo = self._odo, odo
        if not isinstance(odo, (int, float)) or not isinstance(once, (int, float)):
            return dv * yon
        d = odo - once
        if not -1e-6 <= d <= 0.35 + 0.3 * abs(p.v):          # sayaç sıçradı: hızla sür
            return dv * yon
        pay = kis(self._pay + dv - d, 0.0, self.darbe_m)
        ds, self._pay = d + pay - self._pay, pay
        return ds * yon

    def adim(self, now, dt, p):
        """Dönüş: (gidilen yol [geri −], dönüş [+ sağa])"""
        h, ds = p.yardim.h, self._yol(p, dt)
        don, once = h.donus_top, self._don
        self._don = don
        if once is None or p.yardim.bozuk or not h.taze(now):
            dth = ds * math.tan(p.out_s * self.maks) / self.L
        else:
            ham = don - once + h.bz * dt                     # süzgecin çıkardığı sıfır geri eklenir
            if abs(p.v) < 0.02 and abs(ds) < 1e-6:
                self._duran += dt
            else:
                self._duran = 0.0
            if self._duran > 0.5:                            # araç duruyor: yön ilerlemez, sıfır ölçülür
                self._ilk.append((ham, dt))
                while sum(t for _, t in self._ilk) > 1.0:    # son 1 sn beklenir: araç kalkmış, sayaç daha görmemiş olabilir
                    w, t = self._ilk.popleft()
                    self._b_t = min(30.0, self._b_t + t)
                    self._b += (w / max(t, 1e-3) - self._b) * t / self._b_t
                dth = 0.0
            else:
                b = self._b if self._b_t > 0.5 else h.bz
                dth = -(ham - b * dt)
                if self._ilk:
                    dth -= sum(w - b * t for w, t in self._ilk)
                    self._ilk.clear()
        self.x += ds * math.cos(self.th + dth / 2)
        self.y += ds * math.sin(self.th + dth / 2)
        self.th = aci(self.th + dth)
        self.toplam += abs(ds)
        return ds, dth


class Kip:
    kaynak = ad = None
    kamerasiz = True                                         # isaret_kip.engeller: kamera aranmaz
    HIZ = 0.35                                               # m/sn

    def __init__(self, cfg, dizi):
        """dizi: asistan.Asistan (yer ölçümü, yasak bölgeler, uyarı onayı)."""
        self.cfg, self.a, self.g = cfg, dizi, cfg["geometry"]
        self.maks, self.L = math.radians(self.g["max_steer_deg"]), self.g["wheelbase_m"]
        self.tavan = cfg["modes"][0]["limit"]
        self.yon = 1                                         # 1 ileri, -1 geri
        self.durum, self.neden, self.tamam, self.sira = "kapali", None, False, 0      # kapali | hazir | suruyor
        self.nabiz_t = self.bas_t = -1e9
        self.kor_t = None                                    # park sensörü bu andan beri "bilinmiyor" diyor
        self._hiz_sifirla()

    @property
    def acik(self):
        return self.durum != "kapali"

    @staticmethod
    def geri_tavan(p):
        """Park modu geri viteste kendiliğinden açılır; onun sınırı baştan sayılır."""
        return max(0.01, geri_tavan(p))

    def _hiz_sifirla(self):
        self.ref = self.I = self.takili = self.hizli = self.yavas = 0.0
        self.yurudu = False

    # ---- koşullar (isaret_kip.engeller sorar) ----
    def surerken(self, now, p):
        h = p.yardim.h
        if abs(h.yokus) > EGIM or abs(h.yan) > 2 * EGIM:
            return "Zemin eğimli"
        if p.dusme.acik and "yok" in p.dusme.durum.values():
            return "Düşme sensörü ölçmüyor"
        n = self._kor(now, p, [*p.blind, *(i for i in self.sensorler(p) if i not in p.blind)])
        return n if n and p.blind else self.ozel(now, p) or n

    def sensorler(self, p):
        """Gidiş yönündekilerden (blind) başka, kipin ölçmesini şart koştuğu park sensörlerinden ölçemeyenler."""
        return []

    def _kor(self, now, p, u):
        """Ölçemeyen park sensörü. Kart birbirini tutmayan iki yankıda bir ölçümlüğüne "bilinmiyor" (skip) der, örneğin araç bir köşenin yanından dönerken.
        O sürede gaz kesiktir (adim); KOR_S içinde dönmezse kip kapanır. Arıza, kopuk kart, takılı olmayan sensör ve kip daha açılmadan her neden hemen kapatır."""
        if not u:
            self.kor_t = None
            return None
        if self.acik and all(p.sonar.units[i]["st"] == "skip" for i in u):
            self.kor_t = now if self.kor_t is None else self.kor_t
            if now - self.kor_t < KOR_S:
                return None
        return "Park sensörü ölçmüyor: " + ", ".join(u)

    def ozel(self, now, p):
        """Kipin kendi sürekli koşulu ya da None."""
        return None

    def engel(self, now, p):
        """Yalnız açarken: ilk neden ya da None."""
        return None

    # ---- aç / kapat ----
    def ac(self, now):
        self.durum, self.neden, self.tamam = "hazir", None, False
        self.nabiz_t = self.bas_t = now
        self.kor_t = None
        self._hiz_sifirla()

    def kapat(self, neden, hemen=False, tamam=False):
        """Hız çok düşük: her kapanış gazı o anda keser, araç birkaç santimde durur."""
        if self.acik:
            self.durum, self.neden, self.tamam, self.yon = "kapali", neden or "Durduruldu", tamam, 1
            self.sira += 1

    # ---- çevrim ----
    def adim(self, now, dt, v, delta, engel=False):
        """Dönüş: (gaz [gerçek çıkış, geri −], direksiyon −1…1 [+ sağ]) ya da kapandıysa None."""
        if not self.acik:
            return None
        if now - self.nabiz_t > NABIZ_S:
            self.kapat("Telefon bağlantısı koptu")
            return None
        r = self.sur(now, dt, v, engel)
        if r is None or not self.acik:
            return None
        hedef, s = r
        if self.kor_t is not None:
            hedef = 0.0
        if now - self.bas_t < ONAY_S:
            return 0.0, s
        self.durum = "suruyor"
        gaz = self._gaz(dt, v, hedef)
        return None if gaz is None else (gaz, s)

    def sur(self, now, dt, v, engel):
        """Dönüş: (hedef hız [m/sn, ≥ 0], direksiyon) ya da kapattıysa None."""
        raise NotImplementedError

    def _gaz(self, dt, v, hedef):
        """yon'daki hız hedefinden gaz. Kapatırsa None. Fren istenmez: yavaşlamak gazı kesmektir."""
        p, w = self.a.p, v * self.yon                        # w: gidilmek istenen yöndeki hız
        if hedef <= 0.0 or w < -0.03:                        # dur ya da öbür yönde hâlâ yürüyor
            self._hiz_sifirla()
            return 0.0
        tavan = max(EN_AZ_GAZ, ileri_tavan(p, self.tavan)) if self.yon > 0 else self.geri_tavan(p)
        hedef = min(hedef, 0.9 * tavan * self.g["v_full_mps"])
        self.ref += kis(hedef - self.ref, -0.5 * dt, 0.5 * dt)
        self.hizli = self.hizli + dt if w > max(self.HIZ, hedef) + 0.25 else 0.0
        self.takili = self.takili + dt if w < 0.02 else 0.0
        self.yurudu = self.yurudu or w > 0.1 and self.ref >= hedef      # kısa beklemeden sonra süzülen araç daha kalkmamıştır
        # Asistan ya da kenar sınırı kısıyorsa yavaşlık olağandır
        self.yavas = self.yavas + dt if self.yurudu and w < 0.5 * self.ref and p.pa.stage != "slow" else 0.0
        n = ("Araç hızlandı" if self.hizli > 0.2 else "Teker hızı kesildi, araç takılmış ya da sensör susmuş olabilir" if self.yavas > 0.6 else
             "Araç kıpırdamıyor, takılmış olabilir" if self.takili > 3.0 else None)
        if n:
            self.kapat(n)
            return None
        fark = self.ref - w
        # Bordüre sürten ya da rampaya çıkan araç yavaşlar: hızın yarısı gidince gaz on iki kat çabuk toplanır (sınırı aynı), kurtulunca hemen bırakılır
        self.I = kis(self.I + (0.6 if w < 0.6 * self.ref and self.ref >= hedef else 0.05) * fark * dt, -0.03, 0.05)
        if w > hedef + 0.08:
            self.I = min(self.I, 0.0)
        return self.yon * (0.0 if w > hedef + 0.08 else kis(self.ref / self.g["v_full_mps"] + 0.05 * fark + self.I, EN_AZ_GAZ, tavan))

    def ozet(self, now, engel):
        return {"durum": self.durum, "neden": self.neden, "tamam": self.tamam, "sira": self.sira, "engel": engel, "yon": self.yon}
