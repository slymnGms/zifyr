# -*- coding: utf-8 -*-
"""kartlar.py - ANA KART, bolge ve modul kartlari: doku/<ad>.json yerlesimi + doku/kartlar.json cercevesi. Nesnelerin agi degisir; ad, yer, ebeveyn ayni."""
import json
import math
import os
from mathutils import Matrix, Vector
from . import hazir, soketler
from . import kilif as K
from .alet import Y, cer, dort, yuvar, serit, tasi, dondur, YANK
from .kart import levha
from .malzeme import DOKU
from .yazilar import CIP, PARCA_YAZI, direnc

DOSYA = {'ana_kart': 'ana', 'zone_F': 'zone_f', 'zone_R': 'zone_r', 'yan_karti_L': 'yan_l', 'yan_karti_R': 'yan_r', 'port_karti': 'port', 'pi_serit': 'serit', 'motor_karti': 'motor', 'kamera_karti': 'kamera'}
IKI_KOD = {'0603', '0805', '1206', '1210', '1812', '2410', '0402'}


def cerceve(V):
    M = Matrix(V['R']).to_4x4()
    M.translation = Vector(V['o'])
    return M @ Matrix.Scale(.1, 4)


def _bicak_yuva():
    """Mini bicak sigorta yuvasi (Keystone 3568 sinifi, dik) + 5 A sigorta."""
    y = Y()
    y.prizma(dort(16.0, 6.9, .5, 2), .2, 8.6, 'pbt_siyah', .15, .25)
    for s in (-1, 1):
        y.kutu((s * 3.4, 0, 8.62), (3.4, 1.2, .1), 'delik', .01)
        for q in (-1.7, 1.7):
            y.prizma(dort(.6, 1.2, .1, 1, (s * 4.96, q)), -3.2, .4, 'kalay', .2, 0)
    y.prizma(dort(10.9, 3.6, .4, 3), 8.6, 15.6, 'pc_bej', .2, .35)
    y.prizma(dort(10.9, 3.9, .4, 3), 13.0, 16.2, 'pc_bej', .2, .35)
    y.prizma(yuvar(serit([(-3.4, 9), (-3.4, 12.2), (-1.2, 13.6), (1.2, 12.6), (3.4, 12.2), (3.4, 9)], .9, .8), .05), -.35, .35, 'kalay', .03, .03, M=YANK)
    y.yazi('5', 2.4, 'baski_beyaz', tasi(0, 0, 16.2), z=.02)
    return y


def _telli_ntc():
    y = Y()
    y.don([(0, 3.2), (.9, 3.35), (1.45, 4.2), (1.5, 5.0), (1.2, 5.9), (.6, 6.3), (0, 6.4)], 'renk:.02,.02,.022,.35', 20)
    for s in (-1, 1):
        y.tel([(s * 1.27, 0, -2.2), (s * 1.27, 0, 1.0), (s * 1.0, 0, 2.4), (s * .5, 0, 3.6)], .25, 'kalay', 10)
    return y


def _led(renk):
    """0603 tani isigi: 1,6 x 0,8 mm taban, uclari kalayli, ustu renkli saydam recine. Yesil ve sari yanik, kirmizi (ariza) sonuk cizilir."""
    y = Y()
    y.kutu((0, 0, .15), (1.56, .8, .28), 'lcp_beyaz', .02)
    for s in (-1, 1):
        y.kutu((s * .66, 0, .17), (.30, .82, .33), 'kalay', .02)
    y.prizma(dort(1.06, .78, .06, 2), .29, .72, {'yeşil': 'isik_yesil', 'sarı': 'isik_sari'}.get(renk, 'isik_kirmizi'), .05, .06)
    return y


def _ws2020():
    y = Y()
    y.prizma(dort(2.2, 2.0, .1, 1), .05, .84, 'lcp_beyaz', .03, .05)
    y.prizma(dort(1.7, 1.5, .2, 2), .84, .85, 'opal')
    y.kutu((-.2, .1, .85), (.35, .35, .02), 'delik', .005)
    return y


