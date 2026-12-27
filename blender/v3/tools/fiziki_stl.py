"""Fiziksel eklerin STL'leri (mm) ve denetimi. Kullanim: Blender -b -P tools/fiziki_stl.py [-- [--stand] [cikis_klasoru]]   (--stand: yalniz sarj istasyonu)
Her STL tek ve kapali kabuktur (manifold birlesim); acik kenar, ters hacim ya da 1'den fazla kabuk varsa cikis kodu 1.
Istasyon, aracla birlikte bakilabilsin diye out/stand.blend'e de yazilir."""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

BURASI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BURASI, '..', 'src'))
import ceki                                                                                 # noqa: E402
import fiziki_olcu as fo                                                                    # noqa: E402
import ortak as o                                                                           # noqa: E402
import stand                                                                                # noqa: E402
import yedek_kutu                                                                           # noqa: E402

ARG = [a for a in sys.argv[sys.argv.index('--') + 1:] if a != '--stand'] if '--' in sys.argv else []
CIKIS = ARG[0] if ARG else os.path.join(BURASI, '..', 'stl', 'fiziki')
os.makedirs(CIKIS, exist_ok=True)
HATA, OZET = [], []


def nesne(bm, ad):
    me = bpy.data.meshes.new(ad)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(ad, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def bool_(a, b, op):
    m = a.modifiers.new('b', 'BOOLEAN')
    m.operation, m.object, m.solver = op, b, 'MANIFOLD'
    me = bpy.data.meshes.new_from_object(a.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    a.modifiers.clear()
    a.data = me
    bpy.data.objects.remove(b)


def ilkel(k):
    bm = bmesh.new()
    if len(k) == 6:
        x0, x1, y0, y1, z0, z1 = k
        bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))
    elif len(k) == 2:                                                                       # loft: iki halka
        a, b = [[bm.verts.new(p) for p in h] for h in k]
        n = len(a)
        for q in [a[::-1], b] + [(a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]) for i in range(n)]:
            bm.faces.new(q)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()                                                                  # normalsiz icbukey yuz yanlis ucgenlenir
        bmesh.ops.triangulate(bm, faces=bm.faces)
    else:
        c, r, h, _e = k[:4]
        bmesh.ops.create_cone(bm, cap_ends=True, segments=k[4] if len(k) > 4 else 36, radius1=r, radius2=r, depth=h, matrix=Matrix.Translation(c) @ (Matrix.Rotation(math.pi / 2, 4, 'Y') if _e == 'x' else Matrix.Rotation(math.pi / 2, 4, 'X') if _e == 'y' else Matrix.Identity(4)))
    return nesne(bm, 'ilkel')


def csg(ad, islem):
    ob = None
    for op, k in sorted(islem, key=lambda a: '+ - --'.split().index(a[0])):
        y = ilkel(k)
        if ob is None:
            ob = y
        else:
            bool_(ob, y, 'UNION' if op == '+' else 'DIFFERENCE')
    ob.name = ad
    return ob


def birlesik(kaynak, ad):
    """Modeldeki parca (ic ice kapali kabuklar) -> tek kabuk."""
    bm = bmesh.new()
    bm.from_mesh(kaynak.data)
    bm.transform(kaynak.matrix_world)
    pirinc = [i for i, m in enumerate(kaynak.data.materials) if m and m.name.startswith('brass')]
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in pirinc], context='FACES')       # insert basilmaz
    kalan, adalar = set(bm.verts), []
    while kalan:
        yig, ada = [kalan.pop()], set()
        while yig:
            v = yig.pop()
            ada.add(v)
            for e in v.link_edges:
                w = e.other_vert(v)
                if w in kalan:
                    kalan.remove(w)
                    yig.append(w)
        adalar.append(ada)
    ob = None
    for ada in adalar:
        b2, es = bmesh.new(), {}
        for v in ada:
            es[v] = b2.verts.new(v.co)
        for f in {f for v in ada for f in v.link_faces}:
            b2.faces.new([es[v] for v in f.verts])
        bmesh.ops.recalc_face_normals(b2, faces=b2.faces)
        y = nesne(b2, 'ada')
        if ob is None:
            ob = y
        else:
            bool_(ob, y, 'UNION')
    bm.free()
    ob.name = ad
    return ob


