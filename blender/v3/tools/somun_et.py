# -*- coding: utf-8 -*-
"""Isı somunu eti: her vida yuvasının çevresinde kaç mm plastik kalıyor?

    Blender -b --python-exit-code 7 out/montaj.blend -P tools/somun_et.py [-- hepsi]        (eşiğin altı varsa çıkış kodu 1)

Yuva modeldeki pirinç somunun yeridir; baski.py deliği aynı kayıttan (`yuvalar`) açar, yani ölçülen yer basılan yerdir. Eksenden 24 yöne, somun boyunca
5 derinlikte ışın atılır; delik kenarından plastiğin ilk bittiği yere uzaklık ölçülür. Eşik, ışınların en ince %10'luk dilimine konur (tek köşe ya da kablo oluğu
yanıltmasın); 'en az' ayrıca yazılır. Plastiğe giren her vidada ya pirinç somun ya da KENDI listesinde neden aranır: ikisi de yoksa sınama kalır.
"""
import json
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kopuk_ada as ka   # noqa: E402   (src yolunu ekler)
import bosalt as b_   # noqa: E402

ESIK = 1.2                                                       # mm
# ısı somunu yuvası: ölçü → (delik yarıçapı, derinlik) cm. Somunun dış çapından 0,5-0,6 mm küçük; alınan somunun kendi ölçüsüne göre düzelt.
SOMUN = {'M3': (.20, .65), 'M2.5': (.17, .50), 'M2': (.14, .42)}
KENDI = [(r'^v_cam_', .08, .45)]                                 # plastiğe kendi dişini açan vida: (tutucu, ön delik yarıçapı, derinlik)


def _aralik(bv, o, d, L):
    """o'dan d yönünde katının içinde kalan [a, b] aralıkları."""
    ic, t, son, out = ka._icinde(bv, o), 0.0, 0.0, []
    while t < L:
        h = bv.ray_cast(o + d * t, d, L - t)
        if h[0] is None:
            break
        t += h[3]
        if ic:
            out.append((son, t))
        son, ic = t, h[1].dot(d) < 0
        t += 1e-5
    if ic:
        out.append((son, L))
    return out


def koku(TUT):
    ust = {t['parca']: t['karsi'] for t in TUT if t.get('butunlesik')}

    def kok(n):
        g = set()
        while n in ust and n not in g:
            g.add(n)
            n = ust[n]
        return n
    return kok


def yuvalar(OBJ, TUT):
    """Basılan parçalardaki vida yuvaları: [dict(id, parca, karsi, olcu, p, e, r, L, tur)]. p + e*z, z 0..L deliğin kendisi (cm, dünya).
    tur: 'somun' (ısı somunu), 'kendi' (vida plastiğe diş açar), 'yok' (ikisi de değil: hata). Somunu karşı yüzdeki kopça olan vida ('somun' notu) listeye girmez.
    'arkadan' vidada baş taşıyıcının arkasındadır: somun `karsi`da değil `parca`dadır."""
    HL = 28.8 - bpy.data.objects['chassis_plate'].matrix_world.translation.y
    kok, PR, KT, uye, out = koku(TUT), {}, {}, {}, []
    basili = {n for n in {kok(n) for n in OBJ} if any(re.search(r, n) for _t, r, _m in ka.TAKIM)}
    for n, ob in OBJ.items():
        uye.setdefault(kok(n), []).append(n)
        mats = [m.name if m else '' for m in ob.data.materials] or ['']
        if kok(n) in basili and any('brass' in m for m in mats):
            PR.setdefault(kok(n), []).extend(v for v, _f, m in b_._parcalar(ob) if 'brass' in mats[m[0]])

    def dolu(k, q):
        """q noktası k baskısının plastiği içinde mi"""
        if k not in KT:
            KT[k] = [(v.min(0), v.max(0), ka._agac((v, f))) for u in uye.get(k, []) for v, f in ka.kati(OBJ[u])]
        return any(all(lo[i] <= q[i] <= hi[i] for i in range(3)) and ka._icinde(bv, q) for lo, hi, bv in KT[k])
    for t in TUT:
        m = re.match(r'M[\d.]+', t['olcu'])
        if t['tur'] != 'vida' or t.get('asama') == 'hazir' or t.get('somun') or not m or m.group() not in SOMUN:
            continue
        kars, diger = kok(t['karsi']), kok(t['parca'])
        if t.get('arkadan'):
            kars, diger = diger, kars
        r, L = SOMUN[m.group()]
        q = t.get('arayuz') or t['nokta']
        p, e = Vector((q[0], q[1] - HL, q[2])), Vector(t['eksen']).normalized()
        ken = next((q_ for q_ in KENDI if re.search(q_[0], t['id'])), None)
        en = None
        # eksende duran en yakın pirinç; önce kayıttaki karşı parçada, orada yoksa (kart arada kalıyorsa) öteki baskılarda
        for ks in ([kars], [k for k in PR if k not in (kars, diger)]):
            for k in ks:
                for v in PR.get(k, []):
                    c = Vector(v.mean(0)) - p
                    a = c.dot(e)
                    if (c - e * a).length < .06 and -.5 < a < 2.5 and (en is None or a < en[0]):
                        z = (v - np.array(p)) @ np.array(e)
                        if z.max() - z.min() < .8 and any(dolu(k, Vector(v.mean(0)) + w * (r + .03)) for w in _dik(e)):
                            en = (a, float(z.min()), float(z.max()), k)
            if en:
                break
        if not en and kars not in basili:
            continue
        d = dict(id=t['id'], vida=t.get('vida'), parca=diger, karsi=en[3] if en else kars, olcu=m.group(), nokta=q, r=r, tur='yok', p=p, e=e, L=L, boy=L)
        if ken:
            d.update(tur='kendi', r=ken[1], L=ken[2], boy=.3)
        elif en:
            z0, z1, k = en[1:]
            L = max(L, z1 - z0 + .05)
            on, arka = [dolu(k, p + e * z + _dik(e)[0] * .02) for z in (z0 - .06, z1 + .06)]
            if on and not arka:                                  # somun arka yüzden girer
                d.update(p=p + e * (z1 + .02), e=-e)
            else:
                d.update(p=p + e * z0)
            d.update(tur='somun', boy=min(z1 - z0, L - .1), L=L)
        out.append(d)
    return out


