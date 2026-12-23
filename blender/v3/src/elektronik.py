# -*- coding: utf-8 -*-
"""
elektronik.py - 2_Elektronik (3. tur): ISKELETE ASILI kat (M-KAT) ve modullere giden kameralar / sarj portu.

M-KAT = kat levhasi (3 mm PETG tabla, iskelet kulaklarina alttan 6 x M3) + ANA KART (ESP32-S3 tasiyicisi, 120 x 90 mm)
+ YANINDA Pi 5 (arka dilde; yigin yok, sogutucu acik; ANA KART'a tek USB, 5 V ayri hazir dusurucuden) + GNSS modulu.
Opsiyon 'ses' aciksa ses modulu + hoparlor de uretilir (yuvalari her zaman var).
Yigin (z): levha 7.10-7.40 | Pi karti 7.80-7.96 | ANA KART 8.61-8.77. X0 (Mini-Fit BMI 2x12) ANA KART'in ALTINDA,
sasideki GUC KARTI'nin ustune kor gecer (kart arasi 15,5 mm); levhada GUC KARTI ve pil icin iki agiz var.
ANA KART fisleri kenarda YATIK (dik baslik + kablo donusu kaputa sigmiyor: bkz. mimari-tur3.md uygulama kararlari).
Kameralar (M-ON / M-ARKA) ve sarj portu (M-ARKA) burada cizilir, tasiyicilari isiklar.py / tasiyici.py'dedir.
"""
import math
from mathutils import Vector, Matrix
import ortak as o
from ortak import Q, X, Y, Z, G
import alt_taban
import demet
import moduller
import tasiyici
import tutucu as tt
from demet import soket

A = {}
PI_C = tt.PI_C
SPK_C = (-8.9, 25.6)                                           # opsiyon 'ses': 30 x 40 mm hoparlor yeri (sag dis serit)
SES_C = (-6.05, 42.1)                                          # opsiyon 'ses': MAX98357A modulu yeri
SES_V = [(SES_C[0] - .7, SES_C[1] - .65), (SES_C[0] + .7, SES_C[1] + .65)] + \
        [(SPK_C[0] + 1.75 * math.cos(math.radians(a_)), SPK_C[1] + 1.75 * math.sin(math.radians(a_))) for a_ in (45, 135, 225, 315)]
BUCK_C = (-8.9, 32.0)                                        # Pi 5 V dusurucu modulu (63 x 27 mm), uzun kenari s boyunca
GPS_C = (-.4, 19.3)                                            # GNSS modulu: on bantta, kaputun altinda, ustu acik
K_GPS_BOY = 4.0                                                # K_GPS: fis arkasindan fis arkasina duz boy (cm)
KGPS_X = -1.0                                                  # K_GPS hatti (GNSS soketi modulde 2,5 mm sagda): ANA_X7 govdesine yer acar
# X7 (kaput kablosu, yaricap 45 mm = 10 x cap): KAPUT_X7 kaputun ic yuzunde, mentese ekseninin 7,5 mm onunde ve eksene PARALEL (+x'e bakar):
# kaput acilinca fis yonu degismez, yalniz ~12 mm yukselir. Kablo eksen boyunca sola gider, tek 90 derece yayla one doner ve ESP modulu ile
# sol kiris arasindan ANA_X7'ye (kartin icinde, arkaya bakar) iner. U donusu yok (9 cm ister, sag yanda pil cikis hacmi var).
X7 = dict(x_kaput=-1.1, s_kaput=33.05, x_ana=6.45, s_ana=24.2)         # x_ana 6,45: kablo ESP soket sirasindan (x 5,85) 3,8 mm acikta yukselir; sol kenar kanal kapaginin altinda (x >= 7,2)
ESP_X = 4.6                                                    # ESP32-S3 modulu ekseni (X0'in iki M3 diregi arasinda)
REAR_S = 43.6                                                  # arka dilin bitisi (Pi burada)
ZP = tt.KAT_Z + .40 + .16                                       # Pi karti ust yuzu 7.96


def place(x, s, rz=0.0, z=o.DECK_Z):
    return Matrix.Translation(Q(x, s, z)) @ Matrix.Rotation(rz, 4, 'Z')


def board(g, w, l, color, h0=0.3, t=0.16):
    """PCB + 4 kose standoff'u; ust yuz z = h0 + t."""
    g.box((0, 0, h0 + t / 2), (w, l, t), color)
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = (sx * (w / 2 - .35), sy * (l / 2 - .35))
            g.cyl((p[0], p[1], h0 / 2), .25, h0, 'nylon', seg=6)
    return h0 + t


