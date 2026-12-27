"""ANA KART baskısı: parça adları, fiş ve ışık yazıları, sonra Zifyr imzası ile hız çizgileri (../../kicad/tarz.py). ana_kart.py çağırır; yalnız beyaz baskı katmanı."""
import os, sys
import pcbnew as pn
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.append(os.path.join(BU, '..', '..', 'kicad'))
import tarz as Z
mm = pn.FromMM
YAZI = {'X1': 'X1 ÖN BÖLGE', 'X2': 'X2 ARKA', 'X3L': 'X3L SOL YAN', 'X3R': 'X3R SAĞ YAN', 'X5': 'X5 ŞARJ', 'X6': 'X6 FAN', 'X7': 'X7 KAPUT', 'K_GPS': 'GPS', 'K_PI': 'K_PI 12V', 'K_BEYIN': 'K_BEYIN', 'X8L': 'X8L SU', 'X8R': 'X8R SU',
        'F5': 'F5 5A X1', 'F6': 'F6 5A X2', 'F8': 'F8 5A Pi', 'F10': 'F10 5A U_5M', 'LD1': '12V', 'LD2': '5V', 'LD3': '3V3', 'LD4': 'VERI', 'LD5': 'ARIZA', 'LD6': 'F5', 'LD7': 'F6', 'LD8': 'F7', 'LD9': 'F8', 'LD10': 'F10',
        'JP1': 'JP1 MASA', 'TP1': 'VBAT', 'TP2': 'V5_K', 'TP3': 'V5_M', 'TP4': '3V3', 'TP5': 'OE_N', 'TP6': 'KALP_OK', 'TP7': 'CHG', 'TP8': 'KILL', 'TP9': 'GND', 'U6': 'U6 IMU, VCC USTTE', 'U_5K': 'U_5K 5V KAPUT', 'U_5M': 'U_5M 5V YAN + ESP', 'U1': 'U1 ESP32-S3', 'RT1': 'RT1 HAVA'}
IC = {'U_5K', 'U_5M', 'F5', 'F6', 'F7', 'F8', 'F10', 'U6', 'X1', 'X2', 'X3L', 'X3R', 'X5', 'X6', 'X7', 'K_GPS', 'K_PI', 'K_BEYIN', 'X8L', 'X8R', 'C105', 'C108'}     # yazısı gövdenin içinde (dizgide ve onarımda okunur)
KLIPS = lambda r: r in ('F5', 'F6', 'F7', 'F8', 'F10')                       # sigorta yuvası: gövdenin içinde yer yoksa yanına yazılır
PADYAZI = [('U_5K', -13.2, 0, 'VIN'), ('U_5K', 13.0, 0, 'VOUT'), ('U_5K', -13.2, 7.6, 'GND'), ('U_5K', 13.0, 7.6, 'GND'), ('U_5M', -13.2, 0, 'VIN'), ('U_5M', 13.0, 0, 'VOUT'), ('U_5M', -13.2, 7.6, 'GND'), ('U_5M', 13.0, 7.6, 'GND')]

# Büyük baskı (../../kicad/tarz.py, büyük kip): üst yüzde sağ kenarda çizgi demeti ve arka kenarda ad, alt yüzde kart boyunca ZIFYR. Mm, o yüze bakanın ekseninde.
PLAN = dict(ust=dict(logo=(53.4, 3.9, 3.2, False), demet=[(74.1, 25.6, 42.2, (2.6, 1.9, 1.3, .8, .4), 1.0)], ad=('ANA KART', 36.0, 36.4, 0)),
            alt=dict(logo=(8.0, 68.6, 11.4, True), demet=[(-9.0, 92.5, 119.5, (2.8, 2.3, 1.8, 1.3, .9, .6, .35), 1.6)], ad=None))


def yaz(b, metin, x, y, boy, aci=0):
    t = pn.PCB_TEXT(b); t.SetText(metin); t.SetLayer(pn.F_SilkS); t.SetTextSize(pn.VECTOR2I(mm(boy), mm(boy))); t.SetTextThickness(mm(max(.12, boy * .15))); t.SetPosition(Z.V(x, y)); t.SetTextAngleDegrees(aci); return t


