# -*- coding: utf-8 -*-
"""siralama.py - modullerin tam listesi ve sirasi (o.LAYERS, o.ORDER). build.py ve kesim yardimcilari (onbellek.py) ayni sirayi buradan alir:
liste ayri olsaydi yardimci eksik engelle hesaplar, sonucu hic kullanilmazdi."""
import os

import ortak as o

# alt taban + havalandirma modulleri (kablolardan once: kablo denetimi bunlari engel olarak gorebilsin)
o.LAYERS.update(alt_taban="8_AltTaban", havalandirma="9_Havalandirma")
for _m in ('alt_taban', 'havalandirma'):
    if _m not in o.ORDER:
        o.ORDER.insert(o.ORDER.index('kablolar'), _m)
# park sensorleri: govdeden sonra (yuzeyi isinla bulur), kablolardan once (kuyruk uclarini kablolar okur)
o.LAYERS.update(park="10_Park")
if 'park' not in o.ORDER:
    o.ORDER.insert(o.ORDER.index('kablolar'), 'park')

# fiziksel ekler (acil durdurma, takip etiketi, yumusak tampon): kablolardan once
o.LAYERS.update(ekler="11_Ekler")
if 'ekler' not in o.ORDER:
    o.ORDER.insert(o.ORDER.index('kablolar'), 'ekler')

# Zifyr kapaklari ve kaplamalari (kaplama.md): kablolardan once, kablolar kapaklarin cevresinden gecsin
o.LAYERS.update(kaplama="12_Kaplama")
if 'kaplama' not in o.ORDER:
    o.ORDER.insert(o.ORDER.index('kablolar'), 'kaplama')

# yan aynalarin kameralari (dikiz-ayna.md): isiklardan (tasiyici) sonra, kablolardan once (K_SOL / K_SAG kameranin soketinden cikar); bosalt.py yuvanin penceresini yan panele acar
o.LAYERS.update(yan_kamera="13_YanKamera")
if 'yan_kamera' not in o.ORDER:
    o.ORDER.insert(o.ORDER.index('kablolar'), 'yan_kamera')

# FPV kaput modulu (fpv.md): KIT, olagan modelde yok. tools/fpv_kit.sh ayri klasore uretir
if os.environ.get('BAT_FPV'):
    o.LAYERS.update(fpv="14_FPV")
    if 'fpv' not in o.ORDER:
        o.ORDER.append('fpv')
