"""Sarj istasyonu ile arac: Blender -b out/montaj.blend -P tools/stand_test.py. Once tools/fiziki_stl.py -- --stand (out/stand.blend yazar).
Araci YUK kadar kaldirir ve bakar: (1) fis takiliyken, tekerler sarkmis ve on tekerler kirikken degme; (2) KOLUN YOLU: uc portta basindan park yerine kadar,
yuzme payinin dort ucunda, kapak acikken; (3) arac dikine inerken kol acik; (4) istasyonun kendi parcalari, sarj cihazi, bos kese; (5) devrilme; (6) dayanim;
(7) baglanti yuzu iki ara parcada ayni; (8) GARAJ: ayni modul kol_duvar uzerinde, arac tekerleri yerde ve geri geri girerken;
(9) PORT_FIS: fis yuvasinda, temaslar aractaki portla karsi karsiya, teller kolun butun yolunda serbest. Yalniz bu bolum: sona -- --fis ekle."""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import convex_hull_2d

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import fiziki_olcu as fo                                                                    # noqa: E402
import stand                                                                                # noqa: E402

rig = next(ob for ob in bpy.data.objects if 'charge_flap' in ob.keys())
SARK, HATA = 2.0, []
ARAC_KG, ARAC_AM = 5.68, Vector((.27, .27, 5.80 + stand.YUK))                               # tools/kutle.py (T)
CIHAZ_KG = .749
FISLI = 1.27 * .45                                                                          # PETG, fiziki_stl.py ile ayni doluluk (T)


def bekle(kosul, m):
    print('%-5s %s' % ('GECTI' if kosul else 'KALDI', m))
    if not kosul:
        HATA.append(m)


def ayarla(**kw):
    for k in ('charge_flap', 'steer'):
        rig[k] = type(rig[k])(kw.get(k, 0))
    rig.update_tag()
    bpy.context.view_layer.update()


def agac(V, F):
    return BVHTree.FromPolygons(V, F)


def yuz(ob):
    ob.data.calc_loop_triangles()                                                           # icbukey cokgen BVH'de yanlis ucgenlenir: hazir ucgenler
    return [tuple(t.vertices) for t in ob.data.loop_triangles]


ARAC = [ob for ob in bpy.data.objects if ob.type == 'MESH' and ob.data.polygons and not ob.name.startswith(('stand_', 'LED')) and max(abs(c) for v in ob.bound_box for c in ob.matrix_world @ Vector(v)) < 50]


def arac(kay=0.0, sark=0.0, sec=lambda ob: True):
    r = {}
    for ob in ARAC:
        if sec(ob):
            d = Vector((0, 0, stand.YUK + kay - (sark if ob.name.startswith(('wheel_', 'upright_', 'knuckle_')) else 0)))
            r[ob.name] = agac([ob.matrix_world @ v.co + d for v in ob.data.vertices], yuz(ob))
    return r


with bpy.data.libraries.load(os.path.join(os.path.dirname(bpy.data.filepath), 'stand.blend')) as (a, b):
    b.objects = [n for n in a.objects if n.startswith(('stand_', 'kol_', 'port_fis'))]
P = {ob.name.split('.')[0]: ob for ob in b.objects}
FIS_P = {n: P.pop(n) for n in list(P) if n.startswith('port_fis')}
DUVAR = P.pop('kol_duvar')
bekle(set(P) == set(stand.PARCALAR), 'stand.blend guncel: %d parca' % len(P))


def ist(ad, M=None):
    M, ob = M or Matrix.Identity(4), DUVAR if ad == 'kol_duvar' else P[ad]
    return agac([M @ v.co for v in ob.data.vertices], yuz(ob))


