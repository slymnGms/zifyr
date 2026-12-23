#!/usr/bin/env python3
"""Kılıflar: KiCad kütüphanesinden alınanları ve burada çizilenleri guc.pretty'ye yazar, ölçülerini kilif.json'a döker.
KiCad'in kendi Python'uyla çalışır:  $KICAD/Frameworks/Python.framework/Versions/Current/bin/python3 kilif.py $KICAD/SharedSupport/footprints
[?] = üretici çizimi okunmadı; sipariş öncesi bakılacak."""
import json, os, sys
import pcbnew as pn
BU = os.path.dirname(os.path.abspath(__file__)); LIB = os.path.join(BU, 'guc.pretty'); mm = pn.FromMM
# kılıf adı (guc_devre) -> (kütüphane, ad, bacak eşlemesi: devredeki numara -> pad adı)
XT = {'1': '2', '2': '1'}                                                   # DİKKAT: KiCad'in XT60 kılıfında pad 1 EKSİ, pad 2 ARTI; bizim devrede 1 = artı
KUT = {
    'XT60PW-M': ('Connector_AMASS', 'AMASS_XT60PW-M_1x02_P7.20mm_Horizontal', XT), 'XT60PW-F': ('Connector_AMASS', 'AMASS_XT60PW-F_1x02_P7.20mm_Horizontal', XT),
    'XH-4': ('Connector_JST', 'JST_XH_S4B-XH-A_1x04_P2.50mm_Horizontal'), 'XH-3': ('Connector_JST', 'JST_XH_S3B-XH-A_1x03_P2.50mm_Horizontal'),
    'PH-3': ('Connector_JST', 'JST_PH_S3B-PH-K_1x03_P2.00mm_Horizontal'), 'PH-2': ('Connector_JST', 'JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal'),
    'Pin1x3': ('Connector_PinHeader_2.54mm', 'PinHeader_1x03_P2.54mm_Horizontal'), 'PH-4': ('Connector_JST', 'JST_PH_S4B-PH-K_1x04_P2.00mm_Horizontal'),
    'R0603': ('Resistor_SMD', 'R_0603_1608Metric'), 'C0603': ('Capacitor_SMD', 'C_0603_1608Metric'), 'R0805': ('Resistor_SMD', 'R_0805_2012Metric'), 'C0805': ('Capacitor_SMD', 'C_0805_2012Metric'),
    '1210': ('Capacitor_SMD', 'C_1210_3225Metric'), '2512': ('Resistor_SMD', 'R_2512_6332Metric'), '1812': ('Fuse', 'Fuse_1812_4532Metric'), '2410': ('Fuse', 'Fuse_Littelfuse-NANO2-451_453'),
    '4026': ('Resistor_SMD', 'R_Shunt_Isabellenhuette_BVR4026'),  # [?] CSS4J aynı boy, padi çizimden bakılacak
    'SMC': ('Diode_SMD', 'D_SMC'), 'SMB': ('Diode_SMD', 'D_SMB'), 'SMA': ('Diode_SMD', 'D_SMA'), 'SOD-323': ('Diode_SMD', 'D_SOD-323'),
    'SOT-23': ('Package_TO_SOT_SMD', 'SOT-23'), 'SOT-23-5': ('Package_TO_SOT_SMD', 'SOT-23-5'), 'SOT-23-8': ('Package_TO_SOT_SMD', 'SOT-23-8'), 'TSOT-23-8': ('Package_TO_SOT_SMD', 'TSOT-23-8'), 'SOT-363': ('Package_TO_SOT_SMD', 'SOT-363_SC-70-6'),
    'VSSOP-8': ('Package_SO', 'VSSOP-8_3x3mm_P0.65mm'), 'VSSOP-10': ('Package_SO', 'MSOP-10_3x3mm_P0.5mm'), 'TSSOP-16': ('Package_SO', 'TSSOP-16_4.4x5mm_P0.65mm'), 'SOP-4': ('Package_SO', 'SOP-4_4.4x2.6mm_P1.27mm'),
    'WSON-12': ('Package_SON', 'WSON-12-1EP_3x3mm_P0.5mm_EP1.5x2.5mm'),  # [?] TI DRR0012E padi okunamadı
    'WSON-8': ('Package_SON', 'Texas_DSG0008A_WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm'),
    'SON5x6': ('Package_SON', 'VSONP-8-1EP_5x6_P1.27mm', {'1': '1', '2': '1', '3': '1', '4': '2', '5': '3', '6': '3', '7': '3', '8': '3'}),
    'PowerDI5060-8': ('Package_TO_SOT_SMD', 'TDSON-8-1', {'5': '5', '6': '5', '7': '5', '8': '5'}),  # [?]
    'D8x11.5-dik': ('Capacitor_THT', 'CP_Radial_D8.0mm_P3.50mm'), 'XAL7070': ('Inductor_SMD', 'L_Coilcraft_XAL7070-XXX'), 'TestPad': ('TestPoint', 'TestPoint_Pad_D1.0mm')}