BUCK_V = ((-1.05, -2.85), (1.05, 1.6))     # Pi 5 V dusurucusunun iki vidasi (x, s kart merkezinden)
GPS_D = 1.2                                # GNSS karti kose deligi yari araligi
PI_DELIK = (-3.9, 1.9)


def pi5(coll, Mp, PIV):
    """Pi 5: yerel +y = USB/Ethernet kenari, -x = 40 pin GPIO. Katin arka dilinde, -90 derece donuk: USB sola (+x, kanala), USB-C one, GPIO arkaya."""
    g = G("pi5", coll, Mp @ Matrix.Translation((0, 0, tt.KAT_Z)))
    z = .4 + .16                                                          # kart ust yuzu; delikler gercek Pi 5 gibi: 58 x 49 mm, SD ucundan 3,5 mm (USB / Ethernet yuvalarinin ONUNDE)
    g.box((0, 0, .4 + .08), (5.6, 8.5, .16), 'pcb_green')
    for sx in (-1, 1):
        for y_ in PI_DELIK:
            g.cyl((sx * 2.45, y_, .2), .25, .4, 'nylon', seg=6)
    g.box((-2.45, -1.0, z + .13), (.5, 5.1, .26), 'chip')                 # 40 pin: iki deligin tam ortasinda (deliklere 3,6 mm)
    for i in range(20):
        for dx in (-.127, .127):
            g.box((-2.45 + dx, -3.41 + .254 * i, z + .4), (.064, .064, .5), 'gold')
    g.box((1.75, 3.35, z + .68), (1.6, 2.1, 1.35), 'silver')
    for i, x in enumerate((-0.2, -2.0)):
        g.box((x, 3.55, z + .8), (1.32, 1.75, 1.6), 'silver')
        for k, dz in enumerate((.42, 1.18)):
            g.box((x, 4.43, z + dz), (1.1, .02, .45), 'pcb_blue' if i == 0 else 'chip')
            A['pi_usb%d' % (i * 2 + k)] = g.w((x, 4.45, z + dz))
            soket(g, 'pi_usb%d' % (i * 2 + k), 'usb_a', (x, 4.45, z + dz), Y, Z, ciz=False)
    soket(g, 'pi_usbc', 'usb_c', (2.92, -3.1, z + .16), X, Z, ciz=False)
    g.box((2.55, -3.1, z + .16), (.75, .9, .32), 'silver')               # USB-C guc girisi (K_USBC)
    for y in (-1.75, -.4):
        g.box((2.55, y, z + .15), (.75, .65, .3), 'silver')
    g.box((0.35, -0.9, z + .28), (3.6, 4.4, .25), 'alu')                 # Active Cooler
    for i in range(9):
        g.box((0.35, -2.9 + .3 * i, z + .6), (3.5, .1, .4), 'alu')
    g.cyl((0.35, 0.3, z + .62), 1.35, .55, 'chip', seg=28)
    g.cyl((0.35, 0.3, z + .92), .5, .06, 'label_w', seg=16)
    for k in range(9):
        a = 2 * math.pi * k / 9
        g.box((0.35 + .9 * math.cos(a), 0.3 + .9 * math.sin(a), z + .91), (.7, .1, .03), 'plastic2',
              rot=Matrix.Rotation(a + .5, 3, 'Z'))
    g.box((-1.2, 1.6, z + .06), (1.0, 1.0, .12), 'chip')
    g.box((1.1, 2.1, z + .06), (.7, .7, .12), 'chip')
    g.box((0, -4.0, z - .16 - .1), (1.3, 1.2, .14), 'silver')            # microSD (altta)
    g.done()
    for i, pv in enumerate(PIV):
        tt.bagla(coll, 'v_pi_%d' % (i + 1), 'pi5', 'deck_plate', Vector((pv.x, pv.y, ZP)), -Z, 'M2.5x6', 'tezgah', t=.16)


