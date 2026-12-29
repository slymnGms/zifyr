"""cizimler/fpv/ gorselleri.  BAT_FPV=<tur> Blender -b out-fpv-<tur>/montaj.blend -t 4 -P tools/fpv_gorsel.py -- <ad,ad|hepsi> [genislik] [ornek]
Ad: takili, sokulurken, koltuk, kesit. Dosya kaydedilmez. Once tools/fpv_kit.sh."""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

V3 = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(V3, 'src'))
import fpv                    # noqa: E402

ARG = sys.argv[sys.argv.index('--') + 1:]
W, ORNEK = int(ARG[1]) if len(ARG) > 1 else 1600, int(ARG[2]) if len(ARG) > 2 else 64
CIK = os.environ.get('BAT_CIZIM') or os.path.join(V3, '..', '..', 'cizimler', 'fpv')
os.makedirs(CIK, exist_ok=True)
sc = bpy.context.scene
OB = bpy.data.objects
HL = 28.8 - OB['chassis_plate'].matrix_world.translation.y
Q = lambda x, s, z: Vector((x, s - HL, z))                                                    # noqa: E731
for ob in list(sc.objects):
    if ob.type in ('LIGHT', 'CAMERA') or ob.name == 'ground':
        bpy.data.objects.remove(ob)
for ob in bpy.data.collections['zifyr'].all_objects:
    if ob.name.startswith(('LED', 'rig_', 'pt_')):
        ob.hide_render = True
EK = []


def mat(ad, renk, puru=.6, alfa=1.0, metal=0.0, isi=0):
    m = bpy.data.materials.get('fg_' + ad) or bpy.data.materials.new('fg_' + ad)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    for k, v in (('Base Color', (*renk, 1)), ('Roughness', puru), ('Alpha', alfa), ('Metallic', metal), ('Emission Color', (*renk, 1)), ('Emission Strength', isi)):
        b.inputs[k].default_value = v
    return m


def kutu(c, b, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    ob = bpy.context.object
    ob.scale = b
    ob.data.materials.append(m)
    EK.append(ob)
    return ob


def isik(yer, hedef, boy, guc):
    L = bpy.data.lights.new('i', 'AREA')
    L.size, L.energy = boy, guc
    ob = bpy.data.objects.new('i', L)
    ob.matrix_world = Matrix.Translation(yer) @ (Vector(yer) - Vector(hedef)).to_track_quat('Z', 'Y').to_matrix().to_4x4()
    sc.collection.objects.link(ob)
    EK.append(ob)


KAPUT = [n for n in ('body_hood_nose', 'fpv_cam', 'hinge_tongue_nose', 'miknatis_hood_nose') if n in OB]
DELTA = {}


def oynat(ad, v):
    ob = OB[ad]
    DELTA.setdefault(ad, ob.matrix_world.copy())
    ob.matrix_world = Matrix.Translation(v) @ DELTA[ad]


# kamera: (yer, hedef, mercek mm | ('orto', genislik) | ('gorus', yatay derece), kirpma baslangici)
def s_takili():
    return Q(58, -62, 40), Q(0, 27, 6.0), 62, .5


def s_sokulurken():
    for n in KAPUT:
        oynat(n, Vector((0, -8.5, 10.5)))
    return Q(44, -16, 36), Q(0, 9.5, 13.6), 56, .5


def s_koltuk():
    beyaz, asfalt, kirmizi = mat('cizgi', (.75, .75, .73), .8), mat('asfalt', (.055, .057, .062), .9), mat('koni', (.55, .02, .012), .6)
    kutu(Q(0, -1500, -.5), (78, 3200, .98), asfalt)
    for x in (-36, 36):
        kutu(Q(x, -1500, 0), (1.6, 3200, .05), beyaz)
    for i in range(40):
        kutu(Q(0, -25 - i * 38, 0), (1.4, 17, .05), beyaz)
    for i, (x, s) in enumerate(((-25, -75), (25, -75), (-25, -150), (25, -150), (-25, -235), (25, -235))):
        bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=3, radius2=.5, depth=10, location=Q(x, s, 5))
        bpy.context.object.data.materials.append(kirmizi)
        EK.append(bpy.context.object)
    g = fpv.GOZ[fpv.TUR]
    OB['fpv_kamera'].hide_render = True
    p = Q(0, g['s'] + g['tepe'], g['z'])
    return p, p + Vector((0, -10, 0)), ('gorus', g['yatay']), .05