INCE = {'VSSOP-10': .28, 'VSSOP-8': .45, 'SOT-23-8': .45, 'TSOT-23-8': .45}


def fp(ad):
    f = pn.FOOTPRINT(None); f.SetFPID(pn.LIB_ID('guc', ad)); f.SetReference('REF**'); f.SetValue(ad); return f


def pad(f, no, x, y, w, h, delik=0, sekil=None):
    p = pn.PAD(f); p.SetNumber(no); p.SetPosition(pn.VECTOR2I(mm(x), mm(y))); p.SetSize(pn.VECTOR2I(mm(w), mm(h)))
    if delik:
        p.SetAttribute(pn.PAD_ATTRIB_PTH); p.SetDrillSize(pn.VECTOR2I(mm(delik), mm(delik))); p.SetLayerSet(p.PTHMask()); p.SetShape(sekil or pn.PAD_SHAPE_CIRCLE)
    else:
        p.SetAttribute(pn.PAD_ATTRIB_SMD); p.SetLayerSet(p.SMDMask()); p.SetShape(sekil or pn.PAD_SHAPE_RECT)
    f.Add(p); return p


def cerceve(f, x0, y0, x1, y1):
    for kat, ek, kal in ((pn.F_CrtYd, .25, .05), (pn.F_Fab, 0, .1)):
        s = pn.PCB_SHAPE(f, pn.SHAPE_T_RECT); s.SetLayer(kat); s.SetWidth(mm(kal)); s.SetStart(pn.VECTOR2I(mm(x0 - ek), mm(y0 - ek))); s.SetEnd(pn.VECTOR2I(mm(x1 + ek), mm(y1 + ek))); f.Add(s)


