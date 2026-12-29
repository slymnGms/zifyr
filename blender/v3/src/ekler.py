"""Fiziksel ekler (11_Ekler): govdedeki acil durdurma dugmesi, takip etiketi yuvasi ve yumusak on tampon katmani.

  estop_braket / estop_dugme       : T2 kirisinin ustune 2 x M3; bas, guverte kapagindaki O33 agzin icinde ve yuzeyin 1,2 mm altinda.
  etiket_yuva / _kapak / takip_etiketi : guverte kapaginin ic yuzunde; kapakla birlikte acilir, disaridan gorunmez.
  tampon_yumusak                   : body_bumper_F'in ic yuzunu izleyen TPU taban + kafes kanatlar; panelle birlikte takilir / cikar.
  burun_dayama                     : sasi tamponunun ustunde iki kol; duvara carpmada yuk govde direklerine degil on diferansiyel kutusuna gider.
  ceki_yuva                        : sasi plakasinin arka ucunda somun plakasi (kanca ve romork: ceki.py, arac modeline girmez).
  kizak / kizak_somun_on, _arka    : sasinin on alt yuzunde degisen 2 mm asinma parcasi; darbe 4 vidayla sasi plakasina gider.
  pacalik_*                        : davlumbazin arka duvarina yapisik TPU camur pacaligi.
  tutamak_L / _R                   : esik kirisinin altinda parmak cepleri; arac iskeletten kaldirilir, alt panele yuk binmez.
  isik_kaput_ic                    : orta kaputun ic yuzunde 8 piksellik artik LED seridi; kaput acilinca icerisi aydinlanir.
  cam_mandal_on_* / _arka_*        : degisebilir kamera caminin donen mandallari (dordu ayni parca); cam yapistirilmaz.
  kit_yuva / kit_anahtar_A, _B / kit_tel : kit tanima anahtarlari arka tasiyicida (kit_yuva.py); miknatis yalniz kit panelinde.

Olculer fiziki_olcu.py'de. Basilacak dosyalari tools/fiziki_stl.py uretir. Karar ve gerekce: ../../../fiziki-ekler.md
"""
import math

from mathutils import Matrix, Vector

import alt_taban
import demet
import kit_yuva
import moduller
import ortak as o
import tutucu as tt
from fiziki_olcu import CAM_MANDAL, CEKI, DAYAMA, ESTOP, ESTOP_VIDA, ETIKET, KAPUT_ISIK, KIZAK, PACALIK, TAMPON, TUTAMAK
from ortak import G, Q

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
F = 'petg_frame'


def _halka(g, ic, dis, m):
    """Tek parca halka. ic / dis: (alt nokta listesi, ust nokta listesi), hepsi ayni sayida."""
    L = [[g.bm.verts.new(g.M @ p) for p in q] for q in (ic[0], dis[0], dis[1], ic[1])]
    k, mi = len(L[0]), g.mi(m)
    for a, b in zip(L, L[1:] + L[:1]):
        for i in range(k):
            g.bm.faces.new((a[i], a[(i + 1) % k], b[(i + 1) % k], b[i])).material_index = mi


# ------------------------------------------------------------------ acil durdurma
def estop_z():
    """(bas tepesi, braket ust yuzu)"""
    zt = o.hood_z(0, ESTOP['s']) - ESTOP['gomme']
    return zt, zt - ESTOP['ust_h']


