"""Tasima cantasi kopuk kesim sablonlari (1:1 SVG, mm), aracin ust izdusumunden.
Kullanim: Blender -b out/montaj.blend -P tools/kopuk_sablon.py [-- cikis_klasoru]
Uc kap: Panaro cantasi (arac + her sey), derin kapakli kutu (ucuz), kit kutusu (kit panelleri). Baska kap icin yalniz KAPLAR degisir.
Cepler birbirine ya da kenara yakinsa, kat kaba sigmazsa cikis kodu 1. Olculer out/canta.json'a da yazilir (tools/canta_render.py okur)."""
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ARG = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
BURASI = os.path.dirname(os.path.abspath(__file__))
CIKIS = ARG[0] if ARG else os.path.join(BURASI, '..', '..', '..', 'cizimler', 'canta')
BOSLUK, KENAR, TEKER_PAY, ARA = 5, 25, 6, 20
TABAN_KOPUK, KAT = 30, 50
LASTIK_D, LASTIK_W, LASTIK_AR = 100, 43, (300, 210)      # takili olmayan takim, buyugune gore (GT 100 x 43; ikinci takim 98 x 41); delik merkezleri arasi
# (ad, en, boy, yukseklik) mm, cep olcusu (paylar icinde). (T) olanlar elde olunca olculur. kg: tasima hesabi icin (T)
ESYA = dict(lipo=('LiPo, kesesinde', 200, 67, 120, 0.0), alet=('Yedek kutu, üstüne alet', 200, 67, 110, 1.5), cihaz=('Şarj cihazı, dik', 152, 46, 144, .75), kablo=('Kablolar', 83, 67, 120, .4),
            kol=('Oyun kolu', 80, 165, 110, .3), teker=('Yedek teker', 54, 110, 105, .15))
KAPLAR = {
    # ic: agiz olcusu; h: kasanin derinligi; kapak: kapagin ic derinligi; ust: arac katlarinin ustune giren sey
    'panaro-750': dict(ad='Panaro MAX750H280S', ic=(750, 480), h=220, kapak=60, bos=10.2,
                       cep=[('lipo', 30, 388), ('alet', 250, 388), ('cihaz', 470, 388), ('kablo', 642, 388), ('kol', 645, 25), ('teker', 658, 215)]),
    'kutu-130': dict(ad='IKEA SAMLA 130 L (iç ölçü T)', ic=(650, 430), h=390, kapak=0, bos=4.3, cep=[],
                     ust=[('lipo', 'LiPo, kesesinde', 200, 120, 65), ('alet', 'Yedek kutu, alet', 200, 120, 80), ('cihaz', 'Şarj cihazı, yatık', 152, 143, 42), ('kol', 'Oyun kolu', 165, 110, 70), ('teker', 'Yedek teker', 110, 110, 46),
                          ('kablo', 'Kablolar', 152, 110, 80)]),
}
# Kit panelleri: notlar/modlar/kitler.py taslagi + sokulen govde panellerinin model olculeri (24.12). Taslak: paneller basilinca olculur. (ad, adet, en, boy, yukseklik) mm
KITLER = {
    'guc': [('Çene', 2, 168, 74, 58), ('Ön çamurluk', 2, 169, 107, 97), ('Yan panel', 2, 186, 111, 94), ('Arka çamurluk', 2, 163, 153, 110)],
    'hiz': [('Çene', 2, 163, 99, 62), ('Arka çamurluk', 2, 238, 109, 86), ('Orta kuyruk', 2, 93, 77, 23), ('Arka yüz ve ışık', 2, 142, 57, 19), ('Arka alt', 2, 147, 72, 16)],
    'gizlilik': [('Burun', 2, 165, 112, 63), ('Ön çamurluk', 2, 169, 107, 97), ('Yan panel', 2, 186, 111, 94), ('Arka çamurluk', 2, 163, 153, 110), ('Vatoz kuyruk', 2, 159, 58, 20), ('Kaçık arka', 2, 157, 81, 51)],
}
KIT_KUTU = dict(ad='ikinci SAMLA 130 L (iç ölçü T)', ic=(650, 430), h=390)
# uc kit tek kutuda, alttan uste: (dosya, baslik, levha + cep yuksekligi, [(kit, ad)]). Panel dik durabilir: footprint (en, boy) asagida. Gizlilik'in kucukleri Hiz katinda.
KIT_KAT = [('kat-1-guc-110mm', 'Kat 1: Güç kiti, 110 mm (50 + 50 + 10)', 110, [('Çene', 168, 74), ('Ön çamurluk', 169, 97), ('Yan panel', 186, 94), ('Arka çamurluk', 163, 153)]),
           ('kat-2-gizlilik-110mm', 'Kat 2: Gizlilik kiti, 110 mm (50 + 50 + 10)', 110, [('Burun', 165, 112), ('Ön çamurluk', 169, 97), ('Yan panel', 186, 94), ('Arka çamurluk', 163, 153)]),
           ('kat-3-hiz-90mm', 'Kat 3: Hız kiti ve Gizlilik’in arka parçaları, 90 mm (50 + 40)', 90, [('Çene', 163, 99), ('Arka çamurluk', 238, 109), ('Orta kuyruk', 93, 77), ('Arka yüz + arka alt', 147, 72), ('Gizlilik: arka + vatoz', 159, 81)])]
