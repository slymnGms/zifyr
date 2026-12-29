# -*- coding: utf-8 -*-
"""
Zifyr v3 derleyici.

    Blender -b -P build.py                         hepsi: moduller + montaj + GLB + renderlar + onizlemeler
    Blender -b -P build.py -- --only govde,kablolar    yalniz bu modulleri yeniden uret (montaj her zaman yenilenir)
    Blender -b -P build.py -- --no-render
    Blender -b -P build.py -- --views on34,katman      yalniz bu renderlar (adlar: sahne.VIEWS)

Her modul out/<modul>.blend dosyasina kendi koleksiyonunu yazar; out/montaj.blend bunlari Link ile baglar.
"""
import bpy
import importlib
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "src"))
import ortak as o     # noqa: E402

import siralama           # noqa: E402,F401  (o.LAYERS / o.ORDER tam listesi)


def arg(name, default=None):
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if name in argv:
        i = argv.index(name)
        return argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith("--") else True
    return default


def build_module(name):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 0.01
    sc.unit_settings.length_unit = 'CENTIMETERS'
    coll = bpy.data.collections.new(o.LAYERS[name])
    sc.collection.children.link(coll)
    mod = importlib.import_module(name)
    mod.build(coll)
    tris = 0
    for ob in coll.all_objects:
        if ob.type == 'MESH':
            ob.data.calc_loop_triangles()
            tris += len(ob.data.loop_triangles)
    path = os.path.join(o.OUT_DIR, name + ".blend")
    tmp = path + ".yaz"                       # canli izleme yarim dosya okumasin: gecici dosya + os.replace
    bpy.ops.wm.save_as_mainfile(filepath=tmp, compress=True)
    os.replace(tmp, path)
    dt = time.time() - t0
    print("MODUL %-11s %3d nesne %7d ucgen  %5.1f s  %7.1f KB" %
          (name, len(coll.all_objects), tris, dt, os.path.getsize(path) / 1024.0))
    return dict(objects=len(coll.all_objects), tris=tris, seconds=round(dt, 1), kb=round(os.path.getsize(path) / 1024.0, 1))


