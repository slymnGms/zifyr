#!/usr/bin/env python3
"""Zifyr çizgisi: hız çizgileri, ZIFYR imzası ve kart adı → guc.kicad_pcb baskı katmanları. KiCad'in Python'uyla çalışır, her koşuda eskisini silip yeniden yazar.
Yalnız beyaz baskı kullanılır. Öteki kartlardaki altın imza açık bakırdır; bu kartta yüzey VBAT ve GND düzlemidir, açık bakır kısa devre yolu olur.
Bakır, maske, delik ve kart kenarı değişmez. Çizgi ve imza ped, delik, parça alanı ve yazıların çevresinde kesilir.
İki kip var: plan verilirse (GÜÇ KARTI: GUC, ANA KART: ana_tarz.PLAN) büyük ZIFYR ve hız çizgisi demetleri basılır; verilmezse (bölge kartları, Pi şeridi, beyin) küçük imza ile altı çizgi."""
import math, os, sys
import pcbnew as pn
BU = os.path.dirname(os.path.abspath(__file__)); W, H = 60.0, 99.0
mm = pn.FromMM; V = lambda x, y: pn.VECTOR2I(mm(x + 100), mm(y + 50))
HARF = {'Z': [[(0, 1), (.78, 1), (0, 0), (.78, 0)]], 'I': [[(.1, 0), (.1, 1)]], 'F': [[(0, 0), (0, 1), (.7, 1)], [(0, .52), (.55, .52)]],
        'Y': [[(0, 1), (.4, .5), (.8, 1)], [(.4, .5), (.4, 0)]], 'R': [[(0, 0), (0, 1), (.58, 1), (.75, .82), (.75, .66), (.58, .48), (0, .48)], [(.34, .48), (.76, 0)]]}
EN = {'Z': 1.12, 'I': .52, 'F': 1.02, 'Y': 1.12, 'R': 1.0}; TOP = sum(EN[c] for c in 'ZIFYR') - .24
CIZGI = (55.0, 70.5)                                                        # ön yüzde hız çizgilerinin y aralığı: C137 / Q11 ile F1 arası, parça yok
KART_ADI, TERCIH = 'GÜÇ KARTI', (.75, .6)                                   # ../ana/kicad/ana_tarz.py bu ikisini, W, H ve cizgiler'i kendi kartı için değiştirir
INCE = .15                                                                  # üreticilerin çoğunda en ince baskı çizgisi (mm)

# Büyük kip. Yüz başına: logo = (x, y ortası, harf boyu, dik mi), demet = (alt sol x, üst y, alt y, çizgi enleri, boşluk), ad = (metin, x, y, açı).
# Ölçüler o yüze bakanın gördüğü eksende, mm: alt yüzde x sağdan sola sayılır.
GUC = dict(ust=dict(logo=(50.2, 53.0, 5.4, True), demet=[(2.2, 50.4, 71.0, (3.4, 2.4, 1.7, 1.2, .8, .5, .3), .75), (52.0, 45.5, 69.4, (2.6, 1.8, 1.2, .8), .8)], ad=('GÜÇ KARTI', 55.6, 42.6, 90)),
           alt=dict(logo=(3.06, 51.87, 4.0, True), demet=[], ad=None))
YUVAR = False                                                               # büyük kipte pedin çevresi kutu değil, pedin kendi biçimi
EGIK, AURA = .45, .9                                                        # demetin yatıklığı (x / y); logonun çevresinde boş bırakılan pay (mm)


def cokgen(ps):
    s = pn.SHAPE_POLY_SET(); s.NewOutline(); [s.Append(V(*p)) for p in ps]; return s


def kutu(b, pay):
    p = mm(pay); s = pn.SHAPE_POLY_SET(); s.NewOutline()
    for x, y in ((b.GetLeft() - p, b.GetTop() - p), (b.GetRight() + p, b.GetTop() - p), (b.GetRight() + p, b.GetBottom() + p), (b.GetLeft() - p, b.GetBottom() + p)): s.Append(pn.VECTOR2I(int(x), int(y)))
    return s


