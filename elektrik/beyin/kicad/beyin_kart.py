#!/usr/bin/env python3
"""yerles + yollar + beyin_bakir + beyin_devre → beyin.kicad_pcb (65 × 71 mm, 4 kat, fan deliği Ø 25). KiCad'in Python'uyla:  beyin_kart.py pad.json
Aslı ../../bolge/kicad/bolge_kart.py; farkı: fan deliği, tek kart."""
import json, math, os, sys
import pcbnew as pn
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BU)
import beyin_bakir
import beyin_yer
K, T = beyin_bakir.K, beyin_yer.T
mm = pn.FromMM; V = lambda x, y: pn.VECTOR2I(mm(x + 100), mm(y + 50))              # çizim sayfasında 100,50'den başlar
KAT = {'F': pn.F_Cu, '1': pn.In1_Cu, '2': pn.In2_Cu, 'B': pn.B_Cu}


def yasak(b, ps, katlar, ad, dolgu=True, yol=True):
    z = pn.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowTracks(yol); z.SetDoNotAllowVias(yol); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetDoNotAllowZoneFills(dolgu); l = pn.LSET(); [l.AddLayer(KAT[k]) for k in katlar]; z.SetLayerSet(l); z.SetZoneName(ad)
    o = z.Outline(); o.NewOutline(); [o.Append(V(x, y)) for x, y in ps]; b.Add(z)


