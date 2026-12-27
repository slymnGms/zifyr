# -*- coding: utf-8 -*-
"""
malzeme.py - gercekci malzemeler (Cycles ve EEVEE). Doku dosyasi yok: tane, cizik, toz ve bukum izleri dugumlerle uretilir.
Tek istisna kart(): KiCad katman dokularini okur. Uzunluk birimi cm (sahne), noise olcekleri cm basinadir.
Renk degerleri dogrusal (linear) RGB.
"""
import bpy
import os

DOKU = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'doku')

# ad: renk, puruz, metal, ek (tane: (olcek/cm, siddet mm), oynama: puruz oynamasi, kat: vernik, toz: 0..1, sss)
T = {
    # yari iletken kiliflari
    'epoksi': dict(c=(.017, .017, .019), r=.62, tane=(260, .012), oyn=.10, toz=.10),
    'epoksi_parlak': dict(c=(.012, .012, .013), r=.30, tane=(120, .004), oyn=.08, toz=.08),
    'epoksi_cukur': dict(c=(.010, .010, .011), r=.25),
    'lazer': dict(c=(.30, .30, .29), r=.75),                       # lazer kazima: acik gri, mat
    'baski_beyaz': dict(c=(.78, .78, .76), r=.55),
    'baski_gri': dict(c=(.45, .45, .45), r=.6),
    'baski_siyah': dict(c=(.02, .02, .02), r=.5),
    'demir_tozu': dict(c=(.055, .052, .050), r=.68, tane=(160, .02), oyn=.10),      # XAL bobin govdesi: preslenmis toz
    # metaller
    'kalay': dict(c=(.70, .69, .66), r=.32, m=1, tane=(150, .003), oyn=.015),          # mat kalay bacak
    'lehim': dict(c=(.74, .74, .73), r=.17, m=1, tane=(38, .010), oyn=.015),          # yeniden akitilmis SAC305
    'bakir_kalay': dict(c=(.86, .50, .35), r=.34, m=1, tane=(120, .004), oyn=.015),
    'altin': dict(c=(.95, .66, .30), r=.24, m=1, tane=(70, .003), oyn=.015),
    'pirinc': dict(c=(.80, .58, .27), r=.27, m=1, oyn=.015),
    'bakir': dict(c=(.90, .45, .28), r=.30, m=1, oyn=.015),
    'nikel': dict(c=(.62, .60, .56), r=.20, m=1, oyn=.015),
    'nikel_mat': dict(c=(.56, .55, .53), r=.36, m=1, tane=(170, .003), oyn=.015),
    'celik': dict(c=(.52, .52, .52), r=.26, m=1, tane=(60, .003), oyn=.015),
    'celik_siyah': dict(c=(.022, .022, .024), r=.42, m=.3, oyn=.12),
    'sac': dict(c=(.66, .66, .66), r=.24, m=1, tane=(45, .003), oyn=.015),            # nikel kapli konnektor saci
    'kalkan': dict(c=(.60, .60, .60), r=.31, m=1, tane=(140, .003), oyn=.015),        # RF kalkani, firca izsiz
    'al': dict(c=(.72, .73, .74), r=.34, m=1, tane=(180, .004), oyn=.015),            # kumlu eloksal
    'al_parlak': dict(c=(.78, .78, .79), r=.18, m=1, oyn=.015),
    'manganin': dict(c=(.50, .40, .33), r=.36, m=1, tane=(120, .006), oyn=.015),
    # plastikler
    'pbt_fildisi': dict(c=(.72, .68, .56), r=.42, tane=(90, .004), oyn=.08, sss=.06, toz=.10),     # JST PH / XH (PA66 dogal)
    'pbt_dogal': dict(c=(.66, .63, .53), r=.40, tane=(90, .004), oyn=.08, sss=.08, toz=.10),
    'pbt_siyah': dict(c=(.014, .014, .015), r=.46, tane=(140, .008), oyn=.04, toz=.06),
    'pvc_kalip': dict(c=(.016, .016, .017), r=.52, tane=(110, .008), oyn=.06, toz=.14),
    'pbt_mavi': dict(c=(.012, .075, .42), r=.40, tane=(90, .004), oyn=.08),
    'lcp_siyah': dict(c=(.016, .016, .017), r=.40, tane=(110, .006), oyn=.08, toz=.08),
    'lcp_beyaz': dict(c=(.74, .73, .68), r=.42, tane=(90, .004), oyn=.06),
    'lcp_kahve': dict(c=(.12, .075, .045), r=.42),
    'naylon_sari': dict(c=(.80, .50, .012), r=.38, tane=(70, .006), oyn=.08, sss=.08, toz=.10),    # XT60
    'naylon_beyaz': dict(c=(.74, .73, .68), r=.42, tane=(70, .005), oyn=.08, sss=.08),
    'pc_turuncu': dict(c=(.75, .16, .02), r=.2, sss=.1),
    'pc_sari': dict(c=(.85, .50, .03), r=.10, gec=.80),            # 20 A bicak sigorta: saydam sari
    'pc_bej': dict(c=(.70, .48, .27), r=.12, gec=.70),             # 5 A mini
    'pc_siyah': dict(c=(.02, .02, .022), r=.36, tane=(60, .004), oyn=.03, toz=.06),
    'seramik_beyaz': dict(c=(.80, .79, .75), r=.35, tane=(120, .004), oyn=.06),
    'seramik_kahve': dict(c=(.30, .19, .115), r=.38, tane=(120, .006), oyn=.08),
    'seramik_bej': dict(c=(.52, .40, .27), r=.38, tane=(120, .006), oyn=.08),
    'direnc_siyah': dict(c=(.016, .016, .018), r=.30, tane=(80, .004)),
    'ptc_yesil': dict(c=(.03, .16, .07), r=.40, tane=(120, .006)),
    'fr4': dict(c=(.42, .36, .18), r=.62, tane=(120, .03), oyn=.12),                  # kesilmis kart kenari
    'fr4_koyu': dict(c=(.10, .085, .045), r=.7, tane=(150, .03), oyn=.12),
    'maske_siyah': dict(c=(.0135, .0130, .0135), r=.34, tane=(70, .004), oyn=.05, toz=.05),      # duz siyah lehim maskesi (dokusuz kart)
    'delik': dict(c=(.02, .02, .02), r=.9),
    'kauçuk': dict(c=(.018, .018, .019), r=.75, tane=(120, .01), toz=.2),
    'silikon_ped': dict(c=(.35, .36, .40), r=.8),
    'cam_mercek': dict(c=(.010, .012, .030), r=.03, kat=1.0),
    'cam_ekran': dict(c=(.006, .006, .008), r=.16),
    'cam': dict(c=(.95, .97, 1.0), r=.02, gec=1.0),
    'etiket_beyaz': dict(c=(.80, .80, .79), r=.50, oyn=.05),
    'etiket_siyah': dict(c=(.02, .02, .02), r=.45),
    'pcb_acik': dict(c=(.8, .8, .78), r=.5),
    'led_sari': dict(c=(.85, .62, .10), r=.35, sss=.1),
    'isik_yesil': dict(c=(.35, .75, .30), ic=(.10, 1.0, .06), r=.25, isik=2.2),          # tani isiklari: govde saydam recine, yanan cip icinden
    'isik_sari': dict(c=(.80, .55, .12), ic=(1.0, .42, .02), r=.25, isik=2.2),
    'isik_kirmizi': dict(c=(.50, .13, .10), r=.22, sss=.2),                              # ariza isigi: calisan aracta sonuk
    'opal': dict(c=(.75, .76, .78), r=.38, sss=.2),
}


