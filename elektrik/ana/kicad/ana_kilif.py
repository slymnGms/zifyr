#!/usr/bin/env python3
"""ANA KART kılıfları: KiCad kütüphanesinden alınanları ve burada çizilenleri ana.pretty'ye yazar, ölçülerini kilif.json'a döker.
KiCad'in kendi Python'uyla çalışır:  $KICAD/Frameworks/Python.framework/Versions/Current/bin/python3 ana_kilif.py $KICAD/SharedSupport/footprints
[?] = üretici çizimi okunmadı; sipariş öncesi bakılacak."""
import json, os, sys
import pcbnew as pn
BU = os.path.dirname(os.path.abspath(__file__)); LIB = os.path.join(BU, 'ana.pretty'); mm = pn.FromMM
# kılıf adı (ana_devre) -> (kütüphane, ad)
KUT = {
    'MicroFit-RA-8': ('Connector_Molex', 'Molex_Micro-Fit_3.0_43045-0800_2x04_P3.00mm_Horizontal'), 'NanoFit-RA-2x4': ('Connector_Molex', 'Molex_Nano-Fit_105314-xx08_2x04_P2.50mm_Horizontal'), 'NanoFit-RA-2x3': ('Connector_Molex', 'Molex_Nano-Fit_105314-xx06_2x03_P2.50mm_Horizontal'),
    **{'NanoFit-RA-%d' % n: ('Connector_Molex', 'Molex_Nano-Fit_105313-xx0%d_1x0%d_P2.50mm_Horizontal' % (n, n)) for n in (2, 5, 7, 8)},
    'GH-4': ('Connector_JST', 'JST_GH_SM04B-GHS-TB_1x04-1MP_P1.25mm_Horizontal', {'5': 'MP'}), 'VH-2': ('Connector_JST', 'JST_VH_S2P-VH_1x02_P3.96mm_Horizontal'), 'PH-5': ('Connector_JST', 'JST_PH_B5B-PH-K_1x05_P2.00mm_Vertical'), 'SOD-323': ('Diode_SMD', 'D_SOD-323'), 'SOD-523': ('Diode_SMD', 'D_SOD-523'), 'SC-70-5': ('Package_TO_SOT_SMD', 'SOT-353_SC-70-5'), 'KEY3568': ('Fuse', 'Fuseholder_Blade_Mini_Keystone_3568'),
    'R0603': ('Resistor_SMD', 'R_0603_1608Metric'), 'C0603': ('Capacitor_SMD', 'C_0603_1608Metric'), 'LED0603': ('LED_SMD', 'LED_0603_1608Metric', {'1': '2', '2': '1'}),     # DİKKAT: KiCad'in LED kılıfında ped 1 KATOT, bizim devrede 1 = anot
     'C0805': ('Capacitor_SMD', 'C_0805_2012Metric'), 'C1206': ('Capacitor_SMD', 'C_1206_3216Metric'), 'R1206': ('Resistor_SMD', 'R_1206_3216Metric'),
    '1210': ('Capacitor_SMD', 'C_1210_3225Metric'), '1812': ('Fuse', 'Fuse_1812_4532Metric'), '2410': ('Fuse', 'Fuse_Littelfuse-NANO2-451_453'), 'SMA': ('Diode_SMD', 'D_SMA'), 'SMB': ('Diode_SMD', 'D_SMB'),
    'SOT-23': ('Package_TO_SOT_SMD', 'SOT-23'), 'SOIC-8': ('Package_SO', 'SOIC-8_3.9x4.9mm_P1.27mm'), 'SSOP-8': ('Package_SO', 'SSOP-8_2.95x2.8mm_P0.65mm'), 'TSSOP-14': ('Package_SO', 'TSSOP-14_4.4x5mm_P0.65mm'),
    'D8x11.5': ('Capacitor_THT', 'CP_Radial_D8.0mm_P3.50mm'), 'telli': ('TestPoint', 'TestPoint_2Pads_Pitch2.54mm_Drill0.8mm'), 'TestPad': ('TestPoint', 'TestPoint_Pad_D1.0mm'), 'JP': ('Jumper', 'SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm')}
