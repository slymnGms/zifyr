"""Yol, atolye ve sergi takimi: carpma, yazilim uyumu ve yuk testi.
Kullanim: Blender -b out/montaj.blend -P tools/aksesuar_test.py      (once tools/aksesuar_stl.py: out/aksesuar.blend)
Yuk hesaplari elle yapilan kiris ve denge hesabidir (T); hicbir parca basilmadi ve denenmedi. Kat sayisi 3: aracin agirligi, darbe payiyla."""
import glob
import json
import math
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

BURASI = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.join(BURASI, '..', '..', '..')
sys.path[:0] = [BURASI, os.path.join(KOK, 'pi'), os.path.join(KOK, 'pi', 'tools')]
import aksesuar_olc                                                                          # noqa: E402
import aksesuar_tasima as ta                                                                 # noqa: E402
import aksesuar_yer as yr                                                                    # noqa: E402
import isaret                                                                                # noqa: E402
import isaret_bas                                                                            # noqa: E402
import tur                                                                                   # noqa: E402
from aksesuar_stl import csg                                                                 # noqa: E402
from aksesuar_yer import I, Rz, Tr, ao, at, yo                                                # noqa: E402

G, KAT = 9.81, 3.0
KG = ao.OLCU['kutle']['kg']
N = KG * G                                                                                    # N
PETG_AKMA, PETG_KATMAN = 40.0, 18.0                                                           # MPa: katman ici / katmanlar arasi (T, basili parca)
hata = []


def bak(ad, tamam, yazi=''):
    print('%-5s %-46s %s' % ('GECTI' if tamam else 'KALDI', ad, yazi))
    if not tamam:
        hata.append(ad)


S = yr.yukle()
ARAC = yr.arac()
bpy.context.view_layer.update()
P0 = {x.name: yr.noktalar(x) for x in ARAC}
KUTU = {a: (p.min(0), p.max(0)) for a, p in P0.items()}
AG = {}


def arac_agac(ad):
    if ad not in AG:
        AG[ad] = yr.agac(bpy.data.objects[ad])
    return AG[ad]


def carp(ob, M=I, atla=(), pay=.0):
    """Parcanin (arac koordinatina M ile konmus) degdigi arac parcalari."""
    p = yr.noktalar(ob, M)
    a, b = p.min(0) - .01, p.max(0) + .01
    t, r = None, []
    for ad, (c, d) in KUTU.items():
        if (c <= b).all() and (d >= a).all() and not ad.startswith(tuple(atla)):
            t = t or yr.agac(ob, M)
            if t.overlap(arac_agac(ad)):
                r.append(ad)
    return r


def degiyor(a, Ma, b, Mb):
    return bool(yr.agac(S[a] if isinstance(a, str) else a, Ma).overlap(yr.agac(S[b] if isinstance(b, str) else b, Mb)))


# ---------------- 0. olcu dosyasi modelle ayni mi ----------------
yeni, eski, fark = json.loads(json.dumps(aksesuar_olc.olc())), ao.OLCU, []


def kiyas(a, b, yol=''):
    if isinstance(a, dict):
        for k in set(a) | set(b):
            kiyas(a.get(k), b.get(k), yol + '/' + str(k)) if k in a and k in b else fark.append(yol + '/' + str(k))
    elif isinstance(a, list):
        fark.append(yol) if len(a) != len(b) else [kiyas(x, y, yol) for x, y in zip(a, b)]
    elif isinstance(a, float) and abs(a - b) > .02:
        fark.append(yol)


kiyas(yeni, eski)
bak('olcu dosyasi modelle ayni', not fark, 'fark: %s' % fark[:4] if fark else '%.2f kg, agirlik merkezi %.1f mm' % (KG, at.ZC * 10))

# ---------------- 1. takoz ----------------
bul = set()
for ad, M in yr.takozlar():
    for dx in np.arange(0, 7.1, .5):                                                          # takili ve disaridan iceri kayarken (0,2 cm acik)
        s = 1 if M.translation.y == M.translation.y and M[0][0] > 0 else -1
        ac = (.0 if dx == 0 else .2) * (1 if ad == 'takoz_a' or (ad.startswith('takoz_taban') and M[1][1] * M[0][0] > 0) else -1)
        bul |= {(ad, x, round(float(dx), 1)) for x in carp(S[ad], Tr(s * dx, s * ac, 0) @ M)}
