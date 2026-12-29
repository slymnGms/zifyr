# -*- coding: utf-8 -*-
"""
hava_benzetim.py - kabin havasinin yollara dagilimi ve yerel sicaklik: 3 mm izgarada akis benzetimi (tahmin araci, olcum degil).

    Blender -b out/montaj.blend -P tools/hava_benzetim.py -- vokseller.npz        1) modeli izgaraya dok
    python3 tools/hava_benzetim.py vokseller.npz [perde ...] [--sen seyir]          2) perdesiz ve denenen perdeler, yan yana

Perde: 'yok' ya da deneme kutulari: ad=x0,x1,s0,s1,z0,z1[;x0,...]   (cm)
Panjurlu kapak: kutuya yedinci sayi 1 eklenir (ustu kapali, yanlari bir hucre dolu bir hucre bos, ici bos). Ana karttaki 5 V modullerinin kapagi:
    kapak=-1.4,2.4,25,30.4,9,11,1      sonuc satirlari dT_modul_5v, hiz_modul_5v
Cozucu hava_benzetim.c (kafes Boltzmann), clang ile gecici klasore derlenir. Isi kaynaklari ve debi havalandirma_hesap.py'den.

Sinirlar: ince kablolar ve 3 mm'den dar araliklar yok, fanin donmesi yok, duvarlar isi gecirmez, yercekimi (sicak hava yukselmesi) yok.
Kapali giris/cikis: giris kopru kanalinin agzi; cikis arka aks bolmesi (--on PA: on aks bolmesi de acik ve disaridan PA kadar basincli; duran arac 0, 4 m/s 4,6, 7 m/s 14). --q M3H: fan debisi elle. Mutlak sicakliklar +-%30 okunmali (T); secenekler arasi fark daha guvenilir.
Sonuclar havalandirma_hesap.py -> BENZETIM. BAT_IZGARA=.25: 2,5 mm izgara (iki adimda da ayni deger).
"""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

KLASOR = os.path.dirname(os.path.abspath(__file__))
H, HL = float(os.environ.get('BAT_IZGARA', .3)), 28.8                    # izgara (cm)
X, Y, Z = np.arange(-13.8, 13.81, H), np.arange(-15.6, 19.6, H), np.arange(1.5, 13.3, H)
HARIC = ('kb_', 'fis_', 'klips', 'spiral', 'vida', 'etk', 'ground', 'LED_', 'park_klips')            # akis icin cok ince / cizim yardimcisi
OLUK = {q['parca'] for q in json.load(open(os.path.join(KLASOR, '..', 'moduller.json')))['tutucular'] if 'kendi kablo olugu' in q['olcu']}      # tasiyiciyla tek baski oluklar klips_ adini tasir ama akisi keser: hesaba girer
KABUK = ('body', 'liner', 'frame', 'carrier', 'alt_', 'fin', 'kanal', 'deck', 'on_perde', 'on_bolme', 'kopru', 'fan_govdesi', 'win', 'led_', 'cob_')
DIS = ('body', 'liner', 'win', 'led_', 'cob_', 'fin', 'carrier', 'alt_', 'chassis')                    # hacmi disaridan ayiranlar


def dok(yol):
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    oy = 28.8 - HL + bpy.data.objects['chassis_plate'].matrix_world.translation.y                       # rig araci dingil ortasina kaydirir
    occ, adlar, kutu = np.zeros((len(X), len(Y), len(Z)), np.int16), [''], []
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.hide_render or ob.name.startswith(HARIC) and ob.name not in OLUK:
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        if not me or not me.polygons:
            continue
        P = [ob.matrix_world @ v.co - Vector((0, oy, 0)) for v in me.vertices]
        lo, hi = [min(p[i] for p in P) for i in range(3)], [max(p[i] for p in P) for i in range(3)]
        t = BVHTree.FromPolygons(P, [tuple(p.vertices) for p in me.polygons])
        adlar.append(ob.name)
        kutu.append(lo + hi)
        k, ince = len(adlar) - 1, ob.name.startswith(KABUK) or ob.name in OLUK
        I = [np.where((A >= lo[i] - H / 2) & (A <= hi[i] + H / 2))[0] for i, A in enumerate((X, Y, Z))]
        for a in I[0]:
            for b in I[1]:
                for c in I[2]:
                    p = Vector((X[a], Y[b], Z[c]))
                    r = t.find_nearest(p)
                    if r[0] is not None and (r[3] < H / 2 or (not ince and (p - r[0]).dot(r[1]) < 0)):
                        occ[a, b, c] = k
    np.savez_compressed(yol, occ=occ, adlar=np.array(adlar), kutu=np.array([[0.] * 6] + kutu))
    print('VOKSEL', occ.shape, len(adlar), 'nesne, kayma', round(oy, 3))


