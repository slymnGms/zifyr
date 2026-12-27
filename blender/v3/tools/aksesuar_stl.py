"""Yol, atolye ve sergi takiminin STL'leri (mm) ve denetimi.   Blender -b -P tools/aksesuar_stl.py [-- parca,parca]
Her govde kapali ve disa bakar, beklenen kabuk sayisi tutar, 220 mm tablaya sigar; desteksiz basilamayacak genis asili yuz varsa hata. Cikis kodu 1: hata.
Ozet: stl/aksesuar/ozet.json (olcu, hacim, gram ve sure tahmini). Birlestirilmis parcalar out/aksesuar.blend'e yazilir (test ve cizim oradan okur)."""
import json
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

BURASI = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.join(BURASI, '..')
sys.path.insert(0, os.path.join(V3, 'src'))
import aksesuar_atolye                                                                       # noqa: E402
import aksesuar_ortak as ao                                                                  # noqa: E402
import aksesuar_tasima                                                                       # noqa: E402
import aksesuar_yol                                                                          # noqa: E402

CIKIS = os.path.join(V3, 'stl', 'aksesuar')
OUT = os.environ.get('BAT_OUT') or os.path.join(V3, 'out')
PARCALAR = {**aksesuar_yol.PARCALAR, **aksesuar_atolye.PARCALAR, **aksesuar_tasima.PARCALAR}
PETG, TPU, HIZ = 1.27, 1.21, 20.0      # g/cm3, g/cm3, g/saat (fiziki-ekler.md'deki standin orani, T)
DUVAR, DOLGU = .13, .18                # dis duvar kalinligi (cm) ve ic doluluk: gram tahmini
KOPRU = 24.0                           # mm: iki ucu tutulu yatay yuzun en buyuk acikligi


def nesne(v, f, ad):
    bm = bmesh.new()
    vs = [bm.verts.new(q) for q in v]
    for y in f:
        bm.faces.new([vs[i] for i in y])
    bm.normal_update()                                                                       # yoksa icbukey cokgen yanlis ucgenlenir
    bmesh.ops.triangulate(bm, faces=bm.faces, ngon_method='EAR_CLIP')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bm.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    me = bpy.data.meshes.new(ad)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(ad, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def csg(isl, ad):
    ob = nesne(*isl[0][1:], ad)
    for op, v, f in isl[1:]:
        b = nesne(v, f, 'b')
        m = ob.modifiers.new('b', 'BOOLEAN')
        m.operation, m.object, m.solver = {'+': 'UNION', '-': 'DIFFERENCE'}[op], b, 'MANIFOLD'
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        ob.modifiers.clear()
        ob.data = me
        bpy.data.objects.remove(b)
    return ob


def tabla(yon):
    """Parcanin 'taban' yonu ('z', '-x' ... ya da vektor) yukari gelecek donus."""
    if isinstance(yon, str):
        s, e = (-1 if yon[0] == '-' else 1), yon[-1]
        yon = Vector((s * (e == 'x'), s * (e == 'y'), s * (e == 'z')))
    return yon.rotation_difference(Vector((0, 0, 1))).to_matrix().to_4x4()


def denetle(ob, ad, yon, kabuk=1, tpu=False, yaz=True):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(Matrix.Scale(10, 4) @ tabla(yon))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=5e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=5e-4)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    hata = []
    acik = sum(len(e.link_faces) != 2 for e in bm.edges)
    hacim = bm.calc_volume(signed=True) / 1000
    alan = sum(f.calc_area() for f in bm.faces) / 100
    kalan, n = set(bm.verts), 0
    while kalan:
        yig, n = [kalan.pop()], n + 1
        while yig:
            for e in yig.pop().link_edges:
                for w in e.verts:
                    if w in kalan:
                        kalan.remove(w)
                        yig.append(w)
    lo, hi = (Vector([f(v.co[i] for v in bm.verts) for i in range(3)]) for f in (min, max))
    bm.transform(Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)))
    d = hi - lo
    if acik or hacim <= 0 or n != kabuk:
        hata.append('%s: acik kenar %d, hacim %.2f, kabuk %d (beklenen %d)' % (ad, acik, hacim, n, kabuk))
    if max(d) > ao.TABLA * 10 + .01:
        hata.append('%s: 220 mm tablaya sigmaz (%s)' % (ad, tuple(round(c, 1) for c in d)))
    # desteksiz basim: asagi bakan (> 50 derece) ve tabladan yukarida duran yuz bolgelerinin en kucuk acikligi
    bm.faces.ensure_lookup_table()
    asili = {f for f in bm.faces if f.normal.z < -.78 and min(v.co.z for v in f.verts) > .25 and f.calc_area() > 1e-4}
    en = 0.0
    while asili:
        yig, b = [asili.pop()], []
        while yig:
            f = yig.pop()
            b.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g in asili:
                        asili.remove(g)
                        yig.append(g)
        q = [v.co for f in b for v in f.verts]
        a = sum(f.calc_area() for f in b)
        u = [max(c[i] for c in q) - min(c[i] for c in q) for i in (0, 1)]
        en = max(en, min(min(u), a / max(max(u), .1)))
    if en > KOPRU:
        hata.append('%s: %.0f mm asili yuz, destek ister' % (ad, en))
    if yaz:
        me = bpy.data.meshes.new('stl')
        bm.to_mesh(me)
        t = bpy.data.objects.new('stl', me)
        bpy.context.scene.collection.objects.link(t)
        bpy.ops.object.select_all(action='DESELECT')
        t.select_set(True)
        bpy.ops.wm.stl_export(filepath=os.path.join(CIKIS, ad + '.stl'), export_selected_objects=True, global_scale=1.0)
        bpy.data.objects.remove(t)
    bm.free()
    ro = TPU if tpu else PETG
    dolu = min(hacim, alan * DUVAR + max(0, hacim - alan * DUVAR) * DOLGU)
    return hata, dict(mm=[round(c, 1) for c in d], cm3=round(hacim, 1), gram=round(dolu * ro, 1), asili_mm=round(en, 1))


