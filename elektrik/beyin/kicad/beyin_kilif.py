#!/usr/bin/env python3
"""BEYİN KARTI kılıfları → beyin.pretty, ölçüler kilif.json. Araçlar ../../bolge/kicad/bolge_kilif.py'den; burada yalnız seçim ve çizilen dört kılıf var.
    $KICAD/Frameworks/Python.framework/Versions/Current/bin/python3 beyin_kilif.py $KICAD/SharedSupport/footprints"""
import os, sys
import pcbnew as pn
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(BU, '..', '..', 'bolge', 'kicad'))
import bolge_kilif as B
KUT = {k: B.KUT[k] for k in ('R0603', 'C0603', 'C0805', 'R1206', '1210', 'LED0603', '2410', 'SMB', 'SOT-23', 'SOIC-8', 'TSSOP-14', 'D6,3 SMD')}
KUT.update({'düğme': ('Button_Switch_SMD', 'SW_SPST_PTS810'), 'SSOP-8': ('Package_SO', 'SSOP-8_2.95x2.8mm_P0.65mm'), 'SOT-23-6': ('Package_TO_SOT_SMD', 'SOT-23-6'), 'SOT-223': ('Package_TO_SOT_SMD', 'SOT-223-3_TabPin2'), 'TO-252': ('Package_TO_SOT_SMD', 'TO-252-2'), 'Nano2 yuva': ('Fuse', 'Fuseholder_Littelfuse_Nano2_154x'),
            'VH 1x2 yatık': ('Connector_JST', 'JST_VH_S2P-VH_1x02_P3.96mm_Horizontal'), 'NF 2x4 yatık': ('Connector_Molex', B.NF + '105314-xx08_2x04_P2.50mm_Horizontal'), 'servo yatık': ('Connector_PinHeader_2.54mm', 'PinHeader_1x03_P2.54mm_Horizontal')})
PI_DAR = [n for n in range(1, 41) if n not in (2, 4, 6, 8, 9, 10, 14, 16, 18, 20, 25, 30, 34, 39)]      # boş uçlar: dar ped, aralarından akım geçer


ESKI = B.ozel


def ozel(kaynak):
    yield next(ESKI(kaynak)); c = B.cizgi; F, Y, S = pn.F_CrtYd, pn.F_Fab, pn.F_SilkS
    f = B.fp('Prog_1x6'); [B.pad(f, str(i + 1), 2.54 * i, 0, 1.6, 1.6, 1.0, pn.PAD_SHAPE_RECT if i == 0 else pn.PAD_SHAPE_CIRCLE) for i in range(6)]; c(f, F, .05, -1.05, -1.05, 13.75, 1.05); yield f
    # Pololu 5571 (25,4 × 25,4 mm), üstten; pimler sağ kenarda: 1,27 ve 3,81 mm, sıra aralığı 2,54, ilk sıra üst kenardan 6,35 mm (ürün sayfasındaki ölçü çizimi)
    f = B.fp('Pololu_5571')
    for i, (ic, dis) in enumerate((('PG', 'EN'), ('VRP',) * 2, ('VIN',) * 2, ('GND',) * 2, ('GND',) * 2, ('VOUT',) * 2)):
        for x, no in ((8.89, ic), (11.43, dis)): B.pad(f, no, x, -6.35 + 2.54 * i, 1.8, 1.8, 1.02)
    p = B.pad(f, '', -10.6, -10.6, 2.2, 2.2, 2.2); p.SetAttribute(pn.PAD_ATTRIB_NPTH); p.SetLayerSet(p.UnplatedHoleMask())      # titreşim: M2 naylon ayak
    c(f, F, .05, -12.95, -12.95, 12.95, 12.95); c(f, Y, .1, -12.7, -12.7, 12.7, 12.7); c(f, S, .15, -12.8, -12.8, 12.8, 12.8); yield f
    # Pi 5 başlığı, kartın ÜSTÜNDEN bakış: 1. pin sol alt (Pi'nin içine yakın sıra), 2. pin sol üst (dış sıra)
    f = B.fp('Pi_2x20')
    for n in range(1, 41): g = 1.35 if n in PI_DAR else 1.7; B.pad(f, str(n), 2.54 * ((n - 1) // 2), 0 if n % 2 else -2.54, g, g, 1.02, pn.PAD_SHAPE_RECT if n == 1 else pn.PAD_SHAPE_CIRCLE)
    c(f, F, .05, -1.1, -3.64, 49.36, 1.1); c(f, Y, .1, -1.27, -3.81, 49.53, 1.27); [c(f, S, .15, *q, pn.SHAPE_T_SEGMENT) for q in ((-1.4, 1.4, 1, 1.4), (-1.4, 1.4, -1.4, -1))]; yield f
    f = B.fp('Kopru_1x2'); [B.pad(f, str(i + 1), 1.3 * i, 0, 1.0, 1.5) for i in (0, 1)]; c(f, F, .05, -.7, -.95, 2.0, .95); yield f


B.BU, B.LIB, B.KUT, B.ozel = BU, os.path.join(BU, 'beyin.pretty'), KUT, ozel; B.FIS = {k for k, v in KUT.items() if v[0].startswith('Connector')}
B.OZEL = {'ESP32-S3-MINI-1': 'ESP32-S3-MINI-1', 'delik 1x6': 'Prog_1x6', 'Pololu 5571': 'Pololu_5571', 'Pi 2x20': 'Pi_2x20', 'köprü': 'Kopru_1x2'}
if __name__ == '__main__': B.main(sys.argv[1])
