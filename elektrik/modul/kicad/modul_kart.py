#!/usr/bin/env python3
"""yerles + yollar + modul_bakir + modul_devre → <kart>.kicad_pcb (2 kat, siyah maske). KiCad'in Python'uyla:  modul_kart.py KART pad.json      Aslı ../../serit/kicad/serit_kart.py"""
import json, math, os, sys
import pcbnew as pn
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BU)
import modul_bakir as K
import modul_yer as Y
T = Y.T; mm = pn.FromMM; V = lambda x, y: pn.VECTOR2I(mm(x + 100), mm(y + 50)); KAT = {'F': pn.F_Cu, '1': pn.In1_Cu, '2': pn.In2_Cu, 'B': pn.B_Cu}; OZ = .035
VIDA = {'M2': ('MountingHole_2.2mm_M2', 2.0), 'M2,5': ('MountingHole_2.7mm_M2.5', 2.25)}


def yasak(b, ps, ad):
    z = pn.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetDoNotAllowZoneFills(True); l = pn.LSET(); [l.AddLayer(q) for k, q in KAT.items() if k in 'FB' or b.GetCopperLayerCount() == 4]; z.SetLayerSet(l); z.SetZoneName(ad)
    o = z.Outline(); o.NewOutline(); [o.Append(V(x, y)) for x, y in ps]; b.Add(z)