def audio(coll):
    """Opsiyon 'ses': hazir MAX98357A modulu (19 x 18 mm) Pi'nin 40 pin kenarinda + 30 x 40 mm hoparlor (sag dis seritte, koni yukari).
    Yuvarlak Ø40 govde pil cikis yoluna 1 mm giriyordu; ayni dort inserte oturan 30 x 40 dikdortgen tip pil agzindan 5 mm uzak kalir."""
    KZ = tt.KAT_Z
    g = G("ses_modul", coll)
    mx_, ms_ = SES_C
    g.box(Q(mx_, ms_, KZ + .3 + .08), (1.9, 1.8, .16), 'pcb_blue')
    g.box(Q(mx_, ms_, KZ + .5), (.4, .4, .1), 'chip')
    soket(g, 'SES_K', 'xh6', Q(mx_ + .95, ms_, KZ + .46 + .3), X, Z)
    soket(g, 'SES_SPK', 'ph2', Q(mx_ - .95, ms_, KZ + .46 + .25), -X, Z)
    g.done()
    for i, (dx, ds) in enumerate(SES_V[:2]):
        tt.bagla(coll, 'v_ses_%d' % (i + 1), 'ses_modul', 'deck_plate', Q(dx, ds, KZ + .46), -Z, 'M2x6', 'tezgah', t=.46)
    g = G("speaker_5w", coll, place(*SPK_C))
    g.box((0, 0, .06), (3.0, 4.0, .12), 'chip')
    g.box((0, 0, .2), (2.6, 3.4, .16), 'cone')
    g.cyl((0, 0, .2), .7, .2, 'cone', seg=20, r2=.3)
    g.cyl((0, 0, .7), 1.1, .9, 'can', seg=24)
    soket(g, 'spk', 'lehim', (0, 1.9, .2), Y, Z, ciz=False)
    g.done()
    for i, (dx, ds) in enumerate(SES_V[2:]):
        tt.bagla(coll, 'v_hoparlor_%d' % (i + 1), 'speaker_5w', 'deck_plate', Q(dx, ds, KZ + .12), -Z, 'M2.5x6', 'tezgah', t=.12)


# Waveshare OV4689 USB Camera (A), uretici cizimi (cm): kart 25 x 25, delikler 21 x 21 O2, toplam boy 22,1; mercek ucundan kart on yuzune 16,0.
KAM = dict(w=2.5, delik=1.05, on=1.60, kart=.16, arka=2.21)


def camera(coll, name, win, key):
    """Kamera modulu. Yerel Y = 0 pencerenin dis yuzu, Y iceri. Kart karsisinda delikleri tutan braket tasiyici.py'de (kam_braket_*)."""
    M = tasiyici.kam_cerceve(win)
    u0 = win['mercek']
    g = G(name, coll, M)
    w, yk = KAM['w'], u0 + KAM['on']
    g.box((0, yk + KAM['kart'] / 2, 0), (w, KAM['kart'], w), 'pcb_black')
    g.box((0, u0 + (KAM['on'] + KAM['kart'] + KAM['arka']) / 2, 0), (w, KAM['arka'] - KAM['on'] - KAM['kart'], w), 'chip')      # arka kapak
    for sx in (-1, 1):
        for sz in (-1, 1):
            g.cyl((sx * KAM['delik'], yk - .07, sz * KAM['delik']), .2, .14, 'steel', d=Y, seg=12)                       # delik burclari
    g.box((0, yk - .185, 0), (1.53, .37, 1.53), 'chip')                    # mercek yuvasi
    for y0, y1, r in ((.41, .73, .56), (.73, 1.23, .62), (0, .41, .70)):  # M12 mercek
        g.cyl((0, u0 + (y0 + y1) / 2, 0), r, y1 - y0, 'chip', d=Y, seg=28)
    g.cyl((0, u0 - .004, 0), .28, .012, 'lens', d=Y, seg=20)
    # SH1.0 4 pin soket: kartin ON yuzunde, alt kenarda, asagi bakar (cizimdeki 'capture direction' yukari)
    p = Vector((0, yk - .15, -w / 2))
    A[key] = g.w(p)
    soket(g, key, 'sh4', p, -Z, Y)
    g.done()
    return M


# Adafruit 5470 (MG09xxF): 9 pin manyetik port, uretici cizimi (cm). z ler burun ucundan asagi.
PORT = dict(flans=(3.60, .80), govde=(3.40, .60), burun=(2.06, .30), z_govde=.10, z_flans=(.22, .32), z_alt=.58, pin=.15, adim=.22, n=9)
CERCEVE = (4.00, 1.20)                                          # isik cercevesinin disi: kapak agzi 43,8 x 13,6 mm


def stadyum(w, h, k=10):
    """w x h, uclari yarim daire cevre noktalari (x, s ofsetleri)."""
    r, a = h / 2, (w - h) / 2
    return [(a + r * math.cos(t), r * math.sin(t)) for t in (-math.pi / 2 + math.pi * i / k for i in range(k + 1))] + \
           [(-a + r * math.cos(t), r * math.sin(t)) for t in (math.pi / 2 + math.pi * i / k for i in range(k + 1))]