def estop(coll):
    E = ESTOP
    s0 = E['s']
    zt, zp = estop_z()
    kal = .32
    # Guverte arkaya dogru alcalir: dugme ekseni yuzeyin normaline yatik (bas cevresinde her yerde ayni gomme)
    eg = math.atan((o.hood_z(0, s0 + 1) - o.hood_z(0, s0 - 1)) / 2)
    TM = Matrix.Translation(Q(0, s0, zt)) @ Matrix.Rotation(eg, 4, 'X') @ Matrix.Translation(-Vector(Q(0, s0, zt)))
    g = G("estop_braket", coll)
    zk, s1, sk = ESTOP_VIDA[0][2], 34.78, 34.42                                         # kirisin arka yuzu s 34,3: govde onun arkasindan iner
    g.box(Q(0, (33.55 + s1) / 2, zk + .15), (4.5, s1 - 33.55, .30), F)                    # kirise oturan flans
    g.box(Q(0, (sk + s1) / 2, (zk + zp - kal) / 2 + .1), (3.4, s1 - sk, zk - zp + kal + .2), F)   # inen perde
    g.M = TM
    st = sk + .34                                                                       # yatikligin one kaydirdigi kadar geriden baslar: kirise degmez
    g.box(Q(0, (st + s0 - .84) / 2, zp - kal / 2), (2.86, s0 - .84 - st, kal), F)          # perdeden halkaya tabla
    n = 36                                                                              # halka: M16 deligi acik; genis, cunku agizdaki 2 mm araligin altini orter
    R, r = E['govde_r'] + .91, E['govde_r'] + .02
    W = lambda q, z: [Q(q * math.cos(2 * math.pi * i / n), s0 + q * math.sin(2 * math.pi * i / n), z) for i in range(n)]   # noqa: E731
    _halka(g, (W(r, zp - kal), W(r, zp)), (W(R, zp - kal), W(R, zp)), F)
    y1 = zt + E['gomme'] - o.SKIN - .20                                                 # yaka: agizdan iceri bakisi, suyu ve tozu keser; kapagin 2 mm altinda biter
    _halka(g, (W(E['bas_r'] + .08, zp - .05), W(E['bas_r'] + .08, y1)), (W(R - .02, zp - .05), W(R - .02, y1)), F)
    for sg in (1, -1):                                                                  # iki kol halkayi yandan tutar
        g.box(Q(sg * 1.13, (st + s0) / 2, zp - kal / 2), (.60, s0 - st, kal), F)
    g.done()
    for i, (x, s, z) in enumerate(ESTOP_VIDA):
        tt.bagla(coll, 'v_estop_%d' % (i + 1), 'estop_braket', 'frame_nodes_T2', Q(x, s, z), -Z, 'M3x8', 'tezgah', t=.30)
    g = G("estop_dugme", coll)
    g.M = TM
    g.cyl(Q(0, s0, zt - E['bas_h'] / 2), E['bas_r'], E['bas_h'], 'hdr_r', seg=32)                 # kirmizi mantar bas
    g.cyl(Q(0, s0, (zt - E['bas_h'] + zp) / 2), E['boyun_r'], zt - E['bas_h'] - zp, 'chip', seg=24)
    g.cyl(Q(0, s0, zp - E['govde_h'] / 2), E['govde_r'], E['govde_h'], 'plastic', seg=24)
    g.cyl(Q(0, s0, zp - kal - .13), E['govde_r'] + .25, .22, 'alu', seg=6)                        # M16 somun
    for x in (-.42, -.14, .14, .42):                                                              # 2 x NC: dort lehim ucu
        dx, ds, wx, ws = (0, x, .28, .06) if moduller.SERIT else (x, 0, .06, .28)                    # Pi seridi: dugme ceyrek tur donuk takilir, uclar K_BEYIN kablosunun yolundan cikar
        g.box(Q(dx, s0 + ds, zp - E['govde_h'] - E['uc_h'] / 2), (wx, ws, E['uc_h']), 'gold')
    demet.soket(g, 'estop_uc', 'lehim', Q(0, s0, zp - E['govde_h'] - E['uc_h'] + .1), -Z, X, ciz=False)      # bes tel: iki kontak + ESC ekrani (X10)
    g.done()
    tm = TM @ Q(E['govde_r'] + .13, s0, zp - kal)                                                 # somun halkanin altina dayanir
    moduller.tutucu('g_estop_dugme', 'gecme', 'estop_dugme', 'estop_braket', (tm.x, o.s_of(tm), tm.z), (0, 0, -1), 'M16 somun, tork 0,5 N·m', 'tezgah')
    return dict(tepe=[0, s0, round(zt, 3)], braket_z=round(zp, 3), govde_alt=round(zp - E['govde_h'] - E['uc_h'], 3), agiz_cap_mm=round(20 * (E['bas_r'] + E['pay']), 1))