def del_(ob, vidalar, r, boy, eksen=Vector((0, 0, 1)), kay=0.0):
    """Vida eksenlerinde delik (r, boy cm)."""
    for v in vidalar:
        co = [v.matrix_world @ w.co for w in v.data.vertices]
        h = [p.dot(eksen) for p in co]
        p = sum(co, Vector()) / len(co)
        p += eksen * ((min(h) + max(h)) / 2 + kay - p.dot(eksen))
        b = bmesh.new()
        bmesh.ops.create_cone(b, cap_ends=True, segments=24, radius1=r, radius2=r, depth=boy, matrix=Matrix.Translation(p) @ Vector((0, 0, 1)).rotation_difference(eksen).to_matrix().to_4x4())
        bool_(ob, nesne(b, 'del'), 'DIFFERENCE')


def yaz(ob, ad, kabuk=1, yogunluk=1.27, dolu=.45, en_cok=250):
    """mm'ye cevir, tablaya oturt, denetle, yaz."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(Matrix.Scale(10, 4))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-3)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-3)
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=bm.faces)
    acik = sum(len(e.link_faces) != 2 for e in bm.edges)
    hacim = bm.calc_volume(signed=True) / 1000
    kalan, n = set(bm.verts), 0
    while kalan:
        yig = [kalan.pop()]
        n += 1
        while yig:
            for e in yig.pop().link_edges:
                for w in e.verts:
                    if w in kalan:
                        kalan.remove(w)
                        yig.append(w)
    lo = Vector([min(v.co[i] for v in bm.verts) for i in range(3)])
    hi = Vector([max(v.co[i] for v in bm.verts) for i in range(3)])
    bm.transform(Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)))
    if acik or hacim <= 0 or n != kabuk:
        HATA.append('%s: acik kenar %d, hacim %.2f, kabuk %d (beklenen %d)' % (ad, acik, hacim, n, kabuk))
    d = hi - lo
    if max(d) > en_cok:
        HATA.append('%s: %d mm tablaya sigmaz (%s)' % (ad, en_cok, tuple(round(c, 1) for c in d)))
    t = nesne(bm, ad + '__stl')
    for x in bpy.context.selected_objects:
        x.select_set(False)
    t.select_set(True)
    bpy.ops.wm.stl_export(filepath=os.path.join(CIKIS, ad + '.stl'), export_selected_objects=True, global_scale=1.0)
    bpy.data.objects.remove(t)
    gr = hacim * yogunluk * dolu
    OZET.append((ad, [round(c, 1) for c in d], round(hacim, 1), round(gr)))


def istasyon():
    """Sarj istasyonu: STL'ler (220 mm tabla) ve yerlesmis hali out/stand.blend."""
    st, top = {}, 0
    for ad, f in (stand.PARCALAR | stand.GARAJ).items():
        ob = st[ad] = csg(ad, f())
        ped = ad.startswith('stand_ped')
        if ad in stand.BASKI:
            y = nesne_kopya(ob, stand.BASKI[ad])
            yaz(y, ad, dolu=.45, en_cok=220)
            bpy.data.objects.remove(y)
        else:
            yaz(ob, ad + ('_TPU95A' if ped else ''), kabuk=2 if ped else 1, yogunluk=1.21 if ped else 1.27, dolu=1.0 if ped else .45, en_cok=220)
        me = ob.data                                                                        # basim tahmini (T): 3 duvar (1,2 mm) + % 15 dolgu; 14 g/saat, baski.py ile ayni hiz
        me.calc_loop_triangles()
        alan, hacim = sum(t.area for t in me.loop_triangles), OZET[-1][2]
        k = min(hacim, alan * .11)
        g = (1.21 * hacim) if ped else 1.27 * (k + .15 * (hacim - k))
        top += 0 if ad in stand.GARAJ else g
        print('BASIM %-18s %4.0f g %5.1f saat (T)' % (ad, g, g / 14))
        if ad in stand.YER:
            ob.data.transform(stand.YER[ad])
    print('BASIM istasyon toplam (kol_duvar haric) %.0f g, %.0f saat (T)' % (top, top / 14))
    for ad, renk, V, F in stand.port_fis():                                                  # PORT_FIS: alinan fis ve kablosu; STL'si yok, yalniz yerlesik hali
        me = bpy.data.meshes.new(ad)
        me.from_pydata(V, [], F)
        st[ad] = bpy.data.objects.new(ad, me)
        st[ad]['renk'] = renk
    print('PORT_FIS tel boylari, fisten cihaza: %s cm; cihaz ucunda ve lehimde pay icin 5 cm ekle' % ', '.join('%s %.0f' % (q[0], stand.fis_tel_boyu(i)) for i, q in enumerate(stand.FIS_TEL)))
    sahne = bpy.data.scenes.new('stand')
    for ob in st.values():
        sahne.collection.objects.link(ob)
    bpy.data.libraries.write(os.path.join(o.OUT_DIR, 'stand.blend'), {sahne, *st.values()}, compress=True)


