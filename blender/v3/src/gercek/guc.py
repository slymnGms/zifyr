# -*- coding: utf-8 -*-
"""guc.py - GUC KARTI: elektrik/kicad/guc.kicad_pcb'nin gercek hali (doku/guc.json + guc_ust/alt.png). Nesne 'guc_karti' adini ve yerini korur."""
import json
import math
import os
from mathutils import Matrix, Vector
from . import soketler
from . import kilif as K
from .alet import Y, cer, tasi, dondur, dort
from .kart import levha
from .malzeme import DOKU
from .yazilar import CIP, direnc

MASKE = 'siyah'
_SON = {'VSONP-8-1EP_5x6_P1.27mm', 'TDSON-8-1'}
_MARTI = {'SOT-23': 'SOT-23', 'SOT-23-5': 'SOT-23-5', 'SOT-23-8': 'SOT-23-8', 'TSOT-23-8': 'TSOT-23-8', 'SOT-363_SC-70-6': 'SC70-6',
          'VSSOP-8_3x3mm_P0.65mm': 'VSSOP-8', 'MSOP-10_3x3mm_P0.5mm': 'VSSOP-10', 'TSSOP-16_4.4x5mm_P0.65mm': 'TSSOP-16'}
F_ADET = {'0451001.MRL 1 A': '1A', '0451004.MRL 4 A': '4A'}


def yazi(d):
    return CIP.get(d, ([], ''))[0]


def govde(p):
    """parca -> (Y, lehim gerekli mi). None: govdesi yok (test noktasi, delik, bag, dizilmeyen)."""
    k, d = p['kilif'], p['deger']
    if p['dnp'] or p['ref'] in ('K1', 'R182', 'R116') or k.startswith(('Bag_', 'MountingHole', 'TestPoint', 'Tel_')):
        return None
    m = lambda s: next((x for x in ('0402', '0603', '0805', '1206', '1210', '1812', '2512') if x in s), None)
    if k.startswith('R_') and 'Shunt' not in k:
        kod = m(k)
        return K.direnc(kod, direnc(d) if kod != '2512' else '47R0')
    if k.startswith('C_'):
        kod = m(k)
        return K.seramik(kod, renk='seramik_bej' if d in ('15p', '1n') else 'seramik_kahve')
    if k.startswith('CP_'):
        y = Y()                                               # KiCad: pim 1 (0,0), govde merkezi x = 1,75
        y.kat(K.polimer(8.0, 11.5, ('470', '25V')), tasi(1.75, 0, 0) @ dondur(90))
        for x in (0, 3.5):
            y.don([(.3, -3.2), (.3, .6)], 'kalay', 12, M=tasi(x, 0, 0))
        return y
    if k in _MARTI:
        return K.marti(_MARTI[k], yazi(d) if d != 'BAT54' else [])
    if k in _SON:
        return K.son5x6(yazi(d))
    if k.startswith('VQFN-HR-16'):
        pd = []
        for q in p['ped']:
            x, yy = yerel(p, q)
            w, h = (q['w'], q['h'])
            pd.append((max(-1.72, min(1.72, x)), max(-1.97, min(1.97, yy)), min(w, .5), min(h, .5)))
        return K.qfn(3.5, 4.0, 1.0, yazi(d), .55, pd, 0)
    if k.startswith('WSON-12'):
        return K.qfn(3, 3, .75, yazi(d), .5, [(s * 1.42, 1.25 - .5 * i, .2, .24) for s in (-1, 1) for i in range(6)])
    if k.startswith('Texas_DSG'):
        return K.qfn(2, 2, .75, yazi(d), .42, [(s * .92, .75 - .5 * i, .2, .24) for s in (-1, 1) for i in range(4)])
    if k.startswith('D_SM'):
        return K.sma(k[2:5], {'SMCJ16A': SMC, 'SMBJ16A': SMB, 'B140-13-F': B140}[d])
    if k == 'D_SOD-323':
        return K.sod323()
    if k.startswith('Fuse_Litt'):
        return K.sigorta_2410(FUSE.get(d, ''))
    if k.startswith('Fuse_1812'):
        return K.ptc(_PY.get('1812L020PR', ''))
    if k.startswith('L_Coil'):
        return K.xal(XAL)
    if 'Shunt' in k:
        return K.sont(_PY.get('RS1', ()))
    if k.startswith('JST_PH'):
        return K.jst(int(k.split('S')[2][0]) if False else int(k.split('_S')[1][0]), 'PH')
    if k.startswith('JST_XH'):
        return K.jst(int(k.split('_S')[1][0]), 'XH')
    if k.startswith('JST_GH'):                                # yatik, agiz ayak izinin -y'sinde; olcu JST GH: 1,25 mm adim, 4,25 derin, 4,05 yuksek
        n = int(k.split('_SM')[1][:2])
        y = Y()
        y.kat(soketler.baslik_soket([(1.25 * (n - 1) + 4.5) / 10, .425, .405], 'gh%d' % n, ''), tasi(0, -2.4, 2.08) @ dondur(180))
        return y
    if k.startswith('AMASS'):
        return K.xt60pw('-F_' in k)
    if k.startswith('PinHeader'):
        y = Y()                                               # KiCad yatay baslik: igneler +x'e, sira -y'ye iner
        y.kat(K.baslik(3, yatik=True), dondur(90) @ tasi(-2.54, 0, 0))
        return y
    if k.startswith('Molex'):
        return K.bmi_disi(12, [yerel(p, q) for q in p['ped'] if not q['ad']])
    if k.startswith('MIDI'):
        return K.midi(F0)
    if k.startswith('ATO'):
        y = Y()
        y.kat(K.bicak('ATO', '20'), tasi(-3.2, 0, 0))
        for s in (-1, 1):
            y.kat(K.klips((-5.1, 5.1), .8, 6.0), tasi(0, s * 4.6, 0))
        return y
    if k.startswith('MINI'):
        y = Y()
        y.kat(K.bicak('MINI', '5'), dondur(180) @ tasi(-3.6, 0, 0))
        for s in (-1, 1):
            y.kat(K.klips((-5.1, 5.1), .8, 4.4), tasi(0, s * 3.75, 0))
        return y
    print('GUC: govdesi olmayan kilif', k)
    return None


