# -*- coding: utf-8 -*-
"""
kablo.py - kablo, fis, makaron ve etiketler. Yol var olan kb_* aginin halka merkezlerinden okunur: guzergah ve dis cap DEGISMEZ.
Tel sayisi, kesiti ve hatti elektrik/netlist.json'dan gelir. Tel renkleri netlist'te yok; gorunum kurali asagidaki RENK (bkz. gercek.md).
"""
import copy
import json
import math
import os
import re
import bpy
from mathutils import Matrix, Vector
from . import soketler
from .alet import Y, _yazi_ag
from .malzeme import DOKU

PI2 = 2 * math.pi
NET = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(DOKU))), 'elektrik', 'netlist.json')
# yalitimli dis cap (mm), ince duvarli tel; silikon 12 AWG 4,5 mm (netlist tel_cap_mm)
CAP = {12: 4.5, 18: 1.9, 20: 1.6, 22: 1.35, 24: 1.15, 26: 1.0, 28: .85}
KIRMIZI, SIYAH = '.42,.012,.010', '.012,.012,.013'
SINYAL = ['.62,.42,.02', '.02,.10,.42', '.62,.60,.55', '.03,.24,.05', '.60,.16,.01', '.20,.04,.28', '.22,.22,.22', '.16,.06,.02']


def renk(hat, sira):
    if hat.startswith(('V', 'BAT_P', 'BAL_BP', 'CELL_BP', 'CHG_P', 'ESC_P', 'USB5')) and not hat.endswith('PRESENT_N'):
        return KIRMIZI if not hat.startswith(('V3', 'VPARK')) else '.50,.10,.008'
    if hat in ('GND', 'SGND', 'BAT_N', 'ESC_N', 'CELL_BN', 'BAL_BN', 'CHG_N', 'ESC_SG'):
        return SIYAH
    return {'CANH': SINYAL[0], 'CANL': SINYAL[3], 'FAZ_A': SINYAL[1], 'FAZ_B': SINYAL[0], 'FAZ_C': SINYAL[4], 'FAN_DRN': SIYAH, 'FAN_TACH': '.70,.50,.02'}.get(hat, SINYAL[sira % len(SINYAL)])


def egri(p, k=8):
    """Catmull-Rom: verilen noktalardan gecen yumusak yol."""
    P = [Vector(q) for q in p]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]
        for j in range(k):
            t = j / k
            out.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [P[-2]]


# ---------------------------------------------------------------- yol okuma
def borular(ob, k=8):
    """kb_ agindaki her boru: (merkez noktalari, yaricap)."""
    me = ob.data
    par = list(range(len(me.vertices)))

    def kok(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for e in me.edges:
        par[kok(e.vertices[0])] = kok(e.vertices[1])
    kom = {}
    for i in range(len(par)):
        kom.setdefault(kok(i), []).append(i)
    out = []
    for vs in kom.values():
        h = [[me.vertices[i].co for i in vs[a:a + k]] for a in range(0, len(vs), k)]
        c = [sum(q, Vector()) / k for q in h]
        out.append((c, sum((v - c[0]).length for v in h[0]) / k))
    return out


def ornek(P, adim):
    out = [P[0].copy()]
    for a, b in zip(P, P[1:]):
        L = (b - a).length
        if L < 1e-6:
            continue
        n = max(1, int(math.ceil(L / adim)))
        out += [a.lerp(b, i / n) for i in range(1, n + 1)]
    return out


def cerceveler(P, n0):
    T = []
    for i in range(len(P)):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)])
        T.append(t.normalized())
    n = (n0 - T[0] * n0.dot(T[0])).normalized()
    F, s = [], 0.0
    for i, p in enumerate(P):
        n = (n - T[i] * n.dot(T[i])).normalized()
        if i:
            s += (p - P[i - 1]).length
        F.append((p, T[i], n, T[i].cross(n), s))
    return F


def _dizilim(r):
    """Tel yaricaplarindan demet kesiti: [(x, y)], dis yaricap."""
    n = len(r)
    m = max(r)
    if n == 1:
        yer = [(0, 0)]
    elif n <= 5:
        R = m / math.sin(math.pi / n) if n > 2 else m
        yer = [(R * math.cos(PI2 * i / n), R * math.sin(PI2 * i / n)) for i in range(n)]
    else:
        q = n - 1
        R = max(2 * m, m / math.sin(math.pi / q))
        yer = [(R * math.cos(PI2 * i / q), R * math.sin(PI2 * i / q)) for i in range(q)] + [(0, 0)]
    return yer, max(math.hypot(*p) + m for p in yer)