# ------------------------------------------------------------------ takip etiketi
def _duzlem(x, s):
    """Guverte ic yuzunun duzlemi: (nokta, normal). Yuva tek fasetin (|x| 0..6, s 34..45) altinda durur."""
    f = lambda a, b: Vector(Q(a, b, o.hood_z(a, b)))                                              # noqa: E731
    p, u, v = f(x, s), f(x + .5, s) - f(x, s), f(x, s + .5) - f(x, s)
    n = u.cross(v).normalized()
    return p - n * (o.SKIN + .02), n


def _kontur(tip, buyut, k=36):
    e = ETIKET[tip]
    if tip == 'yuvarlak':
        r = e['r'] + e['pay'] + buyut
        return [(r * math.cos(2 * math.pi * i / k), r * math.sin(2 * math.pi * i / k)) for i in range(k)]
    w, h, r = e['en'] / 2 + e['pay'] + buyut, e['boy'] / 2 + e['pay'] + buyut, .55 + e['pay'] + buyut
    return [(sx * (w - r) + r * math.cos(a), sy * (h - r) + r * math.sin(a)) for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270))
            for a in [math.radians(a0 + 10 * i) for i in range(10)]]


def etiket(coll, tip='yuvarlak', x0=None, s0=None):
    T = ETIKET
    x0, s0 = T['x'] if x0 is None else x0, T['s'] if s0 is None else s0
    p, n = _duzlem(x0, s0)
    u = (X - n * X.dot(n)).normalized()
    v = n.cross(u)
    e = T[tip]
    ic, dis = _kontur(tip, 0), _kontur(tip, T['et'])
    ic_h = e['h'] + .05                                                                 # derinlik payi 0,5 mm: ince sunger etiketi tikirdatmaz
    W = lambda a, h: p + u * a[0] + v * a[1] - n * h                                    # noqa: E731
    kul = [(sg * (max(a[0] for a in dis) + .18), 0.0) for sg in (1, -1)]                 # iki vida kulagi (enine)

    g = G("etiket_yuva", coll)
    g.loft([W(a, 0) for a in dis], [W(a, T['tavan']) for a in dis], 'plastic2')           # yapistirma yuzu
    _halka(g, *(([W(a, T['tavan'] - .02) for a in q], [W(a, T['tavan'] + ic_h) for a in q]) for q in (ic, dis)), 'plastic2')
    for c in kul:
        g.cyl(W(c, (T['tavan'] + ic_h) / 2), .30, T['tavan'] + ic_h, 'plastic2', d=n, seg=16)
        g.cyl(W(c, T['tavan'] + ic_h - .17), .16, .33, 'brass', d=n, seg=10)
    g.done()
    g = G("etiket_kapak", coll)
    h0 = T['tavan'] + ic_h
    g.loft([W(a, h0) for a in dis], [W(a, h0 + T['kapak']) for a in dis], 'plastic2')
    for c in kul:
        g.cyl(W(c, h0 + T['kapak'] / 2), .30, T['kapak'], 'plastic2', d=n, seg=16)
    g.done()
    g = G("takip_etiketi", coll)
    et = _kontur(tip, -e['pay'])
    g.loft([W(a, T['tavan'] + .02) for a in et], [W(a, T['tavan'] + .02 + e['h']) for a in et], 'label_w')
    g.done()
    moduller.tutucu('y_etiket_yuva', 'yapistirma', 'etiket_yuva', 'body_deck', (p.x, o.s_of(p), p.z), tuple(n), 'iki bilesenli epoksi / 1 mm VHB', 'tezgah')
    q = W(ic[0], T['tavan'] + ic_h / 2)
    moduller.tutucu('g_takip_etiketi', 'gecme', 'takip_etiketi', 'etiket_yuva', (q.x, o.s_of(q), q.z), tuple(n), 'yuva + kapak', 'tezgah')
    for i, c in enumerate(kul):
        tt.bagla(coll, 'v_etiket_%d' % (i + 1), 'etiket_kapak', 'etiket_yuva', W(c, h0), n, 'M2x5', 'tezgah', t=T['kapak'])
    return dict(merkez=[x0, s0, round(p.z, 3)], kalinlik_mm=round(10 * (h0 + T['kapak']), 1))


