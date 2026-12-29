# -*- coding: utf-8 -*-
"""kablo_duzeni.py - sadelestirilmis kablo duzeni, ON YERLESIM (YAPILACAKLAR.md, "Kablo sadelestirme"; olcum ve farklar: v3/kablo-duzeni.md).

Netlist'te `kablo_sade` kurulumu; KiCad kart cizimleri henuz eski duzende (kart kart fark: v3/kablo-duzeni.md). BAT_KABLO_DUZEN=eski eski duzeni kurar.
(T): veri sayfasinda bulunamayan, tahmini olcu.
"""
import copy
import math
import os

from mathutils import Vector

YENI = os.environ.get('BAT_KABLO_DUZEN', 'yeni') != 'eski'

# Kamera modulu: 55 x 50 mm (Orange Pi Zero 3 sinifi). Kat levhasinin ALTINDA, pilin arkasinda; parcalari asagi bakar. Kat ustune sigmiyor: hoparlor ile
# davlumbaz arasi 44 mm. Kalinliklar (T): kart 1,6, ag soketi 13,5, USB 7, pin basligi araligi 11,7 mm (dik duran 4'lu yuva 11,5).
MOD = dict(x=(-9.5, -4.0), s=(37.4, 42.4), alt=6.62, kart=.16, rj=(-5.20, 1.60, 2.1, 1.35))
FISK = dict(ust=5.45, kart=.16)                                  # fis ve besleme karti: modulun pin basligina takilir
FISK_SOK = (('KAMF_ORTAK', 'nf8e', -8.80), ('KAMF_SAG', 'nf4', -7.87), ('KAMF_ARKA', 'nf4', -7.17), ('KAM_GUC', 'mfv2', -6.41))      # on kenar; agizlar one bakar
YUVA = dict(x=(-10.15, -7.28), s=(20.2, 22.9), ust=6.47, kart=.16)      # yuva karti: 8'li giris altta yatik, on ve sol kameranin 4'lu disi yuvasi dik; hepsi bos modul yerinin (s 21,6-30) onunde
YUVA_UST = dict(x=(-8.75, -7.27), s=(20.32, 21.5), ust=8.1)       # iki yuvayi yukselten kucuk ust kart (pin basligiyla, (T)): kablolari bolmenin ve bos yerin ustunden gecer
YUVA_SOK = (('KAMY_ON', -8.35, 8.1), ('KAMY_SOL', -7.58, 8.1))      # ad, x, oturdugu kartin ustu
PENCERE = [(-8.80, -7.21, 20.27, 21.55), (-8.2, -4.9, 36.0, 37.27)]      # kat levhasinda acilan yerler: yuvalarin penceresi; modul fislerinin kablo centigi (baski derzi s 37,27'de biter)
KANAL_SAG = dict(x=(-9.35, -8.25), s=(24.2, 35.9), z=(5.35, 7.10))      # kat levhasiyla tek parca, alttan surulen kapakli
YUKARI = ('KAM_ETH', 'KAM_GUC', 'KAMF_ARKA', 'KAMF_SAG')                    # kablosu kat centiginden yukari cikan fisler
# Bos kalan hacimler, (ad, (x, s, z) kose, kose): pilin egik cikarken supurdugu ust on; sag ust salincak ile aksin tam sikismaya kadar supurdugu yer (olculdu: susp 0..1)
BOS = [('ALET_YOLU_BOS_YER', (-9.95, 21.6, 7.43), (-7.45, 30.0, 8.83)), ('PIL_CIKIS_UST', (-7.25, 20.0, 8.0), (-2.9, 33.4, 13.0)), ('YAY_SIKISMA_AKS_RR', (-10.6, 44.9, 3.0), (-3.0, 46.1, 7.15))]
for _ad, _s in (('RR', 44.15), ('FR', 13.05)):
    for _i in range(10):
        _x = 3.5 + .71 * _i
        BOS.append(('YAY_SIKISMA_SALINCAK_' + _ad, (-_x - .71, _s, 6.75), (-_x, _s + .9, 7.70 + .225 * (_x + .71 - 3.5))))
# on sag yay: susp 0..1, tam kirma iki yone; x dilimi, z alt ve ust (olculdu, 0,5 mm pay)
for _x, _z0, _z1 in ((-9.6, 5.0, 5.45), (-9.0, 4.6, 6.73), (-8.4, 4.3, 7.67), (-7.8, 4.05, 8.66), (-7.2, 4.55, 9.73), (-6.6, 5.6, 9.98), (-6.0, 6.6, 10.62), (-5.4, 7.6, 10.69)):
    BOS.append(('YAY_SIKISMA_YAY_FR', (_x, 9.75, _z0), (_x + .6, 12.05, _z1)))
