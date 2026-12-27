# -*- coding: utf-8 -*-
"""Takma setinin ölçüleri (mm, saf Python). Kutu ekseni: x kutunun boyu, y eni, z yukarı; z = 0 kutu tabanının altı.
Pi'nin USB-C kenarı +x, USB-A ve Ethernet ucu +y, microSD ucu −y tarafındadır.
Pi ölçüsü blender/v3/src/gercek/pi5_veri.py'den okunur. (T): ölçülmedi ya da satıcıdan doğrulanmadı, basmadan önce parçayı ölç."""
import importlib.util
import os

BURASI = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.join(BURASI, "..", "blender", "v3", "src")


def _veri(ad):
    s = importlib.util.spec_from_file_location(ad, os.path.join(V3, "gercek", ad + ".py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


PI = _veri("pi5_veri")

# ---- baskı
DUVAR = 2.4                                                  # altı duvar çizgisi
EN_INCE = 1.6                                                # testin kabul ettiği en ince yer
TABLA = 220.0
SOMUN = {"M3": 4.0, "M2.5": 3.4, "M2": 1.6}                  # ısı somunu delikleri (baski.md); M2 plastiğe kendi dişini açan vida
GECIS = {"M3": 3.4, "M2": 2.3}

# ---- kutu
TABAN = 2.4
PI_Z = TABAN + 5.0                                           # Pi kartının altı
PI_KART = 1.6                                                # (T)
PI_UST = PI_Z + PI_KART
IC = dict(x0=-126.5, x1=0.8, y0=-0.8, y1=85.8)               # iç boşluk
AYRIM = PI_UST                                               # alt gövde ile kapağın ayrıldığı yükseklik
IC_Z = 30.0
UST = IC_Z + DUVAR
KULE = [(IC["x1"] + 4.6, 84.5), (IC["x1"] + 4.6, -2.1), (IC["x0"] - 4.6, 84.5), (IC["x0"] - 4.6, -2.1)]     # köşe vida kuleleri
KULE_R, KULE_Z = 5.0, 15.0


def pi(px, py):
    """Pi üzerindeki nokta (pi5_veri) → kutu."""
    return (-py, px)


# açıklıklar: Pi çizimindeki yer (29,1 / 47,0) ile modeldeki yer (30,0 / 48,0) birlikte sığar
USB = [(29.55, 16.0, 16.8), (47.5, 16.0, 16.8), (10.5, 17.6, 14.3)]              # (py, en, yükseklik): USB3, USB2, Ethernet
YAN = [(PI.FIS["usbc"][0], 12.6, 8.4), (PI.FIS["hdmi0"][0], 11.6, 8.4), (PI.FIS["hdmi1"][0], 11.6, 8.4)]    # (px, en, yükseklik): fiş gövdesi sığar
YAN_Z = PI_UST + 1.6                                         # yandaki fişlerin orta yüksekliği
SD_X, SD_EN = -28.0, 22.0

# ---- ESP32-S3-DevKitC-1: 25,4 × 62,74 mm, anten 6,3 mm taşar; kopyaları 28 mm enli olabilir (T)
ESP = dict(x=-75.0, y=83.3, boy=62.74, anten=6.3, kart=1.6, z=TABAN + 20.5, usb_v=1.2, usb_h=3.3, igne0=8.0)
ESP_EN = {"25": 25.4, "28": 28.0}
FIS_BOY = 14.0                                               # iğnelere takılan tek telli dişi fiş (T)

# ---- düşürücü HCW-P715: 63 × 27 × 12 mm (T); klemensler −y tarafına bakar
DUS = dict(x=-109.9, y0=20.0, en=27.0, boy=63.0, h=12.0, z=TABAN + 7.0, kart=1.6)
DUS_BAG = (26.5, 54.0)                                       # kablo bağının geçtiği yer: kartın klemenssiz ucundan
DUS_H = 11.0                                                 # kartın üstündeki en yüksek parça (T: toplam 12)

KABLO = [(-110.0, 22.0), (-76.0, 24.0)]                      # −y duvarındaki kablo çıkışları (orta x, en): besleme, sinyal
IZGARA = (-33.0, 46.9)                                       # Pi soğutucusunun üfleci

# ---- taban levhası
LEV = dict(z=4.0, kulak=12.7)

# ---- kamera: Waveshare OV4689 (A) 25 × 25 mm, delik aralığı 21 mm, mercek ucu kartın önünden 16,0 mm, görüş 110° (geniş tutuldu; hesap yatayda ≈ 86°)
KAM = dict(kart=25.0, delik=21.0, arka=6.1, mercek=16.0, goz=110.0, yuva=15.3, yuva_h=3.7, kulak_r=2.2, kulak_x=8.0)
CER = dict(dis=31.0, on=7.5, pay=0.3, mil_z=3.75, mil_x=17.5)
AYAK = dict(kol=3.6, bosluk=0.3, mil=30.0, taban=4.0, on=11.0, arka=33.0, en=64.0)                        # on / arka: levhanın milden ileri ve geri uzunluğu
MIL_VIDA = dict(boy=16.0, yuva=6.6, rondela=0.7, delik=5.2)            # M3 × 16 imbus: topuzdaki baş yuvası, çerçevedeki delik
EGIM = (-20, 35)                                             # derece: aşağı, yukarı