def charger(coll):
    """Sarj portu (M-ARKA): kuyruk rafindaki sarj kapaginin altinda yukari bakan 9 pinli manyetik port (36 x 8 mm) + cevresinde 8 piksellik
    opal isik cercevesi (40 x 12 mm). Port karti arka tasiyicinin iki rayina 2 x M2 ile vidali; X5 (Nano-Fit 1x8) kanaldan ANA KART'a gider."""
    cf = o.MECH['charge_flap']
    s0 = (cf['s'][0] + cf['s'][1]) / 2
    zt = o.hood_z(0, s0) - o.SKIN - .3                                   # burun ucu
    zk = zt - PORT['z_alt']                                              # port karti ust yuzu: govde karta oturur, pinler delikten lehimli

    def blok(g, wh, z0, z1, m):
        c = stadyum(*wh)
        g.loft([Q(x, s0 + y, z0) for x, y in c], [Q(x, s0 + y, z1) for x, y in c], m)
    g = G("charge_port", coll)
    blok(g, PORT['govde'], zk, zt - PORT['z_govde'], 'plastic')
    blok(g, PORT['flans'], zt - PORT['z_flans'][1], zt - PORT['z_flans'][0], 'plastic')
    blok(g, PORT['burun'], zt - PORT['z_govde'], zt, 'chip')
    for i in range(PORT['n']):
        x = (i - (PORT['n'] - 1) / 2) * PORT['adim']
        g.cyl(Q(x, s0, zt + .004), .075, .012, 'gold', seg=12)
        g.cyl(Q(x, s0, zk - PORT['pin'] / 2), .05, PORT['pin'], 'gold', seg=6)
    g.done()
    g = G("sarj_halka", coll)                                            # isik cercevesi: portun cevresinde 2 mm opal serit; LED'ler (2 x 2 mm) kartta, altinda
    di = stadyum(*CERCEVE)
    ic = stadyum(PORT['govde'][0] + .04, PORT['govde'][1] + .04)
    ic2 = stadyum(PORT['flans'][0] + .04, PORT['flans'][1] + .04)
    zu, zf, za = zt - PORT['z_flans'][0], zt - PORT['z_flans'][1] - .02, zk + .10
    for i in range(len(di)):
        j = (i + 1) % len(di)
        for k_, z0, z1 in ((ic, za, zf), (ic2, zf, zu)):
            q = [k_[i], k_[j], di[j], di[i]]
            g.loft([Q(x, s0 + y, z0) for x, y in q], [Q(x, s0 + y, z1) for x, y in q], 'opal')
    for x, y in [(sx * 1.0, sy * .46) for sy in (-1, 1) for sx in (-1, 0, 1)] + [(-1.86, 0), (1.86, 0)]:
        g.box(Q(x, s0 + y, zk + .04), (.2, .2, .08), 'led_green')
    g.done()
    g = G("port_karti", coll)
    k0, k1 = s0 - 1.62, s0 + .72
    g.box(Q(.325, (k0 + k1) / 2, zk - .08), (4.75, k1 - k0, .16), 'pcb_black')
    pr = Q(-.6, s0 - 1.45, zk)                                           # R_RING lehim pedleri: kartin on kenarinda
    g.box(pr + Z * .01, (.6, .2, .02), 'gold')
    # X5 soketi kartin ALTINDA yatik, sol kenarda +x'e bakar (ustte panel, altta kamera)
    soket(g, 'PORT_X5', 'nf8', Q(2.7, s0 - .8, zk - .16 - .31), X, Z)
    g.done()
    for i, (dx_, ds_) in enumerate(tt.PORT_VIDA):                           # ustten: bas kartin ust yuzunde, isik cercevesinin onunde
        tt.bagla(coll, 'v_port_%d' % (i + 1), 'port_karti', 'carrier_rear', Q(dx_, s0 + ds_, zk), -Z, 'M2x5', 'tezgah', t=.16)
    A['chg_port'] = [0.0, round(s0, 3), round(zt, 3)]
    A['port_karti'] = [round(s0, 3), round(zk, 3)]
    A['port_led'] = list(pr + Z * .02)


