"""3d.html için Blender v3 modelinden web varlıkları üretir (montaj.blend'in kopyası üzerinde, kaydetmez).

    tools/web_model.sh            # out/montaj.blend → geçici kopya → bu betik

Yazar:
  assets/model/zifyr_v3.glb   out/zifyr_v3.glb ile aynı seçim ve ayarlar, Draco sıkıştırmalı
  assets/model/zifyr_v3.json  rig pivotları ve eksenleri, adlandırılmış noktalar, 288 LED pikselinin yeri,
                                  yönü, boyu ve zincir sırası (zone / side / idx / n / pos)

Koordinatlar glTF çerçevesinde: Blender (x, y, z) → (x, z, −y). x sol, y yukarı, z burun yönü, birim cm.
"""
import bpy, json, os, sys
from mathutils import Matrix

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = os.path.abspath(argv[0] if argv else os.path.join(os.path.dirname(__file__), '..', 'assets', 'model'))
os.makedirs(OUT, exist_ok=True)

C = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))          # Blender → glTF


def g(v):
    v = C @ v
    return [round(v.x, 4), round(v.y, 4), round(v.z, 4)]


def gq(m3):
    q = (C @ m3 @ C.transposed()).to_quaternion()
    return [round(q.x, 5), round(q.y, 5), round(q.z, 5), round(q.w, 5)]


ob = bpy.data.objects
ctl = ob['BAT_Kontrol']
for k in ('steer', 'wheel_rot', 'fin', 'airbrake', 'shield'):
    assert abs(ctl[k]) < 1e-6, f'{k} sıfır değil: GLB sıfır pozda yazılmalı'

# ---- GLB: sahne.py ile aynı seçim, Draco ----
for o in bpy.context.scene.objects:
    o.select_set(False)
root = bpy.data.collections['zifyr']
car = [o for c in root.children if c.name[:1].isdigit() for o in c.all_objects]      # rakamla başlayan BÜTÜN katmanlar (iskelet, taban, hava, park dahil)
for o in car:
    o.select_set(True)
bpy.context.view_layer.objects.active = car[0]
glb = os.path.join(OUT, 'zifyr_v3.glb')
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_selection=True, export_apply=True, export_yup=True,
                          export_cameras=False, export_animations=False, export_hierarchy_full_collections=True,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                          export_draco_position_quantization=14, export_draco_normal_quantization=10)

# ---- rig: hareketli her parçanın pivotu ve ekseni (taban nesnesinin dünya ekseni) ----
car_names = {o.name for o in car}


def kids(name):
    """Pivotun altındaki model nesneleri (araya giren rig_* boşları üzerinden değil, doğrudan)."""
    return sorted(c.name for c in ob[name].children if c.name in car_names)


def axis(name, i):
    base = ob[name].parent.matrix_world.to_3x3().normalized()
    return g(base.col[i].normalized())


rig = {}
for name, i in [('rig_fin_L', 0), ('rig_fin_R', 0), ('rig_fin_horn_L', 1), ('rig_fin_horn_R', 1), ('rig_airbrake', 0),
                ('rig_airbrake_horn', 0), ('rig_shield_arm', 1), ('rig_steer_FL', 2), ('rig_steer_FR', 2),
                ('rig_spin_FL', 0), ('rig_spin_FR', 0), ('rig_spin_RL', 0), ('rig_spin_RR', 0), ('rig_shield', 0),
                ('rig_fin_rod_L', 0), ('rig_fin_rod_R', 0), ('rig_airbrake_rod', 0), ('rig_tierod_FL', 0), ('rig_tierod_FR', 0)]:
    if name not in ob:                                   # opsiyonu kapalı mekanizma (servo, kol, çubuk, kalkan): boş kayıt, izleyici kırılmasın
        rig[name[4:]] = {'p': [0, 0, 0], 'axis': [1, 0, 0], 'parent': None, 'kids': [], 'yok': True}
        continue
    o = ob[name]
    rig[name[4:]] = {'p': g(o.matrix_world.translation), 'axis': axis(name, i), 'parent': o.parent.parent.name[4:] if o.parent.parent and o.parent.parent.name.startswith('rig_') else None,
                     'kids': kids(name)}