def main():
    sec = sys.argv[sys.argv.index('--') + 1].split(',') if '--' in sys.argv else None
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(CIKIS, exist_ok=True)
    hata, ozet, obs = [], {}, []
    yol = os.path.join(CIKIS, 'ozet.json')
    if sec:
        ozet = json.load(open(yol))
    for ad, p in PARCALAR.items():
        if sec and ad not in sec:
            continue
        ob = csg(p['f'](), ad)
        h, o = denetle(ob, ad, p['taban'], p.get('kabuk', 1), p.get('tpu'))
        obs.append(ob)
        hata += h
        ozet[ad] = dict(o, adet=p['adet'], malzeme='TPU 95A' if p.get('tpu') else 'PETG')
        if p.get('vurgu'):
            g = csg(p['f'](vur=True), 'vurgu_' + ad)
            h, o = denetle(g, 'vurgu_' + ad, _yon(p), p['vurgu'])
            hata += h
            obs.append(g)
            ozet['vurgu_' + ad] = dict(o, adet=p['adet'], malzeme='PETG kirmizi')
    json.dump(ozet, open(yol, 'w'), ensure_ascii=False, indent=1)
    if not sec:
        bpy.data.libraries.write(os.path.join(OUT, 'aksesuar.blend'), set(obs), compress=True)
    for ad, o in ozet.items():
        print('STL %-28s %-22s %7.1f cm3 %6.1f g x%-2d asili %4.1f mm' % (ad, ' x '.join(map(str, o['mm'])), o['cm3'], o['gram'], o['adet'], o['asili_mm']))
    top = sum(o['gram'] * o['adet'] for o in ozet.values())
    print('TOPLAM %.0f g, %.0f saat (T, %d g/saat)' % (top, top / HIZ, HIZ))
    print('SONUC: %s' % ('GECTI' if not hata else 'KALDI'))
    for h in hata:
        print('HATA:', h)
    return bool(hata)


def _yon(p):
    """Kirmizi gecme en genis yuzune yatirilir: ilk govdenin ust yuzunun normali."""
    v, f = p['f'](vur=True)[0][1:]
    a, b, c = (Vector(v[i]) for i in f[1][:3])
    return (b - a).cross(c - a).normalized()


if __name__ == '__main__':
    sys.exit(main())
