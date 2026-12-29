"""3. tur: gercek tutucular. Vida ayri nesne (vida_<parca>_<n>), iskelette pirinc insertli kulak, parcada pabuc.

Temas duzlemi `p` noktasindan gecer, normali `e` (vidanin ilerledigi yon):
  pabuc (parca)  : p - e*t .. p        (vida basi p - e*t'de oturur)
  kulak (karsi)  : p .. p + e*L        (icinde pirinc insert)
Iki parca p'de sifir boslukla degdigi icin § 8.1 (<= 0.3 mm) yapidan saglanir. Koordinatlar model (Blender) uzayi.
"""
from mathutils import Vector

import moduller as M
import ortak as o
from ortak import G

OLCU = {'M3': (.15, .275, .30, .23, .50), 'M2.5': (.125, .225, .25, .20, .40), 'M2': (.10, .19, .20, .16, .35)}   # govde r, bas r, bas h, insert r, insert L
F = 'petg_frame'


def _xsz(p):
    return (p.x, o.s_of(p), p.z)


import re as _re
SIYAH = _re.compile(r'^(kanat|side|deck|tail|haunch|nose|bumper|airbrake|hood_nose|service|alt)_')


def vida(coll, ad, p, e, olcu='M3x8', t=.25, havsa=False, mat='steel'):
    """vida_<ad> nesnesi. havsa: bas yuzeyle ayni duzeyde (disaridan gorunen yerde mat siyah)."""
    p, e = Vector(p), Vector(e).normalized()
    cap, boy = olcu.split('x')
    r, rb, hb, _ri, _li = OLCU[cap]
    L = float(boy.split()[0].replace(',', '.')) / 10.0
    if havsa or SIYAH.match(ad):                         # gorunen yerdeki vidalar siyah oksit
        mat = 'vida_siyah'
    g = G("vida_" + ad, coll)
    if havsa:
        g.cyl(p - e * (t - hb / 4), rb, hb / 2, mat, d=e, seg=12, r2=r)
    else:
        g.cyl(p - e * (t + hb / 2), rb, hb, mat, d=e, seg=12)
        g.cyl(p - e * (t + hb + .01), rb * .5, .02, 'chip', d=e, seg=6)          # alyan yuvasi
    g.rod(p - e * t, p + e * (L - t), r, mat, seg=8)
    g.done()
    return "vida_" + ad


def kulak(g, p, e, kok=None, olcu='M3', L=.6, mat=F, w=.55, h=.4, r=None):
    """Karsi parcadaki (iskelet) kulak: insertli gobek + koke giden kol."""
    p, e = Vector(p), Vector(e).normalized()
    _r, _rb, _hb, ri, li = OLCU[olcu]
    g.cyl(p + e * (L / 2), r or ri + .2, L, mat, d=e, seg=14)
    g.cyl(p + e * (li / 2 + .002), ri, li, 'brass', d=e, seg=10)
    if kok is not None:
        a = p + e * (L / 2)
        if (Vector(kok) - a).length > .05:
            g.bar(a, Vector(kok), w, h, mat)


YUVA_R = {'M3': .20, 'M2.5': .17, 'M2': .14}                  # isi somunu deliginin yaricapi (tools/somun_et.py -> SOMUN ile ayni)
ET = .16                                                     # somun cevresinde en az et; denetimin esigi 1,2 mm (tools/somun_et.py)


def dikme(g, p, e, L, olcu='M3', mat=F, ust=None, koni=.06, kirp=None, seg=12):
    """Kart dikmesi: ucu p'de (kartin alti), e yonunde L uzar, icinde isi somunu. ust: uctaki yaricap (kartin bakir yasak bolgesi); koni boyunca tam ete genisler.
    kirp: (dunya yonu, mm uzaklik): o yanda komsu bacak / kart kenari icin duz yuz."""
    import math
    p, e = Vector(p), Vector(e).normalized()
    r, (_r, _rb, _hb, ri, li) = (YUVA_R[olcu] + ET) / math.cos(math.pi / seg), OLCU[olcu]      # cokgenin DUZ yuzunde de tam et kalir
    u = e.orthogonal().normalized()
    w = e.cross(u)

    def halka(z, r_):
        out = []
        for i in range(seg):
            d = u * math.cos(2 * math.pi * i / seg) + w * math.sin(2 * math.pi * i / seg)
            k = d.dot(Vector(kirp[0])) if kirp else 0
            out.append(p + e * z + d * (min(r_, kirp[1] / 10 / k) if k > .05 else r_))
        return out
    if ust:
        g.loft(halka(0, ust), halka(koni, r), mat, yumusak=True)
    g.loft(halka(koni - .002 if ust else 0, r), halka(L, r), mat, yumusak=True)
    g.cyl(p + e * (min(li, L) / 2 + .002), ri, min(li, L), 'brass', d=e, seg=10)


