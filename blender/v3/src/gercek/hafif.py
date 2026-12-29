# -*- coding: utf-8 -*-
"""
hafif.py - web modeli icin hafif surum: kartlarin eski (az ucgenli) agi kalir, ustlerine gercekci kartin dik cekilmis gorseli kaplanir.
  1) Blender -b out/montaj_gercek.blend -P src/gercek/hafif.py -- cek        -> doku/hafif/<kart>_<yuz>.jpg + hafif.json (bir kez; kart gorunumu degisince)
  2) Blender -b out/montaj_gercek.blend -P src/gercek/hafif.py -- etiket     -> doku/hafif/etiketler.json (etiket yerleri degisince)
  3) tools/web_model.sh: uygula() ana modele, etiket_kur() ayri etiket dosyasina
  Deneme: Blender -b out/montaj.blend -P src/gercek/hafif.py -- dene         -> out/deneme_web (assets/ yazilmaz)
"""
import json
import os
import sys
import bpy
from mathutils import Matrix, Vector
BURASI = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(os.path.dirname(BURASI))
YER = os.path.join(KOK, 'doku', 'hafif')
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
# kart: ([bakis normali, goruntunun yukarisi], ...), piksel/cm
KART = {'guc_karti': ([(Z, Y)], 78), 'ana_kart': ([(Z, Y)], 78), 'pi5': ([(Z, Y)], 78), 'zone_F': ([(Z, Y)], 78), 'zone_R': ([(-Y, Z), (Y, Z)], 70),
        'pi_serit': ([(Z, Y)], 70), 'gnss_modul': ([(Z, Y)], 70), 'port_karti': ([(Z, Y)], 60), 'yan_karti_L': ([(-X, Z)], 60), 'yan_karti_R': ([(X, Z)], 60),
        'motor_karti': ([(X, Z)], 70)}


def _sinir(me, sag, yuk):
    a, b = [v.co.dot(sag) for v in me.vertices], [v.co.dot(yuk) for v in me.vertices]
    return min(a), max(a), min(b), max(b)


