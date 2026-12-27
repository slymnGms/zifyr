"""Kit tanima yuvasi: iki manyetik anahtar (reed) arka tasiyicida, miknatislar yalniz kit panelinde. Karar: elektrik/bolge-kartlari-sema.md § 10.

  kit_yuva          : tek baski (PETG). Kopru tasiyicinin uc tampon kolunun altina yapisir; iki U oluk anahtarlari tasir.
  kit_anahtar_A / B : 14 mm cam govdeli anahtar, oluga yumusak silikonla gomulu. A solda (+x) = pedin KIT_A ucu, B sagda.
  kit_tel           : pedlerden anahtarlara 3 tel (toprak + A + B); iki ucu da lehim, fis yok (kablo demeti kurallarinin disinda).

Miknatis araca cizilmez: yeri `miknatis()` ile verilir, kit paneli oraya bir gobek getirir. Olcum ve carpma: tools/kit_yuva_test.py
"""
from mathutils import Vector

import bolge_pcb
import moduller
import ortak as o
import tutucu as tt
from fiziki_olcu import KIT_KOD, KIT_PED, KIT_YUVA
from ortak import G

X = Vector((1, 0, 0))
P_ = 'carrier'
TEL = 'chip'
YAN = (('A', 1), ('B', -1))


def _nd():
    return Vector(KIT_YUVA['n']).normalized(), Vector(KIT_YUVA['d']).normalized()


def merkez(sg):
    K = KIT_YUVA
    return Vector((sg * K['x'], K['s'] - o.HL, K['z']))


def miknatis(sg):
    """Kit panelindeki miknatis: (govde merkezi, anahtara bakan yuzun merkezi, eksen). Eksen anahtara dik, yuzeyin normalinde."""
    K = KIT_YUVA
    n, _d = _nd()
    yuz = merkez(sg) + X * (sg * K['kay']) - n * K['aralik']
    return yuz - n * (K['mik'][1] / 2), yuz, n


def pedler():
    """R_KIT pedlerinin model yeri (kartin on yuzunde): {ag: Vector}."""
    K = bolge_pcb.kart('R')
    x, y, a, alt = K.yer['R_KIT']
    (x0, x1), (z0, _z1), s = tt.ZR['x'], tt.ZR['z'], tt.ZR['s']
    return {p[0]: Vector((x0 + (x + p[1]) / 10, s - o.HL, z0 + (K.boy - y - p[2]) / 10)) for p in K.T.geo('R_KIT', a, alt)[1]}