def isle(b, yer_, geo):
    Z.W, Z.H = 90.0, 120.0; FP = {f.GetReference(): f for f in b.GetFootprints()}
    kt = lambda q, e=0: (q.GetLeft() / 1e6 - 100 - e, q.GetTop() / 1e6 - 50 - e, q.GetRight() / 1e6 - 100 + e, q.GetBottom() / 1e6 - 50 + e)
    dolu, govde = [], {}
    for r, f in FP.items():
        for p in f.Pads():
            if p.IsOnLayer(pn.F_Cu) or p.GetDrillSizeX(): dolu.append(kt(p.GetBoundingBox(), .15))
        for g in f.GraphicalItems():
            if g.GetLayer() == pn.F_SilkS:
                q = kt(g.GetBoundingBox(), .12)
                if g.GetClass() != 'PCB_TEXT' and g.GetShape() in (pn.SHAPE_T_RECT, pn.SHAPE_T_CIRCLE) and min(q[2] - q[0], q[3] - q[1]) > 1.5: dolu += [(q[0], q[1], q[2], q[1] + .4), (q[0], q[3] - .4, q[2], q[3]), (q[0], q[1], q[0] + .4, q[3]), (q[2] - .4, q[1], q[2], q[3])]
                else: dolu.append(q)
        if r in yer_ and not f.IsFlipped():
            x, y, a, alt = yer_[r]; govde[r] = [(x + k[0], y + k[1], x + k[2], y + k[3]) for k in geo(r, a, alt)[2]]
    gecis = [(q.x / 1e6 - 100.2, q.y / 1e6 - 50.2, q.x / 1e6 - 99.8, q.y / 1e6 - 49.8) for q in (t.GetPosition() for t in b.GetTracks() if t.GetClass() == 'PCB_VIA')]     # geçiş deliği parça adını delmesin; işlev yazıları (YAZI) parçasının dibinde kalır, delik oradan geçebilir. Deliksiz yer yoksa ad yine konur
    for r, f in FP.items():
        f.Reference().SetVisible(False)
    carp = lambda k, L: any(k[0] < q[2] and q[0] < k[2] and k[1] < q[3] and q[1] < k[3] for q in L); acik = []
    for r, dx, dy, m in PADYAZI:
        x, y, a, _ = yer_[r]; t = yaz(b, m, x + dx, y + dy, 1.1); b.Add(t); dolu.append(kt(t.GetBoundingBox(), .1))
    t = yaz(b, 'F7 5A 5K', 9.6, 96.0, .8, 90); b.Add(t); dolu.append(kt(t.GetBoundingBox(), .1))      # F7'nin solunda, dik; elle
    sira = sorted((r for r in yer_ if r not in ('X0', 'F7')), key=lambda r: (r not in YAZI, r in ('U1',), r))
    for r in sira:
        m = YAZI.get(r, r); x0 = min(k[0] for k in govde[r]); y0 = min(k[1] for k in govde[r]); x1 = max(k[2] for k in govde[r]); y1 = max(k[3] for k in govde[r]); kondu = None
        for gz, boy in [(g, c) for g in (gecis, []) for c in ((1.6, 1.3, 1.1, .9, .8) if r in IC else (1.2, 1.0, .8) if r == 'U1' else (1.0, .8) if r[:2] in ('LD', 'TP', 'JP', 'RT') or r[0] in 'UQ' else (.8,))]:
            for aci in (0, 90):
                t = yaz(b, m, 0, 0, boy, aci); q = kt(t.GetBoundingBox()); w, h = q[2] - q[0], q[3] - q[1]; ox, oy = (q[0] + q[2]) / 2, (q[1] + q[3]) / 2; aday = []
                if r in IC:
                    nx, ny = int((x1 - x0 - w - .6) / .5), int((y1 - y0 - h - .6) / .5)
                    if nx >= 0 and ny >= 0: aday = sorted(((x0 + .3 + w / 2 + .5 * i, y0 + .3 + h / 2 + .5 * j) for i in range(nx + 1) for j in range(ny + 1)), key=lambda p: abs(p[0] - (x0 + x1) / 2) + abs(p[1] - (y0 + y1) / 2))
                if r == 'U1': aday = [(x, y) for y in (67.2, 67.6, 68) for x in (59.5, 60.5, 58.5, 61.5, 57.5, 62.5)]
                elif r not in IC or KLIPS(r):
                    X, Y_ = (x0 + x1) / 2, (y0 + y1) / 2
                    for e in (0, .3, .6): aday += [(x0 - w / 2 - e, Y_), (x1 + w / 2 + e, Y_), (X, y0 - h / 2 - e), (X, y1 + h / 2 + e)] + [(X + s * c, z) for c in (.5, 1, 1.5, 2) for s in (-1, 1) for z in (y0 - h / 2 - e, y1 + h / 2 + e)] + [(z, Y_ + s * c) for c in (.5, 1, 1.5, 2) for s in (-1, 1) for z in (x0 - w / 2 - e, x1 + w / 2 + e)]
                if KLIPS(r): aday = [((x0 + x1) / 2, (y0 + y1) / 2 + .1 * c * s) for c in range(8) for s in (-1, 1)] + [p for p in aday if not (p[1] > 28 and p[1] < 47 and p[0] < 40)] + [(p[0], p[1]) for p in ((9.6, 38), (9.6, 39), (5, 29.8), (5, 49.2))]
                for x, y in aday:
                    k = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
                    if k[0] < .6 or k[1] < .6 or k[2] > 89.4 or k[3] > 119.4 or carp(k, dolu) or m == r and carp(k, gz): continue
                    if (r not in IC or KLIPS(r)) and carp(k, [g for s, G in govde.items() if s != r for g in G]): continue
                    kondu = (x - ox, y - oy, boy, aci, k); break
                if kondu: break
            if kondu: break
        if not kondu: acik.append(r); continue
        f = FP[r]
        if m == r:
            t = f.Reference(); t.SetLayer(pn.F_SilkS); t.SetVisible(True); t.SetTextSize(pn.VECTOR2I(mm(kondu[2]), mm(kondu[2]))); t.SetTextThickness(mm(max(.12, kondu[2] * .15))); t.SetHorizJustify(pn.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pn.GR_TEXT_V_ALIGN_CENTER); t.SetMirrored(False); t.SetKeepUpright(False); t.SetTextAngleDegrees(kondu[3]); t.SetPosition(Z.V(kondu[0], kondu[1]))
        else: b.Add(yaz(b, m, *kondu[:4]))
        dolu.append(kondu[4])
    print('baskıda yeri olmayan ad (%d): %s' % (len(acik), ' '.join(acik) or 'yok'))
    # tarz.isle kart düzeyindeki baskıyı siler: yazılarımız onun ardından eklenir, ama imza onların yerini bilsin
    bizim = [d for d in b.GetDrawings() if d.GetLayer() == pn.F_SilkS]; kop = [(d.GetText(), d.GetPosition().x, d.GetPosition().y, d.GetTextSize().x, d.GetTextThickness(), d.GetTextAngleDegrees(), kt(d.GetBoundingBox())) for d in bizim]     # düz sayı: nesne silinince KiCad'in döndürdüğü başvurular bozuluyor
    eski = Z.engel
    def engel(b_, alt, delik=False):
        o = eski(b_, alt, delik)
        if not alt: [o.BooleanAdd(Z.kutu(pn.BOX2I(Z.V(*k[6][:2]), pn.VECTOR2I(mm(k[6][2] - k[6][0]), mm(k[6][3] - k[6][1]))), .3)) for k in kop]
        return o
    Z.engel = engel; Z.isle(b, PLAN); Z.engel = eski
    for m, px, py, s, k, a, _ in kop:
        t = pn.PCB_TEXT(b); t.SetText(m); t.SetLayer(pn.F_SilkS); t.SetTextSize(pn.VECTOR2I(s, s)); t.SetTextThickness(k); t.SetPosition(pn.VECTOR2I(px, py)); t.SetTextAngleDegrees(a); b.Add(t)


