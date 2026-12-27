"""Kamera koruma cami kesim sablonu (1:1 SVG, mm): on ve arka camdan ikiser adet, ic yuzde boyanmayacak alanla.
Kullanim: Blender -b -P tools/cam_sablon.py      Kamera acisi olculunce KOSEGEN'i degistir (kamera_gorus.py ile ayni varsayim)."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import ortak as o     # noqa: E402
import tasiyici       # noqa: E402

KOSEGEN, TEPE, PAY = 92.0, .37, 1.5             # derece; mercek ucunun arkasindaki tepe (cm); acik alan payi (mm)
CIKIS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'cizimler', 'fiziki', 'kamera-cami-sablon.svg')
k = math.tan(math.radians(KOSEGEN / 2)) / math.hypot(16, 9)
t, y = [], 22
for ad, tr in (('cam_glass_front', 'Ön cam'), ('cam_glass_rear', 'Arka cam')):
    w = o.windows()[ad]
    Mi = tasiyici.kam_cerceve(w).inverted()
    pl = [Mi @ p for p in o.off_poly(w['quad'], w['n'], [.15 * c for c in w['off']])]
    p = [(v.x * 10, -v.z * 10) for v in pl]
    d = (w['mercek'] + TEPE - o.SKIN) * 10       # camin dis yuzunun tepeye uzakligi
    hx, hz = 16 * k * d + PAY, 9 * k * d + PAY
    ust, alt = min(q[1] for q in p), max(q[1] for q in p)
    z0, z1 = max(-hz, ust), min(hz, alt)
    en = max(q[0] for q in p) - min(q[0] for q in p)
    print('CAM %s: %.1f x %.1f mm, acik alan %.1f x %.1f mm' % (ad, en, alt - ust, 2 * hx, z1 - z0))
    for i in range(2):
        cx, cy = 28 + i * 48, y - ust
        t.append('<path class="k" d="M%sZ"/>' % 'L'.join('%.2f %.2f' % (cx + a, cy + b) for a, b in p))
        t.append('<rect class="o" x="%.2f" y="%.2f" width="%.2f" height="%.2f"/>' % (cx - hx, cy + z0, 2 * hx, z1 - z0))
    t.append('<text x="8" y="%.1f">%s, 1 mm polikarbonat, %s × %s mm, 2 adet</text>' % (y - 2.5, tr, *(('%.1f' % c).replace('.', ',') for c in (en, alt - ust))))
    y += alt - ust + 12
svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="110mm" height="66mm" viewBox="0 0 110 66" lang="tr">', '<title>Kamera koruma camı kesim şablonu, 1:1</title>',
       '<style>.k{fill:none;stroke:#c00;stroke-width:.1}.o{fill:none;stroke:#333;stroke-width:.15;stroke-dasharray:1 .6}text{font:3px sans-serif;fill:#333}</style>',
       '<text x="8" y="9">Kırmızı: kes. Kesikli: iç yüzde boyanmayacak alan; dışı mat siyah.</text>', *t,
       '<path d="M8 %d.5h50M8 %dv3M58 %dv3" stroke="#333" stroke-width=".2" fill="none"/><text x="61" y="%d">Ölçek: çizgi tam 50 mm</text></svg>' % (60, 59, 59, 61)]
open(CIKIS, 'w', encoding='utf-8').write('\n'.join(svg) + '\n')
