#!/usr/bin/env python3
"""yerles.json + yollar.json + ana_bakir.py + ana_devre → ana.kicad_pcb (90 × 120 mm, 4 kat: dış 1 oz, iç 0,5 oz). KiCad'in Python'uyla:  ana_kart.py pad.json"""
import json, math, os, sys
import pcbnew as pn
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [BU, os.path.join(BU, '..')]
import ana_devre as G
import ana_yerlestir as T
from ana_bakir import ALAN, DEGMEZ, DELIK, ELLE, ELLE_DELIK, ELLE_EN, KOSE45
mm = pn.FromMM; V = lambda x, y: pn.VECTOR2I(mm(x + 100), mm(y + 50))              # çizim sayfasında 100,50'den başlar
KAT = {'F': pn.F_Cu, '1': pn.In1_Cu, '2': pn.In2_Cu, 'B': pn.B_Cu}


def yasak(b, ps, katlar, ad, dolgu=True, yol=True):
    """KiCad kural alanı: yol ve delik yok; dolgu: bakır alan da yok; yol=False: yalnız bakır alan yok."""
    z = pn.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowTracks(yol); z.SetDoNotAllowVias(yol); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetDoNotAllowZoneFills(dolgu); l = pn.LSET(); [l.AddLayer(KAT[k]) for k in katlar]; z.SetLayerSet(l); z.SetZoneName(ad)
    o = z.Outline(); o.NewOutline(); [o.Append(V(x, y)) for x, y in ps]; b.Add(z)