# ------------------------------------------------------------------ yumusak tampon
def tampon(coll):
    """Uc bolge, tek baski dizisi: orta alt serit ve iki kanat. On yuz panelin ic yuzunu 0,2 mm pay ile izler."""
    T = TAMPON
    raw = o.bvh_of(o.build_surface())

    def ic(x, z):
        h, nn = raw.ray_cast(Vector((x, -o.HL - 5, z)), Y)[:2]
        return h.y + o.SKIN / max(.5, abs(nn.y)) + T['pay']

    g = G("tampon_yumusak", coll)
    say = []

    def serit(xs, zs, t0, t1):
        """xs x zs izgarasinda, ic yuzden t0..t1 derinlikte kapali levha."""
        for a, b in zip(xs, xs[1:]):
            c = [(a, zs[0]), (b, zs[0]), (b, zs[1]), (a, zs[1])]
            g.loft([Vector((x, ic(x, z) + t0, z)) for x, z in c], [Vector((x, ic(x, z) + t1, z)) for x, z in c], 'velcro')

    def bolge(x0, x1, z0, z1, d):
        m = max(1, round((x1 - x0) / T['adim']))
        xs = [x0 + (x1 - x0) * i / m for i in range(m + 1)]
        serit(xs, (z0, z1), 0, T['taban'])
        w = T['kanat'] / 2
        for x in xs:                                                                    # dikey kanatlar
            x = min(max(x, x0 + w), x1 - w)
            serit([x - w, x + w], (z0, z1), T['taban'] - .03, d)
        for z in (z0 + w, z1 - w):                                                       # alt / ust kusak: kanatlar devrilmeden ezilir
            serit(xs, (z - w, z + w), T['taban'] - .03, d)
        say.append((round(x0, 2), round(x1, 2), z0, z1, d))
    for q in BOLGELER:
        bolge(*q)
    g.done()
    p = Vector((-1.0, ic(-1.0, 2.6), 2.6))
    moduller.tutucu('y_tampon_yumusak', 'yapistirma', 'tampon_yumusak', 'body_bumper_F', (p.x, o.s_of(p), p.z), (0, -1, 0), 'poliuretan yapistirici, 2 mm fitil', 'tezgah')
    return dict(bolgeler=say)


# x0, x1, z0, z1, derinlik: kamera (z >= 4), IR tabancasi (x 2,0-4,1), F2 / F3 kovanlari (|x| 3,7-6,0) ve LED seridi (kanatta z 3,9-4,7) disinda
BOLGELER = [(-3.4, 1.7, 1.95, 3.30, 1.50), (6.35, 9.75, 2.0, 3.55, 1.50), (-9.75, -6.35, 2.0, 3.55, 1.50)]


# ------------------------------------------------------------------ burun dayamasi
def burun_dayama(coll):
    """Panel -> yumusak tampon -> iki kol -> diferansiyel kutusu / sasi plakasi. Sasiyle kalir: govde yukari kalkinca tirnak tasiyicinin onunden siyrilir."""
    D = DAYAMA
    (x0, x1), (s0, s1), (z0, z1), K, T, A_ = D['x'], D['s'], D['z'], D['kafa'], D['tirnak'], D['ayak']
    g = G("burun_dayama", coll)

    def kutu(xa, xb, sa, sb, za, zb):
        g.box(Q((xa + xb) / 2, (sa + sb) / 2, (za + zb) / 2), (xb - xa, sb - sa, zb - za), F)
    for sg in (1, -1):
        a, b = sorted((sg * x0, sg * x1))
        kutu(a, b, s0 + .05, s1, z0, z1)                                                # kol
        kutu(*sorted((sg * K['x'][0], sg * K['x'][1])), s0, s0 + K['et'], *K['z'])      # tampona bakan kafa
        kutu(a, b, *T['s'], z1 - .02, T['z'])                                           # on tasiyicinin onunde duran tirnak
    kutu(-x1, x1, *A_['s'], A_['z'], z1)                                                # tamponun ustune oturan ayak: iki kolu birlestirir
    for sg in (1, -1):
        g.cyl(Q(sg * D['vida'][0], D['vida'][1], A_['z'] + .25), .2, .5, 'brass', seg=10)
    g.done()
    for i, sg in enumerate((1, -1)):
        tt.bagla(coll, 'v_dayama_%d' % (i + 1), 'burun_dayama', 'bumper_front', Q(sg * D['vida'][0], D['vida'][1], A_['z'] - .005), Z, 'M3x8', 'tezgah', t=A_['z'] - .005 - o.TUB_Z, havsa=True, mat='chip', arkadan=True,
                 neden='alttan havsa: ustune alt kizak gelir')
    return dict(D)


