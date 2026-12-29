# -*- coding: utf-8 -*-
"""kart_pcb.py - kamera karti ve motor bolge kartinin cizilmis hali (elektrik/kamera/kicad, elektrik/modul/kicad: *_yerles.json). bolge_pcb.py'nin kardesi.

Kart ekseni (mm): u = KiCad x, v = BOY - KiCad y; ustten bakilir."""
import json
import os
import sys
import kablo_duzeni as kd
_E = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'elektrik'))
PAY = .25                                                      # cevre kutusu govdeden (ve pedden) bu kadar genis
# modeldeki soket adi -> (karttaki parca, demet.FIS tipi, yon (+-1: u, +-2: v boyunca yatik; 0: dik), govde yuksekligi mm)
FIS = {'MOTOR': {'MOT_ESCS': ('J_ESCS', 'nf5', -1, 6.2), 'MOT_HALL': ('J_HALL', 'nf4', 1, 6.2), 'MOT_ISIM': ('J_ISIM', 'nf2', 1, 6.2), 'MOT_K': ('K_MOTOR', 'gh8', 2, 4.3)},
       'KAMERA': {'KAM_ORTAK': ('J_KAM', 'gh15', 0, 4.1), 'KAM_ARKA': ('J_ARKA', 'gh5', 0, 4.1), 'KAM_USB': ('J_PI', 'gh10', 0, 4.1), 'KAM_GUC': ('J_GUC', 'mfv2', 0, 7.0)}}
if kd.YENI:                                                    # motor sicakligi J_HALL'in 4. gozunde: J_ISIM yuvasi cizilmez
    FIS['MOTOR'].pop('MOT_ISIM')
# kamera kartinin SMD parca yukseklikleri (mm, T): bobin 6,1; elektrolitik yok
YUK_K = {'L': 6.0, 'U2': 1.7, 'U': 1.1, 'Y': .9, 'D': 2.3, 'C': 1.0, 'R': .6}


def _yukle(ad):
    if ad == 'MOTOR':
        sys.path.insert(0, os.path.join(_E, 'modul', 'kicad'))
        import modul_yer as Y
        return Y.kart('MOTOR'), json.load(open(os.path.join(_E, 'modul', 'kicad', 'motor_yerles.json'), encoding='utf-8'))['yer']
    for p in (os.path.join(_E, 'kamera'), os.path.join(_E, 'kamera', 'kicad')):
        sys.path.insert(0, p)
    import kamera_yer as T
    return T.s, json.load(open(os.path.join(_E, 'kamera', 'kicad', 'kamera_yerles.json'), encoding='utf-8'))['yer']


class Kart:
    def __init__(s, ad):
        s.ad = ad
        s.T, s.yer = _yukle(ad)
        s.en, s.boy = s.T.EN, s.T.BOY
        s.vida = [(x, s.boy - y) for x, y in s.T.VIDA]
        s.fis = FIS[ad]

    def kutu(s, ref):
        """Govdenin cevresi (u0, u1, v0, v1)."""
        x, y, a, alt = s.yer[ref]
        k = s.T.geo(ref, a, alt)[0]
        return x + k[0] + PAY, x + k[2] - PAY, s.boy - y - k[3] + PAY, s.boy - y - k[1] - PAY

    def soketler(s):
        """(model adi, tip, agiz (u, v), yon, govde (en, derinlik, yukseklik) mm, en u boyunca mi)"""
        for ad, (ref, tip, yon, h) in s.fis.items():
            u0, u1, v0, v1 = s.kutu(ref)
            if ref.startswith('J_') and s.ad == 'MOTOR':
                x0, y0, x1, y1 = s.T.govde(ref, s.yer[ref])
                u0, u1, v0, v1 = x0, x1, s.boy - y1, s.boy - y0
            um, vm = (u0 + u1) / 2, (v0 + v1) / 2
            if yon == 0:
                en_u = u1 - u0 >= v1 - v0
                yield ad, tip, (um, vm), 0, ((u1 - u0, h, v1 - v0) if en_u else (v1 - v0, h, u1 - u0)), en_u
            elif abs(yon) == 1:
                yield ad, tip, (u1 if yon > 0 else u0, vm), yon, (v1 - v0, u1 - u0, h), False
            else:
                yield ad, tip, (um, v1 if yon > 0 else v0), yon, (u1 - u0, v1 - v0, h), True

    def parcalar(s):
        """Fis disindaki her takili govde: (ref, u0, u1, v0, v1, yukseklik mm)"""
        f = {q[0] for q in s.fis.values()}
        for ref, yr in s.yer.items():
            if ref in f or kd.YENI and ref == 'J_ISIM' or s.T.P[ref].get('dnp'):
                continue
            h = YUK_K.get(ref, YUK_K[ref[0]]) if s.ad == 'KAMERA' else s.T.yuk(ref)
            yield (ref, *s.kutu(ref), h if ref != 'LD1' else .7)


def ciz(g, k, yer, soket, X, Y, Z, z=0.0):
    """Kartin parcalarini ve soketlerini g'nin yerelinde cizer. yer(u, v) -> yerel (x, y) cm; X, Y: u ve v yonleri; z: ust yuz."""
    import demet
    for _r, u0, u1, v0, v1, h in k.parcalar():
        a, b = yer(u0, v0), yer(u1, v1)
        g.box(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, z + h / 20), (abs(b[0] - a[0]), abs(b[1] - a[1]), h / 10), 'chip')
    for ad, tip, (u, v), yon, gv, en_u in k.soketler():
        x, y = yer(u, v)
        w, d, h = (q / 10 for q in gv)
        gv_ = (w, d, h) if 'sok' in demet.FIS[tip] else None
        if yon:
            soket(g, ad, tip, (x, y, z + h / 2), X * yon if abs(yon) == 1 else Y * (yon // 2), Z, govde=gv_)
        else:
            soket(g, ad, tip, (x, y, z + d), Z, Y if en_u else X, govde=gv_)
            alt = demet.ORTAK.get(ad, ())                      # ortak fis: her kablonun bes gozu kendi yerinden cikar
            for i, q in enumerate(alt):
                w5 = .625 * (i - (len(alt) - 1) / 2)
                soket(g, q, 'gh5p', (x + (w5 if en_u else 0), y + (0 if en_u else w5), z + d), Z, Y if en_u else X, ciz=False)


if __name__ == '__main__':
    for ad_ in FIS:
        k_ = Kart(ad_)
        print(ad_, k_.en, k_.boy, 'vida', k_.vida)
        for q_ in k_.soketler():
            print('  ', [tuple(round(c, 2) for c in v) if isinstance(v, tuple) else v for v in q_])
        for p_ in k_.parcalar():
            if p_[5] > 1.2:
                print('   ', p_[0], [round(c, 1) for c in p_[1:]])