def main():
    yol = os.path.join(BU, 'ana.kicad_pcb'); YR = json.load(open(os.path.join(BU, 'yerles.json')))['yer']; b = pn.NewBoard(yol); b.SetCopperLayerCount(4); ds = b.GetDesignSettings(); ds.SetBoardThickness(mm(1.6))
    ds.m_TrackMinWidth = mm(.2); ds.m_ViasMinSize = mm(.6); ds.m_MinThroughDrill = mm(.3); ds.m_MinClearance = mm(.2); ds.m_CopperEdgeClearance = mm(.3); ds.m_HoleClearance = mm(.25); ds.m_HoleToHoleMin = mm(.25); nc = ds.m_NetSettings.GetDefaultNetclass(); nc.SetClearance(mm(.2)); nc.SetTrackWidth(mm(.2)); nc.SetViaDiameter(mm(.6)); nc.SetViaDrill(mm(.3))
    kose = [(0, 0), (T.EN, 0), (T.EN, T.BOY), (0, T.BOY)]
    for (x0, y0), (x1, y1) in zip(kose, kose[1:] + kose[:1]):
        s = pn.PCB_SHAPE(b, pn.SHAPE_T_SEGMENT); s.SetLayer(pn.Edge_Cuts); s.SetWidth(mm(.1)); s.SetStart(V(x0, y0)); s.SetEnd(V(x1, y1)); b.Add(s)
    ag = {}; lib = os.path.join(BU, 'ana.pretty'); bagli = 0
    for n in sorted(G.aglar()): ag[n] = pn.NETINFO_ITEM(b, n); b.Add(ag[n])
    for ref, (x, y, a, alt) in YR.items():
        q = G.P[ref]; k = T.kilif(ref); f = pn.FootprintLoad(lib, k['ad']); f.SetFPID(pn.LIB_ID('ana', k['ad'])); f.SetReference(ref); f.SetValue(q['deger']); b.Add(f); f.SetPosition(V(x, y)); f.Value().SetVisible(False)
        if alt: f.Flip(V(x, y), pn.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(a + 180 if alt else a)
        if not G.takili(ref): f.SetDNP(True)
        ters = {k['es'].get(no, no): n for no, n in q['bacak'].items() if n != 'NC'}; gor = set()
        for p in f.Pads():
            n = ters.get(p.GetNumber()); gor.add(p.GetNumber())
            if n: p.SetNet(ag[n]); bagli += 1
        assert set(ters) <= gor, (ref, set(ters) - gor)
    for ad, k, L in (('H', 'MountingHole_3.2mm_M3', T.VIDA), ('PIM', 'Delik_8.0mm', [T.DELIK_8]), ('ITICI', 'Delik_5.6mm', T.DELIK_56)):
        for i, (x, y) in enumerate(L, 1):
            f = pn.FootprintLoad(lib, k); f.SetReference('%s%d' % (ad, i)); f.Reference().SetVisible(False); f.Value().SetVisible(False); b.Add(f); f.SetPosition(V(x, y))
    kutu = lambda u0, v0, u1, v1: [(u0, T.BOY - v1), (u1, T.BOY - v1), (u1, T.BOY - v0), (u0, T.BOY - v0)]
    yasak(b, kutu(*T.ANTEN), 'F12B', 'ANTEN: bakır yok')
    for i, q in enumerate(T.AYAK): yasak(b, kutu(*q), 'F', 'SÖKÜM KOLU AYAĞI %d: bakır yok' % i); yasak(b, kutu(*q), '12B', 'SÖKÜM KOLU AYAĞI %d: yol ve delik yok' % i, False)
    for i, (x, y) in enumerate(T.VIDA): yasak(b, [(x + 3.1 * math.cos(t * math.pi / 12), y + 3.1 * math.sin(t * math.pi / 12)) for t in range(24)], 'FB', 'VİDA %d' % (i + 1))
    PED = lambda r, no: [p for p in b.FindFootprintByReference(r).Pads() if p.GetNumber() == no.split('#')[0]][int((no + '#0').split('#')[1])]      # 'GND#2': aynı adlı bacakların üçüncüsü
    for k, r, no in DEGMEZ:
        q = PED(r, no).GetBoundingBox(); yasak(b, [(x / 1e6 - 100 + ex, y / 1e6 - 50 + ey) for x, y, ex, ey in ((q.GetLeft(), q.GetTop(), -.3, -.3), (q.GetRight(), q.GetTop(), .3, -.3), (q.GetRight(), q.GetBottom(), .3, .3), (q.GetLeft(), q.GetBottom(), -.3, .3))], k, '%s-%s GND: iç kattan' % (r, no), True, False)
    for r, no in KOSE45: PED(r, no).SetThermalSpokeAngle(pn.EDA_ANGLE(45., pn.DEGREES_T))
    YOL = json.load(open(os.path.join(BU, 'yollar.json'))); sira = 'F12B'
    def iz(n, l, x0, y0, x1, y1, g): t = pn.PCB_TRACK(b); t.SetLayer(KAT[sira[l]]); t.SetWidth(mm(g)); t.SetStart(V(x0, y0)); t.SetEnd(V(x1, y1)); t.SetNet(ag[n]); b.Add(t)
    for q in YOL['yol']: iz(*q)
    for n, L in ELLE.items():
        for kat, ps in L:
            for p, q in zip(ps, ps[1:]): iz(n, sira.index(kat), *p, *q, ELLE_EN)
    for n, x, y in YOL['delik'] + [list(q) for q in ELLE_DELIK + DELIK]:
        v = pn.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(ag[n]); b.Add(v)
    for n, kat, p, onc, _ in ALAN:
        for c in kat:
            z = pn.ZONE(b); z.SetLayer(KAT[c]); z.SetNet(ag[n]); z.SetAssignedPriority(onc); z.SetLocalClearance(mm(.25)); z.SetMinThickness(mm(.25)); z.SetZoneName('%s %s' % (n, c))
            # GND, V3_ANA ve VBAT düzlemi delikli bacağa ısı köprüsüyle bağlanır (elle lehim); dar güç alanları dolu bağlanır
            z.SetPadConnection(pn.ZONE_CONNECTION_THERMAL if n in ('GND', 'V3_ANA') else pn.ZONE_CONNECTION_FULL); z.SetThermalReliefGap(mm(.25)); z.SetThermalReliefSpokeWidth(mm(.6 if c in '12' else .5)); z.SetIslandRemovalMode(pn.ISLAND_REMOVAL_MODE_ALWAYS)
            o = z.Outline(); o.NewOutline(); [o.Append(V(x, y)) for x, y in p]; b.Add(z)
    import ana_tarz; ana_tarz.isle(b, YR, T.geo)
    pn.SaveBoard(yol, b); s = open(yol).read(); k = ['(stackup (layer "F.SilkS" (type "Top Silk Screen") (color "White")) (layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.01))']                     # sıradan 4 kat 1,6 mm dizilim: dış 35 µm, iç 17,5 µm; ara kalınlıklar (T)
    for ad, kal, tur in (('F.Cu', .035, 'copper'), ('dielectric 1', .21, 'prepreg'), ('In1.Cu', .0175, 'copper'), ('dielectric 2', 1.065, 'core'), ('In2.Cu', .0175, 'copper'), ('dielectric 3', .21, 'prepreg'), ('B.Cu', .035, 'copper')):
        k.append('(layer "%s" (type "%s") (thickness %s)%s)' % (ad, tur, kal, '' if tur == 'copper' else ' (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02)'))
    k.append('(layer "B.Mask" (type "Bottom Solder Mask") (color "Black") (thickness 0.01)) (layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))')
    assert s.count('(setup') == 1 and '(stackup' not in s
    with open(yol, 'w') as f: f.write(s.replace('(setup', '(setup ' + ' '.join(k) + ')', 1))
    b = pn.LoadBoard(yol); b.BuildConnectivity(); pn.ZONE_FILLER(b).Fill(b.Zones()); pn.SaveBoard(yol, b); print('%d kılıf, %d pad ağa bağlı' % (len(YR), bagli))
    for m in {q.split(' × ')[0] for q in ana_tarz.cakisma(b)}:                          # küçük parçanın adı çizgiye değiyorsa baskıdan kalkar (yeri dosyada); fiş ve sigorta yazısı kalkmaz, kart durur
        f = b.FindFootprintByReference(m) if m[0] in 'CR' else None
        if f: f.Reference().SetVisible(False); print('baskıdan kalkan ad:', m)
    pn.SaveBoard(yol, b)
    k = ana_tarz.cakisma(b); assert not k, 'baskı çakışıyor: %s' % k
    b2 = pn.LoadBoard(yol)                                                        # geri okuma: ana_sina.py ve test bununla karşılaştırır
    with open(sys.argv[1], 'w') as f: json.dump({f.GetReference(): [(p.GetNumber(), p.GetNetname(), round(p.GetPosition().x / 1e6 - 100, 3), round(p.GetPosition().y / 1e6 - 50, 3)) for p in f.Pads()] for f in b2.GetFootprints()}, f)


main()