# ------------------------------------------------------------------ ceki kancasi yuvasi
def ceki_yuva(coll):
    """Sasi plakasinin arka ucunun ustunde somun plakasi. Kanca yokken iki kisa havsa vida delikleri kapatir: disaridan yalniz iki vida basi."""
    C = CEKI
    z0 = o.TUB_TOP
    g = G("ceki_yuva", coll)
    b = -C['s'] + o.HL
    alt_taban.levha(g, alt_taban.dik(-C['en'] / 2, C['en'] / 2, -b - C['boy'] / 2, -b + C['boy'] / 2), [alt_taban.daire(sg * C['x'], -b, .21) for sg in (1, -1)], z0 + .005, z0 + C['kal'], F)
    for sg in (1, -1):
        alt_taban.levha(g, alt_taban.daire(sg * C['x'], -b, .215), [alt_taban.daire(sg * C['x'], -b, .165)], z0 + .005, z0 + C['kal'], 'brass')
    g.done()
    for i, sg in enumerate((1, -1)):
        tt.bagla(coll, 'v_ceki_%d' % (i + 1), 'ceki_yuva', 'chassis_plate', Q(sg * C['x'], C['s'], z0), Z, 'M3x6', 'arac', t=z0 - o.TUB_Z, havsa=True, mat='chip',
                 neden='kancayi takarken sokulen kor vida; alt yuzde')
    moduller.tutucu('y_ceki_yuva', 'yapistirma', 'ceki_yuva', 'chassis_plate', (0, C['s'], z0), (0, 0, -1), 'ince cift yuzlu bant ya da epoksi: vidalar sokulunce yerinde kalir', 'arac')
    return dict(vida=[[sg * C['x'], C['s'], o.TUB_Z] for sg in (1, -1)])



# ------------------------------------------------------------------ alt kizak
def kizak(coll):
    K, S = KIZAK, KIZAK['somun']
    z1 = o.TUB_Z - .005
    z0, hw, r = o.TUB_Z - K['kal'], K['en'] / 2, K['rampa']
    y = lambda s: s - o.HL                                                                        # noqa: E731
    dl = [(sg * K['vida_x'], y(s)) for s in K['vida_s'] for sg in (1, -1)]
    g = G("kizak", coll)
    alt_taban.levha(g, alt_taban.dik(-hw, hw, y(K['s0'] + r), y(K['s1'] - r)), [alt_taban.daire(a, b, .17) for a, b in dl], z0, z1, 'velcro')
    for s, d in ((K['s0'], 1), (K['s1'], -1)):                                                    # iki ucta rampa: tasa takilmaz, ustunden kayar
        a, b = y(s), y(s + d * (r + .05))
        g.loft([Vector((-hw, a, z1 - .06)), Vector((hw, a, z1 - .06)), Vector((hw, b, z0)), Vector((-hw, b, z0))],
               [Vector((-hw, a, z1)), Vector((hw, a, z1)), Vector((hw, b, z1)), Vector((-hw, b, z1))], 'velcro')
    g.done()
    for ad, s in zip(('on', 'arka'), K['vida_s']):
        g = G("kizak_somun_" + ad, coll)
        q = [(sg * K['vida_x'], y(s)) for sg in (1, -1)]
        zt = o.TUB_TOP
        alt_taban.levha(g, alt_taban.dik(-S['en'] / 2, S['en'] / 2, y(s) - S['boy'] / 2, y(s) + S['boy'] / 2), [alt_taban.daire(a, b, .21) for a, b in q], zt + .005, zt + S['kal'], F)
        for a, b in q:
            alt_taban.levha(g, alt_taban.daire(a, b, .215), [alt_taban.daire(a, b, .165)], zt + .005, zt + S['kal'], 'brass')
        g.done()
        moduller.tutucu('y_kizak_somun_' + ad, 'yapistirma', 'kizak_somun_' + ad, 'chassis_plate', (0, s, zt), (0, 0, -1), 'epoksi: kizak sokulunce yerinde kalir', 'tezgah')
        for a, b in q:
            i = dl.index((a, b)) + 1
            tt.bagla(coll, 'v_kizak_%d' % i, 'kizak', 'kizak_somun_' + ad, Vector((a, b, zt)), Z, 'M3x8', 'arac', t=zt - z0, havsa=True, mat='chip', neden='alt yuzde; kizak 4 vidayla degisir')
    return dict(alt_z=round(z0, 3), s=[K['s0'], K['s1']], en=K['en'])



