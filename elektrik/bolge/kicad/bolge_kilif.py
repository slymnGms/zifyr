#!/usr/bin/env python3
"""ZONE_F ve ZONE_R kılıfları: KiCad kütüphanesinden, GÜÇ KARTI'ndan (RPH yongası) alınanlar ve burada çizilen ESP32-S3-MINI-1 → bolge.pretty, ölçüler kilif.json.
KiCad'in kendi Python'uyla çalışır:  $KICAD/Frameworks/Python.framework/Versions/Current/bin/python3 bolge_kilif.py $KICAD/SharedSupport/footprints"""
import json, os, sys
import pcbnew as pn
BU = os.path.dirname(os.path.abspath(__file__)); LIB = os.path.join(BU, 'bolge.pretty'); mm = pn.FromMM
GUC = os.path.join(BU, '..', '..', 'kicad', 'guc.pretty')                    # LM62460 = LM61480 = LM61495: aynı RPH0016 (TI SNVSBZ4A s. 59, 62)
NF, MF, JST = 'Molex_Nano-Fit_', 'Molex_Micro-Fit_3.0_', 'JST_'
# kılıf adı -> (kütüphane, ad, ped eşleme)
KUT = {
    'R0603': ('Resistor_SMD', 'R_0603_1608Metric'), 'C0603': ('Capacitor_SMD', 'C_0603_1608Metric'), 'C0805': ('Capacitor_SMD', 'C_0805_2012Metric'), 'R1206': ('Resistor_SMD', 'R_1206_3216Metric'), '1210': ('Capacitor_SMD', 'C_1210_3225Metric'),
    'LED0603': ('LED_SMD', 'LED_0603_1608Metric', {'1': '2', '2': '1'}),      # DİKKAT: KiCad'in LED kılıfında ped 1 KATOT, bizim devrede 1 = anot
    '1812': ('Fuse', 'Fuse_1812_4532Metric'), '2410': ('Fuse', 'Fuse_Littelfuse-NANO2-451_453'), 'SMB': ('Diode_SMD', 'D_SMB'), 'SOT-23': ('Package_TO_SOT_SMD', 'SOT-23'), 'SOIC-8': ('Package_SO', 'SOIC-8_3.9x4.9mm_P1.27mm'), 'TSSOP-14': ('Package_SO', 'TSSOP-14_4.4x5mm_P0.65mm'),
    'WSON-8 2x2': ('Package_SON', 'Texas_DSG0008A_WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm'), 'XAL7070': ('Inductor_SMD', 'L_Coilcraft_XAL7070-XXX'), '4x4 bobin': ('Inductor_SMD', 'L_Coilcraft_XxL4020'), 'D6,3 SMD': ('Capacitor_SMD', 'CP_Elec_6.3x7.7'), 'D8 SMD': ('Capacitor_SMD', 'CP_Elec_8x10'), 'D10 SMD': ('Capacitor_SMD', 'CP_Elec_10x10'),
    'VQFN-HR-16': (GUC, 'VQFN-HR-16_RPH'),
    '43045-0812': ('Connector_Molex', MF + '43045-0812_2x04_P3.00mm_Vertical'), '43045-0800': ('Connector_Molex', MF + '43045-0800_2x04_P3.00mm_Horizontal'), 'NF 1x5': ('Connector_Molex', NF + '105309-xx05_1x05_P2.50mm_Vertical'), 'NF 2x4 L': ('Connector_Molex', NF + '105310-xx08_2x04_P2.50mm_Vertical'),
    'NF 1x5 yatık': ('Connector_Molex', NF + '105313-xx05_1x05_P2.50mm_Horizontal'), 'NF 2x3 L yatık': ('Connector_Molex', NF + '105314-xx06_2x03_P2.50mm_Horizontal'), 'NF 2x3 R yatık': ('Connector_Molex', NF + '105314-xx06_2x03_P2.50mm_Horizontal'),
    'B3B-XH-A': ('Connector_JST', JST + 'XH_B3B-XH-A_1x03_P2.50mm_Vertical'), 'B4B-XH-A': ('Connector_JST', JST + 'XH_B4B-XH-A_1x04_P2.50mm_Vertical'), 'S3B-XH-A': ('Connector_JST', JST + 'XH_S3B-XH-A_1x03_P2.50mm_Horizontal'), 'S4B-XH-A': ('Connector_JST', JST + 'XH_S4B-XH-A_1x04_P2.50mm_Horizontal'), 'SSW 2x6': ('Connector_PinSocket_2.54mm', 'PinSocket_2x06_P2.54mm_Vertical'),
    'B2B-PH-K-S': ('Connector_JST', JST + 'PH_B2B-PH-K_1x02_P2.00mm_Vertical'), 'B3B-PH-K-S': ('Connector_JST', JST + 'PH_B3B-PH-K_1x03_P2.00mm_Vertical'), 'B4B-PH-K-S': ('Connector_JST', JST + 'PH_B4B-PH-K_1x04_P2.00mm_Vertical'), 'B6B-PH-K-S': ('Connector_JST', JST + 'PH_B6B-PH-K_1x06_P2.00mm_Vertical'),
    'servo 1x3': ('Connector_PinHeader_2.54mm', 'PinHeader_1x03_P2.54mm_Vertical')}
