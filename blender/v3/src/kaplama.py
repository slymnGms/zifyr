# -*- coding: utf-8 -*-
"""
kaplama.py - Zifyr kapak ve kaplamalari: 60 A sigortanin yalitkan kapagi, pil ceketi, orta diferansiyel / motor / hava kanali etiketleri.
Koordinat: cm; x sol +, s burundan, z yerden. Olcu, malzeme ve sinirlar: zifyr/kaplama.md. Bosluk denetimi: tools/kaplama_test.py
Sigorta kapagi aletsiz cikar, lehimli parcaya dokunmaz: kartin iki kenarina citcitlidir.
ANA KART'taki 5 V modullerinin ustu bilerek acik: kapak onlerindeki havayi keser (havalandirma.md).
"""
import math
import ortak as o
from ortak import G, Q, Z, X, Y
import alt_taban
import moduller
import tutucu as tt
import sasi

SY, GR, KR, AC, FI = 'kap_siyah', 'kap_gri', 'label_kap_kirmizi', 'label_kap_acik', 'kap_film'

# harf iskeleti: elektrik/kicad/tarz.py HARF ile ayni ZIFYR; rakamlar ayni dilde
HARF = {'Z': [[(0, 1), (.78, 1), (0, 0), (.78, 0)]], 'I': [[(.1, 0), (.1, 1)]], 'F': [[(0, 0), (0, 1), (.7, 1)], [(0, .52), (.55, .52)]],
        'Y': [[(0, 1), (.4, .5), (.8, 1)], [(.4, .5), (.4, 0)]], 'R': [[(0, 0), (0, 1), (.58, 1), (.75, .82), (.75, .66), (.58, .48), (0, .48)], [(.34, .48), (.76, 0)]],
        '0': [[(.12, 0), (.6, 0), (.72, .14), (.72, .86), (.6, 1), (.12, 1), (0, .86), (0, .14), (.12, 0)]], '3': [[(0, 1), (.6, 1), (.72, .88), (.72, .62), (.6, .5), (.2, .5)], [(.6, .5), (.72, .38), (.72, .12), (.6, 0), (0, 0)]],
        '5': [[(.7, 1), (0, 1), (0, .56), (.58, .56), (.72, .42), (.72, .14), (.58, 0), (0, 0)]], '6': [[(.66, 1), (.14, 1), (0, .86), (0, .14), (.12, 0), (.6, 0), (.72, .14), (.72, .42), (.6, .54), (0, .54)]],
        'S': [[(.7, 1), (.12, 1), (0, .88), (0, .62), (.12, .5), (.6, .5), (.72, .38), (.72, .12), (.6, 0), (0, 0)]], 'A': [[(0, 0), (.36, 1), (.44, 1), (.8, 0)], [(.14, .34), (.66, .34)]],
        'V': [[(0, 1), (.4, 0), (.8, 1)]]}
EN = {'Z': 1.12, 'I': .52, 'F': 1.02, 'Y': 1.12, 'R': 1.0, ' ': .5, 'A': 1.1, 'V': 1.1}


def boy(metin, cizgi=False):
    """h = 1 icin yazinin eni; cizgi: sondaki uc egik cizgi (///) dahil."""
    return sum(EN.get(c, 1.02) for c in metin) - .24 + (1.66 if cizgi else 0)


def yaz(g, metin, x, s, h, z, m=AC, kal=.03, dik=False, cizgi=False, mc=KR):
    """(x, s): yazinin ortasi. dik: +s boyunca okunur (soldan sola bakan). Harf vuruslari kal kadar kabarik."""
    x0 = -boy(metin, cizgi) / 2
    n = [0]

    def T(a, q):
        a, q = (a + (q - .5) * .22 * bool(cizgi)) * h, (q - .5) * h
        return (x - q, s + a) if dik else (x + a, s + q)

    def vur(p, q, w, mlz):
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy)
        ux, uy = dx / L * w * .27, dy / L * w * .27
        nx, ny = -dy / L * w / 2, dx / L * w / 2
        k = [(p[0] - ux - nx, p[1] - uy - ny), (q[0] + ux - nx, q[1] + uy - ny), (q[0] + ux + nx, q[1] + uy + ny), (p[0] - ux + nx, p[1] - uy + ny)]
        g.prism([(a, b - o.HL) for a, b in k], z - .002, z + kal + .0004 * n[0], mlz)
        n[0] += 1
    for ch in metin:
        for yol in HARF.get(ch, ()):
            P = [T(x0 + a, q) for a, q in yol]
            for a, b in zip(P, P[1:]):
                vur(a, b, .16 * h, m)
        x0 += EN.get(ch, 1.02)
    if cizgi:
        for i in range(3):
            a, u = x0 + .1 + .46 * i, .28 - .07 * i
            g.prism([(p, q - o.HL) for p, q in (T(a - u / 2, -.08), T(a + u / 2, -.08), T(a + u / 2 + .2, 1.08), T(a - u / 2 + .2, 1.08))], z - .002, z + kal, mc)