ESKI_ZONE = ('F_PL', 'F_PR', 'R_PL', 'R_PR')                     # bu fisler F_EK / R_EK'in 8'lisine girdi

_tel = lambda boy, cap, buk: dict(boy_cm=boy, kanalda=False, tur='ince', demet_cap_mm=cap, bukulme_mm=buk, temas=2)
# ad: (sinif, aile, pim, kablo). Kollar da burada: fisi yok, ana kablodan ayrilir. Caplar (T)
KABLO = {
    'K_KAM': ('modul', 'nanofit_2', 8, _tel(14, 5.0, 25.0)),      # 2 veri cifti + 2 x 5 V + 2 x toprak
    'K_ETH': ('modul', 'rj45', 8, _tel(20, 3.0, 15.0)),           # ince ag kablosu
    'K_ON': ('saha', 'nanofit_1', 4, _tel(30, 3.0, 15.0)), 'K_SAG': ('saha', 'nanofit_1', 4, _tel(8, 3.0, 15.0)),
    'K_SOL': ('saha', 'nanofit_1', 4, _tel(30, 3.0, 15.0)), 'K_ARKA': ('saha', 'nanofit_1', 4, _tel(28, 3.0, 15.0)),
    'F_EK': ('modul', 'nanofit_2', 8, _tel(13, 3.5, 17.5)), 'R_EK': ('modul', 'nanofit_2', 8, _tel(16, 3.5, 17.5)),
    'YL_P1': ('modul', 'nanofit_1', 4, _tel(8, 2.6, 13.0)), 'YR_P1': ('modul', 'nanofit_1', 4, _tel(8, 2.6, 13.0)),
    'J_HALL': ('sasi', 'nanofit_1', 4, _tel(12, 2.6, 13.0)),
}
KOL = {'F_PL': 2.2, 'F_PR': 2.2, 'R_PL': 2.2, 'R_PR': 2.2, 'YL_P2': 2.2, 'YR_P2': 2.2, 'J_ISIM': 1.9}      # kol: cap mm
CIKAN = ('K_USB1', 'K_USB2')
BOLLUK = {'K_SAG': 2.0, 'K_SOL': 2.0}     # cm, modeldeki boya eklenir: fis yan modul 1 cm disaridayken takilir (olculdu), fis yolu 1 cm


def netlist(NL):
    """Netlist'in bellekteki kopyasina yeni duzeni uygular."""
    f = {q['ad']: q for q in NL['fisler']}
    for ad in CIKAN:
        f.pop(ad, None)
    for ad, (sinif, aile, pim, kablo) in KABLO.items():
        q = f.get(ad) or dict(copy.deepcopy(f['K_ARKA']), ad=ad)
        q.update(sinif=sinif, aile=aile, pim=pim, kablo=kablo)
        if ad in ('K_KAM', 'K_ETH'):
            q['not'] = {'K_KAM': 'on ve sol kameranin ortak kablosu; iki veri cifti, iki tel 5 V, iki tel toprak', 'K_ETH': 'kamera modulunden Pi’ye ag kablosu'}[ad]
            q['takma'] = 'tezgah'
        f[ad] = q
    for ad, cap in KOL.items():
        f[ad].update(aile='kol', kablo=_tel(6, cap, cap * 5))
    NL['fisler'] = list(f.values())


def bant_ac(bant):
    """Levha seritlerinden PENCERE'leri cikarir. bant: [(s0, s1, [(x0, x1)])]"""
    for x0, x1, s0, s1 in PENCERE:
        out = []
        for a, b, xs in bant:
            for p, q in ((a, min(b, s0)), (max(a, s0), min(b, s1)), (max(a, s1), b)):
                if q - p > 1e-6:
                    ic = p >= s0 - 1e-6 and q <= s1 + 1e-6
                    out.append((p, q, [iv for u, v in xs for iv in ((u, min(v, x0)), (max(u, x1), v)) if iv[1] - iv[0] > .02] if ic else xs))
        bant = out
    return bant


def _kutu(g, x, s, z, mat):
    from ortak import Q
    g.box(Q((x[0] + x[1]) / 2, (s[0] + s[1]) / 2, (z[0] + z[1]) / 2), (x[1] - x[0], s[1] - s[0], z[1] - z[0]), mat)


