# -*- coding: utf-8 -*-
"""Kopuk ada denetimi: her baskı parçası tek gövde mi, vida yuvaları o gövdede mi?

    Blender -b blender/v3/out/montaj.blend --python blender/v3/tools/kopuk_ada.py        (kopuk varsa çıkış kodu 1)

baski.py ve montaj_test.py aynı işi `tara` ile yapar. İki ölçüt:
  ada    Basılan parçanın (kafesle tek baskı olan kulaklar dahil) plastik katıları birbirine kaynar (iç içe ya da yüz yüze): tek gövde.
         Bilerek birden çok baskı olanlar ADA tablosundadır. En çok KIRINTI mm³'lük kesim artığı sayılmaz.
  yuva   Parçadaki her ısı somunu ve pirinç dikme o gövdenin içinde ya da üstünde durur.
İkincisi olmadan eksik kalır: 26 Aralık 2026'da kesim, yüzgeç vidasının göbeğini de kolunu da almış, geride yalnız somun kalmıştı; STL tek parça göründüğü için
ada sayımı geçiyordu."""
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import bosalt as b_   # noqa: E402

METAL = re.compile(r'(brass|steel|chip|magnet|alu|silver|gold|pcb|hv_sensor|jst|cob_|carbon|label|screen|led|lens|glass|copper|tin|chrome|laser)', re.I)

# takım, kalıp, malzeme, not
TAKIM = [
    ('0-deneme', r'^$', 'PETG'),                                   # yalniz baski.py EK: olcu cubugu
    ('9-isiya-yakin', r'^(guc_braket|klips_(sasi|pil)_\d+)$', 'ASA'),      # motora ya da ESC'ye 5 mm'den yakin: PETG 75 C'de yumusar (tools/dayanik_test.py denetler)
    ('1-ilk-surus', r'^(burun_dayama|battery_tray|sasi_kanal|deck_plate|sokum_(yatak_[LR]|itici_[LR]|kolu)|pi_ayak|body_post_\d|frame_nodes|frame_nodes_T[23]|frame_hoops|frame_kulak_kat.*)$', 'PETG'),
    ('2-iskelet', r'^(frame_(nodes_T0|nodes_K|dayama|sira)|frame_kulak_(?!kat).*|kanal_govde|kanal_kapak|kanal_sag_ust|park_klips_.*|klips_iskelet_\d+)$', 'PETG'),
    ('3-moduller', r'^(carrier_.*|side_rail_.*|kam_braket_.*|kopru_kanali|fan_govdesi|on_perde|on_bolme(_yan_[LR])?|filtre_kaseti|fincore_.*|finbase_.*|ir_gun|charge_flap_arm|sarj_halka)$', 'PETG'),
    ('4-govde', r'^(body_(?!post).*|liner_.*|fin_[LR])$', 'PETG'),
    ('5-alt-taban', r'^(alt_panel_.*|giris_labirenti_.*|cikis_panjuru)$', 'PETG'),
    ('6-esnek', r'^(alt_drenaj|rakor_tavan_.*)$', 'TPU'),
    ('7-isik', r'^(led_(v|intake|tail|gill_.*|sill_.*|hood|fin_.*|finbase_.*))$', 'PETG şeffaf'),
    ('8-kapak', r'^kapak_f0$', 'PC'),                              # sigorta kapagi: saplama 120 C'yi gorebilir, PETG yumusar
]


ACIK = []


def kaynat(v, f, pay=.0005):
    """Kapanmayan katıda neredeyse üst üste duran köşeleri (5 mikron) birleştirir, ezilen yüzleri atar. Boolean artığı kıl çatlak böyle kapanır."""
    from mathutils.kdtree import KDTree
    k = KDTree(len(v))
    for i, p in enumerate(v):
        k.insert(p, i)
    k.balance()
    yer = list(range(len(v)))
    for i, p in enumerate(v):
        if yer[i] == i:
            for _p, j, _d in k.find_range(p, pay):
                if j > i and yer[j] == j:
                    yer[j] = i
    y = []
    for p in f:
        q = [yer[i] for i in p]
        q = [a for a, b in zip(q, q[-1:] + q[:-1]) if a != b]
        if len(set(q)) >= 3:
            y.append(tuple(q))
    kul = {i: n for n, i in enumerate(sorted({i for q in y for i in q}))}
    return v[sorted(kul)], [tuple(kul[i] for i in q) for q in y]


