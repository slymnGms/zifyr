#!/usr/bin/env python3
"""Güç ağlarının direnci, en dar yeri ve en yüklü deliği: karttaki GERÇEK bakır, 0,2 mm ızgarada çözülür → zone_*_akim.json     python3 bolge_akim.py F|R dok.json

Çözücü ana/kicad/ana_akim.py ile aynı; burada bakır kalınlığı karta göre, kaynak ve yük tek tek bacak verilebilir ("U_5F:2,14"). Delik kaplaması 25 µm, 25 °C. Akımlar netlist bütçesidir (bolge_yer.AKIM); hepsi aynı anda. HESAPTIR, ölçüm ya da ısı benzetimi değildir."""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
BU = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [BU, os.path.join(BU, '..', '..', 'ana'), os.path.join(BU, '..', '..', 'ana', 'kicad')]
import ana_akim as A
RS = {'F': (.49, .98, .98, .49), 'R': (.245, .49, .49, .245)}                 # mΩ/kare: ZONE_F dış 1 oz iç 0,5 oz, ZONE_R dış 2 oz iç 1 oz
# (ağ, kaynak bacaklar, {yük bacakları: A}). Düşürücü girişi: V_çıkış × I / 0,9 / 9,9 V (3S pilin boş hali)
ISLER = {'F': [
    ('VBAT_F', 'X1', {'U_5F:2,14': 3.41, 'PTC1': .08}), ('U_5F_SW', 'L_U_5F', {'U_5F:16': 5.95}), ('V5_F', 'L_U_5F', {'F_L1': 4.2, 'F_E1': .8, 'F_E5': .15, 'U_3': .3, 'PTC2': .5}), ('V5_EKF', 'PTC2', {'F_EK': .5}), ('V3_F', 'L_U_3', {'U1': .33, 'U2': .07, 'X9': .01}), ('VPARK_F', 'PTC1', {'F_P%d' % i: .02 for i in (1, 2, 3, 4)}),
    ('GND', 'X1', {'U_5F:1,15': 3.41}), ('GND', 'U_5F:1,15', {'F_L1': 4.2, 'F_E1': .8, 'F_E5': .15, 'U1': .33, 'F_EK': .5})],
 'R': [
    ('VBAT_R', 'X2', {'U_5R:2,14': 3.84, 'U_6R:2,14': 2.95, 'PTC1': .08}), ('U_5R_SW', 'L_U_5R', {'U_5R:16': 6.7}), ('U_6R_SW', 'L_U_6R', {'U_6R:16': 4.3}), ('V5_R', 'L_U_5R', {'R_L4': 3.48, 'F_X4L': 1.2, 'F_X4R': 1.2, 'U_3': .3, 'PTC2': .5}), ('V5_EKR', 'PTC2', {'R_EK': .5}), ('V5_X4L', 'F_X4L', {'X4L': 1.2}), ('V5_X4R', 'F_X4R', {'X4R': 1.2}),
    ('V6_R', 'L_U_6R', {'R_E2': 2.0, 'R_E8': .7, 'X4L': .8, 'X4R': .8}), ('V3_R', 'L_U_3', {'U1': .33, 'U2': .07, 'R_TC': .01}), ('VPARK_R', 'PTC1', {'R_P%d' % i: .02 for i in (1, 2, 3, 4)}),
    ('GND', 'X2', {'U_5R:1,15': 3.84, 'U_6R:1,15': 2.95}), ('GND', 'U_5R:1,15', {'R_L4': 3.48, 'X4L': 1.2, 'X4R': 1.2, 'U1': .33, 'R_EK': .5}), ('GND', 'U_6R:1,15', {'R_E2': 2.0, 'R_E8': .7, 'X4L': .8, 'X4R': .8})]}


def yap(a):
    z, D, (ag, kay, yuk) = a; A.RS = RS[z]; D = dict(D); sec = {}
    for k in [kay, *yuk]:
        r, _, no = k.partition(':')
        if no: sec[r] = (k, set(no.split(',')))
    pad = []
    for p in D['pad']:                                                       # istenen bacaklar kendi adıyla; aynı parçanın öbür bacakları kaynak ya da yük değil
        if p[0] in sec: p = [sec[p[0]][0] if p[1] in sec[p[0]][1] else p[0] + ':-', *p[1:]]
        pad.append(p)
    D['pad'] = pad; return A.coz(D, (kay,), yuk)


if __name__ == '__main__':
    z = sys.argv[1]; d = json.load(open(sys.argv[2])); L = ISLER[z]
    with ProcessPoolExecutor(3) as h: R = list(h.map(yap, [(z, d[i[0]], i) for i in L]))
    print('%-8s %6s %7s  %-26s %-26s %s' % ('ağ', 'A', 'W', 'dış kat A/mm', 'iç kat A/mm', 'en yüklü delik A; düşüm mV'))
    for (ag, kay, yuk), r in zip(L, R): print('%-8s %6.2f %7.3f  %-26s %-26s %s %s' % (ag, sum(yuk.values()), r['W'], r['dis'], r['ic'], r['delik'], r['mV']))
    json.dump([dict(ag=ag, kaynak=kay, yuk=yuk, **r) for (ag, kay, yuk), r in zip(L, R)], open(os.path.join(BU, 'zone_%s_akim.json' % z.lower()), 'w'), indent=0)