KARIN = 45                                               # Guc'un iki karin plakasi (522 x 144 x 21) en ustte duz, ust uste
KIT_PAY, KIT_ARA, KIT_KENAR = 8, 10, 20                                 # panelin cevresinde toplam pay; cepler arasi kopuk
HATA, VERI = [], {}


def olc():
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    V, F, teker, alcak = [], [], {}, []
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or not ob.data.polygons or ob.name.startswith(('kb_', 'LED', 'led_dot')) or ob.hide_render:
            continue
        b, vs = len(V), [ob.matrix_world @ v.co for v in ob.data.vertices]
        V += vs
        F += [tuple(b + i for i in p.vertices) for p in ob.data.polygons]
        if max(abs(c) for v in vs for c in v) > 50:              # zemin duzlemi arac degil
            del V[b:], F[-len(ob.data.polygons):]
            continue
        if ob.name.startswith('wheel_'):
            teker[ob.name] = [min(v.x for v in vs), max(v.x for v in vs), min(v.y for v in vs), max(v.y for v in vs)]
        alcak += [v for v in vs if v.z < 1.12 and abs(v.x) > 8]                       # sasi altindan (12 mm) sarkanlar: teker ve camur pacaligi
    for ad, t in teker.items():                                                      # teker cebi pacaligi da icine alir
        for v in alcak:
            if v.x * (t[0] + t[1]) > 0 and t[2] - 3 < v.y < t[3] + 3:
                teker[ad] = t = [min(t[0], v.x), max(t[1], v.x), min(t[2], v.y), max(t[3], v.y)]
    bvh = BVHTree.FromPolygons(V, F)
    lo, hi = [min(v[i] for v in V) for i in range(3)], [max(v[i] for v in V) for i in range(3)]
    prof, y = [], lo[1]
    while y <= hi[1] + 1e-6:                                    # satir basina en genis |x| (2 mm adim)
        x = hi[0] + .1
        while x > 0 and not any(bvh.ray_cast(Vector((s * x, min(max(y, lo[1] + .02), hi[1] - .02), 50)), Vector((0, 0, -1)))[0] for s in (1, -1)):
            x -= .1
        prof.append((y * 10, x * 10))
        y += .2
    return lo, hi, prof, teker


def sadelestir(p, e):
    if len(p) < 3:
        return p
    a, b = p[0], p[-1]
    L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1e-9
    d = [abs((b[0] - a[0]) * (a[1] - q[1]) - (a[0] - q[0]) * (b[1] - a[1])) / L for q in p]
    i = max(range(len(p)), key=d.__getitem__)
    return [a, b] if d[i] <= e else sadelestir(p[:i + 1], e)[:-1] + sadelestir(p[i:], e)


def aralik(a, b):
    return max(max(b[0] - a[2], a[0] - b[2]), max(b[1] - a[3], a[1] - b[3]))


def denetle(kap, ic, dik, ara=ARA, kenar=KENAR):
    for i, (n, *a) in enumerate(dik):
        if min(a[0], a[1], ic[0] - a[2], ic[1] - a[3]) < kenar - .5:
            HATA.append("%s: %s kenara %d mm'den yakin" % (kap, n, kenar))
        for m, *b in dik[i + 1:]:
            if aralik(a, b) < ara - .5:
                HATA.append('%s: %s ile %s arasinda %d mm kopuk yok (%.0f)' % (kap, n, m, ara, aralik(a, b)))


