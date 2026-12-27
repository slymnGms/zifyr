# -*- coding: utf-8 -*-
"""sokum.py - X0 sokum kolu (PETG baski kol ve yataklar, naylon iticiler, celik miller) ile burun kartinin altindaki X9 pim basligi.
Yer, dis olcu ve adlar degismez: baski parcalarinda eski agin kati birlesimi alinir, kenarlari kirilir ve katman izli malzeme verilir; X9 basliginin yeri modelden okunur."""
import math
import bpy
from iskelet_olcu import PANEL
from tutucu import SOKUM
from mathutils import Matrix, Vector
from . import soketler
from . import kilif as K
from .alet import Y, tasi, dondur, dort
from .kart import levha
from .malzeme import _d, _noise, _ara, _yeni, al


def petg(ad, renk, eksen='Z', puruz=.42):
    """Baski PETG: 0,2 mm katman cizgisi (eksen boyunca), hafif parlak. Katman yonu gorunum kabuludur."""
    m = bpy.data.materials.get('g_' + ad)
    if m:
        return m
    m, nt, b = _yeni(ad)
    b.inputs['Base Color'].default_value = (*renk, 1)
    m.diffuse_color = (*renk, 1)
    k = _d(nt, 'ShaderNodeTexCoord', -1300, 0).outputs['Object']
    w = _d(nt, 'ShaderNodeTexWave', -700, -450, bands_direction=eksen)
    w.inputs['Scale'].default_value = math.pi / 10 / .02            # Blender dalgasi: periyot = pi / (10 x olcek)
    w.inputs['Distortion'].default_value = .25
    nt.links.new(k, w.inputs['Vector'])
    n = _noise(nt, k, 9.0, 5.0, -700, -200)
    nt.links.new(_ara(nt, n.outputs[0], .3, .7, puruz - .07, puruz + .07, -450, -200), b.inputs['Roughness'])
    bp = _d(nt, 'ShaderNodeBump', -250, -450)
    bp.inputs['Strength'].default_value = .35
    bp.inputs['Distance'].default_value = .003
    nt.links.new(w.outputs[1], bp.inputs['Height'])
    nt.links.new(bp.outputs[0], b.inputs['Normal'])
    return m


def _kutu(me):
    return [q(v.co[i] for v in me.vertices) for i in range(3) for q in (min, max)]


def _birlesim(ob, mlz, v=.02):
    """Ic ice gecen kutulardan olusan agi tek kati yapar ve kenarlarini ~0,3 mm yuvarlar. v: tarama adimi (cm). Dis olcu 0,2 mm'den cok degisirse eski ag kalir."""
    k0 = _kutu(ob.data)
    o = bpy.data.objects.new('_gecici', ob.data.copy())
    bpy.context.scene.collection.objects.link(o)
    r = o.modifiers.new('r', 'REMESH')
    r.mode, r.voxel_size, r.adaptivity = 'VOXEL', v, 0
    d = o.modifiers.new('s', 'SMOOTH')
    d.factor, d.iterations = .5, 4
    d = o.modifiers.new('d', 'DECIMATE')
    d.decimate_type, d.angle_limit = 'DISSOLVE', math.radians(.6)
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    g = o.data
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(g)
    fark = max(abs(a - b) for a, b in zip(k0, _kutu(me))) if me.vertices else 9
    if fark > .02:
        return 'kutu %.2f mm degisti, ESKI AG KALDI' % (fark * 10)
    me.name = ob.data.name
    me.materials.clear()
    me.materials.append(mlz)
    for f in me.polygons:
        f.material_index, f.use_smooth = 0, True
    ob.data = me
    return 'dis olcu farki %.2f mm' % (fark * 10)


def kol(yaz=print):
    say = 0
    kolr, koyu, nay, cel = petg('petg_kap_gri', (.075, .078, .084)), petg('petg_koyu', (.030, .032, .037), puruz=.48), al('naylon_beyaz'), al('celik')
    for ad, mlz in (('sokum_kolu', kolr), ('sokum_yatak_L', koyu), ('sokum_yatak_R', koyu), ('sokum_itici_L', nay), ('sokum_itici_R', nay), ('sokum_mil_L', cel), ('sokum_mil_R', cel)):
        ob = bpy.data.objects.get(ad)
        if ob is None:
            yaz('SOKUM %s yok' % ad)
            continue
        if ob.library:
            ob = ob.make_local()
        yaz('SOKUM %-14s %s, %d yuz' % (ad, _birlesim(ob, mlz), len(ob.data.polygons)))
        if ad == 'sokum_kolu':                                               # tutamak ve parmak dili kirmizi (elektronik.py ile ayni bolge)
            ob.data.materials.append(petg('petg_kap_kirmizi', (.42, .006, .012)))
            for f in ob.data.polygons:
                f.material_index = int((ob.matrix_world @ f.center).y < SOKUM['tutamak'][1] + .02 - 28.8)
        say += 1
    return say