# çubuklar hedefe bakar (Blender'da damped track): hedef noktası ve hedefin bağlı olduğu pivot
for rod, tgt in [('fin_rod_L', 'rig_fin_rod_L_hedef'), ('fin_rod_R', 'rig_fin_rod_R_hedef'), ('airbrake_rod', 'rig_airbrake_rod_hedef'),
                 ('tierod_FL', 'rig_tierod_FL_hedef'), ('tierod_FR', 'rig_tierod_FR_hedef')]:
    if tgt not in ob or rig[rod].get('yok'):
        rig[rod].update(target=[0, 0, 0], target_on=None)
        continue
    t = ob[tgt]
    rig[rod]['parent'] = ob['rig_' + rod].parent.name[4:]
    rig[rod]['target'] = g(t.matrix_world.translation)
    rig[rod]['target_on'] = t.parent.name[4:]
rig['shield']['parent'] = None

pts = {}
for o in ob:
    if o.name.startswith('pt_'):
        m = o.matrix_world
        pts[o.name[3:]] = {'p': g(m.translation), 'd': g((m.to_3x3() @ __import__('mathutils').Vector((0, -1, 0))).normalized())}

# ---- LED pikselleri: zincir nesnelerinde piksel başına 8 köşeli kutu ----
dg = bpy.context.evaluated_depsgraph_get()
ZN = ['v', 'intake', 'hood', 'gill', 'sill', 'fin', 'tail']
px = {}
for name in ['LED_chain0', 'LED_chain1', 'LED_chain2', 'LED_chain3', 'LED_fin_L', 'LED_fin_R']:
    o = ob[name]
    me = o.evaluated_get(dg).data
    A = {k: me.attributes[k].data for k in ('zone', 'side', 'idx', 'chain', 'chain_index', 'n', 'pos', 'rot', 'size')}
    for v in me.vertices:
        i = v.index
        key = (A['chain'][i].value, A['chain_index'][i].value)
        r = px.setdefault(key, {'obj': name, 'sum': [0.0, 0.0, 0.0], 'c': 0, 'i': i, 'A': A, 'mw': o.matrix_world.copy()})
        w = o.matrix_world @ v.co
        r['sum'] = [r['sum'][j] + w[j] for j in range(3)]
        r['c'] += 1
rows = []
from mathutils import Euler, Vector
for (ch, ci), r in sorted(px.items()):
    A, i = r['A'], r['i']
    cen = Vector([s / r['c'] for s in r['sum']])
    rot = (r['mw'].to_3x3().normalized() @ Euler(A['rot'][i].vector, 'XYZ').to_matrix())
    size = A['size'][i].vector
    fin = 1 if r['obj'] == 'LED_fin_L' else -1 if r['obj'] == 'LED_fin_R' else 0
    rows.append([ch, ZN[A['zone'][i].value], A['side'][i].value, A['idx'][i].value, A['n'][i].value, round(A['pos'][i].value, 4),
                 *g(cen), *gq(rot), round(size.x, 3), round(size.y, 3), round(size.z, 3), fin])
chains = [sum(1 for r in rows if r[0] == c) for c in range(4)]
assert len(rows) == ctl['led_count'] and ','.join(map(str, chains)) == ctl['led_chains'], (len(rows), chains)

data = {
    'kaynak': 'blender/v3/out/montaj.blend (tools/web_model.py)',
    'cerceve': 'glTF: x sol, y yukarı, z burun; cm',
    'props': {k: ctl[k] for k in ('wheelbase_m', 'track_m', 'wheel_r_m', 'rear_axle_m', 'len_front_m', 'len_rear_m', 'half_w_m', 'led_count', 'led_chains', 'led_gain')},
    'rig': rig,
    'opsiyon': json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'blender', 'v3', 'moduller.json'), encoding='utf-8')).get('opsiyon', {}),
    'points': pts,
    'led': {'chains': chains, 'cols': ['chain', 'zone', 'side', 'idx', 'n', 'pos', 'x', 'y', 'z', 'qx', 'qy', 'qz', 'qw', 'sx', 'sy', 'sz', 'fin'], 'px': rows},
}
with open(os.path.join(OUT, 'zifyr_v3.json'), 'w') as f:
    json.dump(data, f, separators=(',', ':'), ensure_ascii=False)
print('WEB', glb, os.path.getsize(glb), 'px', len(rows), chains)
