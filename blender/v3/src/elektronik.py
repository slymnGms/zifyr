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
import algilayici
import ana_pcb
import kart_pcb
import tutucu as tt
from demet import soket
import kablo_duzeni as kd

A = {}
PI_C = tt.PI_C
# Bos modul yeri (sag dis serit, eski 5 V modulunun yeri): 19 x 25 mm izgarada M2,5 insert, 2 x 4. Sagini yan kartin yatik fisleri, ustunu on kamera kablosu sinirlar. Serbest kutu ve kurallar: elektrik/kartlar.md "Boş modül yeri".
YEDEK_X, YEDEK_S = (-9.65, -7.75), (21.85, 24.35, 26.85, 29.35)
YEDEK_KUTU = dict(x=(-9.95, -7.45), s=(21.6, 30.0), z=(tt.KAT_Z, 8.8))
EK_C, EK_V = (-8.95, 24.35), [(-9.75, 22.95), (-8.15, 25.75)]       # MODUL taban karti (22 x 34 mm, 28 x 16 capraz iki M2): bos modul yerinin ON yarisina, M2,5 delik siralarinin arasina oturur
SPK_C, SPK_D, SPK_H = (-8.9, 33.12), (1.2, 1.7), 1.1             # opsiyon 'ses': 30 x 40 mm hoparlor bos modul yerinin ARKASINDA (o yer bos kalir), izgaranin altinda; vida araligi 24 x 34 mm (T), miknatis icin 11 mm dikme
SES_C = (-6.6, 41.2)                                           # opsiyon 'ses': MAX98357A modulu yeri (Pi'nin sag yani)
SES_V = [(SES_C[0] - .7, SES_C[1] - .65), (SES_C[0] + .7, SES_C[1] + .65)] + \
        [(SPK_C[0] + sx * SPK_D[0], SPK_C[1] + sy * SPK_D[1]) for sy in (-1, 1) for sx in (-1, 1)]      # hepsi M2 insert
KAMK = dict(x0=-10.3, s0=36.25, z=tt.KAT_Z + .7)                 # kamera karti (53 x 29 mm): Pi'nin sag onunde, pil fisi cebinin disinda, 7 mm ara parcada; kart ekseni u = x, v = s
KAMK_V = [(KAMK['x0'] + u / 10, KAMK['s0'] + v / 10) for u, v in kart_pcb.Kart('KAMERA').vida]
BUCK_C = (-8.9, 32.0)                                        # yalniz eski kurulum (BAT_YAPI=eski): Pi 5 V dusurucu modulu (63 x 27 mm), uzun kenari s boyunca
GPS_C = (-.4, 19.3)                                            # GNSS modulu: on bantta, kaputun altinda, ustu acik
K_GPS_BOY = 3.9                                                # K_GPS: fis arkasindan fis arkasina duz boy (cm)
KGPS_X = -1.5 + ana_pcb.agiz('K_GPS')[0] / 10                                                  # K_GPS hatti (GNSS soketi modulde 2,5 mm sagda): ANA_X7 govdesine yer acar
# X7 (kaput kablosu, mentesede yaricap 45 mm = 10 x cap): klipsi kaputun ic yuzunde, mentese ekseninin 7,5 mm onunde; kablo orada eksene PARALEL:
# kaput acilinca yonu degismez, yalniz ~12 mm yukselir. Kablo eksen boyunca sola gider, tek 90 derece yayla one doner ve ESP modulu ile
# sol kiris arasindan ANA_X7'ye (kartin icinde, arkaya bakar) iner. U donusu yok (9 cm ister, sag yanda pil cikis hacmi var).
ANA_AGIZ = {k: (tt.ANA['x'][0] + q[0] / 10, tt.ANA['s'][0] + q[1] / 10) for k, q in ((k, ana_pcb.agiz(r)) for k, r in ana_pcb.FIS.items())}      # {soket: (x, s)}: cizilmis kart (elektrik/ana/kicad/yerles.json)
ESP = ana_pcb.esp()
X7 = dict(x_klips=.55, s_kaput=33.05, x_ana=ANA_AGIZ['ANA_X7'][0], s_ana=ANA_AGIZ['ANA_X7'][1])         # x_ana 6,45: kablo ESP soket sirasindan (x 5,85) 3,8 mm acikta yukselir; sol kenar kanal kapaginin altinda (x >= 7,2)
ESP_X = tt.ANA['x'][0] + ESP['u'] / 10                                                    # ESP32-S3 modulu ekseni (X0'in iki M3 diregi arasinda)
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
            q_ = Mp @ Vector((sx * 2.45, y_, 0))
            if q_.x < 0 and o.s_of(q_) > 41:                              # alcak direge 2 mm M2,5 naylon pul (Pi'nin altina yapisik gelir)
                g.cyl((sx * 2.45, y_, .3), .25, .2, 'nylon', seg=12)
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
    soket(g, 'pi_eth', 'rj45', (1.75, 4.40, z + .68), Y, Z, ciz=False)
    g.box((2.55, -3.1, z + .16), (.75, .9, .32), 'silver')               # USB-C guc girisi (K_USBC)
    for y in (-1.75, -.4):
        g.box((2.55, y, z + .15), (.75, .65, .3), 'silver')
    g.box((0.35, -1.25, z + .28), (3.6, 3.7, .25), 'alu')                # Active Cooler: CAM/DISP yuvalarinin (yerel x 1,4-2,5; y 0,6'dan sonra) onunde biter, serit kablo oraya girer
    g.box((-.12, .95, z + .28), (2.66, .7, .25), 'alu')
    for i in range(9):
        g.box((0.35, -2.9 + .3 * i, z + .6), (3.5, .1, .4), 'alu')
    g.cyl((0.35, 0.0, z + .62), 1.28, .55, 'chip', seg=28)
    g.cyl((0.35, 0.0, z + .92), .5, .06, 'label_w', seg=16)
    for k in range(9):
        a = 2 * math.pi * k / 9
        g.box((0.35 + .85 * math.cos(a), .85 * math.sin(a), z + .91), (.7, .1, .03), 'plastic2',
              rot=Matrix.Rotation(a + .5, 3, 'Z'))
    g.box((-1.2, 1.6, z + .06), (1.0, 1.0, .12), 'chip')
    g.box((1.1, 2.1, z + .06), (.7, .7, .12), 'chip')
    g.box((0, -4.0, z - .16 - .1), (1.3, 1.2, .14), 'silver')            # microSD (altta)
    g.done()
    for i, pv in enumerate(PIV):
        tt.bagla(coll, 'v_pi_%d' % (i + 1), 'pi5', 'deck_plate', Vector((pv.x, pv.y, ZP)), -Z, 'M2.5x6', 'tezgah', t=.16)


