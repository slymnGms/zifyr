#!/usr/bin/env python3
"""Modül kartlarının kılıfları → modul.pretty, ölçüler kilif.json. Araç ../../bolge/kicad/bolge_kilif.py'nin ayrı kopyası.
    $KICAD/Frameworks/Python.framework/Versions/Current/bin/python3 modul_kilif.py $KICAD/SharedSupport/footprints"""
import importlib.util, os, sys
import pcbnew as pn
BU = os.path.dirname(os.path.abspath(__file__)); _s = importlib.util.spec_from_file_location('modul_bk', os.path.join(BU, '..', '..', 'bolge', 'kicad', 'bolge_kilif.py')); B = importlib.util.module_from_spec(_s); _s.loader.exec_module(B)
NF, mm = B.NF, pn.FromMM
KUT = {k: B.KUT[k] for k in ('R0603', 'C0603', 'C0805', 'R1206', '1210', 'SOT-23', 'SOIC-8', 'D8 SMD', 'NF 2x4 L', 'NF 1x5 yatık', 'NF 1x4 yatık')}; KUT['NF 1x4'] = ('Connector_Molex', NF + '105309-xx04_1x04_P2.50mm_Vertical')
KUT.update({'R0402': ('Resistor_SMD', 'R_0402_1005Metric'), 'C0402': ('Capacitor_SMD', 'C_0402_1005Metric'), 'R0805': ('Resistor_SMD', 'R_0805_2012Metric'), 'WQFN-20': ('Package_DFN_QFN', 'WQFN-20-1EP_4x4mm_P0.5mm_EP2.7x2.7mm'), 'UFQFPN-20': ('Package_DFN_QFN', 'ST_UFQFPN-20_3x3mm_P0.5mm'), 'WSON-6 2x2': ('Package_SON', 'WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm'),
            'SOT-23-6': ('Package_TO_SOT_SMD', 'SOT-23-6'), 'SOT-23-5': ('Package_TO_SOT_SMD', 'SOT-23-5'), 'NF 2x4 yatık': ('Connector_Molex', NF + '105314-xx08_2x04_P2.50mm_Horizontal'), 'NF 1x8 yatık': ('Connector_Molex', NF + '105313-xx08_1x08_P2.50mm_Horizontal'), 'TSW 2x6': ('Connector_PinHeader_2.54mm', 'PinHeader_2x06_P2.54mm_Vertical'),
            'SM08B-GHS-TB': ('Connector_JST', 'JST_GH_SM08B-GHS-TB_1x08-1MP_P1.25mm_Horizontal'),
            'USB4105-GF-A': (os.path.join(BU, 'modul.pretty'), 'USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal', {'S': 'SH'}), 'SMB': B.KUT['SMB'], 'LED0603': B.KUT['LED0603'], 'SRP6060FA': ('Inductor_SMD', 'L_Bourns_SRP6060FA'), 'SO-8EP': ('Package_SO', 'SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.05mm_ThermalVias'), '43650-0200': ('Connector_Molex', 'Molex_Micro-Fit_3.0_43650-0200_1x02_P3.00mm_Horizontal'), '2020': ('LED_SMD', 'LED_WS2812B-2020_PLCC4_2.0x2.0mm'), 'Minicast': ('OptoDevice', 'Vishay_MINICAST-3Pin')})


USB = 'USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal'