def baglanti_yaz():
    """Butun modullerin baglanti kayitlarini birlestir (mimari-tur3.md § 7), dugum <-> modul esini denetle, anchors.json + moduller.json yaz."""
    import moduller
    from mathutils import Vector
    import bmesh
    from mathutils.bvhtree import BVHTree
    from mathutils.geometry import intersect_ray_tri
    nes, VR, BV, BB, KM = {}, {}, {}, {}, {}
    for name in o.ORDER:
        path = os.path.join(o.OUT_DIR, name + ".blend")
        if not os.path.exists(path):
            continue
        with bpy.data.libraries.load(path) as (src, dst):
            dst.objects = list(src.objects)
            adlar = list(src.objects)
        src_ad = {ob.name: ad_ for ob, ad_ in zip(dst.objects, adlar) if ob is not None}      # bellekte ayni adli nesne varsa .001 eklenir: dosyadaki ad gecerli
        for ob in dst.objects:
            if ob is None or ob.type != 'MESH' or not ob.data.vertices:
                continue
            ad = src_ad.get(ob.name, ob.name)
            MW = ob.matrix_basis.copy() if ob.parent is None else ob.matrix_world.copy()      # sahnede olmayan nesnede matrix_world guncellenmez (tekerler baslangic noktasinda kaliyordu)
            vs = [MW @ v.co for v in ob.data.vertices]
            mn = Vector([min(v[i] for v in vs) for i in range(3)])
            mx = Vector([max(v[i] for v in vs) for i in range(3)])
            c = (mn + mx) / 2
            nes[ad] = (round(c.x, 2), round(c.y + o.HL, 2), round(c.z, 2))
            VR[ad], BB[ad] = vs, (mn, mx)
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            bm.transform(MW)
            bm.faces.ensure_lookup_table()
            KM[ad] = [[v.co.copy() for v in f.verts] for f in bm.faces]
            BV[ad] = BVHTree.FromBMesh(bm)
            bm.free()
        for ob in dst.objects:
            if ob is not None:
                bpy.data.objects.remove(ob)

    def yakin(ad, adaylar):
        """En yakin temas: once taban (ilk aday) 0,3 mm icindeyse o; degilse en yakin govde parcasi."""
        vs = VR[ad][::max(1, len(VR[ad]) // 6000)]
        mn, mx = BB[ad]
        en = None
        for k, kr in enumerate(adaylar):
            a0, a1 = BB[kr]
            if any(mn[i] - a1[i] > 1.0 or a0[i] - mx[i] > 1.0 for i in range(3)):
                continue
            ov = BV[ad].overlap(BV[kr])                      # yuzeyler kesisiyor: temas var
            if ov:
                yz = []                                      # iki yuzeyin gercek kesisim noktalari (yuz merkezi buyuk yuzlerde santimetrelerce uzakta kaliyordu)
                for i, j in ov[:600]:
                    for A_, B_ in ((KM[ad][i], KM[kr][j]), (KM[kr][j], KM[ad][i])):
                        for p, q in zip(A_, A_[1:] + A_[:1]):
                            d = q - p
                            if d.length < 1e-7:
                                continue
                            for k_ in range(1, len(B_) - 1):
                                h = intersect_ray_tri(B_[0], B_[k_], B_[k_ + 1], d, p, True)
                                if h is not None and 0 <= (h - p).dot(d) <= d.length_squared:
                                    yz.append(h)
                if yz:
                    c = sum(yz, Vector()) / len(yz)
                    q = min(yz, key=lambda q: (q - c).length)
                    return kr, (q.x, q.y + o.HL, q.z), 0.0
            for v in vs:
                h = BV[kr].find_nearest(v, 1.0)
                if h[0] is not None and (en is None or h[3] < en[2] - 1e-6):
                    en = (kr, h[0], h[3])
            if en is None or en[0] != kr or en[2] > .03:                # ters yon: karsi parcanin koseleri bu parcanin yuzeyine
                for v in VR[kr][::max(1, len(VR[kr]) // 3000)]:
                    if any(v[i] < mn[i] - 1.0 or v[i] > mx[i] + 1.0 for i in range(3)):
                        continue
                    h = BV[ad].find_nearest(v, 1.0)
                    if h[0] is not None and (en is None or h[3] < en[2] - 1e-6):
                        en = (kr, h[0], h[3])
            if k == 0 and en is not None and en[2] < .03:
                break
        if en is None:
            return None
        return en[0], (en[1].x, en[1].y + o.HL, en[1].z), en[2] * 10

    def mesafe(ad, nk):
        h = BV[ad].find_nearest(Vector((nk[0], nk[1] - o.HL, nk[2])), 5.0) if ad in BV else (None,)
        return h[3] if h[0] is not None else 9.0
    b, rapor = moduller.son_gecis(nes, o.anchors_load(), yakin, mesafe)
    for ad_, v in o.anchors_load().items():             # donmeli takma / cikarma yollari (montaj kilavuzu ve testi buradan okur)
        if '_yolu' in ad_ and isinstance(v, dict) and v.get('pozlar'):
            b[ad_] = v
    o.anchors_save('baglanti', b)
    moduller.moduller_json_yaz(b, os.path.join(o.OUT_DIR if os.environ.get("BAT_OUT") else o.V3_DIR, "moduller.json"))      # deneme derlemesi (BAT_OUT) depodaki dosyayi ezmez
    print("BAGLANTI: %d modul, %d tutucu, %d fis, %d kablo; %d dugum; denetim %s" % (
        len(b['moduller']), len(b['tutucular']), len(b['fisler']), len(b['kablolar']), len(nes), b['_denetim']))
    for k, v in rapor.items():
        if v:
            print("  BAGLANTI %s (%d): %s" % (k, len(v), v[:60]))


def main():
    os.makedirs(o.OUT_DIR, exist_ok=True)
    os.makedirs(o.PREVIEW_DIR, exist_ok=True)
    only = arg("--only")
    mods = only.split(",") if isinstance(only, str) else list(o.ORDER)
    stats = {}
    for name in o.ORDER:
        if name in mods:
            stats[name] = build_module(name)
    if stats:
        old = o.anchors_load().get('build', {})
        old.update(stats)
        o.anchors_save('build', old)
    if arg("--no-montaj"):
        return
    import sahne
    import bosalt
    if 'govde' in mods:
        bosalt.calistir()                     # panel ici bosaltmalar: diger butun moduller hazirken
    if os.environ.get('BAT_FPV'):
        import fpv
        fpv.panel()                           # kit kaputu: olagan burun kaputunun yerine (tools/fpv_kit.sh)
        fpv.vida_uzat()
    if not os.environ.get('BAT_FPV'):         # kit, bitmis modelin kopyasina takilir: paylar zaten kesilmis, ikinci kesim ucgenleri cogaltir
        import yol_payi
        yol_payi.calistir()                   # boru yataklari + takma yolu paylari (kesilmis parcayi yeniden kesmek degistirmez)
    views = arg("--views")
    baglanti_yaz()
    sahne.assemble(render=not arg("--no-render"), views=views.split(",") if isinstance(views, str) else None)
    print("DONE")


main()