def engel(b, alt, delik=False):
    """Baskının giremeyeceği yer: kılıf alanları, iki yüzün delikli pedleri, bu yüzün pedleri, yazıları ve çizgileri."""
    cu, silk = (pn.B_Cu, pn.B_SilkS) if alt else (pn.F_Cu, pn.F_SilkS); o = pn.SHAPE_POLY_SET()
    for f in b.GetFootprints():
        if f.IsFlipped() == alt:
            c = f.GetCourtyard(pn.B_CrtYd if alt else pn.F_CrtYd)
            if c.OutlineCount(): o.BooleanAdd(c)
        for p in f.Pads():
            if p.IsOnLayer(cu) or p.GetDrillSizeX():
                if YUVAR: q = pn.SHAPE_POLY_SET(); p.TransformShapeToPolygon(q, cu, mm(.35), mm(.01), pn.ERROR_OUTSIDE); o.BooleanAdd(q)
                else: o.BooleanAdd(kutu(p.GetBoundingBox(), .35))
        for g in list(f.GraphicalItems()) + [f.Reference()]:
            if g.GetLayer() == silk and (not hasattr(g, 'IsVisible') or g.IsVisible()): o.BooleanAdd(kutu(g.GetBoundingBox(), .3))
    if delik:
        for t in b.GetTracks():
            if t.GetClass() == 'PCB_VIA': o.BooleanAdd(kutu(pn.BOX2I(t.GetPosition() - pn.VECTOR2I(mm(.15), mm(.15)), pn.VECTOR2I(mm(.3), mm(.3))), .1))
    return o


def imza(cx, cy, h, dik, ayna):
    """(çizgiler, üç hız çizgisi) kart ekseninde, y aşağı; dik: aşağıdan yukarı okunur."""
    def yer(x, y):
        x = (x + (y - .5) * .22) * h; y = (y - .5) * h
        if dik: return (cx - y, cy - x) if not ayna else (cx + y, cy - x)
        return (cx - x, cy - y) if ayna else (cx + x, cy - y)
    x0, l = -TOP / 2 - 1.0, []
    for c in 'ZIFYR':
        l += [[yer(x0 + a, q) for a, q in yol] for yol in HARF[c]]; x0 += EN[c]
    u = []
    for i in range(3):
        a, w = TOP / 2 - 1.0 + .42 + .40 * i, .26 - .07 * i
        u.append([yer(a + p, q) for p, q in ((-w / 2, 0), (w / 2, 0), (w / 2 + .42, .72), (-w / 2 + .42, .72))])
    return l, u


def yer_bul(o, hs, tercih):
    """İmza ile altındaki kart adının sığdığı en büyük harf boyu; eşitlikte tercih noktasına en yakını."""
    g, nx, ny = .5, int(W * 2), int(H * 2); T = [[0] * (nx + 1)]                       # 0,5 mm ızgarada dolu kare sayısı, toplam tablosu
    for j in range(ny):
        t, r = 0, [0]
        for i in range(nx):
            t += o.Collide(V((i + .5) * g, (j + .5) * g), mm(g * .71)); r.append(T[-1][i + 1] + t)
        T.append(r)
    for h in hs:
        en = None
        for dik in (False, True):
            a, c = TOP * h + 2.0 * h, 1.3 * h + 2.4
            w, y_ = (c, a) if dik else (a, c); p, q = int(w / g) + 1, int(y_ / g) + 1
            for i in range(3, nx - 2 - p):
                for j in range(3, ny - 2 - q):
                    if T[j + q][i + p] - T[j][i + p] - T[j + q][i] + T[j][i] == 0:
                        m = abs((i + p / 2) * g - tercih[0]) + abs((j + q / 2) * g - tercih[1]) + (8 if dik else 0)
                        if en is None or m < en[0]: en = (m, i * g, j * g, w, y_, h, dik)
        if en: return en[1:]
    return None


def cizgiler():
    """Ön yüzün boş sol alanını çapraz geçen, incelen altı çizgi (oranlar kart_ciz.hiz_cizgisi ile aynı)."""
    (u, a), x, out = CIZGI, 2.0, []
    for w, bos in ((1.5, .8), (1.0, .8), (.65, .8), (.4, .8), (.22, .8), (INCE, 0)):
        k = (a - u) * .75; m1, m2 = a - (a - u) * .35, a - (a - u) * .55
        out.append((w, [(x, a), (x + w, a), (x + w + k * .3, m1), (x + w + k * .62, m2), (x + w + k, u), (x + k, u), (x + k * .62, m2), (x + k * .3, m1)])); x += w + bos
    return out