def build(coll):
    A.clear()
    SK = demet.yeni_kayit()
    moduller.sifirla()
    OPS = moduller.OPSIYON
    KZ = tt.KAT_Z
    F = 'petg_frame'
    # ---------------- kat levhasi: baski tabla; GUC KARTI ve pil icin agizlar ----------------
    g = G("deck_plate", coll)
    hx0, hx1 = tt.KAPAK_PIL['x']
    hs0, hs1 = tt.KAPAK_PIL['s']
    cx0, cx1 = tt.KAPAK_PIL['cep_x']
    gx0, gx1 = tt.GUC['x'][0] - .4, tt.GUC['x'][1] + .4
    gs0, gs1 = tt.GUC['s'][0] - .3, tt.KAPAK_PIL['cep_s'][1]
    HW = o.DECK_HW
    cs0 = tt.KAPAK_PIL['cep_s'][0]
    (yx0, yx1), (ys0, ys1) = tt.ON_YARIK['x'], tt.ON_YARIK['s']
    bant = [(17.6, hs0, [(-7.8, 7.8)]), (hs0, 20.0, [(hx1, 7.8)]), (20.0, ys0, [(-HW, hx0), (hx1, HW)]),
            (ys0, gs0, [(-HW, hx0), (hx1, yx0), (yx1, HW)]), (gs0, cs0, [(-HW, hx0), (hx1, gx0), (gx1, HW)]),
            (cs0, hs1, [(-HW, hx0), (gx1, HW)]), (hs1, gs1, [(-HW, cx0), (gx1, HW)]), (gs1, o.DECK_S[1], [(-HW, HW)]),
            (o.DECK_S[1], REAR_S, [(-o.DECK_REAR[1], o.DECK_REAR[1])])]
    def dar(s0, s1, xs, a_=21.2, b_=35.2, hw=HW - 1.0):                     # yan modul kablolari tabla kenarindan iner: tabla orada 7 mm dar
        out = []
        for p, q in ((s0, min(s1, a_)), (max(s0, a_), min(s1, b_)), (max(s0, b_), s1)):
            if q - p > 1e-6:
                ic = p >= a_ - 1e-6 and q <= b_ + 1e-6
                out.append((p, q, [(max(x0, -hw), min(x1, hw)) for x0, x1 in xs] if ic else xs))
        return out
    bant = [q for s0, s1, xs in bant for q in dar(s0, s1, xs)]
    ESC_Y = (5.7, 7.0)                                                   # ESC guc ucunun U donusu icin one acik yarik (govde kalkarken kablo yariktan cikar)
    bant = [(s0, s1, [iv for x0, x1 in xs for iv in ((x0, min(x1, ESC_Y[0])), (max(x0, ESC_Y[1]), x1)) if iv[1] - iv[0] > .05] if s1 <= ys0 + 1e-6 else xs)
            for s0, s1, xs in bant]
    for sg_ in (1, -1):                                                    # orta aski kulaginin pabucu (tabla orada dar)
        g.cyl(Q(sg_ * tt.KAT_ASKI[-1][0] if False else sg_ * 10.3, 30.6, KZ - .15), .55, .3, F, seg=10)
    for s0, s1, xs in bant:
        for x0, x1 in xs:
            g.box(Q((x0 + x1) / 2, (s0 + s1) / 2, KZ - .15), (x1 - x0, s1 - s0, .3), F)
    ANA = tt.ANA
    (ax0, ax1), (as0, as1), zt = ANA['x'], ANA['s'], ANA['z']
    za = zt - .16                                                          # ANA KART alt yuzu
    DIREK = list(tt.X0_DIREK) + [(ax0 + .4, 26.2), (ax1 - .3, as0 + .4), (ax0 + .4, 32.6), (ax1 - .4, 32.6)]      # sol arka direk ANA_X2 soketinin (s 33,25..34,2) onunde: tornavida sokete degmez
    for dx, ds in DIREK:
        if gx0 < dx < gx1 and gs0 < ds < gs1:                              # GUC KARTI agzinin ustune uzanan dil
            xa = gx0 if dx < tt.X0['x'] else gx1
            g.box(Q((xa + dx) / 2 + (.35 if dx > xa else -.35), ds, KZ - .15), (abs(dx - xa) + .7, 1.4, .3), F)
        g.cyl(Q(dx, ds, (KZ + za) / 2), .3, za - KZ, F, seg=6)
        g.cyl(Q(dx, ds, za - .25), .2, .5, 'brass', seg=8)
    Mp = place(PI_C[0], PI_C[1], -math.pi / 2, 0.0)
    PIV = [Mp @ Vector((sx * 2.45, y_, 0)) for sx, y_ in ((-1, PI_DELIK[0]), (1, PI_DELIK[0]), (-1, PI_DELIK[1]), (1, PI_DELIK[1]))]
    for p in PIV:                                                          # Pi ayaklari tablada (M2.5 insert)
        g.cyl(Vector((p.x, p.y, KZ + .2)), .28, .4, F, seg=6)
        g.cyl(Vector((p.x, p.y, KZ + .2)), .17, .42, 'brass', seg=8)
    for px, ps in tt.X0_PIM:                                               # kilavuz pim burclari (levhada, O5.4 delik)
        g.cyl(Q(px, ps, KZ + .15), .5, .3, F, seg=16)
        g.cyl(Q(px, ps, KZ + .15), .27, .32, 'chip', seg=12)
    g.cyl(Q(BUCK_C[0] + BUCK_V[1][0], BUCK_C[1] + BUCK_V[1][1], KZ + .15), .25, .3, F, seg=6)
    for (cx, cs, w, l) in ((BUCK_C[0], BUCK_C[1], 2.1, 5.7), (GPS_C[0], GPS_C[1], 2 * GPS_D, 2 * GPS_D)):       # modul ayaklari
        for sx in (-1, 1):
            for sy in (-1, 1):
                g.cyl(Q(cx + sx * w / 2, cs + sy * l / 2, KZ + .15), .25, .3, F, seg=6)
    for sx in (-1, 1):                                                     # GNSS aralayicilari (M2 disi-erkek pirinc, 20 mm): tabla ayagina vidali, kart ustune oturur
        for sy in (-1, 1):
            g.cyl(Q(GPS_C[0] + sx * GPS_D, GPS_C[1] + sy * GPS_D, (KZ + .3 + ANA['z'] - .16) / 2), .2, ANA['z'] - .16 - KZ - .3, 'brass', seg=6)
    for dx, ds in SES_V:                                                   # opsiyon yuvalari (ses modulu + hoparlor): insertler her zaman var
        g.cyl(Q(dx, ds, KZ - .12), .17, .26, 'brass', seg=8)
    g.done()
    for i, (x, s) in enumerate(tt.KAT_ASKI):
        tt.bagla(coll, 'v_kat_%d' % (i + 1), 'deck_plate', 'frame_kulak_kat', Q(x, s, KZ), Z, 'M3x8', 'tezgah', t=.3)
    pi5(coll, Mp, PIV)

    # ---------------- Pi 5 V dusurucusu (hazir modul, 63 x 27 x 12 mm) ----------------
    g = G("pi_5v", coll)
    bx, bs = BUCK_C
    zb = KZ + .3 + .16
    g.box(Q(bx, bs, zb - .08), (2.7, 6.3, .16), 'pcb_blue')
    g.box(Q(bx, bs + .4, zb + .45), (1.3, 1.3, .9), 'chip')                # bobin
    for ds in (-1.6, 2.0):
        g.cyl(Q(bx - .5, bs + ds, zb + .5), .4, 1.0, 'cap', seg=12)
    g.box(Q(bx + .6, bs - 1.2, zb + .1), (.9, 1.0, .2), 'chip')
    # giris: vidali klemens (on uc, sol kose): ANA KART'in sag kenarindan gelen kablo tek 90 derece donusle girer.
    # cikis: sol kenarda lehim pedi, Pi'nin USB-C fisiyle AYNI eksende (acili fis + 1 cm duz uc)
    soket(g, 'P5_IN', 'vida', Q(bx + .78, bs + 3.05, zb + .4), Y, Z)
    pu_ = demet._AKTIF[0].get('pi_usbc')
    soket(g, 'P5_OUT', 'vida', Q(bx - .78, bs + 3.05, zb + .4), Y, Z)          # cikis da vidali klemens (arka uc): K_USBC sokulebilir, Pi USB-C soketinin onu >= 20 mm bos
    g.done()
    for i, (dx_, ds_) in enumerate(BUCK_V):                               # 2. vida arka kosede degil (orada vidali klemens): bobin ile klemens arasinda
        tt.bagla(coll, 'v_pi5v_%d' % (i + 1), 'pi_5v', 'deck_plate', Q(bx + dx_, bs + ds_, zb), -Z, 'M2.5x6', 'tezgah', t=.16)
    # ---------------- GNSS modulu: 25 mm yama anten yukari, kaputun altinda acik yerde ----------------
    g = G("gnss_modul", coll)
    gx, gs = GPS_C
    zg = tt.ANA['z']                                                       # ANA KART ile AYNI yukseklikte (20 mm aralayici): K_GPS duz, anten daha acikta
    for sx in (-1, 1):
        for sy in (-1, 1):
            pass                                                           # 20 mm aralayicilar tablada (deck_plate): kart ustten 2 x M2 ile aralayiciya vidalanir
    g.box(Q(gx, gs, zg - .08), (2 * GPS_D + .6, 2 * GPS_D + .6, .16), 'pcb_black')                      # 32 x 32 mm: kose delikleri yama antenin (18 mm) tornavida payiyla disinda
    g.box(Q(gx, gs, zg + .2), (1.8, 1.8, .4), 'label_w')                   # seramik yama anten
    g.box(Q(gx, gs, zg + .41), (1.2, 1.2, .02), 'silver')
    soket(g, 'GPS_K', 'ph4', Q(KGPS_X, gs + 1.25, zg + demet.FIS['ph4']['sok'][2] / 2), Y, Z)      # arka kenarda, ANA KART'a bakar: K_GPS 4 cm DUZ hat (ANA_KGPS kartin icinde, kenardan 27 mm geride)
    g.done()
    for i, (sx, sy) in enumerate(((-1, -1), (1, 1))):
        tt.bagla(coll, 'v_gps_%d' % (i + 1), 'gnss_modul', 'deck_plate', Q(gx + sx * GPS_D, gs + sy * GPS_D, zg), -Z, 'M2x6', 'tezgah', t=.16, not_='ustten, aralayicinin ic disine')
    if OPS['ses']:
        audio(coll)

    # ---------------- ANA KART: ESP32-S3 tasiyicisi (120 x 90 mm), X0 altta ----------------
    g = G("ana_kart", coll)
    kp_ = [(px, ps) for px, ps in tt.X0_PIM if ax0 < px < ax1]             # kilavuz pim karttan gecer (O8)
    alt_taban.levha(g, alt_taban.dik(ax0, ax1, as0 - o.HL, as1 - o.HL), [alt_taban.daire(px, ps - o.HL, .4) for px, ps in kp_], za, zt, 'pcb_zone')
    x0c = Q(tt.X0['x'], tt.X0['s'], za)                                    # X0 erkek yarisi (kartin altinda, asagi bakar)
    he, L_, W_ = tt.X0['h_erkek'], tt.X0['L'], tt.X0['W']                    # tabani karta oturan, agzi asagi acik kutu: disi govde icine girer
    g.box(x0c - Z * .15, (W_, L_, .3), 'jst')
    for sg_ in (1, -1):
        g.box(x0c + X * sg_ * (W_ / 2 - .06) - Z * (.3 + he) / 2, (.12, L_, he - .3), 'jst')
        g.box(x0c + Y * sg_ * (L_ / 2 - .03) - Z * (.3 + he) / 2, (W_, .06, he - .3), 'jst')
    for i in range(12):
        for dx in (-.21, .21):
            g.box(x0c + X * dx + Y * (-2.31 + .42 * i) - Z * (.3 + tt.X0['pim']) / 2, (.1, .1, tt.X0['pim'] - .3), 'gold')

    def chip(x, s, w, l, h, m='chip', z0=0.0):
        g.box(Q(x, s, zt + z0 + h / 2), (w, l, h), m)
    ex, es0, es1 = ESP_X, as1 - 6.9, as1                                   # hazir ESP32-S3 modulu (69 x 25 mm) sokette; USB arka kenara bakar
    for dx in (-1.1, 1.1):
        chip(ex + dx, (es0 + es1) / 2, .25, 5.6, .45)
    chip(ex, (es0 + es1) / 2, 2.5, 6.9, .16, 'pcb_black', .45)
    chip(ex, es0 + 1.3, 1.8, 2.0, .32, 'silver', .61)
    chip(ex, es1 - .37, .9, .74, .32, 'silver', .61)                      # USB-C soketi
    soket(g, 'ANA_USB', 'usb_c', Q(ex, es1, zt + .77), Y, Z, ciz=False)
    chip(5.0, 24.9, 1.2, 1.2, .6)                                          # ((6.6, 24.6)'daydi: ANA_X7 soketi, fisi ve duz kuyrugu x 5,75..7,15, s 23,3..26,3)
    chip(3.9, 25.9, 1.0, 1.0, .5)                                          # 5 V bobinleri
    for x_ in (-.7, .1):                                                   # (s 24.6'daydi: ANA_X7 fisinin ve kuyrugunun onu bos kalsin)
        g.cyl(Q(x_, 27.2, zt + .4), .32, .8, 'cap', seg=12)
    chip(ax0 + 1.1, 31.9, .45, .45, .1)                                    # IMU: kose vidasinin hemen yaninda
    chip(.9, 26.8, .5, .4, .18)                                            # CAN alici-verici
    for i in range(5):
        chip(-.6 + 1.2 * i, 28.6 - (0 if i < 3 else 2.2), .9, .35, .24, 'fuse')       # dal sigortalari
    # ANA_KGPS kart kenarinda degil, on kenardan 27 mm iceride: GNSS modulu on bantta kalir, K_GPS 4 cm duz (bukulmesiz) olur
    soket(g, 'ANA_KGPS', 'ph4', Q(KGPS_X, GPS_C[1] + 1.25 + K_GPS_BOY + 2 * demet.FIS['ph4']['L'], zt + demet.FIS['ph4']['sok'][2] / 2), -Y, Z)
    FR = (('ANA_X3R', 'nf8e', 1.2), ('ANA_X6', 'nf7', 2.9), ('ANA_X3L', 'nf8d', 4.5), ('ANA_X1', 'mf8', 5.95))
    for nm, tip, x in FR:                                                  # ANA_X6 kartin icinde (on kenardan 17 mm geride): HAVA_X6 perdeden arkaya bakar, iki duz kuyruk arasinda tek S (R 16 mm) icin 3,2 cm gerekir
        soket(g, nm, tip, Q(x, as0 + (1.7 if nm == 'ANA_X6' else 0), zt + demet.FIS[tip]['sok'][2] / 2), -Y, Z)
    # ANA_KPI arka kenarda (sag kenarda fis govdesi pil cikis hacmine 2,5 mm giriyordu); ANA_X7 12,5 mm sola kaydi
    # ANA_X7 kartin ICINDE, ESP modulunun sol on kosesinde, arkaya bakar (bkz. X7)
    soket(g, 'ANA_X7', 'nf5', Q(X7['x_ana'], X7['s_ana'], zt + demet.FIS['nf5']['sok'][2] / 2), Y, Z)
    RR = (('ANA_KPI', 'vh2', -.95), ('ANA_X5', 'nf8', 2.1), ('ANA_X2', 'mf8', 6.55))
    for nm, tip, x in RR:                                                  # ANA_X5 kart kenarindan 8 mm iceride: duz kuyrugu + yayi Pi'nin onunde biter (kart Pi sogutucusunun altina indi)
        soket(g, nm, tip, Q(x, as1 - (.8 if nm == 'ANA_X5' else 0), zt + demet.FIS[tip]['sok'][2] / 2), Y, Z)
    if OPS['su']:
        for nm, x in (('ANA_X8L', .6), ('ANA_X8R', 1.6)):                      # ESP modulunun solunda, one bakar (kart kenarindaki eski yerleri K_GPS ve X7 fislerine giriyordu)
            soket(g, nm, 'nf2', Q(x, 31.4, zt + .3), -Y, Z)
    if OPS['kapak_algi']:
        chip(4.0, as0 + .5, .3, .3, .12)
        chip(4.0, as1 - 7.3, .3, .3, .12)                                  # Hall anahtarlari: kaput / guverte kapali algisi
    g.done()
    for i, (dx, ds) in enumerate(DIREK):
        tt.bagla(coll, 'v_ana_%d' % (i + 1), 'ana_kart', 'deck_plate', Q(dx, ds, zt), -Z, 'M3x6', 'tezgah', t=.16)
    moduller.fis('X0', ('guc_karti', (tt.X0['x'], tt.X0['s'], tt.GUC['z'] + tt.X0['h_disi']), (0, 0, 1)), ('ana_kart', (tt.X0['x'], tt.X0['s'], tt.GUC['z'] + tt.X0['h_disi']), (0, 0, -1)),
                 'minifit_bmi', 24, 'arac', sinif='saha', not_='kor gecme, kablosuz')
    A['kat'] = dict(ana=dict(x=[ax0, ax1], s=[as0, as1], z=zt), pi=list(PI_C), pi_5v=list(BUCK_C), gps=list(GPS_C), ses_yuva=[list(v) for v in SES_V])

    # ---------------- kameralar (M-ON / M-ARKA) + sarj portu (M-ARKA) ----------------
    wins = o.windows()
    camera(coll, "camera_front", wins['cam_glass_front'], 'cam_front_usb')
    camera(coll, "camera_rear", wins['cam_glass_rear'], 'cam_rear_usb')
    charger(coll)
    A['spk'] = Q(SPK_C[0], SPK_C[1], KZ)
    bant = bant[:]
    A['deck_area_cm2'] = round(sum((x1 - x0) * (s1 - s0) for s0, s1, xs in bant for x0, x1 in xs), 1)
    A['soketler'] = SK
    A['baglanti'] = moduller.kayit()
    o.anchors_save('elektronik', A)