def hesap():
    sys.path.insert(0, KLASOR)
    import havalandirma_hesap as h
    return h


def alan(v, cikis_on=False, perde=None):
    """Hucre turleri: 0 hava, 1 kati, 2 giris, 3 cikis, 4 on aks bolmesi."""
    occ, N = v['occ'], [str(n) for n in v['adlar']]
    dis = np.array([n.startswith(DIS) for n in N])[occ] & (occ > 0)
    ust = np.flip(np.maximum.accumulate(np.flip(dis, 2), 2), 2)
    yan = np.maximum.accumulate(dis, 0) & np.flip(np.maximum.accumulate(np.flip(dis, 0), 0), 0)
    x, y = np.abs(X)[:, None, None], Y[None, :, None]
    t = (occ > 0).astype(np.uint8)
    t[~ust | (~yan & (x > 9.1)) | ((x > 9.1) & ((y < -9) | (y > 13)))] = 1                             # disarisi ve teker yuvalari
    j0, j1 = int(np.argmin(abs(Y + 13.4))), int(np.argmin(abs(Y - 18.8)))
    tunel = np.zeros_like(t, bool)                                                                       # fan cikisindan perdeye kopru kanali: giris onun basinda
    tunel[np.ix_(np.abs(X) < 2.62, Y < Y[j0] + .01, (Z > 6.5) & (Z < 10.93))] = True
    t[:, :j0 + 1], t[:, j1:], t[:, :, 0], t[:, :, -1], t[0], t[-1] = 1, 1, 1, 1, 1, 1
    t[tunel] = 0
    t[:, 0][tunel[:, 0]] = 2
    t[:, j1][(t[:, j1 - 1] == 0) & (Z[None] < 6.9)] = 3
    if cikis_on:
        t[:, j0][(t[:, j0 + 1] == 0) & (Z[None] < 6.2)] = 4
        for i, k in ((int(np.argmin(abs(X + 9.0))), 1), (int(np.argmin(abs(X - 9.0))), -1)):              # on teker yuvasi: s 15,6-19,4 arasi yanlari acik (z < 8,9), davlumbaz orayi kapatmiyor
            m = np.zeros(t.shape[1:], bool)
            m[np.ix_((Y + HL > 15.7) & (Y + HL < 19.4), Z < 8.9)] = True
            b = (Y + HL < 19.6)[:, None]
            t[i][(t[i] == 0) & b] = 1
            t[i][m & (t[i + k] == 0)] = 4
            for d in range(i - k, -1 if k > 0 else len(X), -k):
                t[d][(t[d] == 0) & b] = 1
    for x0, x1, s0, s1, z0, z1, *panjur in (perde if isinstance(perde, list) else []):
        if panjur:                                                                                         # panjurlu kapak: tavan + lamelli dort yan
            I = [np.where((A >= a - H / 2) & (A <= b + H / 2))[0] for A, a, b in ((X, x0, x1), (Y + HL, s0, s1), (Z, z0, z1))]
            t[np.ix_(I[0], I[1], I[2][-1:])] = 1
            for k in I[2][:-1][::-2]:
                t[np.ix_(I[0][[0, -1]], I[1], [k])] = 1
                t[np.ix_(I[0], I[1][[0, -1]], [k])] = 1
            continue
        t[np.ix_((X >= x0 - H / 2) & (X <= x1 + H / 2), (Y + HL >= s0 - H / 2) & (Y + HL <= s1 + H / 2), (Z >= z0) & (Z <= z1))] = 1
    g = t == 2                                                                                             # girisle baglantisi olmayan hava cepleri kati sayilir
    while True:
        y = komsu(g) & (t != 1)
        if (y | g).sum() == g.sum():
            break
        g |= y
    t[(t == 0) & ~g] = 1
    return t