def _d(nt, tip, x, y, **ek):
    n = nt.nodes.new(tip)
    n.location = (x, y)
    for k, v in ek.items():
        setattr(n, k, v)
    return n


def _yeni(ad):
    m = bpy.data.materials.new('g_' + ad)
    m.use_nodes = True
    nt = m.node_tree
    return m, nt, nt.nodes.get('Principled BSDF')


def _noise(nt, koor, olcek, ayr=2.0, x=-700, y=0):
    n = _d(nt, 'ShaderNodeTexNoise', x, y)
    n.inputs['Scale'].default_value = olcek
    n.inputs['Detail'].default_value = ayr
    nt.links.new(koor, n.inputs['Vector'])
    return n


def _ara(nt, giris, a0, a1, b0, b1, x=-450, y=0):
    m = _d(nt, 'ShaderNodeMapRange', x, y)
    for k, v in (('From Min', a0), ('From Max', a1), ('To Min', b0), ('To Max', b1)):
        m.inputs[k].default_value = v
    nt.links.new(giris, m.inputs['Value'])
    return m.outputs[0]


def _kar(nt, fak, a, b, x=-250, y=200):
    """Renk karisimi; a, b: renk ya da soket."""
    m = _d(nt, 'ShaderNodeMix', x, y, data_type='RGBA')
    for i, v in ((6, a), (7, b)):
        if isinstance(v, tuple):
            m.inputs[i].default_value = (*v, 1)
        else:
            nt.links.new(v, m.inputs[i])
    if isinstance(fak, (int, float)):
        m.inputs[0].default_value = fak
    else:
        nt.links.new(fak, m.inputs[0])
    return m.outputs[2]


