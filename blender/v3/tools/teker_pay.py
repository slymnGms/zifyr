# -*- coding: utf-8 -*-
"""Lastik payı: dört tekerleğin direksiyon × süspansiyon taramasında, tekerlekle birlikte oynamayan her parçaya en küçük aralık.

    Blender -b blender/v3/out/montaj.blend -P blender/v3/tools/teker_pay.py        (pay PAY_MM'den azsa çıkış kodu 1)

montaj_test.py aynı işi `tara` ile yapar (9. ölçüt). Lastik dişleri dönerken her açıya gelir: lastik yerine, eksenine göre döndürülmüş dış zarfı (her genişlikte
en büyük yarıçap) ölçülür. Zarf modeldeki lastiğin zarfıdır; hızla şişme, jant yalpası ve baskı toleransı içinde değildir, PAY_MM onlar için ayrılan yerdir.
Süspansiyon 0 = sürüş yüksekliği, 1 = tam sıkışma; modelde sarkma yok. Parça yüzeyi en çok ADIM aralıkla örneklenir."""
import os
import re
import sys

import bpy
import numpy as np

PAY_MM = 2.0
ADIM = .05                                                       # cm: yüzey örnek aralığı
YAKIN = 1.5                                                      # cm: bundan uzaktaki yüzeye bakılmaz
KOSE = ('FL', 'FR', 'RL', 'RR')
POZ = [(d, s) for s in (0.0, .25, .5, .75, 1.0) for d in (-1.0, -.5, 0.0, .5, 1.0)]
# tekerlekle birlikte oynayan ya da hazır şasinin kendi parçası olanlar: aralarındaki pay kitin işidir
KENDI = re.compile(r'^(wheel_|arm_|dogbone_|knuckle_|upright_|tierod_|ulink_|shock|spring_|hub|kingpin|antiroll|sway|diff_|center_|chassis_|steer|servo|LED_|ground)')


def _zarf(ob):
    """Tekerleğin döndürülmüş zarfı: [(eksen konumu, en büyük yarıçap)], yerel X ekseni."""
    v = np.array([tuple(p.co) for p in ob.data.vertices])
    kenar = np.array([tuple(e.vertices) for e in ob.data.edges])
    a, b = v[kenar[:, 0]], v[kenar[:, 1]]
    q = np.concatenate([a + (b - a) * t for t in np.linspace(0, 1, 9)])
    x, r = q[:, 0], np.hypot(q[:, 1], q[:, 2])
    s = np.linspace(x.min(), x.max(), 41)
    i = np.clip(((x - s[0]) / (s[1] - s[0])).round().astype(int), 0, 40)
    m = np.zeros(41)
    np.maximum.at(m, i, r)
    return np.array([(s[0], 0.0)] + list(zip(s, m)) + [(s[-1], 0.0)])


def _ornek(ucgen):
    """Üçgenlerin yüzeyinde ADIM aralıklı noktalar."""
    out = [ucgen.reshape(-1, 3)]
    L = np.max(np.linalg.norm(ucgen - np.roll(ucgen, 1, 1), axis=2), 1)
    n = np.maximum(1, np.ceil(L / ADIM).astype(int))
    for k in np.unique(n):
        t = ucgen[n == k]
        ij = np.array([(i, j) for i in range(k + 1) for j in range(k + 1 - i)], float) / k
        out.append((t[:, None, 0] + (t[:, None, 1] - t[:, None, 0]) * ij[None, :, :1] + (t[:, None, 2] - t[:, None, 0]) * ij[None, :, 1:]).reshape(-1, 3))
    return np.concatenate(out)


def _uzak(z, x, r):
    """(x, r) noktalarının zarf çizgisine uzaklığı; zarfın içindeyse eksi (cm)."""
    en = np.full(len(x), 9.0)
    for (x0, r0), (x1, r1) in zip(z, z[1:]):
        d = np.array((x1 - x0, r1 - r0))
        L2 = d @ d
        if L2 < 1e-12:
            continue
        t = np.clip(((x - x0) * d[0] + (r - r0) * d[1]) / L2, 0, 1)
        en = np.minimum(en, np.hypot(x - x0 - t * d[0], r - r0 - t * d[1]))
    ic = (x > z[0][0]) & (x < z[-1][0]) & (r < np.interp(x, z[1:-1, 0], z[1:-1, 1]))
    return np.where(ic, -en, en)


def _kes(u, lo, hi):
    """Yalnız kutuya yakın üçgenler; büyükse küçültülür ki örnek sayısı şişmesin."""
    for _ in range(12):
        u = u[np.all(u.max(1) > lo, 1) & np.all(u.min(1) < hi, 1)]
        if not len(u):
            return u
        kn = np.linalg.norm(u - np.roll(u, 1, 1), axis=2)
        b = kn.max(1) > .8
        if not b.any():
            return u
        t, i = u[b], np.argmax(kn[b], 1)                         # en uzun kenar i-1 → i ikiye bölünür
        n = np.arange(len(t))
        p, q, w = t[n, i - 1], t[n, i], t[n, (i + 1) % 3]
        o = (p + q) / 2
        u = np.concatenate([u[~b], np.stack([p, o, w], 1), np.stack([o, q, w], 1)])
    return u


