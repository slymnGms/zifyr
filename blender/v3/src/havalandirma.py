# -*- coding: utf-8 -*-
"""
havalandirma.py - 9_Havalandirma: emis unitesi (filtre + fan), kopru kanali, on perde, giris labirentleri, cikis panjuru, sensorler.

Hava yolu (bilgisayar kasasi gibi onden arkaya; elektronik kati pozitif basincta):
    disari -> burun paneli giris agizlari (alttan; labirent + sicrama saci) ve on aks bolmesi
    -> EMIS UNITESI: on amortisor kulesinin hemen arkasinda, diferansiyelin ustunde (yerden 6 cm), burun kaputunun altinda
       filtre kaseti (yukari cekilir) -> 50 x 50 x 15 fan (arkaya ufler)
    -> KOPRU KANALI: iki govde direginin arasindan, direksiyonun ustunden (islak aks bolmesinin icinden kapali kanal)
    -> ON PERDE: elektronik katinin on kenarinda, iki davlumbaz arasinda enine duvar (arabadaki gogus saci); kanal buraya acilir
    -> kat ustu (Pi, guc karti, bolge kartlari) + kanal agzinin alt 6 mm'si kat altina (ESC, motor, pil)
    -> kuyruk paneli panjuru + arka salincak acikliklari.
Filtreden sonrasi kapali kanaldir: perdenin arkasi yalniz filtreden gecen havayi alir ve disariya gore hafif basinclidir.

Neden tek 50 mm fan: on aksin cevresinde 40 mm'lik iki fani yan yana alacak bosluk yok (ust rot yataklari, amortisorler,
rot kollari, govde direkleri); ortadaki tunel 5.5 x 5 cm ve tek 50 x 50 x 15 fan iki 40 x 10 fandan fazla hava verir.

Yerlesim on aksa (o.FRONT_AXLE_S) ve kat on kenarina (o.DECK_FRONT) gore tanimlidir. Iskelet arayuzundeki bos hacimler,
kablo seritleri ve isi kaynaklari anchors.json -> iskelet.arayuz'den okunur. Isi butcesi ve fan calisma noktasi
tools/havalandirma_hesap.py ile hesaplanip anchors.json -> havalandirma'ya yazilir.  Belge: havalandirma.md
"""
import importlib.util
import math
import os
import bpy
from mathutils import Vector, Matrix
import ortak as o
import demet
from demet import soket
import alt_taban as at
import moduller
import on_bolme
import tutucu as tt
from mathutils import Vector

o.MATDEF.setdefault('hv_kanal', dict(color=(0.075, 0.078, 0.084), rough=0.6))
o.MATDEF.setdefault('hv_filtre', dict(color=(0.47, 0.49, 0.40), rough=0.95))
o.MATDEF.setdefault('hv_fan', dict(color=(0.76, 0.66, 0.53), rough=0.55))            # fan cercevesi (bej)
o.MATDEF.setdefault('hv_rotor', dict(color=(0.33, 0.18, 0.11), rough=0.5))           # pervane (kahve)
o.MATDEF.setdefault('hv_sensor', dict(color=(0.02, 0.16, 0.22), rough=0.45))

GECIT = dict(x=5.4, z=8.67, en=2.0, boy=.72, r=.17)      # on perdedeki X6 gecidi: 7'li Nano-Fit fis (19 x 6,2 mm) buradan gecer; yarikli TPU tipa kapatir, telin deligi O3,4 mm (SHT40 telleri de sigar)
T1_YUK = 1.36                # iskeletin T1 kirisi (s 16,4) kanal agzinin hemen onunden gecer: orttugu yukseklik
W = 0.12                     # kanal / govde duvar kalinligi
FAN = dict(a=5.0, t=1.5, r=2.35, hub=1.25, delik=4.0)     # 50 x 50 x 15 mm; vida ekseni 40 mm