def kati(ob):
    """Nesnenin plastik katıları (cm, dünya)"""
    mats = [m.name.replace('BAT_', '') if m else '' for m in ob.data.materials] or ['']
    out = []
    for v, f, m in b_._parcalar(ob):
        if METAL.search(mats[m[0]]):
            continue
        if len(f) >= 4 and not b_._kapali(f):
            v, f = kaynat(v, f)
        if len(f) < 4 or not b_._kapali(f):
            ACIK.append((ob.name, len(f)))
            continue
        if b_._hacim(v, f) < 0:
            f = [p[::-1] for p in f]
        out.append((v, f))
    return out


# tek nesne ama bilerek birden cok baski: (kalip, ada sayisi, neden). Listede olmayan her parca TEK ada olmali; olmazsa cikis kodu 1.
ADA = [(r'^deck_plate$', 2, 'ESC kablosunun ciktigi yarik (x 5,7-7) yarimadayi ayirir; onu T1 askilari tutar'), (r'^frame_hoops$', 2, 'sol + sag'), (r'^frame_nodes_K$', 2, 'sol + sag'), (r'^frame_sira$', 2, 'sol + sag'),
       (r'^frame_kulak_kat_B$', 2, 'sol + sag'), (r'^frame_dayama$', 8, 'sekiz miknatis dayamasi'), (r'^frame_kulak_haunch_[LR]_B$', 2, 'boruya oturan iki eyer'), (r'^kanal_(govde|kapak)$', 3, 'on, orta, arka'),
       (r'^carrier_hood$', 5, 'bes LED yuvasi'), (r'^on_perde$', 2, 'sol + sag'), (r'^body_tail_C$', 2, 'sarj kapaginin iki yani'), (r'^liner_F[LR]$', 2, 'davlumbaz + ic kanat'), (r'^cikis_panjuru$', 6, 'alti lamel'),
       (r'^alt_drenaj$', 24, '12 tapa + 12 valf'), (r'^led_gill_[LR]$', 6, 'alti mercek'), (r'^led_hood$', 5, 'bes mercek'), (r'^led_intake$', 3, 'uc mercek'), (r'^led_sill_[LR]$', 2, 'iki mercek')]
KIRINTI = {'liner_FL': 30, 'liner_FR': 30}                      # bilinen kesim artigi (mm³): ic kanadin on ucunda, tutucu tasimaz
ARTIK = 2.0                                                      # mm³: bundan küçük ada baskıda zaten tutunmaz, sayılmaz
KAYNAK = .15                                                     # mm: gövde panelinde bundan yakın iki katmanı baski.py kaynatır


DEGME = .002                                                     # cm: yüz yüze değen iki katı dilimleyicide kaynar; her biri bu kadar şişirilip bakılır


def _agac(k, sis=0.0):
    return BVHTree.FromPolygons((b_._sisir(k[0], k[1], sis) if sis else k[0]).tolist(), k[1])


def _icinde(bv, p):
    """p kapalı katının içinde mi: eksene paralel olmayan iki ışında da tek sayıda geçiş."""
    for d in (Vector((.36, .48, .8)), Vector((-.61, .37, -.70))):
        d, q, n = d.normalized(), Vector(p), 0
        while n < 60:
            h = bv.ray_cast(q, d)
            if h[0] is None:
                break
            n, q = n + 1, h[0] + d * 1e-4
        if n % 2 == 0:
            return False
    return True


def _bitisik(a, b, ba, bb, pay):
    if np.any(a[0].min(0) > b[0].max(0) + pay + 2 * DEGME) or np.any(b[0].min(0) > a[0].max(0) + pay + 2 * DEGME):
        return False
    if ba.overlap(bb) or _icinde(bb, a[0][0]) or _icinde(ba, b[0][0]):
        return True
    return pay > 0 and min(min(bb.find_nearest(Vector(p))[3] for p in a[0]), min(ba.find_nearest(Vector(p))[3] for p in b[0])) < pay


