#!/usr/bin/env python3
"""KAMERA KARTI kılıfları → kamera.pretty, ölçüler kilif.json. Araç ../../bolge/kicad/bolge_kilif.py'nin ayrı kopyası.
    $KICAD/Frameworks/Python.framework/Versions/Current/bin/python3 kamera_kilif.py $KICAD/SharedSupport/footprints"""
import importlib.util, os, sys
import pcbnew as pn
BU = os.path.dirname(os.path.abspath(__file__)); _s = importlib.util.spec_from_file_location('kamera_bk', os.path.join(BU, '..', '..', 'bolge', 'kicad', 'bolge_kilif.py')); B = importlib.util.module_from_spec(_s); _s.loader.exec_module(B)
KUT = {k: B.KUT[k] for k in ('C0603', 'C0805', '1210', 'LED0603', 'SMB')}
KUT.update({'R0402': ('Resistor_SMD', 'R_0402_1005Metric'), 'C0402': ('Capacitor_SMD', 'C_0402_1005Metric'), 'SOT-23': ('Package_TO_SOT_SMD', 'SOT-23'), 'SOT-23-6': ('Package_TO_SOT_SMD', 'SOT-23-6'), 'SOT-23-5': ('Package_TO_SOT_SMD', 'SOT-23-5'),
            'QFN-36': ('Package_DFN_QFN', 'QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm_ThermalVias'), 'SRP6060FA': ('Inductor_SMD', 'L_Bourns_SRP6060FA'), 'SO-8EP': ('Package_SO', 'SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.05mm_ThermalVias'), 'XTAL 3225': ('Crystal', 'Crystal_SMD_3225-4Pin_3.2x2.5mm'),
            'GH-5 dik': ('Connector_JST', 'JST_GH_BM05B-GHS-TBT_1x05-1MP_P1.25mm_Vertical'), **{'GH-%d dik' % n: ('Connector_JST', 'JST_GH_BM%02dB-GHS-TBT_1x%02d-1MP_P1.25mm_Vertical' % (n, n)) for n in (10, 15)}, 'MF 1x2 dik': ('Connector_Molex', 'Molex_Micro-Fit_3.0_43650-0215_1x02_P3.00mm_Vertical')})


def ozel(kaynak):
    f = pn.FootprintLoad(os.path.join(kaynak, 'MountingHole.pretty'), 'MountingHole_2.2mm_M2')
    for q in list(f.GraphicalItems()):
        if q.GetLayer() == pn.F_CrtYd: f.Remove(q)
    B.cizgi(f, pn.F_CrtYd, .05, 0, 0, 1.95, 0, pn.SHAPE_T_CIRCLE); yield f


_yukle = pn.FootprintLoad
def yukle(lib, ad):
    """Çoklayıcının ve düşürücünün altındaki ısı delikleri: 0,2 mm matkap ucuz üretimde yok → 0,3 / 0,6 mm."""
    f = _yukle(lib, ad)
    if ad.startswith(('QFN-36', 'SOIC-8-1EP')):
        for p in f.Pads():
            if p.GetDrillSizeX(): p.SetDrillSize(pn.VECTOR2I(pn.FromMM(.3), pn.FromMM(.3))); p.SetSize(pn.VECTOR2I(pn.FromMM(.6), pn.FromMM(.6)))
    return f


pn.FootprintLoad = yukle; B.BU, B.LIB, B.KUT, B.ozel = BU, os.path.join(BU, 'kamera.pretty'), KUT, ozel; B.FIS = set(); B.OZEL = {'M2': 'MountingHole_2.2mm_M2'}
if __name__ == '__main__': B.main(sys.argv[1])