def x9(yaz=print):
    """BURUN'un altindaki 2 x 6 erkek baslik (Samtec TSW, 2,54 mm): yalitkan karta dayanir, pimler asagi. 12. pim kesik."""
    ob = bpy.data.objects.get('nose_panel_port')
    if ob is None:
        yaz('X9 basligi atlandi')
        return 0
    y = Y()
    for v in ob.data.vertices:                                               # yer modelden: yalitkan kutusunun ortasi
        v.co = ob.matrix_world @ v.co
    P = [v.co for v in ob.data.vertices]
    uc = sorted({(round(p.x, 3), round(p.y, 3)) for p in P if p.z < min(q.z for q in P) + .01})
    ob.matrix_world = Matrix.Identity(4)
    ust = PANEL['z'] - .16
    X_ = (min(p.x for p in P) + max(p.x for p in P)) / 2
    Y_ = (min(p.y for p in P) + max(p.y for p in P)) / 2
    F = Matrix.Translation((X_, Y_, ust)) @ Matrix.Rotation(math.pi, 4, 'X') @ Matrix.Scale(.1, 4)
    with y.it(F):
        for i in range(6):
            for j in (-1, 1):
                x, q = 2.54 * (i - 2.5), 1.27 * j
                y.prizma(dort(2.5, 2.5, .3, 1, (x, q)), 0, 2.54, 'pbt_siyah', .05, .08)
                if any(abs(a - X_ - x / 10) < .06 and abs(b - Y_ + q / 10) < .06 for a, b in uc):
                    y.prizma(dort(.64, .64, .05, 1, (x, q)), 2.5, 8.38, 'altin', 0, .22)
                with y.it(tasi(x, q, -1.6) @ dondur(180, 'X')):
                    K.lehim_tht(y, .85, .32, 1.0, 0, 1)
    ob.data = y.ag('nose_panel_port')
    yaz('X9 baslik 2 x 6')
    return 1


def burun_karti(yaz=print):
    """Burun karti (60 x 24,5 mm, duz; kosede kulak): siyah maske, OLED modulu, isikli dugme, USB-C. Sema ve yerlesim cizilmedi: yol, yazi ve kucuk parca UYDURULMAZ, kart bos durur.
    Yerler ve dis olculer tasiyici.burun_paneli'ndeki kutularla ayni."""
    ob = bpy.data.objects.get('nose_panel')
    if ob is None:
        return 0
    import bolge_pcb
    from iskelet_olcu import PANEL_KULAK, ZF
    s0, s1 = PANEL['s']
    hw, L = PANEL['hw'] * 10, (s1 - s0) * 10
    F = Matrix.Translation((0, (s0 + s1) / 2 - 28.8, PANEL['z'])) @ Matrix.Scale(.1, 4)
    y = Y()
    with y.it(F):
        with y.it(tasi(-hw, L / 2, 0)):                                      # levha yereli: sol ust kose, y asagi
            levha(y, 2 * hw, L, [(u - ZF['hw'] * 10 + hw, L / 2 - (v - (s0 + s1 - 2 * ZF['s'][0]) * 5), 2.7, False) for u, v in bolge_pcb.kart('F').vida[4:]], ('maske_siyah', 'maske_siyah'),
                  dis=[(0, -10 * PANEL_KULAK[1]), (10 * PANEL_KULAK[0], -10 * PANEL_KULAK[1]), (10 * PANEL_KULAK[0], 0), (2 * hw, 0), (2 * hw, L), (0, L)])
        y.kutu((-10.5, -4.5, 1.0), (38.0, 12.0, 1.2), 'renk:.012,.05,.16,.38', .1)          # 0,91 inc OLED: mavi modul karti
        y.kutu((-8.5, -4.5, 2.2), (28.0, 10.6, 1.4), 'cam_ekran', .08)
        y.kutu((-8.5, -4.1, 2.92), (23.6, 6.6, .03), 'renk:.002,.002,.003,.30', .005)
        for i in range(4):
            with y.it(tasi(-28.0, -4.5 + (i - 1.5) * 2.54, 1.6)):
                K.lehim_tht(y, .85, .32, 1.2, 0, 1)
        M = tasi(15.0, -1.0, 0)
        y.don([(0, .1), (6.2, .1), (6.2, 3.6), (5.6, 4.4), (4.9, 4.4), (4.7, 4.0)], 'al', 48, M=M)
        y.don([(4.6, 3.6), (4.6, 4.9), (4.2, 5.2), (0, 5.2)], 'al_parlak', 48, M=M)
        y.don([(3.2, 5.19), (3.2, 5.24), (2.6, 5.24), (2.6, 5.19)], 'isik_yesil', 48, M=M)      # dugme halkasi
        with y.it(tasi(30.2, 0, 1.8) @ dondur(90)):
            y.kat(soketler.usb_c_soket())
    ob.data = y.ag('nose_panel')
    ob.matrix_world = Matrix.Identity(4)
    yaz('BURUN karti %d yuz' % len(ob.data.polygons))
    return 1


def kaplama(yaz=print):
    """Zifyr kapaklari (src/kaplama.py): baskida katman izli malzeme, filmde ve vinilde parlaklik. Ag degismez."""
    R = {'kap_siyah': (.012, .0125, .0135), 'kap_gri': (.075, .078, .084), 'kap_kirmizi': (.42, .006, .012)}
    say = 0
    for ad in ('kapak_f0', 'kopru_kanali', 'fan_govdesi'):
        ob = bpy.data.objects.get(ad)
        if ob is None:
            continue
        if ob.library:
            ob = ob.make_local()
        if ob.data.library:
            ob.data = ob.data.copy()
        for i, m in enumerate(ob.data.materials):
            k = 'kap_gri' if m and 'hv_kanal' in m.name else next((q for q in R if m and q in m.name and 'label' not in m.name), None)
            if k:
                ob.data.materials[i] = petg('petg_' + k, R[k], puruz=.55 if k == 'kap_siyah' else .46)
        say += 1
    yaz('KAPLAMA %d parca' % say)
    return say


def hepsi(anc, FIS, yaz=print):
    return kaplama(yaz) + kol(yaz) + x9(yaz) + burun_karti(yaz)