def nesne_kopya(ob, M):
    y = bpy.data.objects.new(ob.name + '__b', ob.data.copy())
    y.data.transform(M)
    bpy.context.scene.collection.objects.link(y)
    return y


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if '--stand' in sys.argv:
        istasyon()
        return rapor()
    import ekler
    import moduller
    import sasi
    # 1) arac ustundeki parcalar, dogrudan uretilir (montaj gerekmez)
    c = bpy.data.collections.new('ekler')
    bpy.context.scene.collection.children.link(c)
    moduller.sifirla()
    ekler.estop(c), ekler.etiket(c), ekler.tampon(c)
    bpy.context.view_layer.update()
    al = lambda ad: bpy.data.objects[ad]                                                    # noqa: E731
    ob = birlesik(al('estop_braket'), 'x_braket')
    del_(ob, [al('vida_estop_1'), al('vida_estop_2')], .17, 3)                              # M3 gecis
    bool_(ob, ilkel(((0, fo.ESTOP['s'] - o.HL + 1.18, 11.2), .15, 3, 'z')), 'DIFFERENCE')         # yakanin en alcak yerinde su tahliyesi
    yaz(ob, 'estop_braket', dolu=1.0)
    yaz(birlesik(al('tampon_yumusak'), 'x_tampon'), 'tampon_yumusak_TPU95A', kabuk=len(ekler.BOLGELER), yogunluk=1.21, dolu=1.0)
    for tip in ('yuvarlak', 'uzun'):
        c2 = bpy.data.collections.new(tip)
        bpy.context.scene.collection.children.link(c2)
        c_ = c if tip == 'yuvarlak' else c2
        if tip == 'uzun':
            for ad in ('etiket_yuva', 'etiket_kapak', 'takip_etiketi'):
                al(ad).name = ad + '__y'
            for ad in ('vida_etiket_1', 'vida_etiket_2'):
                al(ad).name = 'eski_' + ad
            ekler.etiket(c2, 'uzun')
            bpy.context.view_layer.update()
        n = ekler._duzlem(fo.ETIKET['x'], fo.ETIKET['s'])[1]
        yat = n.rotation_difference(Vector((0, 0, -1))).to_matrix().to_4x4()                 # yapistirma yuzu tablada
        for ad in ('etiket_yuva', 'etiket_kapak'):
            ob = birlesik(al(ad), 'x_' + ad)
            vd = [x for x in bpy.data.objects if x.name.startswith('vida_etiket_') and x.name in c_.all_objects]
            if ad == 'etiket_kapak':
                del_(ob, vd, .115, 3, n)                                                     # M2 gecis
            else:
                del_(ob, vd, .16, .80, n, kay=.22)                                           # M2 pirinc insert yuvasi O3,2
            ob.data.transform(yat)
            yaz(ob, '%s_%s' % (ad, tip), dolu=1.0)
    istasyon()
    # 3) ceki kancasi ve romork
    rm = {}
    for ad, f in ceki.PARCALAR.items():
        rm[ad] = csg(ad, f())
        yaz(rm[ad], ad, dolu=1.0 if ad.startswith('ceki') else .6)
    for ad, isl in ceki.hazir().items():
        rm[ad] = csg(ad, isl)
    sahne = bpy.data.scenes.new('romork')
    for ob in rm.values():
        sahne.collection.objects.link(ob)
    bpy.data.libraries.write(os.path.join(o.OUT_DIR, 'romork.blend'), {sahne, *rm.values()}, compress=True)
    # 4) pil besigi (mandal ve kolla tek baski), somun plakasi
    c3 = bpy.data.collections.new('pil')
    bpy.context.scene.collection.children.link(c3)
    sasi.pil_besigi(c3, *(sasi.BATT[k] for k in 'xsz'))
    ekler.ceki_yuva(c3), ekler.kizak(c3)
    bpy.context.view_layer.update()
    ob = birlesik(al('pil_besik'), 'x_besik')
    bool_(ob, birlesik(al('pil_mandal'), 'x_mandal'), 'UNION')
    yaz(ob, 'pil_besik', dolu=1.0)
    yaz(birlesik(al('ceki_yuva'), 'x_ceki'), 'ceki_yuva', dolu=1.0)
    ob = birlesik(al("kizak"), "x_kizak")
    ob.data.transform(Matrix.Rotation(math.pi, 4, "X"))                                      # duz yuzu tablada
    yaz(ob, "kizak", dolu=1.0)
    yaz(birlesik(al("kizak_somun_on"), "x_ks"), "kizak_somun", dolu=1.0)
    ekler.pacalik(c3)
    bpy.context.view_layer.update()
    for ad in ('FL', 'FR', 'RL', 'RR'):
        ob = birlesik(al('pacalik_' + ad), 'x_pac')
        ob.data.transform(Matrix.Rotation(math.pi / 2, 4, 'X'))
        yaz(ob, 'pacalik_%s_TPU95A' % ad, yogunluk=1.21, dolu=1.0)
    ekler.tutamak(c3)
    bpy.context.view_layer.update()
    for sd in 'LR':
        ob = birlesik(al('tutamak_' + sd), 'x_tut')
        ob.data.transform(Matrix.Rotation(math.pi, 4, 'X'))                                  # tavani tablada
        yaz(ob, 'tutamak_' + sd, dolu=1.0)
    ekler.cam_mandal(c3)
    bpy.context.view_layer.update()
    ob = birlesik(al('cam_mandal_on_L'), 'x_cm')
    n = o.windows()['cam_glass_front']['n']
    p, u = next(m[1:] for m in o.cam_mandallari('cam_glass_front', fo.CAM_MANDAL) if m[2].x < 0)
    del_(ob, [al('vida_cam_on_L')], .11, 1, n)
    ob.data.transform(Matrix.Rotation(-math.pi / 2, 4, 'X') @ o.frame(p, u, -n).inverted())      # duz yuzu tablada
    yaz(ob, 'cam_mandal', dolu=1.0)
    # 4b) kit tanima yuvasi: kopru + iki oluk tek baski; duz ON yuzu tablada, oluklarin altina destek
    import kit_yuva
    c4 = bpy.data.collections.new('kit')
    bpy.context.scene.collection.children.link(c4)
    kit_yuva.kur(c4)
    bpy.context.view_layer.update()
    ob = birlesik(al('kit_yuva'), 'x_kit')
    ob.data.transform(Matrix.Rotation(math.pi / 2, 4, 'X'))
    yaz(ob, 'kit_yuva', dolu=1.0)
    # 5) yedek parca kutusu
    for ad, f in yedek_kutu.PARCALAR.items():
        yaz(csg(ad, f()), ad, dolu=1.0)
    return rapor()


def rapor():
    print('%-28s %-24s %8s %6s' % ('STL', 'mm', 'cm3', 'g (T)'))
    for a in OZET:
        print('STL %-26s %-24s %8.1f %6d' % (a[0], ' x '.join(map(str, a[1])), a[2], a[3]))
    print('SONUC: %s' % ('GECTI' if not HATA else 'KALDI'))
    for h in HATA:
        print('HATA:', h)
    return bool(HATA)


sys.exit(main())