def kur(coll):
    K, O = KIT_YUVA, KIT_YUVA['oluk']
    n, d = _nd()
    y = lambda s: s - o.HL                                                                  # noqa: E731
    g = G("kit_yuva", coll)
    kp, dk, tr = K['kopru'], K['dikme'], K['tirnak']
    g.box((0, y(sum(kp['s']) / 2), sum(kp['z']) / 2), (2 * kp['x'], kp['s'][1] - kp['s'][0], kp['z'][1] - kp['z'][0]), P_)
    ys_, yk = K['yastik'], (y(kp['s'][0]), y(kp['s'][1]))
    for x0, x1 in ys_['x']:
        g.prism([(yk[0], kp['z'][1] - .01), (yk[1], kp['z'][1] - .01), (yk[1], ys_['z'][1]), (yk[0], ys_['z'][0])], x0, x1, P_, plane='yz')
    for x0, x1 in tr['x']:
        g.box(((x0 + x1) / 2, sum(yk) / 2, (kp['z'][1] - .01 + tr['z1']) / 2), (x1 - x0, yk[1] - yk[0] - .06, tr['z1'] - kp['z'][1] + .01), P_)
    dy = K['dayama']
    g.box((0, y(sum(dy['s']) / 2), (kp['z'][0] + dy['z1']) / 2), (2 * dy['x'], dy['s'][1] - dy['s'][0], dy['z1'] - kp['z'][0]), P_)
    for _ad, sg in YAN:
        c = merkez(sg)
        nk = lambda a, b: (c.y + a * d.y + b * n.y, c.z + a * d.z + b * n.z)               # noqa: E731
        x0, x1 = sorted((sg * (K['x'] - O['boy'] / 2), sg * (K['x'] + O['boy'] / 2)))
        t0 = -O['ic'] - O['taban']
        for a0, a1, b0, b1 in ((-O['ic'] - O['on'], O['ic'] + O['arka'], t0, -O['ic']),                     # taban: panelle cam arasindaki 1 mm duvar
                               (-O['ic'] - O['on'], -O['ic'], -O['ic'] - .01, O['kenar']), (O['ic'], O['ic'] + O['arka'], -O['ic'] - .01, O['kenar'])):
            g.prism([nk(a0, b0), nk(a1, b0), nk(a1, b1), nk(a0, b1)], x0, x1, P_, plane='yz')
        x0, x1 = sorted((sg * dk['x'][0], sg * dk['x'][1]))
        g.box(((x0 + x1) / 2, y(sum(dk['s']) / 2), (dk['z0'] + kp['z'][0] + .01) / 2), (x1 - x0, dk['s'][1] - dk['s'][0], kp['z'][0] + .01 - dk['z0']), P_)
    g.done()
    m = Vector((0, y(sum(kp['s']) / 2), sum(ys_['z']) / 2))
    moduller.tutucu('y_kit_yuva', 'yapistirma', 'kit_yuva', 'carrier_rear', (0, o.s_of(m), m.z), (0, 0, 1),
                    'iki bilesenli epoksi: kopru uc kolun altina; tirnaklar orta ve sol kola yandan dayanir, dayama pim gobeginin onune gelir', 'tezgah')
    r, L = K['cam']
    uc = {}
    for ad, sg in YAN:
        c = merkez(sg)
        g = G("kit_anahtar_" + ad, coll)
        g.cyl(c, r, L, 'glass', d=X, seg=14)
        g.cyl(c, .028, L + 2 * K['bacak'], 'steel', d=X, seg=6)
        g.done()
        moduller.tutucu('g_kit_anahtar_' + ad, 'gecme', 'kit_anahtar_' + ad, 'kit_yuva', (c.x, o.s_of(c), c.z), tuple(-n),
                        'yumusak silikon; bacak cama 3 mm’den yakin bukulmez, uclar makaronlu', 'tezgah')
        uc[ad] = [c + X * (s_ * (L / 2 + K['bacak'])) for s_ in (-sg, sg)]                    # (ic uc = toprak, dis uc = sinyal)
    # tel: ped -> asagi -> rayin altindan arkaya -> koprunun on yuzu boyunca iki yana -> her bacaga dusus
    T = K['tel']
    pd = pedler()
    p0 = Vector((T['x'], pd['GND'].y - .06, pd['GND'].z))
    p1 = Vector((T['x'], p0.y, T['z']))
    p2 = Vector((T['x'], y(T['s']), T['z']))
    g = G("kit_tel", coll)
    boy = 0.0
    for a, b, rr in ((p0, p1, T['r']), (p1, p2, T['r'])):
        g.rod(a, b, rr, TEL, seg=8)
        boy += (b - a).length
    xs = sorted(q.x for v in uc.values() for q in v)
    g.rod(Vector((xs[0], p2.y, T['z'])), Vector((xs[-1], p2.y, T['z'])), T['r2'], TEL, seg=8)
    for v in uc.values():
        for q in v:
            a_ = Vector((q.x, p2.y, T['z']))
            g.rod(a_, q - (q - a_).normalized() * .08, .045, TEL, seg=6)                   # lehim payi: tel bacak ucunun 0,8 mm onunde biter
    g.done()
    tel = {}
    for ad, v in uc.items():
        for ag, q in ((KIT_PED['toprak'] + '_' + ad, v[0]), (KIT_PED[ad], v[1])):
            tel[ag] = round((p1 - p0).length + (p2 - p1).length + abs(q.x - T['x']) + (q - Vector((q.x, p2.y, T['z']))).length, 1)
    moduller.tutucu('l_kit_tel', 'yapistirma', 'kit_tel', 'zone_R', (p0.x, o.s_of(p0), p0.z), (0, 1, 0), 'lehim: R_KIT pedleri (toprak, A, B); 3 x 28 AWG, koprunun on yuzune iki damla silikon', 'tezgah')
    v3 = lambda p: [round(p.x, 3), round(o.s_of(p), 3), round(p.z, 3)]                       # noqa: E731
    out = dict(kod=KIT_KOD, anahtar={}, miknatis={}, ped={k: v3(p) for k, p in pd.items()}, tel_cm=tel, n=list(n), d=list(d),
               aralik_mm=round(10 * K['aralik'], 2), kay_mm=round(10 * K['kay'], 2), mik_mm=[20 * K['mik'][0], 10 * K['mik'][1]])
    for ad, sg in YAN:
        gm, yz, _e = miknatis(sg)
        out['anahtar'][ad] = dict(merkez=v3(merkez(sg)), eksen=[1, 0, 0], cam_mm=[20 * r, 10 * L], ped=KIT_PED[ad])
        out['miknatis'][ad] = dict(merkez=v3(gm), yuz=v3(yz), eksen=[round(c, 3) for c in n])
    return out
