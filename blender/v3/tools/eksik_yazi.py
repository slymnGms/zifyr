# -*- coding: utf-8 -*-
"""eksik_yazi.py - eksik_render.py ciktisina isaret ve kisa yazi basar: python3 tools/eksik_yazi.py <ham klasor> <cikti klasoru>"""
import json
import os
import sys
from PIL import Image, ImageDraw, ImageFont
KIRMIZI, BEYAZ, GRI = (226, 30, 22), (242, 242, 240), (190, 193, 197)
F = '/System/Library/Fonts/HelveticaNeue.ttc'
# ad: [(isaret noktasi, yazinin sol ust kosesi 0-1, baslik, alt satir)]
Y = {
    'kor_alan': [('orta', (.04, .07), 'Ön kameranın görmediği yer', 'Ortada 7 cm, kenarda 17 cm (hesap)')],
    'dusme_on': [('on', (.04, .07), 'Ön düşme sensörü', 'VL53L0X, yerden 5,2 cm, 30° öne bakar')],
    'dusme_arka': [('arka', (.62, .84), 'Arka düşme sensörü', 'VL53L0X, yerden 6 cm, 30° arkaya bakar')],
    'hiz_sensoru': [('m0', (.05, .07), '2 mıknatıs, karşılıklı', 'Orta diferansiyelin arka çıkış kupası'), ('hall', (.62, .82), 'Hız sensörü', 'Modelde var, yeri burası')],
    'sicaklik_akim': [('motor', (.04, .06), 'Motor sıcaklığı', 'Arka kapakta halkalı NTC'), ('esc', (.66, .06), 'ESC sıcaklığı', 'Gövdede halkalı NTC'), ('olcer', (.66, .84), 'İkinci ölçüm modülü', 'ADS1115, 0x49')],
    'park_karti': [('kart', (.60, .10), 'Sürücü kartı henüz yok', 'Ø15 mm, 12 adet; çizimi ve yazılımı yapılmadı')],
    'tani_isiklari': [('v5', (.70, .05), 'Güç: 12, 5 ve 3,3 V', 'Yeşil; sönükse o hat yok'), ('veri', (.75, .62), 'Veri', 'Sarı; CAN hattında trafik var'), ('ariza', (.67, .86), 'Arıza', 'Kırmızı; yanıyorsa beyin durdu')],
    'pi_saat_bellek': [('saat', (.04, .84), 'Saat pili', 'Pi 5’in pil girişine'), ('bellek', (.70, .84), 'USB bellek', 'Dördüncü ve son USB yuvası')],
}
ham, cik = sys.argv[1:3]
os.makedirs(cik, exist_ok=True)
for ad, L in Y.items():
    if not os.path.exists(os.path.join(ham, ad + '.jpg')):
        continue
    im = Image.open(os.path.join(ham, ad + '.jpg')).convert('RGB')
    w, h = im.size
    px = json.load(open(os.path.join(ham, ad + '.json')))
    ort = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ort)
    b, k = ImageFont.truetype(F, round(w * .0225), index=1), ImageFont.truetype(F, round(w * .0165), index=0)
    for n, (x, y), t, a in L:
        x, y, u, v = x * w, y * h, px[n][0] * w, px[n][1] * h
        en = max(d.textlength(t, b), d.textlength(a, k))
        p = w * .012
        boy = w * .056
        d.rounded_rectangle((x - p, y - p, x + en + p, y + boy + p * .5), w * .006, fill=(16, 17, 19, 225))
        ux = min(max(u, x + p), x + en - p)
        uy = y + boy + p * .5 if v > y else y - p
        d.line((ux, uy, u, v), fill=KIRMIZI, width=max(2, round(w * .002)))
        r = w * .0045
        d.ellipse((u - r, v - r, u + r, v + r), fill=KIRMIZI, outline=BEYAZ, width=max(1, round(w * .001)))
        d.text((x, y), t, font=b, fill=BEYAZ)
        d.text((x, y + w * .031), a, font=k, fill=GRI)
    im = Image.alpha_composite(im.convert('RGBA'), ort).convert('RGB')
    q = 88
    while True:
        yol = os.path.join(cik, ad + '.jpg')
        im.save(yol, quality=q, optimize=True, progressive=True)
        if os.path.getsize(yol) < 300_000 or q < 60:
            break
        q -= 4
    print(ad, os.path.getsize(yol) // 1000, 'KB', q)