bak('takoz araca degmiyor, yandan suruluyor', not bul, sorted(bul)[:4] or 'on ve arka tekerler, iki yan, 0-70 mm yol')
bak('takoz A ile B birbirine girmiyor', not degiyor('takoz_a', I, 'takoz_b', I), 'mandal disin boslugunda')
tk = yo.TK
aci = math.degrees(math.acos((yo.T['r'] - tk['h']) / yo.T['r']))
for mu, ze in ((.6, 'kuru beton'), (.4, 'puruzsuz zemin')):                                   # TPU taban (T)
    # iki teker takozlu: frenleyen normal kuvvet agirligin yarisi, kayma siniri tan = mu / 2; asma siniri 2 tan < tan(aci)
    egim = math.degrees(math.atan(min(mu / 2, math.tan(math.radians(aci)) / 2)))
    print('      yokus siniri, %s (surtunme %.1f T): iki teker takozlu %.0f derece (%%%.0f), dort teker %.0f derece' % (ze, mu, egim, 100 * math.tan(math.radians(egim)), math.degrees(math.atan(mu))))
    if mu == .4:
        bak('takoz %10 yokusta kat 1,5', math.tan(math.radians(egim)) >= .15, 'kaymadan once %%%.0f' % (100 * math.tan(math.radians(egim))))
F = N / 4 * KAT                                                                               # bir tekere dusen, 3 kat
g = F * math.tan(math.radians(20)) / ((tk['cubuk'][1] - tk['cubuk'][0] - tk['dis']) * 10 * (tk['cz'][1] - tk['cz'][0]) * 10)
dis = F * math.tan(math.radians(20)) / (tk['adim'] * 10 * (tk['cz'][1] - tk['cz'][0]) * 10)
bak('takoz cubugu ve disi 3 katta', g < PETG_AKMA / 2 and dis < PETG_KATMAN / 2, 'cekme %.1f MPa, dis kesme %.1f MPa' % (g, dis))

# ---------------- 2. sehpa ----------------
donen = yr.sehpa()
eyer = [m for m in donen if 'eyer' in m[0]]
KIZ = ('kizak', 'vida_kizak', 'vida_ceki')                                                    # kizak ve kor vidalar sokulur; somunlari kalir
b = {(ad, x) for ad, M in donen for x in carp(S[ad], M) if x.startswith('kizak_somun') or not x.startswith(KIZ)}
bak('sehpa kolu ve eyerler araca girmiyor', not b, sorted(b)[:4])
a = at.PR / 2
prof = csg([ao.B('+', -a, a, -at.PROFIL_BOY / 2, at.PROFIL_BOY / 2, at.PZ - a, at.PZ + a)], 'profil')
b = [ad for ad, M in donen if degiyor(prof, I, ad, M)] + carp(prof)
bak('20 x 20 profil yuvalara giriyor', not b, b or 'boy %.0f mm' % (at.PROFIL_BOY * 10))
sab = yr.sehpa_sabit()
Z0 = at.ZC - at.SE['h']
b = [(x, y) for i, (x, A) in enumerate(sab) for y, C in sab[i + 1:] if degiyor(x, A, y, C)]
bak('ayak ile cita birbirine geciyor', not b, b)
sab_ag = [(ad, yr.agac(S[ad], M), yr.noktalar(S[ad], M)) for ad, M in sab]
hepsi = [(ad, yr.noktalar(S[ad], M), [tuple(t.vertices) for t in S[ad].data.loop_triangles]) for ad, M in donen]
en_alt = 99
from mathutils.bvhtree import BVHTree                                                        # noqa: E402
kritik = []
for aci_ in range(0, 360, 90):
    R = np.array(yr.don(aci_))
    for sark in (0, -2.0, 1.6):                                                               # asili 20 mm sarkma, 16 mm basilma: tekerler
        for ad, p in P0.items():
            q = p
            if sark:
                if not ad.startswith(('wheel_', 'upright_', 'knuckle_')):
                    continue
                q = p + (0, 0, sark)
            q = q @ R[:3, :3].T + R[:3, 3]
            en_alt = min(en_alt, float(q[:, 2].min()) - Z0)
            lo, hi = q.min(0), q.max(0)
            for sa, t, sp in sab_ag:
                if (sp.min(0) <= hi).all() and (sp.max(0) >= lo).all():
                    ob = bpy.data.objects[ad]
                    ob.data.calc_loop_triangles()
                    if t.overlap(BVHTree.FromPolygons([Vector(c) for c in q], [tuple(f.vertices) for f in ob.data.loop_triangles])):
                        kritik.append((aci_, sark, ad, sa))
    for ad, p, f in hepsi:
        q = p @ R[:3, :3].T + R[:3, 3]
        t2 = BVHTree.FromPolygons([Vector(c) for c in q], f)
        kritik += [(aci_, 0, ad, sa) for sa, t, _sp in sab_ag if t.overlap(t2)]
