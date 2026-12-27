"""ana.kicad_pcb'deki gerçek bakırı (doldurulmuş alan, yol, pad, delik) ağ ağ JSON'a döker. KiCad'in Python'uyla: ana_dok.py cikti.json   (biçim: ../../kicad/bakir_dok.py)"""
import json, os, sys
import pcbnew as pn
b = pn.LoadBoard(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ana.kicad_pcb')); K = (pn.F_Cu, pn.In1_Cu, pn.In2_Cu, pn.B_Cu); o = {}
xy = lambda p: (round(p.x / 1e6 - 100, 3), round(p.y / 1e6 - 50, 3)); A = lambda n: o.setdefault(n, dict(alan=[], yol=[], delik=[], pad=[]))
for z in b.Zones():
    if z.GetIsRuleArea(): continue
    s = z.GetFilledPolysList(z.GetLayer()); nk = lambda h: [xy(h.CPoint(j)) for j in range(h.PointCount())]
    for i in range(s.OutlineCount()): A(z.GetNetname())['alan'].append([K.index(z.GetLayer()), nk(s.Outline(i)), [nk(s.Hole(i, h)) for h in range(s.HoleCount(i))]])
for t in b.GetTracks():
    if t.Type() == pn.PCB_VIA_T: A(t.GetNetname())['delik'].append([*xy(t.GetPosition()), t.GetDrillValue() / 1e6])
    else: A(t.GetNetname())['yol'].append([K.index(t.GetLayer()), *xy(t.GetStart()), *xy(t.GetEnd()), t.GetWidth() / 1e6])
for f in b.GetFootprints():
    for p in f.Pads():
        if not p.GetNumber(): continue
        k = p.GetBoundingBox(); A(p.GetNetname())['pad'].append([f.GetReference(), p.GetNumber(), [i for i, l in enumerate(K) if p.IsOnLayer(l)], *xy(k.GetPosition()), *xy(k.GetEnd()), p.GetDrillSizeX() / 1e6])
json.dump(o, open(sys.argv[1], 'w'))
