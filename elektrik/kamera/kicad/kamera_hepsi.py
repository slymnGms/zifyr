#!/usr/bin/env python3
"""Kartı baştan üretir ve sınar: kamera.kicad_pcb → KiCad denetimi (kamera_drc.json) → bacak karşılaştırması → akım yolları (kamera_akim.json) → kamera_kart.png, kamera_arka.png, kamera_katlar.png.
    python3 kamera_hepsi.py /…/KiCad.app/Contents          (yerleşim ya da yollar değişmişse önce: kamera_yer.py, kamera_yol.py)"""
import json, os, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
import kamera_yer as Y
BU = Y.BU; s = Y.s; H = Y.kopya('bolge_hepsi'); H.BU = BU; A = Y.kopya('bolge_akim'); A.RS['K'] = (.49, .98, .98, .49)
# (ağ, kaynak, yükler A). Dört kamera 0,5 A'dan; 12 V tarafı 9,9 V'ta (kamera_devre.guc)
ISLER = [('VBAT_PI', 'J_GUC', {'U2:2': 1.3}), ('SW', 'L1', {'U2:8': 2.2}), ('V5_KAM', 'L1', {'U4': .5, 'U5': .5, 'U6': .5, 'U7': .5, 'U3': .17}), ('V33', 'U3', {'U1': .17}), *[('V5_' + a, u, {f: .5}) for a, (f, _, u, _) in Y.D.KAMERA.items()],
         ('GND', 'U2:7', {'J_KAM': 1.5, 'J_ARKA': .5})]


def yap(a): return A.yap(a)


def akim(d):
    with ProcessPoolExecutor(3) as h: R = list(h.map(yap, [('K', d[i[0]], i) for i in ISLER]))
    for (ag, kay, yuk), r in zip(ISLER, R): print('%-8s %5.2f A %6.3f W  dış %-24s iç %-24s delik %s  mV %s' % (ag, sum(yuk.values()), r['W'], r['dis'], r['ic'], r['delik'], r['mV']))
    with open(os.path.join(BU, 'kamera_akim.json'), 'w') as f: json.dump([dict(ag=a, kaynak=k, yuk=y, **r) for (a, k, y), r in zip(ISLER, R)], f, indent=0)


KAT = """import runpy, sys, kamera_yer as Y
sys.modules['bolge_yer'] = Y.T; sys.argv = ['x', 'K', *sys.argv[1:]]; runpy.run_path(Y.BOLGE + '/bolge_katlar.py', run_name='__main__')"""
if __name__ == '__main__':
    K = sys.argv[1]; kp, cli = K + '/Frameworks/Python.framework/Versions/Current/bin/python3', K + '/MacOS/kicad-cli'; kos = lambda *a, ses=None: subprocess.run(a, check=True, cwd=BU, stdout=ses, stderr=ses, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}); kart = os.path.join(BU, 'kamera.kicad_pcb')
    with tempfile.TemporaryDirectory() as t:
        kos(kp, 'kamera_kart.py', t + '/pad.json'); iyi = H.sina(s, t + '/pad.json') & H.denetle(cli, kart, t + '/drc.json'); kos(kp, os.path.join(Y.BOLGE, 'bolge_dok.py'), kart, t + '/dok.json'); kos(sys.executable, '-c', KAT, t + '/dok.json', 'kamera_katlar.png'); akim(json.load(open(t + '/dok.json')))
    for yuz, ad in (('top', 'kart'), ('bottom', 'arka')): kos(cli, 'pcb', 'render', '--side', yuz, '--quality', 'high', '--use-board-stackup-colors', '-w', '1800', '-h', '1160', '-o', 'kamera_%s.png' % ad, kart, ses=subprocess.DEVNULL)
    if os.path.exists(kart[:-3] + 'prl'): os.remove(kart[:-3] + 'prl')
    sys.exit(not iyi)