MOD_VIDA = [(-9.2, 37.75), (-6.35, 37.75), (-9.2, 42.05), (-4.3, 42.05)]      # delik yerleri (T)
YUVA_VIDA = [(-9.85, 22.55), (-7.85, 22.55)]


def levha(g, KZ, F):
    """Kat levhasiyla tek baski: modulun ve yuva kartinin dikmeleri, sag kanal."""
    from ortak import Q
    for v, z in [(q, MOD['alt'] + MOD['kart']) for q in MOD_VIDA] + [(q, YUVA['ust']) for q in YUVA_VIDA]:
        g.cyl(Q(*v, (KZ - .28 + z) / 2), .29, KZ - .28 - z, F, seg=16)
        g.cyl(Q(*v, z + .15), .14, .3, 'brass', seg=8)
    x, s, (z0, z1) = KANAL_SAG['x'], KANAL_SAG['s'], KANAL_SAG['z']
    for a in ((x[0], x[0] + .12), (x[1] - .12, x[1])):
        _kutu(g, a, s, (z0, z1 + .02), F)


def kartlar(coll, soket, KZ):
    """Kamera modulu, fis ve besleme karti, yuva karti, kanal kapagi."""
    import moduller
    import tutucu as tt
    from demet import FIS
    from ortak import G, Q
    X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    (x0, x1), (s0, s1), za = MOD['x'], MOD['s'], MOD['alt']
    g = G("kamera_modulu", coll)
    _kutu(g, (x0, x1), (s0, s1), (za, za + MOD['kart']), 'pcb_blue')
    rx, rw, rd, rh = MOD['rj']
    _kutu(g, (rx - rw / 2, rx + rw / 2), (s0, s0 + rd), (za - rh, za), 'silver')      # ag soketi: agzi one bakar
    soket(g, 'KAM_ETH', 'rj45', Q(rx, s0, za - rh / 2), -Y, Z, ciz=False)
    _kutu(g, (-7.9, -6.4), (s1 - 1.5, s1), (za - .7, za), 'silver')                    # USB-A
    _kutu(g, (-9.3, -8.4), (s1 - .75, s1), (za - .32, za), 'silver')                   # USB-C
    # islemci sogutucusu: yonga ustunden arkaya uzayan L taban + kanatlar, 10 mm. Hesap (kaba, 40 C hava, 2,3 W, T): 14 x 14 x 5 mm parcayla fan bozukken ~95 C, bununla ~79 C (sinir 85)
    for kx, ks in (((-7.6, -4.1), (39.65, 40.8)), ((-6.2, -4.85), (40.8, 43.4))):
        _kutu(g, kx, ks, (za - .2, za), 'alu')
        for i in range(int((kx[1] - kx[0]) / .35) + 1):
            _kutu(g, (kx[0] + .35 * i, kx[0] + .35 * i + .1), ks, (za - 1.0, za - .2), 'alu')
    for s_ in (39.0, 40.6):
        _kutu(g, (-9.35, -8.85), (s_ - .6, s_ + .6), (FISK['ust'], za), 'chip')        # pin basligi: iki kart arasi
    g.done()
    g = G("kamera_fis_karti", coll)
    zu = FISK['ust']
    zk = (zu - FISK['kart'], zu)
    _kutu(g, (x0, rx - rw / 2 - .1), (s0, 41.0), zk, 'pcb_black')                      # ag soketinin kosesi bos
    _kutu(g, (-7.9, -6.8), (39.2, 40.2), (zu - .3, zu - .16), 'chip')                  # dusurucu; dort anahtar ve veri korumasi arkasinda
    for ad, tip, x in FISK_SOK:
        h = FIS[tip]['sok'][2]
        if tip == 'mfv2':
            soket(g, ad, tip, Q(x, s0, zu + .32), -Y, Z, govde=(.80, .90, .64))
        elif tip == 'nf4':
            soket(g, ad, tip, Q(x, s0, zu + FIS[tip]['sok'][0] / 2), -Y, X)            # dik durur: on kenara dar yuzuyle sigar
        else:
            soket(g, ad, tip, Q(x, s0, zu + h / 2), -Y, Z)
    g.done()
    for i, v in enumerate(MOD_VIDA):
        tt.bagla(coll, 'v_kamk_%d' % (i + 1), 'kamera_modulu', 'deck_plate', Q(*v, za + MOD['kart']), Z, 'M2x5', 'tezgah', t=.16, not_='alttan, levhanin dikmesindeki inserte; delik yeri modul gelince olculur')
    moduller.tutucu('g_kamf', 'gecme', 'kamera_fis_karti', 'kamera_modulu', (-9.1, 39.8, zu), (0, 0, 1), 'modulun pin basligina alttan gecer', 'tezgah')
    g = G("kamera_yuva_karti", coll)
    zu = YUVA['ust']
    _kutu(g, YUVA['x'], YUVA['s'], (zu - YUVA['kart'], zu), 'pcb_black')
    zy = YUVA_UST['ust']
    _kutu(g, YUVA_UST['x'], YUVA_UST['s'], (zy - .16, zy), 'pcb_black')
    _kutu(g, (YUVA_UST['x'][0] + .1, YUVA_UST['x'][1] - .1), (21.0, 21.45), (zu, zy - .16), 'chip')      # pin basligi: iki kart arasi
    for ad, x, zs in YUVA_SOK:
        a_ = math.radians(10 if ad == 'KAMY_ON' else 0)                                # on yuva 10 derece iceri doner: kablo camurluk astarina degmez
        soket(g, ad, 'nf4', Q(x, 20.875, zs + 1.0), Z, Vector((math.cos(a_), math.sin(a_), 0)), govde=(1.094, 1.0, .634))
        _kutu(g, (x - .16, x + .16), (21.7, 22.15), (zu, zu + .12), 'fuse')            # kendini sifirlayan sigorta
    soket(g, 'KAMY_ORTAK', 'nf8e', Q(-8.80, YUVA['s'][1], zu - YUVA['kart'] - FIS['nf8e']['sok'][2] / 2), Y, -Z)
    g.done()
    for i, v in enumerate(YUVA_VIDA):
        tt.bagla(coll, 'v_kamk_%d' % (i + 5), 'kamera_yuva_karti', 'deck_plate', Q(*v, zu), Z, 'M2x5', 'tezgah', t=.16, not_='alttan, levhanin dikmesindeki inserte')
    x, s, (z0, _z1) = KANAL_SAG['x'], KANAL_SAG['s'], KANAL_SAG['z']
    g = G("kanal_sag_kapak", coll)
    _kutu(g, x, s, (z0 - .10, z0), 'plastic')
    g.done()
    moduller.tutucu('g_kanal_sag_kapak', 'gecme', 'kanal_sag_kapak', 'deck_plate', (x[0] + .06, sum(s) / 2, z0), (0, 0, 1), 'alttan gecen kapak', 'tezgah')