bak('0 / 90 / 180 / 270 derecede ayaga degmiyor', not kritik, kritik[:4] or 'arac masadan en az %.0f mm yukarida' % (en_alt * 10))
yari = max(float(np.hypot(p[:, 0], p[:, 2] - at.ZC).max()) for p in P0.values())
bak('cevirirken masaya degmez', yari < at.SE['h'], 'donme yaricapi %.0f mm, eksen %.0f mm; ayrica 40 mm kaldirilir' % (yari * 10, at.SE['h'] * 10))
# yuk yolu: yalniz sasiye vidali; hicbir donen parca yuzgece ya da panele degmez
yuz = {x for ad, M in donen for x in carp(S[ad], Tr(0, 0, .03) @ M)}                           # 0,3 mm yaklastir: neye dayaniyor
yuz = {x for x in yuz if not x.startswith(KIZ)}
bak('yuk yalniz sasiye biniyor', 'chassis_plate' in yuz and not any(x.startswith(('fin', 'body', 'alt_', 'led')) for x in yuz), 'degen: %s' % sorted(yuz))
F = N * KAT
L = 2 * at.SE['kol_y'][0] * 10
M_ = F * L / 8                                                                                # N mm, yayili yuke yakin (iki eyer)
I_ = (20 ** 4 - 16 ** 4) / 12
bak('aluminyum profil, 3 kat', M_ / (I_ / 10) < 60, 'egilme %.0f MPa (6060 akma ~ 150), agirlikta sehim %.1f mm' % (M_ / (I_ / 10), 5 * N * L ** 3 / (384 * 69000 * I_)))
ez = F / 2 * 22 / ((36 ** 3) / 6)                                                             # gobek kokunde egilme: katmanlar arasi
ke = 1.5 * F / 2 / (36 * 36 * .45)
bak('kare gobek, 3 kat', ez + ke < PETG_KATMAN / 2, 'egilme %.2f + kesme %.2f MPa' % (ez, ke))
kol = (at.ZC - at.PZ) * 10
T_ = F / 2 * kol                                                                              # yan duruste profili buran moment
bur = T_ / (18 ** 2 * 2 * 2)
yu = T_ / 14 / (at.SE['cep'] * 10 * 5)
bak('yan durus: profil burulmasi ve kol yuvasi', bur < 40 and yu < PETG_AKMA / 3, 'profil %.0f MPa, yuva ezilme %.1f MPa' % (bur, yu))
vk = F * kol / 47 / 2                                                                         # iki on vida cifti; eyerin kenari (28 mm) cevresinde, arka eyer sayilmadi
bak('eyer vidalari, yan durus, 3 kat', vk / 2 < 500, 'M3 basina %.0f N (celik somunda M3 ~ 2900 N; basili somun plakasinda sinir ~ 500 N T)' % (vk / 2))
dv = [math.degrees(math.atan2(d, at.SE['h'])) for d in (at.SE['en'], 8.5)]
bak('sehpa devrilmesi', min(dv[0], 20) >= 20, 'yana %.0f derece; one arkaya iki ayak profille bagli, tek ayak %.0f derece' % tuple(dv))
ec = abs(ao.OLCU['kutle']['x']) * 10
print('      agirlik merkezi eksenden %.1f mm kacik: gobekte %.2f N m, kare yuva tutar' % (ec, N * ec / 1000))

