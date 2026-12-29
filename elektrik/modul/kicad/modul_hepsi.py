#!/usr/bin/env python3
"""Modül kartlarını baştan üretir ve sınar: <kart>.kicad_pcb → KiCad denetimi (_drc.json) → bacak karşılaştırması → akım yolları (akim.json) → _on.png, _arka.png.
    python3 modul_hepsi.py /…/KiCad.app/Contents [KART …]          (yerleşim ya da yollar değişmişse önce modul_yer.py, modul_yol.py)
Kartlar birbirinden bağımsızdır, aynı anda en çok üçü koşar. Üretilmedi, uzman gözü bekliyor."""
import json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import modul_yer as Y
BU = Y.BU; H = Y.kopya('bolge_hepsi'); H.BU = BU; A = Y.kopya('bolge_akim'); A.RS['M'] = (.49, 1e6, 1e6, .49); A.RS['K'] = (.49, .98, .98, .49)      # 1 oz; M'de iç kat yok, K (kamera kartları) iç katı 0,5 oz
# kart → (ağ, kaynak, yükler A): netlist bütçesi
ISLER = {'PORT': [('CHG_P', 'PORT_FIS', {'X5': 3}), ('CHG_N', 'X5', {'PORT_FIS': 3}), *[(n, 'PORT_FIS', {'X5': .5}) for n in ('BAL_BP', 'BAL_B2', 'BAL_B1', 'BAL_BN')]], **{'YAN_' + z: [('V5_X3' + z, 'X3' + z, {'Y%s_LED' % z: 2.16}), ('GND', 'X3' + z, {'Y%s_LED' % z: 2.16})] for z in 'LR'}, 'MOTOR': [('V3_ANA', 'K_MOTOR', {'J_HALL': .005, 'U1': .01})], 'MODUL': [('V5', 'J_EK', {'J_MOD': .35})],
         'KAM_FIS': [('VBAT_PI', 'K_PI', {'U1:2': 1.6}), ('SW', 'L1', {'U1:8': 2.8}), ('V5_KAM', 'L1', {'J_KAMB': .8, 'K_KAM': 1.0, 'Q1:5': .5, 'Q2:5': .5}), ('V5_SAG', 'Q1', {'K_SAG': .5}), ('V5_ARKA', 'Q2', {'K_ARKA': .5}), ('GND', 'U1:7,9', {'J_KAMB': .8, 'K_KAM': 1.0, 'K_SAG': .5, 'K_ARKA': .5}), ('GND', 'K_PI', {'U1:7,9': 1.6})],
         'KAM_YUVA': [('V5_KY', 'K_KAM', {'Q1:5': .5, 'Q2:5': .5}), ('V5_ON', 'Q1', {'J_UST': .5}), ('V5_SOL', 'Q2', {'J_UST': .5}), ('GND', 'K_KAM', {'J_UST': 1.0})], 'KAM_UST': [('V5_ON', 'J_ALT', {'K_ON': .5}), ('V5_SOL', 'J_ALT', {'K_SOL': .5}), ('GND', 'J_ALT', {'K_ON': .5, 'K_SOL': .5})]}


def bir(K, ad):
    s = Y.kart(ad); kp, cli = K + '/Frameworks/Python.framework/Versions/Current/bin/python3', K + '/MacOS/kicad-cli'; kart = os.path.join(BU, s.dosya + '.kicad_pcb'); N = subprocess.DEVNULL
    def kos(*a, ses=None): subprocess.run(a, check=True, cwd=BU, stdout=ses, stderr=N if ses else None, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
    if not os.path.exists(kart[:-3] + 'pro'):                                 # kurallar ZONE_F'ninkiyle aynı
        p = json.loads(open(os.path.join(Y.BOLGE, 'zone_f.kicad_pro')).read().replace('zone_f', s.dosya)); yo, ar, vi, ma = s.KURAL; q = p['board']['design_settings']['rules']
        q.update(min_track_width=yo, min_clearance=ar, min_via_diameter=vi, min_through_hole_diameter=ma); [c.update(clearance=ar, track_width=yo, via_diameter=vi, via_drill=ma) for c in p['net_settings']['classes']]; json.dump(p, open(kart[:-3] + 'pro', 'w'), indent=2)
    with tempfile.TemporaryDirectory() as t:
        kos(kp, 'modul_kart.py', ad, t + '/pad.json'); iyi = H.sina(s, t + '/pad.json') & H.denetle(cli, kart, t + '/drc.json'); kos(kp, os.path.join(Y.BOLGE, 'bolge_dok.py'), kart, t + '/dok.json', ses=N); d = json.load(open(t + '/dok.json'))
    R = [dict(ag=i[0], kaynak=i[1], yuk=i[2], **A.yap(('K' if ad[:3] == 'KAM' else 'M', d[i[0]], i))) for i in ISLER.get(ad, [])]
    for r in R: print('  %-8s %-8s %.2f A  %.3f W  dış %s  delik %s  mV %s' % (ad, r['ag'], sum(r['yuk'].values()), r['W'], r['dis'], r['delik'], r['mV']))
    for yuz, cik in (('top', 'on'), ('bottom', 'arka')): kos(cli, 'pcb', 'render', '--side', yuz, '--quality', 'basic', '--use-board-stackup-colors', '-w', '1400', '-h', str(round(1400 * s.BOY / s.EN)), '-o', '%s_%s.png' % (s.dosya, cik), kart, ses=N)
    if os.path.exists(kart[:-3] + 'prl'): os.remove(kart[:-3] + 'prl')
    return ad, iyi, R


if __name__ == '__main__':
    K = sys.argv[1]; L = sys.argv[2:] or Y.ADLAR; yol = os.path.join(BU, 'akim.json'); eski = json.load(open(yol)) if os.path.exists(yol) else {}
    with ThreadPoolExecutor(3) as h: S = list(h.map(lambda ad: bir(K, ad), L))
    eski.update({ad: R for ad, _, R in S if R}); json.dump(eski, open(yol, 'w'), indent=0); print({ad: 'TEMİZ' if i else 'HATA' for ad, i, _ in S}); sys.exit(not all(i for _, i, _ in S))
