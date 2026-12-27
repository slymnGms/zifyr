"""Yedek parca kutusu: cantanin 'Alet, yedek vida' cebinin (200 x 67 mm) dibine giren 190 x 60 x 44 mm kutu. Arac modeline GIRMEZ; tools/fiziki_stl.py uretir.

Islem dili stand.py ile ayni: ('+' | '-', kutu), kutu = (x0, x1, y0, y1, z0, z1) cm. Bolmeler elde parcalar olculunce degisir (T)."""
EN, BOY, H = 19.0, 6.0, 4.2               # kapaksiz kutu
W, D = .16, .16                           # duvar, taban
UZUN = 12.0                               # uzun goz: salincak, mil, kizak yerine sigan parcalar
GECME = .02                               # kapak dudaginin her yandaki payi (0,2 mm)


def kutu():
    p = [('+', (-EN / 2, EN / 2, -BOY / 2, BOY / 2, 0, H))]
    x0, x1, y0, y1 = -EN / 2 + W, EN / 2 - W, -BOY / 2 + W, BOY / 2 - W
    xb = x0 + UZUN
    p.append(('-', (x0, xb, y0, y1, D, H + 1)))                                        # uzun goz
    en, k = (x1 - xb - 2 * W) / 2, (y1 - y0 - W) / 2
    for i in range(2):                                                                 # dort kucuk goz: sigorta, vida, somun, mandal
        for j in range(2):
            a, b = xb + W + i * (en + W), y0 + j * (k + W)
            p.append(('-', (a, a + en, b, b + k, D, H + 1)))
    p.append(('-', (xb - .02, x1, y0, y1, H - .36, H + 1)))                            # ara duvarlar kapak dudaginin altinda biter
    return p


def kapak():
    a, b, g = EN / 2, BOY / 2, W + GECME
    return [('+', (-a, a, -b, b, 0, .2)), ('+', (-a + g, a - g, -b + g, b - g, .15, .48)), ('-', (-a + g + .16, a - g - .16, -b + g + .16, b - g - .16, .2, 1)),
            ('-', (-1.0, 1.0, b - .08, b + 1, -.1, .12))]                              # tirnak yeri


PARCALAR = {'yedek_kutu': kutu, 'yedek_kapak': kapak}