def pabuc(g, p, e, kok=None, olcu='M3', t=.25, mat='carrier', w=.55, h=None, r=None, yarik=0.0):
    """Parcadaki pabuc: delikli pul + koke giden kol. yarik: ayar yarigi yonunde uzama (cm)."""
    p, e = Vector(p), Vector(e).normalized()
    _r, rb, _hb, _ri, _li = OLCU[olcu]
    g.cyl(p - e * (t / 2), r or rb + .18, t, mat, d=e, seg=14)
    if kok is not None:
        a = p - e * (t / 2)
        if (Vector(kok) - a).length > .05:
            g.bar(a, Vector(kok), w, h or t, mat)


def pim(g, p, e, L=.5, r=.15, mat='steel'):
    """Konum pimi (karsi parcada sabit, e yonunde parcanin deligine girer)."""
    p, e = Vector(p), Vector(e).normalized()
    g.cyl(p - e * (L / 2 - .1), r, L, mat, d=e, seg=10, r2=r * .6)


def kayit(id, tur, parca, karsi, p, e, olcu="M3x8", asama="arac", **ek):
    p, e = Vector(p), Vector(e)
    return M.tutucu(id, tur, parca, karsi, _xsz(p), (e.x, e.y, e.z), olcu, asama, **ek)


def bagla(coll, id, parca, karsi, p, e, olcu='M3x8', asama='arac', t=.25, havsa=False, mat='steel', **ek):
    """Vida nesnesi + kayit. id 'v_on_1' -> nesne 'vida_on_1'."""
    ad = vida(coll, id[2:] if id.startswith('v_') else id, p, e, olcu, t=t, havsa=havsa, mat=mat)
    return kayit(id, 'vida', parca, karsi, p, e, olcu, asama, vida=ad, t_cm=round(float(t), 3), **ek)