def main(cikti):
    z_ = 'B'; s = T.kart(z_); yol = os.path.join(BU, s.dosya + '.kicad_pcb'); YR = json.load(open(os.path.join(BU, s.dosya + '_yerles.json')))['yer']; b = pn.NewBoard(yol); b.SetCopperLayerCount(4); ds = b.GetDesignSettings(); ds.SetBoardThickness(mm(1.6))
    ds.m_TrackMinWidth = mm(.2); ds.m_ViasMinSize = mm(.6); ds.m_MinThroughDrill = mm(.3); ds.m_MinClearance = mm(.2); ds.m_CopperEdgeClearance = mm(.3); ds.m_HoleClearance = mm(.25); ds.m_HoleToHoleMin = mm(.25); nc = ds.m_NetSettings.GetDefaultNetclass(); nc.SetClearance(mm(.2)); nc.SetTrackWidth(mm(.2)); nc.SetViaDiameter(mm(.6)); nc.SetViaDrill(mm(.3))
    kose = s.dis()
    for (x0, y0), (x1, y1) in zip(kose, kose[1:] + kose[:1]):
        q = pn.PCB_SHAPE(b, pn.SHAPE_T_SEGMENT); q.SetLayer(pn.Edge_Cuts); q.SetWidth(mm(.1)); q.SetStart(V(x0, y0)); q.SetEnd(V(x1, y1)); b.Add(q)
    q = pn.PCB_SHAPE(b, pn.SHAPE_T_CIRCLE); q.SetLayer(pn.Edge_Cuts); q.SetWidth(mm(.1)); q.SetCenter(V(*s.fan[:2])); q.SetEnd(V(s.fan[0] + s.fan[2], s.fan[1])); b.Add(q)      # fan deliği
    ag = {}; lib = os.path.join(BU, 'beyin.pretty'); bagli = 0
    for n in sorted({a for q in s.P.values() for a in q['bacak'].values() if a != 'NC'}): ag[n] = pn.NETINFO_ITEM(b, n); b.Add(ag[n])
    dolu = set(K.DOLU.get(z_, ()))
    for ref, (x, y, a, alt) in YR.items():
        q = s.P[ref]; k = T.KL[s.kl(ref)]; f = pn.FootprintLoad(lib, k['ad']); f.SetFPID(pn.LIB_ID('beyin', k['ad'])); f.SetReference(ref); f.SetValue(q['deger']); b.Add(f); f.SetPosition(V(x, y)); f.Value().SetVisible(False)
        if alt: f.Flip(V(x, y), pn.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(a + 180 if alt else a)
        if q['dnp']: f.SetDNP(True)
        ters = {k['es'].get(no, no): n for no, n in q['bacak'].items() if n != 'NC'}; gor = set()
        for p in f.Pads():
            n = ters.get(p.GetNumber()); gor.add(p.GetNumber())
            if n: p.SetNet(ag[n]); bagli += 1
            if n == 'GND' and ((ref, '*') in dolu or (ref, p.GetNumber()) in dolu): p.SetLocalZoneConnection(pn.ZONE_CONNECTION_FULL)
        assert set(ters) <= gor, (ref, set(ters) - gor)
    for i, (x, y) in enumerate(s.VIDA, 1):
        f = pn.FootprintLoad(lib, 'MountingHole_2.7mm_M2.5'); f.SetFPID(pn.LIB_ID('beyin', 'MountingHole_2.7mm_M2.5')); f.SetReference('H%d' % i); f.Reference().SetVisible(False); f.Value().SetVisible(False); b.Add(f); f.SetPosition(V(x, y))
        yasak(b, [(x + 2.6 * math.cos(t * math.pi / 12), y + 2.6 * math.sin(t * math.pi / 12)) for t in range(24)], 'FB', 'VİDA %d' % i)
    yasak(b, K.d(*s.ANTEN), 'F12B', 'ANTEN: bakır yok')
    PED = lambda r, no: next(p for p in b.FindFootprintByReference(r).Pads() if p.GetNumber() == no)
    for k, r, no in K.DEGMEZ[z_]:
        q = PED(r, no).GetBoundingBox(); yasak(b, [(x / 1e6 - 100 + ex, y / 1e6 - 50 + ey) for x, y, ex, ey in ((q.GetLeft(), q.GetTop(), -.3, -.3), (q.GetRight(), q.GetTop(), .3, -.3), (q.GetRight(), q.GetBottom(), .3, .3), (q.GetLeft(), q.GetBottom(), -.3, .3))], k, '%s-%s GND: iç kattan' % (r, no), True, False)
    YOL = json.load(open(os.path.join(BU, s.dosya + '_yollar.json'))); sira = 'F12B'
    def iz(n, l, x0, y0, x1, y1, g): t = pn.PCB_TRACK(b); t.SetLayer(KAT[sira[l]]); t.SetWidth(mm(g)); t.SetStart(V(x0, y0)); t.SetEnd(V(x1, y1)); t.SetNet(ag[n]); b.Add(t)
    for q in YOL['yol']: iz(*q)
    for n, L in K.ELLE.get(z_, {}).items():
        for kat, ps, en in L: [iz(n, sira.index(kat), *p, *q, en) for p, q in zip(ps, ps[1:])]
    for n, x, y in YOL['delik'] + [list(q) for q in K.dikis(z_)]:
        v = pn.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(ag[n]); b.Add(v)
    for n, kat, p, onc, _ in K.ALAN[z_]:
        for c in kat:
            z = pn.ZONE(b); z.SetLayer(KAT[c]); z.SetNet(ag[n]); z.SetAssignedPriority(onc); z.SetLocalClearance(mm(.25)); z.SetMinThickness(mm(.25)); z.SetZoneName('%s %s' % (n, c))
            # GND ve V3 ısı köprüsüyle; güç alanlarında yalnız delikli bacaklar köprülü (elle lehim), yüzey pedleri dolu bağlanır
            z.SetPadConnection(pn.ZONE_CONNECTION_THERMAL if n[:2] in ('GN', 'V3') else pn.ZONE_CONNECTION_THT_THERMAL); z.SetThermalReliefGap(mm(.25)); z.SetThermalReliefSpokeWidth(mm(.5 if n == 'GND' and c in 'FB' else .8)); z.SetIslandRemovalMode(pn.ISLAND_REMOVAL_MODE_ALWAYS)
            o = z.Outline(); o.NewOutline(); [o.Append(V(x, y)) for x, y in p]; b.Add(z)
    import beyin_tarz; beyin_tarz.isle(b, s, YR)
    pn.SaveBoard(yol, b); t = open(yol).read(); k = ['(stackup (layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.01))']; dis, ic = K.OZ[z_]; pr = .21 if dis < .05 else .18; ort = 1.6 - 2 * (dis + ic + pr)        # sıradan 4 kat 1,6 mm dizilim; ara kalınlıklar (T)
    for ad, kal, tur in (('F.Cu', dis, 'copper'), ('dielectric 1', pr, 'prepreg'), ('In1.Cu', ic, 'copper'), ('dielectric 2', round(ort, 4), 'core'), ('In2.Cu', ic, 'copper'), ('dielectric 3', pr, 'prepreg'), ('B.Cu', dis, 'copper')):
        k.append('(layer "%s" (type "%s") (thickness %s)%s)' % (ad, tur, kal, '' if tur == 'copper' else ' (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02)'))
    k.append('(layer "B.Mask" (type "Bottom Solder Mask") (color "Black") (thickness 0.01))')
    assert t.count('(setup') == 1 and '(stackup' not in t
    with open(yol, 'w') as f: f.write(t.replace('(setup', '(setup ' + ' '.join(k) + ')', 1))
    b = pn.LoadBoard(yol); b.BuildConnectivity(); pn.ZONE_FILLER(b).Fill(b.Zones()); pn.SaveBoard(yol, b); print('%d kılıf, %d pad ağa bağlı' % (len(YR), bagli))
    b2 = pn.LoadBoard(yol)                                                        # geri okuma: beyin_hepsi.sina ve test bununla karşılaştırır
    with open(cikti, 'w') as f: json.dump({f.GetReference(): [(p.GetNumber(), p.GetNetname(), round(p.GetPosition().x / 1e6 - 100, 3), round(p.GetPosition().y / 1e6 - 50, 3)) for p in f.Pads()] for f in b2.GetFootprints()}, f)


if __name__ == '__main__': main(sys.argv[1])