def cek():
    os.makedirs(YER, exist_ok=True)
    sc = bpy.context.scene
    for o in list(sc.objects):
        if o.type in ('LIGHT', 'CAMERA'):
            bpy.data.objects.remove(o)
    w = bpy.data.worlds.new('hafif')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = 1.15          # duz isik: golge yok, yalniz ortam kapanmasi
    sc.world = w
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = 'Standard'
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 78
    for c in bpy.data.collections:
        c.hide_render = False
    kam = bpy.data.objects.new('kam', bpy.data.cameras.new('kam'))
    kam.data.type = 'ORTHO'
    sc.collection.objects.link(kam)
    sc.camera = kam
    eksik = [ad for ad in KART if bpy.data.objects.get(ad) is None]
    if eksik:
        raise SystemExit('hafif: kartlar sahnede yok (out/montaj_gercek.blend ile ac): ' + ', '.join(eksik))
    bil = {}
    for ad, (yon, pk) in KART.items():
        ob = bpy.data.objects.get(ad)
        if ob is None:
            continue
        for o in sc.objects:
            o.hide_render = o is not ob
        bil[ad] = []
        for i, (n, yuk) in enumerate(yon):
            sag = yuk.cross(n)
            a0, a1, b0, b1 = _sinir(ob.data, sag, yuk)
            R = Matrix((sag, yuk, n)).transposed().to_4x4()
            kam.matrix_world = ob.matrix_world @ (Matrix.Translation(sag * (a0 + a1) / 2 + yuk * (b0 + b1) / 2 + n * (max(v.co.dot(n) for v in ob.data.vertices) + 5)) @ R)
            kam.data.ortho_scale = max(a1 - a0, b1 - b0)
            sc.render.resolution_x, sc.render.resolution_y = int((a1 - a0) * pk), int((b1 - b0) * pk)
            sc.render.resolution_percentage = 100
            f = '%s_%d.jpg' % (ad, i)
            sc.render.filepath = os.path.join(YER, f)
            bpy.ops.render.render(write_still=True)
            bil[ad].append(dict(dosya=f, n=list(n), sag=list(sag), yuk=list(yuk), k=[a0, a1, b0, b1]))
            print('HAFIF %s %dx%d %d KB' % (f, sc.render.resolution_x, sc.render.resolution_y, os.path.getsize(sc.render.filepath) // 1024))
    json.dump(bil, open(os.path.join(YER, 'hafif.json'), 'w'), indent=1)


def uygula():
    """Acik montajdaki kart aglarina gorseli kaplar: yalniz bakis yonune donuk yuzler. Ag, ad, yer degismez."""
    for ad, L in json.load(open(os.path.join(YER, 'hafif.json'))).items():
        ob = bpy.data.objects.get(ad)
        if ob is None:
            continue
        me = ob.data
        uv = me.uv_layers.get('UVMap') or me.uv_layers.new(name='UVMap')
        for g in L:
            n, sag, yuk, (a0, a1, b0, b1) = Vector(g['n']), Vector(g['sag']), Vector(g['yuk']), g['k']
            m = bpy.data.materials.new('mat_web_' + g['dosya'][:-4])
            m.use_nodes = True
            b = m.node_tree.nodes['Principled BSDF']
            t = m.node_tree.nodes.new('ShaderNodeTexImage')
            t.image = bpy.data.images.load(os.path.join(YER, g['dosya']), check_existing=True)
            m.node_tree.links.new(t.outputs[0], b.inputs['Base Color'])
            b.inputs['Roughness'].default_value = .5
            me.materials.append(m)
            k = len(me.materials) - 1
            for f in me.polygons:
                if f.normal.dot(n) > .7:
                    f.material_index = k
                    for li in f.loop_indices:
                        p = me.vertices[me.loops[li].vertex_index].co
                        uv.data[li].uv = ((p.dot(sag) - a0) / (a1 - a0), (p.dot(yuk) - b0) / (b1 - b0))


def etiket_yaz():
    """montaj_gercek.blend'deki etiketlerin az ucgenli hali: ana nesnenin yerel noktalari + kucuk dokudaki yeri."""
    E = {'etk_' + e['kod'] + ('_' + e['uc'] if e['uc'] else ''): e for e in json.load(open(os.path.join(KOK, 'doku', 'etiket', 'etiketler.json'), encoding='utf-8'))['etiket']}
    out = {}
    for ob in bpy.data.objects:
        if ob.name not in E:
            continue
        e = E[ob.name]
        nx, ny, X, Y_ = (24, 10, (0, 6, 12, 18, 24), (0, 5, 10)) if not e['uc'] else (34, 8, (0, 5, 10, 14, 17, 20, 24, 29, 34), (0, 4, 8))
        me, uv = ob.data, {}
        if e['uc'] and len(me.vertices) == 2 * 49 * 9:                  # iki teli saran etiket: sarma bolumu iki kat sik
            nx, X = 48, (0, 5, 10, 14, 17, 20, 24, 28, 31, 34, 38, 43, 48)
        assert len(me.vertices) == 2 * (nx + 1) * (ny + 1), ob.name
        for f in me.polygons[:nx * ny]:
            for li in f.loop_indices:
                uv[me.loops[li].vertex_index] = me.uv_layers[0].data[li].uv
        x, y, w, h = e['web']
        v, t = [], []
        for j in Y_:
            for i in X:
                k = j * (nx + 1) + i
                v.append([round(q, 4) for q in me.vertices[k].co])
                t.append([round(x + w * (uv[k][0] * 210 - e['x']) / e['w'], 5), round(y + h * (1 - ((1 - uv[k][1]) * 297 - e['y']) / e['h']), 5)])
        out[ob.name] = {'ana': ob.parent.name, 'nx': len(X) - 1, 'ny': len(Y_) - 1, 'v': v, 'uv': t}
    json.dump(out, open(os.path.join(YER, 'etiketler.json'), 'w'))
    print('HAFIF etiket %d' % len(out))


def etiket_kur():
    """Etiket nesnelerini ayri dosya icin kurar: ag, yapistigi parcanin YEREL cercevesinde, nesne sifir konumda; parcanin adi 'ana' ozelliginde. -> nesneler"""
    m = bpy.data.materials.new('mat_web_etiket')
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    t = m.node_tree.nodes.new('ShaderNodeTexImage')
    t.image = bpy.data.images.load(os.path.join(YER, 'etiketler.png'), check_existing=True)
    m.node_tree.links.new(t.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .5
    m.use_backface_culling = True          # kablo etiketinin sirt sirta iki yuzu birbirine karismasin
    out = []
    for ad, e in json.load(open(os.path.join(YER, 'etiketler.json'))).items():
        if bpy.data.objects.get(e['ana']) is None:
            raise ValueError('%s: %s modelde yok, once src/gercek/hafif.py -- etiket' % (ad, e['ana']))
        w = e['nx'] + 1
        me = bpy.data.meshes.new(ad)
        me.from_pydata(e['v'], [], [(j * w + i, j * w + i + 1, j * w + i + 1 + w, j * w + i + w) for j in range(e['ny']) for i in range(e['nx'])])
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        uv = me.uv_layers.new(name='UVMap')
        for li, l in enumerate(me.loops):
            uv.data[li].uv = e['uv'][l.vertex_index]
        me.materials.append(m)
        ob = bpy.data.objects.new(ad, me)
        ob['ana'] = e['ana']
        bpy.context.scene.collection.objects.link(ob)
        out.append(ob)
    return out


def _dene():
    """tools/web_model.py'yi oldugu gibi, baska klasore kosar."""
    import runpy
    wm = os.path.join(os.path.dirname(os.path.dirname(KOK)), 'tools', 'web_model.py')
    sys.argv = [wm, '--', os.path.join(KOK, 'out', 'deneme_web')]
    runpy.run_path(wm, run_name='__main__')


if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    {'cek': cek, 'dene': _dene, 'etiket': etiket_yaz}[a[0] if a else 'cek']()
