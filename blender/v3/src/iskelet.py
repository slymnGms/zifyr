"""Ic iskelet (7_Iskelet, 3. tur): govdenin altindaki uzay kafes = M-ISKELET. Sasiye DORT govde diregiyle (4 x M3) baglanir;
elektronik kati alttan asilidir, butun moduller ve sabit paneller iskeletteki pirinc insertli kulaklara vidalanir.

  boyuna kirisler : 2 x O6 / O4 mm karbon boru (|x| = 7.9), dugumlerde PETG kovanlara epoksiyle yapisik
  enine dugumler  : T0 burun koprusu (+ burun besigi: teshis paneli kollari, on modul ayaklari), T1, T2 omurga, T3
  cemberler       : her yanda iki B-cemberi + esik kirisi (alt taban ve yan modul kulaklari)
  kulaklar        : frame_kulak_<hedef>: her modul / panel tutucusu icin insertli gobek + en yakin kirise kol.
                    Noktalar parcalarin kendi modullerinden (anchors.json -> <modul>.baglanti.tutucular) okunur.
  kablo kanali    : sol boyuna kirisin yaninda uc parca U profil + gecme kapak.
  mentese         : sanal eksenli yay-ray (kapaktaki yay dil iskeletteki iki yanak arasinda kayar).
Koordinat: cm; s = burundan uzaklik.
"""
import math

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import demet
import moduller
import ortak as o
import tutucu as tt
from demet import Engel, soket
from iskelet_olcu import XL, TR, LON, S_T0, S_T1, S_T2, S_T3, HOOPS, SILL_S, SILL_Z, ZF, KUY, KUY_V, ZB0, lon_z
from ortak import G, Q

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
SILL_M = (21.4, 25.0, 28.6, 32.2, 35.2)          # alt taban gomme somunlari (s)
KX, KW, KZ0, KZ1 = 7.75, 1.1, 9.0, 9.95
PANEL = dict(s=(7.8, 9.75), hw=3.0, z=(9.52, 10.16))            # teshis paneli = burun paneli karti (60 x 22 mm)
ISI = (('pi5', 0.85, 22.5, 8.6, 7.0, 12.0), ('esc', -1.0, 33.0, 3.6, 6.0, 20.0), ('motor', 3.5, 38.5, 3.2, 15.0, 40.0),
       ('ZONE_F', 0.0, 7.6, 4.3, 2.5, 4.5), ('ZONE_M', 3.3, 26.4, 9.05, 4.5, 8.0), ('ZONE_R', 1.0, 48.9, 6.7, 4.5, 9.0),
       ('guc_karti', 4.7, 32.0, 7.5, 3.0, 5.0), ('sarj_portu', 0.5, 51.5, 9.8, 0.5, 2.0),
       ('led_seritleri', 0.0, 28.8, 8.0, 25.0, 60.0), ('lipo', -4.5, 26.7, 3.6, 3.0, 10.0))


def arc_pts(c, r, a0, a1, x, n=7):
    """Mentese ekseni c (y, z) etrafinda yay: aci -Z'den +Y'ye dogru olculur (derece)."""
    out = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        out.append(Vector((x, c.y + r * math.sin(a), c.z - r * math.cos(a))))
    return out


def tongue(g, c, r, a0, a1, x, w=.3, t=.22, m='steel'):
    p = arc_pts(c, r, a0, a1, x)
    for a, b in zip(p, p[1:]):
        g.bar(a, b, w, t, m)


