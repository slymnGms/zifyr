"""Kaba dayanım hesabı (T): iskelet + kat + ANA KART, 3B kiriş-çerçeve (Euler-Bernoulli). Gerçek parça denemesinin yerini tutmaz.

    /Applications/Blender.app/Contents/MacOS/Blender -b blender/v3/out/montaj.blend --python blender/v3/tools/dayanim.py

Geometri: iskelet_olcu.py, tutucu.py, moduller.json ve kat levhasının gerçek örgüsü (1 cm ızgara). Birim N, mm, MPa.
Malzeme (T): PETG E 2000, tasarım sınırı 20 MPa (kopma ≈ 45; katmanlar arası ≈ 25); karbon boru E 100 000, sınır 400 MPa; FR4 E 20 000, sınır 200 MPa.
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'src'))
import iskelet_olcu as io   # noqa: E402
import tutucu as tt         # noqa: E402

HL = 28.8 - bpy.data.objects['chassis_plate'].matrix_world.translation.y
YEDEK_X, YEDEK_S = (-10.05, -7.85), (21.85, 24.35, 26.85, 29.35)          # elektronik.py ile ayni (bos modul yeri)
NET = 31 / (31 - 2 * 3.4)
MJ = json.load(open(os.path.join(HERE, '..', 'moduller.json')))
G_ORAN = .37
MAL = dict(petg=(2000., 20.), karbon=(100000., 400.), fr4=(20000., 200.), celik=(200000., 250.), rijit=(200000., 1e9))


def lon_z(s):
    L = io.LON
    for (a, za), (b, zb) in zip(L, L[1:]):
        if s <= b or b == L[-1][0]:
            return za + (zb - za) * (s - a) / (b - a)


def dikd(b, h):                      # b: yerel y genişliği, h: yerel z (düşey) yüksekliği
    a, c = max(b, h), min(b, h)
    J = a * c ** 3 * (1 / 3 - .21 * c / a * (1 - c ** 4 / (12 * a ** 4)))
    return dict(A=b * h, Iy=b * h ** 3 / 12, Iz=h * b ** 3 / 12, J=J, cy=b / 2, cz=h / 2)


def boru(D, d=0):
    I = np.pi * (D ** 4 - d ** 4) / 64
    return dict(A=np.pi * (D * D - d * d) / 4, Iy=I, Iz=I, J=2 * I, cy=D / 2, cz=D / 2)


class Cerceve:
    def __init__(self):
        self.n, self.e, self.ix = [], [], {}

    def dugum(self, p):
        k = tuple(np.round(p, 2))
        if k not in self.ix:
            self.ix[k] = len(self.n)
            self.n.append(np.array(p, float) * 10)      # cm → mm
        return self.ix[k]

    def el(self, a, b, kes, mal, ad):
        a, b = self.dugum(a), self.dugum(b)
        if a != b:
            self.e.append((a, b, kes, mal, ad))

    def _yerel(self, a, b):
        d = self.n[b] - self.n[a]
        L = np.linalg.norm(d)
        x = d / L
        up = np.array((0, 0, 1.)) if abs(x[2]) < .95 else np.array((0, 1., 0))
        y = np.cross(up, x)
        y /= np.linalg.norm(y)
        return L, np.array((x, y, np.cross(x, y)))

    def _k(self, a, b, q, mal):
        E = MAL[mal][0]
        L, R = self._yerel(a, b)
        k = np.zeros((12, 12))
        for i, v in ((0, E * q['A'] / L), (3, E * G_ORAN * q['J'] / L)):
            k[i, i] = k[i + 6, i + 6] = v
            k[i, i + 6] = k[i + 6, i] = -v
        for (v, r, I, s) in ((1, 5, q['Iz'], 1), (2, 4, q['Iy'], -1)):
            t = E * I / L ** 3
            ix = [v, r, v + 6, r + 6]
            m = t * np.array([[12, 6 * L * s, -12, 6 * L * s], [6 * L * s, 4 * L * L, -6 * L * s, 2 * L * L], [-12, -6 * L * s, 12, -6 * L * s], [6 * L * s, 2 * L * L, -6 * L * s, 4 * L * L]])
            k[np.ix_(ix, ix)] += m
        T = np.kron(np.eye(4), R)
        return k, T

    def coz(self, yuk, mesnet):
        """yuk: [(nokta, (Fx, Fs, Fz))]; mesnet: [nokta] (ankastre). Doner: (yer değiştirme, {ad: (σ, kullanım, M, N)})"""
        N = 6 * len(self.n)
        K, F = np.zeros((N, N)), np.zeros(N)
        kt = []
        for a, b, q, mal, ad in self.e:
            k, T = self._k(a, b, q, mal)
            d = np.r_[6 * a:6 * a + 6, 6 * b:6 * b + 6]
            K[np.ix_(d, d)] += T.T @ k @ T
            kt.append((k, T, d))
        for p, f in yuk:
            i = self.dugum(p)
            F[6 * i:6 * i + 3] += f
        tut = {6 * self.dugum(p) + j for p in mesnet for j in range(6)}
        s = np.array([i for i in range(N) if i not in tut])
        u = np.zeros(N)
        u[s] = np.linalg.solve(K[np.ix_(s, s)] + 1e-6 * np.eye(len(s)), F[s])
        R = {}
        for (a, b, q, mal, ad), (k, T, d) in zip(self.e, kt):
            f = k @ T @ u[d]
            for o in (0, 6):
                M = np.hypot(f[o + 4], f[o + 5])
                sg = abs(f[o]) / q['A'] + abs(f[o + 4]) * q['cz'] / q['Iy'] + abs(f[o + 5]) * q['cy'] / q['Iz']
                if sg / MAL[mal][1] > R.get(ad, (0, 0))[1]:
                    R[ad] = (sg, sg / MAL[mal][1], M, abs(f[o]))
        return u.reshape(-1, 6), R


BOYUN_AD = 'direk boynu (Ø6,4 + gijon)'
BOYUN = boru(6.4, 3.3)                                         # direğin alt 2 cm'si: rot ve diferansiyel yüzünden dar. İçindeki M3 gijon (diş dibi Ø2,39) PETG'ye çevrilmiş kesitle sayılır, sıkılı olması şartıyla
_n, _I = MAL['celik'][0] / MAL['petg'][0], np.pi * 2.39 ** 4 / 64
BOYUN = dict(BOYUN, A=BOYUN['A'] + _n * np.pi * 2.39 ** 2 / 4, Iy=BOYUN['Iy'] + _n * _I, Iz=BOYUN['Iz'] + _n * _I, J=BOYUN['J'] + 2 * _n * _I)


def gijon(M):
    """Boyundaki M (N·mm) altında gijonun gerilimi (MPa); 8.8 çelikte akma 640"""
    return _n * M * 1.195 / BOYUN['Iy']


SIRASIZ = os.environ.get('SIRA') == '0'                          # karsilastirma: ek yan sira olmadan


def kur():
    C = Cerceve()
    TUP, P5 = boru(6, 4), 'petg'
    XL = io.XL
    Y_ = io.SIRA
    ss = sorted({9.65, 16.4, 19.95, 28.95, 30.6, 33.8, 35.9, 38.5, 44.3, 47.0} | (set() if SIRASIZ else set(Y_['bag'])))
    H = {}
    for sg in (1, -1):
        for a, b in zip(ss, ss[1:]):
            C.el((sg * XL, a, lon_z(a)), (sg * XL, b, lon_z(b)), TUP, 'karbon', 'boyuna boru')
        for i, hs in enumerate(io.HOOPS):
            leg = 12.4 if i == 0 else 12.1
            pts = [(sg * XL, hs, lon_z(hs)), (sg * 11.0, hs, lon_z(hs) - .1), (sg * leg, hs, 9.0), (sg * leg, hs, 7.4), (sg * (leg - .1), hs, 4.4), (sg * 11.75, hs, io.SILL_Z)]
            for j, (a, b) in enumerate(zip(pts, pts[1:])):
                C.el(a, b, dikd(7, 8.7 if j < 2 else 5), P5, 'çember')
            H[(sg, i)] = pts
        C.el(H[(sg, 0)][-1], H[(sg, 1)][-1], dikd(7, 5), P5, 'eşik')
    if not SIRASIZ:
        X_, Z_ = Y_['x'], Y_['z']
        ys = sorted({19.95, 30.6, 35.9} | set(Y_['bag']) | {b for _a, b in Y_['capraz']})
        for sg in (1, -1):
            for a, b in zip(ys, ys[1:]):
                C.el((sg * X_, a, Z_), (sg * X_, b, Z_), TUP, 'karbon', 'ek yan boru')
            for s in Y_['bag']:
                C.el((sg * XL, s, lon_z(s)), (sg * X_, s, Z_), dikd(8, 5), P5, 'ek sıra örgüsü')
            for a, b in Y_['capraz']:
                C.el((sg * XL, a, lon_z(a)), (sg * X_, b, Z_), dikd(5, 5), P5, 'ek sıra örgüsü')
            for i, hs in enumerate(io.HOOPS):                      # cemberin tavan kolundan boruya inen kisa bag
                C.el(H[(sg, i)][0], (sg * X_, hs, Z_), dikd(8, 8), P5, 'ek sıra çember bağı')
    for ad, s, hw, z, k in (('T0', 9.65, XL, lon_z(9.65), dikd(5, 5)), ('T1', 16.4, XL, lon_z(16.4), dikd(8.8, 13.6)), ('T2', 33.8, XL, lon_z(33.8), dikd(10, 6)), ('T3', 44.3, XL, lon_z(44.3), dikd(8.7, 13))):
        xs = sorted({-hw, -3.4, -2.9, 0, 2.9, 3.4, hw} | ({3.5, -6.7} if ad == 'T1' else set()))
        for a, b in zip(xs, xs[1:]):
            C.el((a, s, z), (b, s, z), k, P5, ad + ' kirişi')
    post = []
    for sg in (1, -1):
        C.el((sg * 3.4, 16.4, lon_z(16.4)), (sg * 3.4, 13.9, 10.25), dikd(13, 11), P5, 'T1 kulağı')
        for x, s, z1 in ((3.4, 13.9, 10.25), (2.9, 44.3, lon_z(44.3))):
            C.el((sg * x, s, z1), (sg * x, s, 7.9), boru(10), P5, 'gövde direği (Ø10)')
            C.el((sg * x, s, 7.9), (sg * x, s, 5.87), BOYUN, P5, BOYUN_AD)
            post.append((sg * x, s, 5.87))
    # kat levhası: gerçek örgüden 1 cm ızgara
    ob = bpy.data.objects['deck_plate']
    Mi = ob.matrix_world.inverted()

    def var(x, s):
        h = ob.ray_cast(Mi @ Vector((x, s - HL, 7.0)), (Mi.to_3x3() @ Vector((0, 0, 1))).normalized(), distance=.35)
        return h[0]
    xs, sl = [x + .3 for x in range(-12, 12)], [s + .6 for s in range(15, 44)]
    kat = {(x, s) for x in xs for s in sl if var(x, s)}
    kes = dikd(10, 3)
    kes['J'] /= 2
    for x, s in kat:
        for q in ((round(x + 1, 1), s), (x, round(s + 1, 1))):
            if q in kat:
                C.el((x, s, 7.25), (*q, 7.25), kes, P5, 'kat levhası')

    def yakin(k, x, s):
        return min(k, key=lambda q: (q[0] - x) ** 2 + (q[1] - s) ** 2)
    for x, s in tt.KAT_ASKI:
        d = yakin(kat, x, s)
        sg = 1 if x > 0 else -1
        C.el((*d, 7.25), (x, s, 7.4), boru(8), 'rijit', '-')
        if abs(x) > 10.6:
            C.el((x, s, 7.4), H[(sg, 0 if s < 25 else 1)][3], dikd(6, 6), P5, 'kat kulağı (çember)')
        else:
            z = lon_z(s) - .5
            C.el((sg * XL, s, lon_z(s)), (sg * XL, s, z), boru(10), 'rijit', '-')
            xd, zd = sg * tt.KAT_ASKI_DIREK, 9.05
            C.el((sg * XL, s, z), (xd, s, z), dikd(8, 8), P5, 'kat orta askısı 8 × 8')
            if SIRASIZ:
                C.el((xd, s, z), (xd, s, zd), dikd(7, 9), P5, 'kat orta askısı, düşey')
            else:                                                  # diregin ortasindan ek boru gecer
                C.el((xd, s, z), (xd, s, io.SIRA['z']), dikd(7, 9), P5, 'kat orta askısı, düşey')
                C.el((xd, s, io.SIRA['z']), (sg * io.SIRA['x'], s, io.SIRA['z']), boru(10), 'rijit', '-')
                C.el((xd, s, io.SIRA['z']), (xd, s, zd), dikd(7, 9), P5, 'kat orta askısı, düşey')
            C.el((xd, s, zd), (x, s, zd), dikd(9, 8), P5, 'kat orta askısı, dirsek')
            C.el((x, s, zd), (x, s, 7.4), dikd(7, 9), P5, 'kat orta askısı, düşey')
    for x, s in getattr(tt, 'KAT_ASKI_ON', []):                 # yarımadanın ön askıları: T1 kirişinden
        d = yakin(kat, x, s)
        C.el((*d, 7.25), (x, s, 7.4), boru(8), 'rijit', '-')
        C.el((x, s, 7.4), (x, s, lon_z(16.4)), dikd(9, 8), P5, 'kat ön askısı')
        C.el((x, s, lon_z(16.4)), (x, 16.4, lon_z(16.4)), dikd(9, 11), P5, 'kat ön askısı')
    # kaburgalar (elektronik.KABURGA): levhaya vidalı değil, tek baskı
    try:
        import elektronik
        kab = getattr(elektronik, 'KABURGA', [])
    except Exception:
        kab = []
    for (x0, s0), (x1, s1), en, h, _yuz in kab:
        n = max(2, int(max(abs(x1 - x0), abs(s1 - s0))) + 1)
        yol = [yakin(kat, x0 + (x1 - x0) * i / (n - 1), s0 + (s1 - s0) * i / (n - 1)) for i in range(n)]
        for a, b in zip(yol, yol[1:]):
            if a != b:
                q = dikd(en * 10, h * 10 + 3)
                q['Iy'] *= 1.6                       # levhayla birlikte T kesit (T)
                C.el((*a, 7.25), (*b, 7.25), q, P5, 'kat kaburgası')
    # ANA KART
    px, ps = [x + .3 for x in range(-2, 8)], [s + .6 for s in range(22, 34)]
    kart = {(x, s) for x in px for s in ps}
    fk = dikd(10, 1.6)
    fk['J'] /= 2
    for x, s in kart:
        for q in ((round(x + 1, 1), s), (x, round(s + 1, 1))):
            if q in kart:
                C.el((x, s, 8.7), (*q, 8.7), fk, 'fr4', 'ANA KART')
    # sokum diregi: O6,6 + arkaya 5 mm genis cikinti (toplam 7,5 mm), ortasinda O3 delik; kesit sayisal alindi
    SOKUM_DIREK = dict(A=33.4, Iy=154, Iz=105, J=259, cy=3.3, cz=4.0)
    for t in MJ['tutucular']:
        if t['id'].startswith(('v_ana_', 'v_sokum_')):
            x, s = t['nokta'][:2]
            C.el((*yakin(kart, x, s), 8.7), (*yakin(kat, x, s), 7.25), SOKUM_DIREK if t['id'].startswith('v_sokum_') else boru(7, 3), P5, 'söküm direği' if t['id'].startswith('v_sokum_') else 'kart direği')
    x0 = [(yakin(kart, tt.X0['x'], s)) for s in np.arange(28.6, 34, 1.)]
    return C, post, H, [(*q, 8.7) for q in x0], kat


C, POST, H, X0P, KAT = kur()
esik = [H[(sg, i)][-1] for sg in (1, -1) for i in (0, 1)]
ust = [H[(sg, i)][1] for sg in (1, -1) for i in (0, 1)]
t0 = [(sg * io.XL, 9.65, lon_z(9.65)) for sg in (1, -1)]
kuyruk = (io.XL, 47.0, lon_z(47.0))
M_TOP, M_UST = 5.7, 1.9                                                 # kg: araç, gövde + elektronik (T)
n = len(X0P)
S_ = tt.SOKUM
KOL = (S_['pivot'][0] - sum(S_['tutamak']) / 2) / S_['a']               # kol orani: tutamak / itici
EL = 100 / KOL                                                          # tutamaktaki el kuvveti (N)
YATAK = [min({(round(x + .3, 1), s + .6) for x in range(-2, 8) for s in range(22, 34)}, key=lambda q: (q[0] - x_) ** 2 + (q[1] - s_) ** 2) for x_, s_ in tt.X0_DIREK]      # sag, sol


def kol_yuk(sol):
    """Fis 100 N asagi tutar; yataklar iticilerin tepkisini ve elin kuvvetini yukari verir. Kat levhasina dogrudan yuk yok."""
    return [(p, (0, 0, -100 / n)) for p in X0P] + [((*q, 8.7), (0, 0, (100 + EL) * k)) for q, k in zip(YATAK, (1 - sol, sol))]


DURUM = [
    ('X0 100 N, YANLIŞ takma: yalnız dört direk vidasıyla çekmek', [(p, (0, 0, 100 / n)) for p in X0P], POST),
    ('X0 100 N, YANLIŞ sökme: iskeleti eşiklerden kaldırmak', [(p, (0, 0, -100 / n)) for p in X0P], esik),
    ('X0 100 N, doğru takma: söküm kolunun iki yatağına (X0’ın iki yanı) bastırmak', [(p, (0, 0, 100 / n)) for p in X0P] + [((*q, 8.7), (0, 0, -50)) for q in YATAK], POST),
    ('X0 100 N, SÖKÜM KOLU: iki yatak eşit yükte', kol_yuk(.5), esik),
    ('X0 100 N, SÖKÜM KOLU: yük %60 sol yatakta', kol_yuk(.6), esik),
    ('X0 100 N, SÖKÜM KOLU: yük %60 sağ yatakta', kol_yuk(.4), esik),
    ('X0 100 N, KOLSUZ sökme (eski yol): kat levhasını X0’ın iki yanından (pil ağzı kenarı + sol boru) çekmek', [(p, (0, 0, -100 / n)) for p in X0P] + [*[((-1.7, s_, 7.25), (0, 0, 46 / 4)) for s_ in (27.6, 28.6, 29.6, 30.6)], ((io.XL, 30.6, lon_z(30.6)), (0, 0, 54))], esik),
    ('Yanal 10 g (gövde + elektronik 1,9 kg, 186 N)', [(p, (186 / 4, 0, 0)) for p in ust], POST),
    ('Önden 20 g (1,9 kg, 373 N)', [(p, (0, 373 / 4, 0)) for p in ust], POST),
    ('Ters dönme 10 g (5,7 kg, 559 N) dört çember üstünde', [(p, (0, 0, -559 / 4)) for p in ust], POST),
    *[('Duvara %d m/sn, yük burundan (%s N), %s' % (v_, '{:,.0f}'.format(F_).replace(',', '.'), ad_), yuk_, POST) for v_, F_ in ((1, 320.), (2, 1270.)) for ad_, yuk_ in (
        ('dayama YOK: şasinin ataleti direklerden geçer', [(p, (0, F_ / 2, 0)) for p in t0] + [(p, (0, -F_ * M_UST / M_TOP / 4, 0)) for p in ust]),
        ('dayama VAR: direklerde yalnız üst kütlenin ataleti', [(p, (0, -F_ * M_UST / M_TOP / 4, 0)) for p in ust]))],
    ('Gövdeden kaldırma: iki yandan çemberlerden, 2 g (şasi 3,8 kg direklerde asılı)', [(p, (0, 0, (M_TOP - M_UST) * 9.81 * 2 / 4)) for p in ust], POST),
    ('Gövdeden kaldırma: tek elle arka köşeden (yüzgeç dibi), 1,5 g', [(kuyruk, (0, 0, (M_TOP - M_UST) * 9.81 * 1.5))], POST),
    ('Boş modül yeri: 100 g modül, 20 g düşey darbe (20 N, sağ şeritteki sekiz deliğe)', [((*min(KAT, key=lambda q: (q[0] - x) ** 2 + (q[1] - s) ** 2), 7.25), (0, 0, -20 / 8)) for x in YEDEK_X for s in YEDEK_S], POST),
]
print('\n===== DAYANIM (kaba, T) =====  %d düğüm, %d eleman' % (len(C.n), len(C.e)))
for ad, yuk, mes in DURUM:
    u, R = C.coz(yuk, mes)
    sehim = max(abs(u[C.dugum(p)][2]) for p in X0P) if 'X0' in ad else np.abs(u[:, :3]).max()
    print('\n%s: en çok %.1f mm %s' % (ad, sehim, 'X0 altında' if 'X0' in ad else 'yer değiştirme'))
    if ad.startswith('Boş modül'):                       # kiris agi delikleri gormez: ayni kesitte iki O3,4 delik, serit 31 mm (pil agzi kenarindan) -> net genislik
        sg, kul, M, N = R['kat levhası']
        R['kat levhası'] = (sg * NET, kul * NET, M, N)
    for k, (sg, kul, M, N) in sorted(R.items(), key=lambda q: -q[1][1])[:7]:
        if k != '-':
            print('   %-28s σ %6.1f MPa  sınırın %%%3.0f’i  (M %.0f N·mm)%s' % (k, sg, kul * 100, M, '   AŞIYOR' if kul > 1 else ''))
    if 'X0' not in ad and 'Boş' not in ad:
        print('   %-28s σ %6.0f MPa  (8.8 çelikte akma 640)%s' % ('boyundaki M3 gijon', gijon(R[BOYUN_AD][2]), '   AKAR' if gijon(R[BOYUN_AD][2]) > 640 else ''))
    if 'X0' in ad:
        Mb = R['boyuna boru'][2]
        for kv, L in (('T1', 18), ('T2', 14.5), ('T3', 24)):
            F = 1.5 * Mb / L
            print('   kovan %s: tutunma %.1f mm, uç basıncı ≈ %.0f MPa (borunun en büyük momentiyle, 6 mm genişlik)' % (kv, L, 2 * F / (6 * L / 2) if L else 0))


def kol_hesabi(pay=.6):
    """Sokum kolunun kendi parcalari: en cok yuklenen yan (iki yanin %60'i), basit kiris (mm, N, MPa)."""
    F, E = 100 * pay, EL * pay
    P = F + E
    pi, ps = np.pi, S_['pivot'][0]
    print('\nSöküm kolu: oran 1 : %.1f, tutamakta %.0f N; en çok yüklenen yan %%%.0f → itici %.0f N, mil %.0f N' % (KOL, EL, pay * 100, F, P))
    d, gr = 2 * S_['mil_r'] * 10, S_['gobek_r'] * 10
    for h, yan in (('L', 'sol'), ('R', 'sağ')):
        k0, k1 = [q * 10 for q in S_['kol'][h]]
        g0, g1 = [q * 10 for q in S_['gobek'][h]]
        y0, y1 = [q * 10 for q in S_['yanak'][h]]
        hk = (S_['kol_z'][h][1] - S_['kol_z'][h][0]) * 10
        L = (ps - sum(S_['tutamak']) / 2) * 10 - 2.3
        bag, e = y1 - y0, abs((g0 + g1) / 2 - (y0 + y1) / 2)            # tek yanak: mil konsol, e = gobek ortasi - yanak ortasi
        Mp_ = P * ((g1 - g0) / 2 + .6)
        yatak = P / (d * bag) + 6 * P * e / (d * bag ** 2)
        vs, vx = tt.X0_DIREK[1 if h == 'L' else 0][1] * 10, tt.X0_DIREK[1 if h == 'L' else 0][0] * 10
        ayak = 6 * P * (vs - ps * 10 - 2.75) / (12 * 16) + 6 * P * max(0., abs(vx - (g0 + g1) / 2) - 2.75) / (14 * 16)      # iki yonde egilme, vida basinin kenarinda
        satir = [('kol (gobek kenarinda egilme)', 6 * E * L / ((k1 - k0) * hk ** 2), 20), ('gobek (mil deligi hizasinda)', 6 * F * S_['a'] * 10 * 2 * gr / ((g1 - g0) * ((2 * gr) ** 3 - (d + .24) ** 3)), 20),
                 ('burun (gobek kenarinda egilme)', 6 * F * (S_['a'] * 10 - gr) / ((g1 - g0) * 36), 20), ('itici (basi, O5)', F / (pi * 6.25), 20), ('yanakta mil deligi (ezilme)', yatak, 20),
                 ('yanak (govdesi egilme + cekme)', 6 * P * e / (7 * bag ** 2) + P / ((7 - d) * bag), 20), ('ayak (iki yonde egilme)', ayak, 20), ('mil O4 (egilme)', 32 * Mp_ / (pi * d ** 3), 250)]
        for ad_, sg_, sn in satir:
            print('   %-4s %-34s σ %6.1f MPa  sınırın %%%3.0f’i%s' % (yan, ad_, sg_, 100 * sg_ / sn, '   AŞIYOR' if sg_ > sn else ''))


def dayama_hesabi():
    """Burun dayamasi: iki kol, boydan basi + burkulma (Euler, iki ucu mafsalli; ayaktan one serbest boy). Yuk esit bolunur; egri carpmada tek kol hepsini alir."""
    from fiziki_olcu import DAYAMA as D
    b, h, L = (D['x'][1] - D['x'][0]) * 10, (D['z'][1] - D['z'][0]) * 10, (D['ayak']['s'][0] - D['s'][0]) * 10
    Pk = np.pi ** 2 * MAL['petg'][0] * b * h ** 3 / 12 / L ** 2
    print('\nBurun dayaması: kol %.1f × %.1f mm, serbest boy %.0f mm, burkulma yükü %.0f N/kol' % (b, h, L, Pk))
    for v, F in ((1, 320.), (2, 1270.)):
        for ad, k in (('iki kolda', 2), ('tek kolda', 1)):
            s = F / k / (b * h)
            print('   %d m/sn, %s: basınç %.1f MPa (sınırın %%%.0f’i), burkulma payı %.1f%s' % (v, ad, s, 100 * s / 20, Pk / (F / k), '   AŞIYOR' if s > 20 or F / k > Pk else ''))


def guc_karti_hesabi():
    """GUC KARTI: X0 yukari 100 N, iticiler iki yandan asagi 50 + 50 N (braket duvarlari hizasinda)."""
    K_ = Cerceve()
    xs, ss = [round(1.9 + i * .56, 2) for i in range(11)], [round(26.6 + i * .6, 2) for i in range(12)]
    kes = dikd(5.8, 1.6)
    kes['J'] /= 2
    for x in xs:
        for a, b in zip(ss, ss[1:]):
            K_.el((x, a, 7), (x, b, 7), kes, 'fr4', 'GÜÇ KARTI')
    for s in ss:
        for a, b in zip(xs, xs[1:]):
            K_.el((a, s, 7), (b, s, 7), kes, 'fr4', 'GÜÇ KARTI')

    def yk(x, s):
        return (min(xs, key=lambda q: abs(q - x)), min(ss, key=lambda q: abs(q - s)), 7)
    x0 = sorted({yk(tt.X0['x'], s) for s in np.arange(28.6, 33.4, .6)})
    iti = [yk(x, S_['itici_s']) for x in S_['itici'].values()]
    u, R = K_.coz([(p, (0, 0, 100 / len(x0))) for p in x0] + [(p, (0, 0, -50)) for p in iti], [yk(2., 26.6), yk(7.4, 26.6), yk(2., 33.2), yk(7.4, 33.2)])
    sg, kul = R['GÜÇ KARTI'][:2]
    print('\nGÜÇ KARTI, söküm kolu 100 N: en çok %.2f mm, σ %.0f MPa (sınırın %%%.0f’i)' % (np.abs(u[:, 2]).max(), sg, 100 * kul))


kol_hesabi()
dayama_hesabi()
guc_karti_hesabi()
sys.stdout.flush()