FA = o.FRONT_AXLE_S
SP = o.DECK_FRONT[0] - 0.20
# s (burundan cm) boyunca dizilis. Kule arka yuzu FA - 1.20; govde direkleri FA + 0.70 .. 1.90 (x 2.8 - 4.0); direksiyon FA + 1.6'dan sonra z 6.4
D = dict(
    s_f0=FA - 1.16, s_f1=FA - 0.79,         # filtre kaseti
    s_n0=FA - 0.76, s_n1=FA + 0.74,         # fan (15 mm)
    s_d=FA + 1.50,                          # kanal alt yuzu direksiyonun ustune cikar
    s_p=SP,                                 # on perde (kat on kenarinin 2 mm onu)
    hw=2.62,                                # tunel yari genisligi (direk ic yuzu 2.80)
    z0=6.03, z1=10.93,                      # unite alt / ust (dif ustu 5.98; kaput ic yuzu ~11.1)
    zk0=6.50,                               # kanal alt yuzu direksiyonun ustunde (kat levhasi alti 7.1: alt 6 mm kat altina ufler)
    perde_hw=7.42,                          # on perde yari genisligi: boyuna borularin (x 7.6) arasindan ustten iner; disini davlumbazdaki kanat kapatir
    perde_zb=6.95,                          # perde alt kenari (rot kollari tam sikismada ~6.7)
)


def Y(s):
    return s - o.HL


def _hesap():
    path = os.path.join(o.V3_DIR, "tools", "havalandirma_hesap.py")
    spec = importlib.util.spec_from_file_location("havalandirma_hesap", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def xz_levha(g, y0, y1, dis, delikler, m):
    """x-z duzleminde delikli levha (y boyunca kalinlik)."""
    M0 = g.M
    g.M = M0 @ Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))       # yerel (x, y, z) -> dunya (x, z, y)
    at.levha(g, dis, delikler, y0, y1, m)
    g.M = M0