def harfler(cx, cy, h, dik):
    """Kalın, köşeleri gönyeli ZIFYR ve üç çizgisi: kart ekseninde (y aşağı) alan. Boyu ≈ 5,9 h; dik: aşağıdan yukarı okunur."""
    T = lambda x, y: (lambda X, Y: (cx - Y, cy - X) if dik else (cx + X, cy - Y))((x + (y - .5) * .22) * h, (y - .5) * h)
    s = pn.SHAPE_POLY_SET(); w, x0 = .085 * h, -TOP / 2 - .62
    ekle = lambda ps: s.BooleanAdd(cokgen(ps))
    for c in 'ZIFYR':
        for yol in HARF[c]:
            p = [T(x0 + a, q) for a, q in yol]; n = [((q[1] - a[1]) / math.dist(a, q), (a[0] - q[0]) / math.dist(a, q)) for a, q in zip(p, p[1:])]
            for i, (a, q) in enumerate(zip(p, p[1:])):
                u = (-n[i][1] * w * .9, n[i][0] * w * .9); a = (a[0] - u[0], a[1] - u[1]) if i == 0 and yol is HARF[c][0] else a; q = (q[0] + u[0], q[1] + u[1]) if i == len(n) - 1 else q
                ekle([(a[0] + n[i][0] * w, a[1] + n[i][1] * w), (q[0] + n[i][0] * w, q[1] + n[i][1] * w), (q[0] - n[i][0] * w, q[1] - n[i][1] * w), (a[0] - n[i][0] * w, a[1] - n[i][1] * w)])
            for a, m, k in zip(p[1:], n, n[1:]):                                          # gönye: iki kenarın dış kesişimi
                t = 1 + m[0] * k[0] + m[1] * k[1]
                for y in (1, -1): ekle([a, (a[0] + y * m[0] * w, a[1] + y * m[1] * w), (a[0] + y * (m[0] + k[0]) * w / t, a[1] + y * (m[1] + k[1]) * w / t), (a[0] + y * k[0] * w, a[1] + y * k[1] * w)])
        x0 += EN[c]
    for i in range(3):
        a, u = TOP / 2 - .27 + .46 * i, .28 - .07 * i; ekle([T(a + p, q) for p, q in ((-u / 2, -.085), (u / 2, -.085), (u / 2 + .2, 1.085), (-u / 2 + .2, 1.085))])
    return s


def demet(x, u, a, enler, bos):
    """Hız çizgisi demeti: solda kalın, sağa doğru incelir; hepsi aynı eğimde."""
    s, k = pn.SHAPE_POLY_SET(), (a - u) * EGIK
    for w in enler: s.BooleanAdd(cokgen([(x, a), (x + w, a), (x + w + k, u), (x + k, u)])); x += w + bos
    return s


def buyuk(b, alt, p):
    """Bir yüzün büyük baskısı: (dolu alanlar, kesilen logo payı). Kalan her parça ve her boşluk en az INCE."""
    ayna = lambda s: (s.Mirror(V(W / 2, 0), pn.FLIP_DIRECTION_LEFT_RIGHT), s)[1] if alt else s; e = .5; koru = pn.CORNER_STRATEGY_ALLOW_ACUTE_CORNERS
    o = engel(b, alt); kart = cokgen([(e, e), (W - e, e), (W - e, H - e), (e, H - e)]); L = harfler(*p['logo']); tam = L.Area(); hepsi = []
    C = pn.SHAPE_POLY_SET(); [C.BooleanAdd(demet(*d)) for d in p['demet']]; pay = pn.SHAPE_POLY_SET(L); pay.Inflate(mm(AURA), koru, mm(.005)); C.BooleanSubtract(pay)
    if p['ad']: x, y, a = p['ad'][1:]; g, k = len(p['ad'][0]) * .62 + .6, 1.4; g, k = (k, g) if a else (g, k); C.BooleanSubtract(cokgen([(x - g, y - k), (x + g, y - k), (x + g, y + k), (x - g, y + k)]))
    for s, enaz in ((L, .15), (C, 2.5)):
        ayna(s); s.BooleanSubtract(o); s.BooleanIntersection(kart); s.Deflate(mm(INCE / 2 + .01), koru, mm(.005)); s.Inflate(mm(INCE / 2 + .01), koru, mm(.005)); s.Simplify(); hepsi.append((s, enaz))
    return hepsi, 1 - L.Area() / tam


