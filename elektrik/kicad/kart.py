#!/usr/bin/env python3
"""yerles.json + yollar.json + bakir.py + guc_devre → guc.kicad_pcb (60 × 99 mm, 4 kat, hepsi 2 oz). KiCad'in Python'uyla çalışır."""
import json, os, sys
import pcbnew as pn
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [BU]
import guc_devre as G
from bakir import ALAN, DELIK
mm = pn.FromMM; V = lambda x, y: pn.VECTOR2I(mm(x + 100), mm(y + 50))              # çizim sayfasında 100,50'den başlar
KL = json.load(open(os.path.join(BU, 'kilif.json'))); YR = json.load(open(os.path.join(BU, 'yerles.json')))['yer']
VIDA = [(4, 95), (57.1, 84.7), (40.5, 26), (55, 26), (19, 45), (44, 50)]              # yerlesim.VIDA, KiCad ekseninde


def kilif(ref):
    q = G.P[ref]; k = q['kilif']
    if k == 'NetTie': k = ref
    if k == 'XT60PW': k += '-M' if ref == 'J_BAT' else '-F'
    if k in ('0603', '0805'): k = ('R' if ref[0] == 'R' else 'C') + k
    return KL[k]


def main():
    yol = os.path.join(BU, 'guc.kicad_pcb'); b = pn.NewBoard(yol); b.SetCopperLayerCount(4); ds = b.GetDesignSettings(); ds.SetBoardThickness(mm(1.6))
    ds.m_TrackMinWidth = mm(.2); ds.m_ViasMinSize = mm(.5); ds.m_MinThroughDrill = mm(.25); ds.m_MinClearance = mm(.2); ds.m_CopperEdgeClearance = mm(.3); ds.m_MinResolvedSpokes = 1; nc = ds.m_NetSettings.GetDefaultNetclass(); nc.SetClearance(mm(.2)); nc.SetTrackWidth(mm(.2)); nc.SetViaDiameter(mm(.6)); nc.SetViaDrill(mm(.3))
    for (x0, y0), (x1, y1) in zip([(0, 0), (60, 0), (60, 99), (0, 99)], [(60, 0), (60, 99), (0, 99), (0, 0)]):
        s = pn.PCB_SHAPE(b, pn.SHAPE_T_SEGMENT); s.SetLayer(pn.Edge_Cuts); s.SetWidth(mm(.1)); s.SetStart(V(x0, y0)); s.SetEnd(V(x1, y1)); b.Add(s)
    ag = {}
    for n in sorted(G.aglar()):
        ag[n] = pn.NETINFO_ITEM(b, n); b.Add(ag[n])
    lib = os.path.join(BU, 'guc.pretty'); bagli = 0
    for ref, (x, y, a, alt) in YR.items():
        q = G.P[ref]; k = kilif(ref); f = pn.FootprintLoad(lib, k['ad']); f.SetFPID(pn.LIB_ID('guc', k['ad'])); f.SetReference(ref); f.SetValue(q['deger']); b.Add(f); f.SetPosition(V(x, y))
        if alt: f.Flip(V(x, y), pn.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(a + 180 if alt else a); f.Reference().SetVisible(q['kilif'] not in ('0603', '0805', 'TestPad')); f.Reference().SetTextSize(pn.VECTOR2I(mm(.8), mm(.8))); f.Reference().SetTextThickness(mm(.12)); f.Value().SetVisible(False)
        ters = {}
        for no, n in q['bacak'].items():
            p = k['es'].get(no, no); assert ters.get(p, n) == n, (ref, no, n, ters[p]); ters[p] = n
        gor = set()
        for p in f.Pads():
            n = ters.get(p.GetNumber()); gor.add(p.GetNumber())
            if n and n != 'NC': p.SetNet(ag[n]); bagli += 1
        assert set(ters) <= gor, (ref, set(ters) - gor)
    for i, (x, y) in enumerate(VIDA, 1):
        f = pn.FootprintLoad(lib, 'MountingHole_3.2mm_M3'); f.SetReference('H%d' % i); f.Reference().SetVisible(False); f.Value().SetVisible(False); b.Add(f); f.SetPosition(V(x, y))
    KAT = {'F': pn.F_Cu, '1': pn.In1_Cu, '2': pn.In2_Cu, 'B': pn.B_Cu}; YOL = json.load(open(os.path.join(BU, 'yollar.json')))
    for n, l, x0, y0, x1, y1, g in YOL['yol']:
        t = pn.PCB_TRACK(b); t.SetLayer(KAT['F12B'[l]]); t.SetWidth(mm(g)); t.SetStart(V(x0, y0)); t.SetEnd(V(x1, y1)); t.SetNet(ag[n]); b.Add(t)
    for n, x, y in YOL['delik'] + [list(q) for q in DELIK]:
        v = pn.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(ag[n]); b.Add(v)
    for n, kat, p, onc, _ in ALAN:
        for c in kat:
            z = pn.ZONE(b); z.SetLayer(KAT[c]); z.SetNet(ag[n]); z.SetAssignedPriority(onc); z.SetLocalClearance(mm(.25)); z.SetMinThickness(mm(.25)); z.SetZoneName('%s %s' % (n, c))
            z.SetPadConnection(pn.ZONE_CONNECTION_THERMAL if n == 'GND' else pn.ZONE_CONNECTION_FULL); z.SetThermalReliefGap(mm(.25)); z.SetThermalReliefSpokeWidth(mm(.8 if c in '12' else .4)); z.SetIslandRemovalMode(pn.ISLAND_REMOVAL_MODE_ALWAYS)
            o = z.Outline(); o.NewOutline(); [o.Append(V(x, y)) for x, y in p]; b.Add(z)
    import tarz; tarz.isle(b, tarz.GUC)                                                                    # Zifyr çizgisi: yalnız baskı katmanı
    pn.SaveBoard(yol, b); s = open(yol).read(); k = ['(stackup (layer "F.SilkS" (type "Top Silk Screen") (color "White")) (layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.01))']                     # bakır kalınlığı: 4 × 70 µm (2 oz), dizilim 1,6 mm
    for ad, kal, tur in (('F.Cu', .07, 'copper'), ('dielectric 1', .2, 'prepreg'), ('In1.Cu', .07, 'copper'), ('dielectric 2', .9, 'core'), ('In2.Cu', .07, 'copper'), ('dielectric 3', .2, 'prepreg'), ('B.Cu', .07, 'copper')):
        k.append('(layer "%s" (type "%s") (thickness %s)%s)' % (ad, tur, kal, '' if tur == 'copper' else ' (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02)'))
    k.append('(layer "B.Mask" (type "Bottom Solder Mask") (color "Black") (thickness 0.01)) (layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))')
    assert s.count('(setup') == 1 and '(stackup' not in s; open(yol, 'w').write(s.replace('(setup', '(setup ' + ' '.join(k) + ')', 1)); b = pn.LoadBoard(yol); b.BuildConnectivity(); pn.ZONE_FILLER(b).Fill(b.Zones()); pn.SaveBoard(yol, b); print('%d kılıf, %d pad ağa bağlı' % (len(YR), bagli))
    # geri okuma: pad pad konum, yerlestir.py'nin hesabıyla aynı mı? (ayna / dönüş hatasını yakalar)
    b2 = pn.LoadBoard(yol); json.dump({f.GetReference(): [(p.GetNumber(), p.GetNetname(), round(p.GetPosition().x / 1e6 - 100, 3), round(p.GetPosition().y / 1e6 - 50, 3)) for p in f.Pads()] for f in b2.GetFootprints()}, open(sys.argv[1], 'w'))


main()
