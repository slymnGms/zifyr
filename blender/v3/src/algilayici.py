# -*- coding: utf-8 -*-
"""algilayici.py - sonradan takilan ucuz algilayicilar: zemini goren 2 x VL53L0X, 2 x TSOP38238, motor ve ESC sicakligi (../../../eksik-donanim.md).

  zemin_on / zemin_arka        : 13 x 18 mm hazir VL53L0X modulu + baski yuva; on / arka tasiyiciya tek M2 kolla. Dusey eksenden 30 derece disa bakar, gorus yari acisi
                                 12,5 derece. Alt panelde / arka tamponda yalniz bakis agzi acilir (yol_payi.PENCERE): panelde parca ve kablo yoktur.
  ir_alici_on / ir_alici_arka  : TSOP38238 kamera caminin arkasinda, merceklerin yaninda; kamera braketinin kolu tutar (tasiyici.py -> ir_kol).
  ntc_motor / ntc_esc          : halkali uclu NTC; ikisi de motor bolge kartina (sasi.py -> motor_karti) gider, olcen ADS1115 (0x49) o kartta.

Olculer ve yerler bpy gerektirmeden okunur (yol_payi, tools). cm; x sol +, s burundan, z yukari."""
import math

from mathutils import Matrix, Vector

import moduller
import ortak as o
import tutucu as tt
from ortak import G, Q, X, Y, Z

EGIM = 30.0                                          # duseyden disa
KONI = 12.5                                          # VL53L0X gorus yari acisi
# (x, s, z) mercek yuzu; yon -1: one, 1: arkaya bakar; dim: modulun arac enine x boyuna olcusu. Yer taramasi: iki konide de yalniz kesilecek panel var
ZEMIN = {'on': dict(p=(-5.5, 3.2, 3.4), yon=-1, dim=(1.3, 1.8), tasiyici='carrier_front', panel='alt_panel_burun'),
         'arka': dict(p=(2.0, 52.0, 3.4), yon=1, dim=(1.8, 1.3), tasiyici='carrier_rear', panel='body_bumper_R')}
PENCERE_PAY = .12                                    # koninin cevresinde acilan pay
# TSOP38238 (5,0 x 4,8 x 6,95 mm), kamera caminin yerel ekseninde: x yana, y cam disindan iceri, z yukari
IR = dict(w=.50, d=.48, h=.695, x=1.02, y=.75, z=dict(on=.20, arka=.0), yan=dict(on=-1, arka=-1))


def eksen(ad):
    """Zemin sensorunun yerel cercevesi: X arac eni, Y kart boyu, Z = bakis yonu (disa ve asagi)."""
    q = ZEMIN[ad]
    a = math.radians(EGIM)
    d = Vector((0, q['yon'] * math.sin(a), -math.cos(a)))
    u = Vector((1, 0, 0))
    return Matrix.Translation(Q(*q['p'])) @ Matrix((u, d.cross(u), d)).transposed().to_4x4()


def pencere(ad, boy=7.0, k=16):
    """Panelde acilacak gorus agzinin kose noktalari [(x, s, z)]: kesik koni, mercek yuzunden boy cm asagiya."""
    M = eksen(ad)
    out = []
    for h in (.02, boy):
        r = .22 + PENCERE_PAY + h * math.tan(math.radians(KONI))
        for i in range(k):
            t = 2 * math.pi * i / k
            p = M @ Vector((r * math.cos(t), r * math.sin(t), h))
            out.append((p.x, o.s_of(p), p.z))
    return out


def zemin(coll, TB, soket):
    import tasiyici
    for ad, q in ZEMIN.items():
        M = eksen(ad)
        w, l = q['dim']
        ust = 1 if (M.to_3x3() @ Y).z > 0 else -1               # kartin yukarida kalan ucu: lehim ve kol orada
        g = G("zemin_" + ad, coll, M)
        g.box((0, 0, -.18), (w, l, .16), 'pcb_blue')
        g.box((0, 0, -.05), (.44, .24, .10), 'chip')
        g.box((0, -ust * .1, -.36), (w + .1, l - .25, .20), 'carrier')      # yuvanin tabani: modul uzerine silikonla oturur
        for sx in (1, -1):
            g.box((sx * (w / 2 + .06), -ust * .1, -.26), (.10, l - .25, .40), 'carrier')
        soket(g, 'zemin_' + ad, 'lehim', (0, ust * (l / 2 - .06), -.27), Vector((0, ust * .5, -1)), X, ciz=False)
        soket(g, 'zemin_%s_ir' % ad, 'lehim', (-w / 4 if ad == 'on' else w / 4, ust * (l / 2 - .06), -.27), Vector((0, ust * .5, -1)), X, ciz=False)
        kok = M @ Vector((0, -ust * .1, -.44))
        if ad == 'arka':                                         # kisa dikme: kol kit_yuva'nin (ustu z 4,1) ustunden gecer
            Mi = g.M.inverted()
            g.bar(Mi @ kok, Mi @ (kok + Z * .75), .5, .3, 'carrier')
            kok = kok + Z * .65
        tasiyici.aski(coll, g, TB, q['tasiyici'], kok, 'v_zemin_%s_1' % ad, 'M2x6', w=.5, h=.3,
                      uygun=(lambda q_, e_: o.s_of(q_ + e_ * .3) > 2.4 and q_.z < 5.4) if ad == 'on' else None)      # onde vida basi burun kabuguna cikmasin
        g.done()


