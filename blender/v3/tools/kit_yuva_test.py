"""Kit tanima yuvasi: uzaklik, kaciklik, carpma, mıknatis / anahtar komsulugu, kart pedleri, kod ve kit taslaklari.
Kullanim: Blender -b out/montaj.blend -P tools/kit_yuva_test.py
Montajda kit_yuva yoksa (eski derleme) parcalar burada uretilir ve 'DENEME' yazar: hizli deneme icin, teslimde tam derleme gerekir."""
import importlib.util
import math
import os
import re
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

BURASI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BURASI, '..', 'src'))
import fiziki_olcu as fo                                                                    # noqa: E402
import kit_yuva                                                                             # noqa: E402
import ortak as o                                                                           # noqa: E402

KAY = Vector((0, bpy.data.objects['chassis_plate'].matrix_world.translation.y, 0))     # montaj, modul eksenine gore kaydirilmis durur
KOK = os.path.normpath(os.path.join(BURASI, '..', '..', '..'))
K = fo.KIT_YUVA
hata, bilgi = [], []
BIZIM = ('kit_yuva', 'kit_anahtar_A', 'kit_anahtar_B', 'kit_tel')
if 'kit_yuva' not in bpy.data.objects:
    import moduller
    c_ = bpy.data.collections.new('kit_deneme')
    bpy.data.collections['zifyr'].children.link(c_)
    moduller.sifirla()
    KAYIT = kit_yuva.kur(c_)
    for x_ in c_.objects:
        x_.location = KAY
    bpy.context.view_layer.update()
    print('KIT: DENEME (parcalar montajda yok, burada uretildi)')
else:
    import json
    KAYIT = json.load(open(os.path.join(os.environ.get('BAT_OUT') or o.OUT_DIR, 'anchors.json')))['ekler']['kit']


def ag(x):
    M = x.matrix_world
    return [M @ v.co for v in x.data.vertices], [tuple(p.vertices) for p in x.data.polygons]


def kutu(v):
    return [min(p[i] for p in v) for i in range(3)], [max(p[i] for p in v) for i in range(3)]


ARAC = {}
for x in bpy.data.collections['zifyr'].all_objects:
    if x.type == 'MESH' and x.data.polygons and not x.name.startswith('LED_'):
        v, f = ag(x)
        ARAC[x.name.split('.')[0]] = (v, f, BVHTree.FromPolygons(v, f), kutu(v), x)
for ad in BIZIM:
    if ad not in ARAC:
        hata.append('%s modelde yok' % ad)
if hata:
    print('KIT TESTI: KALDI', hata)
    os._exit(1)

# ---- 1) carpma: bizim dort parca baska hicbir seye girmez
IZIN = {('kit_tel', 'zone_R'), ('kit_tel', 'kit_anahtar_A'), ('kit_tel', 'kit_anahtar_B')}     # lehim noktalari
for ad in BIZIM:
    t, (mn, mx) = ARAC[ad][2], ARAC[ad][3]
    for n, (v, f, b, (a0, a1), _x) in ARAC.items():
        if n == ad or (ad, n) in IZIN or (n, ad) in IZIN or any(mn[i] - a1[i] > .05 or a0[i] - mx[i] > .05 for i in range(3)):
            continue
        ov = t.overlap(b)
        if ov:
            q = [sum((ARAC[ad][0][i] for i in ARAC[ad][1][k]), Vector()) / len(ARAC[ad][1][k]) for k in sorted({i for i, _j in ov})[:3]]
            hata.append('%s <-> %s birbirine giriyor (%d yuz; ornek yer %s)' % (ad, n, len(ov), [tuple(round(c, 2) for c in p_) for p_ in q]))


def uzak(ad, karsi):
    """ad'in koselerinden karsi yuzeye en kisa uzaklik (cm)."""
    b = ARAC[karsi][2]
    return min((b.find_nearest(p, 5.0)[3] or 9.9) for p in ARAC[ad][0])


d_tas = uzak('kit_yuva', 'carrier_rear')
d_tam = uzak('kit_yuva', 'body_bumper_R')
print('KIT: yuva - tasiyici yapisma araligi %.2f mm; yuva - olagan tampon ic yuzu %.1f mm' % (d_tas * 10, d_tam * 10))
if d_tas > .03:
    hata.append('tirnak orta kolu kavramiyor (%.2f mm)' % (d_tas * 10))
