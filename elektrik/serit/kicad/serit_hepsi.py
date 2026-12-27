#!/usr/bin/env python3
"""Kartı baştan üretir ve sınar: serit.kicad_pcb → KiCad denetimi (serit_drc.json) → bacak karşılaştırması → akım yolları (serit_akim.json) → serit_kart.png, serit_arka.png, serit_katlar.png.
    python3 serit_hepsi.py /…/KiCad.app/Contents          (yerleşim ya da yollar değişmişse önce: serit_yer.py, serit_yol.py)"""
import json, os, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
import serit_yer as Y
BU = Y.BU; s = Y.s; H = Y.kopya('bolge_hepsi'); H.BU = BU; A = Y.kopya('bolge_akim'); A.RS['S'] = (.245, .49, .49, .245)
# (ağ, kaynak, yükler A). Pi 5 A çekerken (bütçe 4 A); 12 V tarafı 9,9 V'ta (serit_devre.guc)
ISLER = [('VBAT_PI', 'K_BEYIN', {'U1:2,14': 2.8}), ('U1_SW', 'L1', {'U1:16': 5.0}), ('V5_BUCK', 'L1', {'Q1': 5.0}), ('V5_PI', 'Q1', {'J_PI': 5.0}), ('GND', 'K_BEYIN', {'U1:1,15': 2.8}), ('GND', 'U1:1,15', {'J_PI': 5.0})]


def yap(a): return A.yap(a)


def akim(d):
    with ProcessPoolExecutor(3) as h: R = list(h.map(yap, [('S', d[i[0]], i) for i in ISLER]))
    for (ag, kay, yuk), r in zip(ISLER, R): print('%-8s %5.2f A %6.3f W  dış %-24s iç %-24s delik %s  mV %s' % (ag, sum(yuk.values()), r['W'], r['dis'], r['ic'], r['delik'], r['mV']))
    with open(os.path.join(BU, 'serit_akim.json'), 'w') as f: json.dump([dict(ag=a, kaynak=k, yuk=y, **r) for (a, k, y), r in zip(ISLER, R)], f, indent=0)


KAT = """import runpy, sys, serit_yer as Y
sys.modules['bolge_yer'] = Y.T; sys.argv = ['x', 'S', *sys.argv[1:]]; runpy.run_path(Y.BOLGE + '/bolge_katlar.py', run_name='__main__')"""
if __name__ == '__main__':
    K = sys.argv[1]; kp, cli = K + '/Frameworks/Python.framework/Versions/Current/bin/python3', K + '/MacOS/kicad-cli'; kos = lambda *a, ses=None: subprocess.run(a, check=True, cwd=BU, stdout=ses, stderr=ses, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}); kart = os.path.join(BU, 'serit.kicad_pcb')
    with tempfile.TemporaryDirectory() as t:
        kos(kp, 'serit_kart.py', t + '/pad.json'); iyi = H.sina(s, t + '/pad.json') & H.denetle(cli, kart, t + '/drc.json'); kos(kp, os.path.join(Y.BOLGE, 'bolge_dok.py'), kart, t + '/dok.json'); kos(sys.executable, '-c', KAT, t + '/dok.json', 'serit_katlar.png'); akim(json.load(open(t + '/dok.json')))
    for yuz, ad in (('top', 'kart'), ('bottom', 'arka')): kos(cli, 'pcb', 'render', '--side', yuz, '--quality', 'high', '--zoom', '2', '--use-board-stackup-colors', '-w', '1800', '-h', '840', '-o', 'serit_%s.png' % ad, kart, ses=subprocess.DEVNULL)
    if os.path.exists(kart[:-3] + 'prl'): os.remove(kart[:-3] + 'prl')
    sys.exit(not iyi)