def cakisma(b):
    """Üst baskıda yazıya değen her şey: başka yazı, çizgi, ped. Boş olmalı (ana_kart.py durur)."""
    ad = lambda o: o.GetText() if hasattr(o, 'GetText') else o.GetClass(); T, D, kotu = [], [], []
    for o in [g for f in b.GetFootprints() for g in [f.Reference(), f.Value()] + list(f.GraphicalItems())] + list(b.GetDrawings()):
        if o.GetLayer() == pn.F_SilkS and (not hasattr(o, 'IsVisible') or o.IsVisible()): (T if hasattr(o, 'GetEffectiveTextShape') else D).append(o)
    sek = [(ad(o), o.GetEffectiveTextShape()) for o in T]; diger = [(o.GetClass(), o.GetEffectiveShape()) for o in D] + [(p.GetParentFootprint().GetReference() + '-' + p.GetNumber(), p.GetEffectiveShape(pn.F_Cu)) for f in b.GetFootprints() for p in f.Pads() if p.IsOnLayer(pn.F_Cu)]
    for i, (m, s) in enumerate(sek): kotu += ['%s × %s' % (m, n) for n, q in sek[i + 1:] + diger if s.Collide(q, 0)]
    return kotu


if __name__ == '__main__':                                                      # yalnız baskıyı yeniler: bakır, maske ve delik dosyada olduğu gibi kalır
    sys.path[:0] = [BU, os.path.join(BU, '..')]
    import ana_yerlestir as T, json
    yol = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BU, 'ana.kicad_pcb'); b = pn.LoadBoard(yol)
    for d in [d for d in b.GetDrawings() if d.GetLayer() in (pn.F_SilkS, pn.B_SilkS)]: b.Delete(d)
    with open(os.path.join(BU, 'yerles.json')) as f: isle(b, json.load(f)['yer'], T.geo)
    k = cakisma(b); assert not k, 'baskı çakışıyor: %s' % k
    pn.SaveBoard(yol, b)
