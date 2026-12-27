# -*- coding: utf-8 -*-
"""
pi5_veri.py - Raspberry Pi 5 yerlesimi (saf Python; hem ressam hem Blender okur). mm; x 85'lik kenar boyunca, y 56'lik kenar boyunca,
baslangic microSD ucu + USB-C kenari kosesi. Kaynak: Raspberry Pi RP-008347-DS-1 (mekanik cizim) ve urun fotografi.
USB yiginlari modeldeki fis agizlarina hizali (y 30,0 / 48,0; cizimde 29,1 / 47,0): fis yerleri sozlesme geregi degismez.
"""
W, H = 85.0, 56.0
DELIK = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]
DELIK_SOG = [(3.5, 9.5), (61.5, 46.5)]
CIP = dict(     # ad: (x, y, en, boy, yukseklik)
    soc=(33.1, 22.8, 17, 17, 1.9), ram=(33.15, 39.0, 14.5, 10, .9), rp1=(58.4, 35.0, 12, 12, 1.1), pmic=(11.2, 15.2, 6, 6, .85),
    wifi=(12.45, 42.35, 10.5, 13.1, 1.6), phy=(64.0, 23.5, 6, 6, .9))
FIS = dict(
    usbc=(11.2, 2.35, 8.9, 7.3), hdmi0=(25.8, 2.6, 7.2, 8.5), hdmi1=(39.2, 2.6, 7.2, 8.5), cam1=(48.7, 8.45, 3.0, 15.5), cam0=(54.9, 8.45, 3.0, 15.5),
    poe=(61.5, 9.5, 5.08, 5.08), pcie=(2.7, 30.0, 3.0, 10.5), fan=(66.7, 52.0, 3.0, 6.0), uart=(32.35, 3.9, 5.3, 3.2), bat=(19.0, 4.75, 4.0, 2.9),
    dugme=(1.65, 18.35, 2.5, 4.5), gpio=(32.5, 52.5, 50.8, 5.08))
USB_Y = dict(usb3=30.0, usb2=48.0)
ETH_Y = 10.5
# baski yazilari: (metin, x, y, boy, aci)
YAZI = [('Raspberry Pi 5', 27.0, 47.4, 1.9, 0), ('J8', 5.7, 54.6, 1.0, 0), ('PCIe', 6.1, 30.0, 1.0, 90), ('J20', 6.1, 34.4, 1.0, 90), ('PSW', 4.6, 18.3, .9, 90), ('STAT', 3.9, 13.6, .9, 90),
        ('BAT', 19.0, 7.2, .9, 0), ('J5', 22.0, 6.2, .8, 0), ('PWR IN', 11.2, 7.3, .9, 0), ('HDMI0', 25.8, 8.2, .9, 0), ('UART', 32.35, 6.4, .9, 0), ('HDMI1', 39.2, 8.2, .9, 0),
        ('CAM/DISP 1', 45.9, 8.5, .9, 90), ('CAM/DISP 0', 52.1, 8.5, .9, 90), ('J4', 48.7, 17.3, .8, 0), ('J3', 54.9, 17.3, .8, 0), ('PoE', 61.5, 13.4, .9, 0), ('J14', 65.6, 9.5, .8, 90),
        ('FAN', 63.9, 55.1, .9, 0), ('J17', 69.6, 53.6, .8, 90), ('USB2', 69.6, 47.2, 1.0, 90), ('USB3', 69.6, 30.0, 1.0, 90), ('ETHERNET', 65.8, 3.6, .8, 0),
        ('(c) Raspberry Pi 2022', 44.0, 47.4, .9, 0), ('Made in the UK', 21.6, 30.0, .9, 90), ('HAT+ GPIO INTERFACE', 45.0, 49.0, .8, 0), ('MEMORY', 45.3, 44.6, .8, 0)]
BELLEK = [('8G', 43.4), ('4G', 41.9), ('2G', 40.4), ('1G', 38.9)]


def kucukler():
    """Kucuk parcalar (temsili): (tur, x, y, aci). Gercek kartin besleme bolgelerini andirir, birebir liste degildir."""
    import random
    r = random.Random(5)
    dolu = [(x - w / 2 - .5, y - h / 2 - .5, x + w / 2 + .5, y + h / 2 + .5) for x, y, w, h, *_ in list(CIP.values()) + list(FIS.values())]
    dolu += [(66, 1.5, 86, 19), (69, 22, 86, 38), (69, 40, 86, 56)] + [(x - 3.4, y - 3.4, x + 3.4, y + 3.4) for x, y in DELIK + DELIK_SOG]
    dolu += [(x - len(t) * b * .36 - .2, y - b * .7, x + len(t) * b * .36 + .2, y + b * .7) if a == 0 else (x - b * .7, y - len(t) * b * .36 - .2, x + b * .7, y + len(t) * b * .36 + .2) for t, x, y, b, a in YAZI] + [(42.6, 37.8, 48.5, 45.5)]
    out = []

    def koy(tur, x, y, a):
        w, h = {'0402': (1.5, .8), '0603': (2.3, 1.2), '0805': (2.9, 1.7), 'bobin': (3.4, 3.4), 'bobin2': (2.4, 2.4), 'son': (2.6, 2.6), 'sot': (2.6, 3.1), 'xtal': (2.6, 2.1)}[tur]
        if a % 180:
            w, h = h, w
        k = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        if k[0] < .6 or k[1] < .6 or k[2] > W - .6 or k[3] > H - .6 or any(k[0] < d[2] and k[2] > d[0] and k[1] < d[3] and k[3] > d[1] for d in dolu):
            return
        dolu.append(k)
        out.append((tur, round(x, 2), round(y, 2), a))
    for t, x, y in (('bobin', 17.6, 11.4), ('bobin', 17.6, 15.2), ('bobin', 17.6, 19.0), ('bobin2', 8.6, 21.3), ('bobin2', 11.6, 21.3), ('bobin2', 14.4, 21.3), ('son', 6.6, 24.8), ('xtal', 47.0, 27.5), ('xtal', 66.6, 28.6),
                    ('xtal', 20.4, 36.8), ('son', 66.6, 41.6), ('sot', 63.3, 43.0), ('sot', 45.6, 33.0), ('bobin2', 50.0, 24.6), ('son', 53.6, 25.0), ('sot', 21.0, 11.0)):
        koy(t, x, y, 0)
    for cx, cy, w, h in ((33.1, 22.8, 17, 17), (58.4, 35, 12, 12), (11.2, 15.2, 6, 6), (33.15, 39, 14.5, 10), (64, 23.5, 7, 7)):      # cip cevresinde besleme kondansatorleri
        for hal in (1.2, 2.3, 3.4):
            for i in range(int(w / 1.05)):
                for s in (-1, 1):
                    if r.random() < .62:
                        koy('0402', cx - w / 2 + .5 + i * 1.05, cy + s * (h / 2 + hal), 90)
            for i in range(int(h / 1.05)):
                for s in (-1, 1):
                    if r.random() < .62:
                        koy('0402', cx + s * (w / 2 + hal), cy - h / 2 + .5 + i * 1.05, 0)
    for _ in range(420):
        koy(r.choice(['0402'] * 7 + ['0603'] * 2 + ['0805']), r.uniform(1, 69), r.uniform(1, 55), r.choice((0, 90)))
    return out