def _elko_th():
    y = Y()
    y.don([(0, .1), (3.7, .1), (3.95, .4), (3.95, 1.3), (3.65, 1.7), (3.65, 1.95), (3.98, 2.4), (3.98, 11.0), (3.7, 11.5), (3.2, 11.45)], 'renk:.013,.016,.030,.32', 48, keskin=55)
    y.don([(3.25, 11.42), (0, 11.42)], 'al', 40)
    for a in (0, 60, 120):
        y.kutu((0, 0, 11.43), (5.4, .18, .04), 'delik', .01, M=dondur(a))
    p = [(4.0 * math.cos(math.radians(150 + 6 * i)), 4.0 * math.sin(math.radians(150 + 6 * i))) for i in range(11)]
    y.prizma(yuvar(p + [(a * .985, b * .985) for a, b in p][::-1], .01), 2.6, 10.8, 'baski_gri')
    for s in (-1, 1):
        y.don([(.3, -2.6), (.3, .2)], 'kalay', 12, M=tasi(s * 1.75, 0, 0))
    return y


def govde(t, d):
    """Parca yereli (ped sirasi kart_ciz.pedler ile ayni)."""
    yz = CIP.get(d, ([], ''))[0]
    if d.startswith('LED '):
        return _led(d[4:])
    if t in IKI_KOD and t != '2410':
        if d.startswith(('F', 'MF-', '1812L')) or t == '1812':
            return K.ptc(PARCA_YAZI.get(d, ''))
        if d.endswith(('R', 'k', 'M')) or d.split()[0].replace('k', '').replace('R', '').replace('M', '').isdigit():
            return K.direnc(t, direnc(d))
        if d.startswith(('NTC', 'ABNTC')):
            return K.seramik(t, renk='renk:.05,.045,.045,.4')
        return K.seramik(t, renk='seramik_bej' if d.startswith(('15p', '330p')) else 'seramik_kahve')
    if t == '2410':
        return K.sigorta_2410(PARCA_YAZI.get(d, ''))
    if t == '7343':                                                  # polimer tantal: kutu govde, arti ucta serit
        y = Y()
        y.prizma(dort(7.3, 4.3, .25, 2), .15, 2.9, 'renk:.035,.035,.04,.45', .15, .2)
        y.kutu((-2.75, 0, 2.91), (.7, 4.0, .02), 'baski_gri', .005)
        for s in (-1, 1):
            y.kutu((s * 3.45, 0, .55), (.5, 2.4, 1.0), 'kalay', .05)
        return y
    if t in ('SMA', 'SMB'):
        return K.sma(t, PARCA_YAZI.get(d, ''))
    if t in ('SOD-323', 'SOD-523'):
        L, W, H, U = (1.7, 1.25, .95, 2.5) if t == 'SOD-323' else (1.2, .8, .6, 1.6)
        y = Y()
        y.prizma(dort(L, W, .06, 2), .06, H, 'epoksi', .05, .05)
        for s in (-1, 1):
            y.kutu((s * (L / 2 + U / 2) / 2, 0, .1), ((U - L) / 2 + .1, .3, .14), 'kalay', .02)
        y.kutu((-L / 2 + .25, 0, H + .003), (.18, W * .86, .006), 'baski_gri', .001)      # katot cizgisi: 1. ped
        return y
    if t == 'PH-5':                                                  # dik JST PH: ustu acik kutu, bes igne
        y = Y()
        y.kutu((0, -.55, .45), (11.9, 4.5, .8), 'pbt_fildisi', .1)
        for a, b, e, u in ((0, -2.55, 11.9, .5), (0, 1.45, 11.9, .5), (-5.7, -.55, .5, 4.5), (5.7, -.55, .5, 4.5)):
            y.kutu((a, b, 3.0), (e, u, 5.9), 'pbt_fildisi', .08)
        for i in range(5):
            y.kutu((-4 + 2.0 * i, 0, 1.6), (.5, .5, 6.6), 'kalay', .04)
        return y
    if t in ('SOT-23', 'SOT-23-5', 'SC-70-5', 'VSSOP-10', 'SOT-23-6', 'SOIC-8', 'TSSOP-14', 'SSOP-8'):
        return K.marti(t, yz)
    if t == 'DSG':
        return K.qfn(2, 2, .75, yz, .42, [(s * .92, .75 - .5 * i, .2, .24) for s in (-1, 1) for i in range(4)])
    if t == 'HR16':
        return K.qfn(3.5, 4.0, 1.0, yz, .55, [(s * 1.68, 1.5 - .5 * i, .2, .26) for s in (-1, 1) for i in range(7)])
    if t == 'XAL7070':
        return K.xal()
    if t == 'SRP6060':                                               # 6,6 x 6,4 x 6,0 mm
        y = Y()
        y.prizma(dort(6.6, 6.4, .35, 3), .12, 6.0, 'demir_tozu', .12, .22)
        for s in (-1, 1):
            y.kutu((s * 2.02, 0, .1), (1.6, 5.4, .2), 'kalay', .03)
        y.yazi('5R6', 1.5, 'baski_beyaz', tasi(0, 0, 6.0), en=4.2)
        return y
    if t == 'QFN36':
        return K.qfn(6, 6, .9, yz or ['USB2514B'], .7, [(s * 2.92, 2 - .5 * i, .2, .24) for s in (-1, 1) for i in range(9)] + [(2 - .5 * i, s * 2.92, .24, .2) for s in (-1, 1) for i in range(9)])
    if t == 'XTAL':
        y = Y()
        y.prizma(dort(3.2, 2.5, .2, 2), .02, .5, 'seramik_bej', .02, .03)
        y.prizma(dort(2.8, 2.1, .25, 3), .5, .8, 'nikel', .03, .06)
        y.yazi('24.000', .5, 'lazer', tasi(0, 0, .8), en=2.2)
        return y
    if t == 'BOBIN4':
        y = Y()
        y.prizma(dort(4, 4, .4, 3), .08, 2.0, 'demir_tozu', .06, .15)
        return y
    if t in ('ELKO10', 'ELKO8', 'ELKO6'):
        return K.elko_smd(*{'ELKO10': (10.0, 10.2), 'ELKO8': (8.0, 10.2), 'ELKO6': (6.3, 7.7)}[t], tuple(d.split()[:2]))
    if t == 'MINI1':
        y = Y()
        hazir.esp_modul(y, 15.4, 20.5, (13.2, 14.6), ('ESPRESSIF', 'ESP32-S3-MINI-1'), 2.4)
        return y
    if t == 'ELKO_TH':
        return _elko_th()
    if t == 'POL':
        y = Y()
        with y.it(tasi(-20.3, -10.15, 5.2)):                             # igne basligi ustunde (alt kart 3,4 mm)
            hazir.pololu(y)
        for a in (-18.4, 18.4):                                          # kartta sekiz tel deligi: modul kisa 18 AWG tellerle durur
            for b in (-7.6, -1.9, 1.9, 7.6):
                y.tel([(a, b, -2.6), (a, b, 5.3)], .51, 'kalay', 10)
        return y
    if t == 'GY521':
        y = Y()
        with y.it(tasi(-10.5, -8.0, 4.2)):
            hazir.gy521(y)
        with y.it(tasi(0, -6.6, 0)):
            y.kat(K.baslik(8, 1, ust=2.4))
        return y
    if t == 'BICAK':
        return _bicak_yuva()
    if t == 'TELLI':
        return _telli_ntc()
    if t == 'WS2020':
        return _ws2020()
    if t == 'SOK2X6':                                                    # Samtec SSW-106: 8,51 mm govde; 12. delik tipali
        y = Y()
        y.prizma(dort(4.95, 15.3, .15, 1), .05, 8.51, 'pbt_siyah', .08, .1)
        for i, (x, q, _w, _h) in enumerate(_ped(t)):
            if i < 11:
                y.kutu((x, q, 8.52), (.9, .9, .06), 'delik', .01)
            with y.it(tasi(x, q, -1.6)):
                K.lehim_tht(y, .85, .32, 1.0, 0, k=12)
        return y
    return None