def pi_5v(coll):
    """Pi 5 V dusurucusu: hazir modul, 63 x 27 x 12 mm."""
    KZ = tt.KAT_Z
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


def pi_serit(coll, Mp):
    """Pi seridi (elektrik/pi-seridi-sema.md): L bicimli kart Pi'nin 40'li ucunun 16 mm ustunde. Yeri ve govdeleri cizilmis karttan (serit_pcb)."""
    import serit_pcb as sp
    z0 = .4 + .16 + sp.ARA / 10                                            # Pi karti ust yuzu + 16 mm
    zt = z0 + sp.KART / 10
    g = G("pi_serit", coll, Mp @ Matrix.Translation((0, 0, tt.KAT_Z)))
    def kutu(x0, y0, x1, y1, za, zb, m):
        (ax, ay), (bx, by) = sp.yerel(x0, y0), sp.yerel(x1, y1)
        g.box(((ax + bx) / 2, (ay + by) / 2, (za + zb) / 2), (abs(bx - ax), abs(by - ay), zb - za), m)
    for q in sp.dis():
        kutu(*q, z0, zt, 'pcb_green')
    for r, x0, x1, y0, y1, h in sp.parcalar():
        if r != 'K_BEYIN':
            kutu(x0, y0, x1, y1, zt, zt + h / 10, 'chip')
        if r == 'J_PI':
            kutu(x0, y0, x1, y1, .4 + .16 + .26, z0, 'chip')                 # soket govdesi Pi basligina iner
        elif r == 'K_BEYIN':
            kutu(x0, y0, x1, y0 + 4.5, z0 - sp.KUYRUK / 10, z0, 'gold')      # alttan cikan lehim uclari
    for x, y_ in sp.VIDA:
        lx, ly = sp.yerel(x, y_)
        g.cyl((lx, ly, (z0 + .56) / 2), .25, z0 - .56, 'nylon', seg=6)       # 16 mm ara parca, Pi'nin arka iki vidasinin yerine
        g.cyl((lx, ly, zt + .1), .225, .2, 'silver', seg=12)      # M2,5 vida basi
    ax, ay = sp.yerel(*sp.AGIZ)
    soket(g, 'SERIT_K', 'nf6d', (ax, ay, zt + demet.FIS['nf6d']['sok'][2] / 2), X, Z)
    soket(g, 'PI40', 'lehim', (-2.58, -3.2, zt + .2), Vector((0, -.78, .63)), X, ciz=False)      # ses telleri: basligin seritten 2 mm cikan uclari (dis sira 2, 6, 12, 38, 40; ic sira 35)
    W = Mp @ Matrix.Translation((0, 0, tt.KAT_Z))
    g.done()
    def tut(id_, karsi, p, not_):
        q = W @ Vector(p)
        moduller.tutucu(id_, 'gecme', 'pi_serit', karsi, (q.x, o.s_of(q), q.z), (0, 0, -1), not_, 'tezgah')
    tut('g_serit_soket', 'pi5', (-2.45, -1.0, .4 + .16 + .26), '2 x 20 soket: Pi basligina ustten bastirilir')
    for i, (x, y_) in enumerate(sp.VIDA):
        lx, ly = sp.yerel(x, y_)
        tut('g_serit_ayak_%d' % (i + 1), 'vida_pi_%d' % (1 if abs(ly - PI_DELIK[0]) < abs(ly - PI_DELIK[1]) else 3), (lx, ly, .6), 'M2,5 x 16 mm ara parca, ustten M2,5 vida')