def komsu(m):
    k = m.copy()
    for a in range(3):
        for d in (1, -1):
            k |= np.roll(m, d, a)
    return k


def kaynak(v, t, sen, h):
    """W haritasi: parcanin yuzeyine degen hava hucrelerine esit dagitilir."""
    N, S = [str(n) for n in v['adlar']], np.zeros(t.shape, np.float32)
    for adlar, w, kut in h.yerel_isi(sen):
        m = np.isin(v['occ'], [i for i, n in enumerate(N) if any(n.startswith(a) for a in adlar)])
        if kut:
            m &= (X >= kut[0])[:, None, None] & (X <= kut[1])[:, None, None] & (Y + HL >= kut[2])[None, :, None] & (Y + HL <= kut[3])[None, :, None]
        k = komsu(m) & (t == 0)
        if w and k.any():
            S[k] += w / k.sum()
        elif w:
            print('UYARI: kaynak yok', adlar)
    return S


def cekirdek(gecici):
    yol = os.path.join(gecici, 'hb')
    subprocess.check_call(['clang', '-O3', '-march=native', '-ffast-math', '-o', yol, os.path.join(KLASOR, 'hava_benzetim.c'), '-lm'])
    return yol


def baslat(hb, gecici, ad, t, S, q, adim=26000, u=.05, on_pa=0.0):
    A = (t == 2).sum() * (H * 1e-2) ** 2
    uf = q / 3600 / A
    olcek = max(uf / u, (2 * abs(on_pa) / 1.16) ** .5 / .10, 20.0)                                          # m/s, kafes hizi 1 icin
    dt = H * 1e-2 / olcek
    s = S * dt / (1.16 * 1005 * (H * 1e-2) ** 3)
    g, c = os.path.join(gecici, ad + '.g'), os.path.join(gecici, ad + '.c')
    with open(g, 'wb') as f:
        np.array(t.shape, np.int32).tofile(f)
        np.array([uf / olcek, 1e-3, .17, 1.4e-3, 3 * on_pa / 1.16 / olcek ** 2], np.float32).tofile(f)
        t.transpose(2, 1, 0).tofile(f)
        s.transpose(2, 1, 0).astype(np.float32).tofile(f)
    return subprocess.Popen([hb, g, c, str(adim)], stderr=subprocess.DEVNULL), c, olcek


def oku(c, bicim, olcek):
    d = np.fromfile(c, np.float32).reshape(5, *bicim[::-1]).transpose(0, 3, 2, 1)
    return dict(u=d[:3] * olcek, p=(d[3] - 1) / 3 * 1.16 * olcek ** 2, T=d[4])