def _lehim(y, t, ped=None):
    """SMD lehim yakalari. ped: cizilmis karttan pedler (parca yereli)."""
    if t in ('TP', 'POL', 'GY521', 'BICAK', 'TELLI', 'MINI1', 'ELKO_TH', 'DSG', 'HR16', 'SOK2X6', 'PH-5'):
        return
    kod = t if t in K.CHIP else None
    for x, q, w, h in ped or _ped(t):
        if kod:
            L, W, H, e = K.CHIP[kod]
            s = 1 if x > 0 else -1
            K.lehim_ped(y, x, q, w, h, s * (L / 2 - e / 2 + .02), 0, e + .05, W + .03, H * .6, 3)
        else:
            K.lehim_ped(y, x, q, w, h, x * .96, q * .97 if abs(q) > .1 else q, w * .62, h * .7, .16 if w * h < 1.2 else .5, 3)


def _ped(t):
    """kart_ciz.pedler'in Blender tarafi: PIL'e baglanmadan ayni tablo."""
    import ast
    global _PT
    if _PT is None:
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kart_ciz.py'), encoding='utf-8').read()
        ag = ast.parse(src)
        al = [n for n in ag.body if (isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') in ('IKI', 'MRT')) or (isinstance(n, ast.FunctionDef) and n.name == 'pedler')]
        _PT = {}
        exec(compile(ast.Module(al, []), 'kart_ciz', 'exec'), _PT)
    return [(p[1], p[2], p[3], p[4]) for p in _PT['pedler'](t)]


_PT = None


def soket_koy(y, V, dik_kart=1.6, ayaklar=None):
    """ayaklar: {soket: [(x, y)]} cizilmis karttaki bacak delikleri; yoksa ayaklar aile kuralindan."""
    for ad, s in V['soket'].items():
        if s['sok'] is None:
            continue
        A, U, P = Vector(s['a']), Vector(s['u']), Vector(s['p'])
        X = A.cross(U)
        F = Matrix((X, A, U)).transposed().to_4x4()
        F.translation = P
        t = s['tip']
        if t[:2] in soketler.AILE:
            dik = abs(A.z) > .7
            yan = abs(X.z) > .7
            yer = [F.inverted() @ Vector((a, b, 0)) for a, b in ayaklar[ad]] if ayaklar and ad in ayaklar else None
            yer = yer and [(q.x, q.z) if dik else (q.x, q.y) for q in yer]
            y.kat(soketler.baslik_soket([v / 10 for v in s['sok']], t, '' if t[:2] == 'gh' else 'Y' if dik and not yan else '' if yan or yer else 'Z', yer=yer), F)


def kart(ob, V, ad, maske='siyah'):
    J = json.load(open(os.path.join(DOKU, ad + '.json'), encoding='utf-8'))
    y, hz = Y(), {}
    W, H, T = V['W'], V['H'], V['T']
    with y.it(cerceve(V)):
        dl = []
        for q in J['delik']:                                        # kenara tasan ya da ust uste binen delik cizilmez
            if q[2] / 2 + .2 < q[0] < W - q[2] / 2 - .2 and q[2] / 2 + .2 < q[1] < H - q[2] / 2 - .2 and all(math.dist(q[:2], e[:2]) > (q[2] + e[2]) / 2 + .1 for e in dl):
                dl.append(q)
        with y.it(tasi(0, H, 0)):
            levha(y, W, H, [(x, H - q, c, k) for x, q, c, k in dl], ('kart:%s_ust:%s:altin' % (ad, maske), 'kart:%s_alt:%s:altin' % (ad, maske)), t=T, dis=[(a, H - b) for a, b in J['dis']] if J.get('dis') else None)
        for p in J['parca']:
            an = (p['tur'], p['deger'], json.dumps(p.get('ped')))
            if an not in hz:
                z = Y()
                g = govde(*an[:2])
                if g is not None:
                    z.kat(g)
                _lehim(z, p['tur'], p.get('ped'))
                hz[an] = z
            M = tasi(p['x'], p['y'], 0) if p['yuz'] == 'ust' else tasi(p['x'], p['y'], -T) @ dondur(180, 'Y')
            y.kat(hz[an], M @ dondur(p['aci']))
        soket_koy(y, V, ayaklar=J.get('ayak'))
        if ad == 'ana':
            _ana_ek(y, V)
        if ad == 'serit':
            _serit_ek(y, V)
    ob.data = y.ag(ob.name)
    return len(J['parca'])


def _ana_ek(y, V):
    """ESP32 modulu (soketli) ve X0'in erkek yarisi (altta)."""
    import ana_pcb
    E = ana_pcb.esp()
    for x in (-E['sira'], E['sira']):                               # disi basliklar 1 x 22, 8,5 mm
        with y.it(tasi(E['u'] + x, sum(E['v_sira']) / 2, 0) @ dondur(90)):
            y.prizma(dort(22 * 2.54, 2.5, .15, 1), .05, E['baslik'], 'pbt_siyah', .08, .1)
            for i in range(22):
                y.kutu(((i - 10.5) * 2.54, 0, E['baslik'] + .02), (.9, .9, .06), 'delik', .01)
                with y.it(tasi((i - 10.5) * 2.54, 0, -V['T'])):
                    K.lehim_tht(y, .8, .3, 1.4, 0, k=12)
    with y.it(tasi(E['u'] + E['en'] / 2, E['v_usb'], E['ust']) @ dondur(180)):
        hazir.devkit(y)
    m = 'pbt_dogal'
    with y.it(tasi(62.0, 88.2, -V['T']) @ dondur(180, 'Y')):
        y.canak(dort(15.0, 59.4, .6, 3), 0, 14.1, 1.2, 3.0, m, b=.15)
        for i in range(12):
            for s in (-1, 1):
                y.prizma(dort(1.07, 1.07, .1, 1, (s * 2.75, -23.1 + 4.2 * i)), -V['T'] - 1.8, 9.3, 'kalay', .2, .35)
        for i in range(11):
            for s in (-1, 1):
                y.kutu((s * 6.0, -21.0 + 4.2 * i, 7.5), (.9, .8, 9.0), m, .1)
    for i in range(12):
        for s in (-1, 1):
            with y.it(tasi(62.0 + s * 2.75, 88.2 - 23.1 + 4.2 * i, 0)):
                K.lehim_tht(y, 1.2, .6, 1.8, 0, 1)


def _serit_ek(y, V):
    """Pi seridinin alti: 2 x 20 yuksek soket Pi basligina iner; iki 16 mm ara parca, ustte M2,5 vida baslari."""
    import serit_pcb as sp
    H, T = V['H'], V['T']
    alt = -T - sp.ARA                                               # Pi kartinin ust yuzu
    r, x0, x1, y0, y1, h = next(p for p in sp.parcalar() if p[0] == 'J_PI')
    cx, cy = (x0 + x1) / 2, H - (y0 + y1) / 2
    y.prizma(dort(x1 - x0, y1 - y0, .3, 2, (cx, cy)), alt + 2.6, -T, 'pbt_siyah', .15, .2)
    for i in range(20):
        for s in (-1, 1):
            y.prizma(dort(.64, .64, .1, 1, (cx + (i - 9.5) * 2.54, cy + s * 1.27)), -T, 2.0, 'altin', .1, .1)
    for a, b in sp.VIDA:
        with y.it(tasi(a, H - b, 0)):
            y.don([(1.4, alt), (2.5, alt), (2.5, -T), (1.4, -T)], 'pbt_dogal', 6, keskin=20)
            y.don([(0, 2.0), (1.7, 2.0), (2.25, 1.6), (2.25, 0), (0, 0)][::-1], 'celik', 32, keskin=40)


def pi_5v(ob, V):
    y = Y()
    with y.it(cerceve(V)):
        hazir.hcw(y, [s['p'][0] for s in V['soket'].values()])
    ob.data = y.ag(ob.name)


def gnss(ob, V):
    y = Y()
    with y.it(cerceve(V)):
        hazir.gps(y, V['W'], V['H'])
        soket_koy(y, V)
    ob.data = y.ag(ob.name)


def kamera(ob, sk, FIS):
    """Cerceve soketten geri kurulur: soket kartin on yuzunde alt kenarda (p = kart merkezi - 12,5 mm; mercekten 14,5 mm iceride)."""
    p, asagi, on = Vector(sk['p']), Vector(sk['a']), None
    u = Vector(sk['u'])
    # yerel (demet.cerceve): u = kart normali yonu; mercek yonu -u ya da +u: eski agin merkezine gore secilir
    me = ob.data
    c = sum((v.co for v in me.vertices), Vector()) / len(me.vertices)
    ic = u if (c - p).dot(u) > 0 else -u
    uc = max((v.co - p).dot(ic) for v in me.vertices), min((v.co - p).dot(ic) for v in me.vertices)
    # mercek ucu soketten 14,5 mm, kartin arkasi 7,6 mm uzakta: uzun taraf mercek
    on = ic if abs(uc[0]) > abs(uc[1]) else -ic
    yuk = -asagi
    m0 = p + yuk * 1.25 - on * .15                                  # kart on yuzu merkezi
    X = yuk.cross(on)
    M = Matrix((X, yuk, on)).transposed().to_4x4()
    M.translation = m0
    y = Y()
    with y.it(M @ Matrix.Scale(.1, 4)):
        hazir.kamera(y)
    F = Matrix((asagi.cross(u), asagi, u)).transposed().to_4x4()
    F.translation = p
    with y.it(F @ Matrix.Scale(.1, 4)):
        y.kat(soketler.baslik_soket(FIS['sh4']['sok'], 'sh4', ''))
    ob.data = y.ag(ob.name)


assert cer