def kamera_karti(coll):
    """Kamera karti (elektrik/kamera-karti-sema.md): dort USB kamera + Pi'ye iki USB. Yeri ve govdeleri cizilmis karttan (kart_pcb)."""
    k = kart_pcb.Kart('KAMERA')
    g = G("kamera_karti", coll, Matrix.Translation(Q(KAMK['x0'], KAMK['s0'], KAMK['z'] + .16)))
    yer = lambda u, v: (u / 10, v / 10)
    alt_taban.levha(g, alt_taban.dik(0, k.en / 10, 0, k.boy / 10), [alt_taban.daire(u / 10, v / 10, .11) for u, v in k.vida], -.16, 0, 'pcb_black')
    kart_pcb.ciz(g, k, yer, soket, X, Y, Z)
    for u, v in k.vida:
        g.cyl((u / 10, v / 10, -.16 - .35), .2, .7, 'brass', seg=6)          # M2 x 7 disi-erkek ara parca
    g.done()
    for i, (x_, s_) in enumerate(KAMK_V):
        if i == 0:                                                      # J_PI govdesi 2,3 mm yanda: tornavida girmez. Bassiz vida ara parcadan 1,5 mm cikar, karti yanal tutar ve fis takilirken alttan destekler; yukari cekisi oteki uc vida tasir
            moduller.tutucu('g_kamk_1', 'gecme', 'kamera_karti', 'deck_plate', (x_, s_, KAMK['z'] + .16), (0, 0, 1), 'M2x6 bassiz vida (setskur) ara parcada: kart deligi ustune oturur', 'tezgah')
            continue
        tt.bagla(coll, 'v_kamk_%d' % (i + 1), 'kamera_karti', 'deck_plate', Q(x_, s_, KAMK['z'] + .16), -Z, 'M2x4', 'tezgah', t=.16, not_='ara parcanin ic disine; ara parca levhadaki M2 inserte',
                 arayuz=[round(x_, 3), round(s_, 3), tt.KAT_Z])
    A['kamera_karti'] = dict(x0=KAMK['x0'], s0=KAMK['s0'], z=round(KAMK['z'] + .16, 3))


def ek_modul(coll):
    """Yalniz yer denemesi (BAT_OPSIYON=...,ek_modul): ek algilayicinin taban karti (34 x 22 mm, elektrik/modul/kicad/modul.kicad_pcb) bos modul yerinde, 5 mm ara parcada. Iki M2 inserti her zaman var."""
    KZ = tt.KAT_Z
    zu = KZ + .5 + .16
    yer = lambda kx, ky, z: Q(EK_C[0] - 1.1 + ky / 10, EK_C[1] - 1.7 + kx / 10, z)          # KiCad x -> arkaya, y -> sola
    g = G("ek_modul", coll)
    g.box(Q(EK_C[0], EK_C[1], zu - .08), (2.2, 3.4, .16), 'pcb_green')
    for dx, ds in EK_V:
        g.cyl(Q(dx, ds, KZ + .25), .22, .5, 'nylon', seg=6)
    g.box(yer(15.4, 13.3, zu + .09), (.6, .5, .18), 'chip')
    soket(g, 'EK_J', 'nf8d', yer(16.5, 5.3, zu + 1.0), Z, X, govde=(1.094, 1.0, .884))       # J_EK: Nano-Fit 2x4, dik
    g.done()
    for i, (dx, ds) in enumerate(EK_V):
        tt.bagla(coll, 'v_ek_%d' % (i + 1), 'ek_modul', 'deck_plate', Q(dx, ds, KZ), -Z, 'M2x8', 'tezgah', t=.66)


def audio(coll):
    """Opsiyon 'ses': hazir MAX98357A modulu (19 x 18 mm) Pi'nin sag yaninda + 30 x 40 mm hoparlor (sag dis seritte, koni yukari, 4 x M2 dikmede).
    Hoparlor bos modul yerinin (YEDEK_KUTU) arkasinda: ikisi birlikte durabilir."""
    KZ = tt.KAT_Z
    g = G("ses_modul", coll)
    mx_, ms_ = SES_C
    g.box(Q(mx_, ms_, KZ + .3 + .08), (1.9, 1.8, .16), 'pcb_blue')
    g.box(Q(mx_, ms_, KZ + .5), (.4, .4, .1), 'chip')
    for dx, ds in SES_V[:2]:
        g.cyl(Q(dx, ds, KZ + .15), .22, .3, 'nylon', seg=6)
    soket(g, 'SES_K', 'lehim', Q(mx_, ms_ + .75, KZ + .46), Vector((0, .8, .6)), X, ciz=False)      # teller module lehimli; kilitli fis kablonun ortasinda (kablolar.ARA_FIS)
    soket(g, 'SES_SPK', 'lehim', Q(mx_ - .5, ms_ - .75, KZ + .46), Vector((0, -1, 0)), X, ciz=False)
    g.done()
    for i, (dx, ds) in enumerate(SES_V[:2]):
        tt.bagla(coll, 'v_ses_%d' % (i + 1), 'ses_modul', 'deck_plate', Q(dx, ds, KZ + .46), -Z, 'M2x6', 'tezgah', t=.46)
    g = G("speaker_5w", coll, place(*SPK_C))
    h = SPK_H
    g.box((0, 0, h + .06), (3.0, 4.0, .12), 'chip')
    g.box((0, 0, h + .15), (1.9, 3.0, .10), 'cone')                         # koni yukari: kaputtaki izgaraya
    g.cyl((0, 0, h + .20), .45, .12, 'cone', seg=20, r2=.3)
    g.cyl((0, 0, h - .45), 1.0, .9, 'can', seg=24)                          # miknatis asagida, levhaya 2 mm
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.cyl((sx * SPK_D[0], sy * SPK_D[1], h / 2), .2, h, 'brass', seg=6)
    soket(g, 'spk', 'lehim', (.4, 1.96, h - .03), Vector((0, .6, -.8)), X, ciz=False)      # teller asagi kivrilip kamera kartinin altina girer
    g.done()
    for i, (dx, ds) in enumerate(SES_V[2:]):
        tt.bagla(coll, 'v_hoparlor_%d' % (i + 1), 'speaker_5w', 'deck_plate', Q(dx, ds, KZ + SPK_H + .12), -Z, 'M2x4', 'tezgah', t=.12, not_='dikmenin ic disine; dikme (M2 x 11 disi-erkek) levhadaki inserte', arayuz=[round(dx, 3), round(ds, 3), KZ])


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
    g.box(Q(.55, (k0 + k1) / 2, zk - .08), (5.2, k1 - k0, .16), 'pcb_black')      # 52 x 23,4 mm (elektrik/modul/kicad/port.kicad_pcb)
    pr = Q(-.6, s0 - 1.45, zk)                                           # R_HALKA lehim pedleri (stop bandindan gelen kuyruk): kartin on kenarinda
    g.box(pr + Z * .01, (.6, .2, .02), 'gold')
    # X5 soketi kartin ALTINDA yatik, sol kenarda +x'e bakar (ustte panel, altta kamera)
    soket(g, 'PORT_X5', 'nf8', Q(3.15, s0 - .45, zk - .16 - .31), X, Z, govde=(2.15, 1.18))      # 105313-1208: govde 21,5 x 11,8 mm
    g.done()
    for i, (dx_, ds_) in enumerate(tt.PORT_VIDA):                           # ustten: bas kartin ust yuzunde, isik cercevesinin onunde
        tt.bagla(coll, 'v_port_%d' % (i + 1), 'port_karti', 'carrier_rear', Q(dx_, s0 + ds_, zk), -Z, 'M2x5', 'tezgah', t=.16)
    A['chg_port'] = [0.0, round(s0, 3), round(zt, 3)]
    A['port_karti'] = [round(s0, 3), round(zk, 3)]
    A['port_led'] = list(pr + Z * .02)


