"""Aksesuarlarin dayandigi arac olculeri: modelden okunur, src/aksesuar_olcu.json'a yazilir (cm; x sol +, y burundan kuyruga, z yerden).
Kullanim: Blender -b out/montaj.blend -P tools/aksesuar_olc.py        (once tools/kutle.py -- --yaz: agirlik merkezi)
Model degisince yeniden kosulur; tools/aksesuar_test.py kayitli olcuyu modelle karsilastirir."""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

BURASI = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.join(BURASI, '..')
sys.path[:0] = [os.path.join(V3, 'src'), os.path.join(V3, '..', '..', 'notlar', 'modlar')]
YOL = os.path.join(V3, 'src', 'aksesuar_olcu.json')


def parcalar():
    return [x for x in bpy.data.collections['zifyr'].all_objects if x.type == 'MESH' and x.data.polygons and not x.name.startswith(('LED', 'rig_'))]


def noktalar(x):
    n = np.empty(len(x.data.vertices) * 3)
    x.data.vertices.foreach_get('co', n)
    m = np.array(x.matrix_world)
    return n.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]


def en_dar(p):
    """Noktalarin en dar yonlu kutusu (buyukten kucuge uc kenar): panelin rafta kapladigi yer."""
    en = None
    yon = np.array([(np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b)) for a in np.radians(range(0, 180, 6)) for b in np.radians(range(-90, 91, 6))])
    k = np.argmin(np.ptp(p @ yon.T, axis=0))
    n = yon[k]
    u = np.cross(n, (0, 0, 1) if abs(n[2]) < .9 else (1, 0, 0))
    u /= np.linalg.norm(u)
    w = np.cross(n, u)
    for a in np.radians(range(0, 90, 3)):
        q = (np.ptp(p @ (u * np.cos(a) + w * np.sin(a))), np.ptp(p @ (w * np.cos(a) - u * np.sin(a))))
        if en is None or q[0] * q[1] < en[0] * en[1]:
            en = q
    return [round(float(c), 2) for c in (*sorted(en, reverse=True), np.ptp(p @ n))]


def olc():
    P = {x.name: noktalar(x) for x in parcalar()}
    kutu = lambda ad: [[round(float(c), 3) for c in f(P[ad], axis=0)] for f in (np.min, np.max)]          # noqa: E731
    d = {'zarf': [[round(float(f(p[:, i].min() if f is min else p[:, i].max() for p in P.values())), 2) for i in range(3)] for f in (min, max)]}
    d['teker'] = {}
    for k in ('FL', 'RL'):
        a, b = kutu('wheel_' + k)
        d['teker'][k] = dict(r=round((b[2] - a[2]) / 2, 3), x=[a[0], b[0]], y=round((a[1] + b[1]) / 2, 3))
    d['sasi'] = kutu('chassis_plate')
    # sasiye giren vidalar: alt kizak (4) ve ceki yuvasi (2); basin merkezi
    v = {}
    for ad, p in P.items():
        if ad.startswith(('vida_kizak', 'vida_ceki')):
            v[ad] = [round(float((p[:, i].min() + p[:, i].max()) / 2), 3) for i in range(2)]
    d['vida'] = v
    d['somun_ust'] = {k: kutu(k)[1][2] for k in ('kizak_somun_on', 'ceki_yuva')}
    bv = {x.name: BVHTree.FromPolygons([Vector(c) for c in P[x.name]], [tuple(f.vertices) for f in x.data.polygons]) for x in parcalar()}

    def ilk(o_, yon):
        en = None
        for ad, t in bv.items():
            h = t.ray_cast(Vector(o_), Vector(yon), 80)
            if h[0] is not None and (en is None or h[3] < en[0]):
                en = (h[3], ad, h[0])
        return en
    # kamera pencereleri: camin gorundugu acik alan ve cerceve yuzune gore derinlik
    for ad, yon, z0 in (('cam_glass_front', 1, 4.0), ('cam_glass_rear', -1, 7.4)):
        gor = lambda x, z: ilk((x, -45 * yon, z), (0, yon, 0))                                              # noqa: E731
        cam = lambda x, z: gor(x, z)[1] == ad                                                                # noqa: E731
        zs = [z for z in np.arange(z0, z0 + 2.6, .02) if cam(0, z)]
        yari = lambda z: round(float(max(x for x in np.arange(0, 2.6, .02) if cam(x, z))), 2)            # noqa: E731
        d[ad] = dict(z=[round(float(zs[0]), 2), round(float(zs[-1]), 2)], x=[yari(zs[0] + .01), yari(zs[-1] - .01)], cam_y=[round(float(gor(0, z)[2].y), 3) for z in (zs[0], zs[-1])])
    # tasima kapaklarinin izledigi dis cizgi: |x| <= 1,8 seridinin en disi
    X = np.arange(0, 1.81, .3)
    dis = lambda yon, z: max((-yon * h[2].y for h in (ilk((x, -45 * yon, z), (0, yon, 0)) for x in X) if h), default=None)      # noqa: E731
    d['burun'] = [[round(float(z), 2), round(-dis(1, z), 3)] for z in np.arange(1.0, 7.6, .1) if dis(1, z)]
    d['kuyruk'] = [[round(float(z), 2), round(dis(-1, z), 3)] for z in np.arange(7.0, 10.6, .1)]
    d['kuyruk_ust'] = [[round(float(y), 2), round(max(ilk((x, y, 30), (0, 0, -1))[2].z for x in X), 3)] for y in np.arange(22.0, 24.81, .2)]
    d['burun_alt'] = round(min(ilk((x, y, -9), (0, 0, 1))[2].z for x in X for y in (-28.7, -28.2, -27.7)), 3)
    k = os.path.join(V3, 'out', 'kutle.json')
    d['kutle'] = json.load(open(k))['ozet']
    # kit panelleri (notlar/modlar/kitler.py): taslak parcalarin en dar kutulari
    import kitler
    d['kit'] = {ad: {p: en_dar(np.asarray(vv, float)) for p, _m, vv, _f in kitler.kit(ad)} for ad in ('guc', 'hiz', 'gizlilik')}
    return d


if __name__ == '__main__':
    d = olc()
    open(YOL, 'w').write(json.dumps(d, ensure_ascii=False, indent=1))
    print('OLCU yazildi', YOL)
