# -*- coding: utf-8 -*-
"""
kutle.py - aracin agirligi ve agirlik merkezi (tahmin; arac henuz yapilmadi).

    /Applications/Blender.app/Contents/MacOS/Blender -b out/montaj.blend -P tools/kutle.py [-- --yaz]

Satin alinan parca: asagidaki SATIN tablosu. Basilan parca: baski/parcalar.json (dilimlenmis hacim). Kalani modeldeki hacim x malzeme.
Konum: parcanin modeldeki hacim merkezi. Birim g ve cm; x sol +, s burundan, z yerden. --yaz: out/kutle.json (rig.py'deki cg_h_m = 0,058 ile karsilastirmak icin).
Gercek arac: dort tekerin altina birer mutfak terazisi; olcum tarifi zifyr/konum-ve-hareket.md, "Agirlik".
"""
import collections
import json
import os
import re
import sys

import bmesh
import bpy
from mathutils import Vector

BURASI = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(os.path.dirname(os.path.dirname(BURASI)))
# (nesne adi kalibi, gram, not). Hepsi (T): tartilmadi; katalog degeri ya da benzer parca.
SATIN = [
    (r'^battery_lipo$', 400, '3S 5000 mAh LiPo'), (r'^motor_4074$', 370, 'motor 4274'), (r'^esc$', 150, 'ESC 150 A, fanli'),
    (r'^wheel_', 150, 'teker + lastik'), (r'^diff_(front|rear)$', 150, 'diferansiyel + kutu'), (r'^center_diff$', 90, 'orta diferansiyel + disli'),
    (r'^steering$', 90, 'direksiyon servosu + kollar'), (r'^shockb_', 45, 'amortisor govdesi'),
    (r'^ana_kart$', 150, 'kart + ESP32 modulu + iki 5 V modul + X0'), (r'^guc_karti$', 110, 'kart + F0 + X0 + XT60'),
    (r'^pi5$', 80, 'Pi 5 + sogutucu'), (r'^pi_serit$', 25, 'Pi seridi'), (r'^pi_5v$', 45, 'eski kurulum: 5 V modulu'),
    (r'^zone_F$', 45, ''), (r'^zone_R$', 50, ''), (r'^camera_', 30, 'USB kamera'), (r'^fan_emis$', 28, '50 x 15 fan'), (r'^gnss_modul$', 18, ''),
    (r'^port_karti$', 12, ''), (r'^yan_karti_', 10, ''), (r'^burun_karti$', 18, ''), (r'^estop_dugme$', 25, ''), (r'^park_[FRS]', 9, 'park sensoru'),
    (r'^kapak_f0$', 3.1, 'sigorta kapagi'), (r'^pil_kilif$', 2.5, 'pil ceketi'), (r'^(motor_bant|dif_logo|kanal_logo)$', .2, 'bant / cikartma'),
    (r'^on_bolme$', 16.0, 'alt on bolme, baski.py'), (r'^on_bolme_yan_', 1.0, 'alt on bolme yani, baski.py'),
    (r'^chassis_plate$', 368, 'aluminyum plaka, hacimden'), (r'^frame_tubes', None, 'karbon boru: hacim x 1,6'),
]
YOGUNLUK = [(r'^(kb_|fis_)', 3.0), (r'^vida', 7.8), (r'^frame_tubes', 1.6), (r'^(arm|ulink|knuckle|upright|body_post|side_guard)', 1.15), (r'^(led_|cob_|win_|cam_glass|isik)', 1.3)]
SASI_METAL = re.compile(r'^(dogbone|shockr|spring|tierod|shock_tower|center_shafts)_?')
ATLA = re.compile(r'^(ground|LED_|etk|sanal|zarf|alan)')


def hacim(ob, dg):
    ev = ob.evaluated_get(dg)
    bm = bmesh.new()
    bm.from_mesh(ev.to_mesh())
    bm.transform(ob.matrix_world)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    V, C = 0.0, Vector()
    for f in bm.faces:
        a, b, c = [v.co for v in f.verts]
        v = a.dot(b.cross(c)) / 6
        V += v
        C += v * (a + b + c) / 4
    P = [v.co for v in bm.verts]
    lo, hi = [Vector([m(p[i] for p in P) for i in range(3)]) for m in (min, max)]
    bm.free()
    c = C / V if abs(V) > 1e-3 else (lo + hi) / 2
    return abs(V), (c if all(lo[i] <= c[i] <= hi[i] for i in range(3)) else (lo + hi) / 2)


def hesapla():
    baski = collections.Counter()
    for p in json.load(open(os.path.join(KOK, 'baski', 'parcalar.json'), encoding='utf-8'))['parcalar']:
        baski[p['nesne']] += p['gram']
    dg = bpy.context.evaluated_depsgraph_get()
    oy = bpy.data.objects['chassis_plate'].matrix_world.translation.y
    R = []
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.hide_render or ATLA.search(ob.name) or not len(ob.data.polygons):
            continue
        v, c = hacim(ob, dg)
        n = ob.name
        g = next((q for k, q, _ in SATIN if re.search(k, n)), None)
        tur = 'satin'
        if g is None:
            g, tur = (baski[n], 'baski') if n in baski else (v * next((d for k, d in YOGUNLUK if re.search(k, n)), 2.7 if SASI_METAL.search(n) else 1.27 * .75), 'hacim')
        R.append(dict(ad=n, g=round(g, 1), x=round(c.x, 2), s=round(c.y - oy + 28.8, 2), z=round(c.z, 2), tur=tur))
    return R


def ozet(R):
    W = sum(r['g'] for r in R)
    cg = {k: sum(r['g'] * r[k] for r in R) / W for k in 'xsz'}
    t = {r['ad']: r for r in R}
    iz = t['wheel_FL']['x'] - t['wheel_FR']['x']
    on, arka = t['wheel_FL']['s'], t['wheel_RL']['s']
    return dict(kg=round(W / 1000, 2), x=round(cg['x'], 2), s=round(cg['s'], 2), z=round(cg['z'], 2),
                sol=round(50 + 100 * cg['x'] / iz, 1), on=round(100 * (arka - cg['s']) / (arka - on), 1),
                tur={k: round(sum(r['g'] for r in R if r['tur'] == k)) for k in ('satin', 'baski', 'hacim')})


if __name__ == '__main__':
    R = hesapla()
    o = ozet(R)
    print('KUTLE %.2f kg; agirlik merkezi x %+.2f, s %.2f, z %.2f cm; sol / sag %.1f / %.1f, on / arka %.1f / %.1f; %s' % (
        o['kg'], o['x'], o['s'], o['z'], o['sol'], 100 - o['sol'], o['on'], 100 - o['on'], o['tur']))
    for r in sorted(R, key=lambda r: -r['g'])[:25]:
        print('  %-20s %6.0f g  x %+6.2f  s %5.1f  z %5.1f  %s' % (r['ad'], r['g'], r['x'], r['s'], r['z'], r['tur']))
    if '--yaz' in sys.argv:
        json.dump(dict(ozet=o, parca=R), open(os.path.join(os.environ.get('BAT_OUT') or os.path.join(os.path.dirname(BURASI), 'out'), 'kutle.json'), 'w'), ensure_ascii=False, indent=0)
