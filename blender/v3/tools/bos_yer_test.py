# -*- coding: utf-8 -*-
"""
bos_yer_test.py - katin sag seridindeki bos modul yeri gercekten bos mu, delikleri acik mi.

    /Applications/Blender.app/Contents/MacOS/Blender -b out/montaj.blend -P tools/bos_yer_test.py

Olcu: anchors.json -> kat.yedek. Kutuya hicbir parca girmez (hoparlor da: kutunun arkasinda durur); sekiz M2,5 insert yeri (levhayi boydan boya gecen pirinc; baski.py deligi ondan acar) yerinde. Sekiz delik baski/1-ilk-surus/deck_plate_*.stl icinde de acik ve cevresi malzeme. Hata varsa cikis kodu 1.
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT = os.environ.get('BAT_OUT') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'out')


def bul(d):
    if isinstance(d, dict):
        if isinstance(d.get('kat'), dict) and 'yedek' in d['kat']:
            return d['kat']['yedek']
        for v in d.values():
            r = bul(v)
            if r:
                return r


Y = bul(json.load(open(os.path.join(OUT, 'anchors.json'), encoding='utf-8')))
hata = []
if not Y:
    hata.append('anchors.json -> kat.yedek yok')
else:
    kay = 28.8 - bpy.data.objects['chassis_plate'].matrix_world.translation.y
    k = Y['kutu']
    lo, hi = Vector((k['x'][0], k['s'][0] - kay, k['z'][0] + .03)), Vector((k['x'][1], k['s'][1] - kay, k['z'][1]))
    kose = [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
    kutu = BVHTree.FromPolygons(kose, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    dg = bpy.context.evaluated_depsgraph_get()
    en = (99, '')
    for ob in bpy.data.collections['zifyr'].all_objects:
        if ob.type != 'MESH' or not ob.data.polygons or ob.name.startswith(('LED_', 'ground')):
            continue
        ev = ob.evaluated_get(dg)
        P = [ob.matrix_world @ v.co for v in ev.data.vertices]
        t = BVHTree.FromPolygons(P, [tuple(f.vertices) for f in ev.data.polygons])
        if t.overlap(kutu) or any(all(lo[i] < p[i] < hi[i] for i in range(3)) for p in P):
            hata.append('kutuya giren parca: ' + ob.name)
        elif ob.name != 'deck_plate':
            d = min((t.find_nearest(q)[3] for q in kose), default=99)
            en = min(en, (d, ob.name))
        if ob.name == 'deck_plate':
            for x in Y['x']:
                for s in Y['s']:
                    z = [p.z for p in P if abs((p - Vector((x, s - kay, p.z))).length - .17) < .01]
                    if not z or max(z) < k['z'][0] - .01 or min(z) > k['z'][0] - .29:
                        hata.append('insert yeri yok: x %.2f s %.2f' % (x, s))
    print('BOS YER %.0f x %.0f x %.0f mm; koselere en yakin parca %s, %.1f mm' % (*[10 * (hi[i] - lo[i]) for i in range(3)], en[1], en[0] * 10))


def raster(yol, h=.25):
    """Ustten izdusum: malzeme olan hucreler"""
    b = open(yol, 'rb').read()
    t = np.frombuffer(b[84:], dtype=np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]), count=int.from_bytes(b[80:84], 'little'))['v'][:, :, :2].astype(float)
    q = t
    lo_ = q.reshape(-1, 2).min(0) - 1
    n = np.ceil((q.reshape(-1, 2).max(0) + 1 - lo_) / h).astype(int)
    dolu = np.zeros(n, bool)
    for a in (q - lo_) / h:
        i0, i1 = np.floor(a.min(0)).astype(int), np.ceil(a.max(0)).astype(int) + 1
        X, Y_ = np.meshgrid(np.arange(i0[0], i1[0]) + .5, np.arange(i0[1], i1[1]) + .5, indexing='ij')
        k = [(a[(j + 1) % 3, 0] - a[j, 0]) * (Y_ - a[j, 1]) - (a[(j + 1) % 3, 1] - a[j, 1]) * (X - a[j, 0]) for j in range(3)]
        dolu[i0[0]:i1[0], i0[1]:i1[1]] |= ((k[0] >= 0) & (k[1] >= 0) & (k[2] >= 0)) | ((k[0] <= 0) & (k[1] <= 0) & (k[2] <= 0))
    return dolu


def delikler(yol, h=.25):
    """Boydan boya kapali cevreli delikler: (merkez mm, esdeger yaricap mm)"""
    d = np.pad(raster(yol, h), 1)
    gor, son = d.copy(), []
    for a in zip(*np.where(~d)):
        if gor[a]:
            continue
        gor[a], yig, k = True, [a], []
        while yig:
            i, j = yig.pop()
            k.append((i, j))
            for q in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if 0 <= q[0] < d.shape[0] and 0 <= q[1] < d.shape[1] and not gor[q]:
                    gor[q] = True
                    yig.append(q)
        son.append((np.mean(k, 0) * h, (len(k) * h * h / np.pi) ** .5))
    return son


def stl_delik(yol, nokta, r_bos=1.35, r_dolu=(2.3, 2.9), h=.25):
    """Baski dosyasinda delik takimi (nokta: x, s mm; parca tablada 90'ar derece donuk olabilir): ustten izdusumde (mm) her noktada r_bos ici bos, r_dolu halkasi malzeme. En iyi yerlesimdeki acik delik sayisi."""
    dolu = raster(yol, h)
    n = np.array(dolu.shape)
    en = 0
    m = int(np.ceil(r_dolu[1] / h)) + 1
    I, J = np.meshgrid(np.arange(-m, m + 1), np.arange(-m, m + 1), indexing='ij')
    R = np.hypot(I, J) * h
    P_ = np.pad(dolu, m)
    iyi = np.ones(n, bool)
    for i, j in zip(*np.where((R <= r_bos) | ((R >= r_dolu[0]) & (R <= r_dolu[1])))):
        iyi &= P_[i:i + n[0], j:j + n[1]] == (R[i, j] > r_bos)
    gen = np.zeros(n, int)                              # +- .25 mm yuvarlama payi
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            gen |= np.roll(np.roll(iyi, i, 0), j, 1)
    gen = gen > 0
    for c, s_ in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        N = np.array([(c * x - s_ * y, s_ * x + c * y) for x, y in nokta])
        say = np.zeros(n, int)
        for i, j in np.round((N - N.min(0)) / h).astype(int):
            if i < n[0] and j < n[1]:
                say[:n[0] - i, :n[1] - j] += gen[i:, j:]
        en = max(en, int(say.max()))
    return en


if Y:
    BASKI = os.path.join(os.path.dirname(OUT), '..', '..', 'baski', '1-ilk-surus')
    DOSYA = [os.path.join(BASKI, f) for f in sorted(os.listdir(BASKI)) if f.startswith('deck_plate')]
    SES = [q['p'] for q in json.load(open(os.path.join(OUT, 'anchors.json'), encoding='utf-8'))['elektronik']['kat']['somun'] if q['olcu'] == 'M2']
    say = {os.path.basename(f): stl_delik(f, [(10 * x, 10 * s) for x in Y['x'] for s in Y['s']]) for f in DOSYA}
    print('BASKI DOSYASI: bos modul yeri, 8 delikten acik olan', say)
    if max(say.values(), default=0) < 8:
        hata.append('baski dosyasinda 8 delikten en cok %d acik' % max(say.values(), default=0))
    ara = 10 * np.hypot(SES[0][0] - SES[1][0], SES[0][1] - SES[1][1])
    cift = {os.path.basename(f): sum(1 for i, (p, r) in enumerate(k) for q, t in k[:i] if abs(np.hypot(*(p - q)) - ara) < .3 and max(abs(r - 1.4), abs(t - 1.4)) < .2) for f in DOSYA for k in [delikler(f)]}
    print('BASKI DOSYASI: ses amfisi, aralarinda %.1f mm olan iki O2,8 delik' % ara, cift)
    if sum(cift.values()) < 1:
        hata.append('baski dosyasinda ses amfisinin iki deligi yok')
print('BOS_YER_TEST', 'KALDI' if hata else 'GECTI', *hata, sep='\n  ')
sys.stdout.flush()
os._exit(1 if hata else 0)