def main(ad_, cikti):
    s = Y.kart(ad_); yol = os.path.join(BU, s.dosya + '.kicad_pcb'); YR = json.load(open(os.path.join(BU, s.dosya + '_yerles.json')))['yer']; b = pn.NewBoard(yol); b.SetCopperLayerCount(s.KATLAR); ds = b.GetDesignSettings(); ds.SetBoardThickness(mm(s.G.kal)); yo, ar, vi, ma = s.KURAL
    ds.m_TrackMinWidth = mm(yo); ds.m_ViasMinSize = mm(vi); ds.m_MinThroughDrill = mm(ma); ds.m_MinClearance = mm(ar); ds.m_CopperEdgeClearance = mm(.3); ds.m_HoleClearance = mm(.25); ds.m_HoleToHoleMin = mm(.25); nc = ds.m_NetSettings.GetDefaultNetclass(); nc.SetClearance(mm(ar)); nc.SetTrackWidth(mm(yo)); nc.SetViaDiameter(mm(vi)); nc.SetViaDrill(mm(ma))
    kose = s.dis()
    if ad_ == 'PARK': q = pn.PCB_SHAPE(b, pn.SHAPE_T_CIRCLE); q.SetLayer(pn.Edge_Cuts); q.SetWidth(mm(.1)); q.SetCenter(V(7.5, 7.5)); q.SetEnd(V(15, 7.5)); b.Add(q)
    else:
        for p0, p1 in zip(kose, kose[1:] + kose[:1]): q = pn.PCB_SHAPE(b, pn.SHAPE_T_SEGMENT); q.SetLayer(pn.Edge_Cuts); q.SetWidth(mm(.1)); q.SetStart(V(*p0)); q.SetEnd(V(*p1)); b.Add(q)
    ag = {}; lib = os.path.join(BU, 'modul.pretty'); bagli = 0
    for n in sorted({a for q in s.P.values() for a in q['bacak'].values() if a != 'NC'}): ag[n] = pn.NETINFO_ITEM(b, n); b.Add(ag[n])
    for ref, (x, y, a, alt) in YR.items():
        q = s.P[ref]; k = T.KL[s.kl(ref)]; f = pn.FootprintLoad(lib, k['ad']); f.SetFPID(pn.LIB_ID('modul', k['ad'])); f.SetReference(ref); f.SetValue(q['deger']); b.Add(f); f.SetPosition(V(x, y)); f.Value().SetVisible(False)
        if alt: f.Flip(V(x, y), pn.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(a + 180 if alt else a)
        if q['dnp']: f.SetDNP(True)
        ters = {k['es'].get(no, no): n for no, n in q['bacak'].items() if n != 'NC'}; gor = set()
        for p in f.Pads():
            n = ters.get(p.GetNumber()); gor.add(p.GetNumber())
            if n: p.SetNet(ag[n]); bagli += 1
            if n == 'GND' and ((s.kl(ref), p.GetNumber()) in (('WQFN-20', '21'), ('WSON-6 2x2', '7'), ('ped guc', '2'), ('Minicast', '2'), ('NF 2x4 yatık', '2'), ('NF 2x4 yatık', '6'), ('SO-8EP', '7'), ('SO-8EP', '9')) or (ad_, ref, n) == ('PARK', 'C10', 'GND')): p.SetLocalZoneConnection(pn.ZONE_CONNECTION_FULL)
        assert set(ters) <= gor, (ref, set(ters) - gor)
    fp, r = VIDA[s.DELIK]
    for i, (x, y) in enumerate(s.VIDA, 1):
        f = pn.FootprintLoad(lib, fp); f.SetFPID(pn.LIB_ID('modul', fp)); f.SetReference('H%d' % i); f.Reference().SetVisible(False); f.Value().SetVisible(False); b.Add(f); f.SetPosition(V(x, y)); yasak(b, [(x + r * math.cos(t * math.pi / 12), y + r * math.sin(t * math.pi / 12)) for t in range(24)], 'VİDA %d' % i)
    YOL = json.load(open(os.path.join(BU, s.dosya + '_yollar.json')))
    for n, l, x0, y0, x1, y1, g in YOL['yol']: assert l in (0, 3) or s.KATLAR == 4 and l == 2, 'iç katta yol'; t = pn.PCB_TRACK(b); t.SetLayer(KAT['F12B'[l]]); t.SetWidth(mm(g)); t.SetStart(V(x0, y0)); t.SetEnd(V(x1, y1)); t.SetNet(ag[n]); b.Add(t)
    for n, Q in K.ELLE.get(ad_, {}).items():
        for kat, ps, g in Q:
            for p0, p1 in zip(ps, ps[1:]): t = pn.PCB_TRACK(b); t.SetLayer(KAT[kat]); t.SetWidth(mm(g)); t.SetStart(V(*p0)); t.SetEnd(V(*p1)); t.SetNet(ag[n]); b.Add(t)
    for n, x, y in YOL['delik'] + [list(q) for q in K.dikis(ad_)]: v = pn.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(mm(vi)); v.SetDrill(mm(ma)); v.SetNet(ag[n]); b.Add(v)
    for n, kat, p, onc, _ in K.ALAN[ad_]:
        z = pn.ZONE(b); z.SetLayer(KAT[kat]); z.SetNet(ag[n]); z.SetAssignedPriority(onc); z.SetLocalClearance(mm(.2 if ad_ == 'PARK' else .25)); z.SetMinThickness(mm(.2 if ad_ == 'PARK' else .25)); z.SetZoneName('%s %s' % (n, kat)); z.SetPadConnection(pn.ZONE_CONNECTION_THERMAL if n == 'GND' else pn.ZONE_CONNECTION_FULL)
        z.SetThermalReliefGap(mm(.25)); z.SetThermalReliefSpokeWidth(mm(.4)); z.SetIslandRemovalMode(pn.ISLAND_REMOVAL_MODE_ALWAYS); o = z.Outline(); o.NewOutline(); [o.Append(V(x, y)) for x, y in p]; b.Add(z)
    import modul_tarz; modul_tarz.isle(b, s, YR)
    pn.SaveBoard(yol, b); t = open(yol).read(); k = ['(stackup (layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.01))']
    IC = (('In1.Cu', .0152, 'copper'), ('dielectric 2', round(s.G.kal - 2 * OZ - .0304 - .42, 4), 'core'), ('In2.Cu', .0152, 'copper'), ('dielectric 3', .21, 'prepreg'))
    for ad, kal, tur in (('F.Cu', OZ, 'copper'), *((('dielectric 1', .21, 'prepreg'), *IC) if s.KATLAR == 4 else (('dielectric 1', round(s.G.kal - 2 * OZ, 4), 'core'),)), ('B.Cu', OZ, 'copper')): k.append('(layer "%s" (type "%s") (thickness %s)%s)' % (ad, tur, kal, '' if tur == 'copper' else ' (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02)'))
    k.append('(layer "B.Mask" (type "Bottom Solder Mask") (color "Black") (thickness 0.01))'); assert t.count('(setup') == 1 and '(stackup' not in t
    with open(yol, 'w') as f: f.write(t.replace('(setup', '(setup ' + ' '.join(k) + ')', 1))
    b = pn.LoadBoard(yol); b.BuildConnectivity(); pn.ZONE_FILLER(b).Fill(b.Zones()); pn.SaveBoard(yol, b); print('%s: %d kılıf, %d pad ağa bağlı' % (ad_, len(YR), bagli)); b2 = pn.LoadBoard(yol)
    with open(cikti, 'w') as f: json.dump({f.GetReference(): [(p.GetNumber(), p.GetNetname(), round(p.GetPosition().x / 1e6 - 100, 3), round(p.GetPosition().y / 1e6 - 50, 3)) for p in f.Pads()] for f in b2.GetFootprints()}, f)


if __name__ == '__main__': main(*sys.argv[1:3])