# ----------------------------------------------------------------------------
# Kablo kanallari (model 3.6, YAPILACAKLAR: kablo-kanal-plani.md). Her kanal bagli oldugu parcayla tek baski; sag ust kanal ayri baski, boruya yapisir.
# hucre: (a, b, cap cm, acik yuz): a -> b duz yuva, (x, s, z). Acik yuzde dudaklar kabloyu tutar; kol, kanaldan acik yuzden cikar.
# kablo: kod -> (hucre no, yuvaya oturan bolumun iki ucu); kok: tasiyiciya inen kollarin a'dan uzakligi (cm); kok_yer: kolun yuva eksenine gore baslangici (yoksa taban)
# Arka ust ve sol kat alti kanallari denendi, konmadi: gerekce ve sayilar kablo-duzeni.md
# ----------------------------------------------------------------------------
PAY_K, DUVAR = .10, .12                                           # yuva = kablo capi + 1 mm; duvar 1,2 mm
KANALLAR = {
    'kanal_on': dict(ev='carrier_front', hucre=[((3.4, 6.35, 5.1), (8.4, 6.35, 5.1), .26, (0, -1, 0))],
                     kablo={'F_P1': (0, -.9, 4.7)}, kok=[(0, 1.2)]),
    'kanal_sag_ust': dict(ev='frame_tubes', ayri=True, hucre=[((-7.87, 25.2, 9.55), (-7.87, 32.4, 9.55), .30, (1, 0, 0)), ((-8.55, 25.2, 9.55), (-8.55, 32.4, 9.55), .35, (-1, 0, 0))],
                          kablo={'K_SAG': (0, 6.8, .3), 'X3R': (1, .6, 6.8)}, kok=[(0, .6), (0, 3.6), (0, 6.6)], kok_yer=(-.40, 0, .34)),
    # sol ek boru sirasinin altinda, disa acik
    'kanal_sira': dict(ev='frame_sira', hucre=[((9.15, 22.8, 8.95), (9.15, 28.4, 8.95), .35, (1, 0, 0))], kablo={'X3L': (0, .2, 6.1)}, kok=[(0, .4), (0, 2.6), (0, 5.0)], kok_yer=(0, 0, .3)),
    # ESC'nin ustunden gecen direksiyon koprusu: tabani kabloyu donen orta milden ayirir. ESC sinyali burada DEGIL: ikinci yuva ESC'yi 0,8 C, motoru 0,9 C isitiyordu (tools/hava_benzetim.py)
    # Donusten sonraki kisa yuva kabloyu gerilse de mile degdirmez; milin yanindan inen ayak sasi plakasinin 0,3 mm ustunde biter: braket kalkarken takilmaz, kopru bastirilinca plakaya oturur
    'kanal_guc': dict(ev='guc_braket', hucre=[((-.35, 23.2, 6.6), (1.55, 23.2, 6.6), .25, (0, 0, 1)), ((-1.68, 22.15, 6.06), (-1.68, 21.7, 5.83), .25, (-1, 0, 0))], kablo={'J_STEER': (0, 1.9, 0)}, kok=[], bag=(2.9, 26.4, 6.15),
                      ek=[((-1.0, 23.2, 6.2), (3.1, 23.2, 6.2), .45, .3), ((2.9, 23.0, 6.15), (2.9, 26.45, 6.15), .45, .3), ((-1.05, 23.35, 6.12), (-1.25, 21.7, 5.85), .45, .3), ((-1.25, 22.4, 6.05), (-1.25, 22.4, 1.53), .5, .5)]),
    # braketin dis yuzunde: motor karti kablosu
    'kanal_guc_dis': dict(ev='guc_braket', hucre=[((8.77, 25.7, 6.3), (8.77, 27.5, 6.3), .36, (1, 0, 0))],
                          kablo={'K_MOTOR': (0, 0, 1.8, 'yol')}, kok=[(0, .3), (0, 1.5)]),
    # kat levhasinda, ANA KART ile Pi arasinda
    'kanal_kat': dict(ev='deck_plate', hucre=[((-2.1, 37.55, 8.85), (-3.9, 37.55, 8.85), .24, (0, 0, 1))], kablo={'K_PI': (0, -.4, 1.8)}, kok=[(0, .4), (0, 1.4)]),
}
KSER = {}                                                         # kod -> (kanal adi, duz seridin iki ucu; serit kanaldan once baslayabilir)
YUVADA = {}                                                       # kod -> seridin gercekten yuvanin icinde kalan bolumu (tutma yalniz burada sayilir)
if not YENI or os.environ.get('BAT_KANAL') == '0':
    KANALLAR = {}