def ozel(kaynak):
    D, KR = pn.PAD_SHAPE_CIRCLE, pn.SHAPE_T_CIRCLE
    def sira(ad, n, ara, w, h, delik=0, pay=.25):
        f = B.fp(ad); f.SetAttributes(pn.FP_THROUGH_HOLE if delik else pn.FP_SMD)
        for i in range(n): B.pad(f, str(i + 1), ara * (i - (n - 1) / 2), 0, w, h, delik, pn.PAD_SHAPE_RECT if delik and not i else None)
        x = ara * (n - 1) / 2 + w / 2 + pay; B.cizgi(f, pn.F_CrtYd, .05, -x, -h / 2 - pay, x, h / 2 + pay); return f
    yield sira('Ped_1x3_guc', 3, 2.8, 2.0, 2.6); yield sira('Ped_1x3', 3, 1.6, 1.0, 1.4); yield sira('Ped_1x3_kucuk', 3, 1.3, .9, 1.0, pay=.2); yield sira('Delik_1x7', 7, 2.54, 1.7, 1.7, 1.0); yield sira('Tel_1x11', 11, 2.54, 1.7, 1.7, 1.0)
    for ad, w, dl, k in (('Tel_2x4', 1.45, .9, 1), ('Tel_2x4_ust', 1.2, 0, -1)):                 # taban ↔ üst kart; üsttekinin numaraları aynalı: alt yüze konunca aynı numara aynı yere gelir
        f = B.fp(ad); f.SetAttributes(pn.FP_THROUGH_HOLE if dl else pn.FP_SMD); [B.pad(f, str(i + 1), k * (2 * (i % 4) - 3), 2 * (i // 4) - 1, w, w, dl, pn.PAD_SHAPE_RECT if not i else D) for i in range(8)]; B.cizgi(f, pn.F_CrtYd, .05, -4, -2, 4, 2); yield f
    f = sira('Dugme_1x4', 4, 2.54, 1.7, 1.7, 1.0); yield f
    f = sira('OLED_091_1x4', 4, 2.54, 1.7, 1.7, 1.0); B.cizgi(f, pn.F_Fab, .1, -6, -36.4, 6, 1.6); yield f        # 38 × 12 mm modül; delik sırası kısa kenardan 1,6 mm (T)
    # UTR-1440K-TT-R: bacak aralığı doğrulanamadı → iki geniş yüzey pedi: 6–12,5 mm aralığa uyar, bacak içe/dışa bükülüp lehimlenir. Ø14,4 gövde kartın bütün ön yüzünü örter
    f = B.fp('UTR_1440K'); f.SetAttributes(pn.FP_SMD); [B.pad(f, no, x, 0, 3.6, 2.4) for no, x in (('1', -4.6), ('2', 4.6))]; B.cizgi(f, pn.F_Fab, .1, 0, 0, 7.2, 0, KR); B.cizgi(f, pn.F_CrtYd, .05, 0, 0, 7.2, 0, KR); yield f
    # Adafruit 5470: 9 pim, 2,2 mm; ped adı = HAT no (1 ve 6 çift, 7 yok). Delik 0,9 (T): pim kalınlığı çizimden okunmadı
    f = B.fp('Adafruit_5470'); f.SetAttributes(pn.FP_THROUGH_HOLE); [B.pad(f, no, 2.2 * (i - 4), 0, 1.5, 1.5, .9, pn.PAD_SHAPE_RECT if i == 0 else D) for i, no in enumerate('112345668')]
    B.cizgi(f, pn.F_Fab, .1, -17, -3, 17, 3); B.cizgi(f, pn.F_CrtYd, .05, -17.25, -3.25, 17.25, 3.25); yield f
    # USB4105: uçtaki dört GND pedi, gövdenin yer deliğine 0,18 mm; içe bakan ucu 0,1 mm kısaltıldı → 0,28
    f = pn.FootprintLoad(os.path.join(kaynak, 'Connector_USB.pretty'), USB); f.SetReference('U')
    for p in f.Pads():
        if p.GetNumber() in ('A1', 'A12', 'B1', 'B12'): p.SetSize(pn.VECTOR2I(mm(.6), mm(1.05))); p.SetPosition(p.GetPosition() + pn.VECTOR2I(0, mm(-.05)))
    yield f
    # ADS1115: 0,5 mm aralıkta pad 0,28 mm (GÜÇ KARTI'ndaki gibi) → padler arası 0,22
    f = pn.FootprintLoad(os.path.join(kaynak, 'Package_SO.pretty'), 'MSOP-10_3x3mm_P0.5mm'); [q.SetSize(pn.VECTOR2I(q.GetSize().x, mm(.28))) for q in f.Pads()]; yield f
    f = pn.FootprintLoad(os.path.join(kaynak, 'MountingHole.pretty'), 'MountingHole_2.2mm_M2')
    for q in list(f.GraphicalItems()):
        if q.GetLayer() == pn.F_CrtYd: f.Remove(q)
    B.cizgi(f, pn.F_CrtYd, .05, 0, 0, 2.1, 0, KR); yield f


B.BU, B.LIB, B.KUT, B.ozel = BU, os.path.join(BU, 'modul.pretty'), KUT, ozel; B.FIS = {'43650-0200', 'NF 2x4 yatık', 'NF 1x8 yatık', 'NF 1x4', 'NF 2x4 L', 'NF 1x5 yatık', 'NF 1x4 yatık'}
B.OZEL = {'VSSOP-10': 'MSOP-10_3x3mm_P0.5mm', 'ped guc': 'Ped_1x3_guc', 'ped-mini': 'Ped_1x3', 'ped-küçük': 'Ped_1x3_kucuk', 'Pin 1x7': 'Delik_1x7', 'düğme': 'Dugme_1x4', 'OLED': 'OLED_091_1x4', 'UTR Ø14,4': 'UTR_1440K', 'Adafruit 5470': 'Adafruit_5470', 'M2': 'MountingHole_2.2mm_M2', 'tel 1x11': 'Tel_1x11', 'tel 2x4': 'Tel_2x4', 'tel 2x4 üst': 'Tel_2x4_ust'}
_yukle = pn.FootprintLoad
def yukle(lib, ad):
    """Düşürücünün altındaki ısı delikleri 0,3 / 0,6 mm (kamera_kilif.py ile aynı)."""
    f = _yukle(lib, ad)
    if ad.startswith('SOIC-8-1EP'):
        for p in f.Pads():
            if p.GetDrillSizeX(): p.SetDrillSize(pn.VECTOR2I(mm(.3), mm(.3))); p.SetSize(pn.VECTOR2I(mm(.6), mm(.6)))
    return f


pn.FootprintLoad = yukle
if __name__ == '__main__': B.main(sys.argv[1])