FIS = {k for k in KUT if k.startswith(('MicroFit', 'NanoFit', 'GH-', 'VH-', 'PH-'))}     # kütüphanede çevre payı 0,5 mm; burada gövde ve ped + 0,25


def fp(ad):
    f = pn.FOOTPRINT(None); f.SetFPID(pn.LIB_ID('ana', ad)); f.SetReference('REF**'); f.SetValue(ad); return f


def pad(f, no, x, y, w, h, delik=0, sekil=None):
    p = pn.PAD(f); p.SetNumber(no); p.SetPosition(pn.VECTOR2I(mm(x), mm(y))); p.SetSize(pn.VECTOR2I(mm(w), mm(h)))
    p.SetAttribute(pn.PAD_ATTRIB_PTH); p.SetDrillSize(pn.VECTOR2I(mm(delik), mm(delik))); p.SetLayerSet(p.PTHMask()); p.SetShape(sekil or pn.PAD_SHAPE_CIRCLE); f.Add(p); return p


def kaplamasiz(f, x, y, d):
    p = pad(f, '', x, y, d, d, d); p.SetAttribute(pn.PAD_ATTRIB_NPTH); p.SetLayerSet(p.UnplatedHoleMask())


def cizgi(f, kat, kal, x0, y0, x1, y1, tur=None):
    s = pn.PCB_SHAPE(f, tur if tur is not None else pn.SHAPE_T_RECT); s.SetLayer(kat); s.SetWidth(mm(kal)); s.SetStart(pn.VECTOR2I(mm(x0), mm(y0))); s.SetEnd(pn.VECTOR2I(mm(x1), mm(y1))); f.Add(s)


def cerceve(f, x0, y0, x1, y1, silk=False):
    cizgi(f, pn.F_CrtYd, .05, x0 - .25, y0 - .25, x1 + .25, y1 + .25); cizgi(f, pn.F_Fab, .1, x0, y0, x1, y1)
    if silk: cizgi(f, pn.F_SilkS, .15, x0, y0, x1, y1)