_SY = {}


def _sik_yazi(metin):
    """Yazi agi ince seritlere bolunur: egri yuzeye sarilinca yuzler govdeye gomulmez."""
    if metin not in _SY:
        import bmesh
        v, f = _yazi_ag(metin)
        bm = bmesh.new()
        q = [bm.verts.new((x, y, 0)) for x, y in v]
        for t in f:
            try:
                bm.faces.new([q[i] for i in t])
            except ValueError:
                pass
        for i in range(-2, 11):
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, i * .125, 0), plane_no=(0, 1, 0))
        bm.verts.index_update()
        _SY[metin] = ([(p.co.x, p.co.y) for p in bm.verts], [tuple(p.index for p in t.verts) for t in bm.faces])
        bm.free()
    return _SY[metin]


def yuz_yazi(y, F, s0, r, metin, h, m, aci=0.0):
    """Boru uzerine sarilmis yazi: metin boru boyunca akar. h: harf boyu (cm)."""
    v, f = _sik_yazi(metin)
    if not v:
        return 0
    x0, x1 = min(p[0] for p in v), max(p[0] for p in v)
    L = (x1 - x0) * h * .9
    if s0 + L > F[-1][4] or s0 < 0:
        return 0
    ix, j = [], 0
    for px, py in v:
        s = s0 + (px - x0) * h * .9
        while j > 0 and F[j][4] > s:
            j -= 1
        while j < len(F) - 2 and F[j + 1][4] < s:
            j += 1
        a, b = F[j], F[j + 1]
        t = (s - a[4]) / max(1e-9, b[4] - a[4])
        g = aci - (py - .5) * h / r
        n = (a[2].lerp(b[2], t) * math.cos(g) + a[3].lerp(b[3], t) * math.sin(g)).normalized()
        ix.append(y.nokta(a[0].lerp(b[0], t) + n * (r + .0012), n))
    for q in f:
        y.yuz([ix[i] for i in q], m)
    return L


def _makaron(y, F, s0, s1, r, renk_, dal=.004):
    """Isiyla daralan makaron: uclari hafif acik, yuzeyi dalgali."""
    pts, rr = [], []
    P = [q for q in F if s0 - 1e-6 <= q[4] <= s1 + 1e-6]
    if len(P) < 3:
        P = [_ara_nokta(F, s0 + (s1 - s0) * i / 6) for i in range(7)]
    n = len(P)
    for i, q in enumerate(P):
        u = i / (n - 1)
        pts.append(q[0])
        rr.append(r + dal * math.sin(i * 2.1) * .5 + (.006 if u in (0, 1) else 0))
    y.tel(pts, rr, 'kablo:makaron:' + renk_, 18)


def _ara_nokta(F, s):
    s = max(0, min(F[-1][4], s))
    for a, b in zip(F, F[1:]):
        if b[4] >= s:
            t = (s - a[4]) / max(1e-9, b[4] - a[4])
            return (a[0].lerp(b[0], t), a[1].lerp(b[1], t).normalized(), a[2].lerp(b[2], t).normalized(), a[3].lerp(b[3], t).normalized(), s)
    return F[-1]


# ---------------------------------------------------------------- uc bilgisi
class Uc:
    """Kablonun bir ucu: E cikis noktasi, D yon; soket bulunduysa cerceve ve pin cikislari."""

    def __init__(self, E, D, soket, FIS, serbest):
        self.E, self.D, self.sok, self.var, self.pin, self.tip = E, D, soket, None, None, 'lehim'
        if soket is None:
            return
        self.tip = soket['tip']
        A, U = Vector(soket['a']).normalized(), Vector(soket['u']).normalized()
        X = A.cross(U).normalized()
        self.M = Matrix((X, A, X.cross(A))).transposed().to_4x4()
        self.M.translation = Vector(soket['p'])
        d = self.M.to_3x3().transposed() @ D
        if self.tip.startswith('usb') and d.y < .5:
            self.var = ('x' if abs(d.x) > abs(d.z) else 'z') + ('+' if (d.x if abs(d.x) > abs(d.z) else d.z) > 0 else '-')