def build(coll):
    kayit = demet.yeni_kayit()
    moduller.sifirla()
    A = {}
    body = Engel(['govde'])
    F = 'petg_frame'
    # baska modullerin iskeletten istedigi kulaklar: karsi adi -> [tutucu]
    anc = o.anchors_load()
    ISTEK = {}
    for mod in ('sasi', 'elektronik', 'isiklar', 'govde', 'eklentiler'):
        for t in anc.get(mod, {}).get('baglanti', {}).get('tutucular', []):
            if t['karsi'].startswith('frame_') and t['tur'] in ('vida', 'pim'):
                ISTEK.setdefault(t['karsi'], []).append(t)
    for i, (x, s, z) in enumerate(tt.HAVA_VIDA):
        ISTEK.setdefault('frame_nodes', []).append(dict(id='v_hava_%d' % (i + 1), tur='vida', nokta=[x, s, z], eksen=[0, 0, -1], olcu='M3x8'))
    ANA_G = []                                  # kok aramasi icin ana kafes nesneleri

    def tq(t):
        return Q(*t['nokta']), Vector(t['eksen'])

    def gomme(g, ad):
        """Nesnenin kendi govdesine oturan tutucular: yalniz insertli gobek."""
        for t in ISTEK.pop(ad, []):
            p, e = tq(t)
            if t['tur'] == 'vida':
                tt.kulak(g, p, e, None, olcu=t['olcu'].split('x')[0], L=.5, mat=F)

    def ceil(x, s):
        d, _n, hp = body.sonda(Q(x, s, 0.8 if abs(x) > 12 else 6.0), (0, 0, 1))
        return hp.z if hp else 30.0

    def wall(s, z, sg):
        d, _n, hp = body.sonda(Q(sg * 6.0, s, z), (sg, 0, 0))
        return hp.x if hp else sg * 30.0

    # ---------------- boyuna kirisler (karbon boru) ----------------
    g = G("frame_tubes", coll)
    for sg in (1, -1):
        for (s0, z0), (s1, z1) in zip(LON, LON[1:]):
            g.rod(Q(sg * XL, s0, z0), Q(sg * XL, s1, z1), TR, 'carbon', seg=14)
            g.rod(Q(sg * XL, s0 + .02, z0), Q(sg * XL, s0 - .02, z0), TR - .1, 'chip', seg=10)
    ANA_G.append(g.done())

    # ---------------- enine dugumler ----------------
    g = G("frame_nodes", coll)

    def sleeve(s, L=1.5, w=.68):
        for sg in (1, -1):
            a, b = Q(sg * XL, s - L / 2, lon_z(s - L / 2)), Q(sg * XL, s + L / 2, lon_z(s + L / 2))
            g.bar(a - Z * .08, b - Z * .08, w, .74, F)
            g.cyl(Q(sg * XL, s, lon_z(s) + .33), .14, .06, 'steel', seg=8)            # kovan sikma vidasi (M2.5)

    def beam(s, z, w=1.0, h=.56, hw=XL - .3):
        g.box(Q(0, s, z), (2 * hw, w, h), F)
    sleeve(S_T1)
    beam(S_T1, 10.3)
    POST = []
    for sg in (1, -1):
        px, ps = sg * abs(o.POSTS[0][0]), o.POSTS[0][1]
        g.bar(Q(px, S_T1 - .4, 10.5), Q(px, ps - .55, 10.5), 1.1, .5, F)             # direge uzanan kulak
        POST.append((0 if sg > 0 else 1, Q(px, ps, 10.25), .5))
    sleeve(S_T2)
    beam(S_T2, lon_z(S_T2) - .02, w=1.0, h=.6)
    sleeve(S_T3)
    z3 = lon_z(S_T3) + .17
    beam(S_T3, z3, w=1.0, h=.5)
    for sg in (1, -1):
        px, ps = sg * abs(o.POSTS[2][0]), o.POSTS[2][1]
        POST.append((2 if sg > 0 else 3, Q(px, ps, z3 - .25), .5))
    for sg in (1, -1):                                                                # arka uc tapalari
        g.cyl(Q(sg * XL, LON[-1][0] + .06, LON[-1][1]), TR + .04, .2, F, d=(0, 1, -.07), seg=12)
    sleeve(S_T0, 1.1, .68)
    zb = ZB0
    g.box(Q(0, S_T0, zb), (10.4, .5, .5), F)
    for sg in (1, -1):
        g.bar(Q(sg * 5.1, S_T0, zb), Q(sg * (XL - .4), S_T0, lon_z(S_T0)), .5, .5, F)
    for sg in (1, -1):                                                                # kuyruk ayaklari (alt taban + arka modul + tampon kulaklari)
        g.bar(Q(sg * XL, LON[-1][0] - .1, LON[-1][1] - .06), Q(sg * KUY[0], KUY[1] - .67, 10.3), .45, .4, F)
        g.rod(Q(sg * KUY[0], KUY[1] - .67, 10.45), Q(sg * KUY[0], KUY[1] - .67, 2.75), .22, F, seg=8)
        g.bar(Q(sg * KUY[0], KUY[1] - .67, 2.75), Q(sg * (KUY[0] + .7), KUY_V, 2.75), .6, .5, F)
        g.cyl(Q(sg * (KUY[0] + .7), KUY_V, 2.75), .32, .5, F, seg=12)
        g.cyl(Q(sg * (KUY[0] + .7), KUY_V, 2.66), .21, .3, 'brass', seg=10)
    gomme(g, 'frame_nodes')
    ANA_G.append(g.done())
    for i, p, t in POST:                                                              # 4 govde diregi: iskelet -> sasi (arac ustunde, ustten)
        tt.bagla(coll, 'v_iskelet_%d' % (i + 1), 'frame_nodes', 'body_post_%d' % i, p, -Z, 'M3x10', 'arac', t=t)

    # ---------------- B-cemberleri + esik kirisleri ----------------
    g = G("frame_hoops", coll)
    sill = {}
    for sg in (1, -1):
        for hs in HOOPS:
            pts = [Vector((sg * (XL + .35), 0, lon_z(hs)))]
            for x_ in (9.4, 11.0):
                pts.append(Vector((sg * x_, 0, min(ceil(sg * x_, hs) - .62, pts[-1].z + .25))))
            for z_ in (9.2, 7.6, 6.0, 4.4, SILL_Z + .3):
                pts.append(Vector((wall(hs, z_, sg) - sg * (1.10 if z_ > 4 else 1.50), 0, z_)))
            pts[2].x = sg * min(abs(pts[2].x), abs(pts[3].x) - .1)
            for a, b in zip(pts, pts[1:]):
                g.bar(Q(a.x, hs, a.z), Q(b.x, hs, b.z), .7, .5, F)
            sill[(sg, hs)] = pts[-1].x
            a_, b_ = Q(sg * XL, hs - .45, lon_z(hs - .45)), Q(sg * XL, hs + .45, lon_z(hs + .45))
            g.rod(a_, b_, TR + .13, F, seg=14)                                        # cemberin boruya gecen kovani
        xs0 = sg * min(abs(sill[(sg, HOOPS[0])]), abs(sill[(sg, HOOPS[1])]),
                       *[abs(wall(s_, SILL_Z, sg)) - 1.72 for s_ in (SILL_S[0], 25.0, 29.5, 34.0, SILL_S[1])])
        g.bar(Q(xs0, SILL_S[0], SILL_Z), Q(xs0, SILL_S[1], SILL_Z), .7, .5, F)
        sill[sg] = xs0
        for s_ in SILL_M:                                   # alt taban icin M3 gomme somun
            g.cyl(Q(xs0, s_, SILL_Z - .2), .23, .12, 'brass', seg=10)
    ANA_G.append(g.done())

    # ---------------- mentese yanaklari (iskelette) + yay diller (kapakta) ----------------
    g = G("frame_hinges", coll)
    pv, _d = o.lid_axis('hood_mid')
    RV = 1.75                                                                         # yay yaricapi
    for sg in (1, -1):
        for xo in (4.95, 5.7, 6.45):                                                   # uc yanak: aralarinda iki dil kanali
            sv = o.s_of(pv)
            g.poly([Vector((sg * xo, pv.y + dy, z_)) for dy, z_ in ((-1.3, ceil(sg * xo, sv - 1.3) - .42), (0, ceil(sg * xo, sv) - .42),
                                                                    (1.3, ceil(sg * xo, sv + 1.3) - .42), (.5, lon_z(S_T2) + .28), (-.5, lon_z(S_T2) + .28))], X, -.07, .07, F)
        for a_ in (-38, 38):                                                          # kanal makaralari (O3 mm celik pim)
            p_ = arc_pts(pv, RV, a_, a_, 0, n=1)[0]
            g.rod(Vector((sg * 4.95, p_.y, p_.z - .22)), Vector((sg * 6.45, p_.y, p_.z - .22)), .07, 'steel', seg=8)
    pn, _d = o.lid_axis('hood_nose')
    RN = 1.2
    for sg in (1, -1):
        for xo in (5.1, 5.6):
            sn = o.s_of(pn)
            g.poly([Vector((sg * xo, pn.y + dy, z_)) for dy, z_ in ((-.2, ceil(sg * xo, sn - .2) - .42), (1.2, ceil(sg * xo, sn + 1.2) - .42), (.9, 10.78), (.1, 10.78))],
                   X, -.07, .07, F)
    # servis kapaklari icin miknatis yataklari (boyuna kirislerin ustunde, kapagin ic yuzune bakar)
    for sg in (1, -1):
        for s_ in (18.8, 30.1, 37.0, 42.5):                                         # pil agzinda (s 20-28) miknatis yok
            xm = XL - .95
            zt = min(ceil(sg * xm, s_) - .36, lon_z(s_) + 1.2)
            g.bar(Q(sg * (XL - .25), s_, lon_z(s_) + .2), Q(sg * xm, s_, zt - .1), .5, .3, F)
            g.cyl(Q(sg * xm, s_, zt), .25, .14, 'magnet', seg=12)
    ANA_G.append(g.done())
    # yay diller: kapakla birlikte doner (rig bunlari kapak eklemine baglar)
    g = G("hinge_tongue_hood", coll)
    for sg in (1, -1):
        # yay -56..+14 derece: kapak 62 derece acilinca ucu +76 derecede kalir (guverte kabugunun 3 mm altinda; +34 iken kabugu deliyordu).
        # Kapaliyken on makarada (-38), 24 dereceden sonra arka makarada (+38) tasinir; -56'dan one uzatilamaz (-63 iken ucu kaput kabugundan 1,1 mm tasiyordu): 18-24 derece arasinda dil makarasiz, kapak elde.
        tongue(g, Vector((0, pv.y, pv.z)), RV, -56, 14, sg * 6.07)
        g.bar(arc_pts(pv, RV, -56, -56, sg * 6.07, 1)[0], Vector((sg * 6.07, pv.y - 1.9, ceil(sg * 6.07, o.s_of(pv) - 1.9) - .17)), .3, .22, 'steel')
    g.done()
    g = G("hinge_tongue_deck", coll)
    for sg in (1, -1):
        tongue(g, Vector((0, pv.y, pv.z)), RV, 56, -14, sg * 5.32)
        g.bar(arc_pts(pv, RV, 56, 56, sg * 5.32, 1)[0], Vector((sg * 5.32, pv.y + 1.9, ceil(sg * 5.32, o.s_of(pv) + 1.9) - .17)), .3, .22, 'steel')
    g.done()
    g = G("hinge_tongue_nose", coll)
    for sg in (1, -1):
        tongue(g, Vector((0, pn.y, pn.z)), RN, -55, 30, sg * 5.35)
        g.bar(arc_pts(pn, RN, -55, -55, sg * 5.35, 1)[0], Vector((sg * 5.35, pn.y - 1.5, ceil(sg * 5.35, o.s_of(pn) - 1.5) - .135)), .3, .22, 'steel')
    g.done()

    # ---------------- burun besigi: T0'dan inen iki ayak (on modul alttan vidalanir) + teshis paneli kollari ----------------
    g = G("frame_nose_cradle", coll)
    zt = ZF['z'] - .16 - .34                                                          # on tasiyici tablasinin ust yuzu
    for sg in (1, -1):
        g.bar(Q(sg * 4.45, 9.3, zt + .5), Q(sg * 4.45, 9.3, zb - .2), .4, .4, F)
        g.bar(Q(sg * 4.45, 9.3, zb - .3), Q(sg * 5.0, S_T0 + .1, zb + .05), .4, .4, F)
    (ps0, ps1), (pz0, pz1) = PANEL['s'], PANEL['z']
    for sg in (1, -1):
        g.bar(Q(sg * 2.7, ps0 + .1, pz0 - .34), Q(sg * 2.7, ps1 - .1, pz1 - .34), .5, .28, F)
    gomme(g, 'frame_nose_cradle')
    ANA_G.append(g.done())

    # ---------------- burun paneli (M-BURUN): kart (60 x 22 mm), iki kola ustten 2 x M2.5 ----------------
    tilt = math.atan2(pz1 - pz0, ps1 - ps0)
    Mp = Matrix.Translation(Q(0, (ps0 + ps1) / 2, (pz0 + pz1) / 2)) @ Matrix.Rotation(tilt, 4, 'X')
    g = G("nose_panel", coll, Mp)
    L_ = math.hypot(ps1 - ps0, pz1 - pz0)
    g.box((0, 0, -.08), (2 * PANEL['hw'], L_, .16), 'pcb_black')
    g.box((-.95, .05, .1), (3.8, 1.2, .2), 'pcb_blue')                                # 0.91" OLED modulu
    g.box((-.75, .05, .26), (2.3, .75, .12), 'screen')
    g.cyl((1.75, 0, .22), .62, .44, 'alu', seg=20)                                    # ana anahtar: isikli basmali dugme
    g.cyl((1.75, 0, .47), .46, .1, 'led_green', seg=20)
    g.box((2.55, -.55, .16), (.75, .7, .32), 'silver')                                # USB-C teshis portu
    g.box((-.95, -.85, .02), (1.6, .22, .04), 'label_w')
    g.done()
    for i, sg in enumerate((1, -1)):
        tt.bagla(coll, 'v_burun_%d' % (i + 1), 'nose_panel', 'frame_nose_cradle', Mp @ Vector((sg * 2.7, .75, 0)), -(Mp.to_3x3() @ Z), 'M2.5x6', 'tezgah', t=.16)
    g = G("nose_panel_port", coll)                                                    # kartin altinda, asagi bakan X9 basligi (Nano-Fit 1x8)
    soket(g, 'NP_X9', 'nf8', Q(0, 8.55, 9.2 + .32), -Z, Y)
    g.done()
    moduller.tutucu('l_burun_port', 'yapistirma', 'nose_panel_port', 'nose_panel', (0, 8.55, 9.6), (0, 0, 1), 'lehim (kart ustu baslik)', 'tezgah')
    A['nose_panel'] = dict(s=PANEL['s'], z=PANEL['z'], hw=PANEL['hw'], tilt_deg=round(math.degrees(tilt), 1))

    # ---------------- kablo kanali: sol boyuna kirisin yaninda uc parca U profil + gecme kapak ----------------
    KM = 'plastic2'
    gk_ = G("kanal_govde", coll)
    gl_ = G("kanal_kapak", coll)
    KANALLAR = []
    KANAL_CENTIK = ((21.95, 22.85), (32.2, 33.55))                                   # ANA KART direkleri (x 7.3) ve v_ana_6'nin alttan inen basi (x 7.1, s 32.6)
    ASKI_BOS = (S_T1, S_T2, S_T3, HOOPS[0], 16.7, 18.2, 20.6, 28.95, 30.6, 31.9, 35.9, 38.5, 40.6, 41.3, 42.6, 45.2)      # kovan / kulak kollarinin s yerleri
    for ad, kd in tt.KANAL.items():
        (x0, x1), (z0, z1), (s0, s1) = kd['x'], kd['z'], kd['s']
        xm, zm, sm, L, W, H = (x0 + x1) / 2, (z0 + z1) / 2, (s0 + s1) / 2, s1 - s0, x1 - x0, z1 - z0
        dis, dd = x1, -.05                                                             # dis duvar (sol); ic yan acik: kablo her yerden girer / cikar
        gk_.box(Q(dis + dd, sm, zm), (.1, L, H), KM)
        ara = [s0] + [q for a_, b_ in KANAL_CENTIK if s0 < a_ < s1 for q in (a_, b_)] + [s1]
        for i_, (a_, b_) in enumerate(zip(ara, ara[1:])):                              # taban ve kapak: ANA KART direklerinin yaninda ic kenarda centik
            xi_ = x0 if i_ % 2 == 0 else x0 + .50
            gk_.box(Q((xi_ + x1) / 2, (a_ + b_) / 2, z0 + .05), (x1 - xi_, b_ - a_, .1), KM)
        xk_ = 7.66 if s0 < 33 < s1 else x0                                             # kapak: ANA KART'in kenarindan (x 7.5) sonra baslar; boyuna (s) surulur, askilarin icinden gecer
        gl_.box(Q((xk_ + 8.12) / 2, sm, z1 - .05), (8.12 - xk_, L, .1), 'plastic')
        gk_.box(Q(8.14, sm, z1 - .13), (.12, L, .06), KM)                                # kapagin oturdugu ray (dis duvarda)
        for k_ in range(3):                                                            # aski: boruya klips
            o_ = s0 + L * (k_ + .5) / 3
            s_ = max((o_ + d_ * .1 for d_ in range(int(-L * 1.5), int(L * 1.5) + 1)), key=lambda q: min(1.2, min(abs(q - b_) for b_ in ASKI_BOS)) - .03 * abs(q - o_))      # kovan ve kulaklardan en uzak yer
            zt_ = lon_z(s_) - TR + .03
            gk_.box(Q(x1 - .03, s_, (z1 + zt_) / 2 - .05), (.10, .4, zt_ - z1 + .5), F)             # dis duvardan boruya yukselen aski
            gk_.box(Q(XL + .02, s_, zt_ - .08), (.68, .4, .16), F)
        KANALLAR.append(dict(ad=ad, x=[x0, x1], s=[s0, s1], z=[z0, z1]))
    gk_.done()
    gl_.done()
    moduller.tutucu('g_kanal', 'gecme', 'kanal_govde', 'frame_tubes', (XL, 14.3, lon_z(14.3) - TR), (0, 0, 1), '9 x boru klipsi', 'tezgah')
    moduller.tutucu('g_kanal_kapak', 'gecme', 'kanal_kapak', 'kanal_govde', (8.1, 14.3, 9.9), (0, 1, 0), 'boyuna surulen gecme kapak', 'arac')

    # ---------------- kulaklar: her tutucu icin insertli gobek + en yakin kirise kol ----------------
    vs, fs = [], []
    for ob in ANA_G:
        b = len(vs)
        vs += [ob.matrix_world @ v.co for v in ob.data.vertices]
        fs += [[b + i for i in p.vertices] for p in ob.data.polygons]
    kafes = BVHTree.FromPolygons(vs, fs)
    ANA_BV = {ob.name: BVHTree.FromPolygons([ob.matrix_world @ v.co for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons]) for ob in ANA_G}
    NK = len(ISTEK)
    for ad0 in sorted(ISTEK):
        ad = ad0 if ad0.startswith('frame_kulak_') else 'frame_kulak_' + ad0[6:]      # ana kafes parcasina istenen kulak: ayri dugum (ad cakismasin)
        g = G(ad, coll)
        kok = None
        for t in ISTEK[ad0]:
            p, e = tq(t)
            cap = t['olcu'].split('x')[0] if t['tur'] == 'vida' else 'M3'
            L = .6
            if t['id'].startswith('v_kat_') and abs(p.x) < 10.6:                     # kat orta askilari: boyuna kiristen disa, sonra asagi (kanalin ustunden)
                sgx = 1 if p.x > 0 else -1
                top = Vector((p.x, p.y, lon_z(o.s_of(p)) - .1))
                kok = Vector((sgx * XL, p.y, top.z))
                g.bar(kok, top, .6, .4, F)
                g.bar(top, p + e * L, .5, .5, F)
                tt.kulak(g, p, e, None, olcu=cap, L=L, mat=F)
                continue
            if t['tur'] == 'pim' and abs(e.x) > .9:                                  # yatay pim gobegi borunun ustunden gecmesin: boru kovanlara eksenel surulurken oradan gecer
                L = max(.3, min(L, abs(p.x) - XL - TR - .05))
            c = p + e * (L / 2)
            kok = kafes.find_nearest(c)[0]
            if t['tur'] == 'pim' and abs(e.x) > .9 and abs(kok.x) < XL + TR + .05 and abs(p.x) < XL + 1.5:      # kol borunun ustune degil dis yanina iner
                kok = Vector(((1 if p.x > 0 else -1) * (XL + TR + .2), p.y, lon_z(o.s_of(p))))
            elif (kok - c).length > .3 and abs(abs(kok.x) - XL) > TR + .06:
                kok = kok + (kok - c).normalized() * .08                             # kol ucu kafese gomulur (yuzeyde biterse kopuk iki parca)
            if t['tur'] == 'pim':
                g.cyl(p + e * (L / 2), .32, L, F, d=e, seg=12)
                tt.pim(g, p, -e)
                if (kok - c).length > .05:
                    g.bar(c, kok, .5, .4, F)
            else:
                tt.kulak(g, p, e, kok, olcu=cap, L=L, mat=F)
            if (kok - c).length > 4.0:
                print("ISKELET kulak %s: kol %.1f cm (uzun)" % (t['id'], (kok - c).length))
        g.done()
        # kulak kafese degiyorsa kafesle tek baskidir; yalniz boruya degiyorsa boruya gecen kovandir. Iki durumda da boru icinden EKSENEL gecer.
        kv = BVHTree.FromPolygons([ob_.matrix_world @ v.co for ob_ in (bpy.data.objects[ad],) for v in ob_.data.vertices], [tuple(p_.vertices) for p_ in bpy.data.objects[ad].data.polygons])
        deg = [ob_.name for ob_ in ANA_G if ANA_BV[ob_.name].overlap(kv)]
        nk = [round(c_, 2) for c_ in (kok.x, o.s_of(kok), kok.z)]
        ana = next((n_ for n_ in ('frame_hoops', 'frame_nodes', 'frame_nose_cradle', 'frame_hinges') if n_ in deg), None)
        if ana:
            ob_, ara_ = bpy.data.objects[ad], None           # iki parcanin yuzeylerinin gercekten kesistigi nokta (kol ucu kafese 0,8 mm gomulu: uc noktasi yuzeyde degil)
            for ed_ in ob_.data.edges:
                a_, b_ = (ob_.matrix_world @ ob_.data.vertices[i_].co for i_ in ed_.vertices)
                h_ = ANA_BV[ana].ray_cast(a_, (b_ - a_).normalized(), (b_ - a_).length) if (b_ - a_).length > 1e-4 else (None,)
                if h_[0] is not None and (ara_ is None or (h_[0] - kok).length < (ara_ - kok).length):
                    ara_ = h_[0].copy()
            ek_ = dict(arayuz=[round(ara_.x, 3), round(o.s_of(ara_), 3), round(ara_.z, 3)]) if ara_ is not None else {}
            moduller.tutucu('b_' + ad, 'yapistirma', ad, ana, nk, (0, 0, 1), 'kafesle tek baski', 'tezgah', **ek_)
        if 'frame_tubes' in deg or not ana:
            moduller.tutucu('b_boru_' + ad[12:], 'gecme', 'frame_tubes', ad, nk, (0, 1, 0), 'kovan: boru eksenel gecer + epoksi', 'tezgah')
    for a_, n_ in (('frame_nodes', (XL, S_T2, lon_z(S_T2))), ('frame_hoops', (XL + .35, HOOPS[0], lon_z(HOOPS[0]))), ('frame_hinges', (7.6, 30.1, lon_z(30.1) + .2))):
        moduller.tutucu('b_boru_' + a_[6:], 'gecme', 'frame_tubes', a_, n_, (0, 1, 0), 'kovan: boru eksenel gecer + epoksi', 'tezgah')
    for a_, b_, n_ in (('frame_hinges', 'frame_nodes', (5.7, S_T2, lon_z(S_T2) + .28)), ('frame_nose_cradle', 'frame_nodes', (5.0, S_T0, ZB0))):
        moduller.tutucu('b_' + a_, 'yapistirma', a_, b_, n_, (0, 0, 1), 'kafesle tek baski', 'tezgah')

    # ---------------- arayuz (alt taban + havalandirma modulleri icin) ----------------
    eng = Engel(['sasi', 'elektronik', 'eklentiler', 'isiklar', 'govde'], haric=('wheel',))
    ZM = dict(z=tt.ANA['z'], s=tt.ANA['s'], hw=5.25)
    ZR = dict(z=tt.ZR['z'][1], s=(tt.ZR['s'] - 1.3, tt.ZR['s']), hw=4.0)
    zf0, zf1 = ZF['s']

    def bos(b):
        (x0, x1), (s0, s1), (z0, z1) = b
        for i in range(6):
            for j in range(9):
                for k in range(6):
                    p = Q(x0 + (x1 - x0) * i / 5, s0 + (s1 - s0) * j / 8, z0 + (z1 - z0) * k / 5)
                    if eng.yakin(p, .12):
                        return eng.yakin(p, .12)[1], [round(c, 1) for c in (p.x, o.s_of(p), p.z)]
        return None
    hac = []
    for ad, b in (('burun_sol', ((4.5, 7.3), (6.3, 9.3), (2.2, 6.2))), ('burun_sag', ((-7.3, -4.5), (6.3, 9.3), (2.2, 6.2))),
                  ('kuyruk_sol', ((3.8, 7.4), (50.0, 51.6), (3.0, 5.6))), ('kuyruk_sag', ((-7.3, -6.4), (50.0, 51.4), (3.0, 5.0)))):
        h = bos(b)
        if h:
            print("ISKELET arayuz: '%s' hacmi bos degil (%s), listeye alinmadi" % (ad, h))
            continue
        hac.append(dict(ad=ad, x=b[0], s=b[1], z=b[2]))
    samples = o.tyre_samples()
    zarf = []
    for ax, s_ax, steers in (('F', o.ARCH['F']['s'], (-28, -14, 0, 14, 28)), ('R', o.ARCH['R']['s'], (0,))):
        for sg in (1, -1):
            lo, hi = Vector((99, 99, 99)), Vector((-99, -99, -99))
            for st in steers:
                for bump in (-1.0, 0.0, 1.6):
                    M = o.wheel_pose(sg, s_ax, st, bump)
                    for p in samples:
                        w = M @ p
                        lo = Vector((min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z)))
                        hi = Vector((max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)))
            zarf.append(dict(ad='teker_%s%s' % (ax, 'L' if sg > 0 else 'R'), x=[round(lo.x, 2), round(hi.x, 2)],
                             s=[round(lo.y + o.HL, 2), round(hi.y + o.HL, 2)], z=[round(lo.z, 2), round(hi.z, 2)],
                             not_='direksiyon +-28 derece, sikisma -1.0 .. +1.6 cm'))
            zarf.append(dict(ad='salincak_%s%s' % (ax, 'L' if sg > 0 else 'R'), x=sorted([round(sg * 3.0, 2), round(sg * 12.8, 2)]),
                             s=[round(s_ax - 3.6, 2), round(s_ax + 3.4, 2)], z=[0.9, 7.8],
                             not_='alt / ust salincak, kardan, porya: sikismada 1.6 cm yukari, acilmada 1.0 cm asagi'))
    xs = sill[1]
    A['arayuz'] = dict(
        birim='cm; x sol +, s = burundan uzaklik (Blender y = s - %.1f), z yerden' % o.HL,
        alt_taban_baglanti=(
            [dict(ad='esik_%s_%d' % ('L' if sg > 0 else 'R', i), p=[round(sill[sg], 3), s_, round(SILL_Z - .25, 3)], yon=[0, 0, -1], delik_mm=3.2,
                  not_='M3 pirinc gomme somun, esik kirisinin alt yuzu') for sg in (1, -1) for i, s_ in enumerate(SILL_M)]
            + [dict(ad='burun_%s_%d' % ('L' if sg > 0 else 'R', i), p=[sg * 3.0, s_, round(zt - .16, 3)], yon=[0, 0, -1], delik_mm=3.2,
                    not_='ZONE_F tablasinin alt yuzu (M3 gomme somun)') for sg in (1, -1) for i, s_ in enumerate((6.3, 9.0))]
            + [dict(ad='kuyruk_%s' % ('L' if sg > 0 else 'R'), p=[sg * (KUY[0] + .7), KUY_V, KUY[2]], yon=[0, 0, -1], delik_mm=3.2,
                    not_='kuyruk alt paneli: boru ucundan inen ayagin tabanindaki M3 gomme somun') for sg in (1, -1)]),
        alt_kirisler=[dict(ad='esik_L', a=[round(xs, 3), SILL_S[0], SILL_Z], b=[round(xs, 3), SILL_S[1], SILL_Z], kesit=[.7, .5]),
                      dict(ad='esik_R', a=[round(sill[-1], 3), SILL_S[0], SILL_Z], b=[round(sill[-1], 3), SILL_S[1], SILL_Z], kesit=[.7, .5]),
                      dict(ad='burun_tablasi', x=[-ZF['hw'] - .25, ZF['hw'] + .25], s=[zf0 - .2, zf1 + .3], z=[round(zt - .16, 3), round(zt, 3)])],
        boyuna_kirisler=[dict(x=sg * XL, cap=2 * TR, noktalar=[[s_, z_] for s_, z_ in LON]) for sg in (1, -1)],
        cemberler=[dict(s=hs, kesit=[.7, .5]) for hs in HOOPS],
        bosluk_zarflari=zarf,
        bos_hacimler=hac,
        bolge_kartlari=[dict(ad='ZONE_F', x=[-ZF['hw'], ZF['hw']], s=list(ZF['s']), z_ust=ZF['z'], fan_basligi=[]),
                        dict(ad='ZONE_M', x=list(tt.ANA['x']), s=list(ZM['s']), z_ust=ZM['z']),
                        dict(ad='ZONE_R', x=list(tt.ZR['x']), s=list(ZR['s']), z_ust=ZR['z'])],
        kablo_seritleri=[dict(ad='tavan_sol', x=[KX - KW / 2, KX + KW / 2], s=[10.2, 48.6], z=[KZ0 - .02, KZ1]),
                         dict(ad='burun', x=[-8.0, 3.5], s=[2.0, 9.0], z=[6.6, 8.4])],
        isi_kaynaklari=[dict(ad=n, p=[x, s_, z], W_tipik=w0, W_tepe=w1) for n, x, s_, z, w0, w1 in ISI],
    )
    A['soketler'] = kayit
    A['kontaklar'] = []
    A['kanallar'] = KANALLAR
    A['ray_cm'] = {}
    A['kutle_g'] = dict(karbon_boru=round(2 * (LON[-1][0] - LON[0][0]) * math.pi * (.3 ** 2 - .2 ** 2) * 1.6, 1),
                        petg_dugum_cember_esik=80, kulaklar=45, burun_paneli=15, vida_insert_miknatis=40, toplam=206)
    A['baglanti'] = moduller.kayit()
    o.anchors_save('iskelet', A)
    print("ISKELET: boru 2 x %.1f cm, dugum T0-T3, cember %d, kulak nesnesi %d, bos hacim %d" % (LON[-1][0] - LON[0][0], 2 * len(HOOPS), NK, len(hac)))
