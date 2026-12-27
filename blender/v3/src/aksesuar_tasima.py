"""Telefon tutucu ve kirmizi tasima kapaklari. Olcu ve islem dili: aksesuar_ortak.py"""
import math

from aksesuar_ortak import B, F, OLCU, P, vurgu

# ---------------- telefon tutucu ----------------
# Yuva koordinati: x telefonun uzun yani, y telefonun eni (yukari), z telefona dogru. Iki cene disli cubukla kapanir, takozdakiyle ayni mandal.
TL = dict(en=(6.4, 8.8), kal=1.5, yari=4.2, cene=.5, dudak=.35, yastik=.10)          # telefonun eni (kilifla, T), kalinligi (T)
KZ = (.62, 1.06)                                                                    # cubugun z'si
ZT = 1.42                                                                           # telefonun sirti
KR = dict(ust=1.15, alt=.75, d=.42)                                                  # sirtta kirlangic yuvasi: yari en, derinlik


def _cene(y0, s, x0, x1):
    """Telefonu kenarindan tutan L: ucu 45 derece iceri doner, desteksiz basilir. s: acildigi yon."""
    k = TL
    u = ZT + k['kal']
    p = [(y0, KZ[0]), (y0 - s * k['cene'], KZ[0]), (y0 - s * k['cene'], u + .5), (y0 + s * k['dudak'], u + .5), (y0 + s * k['dudak'], u + .35), (y0, u)]
    return P('+', p, x0, x1)


def telefon_alt(vur=False):
    k = TL
    y, g = vurgu((-3.0, 1.9, ZT), (1, 0, 0), (0, 1, 0), (0, 0, 1), 1.6, w=.24, ara=.26)
    if vur:
        return g
    a = k['yari']
    p = [B('+', -a, a, -k['cene'], 5.6, 0, KZ[0] - .03), _cene(0, 1, -a, -2.2), _cene(0, 1, 2.2, a), B('+', -a, a, -k['cene'], .02, 0, 1.2)]
    p += [B('+', -a, -1.55, -.2, 5.6, .3, ZT), B('+', 1.55, a, -.2, 1.0, .3, ZT), B('+', 1.55, a, 4.6, 5.6, .3, ZT)]
    p += [B('+', -1.8, 1.8, y0, y1, KZ[1] + .04, ZT) for y0, y1 in ((-.2, 1.0), (4.6, 5.6))]        # cubugun iki koprusu
    p += [B('-', 1.36, a + 1, 1.01, 4.6, -1, .7)]                                                 # mandalin penceresi: mandal tabladan kalkar, saga esner
    p += [B('+', 1.95, 2.15, 2.35, 4.8, 0, KZ[1]), P('+', [(1.43, 2.61), (2.05, 2.61), (2.05, 2.88), (1.43, 2.645)], 0, KZ[1], 'z')]
    p += [B('+', 2.05, a, 2.35, 2.75, 0, .9)]                                                     # kulak: telefonun altindan saga cekilir, cene acilir
    m = (KR['ust'] - KR['alt']) / KR['d']                                                        # yan bosluk 0,5 mm, egim dille ayni
    k0, k1 = KR['alt'] + .03 - .01 * m, KR['alt'] + .03 + (KR['d'] + .02) * m
    p.append(P('-', [(-k0, -.01), (k0, -.01), (k1, KR['d'] + .02), (-k1, KR['d'] + .02)], -2, 4.2, 'y'))      # kirlangic: agzi dar, ici genis; ustu kapali, telefon agirligiyla oturur
    return p + y


def telefon_ust():
    """Kayan cene; en dar konumda cizilir (telefon eni TL.en[0])."""
    k = TL
    w = k['en'][0]
    p = [B('+', -1.5, 1.5, .1, w + .1, *KZ), _cene(w, -1, -a_ust, a_ust), B('+', -a_ust, a_ust, w - .02, w + k['cene'], KZ[0], 1.2)]
    for i in range(15):                                                                         # testere dis: cene kapanir, acilmaz
        y = .187 + i * .2
        p.append(P('-', [(1.52, y + .2), (1.52, y), (1.40, y + .02)], 0, 2, 'z'))
    return p


a_ust = 3.2