def _dik(e):
    u = e.orthogonal().normalized()
    w = e.cross(u)
    return (u, w, -u, -w)


def olc(OBJ, TUT):
    kok, uye, bel, out = koku(TUT), {}, {}, []
    for n in OBJ:
        uye.setdefault(kok(n), []).append(n)
    for y in yuvalar(OBJ, TUT):
        k, p, e, r = y['karsi'], y['p'], y['e'], y['r']
        if k not in bel:
            bel[k] = [(v.min(0), v.max(0), ka._agac((v, f))) for u in uye.get(k, []) for v, f in ka.kati(OBJ[u])]
        yak = [b for lo, hi, b in bel[k] if all(lo[i] - 1.5 < p[i] < hi[i] + 1.5 for i in range(3))]
        u = e.orthogonal().normalized()
        w = e.cross(u)
        et, dolu = [], 0
        for z in np.linspace(.04, y['boy'] - .04, 5):
            c, halka = p + e * float(z), []
            for a in np.arange(24) * 2 * np.pi / 24:
                d = u * float(np.cos(a)) + w * float(np.sin(a))
                son = bas = r
                for x0, x1 in sorted(q_ for b in yak for q_ in _aralik(b, c, d, 1.0)):
                    if x1 > son and x0 <= son + (.05 if y['tur'] == 'kendi' and son == r else .003):
                        bas, son = max(bas, x0) if son == r else bas, x1      # kendi diş açan vidada delik modelde biraz geniş olabilir
                halka.append((son - bas) * 10)
            if np.median(halka) > .01:                           # bu derinlikte plastik var (levha somundan ince olabilir)
                dolu += 1
                et += halka
        out.append(dict(y, dolu=dolu, et=round(float(np.percentile(et, 10)), 2) if et else None, enaz=round(min(et), 2) if et else None))
    return out


def kalan(S):
    """Eşiği geçmeyen yuvaların açıklaması."""
    out = []
    for s in S:
        if s['tur'] == 'yok':
            out.append('%s (%s → %s): plastikte ısı somunu yok' % (s['id'], s['parca'], s['karsi']))
        elif s['et'] is None or s['et'] < ESIK or s['dolu'] < 3:
            out.append('%s (%s → %s): somun çevresinde %s mm et, %d/5 derinlikte' % (s['id'], s['parca'], s['karsi'], s['et'], s['dolu']))
    return out


if __name__ == '__main__':
    nes = {o.name: o for c in bpy.data.collections['zifyr'].children if c.name[:1].isdigit() for o in c.all_objects if o.type == 'MESH'}
    with open(os.path.join(os.path.dirname(bpy.data.filepath), 'anchors.json'), encoding='utf-8') as f:
        S = olc(nes, json.load(f)['baglanti']['tutucular'])
    for s in sorted(S, key=lambda s: (s['et'] is None, s['et'])):
        if 'hepsi' in sys.argv or s['et'] is None or s['et'] < 1.6 or s['dolu'] < 5:
            print('ET %-16s %-4s %-18s -> %-24s et %s mm (en az %s), %d/5 derinlik, %s @ %s' % (s['id'], s['olcu'], s['parca'], s['karsi'], s['et'], s['enaz'], s['dolu'], s['tur'], s['nokta']))
    K = kalan(S)
    for k in K:
        print('KALAN', k)
    print('SOMUN ETI: %d yuva, en az %.1f mm; %s' % (len(S), ESIK, 'KALDI (%d)' % len(K) if K else 'GEÇTİ'))
    sys.stdout.flush()
    if K:
        sys.exit(1)