# kat levhasinin kaburgalari: ((x0, s0), (x1, s1), en, yukseklik, yuz: 1 ust / -1 alt). Yarimada (pil agzi ile GUC KARTI agzi arasi) ve X0 dilleri.
# Hepsi USTTE: levha duz yuzuyle tablaya basilir, destek istemez.
KABURGA = [((-.2, 17.8), (-.2, 33.0), .5, .9, 1), ((-1.25, 17.8), (-1.25, 33.0), .4, .9, 1), ((9.1, 21.4), (9.1, 34.9), .5, .9, 1)] + \
          [((a_, s_), (b_, s_), .3, .9, 1) for s_ in (30.47, 31.57) for a_, b_ in ((-.2, 2.2), (7.2, 9.35))]      # sokum iticilerinden once biter


def sokum(coll, zt):
    """X0 sokum kolu (PETG baski): U kol ESP32 modulunun iki yanindan gelir, tutamagi modulun onunde.
    Tutamak yukari cekilince kolun arka burunlari iki iticiyi GUC KARTI'na bastirir; yataklar ANA KART'i X0'in iki yanindan kaldirir.
    Takarken ayni yataklara bastirilir. Modul iki kolun arasindan yukari cikar."""
    S = tt.SOKUM
    ps, pz = S['pivot']
    th = math.radians(S['aci'])
    F, K, TT = 'petg_frame', 'kap_gri', 'kap_kirmizi'                          # kol koyu, yalniz tutamak kirmizi: govdesi kirmizi mantar olan acil durdurmaya benzemesin (kaplama.md)
    YZ = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))      # (y, z, x) duzleminde levha: delikli yanak / gobek
    y_, R, bore = ps - o.HL, S['gobek_r'], S['mil_r'] + .012
    zust = max(z[1] for z in S['kol_z'].values())

    def kutu(g, x, s, z, m):
        g.box(Q(sum(x) / 2, sum(s) / 2, sum(z) / 2), (x[1] - x[0], s[1] - s[0], z[1] - z[0]), m)

    for i, h in enumerate('LR'):
        xi, ay, ya, go, ko, kz = [S[k][h] for k in ('itici', 'ayak', 'yanak', 'gobek', 'kol', 'kol_z')]
        g = G("sokum_yatak_" + h, coll)
        kutu(g, ay, (30.0, 30.9), (zt, zt + .4), F)                                                       # ayak: ANA KART'in ustunde, yanagin altinda
        kutu(g, ya, (30.85, 31.6), (zt, zt + .4), F)                                                      # M3 vidanin altinda
        kutu(g, ko, (29.35, 30.05), (zt, kz[0] - .02), F)                                                 # yatan kolun dayamasi
        if h == 'R':                                                                                      # citcit: kolu yatik tutar (1,4 mm yay, 0,6 mm tirnak: yayda ~14 MPa); kol kalkarken tirnaga surtunur, tam kalkinca birakir
            kutu(g, (2.49, ko[0] + .02), (29.35, 29.95), (zt, 9.4), F)
            kutu(g, (2.49, 2.63), (29.35, 29.65), (9.38, kz[1] + .16), F)
            kutu(g, (2.49, 2.74), (29.35, 29.65), (kz[1] + .02, kz[1] + .16), F)
        M0, g.M = g.M, YZ
        alt_taban.levha(g, [(y_ - .35, zt + .38), (y_ + .35, zt + .38), (y_ + .35, pz + .15), (y_ + .15, pz + .33), (y_ - .15, pz + .33), (y_ - .35, pz + .15)], [alt_taban.daire(y_, pz, S['mil_r'] + .005, 12)], *ya, F)
        g.M = M0
        g.done()
        vx, vs = tt.X0_DIREK[1 - i]
        tt.bagla(coll, 'v_sokum_%d' % (i + 1), 'sokum_yatak_' + h, 'deck_plate', Q(vx, vs, zt), -Z, 'M3x10', 'tezgah', t=.4, not_='ANA KART arada')
        g = G("sokum_itici_" + h, coll)                                                                   # O5 mm itici + baslik; kilavuzu ANA KART'in ve kat levhasinin deligi
        zb = pz + S['a'] * math.sin(th) - S['burun'] - .02
        g.cyl(Q(xi, S['itici_s'], (S['uc'] + zb - .1) / 2), S['itici_r'], zb - .1 - S['uc'], 'nylon', seg=20)
        g.box(Q(xi, S['itici_s'] + .005, zb - .1), (.52, .75, .2), 'nylon')
        g.done()
        moduller.tutucu('g_sokum_itici_' + h, 'gecme', 'sokum_itici_' + h, 'ana_kart', (xi, S['itici_s'], zt - .08), (0, 0, -1), 'O5 mm itici, serbest kayar', 'tezgah')
        g = G("sokum_mil_" + h, coll)
        g.rod(Q(min(ya[0], go[0]), ps, pz), Q(max(ya[1], go[1]), ps, pz), S['mil_r'], 'steel', seg=12)
        g.done()
        moduller.tutucu('g_sokum_mil_' + h, 'gecme', 'sokum_mil_' + h, 'sokum_yatak_' + h, (sum(ya) / 2, ps, pz + S['mil_r']), (-1 if h == 'L' else 1, 0, 0), 'O4 x 12 mm celik mil', 'tezgah')
    g = G("sokum_kolu", coll)
    t0, t1 = S['tutamak']
    kR = S['kol_z']['R']
    for h in 'LR':
        go, ko, kz, xm = S['gobek'][h], S['kol'][h], S['kol_z'][h], sum(S['gobek'][h]) / 2
        M0, g.M = g.M, YZ
        alt_taban.levha(g, alt_taban.daire(y_, pz, R, 24), [alt_taban.daire(y_, pz, bore, 12)], *go, K)
        g.M = M0
        yon = Vector((0, math.cos(th), math.sin(th)))
        p1 = Q(xm, ps, pz) + yon * S['a']
        g.bar(Q(xm, ps, pz) + yon * .23, p1, go[1] - go[0], .6, K)
        g.cyl(p1, S['burun'], go[1] - go[0], K, d=X, seg=20)
        so, zo = S['x7_oyuk'] if h == 'L' else (t0, kz[0])
        kutu(g, ko, (so, ps - .23), kz, K)
        if h == 'L':                                                                                      # X7 fisinin ustu: moment tutamakta sifir, burada kesit dusuk kalabilir
            kutu(g, ko, (t0, so + .02), (zo, kz[1]), K)
        if kz[1] > pz + R:                                                                                # sag: kol gobegin ustunden gecer
            kutu(g, ko, (ps - .35, ps + .23), (pz + bore, kz[1]), K)
        else:                                                                                             # sol: alcak kol, tutamaga kose dolgusuyla baglanir
            kutu(g, ko, (t0, t1 + .6), (kz[1] - .02, zust), K)
        moduller.tutucu('m_sokum_' + h, 'mentese', 'sokum_kolu', 'sokum_yatak_' + h, ((go[1] + S['yanak'][h][0]) / 2 if h == 'L' else (go[0] + S['yanak'][h][1]) / 2, ps, pz + .25), (1, 0, 0), 'O4 mil', 'tezgah')
    kutu(g, (S['kol']['R'][0], S['kol']['L'][1]), (t0, t1), kR, TT)
    g.bar(Q(4.60, t0 + .25, kR[0] + .40), Q(4.60, t0 - .8, kR[0] + 1.0), 1.8, .3, TT)                        # parmak dili: altina girilir, yukari cekilir
    g.done()
    moduller.tutucu('g_sokum_citcit', 'gecme', 'sokum_kolu', 'sokum_yatak_R', (2.71, 29.5, kR[1] + .01), (0, 0, -1), 'citcit: kolu yatik tutar', 'arac')
    A['sokum'] = dict(pivot=[ps, pz], itici=S['itici'], itici_s=S['itici_s'])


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
            (cs0, hs1, [(-HW, hx0), (gx1, HW)]), (hs1, gs1, [(-HW, cx0), (gx1, HW)]), (gs1, gs1 + .25, [(-HW, 3.15), (gx1, HW)]), (gs1 + .25, o.DECK_S[1], [(-HW, HW)]),      # 2,5 mm'lik cep: F0 kapaginin arka duvari (kaplama.py)
           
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
    import tasiyici
    if tasiyici.YAN_KAM:                                                   # donuk yan kartin one yakin dik fisi: kablosu tabla kenarindaki 4 mm derin centikten iner (iki yanda)
        n0, n1, nx = 26.75, 27.6, HW - 1.4
        bant = [q for s0, s1, xs in bant for q in [(a_, b_, [(max(x0, -nx), min(x1, nx)) for x0, x1 in xs] if a_ >= n0 - 1e-6 and b_ <= n1 + 1e-6 else xs)
                for a_, b_ in ((s0, min(s1, n0)), (max(s0, n0), min(s1, n1)), (max(s0, n1), s1)) if b_ - a_ > 1e-6]]
    for sg_ in (1, -1):                                                    # orta aski kulaginin pabucu (tabla orada dar)
        g.cyl(Q(sg_ * tt.KAT_ASKI[4][0], 30.6, KZ - .15), .55, .3, F, seg=10)
    if kd.YENI:
        bant = kd.bant_ac(bant)
        kd.levha(g, KZ, F)
    for s0, s1, xs in bant:
        for x0, x1 in xs:
            g.box(Q((x0 + x1) / 2, (s0 + s1) / 2, KZ - .15), (x1 - x0, s1 - s0, .3), F)
    for (x0, s0), (x1, s1), w_, h_, yuz in KABURGA:                          # X0 kuvvetine karsi kaburgalar (tools/dayanim.py)
        yat = abs(x1 - x0) > abs(s1 - s0)
        g.box(Q((x0 + x1) / 2, (s0 + s1) / 2, KZ + (h_ / 2 - .02 if yuz > 0 else -.28 - h_ / 2)), (abs(x1 - x0) if yat else w_, w_ if yat else abs(s1 - s0), h_ + .04), F)
    ANA = tt.ANA
    (ax0, ax1), (as0, as1), zt = ANA['x'], ANA['s'], ANA['z']
    za = zt - .16                                                          # ANA KART alt yuzu
    DIREK = list(tt.X0_DIREK) + [(ax0 + .4, 26.2), (ax1 - .3, as0 + .4), (ax0 + .4, 32.6), (ax1 - .4, 32.6)]      # sol arka direk ANA_X2 soketinin (s 33,25..34,2) onunde: tornavida sokete degmez
    for dx, ds in DIREK:
        if gx0 < dx < gx1 and gs0 < ds < gs1:                              # GUC KARTI agzinin ustune uzanan dil
            xa = gx0 if dx < tt.X0['x'] else gx1
            d0, d1 = (30.60, 31.78) if (dx, ds) in tt.X0_DIREK else (ds - .7, ds + .7)
            g.box(Q((xa + dx) / 2 + (.175 if dx > xa else -.175) * (1 if (dx, ds) in tt.X0_DIREK else 2), (d0 + d1) / 2, KZ - .15), (abs(dx - xa) + (.35 if (dx, ds) in tt.X0_DIREK else .7), d1 - d0, .3), F)
        tt.dikme(g, Q(dx, ds, za), -Z, za - KZ + .01, 'M3', F, ust=.30, kirp=((-X), 3.2) if (dx, ds) == DIREK[-1] else None)      # uc O6: kartin bakir yasak bolgesi (r 3,1); son direkte ANA_X2'nin 8. bacagi 3,4 mm yanda
        if (dx, ds) in tt.X0_DIREK:                                    # one dogru 4 mm uzar: sokum kolunun egilmesi
            g.box(Q(dx, ds - .21, (za + KZ) / 2), (.5, .42, za - KZ), F)
            ix = tt.SOKUM['itici']['R' if dx < tt.X0['x'] else 'L']          # iticinin alt kilavuzu: dilin ucunda O5,6 delik
            alt_taban.levha(g, alt_taban.dik(ix - .42, ix + .42, 30.94 - o.HL, 31.78 - o.HL), [alt_taban.daire(ix, tt.SOKUM['itici_s'] - o.HL, .28)], KZ - .3, KZ, F)
    Mp = place(PI_C[0], PI_C[1], -math.pi / 2, 0.0)
    PIV = [Mp @ Vector((sx * 2.45, y_, 0)) for sx, y_ in ((-1, PI_DELIK[0]), (1, PI_DELIK[0]), (-1, PI_DELIK[1]), (1, PI_DELIK[1]))]
    for p in PIV:                                                          # Pi ayaklari tablada (M2.5 insert)
        al = .2 if p.x < 0 and o.s_of(p) > 41 else 0                         # sag arka direk 2 mm alcak: Pi arkadan surulurken alttaki microSD yuvasi ustunden gecer; bosluga 2 mm pul girer
        tt.dikme(g, Vector((p.x, p.y, KZ + .4 - al)), -Z, .4 - al + .01, 'M2.5', F, ust=.29)
        if al:
            g.cyl(Vector((p.x, p.y, KZ + .4 - al - .20)), .17, .40, 'brass', seg=8)      # alcak direkte somun levhaya da iner
    for px, ps in tt.X0_PIM:                                               # kilavuz pim burclari (levhada; O5,4 delik yol_payi'nda acilir)
        g.cyl(Q(px, ps, KZ + .15), .5, .3, F, seg=16)
    if not moduller.SERIT:                                                 # eski kurulum: Pi 5 V modulunun ayaklari (Pi seridi varken yeri bos modul yeridir)
        g.cyl(Q(BUCK_C[0] + BUCK_V[1][0], BUCK_C[1] + BUCK_V[1][1], KZ + .15), .25, .3, F, seg=6)
    for (cx, cs, w, l) in ([] if moduller.SERIT else [(BUCK_C[0], BUCK_C[1], 2.1, 5.7)]) + [(GPS_C[0], GPS_C[1], 2 * GPS_D, 2 * GPS_D)]:       # modul ayaklari
        for sx in (-1, 1):
            for sy in (-1, 1):
                g.cyl(Q(cx + sx * w / 2, cs + sy * l / 2, KZ + .15), .30, .3, F, seg=16)
                if (cx, cs) == GPS_C:
                    g.cyl(Q(cx + sx * w / 2, cs + sy * l / 2, KZ + .3 - .177), .16, .35, 'brass', seg=8)      # aralayicinin alt disi buraya
    for sx in (-1, 1):                                                     # GNSS aralayicilari (M2 disi-erkek pirinc, 20 mm): tabla ayagina vidali, kart ustune oturur
        for sy in (-1, 1):
            g.cyl(Q(GPS_C[0] + sx * GPS_D, GPS_C[1] + sy * GPS_D, (KZ + .3 + ANA['z'] - .16) / 2), .2, ANA['z'] - .16 - KZ - .3, 'brass', seg=6)
    for dx, ds in SES_V + ([] if kd.YENI else KAMK_V) + EK_V:                                          # ses (amfi, hoparlor), kamera karti, ek modul: insertler her zaman var
        g.cyl(Q(dx, ds, KZ - .12), .17, .26, 'brass', seg=8)
    for s_ in YEDEK_S:                                                     # bos modul yeri: boydan boya delik (baski.py ayni noktalari anchors.json -> kat.somun'dan deler; levhanin pil agzi kenarina 4,5 mm). Eski kurulumda son sira 5 V modulunun altinda kalir
        for x_ in YEDEK_X if moduller.SERIT or s_ < 28 else ():
            g.cyl(Q(x_, s_, KZ - .15), .17, .34, 'brass', seg=8)
    g.done()
    for i, (x, s) in enumerate(tt.KAT_ASKI):
        tt.bagla(coll, 'v_kat_%d' % (i + 1), 'deck_plate', 'frame_kulak_kat', Q(x, s, KZ), Z, 'M3x8', 'tezgah', t=.3)
    for i, (x, s) in enumerate(tt.KAT_ASKI_ON):
        tt.bagla(coll, 'v_katon_%d' % (i + 1), 'deck_plate', 'frame_nodes', Q(x, s, KZ), Z, 'M3x10', 'tezgah', t=.5)   # levha 3 mm + on_bolme kulagi 2 mm
    pi5(coll, Mp, PIV)

    if moduller.SERIT:
        pi_serit(coll, Mp)
    else:
        pi_5v(coll)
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
    soket(g, 'GPS_K', 'gh4', Q(KGPS_X, gs + 1.25, zg + demet.FIS['gh4']['sok'][2] / 2), Y, Z)      # arka kenarda, ANA KART'a bakar: K_GPS 3,9 cm DUZ hat (ANA_KGPS kartin icinde, kenardan 27 mm geride)
    g.done()
    for i, (sx, sy) in enumerate(((-1, -1), (1, 1))):
        tt.bagla(coll, 'v_gps_%d' % (i + 1), 'gnss_modul', 'deck_plate', Q(gx + sx * GPS_D, gs + sy * GPS_D, zg), -Z, 'M2x6', 'tezgah', t=.16, not_='ustten, aralayicinin ic disine')
    if moduller.EK_MODUL:
        ek_modul(coll)
    if OPS['ses']:
        audio(coll)
    if OPS['isi']:
        algilayici.isi(coll, soket)
    if moduller.KAMERA:
        kd.kartlar(coll, soket, KZ) if kd.YENI else kamera_karti(coll)

    # ---------------- ANA KART: ESP32-S3 tasiyicisi (120 x 90 mm), X0 altta ----------------
    g = G("ana_kart", coll)
    kp_ = [(px, ps) for px, ps in tt.X0_PIM if ax0 < px < ax1]             # kilavuz pim karttan gecer (O8)
    alt_taban.levha(g, alt_taban.dik(ax0, ax1, as0 - o.HL, as1 - o.HL), [alt_taban.daire(px, ps - o.HL, .4) for px, ps in kp_] + [alt_taban.daire(x_, tt.SOKUM['itici_s'] - o.HL, .28) for x_ in tt.SOKUM['itici'].values()], za, zt, 'pcb_zone')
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
    # Hepsi cizilmis karttan (ana_pcb): fisler, ESP32 ve 0603 dahil butun govdeler. Fis govdeleri kilifin gercek eni ve derinligi.
    ex, es0, es1 = ESP_X, as0 + ESP['v_on'] / 10, as0 + ESP['v_usb'] / 10      # hazir ESP32-S3 modulu (69 x 25,4 mm) 8,5 mm sokette; USB arkaya bakar, kart kenarindan 3,6 mm iceride
    b0, b1 = (as0 + q / 10 for q in ESP['v_sira'])
    for sg_ in (-1, 1):
        chip(ex + sg_ * ESP['sira'] / 10, (b0 + b1) / 2, .25, b1 - b0, ESP['alt'] / 10)                    # disi baslik + igne govdesi
    ut_ = ESP['ust'] / 10
    chip(ex, (es0 + es1) / 2, ESP['en'] / 10, es1 - es0, ut_ - ESP['alt'] / 10, 'pcb_black', ESP['alt'] / 10)
    chip(ex, es0 + 1.65, 1.8, 2.0, ESP['ekran'] / 10 - ut_, 'silver', ut_)                               # RF ekrani; onundeki 6 mm anten
    chip(ex, es1 - .37, .9, .74, .32, 'silver', ut_)                      # USB-C soketi (modulde iki tane var, eksenin iki yaninda; model ortada tutar)
    soket(g, 'ANA_USB', 'usb_c', Q(ex, es1, zt + ut_ + .16), Y, Z, ciz=False)
    for _rf, u0, u1, v0, v1, h_, m_ in ana_pcb.parcalar():
        chip(ax0 + (u0 + u1) / 20, as0 + (v0 + v1) / 20, (u1 - u0) / 10, (v1 - v0) / 10, h_ / 10, m_)

    def fis(nm, tip, a):
        x, s = ANA_AGIZ[nm]
        w, d = ana_pcb.govde(ana_pcb.FIS[nm])
        soket(g, nm, tip, Q(x, s, zt + demet.FIS[tip]['sok'][2] / 2), a, Z, govde=(w / 10, d / 10))
    # ANA_KGPS kart kenarinda degil, on kenardan 27 mm iceride: GNSS modulu on bantta kalir, K_GPS 3,9 cm duz (bukulmesiz) olur
    assert abs(ANA_AGIZ['ANA_KGPS'][1] - (GPS_C[1] + 1.25 + K_GPS_BOY + 2 * demet.FIS['gh4']['L'])) < .02, 'K_GPS boyu ile kart uyusmuyor'
    # ANA_X6 kartin icinde (on kenardan 17 mm geride): fanin teli on perdenin gecidinden gelir, tek S (R 10 mm)
    for nm, tip in (('ANA_KGPS', 'gh4'), ('ANA_X3R', 'nf8e'), ('ANA_X6', 'nf7'), ('ANA_X3L', 'nf8d'), ('ANA_X1', 'mf8')):
        fis(nm, tip, -Y)
    # ANA_X7 kartin ICINDE, ESP modulunun sol on kosesinde, arkaya bakar (bkz. X7). ANA_X5 kart kenarindan 8 mm iceride: duz kuyrugu + yayi Pi'nin onunde biter
    for nm, tip in (('ANA_X7', 'nf5'), ('ANA_KPI', 'vh2'), ('ANA_X5', 'nf8'), ('ANA_X2', 'mf8')):
        fis(nm, tip, Y)
    if moduller.SERIT:
        fis('ANA_KBEYIN', 'nf6d', Y)
    kx = ana_pcb.kutu('X10')                                               # acil durdurma fisi: dik, govdesi kart parcasi olarak cizildi
    soket(g, 'ANA_X10', 'ph5', Q(ax0 + (kx[0] + kx[1]) / 20, as0 + (kx[2] + kx[3]) / 20, zt + ana_pcb.YUK('X10', ana_pcb.T.G.P['X10']['kilif']) / 10), Z, X, ciz=False)
    if OPS['su']:
        for nm in ('ANA_X8L', 'ANA_X8R'):                                      # sag on kenarda, one bakar
            fis(nm, 'nf2', -Y)
    if OPS['kapak_algi']:
        for rf in ('U7', 'U8'):
            u_, v_ = ana_pcb.merkez(rf)
            chip(ax0 + u_ / 10, as0 + v_ / 10, .3, .3, .12)                # Hall anahtarlari: kaput / guverte kapali algisi
    g.done()
    sokum(coll, zt)
    for i, (dx, ds) in enumerate(DIREK):
        if (dx, ds) in tt.X0_DIREK:                                        # bu iki vida sokum yataginin tabanindan gecer
            continue
        tt.bagla(coll, 'v_ana_%d' % (i + 1 - len(tt.X0_DIREK)), 'ana_kart', 'deck_plate', Q(dx, ds, zt), -Z, 'M3x6', 'tezgah', t=.16,
                 **({'not': 'pulsuz, bas en cok O6 mm (ISO 7380 / DIN 912)'} if abs(dx - 7.1) < .05 and abs(ds - 32.6) < .05 else {}))      # (86, 104) deligi: cevresindeki bakir M3 pula yer birakmaz
    moduller.fis('X0', ('guc_karti', (tt.X0['x'], tt.X0['s'], tt.GUC['z'] + tt.X0['h_disi']), (0, 0, 1)), ('ana_kart', (tt.X0['x'], tt.X0['s'], tt.GUC['z'] + tt.X0['h_disi']), (0, 0, -1)),
                 'minifit_bmi', 24, 'arac', sinif='saha', not_='kor gecme, kablosuz')
    A['kat'] = dict(somun=[dict(p=[GPS_C[0] + sx * GPS_D, GPS_C[1] + sy * GPS_D], olcu='M2', z=tt.KAT_Z + .3) for sx in (-1, 1) for sy in (-1, 1)] + [dict(p=[x_, s_], olcu=m_) for x_, s_, m_ in [(*v, 'M2') for v in SES_V + ([] if kd.YENI else KAMK_V) + EK_V] + [(x_, s_, 'M2.5') for s_ in YEDEK_S for x_ in YEDEK_X if moduller.SERIT or s_ < 28]], z=tt.KAT_Z,
                    ana=dict(x=[ax0, ax1], s=[as0, as1], z=zt), pi=list(PI_C), pi_5v=list(BUCK_C), gps=list(GPS_C), ses_yuva=[list(v) for v in SES_V],
                    yedek=dict(x=list(YEDEK_X), s=list(YEDEK_S), kutu={k_: list(v) for k_, v in YEDEK_KUTU.items()}) if moduller.SERIT else None)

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