# kaynagi bulunmayan yazilar bos; bulununca yazilar.py'den gelir
from .yazilar import PARCA_YAZI as _PY   # noqa: E402
SMC, SMB, B140, XAL, F0 = (_PY.get(k, '') for k in ('SMCJ16A', 'SMBJ16A', 'B140-13-F', 'XAL7070-472', '0498060.M'))
FUSE = {k: _PY.get(k, '') for k in F_ADET}


def cerceve(p):
    """Ayak izi yereli (x, y yukari, z karttan disari) -> kart yereli. Alt yuzde KiCad dosyasi zaten aynali tutar."""
    a = math.radians(p['aci'])
    c, s = math.cos(a), math.sin(a)
    if not p['alt']:
        M = Matrix(((c, -s, 0, p['x']), (s, c, 0, -p['y']), (0, 0, 1, 0), (0, 0, 0, 1)))
    else:
        M = Matrix(((c, s, 0, p['x']), (s, -c, 0, -p['y']), (0, 0, -1, -1.6), (0, 0, 0, 1)))
    return M


def yerel(p, q):
    v = cerceve(p).inverted() @ Vector((q['x'], -q['y'], 0))
    return v.x, v.y


def lehimle(y, p):
    """Pedlere gore lehim: SMD yaka, delikli ped konisi. Parca yerelinde."""
    k = p['kilif']
    tht = [q for q in p['ped'] if q['delik'] and q['ad']]
    for q in tht:
        x, yy = yerel(p, q)
        rp = min(q['w'], q['h']) / 2
        d = q['delik'][0]
        if k.startswith('MIDI'):
            continue                                          # pres gecme: lehim yok, pim ucu
        rb = {'AMASS': 1.3, 'Molex': .62, 'JST_P': .3, 'JST_X': .38, 'PinHe': .38, 'CP_Ra': .3, 'ATO_K': .75, 'MINI_': .55, 'Tel_1': 1.15}[k[:5]]
        with y.it(tasi(x, yy, -1.6)):
            K.lehim_tht(y, rp, rb, 1.9, 0, -1, kx=max(1.0, max(q['w'], q['h']) / min(q['w'], q['h'])) if k.startswith('Molex') else 1.0)
        assert d
    if k.startswith('MIDI'):
        for q in tht:
            x, yy = yerel(p, q)
            y.prizma(dort(1.05, 1.05, .15, 1, (x, yy)), -3.4, .1, 'kalay', .3, 0)
        return
    if tht or k.startswith(('Bag_', 'TestPoint', 'Mounting')) or p['dnp']:
        return
    dik = p['aci'] % 180
    for q in p['ped']:
        if not q['ad'] or not any('Cu' in c for c in q['kat']) or not any('Paste' in c or c.startswith('*') for c in q['kat']):
            continue
        x, yy = yerel(p, q)
        w, h = q['w'], q['h']
        da = (q['aci'] - p['aci']) % 180
        if abs(da - 90) < 1:
            w, h = h, w
        kod = next((c for c in K.CHIP if c in k and k[:2] in ('R_', 'C_', 'Fu')), None)
        if kod and 'Shunt' not in k:
            L, W, H, e = K.CHIP[kod]
            H = {'0603': .8, '0805': 1.2, '1210': 2.4}.get(kod, H) if k[0] == 'C' else H
            s = 1 if x > 0 else -1
            K.lehim_ped(y, x, yy, w, h, s * (L / 2 - e / 2 + .02), 0, e + .05, W + .03, H * .62)
        elif k.startswith('D_SM') or k.startswith('Fuse_Litt'):
            ic = {'SMA': 2.05, 'SMB': 2.2, 'SMC': 3.45}.get(k[2:5], 2.35)
            s = 1 if x > 0 else -1
            K.lehim_ped(y, x, yy, w, h, s * ic, 0, 1.1, h * .8, .75 if k[0] == 'D' else 1.3)
        elif w * h > 4 or 'L_Coil' in k:
            K.lehim_ped(y, x, yy, w, h, x * .97, yy * .97, w * .86, h * .9, .16)
        else:
            K.lehim_ped(y, x, yy, w, h, x * .96, yy * .96, w * .62, h * .62, .14 if min(w, h) < .5 else .2, 3)
    assert dik is not None


