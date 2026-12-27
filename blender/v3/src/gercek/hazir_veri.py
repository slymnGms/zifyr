# -*- coding: utf-8 -*-
"""hazir_veri.py - hazir modul kartlarinin ped, baski ve olculeri (saf Python). Yollar temsili. Kaynaklar docs: gercek-elektronik.md."""
_SOL = '3V3 3V3 RST 4 5 6 7 15 16 17 18 8 3 46 9 10 11 12 13 14 5V G'.split()          # J1, antenden USB'ye
_SAG = 'G TX RX 1 2 42 41 40 39 38 37 36 35 0 45 48 47 21 20 19 G G'.split()            # J3
_y = lambda i: 8.0 + 2.54 * (21 - i)
DEVKIT = dict(W=25.4, H=62.74, n=70, kapali=[(12.7, 50, 18, 25.5)],                      # Espressif ESP32-S3-DevKitC-1 v1.1 olcu cizimi; USB kenari y = 0
              tht=[(x, _y(i), 1.7, i == 0) for x in (1.27, 24.13) for i in range(22)],
              yazi=[(t, 3.9, _y(i), 1.05, 0, 'ust') for i, t in enumerate(_SOL)] + [(t, 21.6, _y(i), 1.05, 0, 'ust') for i, t in enumerate(_SAG)] +
                   [('BOOT', 7.5, 11.2, 1.0, 0, 'ust'), ('RST', 17.6, 11.2, 1.0, 0, 'ust'), ('RGB@IO38', 8.6, 31.2, .9, 0, 'ust'), ('UART', 6.0, 7.0, 1.0, 0, 'ust'), ('USB', 19.3, 7.0, 1.0, 0, 'ust')] +
                   [(t, 21.5, _y(i), 1.05, 0, 'alt') for i, t in enumerate(_SOL)] + [(t, 3.9, _y(i), 1.05, 0, 'alt') for i, t in enumerate(_SAG)],
              smd=[(9.0 + 1.6 * i, y, .7, .9) for i in range(6) for y in (25.5, 32.8)] + [(11.4, 20.4 + s * .5, .8, .28) for s in range(-3, 4)] + [(15.8, 20.4 + s * .5, .8, .28) for s in range(-3, 4)])
POL = dict(W=40.6, H=20.3, n=40, tht=[(1.5, 16.5 - 2.54 * i, 1.9, i == 0) for i in range(6)] + [(39.1, 16.5 - 2.54 * i, 1.9, False) for i in range(6)],      # Pololu 2866 (D24V90F5)
           delik=[(2.2, 2.2, 3.4), (38.4, 18.1, 3.4)], kapali=[(20, 10, 12, 12)],
           yazi=[('D24V90F5', 20.0, 1.6, 1.3, 0, 'ust')] + [(t, 6.0, 16.5 - 2.54 * i, 1.1, 0, 'alt') for i, t in enumerate(('VIN', 'GND', 'VOUT', 'FB', 'EN', 'PG'))] + [('www.pololu.com', 24, 10, 1.6, 0, 'alt')],
           smd=[(6.0 + 2.2 * i, y, 1.0, 1.2) for i in range(5) for y in (3.4, 5.2)] + [(29 + 2 * i, y, 1.0, 1.2) for i in range(4) for y in (15, 17)])
GY = dict(W=21.0, H=16.0, n=30, tht=[(1.6 + 2.54 * i, 1.4, 1.7, i == 0) for i in range(8)], delik=[(2.9, 13.0, 3.6), (18.1, 13.0, 3.6)],
          yazi=[(t, 1.6 + 2.54 * i, 3.9, .95, 90, 'ust') for i, t in enumerate(('VCC', 'GND', 'SCL', 'SDA', 'XDA', 'XCL', 'AD0', 'INT'))] + [('GY-521', 16.6, 9.6, 1.1, 0, 'ust')],
          smd=[(5.4 + 1.3 * i, y, .8, .9) for i in range(4) for y in (7.0, 10.2)] + [(8.5 + 1.3 * i, 14.2, .8, .9) for i in range(4)])
HCW = dict(W=27.0, H=63.0, n=30, ppm=26, tht=[(x, 58.6, 2.4, i == 0) for i, x in enumerate((3.2, 8.2, 18.8, 23.8))], delik=[(3.0, 3.0, 5.0), (24.0, 47.5, 5.0)],     # HCW-P715: gorunum dogrulanamadi, baski yazisi yok
           yazi=[('IN', 21.3, 51.5, 1.6, 0, 'ust'), ('OUT', 5.7, 51.5, 1.6, 0, 'ust')], smd=[(18.4 + 2.4 * i, y, 1.4, 1.2) for i in range(3) for y in (24.5, 26.5)] + [(10.5 + 1.7 * (i - 2), 14.2, 1.0, 2.4) for i in range(5)] + [(10.5, 23.4, 9.8, 7.5)], kapali=[(13.5, 35.5, 14, 14)])
GPS = dict(W=30.0, H=30.0, n=20, tht=[], delik=[(3.0, 3.0, 4.2), (27.0, 27.0, 4.2), (3.0, 27.0, 4.2), (27.0, 3.0, 4.2)], yazi=[], smd=[(6 + 1.4 * i, 26.5, .8, .9) for i in range(5)], kapali=[(15, 15, 18.5, 18.5)])
KAM = dict(W=25.0, H=25.0, n=50, tht=[], delik=[(2.0, 2.0, 3.6), (23, 2, 3.6), (2, 23, 3.6), (23, 23, 3.6)], yazi=[], smd=[(5.5 + 1.5 * i, y, .8, .9) for i in range(10) for y in (3.0, 21.6)] + [(2.2, 6 + 1.6 * i, .9, .8) for i in range(8)], kapali=[(12.5, 12.5, 15.4, 15.4)])