def levha(g, dis, delik, z0, z1, m):
    alt_taban.levha(g, [(x, s - o.HL) for x, s in dis], [[(x, s - o.HL) for x, s in d] for d in delik], z0, z1, m)


def panjur(x0, x1, s0, s1, w=.26, adim=.42, egim=.45):
    """Boydan boya egik yariklar: x0..x1 bandinda, s0'dan s1'e."""
    L, out, x = s1 - s0, [], x0
    while x + w + L * egim <= x1 + 1e-6:
        out.append([(x, s0), (x + w, s0), (x + w + L * egim, s1), (x + L * egim, s1)])
        x += adim
    return out


def kutu(g, x, s, z, m):
    g.box(Q(sum(x) / 2, sum(s) / 2, sum(z) / 2), (x[1] - x[0], s[1] - s[0], z[1] - z[0]), m)


# ---------------- 60 A sigorta kapagi (GUC KARTI, M-SASI) ----------------
# F0 kulaklari x 3,57..7,67, s 35,85..37,05; saplama ucu z +1,25. C121 / C123 (+1,18) on duvarin onunde: duvar orada yalniz ustten iner.
def kapak_f0(coll):
    zt = tt.GUC['z']
    a, b = zt + 1.36, zt + 1.48
    x0, x1, s0, s1, t = 3.42, 7.82, 35.72, 37.22, .10
    m = GR
    g = G("kapak_f0", coll)
    dis = [(x0, s0), (x1 - .10, s0), (x1, s0 + .10), (x1, s1 - .10), (x1 - .10, s1), (x0 + .10, s1), (x0, s1 - .10)]
    yar = panjur(4.78, 6.52, 36.10, 36.86, w=.2, adim=.34, egim=.3)                # 2 mm'lik yariklar yalniz sigortanin plastik govdesi ustunde
    levha(g, dis, yar, a, b, m)
    levha(g, [(x0 + .14, s0 + .12), (x1 - .2, s0 + .12), (x1 - .13, s0 + .2), (x1 - .13, s1 - .22), (x1 - .22, s1 - .13), (x0 + .22, s1 - .13), (x0 + .14, s1 - .22)], yar, b - .002, b + .07, SY)
    kutu(g, (x0, x1), (s1 - t, s1), (zt - .14, a + .01), m)                         # arka duvar kart kenarinin disinda, karttan asagi iner
    kutu(g, (x1 - t, x1), (s0, s1), (zt - .14, a + .01), m)                         # sol duvar
    kutu(g, (x0, x0 + t), (36.55, s1), (zt + .04, a + .01), m)                      # sag duvar; onunde W1-W2 teli kart ustunden kalkar, duvar orada telin ustunde baslar
    kutu(g, (x0, x0 + t), (s0, 36.56), (zt + .95, a + .01), m)
    for xa, xb, za in ((x0, 3.80, .95), (3.80, 5.42, .02), (5.42, 6.29, 1.26), (6.29, 6.60, .02), (6.60, 7.46, 1.26), (7.46, x1, .02)):
        kutu(g, (xa, xb), (s0, s0 + .08), (zt + za, a + .01), m)
    for xa, xb in ((4.75, 5.30), (5.95, 6.50)):                                    # arka kenarin altina giren iki sabit tirnak
        kutu(g, (xa, xb), (s1 - .24, s1 - t + .01), (zt - .28, zt - .18), m)
        kutu(g, (xa, xb), (s1 - t, s1), (zt - .28, zt - .13), m)
    kutu(g, (x1 - .23, x1 - t + .01), (36.20, 36.80), (zt - .28, zt - .18), m)     # sol kenarin yayli tirnagi
    kutu(g, (x1 - t, x1), (36.20, 36.80), (zt - .28, zt - .13), m)
    ust = b + .07
    yaz(g, '60 A', 4.12, 36.46, .34, ust, kal=.010)
    g.prism([(x, s - o.HL) for x, s in ((6.92, 35.90), (7.62, 35.90), (7.62, 37.0), (7.40, 37.0))], ust - .002, ust + .010, KR)
    ob = g.done()
    moduller.tutucu('g_kapak_f0_arka', 'gecme', 'kapak_f0', 'guc_karti', (5.62, 37.08, zt - .08), (0, 0, -1), 'iki tirnak: kartin arka kenari (once bu takilir)', 'tezgah')
    moduller.tutucu('g_kapak_f0_sol', 'gecme', 'kapak_f0', 'guc_karti', (7.69, 36.50, zt - .08), (0, 0, -1), 'yayli tirnak: kartin sol kenari', 'tezgah')
    return ob


# ---------------- pil ceketi (PIL) ----------------
ETIKET_S = 2.10                                                                      # M02 etiketinin yeri: 17 mm + pay


