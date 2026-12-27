# -*- coding: utf-8 -*-
"""
tani_birlestir.py - tani_render.py karelerinden uygulamadaki iskelet.webp (sistem python3: OpenCV, Pillow).
    python3 -B tools/tani_birlestir.py <kare klasoru>
Numarali alti parca aydinlik, gerisi geri planda; aracin dis hatti govde karesinden ince cizgi olarak gelir.
Parcalarin 400 x 300 cizimdeki kutularini yazdirir: pi/panel/parca.py KUTU, TaniSayfasi.swift kutu.
"""
import os
import shutil
import sys
import cv2
import numpy as np
from PIL import Image
KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
G = os.path.join(KOK, 'pi', 'static', 'gorsel')
Y = sys.argv[1]
ic = np.asarray(Image.open(os.path.join(Y, 'ic.png')).convert('RGB')).astype('float32') / 255
h, w = ic.shape[:2]
m = np.asarray(Image.open(os.path.join(Y, 'maske.png')).convert('L')).astype(int)
govde = np.asarray(Image.open(os.path.join(G, 'b24_govde.webp')).convert('L').resize((w, h), Image.LANCZOS)).astype('float32') / 255
# parcalar one, sase arkaya
one = cv2.GaussianBlur((m > 20).astype('float32'), (0, 0), 1.2)[..., None]
cik = ic * (.85 + .55 * one)
# dis hat: govdenin dolu alani; icinde yuzey kirimlarinin cok hafif izi
dolu = cv2.morphologyEx((govde > .035).astype('uint8'), cv2.MORPH_CLOSE, np.ones((25, 25)))
c, _ = cv2.findContours(dolu, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
hat = np.zeros((h, w), 'uint8')
cv2.drawContours(hat, [cv2.approxPolyDP(max(c, key=cv2.contourArea), 2.2, True)], -1, 255, 2, cv2.LINE_AA)
hat = hat.astype('float32') / 255
bos = 1 - np.clip(ic.max(2) * 6, 0, 1)
cik += (hat * .34 + govde * .20 * bos)[..., None] * np.array([.94, .97, 1.0], 'float32')
im = Image.fromarray((np.clip(cik, 0, 1) * 255).astype('uint8'))
hedef = os.path.join(G, 'iskelet.webp')
im.save(hedef, quality=80, method=6)
shutil.copy(hedef, os.path.join(KOK, 'simulasyon', 'uygulama', 'ios', 'Zifyr', 'Gorsel', 'iskelet.webp'))
print(os.path.getsize(hedef), 'bayt', im.size)
for k in range(1, 7):
    b = cv2.morphologyEx((abs(m - round(k / 6 * 255)) < 9).astype('uint8'), cv2.MORPH_OPEN, np.ones((3, 3)))
    s = max(cv2.connectedComponentsWithStats(b)[2][1:], key=lambda s: s[4])
    print(k, [round(float(v) * 400 / w, 1) for v in s[:4]])