# ----------------------------------------------------------------------------
# 3. tur ortak olculer (x, s, z cm). Kartlar: elektrik/netlist.json -> kartlar
# ----------------------------------------------------------------------------
GUC = dict(x=(1.7, 7.7), s=(27.2, 37.1), z=7.06)               # GUC KARTI ust yuzu (60 x 99 mm), sasi braketinde
# X0 = Molex Mini-Fit BMI 2x12, uzun ekseni s boyunca. Kart arasi SDA-42385 sayfa 2: 15,24 mm +1,27/-0 (dort temas noktasi icin sapma <= 0,51) -> 15,5 mm.
# disi 42385 (GUC KARTI): 57,6 x 9,6 mm, karttan 11,3 mm; erkek 42440 (ANA KART): 59,4 x 15,0 mm, karttan 14,1 mm; pim ucu agizdan 4,8 mm iceride
X0 = dict(x=4.7, s=31.02, L=5.94, W=1.5, aralik=1.55, h_erkek=1.41, h_disi=1.134, disi_L=5.16, disi_W=.90, flans=.244, pim=.93)
ANA = dict(x=(-1.5, 7.5), s=(22.2, 34.2), z=GUC['z'] + X0['aralik'] + .16)       # ANA KART ust yuzu (ESP32-S3 tasiyicisi, 120 x 90 mm) = 8.77
PI_C = (-0.15, 40.6)                                           # Pi 5 merkezi: katin arka dilinde, ANA KART'in yaninda (USB sola / kanala bakar)
KAT_Z = 7.4                                                    # kat levhasi ust yuzu (3 mm)
KAPAK_PIL = dict(x=(-7.4, -1.70), s=(18.6, 34.3), cep_x=(-4.5, 1.3), cep_s=(33.1, 37.3))    # kat levhasindaki pil agzi + pil fisi cebi
KAT_ASKI = [(10.9, 20.6), (-10.9, 20.6), (10.9, 35.9), (-10.9, 35.9), (9.85, 30.6), (-9.85, 30.6)]   # kat -> iskelet M3 (alttan)
KAT_ASKI_DIREK = 9.25                                          # orta iki askinin (x 9,85) ust diregi: 6 mm iceride, disinda serit kabloya 16 mm yer; alttaki diregin disindan yan kartin arka sensor kablosu gecer
KAT_ASKI_ON = [(3.5, 18.05), (-6.7, 18.05)]                      # kat yarimadasinin (pil agzi ile GUC KARTI agzi arasi) on askilari: T1 kirisinden inen iki direk, M3 alttan. Bunlarsiz yarimada yalniz ANA KART'a asiliydi
PORT_VIDA = [(1.55, -1.2), (-1.55, -1.2)]                          # port karti vidalari (x, s - s0): isik cercevesinin 6 mm onunde, X5 soketi (x >= 1,97) ile kamera (|x| <= 1,25) arasinda
FREN_VIDA = (-3.5, 49.62, 9.30)                                   # sabit hava freni vidasi (x, s, z), eksen -s; O6 tornavida yolu z 9,0-9,6'da arkaya bos kalir
X0_DIREK = [(2.24, 31.14), (6.90, 31.14)]                         # X0'in iki yaninda (22 - 25 mm) direkler: ANA KART'i ve sokum kolunun yataklarini ayni M3 vida tutar
# X0 sokum kolu (elektronik.sokum): U kol iki iticiyi GUC KARTI'na bastirir, tepkisini yataklardan X0_DIREK vidalariyla ANA KART alir. Kat levhasi yolun disinda.
# Iticiler braketin iki dik duvarinin ustunde (sasi.py: dayama). Kol 64 derece doner, itici 10,4 mm iner (0,5 mm bosluk): fis 9,9 mm'de tamamen ayrilir.
# Tutamak F6 sigortasinin (ustu karttan 18 mm, s 26,03) onunde: kol kalkarken arka alt kosesi 0,4 mm geriye suruklenir, pay 1,4 mm. x7_oyuk (s, z): sol kolun on ucunun alti
# X7 fisinin ustunde yuksek (fis kartla 4,8 mm geriye geldi). Yer: sol kol ESP32 (x 5,85) ile X7 kablosu (x 6,23) arasinda; donerken body_side_L'nin kaput agzina (x 6,55) girmez. Sag kol ve tutamak 5 V dusuruculerin (11 mm) ustunden gecer.
SOKUM = dict(pivot=(30.5, 9.97), aci=32.0, a=1.0, burun=.30, itici={'L': 6.16, 'R': 2.90}, itici_s=31.36, itici_r=.25, uc=7.11, gobek={'L': (5.93, 6.432), 'R': (2.618, 3.15)},
             yanak={'L': (6.46, 7.15), 'R': (1.92, 2.59)}, ayak={'L': (5.93, 7.15), 'R': (1.92, 3.28)}, kol={'L': (5.93, 6.18), 'R': (2.68, 3.13)},
             kol_z={'L': (9.35, 10.35), 'R': (9.98, 10.70)}, x7_oyuk=(26.2, 9.50), tutamak=(25.15, 25.85), mil_r=.20, gobek_r=.38)
X0_PIM = [(0.7, X0['s']), (8.7, X0['s'])]                          # konik kilavuz pimler (O5 mm), fisten >= 8 mm once girer; soldaki ANA KART'taki O8 delikten gecer
X0_PIM_UC = 9.0                                                # pim ucu z: kat burcuna (alt yuz 7.10) 19 mm kala girer, fis son 9,9 mm'de gecer
ON_YARIK = dict(x=(2.1, 8.1), s=(23.2, 26.9))                  # kat levhasinda GUC KARTI on kenar fislerinin kablolari icin yarik
HAVA_VIDA = [(4.3, 16.2, 10.58), (-4.3, 16.2, 10.58)]          # hava modulu -> T1 kirisinin ust yuzu (ustten M3; insert kiriste)
ZR = dict(x=(-3.0, 5.0), z=(4.35, 9.05), s=49.3)               # ZONE_R (80 x 47 mm): arka perdenin on yuzunde DIK; ust yuzu (bilesen) one bakar, s = kart on yuzu
ARKA_KIRIS = dict(s=(49.2, 49.6), z=(9.1, 9.5), hx=7.35)        # arka tasiyici enine kirisi
KANAL = dict(on=dict(x=(7.2, 8.3), z=(9.0, 9.95), s=(10.2, 17.2)), orta=dict(x=(7.2, 8.3), z=(9.0, 9.95), s=(20.9, 35.6)),
             arka=dict(x=(7.2, 8.3), z=(9.0, 9.95), s=(36.2, 45.6)))         # sol boyuna kirisin altinda tek hat kablo teknesi (3 baski parcasi): taban + dis duvar + gecme kapak, ic yan acik


