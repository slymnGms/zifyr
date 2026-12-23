#!/usr/bin/env python3
"""sonuc.json'daki seçili yerleşimi çizer: python3 ciz.py <boy eki> <tabla> <aralık> <dosya.png>. Sol: üst yüz, sağ: alt yüz (üstten bakış)."""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont
import yerlesim as Y
ek, tabla, ara, cikti = int(sys.argv[1]), sys.argv[2], float(sys.argv[3]), sys.argv[4]
r = next(q for q in json.load(open(os.path.join(Y.BU, 'sonuc.json'))) if (q['ek'], q['tabla'], q['ara']) == (ek, tabla, ara))
O = 11; W = 60 * O + 60; Hh = (95 + ek) * O + 110
im = Image.new('RGB', (2 * W, Hh), '#f4f3f0'); d = ImageDraw.Draw(im)
f = lambda n: ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', n)
def kutu(y, x0, x1, s0, s1, renk, ad, kenar='#2b2b2b'):
    a = y * W + 30; b = 60
    q = (a + (x0 - 17) * O, b + (s0 - 272) * O, a + (x1 - 17) * O, b + (s1 - 272) * O); d.rectangle(q, fill=renk, outline=kenar)
    w, h = q[2] - q[0], q[3] - q[1]; n = 15 if min(w, h) > 26 else 10
    if min(w, h) > 14 and d.textlength(ad, f(n)) < w: d.text(((q[0] + q[2]) / 2, (q[1] + q[3]) / 2), ad, font=f(n), fill='#111', anchor='mm')
for y, ad in ((0, 'Üst yüz'), (1, 'Alt yüz (üstten bakış)')):
    d.text((y * W + 30, 22), ad + '  ·  60 × %d mm  ·  ön kenar yukarıda' % (95 + ek), font=f(20), fill='#222')
    kutu(y, 17, 77, 272, 367 + ek, '#dfe5dd', '')
kutu(1, 17, 77, 272, 332, '#c9c4b8', '', '#c9c4b8')
for x0, x1, s0, s1 in Y.PENCERE: kutu(1, x0, x1, s0, s1, '#dfe5dd', '', '#dfe5dd')
for x0, x1, s0, s1 in ((26, 29, 272, 332), (60, 63, 272, 332), (19.5, 24.5, 332, 367 + ek), (72, 77, 332, 367 + ek), (53.5, 75.5, 341, 349)): kutu(1, x0, x1, s0, s1, '#d6d2c6', '', '#d6d2c6')
for x0, x1, s0, s1 in ((17, 33, 303, 318.5), (60.5, 77, 303, 318.5), (65, 77, 318.5, 333.5)): kutu(0, x0, x1, s0, s1, '#cfcac0', 'kat levhası', '#cfcac0')
for n, v in Y.SABIT.items():
    dy = ek if n in ('F0', 'J_BAT') else 0; kutu(0, v[0], v[1], v[2] + dy, v[3] + dy, '#a9b7c6', n)
    for q in (v[5] if isinstance(v[5], list) else [v[5]]): kutu(1, q[0], q[1], q[2] + dy, q[3] + dy, '#e3d9d9', n, '#b09a9a')
for vx, vs in Y.VIDA:
    for y in (0, 1): a = y * W + 30 + (vx - 17) * O; b = 60 + (vs - 272) * O; d.ellipse((a - 3 * O, b - 3 * O, a + 3 * O, b + 3 * O), fill='#8c8c8c')
for n, (x, s, w, l, y, g) in r['kur'].items(): kutu(y, x - w / 2, x + w / 2, s - l / 2, s + l / 2, '#d9604a' if g else '#efc76b' if w * l > 12 else '#fbf0cf', n)
d.text((30, Hh - 30), 'kırmızı: ana akım yolu   sarı: diğer parçalar   gri: vida, braket, yasak yer   aralık %.1f mm   sığmayan: %s' % (ara, ', '.join(r['kalan']) or 'yok'), font=f(16), fill='#222')
im.save(cikti)