def fis_agi(uc, FIS, y):
    """Fis govdesi (y'ye, model cm). -> pin cikislari (model noktasi listesi) ya da None."""
    if uc.sok is None or uc.tip == 'lehim':
        return None
    sp = FIS[uc.tip]
    M = uc.M @ Matrix.Scale(.1, 4)
    L = sp.get('L', 0) * 10
    if uc.tip[:2] in soketler.AILE:
        g, ck = soketler.fis(sp, uc.tip)
    elif uc.tip.startswith('usb'):
        y.kat(soketler.fis_usb(sp, uc.tip, uc.var), M)
        return None
    elif uc.tip in ('servo', 'dp4'):
        g, ck = soketler.fis_servo(sp)
    elif uc.tip == 'xt60':
        g, ck = soketler.fis_xt60(sp)
    elif uc.tip == 'vida':
        ck, L = [(-2.5, 0), (2.5, 0)], 1.2
        for x, _z in ck:                                              # yuksuk
            with y.it(M):
                y.tel([(x, -sp['ins'] * 10, 0), (x, 1.0, 0)], .62, 'kalay', 14)
                y.tel([(x, .6, 0), (x, 1.4, 0), (x, 4.0, 0)], [.7, 1.05, 1.35], 'renk:%s,.45' % (KIRMIZI if x < 0 else SIYAH), 16)
        return [M @ Vector((x, 3.0, 0)) for x, _z in ck]
    else:
        return None
    y.kat(g, M)
    return [M @ Vector((x, L - .8, z)) for x, z in ck]


KAMERA_KABLO = ('K_ON', 'K_ARKA', 'K_SAG', 'K_SOL')      # kilifli USB kablosu: iki ucu da kucuk kilitli fis olabilir