elif os.environ.get('BAT_KANAL'):                                 # deneme: yalniz bu kanallar
    KANALLAR = {k: v for k, v in KANALLAR.items() if k in os.environ['BAT_KANAL'].split(',')}


def kanallar(coll, eng):
    """Kanallari kurar, engel agacina ekler (kendi kablolari icin de engeldir: duvara giren yol kabul edilmez), degdikleri yabanci parcayi yazar."""
    from mathutils.bvhtree import BVHTree
    import moduller
    import ortak as o
    from ortak import G, Q
    for ad, kn in KANALLAR.items():
        g = G(ad, coll)
        eksen = []
        for a, b, cap, ac in kn['hucre']:
            a, b, ac = Q(*a), Q(*b), Vector(ac)
            y, L, w = (b - a).normalized(), (b - a).length, cap + PAY_K
            yan, tb = y.cross(ac).normalized(), kn.get('taban', DUVAR)
            R = _don(yan, y, ac)
            m = (a + b) / 2
            g.box(m - ac * (w / 2 + tb / 2), (w + 2 * DUVAR, L, tb), 'plastic2', rot=R)
            for sg in (-1, 1):
                g.box(m + yan * sg * (w / 2 + DUVAR / 2), (DUVAR, L, w + .02), 'plastic2', rot=R)
                n = max(2, int(L / 2.0) + 1)
                for i in range(n):                                # dudak: 2 cm'de bir, 4 mm; yuva agzini iki yandan %18 daraltir
                    q = a + y * (.2 + (L - .4) * i / (n - 1))
                    g.box(q + yan * sg * (w / 2 + DUVAR / 2 - w * .09) + ac * (w / 2 + .03), (w * .18 + DUVAR, .4, .06), 'plastic2', rot=R)
            eksen.append((a, y, ac, w))
        for p_, q_, en_, h_ in kn.get('ek', ()):                  # yuvalari birbirine baglayan taban serit
            g.bar(Q(*p_), Q(*q_), en_, h_, 'plastic2')
        ev_t = BVHTree.FromPolygons(eng._vs, [f for f, n in zip(eng._fs, eng.adlar) if n.startswith(kn['ev'])])
        ilk = None
        for h, t in kn['kok']:
            a, y, ac, w = eksen[h]
            c = a + y * t + (Vector(kn['kok_yer']) if 'kok_yer' in kn else -ac * (w / 2 + DUVAR / 2))
            en = None
            for sg in range(-6, 7):                               # kokun yeri +-1,2 cm kayabilir: en kisa ve temiz kol
                p = c + y * sg * .2
                for loc, nor, i_, d in ev_t.find_nearest_range(p, 3.5):
                    v = loc - p
                    if v.length < .05 or 'kok_yer' not in kn and v.normalized().dot(ac) > .2 or any(
                            (lambda q_: q_[0] is not None and not eng.adlar[q_[2]].startswith(kn['ev']))(eng.bvh.find_nearest(p + v * (k / 8), .22)) for k in range(9)):
                        continue
                    if en is None or d + .05 * abs(sg) < en[0]:
                        en = (d + .05 * abs(sg), p.copy(), loc.copy())
            if en is None:
                print("  KANAL %s: %.1f cm'de koke yol yok" % (ad, t))
                continue
            _d, p, loc = en
            g.bar(p, loc + (loc - p).normalized() * (.0 if kn.get('ayri') else .025), .4, .3, 'plastic2')
            ilk = ilk or loc
            print("  KANAL %s kok: %.1f mm, (%.2f, %.2f, %.2f)" % (ad, 10 * (loc - p).length, loc.x, o.s_of(loc), loc.z))
        ob = g.done()
        vs, fs = [v.co.copy() for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons]
        T = BVHTree.FromPolygons(vs, fs)
        print("KANAL %s: %d yuva, %.1f cm; degdigi: %s" % (ad, len(kn['hucre']), sum((Q(*b) - Q(*a)).length for a, b, _c, _d in kn['hucre']), sorted({eng.adlar[j] for _i, j in T.overlap(eng.bvh)})))
        if ilk is None:                                           # kolsuz: tabani tasiyicinin yuzune oturur
            a, y, ac, w = eksen[0]
            ilk = ev_t.find_nearest(Q(*kn['bag']) if 'bag' in kn else a + y * 2.0 - ac * (w / 2 + kn['taban']))[0]
        nk = [round(c, 3) for c in (ilk.x, o.s_of(ilk), ilk.z)]
        moduller.tutucu('k_' + ad, 'yapistirma', ad, kn['ev'], nk, [round(-c, 3) for c in eksen[0][2]] if not kn.get('ayri') else [0, 0, 1],
                        'ayri baski: kollari karbon boruya epoksiyle yapisir' if kn.get('ayri') else 'tek baski: %s parcasinin kendi kablo kanali' % kn['ev'], 'tezgah',
                        **({} if kn.get('ayri') else dict(butunlesik=True, arayuz=nk)))
        n0 = len(eng._vs)
        eng._vs += vs
        eng._fs += [[n0 + i for i in f] for f in fs]
        eng.adlar += [ad] * len(fs)
        for kod, (h, t0, t1, *yol) in kn['kablo'].items():
            a, y, _ac, _w = eksen[h]
            if not yol:                                           # 'yol': yuva kablonun zaten duz giden bolumunu sarar, yol tarifi degismez
                KSER[kod] = (ad, [a + y * t0, a + y * t1])
            L = (Q(*kn['hucre'][h][1]) - a).length
            YUVADA[kod] = [a + y * max(0.0, min(L, t)) for t in (t0, t1)]
    eng.bvh = BVHTree.FromPolygons(eng._vs, eng._fs)


def _don(x, y, z):
    from mathutils import Matrix
    return Matrix((x, y, z)).transposed()


def kanalda_mi(kod, p):
    """Kablonun p noktasi kendi kanalindaki yuvada mi?"""
    if kod not in YUVADA:
        return False
    a, b = YUVADA[kod]
    t = max(0.0, min(1.0, (p - a).dot(b - a) / (b - a).length_squared))
    return (a + (b - a) * t - p).length < .08