def ozel():
    # LM62460: TI RPH0016A/B örnek kart düzeni (SNVSBZ4A s. 59 ve 62, iki sürüm aynı). Köşe padlerindeki 0,2–0,35 mm'lik çentik ikişer dikdörtgenle çizilir.
    f = fp('VQFN-HR-16_RPH')
    for s, a, b, son in ((-1, '1', '2', '6'), (1, '15', '14', '10')):
        pad(f, a, s * 1.2, -1.9, .8, 1.1); pad(f, a, s * 1.375, -1.725, 1.15, .75)           # x 0,80–1,60 / 0,80–1,95 ; y −2,45…−1,35
        pad(f, b, s * 1.413, -.55, 1.075, .4)
        for no, y in zip(('3', '4', '5') if s < 0 else ('13', '12', '11'), (.525, 1.025, 1.525)):
            pad(f, no, s * 1.538, y, .825, .25)
        pad(f, son, s * 1.225, 2.175, .75, .55); pad(f, son, s * 1.4, 2.0, 1.1, .2)
    pad(f, '16', 0, -.963, .35, 2.975); pad(f, '7', -.5, 2.113, .25, .675); pad(f, '8', 0, 2.038, .25, .825); pad(f, '9', .5, 2.113, .25, .675); cerceve(f, -1.95, -2.45, 1.95, 2.5); yield f
    # Molex 42385, 15-24-7240: SDA-42385 s. 1 "recommended hole layout", parça yüzünden bakış. DİKKAT: ikinci sıra 1'in SAĞINDA değil ÜSTÜNDE; Mini-Fit Jr. kılıfının aynası.
    # Sabitleme delikleri 3,00 mm, 55,60 aralıkla, üst sıranın 0,56 dışında. 13'ün 1'in karşısında olması ailenin düzeni (çizimde yalnız 1 işaretli). Çevre = takılı eşin 59,4 × 15 mm'si.
    f = fp('Molex_42385_24_BMI')
    for i in range(12):
        pad(f, str(i + 1), 4.2 * i, 0, 2.7, 3.3, 1.4, pn.PAD_SHAPE_RECT if i == 0 else pn.PAD_SHAPE_OVAL); pad(f, str(i + 13), 4.2 * i, -5.5, 2.7, 3.3, 1.4, pn.PAD_SHAPE_OVAL)
    for x in (-4.7, 50.9):
        p = pad(f, '', x, -6.06, 3, 3, 3); p.SetAttribute(pn.PAD_ATTRIB_NPTH); p.SetLayerSet(p.UnplatedHoleMask())
    cerceve(f, 23.1 - 29.45, -2.75 - 7.25, 23.1 + 29.45, -2.75 + 7.25); yield f
    # Keystone 3550 × 2, ATO yatık: delikler 9,2 × 10,2 mm, büyük delik 2,64 (katalog s. 47). Küçük deliğin çapı yazmıyor [?]: 1,55 mm bacağa 1,8. Sigorta −x yönünden girer.
    f = fp('ATO_Keystone3550_yatik')
    for no, y in (('1', -4.6), ('2', 4.6)):
        pad(f, no, -5.1, y, 4.6, 4.6, 2.64); pad(f, no, 5.1, y, 3.4, 3.4, 1.8)
    cerceve(f, -16.5, -10.35, 5.3, 10.35); yield f
    # Keystone 3549-2, mini yatık: ÇİZİM OKUNAMADI [?]; 12,5 × 10 mm yer ve 8,1 mm bıçak aralığı varsayım.
    f = fp('MINI_Keystone3549-2_yatik_VARSAYIM')
    for no, y in (('1', -4.05), ('2', 4.05)):
        pad(f, no, -3.5, y, 3.2, 3.2, 1.8); pad(f, no, 3.5, y, 3.2, 3.2, 1.8)
    cerceve(f, -5, -6.25, 14.6, 6.25); yield f
    # MIDI 498: cıvata aralığı 30 mm, M5 [?] (saplama seçilmedi)
    f = fp('MIDI_498_M5')
    for no, x in (('1', -15), ('2', 15)):
        pad(f, no, x, 0, 11, 12, 5.3, pn.PAD_SHAPE_RECT)
    cerceve(f, -20.5, -6, 20.5, 6); yield f
    f = fp('CP_D8x15_yatik_P3.50mm'); pad(f, '1', 0, -1.75, 1.8, 1.8, .8, pn.PAD_SHAPE_RECT); pad(f, '2', 0, 1.75, 1.8, 1.8, .8); cerceve(f, -.9, -4.1, 17, 4.1); yield f
    for ad, en in (('Bag_60A', 10.), ('Bag_20A', 6.), ('Bag_3A', 2.), ('Bag_sinyal', .5)):
        f = fp(ad); pad(f, '1', -.75, 0, 1, en); pad(f, '2', .75, 0, 1, en); s = pn.PCB_SHAPE(f, pn.SHAPE_T_RECT); s.SetLayer(pn.F_Cu); s.SetFilled(True); s.SetWidth(0)
        s.SetStart(pn.VECTOR2I(mm(-.5), mm(-en / 2))); s.SetEnd(pn.VECTOR2I(mm(.5), mm(en / 2))); f.Add(s); f.AddNetTiePadGroup('1,2'); cerceve(f, -1.25, -en / 2, 1.25, en / 2); yield f

    # 12 AWG silikon tel (3,3 mm², örgü ≈ Ø 2,5 mm) lehim deliği. Çevre yalnız deliğin çevresi: komşusu NT2 düz bakırdır.
    f = fp('Tel_12AWG'); pad(f, '1', 0, 0, 3.5, 3.5, 2.8); cerceve(f, -1.3, -1.6, 1.3, 1.6); yield f