# ---------------------------------------------------------------- bir kablo
def kablo(obs, fa, fb, uclar, kod, bilgi, FIS, sakin=.35):
    """obs: kb_ parcalari sirayla. fa, fb: fis nesneleri (ya da None). uclar: (Uc, Uc). Aglari degistirir."""
    kb = bilgi.get('kablo') or {}
    pim = bilgi['a']['pimler']
    parca = [borular(o) for o in obs]
    ucgen = 0
    yk = [Y() for _ in obs]
    fy = {0: Y(), 1: Y()}
    ck = [fis_agi(u, FIS, fy[i]) for i, u in enumerate(uclar)]
    if len(pim) < (bilgi.get('pim') or 0):                             # bos goz var: her tel kendi numarali gozune girer
        ck = [[c[p['no'] - 1] for p in pim] if c and len(c) >= bilgi['pim'] else c for c in ck]
    bot = [FIS[u.tip]['bot'] if u.sok is not None and u.tip != 'lehim' else .4 for u in uclar]
    hatlar = [(p['hat'], p['awg'] or 26) for p in pim]
    if len(parca[0]) == 2:                                             # iki ayri 12 AWG silikon tel
        for j, (P, r) in enumerate(parca[0]):
            Q = ornek(P, .12)
            F = cerceveler(Q, Vector((0, 0, 1)) if abs((Q[1] - Q[0]).normalized().z) < .9 else Vector((1, 0, 0)))
            # hangi tel: XT60 pinine yakinlik (pin 1 = +)
            u = 1 if ck[1] else 0
            uc_nokta = Q[-1] if u else Q[0]
            i = min((0, 1), key=lambda i: (ck[u][i] - uc_nokta).length) if ck[u] else j
            hat = hatlar[i][0]
            _silikon(yk[0], F, r, hat, 12, u, ck[u][i] if ck[u] else None)
            for w, f_ in ((0, fa), (1, fb)):
                if f_ is not None:
                    e = F if w == 0 else [(p, -t, n, -b, F[-1][4] - s) for p, t, n, b, s in F[::-1]]
                    _makaron(fy[w], e, 0, bot[w] + .25, r + .045, renk(hat, 0))
    else:
        P = [q for pr in parca for q in pr[0][0]]
        r = parca[0][0][1]
        Q = [P[0]]
        for q in P[1:]:
            if (q - Q[-1]).length > 1e-5:
                Q.append(q)
        Q = ornek(Q, .13)
        n0 = uclar[0].M.col[0].to_3d() if uclar[0].sok is not None and uclar[0].tip != 'lehim' and uclar[0].var is None else Vector((0, 0, 1))
        if abs(n0.normalized().dot((Q[1] - Q[0]).normalized())) > .9:
            n0 = Vector((1, 0, 0)) if abs((Q[1] - Q[0]).normalized().x) < .9 else Vector((0, 1, 0))
        F = cerceveler(Q, n0)
        L = F[-1][4]
        # nesne sinirlari (hareketli kablo iki nesne)
        sinir = [0]
        for pr in parca[:-1]:
            e = pr[0][0][-1]
            sinir.append(min(range(len(F)), key=lambda i: (F[i][0] - e).length))
        sinir.append(len(F) - 1)
        usb = any(u.tip.startswith('usb') for u in uclar) or kod in KAMERA_KABLO
        if len(hatlar) == 1:
            _silikon(yk[0], F, r, hatlar[0][0], hatlar[0][1], 1, None)
        elif usb and kod != 'K_USBC' or r < .055:
            for k_, y in enumerate(yk):
                y.tel([q[0] for q in F[sinir[k_]:sinir[k_ + 1] + 1]], r, 'kablo:pvc:' + SIYAH, 16)
            s = 1.6
            while s < L - 1:                                           # kesitler netlist'ten
                s += (yuz_yazi(yk[0], F, s, r, 'USB 2.0  28AWG/1P + 26AWG/3C' if kod != 'K_USB' else 'USB 2.0  28AWG', .085, 'baski_beyaz', 1.2) or 9) + 2.5
        else:
            ucgen += _demet(yk, F, r, hatlar, ck, uclar, bot, sinir, kb, kod)
        for w, (u, f_) in enumerate(zip(uclar, (fa, fb))):
            if f_ is None:
                continue
            e = F if w == 0 else [(p, -t, n, -b, L - s) for p, t, n, b, s in F[::-1]]
            if u.sok is None or u.tip == 'lehim':
                _makaron(fy[w], e, 0, .4, max(r * 1.35, r + .03), SIYAH)
            elif u.tip.startswith('usb'):                              # dokme gerilim alici
                pt = [_ara_nokta(e, s) for s in [bot[w] * i / 14 for i in range(15)]]
                fy[w].tel([q[0] for q in pt], [r + .10 - .075 * i / 14 - (.018 if i % 2 else 0) for i in range(15)], 'pvc_kalip', 20)
    cift = None                                                        # [(orta nokta, yarim aralik vektoru)]
    from . import etiket                                               # basili etiketler bu hatta yapisir (etiketler.md)
    if len(parca[0]) == 2:
        A, B = (ornek(q[0], .06) for q in parca[0])                    # iki ayri kalin tel: etiket ikisini birden sarar, hat iki telin ortasidir
        cift = [((a + b) / 2, (b - a) / 2) for a in A[::2] for b in [min(B, key=lambda q: (q - a).length)]]
        F = cerceveler([q[0] for q in cift], Vector((.3, .2, 1)))
        r = parca[0][0][1]
    etiket.HAT[kod] = {'F': F, 'r': r, 'cift': cift, 'bot': tuple((bot[w] if u.sok is not None and u.tip != 'lehim' else .4) for w, u in enumerate(uclar)), 'ob': (obs[0], obs[-1])}
    for o, y in zip(obs, yk):
        o.data = y.ag(o.name)
        ucgen += len(o.data.polygons) * 2
    for w, f_ in ((0, fa), (1, fb)):
        if f_ is not None and fy[w].v:
            f_.data = fy[w].ag(f_.name)
            ucgen += len(f_.data.polygons) * 2
    return ucgen


def _silikon(y, F, r, hat, awg, u, pin):
    y.tel([q[0] for q in F], r, 'kablo:silikon:' + renk(hat, 0), 28)
    s = .9
    bas = 'baski_beyaz' if renk(hat, 0) != SINYAL[0] else 'renk:.03,.03,.03,.5'
    while s < F[-1][4] - 1:
        s += (yuz_yazi(y, F, s, r, '%d AWG' % awg, .13, bas, 1.35) or 9) + 1.3