def ir_kol(kb, M, ad, y1):
    """Kamera braketinin TSOP kolu ve yakasi (tasiyici.py cagirir). M: kb'nin yerelinden kamera cercevesine."""
    R = M.to_3x3()
    sg, z = IR['yan'][ad], IR['z'][ad]

    def kutu(x0, x1, y0, y1_, z0, z1):
        kb.box(M @ Vector((sg * (x0 + x1) / 2, (y0 + y1_) / 2, z + (z0 + z1) / 2)), (x1 - x0, y1_ - y0, z1 - z0), 'carrier', rot=R)
    arka = IR['y'] + IR['d']
    kutu(1.31, 1.56, IR['y'] + .10, y1, -.22, .22)                              # kol: kamera kartinin (yarim en 12,5 mm) yanindan arkaya
    kutu(IR['x'] - .20, 1.56, arka, arka + .14, -.22, .22)                       # sirt: alici buraya yapisir
    kutu(1.0, 1.56, y1 - .28, y1, -.22, .22)                                     # brakete baglanan ayak


def ir(coll, soket):
    import tasiyici
    wins = o.windows()
    for ad, cam, kb in (('on', 'cam_glass_front', 'kam_braket_on'), ('arka', 'cam_glass_rear', 'kam_braket_arka')):
        M = tasiyici.kam_cerceve(wins[cam])
        sg, z = IR['yan'][ad], IR['z'][ad]
        g = G("ir_alici_" + ad, coll, M)
        c = Vector((sg * IR['x'], IR['y'], z))
        g.box(c + Y * (IR['d'] / 2 + .06), (IR['w'], IR['d'] - .12, IR['h']), 'chip')
        g.cyl(c + Y * .10, .2, .2, 'ir_glass', d=Y, seg=14)
        uc = 1 if ad == 'on' else -1                                             # bacaklar: onde yukari; arkada asagi (kablo port kartinin altindan gecer)
        e = M.to_3x3() @ Vector((0, 1, 0))
        soket(g, 'ir_alici_' + ad, 'lehim', c + Vector((0, IR['d'], uc * (IR['h'] / 2 - .08))), Vector((0, .35, uc)), X, ciz=False)
        g.done()
        SK = M @ (c + Vector((0, IR['d'], 0)))
        moduller.tutucu('y_ir_alici_' + ad, 'yapistirma', 'ir_alici_' + ad, kb, (SK.x, o.s_of(SK), SK.z), tuple(e), 'notr silikon: kamera braketinin kolundaki sirta', 'tezgah')


def isi(coll, soket):
    """Motorun ve ESC'nin halkali NTC uclari."""
    # motor: arka kapagin ust vidasi (s 42,44'teki yuz). ESC: govdenin ustundeki sogutucu dibi
    for ad, p, n, yon, karsi in (('motor', Q(2.4, 42.45, 5.2), Y, Vector((.90, .24, .36)), 'motor_4074'),
                                 ('esc', Q(1.35, 22.6, 4.10), Z, Vector((0, 1, 0)), 'esc')):
        yon = yon.normalized()
        g = G("ntc_" + ad, coll)
        g.cyl(p + n * .05, .30, .10, 'silver', d=n, seg=16)                      # M3 halkali uc
        g.cyl(p + n * .19, .26, .18, 'steel', d=n, seg=12)
        g.box(p + n * .09 + yon * .45, (.24, .24, .16) if ad == 'motor' else (.24, .6, .16), 'silver')
        b = p + n * .13 + yon * .55
        g.rod(b, b + yon * .45, .13, 'w_black', seg=10)
        soket(g, 'ntc_' + ad, 'lehim', b + yon * .45, yon, n, ciz=False)
        g.done()
        q = p
        moduller.tutucu('v_ntc_' + ad, 'gecme', 'ntc_' + ad, karsi, (q.x, o.s_of(q), q.z), tuple(-n), 'M3 halkali uc, govdenin kendi vidasinin altina', 'tezgah')