def isle_buyuk(b, plan):
    global YUVAR; YUVAR = True
    for d in [d for d in b.GetDrawings() if d.GetLayer() in (pn.F_SilkS, pn.B_SilkS)]: b.Delete(d)
    for alt in (False, True):
        silk = pn.B_SilkS if alt else pn.F_SilkS; p = plan['alt' if alt else 'ust']; hepsi, kes = buyuk(b, alt, p); say = 0; assert kes < .06, 'logonun %%%d kadarı ped ve yazı altında kesiliyor' % (kes * 100)
        for s, enaz in hepsi:
            s.Fracture()
            for i in range(s.OutlineCount()):
                u = s.Outline(i)
                if abs(u.Area()) < enaz * 1e12: continue
                g = pn.PCB_SHAPE(b, pn.SHAPE_T_POLY); q = pn.SHAPE_POLY_SET(); q.AddOutline(u); g.SetPolyShape(q); g.SetFilled(True); g.SetWidth(0); g.SetLayer(silk); b.Add(g); say += 1
        if p['ad']:
            m, x, y, a = p['ad']; t = pn.PCB_TEXT(b); t.SetText(m); t.SetLayer(silk); t.SetMirrored(alt); t.SetTextSize(pn.VECTOR2I(mm(1.3), mm(1.3))); t.SetTextThickness(mm(.2)); t.SetPosition(V(W - x if alt else x, y)); t.SetTextAngleDegrees(a); b.Add(t)
        print('%s yüz: ZIFYR harf boyu %.2f mm, kesilen pay %%%.1f, %d dolu parça' % ('alt' if alt else 'üst', p['logo'][2], kes * 100, say))


def isle(b, plan=None):
    if plan: return isle_buyuk(b, plan)
    for d in [d for d in b.GetDrawings() if d.GetLayer() in (pn.F_SilkS, pn.B_SilkS)]: b.Delete(d)      # kart düzeyindeki baskıyı yalnız bu betik yazar
    for alt in (False, True):
        silk = pn.B_SilkS if alt else pn.F_SilkS; o = engel(b, alt); od = pn.SHAPE_POLY_SET(o); od.BooleanAdd(engel(b, alt, True)); say = 0

        def dolu(s, enaz):
            nonlocal say
            s.Fracture()
            for i in range(s.OutlineCount()):
                u = s.Outline(i)
                if abs(u.Area()) < enaz * 1e12: continue
                g = pn.PCB_SHAPE(b, pn.SHAPE_T_POLY); q = pn.SHAPE_POLY_SET(); q.AddOutline(u); g.SetPolyShape(q); g.SetFilled(True); g.SetWidth(0); g.SetLayer(silk); b.Add(g); say += 1
        y = yer_bul(od, [i / 10 for i in range(34, 11, -2)], (W * TERCIH[0], H * TERCIH[1])) or yer_bul(o, [i / 10 for i in (*range(30, 11, -2), 10, 9)], (W * TERCIH[0], H * TERCIH[1]))
        if y:
            x0, y0, w, yk, h, dik = y; e = (yk if not dik else w)
            cx, cy = (x0 + (1.3 * h) / 2, y0 + yk / 2) if dik and not alt else (x0 + w - .65 * h, y0 + yk / 2) if dik else (x0 + w / 2, y0 + .65 * h)
            l, u = imza(cx, cy, h, dik, alt)
            for p in l:
                for a, c in zip(p, p[1:]):
                    s = pn.PCB_SHAPE(b, pn.SHAPE_T_SEGMENT); s.SetLayer(silk); s.SetWidth(mm(max(INCE, .17 * h))); s.SetStart(V(*a)); s.SetEnd(V(*c)); b.Add(s)
            for p in u: dolu(cokgen(p), 0)
            t = pn.PCB_TEXT(b); t.SetText(KART_ADI); t.SetLayer(silk); t.SetMirrored(alt); t.SetTextSize(pn.VECTOR2I(mm(1.1), mm(1.1))); t.SetTextThickness(mm(.16))
            t.SetPosition(V(*((x0 + (1.3 * h + 1.1), y0 + yk / 2) if dik and not alt else (x0 + w - 1.3 * h - 1.1, y0 + yk / 2) if dik else (x0 + w / 2, y0 + 1.3 * h + 1.1)))); t.SetTextAngleDegrees(90 if dik else 0); b.Add(t)
            o.BooleanAdd(cokgen([(x0 - .8, y0 - .8), (x0 + w + .8, y0 - .8), (x0 + w + .8, y0 + yk + .8), (x0 - .8, y0 + yk + .8)]))
        if not alt:                                                      # arka yüz küçük parçalarla dolu: çizgi parça adlarını okumayı zorlaştırır, orada yalnız imza var
            for w, q in cizgiler():
                s = cokgen(q); s.BooleanSubtract(o); dolu(s, .3)
        print('%s yüz: imza %s, %d dolu parça' % ('alt' if alt else 'üst', 'x %.1f y %.1f, %.1f × %.1f mm, harf %.1f, %s' % (*y[:5], 'dik' if y[5] else 'yatay') if y else 'SIĞMADI', say))


if __name__ == '__main__':
    yol = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BU, 'guc.kicad_pcb'); b = pn.LoadBoard(yol); isle(b, GUC); pn.SaveBoard(yol, b)
