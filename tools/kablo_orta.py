"""Kabloların gerçek yolu: modeldeki her kablonun orta çizgisi → assets/model/zifyr_v3.json "kablo".

web_model.py kendi akışında çağırır. Yalnız bu bölümü yenilemek için (modeli okur, yazmaz):
    blender -b blender/v3/out/montaj.blend --python-exit-code 1 -P tools/kablo_orta.py

Tanı, laptop paneli ve iPhone uygulaması akımı ve CAN hattını bu yolla çizer; elle nokta verilmez.
Kayıt: kod → {a, b: uçlardaki parça, p: a'dan b'ye noktalar}. Koordinat GLB'ninki: x sol, y yukarı, z burun, cm."""
import heapq
import json
import os
import re
import sys
import numpy as np

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
ARA, SAPMA = 0.6, 0.06            # cm: örnek aralığı, düz sayılan yerdeki en büyük sapma


def uzaklik(kom, bas):
    """Yüzey üstünden uzaklık (Dijkstra)."""
    d, y = {bas: 0.0}, [(0.0, bas)]
    while y:
        u, i = heapq.heappop(y)
        if u > d[i]:
            continue
        for j, w in kom[i]:
            if u + w < d.get(j, 1e9):
                d[j] = u + w
                heapq.heappush(y, (u + w, j))
    return d


def orta(v, kenar):
    """Boru ağlarının ortak orta çizgisi. Demetteki her tel ayrı ağdır; kısa ağlar (bağ, etiket) sayılmaz."""
    u, ix = np.unique(np.round(v, 3), axis=0, return_inverse=True)
    ix = ix.reshape(-1)
    kom = [[] for _ in u]
    for a, b in ix[np.asarray(kenar)]:
        if a != b:
            w = float(np.linalg.norm(u[a] - u[b]))
            kom[a].append((b, w))
            kom[b].append((a, w))
    gor, teller = set(), []
    for i in range(len(u)):
        if i in gor:
            continue
        d = uzaklik(kom, i)
        gor.update(d)
        if len(d) < 8:
            continue
        d = uzaklik(kom, max(d, key=d.get))
        teller.append((max(d.values()), d))
    en = max(t[0] for t in teller)
    n, toplam = max(3, int(round(en / ARA)) + 1), []
    for boy, d in teller:
        if boy < en * .6:
            continue
        k, t = np.array(list(d)), np.array(list(d.values())) / boy
        # halkalar kesik kesik durur: her halkanın ağırlık merkezi bulunur, sonra eşit aralıkla okunur
        kutu = np.minimum((t * max(2, int(boy / .35))).astype(int), max(2, int(boy / .35)) - 1)
        s = np.unique(kutu)
        m, tt = np.array([u[k[kutu == q]].mean(0) for q in s]), np.array([t[kutu == q].mean() for q in s])
        for x, z in ((0, 1), (-1, -2)):         # uçtaki halka iki kutuya bölünürse yarım halkanın ortası çengel yapar: ikisi birleşir
            if len(m) > 4 and np.linalg.norm(m[x] - m[z]) < .7:
                w = [(kutu == s[x]).sum(), (kutu == s[z]).sum()]
                m[z], tt[z] = np.average([m[x], m[z]], 0, w), np.average([tt[x], tt[z]], 0, w)
                m, tt, s = np.delete(m, x, 0), np.delete(tt, x), np.delete(s, x)
        yak = np.linalg.norm(np.diff(m, axis=0), axis=1) < .8
        ic = np.where(yak[:-1] & yak[1:])[0] + 1
        m[ic] = (m[ic - 1] + 2 * m[ic] + m[ic + 1]) / 4
        tt = (tt - tt[0]) / (tt[-1] - tt[0])
        c = np.stack([np.interp(np.linspace(0, 1, n), tt, m[:, e]) for e in range(3)], 1)
        if toplam and np.linalg.norm(c[0] - toplam[0][0]) + np.linalg.norm(c[-1] - toplam[0][-1]) > np.linalg.norm(c[-1] - toplam[0][0]) + np.linalg.norm(c[0] - toplam[0][-1]):
            c = c[::-1]
        toplam.append(c)
    return np.mean(toplam, 0)


def seyrelt(p):
    """Douglas-Peucker"""
    if len(p) < 3:
        return p
    a, b = p[0], p[-1]
    t = np.clip(((p - a) @ (b - a)) / max(1e-9, (b - a) @ (b - a)), 0, 1)
    s = np.linalg.norm(p - a - t[:, None] * (b - a), axis=1)
    i = int(s.argmax())
    return np.array([a, b]) if s[i] < SAPMA else np.concatenate([seyrelt(p[:i + 1])[:-1], seyrelt(p[i:])])


def topla():
    import bpy
    dg = bpy.context.evaluated_depsgraph_get()

    def ag(o):
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        v = np.array([o.matrix_world @ q.co for q in me.vertices]).reshape(-1, 3)
        k = [tuple(q.vertices) for q in me.edges]
        e.to_mesh_clear()
        return v, k
    with open(os.path.join(KOK, 'blender', 'v3', 'out', 'anchors.json'), encoding='utf-8') as f:
        L = json.load(f)['baglanti']['kablolar']
    cik = {}
    for k in L:
        kalip = [re.compile(d) for d in k['dugum'] if '^kb_' in d]
        obs = [o for o in bpy.data.objects if o.type == 'MESH' and any(r.match(o.name) for r in kalip)]
        V, K, n = [], [], 0
        for o in obs:
            v, e = ag(o)
            V.append(v)
            K += [(a + n, b + n) for a, b in e]
            n += len(v)
        assert obs, f'{k["ad"]}: modelde kablosu yok'
        p = orta(np.concatenate(V), K)
        uc = []
        for ad in (k['a'], k['b']):
            o = bpy.data.objects.get(ad)
            uc.append(ag(o)[0] if o and o.type == 'MESH' else None)
        yakin = lambda q, m: 0 if m is None else float(np.linalg.norm(m - q, axis=1).min())      # noqa: E731
        if yakin(p[-1], uc[0]) + yakin(p[0], uc[1]) < yakin(p[0], uc[0]) + yakin(p[-1], uc[1]):
            p = p[::-1]
        boy = float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())
        if abs(boy - k['boy_cm']) > .1 * k['boy_cm'] + .6:      # kaput kablosu (X7) iki ağa bölünmüş: tek yol çıkmaz, yanlış yol yazmaktansa yazılmaz
            print('WEB kablo %-8s ATLANDI: %.1f cm bulundu, modelde %.1f' % (k['ad'], boy, k['boy_cm']))
            continue
        s = seyrelt(p)
        print('WEB kablo %-8s %5.1f cm (modelde %5.1f) %2d nokta' % (k['ad'], boy, k['boy_cm'], len(s)))
        cik[k['ad']] = {'a': k['a'], 'b': k['b'], 'p': [[round(float(x), 2), round(float(z), 2), round(float(-y), 2)] for x, y, z in s]}
    return cik


if __name__ == '__main__':
    yol = os.path.join(KOK, 'assets', 'model', 'zifyr_v3.json')
    with open(yol, encoding='utf-8') as f:
        d = json.load(f)
    d['kablo'] = topla()
    with open(yol, 'w', encoding='utf-8') as f:
        json.dump(d, f, separators=(',', ':'), ensure_ascii=False)
    print('WEB kablo', len(d['kablo']), 'toplam', os.path.getsize(yol), 'bayt', file=sys.stdout)