kp = K['kopru']
ys = [s_ - o.HL + KAY.y for s_ in kp['s']]
ust = []
for xk in (0.0, 3.6, -3.4):                                                                  #                                                                   # koprunun ust yuzunden uc kola dik uzaklik: epoksi bunu doldurur
    for t_ in (.2, .5, .8):
        p_ = Vector((xk, ys[0] + t_ * (ys[1] - ys[0]), K['yastik']['z'][0] + t_ * (K['yastik']['z'][1] - K['yastik']['z'][0]) + .001))
        h_ = ARAC['carrier_rear'][2].ray_cast(p_, Vector((0, 0, 1)), 1.0)
        ust.append(h_[3] if h_[0] is not None else 9.9)
print('KIT: kopru ust yuzu - kollarin alti: en az %.2f, en cok %.2f mm (epoksi doldurur)' % (min(ust) * 10, max(ust) * 10))
if max(ust) > .12:
    hata.append('kopru kollarin altina yapismaz: aralik %.1f mm' % (max(ust) * 10))
GOBEK = K['mik'][1] + .10                                                                    # kit panelindeki gobek: miknatis + 1 mm taban
if d_tam < GOBEK + .08:
    hata.append('yuva ile tampon ic yuzu arasi %.1f mm: %.1f mm gobek + 1 mm bosluk sigmaz' % (d_tam * 10, GOBEK * 10))
en = min(((b.find_nearest(p, 3.0)[3] or 9.9, n) for n, (v, f, b, _k, _x) in ARAC.items() if n not in BIZIM + ('carrier_rear', 'zone_R') for ad in BIZIM for p in ARAC[ad][0]), default=(9.9, '-'))
print('KIT: en yakin yabanci parca %s, %.1f mm' % (en[1], en[0] * 10))

# ---- 2) miknatis - anahtar: aralik, kaciklik, diklik
n_, d_ = kit_yuva._nd()
for ad, sg in kit_yuva.YAN:
    c = kit_yuva.merkez(sg) + KAY
    v = ARAC['kit_anahtar_' + ad][0]
    gc = sum(v, Vector()) / len(v)
    if (gc - c).length > .02:
        hata.append('anahtar %s cizilen yerde degil (%.2f mm)' % (ad, (gc - c).length * 10))
    gm, yz, e = kit_yuva.miknatis(sg)
    gm, yz = gm + KAY, yz + KAY
    r = yz - c
    aralik = abs(r.dot(n_))
    kay = r.dot(Vector((1, 0, 0))) * sg
    yan = abs(r.dot(d_))
    print('KIT: %s  aralik (miknatis yuzu - anahtar ekseni) %.1f mm, kaciklik %.1f mm (dis uca), yana sapma %.1f mm' % (ad, aralik * 10, kay * 10, yan * 10))
    if aralik > .40:
        hata.append('%s aralik %.1f mm > 4' % (ad, aralik * 10))
    if not .40 <= kay <= .60:
        hata.append('%s kaciklik %.1f mm, 5 ± 1 olmali' % (ad, kay * 10))
    if yan > .05 or abs(e.dot(Vector((1, 0, 0)))) > .01:
        hata.append('%s miknatis ekseni anahtara dik / ustunde degil' % ad)
    duvar = aralik - K['cam'][0] - (d_tam - GOBEK)                                           # bilgi: camla miknatis yuzu arasinda kalan kati duvar
    # miknatis silindiri: arac tarafindaki hicbir parcaya girmez (yalniz sokulen tamponun hacminde durabilir)
    u, w = d_, Vector((1, 0, 0))
    hal = [gm + (u * math.cos(t) + w * math.sin(t)) * K['mik'][0] + e * s_ * K['mik'][1] / 2 for s_ in (-1, 1) for t in [2 * math.pi * i / 16 for i in range(16)]]
    yuz = [tuple(range(16)), tuple(range(16, 32))] + [(i, (i + 1) % 16, 16 + (i + 1) % 16, 16 + i) for i in range(16)]
    mb = BVHTree.FromPolygons(hal, yuz)
    for n, (v2, f2, b2, _k, _x) in ARAC.items():
        if not n.startswith('body_bumper_R') and mb.overlap(b2):
            hata.append('miknatis %s yeri %s parcasina giriyor' % (ad, n))
    # olagan tamponun ic yuzune gore: miknatisin arka yuzu ic yuzun icerisinde mi (gobek boyu)
    h = ARAC['body_bumper_R'][2].ray_cast(yz, -e, 3.0)
    if h[0] is None:
        hata.append('miknatis %s arkasinda tampon yuzeyi yok' % ad)
    else:
        print('KIT: %s  olagan tamponda bu nokta ic yuzden %.1f mm iceride: gobek %.1f mm (miknatis 2 + taban %.1f)' % (ad, h[3] * 10, h[3] * 10, h[3] * 10 - 10 * K['mik'][1]))
        if h[3] < K['mik'][1] + .05:
            hata.append('miknatis %s panel etine gomuluyor (%.1f mm)' % (ad, h[3] * 10))

