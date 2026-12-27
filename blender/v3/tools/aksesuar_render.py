"""cizimler/aksesuar/ gorselleri.   Blender -b out/montaj_gercek.blend -P tools/aksesuar_render.py -- <ad,ad|hepsi> [genislik] [ornek]
Arac modeli degismez, kaydedilmez. Once tools/aksesuar_stl.py (out/aksesuar.blend)."""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

BURASI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BURASI)
import aksesuar_yer as yr                                                                    # noqa: E402
from aksesuar_yer import I, Rz, Tr, ao, at, yo                                                # noqa: E402

ARG = sys.argv[sys.argv.index('--') + 1:]
W, ORNEK = int(ARG[1]) if len(ARG) > 1 else 1200, int(ARG[2]) if len(ARG) > 2 else 48
CIK = os.path.join(BURASI, '..', '..', '..', 'cizimler', 'aksesuar')
os.makedirs(CIK, exist_ok=True)
sc = bpy.context.scene
for ob in list(sc.objects):
    if ob.type in ('LIGHT', 'CAMERA') or ob.name == 'ground':
        bpy.data.objects.remove(ob)
ARAC = list(bpy.data.collections['zifyr'].all_objects)
KOK = [x for x in ARAC if x.parent is None or x.parent not in ARAC]
KOK_M = {x: x.matrix_world.copy() for x in KOK}
S = yr.yukle()
EK = []


def mat(ad, renk, puru=.55, metal=0.0, alfa=1.0):
    m = bpy.data.materials.get('ak_' + ad)
    if not m:
        m = bpy.data.materials.new('ak_' + ad)
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value, b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value = (*renk, 1), puru, metal
        b.inputs['Alpha'].default_value = alfa
    return m


SIYAH, GRI, KIRMIZI = mat('siyah', (.014, .015, .017), .62), mat('gri', (.060, .063, .070), .6), mat('kirmizi', (.55, .010, .008), .5)
TPU, ALU, AHSAP, BEYAZ = mat('tpu', (.008, .008, .009), .8), mat('alu', (.62, .63, .65), .32, 1), mat('ahsap', (.52, .36, .20), .7), mat('beyaz', (.80, .80, .78), .8)
RENK = {'takoz_b': SIYAH, 'takoz_a': GRI, 'koni': SIYAH, 'sehpa_ayak': SIYAH, 'sehpa_cita': GRI, 'sehpa_kol': GRI, 'telefon_ust': SIYAH, 'telefon_masa': SIYAH, 'telefon_kol': SIYAH, 'tepsi_kapak': SIYAH, 'aski_kol': SIYAH}


def koy(ad, M=I, m=None):
    """Parca + (varsa) kirmizi gecmesi."""
    for a, mm in ((ad, m or (KIRMIZI if ad.startswith('kapak') else TPU if 'TPU' in ad else RENK.get(ad, GRI))), ('vurgu_' + ad, KIRMIZI)):
        if a in S:
            ob = bpy.data.objects.new(a, S[a].data.copy())
            ob.data.materials.clear()
            ob.data.materials.append(mm)
            ob.matrix_world = M
            sc.collection.objects.link(ob)
            EK.append(ob)


def govde(isl, m, M=I):
    from aksesuar_stl import csg
    ob = csg(isl, 'ek')
    ob.data.materials.append(m)
    ob.matrix_world = M
    EK.append(ob)
    return ob


def arac(goster=True, M=I):
    for x in ARAC:
        x.hide_render = not goster or x.name.startswith(('LED', 'rig_'))
    for x in KOK:
        x.matrix_world = M @ KOK_M[x]


