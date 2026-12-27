"""Bölge kartlarının baskısı: parça adları, fiş ve ışık yazıları (iki yüz), sonra Zifyr imzası ile hız çizgileri (../../kicad/tarz.py). bolge_kart.py çağırır; yalnız beyaz baskı katmanları."""
import os, sys
import pcbnew as pn
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.append(os.path.join(BU, '..', '..', 'kicad'))
import tarz as Z
mm = pn.FromMM
ISIK = {'LD1': '12V', 'LD2': '5V', 'LD3': '3V3', 'LD4': 'VERI', 'LD5': 'ARIZA'}
YAZI = {'F': {**ISIK, 'X1': 'X1 ANA KART', 'X9': 'X9 PANEL', 'F_L1': 'F_L1 ÖN LED', 'F_P1': 'P1 PARK', 'F_P2': 'P2 PARK', 'F_P3': 'P3 PARK', 'F_P4': 'P4 PARK', 'F_E5': 'E5 IR', 'F_E1': 'E1 SERVO', 'F_LID': 'LID', 'F_EK': 'EK GENİŞLEME', 'U_5F': 'U_5F'},
        'R': {**ISIK, 'X2': 'X2 ANA KART', 'R_L4': 'R_L4 ARKA LED', 'X4L': 'X4L SOL YÜZGEÇ', 'X4R': 'X4R SAĞ YÜZGEÇ', 'R_P1': 'P1 PARK', 'R_P2': 'P2 PARK', 'R_P3': 'P3 PARK', 'R_P4': 'P4 PARK', 'R_E2': 'E2', 'R_E8': 'E8', 'R_LID0': 'LID0', 'R_LID1': 'LID1', 'R_TC': 'TC', 'R_EK': 'EK GENİŞLEME', 'R_KIT': 'KIT'}}
AYRI = {'F': [(56.6, .7, 64.1, 6.3)], 'R': []}                                                        # imzaya ayrılan yer: parça adı yazılmaz
# Alt yüzdeki fişin adı, üst yüzde kendi kenarında da yazar (kart araçta üstten görülür): (yazı, x, y, açı)
KENAR_YAZI = {'F': [('P3', 19.5, 43.6, 0), ('E5 IR', 35, 43.6, 0), ('P2', 50.5, 43.6, 0), ('P1', 68.2, 34.2, 90), ('P4', 1.8, 34.2, 90), ('L1 LED', 1.8, 21.6, 90), ('X1', 68.2, 15.2, 90)], 'R': []}
# imzanın aranacağı yer (en, boy oranı); hız çizgileri (x, üst y, alt y)
YER = {'F': ((.862, .09), (57.0, .7, 2.0)), 'R': ((.78, .3), (57.4, 16.2, 19.9))}


def yaz(b, metin, x, y, boy, aci=0, alt=False):
    t = pn.PCB_TEXT(b); t.SetText(metin); t.SetLayer(pn.B_SilkS if alt else pn.F_SilkS); t.SetMirrored(alt); t.SetTextSize(pn.VECTOR2I(mm(boy), mm(boy))); t.SetTextThickness(mm(max(.12, boy * .15))); t.SetPosition(Z.V(x, y)); t.SetTextAngleDegrees(aci); return t