def _dil(p0, aci, boy):
    """Kirlangic dil: p0'dan (y, z duzleminde) aci yonunde yukselir. Tutucu bunun ustune yukaridan oturur."""
    c, s = math.cos(math.radians(aci)), math.sin(math.radians(aci))
    v, n = (0, c, s), (0, -s, c)                                                     # n: telefona dogru
    k0, k1 = KR['alt'] - .02, KR['alt'] - .02 + (KR['d'] - .02) * (KR['ust'] - KR['alt']) / KR['d']
    o = (0, *p0)
    return [F('+', o, (1, 0, 0), n, (0, -c, -s), [(-k0, -.05), (k0, -.05), (k0, 0), (k1, KR['d'] - .02), (-k1, KR['d'] - .02), (-k0, 0)], -boy, .4)]


MASA = dict(aci=68, p0=(-.6, 1.4), boy=4.0)
KOL = dict(aci=52, p0=(.3, 1.5), boy=4.0, en=3.2, yari=2.3)


def _sirt(d):
    c, s = math.cos(math.radians(d['aci'])), math.sin(math.radians(d['aci']))
    y, z = d['p0']
    return (y, z), (y + c * d['boy'], z + s * d['boy']), (c, s)


def telefon_masa(vur=False):
    """Masa ayagi: yan yatik basilir (dil tabana paralel buyur)."""
    d = MASA
    (y0, z0), (y1, z1), (c, s) = _sirt(d)
    y, g = vurgu((2.2, 2.6, .75), (0, 1, 0), (0, 0, 1), (1, 0, 0), .9, w=.2, ara=.24)
    if vur:
        return g
    p = [P('+', [(-4.6, 0), (6.4, 0), (6.4, .35), (4.4, 1.25), (y1 + .9, z1 - .3), (y1, z1), (y0, z0), (y0 - 1.0 * c, z0 - 1.0 * s), (-1.4, .35), (-4.6, .35)], -2.2, 2.2)]
    p.append(P('-', [(1.5, 1.4), (3.4, 1.4), (2.0, 3.0)], -3, 3))                     # sarj kablosu buradan gecer
    return p + _dil((y0, z0), d['aci'], d['boy']) + y


def telefon_kol(vur=False):
    """Oyun kolu eyeri: tek 20 mm cirt kemer on yariktan iner, kolun altindan gecer, arka yariktan cikar. Altina TPU yastik."""
    d = KOL
    (y0, z0), (y1, z1), (c, s) = _sirt(d)
    y, g = vurgu((d['en'], .8, .72), (0, 1, 0), (0, 0, 1), (1, 0, 0), .55, w=.14, ara=.18)
    if vur:
        return g
    p = [P('+', [(-d['yari'], 0), (d['yari'], 0), (d['yari'], .5), (-d['yari'], .5)], -d['en'], d['en']),
         P('+', [(-.3, .4), (1.6, .4), (1.6, 1.0), (1.2, 1.35), (.35, 1.35), (-.3, .65)], -d['en'], d['en']),
         P('+', [(-.45, .4), (1.6, .4), (y1 + .75, z1 - .25), (y1, z1), (y0, z0), (y0 - c, z0 - s)], -1.13, 1.13)] + _dil((y0, z0), d['aci'], d['boy'])
    return p + [B('-', -1.06, 1.06, a, b, -1, .51) for a, b in ((-1.95, -1.60), (1.66, 2.0))] + y


def telefon_yastik():
    return [B('+', -KOL['en'], KOL['en'], -KOL['yari'], KOL['yari'], -.2, 0)] + [B('-', -1.06, 1.06, a, b, -1, 1) for a, b in ((-1.95, -1.60), (1.66, 2.0))]


# ---------------- tasima kapaklari ----------------
# Tek baski, kirmizi TPU: tapa cam cukuruna siki girer, kabuk panelin dis cizgisini izler, ayni parcanin seridi yere iner. Yan yatik basilir (x boyunca sabit kesit).
KP = dict(pay=.025, et=.18, siki=.015, cam=.08, serit=.10, boy=13.0)


def _ofset(p, d):
    """Acik kirik cizginin sagina d kadar paralel cizgi (gonye birlesim)."""
    n = []
    for a, b in zip(p, p[1:]):
        L = math.dist(a, b)
        n.append(((b[1] - a[1]) / L, -(b[0] - a[0]) / L))
    r = [(p[0][0] + n[0][0] * d, p[0][1] + n[0][1] * d)]
    for i in range(1, len(p) - 1):
        a, b = n[i - 1], n[i]
        m = (a[0] + b[0], a[1] + b[1])
        t = 2 / max(.8, m[0] ** 2 + m[1] ** 2)
        r.append((p[i][0] + m[0] * t * d, p[i][1] + m[1] * t * d))
    return r + [(p[-1][0] + n[-1][0] * d, p[-1][1] + n[-1][1] * d)]