def ozel():
    # X0: Molex 42440, 15-24-6242, dik erkek, ALT yüzde. Delik aralığı eşinden (SDA-42385: 4,20 / 5,50 mm); Ø 1,40 delik eşiyle aynı alındı, 42440'ın kendi delik çizimi okunmadı. DİKKAT: parçanın iki ucunda naylon kilit pimi var, deliği burada YOK; pimler lehimden önce kesilir (adımlar: ana-kart-sema.md, 7. bölüm).
    # Parça yüzünden bakışta 13, 1'in ALTINDA: GÜÇ KARTI'ndaki soketin aynası. Gövde 59,4 × 15 mm.
    f = fp('Molex_42440_24_BMI')
    for i in range(12):
        pad(f, str(i + 1), 4.2 * i, 0, 2.7, 3.3, 1.4, pn.PAD_SHAPE_RECT if i == 0 else pn.PAD_SHAPE_OVAL); pad(f, str(i + 13), 4.2 * i, 5.5, 2.7, 3.3, 1.4, pn.PAD_SHAPE_OVAL)
    cerceve(f, 23.1 - 29.7, 2.75 - 7.5, 23.1 + 29.7, 2.75 + 7.5, True); cizgi(f, pn.F_SilkS, .3, -5.6, -3.8, -3.4, -3.8, pn.SHAPE_T_SEGMENT); yield f
    # U1: ESP32-S3-DevKitC-1 v1.1 için iki 1 × 22 dişi başlık, sıra arası 22,86 mm. Modül görünüşü: USB aşağıda (+y), J1 solda. Modülün 25,4 × 69 mm'si başlığın 11 mm üstünde.
    f = fp('DevKitC-1_soket_2x22')
    for j, x in (('J1', -11.43), ('J3', 11.43)):
        for i in range(22): pad(f, '%s-%d' % (j, i + 1), x, 2.54 * i, 1.6, 1.6, 1.0, pn.PAD_SHAPE_RECT if i == 0 else pn.PAD_SHAPE_CIRCLE)
        cizgi(f, pn.F_SilkS, .15, x - 1.27, -1.27, x + 1.27, 53.34 + 1.27); cizgi(f, pn.F_CrtYd, .05, x - 1.27, -1.27, x + 1.27, 53.34 + 1.27)
    cizgi(f, pn.F_Fab, .1, -12.7, -7.66, 12.7, 61.34); yield f
    # Pololu 2866 (D24V90F5): 40,6 × 20,3 mm. Modülün güç delikleri Ø 2,18, uçtan 2,54 mm, ± 2,5 mm (biri VIN/VOUT, öteki GND); buradaki delikler TEL DELİĞİ: modül kısa tellerle (18 AWG, Ø 1,3 delik) bağlanır. Her uç iki delik.
    f = fp('Pololu_2866_tel')
    for no, x, ys in (('VIN', -18.4, (-1.9, 1.9)), ('GND', -18.4, (-7.6, 7.6)), ('VOUT', 18.4, (-1.9, 1.9)), ('GND', 18.4, (-7.6, 7.6))):
        for y in ys: pad(f, no, x, y, 2.4, 2.4, 1.3)
    cerceve(f, -20.3, -10.15, 20.3, 10.15, True); yield f
    # GY-521: 21 × 16 mm, 1 × 8 başlık uzun kenarda, kenardan 1,5 mm (T). Vida delikleri kullanılmaz.
    f = fp('GY-521_1x8')
    for i in range(8): pad(f, str(i + 1), 2.54 * i, 0, 1.7, 1.7, 1.0, pn.PAD_SHAPE_RECT if i == 0 else pn.PAD_SHAPE_CIRCLE)
    cerceve(f, 8.89 - 10.5, -14.5, 8.89 + 10.5, 1.5, True); yield f
    # Karttaki delikler: GÜÇ KARTI'nın sol kılavuz pimi Ø 8, söküm kolunun iticileri Ø 5,6 (itici Ø 5). Çevre = deliğin kendisi; komşu gövde payını kendi çevresinde taşır
    for ad, d in (('Delik_8.0mm', 8.0), ('Delik_5.6mm', 5.6)):
        f = fp(ad); kaplamasiz(f, 0, 0, d); s = pn.PCB_SHAPE(f, pn.SHAPE_T_CIRCLE); s.SetLayer(pn.F_CrtYd); s.SetWidth(mm(.05)); s.SetCenter(pn.VECTOR2I(0, 0)); s.SetEnd(pn.VECTOR2I(mm(d / 2), 0)); f.Add(s); yield f


OZEL = {'MiniFitBMI-24': 'Molex_42440_24_BMI', 'DEVKITC1': 'DevKitC-1_soket_2x22', 'POL2866': 'Pololu_2866_tel', 'GY521': 'GY-521_1x8'}