def kutu(x0, x1, y0, y1, z0, z1, M=Matrix.Identity(4)):
    v = [M @ Vector((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    return agac(v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])


def degen(A, B, haric=lambda a, b: False):
    return [(x, y) for x, tx in A.items() for y, ty in B.items() if not haric(x, y) and tx.overlap(ty)]


def port_fis():
    """9) PORT_FIS."""
    ayarla(charge_flap=1)
    bekle({q[0] for q in stand.port_fis()} == set(FIS_P), 'stand.blend PORT_FIS guncel: %d parca' % len(FIS_P))
    port = bpy.data.objects['charge_port']
    v = [port.matrix_world @ q.co for q in port.data.vertices]
    ust = max(q.z for q in v)
    kutup = sorted({round(sum(c.x for c in k) / len(k), 3) for k in ([port.matrix_world @ port.data.vertices[i].co for i in p.vertices] for p in port.data.polygons)
                    if all(abs(c.z - ust) < 1e-3 for c in k)})
    fis = [stand.fis_x(k + 1) for k in range(stand.FIS['n'])]
    yy = sum(q.y for q in v) / len(v)
    bekle(len(kutup) == len(fis) and max(abs(a - b) for a, b in zip(kutup, fis)) < .005 and abs(yy - stand.PORT_Y) < .02, 'fisin 9 temasi aractaki portun temaslariyla karsi karsiya (y farki %.2f mm)' % (abs(yy - stand.PORT_Y) * 10))
    ara = (stand.N - .002 - stand.YUK - ust) * 10
    bekle(-.15 <= ara <= .1, 'temaslar arasi %.2f mm (- = yayli pim basili)' % ara)
    G_ = FIS_P['port_fis_govde']
    g = lambda M: agac([M @ q.co for q in G_.data.vertices], yuz(G_))                        # noqa: E731
    uc = ist('stand_uc')
    bekle(not g(Matrix.Identity(4)).overlap(uc), 'fis stand_uc yuvasina giriyor')
    bekle(all(g(Matrix.Translation(d)).overlap(uc) for d in ((.05, 0, 0), (-.05, 0, 0), (0, .05, 0), (0, 0, .05))), 'yuva fisi tutuyor: yana, geriye ve yukari 0,5 mm kayamaz (onu ve alti epoksi tutar)')
    A = arac(0, 0, lambda ob: max((ob.matrix_world @ Vector(q)).y for q in ob.bound_box) > 20)
    boy = []
    for aci in (stand.ACIK, 50, 40, 30, 20, 10, 5, 0):
        K = stand.kol_yeri(aci)
        B = {n: ist(n, K if n in stand.KOLLA_DONEN else None) for n in P}
        F = {ad: agac(V, [tuple(q[i] for i in (0, k, k + 1)) for q in F_ for k in range(1, len(q) - 1)]) for ad, _, V, F_ in stand.port_fis(aci)}
        bul = degen(F, B) + [q for q in degen(A, F) if not (q[0] == 'charge_port' and aci == 0)]
        r_ = stand._serbest(aci)[2]
        boy.append(sum((b - a).length for a, b in zip(stand.fis_tel_yolu(0, aci), stand.fis_tel_yolu(0, aci)[1:])))
        bekle(not bul and r_ >= stand.TEL_R, 'PORT_FIS telleri, kol %d derece: en dar bukum %.1f mm (sinir %.1f), istasyona ve araca degme: %s' % (aci, r_ * 10, stand.TEL_R * 10, sorted(bul) or 'yok'))
        if aci == 0:
            c_ = [(a, b) for i, a in enumerate(F) for b in list(F)[i + 1:] if F[a].overlap(F[b]) and not (a in ('port_fis_govde', 'port_fis_temas', 'port_fis_kopru') or b.startswith(('port_fis_muz', 'port_fis_denge')))]
            bekle(not c_, 'teller birbirine girmiyor: %s' % (c_ or 'temiz'))
            c_ = [n for n in ('port_fis_tel_CHG_P', 'port_fis_tel_CHG_N', 'port_fis_muz_CHG_P', 'port_fis_muz_CHG_N', 'port_fis_denge') if F[n].overlap(kutu(-stand.CIHAZ[0] / 2, stand.CIHAZ[0] / 2, .35, .35 + stand.CIHAZ[1], .37, .37 + stand.CIHAZ[2], stand.YER['stand_tabla']))]
            bekle(not c_, 'teller ve cihaz ucu fisleri cihazin yaninda bitiyor: %s' % (c_ or 'temiz'))
    bekle(max(boy) - min(boy) < .1, 'telin boyu kol donerken degismiyor (fark %.2f mm)' % ((max(boy) - min(boy)) * 10))
    uz, stand._SERBEST, stand.TEL_SERBEST = stand.TEL_SERBEST, {}, 5.2
    try:
        kisa = stand._serbest(stand.ACIK)[2]
    except RuntimeError:
        kisa = 0
    stand._SERBEST, stand.TEL_SERBEST = {}, uz
    bekle(kisa < stand.TEL_R, 'denetimin kendisi: serbest boy 52 mm olsa tel gerilir ve test gorur (bukum %.1f mm)' % (kisa * 10))


if '--fis' in sys.argv:
    port_fis()
    print('PORT_FIS TESTI: %s' % ('GECTI' if not HATA else 'KALDI, %d hata' % len(HATA)))
    sys.stdout.flush()
    os._exit(bool(HATA))


# 1) fis takili
S = {n: ist(n) for n in P}
for ad, kw in (('duz', {}), ('tam sag', dict(steer=1)), ('tam sol', dict(steer=-1))):
    ayarla(charge_flap=1, **kw)
    for sark in (0, SARK):
        bul = degen(arac(0, sark), S, lambda a, b: b.startswith('stand_ped') and 'kizak' not in a)
        bekle(not bul, 'fis takili, direksiyon %s, teker sarkmasi %d mm: %s' % (ad, sark * 10, bul or 'temiz'))

# 2) kolun yolu. Kol BOS (2,5 mm) kalkana kadar uc portta durur; sonra tutamak kola oturur, uc kolla gider
ARKA = lambda ob: max((ob.matrix_world @ Vector(v)).y for v in ob.bound_box) > 20            # noqa: E731
r = math.hypot(stand.PORT_Y - stand.MIL[1], stand.N - stand.MIL[2])
t0 = math.degrees(stand.BOS / (stand.MIL[1] - stand.PORT_Y))
FIS = [([(x, stand.PORT_Y + y) for x in (-a, a) for y in (-b, b)], z0, z1) for a, b, z0, z1 in ((1.80, .40, .22, .32), (1.70, .30, .10, .58))]      # Adafruit 5470: flans ve govde
YOL = [t0 + .25 * i for i in range(40)] + [t0 + 10 + 2 * i for i in range(int((stand.ACIK - t0 - 10) / 2) + 1)] + [stand.ACIK]


SIK = {}


def sik(ad):
    """Parcanin yuzeyinden 1 mm sikliginda noktalar (aralik olcumu)."""
    if ad not in SIK:
        me, r_ = P[ad].data, []
        me.calc_loop_triangles()
        for t in me.loop_triangles:
            a, b, c = (me.vertices[i].co for i in t.vertices)
            n = max(1, int(max((a - b).length, (b - c).length, (c - a).length) / .1))
            r_ += [a + (b - a) * i / n + (c - a) * j / n for i in range(n + 1) for j in range(n + 1 - i)]
        SIK[ad] = [q for q in r_ if q.y < 23.6]                                              # yalniz one bakan taraf kapaga yaklasir
    return SIK[ad]


def yol(flap, yuzme=True, duz=False, yalniz_uc=False):
    """(degen ciftler, ucun onu ile kapak arasindaki en dar aralik mm)"""
    ayarla(charge_flap=flap)
    A, bul, dar = arac(0, 0, ARKA), set(), 9.0
    kap = A['body_charge_flap']
    for t in [0] + YOL:
        if yalniz_uc and t > 12:
            break
        K = Matrix.Translation((0, 0, t * .1)) if duz else stand.kol_yeri(t)
        for dx, dy in ((0, 0), (0, -.2), (0, .2), (-.2, 0), (.2, 0)) if yuzme else ((0, 0),):
            lift = (K @ Vector((0, stand.PORT_Y, stand.N))).z - stand.N - stand.BOS
            k = min(1, max(0, lift / .25))                                                  # portta kilavuz agiz yuzmeyi kisitlar; 2,5 mm kalkinca tam pay
            M = K @ Matrix.Translation((dx * k, dy * k, -stand.BOS)) if t else K
            B = {n: ist(n, M if n != 'stand_kol' else K) for n in stand.KOLLA_DONEN if not (yalniz_uc and n != 'stand_uc')}
            for i, (xy, z0, z1) in enumerate(FIS):
                xs, ys = [q[0] for q in xy], [q[1] for q in xy]
                B['fis_%d' % i] = kutu(min(xs), max(xs), min(ys), max(ys), stand.N + z0, stand.N + z1, M)
            bul |= {(a, b) for a, b in degen(A, B)}
            if dy <= 0 and not yalniz_uc and t < 25:
                for v in sik('stand_uc') + [Vector((x, y, stand.N + z)) for x in (-1.7, -.8, 0, .8, 1.7) for y, z in ((stand.PORT_Y - .40, .32), (stand.PORT_Y - .30, .58))]:
                    dar = min(dar, kap.find_nearest(M @ v)[3] * 10)
    return bul, dar


bul, dar = yol(1)
bekle(not bul, 'kolun yolu 0-%d derece, yuzme +-2 mm, kapak 105 derece: %s; uc ile kapak arasi en az %.1f mm' % (stand.ACIK, sorted(bul) or 'temiz', dar))
_, dar0 = yol(1, False)
bekle(dar0 >= .8, 'ayni yol, uc ortada: kapaga en az %.1f mm (sinir 0,8)' % dar0)
for aci in (102, 100, 98, 95):
    b2, d2 = yol(aci / 105, False)
    print('BILGI kapak yalniz %d derece acilirsa: %s' % (aci, sorted(b2) or 'temiz, %.1f mm' % d2))
eski = stand.MIL
b3 = yol(1, False, duz=True, yalniz_uc=True)[0]
stand.MIL = (0, 28.3, 18.10)
b4 = yol(1, False, yalniz_uc=True)[0]
stand.MIL = eski
for ad, b_ in (('uc duz yukari kalksa', b3), ('kol eski milinde donse (z 181 mm)', b4)):
    bekle(any('charge_flap' in a for a, _ in b_), 'denetimin kendisi: %s kapaga carpar ve test gorur: %s' % (ad, sorted(b_)))

# 3) arac dikine iner: kol park yerinde
ayarla(charge_flap=1)
Kp = {n: ist(n, stand.kol_yeri(stand.ACIK) if n in stand.KOLLA_DONEN else None) for n in P}
for h in (.5, 1, 2, 4, 7, 10, 14):
    for sark in (0, SARK):
        bul = degen(arac(h, sark), Kp)
        if bul:
            bekle(False, 'arac %d mm yukarida: %s' % (h * 10, bul))
bekle(True, 'arac dikine iner (140 mm yoldan), kol %d derecede park' % stand.ACIK)

# 4) istasyonun kendisi
SABIT = [n for n in P if n not in stand.KOLLA_DONEN]
bul = set()
for t in [i * 2.0 for i in range(int(stand.ACIK / 2) + 1)]:
    M = stand.kol_yeri(t)
    bul |= set(degen({n: ist(n, M) for n in stand.KOLLA_DONEN}, {**{n: S[n] for n in SABIT}, 'kol_duvar': ist('kol_duvar')}))
bekle(not bul, 'kol kendi direginde ve garaj ara parcasinda serbest doner: %s' % (sorted(bul) or 'temiz'))
T = stand.YER['stand_tabla']
cx, cy, cz = stand.CIHAZ
cihaz = kutu(-cx / 2, cx / 2, .35, .35 + cy, .37, .37 + cz, T)
kese = kutu(-stand.KESE[0] / 2, stand.KESE[0] / 2, stand.RIHTIM_Y + .9, stand.RIHTIM_Y + .9 + stand.KESE[1], .42, .42 + stand.KESE[2])
bul = [(n, e) for n in P for e, t in (('cihaz', cihaz), ('kese', kese)) if (Kp[n].overlap(t) or S[n].overlap(t))]
bekle(not bul, 'sarj cihazi %d x %d x %d mm ve katli bos kese yerine giriyor: %s' % (cx * 10, cy * 10, cz * 10, bul or 'temiz'))
bul = [a for a, t in arac(0, SARK, ARKA).items() if t.overlap(cihaz)]
bekle(not bul, 'cihaz araca degmiyor: %s' % (bul or 'temiz'))


# 5) devrilme: taban cokgeni ile agirlik merkezi, gercek konumlarindan
def hacim(ad):
    v, m = 0.0, Vector()
    me = P[ad].data
    me.calc_loop_triangles()
    for t in me.loop_triangles:
        a, b, c = (me.vertices[i].co for i in t.vertices)
        d = a.dot(b.cross(c)) / 6
        v, m = v + d, m + d * (a + b + c) / 4
    return v, m / v


IST = [(hacim(n)[0] * FISLI / 1000, hacim(n)[1]) for n in P]


def merkez(yuk):
    M = sum(m for m, _ in yuk)
    return M, sum((m * c for m, c in yuk), Vector()) / M


def devril(ad, yuk, parcalar, sinir):
    M, am = merkez(yuk)
    nk = [v.co.xy for n in parcalar for v in P[n].data.vertices if v.co.z < .01]
    h = [nk[i] for i in convex_hull_2d(nk)]
    r_ = []
    for a, b in zip(h, h[1:] + h[:1]):
        n = Vector((b.y - a.y, a.x - b.x)).normalized()
        if n.dot(am.xy - a) > 0:
            n = -n
        r_.append((math.degrees(math.atan2(n.dot(a - am.xy), am.z)), n))
    aci, n = min(r_, key=lambda q: q[0])
    f = M * 9.81 * math.tan(math.radians(aci))
    bekle(aci >= sinir, 'devrilme, %s: %.2f kg, agirlik merkezi y %+.0f z %.0f mm; en zayif yon (%+.1f, %+.1f) %.0f derece (sinir %d), agirlik merkezi yuksekliginden itme %.0f N' % (ad, M, am.y * 10, am.z * 10, n.x, n.y, aci, sinir, f))
    return M, am


HEP = list(stand.PARCALAR)
ARACLI = [(ARAC_KG, ARAC_AM)]
CIH = [(CIHAZ_KG, T @ Vector((0, .35 + cy / 2, .37 + cz / 2)))]
devril('arac + cihaz', ARACLI + CIH + IST, HEP, 35)
kis = [n for n in HEP if n not in ('stand_rihtim', 'stand_tabla')]
devril('sergi (rihtimsiz)', ARACLI + [q for n, q in zip(P, IST) if n in kis], kis, 35)
devril('bos istasyon, cihazla', CIH + IST, HEP, 35)
yuksek = ARAC_AM + Vector((0, 0, 1.0))
devril('agirlik merkezi 10 mm yuksek, 20 mm yanda', [(ARAC_KG, yuksek + Vector((2, 0, 0)))] + IST, HEP, 25)

# 6) dayanim (T): PETG tasarim siniri 20 MPa (baski.md), dolulugu 0,45 sayip kesiti kucult
G = 9.81
kuvvet = 3 * ARAC_KG * G                                                                    # 3 kat: elden dusurerek koyma
on_pay = (13.2 + 11.0 - 2 * ARAC_AM.y) / 2 / 24.2                                           # ped ortalari y -12,1 ve +12,1
ped = 4.6 * 2.2                                                                              # cm2
p_ped = ARAC_KG * G * max(on_pay, 1 - on_pay) / 2 / (ped * 100)
sut = kuvvet / 2 / (4.6 * 2.4 * 100 * .45)
bekle(p_ped < .5 and sut < 20, 'ped basinci %.3f MPa (TPU siniri 0,5), ayakta 3 kat yukte %.2f MPa (sinir 20)' % (p_ped, sut))
# en kotu masa: ortasi bosta, istasyon yalniz iki ayagindan degiyor (aciklik 242 mm); omurga yarikli kesit: 2 kenar 13 x 12 mm; birlesimde yarim kalinlik
Mo = 9.81 * .40 * 24.2 / 8 * 10                                                              # yalniz kendi agirligi (N mm): araci ayaklar dogrudan masaya indirir
Mk = 20.0 * 121                                                                             # 20 N parmakla ortadan kaldirma
for ad, b_, h_ in (('yarikli omurga', 26, 12), ('bindirme', 75, 6)):
    sg = (Mo + Mk) * 6 / (b_ * h_ * h_)
    bekle(sg < 20, 'omurga, %s: %.1f MPa (sinir 20)' % (ad, sg))
# kol: tutamaktan 30 N cekme (kablo takilmasi)
Mk = 30 * (stand.MIL[1] - 24.0) * 10
sg = Mk * 6 / (22.4 * 17 ** 2 - 9 * 7 ** 2)
bekle(sg < 20, 'kol, uca 30 N: %.1f MPa (sinir 20)' % sg)
Mk = 30 * (stand.PORT_Z + stand.YUK + 1 - 1.4) * 10                                         # direk koku: iki kanat, bindirme oyugundan once kalan 20 mm boy
sg = Mk * 6 / (2 * 13 * 20 ** 2)
bekle(sg < 20, 'direk koku, uca 30 N: %.1f MPa (sinir 20)' % sg)
Mk = 30 * (fo.KOL_DUVAR['z'] - fo.KOL_YUZ['z'] + 8) * 10                                     # kol_duvar levhasi, kaburganin bittigi yerde (en kotu: butun kol)
sg = Mk * 6 / ((fo.KOL_DUVAR['en'] - 1.08) * 10 * 5 ** 2)
bekle(sg < 20, 'kol_duvar levhasi, uca 30 N: %.1f MPa (sinir 20)' % sg)

# 7) baglanti yuzu: modul iki ara parcaya da ayni oturur
K = fo.KOL_YUZ
one = Matrix.Translation((0, -.005, 0))                                                     # dayanan yuzler temas sayilmasin
for ad in ('stand_direk', 'kol_duvar'):
    e, y_ = ist(ad), ist('stand_yatak', one)
    bekle(not e.overlap(y_), 'modul %s yuzune oturuyor, pimler yuvada' % ad)
    bekle(bool(e.overlap(ist('stand_yatak', Matrix.Translation((.05, 0, 0))))), '%s: modul 0,5 mm yana kayamaz (pim tutar)' % ad)
    for sg_ in (1, -1):
        q = Vector((sg_ * K['vida']['x'], 20, stand.YUZ_Z + K['vida']['w']))
        c = [t.ray_cast(q + Vector((dx, 0, dz)), Vector((0, 1, 0)))[0] for t in (e, y_) for dx in (-.19, 0, .19) for dz in (0,)]
        gec = [t.ray_cast(q, Vector((0, 1, 0)), 16)[0] for t in (y_,)]
        dip = min(h.y for h in c[:3] if h)
        bekle(gec == [None] and dip - stand.YUZ_Y >= K['somun']['d1'], '%s: M4 yolu acik, %s yan, yuzden %.1f mm derin' % (ad, 'sol' if sg_ > 0 else 'sag', (dip - stand.YUZ_Y) * 10))

# 8) garaj: arac tekerleri yerde, modul kol_duvar ustunde. Arac kendi yerinde (z = 0) tutulur: arac() YUK kadar kaldirdigi icin -YUK verilir
G = stand.GARAJ_YER
MODUL = lambda aci: {n: ist(n, G @ stand.kol_yeri(aci) if n in stand.KOLLA_DONEN else G) for n in stand.KOLUN} | {'kol_duvar': ist('kol_duvar', G)}      # noqa: E731
for ad, kw in (('duz', {}), ('tam sag', dict(steer=1)), ('tam sol', dict(steer=-1))):
    ayarla(charge_flap=1, **kw)
    bul = degen(arac(-stand.YUK), MODUL(0))
    bekle(not bul, 'GARAJ fis takili, tekerler yerde, direksiyon %s: %s' % (ad, bul or 'temiz'))
# aracin yuksekligi kayarsa: uc ve tutamak aracla gider, kol on dayakta kalir
kol0 = ist('stand_kol')
dz = [i * .025 for i in range(-20, 21)]
uygun = [q for q in dz if not any(ist(n, Matrix.Translation((0, 0, q))).overlap(kol0) for n in ('stand_uc', 'stand_tutamak'))]
bekle(uygun and uygun[0] <= K['pay']['z'][0] + .03 and uygun[-1] >= K['pay']['z'][1] - .03, 'uc, kol dayaktayken aracla %+.1f .. %+.1f mm iner cikar' % (uygun[0] * 10, uygun[-1] * 10))
# geri giris: kol parkta. Arac yerine modul kaydirilir (goreli hareket ayni)
PK = MODUL(stand.ACIK)
park_y = max((G @ stand.kol_yeri(stand.ACIK) @ v.co).y for n in stand.KOLLA_DONEN for v in P[n].data.vertices)
bekle(park_y < fo.KOL_DUVAR['s'] - 29.05 - .5 - .15, 'parktaki kol ara parcanin levhasina %.1f mm uzak' % ((fo.KOL_DUVAR['s'] - 29.05 - .5 - park_y) * 10))


def giris(geri, yan_, aci, A):
    """geri: hedeften ne kadar once (+) ya da ne kadar fazla (-), cm; yan_: x kaymasi; aci: sapma, derece (arka aksin cevresinde)."""
    m = Matrix.Translation((0, 16.45, 0)) @ Matrix.Rotation(math.radians(aci), 4, 'Z') @ Matrix.Translation((yan_, geri - 16.45, 0))
    return degen(A, {n: ist(n, m @ (G @ stand.kol_yeri(stand.ACIK) if n in stand.KOLLA_DONEN else G)) for n in (*stand.KOLUN, 'kol_duvar')})


for kapak in (0, 1):
    ayarla(charge_flap=kapak)
    A = arac(-stand.YUK, 0, ARKA)
    for yan_, aci in ((0, 0), (1, 0), (-1, 0), (2, 0), (-2, 0), (0, 4), (0, -4), (1, 4), (-1, -4)):
        bul = {q for g in (30, 20, 14, 10, 8, 6, 5, 4, 3, 2, 1.5, 1, .5, 0) for q in giris(g, yan_, aci, A)}
        bekle(not bul, 'GARAJ geri giris, sarj kapagi %s, %+d mm yana, %+d derece: %s' % ('acik' if kapak else 'kapali', yan_ * 10, aci, sorted(bul) or 'temiz'))
    son = next((g for g in [i * .1 for i in range(1, 61)] if giris(-g, 0, 0, A)), None)
    yl = [next((g for g in [i * .25 for i in range(1, 41)] if giris(0, s_ * g, 0, A)), None) for s_ in (1, -1)]
    print('BILGI garaj, kapak %s: arac hedefi %s gecince ilk degme %s; yerindeyken yana ilk degme %s cm' % ('acik' if kapak else 'kapali', '%.0f mm' % (son * 10) if son else '60 mm', sorted(giris(-son, 0, 0, A)) if son else 'yok', yl))

port_fis()
F_dev = sum(m for m, _ in ARACLI + CIH + IST) * 9.81
print('BILGI istasyon %.0f g (doluluk 0,45), cihazla %.2f kg; kablo 163 mm yukseklikten yana %.0f N cekilirse devrilir' % (sum(m for m, _ in IST) * 1000, sum(m for m, _ in IST) + CIHAZ_KG, F_dev * 10.5 / 16.3))
print('ISTASYON TESTI: %s' % ('GECTI' if not HATA else 'KALDI, %d hata' % len(HATA)))
sys.exit(bool(HATA))
