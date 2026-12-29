# -*- coding: utf-8 -*-
"""
soketler.py - kart basliklari ve kablo fisleri. Yerel cerceve demet.cerceve ile ayni: X = en, Y = agizdan DISARI (y = 0 agiz yuzu), Z = 'u' (yukari). mm.
Dis olcu, agiz yuzu ve fis boyu demet.FIS'ten okunur: yerler ve kablo kesim boylari degismez, yalniz gorunum gerceklesir.
"""
import math
from mathutils import Matrix
from .alet import Y, dort, yuvar, iceri, serit, cer, tasi, dondur, YANK, PI
from .kilif import EKS_Y, EKS_EY, EKS_X

# aile: adim, sira arasi, igne, malzeme
AILE = {'xh': (2.5, 0, .64, 'pbt_fildisi'), 'ph': (2.0, 0, .5, 'pbt_fildisi'), 'vh': (3.96, 0, 1.14, 'pbt_fildisi'), 'sh': (1.0, 0, .3, 'lcp_beyaz'), 'gh': (1.25, 0, .3, 'lcp_beyaz'),
        'mf': (3.0, 3.0, .64, 'pbt_siyah'), 'nf': (2.5, 2.5, .6, 'pbt_siyah')}


def aile(tip):
    """-> (aile, sutun, sira, adim, sira_arasi, igne, malzeme)"""
    a = tip[:2]
    ad, sr, ig, m = AILE[a]
    n = int(''.join(c for c in tip[2:] if c.isdigit()))
    cift = (a == 'mf' and tip[2:3] != 'v') or tip[-1] in 'de'      # mfv: tek sirali dik Micro-Fit
    if tip.endswith('e'):
        m = 'pbt_dogal'                                   # Nano-Fit B anahtari: dogal renk
    return a, (n // 2 if cift else n), (2 if cift else 1), ad, sr, ig, m


def _dogru(M, y):
    return y.it(M)


def baslik_soket(sok, tip, ayak='Z', kart=None, yer=None):
    """Kart basligi. sok: FIS[tip]['sok'] (cm). ayak: 'Z' yatik baslik (kart -Z'de), 'Y' dik baslik (kart arkada), '' ayaksiz. kart: ayaklarin inecegi derinlik.
    yer: gercek bacak delikleri. Yatik baslikta [(x, y)]: govdenin arkasinda kalan bacak arkadan cikip karta doner. Dik baslikta (ayak 'Y') [(x, z)]: duz iner."""
    a, n, sr, ad, sa, ig, m = aile(tip)
    w, d, h = (10 * v for v in sok)
    y = Y()
    t = {'xh': .75, 'ph': .55, 'vh': .9, 'sh': .4, 'gh': .45, 'mf': .8, 'nf': .7}[a]
    x = lambda i: (i - (n - 1) / 2) * ad
    z = lambda j: (j - (sr - 1) / 2) * sa
    with y.it(EKS_Y):                                    # kesit: x -> -x, y -> z ; uzatma +y
        pr = dort(w, h, .35 if a in ('mf', 'nf') else .2, 2)
        y.canak(pr, -d, 0, t, -d + max(1.2, d * .22), m, b=.12)
    if a in ('mf', 'nf'):
        for s in range(1, n):                              # hazneler arasi ince kaburga (altta / ustte anahtar)
            for zz in (-1, 1):
                y.kutu(((x(s) + x(s - 1)) / 2, -d * .42, zz * (h / 2 - t - .2)), (.35, d * .7, .5), m, .08)
        y.kutu((0, -d * .35, h / 2 + .25), (min(3.4, w * .3), d * .42, .7), m, .15)                             # mandal rampasi
        y.kutu((0, -d * .22, h / 2 + .62), (min(3.0, w * .26), 1.0, .5), m, .15)
    else:
        for s in (-1, 1):                                  # XH/PH: yanlarda ve ustte pencere izi
            y.kutu((s * (w / 2 + .01), -d * .3, 0), (.06, d * .42, h * .34), 'delik', .01)
        y.kutu((0, -.3, h / 2 - t / 2 + .02), (w * .42, .7, t + .06), 'delik', .01)
    if ayak == 'Y' and yer:
        for a_, b_ in yer:
            y.prizma(dort(ig, ig, .05, 1, (-a_, b_)), -d - 2.6, -d + .3, 'kalay', .1, 0, M=EKS_Y)
        yer, ayak = None, ''
    for a_, b_ in yer or ():
        zt = z(sr - 1) if sr > 1 and b_ < -d and b_ == min(q[1] for q in yer) else z(0)      # arka sira ust igneden iner
        y.prizma(dort(ig, ig, .05, 1, (a_, b_)), -h / 2 - 2.0, (zt + ig / 2) if b_ < -d else -h / 2 + .2, 'kalay', .1, 0)
        if b_ < -d:
            y.kutu((a_, (b_ - d) / 2, zt), (ig, -d - b_ + ig, ig), 'kalay', .05)
    for i in range(n):
        for j in range(sr):
            y.prizma(dort(ig, ig, .05, 1, (-x(i), z(j))), -d + .6, -1.2 if a != 'sh' else -.7, 'kalay' if a != 'sh' else 'altin', 0, ig * .3, M=EKS_Y)
            if ayak == 'Z':                                # ayaklar govdenin altindan karta iner (kart_ciz.soket_pinleri ile ayni yer)
                y.prizma(dort(ig, ig, .05, 1, (x(i), -d + 1.2 + (ad * j if sr > 1 else 0))), -h / 2 - 2.0, -h / 2 + .2, 'kalay', .1, 0)
            elif ayak:
                y.prizma(dort(ig, ig, .05, 1, (-x(i), z(j))), -d - (kart or 0) - 2.0, -d + .3, 'kalay', .1, 0, M=EKS_Y)
    return y


def usb_c_soket(L=7.3):
    """USB-C yuva: cekme sac kovan 8,94 x 3,2; icinde siyah dil + altin kontak."""
    y = Y()
    with y.it(EKS_Y):
        pr = dort(8.94, 3.2, 1.45, 6)
        y.canak(pr, -L, 0, .3, -L + 1.0, 'sac', b=.08)
        y.prizma(dort(6.7, .7, .2, 2), -L + .8, -.6, 'lcp_siyah', 0, .1)
        for i in range(12):
            for s in (-1, 1):
                y.prizma(dort(.22, .06, .01, 1, ((i - 5.5) * .5, s * .37)), -4.6, -1.0, 'altin', 0, 0)
    for s in (-1, 1):
        for q in (-1.3, -L + 1.2):
            y.kutu((s * 4.45, q, -1.75), (.35, 1.1, .9), 'sac', .05)
    return y


def usb_a_agiz(y, M, renk, W=13.1, Hh=5.8):
    """Tek USB-A agzi: ic bosluk + dil + kontaklar; M: agiz cercevesi (z disari)."""
    with y.it(M):
        y.canak(dort(W, Hh, .5, 2), -13.0, 0, .35, -12.6, 'sac', b=.08)
        y.prizma(dort(11.2, 1.9, .15, 1, (0, 1.05)), -12.6, -1.6, renk, 0, .15)
        for i in range(4):
            y.kutu(((i - 1.5) * 2.2, .06, -6.0), (1.0, .08, 7.0), 'altin', .01)
        for s in (-1, 1):                                  # sac yaylari
            y.prizma(yuvar(serit([(-2.0, 0), (-4.0, -.55), (-7.0, 0)], .25, .8), .02), -1.1, 1.1, 'sac', .02, .02,
                     M=tasi(s * 3.2, -Hh / 2 + .3, 0) @ cer((0, 0, 0), (0, 0, 1), (0, -1, 0)))


def klemens(kutup=2, adim=5.0, renk='renk:.02,.16,.05,.42', L=8.0, H=10.0):
    """Vidali klemens: agiz y = 0; vidalar ustte."""
    y = Y()
    W = kutup * adim
    g = yuvar([(-L, 0), (0, 0), (0, H * .62), (-1.4, H), (-L + 1.4, H), (-L, H * .7)], .3, 2)
    y.prizma(g, -W / 2, W / 2, renk, .1, .1, M=cer((0, 0, 0), (0, 1, 0), (0, 0, 1)))
    for i in range(kutup):
        x = (i - (kutup - 1) / 2) * adim
        y.kutu((x, .02, H * .32), (adim * .66, .1, H * .42), 'delik', .01)
        y.kutu((x, -.35, H * .24), (adim * .6, .6, .5), 'nikel', .05)
        y.don([(1.75, H - 1.0), (1.75, H + .02), (1.55, H + .1), (0, H + .1)], 'nikel', 24, M=tasi(x, -L / 2, 0))
        y.kutu((x, -L / 2, H + .11), (3.0, .5, .06), 'delik', .01)
    return y


# ---------------------------------------------------------------- kablo ucundaki fisler
def fis(sp, tip, tel=None):
    """Kablo fisi: y = -ins (soketin ici) .. L (kablo cikisi). tel: [(x, z)] iletken cikislari dondurulur. Doner: (Y, cikis listesi mm)."""
    a, n, sr, ad, sa, ig, m = aile(tip)
    w, h = (10 * v for v in sp['kes'])
    i0, L = -sp['ins'] * 10, sp['L'] * 10
    y = Y()
    x = lambda i: (i - (n - 1) / 2) * ad
    z = lambda j: (j - (sr - 1) / 2) * sa
    if a in ('mf', 'nf'):
        ic = .55
        with y.it(EKS_Y):
            y.prizma(dort(w - 2 * ic, h - 2 * ic, .3, 2), i0, .2, m, .3, 0)           # sokete giren kisim
            y.prizma(dort(w, h, .4, 2), .2, L, m, .15, .25)
        for i in range(n):
            for j in range(sr):
                y.don([(1.02, L + .01), (0, L + .01)], 'delik', 14, M=EKS_Y @ tasi(-x(i), z(j), 0))
        kw = min(3.2, w * .34)                                                       # mandal kolu
        p = serit([(-2.2, h / 2 + .5), (0, h / 2 + .75), (L * .55, h / 2 + 1.15), (L * .95, h / 2 + .75)], .7, 1.0)
        y.prizma(yuvar(p, .1), -kw / 2, kw / 2, m, .1, .1, M=cer((0, 0, 0), (0, 1, 0), (0, 0, 1)))
        y.kutu((0, L * .45, h / 2 + .3), (kw * .7, 1.2, .9), m, .1)
    else:
        with y.it(EKS_Y):
            y.prizma(dort(w - .2, h - .2, .25, 2), i0, L, m, .2, .15)
        y.kutu((0, L - .35, 0), (w + .15, .7, h + .1), m, .12)                        # arka bilezik
        for i in range(n):                                                            # ustte kontak pencereleri, arkada tel delikleri
            y.kutu((x(i), i0 * .45, h / 2 - .1), (ad * .42, abs(i0) * .42, .06), 'delik', .01)
            y.kutu((x(i), i0 * .45, h / 2 - .09), (ad * .26, abs(i0) * .36, .06), 'kalay', .01)
            y.don([(min(.95, ad * .42), L + .01), (0, L + .01)], 'delik', 14, M=EKS_Y @ tasi(-x(i), 0, 0))
        for s in (-1, 1):
            y.kutu((s * w * .3, i0 * .6, -h / 2 + .05), (.6, abs(i0) * .7, .35), m, .06)
    return y, [(x(i), z(j)) for j in range(sr) for i in range(n)]


def fis_usb(sp, tip, var=None):
    """Dokme govdeli USB fisi. var: None duz; 'x+','x-','z+','z-' acili cikis. Kablo cikisi demet.Demet.fis ile ayni noktada."""
    y = Y()
    kw, kh = (10 * v for v in sp['kabuk'])
    i0 = -sp['ins'] * 10
    with y.it(EKS_Y):
        r = kh * .48 if tip == 'usb_c' else .4
        pr = dort(kw, kh, r, 5)
        y.prizma(pr, i0 + 1.0, .6, 'sac', 0, 0)
        y.prizma(iceri(pr, .3), i0, i0 + 1.2, 'sac', .1, 0)
        if tip == 'usb_a':
            for x in (-3, 3):
                for z in (-1, 1):
                    y.kutu((x, z * (kh / 2 + .005), i0 * .55), (2.2, .03, 2.2), 'delik', .01)
        if var is None:
            w, h = (10 * v for v in sp['kes'])
            L = sp['L'] * 10
            y.prizma(dort(w, h, min(w, h) * .3, 5), .1, L * .72, 'pvc_kalip', .5, .9)
            y.prizma(dort(w * .72, h * .8, min(w, h) * .28, 5), L * .70, L, 'pvc_kalip', 0, .8)
        else:
            w, d, h = (10 * v for v in sp['aci'])
            y.prizma(dort(w, h, min(w, h) * .3, 5), .1, d, 'pvc_kalip', .5, 1.4)
    return y


def fis_servo(sp):
    """Servo fisi (2,54 mm, 3 uc): siyah govde, bir yaninda ince kilavuz."""
    y = Y()
    n = sp['pin']
    w, h = (10 * v for v in sp['kes'])
    i0, L = -sp['ins'] * 10, sp['L'] * 10
    with y.it(EKS_Y):
        y.prizma(dort(w, h, .25, 2), i0, L, 'pbt_siyah', .15, .15)
    for i in range(n):
        x = (i - (n - 1) / 2) * 2.54
        y.kutu((x, L * .1, h / 2 + .005), (1.3, 3.6, .03), 'delik', .01)
        y.kutu((x, L * .1, h / 2 + .01), (.8, 3.0, .03), 'altin', .01)
        y.don([(.9, L + .01), (0, L + .01)], 'delik', 14, M=EKS_Y @ tasi(-x, 0, 0))
    return y, [((i - (n - 1) / 2) * 2.54, 0) for i in range(n)]


def fis_xt60(sp):
    """Kablo ucu XT60: sari naylon govde, iki lehim canagi (makaronla ortulur)."""
    y = Y()
    w, h = (10 * v for v in sp['kes'])
    i0, L = -sp['ins'] * 10, sp['L'] * 10
    k = yuvar([(-w / 2, -h / 2), (w / 2 - 2.4, -h / 2), (w / 2, -h / 2 + 2.4), (w / 2, h / 2 - 2.4), (w / 2 - 2.4, h / 2), (-w / 2, h / 2)], .5, 3)
    m = 'naylon_sari'
    with y.it(EKS_Y):
        y.prizma(iceri(k, 1.05), i0, .5, m, .2, 0)
        y.prizma(k, .2, L * .62, m, .2, .25)
        for i in range(3):                                                        # tutma tirnaklari
            for s in (-1, 1):
                y.kutu((0, s * h / 2, 2.0 + 2.0 * i), (w * .55, .5, .8), m, .15)
        y.prizma(iceri(k, .9), L * .6, L * .8, m, 0, .3)
        for s in (-1, 1):
            y.don([(2.3, L * .78), (2.3, L + 1.5)], 'altin', 20, M=tasi(s * 3.6, 0, 0))
    y.yazi('XT60', 1.7, 'renk:.62,.36,.008,.42', tasi(0, 8.2, h / 2) @ dondur(180), z=.02)
    return y, [(-3.6, 0), (3.6, 0)]


assert PI and Matrix and iceri and EKS_EY and EKS_X