def toz_ekle(nt, b, renk, puruz, siddet, koor):
    """Yukari bakan yuzlerde ince, lekeli toz: koyu plastikler kusursuz siyah durmasin."""
    g = _d(nt, 'ShaderNodeNewGeometry', -1100, 500)
    s = _d(nt, 'ShaderNodeSeparateXYZ', -900, 500)
    nt.links.new(g.outputs['Normal'], s.inputs[0])
    yuk = _ara(nt, s.outputs[2], .2, 1, 0, 1, -700, 500)
    n = _noise(nt, koor, 3.0, 6.0, -900, 320)
    le = _ara(nt, n.outputs[0], .42, .75, .15, 1, -700, 320)
    c = _d(nt, 'ShaderNodeMath', -500, 420, operation='MULTIPLY')
    nt.links.new(yuk, c.inputs[0])
    nt.links.new(le, c.inputs[1])
    c2 = _d(nt, 'ShaderNodeMath', -350, 420, operation='MULTIPLY')
    nt.links.new(c.outputs[0], c2.inputs[0])
    c2.inputs[1].default_value = siddet
    return _kar(nt, c2.outputs[0], renk, (.32, .30, .27), -150, 420), c2.outputs[0]


def al(ad):
    m = bpy.data.materials.get('g_' + ad)
    if m is not None:
        return m
    if ad.startswith('kablo:'):
        return kablo(ad)
    if ad.startswith('kart:'):
        return kart(ad)
    if ad.startswith('renk:'):                       # renk:r,g,b[,puruz] : tek seferlik duz boya
        v = [float(x) for x in ad[5:].split(',')]
        d = dict(c=tuple(v[:3]), r=v[3] if len(v) > 3 else .45, tane=(90, .004), oyn=.06)
    else:
        d = T[ad]
    m, nt, b = _yeni(ad)
    c = d['c']
    b.inputs['Base Color'].default_value = (*c, 1)
    b.inputs['Roughness'].default_value = d['r']
    b.inputs['Metallic'].default_value = d.get('m', 0)
    m.diffuse_color = (*c, 1)
    tc = _d(nt, 'ShaderNodeTexCoord', -1300, 0)
    k = tc.outputs['Object']
    if d.get('toz'):
        r, _f = toz_ekle(nt, b, c, d['r'], d['toz'], k)
        nt.links.new(r, b.inputs['Base Color'])
    if d.get('oyn'):
        n = _noise(nt, k, 9.0, 5.0, -700, -200)
        nt.links.new(_ara(nt, n.outputs[0], .3, .7, max(.03, d['r'] - d['oyn']), d['r'] + d['oyn'], -450, -200), b.inputs['Roughness'])
    if d.get('tane'):
        n = _noise(nt, k, d['tane'][0], 2.0, -700, -450)
        bp = _d(nt, 'ShaderNodeBump', -250, -450)
        bp.inputs['Strength'].default_value = .55
        bp.inputs['Distance'].default_value = d['tane'][1] * .1
        nt.links.new(n.outputs[0], bp.inputs['Height'])
        nt.links.new(bp.outputs[0], b.inputs['Normal'])
    if d.get('sss'):
        b.inputs['Subsurface Weight'].default_value = d['sss']
        b.inputs['Subsurface Radius'].default_value = (.06, .05, .03)
        b.inputs['Subsurface Scale'].default_value = 1.0
    if d.get('isik'):
        b.inputs['Emission Color'].default_value = (*d.get('ic', c), 1)
        b.inputs['Emission Strength'].default_value = d['isik']
    if d.get('gec'):
        b.inputs['Transmission Weight'].default_value = d['gec']
        b.inputs['IOR'].default_value = 1.5
    if d.get('kat'):
        b.inputs['Coat Weight'].default_value = d['kat']
        b.inputs['Coat Roughness'].default_value = .02
    return m


