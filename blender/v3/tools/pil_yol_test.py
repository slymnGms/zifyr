# -*- coding: utf-8 -*-
"""
pil_yol_test.py - gunluk pil cikisi: anchors.json -> pil_cikis_yolu, ag-ag olculur (out/montaj.blend uzerinde, -b).

    /Applications/Blender.app/Contents/MacOS/Blender -b out/montaj.blend -P tools/pil_yol_test.py

Aracin tamami takili (paneller, guverte, iskelet sasi ustunde); yalniz yolun 'kontrol' kapaklari acik. Her poz ve iki poz
arasindaki dort ara poz icin pil + kayis ile kalan butun parcalar arasindaki en kisa uzaklik (iki yonlu, yuzey 1.5 mm ornekli).
 1 yol       hic kesisme yok; pil tabladan kalktiktan sonra (aci >= 6 derece) sert parcalara >= 2 mm. Kablolar ayri yazilir.
 2 tutma     kayis ucunun ustunde D20 mm dusey kolon acik; cikista pilin on ucunun iki yaninda D18 mm parmak yeri.
 3 fisler    'once' listesindeki fislere ve X6'ya acik kaputtan iki parcali parmak yolu (D15 mm: 5 cm uc + kaputa kadar kol).
 4 mandal    yayli kiskac mandal 1,4 mm acilinca hicbir parcaya degmez (kapali halde tabla dudagindan gecisi 'yay' kaydiyla serbest).
Sonuc out/pil_yol_test.json; hata varsa cikis kodu 1.
"""
import json
import math
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = os.environ.get("BAT_OUT") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")
HL = 28.8 - bpy.data.objects['chassis_plate'].matrix_world.translation.y      # montaj.blend'de rig butun araci dingil ortasina 2,5 mm kaydirir
SINIR = 0.2
ADIM = 0.15
KABLO = re.compile(r'^(kb_|fis_|spiral_|klips_(?!pil))')


def P(p):
    return Vector((p[0], p[1] - HL, p[2]))


def ag(ob, dg):
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    M = ev.matrix_world
    v = np.array([tuple(M @ x.co) for x in me.vertices])
    me.calc_loop_triangles()
    t = np.array([tuple(x.vertices) for x in me.loop_triangles])
    ev.to_mesh_clear()
    return v, t


def ornekle(v, t, adim):
    out = [v]
    for a, b, c in v[t]:
        L = max(np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(c - b))
        k = max(1, int(L / adim) + 1)
        uv = np.array([(i / k, j / k) for i in range(k + 1) for j in range(k + 1 - i)])
        out.append(a + uv[:, :1] * (b - a) + uv[:, 1:] * (c - a))
    return np.concatenate(out)