def raf(ogeler, ic, ara, kenar=KENAR, deneme=4000):
    """Ogeleri (ad, en, boy) satirlara dizer; sira ve yon tohumlu rastgele denenir, en alcak dizilis ortalanir: [(ad, x, y, en, boy)] ya da None."""
    W, H, en_iyi = ic[0] - 2 * kenar, ic[1] - 2 * kenar, None
    rs = random.Random(1)
    for t in range(deneme):
        q = [(n, max(w, h), min(w, h)) for n, w, h in ogeler]
        if t:
            rs.shuffle(q)
            q = [(n, w, h) if rs.random() < .7 else (n, h, w) for n, w, h in q]
        q.sort(key=lambda o_: -o_[2])
        satir = []
        for o_ in q:                                                                        # ilk sigan satira
            s_ = next((s_ for s_ in satir if sum(e[1] + ara for e in s_) + o_[1] <= W), None)
            if s_ is None:
                satir.append([o_])
            else:
                s_.append(o_)
        top = sum(max(e[2] for e in s_) for s_ in satir) + ara * (len(satir) - 1)
        if max(e[1] for e in q) <= W and top <= H and (en_iyi is None or top < en_iyi[0]):
            en_iyi = (top, satir)
    if en_iyi is None:
        return None
    top, satir = en_iyi
    r, y = [], kenar + (H - top) / 2
    for s_ in satir:
        x = (ic[0] - sum(e[1] for e in s_) - ara * (len(s_) - 1)) / 2
        b = max(e[2] for e in s_)
        for n, w, h in s_:
            r.append((n, x, y + (b - h) / 2, w, h))
            x += w + ara
        y += b + ara
    return r


def ciftle(pn):
    return [('%s %s' % (n, yon), w + KIT_PAY, b + KIT_PAY) for n, w, b in pn for yon in ('sol', 'sağ')]


def R(x, y, w, h, r=8):
    return '<rect class="k" x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%d"/>' % (x, y, w, h, r)


def Y(x, y, m, orta=False):
    return '<text class="y" x="%.1f" y="%.1f"%s>%s</text>' % (x, y, ' text-anchor="middle"' if orta else '', m)


def svg(yol, ic, baslik, kesim, yazi=()):
    t = ['<svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="%dmm" viewBox="0 0 %d %d" lang="tr">' % (*ic, *ic), '<title>%s</title>' % baslik,
         '<style>.k{fill:none;stroke:#c00;stroke-width:.3}.y{font:9px sans-serif;fill:#333}.o{fill:none;stroke:#333;stroke-width:.3}</style>',
         '<g id="kesim"><rect class="k" width="%d" height="%d" rx="12"/>' % ic, *kesim, '</g>', '<g id="yazi-kesme">', *yazi,
         '<path class="o" d="M30 %d h100M30 %dv6M130 %dv6"/><text class="y" x="136" y="%d">Ölçek denetimi: çizgi tam 100 mm olmalı. %s</text></g></svg>' % (ic[1] - 10, ic[1] - 13, ic[1] - 13, ic[1] - 7, baslik)]
    yol = os.path.join(CIKIS, yol)
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    open(yol, 'w', encoding='utf-8').write('\n'.join(t) + '\n')


def cepler(dik):
    return [R(x, y, w, h) for _, x, y, w, h in dik], [Y(x + w / 2, y + h / 2 + 3, a, True) for a, x, y, w, h in dik]