FIS = {k for k, v in KUT.items() if v[0].startswith('Connector')}            # kütüphanede çevre payı 0,5 mm; burada gövde ve ped + 0,25


def fp(ad): f = pn.FOOTPRINT(None); f.SetFPID(pn.LIB_ID('bolge', ad)); f.SetReference('REF**'); f.SetValue(ad); return f


def pad(f, no, x, y, w, h, delik=0, sekil=None):
    p = pn.PAD(f); p.SetNumber(no); p.SetPosition(pn.VECTOR2I(mm(x), mm(y))); p.SetSize(pn.VECTOR2I(mm(w), mm(h)))
    if delik: p.SetAttribute(pn.PAD_ATTRIB_PTH); p.SetDrillSize(pn.VECTOR2I(mm(delik), mm(delik))); p.SetLayerSet(p.PTHMask()); p.SetShape(sekil or pn.PAD_SHAPE_CIRCLE)
    else: p.SetAttribute(pn.PAD_ATTRIB_SMD); p.SetLayerSet(p.SMDMask()); p.SetShape(sekil or pn.PAD_SHAPE_RECT)
    f.Add(p); return p


def cizgi(f, kat, kal, x0, y0, x1, y1, tur=None):
    s = pn.PCB_SHAPE(f, tur if tur is not None else pn.SHAPE_T_RECT); s.SetLayer(kat); s.SetWidth(mm(kal)); s.SetStart(pn.VECTOR2I(mm(x0), mm(y0))); s.SetEnd(pn.VECTOR2I(mm(x1), mm(y1))); f.Add(s)


def ozel(kaynak):
    # ESP32-S3-MINI-1: veri sayfası v1.7 şekil 10-1 ve 11-1 (15,4 × 20,5 mm; 60 × 0,4 × 0,8, 4 × 0,8 × 0,8, ara 0,85; anten 5,05 mm). KiCad'de yalnız S2 var: ped düzeni aynı (14 / 11,9 / 1,2 / 4,5 ölçüleri tutuyor), modül 0,5 mm kısa.
    s2 = pn.FootprintLoad(os.path.join(kaynak, 'RF_Module.pretty'), 'ESP32-S2-MINI-1'); f = fp('ESP32-S3-MINI-1'); f.SetAttributes(pn.FP_SMD)
    for p in s2.Pads(): q = p.GetPosition(); z = p.GetBoundingBox(); pad(f, p.GetNumber(), q.x / 1e6, q.y / 1e6, z.GetWidth() / 1e6, z.GetHeight() / 1e6)      # dönük pedler: gerçek kutu
    cizgi(f, pn.F_CrtYd, .05, -7.95, -10.5, 7.95, 10.5); cizgi(f, pn.F_Fab, .1, -7.7, -10.25, 7.7, 10.25); cizgi(f, pn.F_Fab, .1, -7.7, -5.2, 7.7, -5.2, pn.SHAPE_T_SEGMENT); S = pn.SHAPE_T_SEGMENT
    for x in (-7.82, 7.82): cizgi(f, pn.F_SilkS, .15, x, -10.05, x, -5.2, S); cizgi(f, pn.F_SilkS, .15, x, 10.05, x, 10.37, S); cizgi(f, pn.F_SilkS, .15, x, 10.37, x * .87, 10.37, S)
    cizgi(f, pn.F_SilkS, .3, -8.0, -3.75, -8.0, -3.05, S); [f.Models().push_back(m) for m in s2.Models()]; yield f      # 3B görünüş S2'nin (yalnız resim için)
    # Programlama delikleri: 1 × 6, 2,54 mm (J_PROG); başlık dizilmez, dışarıdan yaylı iğne ya da geçici başlık
    f = fp('Prog_1x6')
    for i in range(6): pad(f, str(i + 1), 2.54 * i, 0, 1.6, 1.6, 1.0, pn.PAD_SHAPE_RECT if i == 0 else pn.PAD_SHAPE_CIRCLE)
    cizgi(f, pn.F_CrtYd, .05, -1.05, -1.05, 13.75, 1.05); yield f
    f = fp('Olcum_1x3')
    for i in range(3): pad(f, str(i + 1), 1.6 * i, 0, 1.0, 1.4)
    cizgi(f, pn.F_CrtYd, .05, -.7, -.9, 3.9, .9); yield f


OZEL = {'ESP32-S3-MINI-1': 'ESP32-S3-MINI-1', 'delik 1x6': 'Prog_1x6', 'ped-mini': 'Olcum_1x3'}