def _demet(yk, F, r, hatlar, ck, uclar, bot, sinir, kb, kod):
    """Gevsek bukumlu cok telli demet; uclarda teller fis deliklerine acilir."""
    L = F[-1][4]
    rr = [CAP.get(a, 1.0) / 20 for _h, a in hatlar]
    orgu = bool(kb.get('kanalda')) and L > 6
    yer, D = _dizilim(rr)
    ic = r * (.93 if orgu else 1.0)
    ol = min(1.0, ic / D)
    rr = [q * ol for q in rr]
    yer = [(x * ol, y * ol) for x, y in yer]
    n = len(rr)
    tur = L / max(3.2, r * 26)                                         # gevsek bukum adimi

    def acilis(w):
        """fis pinleri (cerceve duzleminde) -> [(x, y)] ya da None"""
        if not ck[w]:
            return None
        q = F[0] if w == 0 else F[-1]
        pts = ck[w][:n] + [ck[w][-1]] * (n - len(ck[w]))
        return [((p - q[0]).dot(q[2]), (p - q[0]).dot(q[3]), (p - q[0]).dot(q[1])) for p in pts]
    A, B = acilis(0), acilis(1)

    def fark(P, don, sira):
        c, s = math.cos(don), math.sin(don)
        return sum((P[i][0] - (yer[sira[i]][0] * c - yer[sira[i]][1] * s)) ** 2 + (P[i][1] - (yer[sira[i]][0] * s + yer[sira[i]][1] * c)) ** 2 for i in range(n))
    sira = list(range(n))
    d0 = 0.0
    ref = A or B
    if ref:                                                            # tellerin demetteki yeri: pin sirasina en az capraz
        en = None
        for g in range(24):
            don = PI2 * g / 24
            bos, sr = set(range(n)), [0] * n
            for i in sorted(range(n), key=lambda i: -math.hypot(ref[i][0], ref[i][1])):
                c, s = math.cos(don), math.sin(don)
                j = min(bos, key=lambda j: (ref[i][0] - (yer[j][0] * c - yer[j][1] * s) * 5) ** 2 + (ref[i][1] - (yer[j][0] * s + yer[j][1] * c) * 5) ** 2)
                bos.discard(j)
                sr[i] = j
            f = fark(ref, don, sr)
            if en is None or f < en[0]:
                en = (f, don, sr)
        _f, d0, sira = en
        if A is None:
            d0 -= PI2 * tur
    if A and B:
        ek = min(range(24), key=lambda g: fark(B, d0 + PI2 * (tur + g / 24), sira))
        tur += ek / 24 if ek <= 12 else ek / 24 - 1
    aL = [min(L * .35, (bot[w] + .12) if c else 0) for w, c in ((0, A), (1, B))]
    yum = lambda t: t * t * (3 - 2 * t)
    nk = 9 if n > 5 else 11
    for i in range(n):
        x0, y0 = yer[sira[i]]
        yol, ix = [], []
        for j, (p, t, nn, b, s) in enumerate(F):
            don = d0 + PI2 * tur * s / L
            c, sn = math.cos(don), math.sin(don)
            u, v, e = x0 * c - y0 * sn, x0 * sn + y0 * c, 0.0
            kk = 1 + .05 * math.sin(s * 2.3 + i * 1.7)                 # elle bukulmus gorunum
            u, v = u * kk * .97, v * kk * .97
            for w, H in ((0, A), (1, B)):
                if not H:
                    continue
                m = s if w == 0 else L - s
                if m < aL[w]:
                    q = yum(m / aL[w])
                    u, v = H[i][0] * (1 - q) + u * q, H[i][1] * (1 - q) + v * q
                    if m < 1e-6:
                        e = H[i][2]
            yol.append(p + nn * u + b * v + t * e)
            ix.append(j)
        for k_, y in enumerate(yk):
            a, z = sinir[k_], sinir[k_ + 1]
            y.tel(yol[a:z + 1], rr[i], 'kablo:%s:%s' % ('silikon' if kb.get('tur') == 'silikon' else 'pvc', renk(hatlar[i][0], i)), nk)
    if orgu:                                                           # kanaldan gecen saha kablosu: PET orgu kilif + iki uc makaron
        s0, s1 = aL[0] + 1.0, L - aL[1] - 1.0
        P = [q for q in F if s0 <= q[4] <= s1]
        yk[0].tel([q[0] for q in P], r, 'kablo:orgu:.045,.045,.048', 24)
        for a in (s0 - .25, s1 - .55):
            _makaron(yk[0], F, a, a + .8, r + .02, SIYAH)
    return 0