def isaret(no, M, kart=ao.KART):
    """Levhaya yapistirilmis gercek isaret sayfasi: isaretler/*.svg icindeki dikdortgenler."""
    import glob
    import re
    f = [y for y in glob.glob(os.path.join(BURASI, '..', '..', '..', 'isaretler', '*.svg')) if re.search(r'-%d\.svg$' % no, y) and ('levha' in y or 'park' in y or 'baslangic' in y or 'bolum' in y)][0]
    t = open(f).read()
    govde([ao.B('+', -10.5, 10.5, -kart / 2, kart / 2, 0, 29.7)], BEYAZ, M)
    v, fc = [], []
    for x, y, w, h in ([float(q) for q in r] for r in re.findall(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', t)):
        i = len(v)
        X = lambda a: a / 10 - 10.5                                                          # noqa: E731
        v += [(X(x), -kart / 2 - .01, 29.7 - y / 10), (X(x + w), -kart / 2 - .01, 29.7 - y / 10), (X(x + w), -kart / 2 - .01, 29.7 - (y + h) / 10), (X(x), -kart / 2 - .01, 29.7 - (y + h) / 10)]
        fc.append((i, i + 1, i + 2, i + 3))
    me = bpy.data.meshes.new('isaret')
    me.from_pydata(v, [], fc)
    ob = bpy.data.objects.new('isaret', me)
    me.materials.append(mat('murekkep', (.01, .01, .01), .8))
    ob.matrix_world = M
    sc.collection.objects.link(ob)
    EK.append(ob)


def cubuk(a, b, r=yo.DIREK / 2, m=None):
    a, b = Vector(a), Vector(b)
    ob = govde([ao.C('+', (0, 0, 0), r, (b - a).length)], m or AHSAP, Matrix.Translation((a + b) / 2) @ Vector((0, 0, 1)).rotation_difference(b - a).to_matrix().to_4x4())
    return ob


def profil(M=I):
    a = at.PR / 2
    L = at.PROFIL_BOY / 2
    govde([ao.B('+', -a, a, -L, L, at.PZ - a, at.PZ + a), ao.B('-', -a + .2, a - .2, -L - 1, L + 1, at.PZ - a + .2, at.PZ + a - .2)], ALU, M)


# ---------------- sahneler: her biri (kamera, hedef, mercek, zemin z) doner ----------------
def s_takoz():
    arac()
    for ad, M in yr.takozlar()[:8]:
        koy(ad, M)
    return (52, -58, 17), (13.5, -15.5, 3.2), 95, 0


def s_takoz_parca():
    arac(False)
    M = Tr(-13, 0, 0)
    for a in ('takoz_a', 'takoz_b', 'takoz_taban_TPU95A'):
        koy(a, M)
    koy('takoz_taban_TPU95A', M @ Matrix.Scale(-1, 4, (0, 1, 0)))
    koy('takoz_a', Tr(-3, 7, 0) @ M), koy('takoz_b', Tr(-3, 11, 0) @ M)
    return (24, -16, 17), (0, 4.5, .6), 60, 0


def s_kapi():
    arac(M=Tr(0, 50, 0) @ Rz(180))                                                            # isaretin yuzune dogru gelip kapidan gecmis
    a, h = yo.KAPI['aralik'] / 2, yo.KAPI['h']
    for s in (1, -1):
        M = Tr(s * a, 0, 0)
        koy('koni', M), koy('direk_yuva', M), koy('kapi_kose', M if s < 0 else M @ Rz(180))
        cubuk((s * a, 0, 0), (s * a, 0, h - 1))
    cubuk((-a + 1, 0, h), (a - 1, 0, h))
    M = Tr(-a - 19.5, 0, 0)
    koy('koni', M), isaret(10, M @ Tr(0, 0, yo.KO['yarik']))
    for i in range(3):
        koy('koni', Tr(a + 22, 6, i * yr.istif()))
    return (-52, -150, 62), (-6, 10, 18), 41, 0


def s_isaret():
    arac(False)
    koy('koni', Tr(-15, 0, 0)), isaret(51, Tr(-15, 0, yo.KO['yarik']))
    koy('park_ayak', Tr(15 + 10.5, 0, 0)), koy('park_ayak', Tr(15 - 10.5, 0, 0) @ Rz(180))
    isaret(2, Tr(15, 0, 0))
    return (-22, -86, 34), (1, 0, 14.5), 50, 0


def s_koni():
    arac(False)
    for i in range(5):
        koy('koni', Tr(-10, 0, i * yr.istif()))
    koy('koni', Tr(10, 0, 0)), koy('direk_yuva', Tr(10, 0, 0)), koy('kapi_kose', Tr(4, -12, 1 - yo.KAPI['h'] + 1) @ Tr(0, 0, 0))
    return (30, -60, 34), (1, -1, 5), 62, 0


def _sehpa(aci):
    M = yr.don(aci)
    arac(M=M)
    for x in ARAC:
        if x.name.startswith(('kizak', 'vida_kizak')) and 'somun' not in x.name:
            x.hide_render = True
    for ad, m in yr.sehpa():
        koy(ad, M @ m)
    profil(M)
    for ad, m in yr.sehpa_sabit():
        koy(ad, m)
    return at.ZC - at.SE['h']


def s_sehpa_ters():
    z = _sehpa(180)
    return (88, -92, 42), (0, -3, -1.5), 51, z


def s_sehpa_yan():
    z = _sehpa(90)
    return (96, -86, 34), (0, -2, 0), 52, z


def s_sehpa_parca():
    arac(False)
    z = at.ZC - at.SE['h']
    M = yr.don(180)
    for ad, m in yr.sehpa():
        koy(ad, M @ m)
    profil(M)
    for ad, m in yr.sehpa_sabit():
        koy(ad, m)
    return (70, -80, 34), (0, -5, -4), 46, z


def s_tepsi():
    arac(False)
    koy('tepsi_01_12', Tr(-12, 0, 0)), koy('tepsi_13_24', Tr(12, 0, 0)), koy('tepsi_kapak', Tr(12, 5.5, at.TE['h'] + 1.2) @ Matrix.Rotation(math.radians(24), 4, 'X') @ Tr(0, 9, 0))
    return (14, -46, 46), (1, 2.5, 1.5), 40, 0


def s_aski():
    arac(False)
    import numpy as np
    sys.path.insert(0, os.path.join(BURASI, '..', '..', '..', 'notlar', 'modlar'))
    import kitler
    govde([ao.B('+', -60, 60, 0, 1, -40, 60)], mat('duvar', (.60, .61, .63), .9))
    for ad, x0, lev in (('gizlilik', 0, 'gizlilik'),):
        for x in (-6, 6):
            koy('aski_kol', Tr(x0 + x, 0, 0)), koy('aski_tarak_TPU95A', Tr(x0 + x, 0, 0))
        koy('aski_levha_' + lev, Tr(x0, 0, 4.6) @ Matrix.Rotation(math.pi / 2, 4, 'X'))
        P = {p: (np.asarray(v, float), f) for p, _m, v, f in kitler.kit(ad)}
        y = -2.4
        for p in ('kenar_yan_L', 'kenar_yan_R', 'vatoz_kuyruk_L', 'vatoz_kuyruk_R', 'kacik_arka_L', 'kacik_arka_R'):
            v, f = P[p]
            c = v - v.mean(0)
            u, s, vt = np.linalg.svd(c, full_matrices=False)
            q = c @ np.array([vt[0], vt[2], vt[1]]).T                                         # uzun yan x, dar yan y, orta yan z
            en = np.ptp(q[:, 1])
            q = q - [(q[:, 0].min() + q[:, 0].max()) / 2, q[:, 1].max(), q[:, 2].min()]
            me = bpy.data.meshes.new(p)
            me.from_pydata([tuple(k) for k in q], [], [tuple(k) for k in f])
            me.materials.append(GRI)
            ob = bpy.data.objects.new(p, me)
            ob.matrix_world = Tr(x0, y, .3)
            sc.collection.objects.link(ob)
            EK.append(ob)
            y -= en + .35
    return (38, -48, 24), (0, -9, 1.2), 74, -40


def _telefon(M):
    import aksesuar_tasima as ta
    k = ta.TL
    koy('telefon_alt', M), koy('telefon_ust', M @ Tr(0, 7.3 - k['en'][0], 0))
    z = ta.ZT
    govde([ao.F('+', (0, 3.65, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), ao.pahli(7.5, .7, 3.6), z + .02, z + .95)], mat('tel', (.02, .02, .022), .4), M)
    govde([ao.F('+', (0, 3.65, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), ao.pahli(7.3, .6, 3.4), z + .95, z + .96)], mat('cam', (.03, .05, .08), .12), M)


def s_telefon():
    import aksesuar_tasima as ta
    arac(False)
    M = Tr(-11, 0, 0)
    koy('telefon_masa', M), _telefon(M @ yr.dik(ta.MASA))
    M = Tr(13, 0, 4.2)
    koy('telefon_kol', M), koy('telefon_yastik_TPU95A', M), _telefon(M @ yr.dik(ta.KOL))
    from aksesuar_ortak import F, pahli
    kol = [F('+', (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), pahli(5.2, 1.0, 2.9), -3.4, -.2)]
    for s in (1, -1):
        kol.append(F('+', (s * 5.2, -1.4, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), pahli(2.6, 1.1, 4.6), -4.1, -.6))
    govde(kol, mat('kumanda', (.12, .125, .13), .6), M)
    return (18, -58, 34), (1, 0, 5.0), 50, 0


def s_telefon_arka():
    s_telefon()
    return (-30, 52, 26), (1, 0, 5.0), 50, 0


def s_kapak_on():
    arac()
    koy('kapak_on_TPU95A')
    return (34, -74, 16), (1, -31, 3.6), 72, 0


def s_kapak_arka():
    arac()
    koy('kapak_arka_TPU95A')
    return (36, 72, 24), (0, 27, 6), 72, 0


SAHNE = {k[2:]: f for k, f in list(globals().items()) if k.startswith('s_')}


def isik(yer, hedef, boy, guc):
    L = bpy.data.lights.new('i', 'AREA')
    L.size, L.energy = boy, guc
    ob = bpy.data.objects.new('i', L)
    ob.matrix_world = Matrix.Translation(yer) @ (Vector(yer) - Vector(hedef)).to_track_quat('Z', 'Y').to_matrix().to_4x4()
    sc.collection.objects.link(ob)
    EK.append(ob)


def cek(ad):
    while EK:
        bpy.data.objects.remove(EK.pop())
    p, h, mm, z = SAHNE[ad]()
    govde([ao.B('+', -900, 900, -900, 900, z - 1, z - .005)], mat('zemin', (.30, .31, .33), .75))
    R = (Vector(p) - Vector(h)).length
    v = (Vector(p) - Vector(h)).normalized()
    yan = Vector((-v.y, v.x, 0)).normalized()
    c = Vector(h)
    isik(c + (v * .35 + yan * .75 + Vector((0, 0, .8))) * R * .9, c, R * .7, 5.2 * R * R)
    isik(c + (v * .5 - yan * .8 + Vector((0, 0, .45))) * R * .9, c, R * .5, 2.0 * R * R)
    isik(c + (-v * .9 + Vector((0, 0, .8))) * R * .9, c, R * .5, 3.6 * R * R)
    cam = bpy.data.objects.new('k', bpy.data.cameras.new('k'))
    cam.data.lens, cam.data.clip_end, cam.data.clip_start = mm, 5000, .5
    cam.matrix_world = Matrix.Translation(p) @ v.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    sc.collection.objects.link(cam)
    EK.append(cam)
    sc.camera = cam
    r = sc.render
    r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage = 'CYCLES', W, int(W * .68), 100
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.device = ORNEK, True, 'CPU'
    r.threads_mode, r.threads = 'FIXED', 6
    w = sc.world or bpy.data.worlds.new('w')
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes.clear()
    b, o = w.node_tree.nodes.new('ShaderNodeBackground'), w.node_tree.nodes.new('ShaderNodeOutputWorld')
    b.inputs[0].default_value, b.inputs[1].default_value = (.62, .65, .70, 1), .55
    w.node_tree.links.new(b.outputs[0], o.inputs[0])
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.exposure = .3
    r.image_settings.file_format, r.image_settings.quality = 'JPEG', 88
    r.filepath = os.path.join(CIK, ad.replace('_', '-') + '.jpg')
    bpy.ops.render.render(write_still=True)
    print('GORSEL', r.filepath)


for ad in (SAHNE if ARG[0] == 'hepsi' else ARG[0].split(',')):
    cek(ad)