def pil_kilif(coll):
    """0,15 mm basili film, ters U: ust yuz + iki yan. Uclar ve alt acik; kemerler ustunden gecer, yapistirici yok."""
    (x0, x1), (s0, s1), (z0, z1) = sasi.BATT['x'], sasi.BATT['s'], sasi.BATT['z']
    t, a, b = .015, s0 + .35, s1 - .75                                             # arkada kablo kovanlari ve denge ucu acik
    za = z0 + .95                                                                  # yan yuzler tablanin ic diline (z 2,30) inmez
    g = G("pil_kilif", coll)
    zu = z1 + .021                                                                 # pilin kendi etiketi (kabarik 0,2 mm) altta kalir
    kutu(g, (x0 - t, x1 + t), (a, b), (zu, zu + t), FI)
    kutu(g, (x0 - t, x0 - .001), (a, b), (za, zu + t), FI)
    PEN = (s1 - 4.6 - 3.1, s1 - 4.6 - 1.25)                                        # ic yanda pencere: ureticinin uyari yazisi oradan okunur
    kutu(g, (x1 + .001, x1 + t), (a, PEN[0]), (za, zu + t), FI)
    kutu(g, (x1 + .001, x1 + t), (PEN[1], b), (za, zu + t), FI)
    kutu(g, (x1 + .001, x1 + t), PEN, (z1 - .5, zu + t), FI)
    zt, ks = zu + t, sasi.KEMER_S((s0, s1))
    # yazi iki kemerin arasindaki acik alanda; kemer altinda baski yok. On uc M02 etiketine (41 x 17 mm, enine) ayrildi, yazi arkada
    d0, d1 = ks[0] + 1.05, ks[1] - 1.05
    h = min(.62, (d1 - d0 - ETIKET_S) / boy('ZIFYR', True))
    y0 = d1 - boy('ZIFYR', True) * h
    sm = (y0 + d1) / 2
    kutu(g, (x1 - 1.22, x1 - 1.10), (y0, d1), (zt - .001, zt + .002), KR)
    yaz(g, 'ZIFYR', (x0 + x1 - 1.1) / 2 - .1, sm, h, zt, dik=True, cizgi=True, kal=.003)
    yaz(g, '3S 5000', x1 - .55, sm, min(.40, (d1 - y0) / boy('3S 5000')), zt, dik=True, kal=.003)
    ob = g.done()
    moduller.tutucu('c_pil_kilif', 'gecme', 'pil_kilif', 'battery_lipo', ((x0 + x1) / 2, ks[0], z1), (0, 0, -1), 'film ceket: iki cirt kemer bastirir, yapistirici yok', 'tezgah')
    return ob


# ---------------- etiketler ----------------
def etiketler(coll):
    g = G("dif_logo", coll)                                                        # orta diferansiyelin karbon ust plakasi: 0,1 mm vinil. Yazi sag on kosede: solda guc_braket ayagi ve motor vidasi, arkada Hall kablosu var
    zt = sasi.CZ + 2.55 + .125
    yaz(g, 'ZIFYR', -1.05, sasi.SPUR_S - 2.75, .50, zt, dik=True, cizgi=True, kal=.010)
    g.done()
    moduller.tutucu('y_dif_logo', 'yapistirma', 'dif_logo', 'center_diff', (-1.05, sasi.SPUR_S - 2.75, zt), (0, 0, -1), 'kesme vinil 0,1 mm', 'tezgah')
    g = G("motor_bant", coll)                                                      # motorun kanatsiz arka ucu: 3 mm serit. Kanatlara ve uclara degmez
    md, ml = o.KIT['motor']
    sb = sasi.SPUR_S + .70 + ml - 1.22
    r0, r1, n = md / 2 + .002, md / 2 + .022, 48
    P = lambda r, k, s: Q(sasi.MOTOR_X + r * math.cos(2 * math.pi * k / n), s, sasi.CZ + r * math.sin(2 * math.pi * k / n))
    for k in range(n):
        g.loft([P(r0, k, sb - .14), P(r1, k, sb - .14), P(r1, k + 1, sb - .14), P(r0, k + 1, sb - .14)], [P(r0, k, sb + .14), P(r1, k, sb + .14), P(r1, k + 1, sb + .14), P(r0, k + 1, sb + .14)], KR)
    g.done()
    moduller.tutucu('y_motor_bant', 'yapistirma', 'motor_bant', 'motor_4074', (sasi.MOTOR_X, sb, sasi.CZ + md / 2), (0, 0, -1), 'isiya dayanikli kirmizi bant 3 mm (silikon, 200 C)', 'tezgah')
    import havalandirma as hv
    zt = hv.D['z1'] + hv.W
    g = G("kanal_logo", coll)                                                      # hava kanalinin ust yuzu
    yaz(g, 'ZIFYR', 0, 13.95, .56, zt, cizgi=True, kal=.010)
    kutu(g, (-2.5, 2.5), (14.46, 14.58), (zt - .002, zt + .010), KR)
    g.done()
    moduller.tutucu('y_kanal_logo', 'yapistirma', 'kanal_logo', 'kopru_kanali', (0, 13.95, zt), (0, 0, -1), 'kesme vinil 0,1 mm', 'tezgah')


def build(coll):
    moduller.sifirla()
    A = {}
    kapak_f0(coll)
    pil_kilif(coll)
    etiketler(coll)
    A['baglanti'] = moduller.kayit()
    o.anchors_save('kaplama', A)