# ---------------------------------------------------------------- hepsi
def hepsi(anc, yaz):
    from demet import FIS
    import ortak as o
    nl = json.load(open(NET, encoding='utf-8'))
    if __import__('moduller').SERIT:                              # olagan kurulum: K_BEYIN gelir, eski uc Pi kablosu duser
        __import__('sys').path.insert(0, os.path.dirname(NET))
        for y_ in nl['yapilar'].values():                         # Pi seridi ve kamera karti: olagan kurulumun kablolari
            if y_['acik']:
                __import__('denetim').yapi_kur(nl, y_)
    for f in nl['fisler']:                                        # kapali opsiyonun teli cizilmez (X6'da SHT40'in dort teli): fisin o gozu bos kalir
        for u in 'ab':
            f[u]['pimler'] = [q for q in f[u]['pimler'] if 'opsiyon' not in q or any(nl['opsiyon'].get(k_) for k_ in ([q['opsiyon']] if isinstance(q['opsiyon'], str) else q['opsiyon']) if k_ != 'isi')]
    net = {f['ad']: f for f in nl['fisler']}
    for dal, (ana_, goz) in {'F_P1': ('F_PL', (1, 2, 3)), 'F_P4': ('F_PR', (1, 2, 4)), 'R_P1': ('R_PL', (1, 2, 3)), 'R_P4': ('R_PR', (1, 2, 4))}.items():      # park kablosunun dis sensore giden kolu: uc tel
        kol_ = copy.deepcopy(net[ana_])
        for u in 'ab':
            kol_[u]['pimler'] = [dict(q, no=i + 1) for i, q in enumerate(q for q in kol_[u]['pimler'] if q['no'] in goz)]
        net[dal] = dict(kol_, ad=dal, pim=3)
    sok = []
    for m in anc.values():
        if isinstance(m, dict):
            sok += [dict(s, ad=ad) for ad, s in (m.get('soketler') or {}).items()]
    kay = {k['ad']: k for k in anc['kablolar']['baglanti']['kablolar']}
    say = {}
    for kod, k in kay.items():
        g = k['modul_grup'] if 'modul_grup' in k else None
        ds = [re.compile(d) for d in k['dugum']]
        obs = sorted((q for q in bpy.data.objects if q.type == 'MESH' and q.name.startswith('kb_') and any(d.match(q.name) for d in ds)), key=lambda q: q.name)
        if not obs or kod not in net:
            yaz('KABLO atlandi: %s (%s)' % (kod, 'nesne yok' if not obs else 'netlist yok'))
            continue
        grup = obs[0].name[3:].rsplit('_' + kod.replace('-', '_'), 1)[0]
        fs = []
        for h in 'AB':
            f = [q for q in bpy.data.objects if re.match(r'^fis_%s_%s_%s(__\w+)?$' % (re.escape(grup), re.escape(kod), h), q.name)]
            fs.append(f[0] if f else None)
        P = [q for ob in obs for q in borular(ob)[0][0]]
        cift = len(borular(obs[0])) == 2
        if cift:
            b = borular(obs[0])
            uE = [(b[0][0][0] + b[1][0][0]) / 2, (b[0][0][-1] + b[1][0][-1]) / 2]
            uD = [(b[0][0][1] - b[0][0][0]).normalized(), (b[0][0][-2] - b[0][0][-1]).normalized()]
        else:
            uE, uD = [P[0], P[-1]], [(P[1] - P[0]).normalized(), (P[-2] - P[-1]).normalized()]
        uclar = []
        for w in (0, 1):
            en = None
            if fs[w] is not None:                                      # cikis noktasindan geriye: hangi soketin fisi
                for s in sok:
                    if s['tip'] not in FIS:
                        continue
                    sp, a = FIS[s['tip']], Vector(s['a']).normalized()
                    u = Vector(s['u'])
                    aday = [(Vector(s['p']) + a * (sp.get('L', 0) if s['tip'] not in ('vida', 'lehim') else (.12 if s['tip'] == 'vida' else 0)), a)]
                    if 'aci' in sp:
                        X = a.cross(u)
                        w_, d_, h_ = sp['aci']
                        aday += [(Vector(s['p']) + a * d_ / 2 + e * q, e) for v_, q in ((X, w_ / 2), (u, h_ / 2)) for e in (v_, -v_)]
                    for E, dn in aday:
                        m = (E - uE[w]).length
                        if m < .12 and dn.dot(uD[w]) > .9 and (en is None or m < en[0]):
                            en = (m, s)
            uclar.append(Uc(uE[w], uD[w], en[1] if en else None, FIS, fs[w] is None))
        try:
            say['kb_' + kod] = kablo(obs, fs[0], fs[1], uclar, kod, net[kod], FIS)
        except Exception as h:                                          # bir kablo bozulursa eskisi kalir, rapora yazilir
            yaz('KABLO HATA %s: %r' % (kod, h))
            raise
        yaz('KABLO %-7s %-9s parca %d  uclar %s / %s' % (kod, grup, len(obs), uclar[0].tip if fs[0] else '-', uclar[1].tip if fs[1] else '-'))
    assert o
    return say