# ---- 3) komsuluk: >= 40 mm (T): anahtarlar birbirinden, obur miknatistan, aractaki miknatislardan, motordan, hoparlorden
SINIR = 4.0


def cam(sg):
    c = kit_yuva.merkez(sg) + KAY
    return [c + Vector((t, 0, 0)) for t in (-K['cam'][1] / 2, 0, K['cam'][1] / 2)]


ab = min((p - q).length for p in cam(1) for q in cam(-1))
print('KIT: iki anahtarin camlari arasi %.0f mm' % (ab * 10))
if ab < SINIR - 1e-6:
    hata.append('anahtarlar arasi %.0f mm < 40' % (ab * 10))
for ad, sg in kit_yuva.YAN:
    gm = kit_yuva.miknatis(sg)[0] + KAY
    dd = min((gm - q).length for q in cam(-sg))
    print('KIT: miknatis %s - obur anahtar %.0f mm' % (ad, dd * 10))
    if dd < SINIR:
        hata.append('miknatis %s obur anahtara %.0f mm' % (ad, dd * 10))
mk, cl = (9e9, '-'), (9e9, '-')
for n, (v, f, b, _k, x) in ARAC.items():
    if n in BIZIM:
        continue
    mi = [i for i, m in enumerate(x.data.materials) if m and ('magnet' in m.name or 'miknatis' in m.name)]
    si = [i for i, m in enumerate(x.data.materials) if m and m.name.split('.')[0] in ('mat_steel', 'steel')]
    if not mi and not si and not n.startswith(('motor_', 'speaker')):
        continue
    for p in x.data.polygons:
        tur = 'm' if p.material_index in mi or n.startswith(('motor_', 'speaker')) else 's' if p.material_index in si else None
        if tur is None:
            continue
        q = x.matrix_world @ p.center
        dd = min((q - c).length for sg in (1, -1) for c in cam(sg))
        if tur == 'm' and dd < mk[0]:
            mk = (dd, n)
        if tur == 's' and dd < cl[0]:
            cl = (dd, n)
print('KIT: aractaki en yakin miknatis / motor / hoparlor: %s, %.0f mm' % (mk[1], mk[0] * 10))
print('KIT: en yakin celik parca (bilgi): %s, %.0f mm' % (cl[1], cl[0] * 10))
if mk[0] < SINIR:
    hata.append('aractaki miknatis / motor %s anahtara %.0f mm' % (mk[1], mk[0] * 10))

# ---- 4) pedler ve tel
pd = {k_: p_ + KAY for k_, p_ in kit_yuva.pedler().items()}
(z0, z1) = ARAC['zone_R'][3]
for ag_, p in pd.items():
    if not (z0[0] <= p.x <= z1[0] and z0[2] <= p.z <= z1[2]) or ARAC['zone_R'][2].find_nearest(p, 1.0)[3] > .02:
        hata.append('ped %s kartin ustunde degil' % ag_)
if [fo.KIT_PED[k] for k in ('toprak', 'A', 'B')] != [a for a, _p in sorted(pd.items(), key=lambda q: q[1].x)]:
    hata.append('ped sirasi toprak, A, B degil: %s' % sorted(pd))
print('KIT: tel boylari (cm): %s' % KAYIT['tel_cm'])
if max(KAYIT['tel_cm'].values()) > 15:
    hata.append('tel 15 cm’den uzun')

# ---- 5) kod: Guc = A, Hiz = B, Gizlilik = ikisi; kartin yazilimiyla ayni (bit 0 = A, bit 1 = B)
pr = open(os.path.join(KOK, 'pi', 'bolge', 'src', 'protokol.h'), encoding='utf-8').read()
en_ = {k.lower(): int(v) for k, v in re.findall(r'KIT_(GUC|HIZ|GIZLILIK)\s*=\s*(\d+)', pr)}
for kit, uclar in fo.KIT_KOD.items():
    kod = sum({'A': 1, 'B': 2}[u] for u in uclar)
    if en_.get(kit) != kod:
        hata.append('kod uyusmuyor: %s modelde %d, protokol.h %s' % (kit, kod, en_.get(kit)))