# ----------------------------------------------------------------------------
# Sabit panellerin tutuculari: (panel, tur, karsi, x, s, z, eksen, ek). Sol yan; '_S' ile bitenler aynalanir.
#   z = ('ust', d): o noktada dis yuzeyin d kadar alti (kapak dudaginin altinda: kapak kapaliyken gorunmez)
#   x = ('yan', d): o (s, z)'de yan duvarin ic yuzunden d kadar iceride
# Vida ekseni = takma yonu. Panel pabucu vidanin bas tarafinda, karsi parcadaki insertli kulak uc tarafinda.
# ----------------------------------------------------------------------------
_U = ('dudak', .25)          # havsa basli vida panelin kendi dudagini sikar: bas dudagin ust yuzunde, kapak acikken tornavida dogrudan girer
_P = ('ust', .85)            # konum pimi: dudagin altinda
PANEL_TABLO = [
    ('side_S', 'vida', 'frame', 7.3, 28.95, _U, (0, 0, -1), {}),               # pil agzi (s 20-28) bos kalir: iki vida da agzin arkasinda, onu cember pimi tutar
    ('side_S', 'vida', 'frame', 7.3, 31.9, _U, (0, 0, -1), {}),
    ('side_S', 'pim', 'frame_hoops', ('yan', .5), 20.2, 5.2, (-1, 0, 0), {}),
    ('side_S', 'pim', 'frame_hoops', ('yan', .5), 35.9, 5.2, (-1, 0, 0), {}),
    ('nose_S', 'vida', 'frame', 7.3, 16.7, _U, (0, 0, -1), {}),
    ('nose_S', 'vida', 'frame', 9.95, 6.2, _U, (0, 0, -1), dict(koridor='body_nose')),            # teker zarfinin onunde (10.6'da tam kirma + sikismada tekere 3.5 mm giriyordu)
    ('nose_S', 'pim', 'frame', 9.0, 18.2, _P, (0, 0, -1), {}),
    ('haunch_S', 'vida', 'frame', 7.15, 38.5, _U, (0, 0, -1), {}),
    ('haunch_S', 'vida', 'frame', 7.25, 45.2, _U, (0, 0, -1), {}),
    ('haunch_S', 'pim', 'frame', 8.6, 41.3, ('ust', 1.2), (-1, 0, 0), {}),        # omuz yandan surulur: pim de yatay
    ('tail_C', 'vida', 'carrier_rear', 4.3, 50.85, _U, (0, 0, -1), {}),
    ('tail_C', 'vida', 'carrier_rear', -4.3, 50.85, _U, (0, 0, -1), {}),
    ('tail_C', 'pim', 'carrier_rear', 4.9, 52.1, ('ust', .8), (0, 0, -1), {}),
    ('tail_C', 'pim', 'carrier_rear', -4.9, 52.1, ('ust', .8), (0, 0, -1), {}),
    ('tail_S', 'vida', 'carrier_rear', 6.6, 50.85, _U, (0, 0, -1), {}),
    ('tail_S', 'vida', 'carrier_rear', 11.6, 51.95, ('ust', .3), (.02, -.42, -.91), dict(havsa=True, neden='kuyruk kosesinin ustunde kapak yok: ikinci vida disaridan, mat siyah havsa basli')),
    ('tail_S', 'pim', 'carrier_rear', 9.3, 51.8, ('ust', .8), (0, 0, -1), {}),
    ('bumper_R', 'vida', 'carrier_rear', 3.6, 51.9, 4.25, (0, 0, -1), dict(kok=(3.6, 53.3, 4.5))),      # kol yatay: en yakin yuzeye inen kolu tasiyicinin kulagi (ust z 4,25) kesiyor, pul havada kaliyordu
    ('bumper_R', 'vida', 'carrier_rear', -3.6, 51.9, 4.25, (0, 0, -1), dict(kok=(3.6, 53.3, 4.5))),
    ('bumper_R', 'pim', 'carrier_rear', 0.0, 51.9, 3.9, (0, -1, 0), {}),          # arkadan surulur
    ('bumper_RS', 'vida', 'carrier_rear', 10.0, 51.9, 9.0, (0, 0, -1), dict(koridor='body_haunch')),       # tornavida omuzun arka dudagindaki D7 delikten iner (kuyruk paneli sonra kapatir)
    ('bumper_RS', 'vida', 'carrier_rear', 12.5, 51.9, 9.0, (0, 0, -1), dict(koridor='body_haunch')),
    ('bumper_RS', 'pim', 'carrier_rear', 6.4, 52.0, 3.9, (-.7071, -.7071, 0), dict(kok=(7.2, 53.2, 3.6), kulak_kok=((4.9, 49.75, 4.4), (-2.9, 49.75, 4.4)))),   # takma yonunde (arkadan-capraz). Eskiden s 50,6'da, davlumbazin arka duvarinin ONUNDEYDI: kolu duvar kesiyordu, gobek havadaydi
    ('bumper_F', 'vida', 'carrier_front', 6.0, 3.9, 6.0, (0, 0, -1), dict(kok=(6.6, 1.5, 4.7))),
    ('bumper_F', 'vida', 'carrier_front', -6.0, 3.9, 6.0, (0, 0, -1), dict(kok=(6.6, 1.5, 4.7))),
    ('bumper_F', 'pim', 'carrier_front', -2.6, 4.75, 3.4, (0, 1, 0), {}),        # tek pim + iki vida: +x'teki pim cubugu IR tabancasinin icinden geciyordu
    ('bumper_FS', 'vida', 'carrier_front', 11.5, 5.9, 6.0, (0, 0, -1), dict(kok=(14.6, 5.7, 5.2), kulak_kok=((10.9, 5.05, 5.3), (-10.9, 5.05, 5.3)))),      # tek vida + pim: V bandinin arkasinda dikey tornavidaya acik tek yer (13.9'da ustunde V bandi, arkasinda teker yuvasi)
    ('bumper_FS', 'pim', 'carrier_front', 12.3, 5.5, 4.4, (-.8, .6, 0), {}),       # takma yonunde (8, -6)
]