def ozet(v, t, r, sen, h, q):
    """Yollarin payi (%), kattan asagi inen hava, yerel sicaklik farklari (giris havasina gore C)."""
    m3h = (H * 1e-2) ** 2 * 3600
    top = max(q, 1.0) / 100                                                                                 # fan durunca (q 0) paylar 1 m3/h'in yuzdesi olur
    o = {}
    k0 = int(np.argmin(abs(Z - 7.8)))
    for ad, a, b in (('sag', -99, -1.6), ('kart', -1.6, 7.6), ('sol', 7.6, 99)):
        f = [r['u'][1][(X >= a) & (X < b), j, k0:].sum() * m3h / top for j in range(len(Y)) if 23 <= Y[j] + HL <= 33]
        o['yol_' + ad] = round(float(np.mean(f)), 1)
    w = -r['u'][2][:, :, int(np.argmin(abs(Z - 7.2)))] * m3h / top
    y = Y + HL
    for ad, a, b, c, d in (('on_kenar', -99, 99, 0, 18.4), ('pil_agzi', -7.6, -1.5, 18.4, 37.5), ('sag_kenar', -99, -7.6, 18.4, 37.5), ('sol_kenar', 7.9, 99, 18.4, 37.5),
                           ('kart_altindan', -1.5, 7.9, 18.4, 37.5), ('arka', -99, 99, 37.5, 99)):
        o['inis_' + ad] = round(float(w[np.ix_((X >= a) & (X < b), (y >= c) & (y < d))].sum()), 1)
    N = [str(n) for n in v['adlar']]
    for ad, n in h.OLCUM.items():
        n, kut = n if isinstance(n, tuple) else (n, None)
        m = np.isin(v['occ'], [i for i, s in enumerate(N) if s.startswith(tuple(n))])
        if kut:
            m &= (X >= kut[0])[:, None, None] & (X <= kut[1])[:, None, None] & (Y + HL >= kut[2])[None, :, None] & (Y + HL <= kut[3])[None, :, None]
        k = komsu(komsu(komsu(m))) & ~komsu(m) & (t == 0)                                                    # yuzeyden 3-9 mm uzaktaki hava
        hiz = np.sqrt((r['u'] ** 2).sum(0))
        o['dT_' + ad], o['hiz_' + ad] = round(float(r['T'][k].mean()), 1), round(float(hiz[k].mean()), 2)
    g, c, on = t == 2, t == 3, t == 4
    o['dp_kabin_Pa'] = round(float(r['p'][g].mean() - r['p'][c].mean()), 2)
    o['dT_cikis'] = round(float((r['T'][c] * np.abs(r['u'][1][c])).sum() / np.abs(r['u'][1][c]).sum()), 1)
    vn = r['u'][1].copy()
    yan = on & (np.abs(X)[:, None, None] > 8.5) & (Y[None, :, None] > Y[0] + 2.4)
    vn[yan] = np.where(X[:, None, None] < 0, r['u'][0], -r['u'][0])[yan]                                    # + iceri
    vo = vn[on]                                                                                      # on acikliktan gecen: - disari (one), + iceri
    o['on_disari_%'], o['on_iceri_%'] = [round(float(k.sum() * m3h / top), 1) if on.any() else 0.0 for k in (np.maximum(-vo, 0), np.maximum(vo, 0))]
    o['dT_on_cikis'] = round(float((r['T'][on] * np.maximum(-vo, 0)).sum() / max(1e-9, np.maximum(-vo, 0).sum())), 1) if on.any() else 0.0
    return o


def main(a):
    h = hesap()
    sec = {k: a[a.index(k) + 1] for k in ('--sen', '--on', '--q') if k in a}
    sen, on_pa = sec.get('--sen', 'sert_surus'), float(sec['--on']) if '--on' in sec else None
    a = [q for i, q in enumerate(a) if not q.startswith('--') and (i == 0 or a[i - 1] not in sec)]
    v = np.load(a[0])
    v = {k: v[k] for k in v.files}
    q = h.hesap(h.model_alan())['fan'][0]['nokta'][sen]['q'] if '--q' not in sec else float(sec['--q'])
    isler, son = [], {}
    with tempfile.TemporaryDirectory() as g:
        hb = cekirdek(g)
        for i, p in enumerate(a[1:] or ['yok', 'model']):
            ad, _, k = p.partition('=')
            t = alan(v, on_pa is not None, [[float(x) for x in b.split(',')] for b in k.split(';')] if k else ad)
            isler.append((ad, t) + baslat(hb, g, 'i%d' % i, t, kaynak(v, t, sen, h), q, on_pa=on_pa or 0.0))
        for ad, t, is_, c, olcek in isler:
            assert is_.wait() == 0, ad + ': cozum dagildi'
            r = oku(c, t.shape, olcek)
            son[ad] = ozet(v, t, r, sen, h, q)
            if '--sakla' in sys.argv:
                np.savez_compressed('%s.%s.%s.npz' % (a[0][:-4], sen, ad), t=t, **r)
    print(json.dumps(dict(senaryo=sen, q=q, sonuc=son), ensure_ascii=False))
    for k in next(iter(son.values())):
        print('%-20s' % k + ''.join('%10s' % s[k] for s in son.values()))
    print(' ' * 20 + ''.join('%10s' % s[:9] for s in son))


if __name__ == '__main__':
    if 'bpy' in sys.modules or '-P' in sys.argv or '--python' in sys.argv:
        dok(sys.argv[sys.argv.index('--') + 1])
    else:
        main(sys.argv[1:])
