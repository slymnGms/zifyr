# -*- coding: utf-8 -*-
"""
olcu.py - 1. adim: modeldeki kartlarin yerini, cercevesini ve soketlerini okuyup doku/kartlar.json'a yazar (kart_ciz.py ve kartlar.py kullanir).
    Blender -b out/montaj.blend -P src/gercek/olcu.py
Yer degisirse (mekanik is) yalniz bu adim yeniden kosulur; elle olcu tasinmaz. Kart yereli: mm, baslangic sol alt kose, z = 0 ust yuz.
"""
import json
import os
import re
import sys
import bpy
from mathutils import Matrix, Vector
BURASI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(BURASI))
KOK = os.path.dirname(os.path.dirname(BURASI))
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
# nesne: (kart X, kart Y, ust yuz normali) - src/tasiyici.py ve elektronik.py'deki cerceveler
EKSEN = {'ana_kart': (X, Y, Z), 'zone_F': (X, Y, Z), 'zone_R': (X, Z, -Y), 'yan_karti_L': (-Y, Z, -X), 'yan_karti_R': (Y, Z, X),
         'pi_serit': (X, Y, Z), 'port_karti': (X, Y, Z), 'gnss_modul': (X, Y, Z), 'pi_5v': (X, Y, Z), 'ses_modul': (X, Y, Z),
         'kamera_karti': (X, Y, Z), 'motor_karti': (Y, Z, X)}


def levha_kutusu(ob, R, hepsi=False):
    """Kart levhasi: pcb malzemeli yuzlerin en buyuk bagli parcasi; R eksenlerinde sinirlar."""
    me = ob.data
    pcb = {i for i, m in enumerate(me.materials) if m and any(k in m.name for k in ('pcb', 'hv_sensor'))}
    kom = {}
    par = list(range(len(me.vertices)))

    def kok(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for f in me.polygons:
        if f.material_index in pcb:
            for v in f.vertices[1:]:
                par[kok(v)] = kok(f.vertices[0])
    for f in me.polygons:
        if f.material_index in pcb:
            kom.setdefault(kok(f.vertices[0]), set()).update(f.vertices)
    en = None
    for vs in kom.values():
        q = [R.transposed() @ me.vertices[i].co for i in vs]
        lo, hi = [min(p[k] for p in q) for k in range(3)], [max(p[k] for p in q) for k in range(3)]
        a = (hi[0] - lo[0]) * (hi[1] - lo[1])
        if hepsi and en:                                         # L bicimli kart iki kutudan cizili: birlesimleri
            en = (a, [min(p) for p in zip(en[1], lo)], [max(p) for p in zip(en[2], hi)])
        elif en is None or a > en[0]:
            en = (a, lo, hi)
    return en[1], en[2]


def main():
    anc = json.load(open(os.path.join(KOK, 'out', 'anchors.json'), encoding='utf-8'))
    from demet import FIS
    from ortak import HL
    sk, vd = {}, {}
    for m in anc.values():
        if isinstance(m, dict):
            for ad, s in (m.get('soketler') or {}).items():
                sk.setdefault(s['host'], {})[ad] = s
            for t in (m.get('baglanti') or {}).get('tutucular', ()):
                if t['tur'] == 'vida':
                    vd.setdefault('ana_kart' if t['id'].startswith('v_sokum_') else t['parca'], []).append(t)      # sokum kolunun vidalari yataktan girer, kartin da deliginden gecer
                elif t['id'].startswith('g_dikme_'):
                    vd.setdefault(t['karsi'], []).append(t)                  # burun panelinin dikmeleri: ZONE_F'nin deliginden alttan vidalanir
    out = {}
    for ad, (ex, ey, ez) in EKSEN.items():
        ob = bpy.data.objects.get(ad)
        if ob is None:
            continue
        R = Matrix((ex, ey, ez)).transposed()
        assert R.determinant() > 0, ad + ': eksenler sol elli'
        lo, hi = levha_kutusu(ob, R, ad == 'pi_serit')
        o = R @ Vector((lo[0], lo[1], hi[2]))
        d = dict(W=round((hi[0] - lo[0]) * 10, 2), H=round((hi[1] - lo[1]) * 10, 2), T=round((hi[2] - lo[2]) * 10, 2), o=[round(c, 5) for c in o], R=[list(r) for r in R], soket={})
        for sad, s in sk.get(ad, {}).items():
            p = (R.transposed() @ (Vector(s['p']) - o)) * 10
            a, u = R.transposed() @ Vector(s['a']), R.transposed() @ Vector(s['u'])
            f = FIS[s['tip']]
            d['soket'][sad] = dict(tip=s['tip'], p=[round(c, 3) for c in p], a=[round(c, 4) for c in a], u=[round(c, 4) for c in u], sok=[round(c * 10, 2) for c in s.get('sok', f['sok'])] if 'sok' in f else None)
        d['delik'] = []
        for t in vd.get(ad, ()):                                 # nokta: x, s, z (cm)
            q = (R.transposed() @ (Vector((t['nokta'][0], t['nokta'][1] - HL, t['nokta'][2])) - o)) * 10
            d['delik'].append([round(q.x, 2), round(q.y, 2), {'M3': 3.2, 'M2.5': 2.7, 'M2': 2.2}[re.search(r'M[\d.,]+', t['olcu']).group().replace(',', '.')]])
        out[ad] = d
        print('KART %-12s %5.1f x %5.1f x %.1f mm  soket %d' % (ad, d['W'], d['H'], d['T'], len(d['soket'])))
    json.dump(out, open(os.path.join(KOK, 'doku', 'kartlar.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