def tara(OBJ, TUT):
    """OBJ: {ad: Blender nesnesi}, TUT: bağlantı kaydındaki tutucular. Döner: (taranan baskı sayısı, [dict(parca, tur, neden)])"""
    HL = 28.8 - bpy.data.objects['chassis_plate'].matrix_world.translation.y
    ust = {t['parca']: t['karsi'] for t in TUT if t.get('butunlesik')}

    def kok(n):
        g = set()
        while n in ust and n not in g:
            g.add(n)
            n = ust[n]
        return n
    uye, out = {}, []
    for n in OBJ:
        uye.setdefault(kok(n), []).append(n)
    baski = [n for n in sorted(uye) if any(re.search(r, n) for _t, r, _m in TAKIM)]
    for n in baski:
        ks = [(k, u) for u in uye[n] for k in kati(OBJ[u])]
        if not ks:
            continue
        bv, ata = [_agac(k) for k, _u in ks], list(range(len(ks)))
        bs = [_agac(k, DEGME) for k, _u in ks]

        def bul(i):
            while ata[i] != i:
                ata[i] = ata[ata[i]]
                i = ata[i]
            return i
        pay = KAYNAK / 10 if n.startswith('body_') else 0
        for i in range(len(ks)):
            for j in range(i):
                if bul(i) != bul(j) and _bitisik(ks[i][0], ks[j][0], bs[i], bs[j], pay):
                    ata[bul(i)] = bul(j)
        gr = {}
        for i in range(len(ks)):
            gr.setdefault(bul(i), []).append(i)
        hac = {a: sum(abs(b_._hacim(*ks[i][0])) for i in q) * 1000 for a, q in gr.items()}
        sira = sorted(gr, key=lambda a: -hac[a])
        bek = next((k for r, k, _n in ADA if re.search(r, n)), 1)
        for a in sira[bek:]:
            if hac[a] < max(ARTIK, KIRINTI.get(n, 0)):
                continue
            v = np.concatenate([ks[i][0][0] for i in gr[a]])
            lo, hi = v.min(0), v.max(0)
            out.append(dict(parca=n, tur='ada', neden='%s: ana gövdeden kopuk %.0f mm³ (%s) x %.1f…%.1f s %.1f…%.1f z %.1f…%.1f' % (
                n, hac[a], ', '.join(sorted({ks[i][1] for i in gr[a]})), lo[0], hi[0], lo[1] + HL, hi[1] + HL, lo[2], hi[2])))
        govde = [i for a in sira[:bek] for i in gr[a]]
        for u in uye[n]:                                         # ısı somunu ve pirinç dikme: basılı gövdenin içinde ya da üstünde durmalı
            mats = [m.name if m else '' for m in OBJ[u].data.materials] or ['']
            for v, f, m in b_._parcalar(OBJ[u]):
                if 'brass' not in mats[m[0]] or len(f) < 4:
                    continue
                k = (v, f)
                bk = _agac(k, DEGME) if b_._kapali(f) else _agac(k)
                if not any(_bitisik(k, ks[i][0], bk, bs[i], 0) for i in govde):
                    c = (v.min(0) + v.max(0)) / 2
                    out.append(dict(parca=n, tur='yuva', neden='%s: pirinç yuva havada, çevresinde ana gövdeden et yok (%s) x %.1f s %.1f z %.1f' % (n, u, c[0], c[1] + HL, c[2])))
    return len(baski), out


if __name__ == '__main__':
    import json
    nes = {o.name: o for c in bpy.data.collections['zifyr'].children if c.name[:1].isdigit() for o in c.all_objects if o.type == 'MESH'}
    with open(os.path.join(os.path.dirname(bpy.data.filepath), 'anchors.json'), encoding='utf-8') as f:
        say, kopuk = tara(nes, json.load(f)['baglanti']['tutucular'])
    for k in kopuk:
        print('KOPUK', k['neden'])
    print('KOPUK ADA: %d baskı parçası, %s' % (say, 'KALDI (%d)' % len(kopuk) if kopuk else 'GEÇTİ'))
    sys.stdout.flush()
    if kopuk:
        os._exit(1)
