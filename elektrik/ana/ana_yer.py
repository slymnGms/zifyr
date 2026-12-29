#!/usr/bin/env python3
"""ANA KART: bütün dizilen parçalar 120 × 90 mm'ye sığıyor mu? Kaba yerleşim; yol, ısı ve girişim sınanmaz.

    python3 -B elektrik/ana/ana_yer.py [cizim.png]

u: araç x + 15 mm (0–90), v: araç s − 222 mm (0–120, 0 = ön kenar). Sabit parçaların yeri 3D modelden (blender/v3/out/anchors.json, 23 Aralık 2026).
Parçalar büyükten küçüğe ilk boş yere konur. Yükseklik: üstte 18 mm. ESP32 modülünün altında (soket 8,5 mm) yalnız alçak parça durur."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ana_devre as A
H, EN, BOY = .5, 90, 120
# kılıf: (en, boy, karttan yükseklik) lehim yüzeyi dahil, mm. Hepsi (T): standart kılıf ölçüsü ya da aile adımından hesap; * üretici sayfasından
K = {'0603': (2.4, 1.2, .9), '0805': (3, 1.7, 1.3), '1206': (4.2, 2, 1.8), '1210': (4.2, 3, 2.7), '1812': (6, 3.8, 1.2), '2410': (7.6, 3.4, 2.7), 'SMA': (6.2, 3, 2.4), 'SMB': (6.6, 4.2, 2.5), 'SOT-23': (3.2, 3, 1.2), 'SOD-523': (2.4, 1.2, .8), 'SOD-323': (3.2, 1.6, 1.1), 'SC-70-5': (2.9, 2.6, 1.1), 'PH-5': (12.4, 5.0, 6), 'SOIC-8': (6.6, 5.4, 1.8), 'SSOP-8': (4.6, 3.4, 1.3),
     'TSSOP-14': (6.8, 5.4, 1.2), 'D8x11.5': (9, 9, 12), 'POL2866': (40.6, 20.3, 11), 'GY521': (21, 16, 6), 'KEY3568': (20, 8, 18), 'telli': (5, 3, 6), 'TestPad': (1.5, 1.5, .1), 'JP': (2.6, 1.8, .1)}
KABLO = 15                                                      # içerideki yatık fişin ağzında parça konmayan boy
SABIT = {  # ad: (u0, u1, v0, v1, yükseklik)
    'X1': (67.5, 81.5, 0, 9.5, 10.5), 'X3L': (54.2, 65.8, 0, 9, 8.6), 'X3R': (21.2, 32.8, 0, 9, 8.6), 'X6': (34.5, 53.5, 17, 26, 6.2), 'X7': (72.5, 86.5, 11, 20, 6.2), 'K_GPS': (.4, 9.6, 27.5, 32, 4.2), 'X5': (25.2, 46.8, 103, 112, 6.2),
    'X2': (74, 88, 110.5, 120, 10.5), 'K_PI': (1, 10.7, 110.5, 120, 8.5), 'X10': (28.4, 33, 80, 92, 8), 'K_BEYIN': (15.6, 24.2, 106.2, 120, 8.6)}      # gövdeler 3D modeldeki soketle aynı (demet.py FIS, (T))
VIDA = [(37.4, 89.4), (84, 89.4), (4, 40), (87, 4), (4, 104), (86, 104)]
ESP = (48.3, 73.7, 51, 120)                                     # 25,4 × 69 mm; soket sıraları iki uzun kenarda
X0 = (54.5, 69.5, 58.5, 118)                                    # altta; bacak uçları üstte ≈ 2 mm


# X0 söküm kolu (elektronik.py: sokum): iki yatak ayağı ve itici delikleri karta oturur (0), sağ kolun ve tutamağın altında 11,5 mm (düşürücü geçer), sol kolun altında 5, parmak yerinde 9 mm kalır
KOL = [(34.2, 47.8, 78, 94.4, 0), (74.3, 86.5, 78, 94.4, 0), (39.5, 46.8, 71, 78, 0), (74.3, 77, 71, 78, 0), (41.8, 46.4, 31, 71, 11.5), (74.3, 77, 31, 71, 5), (41.8, 77, 31, 38, 11.5), (51.9, 70.1, 22, 31, 9)]

# Kablolar kartın hemen üstünden geçiyor: altlarında yalnız alçak parça (modelde ölçülen açıklık). X7, K_GPS, X6, X5, KP_LED
KABLO_ALTI = [(76.5, 82.5, 20, 50, 1), (76.5, 82.5, 50, 58, 1.6), (76.5, 82.5, 58, 66, 3.6), (75, 82.5, 66, 78, 10), (3.5, 6.5, 0, 27.5, 1.2), (41.5, 46.5, 0, 11, 1.8), (33.5, 38.5, 116, 120, 1.5),
              (14.5, 30.5, 73.5, 79.5, 16)]

# Büyük parçaların denenmiş yeri (rastgele sıralı aramayla bulundu): açgözlü dizim, kol ile kablolara yer bırakınca birini dışarıda bırakıyordu. ad: (u0, u1, v0, v1)
YER = {'U_5M': (1, 41.6, 49.5, 69.8), 'U_5K': (10.5, 51.1, 28, 48.3), 'U6': (54.5, 70.5, 20, 41), 'F5': (1, 9, 79.5, 99.5), 'F6': (52, 72, 42, 50), 'F7': (10, 30, 10, 18), 'F8': (10.5, 30.5, 19, 27),
       'F10': (10, 30, 93, 101), 'C105': (10, 19, 71, 80), 'C108': (54.5, 63.5, 10, 19)}


def yerlestir(aralik=.8, dusurucu=None):
    """Büyük düşürücünün ilk yeri taranır (4 mm adım, iki yön); bütün parçaları sığdıran ilk deneme, yoksa en az açıkta bırakan döner."""
    if not dusurucu:
        s = _dene(aralik, None, None, YER)
        if s and not s[1]: return s
    eniyi = None
    for ilk in [(x, y, d) for d in (0, 1) for x in range(1, 50, 4) for y in range(1, 100, 4)]:
        s = _dene(aralik, dusurucu, ilk)
        if s and (eniyi is None or len(s[1]) < len(eniyi[1])): eniyi = s
        if s and not s[1]: break
    return eniyi or _dene(aralik, dusurucu, None)


def _dene(aralik, dusurucu, ilk, yer=None):
    k = {**K, **({'POL2866': dusurucu} if dusurucu else {})}; ust = np.full((int(BOY / H), int(EN / H)), 18.); kon = {}
    ic = lambda u0, u1, v0, v1: (slice(max(0, int(round(v0 / H))), int(round(v1 / H))), slice(max(0, int(round(u0 / H))), int(round(u1 / H))))
    for u, v in VIDA: ust[ic(u - 3.5, u + 3.5, v - 3.5, v + 3.5)] = 0
    ust[ic(22 - 5, 22 + 5, 88.2 - 5, 88.2 + 5)] = 0                                      # kılavuz pim deliği Ø 8
    for u0, u1, v0, v1, h in KOL: q = ust[ic(u0, u1, v0, v1)]; q[:] = np.minimum(q, h)      # söküm kolu
    e = ust[ic(*ESP)]; e[:] = np.minimum(e, 6); ust[ic(ESP[0], ESP[0] + 2.6, *ESP[2:])] = 0; ust[ic(ESP[1] - 2.6, ESP[1], *ESP[2:])] = 0; ust[ic(*X0)] = 0
    for ad, (u0, u1, v0, v1, h) in SABIT.items():
        assert (ust[ic(u0, u1, v0, v1)] > 0).all(), 'sabit parça çakışıyor: ' + ad
        ust[ic(u0 - min(aralik, .8), u1 + aralik, v0 - min(aralik, .8), v1 + aralik)] = 0; kon[ad] = (u0, u1, v0, v1)
    for u0, u1, v0, v1, h in KABLO_ALTI: q = ust[ic(u0, u1, v0, v1)]; q[:] = np.minimum(q, h)
    for u0, u1, v0, v1 in ((34.5, 53.5, 17 - KABLO, 17), (72.5, 86.5, 20, 20 + KABLO), (0, 10, 27.5 - KABLO, 27.5), (25.2, 46.8, 112, 120)):      # fişin altı karttan ≈ 0,85 mm yukarıda; kesin kural: kicad/ana_yerlestir.py fis_alti
        q = ust[ic(u0, u1, v0, v1)]; q[:] = np.minimum(q, .6)
    ust[:2] = ust[-2:] = 0; ust[:, :2] = ust[:, -2:] = 0                                 # kenardan 1 mm
    is_ = sorted(((r, k[q['kilif']]) for r, q in A.P.items() if A.takili(r) and q['kilif'] in k), key=lambda x: -x[1][0] * x[1][1]); disari = []
    for r, (w, b, h) in is_:
        if yer and r in yer:
            u0, u1, v0, v1 = yer[r]; q = ust[ic(u0, u1 + aralik, v0, v1 + aralik)]
            if (q < h).any(): return None
            q[:] = 0; kon[r] = yer[r]; continue
        eniyi = None
        if r == 'U_5K' and ilk:
            x, y, d = ilk; a, c = (b, w) if d else (w, b); q = ust[ic(x, x + a + aralik, y, y + c + aralik)]
            if x + a > EN - 1 or y + c > BOY - 1 or (q < h).any(): return None
            q[:] = 0; kon[r] = (x, x + a, y, y + c); continue
        for a, c in ((w, b), (b, w)):
            nu, nv = int(np.ceil((a + aralik) / H)), int(np.ceil((c + aralik) / H)); m = np.pad((ust < h).astype(int).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
            y, x = np.nonzero(m[nv:, nu:] - m[:-nv, nu:] - m[nv:, :-nu] + m[:-nv, :-nu] == 0)
            if len(y):
                i = np.lexsort((y, x))[0] if a * c > 100 else np.lexsort((x, y))[0]
                if eniyi is None or (x[i], y[i]) < eniyi[:2]: eniyi = (x[i], y[i], nu, nv, a, c)
        if eniyi is None: disari.append(r); continue
        x, y, nu, nv, a, c = eniyi; ust[y:y + nv, x:x + nu] = 0; kon[r] = (x * H, x * H + a, y * H, y * H + c)
    alan = sum(k[A.P[r]['kilif']][0] * k[A.P[r]['kilif']][1] for r, _ in is_) + sum((b - a) * (d - c) for a, b, c, d, _ in SABIT.values())
    return kon, disari, alan


def ciz(kon, yol):
    from PIL import Image, ImageDraw
    s = 9; im = Image.new('RGB', (EN * s, BOY * s), '#f7f5ef'); d = ImageDraw.Draw(im); kutu = lambda t, **kw: d.rectangle([t[0] * s, t[2] * s, t[1] * s, t[3] * s], **kw)
    kutu(ESP, outline='#2b6cb0', width=3); kutu(X0, outline='#b7791f', width=3); d.text((ESP[0] * s + 6, ESP[2] * s + 4), 'U1 ESP32 (ustte)', fill='#2b6cb0'); d.text((X0[0] * s + 6, X0[2] * s + 4), 'X0 (altta)', fill='#b7791f')
    for r, t in kon.items():
        kutu(t, outline='#333333', fill='#cfe3d4' if r in SABIT else '#e6dcc8')
        if (t[1] - t[0]) * (t[3] - t[2]) > 20: d.text((t[0] * s + 3, t[2] * s + 2), r, fill='#222222')
    for u, v in VIDA + [(22, 88.2)]: q = 4 if u == 22 else 1.6; d.ellipse([(u - q) * s, (v - q) * s, (u + q) * s, (v + q) * s], outline='#c53030', width=3)
    im.save(yol)


# X0 altındaki kart arası 15,5 mm; GÜÇ KARTI parça sınırı 12 mm → ANA KART'ın lehim uçlarına kalan
ALT_PAY = 15.5 - 12
YUKSEKLIK = {'ESP32 modülü: soket 8,5 + pim gövdesi 2,5 + kart 1,6 + ekran 3,1 (T)': 15.7, 'düşürücü: 7,6* + 3,4 ayak (T)': 11, '470 µF': 12, 'bıçak sigorta 3568 + sigorta [?]': 18}
if __name__ == '__main__':
    for ad, d in (('Pololu 2866, 40,6 × 20,3', None), ('XH-M249 sınıfı, 63 × 27', (63, 27, 12))):
        kon, dis, alan = yerlestir(dusurucu=d); print('%-28s parça alanı %.0f mm² = %%%.0f (ESP32 ayrıca 25,4 × 69) · dışarıda kalan: %s' % (ad, alan, 100 * alan / EN / BOY, ', '.join(dis) or 'yok'))
        if d is None and len(sys.argv) > 1: ciz(kon, sys.argv[1])
    print('en geniş aralık: %.1f mm' % max([a for a in (.8, 1, 1.2, 1.5) if not yerlestir(a)[1]], default=0))
    print('\n'.join('%5.1f mm / 18  %s' % (v, n) for n, v in YUKSEKLIK.items())); print('altta: kart arası 15,5 − GÜÇ KARTI parça sınırı 12 = %.1f mm; lehim ucu en çok 2 mm bırakılır' % ALT_PAY)