OZEL = {'TelDelik': 'Tel_12AWG', 'VQFN-16': 'VQFN-HR-16_RPH', 'ATO-yatık-3550': 'ATO_Keystone3550_yatik', 'MINI-yatık-3549-2': 'MINI_Keystone3549-2_yatik_VARSAYIM', 'MIDI': 'MIDI_498_M5', 'MiniFitBMI-24': 'Molex_42385_24_BMI', 'D8x15-yatık': 'CP_D8x15_yatik_P3.50mm',
        'NT1': 'Bag_20A', 'NT2': 'Bag_60A', 'NT3': 'Bag_3A', 'NT4': 'Bag_sinyal'}


def main(kaynak):
    os.makedirs(LIB, exist_ok=True); io = pn.PCB_IO_KICAD_SEXPR(); c = {}
    for f in ozel():
        io.FootprintSave(LIB, f)
    for k, v in {**{k: (v[1], v[2] if len(v) > 2 else {}, v[0]) for k, v in KUT.items()}, **{k: (v, {}, None) for k, v in OZEL.items()}}.items():
        ad, es, lib = v
        if lib:
            f = pn.FootprintLoad(os.path.join(kaynak, lib + '.pretty'), ad); assert f, ad
            for p in f.Pads():                                              # 2 oz bakırda padler arası en az 0,2 mm: dar aralıklı kılıfların padi incelir
                if k in INCE: s = p.GetSize(); p.SetSize(pn.VECTOR2I(s.x, mm(INCE[k])) if s.x > s.y else pn.VECTOR2I(mm(INCE[k]), s.y))
            io.FootprintSave(LIB, f)
        f = pn.FootprintLoad(LIB, ad); g = lambda b: [round(q / 1e6, 3) for q in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())]
        cy = f.GetCourtyard(pn.F_CrtYd); f.BuildCourtyardCaches(); cy = f.GetCourtyard(pn.F_CrtYd)
        pb = [(p.GetNumber(), *[round(q / 1e6, 3) for q in (p.GetPosition().x, p.GetPosition().y, p.GetBoundingBox().GetWidth(), p.GetBoundingBox().GetHeight(), p.GetDrillSize().x)]) for p in f.Pads()]
        kutu = g(cy.BBox()) if cy.OutlineCount() else [min(q[1] - q[3] / 2 for q in pb) - .25, min(q[2] - q[4] / 2 for q in pb) - .25, max(q[1] + q[3] / 2 for q in pb) + .25, max(q[2] + q[4] / 2 for q in pb) + .25]
        c[k] = dict(ad=ad, es=es, kutu=[round(q, 3) for q in kutu], pad=pb)
    json.dump(c, open(os.path.join(BU, 'kilif.json'), 'w'), ensure_ascii=False, indent=0); print(len(c), 'kılıf')
    for k, v in c.items():
        print('%-18s %5.1f × %4.1f  %s' % (k, v['kutu'][2] - v['kutu'][0], v['kutu'][3] - v['kutu'][1], v['ad'][:44]))


if __name__ == '__main__':
    main(sys.argv[1])