# ---------------------------------------------------------------- devre karti
MASKE = {   # lehim maskesi: (bakirsiz, bakir ustunde) dogrusal renk
    'siyah': ((.0050, .0053, .0065), (.0225, .0205, .0185)),
    'yesil': ((.0045, .052, .020), (.012, .135, .040)),
    'camgobegi': ((.004, .042, .062), (.010, .098, .125)),
    'mavi': ((.004, .022, .115), (.010, .055, .255)),
    'mor': ((.030, .008, .060), (.080, .022, .150)),
}


def kart(ad):
    """'kart:<doku>:<maske>:<yuzey>[:puruz]' - doku kanallari R bakir, G maske acikligi, B baski, A pasta. UV 0..1 kart boyu."""
    p = ad.split(':')
    doku, maske, yuzey = p[1], p[2], p[3]
    puruz = float(p[4]) if len(p) > 4 else .34
    m, nt, b = _yeni(ad)
    L = nt.links.new
    uv = _d(nt, 'ShaderNodeUVMap', -1700, 0)
    im = bpy.data.images.load(os.path.join(DOKU, doku + '.png'), check_existing=True)
    im.colorspace_settings.name = 'Non-Color'
    im.alpha_mode = 'CHANNEL_PACKED'
    tx = _d(nt, 'ShaderNodeTexImage', -1500, 0, interpolation='Cubic')
    tx.image = im
    L(uv.outputs[0], tx.inputs[0])
    s = _d(nt, 'ShaderNodeSeparateColor', -1200, 100)
    L(tx.outputs['Color'], s.inputs[0])
    cu, ac, ya = s.outputs[0], s.outputs[1], s.outputs[2]
    tc = _d(nt, 'ShaderNodeTexCoord', -1700, -500)
    ob = tc.outputs['Object']
    c0, c1 = MASKE[maske]
    bz = _kar(nt, _ara(nt, cu, .15, .85, 0, 1, -1000, 100), c0, c1, -800, 200)
    # maskenin altinda cam elyaf orgu: bakirsiz yerde cok hafif
    n1 = _noise(nt, ob, 7.0, 6.0, -1000, -300)
    leke = _ara(nt, n1.outputs[0], .35, .7, .95, 1.05, -800, -300)
    hsv = _d(nt, 'ShaderNodeHueSaturation', -600, 200)
    L(leke, hsv.inputs['Value'])
    L(bz, hsv.inputs['Color'])
    tozlu, _f = toz_ekle(nt, b, hsv.outputs[0], .3, .010, ob)
    # acik metal: bakir varsa kaplama, yoksa ciplak FR4
    met = _d(nt, 'ShaderNodeMath', -800, -50, operation='MULTIPLY')
    L(_ara(nt, ac, .4, .6, 0, 1, -1000, -50), met.inputs[0])
    L(_ara(nt, cu, .5, .8, 0, 1, -1000, -180), met.inputs[1])
    kap = {'altin': (.93, .64, .29), 'kalay': (.72, .72, .70)}[yuzey]
    r1 = _kar(nt, _ara(nt, ac, .4, .6, 0, 1, -1000, 20), tozlu, (.30, .24, .10), 0, 300)
    r2 = _kar(nt, met.outputs[0], r1, kap, 150, 300)
    # baski: maske acikliginda basilmaz
    bs = _d(nt, 'ShaderNodeMath', -100, 50, operation='SUBTRACT', use_clamp=True)
    L(_ara(nt, ya, .35, .65, 0, 1, -300, 50), bs.inputs[0])
    L(_ara(nt, ac, .4, .6, 0, 1, -300, -80), bs.inputs[1])
    r3 = _kar(nt, bs.outputs[0], r2, (.74, .74, .71), 300, 300)
    L(r3, b.inputs['Base Color'])
    L(met.outputs[0], b.inputs['Metallic'])
    n2 = _noise(nt, ob, 16.0, 4.0, -1000, -480)
    ro = _ara(nt, n2.outputs[0], .3, .7, puruz - .02, puruz + .03, -800, -480)
    mr = _d(nt, 'ShaderNodeMix', -100, -250, data_type='FLOAT')
    L(met.outputs[0], mr.inputs[0])
    L(ro, mr.inputs[2])
    mr.inputs[3].default_value = .24
    mr2 = _d(nt, 'ShaderNodeMix', 100, -250, data_type='FLOAT')
    L(bs.outputs[0], mr2.inputs[0])
    L(mr.outputs[0], mr2.inputs[2])
    mr2.inputs[3].default_value = .6
    L(mr2.outputs[0], b.inputs['Roughness'])
    # yukseklik: 70 um bakir + 25 um maske (acikliklarda yok) + 15 um baski; maske kenarlari yumusatir
    def carp(x, k, y_):
        q = _d(nt, 'ShaderNodeMath', -500, y_, operation='MULTIPLY')
        L(x, q.inputs[0])
        q.inputs[1].default_value = k
        return q.outputs[0]
    h = _d(nt, 'ShaderNodeMath', -300, -600, operation='ADD')
    L(carp(cu, .70, -600), h.inputs[0])
    L(carp(ac, -.25, -700), h.inputs[1])
    h2 = _d(nt, 'ShaderNodeMath', -150, -600, operation='ADD')
    L(h.outputs[0], h2.inputs[0])
    L(carp(bs.outputs[0], .15, -800), h2.inputs[1])
    bp = _d(nt, 'ShaderNodeBump', 200, -550)
    bp.inputs['Strength'].default_value = .8
    bp.inputs['Distance'].default_value = .010
    L(h2.outputs[0], bp.inputs['Height'])
    n3 = _noise(nt, ob, 30.0, 3.0, -300, -950)
    bp2 = _d(nt, 'ShaderNodeBump', 0, -850)
    bp2.inputs['Strength'].default_value = .10
    bp2.inputs['Distance'].default_value = .002
    L(n3.outputs[0], bp2.inputs['Height'])
    L(bp2.outputs[0], bp.inputs['Normal'])
    L(bp.outputs[0], b.inputs['Normal'])
    return m