def main(kaynak):
    os.makedirs(LIB, exist_ok=True); io = pn.PCB_IO_KICAD_SEXPR(); c = {}; g = lambda b: [round(q / 1e6, 3) for q in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())]
    for f in ozel(kaynak): io.FootprintSave(LIB, f)
    f = pn.FootprintLoad(os.path.join(kaynak, 'MountingHole.pretty'), 'MountingHole_2.7mm_M2.5')     # vida M2,5, başı Ø 4,5, pulsuz (tutucu.OLCU) → çevre Ø 5,0
    for q in list(f.GraphicalItems()):
        if q.GetLayer() == pn.F_CrtYd: f.Remove(q)
    s = pn.PCB_SHAPE(f, pn.SHAPE_T_CIRCLE); s.SetLayer(pn.F_CrtYd); s.SetWidth(mm(.05)); s.SetCenter(pn.VECTOR2I(0, 0)); s.SetEnd(pn.VECTOR2I(mm(2.5), 0)); f.Add(s); io.FootprintSave(LIB, f)
    for k, v in {**KUT, **{k: (None, v) for k, v in OZEL.items()}}.items():
        lib, ad, es = (*v, {})[:3]; T = govde = None
        if lib:
            f = pn.FootprintLoad(lib if os.sep in lib else os.path.join(kaynak, lib + '.pretty'), ad); assert f, ad
            if k == 'NF 1x5':                                               # KiCad pedi 2,2 × 1,7: kılavuz pimin deliğine 0,16 mm kalıyor → 1,7 yuvarlak (2 sıralı Nano-Fit'inki gibi), 0,33 mm
                for p in f.Pads():
                    if p.GetNumber(): p.SetSize(pn.VECTOR2I(mm(1.7), mm(1.7)))
            if k in FIS:
                xs, ys, px, py = [], [], [], []
                for q in list(f.GraphicalItems()):
                    if q.GetLayer() == pn.F_CrtYd: f.Remove(q)
                    elif q.GetLayer() == pn.F_Fab and q.GetClass() != 'PCB_TEXT': b = g(q.GetBoundingBox()); xs += [b[0] + .05, b[2] - .05]; ys += [b[1] + .05, b[3] - .05]
                for p in f.Pads(): b = g(p.GetBoundingBox()); px += [b[0], b[2]]; py += [b[1], b[3]]
                govde = [round(q, 3) for q in (min(xs), min(ys), max(xs), max(ys))]; G = (govde[0] - .25, govde[1] - .25, govde[2] + .25, govde[3] + .25); Q = (min(px) - .25, min(py) - .25, max(px) + .25, max(py) + .25)
                if k == '43045-0800':                                       # lehim uçları gövdeden dar: çevre T biçimli
                    q = pn.SHAPE_POLY_SET(); q.NewOutline(); [q.Append(pn.VECTOR2I(mm(a), mm(b))) for a, b in ((G[0], G[1]), (G[2], G[1]), (G[2], G[3]), (Q[2], G[3]), (Q[2], Q[3]), (Q[0], Q[3]), (Q[0], G[3]), (G[0], G[3]))]
                    s = pn.PCB_SHAPE(f, pn.SHAPE_T_POLY); s.SetLayer(pn.F_CrtYd); s.SetWidth(mm(.05)); s.SetFilled(False); s.SetPolyShape(q); f.Add(s); T = [G, (Q[0], G[3], Q[2], Q[3])]
                else: cizgi(f, pn.F_CrtYd, .05, min(G[0], Q[0]), min(G[1], Q[1]), max(G[2], Q[2]), max(G[3], Q[3]))
            io.FootprintSave(LIB, f)
        f = pn.FootprintLoad(LIB, ad); f.BuildCourtyardCaches(); cy = f.GetCourtyard(pn.F_CrtYd)
        pb = [(p.GetNumber(), *[round(q / 1e6, 3) for q in (p.GetPosition().x, p.GetPosition().y, p.GetBoundingBox().GetWidth(), p.GetBoundingBox().GetHeight(), p.GetDrillSize().x)]) for p in f.Pads()]
        kutu = [g(cy.Outline(i).BBox()) for i in range(cy.OutlineCount())]; assert kutu, ad
        c[k] = dict(ad=ad, es=es, kutu=[min(q[0] for q in kutu), min(q[1] for q in kutu), max(q[2] for q in kutu), max(q[3] for q in kutu)], parca=[[round(a, 3) for a in q] for q in T] if T else kutu, govde=govde, pad=pb)
    with open(os.path.join(BU, 'kilif.json'), 'w') as f: json.dump(c, f, ensure_ascii=False, indent=0)
    print(len(c), 'kılıf')
    for k, v in c.items(): print('%-16s %5.1f × %4.1f  %s  %s' % (k, v['kutu'][2] - v['kutu'][0], v['kutu'][3] - v['kutu'][1], v['ad'][:46], v['kutu']))


if __name__ == '__main__': main(sys.argv[1])