def tara(nesneler, pozlar=POZ):
    """nesneler: {ad: nesne}. Döner: {(köşe, parça): (mm, direksiyon, süspansiyon, (x, y, z))}; eksi değer iç içe demektir."""
    k = bpy.data.objects['BAT_Kontrol']
    ad = ('steer',) + tuple('susp_' + c.lower() for c in KOSE)
    eski = {a: k[a] for a in ad}

    def poz(d, s):
        k['steer'] = float(d)
        for a in ad[1:]:
            k[a] = float(s)
        k.update_tag()
        bpy.context.view_layer.update()
        return bpy.context.evaluated_depsgraph_get()
    z = {c: _zarf(bpy.data.objects['wheel_' + c]) for c in KOSE}
    M = {}
    for p in pozlar:
        dg = poz(*p)
        for c in KOSE:
            M[c, p] = np.array(bpy.data.objects['wheel_' + c].evaluated_get(dg).matrix_world)
    dg = poz(0, 0)
    en = {}
    kutu = {}
    for c in KOSE:
        R = np.hypot(np.abs(z[c][:, 0]).max(), z[c][:, 1].max()) + YAKIN
        o = np.array([M[c, p][:3, 3] for p in pozlar])
        kutu[c] = (o.min(0) - R, o.max(0) + R)
    for n, ob in nesneler.items():
        if KENDI.match(n) or not ob.data.polygons:
            continue
        W = np.array(ob.evaluated_get(dg).matrix_world)
        v = np.array([tuple(q.co) for q in ob.data.vertices]) @ W[:3, :3].T + W[:3, 3]
        if not any(np.all(v.max(0) > a) and np.all(v.min(0) < b) for a, b in kutu.values()):
            continue
        ob.data.calc_loop_triangles()
        u = v[np.array([tuple(t.vertices) for t in ob.data.loop_triangles])]
        for c in KOSE:
            uk = _kes(u, *kutu[c])
            if not len(uk):
                continue
            q = _ornek(uk)
            for p in pozlar:
                m = M[c, p]
                e = m[:3, :3] / np.linalg.norm(m[:3, :3], axis=0)
                y = (q - m[:3, 3]) @ e
                r = np.hypot(y[:, 1], y[:, 2])
                yak = (r < z[c][:, 1].max() + YAKIN) & (y[:, 0] > z[c][0][0] - YAKIN) & (y[:, 0] < z[c][-1][0] + YAKIN)
                if not yak.any():
                    continue
                d = _uzak(z[c], y[yak, 0], r[yak])
                i = int(np.argmin(d))
                if (c, n) not in en or d[i] * 10 < en[c, n][0]:
                    en[c, n] = (float(d[i] * 10), p[0], p[1], tuple(float(w) for w in q[yak][i]))
    for a, w in eski.items():
        k[a] = w
    k.update_tag()
    bpy.context.view_layer.update()
    return en


if __name__ == '__main__':
    HL = 28.8 - bpy.data.objects['chassis_plate'].matrix_world.translation.y
    nes = {o.name: o for c in bpy.data.collections['zifyr'].children if c.name[:1].isdigit() for o in c.all_objects if o.type == 'MESH'}
    en = tara(nes)
    kotu = 0
    for (c, n), (mm, d, s, p) in sorted(en.items(), key=lambda q: q[1][0]):
        if mm < 5:
            print('LASTIK %s %-28s %6.2f mm  direksiyon %+.2f  süspansiyon %.2f  x %.1f s %.1f z %.1f%s' % (c, n, mm, d, s, p[0], p[1] + HL, p[2], '  <--' if mm < PAY_MM else ''))
        kotu += mm < PAY_MM
    print('TABLO en küçük aralık, mm      sürüş yüksekliği            yarım sıkışma               tam sıkışma')
    tb = {(d, s): tara(nes, [(d, s)]) for d in (-1.0, 0.0, 1.0) for s in (0.0, .5, 1.0)}
    for c in KOSE:
        for d in (-1.0, 0.0, 1.0):
            h = [min(((q[0], n) for (k_, n), q in tb[d, s].items() if k_ == c), default=(99, '-')) for s in (0.0, .5, 1.0)]
            print('TABLO %s direksiyon %+d  %s' % (c, d, '  '.join('%5.1f %-20s' % q for q in h)))
    print('LASTIK PAYI: %s (en az %.1f mm)' % ('KALDI (%d)' % kotu if kotu else 'GEÇTİ', PAY_MM))
    sys.stdout.flush()
    if kotu:
        os._exit(1)