ust = min(ao.OLCU['somun_ust'].values())
boy = 1.2                                                                                    # M3x12 havsa: basi eyerin alt yuzunde
tut = min(ust, at.PZ1 + boy) - (ao.OLCU['sasi'][1][2])
bak('M3x12 eyer vidasi somun plakasini tutuyor', tut >= .25 and at.PZ1 + boy <= ust + .1, 'dis boyu %.1f mm; M3x10 ile %.1f mm kalirdi' % (tut * 10, (tut - .2) * 10))

# ---------------- 3. isaretler ----------------
O = isaret.VARSAYILAN['isaretler']
b, orta = [], {}
for no, ad, _bas, _sat, _ok in isaret_bas.SAYFALAR:
    q = [tuple(map(float, r)) for r in re.findall(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', open(os.path.join(KOK, 'isaretler', ad + '.svg')).read())]
    q = [r for r in q if r[3] > 5]
    x0, x1, y0, y1 = min(r[0] for r in q), max(r[0] + r[2] for r in q), min(r[1] for r in q), max(r[1] + r[3] for r in q)
    if abs((x1 - x0) / 1000 - O[str(no)]['olcu_m']) > 1e-4 or abs((y1 - y0) - (x1 - x0)) > .1:
        b.append((no, x1 - x0))
    orta[no] = dict(z=297 - (y0 + y1) / 2, alt=297 - y1, x=(x0, x1), kenar=x1 - x0)
bak('basili isaret olcusu = pi/isaret.py', not b, b or '%d sayfa' % len(orta))
h = {no: yo.KO['yarik'] * 10 + q['z'] for no, q in orta.items() if O[str(no)]['gorev'] in ('levha', 'baslangic', 'ters', 'bolum', 'oda', 'av')}
bak('konideki isaretin ortasi 10-35 cm', all(100 <= v <= 350 for v in h.values()), 'hepsi %.0f mm' % max(h.values()))
b = [no for no, q in orta.items() if no != isaret_bas.PARK and O[str(no)]['gorev'] != 'zemin' and q['alt'] - q['kenar'] / 8 < (yo.KO['h'] - yo.KO['yarik']) * 10]
bak('koni isareti ve beyaz kenarini ortmuyor', not b, b or 'koni sayfanin alt %.0f mm’sini tutar' % ((yo.KO['h'] - yo.KO['yarik']) * 10))
q = orta[isaret_bas.PARK]
bak('park isareti: ortasi tam 100 mm, sayfa yere degiyor', abs(q['z'] - 100) < .1, '%.1f mm; ayagin yarigi tabandan acik' % q['z'])
bak('park ayagi beyaz kenari ortmuyor', yo.PA['en'] * 10 < q['x'][0] - q['kenar'] / 8, 'ayak %.0f mm, bos kenar %.0f mm' % (yo.PA['en'] * 10, q['x'][0] - q['kenar'] / 8))
kart = csg([ao.B('+', -10.5, 10.5, -ao.KART / 2, ao.KART / 2, 0, 29.7)], 'kart')
bak('levha koniye ve park ayagina giriyor', not degiyor(kart, Tr(0, 0, yo.KO['yarik'] + .01), 'koni', I) and not degiyor(kart, Tr(-10.51, 0, 0), 'park_ayak', I))
ist = yr.istif()
bak('koniler ic ice istifleniyor', not degiyor('koni', I, 'koni', Tr(0, 0, ist)), '6 koni %.0f mm' % (10 * (yo.KO['h'] + 5 * ist)))
bak('tapa koniye, dirsek capaksiz', not degiyor('koni', I, 'direk_yuva', Tr(0, 0, .01)))
z = ao.OLCU['zarf']
ac_ = yo.KAPI['aralik'] - 2 * yo.KO['yaka']
yk = yo.KAPI['h'] - 1.0 - z[1][2]
bak('kapidan arac geciyor', ac_ > (z[1][0] - z[0][0]) * 1.4 and yk > 10, 'aciklik %.0f mm (arac %.0f), ust pay %.0f mm' % (ac_ * 10, (z[1][0] - z[0][0]) * 10, yk * 10))


def gecis(yan, yuk, hiz=2.0):
    """Gercek tur sayaci (pi/tur.py): isaret araca gore yan / yuk metrede; kamera goruyorsa kare gider. Cizgi sayildi mi?"""
    k = isaret.VARSAYILAN['kamera']
    g_ = tur.Gecis(dict(tur.VARSAYILAN), {10: 'baslangic'})
    r, t, son, e = [], 0.0, None, math.radians(k['egim_deg'])
    while t < 3.0 / hiz + 1:
        g_.yol(t, hiz)
        s = 2.6 - hiz * t                                                                     # burundan isarete
        if round(t * 50) % 2 == 0:                                                            # kareler cizgiden sonra da gelir
            gor = s > 0
            for dy in (-.08, .08):
                for dz in (-.08, .08):
                    x, w = s + (.455 - k['ileri_m']), yuk + dz - k['yukseklik_m']
                    der, dus = x * math.cos(e) - w * math.sin(e), -x * math.sin(e) - w * math.cos(e)      # kamera ekseninde ileri, asagi
                    if der < .05 or s <= 0 or abs((yan + dy) / der) * k['fx'] > k['en'] / 2 or abs(dus / der) * k['fy'] > k['boy'] / 2:
                        gor = False
            if gor:
                son = s
                r += g_.kare(t, [_isaret(s, yan, yuk, k)], t + .03) or []
            else:
                r += g_.kare(t, [], t + .03) or []
        t += .02
    return r, son


def _isaret(s, yan, yuk, k):
    return dict(no=10, x=s, y=yan, z=yuk, n=[-1.0, 0.0, 0.0], u=[0.0, 0.0, 1.0], px=k['fx'] * .16 / s)


try:
    yan = (yo.KAPI['aralik'] / 2 + 19.5) / 100
    r1, s1 = gecis(yan, max(h.values()) / 1000)
    r2, s2 = gecis(0.0, .345)
    print('      tur sayaci: yanda %.2f m -> %d gecis (son gorulen %.2f m); kapinin ustunde -> %d gecis (son gorulen %.2f m)' % (yan, len(r1), s1, len(r2), s2))
    bak('kapinin yanindaki ve ustundeki isaret turu saydiriyor', len(r1) == 1 and len(r2) == 1)
except Exception as x:                                                                        # noqa: BLE001
    bak('tur sayaci denemesi kostu', False, repr(x))

# ---------------- 4. tepsi ----------------
d = json.load(open(os.path.join(KOK, 'assets', 'montaj.json')))
adim = [q for q in d['adimlar'] if q['bolum'] == 'montaj']
bak('goz sayisi = montaj adimi', len(adim) == 24 and [q['id'] for q in adim] == ['m%02d' % i for i in range(1, 25)], '%d adim, 2 x 12 goz' % len(adim))
te = at.TE
x0, x1, y0, y1 = at._goz(0)
hac = (x1 - x0) * (y1 - y0) * (te['h'] - te['dudak'] - te['d']) - 1.15 ** 2 / 2 * (x1 - x0)
tav = {q['id']: sum(u['tur'] == 'vida' for t in q.get('alt', []) for u in t.get('tutucular', [])) for q in adim}
en = max(tav, key=tav.get)
bak('en kalabalik adim goze sigiyor', tav[en] * .35 / .5 < hac, '%s: %d vida ~ %.0f cm3, goz %.0f cm3' % (en, tav[en], tav[en] * .35 / .5, hac))
bak('tepsiler ust uste ve kapakla oturuyor', not degiyor('tepsi_01_12', I, 'tepsi_13_24', Tr(0, 0, te['h'] - te['dudak'])) and not degiyor('tepsi_01_12', I, 'tepsi_kapak', Tr(0, 0, te['h'] + .005)))

# ---------------- 5. kit askisi ----------------
DIS = int((at.AS['boy'] - .4 - 1.2) / at.AS['dis'])                                            # tarakta kac yer var
b = {}
for kt, ps in ao.OLCU['kit'].items():                                                          # panel dar kenari kadar dis kaplar (+4 mm); 10 cm'den kisalar kutuda
    w = sum(math.ceil((q[2] + .4) / at.AS['dis']) for p, q in ps.items() if q[0] >= 10)
    b[kt] = (w, math.ceil(w / DIS))
bak('uc kit kollara sigiyor', sum(q[1] for q in b.values()) <= at.PARCALAR['aski_kol']['adet'] / 2, 'kit: (dis, kol cifti) %s; bir ciftte %d dis' % (b, DIS))
bak('tarak kola oturuyor', not degiyor('aski_kol', I, 'aski_tarak_TPU95A', Tr(0, 0, .002)))
Fk = 1.2 * G * KAT / 2                                                                         # bir ciftte 1,2 kg (dort tekerli Guc kiti)
Mk = Fk * 100
bak('aski kolu, 3 kat', Mk / (10 * 39 ** 2 / 6) < PETG_AKMA / 3, 'kokte %.1f MPa; ust duvar vidasi %.0f N' % (Mk / (10 * 39 ** 2 / 6), Mk / 55))

# ---------------- 6. telefon ----------------
b = []
for w in np.arange(ta.TL['en'][0], ta.TL['en'][1] + .01, .2):
    if degiyor('telefon_alt', I, 'telefon_ust', Tr(0, w - ta.TL['en'][0], 0)):
        b.append(round(float(w), 1))
bak('telefon cenesi %.0f-%.0f mm arasi kayiyor' % (ta.TL['en'][0] * 10, ta.TL['en'][1] * 10), not b, b)
for ad, dd, geri, on in (('telefon_masa', ta.MASA, 6.4, 4.6),):
    al = math.radians(dd['aci'])
    y, zz = dd['p0'][0] + math.cos(al) * 3.6 - math.sin(al) * 1.9, dd['p0'][1] + math.sin(al) * 3.6
    bak('masa ayagi devrilmiyor', -on < y < geri, 'telefonun agirligi one %.0f, arkaya %.0f mm iceride; geriye %.0f derece' % ((y + on) * 10, (geri - y) * 10, math.degrees(math.atan2(geri - y, zz))))
    bak('dil yuvaya giriyor: ' + ad, not degiyor(ad, I, 'telefon_alt', yr.dik(dd)))
bak('dil yuvaya giriyor: telefon_kol', not degiyor('telefon_kol', I, 'telefon_alt', yr.dik(ta.KOL)))
Ft = .25 * G * 5
bak('kirlangic dil, 250 g telefon, 5 g sarsinti', Ft * 45 / (17 * 4 ** 2 / 6) < PETG_KATMAN, '%.1f MPa' % (Ft * 45 / (17 * 4 ** 2 / 6)))

# ---------------- 7. tasima kapaklari ----------------
for ad, f, cam in (('kapak_on_TPU95A', ta.kapak_on, 'cam_glass_front'), ('kapak_arka_TPU95A', ta.kapak_arka, 'cam_glass_rear')):
    ob = csg(f(siki=-.02), ad + '_dar')                                                       # siki gecme payi dusulmus hali: baska yere girmemeli
    b = carp(ob)
    alt = float(yr.noktalar(ob, I)[:, 2].min())
    bak(ad + ' araca oturuyor', not b and alt >= -.001, b or 'siki gecme yan basina %.2f mm; en alcak yeri %.1f mm' % (ta.KP['siki'] * 10, alt * 10))
    bak(ad + ' cami kapatiyor, cama degmiyor', not [x for x in carp(S[ad]) if x.startswith('cam_glass')])
u = yr.noktalar(S['kapak_arka_TPU95A'], I)
fl = P0['body_charge_flap']
ust = u[(u[:, 2] > 10.2) & (u[:, 1] < 24.7)]
bak('arka kapak sarj kapagini kapali tutuyor', float(ust[:, 1].min()) < fl[:, 1].min() + .8, 'kapagin %.0f mm’sinin %.0f mm’sini orter' % ((fl[:, 1].max() - fl[:, 1].min()) * 10, (fl[:, 1].max() - ust[:, 1].min()) * 10))

print('AKSESUAR TESTI: %s' % ('GECTI' if not hata else 'KALDI'))
for x in hata:
    print('HATA:', x)
sys.exit(bool(hata))