def main():
    lo, hi, prof, teker = olc()
    boy, en, yuk = [(hi[i] - lo[i]) * 10 for i in (1, 0, 2)]
    pay = [(q[0] + BOSLUK * math.cos(a), q[1] + BOSLUK * math.sin(a)) for q in prof for a in [math.radians(15 * i) for i in range(13)]]
    ust, X = [], min(p[0] for p in pay)
    while X <= max(p[0] for p in pay):
        w = [p[1] for p in pay if abs(p[0] - X) <= 2]
        if w:
            ust.append((X, max(w)))
        X += 2
    ust = sadelestir(ust, .8)
    aks = sum(sum(t[2:]) / 2 for t in teker.values()) / 4 * 10
    bel = max(w for a, b in zip(ust, ust[1:]) for x, w in (a, b) if a[0] <= aks + 50 and b[0] >= aks - 50)      # el yerinin onunde aracin yari eni
    ustu = TABAN_KOPUK + yuk - 12                                 # sasi (z 12 mm) taban kopugune oturur
    print('KOPUK arac %.0f x %.0f x %.0f mm; cep %.0f x %.0f; en ust nokta tabandan %.0f mm' % (boy, en, yuk, ust[-1][0] - ust[0][0], 2 * max(w for _, w in ust), ustu))
    KATLAR = TABAN_KOPUK + 3 * KAT
    if ustu > KATLAR:
        HATA.append('arac katlardan yuksek: %.0f mm' % ustu)
    for kap, K in KAPLAR.items():
        ic = K['ic']
        cep_en = 2 * max(w for _, w in ust)
        ox = KENAR - ust[0][0] if K['cep'] else (ic[0] - (ust[-1][0] - ust[0][0])) / 2 - ust[0][0]
        oy = (KENAR if K['cep'] else (ic[1] - cep_en) / 2) + cep_en / 2
        kontur = [(x + ox, oy - w) for x, w in ust] + [(x + ox, oy + w) for x, w in reversed(ust)]
        orta = ox + aks
        el = [(orta - 50, oy - bel - 22, 100, 26), (orta - 50, oy + bel - 4, 100, 26)]                 # 22 mm parmak yeri, cebe 4 mm biner
        dik = [(ESYA[a][0], x, y, *ESYA[a][1:3]) for a, x, y in K['cep']]
        ks = [min(p[0] for p in kontur), min(p[1] for p in kontur), max(p[0] for p in kontur), max(p[1] for p in kontur)]
        if min(e[1] for e in el) < KENAR - 2 or max(e[1] + e[3] for e in el) > ic[1] - KENAR:
            HATA.append(kap + ': el yeri kenara yakin')
        kutular = [(a, x, y, x + w, y + h) for a, x, y, w, h in dik]
        denetle(kap, ic, [('arac', *ks)] + kutular)
        denetle(kap, ic, [('el yeri', *[c for c in (e[0], e[1], e[0] + e[2], e[1] + e[3])]) for e in el[1:]] + kutular, 15)
        for a, _, _ in K['cep']:
            if ESYA[a][3] > 3 * KAT:
                HATA.append('%s: %s katlardan derin' % (kap, a))
        tk = [(t[2] * 10 + ox - TEKER_PAY, t[0] * 10 + oy - TEKER_PAY, (t[3] - t[2]) * 10 + 2 * TEKER_PAY, (t[1] - t[0]) * 10 + 2 * TEKER_PAY) for t in teker.values()]
        svg(kap + '/kat-1-taban-30mm.svg', ic, 'Kat 1: taban, 30 mm, 1 adet. Dört teker ve paçalık boşluğu.', [R(*t) for t in tk])
        kes, yz = cepler(dik)
        svg(kap + '/kat-2-3-4-govde-50mm.svg', ic, 'Kat 2, 3, 4: gövde, 50 mm, 3 adet aynı.', ['<path class="k" d="M%sZ"/>' % 'L'.join('%.1f %.1f' % p for p in kontur)] + [R(*e) for e in el] + kes, yz + [Y(ox - 60, oy, 'Araç: burun solda')])
        z, kat = KATLAR + 10, [dict(z=0, h=TABAN_KOPUK, dik=tk), dict(z=TABAN_KOPUK, h=3 * KAT, dik=[e for e in el] + [q[1:] for q in dik], kontur=kontur)]
        if K.get('ust'):                                                                 # derin kutu: esyalar aracin ustunde ayri katta
            d = raf([(q[1], q[2], q[3]) for q in K['ust']], ic, ARA)
            h = 80
            if d is None or max(q[4] for q in K['ust']) > h:
                HATA.append(kap + ': esya kati sigmiyor')
                d = []
            denetle(kap, ic, [(a, x, y, x + w, y + b) for a, x, y, w, b in d])
            kes, yz = cepler(d)
            svg(kap + '/kat-5-esya-80mm.svg', ic, 'Kat 5: eşya, 80 mm (50 + 30), 1 adet; altına 10 mm kesilmemiş levha.', kes, yz)
            kat.append(dict(z=z, h=h, dik=[q[1:] for q in d]))
            z += h + 10
        bosluk = K['h'] + K['kapak'] - z
        lx, ly, lr = ic[0] / 2, ic[1] / 2, LASTIK_D / 2 + 3
        mrk = [(lx + sx * LASTIK_AR[0] / 2, ly + sy * LASTIK_AR[1] / 2) for sx in (-1, 1) for sy in (-1, 1)]
        if min(LASTIK_AR) < 2 * lr + ARA or max(lx + LASTIK_AR[0] / 2 + lr - ic[0], ly + LASTIK_AR[1] / 2 + lr - ic[1]) > -KENAR or bosluk < KAT or LASTIK_W > KAT - 5:
            HATA.append(kap + ': lastik kati sigmaz')
        svg(kap + '/ust-lastik-50mm.svg', ic, 'Üst kat, seçenek A: ikinci lastik takımı, 50 mm, 1 adet; altına 10 mm kesilmemiş levha.', ['<circle class="k" cx="%.1f" cy="%.1f" r="%.1f"/>' % (a, b, lr) for a, b in mrk],
            [Y(a, b + 3, t_, True) for (a, b), t_ in zip(mrk, ('ön sol', 'ön sağ', 'arka sol', 'arka sağ'))])
        sig = []
        for kit, pn in KITLER.items():                                                       # ust kata hangi kit girer
            d = raf(ciftle([(q[0], q[2], q[3]) for q in pn]), ic, KIT_ARA, KIT_KENAR)
            hk = max(q[4] for q in pn)
            if d and hk + (KARIN if kit == 'guc' else 0) <= bosluk:
                sig.append(kit)
                kes, yz = cepler(d)
                svg('%s/ust-kit-%s-90mm.svg' % (kap, kit), ic, 'Üst kat, seçenek B: %s kiti, 90 mm (50 + 40), 1 adet; altına 10 mm kesilmemiş levha.' % kit, kes, yz)
        # tasima: arac + kap + kopuk (30 kg/m3, cepler dusulmeden) + esyalar; pil aracin agirliginda sayili
        kopuk = ic[0] * ic[1] * (K['h'] + K['kapak']) * 1e-9 * 30
        esya = sum(q[4] for q in ESYA.values())
        m = 5.68 + K['bos'] + kopuk + esya + .56
        oge = [(5.68, ox + 2.7, oy)] + [(ESYA[a][4], x + ESYA[a][1] / 2, y + ESYA[a][2] / 2) for a, x, y in K['cep']] + [(K['bos'] + kopuk, ic[0] / 2, ic[1] / 2)]
        M = sum(q[0] for q in oge)
        kx, ky = sum(q[0] * q[1] for q in oge) / M - ic[0] / 2, sum(q[0] * q[2] for q in oge) / M - ic[1] / 2
        print('KAP %-11s ust bosluk %3.0f mm; ust kata giren kit: %s; dolu %.1f kg (kap %.1f, kopuk %.1f, esya %.2f, kit 0,56); agirlik merkezi ortadan x %+.0f y %+.0f mm' % (kap, bosluk, ', '.join(sig) or 'yok', m, K['bos'], kopuk, esya, kx, ky))
        if m > 25 or abs(kx) > 60 or abs(ky) > 40:
            HATA.append(kap + ': tasima sinirlari (25 kg, 60 / 40 mm) asildi')
        VERI[kap] = dict(ic=ic, h=K['h'], kapak=K['kapak'], kat=kat, ox=ox, oy=oy, lastik=[(a, b, lr) for a, b in mrk], ust_z=z)
    # sasi tabani ile kopuk arasi basinc: PE 30 kg/m3 icin 2-10 kPa arasi rahat (T); taban alani modelden okunan duz plaka, teker cepleri disi ≈ 420 cm2 (T)
    print('BASINC sasi altinda %.1f kPa; 0,5 m dususte 30 mm kopukte ortalama yavaslama %.0f g (kopuk yarisina ezilir, T)' % (5.68 * 9.81 / .042 / 1000, .5 / .015))
    # kit kutusu: uc kit tek derin kutuda
    ic, z = KIT_KUTU['ic'], 0
    for dosya, bas, h, pn in KIT_KAT:
        d = raf(ciftle(pn), ic, KIT_ARA, KIT_KENAR)
        if d is None:
            HATA.append('kit kutusu: %s sigmiyor' % dosya)
            continue
        denetle(dosya, ic, [(a, x, y, x + w, y + b) for a, x, y, w, b in d], KIT_ARA, KIT_KENAR)
        kes, yz = cepler(d)
        svg('kit-kutusu/%s.svg' % dosya, ic, bas + ', 1 adet; altına 10 mm kesilmemiş levha.', kes, yz)
        z += 10 + h
        print('KIT %-22s %2d cep' % (dosya, len(d)))
    z += KARIN
    print('KIT kutu yuksekligi %d / %d mm' % (z, KIT_KUTU['h']))
    if z > KIT_KUTU['h']:
        HATA.append('kit kutusu: katlar yuksek')
    json.dump(VERI, open(os.path.join(os.path.dirname(bpy.data.filepath), 'canta.json'), 'w'))
    for h in HATA:
        print('HATA:', h)
    print('KOPUK SABLONU: %s' % ('GECTI' if not HATA else 'KALDI'))
    return bool(HATA)


sys.exit(main())