# ---------------------------------------------------------------- kablo
def kablo(ad):
    """'kablo:<tur>:r,g,b' tur: silikon | pvc | orgu | makaron | spiral. UV: u cevre 0..1, v boy (cm)."""
    _k, tur, renk = ad.split(':')[:3]
    c = tuple(float(x) for x in renk.split(','))
    m, nt, b = _yeni(ad)
    L = nt.links.new
    tc = _d(nt, 'ShaderNodeTexCoord', -1500, 0)
    ob, uv = tc.outputs['Object'], tc.outputs['UV']
    bp = _d(nt, 'ShaderNodeBump', 0, -300)
    L(bp.outputs[0], b.inputs['Normal'])
    b.inputs['Base Color'].default_value = (*c, 1)
    if tur == 'orgu':                                   # PET orgu kilif: capraz iki yonlu serit
        ay = _d(nt, 'ShaderNodeSeparateXYZ', -1300, 0)
        L(uv, ay.inputs[0])

        def dalga(isaret, y_):
            e = _d(nt, 'ShaderNodeMath', -1100, y_, operation='MULTIPLY')
            L(ay.outputs[0], e.inputs[0])
            e.inputs[1].default_value = 8.0 * isaret
            f = _d(nt, 'ShaderNodeMath', -1100, y_ - 100, operation='MULTIPLY')
            L(ay.outputs[1], f.inputs[0])
            f.inputs[1].default_value = 5.2
            t = _d(nt, 'ShaderNodeMath', -950, y_, operation='ADD')
            L(e.outputs[0], t.inputs[0])
            L(f.outputs[0], t.inputs[1])
            fr = _d(nt, 'ShaderNodeMath', -800, y_, operation='PINGPONG')
            L(t.outputs[0], fr.inputs[0])
            fr.inputs[1].default_value = .5
            return fr.outputs[0]
        a, d = dalga(1, 200), dalga(-1, -100)
        mx = _d(nt, 'ShaderNodeMath', -600, 0, operation='MAXIMUM')
        L(a, mx.inputs[0])
        L(d, mx.inputs[1])
        ince = _noise(nt, uv, 60, 2, -800, -350)
        tp = _d(nt, 'ShaderNodeMath', -400, -100, operation='MULTIPLY_ADD')
        L(ince.outputs[0], tp.inputs[0])
        tp.inputs[1].default_value = .12
        L(mx.outputs[0], tp.inputs[2])
        bp.inputs['Strength'].default_value = 1
        bp.inputs['Distance'].default_value = .035
        L(tp.outputs[0], bp.inputs['Height'])
        kr = _kar(nt, _ara(nt, mx.outputs[0], .18, .42, 0, 1, -400, 200), tuple(x * .22 for x in c), c, -200, 200)
        L(kr, b.inputs['Base Color'])
        b.inputs['Roughness'].default_value = .42
        return m
    pr = {'silikon': .58, 'pvc': .36, 'makaron': .46, 'spiral': .40}[tur]
    n = _noise(nt, ob, 5.0, 6.0, -900, -100)
    L(_ara(nt, n.outputs[0], .3, .7, pr - .08, pr + .10, -650, -100), b.inputs['Roughness'])
    rk, _f = toz_ekle(nt, b, c, pr, {'silikon': .16, 'pvc': .07, 'makaron': .10, 'spiral': .08}[tur], ob)
    L(rk, b.inputs['Base Color'])
    if tur == 'silikon':
        b.inputs['Sheen Weight'].default_value = .18
        b.inputs['Sheen Roughness'].default_value = .5
        b.inputs['Subsurface Weight'].default_value = .06
        b.inputs['Subsurface Radius'].default_value = (.05, .03, .02)
    ince = _noise(nt, ob, 90 if tur == 'silikon' else 40, 3, -650, -400)
    kaba = _noise(nt, ob, 3.2, 2, -650, -600)               # ekstruzyon dalgasi: boru cetvel gibi durmaz
    t = _d(nt, 'ShaderNodeMath', -350, -450, operation='MULTIPLY_ADD')
    L(kaba.outputs[0], t.inputs[0])
    t.inputs[1].default_value = 9.0
    L(ince.outputs[0], t.inputs[2])
    bp.inputs['Strength'].default_value = .35
    bp.inputs['Distance'].default_value = .0022
    L(t.outputs[0], bp.inputs['Height'])
    return m