# ------------------------------------------------------------------ camur pacaligi
def pacalik(coll):
    P = PACALIK
    for ek in ('F', 'R'):
        yw = P[ek]['s'] - o.HL                                                                     # duvarin teker yuzu
        (u0, u1), (a0, a1) = P[ek]['x_ust'], P[ek]['x_alt']
        q = [(a0, P['alt']), (u1, P['alt']), (u1, P['ust']), (u0, P['ust'])]
        k = [(u1 - .05, P['alt']), (a1, P['alt']), (a1, P['bel']), (u1 - .05, P['bel'])]             # disa uzanan etek 0,6 mm ince: panel inerken alt taban contasina surtmez
        for sg, sd in ((1, 'L'), (-1, 'R')):
            g = G("pacalik_%s%s" % (ek, sd), coll)
            for c, y1 in ((q, yw - .005), (k, yw - .065)):
                g.loft([Vector((sg * a, yw - .005 - P['kal'], z)) for a, z in c], [Vector((sg * a, y1, z)) for a, z in c], 'velcro')
            o.disari(g.done(), 10)                                                                 # taban altindan 6,5 mm sarkar
            moduller.tutucu('y_pacalik_%s%s' % (ek, sd), 'yapistirma', 'pacalik_%s%s' % (ek, sd), 'liner_%s%s' % (ek, sd), (sg * 11.8, P[ek]['s'], 2.5), (0, 1, 0),
                            'poliuretan yapistirici; eskiyince kazinip yenisi yapistirilir', 'tezgah')
    return dict(alt_z=P['alt'], F=P['F'], R=P['R'])


# ------------------------------------------------------------------ kaldirma tutamaklari
def tutamak(coll):
    T = TUTAMAK
    z0, zt, z1, zy = T['z']
    e, y = T['et'], lambda s: s - o.HL
    for sg, sd in ((1, 'L'), (-1, 'R')):
        g = G("tutamak_" + sd, coll)

        def kutu(x0, x1, s0, s1, a, b):
            g.box((sg * (x0 + x1) / 2, y((s0 + s1) / 2), (a + b) / 2), (x1 - x0, s1 - s0, b - a), 'at_panel')
        (x0, x1), kx = T['x'], T['kiris_x']
        for s0, s1 in T['s']:
            vd = [s for s in T['vida_s'] if s0 < s < s1]
            alt_taban.levha(g, alt_taban.dik(*sorted((sg * x0, sg * x1)), y(s0), y(s1)), [alt_taban.daire(sg * kx, y(s), .17) for s in vd], zt, z1, 'at_panel')       # tavan
            alt_taban.levha(g, alt_taban.dik(*sorted((sg * x0, sg * x1)), y(s0), y(s1)), [alt_taban.dik(*sorted((sg * (x0 + e), sg * (x1 - e))), y(s0 + e), y(s1 - e))], z0, zt + .02, 'at_panel')
            kutu(x1 - .02, x1 + .13, s0 + .1, s1 - .1, 1.42, 1.55)                                  # dis dudak: panelin ustune biner, sicramayi keser
        for a, b in T['kopru']:                                                                    # panel vidasi kulesinin iki yanindan gecen kopruler
            kutu(a, b, T['s'][0][1] - .05, T['s'][1][0] + .05, 1.45, z1 - .01)
        for (a, b), s in zip(T['yastik'], T['vida_s']):                                            # kirise yalniz iki ucta, cemberlerin yaninda basar
            alt_taban.levha(g, alt_taban.dik(*sorted((sg * (kx - .32), sg * (kx + .32))), y(a), y(b)), [alt_taban.daire(sg * kx, y(s), .17)], z1 - .01, zy, 'at_panel')
        g.done()
        for i, s in enumerate(T['vida_s']):
            tt.bagla(coll, 'v_tutamak_%s_%d' % (sd, i + 1), 'tutamak_' + sd, 'frame_hoops', Vector((sg * kx, y(s), zy)), Z, 'M3x10', 'arac', t=zy - zt, mat='chip', neden='tutamak cebinin tavaninda')
    return dict(tavan_z=zt, s=[T['s'][0][0], T['s'][1][1]])