def s_kesit():
    """Araci x = 0,02'den gercekten keser (dosya kaydedilmez): isik icine girer, kesilen yuzler kapanir."""
    X0, yuz = .02, mat('kesik', (.34, .02, .015), .7)
    for ob in [q for q in bpy.data.collections['zifyr'].all_objects if q.type == 'MESH' and not q.hide_render]:
        M = ob.matrix_world.copy()
        xs = [(M @ Vector(q)).x for q in ob.bound_box]
        if min(xs) >= X0:
            ob.hide_render = True
            continue
        if max(xs) <= X0:
            continue
        b = bmesh.new()
        b.from_mesh(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
        b.transform(M)
        ke = bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], dist=1e-5, plane_co=(X0, 0, 0), plane_no=(1, 0, 0), clear_outer=True)['geom_cut']
        me = bpy.data.meshes.new(ob.name + '_k')
        for m in ob.data.materials:
            me.materials.append(m)
        if not ob.name.startswith(('fpv_cam', 'cam_', 'body_glass')):
            f = bmesh.ops.holes_fill(b, edges=[e for e in ke if isinstance(e, bmesh.types.BMEdge)], sides=0)['faces']
            if ob.name in ('body_hood_nose', 'fpv_yatak', 'fpv_ray'):
                me.materials.append(yuz)
                for q in f:
                    if isinstance(q, bmesh.types.BMFace):
                        q.material_index = len(me.materials) - 1
        b.to_mesh(me)
        b.free()
        ob.modifiers.clear()
        ob.data = me
        ob.matrix_world = Matrix()
    return Q(300, 13.2, 10.9), Q(0, 13.2, 10.9), ('orto', 12.0), .5


for m_ in bpy.data.materials:                                          # eski derlemede de ayni gorunsun: film mat, berrak bolgede yansima az
    b_ = m_.node_tree.nodes.get('Principled BSDF') if m_.node_tree else None
    if b_ and 'fpv_fume' in m_.name:
        b_.inputs['Roughness'].default_value, b_.inputs['Alpha'].default_value = .85, .94
        b_.inputs['Base Color'].default_value = (.0037, .0037, .0044, 1)
    if b_ and 'fpv_berrak' in m_.name:
        b_.inputs['Specular IOR Level'].default_value = .12
SAHNE = dict(takili=s_takili, sokulurken=s_sokulurken, koltuk=s_koltuk, kesit=s_kesit)


def cek(ad):
    p, h, mm, bas = SAHNE[ad]()
    if ad != 'koltuk':
        kutu(Vector((0, 0, -.51)), (1800, 1800, 1), mat('zemin', (.30, .31, .33), .75))
    else:
        kutu(Vector((0, 0, -1.6)), (9000, 9000, 1), mat('zemin2', (.16, .17, .17), .9))
    v = (p - h).normalized()
    R = min((p - h).length, 60)
    yan = Vector((-v.y, v.x, 0)).normalized()
    c = h
    if ad == 'koltuk':
        c, R = Q(0, -20, 0), 90
    if ad == 'kesit':
        isik(Q(70, 6, 40), h, 50, 26000)
    isik(c + (v * .35 + yan * .75 + Vector((0, 0, .8))) * R * .9, c, R * .7, 5.2 * R * R)
    isik(c + (v * .5 - yan * .8 + Vector((0, 0, .45))) * R * .9, c, R * .5, 2.0 * R * R)
    isik(c + (-v * .9 + Vector((0, 0, .8))) * R * .9, c, R * .5, 3.6 * R * R)
    cam = bpy.data.objects.new('k', bpy.data.cameras.new('k'))
    d = cam.data
    d.clip_end, d.clip_start = 9000, bas
    oran = .64
    if isinstance(mm, tuple) and mm[0] == 'orto':
        d.type, d.ortho_scale = 'ORTHO', mm[1]
    elif isinstance(mm, tuple):
        d.sensor_fit, d.angle = 'HORIZONTAL', math.radians(mm[1])
        g = fpv.GOZ[fpv.TUR]
        oran = math.tan(math.radians(g['dikey'] / 2)) / math.tan(math.radians(g['yatay'] / 2))
    else:
        d.lens = mm
    cam.matrix_world = Matrix.Translation(p) @ v.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    sc.collection.objects.link(cam)
    EK.append(cam)
    sc.camera = cam
    r = sc.render
    r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage = 'CYCLES', W, int(W * oran), 100
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.device = ORNEK, True, 'CPU'
    r.threads_mode, r.threads = 'FIXED', 4
    w = sc.world or bpy.data.worlds.new('w')
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes.clear()
    b, o_ = w.node_tree.nodes.new('ShaderNodeBackground'), w.node_tree.nodes.new('ShaderNodeOutputWorld')
    b.inputs[0].default_value, b.inputs[1].default_value = (.62, .65, .70, 1), .55
    w.node_tree.links.new(b.outputs[0], o_.inputs[0])
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.exposure = dict(koltuk=.6, kesit=.5).get(ad, 1.0)
    r.image_settings.file_format, r.image_settings.quality = 'JPEG', 88
    r.filepath = os.path.join(CIK, '%s-%s.jpg' % (ad, fpv.TUR))
    bpy.ops.render.render(write_still=True)
    print('GORSEL', r.filepath)
    while EK:
        bpy.data.objects.remove(EK.pop())
    OB['fpv_kamera'].hide_render = False
    for n, M in DELTA.items():
        OB[n].matrix_world = M
    DELTA.clear()


for ad in (SAHNE if ARG[0] == 'hepsi' else ARG[0].split(',')):
    cek(ad)
