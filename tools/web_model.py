"""3d.html için Blender v3 modelinden web varlıkları üretir (montaj.blend'in kopyası üzerinde, kaydetmez).

    tools/web_model.sh            # out/montaj.blend → geçici kopya → bu betik

Yazar:
  assets/model/zifyr_v3.glb   out/zifyr_v3.glb ile aynı seçim ve ayarlar, Draco sıkıştırmalı; kartların üstünde gerçekçi kartın görseli
                                  (blender/v3/src/gercek/hafif.py). En çok 3 MB
  assets/model/zifyr_v3_etiket.glb   parça ve kablo etiketleri; 3D sayfa yalnız istenince indirir
  assets/model/zifyr_v3.json  rig pivotları ve eksenleri, adlandırılmış noktalar, 288 LED pikselinin yeri,
                                  yönü, boyu ve zincir sırası (zone / side / idx / n / pos), kabloların gerçek yolu (kablo_orta.py)

Koordinatlar glTF çerçevesinde: Blender (x, y, z) → (x, z, −y). x sol, y yukarı, z burun yönü, birim cm.
"""
import bpy, json, os, struct, sys
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = os.path.abspath(argv[0] if argv else os.path.join(os.path.dirname(__file__), '..', 'assets', 'model'))
os.makedirs(OUT, exist_ok=True)
SINIR = 3_000_000                                        # ana modelin en büyük boyu, bayt: telefonda ilk açılış
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'blender', 'v3', 'src'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gercek import hafif  # noqa: E402
import kablo_orta  # noqa: E402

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



def ortakla(on_ek):
    """Aynı parçanın kopyaları (park sensörleri, vidalar) tek ağı paylaşır: köşeleri dönme ve ötelemeyle birebir örtüşen nesne ilkinin ağını alır.
    Görüntü değişmez, dosya kısalır (26 Aralık 2026: yan kameralar ve ucuz parçalarla 3 MB sınırı 58 kB aşılmıştı). → paylaşan nesne sayısı"""
    ilk, n = {}, 0
    for q in sorted((q for q in ob if q.type == 'MESH' and q.name.startswith(on_ek)), key=lambda q: q.name):
        me = q.data
        if q.modifiers or q.children or q.animation_data or me.users > 1 or len(me.vertices) < 4 or q.matrix_world.determinant() <= 0:
            continue
        v = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get('co', v)
        v = v.reshape(-1, 3)
        k = (len(v), tuple(m.name for m in me.materials), tuple(m.material.name if m.material else '' for m in q.material_slots),
             tuple((tuple(f.vertices), f.material_index, f.use_smooth) for f in me.polygons))
        for a, b in ilk.get(k, []):                          # b → v: en iyi dönme (Kabsch)
            cb, cv = b.mean(0), v.mean(0)
            U, _, W = np.linalg.svd((b - cb).T @ (v - cv))
            R = W.T @ np.diag([1, 1, np.sign(np.linalg.det(W.T @ U.T))]) @ U.T
            if np.abs((b - cb) @ R.T + cv - v).max() < .0005:    # 0,005 mm
                q.matrix_world = q.matrix_world @ (Matrix.Translation(Vector(cv)) @ Matrix(R.tolist()).to_4x4() @ Matrix.Translation(Vector(-cb)))
                q.data = a.data
                n += 1
                break
        else:
            ilk.setdefault(k, []).append((q, v))
    return n


KABLO = kablo_orta.topla()                               # gerçek kablo yolları; ağlar birleşmeden önce okunur
print('WEB ortak ağ: park %d, vida %d, fiş %d' % (ortakla('park_'), ortakla('vida_'), ortakla('fis_')))

# ---- GLB: sahne.py ile aynı seçim, Draco ----
hafif.uygula()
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



def baslik_kisalt(yol):
    """GLB başlığındaki sayılar 32 bitlik, dışa aktarıcı 17 basamak yazar. 9 basamak aynı 32 bitlik sayıyı verir, 'mode': 4 (üçgen) zaten varsayılandır: görüntü değişmez, dosya kısalır."""
    with open(yol, 'rb') as f:
        b = f.read()
    n = struct.unpack('<I', b[12:16])[0]

    def kisa(o):
        if isinstance(o, float):
            for k in (6, 7, 8, 9):
                q = float('%.*g' % (k, o))
                if struct.pack('<f', q) == struct.pack('<f', o):
                    return int(q) if q == int(q) and abs(q) < 1e6 else q
            return o
        return {k: kisa(v) for k, v in o.items() if (k, v) != ('mode', 4)} if isinstance(o, dict) else [kisa(v) for v in o] if isinstance(o, list) else o
    j = json.dumps(kisa(json.loads(b[20:20 + n])), separators=(',', ':'), ensure_ascii=False).encode()
    j += b' ' * (-len(j) % 4)
    kalan = b[20 + n:]
    with open(yol, 'wb') as f:
        f.write(b[:8] + struct.pack('<II', 20 + len(j) + len(kalan), len(j)) + b[16:20] + j + kalan)


baslik_kisalt(glb)
assert os.path.getsize(glb) <= SINIR, f'model {os.path.getsize(glb)} bayt, sınır {SINIR}'

# ---- etiketler: ayrı dosya. Her ağ yapıştığı parçanın yerel çerçevesinde; 3D sayfa onu 'ana' adlı parçaya takar (Draco yok: 100 küçük ağda kazandırmaz) ----
for o in bpy.context.scene.objects:
    o.select_set(False)
etiketler = hafif.etiket_kur()
for o in etiketler:
    o.select_set(True)
bpy.context.view_layer.objects.active = etiketler[0]
etk = os.path.join(OUT, 'zifyr_v3_etiket.glb')
bpy.ops.export_scene.gltf(filepath=etk, export_format='GLB', use_selection=True, export_yup=True, export_extras=True, export_cameras=False, export_animations=False)
for o in etiketler:
    bpy.data.objects.remove(o)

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
    'kablo': KABLO,
    'led': {'chains': chains, 'cols': ['chain', 'zone', 'side', 'idx', 'n', 'pos', 'x', 'y', 'z', 'qx', 'qy', 'qz', 'qw', 'sx', 'sy', 'sz', 'fin'], 'px': rows},
}
with open(os.path.join(OUT, 'zifyr_v3.json'), 'w') as f:
    json.dump(data, f, separators=(',', ':'), ensure_ascii=False)
print('WEB', glb, os.path.getsize(glb), 'etiket', os.path.getsize(etk), 'px', len(rows), chains)
