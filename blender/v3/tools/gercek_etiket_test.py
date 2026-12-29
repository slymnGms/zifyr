# -*- coding: utf-8 -*-
"""
gercek_etiket_test.py - modele yapisan her kare kodu telefon gibi cizip geri okur.
    1) Blender -b out/montaj_gercek.blend -P tools/gercek_etiket_test.py -- <klasor> [kod duzeni]     (20 cm, 12 MP telefonun cozunurlugu: 15 piksel/mm)
    2) python3 -B tools/gercek_etiket_test.py <klasor>                                                (etiket/oku.swift ile okur, kodlar.json ile karsilastirir)
Ilgili sokum duzeyi (kapaklar acik / paneller sokuk / modul cikarilmis) cizimde uygulanir: engel varsa engel de gorunur.
"""
import json
import os
import re
import sys
import time
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAP = os.path.join(KOK, 'out', 'etiket_yer.json')


def ciz(yer, desen):
    import bpy
    from mathutils import Vector
    sys.path.insert(0, os.path.join(KOK, 'src'))
    from gercek import etiket, sahne
    R = json.load(open(RAP, encoding='utf-8'))['yer']
    mod = {d: ad for ad, x in json.load(open(etiket.MONTAJ, encoding='utf-8'))['moduller'].items() for d in x['dugum']}
    os.makedirs(yer, exist_ok=True)
    sc = bpy.context.scene
    for o in list(sc.objects):
        if o.type in ('LIGHT', 'CAMERA'):
            bpy.data.objects.remove(o)
    gri = bpy.data.materials.new('test_gri')                  # okumayi yalniz etiket ve onundeki engel belirler: kart dokulari grafik bellegini doldurmasin
    gri.use_nodes = True
    gri.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.12, .12, .13, 1)
    for o in sc.objects:
        if o.type == 'MESH' and not o.name.startswith('etk_'):
            for i in range(len(o.material_slots)):
                o.data.materials[i] = gri
    kalici = list(sc.objects)
    kure = {}
    for o in kalici:
        if o.type == 'MESH':
            q = [o.matrix_world @ Vector(c) for c in o.bound_box]
            c = sum(q, Vector()) / 8
            kure[o.name] = (c, max((x - c).length for x in q))
    t0 = time.time()
    for r in sorted((r for r in R if r.get('goz') and re.match(desen, r['kod']) and (not r['uc'] or desen != '.')), key=lambda r: (r['duzey'], r['modul'])):
        for o in list(sc.objects):
            if o not in kalici:
                bpy.data.objects.remove(o)
        if os.path.exists(os.path.join(yer, r['kod'] + r['uc'] + '.jpg')):
            continue                                          # yarida kalan kosu surdurulur
        c, g, n = Vector(r['merkez']), Vector(r['goz']), Vector(r['normal'])
        for o in kalici:
            m = mod.get(o.name) or (mod.get(o.parent.name) if o.name.startswith('etk_') and o.parent else None)
            gizli = o.name == 'ground' or o.name.startswith('LED_') or m in etiket.KAPAK
            if r['duzey'] >= 1 and m and (m.startswith(('P-', 'M-KANAT')) or m == 'ALT-TABAN'):
                gizli = True
            if r['duzey'] == 2:
                gizli = m != r['modul']
            if not gizli and o.name in kure:                  # telefonla etiket arasinin 7 cm disindakiler cizilmez
                k, R_ = kure[o.name]
                t = max(0, min(1, (k - c).dot(g - c) / (g - c).length_squared))
                gizli = (k - (c + (g - c) * t)).length > R_ + 7
            if o.hide_render != gizli:
                o.hide_render = gizli
        sahne.cycles(900, 900, 16)
        sahne.studyo(c, 5, dunya=.7)
        for o in list(sc.objects):
            if o.type == 'LIGHT':
                bpy.data.objects.remove(o)
        d = (g - c).normalized()
        yan = d.cross(Vector(r['yukari'])).normalized()
        sahne.isik('oda', g + yan * 14 + Vector(r['yukari']) * 14, c, 12, 9000)
        sahne.kamera(g, c, lens=36 * 20 / 6, f=8, yukari='Y')
        sc.camera.rotation_euler = bakis(d, Vector(r['yukari']))
        sahne.cek(os.path.join(yer, r['kod'] + r['uc'] + '.jpg'))
    print('SURE %.0f s' % (time.time() - t0))


def bakis(d, yuk):
    from mathutils import Matrix
    x = yuk.cross(d).normalized()
    return Matrix((x, d.cross(x), d)).transposed().to_euler()


def oku(yer):
    import subprocess
    import tempfile
    E = os.path.join(KOK, '..', '..', 'etiket')
    kod = json.load(open(os.path.join(E, 'kodlar.json'), encoding='utf-8'))
    url = {e['kod']: e['url'] for e in json.load(open(os.path.join(KOK, 'doku', 'etiket', 'etiketler.json'), encoding='utf-8'))['etiket'] if e['url']}
    R = [r for r in json.load(open(RAP, encoding='utf-8'))['yer'] if r['kod'] in url]                     # yalniz kare kodu olanlar; kisa kodu insan okur
    with tempfile.TemporaryDirectory() as g:
        subprocess.run(['swiftc', '-O', os.path.join(E, 'oku.swift'), '-o', g + '/oku'], check=True)
        res = [os.path.join(yer, r['kod'] + r['uc'] + '.jpg') for r in R]
        s = subprocess.run([g + '/oku'] + [f for f in res if os.path.exists(f)], check=True, capture_output=True, text=True).stdout
    bul = {}
    for q in s.splitlines():
        f, m = q.split('\t', 1)
        bul.setdefault(f[:3], []).append(m)
    say = {'dogru': 0, 'okunmadi': 0, 'yanlis': 0, 'gorunmuyor': 0}
    for r in R:
        k = r['kod']
        assert (kod[k]['ad']) == r['ad']
        m = [q for q in bul.get(k, []) if q != '-']
        r['okuma'] = 'gorunmuyor' if not r.get('goz') else 'dogru' if url[k] in m else 'yanlis' if m and not any(q in url.values() for q in m) else 'okunmadi'
        say[r['okuma']] += 1
        if r['okuma'] != 'dogru':
            print('ETIKET %s %-10s %-10s %s, egim %s, %s %s' % (k, r['ad'], r['okuma'].upper(), r['parca'], r.get('egim'), r.get('gorunum', '-'), m))
    json.dump({r['kod']: r['okuma'] for r in R}, open(os.path.join(KOK, 'out', 'etiket_okuma.json'), 'w'), indent=1)
    print('ETIKET OKUMA:', say)


if '--' in sys.argv:
    a = sys.argv[sys.argv.index('--') + 1:]
    ciz(a[0], a[1] if len(a) > 1 else '.')
else:
    oku(sys.argv[1])
