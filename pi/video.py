# -*- coding: utf-8 -*-
"""Akıcı sürüş videosu (../cekimler.md): basınca başlar, kameranın sıkıştırdığı her kare olduğu gibi yazılır. cekim_bag.py bağlar.

Yazılan yer: ZIFYR adlı USB bellek takılıysa orası (kara kutuyla aynı bellek), değilse SD kart. Bellek yavaşlarsa kare atılır, sürüş
beklemez: kamera ve sürüş yalnız belleğe ekler, dosya işi Isci'nin iş parçacığındadır. Küçük dosyaya çevirme araç dururken yapılır.

Yanına {ad}.olcum yazılır; hız ve g yazısı ile bilgisayarda sabitleme (../program/video_duzelt.py) bunu okur. Satırlar, saat aynı:
    K,t                          karenin alındığı an
    I,t,ax,ay,az,gx,gy,gz        hareket sensörü: ivme (g), dönme (°/sn)
    S,t,hız                      m/sn, saniyede 20 kez"""
import logging
import math
from pathlib import Path

import cekim
import cekim_kip
import nobet

log = logging.getLogger("zifyr")
EN_COK_S = 20 * 60
BOS_S = 600.0                                                # araç bu kadar kıpırdamazsa biter
USB = {"kota_mb": 8000, "bos_mb": 300}                       # kara kutunun kendi payı ayrıdır


class Video(cekim_kip.Kip):
    tur, fps = "video", 30

    def __init__(self, bag):
        super().__init__(bag.isci)
        self.bag, self.satir, self.zaman = bag, [], []
        self.kaynak = None                                   # elle | takip | hareket: kendiliğinden başlayanı yalnız başlatan bitirir
        self.t = self.t_olcum = self.t_hiz = self.hareket_t = 0.0
        self.kayip0 = 0

    def engel(self, p):
        if "on" not in self.bag.kam:
            return "Bunun için ön kamera gerekir"
        if self.bag.gizli():
            return "Gizlilik açık, kameralar kapalı"
        if not p.power.drive_ok:
            return "Önce aracı başlat"
        if "serit" in p.cfg["donanim"]["isik"] and not nobet.isik_yanar(p.lights, "F"):
            return "Kayıt ışığı yanmıyor, ön ışık kartını kontrol et"
        return None

    def basla(self, now, p, kaynak="elle"):
        if self.acik:
            return None
        if e := self.engel(p):
            return e
        usb = self.bag.usb
        self.isci = usb if usb and usb.sorun is None else self.bag.isci
        self.satir, self.zaman, self.kaynak, self.kayip0 = [], [], kaynak, self.isci.kayip
        self.t = self.t_olcum = self.t_hiz = self.hareket_t = now
        self.kap, self.t0, self.kare_n = {}, now, 0
        self.isci.ver(self.isci.ac, self.kap, "vusb" if self.isci is usb else "video", {"kaynak": kaynak})
        return None

    # ---- kamera iş parçacığı ----
    def kare(self, t, jpeg):
        k = self.kap
        if k is None or self.bag.gizli():
            return
        if self.isci.kare(k, t, jpeg):                       # sıra doluysa kare atılır, burada beklenmez
            self.kare_n += 1
            self.satir.append(f"K,{t:.4f}\n")
            if len(self.zaman) < 300:
                self.zaman.append(t)

    # ---- sürüş döngüsü ----
    def imu(self, t, o):
        if self.kap is not None and all(isinstance(o.get(k), (int, float)) and math.isfinite(o[k]) for k in ("ax", "ay", "az", "gz")):
            self.satir.append("I,%.4f,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f\n" % (t, o["ax"], o["ay"], o["az"], o.get("gx") or 0.0, o.get("gy") or 0.0, o["gz"]))

    def adim(self, now, p):
        k = self.kap
        if k is None:
            return
        if now - self.t_hiz >= 0.049:
            self.t_hiz = now
            self.satir.append(f"S,{now:.4f},{p.v:.2f}\n")
        if now - self.t_olcum >= 0.5:
            self.t_olcum = now
            self._dok(k)
        if abs(p.v) > 0.05:
            self.hareket_t = now
        if k.get("hata"):
            self.bitir("diske yazılamadı")
        elif self.bag.gizli():
            self.bitir("gizlilik açıldı")
        elif not p.power.drive_ok:
            self.bitir("araç kapatıldı")
        elif now - self.t0 > EN_COK_S:
            self.bitir("20 dakika doldu")
        elif now - self.hareket_t > BOS_S:
            self.bitir("araç 10 dakikadır duruyor")
        elif now - self.t0 > 5 and not self.kare_n:
            self.bitir("kameradan görüntü gelmiyor")

    def _dok(self, k):
        s, self.satir = self.satir, []
        if s:
            self.isci.ver(self.isci.olcum, k, s)

    def bitir(self, neden=None, **ek):
        k = self.kap
        if k is None:
            return
        self._dok(k)
        self.fps = cekim.olc_fps(self.zaman, self.isci.c["en_cok_fps"]) if len(self.zaman) > 1 else 30
        super().bitir(neden, atlanan=self.isci.kayip - self.kayip0, **ek)

    def ozet(self, now):
        if not self.acik:
            return {"acik": False}
        return {"acik": True, "kaynak": self.kaynak, "sure": int(now - self.t0), "kare": self.kare_n, "atlanan": self.isci.kayip - self.kayip0,
                "yer": "usb" if self.isci is self.bag.usb else "sd"}


def usb_isci(c, usb, yuruyor, gizli, thread=True):
    """Bellekteki videoların kendi yazıcısı: yavaş bellek SD karttaki çekimleri bekletmez."""
    return cekim.Isci({**c, **USB, "klasor": str(Path(usb.bag) / "zifyr-video")}, yuruyor, thread, gizli)


def olcum_oku(yol):
    """Ekrandaki hız ve g yazısı için: {"t": [...], "v": [...], "g": [...]}, saniyede 20 satır; t = 0 videonun ilk karesi."""
    t0, t, v, g, ax, ay = None, [], [], [], 0.0, 0.0
    with open(yol, encoding="ascii", errors="replace") as f:
        for s in f:
            a = s.rstrip("\n").split(",")
            try:
                if a[0] == "K" and t0 is None:
                    t0 = float(a[1])
                elif a[0] == "I":                            # yavaş süzgeç: tek örnekteki titreşim ekranda zıplamasın
                    ax, ay = ax + 0.12 * (float(a[2]) - ax), ay + 0.12 * (float(a[3]) - ay)
                elif a[0] == "S":
                    x, y = float(a[1]), float(a[2])
                    t.append(x)
                    v.append(y)
                    g.append(round(math.hypot(ax, ay), 2))
            except (ValueError, IndexError):                 # güç kesilirken yarım kalan son satır
                continue
    t0 = t0 if t0 is not None else t[0] if t else 0.0
    return {"t": [round(x - t0, 2) for x in t], "v": v, "g": g}
