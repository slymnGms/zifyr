# -*- coding: utf-8 -*-
"""BEYİN KARTI kutusunun ölçüleri (mm, saf Python). Eksen olcu.py ile aynı: x = −py, y = px, z yukarı; z = 0 kutunun altı.
Kat sırası: taban → Pi 5 → 16 mm M2.5 ara parça → beyin kartı → 12 mm ara parça → kapak. (T): ölçülmedi, basmadan önce parçayı ölç."""
import olcu as o

DUVAR, TABAN = o.DUVAR, 2.4
PI_Z = 6.4                                                   # Pi'nin altı: microSD yuvası ve lehim uçları 1,6 mm sarkar
PI_UST = PI_Z + o.PI_KART
KART_Z = PI_UST + 16.0                                       # beyin kartının altı; soğutucu Pi'nin üstünden 13,9 mm çıkar
KART_UST = KART_Z + 1.6
IC_Z = KART_UST + 12.0                                       # kapağın iç yüzü; en yüksek parça düşürücü, 11,5 mm (T: pim araları)
UST = IC_Z + DUVAR
IC = dict(x0=-71.3, x1=1.7, y0=-0.8, y1=85.8)                # +x: USB-C ve HDMI ağızları karttan 1,7 mm'ye kadar taşar
AYRIM = PI_UST                                               # alt gövde ile kapak burada ayrılır
PANO = dict(y0=0.0, y1=63.4, z=KART_UST - .5)                # araç fişlerinin altındaki duvar alt gövdeyle birlikte yükselir: kapak, fişler takılıyken kalkar
KULAK = dict(x=12.7, z=4.0, yarik=16.0, ara=64.6)            # taban levhasınınkiyle aynı M3 yarığı ve aynı 64,6 mm aralık
PENCERE = [(-.25, 9.6), (21.6, 63.4)]                        # (y0, y1) kart kenarı boyunca: pil · ESC, yön, lamba, ek
PENCERE_Z = 10.2                                             # kartın üstünden (T: fiş gövdeleri)
IZGARA = dict(x0=-60.0, x1=-13.0, y0=31.8, y1=56.2)          # kapaktaki emiş ağzı; soğutucunun üfleci (−33, 46,9)
RST, BOOT, DURDU = (-25.5, 62.3), (-18.2, 62.3), (-14.0, 62.4)      # düğmeler ve kırmızı ışık: beyin_yerles.json ile aynı (test bakar)
DUGME = 2.5
