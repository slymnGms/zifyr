#!/usr/bin/env python3
"""PI ŞERİDİ kılıfları → serit.pretty, ölçüler kilif.json. Araçlar ../../bolge/kicad/bolge_kilif.py ve ../../beyin/kicad/beyin_kilif.py'den (aynı Pi başlığı, aynı RPH yongası).
    $KICAD/Frameworks/Python.framework/Versions/Current/bin/python3 serit_kilif.py $KICAD/SharedSupport/footprints"""
import os, sys
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(BU, '..', '..', 'beyin', 'kicad')]
import importlib.util
import beyin_kilif as Y
B = Y.B; _s = importlib.util.spec_from_file_location('asil_kilif', B.__file__); A = importlib.util.module_from_spec(_s); _s.loader.exec_module(A)      # beyin_kilif kendi seçimini B'ye yazar; asıl liste A'da
KUT = {k: A.KUT[k] for k in ('R0603', 'C0603', 'C0805', '1210', 'LED0603', 'SMB', 'SOT-23', 'SOIC-8', 'XAL7070', 'VQFN-HR-16')}
KUT.update({'SOT-23-6': Y.KUT['SOT-23-6'], '7343-31': ('Capacitor_Tantalum_SMD', 'CP_EIA-7343-31_Kemet-D'), 'NF 2x3 yatık': A.KUT['NF 2x3 L yatık']})
B.BU, B.LIB, B.KUT = BU, os.path.join(BU, 'serit.pretty'), KUT; B.FIS = {'NF 2x3 yatık'}; B.OZEL = {'Pi 2x20': 'Pi_2x20'}; _oz = B.ozel
def ozel(kaynak): yield from (f for f in _oz(kaynak) if f.GetFPID().GetUniStringLibItemName() == 'Pi_2x20')
B.ozel = ozel
if __name__ == '__main__': B.main(sys.argv[1])