def panel_noktalari(bvh):
    """Tabloyu cozer (bvh: ham dis yuzey). Doner: [dict(id, tur, panel, karsi, p, e, olcu, ek)]"""
    out, say = [], {}
    tablo = list(PANEL_TABLO)
    import moduller
    if not moduller.OPSIYON['hava_freni']:           # sabit hava freni: on kenar mentese piminde; panelden inen kulak arka kirise 1 x M3 (yatay).
        tablo += [('airbrake', 'vida', 'carrier_rear') + FREN_VIDA + ((0, -1, 0), {})]      # tornavida arka servis kapagi acikken ARKADAN girer: sarj agzini port doldurur
    for panel, tur, karsi, x, s, z, e, ek in tablo:
        for sg in ((1, -1) if panel.endswith('S') else (1,)):
            ad = panel if not panel.endswith('S') else panel[:-1] + ('L' if sg > 0 else 'R')
            ev = Vector((e[0] * sg, e[1], e[2])).normalized()
            zz = z if not isinstance(z, tuple) else 0.0
            if isinstance(x, tuple):
                hit = bvh.ray_cast(Vector((sg * 5.0, s - o.HL, zz)), Vector((sg, 0, 0)))[0]
                xx = sg * (abs(hit.x) - o.SKIN - x[1])
            else:
                xx = sg * x if panel.endswith('S') else x
            if isinstance(z, tuple):
                hit, hn = bvh.ray_cast(Vector((xx, s - o.HL, 40.0)), Vector((0, 0, -1)))[:2]
                if z[0] == 'dudak':                                          # bas, egik dudagin en alcak kenarinda da kapagin ic yuzunun altinda
                    dz = [bvh.ray_cast(Vector((xx + .37 * a, s + .37 * b - o.HL, 40.0)), Vector((0, 0, -1)))[0].z for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1), (.71, .71), (-.71, .71), (.71, -.71), (-.71, -.71))]
                    zz = min(dz + [hit.z]) - o.SKIN / max(.5, abs(hn.z)) - .03 - z[1]
                    ek = dict(ek, dudak=True)
                else:
                    zz = hit.z - z[1]
            k = (ad, tur)
            say[k] = say.get(k, 0) + 1
            kk = karsi if karsi != 'frame' else 'frame_kulak_' + ad
            out.append(dict(id='%s_%s_%d' % ('v' if tur == 'vida' else 'p', ad, say[k]), tur=tur, panel=ad, karsi=kk,
                            p=Vector((xx, s - o.HL, zz)), e=ev, olcu='M3x8' if tur == 'vida' else 'D3 konum pimi', ek=dict(ek)))
    return out