def isle(b, s, yer_):
    Z.W, Z.H, Z.KART_ADI, Z.TERCIH = s.EN, s.BOY, s.ad, YER[s.z][0]; Z.cizgiler = lambda: cizgiler(*YER[s.z][1]); FP = {f.GetReference(): f for f in b.GetFootprints()}; Y = YAZI[s.z]
    kt = lambda q, e=0: (q.GetLeft() / 1e6 - 100 - e, q.GetTop() / 1e6 - 50 - e, q.GetRight() / 1e6 - 100 + e, q.GetBottom() / 1e6 - 50 + e); acik = []; carp = lambda k, L: any(k[0] < q[2] and q[0] < k[2] and k[1] < q[3] and q[1] < k[3] for q in L)
    for f in FP.values(): f.Reference().SetVisible(False)
    ust = []
    for q in KENAR_YAZI[s.z]: t = yaz(b, q[0], q[1], q[2], 1.2, q[3]); b.Add(t); ust.append(kt(t.GetBoundingBox(), .1))
    for alt in (False, True):
        silk, cu = (pn.B_SilkS, pn.B_Cu) if alt else (pn.F_SilkS, pn.F_Cu); dolu, govde = ([] if alt else list(AYRI[s.z]) + ust), {}
        for r, f in FP.items():
            for p in f.Pads():
                if p.IsOnLayer(cu) or p.GetDrillSizeX(): dolu.append(kt(p.GetBoundingBox(), .15))
            for g in f.GraphicalItems():
                if g.GetLayer() == silk:
                    q = kt(g.GetBoundingBox(), .12)
                    if g.GetClass() != 'PCB_TEXT' and g.GetShape() in (pn.SHAPE_T_RECT, pn.SHAPE_T_CIRCLE, pn.SHAPE_T_POLY) and min(q[2] - q[0], q[3] - q[1]) > 1.5: dolu += [(q[0], q[1], q[2], q[1] + .4), (q[0], q[3] - .4, q[2], q[3]), (q[0], q[1], q[0] + .4, q[3]), (q[2] - .4, q[1], q[2], q[3])]
                    else: dolu.append(q)
            if r in yer_ and f.IsFlipped() == alt: x, y, a, al = yer_[r]; govde[r] = [(x + k[0], y + k[1], x + k[2], y + k[3]) for k in s.geo(r, a, al)[2]]
        ic = lambda r: r in s.DIK or r in s.MODEL or r[:3] in ('CE_', 'L_U') or r in ('U1', 'U2', 'U3', 'PTC1', 'D2') or r[:2] == 'F_'
        for r in sorted(govde, key=lambda r: (r not in s.MODEL, not ic(r), r not in Y, r[0] not in 'UDQL', r)):
            m = Y.get(r, r); x0 = min(k[0] for k in govde[r]); y0 = min(k[1] for k in govde[r]); x1 = max(k[2] for k in govde[r]); y1 = max(k[3] for k in govde[r]); kondu = None; metinler = [m] + ([m.split()[0]] if ' ' in m else [])
            for m in metinler:
                for boy in (1.2, 1.0, .8) if ic(r) else (1.0, .8) if r in Y else (.8,):
                    for aci in (0, 90):
                        t = yaz(b, m, 0, 0, boy, aci, alt); q = kt(t.GetBoundingBox()); w, h = q[2] - q[0], q[3] - q[1]; ox, oy = (q[0] + q[2]) / 2, (q[1] + q[3]) / 2; aday = []; X, Y_ = (x0 + x1) / 2, (y0 + y1) / 2
                        if ic(r):
                            nx, ny = int((x1 - x0 - w - .5) / .25), int((y1 - y0 - h - .5) / .25)
                            if nx >= 0 and ny >= 0: aday = sorted(((x0 + .25 + w / 2 + .25 * i, y0 + .25 + h / 2 + .25 * j) for i in range(nx + 1) for j in range(ny + 1)), key=lambda p: abs(p[0] - X) + abs(p[1] - Y_))
                        ay = len(aday)
                        for e in (0, .3, .6): aday += [(x0 - w / 2 - e, Y_), (x1 + w / 2 + e, Y_), (X, y0 - h / 2 - e), (X, y1 + h / 2 + e)] + [(X + i * c, z) for c in (.5, 1, 1.5, 2) for i in (-1, 1) for z in (y0 - h / 2 - e, y1 + h / 2 + e)] + [(z, Y_ + i * c) for c in (.5, 1, 1.5, 2) for i in (-1, 1) for z in (x0 - w / 2 - e, x1 + w / 2 + e)]
                        for i, (x, y) in enumerate(aday):
                            k = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
                            if k[0] < .6 or k[1] < .6 or k[2] > s.EN - .6 or k[3] > s.BOY - .6 or carp(k, dolu) or (i >= ay and carp(k, [g for q, G in govde.items() if q != r for g in G])): continue
                            kondu = (x - ox, y - oy, boy, aci, k); break
                        if kondu: break
                    if kondu: break
                if kondu: break
            if not kondu: acik.append(r); continue
            f = FP[r]
            if m == r:
                t = f.Reference(); t.SetLayer(silk); t.SetVisible(True); t.SetTextSize(pn.VECTOR2I(mm(kondu[2]), mm(kondu[2]))); t.SetTextThickness(mm(max(.12, kondu[2] * .15))); t.SetHorizJustify(pn.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pn.GR_TEXT_V_ALIGN_CENTER); t.SetMirrored(alt); t.SetKeepUpright(False); t.SetTextAngleDegrees(kondu[3]); t.SetPosition(Z.V(kondu[0], kondu[1]))
            else: b.Add(yaz(b, m, *kondu[:4], alt))
            dolu.append(kondu[4])
    print('baskıda yeri olmayan ad (%d): %s' % (len(acik), ' '.join(acik) or 'yok'))
    # tarz.isle kart düzeyindeki baskıyı siler: yazılarımız onun ardından eklenir, ama imza onların yerini bilsin
    kop = [(d.GetText(), d.GetPosition().x, d.GetPosition().y, d.GetTextSize().x, d.GetTextThickness(), d.GetTextAngleDegrees(), kt(d.GetBoundingBox()), d.GetLayer() == pn.B_SilkS) for d in b.GetDrawings() if d.GetLayer() in (pn.F_SilkS, pn.B_SilkS)]
    eski = Z.engel
    def engel(b_, alt, delik=False):
        o = eski(b_, alt, delik); [o.BooleanAdd(Z.kutu(pn.BOX2I(Z.V(*k[6][:2]), pn.VECTOR2I(mm(k[6][2] - k[6][0]), mm(k[6][3] - k[6][1]))), .3)) for k in kop if k[7] == alt]; return o
    Z.engel = engel; Z.isle(b); Z.engel = eski
    for m, px, py, g, k, a, _, alt in kop:
        t = pn.PCB_TEXT(b); t.SetText(m); t.SetLayer(pn.B_SilkS if alt else pn.F_SilkS); t.SetMirrored(alt); t.SetTextSize(pn.VECTOR2I(g, g)); t.SetTextThickness(k); t.SetPosition(pn.VECTOR2I(px, py)); t.SetTextAngleDegrees(a); b.Add(t)


def cizgiler(x, u, a):
    """Boş alanı çapraz geçen, incelen altı çizgi; oranlar tarz.cizgiler ile aynı, küçük kart için 0,7 ölçekli."""
    out = []
    for w, bos in ((1.1, .6), (.75, .6), (.5, .6), (.32, .6), (.2, .6), (Z.INCE, 0)):
        k = (a - u) * .75; m1, m2 = a - (a - u) * .35, a - (a - u) * .55
        out.append((w, [(x, a), (x + w, a), (x + w + k * .3, m1), (x + w + k * .62, m2), (x + w + k, u), (x + k, u), (x + k * .62, m2), (x + k * .3, m1)])); x += w + bos
    return out