def main(kaynak):
    os.makedirs(LIB, exist_ok=True); io = pn.PCB_IO_KICAD_SEXPR(); c = {}; g = lambda b: [round(q / 1e6, 3) for q in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())]
    for f in ozel(): io.FootprintSave(LIB, f)
    f = pn.FootprintLoad(os.path.join(kaynak, 'MountingHole.pretty'), 'MountingHole_3.2mm_M3')      # KiCad çevresi pul için Ø 6,9; model vidasının başı Ø 5,5 ve pulsuz (tutucu.OLCU) → Ø 6,0
    for q in list(f.GraphicalItems()):
        if q.GetLayer() == pn.F_CrtYd: f.Remove(q)
    s = pn.PCB_SHAPE(f, pn.SHAPE_T_CIRCLE); s.SetLayer(pn.F_CrtYd); s.SetWidth(mm(.05)); s.SetCenter(pn.VECTOR2I(0, 0)); s.SetEnd(pn.VECTOR2I(mm(3.0), 0)); f.Add(s); io.FootprintSave(LIB, f)
    for k, v in {**KUT, **{k: (None, v) for k, v in OZEL.items()}}.items():
        lib, ad, es = (*v, {})[:3]
        T = None
        if lib:
            f = pn.FootprintLoad(os.path.join(kaynak, lib + '.pretty'), ad); assert f, ad
            if k in FIS:
                xs, ys, px, py = [], [], [], []
                for q in list(f.GraphicalItems()):
                    if q.GetLayer() == pn.F_CrtYd: f.Remove(q)
                    elif q.GetLayer() == pn.F_Fab and q.GetClass() != 'PCB_TEXT': b = g(q.GetBoundingBox()); xs += [b[0] + .05, b[2] - .05]; ys += [b[1] + .05, b[3] - .05]
                for p in f.Pads(): b = g(p.GetBoundingBox()); px += [b[0], b[2]]; py += [b[1], b[3]]
                G = (min(xs) - .25, min(ys) - .25, max(xs) + .25, max(ys) + .25); Q = (min(px) - .25, min(py) - .25, max(px) + .25, max(py) + .25)
                if k == 'MicroFit-RA-8':                                    # lehim uçları gövdeden dar: çevre T biçimli (X2'nin yanından ESP32 başlığı geçiyor)
                    q = pn.SHAPE_POLY_SET(); q.NewOutline(); [q.Append(pn.VECTOR2I(mm(a), mm(b))) for a, b in ((G[0], G[1]), (G[2], G[1]), (G[2], G[3]), (Q[2], G[3]), (Q[2], Q[3]), (Q[0], Q[3]), (Q[0], G[3]), (G[0], G[3]))]
                    s = pn.PCB_SHAPE(f, pn.SHAPE_T_POLY); s.SetLayer(pn.F_CrtYd); s.SetWidth(mm(.05)); s.SetFilled(False); s.SetPolyShape(q); f.Add(s); T = [G, (Q[0], G[3], Q[2], Q[3])]
                else: cizgi(f, pn.F_CrtYd, .05, min(G[0], Q[0]), min(G[1], Q[1]), max(G[2], Q[2]), max(G[3], Q[3])); T = None
            io.FootprintSave(LIB, f)
        f = pn.FootprintLoad(LIB, ad); f.BuildCourtyardCaches(); cy = f.GetCourtyard(pn.F_CrtYd)
        pb = [(p.GetNumber(), *[round(q / 1e6, 3) for q in (p.GetPosition().x, p.GetPosition().y, p.GetBoundingBox().GetWidth(), p.GetBoundingBox().GetHeight(), p.GetDrillSize().x)]) for p in f.Pads()]
        kutu = [g(cy.Outline(i).BBox()) for i in range(cy.OutlineCount())]; assert kutu, ad
        c[k] = dict(ad=ad, es=es, kutu=[min(q[0] for q in kutu), min(q[1] for q in kutu), max(q[2] for q in kutu), max(q[3] for q in kutu)], parca=[[round(a, 3) for a in q] for q in T] if T else kutu, pad=pb)
    with open(os.path.join(BU, 'kilif.json'), 'w') as f: json.dump(c, f, ensure_ascii=False, indent=0)
    print(len(c), 'kılıf')
    for k, v in c.items(): print('%-16s %5.1f × %4.1f  %s  %s' % (k, v['kutu'][2] - v['kutu'][0], v['kutu'][3] - v['kutu'][1], v['ad'][:46], v['kutu']))


if __name__ == '__main__': main(sys.argv[1])