def daire(cx, cz, r, n=28):
    return [(cx + r * math.cos(2 * math.pi * k / n), cz + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def fan(coll, name, c):
    """50 x 50 x 15 eksenel fan; eksen +y (arkaya ufler). c: govde merkezi."""
    a, t = FAN['a'], FAN['t']
    g = o.G(name, coll, Matrix.Translation(Vector(c)))
    h = a / 2
    kare = [(-h, -h), (h, -h), (h, h), (-h, h)]
    xz_levha(g, -t / 2, t / 2, kare, [daire(0, 0, FAN['r'])], 'hv_fan')
    g.cyl((0, 0, 0), FAN['hub'], t - 0.16, 'hv_rotor', d=(0, 1, 0), seg=20)
    for k in range(7):                                                                  # 7 kanat
        ang = 2 * math.pi * k / 7
        R = Matrix.Rotation(ang, 3, 'Y') @ Matrix.Rotation(math.radians(32), 3, 'X')
        g.box(Matrix.Rotation(ang, 3, 'Y') @ Vector((0, 0, (FAN['r'] + FAN['hub']) / 2 - .03)), (1.25, 0.05, FAN['r'] - FAN['hub'] - .1), 'hv_rotor', rot=R)
    for k in range(4):                                                                  # arka destek kollari
        ang = math.pi / 4 + math.pi / 2 * k
        g.box(Matrix.Rotation(ang, 3, 'Y') @ Vector((0, t / 2 - .06, (FAN['r'] + FAN['hub']) / 2)), (0.16, 0.1, FAN['r'] - FAN['hub'] + .1), 'hv_fan', rot=Matrix.Rotation(ang, 3, 'Y'))
    return g.done()


def boru(g, a, b, m):
    """Iki dikdortgen kesit arasinda ici bos kanal (4 duvar, kalinlik W disa dogru)."""
    for i in range(4):
        j = (i + 1) % 4
        n0 = ((a[i] + a[j]) / 2 - sum(a, Vector()) / 4)
        n0.y = 0
        n0.normalize()
        g.loft([a[i], a[j], b[j], b[i]], [a[i] + n0 * W, a[j] + n0 * W, b[j] + n0 * W, b[i] + n0 * W], m)


def _build(coll):
    A = dict(soketler={})
    SK = A['soketler']
    moduller.sifirla()
    OPS = moduller.OPSIYON
    AN = o.anchors_load()
    AI = AN.get('iskelet', {}).get('arayuz', {})
    DL = AN.get('alt_taban', {}).get('delikler', {})
    m = 'hv_kanal'
    hw, z0, z1 = D['hw'], D['z0'], D['z1']
    zm = (z0 + z1) / 2
    yp = Y(D['s_p'])

    def kesit(y, za=z0, zb_=z1, h=hw):
        return [Vector((-h, y, za)), Vector((h, y, za)), Vector((h, y, zb_)), Vector((-h, y, zb_))]

    # ------------------------------------------------------------------ emis unitesi govdesi: filtre yuvasi + fan yuvasi
    g = o.G("fan_govdesi", coll)
    WF = 0.08
    # yanlar ve alt (ust acik: filtre yukari cikar, fan ustten vidalanir; ustu kaset kapagi ve fan cercevesi kapatir)
    y0, y1 = Y(D['s_f0']), Y(D['s_n1'])
    g.box((0, (y0 + y1) / 2, z0 - WF / 2 + 0.0), (2 * hw + 2 * WF, y1 - y0, WF), m)
    for sg in (1, -1):
        g.box((sg * (hw + WF / 2), (y0 + y1) / 2, zm), (WF, y1 - y0, z1 - z0), m)
    # filtre ile fan arasi ic perde: yuvarlak agiz
    xz_levha(g, Y(D['s_n0']) - 0.03, Y(D['s_n0']) - 0.003, [(-hw, z0), (hw, z0), (hw, z1), (-hw, z1)], [daire(0, zm, FAN['r'])], m)
    g.done()

    # ------------------------------------------------------------------ kopru kanali: fan cikisindan perdeye
    g = o.G("kopru_kanali", coll)
    k0 = kesit(Y(D['s_n1']) + .01)                              # fan cercevesinin yuzune 0,1 mm
    k1 = kesit(Y(D['s_d']), za=D['zk0'])
    k2 = kesit(yp, za=D['zk0'])
    boru(g, k0, k1, m)
    boru(g, k1, k2, m)
    # iskelet pabuclari: kanalin ust kenarindan iki kol, T1 kirisinin ustune oturur (ustten 2 x M3)
    for i_, (vx, vs, vz) in enumerate(tt.HAVA_VIDA):
        sg = 1 if vx > 0 else -1
        g.box((sg * (hw + W + abs(vx) + .45) / 2, Y(15.2), z1 + W - .12), (abs(vx) + .45 - hw - W, .5, .24), m)
        g.box((vx, Y((15.2 + vs) / 2), z1 + W - .12), (.6, vs - 15.2 + .5, .24), m)
        g.box((vx, Y(vs), (vz + z1 + W) / 2), (.9, .9, z1 + W - vz), m)
    g.done()
    for i_, (vx, vs, vz) in enumerate(tt.HAVA_VIDA):
        tt.bagla(coll, 'v_hava_%d' % (i_ + 1), 'kopru_kanali', 'frame_nodes', Vector((vx, Y(vs), vz)), -o.Z, 'M3x10', 'arac', t=z1 + W - vz)
    for a_, b_, n_ in (('fan_govdesi', 'kopru_kanali', (0, D['s_n1'], zm)), ('on_perde', 'kopru_kanali', (4.4, D['s_p'], 10.85)), ('hava_conta', 'on_perde', (D['perde_hw'], D['s_p'], 8.0)),
                       ('rakor_tavan_L', 'on_perde', (6.9, D['s_p'], 9.0)), ('rakor_tavan_R', 'on_perde', (-6.9, D['s_p'], 9.0)), ('cikis_panjuru', 'alt_panel_kuyruk', (0, 50.0, at.ZT))):
        moduller.tutucu('b_' + a_, 'yapistirma' if 'conta' not in a_ and 'rakor' not in a_ else 'gecme', a_, b_, n_, (0, 0, 1), 'tek baski / yapistirma', 'tezgah')
    moduller.tutucu('g_filtre', 'gecme', 'filtre_kaseti', 'fan_govdesi', (0, D['s_f0'], z1), (0, 0, -1), 'kizak (yukari cekilir)', 'arac')

    # ------------------------------------------------------------------ on perde (gogus saci)
    g = o.G("on_perde", coll)
    ph = D['perde_hw']
    zt = 10.0
    # tavan kablo seritleri perdenin ust koselerinden gecer: orada perde alcak, ustu yarikli TPU rakor
    ser = {k['ad']: k for k in AI.get('kablo_seritleri', [])}
    zk = min([ser[k]['z'][0] for k in ('tavan_sol', 'tavan_sag') if k in ser] or [9.1]) - 0.14
    xk = min([abs(ser[k]['x'][0 if k == 'tavan_sol' else 1]) for k in ('tavan_sol', 'tavan_sag') if k in ser] or [6.6]) - 0.15
    xk = max(xk, 4.2)
    zb = D['perde_zb']
    xo, xa, za = 4.15, 4.60, z1 - .13                                # x 2,84-4,05 arasini iskeletteki sabit dil kapatir (direk kulagi perdeyi ustten indirtmiyordu); kanat koprunun iskelet koluna asilir
    for sg in (1, -1):                                         # iki kanat: kanalin iki yaninda
        dis = [(sg * xo, zb), (sg * ph, zb), (sg * ph, zk), (sg * xk, zk), (sg * xk, zt), (sg * xa, zt), (sg * xa, za), (sg * xo, za)]
        # sol kanatta X6 gecidi: fanin kendi teli buradan kabine cikar (ara kart yok, elektrik/kablo-ikinci-bakis.md)
        gx, gz, ge, gb = GECIT['x'], GECIT['z'], GECIT['en'] / 2, GECIT['boy'] / 2
        pen = [[(gx - ge, gz - gb), (gx + ge, gz - gb), (gx + ge, gz + gb), (gx - ge, gz + gb)]] if sg > 0 else []
        xz_levha(g, yp, yp + 0.16, dis if sg > 0 else dis[::-1], pen, 'at_panel')
    g.done()
    g = o.G("hava_tipa", coll)                                 # gecit tipasi (TPU): kabin tarafinda dudak + pencereye siki giren govde; delikten alt kenara yarik, tel yandan sokulur
    yar = [(gx + GECIT['r'] * math.cos(a_), gz + GECIT['r'] * math.sin(a_)) for a_ in [math.radians(-84 + 12 * i_) for i_ in range(30)]]
    for y0_, y1_, pay_ in ((yp - .10, yp + .162, -.01), (yp + .162, yp + .26, .14)):
        ge_, gb_ = GECIT['en'] / 2 + pay_, GECIT['boy'] / 2 + pay_
        xz_levha(g, y0_, y1_, [(gx + .015, gz - gb_), (gx + ge_, gz - gb_), (gx + ge_, gz + gb_), (gx - ge_, gz + gb_), (gx - ge_, gz - gb_), (gx - .015, gz - gb_)] + yar[::-1], [], 'at_conta')
    g.done()
    moduller.tutucu('g_hava_tipa', 'gecme', 'hava_tipa', 'on_perde', (gx + GECIT['en'] / 2, D['s_p'] + .08, gz), (1, 0, 0), 'TPU tipa; yarigindan tele gecirilir, pencereye bastirilir', 'tezgah')
    g = o.G("hava_conta", coll)
    for sg in (1, -1):                                         # perde yan kenarlari: davlumbaz ic duvarina TPU dudak
        g.box((sg * (ph + 0.09), yp + 0.08, (zb + zk) / 2), (0.18, 0.2, zk - zb), 'at_conta')
    # kaset kapagi contasi (unite ust agzinin cevresi)
    g.box((0, (Y(D['s_f0']) + Y(D['s_f1'])) / 2, z1 + 0.025), (2 * hw + 2 * WF, Y(D['s_f1']) - Y(D['s_f0']) + 0.04, 0.05), 'at_conta')
    g.done()
    for sg, sd in ((1, 'L'), (-1, 'R')):                       # kablo rakorlari (TPU, yarik zarli)
        g = o.G("rakor_tavan_" + sd, coll)
        a, b = sorted((sg * xk, sg * ph))
        at.levha(g, [(a, yp - 0.02), (b, yp - 0.02), (b, yp + 0.18), (a, yp + 0.18)], [], zk, zk + 0.12, 'at_conta')
        g.done()

    # ------------------------------------------------------------------ filtre kaseti (yukari cekilir; burun kaputundan erisilir)
    g = o.G("filtre_kaseti", coll)
    fy0, fy1 = Y(D['s_f0']) + 0.03, Y(D['s_f1'])
    fw, cer = hw - 0.03, 0.3
    xz_levha(g, fy0, fy1, [(-fw, z0 + 0.04), (fw, z0 + 0.04), (fw, z1 - 0.04), (-fw, z1 - 0.04)],
             [[(-fw + cer, z0 + cer + .04), (fw - cer, z0 + cer + .04), (fw - cer, z1 - cer - .04), (-fw + cer, z1 - cer - .04)]], 'at_panel')
    g.box((0, (fy0 + fy1) / 2, zm), (2 * fw - 2 * cer + 0.1, fy1 - fy0 - 0.08, z1 - z0 - 2 * cer), 'hv_filtre')      # sunger + elek
    g.box((0, (fy0 + fy1) / 2, z1 + 0.09), (2 * hw + 2 * WF, fy1 - fy0 + 0.06, 0.08), 'at_panel')                     # ust kapak (kasetle cikar)
    g.box((0, (fy0 + fy1) / 2, z1 + 0.01), (2 * fw - .1, fy1 - fy0 - .1, 0.12), 'at_panel')                              # kapagi kaset cercevesine baglayan bilezik (tek baski)
    g.box((0, (fy0 + fy1) / 2, z1 + 0.2), (1.6, 0.2, 0.14), 'at_panel')                                                # tutamak
    g.done()
    filtre_alan = (2 * fw - 2 * cer) * (z1 - z0 - 0.08 - 2 * cer)

    # ------------------------------------------------------------------ fan + ara soket
    c = Vector((0, Y((D['s_n0'] + D['s_n1']) / 2), zm))
    fan(coll, "fan_emis", c)
    fan_c = {'emis': c}
    gf = o.G("_fan_uc", coll)
    soket(gf, 'fan_emis', 'lehim', Vector((hw + WF + .035, c.y, c.z + 1.6)), o.X, o.Z, kayit=SK, ciz=False)
    SK['fan_emis']['host'] = 'fan_govdesi'
    moduller.tutucu('v_fan', 'vida', 'fan_emis', 'fan_govdesi', (2.2, D['s_n0'] + .02, zm + 2.2), (0, 1, 0), '4 x M3x20 (fan cercevesinden)', 'tezgah')

    # ------------------------------------------------------------------ giris labirentleri (burun paneli agizlarinin ustunde)
    giris_alan = 0.0
    hac = {h['ad']: h for h in AI.get('bos_hacimler', [])}
    for (x0, x1, y0, y1) in DL.get('giris', []):
        sd = 'L' if x0 + x1 > 0 else 'R'
        giris_alan += (x1 - x0) * (y1 - y0)
        g = o.G("giris_labirenti_" + sd, coll)
        hv = hac.get('burun_sol' if sd == 'L' else 'burun_sag')
        zt2 = min(4.3, hv['z'][1]) if hv else 4.3
        zb = at.ZT + 0.02
        # cevre duvari (agzin 2 mm disinda), ustu kapali; ic tarafa (aracin eksenine) bakan yuzde ust yarida cikis penceresi
        ax0, ax1, ay0, ay1 = x0 - 0.2, x1 + 0.2, y0 - 0.2, y1 + 0.2
        ic, dis_ = (ax0, ax1) if sd == 'L' else (ax1, ax0)
        g.box(((ax0 + ax1) / 2, ay0, (zb + zt2) / 2), (ax1 - ax0 + W, W, zt2 - zb), m)
        g.box(((ax0 + ax1) / 2, ay1, (zb + zt2) / 2), (ax1 - ax0 + W, W, zt2 - zb), m)
        g.box((dis_, (ay0 + ay1) / 2, (zb + zt2) / 2), (W, ay1 - ay0, zt2 - zb), m)
        g.box((ic, (ay0 + ay1) / 2, (zb + 2.9) / 2), (W, ay1 - ay0, 2.9 - zb), m)                      # ic duvar yalniz 2.9'a kadar: ustu pencere
        g.box(((ax0 + ax1) / 2, (ay0 + ay1) / 2, zt2), (ax1 - ax0 + W, ay1 - ay0 + W, W), m)
        # sicrama saci: dis duvardan ice dogru, agzin ustunu orter (hava sacin ucundan donup pencereye cikar)
        sx = 1 if sd == 'L' else -1
        g.box((dis_ - sx * (ax1 - ax0) * 0.36, (ay0 + ay1) / 2, 2.35), ((ax1 - ax0) * 0.72, ay1 - ay0, 0.1), m)
        g.done()
        moduller.tutucu('g_labirent_' + sd, 'gecme', 'giris_labirenti_' + sd, 'alt_panel_burun', ((ax0 + ax1) / 2, (ay0 + ay1) / 2 + o.HL, zb), (0, 0, -1), 'panelle tek baski', 'tezgah')
        if OPS['su']:
            gs = o.G("sensor_su_" + sd, coll)                                                          # su sensoru: agiz kenarinda iletkenlik pedi
            ps = Vector((dis_ - sx * 0.35, (ay0 + ay1) / 2, zb + 0.35))
            gs.box(ps, (0.1, 1.0, 0.5), 'hv_sensor')
            soket(gs, 'sens_su_' + sd, 'lehim', ps + Vector((-sx * 0.05, 0, 0.1)), -sx * o.X, o.Z, ciz=False, kayit=SK)
            gs.done()
            moduller.tutucu('y_su_' + sd, 'yapistirma', 'sensor_su_' + sd, 'giris_labirenti_' + sd, (ps.x, ps.y + o.HL, ps.z), (sx, 0, 0), 'yapistirma', 'tezgah')

    # ------------------------------------------------------------------ cikis panjuru (kuyruk paneli yariklarinin ustunde damlalik kanatlar)
    g = o.G("cikis_panjuru", coll)
    cikis_alan = 0.0
    eng = demet.Engel(['sasi', 'elektronik', 'iskelet', 'govde', 'eklentiler'], haric=('wheel_', 'arm_', 'dogbone_', 'upright_', 'ulink_'))
    kanat = 0
    for (x0, x1, y0, y1) in DL.get('cikis', []):
        cikis_alan += (x1 - x0) * (y1 - y0)
        # kanat: yarigin on kenarindan arkaya-yukari 35 derece; onden gelen sicrama kanada carpar, hava arkadan cikar
        L = 0.55
        dy, dz = L * math.cos(math.radians(35)), L * math.sin(math.radians(35))
        p = [Vector((x0, y0 - 0.04, at.ZT)), Vector((x1, y0 - 0.04, at.ZT)),
             Vector((x1, y0 - 0.04 + dy, at.ZT + dz)), Vector((x0, y0 - 0.04 + dy, at.ZT + dz))]
        if any(abs(abs(q.x) - 9.3) < .6 for q in p) and any(abs(q.y + o.HL - 48.97) < .6 for q in p):      # kuyruk ayagi vidasinin gobegi: kanat ondan once biter
            for q in p:
                q.x = max(-8.68, min(8.68, q.x))
        if eng.bvh and any(eng.bvh.find_nearest(q, 0.12)[0] is not None for q in p + [(p[0] + p[2]) / 2]):
            continue                                                                                   # ustunde baska parca var: bu yarik kanatsiz
        n = (p[1] - p[0]).cross(p[2] - p[1]).normalized()
        g.loft(p, [q + n * 0.07 for q in p], 'at_panel')
        kanat += 1
    if kanat == 0:
        g.box((0, 0, -50), (0.01, 0.01, 0.01), 'at_panel')
    g.done()

    # ------------------------------------------------------------------ sensorler
    sens = []

    def sensor(ad, p, tip, okuyan, size=(0.7, 0.5, 0.16), a=o.Z, u=o.Y):
        if not OPS['sht40']:
            return
        gg = o.G("sensor_" + ad, coll)
        gg.box(p, size, 'hv_sensor')
        soket(gg, 'sens_' + ad, 'sh4', Vector(p) + Vector(a) * (min(size) / 2), a, u, ciz=False, kayit=SK)
        gg.done()
        moduller.tutucu('y_sensor_' + ad, 'yapistirma', 'sensor_' + ad, 'kopru_kanali' if ad == 'T_giris' else 'carrier_rear', [round(p[0], 2), round(o.s_of(Vector(p)), 2), round(p[2], 2)], (0, 0, -1), 'cift yonlu bant', 'tezgah')
        sens.append(dict(ad=ad, p=[round(c, 2) for c in p], tip=tip, okuyan=okuyan))
    sensor('T_giris', (1.5, Y(D['s_d']) + 0.5, z1 + W + 0.08), "SHT40 (sicaklik + nem), kopru kanalinin ustunde, ucu kanalin icinde", "ZONE_F")
    # cikis havasi: kuyruktaki bos hacimde (iskelet arayuzu), yoksa arka aksin arkasi
    hk = hac.get('kuyruk_sol')
    pk = (0.5 * (hk['x'][0] + hk['x'][1]), 0.5 * (hk['s'][0] + hk['s'][1]) - o.HL, hk['z'][0] + 0.85) if hk else (5.5, Y(o.REAR_AXLE_S + 5.2), 3.3)
    sensor('T_cikis', pk, "SHT40, arka tasiyici kolunun altinda", "ZONE_R")
    A['sensorler'] = sens
    A['sensor_ntc'] = [dict(ad='T_guc_5V', yer="5 V guc karti sogutucusu", tip="NTC 10k B3950", okuyan="ZONE_M"),
                       dict(ad='T_ESC', yer="ESC sogutucusu (telemetri yoksa)", tip="NTC 10k B3950", okuyan="ZONE_M"),
                       dict(ad='T_sarj', yer="USB-C PD modulu bobini", tip="NTC 10k B3950", okuyan="ZONE_R")]

    # ------------------------------------------------------------------ alanlar, hesap, kayit
    fan_alan = math.pi * (FAN['r'] ** 2 - FAN['hub'] ** 2)
    fa0, fa1 = at.salincak_y(True)
    ra0, ra1 = at.salincak_y(False)
    on_acik = 2 * 0.45 * (fa1 - fa0) * (o.LINER['F']['xin'] - 3.9)              # on salincak acikligi: kolun kapatmadigi ~%45
    arka_acik = 2 * 0.45 * (ra1 - ra0) * (o.LINER['R']['xin'] - 3.9)
    kanal_alan = 2 * hw * (z1 - D['zk0'])               # kopru kanali kesiti (direkler arasi)
    kat_alan = 2 * (o.LINER['F']['xin'] - o.DECK_FRONT[1]) * 9.0 + 12.0     # kat on dili ile davlumbaz arasi + kat arkasi inis
    hs = _hesap()
    sonuc = hs.hesap({0: giris_alan + on_acik, 1: filtre_alan, 2: fan_alan, 3: kanal_alan, 4: kanal_alan - 2 * hw * T1_YUK, 5: kat_alan, 6: cikis_alan + arka_acik})
    A.update(giris=dict(agiz_cm2=round(giris_alan, 1), on_salincak_acikligi_cm2=round(on_acik, 1), agizlar=DL.get('giris', [])),
             filtre=dict(alan_cm2=round(filtre_alan, 1), s=[round(D['s_f0'], 2), round(D['s_f1'], 2)], adet=1, cikarma="yukari (burun kaputu acikken)"),
             fan=dict(tip="50x50x15, 12 V (3S pil hattindan, PWM)", adet=1, merkez={k: [round(c, 2) for c in v] for k, v in fan_c.items()}, yon=[0, 1, 0]),
             kanal=dict(kesit_cm2=round(kanal_alan, 1), s=[round(D['s_n1'], 2), round(D['s_p'], 2)], x=[-hw - W, hw + W],
                        z=[D['zk0'] - W, z1 + W], kat_alti_pay=round((o.DECK_Z - 0.3 - D['zk0']) / (z1 - D['zk0']), 2)),
             perde=dict(s=round(D['s_p'], 2), yari_genislik=round(ph, 2), z=[D['perde_zb'], zt]),
             cikis=dict(panjur_cm2=round(cikis_alan, 1), arka_salincak_acikligi_cm2=round(arka_acik, 1), yariklar=DL.get('cikis', [])),
             unite=dict(x=[-hw - 0.08, hw + 0.08], s=[round(D['s_f0'], 2), round(D['s_n1'], 2)], z=[z0 - 0.08, z1 + 0.27]),
             hesap=dict(senaryo=sonuc['senaryo'], yol=sonuc['yol'], fan=sonuc['fan'][0], secenekler=sonuc['fan'], kaynak=sonuc['kaynak']))
    on_bolme.build(coll)                                       # kayittan once: tutuculari da yazilsin
    A['baglanti'] = moduller.kayit()
    o.anchors_save('havalandirma', A)
    f = sonuc['fan'][0]['nokta']
    print("HAVALANDIRMA: giris %.1f + %.1f cm2, filtre %.1f cm2, kanal %.1f cm2, cikis %.1f + %.1f cm2; %s x %d: seyir %.1f m3/h dT %.1f C, park %.1f C, sert %.1f C" % (
        giris_alan, on_acik, filtre_alan, kanal_alan, cikis_alan, arka_acik, sonuc['fan'][0]['ad'], sonuc['fan'][0]['adet'],
        f['seyir']['q'], f['seyir']['dt'], f['park_gosteri']['dt'], f['sert_surus']['dt']))


def build(coll):
    try:
        _build(coll)
    except Exception:
        import traceback
        traceback.print_exc()
        print("HAVALANDIRMA: HATA - modul bos birakildi (tools/alt_taban_test.py eksik parcalari bildirir)")
