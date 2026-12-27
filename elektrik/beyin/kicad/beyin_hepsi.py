#!/usr/bin/env python3
"""Kartı baştan üretir ve sınar: beyin.kicad_pcb → KiCad denetimi (beyin_drc.json) → bacak karşılaştırması → akım yolları (beyin_akim.json) → beyin_kart.png, beyin_arka.png, beyin_katlar.png.
    python3 beyin_hepsi.py /…/KiCad.app/Contents          (yerleşim ya da yollar değişmişse önce: beyin_yer.py, beyin_yol.py)"""
import json, os, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
import beyin_yer as Y
BU = Y.BU; s = Y.s; H = Y.kopya('bolge_hepsi'); H.BU = BU; A = Y.kopya('bolge_akim'); A.RS['B'] = (.49, .98, .98, .49)
# (ağ, kaynak, yükler A). Pil akımı 2S'in boş hâlinde 5 A çıkış için (beyin_devre.guc); lambalar BEC'ten.
ISLER = [('VBAT', 'J_PIL', {'F1': 4.1}), ('VBAT_F', 'F1', {'Q1': 4.1}), ('VIN', 'Q1', {'U1': 4.1}), ('V5_BUCK', 'U1', {'Q2': 5.0}), ('V5_PI', 'Q2', {'J_PI': 4.4, 'U3': .4, 'PTC1': .2}), ('V3', 'U3', {'U4': .35, 'J_EK': .05}), ('BEC', 'J_ESC', {'F2': 1.0}),
         ('GND', 'J_PIL', {'U1': 4.1}), ('GND', 'U1', {'J_PI': 4.4, 'U4': .4, 'J_EK': .2})]


def yap(a): return A.yap(a)


def akim(d):
    with ProcessPoolExecutor(3) as h: R = list(h.map(yap, [('B', d[i[0]], i) for i in ISLER]))
    for (ag, kay, yuk), r in zip(ISLER, R): print('%-8s %5.2f A %6.3f W  dış %-24s iç %-24s delik %s  mV %s' % (ag, sum(yuk.values()), r['W'], r['dis'], r['ic'], r['delik'], r['mV']))
    with open(os.path.join(BU, 'beyin_akim.json'), 'w') as f: json.dump([dict(ag=a, kaynak=k, yuk=y, **r) for (a, k, y), r in zip(ISLER, R)], f, indent=0)


KAT = """import runpy, sys, beyin_yer as Y
sys.modules['bolge_yer'] = Y.T; sys.argv = ['x', 'B', *sys.argv[1:]]; runpy.run_path(Y.BOLGE + '/bolge_katlar.py', run_name='__main__')"""
if __name__ == '__main__':
    K = sys.argv[1]; kp, cli = K + '/Frameworks/Python.framework/Versions/Current/bin/python3', K + '/MacOS/kicad-cli'; kos = lambda *a, ses=None: subprocess.run(a, check=True, cwd=BU, stdout=ses, stderr=ses, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}); kart = os.path.join(BU, 'beyin.kicad_pcb')
    with tempfile.TemporaryDirectory() as t:
        kos(kp, 'beyin_kart.py', t + '/pad.json'); iyi = H.sina(s, t + '/pad.json') & H.denetle(cli, kart, t + '/drc.json'); kos(kp, os.path.join(Y.BOLGE, 'bolge_dok.py'), kart, t + '/dok.json'); kos(sys.executable, '-c', KAT, t + '/dok.json', 'beyin_katlar.png'); akim(json.load(open(t + '/dok.json')))
    for yuz, ad in (('top', 'kart'), ('bottom', 'arka')): kos(cli, 'pcb', 'render', '--side', yuz, '--quality', 'basic', '--use-board-stackup-colors', '-w', '1500', '-h', '1640', '-o', 'beyin_%s.png' % ad, kart, ses=subprocess.DEVNULL)
    if os.path.exists(kart[:-3] + 'prl'): os.remove(kart[:-3] + 'prl')
    sys.exit(not iyi)