# ------------------------------------------------------------------ kaput ici isigi
def kaput_isik(coll):
    K = KAPUT_ISIK
    x, (s0, s1) = K['x'], K['s']
    h = min(o.hood_z(x + d, s) - (s - s0) * (o.hood_z(x, s1) - o.hood_z(x, s0)) / (s1 - s0) for d in (-.14, 0, .14) for s in (s0, (s0 + s1) / 2, s1)) - o.SKIN - .03
    eg = o.hood_z(x, s1) - o.hood_z(x, s0)                                                         # serit kaputun ic yuzunun egimini izler
    a, b = Vector(Q(x, s0, h)), Vector(Q(x, s1, h + eg))
    g = G("isik_kaput_ic", coll)
    g.bar(a - Z * .02, b - Z * .02, K['en'], .04, 'cob_pcb')
    g.bar(a - Z * .07, b - Z * .07, .16, .06, 'cob_phos')
    g.done()
    m = (a + b) / 2
    moduller.tutucu('y_isik_kaput_ic', 'yapistirma', 'isik_kaput_ic', 'body_hood', (m.x, o.s_of(m), m.z), (0, 0, 1), 'seridin kendi bandi + iki ucta birer damla silikon', 'tezgah')
    return dict(piksel=8, a=[round(c, 2) for c in a], b=[round(c, 2) for c in b])


# ------------------------------------------------------------------ kamera cami mandallari
def cam_mandal(coll):
    K = CAM_MANDAL
    for cam, on, panel in (('cam_glass_front', 'on', 'body_bumper_F'), ('cam_glass_rear', 'arka', 'body_service_R')):
        n = o.windows()[cam]['n']
        for sg, p, u in o.cam_mandallari(cam, K):
            sd = 'L' if u.x < 0 else 'R'
            g = G("cam_mandal_%s_%s" % (on, sd), coll, o.frame(p, u, -n))                          # X = cam ortasina, Y = iceri
            g.cyl((0, .005 + K['kal'] / 2, 0), K['en'] / 2, K['kal'], 'carrier', d=Y, seg=20)
            g.box((K['uc'] / 2, .005 + K['kal'] / 2, 0), (K['uc'], K['kal'], K['en']), 'carrier')
            g.box((K['uc'] - K['basi'] / 2, -.002, 0), (K['basi'], .026, K['en']), 'carrier')      # cama basan pabuc: yatagin 0,2 mm yuksek kenarini asar
            g.done()
            tt.bagla(coll, 'v_cam_%s_%s' % (on, sd), 'cam_mandal_%s_%s' % (on, sd), panel, p, n, 'M2x4', 'tezgah', t=K['kal'] + .005, mat='chip', neden='yarim tur gevsetilir, mandal dik cevrilir; vida sokulmez')
            q = p + u * (K['uc'] - K['basi'] / 2) + n * .02
            moduller.tutucu('g_%s_%s' % (cam, sd), 'gecme', cam, panel, (q.x, o.s_of(q), q.z), (n.x, n.y, n.z), 'cam yatagi + donen mandal; kenarda ince silikon gres', 'tezgah')
    return dict(adet=4)


def build(coll):
    moduller.sifirla()
    SK = demet.yeni_kayit()
    A = dict(estop=estop(coll), etiket=etiket(coll), tampon=tampon(coll), ceki=ceki_yuva(coll), dayama=burun_dayama(coll), kizak=kizak(coll), pacalik=pacalik(coll), tutamak=tutamak(coll), kaput_isik=kaput_isik(coll), cam_mandal=cam_mandal(coll), kit=kit_yuva.kur(coll))
    A['soketler'] = SK
    A['baglanti'] = moduller.kayit()
    o.anchors_save('ekler', A)
    print("EKLER: acil durdurma %s, etiket %s" % (A['estop'], A['etiket']))