def kur(ob0, gx0=1.7, gs1=37.1, gz=7.06, HL=28.8, tel=None):
    """Nesnenin (guc_karti) agini gercek kartla degistirir; ag eskisi gibi model koordinatinda (cm). Yer, ad, ebeveyn ayni kalir."""
    V = json.load(open(os.path.join(DOKU, 'guc.json'), encoding='utf-8'))
    M0 = Matrix.Translation((gx0, gs1 - HL, gz)) @ Matrix.Scale(.1, 4)       # kart yereli (mm) -> model (cm)
    y, dl, onb = Y(), [], {}
    for p in V['parca']:
        for q in p['ped']:
            if q['delik']:
                d = q['delik']
                if len(d) > 1:
                    a = q['aci'] % 180
                    dl.append((q['x'], q['y'], min(d), True, max(d) - min(d)) if abs(a) < 1 or abs(a - 180) < 1 else (q['x'], q['y'], min(d), True))
                else:
                    dl.append((q['x'], q['y'], d[0], bool(q['ad'])))
    with y.it(M0):
        levha(y, V['W'], V['H'], dl, ('kart:guc_ust:%s:altin' % MASKE, 'kart:guc_alt:%s:altin' % MASKE))
        for p in V['parca']:
            an = (p['kilif'], p['deger'], p['ref'] if p['kilif'].startswith('Molex') else '')
            if an not in onb:
                onb[an] = govde(p)
            C = cerceve(p)
            if onb[an] is not None:
                y.kat(onb[an], C)
            with y.it(C):
                lehimle(y, p)
    if tel:                                                                  # kopru teli W1-W2: 12 AWG silikon, soyulmus cok telli uclar
        T = [Vector(q) for q in tel]
        y.tel(T, .222, 'kablo:silikon:.012,.012,.013', 28)
        for a, b in ((T[0], T[1]), (T[-1], T[-2])):
            d = (b - a).normalized()
            y.tel([a - Vector((0, 0, .34)), a, a + d * .12], .115, 'kalay', 16)
            y.tel([a + d * .02, a + d * .10], .16, 'lehim', 16)
    ob0.data = y.ag('guc_karti')