print('KIT: kod %s; protokol.h %s' % ({k: '+'.join(v) for k, v in fo.KIT_KOD.items()}, en_))

# ---- 6) kit taslaklari (notlar/modlar/kitler.py): arka tamponu her kit sokuyor mu; taslak yuzeyi miknatis yerine ne kadar uzak
try:
    sp = importlib.util.spec_from_file_location('kitler', os.path.join(KOK, 'notlar', 'modlar', 'kitler.py'))
    kt = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(kt)
    LASTIK = {}
    for kit in fo.KIT_KOD:
        if not any('body_bumper_R'.startswith(a) for a in kt.SOK[kit]):
            hata.append('%s kiti orta arka tamponu sokmuyor: miknatis tasiyacak panel yok' % kit)
        par = kt.kit(kit) if hasattr(kt, 'kit') else getattr(kt, kit)()
        agac = {}
        for ad_, _m, v, f in par:
            V_ = [Vector((float(p[1]), -float(p[0]), float(p[2]))) for p in v]                 # kit ekseni: x on, y sol -> model: x sol, y arka
            agac[ad_] = (V_, [tuple(int(i) for i in t) for t in f], BVHTree.FromPolygons(V_, [tuple(int(i) for i in t) for t in f]))
        # komsu panelle dikis: kit parcasi komsusunun yuzeyinden kalkik durmaz, arada bosluk kalmaz
        if kit == 'gizlilik':
            kalkik = []
            for p in agac['kenar_on_L'][0][::4]:                                                # ic cizgi, burun panelinin ustunde
                h_ = ARAC['body_nose_L'][2].ray_cast(Vector((p.x, p.y, 40)), Vector((0, 0, -1)))[0]
                kalkik.append(p.z - h_.z if h_ else 9.9)
            print('KIT DIKIS: gizlilik on camurluk kenari yuzeyden en cok %.1f mm kalkik' % (max(kalkik) * 10))
            if max(kalkik) > .1:
                hata.append('gizlilik: on camurluk kenari kaputun ustune %.1f mm tasiyor' % (max(kalkik) * 10))
        if kit == 'hiz':
            V_ = agac['arka_yan_L'][0]
            uc = max(ARAC['body_side_L'][2].find_nearest(p, 3.0)[3] or 9.9 for p in V_[:9])     # ilk kesit yan panelin arka ucunda
            ust_ = max(min(ARAC[n][2].find_nearest(p, 3.0)[3] or 9.9 for n in ('body_deck', 'body_airbrake')) for p in V_[::18] if p.y < 22.2)
            print('KIT DIKIS: hiz arka panel yan panele en cok %.1f mm, orta kapaga en cok %.1f mm' % (uc * 10, ust_ * 10))
            if max(uc, ust_) > .15:
                hata.append('hiz: arka panel dikisinde %.1f mm aralik' % (max(uc, ust_) * 10))
        LASTIK.update({kit + ' ' + n: q for n, q in agac.items() if n.startswith(('kenar_', 'arka_yan'))})
        var = sorted(n[-1] for n in agac if '_gobek_' in n)
        if var != sorted(fo.KIT_KOD[kit]):
            hata.append('%s kitinde miknatis gobekleri %s, kod %s ister' % (kit, var, fo.KIT_KOD[kit]))
            continue
        for u in fo.KIT_KOD[kit]:
            ad_ = next(n for n in agac if n.endswith('_gobek_' + u))
            V_, F_, b_ = agac[ad_]
            gm, yz, e = kit_yuva.miknatis(dict(kit_yuva.YAN)[u])
            gm, yz = gm + KAY, yz + KAY
            hal = [gm + (d_ * math.cos(t) + Vector((1, 0, 0)) * math.sin(t)) * K['mik'][0] + e * s_ * K['mik'][1] / 2 for s_ in (-1, 1) for t in [2 * math.pi * i / 16 for i in range(16)]]
            mb = BVHTree.FromPolygons(hal, [tuple(range(16)), tuple(range(16, 32))] + [(i, (i + 1) % 16, 16 + (i + 1) % 16, 16 + i) for i in range(16)])
            dip = b_.ray_cast(gm, -e, 2.0)[3]
            on_ = b_.ray_cast(gm, e, 2.0)[3]
            yan_ = [b_.ray_cast(gm, Vector((1, 0, 0)) * math.cos(t) + d_ * math.sin(t), 2.0)[3] or 9.9 for t in [2 * math.pi * (i + .5) / 20 for i in range(20)]]
            pay = [(min(yan_) - K['mik'][0]) * 10, (max(yan_) - K['mik'][0]) * 10, ((dip or 9.9) - K['mik'][1] / 2) * 10]
            print('KIT TASLAK: %-8s miknatis %s: %s, cepte yan pay %.2f-%.2f mm, dip pay %.2f mm' % (kit, u, ad_, *pay))
            if mb.overlap(b_) or on_ is not None or not (0 < pay[0] and pay[1] < .15 and 0 <= pay[2] < .15):
                hata.append('%s: miknatis %s gobegin cebine oturmuyor' % (kit, u))
            kenar = {}
            for q_ in F_:
                for i in range(len(q_)):
                    kenar[tuple(sorted((q_[i], q_[(i + 1) % len(q_)])))] = kenar.get(tuple(sorted((q_[i], q_[(i + 1) % len(q_)]))), 0) + 1
            if set(kenar.values()) != {2}:
                hata.append('%s: gobek %s kapali kati degil' % (kit, u))
            pn = {'_L': 1, '_R': -1}
            panel = [n for n in agac if n.startswith(ad_.split('_gobek_')[0]) and n[-2:] in pn and pn[n[-2:]] == dict(kit_yuva.YAN)[u] and '_gobek_' not in n][0]
            if not b_.overlap(agac[panel][2]):
                hata.append('%s: gobek %s panele (%s) degmiyor' % (kit, u, panel))
            disar = [h_ for h_ in (agac[panel][2].ray_cast(V_[i] - e * .001, -e, 5.0)[3] for i in range(len(V_) - 20, len(V_))) if h_ is None]
            if disar:                                                                        # kokun butun cevresi panelin dis yuzunun icinde kalir: disaridan gorunmez
                hata.append('%s: gobek %s kokunun %d kosesi panelin disina tasiyor' % (kit, u, len(disar)))
            yk = {n: min(b2.find_nearest(p, 3.0)[3] or 9.9 for p in V_) for n, (v2, f2, b2, _k, _x) in ARAC.items() if not n.startswith(tuple(kt.SOK[kit]))}
            dg = [n for n, (v2, f2, b2, _k, _x) in ARAC.items() if n in yk and b_.overlap(b2)]
            en_ad = min(yk, key=yk.get)
            print('KIT TASLAK: %-8s gobek %s <-> aractaki en yakin parca %s, %.1f mm' % (kit, u, en_ad, yk[en_ad] * 10))
            if dg or yk[en_ad] < .08:
                hata.append('%s: gobek %s araca degiyor ya da 0,8 mm\'den yakin: %s' % (kit, u, dg or en_ad))
    # kit camurluklari lastige, tam kirma ve tam sikismada (teker_pay.py ile ayni zarf ve sinir)
    sys.path.insert(0, BURASI)
    import teker_pay
    for n, (V_, F_, _b) in LASTIK.items():
        me = bpy.data.meshes.new(n)
        me.from_pydata([tuple(p) for p in V_], [], F_)
        LASTIK[n] = bpy.data.objects.new(n, me)
        bpy.context.scene.collection.objects.link(LASTIK[n])
    bpy.context.view_layer.update()
    pay_ = teker_pay.tara(LASTIK, [(d_, s_) for d_ in (-1.0, 0.0, 1.0) for s_ in (0.0, 1.0)])
    (_c, n), q = min(pay_.items(), key=lambda t: t[1][0])
    print('KIT LASTIK: en dar pay %.1f mm, %s' % (q[0], n))
    for (_c, n), q in pay_.items():
        if q[0] < teker_pay.PAY_MM:
            hata.append('%s lastige %.1f mm' % (n, q[0]))
except Exception as e_:
    hata.append('kit taslagi okunamadi (%r)' % e_)

print('KIT TESTI: %s' % ('GECTI' if not hata else 'KALDI'))
for h_ in hata:
    print('HATA:', h_)
sys.stdout.flush()
os._exit(1 if hata else 0)