def _kapak(cam, cizgi, yon, serit, siki):
    """cizgi: dis yuzun (y, z) noktalari, asagidan yukari. yon: kapaktan araca dogru y isareti."""
    xa, xu = (q + siki for q in OLCU[cam]['x'])                                                  # cukurun yari eni: altta, ustte
    w = max(xa, xu)
    h = KP['serit'] / 2
    ic = _ofset(cizgi, -yon * KP['pay'])
    dis = _ofset(cizgi, -yon * (KP['pay'] + KP['et']))
    z0, z1 = OLCU[cam]['z']
    y = OLCU[cam]['cam_y']
    kap = min(-yon * q for q in y)
    yuz = max((-yon * a for a, b in cizgi if z0 - .2 < b < z1 + .2))
    a, b = sorted((-yon * (kap + KP['cam']), -yon * (yuz + .1)))
    tapa = P('+', [(-xa, z0 - siki), (xa, z0 - siki), (xu, z1 + siki), (-xu, z1 + siki)], a, b, 'y')
    return [P('+', ic + dis[::-1], -w, w), tapa, P('+', _ofset(serit, h) + _ofset(serit, -h)[::-1], -w, w)]


def kapak_on(siki=None):
    """On kamera: burun kasindan alt cene altina iner, iki ucu kivrilip tutunur. Serit one, yere uzanir."""
    b = {z: y for z, y in OLCU['burun']}
    a = OLCU['burun_alt']
    en = min(b[z] for z in (1.6, 1.7, 1.8))
    yan = lambda z: b[round(z, 1)]                                                              # noqa: E731
    c = [(-28.0, a), (en - .0, a), (en, 1.9), (yan(4.4), 4.4), (yan(4.6), 4.6), (yan(5.9) - .01, 5.9), (yan(6.6), 6.45), (yan(6.6), 6.65), (yan(7.0), 7.0), (yan(7.4), 7.4)]
    s = [(en - .10, 3.0), (en - 1.2, 3.05), (en - 2.3, 2.4), (en - 3.2, 1.0), (en - 4.4, .12), (en - 5.2, .055), (en - KP['boy'], .055)]
    return _kapak('cam_glass_front', c, 1, s, KP['siki'] if siki is None else siki)


def kapak_arka(siki=None):
    """Arka kamera ve sarj kapagi: tapa kamera cukuruna girer, ust kolu KAPALI sarj kapaginin ustune uzanir ve onu kapali tutar."""
    b = {z: y for z, y in OLCU['kuyruk']}
    u = {y: z for y, z in OLCU['kuyruk_ust']}
    m = max(b.values())
    c = [(b[7.2], 7.2), (b[7.8], 7.8), (b[9.1] + .01, 9.12), (b[9.5] + .01, 9.46), (m, 9.62), (m, u[24.8] + .0), (24.8, u[24.8] + .01), (23.4, u[23.4]), (22.6, u[22.6])]
    c = [q for i, q in enumerate(c) if i == 0 or math.dist(q, c[i - 1]) > .06]
    s = [(m + .10, 10.0), (m + 1.0, 10.0), (m + 2.2, 9.2), (m + 3.0, 6.0), (m + 3.6, 2.0), (m + 4.4, .25), (m + 5.2, .055), (m + KP['boy'] - 3, .055)]
    return _kapak('cam_glass_rear', c, -1, s, KP['siki'] if siki is None else siki)


PARCALAR = {
    'telefon_alt': dict(f=telefon_alt, taban='z', adet=1, vurgu=3), 'telefon_ust': dict(f=telefon_ust, taban='z', adet=1),
    'telefon_masa': dict(f=telefon_masa, taban='-x', adet=1, vurgu=3), 'telefon_kol': dict(f=telefon_kol, taban='z', adet=1, vurgu=3), 'telefon_yastik_TPU95A': dict(f=telefon_yastik, taban='z', adet=1, tpu=True),
    'kapak_on_TPU95A': dict(f=kapak_on, taban='x', adet=1, tpu=True, renk='kirmizi'), 'kapak_arka_TPU95A': dict(f=kapak_arka, taban='x', adet=1, tpu=True, renk='kirmizi'),
}