def main():
    with open(os.path.join(OUT, "anchors.json"), encoding="utf-8") as f:
        Y = json.load(f)['pil_cikis_yolu']
    Y['p0'] = Y['pozlar'][0]['merkez']                   # pilin arka-alt kenari
    Y['pozlar'] = [dict(p=[a + b for a, b in zip(q['d'], q['merkez'])], aci=-q['aci']) for q in Y['pozlar']]
    k = bpy.data.objects["BAT_Kontrol"]
    for a, v in Y['kontrol'].items():
        k[a] = float(v)
    k.update_tag()
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    car = bpy.data.collections["zifyr"]
    obs = {ob.name: ob for ob in car.all_objects if ob.type == 'MESH' and len(ob.data.polygons) and not ob.name.startswith('LED_')}
    pil = Y['dugum']
    esnek = tuple(Y['esnek'])
    tabla = 'battery_tray'
    V, T, ad, isk = [], [], [], []
    n0 = 0
    adlar = []
    for n, ob in obs.items():
        if n in pil or n.startswith(esnek):
            continue
        v, t = ag(ob, dg)
        V.append(v)
        T.append(t + n0)
        n0 += len(v)
        ad += [len(adlar)] * len(t)
        adlar.append(n)
    V, T, ad = np.concatenate(V), np.concatenate(T), np.array(ad)
    kablo = np.array([bool(KABLO.match(a)) for a in adlar])
    # dusman ag: sert ve kablo ayri; ornekler pilin ulasabildigi hacimde
    lo, hi = np.array([-9.5, 14.0 - HL, 1.2]), np.array([0.5, 38.0 - HL, 34.0])
    tut = np.all(V[T].max(1) > lo, axis=1) & np.all(V[T].min(1) < hi, axis=1)
    T, ad = T[tut], ad[tut]
    agac, orn, orn_ad = {}, {}, {}
    for tur, m in (('sert', ~kablo[ad]), ('kablo', kablo[ad])):
        agac[tur] = (BVHTree.FromPolygons(V.tolist(), T[m].tolist()), ad[m])
        q, qa = [], []
        for tri, a in zip(V[T[m]], ad[m]):
            s = ornekle(tri, np.array([[0, 1, 2]]), ADIM)
            q.append(s)
            qa += [a] * len(s)
        q, qa = np.concatenate(q), np.array(qa)
        ic = np.all((q > lo) & (q < hi), axis=1)
        orn[tur], orn_ad[tur] = q[ic], qa[ic]
    pv, pt, n0 = [], [], 0
    for n in pil:
        v, t = ag(obs[n], dg)
        pv.append(v)
        pt.append(t + n0)
        n0 += len(v)
    sahip = np.concatenate([[n] * len(t) for n, t in zip(pil, pt)])
    pv, pt = np.concatenate(pv), np.concatenate(pt)
    yay = Y.get('yay') or {}
    ps = ornekle(pv, pt, ADIM)
    pbvh = BVHTree.FromPolygons(pv.tolist(), pt.tolist())
    plo, phi = pv.min(0) - 1.0, pv.max(0) + 1.0
    p0 = P(Y['p0'])

    def olc(p, aci):
        M = Matrix.Translation(P(p)) @ Matrix.Rotation(-math.radians(aci), 4, 'X') @ Matrix.Translation(-p0)
        R, tt_ = np.array(M.to_3x3()), np.array(M.translation)
        s = ps @ R.T + tt_
        pb = BVHTree.FromPolygons((pv @ R.T + tt_).tolist(), pt.tolist())
        r = {}
        for tur in ('sert', 'kablo'):
            b, bad = agac[tur]
            en = {}
            for i, j in pb.overlap(b):
                if yay and aci <= yay['aci'] + 1e-6 and sahip[i] == yay['parca'] and adlar[bad[j]] == yay['karsi']:
                    continue                         # yayli mandal: dudaktan esneyerek gecer (acilma payi 4. olcut)
                en[bad[j]] = 0.0
            for q in s:
                h = b.find_nearest(q, .6)
                if h[0] is not None and h[3] < en.get(bad[h[2]], 9):
                    en[bad[h[2]]] = h[3]
            y = (orn[tur] - tt_) @ R                       # ters donusum: pil duragan
            m = np.all((y > plo) & (y < phi), axis=1)
            for q, a in zip(y[m], orn_ad[tur][m]):
                if en.get(a, 9) == 0.0:
                    continue
                h = pbvh.find_nearest(q, .6)
                if h[0] is not None and h[3] < en.get(a, 9):
                    en[a] = h[3]
            r[tur] = {adlar[a]: d for a, d in en.items()}
        return r
    hata, satir = [], []
    ara = []
    for a, b in zip(Y['pozlar'], Y['pozlar'][1:]):
        for i in range(5):
            t = i / 5
            ara.append(([x + (y - x) * t for x, y in zip(a['p'], b['p'])], a['aci'] + (b['aci'] - a['aci']) * t, i == 0))
    ara.append((Y['pozlar'][-1]['p'], Y['pozlar'][-1]['aci'], True))
    enaz, enk = (9, ''), {}
    for p, aci, ana in ara:
        r = olc(p, aci)
        s = sorted((d, n) for n, d in r['sert'].items())
        kk = sorted((d, n) for n, d in r['kablo'].items())
        for d, n in kk:
            if d < SINIR and d < enk.get(n, 9):
                enk[n] = round(d, 3)
        satir.append(dict(aci=round(aci, 1), p=[round(c, 2) for c in p], sert=[[n, round(d * 10, 1)] for d, n in s[:3]], kablo=[[n, round(d * 10, 1)] for d, n in kk[:2]]))
        if ana:
            print("poz aci %4.1f s %5.2f z %5.2f  sert %s  kablo %s" % (aci, p[1], p[2], satir[-1]['sert'], satir[-1]['kablo']))
        for d, n in s:
            if d <= 0.0 and not (aci == 0 and n == tabla):
                hata.append("aci %.1f z %.1f: %s ile kesisiyor" % (aci, p[2], n))
            elif aci >= 6 and d < SINIR - 1e-3:
                hata.append("aci %.1f z %.1f: %s %.1f mm (>= 2.0 olmali)" % (aci, p[2], n, d * 10))
        if aci >= 6 and s and s[0][0] < enaz[0]:
            enaz = s[0]
    # ---------------------------------------------------------------- 2 tutma
    B, _ = agac['sert']
    Bk, _ = agac['kablo']

    def kapsul(a, b, r, kablolu=False):
        """a-b ekseninde r yaricapli parmak: en dar yerde kalan pay (cm)"""
        n = max(2, int((b - a).length / .2))
        en = 9.0
        for i in range(n + 1):
            q = a + (b - a) * (i / n)
            for bb in ((B, Bk) if kablolu else (B,)):
                h = bb.find_nearest(q, 3.0)
                if h[0] is not None:
                    en = min(en, h[3])
        return en - r
    ku = P(Y['tutma']['kayis_ucu'])
    pay = kapsul(ku + Vector((0, 0, .3)), ku + Vector((0, 0, 9.0)), 1.0)
    rap = dict(kayis_ustu_pay_mm=round(pay * 10, 1))
    if pay < 0:
        hata.append("kayis ucunun ustu kapali: %.1f mm eksik" % (-pay * 10))
    # pilin on ucu agizdan cikinca (cekisin 4 cm'inde) iki yanda parmak
    q = next(q for q in Y['pozlar'] if q['p'][2] >= Y['p0'][2] + 3.0)
    M = Matrix.Translation(P(q['p'])) @ Matrix.Rotation(-math.radians(q['aci']), 4, 'X') @ Matrix.Translation(-p0)
    v = pv
    x0, x1 = v[:, 0].min(), v[:, 0].max()
    s0, s1, z0, z1 = v[:, 1].min(), v[:, 1].max(), Y['p0'][2], Y['p0'][2] + 3.7
    for yan, x in (('dis', x0 - .95), ('ic', x1 + .95)):
        a = M @ Vector((x, s0 + 1.2, (z0 + z1) / 2))
        d = kapsul(a, a + Vector((0, 0, 6.0)), .9)
        rap['parmak_%s_pay_mm' % yan] = round(d * 10, 1)
        if d < 0:
            hata.append("pilin %s yaninda parmak yeri yok (%.1f mm eksik)" % (yan, -d * 10))
    # ---------------------------------------------------------------- 4 mandal: kollar sikilinca (tirnaklar 1,4 mm disari) dudaktan cikar ve cevreye degmez
    if yay:
        mv, mt = ag(obs[yay['parca']], dg)
        mv = mv.copy()
        xo, zb = (mv[:, 0].min() + mv[:, 0].max()) / 2, 4.27
        for i_, q in enumerate(mv):
            if abs(q[0] - xo) > .5:                      # kol: boyun yuksekligi cevresinde doner
                sg = 1 if q[0] > xo else -1
                mv[i_, 0] += sg * (.14 if q[2] < zb else -.14) * abs(q[2] - zb) / (zb - 1.8)
        mb = BVHTree.FromPolygons(mv.tolist(), mt.tolist())
        deg = {adlar[agac['sert'][1][j]] for _i, j in mb.overlap(agac['sert'][0])}
        rap['mandal_acik_pay_mm'] = round(min(agac['sert'][0].find_nearest(q, 3.0)[3] or 9 for q in ornekle(mv, mt, ADIM)) * 10, 1)
        if deg:
            hata.append("acilan mandal degiyor: %s" % sorted(deg))
    # ---------------------------------------------------------------- 3 fisler
    rng = np.random.RandomState(7)
    fisler = [f + '_B' for f in Y['once']] + ['X6_A', 'X7_B']
    rap['fis'] = {}
    for f in fisler:
        n = next((n for n in obs if re.match(r'^fis_[a-z]+_%s$' % f, n)), None)
        if n is None:
            continue
        fv, _ = ag(obs[n], dg)
        c = Vector(((fv.min(0) + fv.max(0)) / 2).tolist())
        en = (-9, None)
        for _i in range(6000):
            u = Vector(rng.normal(size=3)).normalized()
            uc = c + u * (max(np.abs((fv - np.array(c)) @ np.array(u))) + .8)        # parmak ucu fisin yanaginda
            d1 = Vector(rng.normal(size=3)).normalized()
            K = uc + d1 * 5.0
            if K.z < uc.z or not (-6.7 < K.x < 6.7) or K.y > 33.0 - HL:
                continue
            ust = Vector((rng.uniform(-6.0, 6.0), rng.uniform(18.0, 30.0) - HL, 15.0))
            m = kapsul(uc, K, .75)
            if m <= en[0]:
                continue
            m = min(m, kapsul(K, ust, .75))
            if m > en[0]:
                en = (m, [round(x, 1) for x in (uc.x, uc.y + HL, uc.z, K.x, K.y + HL, K.z, ust.x, ust.y + HL, ust.z)])
        rap['fis'][f] = dict(pay_mm=round(en[0] * 10, 1), yol=en[1])
        if en[0] < 0:
            hata.append("%s fisine acik kaputtan parmakla ulasilamiyor (%.1f mm eksik)" % (f, -en[0] * 10))
    rap.update(en_az_mm=round(enaz[0] * 10, 2), en_az_parca=enaz[1], kablo_2mm_alti={n: round(d * 10, 1) for n, d in enk.items()}, pozlar=satir, hatalar=hata, gecti=not hata)
    with open(os.path.join(OUT, "pil_yol_test.json"), "w", encoding="utf-8") as f:
        json.dump(rap, f, indent=1, ensure_ascii=False)
    print("tutma:", {a: b for a, b in rap.items() if 'pay' in a}, " fis:", rap['fis'])
    print("esnek kablolar (2 mm'den yakin):", rap['kablo_2mm_alti'])
    for h in hata[:25]:
        print("HATA:", h)
    print("PIL YOLU TESTI: %s (%d hata); %d poz, en dar %.1f mm (%s)" % ("GECTI" if not hata else "KALDI", len(hata), len(ara), enaz[0] * 10, enaz[1]))
    sys.stdout.flush()
    os._exit(1 if hata else 0)


main()
