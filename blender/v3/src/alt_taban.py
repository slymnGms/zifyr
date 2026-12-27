# -*- coding: utf-8 -*-
"""
alt_taban.py - 8_AltTaban: govde ile sasi arasindaki zemini kapatan alt paneller, contalar, drenaj, vidalar.

Paneller 2 mm PETG, alt yuzleri sasi plakasinin altiyla ayni duzlemde (z = KIT.ride): duz alt taban. Dis kenar
kabugun alt kenarinin ALTINA biner (1 mm TPU duz conta arada), ic tarafta 4 mm yukselen dil kabugun ic yuzune
yaslanir: yanal sicrama duz derzden iceri yuruyemez (labirent). Ic kenar sasi plakasina / yan korumaya TPU dudakla
dayanir. Salincak, saft, rot ve amortisorun calistigi aks bolmeleri kapatilmaz (islak bolge).

Olculer kabuk ve sasi geometrisinden OKUNUR (out/govde.blend, out/sasi.blend isin sondasi): govde ya da kit
degisince paneller kendiliginden uyar. Iskelet arayuzu (anchors.json -> iskelet) varsa vida noktalari oradan alinir.

Parcalar: alt_panel_burun, alt_panel_orta_L/R, alt_panel_kuyruk, alt_conta (TPU), alt_drenaj, alt_vida.
Hava giris agizlari ve cikis yariklari bu panellerdeki deliklerdir; yerleri olculen cevreden hesaplanir (delikler())
ve anchors.json -> alt_taban.delikler altina yazilir, havalandirma.py oradan okur.
build.py sonunda hata olursa modul bos kalir, derleme durmaz (diger moduller etkilenmesin); test eksik parcayi yakalar.
"""
import math
import bmesh
import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
import ortak as o
import algilayici
import demet
import moduller
import tutucu as tt
from fiziki_olcu import TUTAMAK

o.MATDEF.setdefault('at_panel', dict(color=(0.035, 0.037, 0.042), rough=0.6))
o.MATDEF.setdefault('at_conta', dict(color=(0.80, 0.33, 0.05), rough=0.8))            # TPU 95A (turuncu: cizimde okunur)
o.MATDEF.setdefault('at_delik', dict(color=(0.0, 0.0, 0.0), rough=1.0))

Z0 = o.TUB_Z                 # panel alt yuzu = sasi plakasi alti (1.2)
T = 0.2                      # panel kalinligi
ZT = Z0 + T                  # panel ust yuzu (1.4); kabuk alt kenari FLOOR_Z = 1.5 -> 1 mm conta
BOSLUK = 0.05                # sasi parcalarina yanal montaj boslugu
KULE_R, KULE_D = 0.46, 0.33  # uzun vida kulesi dis / ic yaricap
DIL_H, DIL_T = 0.40, 0.12    # labirent dili: kabuk ic yuzunde yukselir
SALINCAK_PAY = 0.55          # panel kenari - salincak (y yonunde) en az bosluk

# Hava yolu delikleri panellerden OLCULEREK cikar (delikler()); havalandirma.py anchors.json -> alt_taban.delikler okur.
PANJUR = dict(n=4, w=0.34)   # kuyruk paneli cebindeki enine yarik sayisi ve genisligi


# ----------------------------------------------------------------------------
# Geometri sondasi: kabuk ve sasi
# ----------------------------------------------------------------------------
class Sonda:
    def __init__(self):
        self.govde = demet.Engel(['govde'], haric=('cam_', 'win_', 'fin', 'liner'))
        self.liner = demet.Engel(['govde'], haric=('body_', 'cam_', 'win_', 'fin'))
        self.sasi = demet.Engel(['sasi'], haric=('wheel_', 'arm_', 'dogbone_', 'knuckle_', 'upright_', 'tierod_', 'ulink_',
                                                 'shock', 'spring_', 'body_post'))
        # dil, gobek, drenaj sapkasi gibi yukselen ayrintilar icin: hareketsiz butun komsular (kablolar haric)
        self.hepsi = demet.Engel(['govde', 'sasi', 'elektronik', 'iskelet', 'eklentiler', 'isiklar'],
                                 haric=('wheel_', 'arm_', 'dogbone_', 'knuckle_', 'upright_', 'tierod_', 'ulink_', 'shockb_',
                                        'shockr_', 'spring_', 'cam_', 'win_'))

    def bos(self, p, r):
        """p cevresinde r yaricapinda baska parca yok mu?"""
        h = self.hepsi.bvh.find_nearest(Vector(p), r) if self.hepsi.bvh else None
        return h is None or h[0] is None

    def dis_x(self, y, z=None):
        """Kabugun dis yuzu (sol yari, +x): disaridan iceri isin."""
        best = None
        for zz in ((o.FLOOR_Z + 0.02, o.FLOOR_Z + 0.12) if z is None else (z,)):
            h = self.govde.bvh.ray_cast(Vector((30, y, zz)), Vector((-1, 0, 0)), 30)
            if h[0] is not None and h[0].x > 0.5 and (best is None or h[0].x > best):
                best = h[0].x
        return best

    def sasi_x(self, y, pay=0.1):
        """Sasinin (plaka, yan koruma, tampon) +x kenari: panelin ic siniri. y +- pay araliginin en disi alinir
        (basamaklarda panel kosesi sasiye girmesin)."""
        best = 0.0
        for yy in (y - pay, y, y + pay):
            for zz in (Z0 + 0.04, Z0 + 0.12, Z0 + 0.19):
                h = self.sasi.bvh.ray_cast(Vector((10.5, yy, zz)), Vector((-1, 0, 0)), 10.5)
                if h[0] is not None:
                    best = max(best, h[0].x)
        return best

    def burun_dis(self, c, aci):
        """Burun cevresi: c noktasindan aci (derece, +x'ten saat yonunde -y'ye) yonunde kabuk dis yuzu."""
        d = Vector((math.cos(math.radians(aci)), -math.sin(math.radians(aci)), 0))
        far = Vector((c[0], c[1], o.FLOOR_Z + 0.02)) + d * 40
        h = self.govde.bvh.ray_cast(far, -d, 40)
        return None if h[0] is None else Vector((h[0].x, h[0].y))

    def kuyruk_y(self, x):
        """Kuyruk alt kenarinin on (ic) yuzu: panelin arka siniri."""
        h = self.govde.bvh.ray_cast(Vector((x, 18.0, o.FLOOR_Z + 0.03)), Vector((0, 1, 0)), 12)
        return None if h[0] is None else h[0].y


def salincak_y(front):
    """Salincagin y araligi (dunya), paylariyla."""
    s = o.FRONT_AXLE_S if front else o.REAR_AXLE_S
    y = s - o.HL
    return y - 2.7 - SALINCAK_PAY, y + 2.7 + SALINCAK_PAY          # kol govdesi 5.4 cm (sasi.arm)


# ----------------------------------------------------------------------------
# Levha: delikli cokgen prizma
# ----------------------------------------------------------------------------
def _alan(pts):
    return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))


def levha(g, dis, delikler, z0, z1, m):
    """dis: [(x, y)] kapali cokgen; delikler: [[(x, y)]]. Kisitli Delaunay: tessellate_polygon cok delikli panelde bazi deliklerin uzerini kapatiyordu."""
    loops = [dis] + list(delikler)
    kose, kenar = [], []
    for lp in loops:
        b = len(kose)
        kose += [Vector((p[0], p[1])) for p in lp]
        kenar += [(b + i, b + (i + 1) % len(lp)) for i in range(len(lp))]
    vs_, _e, fs_ = delaunay_2d_cdt(kose, kenar, [], 0, 1e-5)[:3]
    flat = [(v.x, v.y) for v in vs_]
    tri = []
    for f in fs_:
        c = (sum(flat[i][0] for i in f) / len(f), sum(flat[i][1] for i in f) / len(f))
        if icinde(c, dis) and not any(icinde(c, d) for d in delikler):
            tri.append(tuple(f) if _alan([flat[i] for i in f]) > 0 else tuple(reversed(f)))
    mi = g.mi(m)
    yeni = []
    for z, flip in ((z0, True), (z1, False)):
        vs = [g.bm.verts.new(g.M @ Vector((x, y, z))) for x, y in flat]
        yeni += vs
        for a, b, c in tri:
            f = g.bm.faces.new((vs[a], vs[c], vs[b]) if flip else (vs[a], vs[b], vs[c]))
            f.material_index = mi
    for lp in loops:
        k = len(lp)
        lo = [g.bm.verts.new(g.M @ Vector((x, y, z0))) for x, y in lp]
        hi = [g.bm.verts.new(g.M @ Vector((x, y, z1))) for x, y in lp]
        for i in range(k):
            f = g.bm.faces.new((lo[i], lo[(i + 1) % k], hi[(i + 1) % k], hi[i]))
            f.material_index = mi
            yeni += lo + hi if i == 0 else []
    bmesh.ops.remove_doubles(g.bm, verts=[v for v in yeni if v.is_valid], dist=1e-4)            # yuzler ve duvarlar tek kapali kati


def daire(x, y, r, n=16):
    return [(x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def dik(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def ayna(pts):
    return [(-x, y) for x, y in reversed(pts)]


def serit(g, yol, w, z0, z1, m, kapali=False):
    """yol boyunca dikdortgen kesitli serit (conta, dil): her parca ayri kutu."""
    n = len(yol)
    for i in range(n if kapali else n - 1):
        a, b = Vector(yol[i]), Vector(yol[(i + 1) % n])
        if (b - a).length < 0.02:
            continue
        g.bar((a.x, a.y, (z0 + z1) / 2), (b.x, b.y, (z0 + z1) / 2), w, z1 - z0, m)


def iceri(yol, d):
    """Acik yolu soluna (cokgen icine; yol saat yonunun tersine dolasiyorsa) d kadar kaydirir."""
    out = []
    n = len(yol)
    for i in range(n):
        a = Vector(yol[max(i - 1, 0)])
        b = Vector(yol[min(i + 1, n - 1)])
        t = (b - a)
        if t.length < 1e-6:
            out.append(tuple(yol[i]))
            continue
        t.normalize()
        out.append((yol[i][0] - t.y * d, yol[i][1] + t.x * d))
    return out


# ----------------------------------------------------------------------------
# Panel cevreleri
# ----------------------------------------------------------------------------
def cevreler(S):
    """Donus: dict ad -> dict(dis=[(x,y)], kabuk=[acik yol: kabugun altina binen kenar], sasi=[acik yol: sasiye dayanan kenar])"""
    A = o.anchors_load().get('govde', {})
    LF, LR = o.LINER['F'], o.LINER['R']
    yF1 = LF['s1'] - o.HL + 0.03            # on davlumbazin arka duvari (bel tarafi)
    yR0 = LR['s0'] - o.HL - 0.03            # arka davlumbazin on duvari
    yR1 = LR['s1'] - o.HL + 0.03
    yF0 = LF['s0'] - o.HL - 0.03
    fa0, fa1 = salincak_y(True)
    ra0, ra1 = salincak_y(False)
    xF = LF['xin'] - 0.25                   # aks bolmesinde panel dis siniri (davlumbaz ic duvari; tam kirmada lastik 8.74)
    xR = LR['xin'] - 0.05
    out = {}

    # ---- orta (bel) paneli, sol ----
    kabuk = []
    y = yF1
    while y < yR0 + 1e-6:
        x = S.dis_x(y)
        if x is not None:
            kabuk.append((x - BOSLUK, y))
        y += 0.5
    kabuk.append((S.dis_x(yR0) - BOSLUK, yR0))
    sasi = []
    y = ra0
    while y > fa1 - 1e-6:
        sasi.append((S.sasi_x(y) + BOSLUK, y))
        y -= 0.1
    sasi.append((S.sasi_x(fa1) + BOSLUK, fa1))
    sasi = _sadelestir(sasi)
    dis = [(xF, fa1), (xF, yF1)] + kabuk + [(xR, yR0), (xR, ra0)] + sasi
    out['orta'] = dict(dis=dis, kabuk=kabuk, sasi=sasi)

    # ---- burun paneli (tek parca) ----
    c = (0.0, yF0 - 0.1)
    yay = []
    for k in range(0, 91, 3):
        p = S.burun_dis(c, k)
        if p is not None and p.y < yF0 + 0.02:
            q = p - (p - Vector(c)).normalized() * BOSLUK
            yay.append((max(q.x, 0.0), q.y))
    yay[-1] = (0.0, yay[-1][1])
    kulak = []                                # davlumbaz ile sasi arasindaki dil: salincagin onune kadar
    y = fa0
    while y > yF0 - 6.0:                       # tamponun onune kadar in (sasi bitene dek)
        x = S.sasi_x(y)
        if x < 0.3:
            break
        kulak.append((x + 2 * BOSLUK, y))
        y -= 0.1
    yb = y - 2 * BOSLUK                            # tamponun onu
    kulak = _sadelestir(kulak) + [(kulak[-1][0], yb)]
    # saat yonunun tersine zincir: merkez-arka -> kulak (salincagin onu) -> davlumbaz onu -> yay -> burun ucu; sonra aynasi
    zincir = [(0.0, yb)] + list(reversed(kulak)) + [(xF, fa0), (xF, yF0), (yay[0][0], yF0)] + yay
    dis = zincir[:-1] + [(0.0, yay[-1][1])] + [(-x, y) for x, y in reversed(zincir[1:-1])]
    out['burun'] = dict(dis=dis, kabuk=[(yay[0][0], yF0)] + yay, sasi=list(reversed(kulak)), yb=yb)

    # ---- kuyruk paneli (tek parca, U) ----
    arka = []
    x = 0.0
    while x < xR + 1e-6:
        yk = S.kuyruk_y(min(x, xR))
        arka.append((x, (yk if yk is not None else yR1) + 0.30 - BOSLUK))
        x += 0.75
    yk = S.kuyruk_y(xR)
    arka.append((xR, (yk if yk is not None else yR1) + 0.30 - BOSLUK))
    ic = []
    y = ra1
    yson = min(p[1] for p in arka) - 0.35
    while y < yson:
        ic.append((S.sasi_x(y) + BOSLUK, y))
        y += 0.1
    ic = _sadelestir(ic)
    # sasi plakasinin bittigi y: ic[-1]'den sonra merkeze don
    ymer = None
    for xx, yy in ic:
        if xx < 0.3:
            ymer = yy
            break
    ic = [p for p in ic if p[0] >= 0.3]
    if ymer is None:
        ymer = ic[-1][1] + 0.1
    zincir = [(0.0, ymer), (ic[-1][0], ymer)] + list(reversed(ic)) + [(xR, ra1)] + list(reversed(arka))
    # zincir: merkez-on -> ic kenar (arkadan one) -> dis-on kose -> arka kenar (distan merkeze)
    dis = zincir + [(-x, y) for x, y in reversed(zincir[1:-1])]
    out['kuyruk'] = dict(dis=dis, kabuk=list(reversed(arka)), sasi=[(ic[-1][0], ymer)] + list(reversed(ic)), ymer=ymer)
    return out


def _sadelestir(pts, eps=0.02):
    """Ayni x'te giden ara noktalari atar (basamakli kenar: yalniz koseler kalir)."""
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        if abs(pts[i][0] - out[-1][0]) > eps or abs(pts[i + 1][0] - pts[i][0]) > eps:
            if abs(pts[i][0] - out[-1][0]) > eps and abs(pts[i][1] - out[-1][1]) > 0.11 and len(out) > 0:
                out.append((out[-1][0], pts[i - 1][1]))        # basamak kosesi
            out.append(pts[i])
    out.append(pts[-1])
    ded = [out[0]]
    for p in out[1:]:
        if abs(p[0] - ded[-1][0]) > 1e-4 or abs(p[1] - ded[-1][1]) > 1e-4:
            ded.append(p)
    return ded


# ----------------------------------------------------------------------------
def delikler(S, C):
    """Panellerdeki hava delikleri, olculen cevreden: dict(giris=[(x0, x1, y0, y1)], cikis=[...])."""
    fa0, fa1 = salincak_y(True)
    ra0, ra1 = salincak_y(False)
    out = dict(giris=[], cikis=[])
    # giris agzi: burun panelinin kulaginda (davlumbaz ile tampon arasi), iskeletin 'burun_sol / burun_sag' bos hacminin altinda
    AI = o.anchors_load().get('iskelet', {}).get('arayuz', {})
    hac = {h['ad']: h for h in AI.get('bos_hacimler', [])}
    yF0 = o.LINER['F']['s0'] - o.HL - 0.03
    x0 = max(S.sasi_x(y) for y in (yF0 + 0.3, 0.5 * (yF0 + fa0), fa0 - 0.3)) + 0.45
    x1 = o.LINER['F']['xin'] - 0.25 - 0.3
    if 'burun_sol' in hac:
        x1 = min(x1, hac['burun_sol']['x'][1])
    y0, y1 = yF0 + 0.3, fa0 - 0.3
    for sg in (1, -1):
        a, b = sorted((sg * x0, sg * x1))
        out['giris'].append((a, b, y0, y1))
    # cikis: kuyruk panelinin iki cebinde enine yariklar + sasi plakasinin arkasindaki seritte tek yarik
    km = C['kuyruk']
    yson = min(p[1] for p in km['kabuk']) - 0.45
    xa = max(S.sasi_x(y) for y in (ra1 + 0.3, 0.5 * (ra1 + km['ymer']), km['ymer'] - 0.15)) + 0.25
    xb = 8.72                                                             # kuyruk ayagi vidasinin kulesinden (x 9.3, r 4.6 mm) once biter
    n, w = PANJUR['n'], PANJUR['w']
    ya, yb = ra1 + 0.35, yson
    if xb - xa > 1.0 and yb - ya > 1.0:
        pitch = (yb - ya - w) / (n - 1)
        for sg in (1, -1):
            a, b = sorted((sg * xa, sg * xb))
            for i in range(n):
                out['cikis'].append((a, b, ya + i * pitch, ya + i * pitch + w))
    if yson - km['ymer'] > 0.75:
        for sg in (1, -1):
            a, b = sorted((sg * 0.4, sg * (xa - 0.45)))
            out['cikis'].append((a, b, km['ymer'] + 0.2, km['ymer'] + 0.2 + w))
    return out


def icinde(pt, poly):
    x, y = pt
    c = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (x1 - x0) * (y - y0) / (y1 - y0):
            c = not c
    return c


def _build(coll):
    S = Sonda()
    C = cevreler(S)
    AI = o.anchors_load().get('iskelet', {}).get('arayuz', {})
    D = delikler(S, C)
    A = dict(z_alt=Z0, kalinlik_mm=T * 10, paneller={}, drenaj=[], vida=[], delikler=D)
    conta = o.G("alt_conta", coll)
    dren = o.G("alt_drenaj", coll)
    moduller.sifirla()

    def agizda(x, y, w):
        """Zemin algilayicisinin bakis agzinin ustunde mi: panel orada delinir (yol_payi PENCERE), dil havada kalirdi."""
        for ad in algilayici.ZEMIN if moduller.OPSIYON['dusme'] else ():
            k = algilayici.pencere(ad)
            n = len(k) // 2
            a = []
            for (x0, s0, z0_), (x1, s1, z1_) in zip(k[:n], k[n:]):
                u = (Z0 - z0_) / (z1_ - z0_)
                a.append((x0 + (x1 - x0) * u, s0 + (s1 - s0) * u - o.HL))
            cx, cy = sum(p[0] for p in a) / n, sum(p[1] for p in a) / n
            if math.hypot(x - cx, y - cy) < max(math.hypot(p[0] - cx, p[1] - cy) for p in a) + w / 2 + .05:
                return True
        return False

    def serbest_serit(g, yol, w, z0, z1, m):
        """serit(), ama komsu parcaya (govde dikis flansi, braket, ayak) degen parcalari atlar: dil oralarda kesilir."""
        dens = []
        for a, b in zip(yol, yol[1:]):
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            k = max(1, int(L / 0.25))
            dens += [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(k)]
        dens.append(yol[-1])
        ok = [all(S.bos((x, y, z), w / 2 + 0.07) for z in (z0 + 0.1, z1 - 0.02)) and not agizda(x, y, w) for x, y in dens]
        run, atlanan = [], 0
        for p, f in zip(dens, ok):
            if f:
                run.append(p)
            else:
                atlanan += 1
                if len(run) > 1:
                    serit(g, run, w, z0, z1, m)
                run = []
        if len(run) > 1:
            serit(g, run, w, z0, z1, m)
        return atlanan / max(1, len(dens))

    def panel(name, dis, kabuk, sasi, delik, vidalar, drenler, pay=0.42):
        """vidalar: [(x, y, z_ust)] - z_ust: gobegin dayandigi iskelet yuzu; drenler: aday listesi (bos olanlar acilir)"""
        g = o.G(name, coll)
        if _alan(dis) < 0:
            dis = list(reversed(dis))
        holes = [dik(*d) for d in delik if all(icinde(p, dis) for p in dik(*d))]
        atlanan = len(delik) - len(holes)
        drn = []
        for x, y in drenler:                       # sapkasi baska parcaya degmeyen ve panelin icinde kalan adaylar
            kose = [(x + dx, y + dy) for dx in (-.65, .65) for dy in (-.65, .65)]
            if all(icinde(q, dis) for q in kose) and all(S.bos((qx, qy, ZT + 0.2), 0.2) for qx, qy in kose + [(x, y)]):
                drn.append((x, y))
        dl = [[(x + .2 * math.cos(a), y + .2 * math.sin(a)) for a in [2 * math.pi * k / 10 for k in range(10)]] for x, y in drn]
        vid_ = []
        for x, y, zu, kad in vidalar:               # zu: karsi parcanin (insertin) alt yuzu
            if not all(icinde((x + dx, y + dy), dis) for dx, dy in ((pay, 0), (-pay, 0), (0, pay), (0, -pay))):
                print("ALT TABAN: %s vida yeri panelin disinda (x %.2f s %.2f), atlandi" % (name, x, y + o.HL))
                continue
            r = S.hepsi.bvh.ray_cast(Vector((x, y, ZT + 0.05)), Vector((0, 0, 1)), 6.0)
            zg = r[0].z if r[0] is not None else 99.0
            for k in range(12):                     # gobegin ust yuzu (D9.2) boyunca en alcak nokta: egik / basamakli karsi yuze gomulmesin
                q = S.hepsi.bvh.ray_cast(Vector((x + KULE_R * math.cos(k * .5236), y + KULE_R * math.sin(k * .5236), ZT + 0.05)), Vector((0, 0, 1)), 6.0)
                if q[0] is not None:
                    zg = min(zg, q[0].z)
            ust = S.hepsi.sonda((x, y, ZT + .05), (0, 0, 1), 6.0)[1]
            if zg < zu - .06 and ust != kad:
                print("ALT TABAN: %s vida yolunda parca var (x %.2f s %.2f z %.2f %s), atlandi" % (name, x, y + o.HL, zg, ust))
                continue
            vid_.append((x, y, min(zu, zg) - 0.005, kad))
        kl = [daire(x, y, KULE_D) for x, y, zu, _k in vid_ if zu - ZT >= .5]
        levha(g, dis, holes + dl + kl, Z0, ZT, 'at_panel')
        kesik = 0.0
        for yol in kabuk:
            # labirent dili: kabuk dis yuzunden 0.47 cm iceride (kabuk 3 mm + bosluk), panelden 4 mm yukari
            kesik = max(kesik, serbest_serit(g, _ice(yol, dis, o.SKIN + 0.12 + BOSLUK), DIL_T, ZT, ZT + DIL_H, 'at_panel'))
            serit(conta, _ice(yol, dis, 0.17), 0.26, ZT + 0.002, o.FLOOR_Z - 0.005, 'at_conta')        # kabuk alt kenari altinda duz TPU conta
        for yol in sasi:
            serit(conta, _ice(yol, dis, 0.02), 0.14, ZT + 0.002, ZT + 0.07, 'at_conta')               # sasi kenarina dayanan TPU dudak: panelin ustune yapisik
        nv = 0
        for x, y, zu, kad in vid_:
            h = zu - ZT
            if h < 0.5:                             # kisa gobek: basi panelin alt yuzunde havsa
                g.cyl((x, y, ZT + h / 2), 0.34, h, 'at_panel', seg=14)
                tt.bagla(coll, 'v_alt_%d' % (len(A['vida']) + 1), name, kad, Vector((x, y, zu)), Vector((0, 0, 1)), 'M3x%d' % (6 if h < 0.2 else 8), 'arac', t=h + T, havsa=True, mat='chip',
                         neden='alt yuzde, yerden gorunmez; mat siyah havsa basli')
            else:                                   # uzun gobek: ici D6.6 bos kule, vida basi tepedeki 3 mm tabanin altina oturur (M3x8; tornavida kulenin icinden)
                levha(g, daire(x, y, KULE_R), [daire(x, y, KULE_D)], ZT - 0.01, zu, 'at_panel')
                g.cyl((x, y, zu - 0.15), KULE_D + .03, 0.3, 'at_panel', seg=16)
                tt.bagla(coll, 'v_alt_%d' % (len(A['vida']) + 1), name, kad, Vector((x, y, zu)), Vector((0, 0, 1)), 'M3x8', 'arac', t=.3, mat='chip',
                         neden='alt yuzden, kulenin icinden')
            A['vida'].append([round(x, 2), round(y, 2), round(ZT + h, 2)])
            nv += 1
        for x, y in drn:
            # labirent sapka: deligin ustunde 12 x 12 mm tabla, uc ayak; su asagi akar, sicrama dogrudan giremez
            dren.box((x, y, ZT + 0.33), (1.2, 1.2, 0.08), 'at_panel')
            for dx, dy in ((-.5, -.5), (.5, -.5), (0, .5)):
                dren.box((x + dx, y + dy, ZT + 0.145), (.16, .16, .29), 'at_panel')
            dren.cyl((x, y, Z0 + T / 2), 0.2, T + 0.004, 'at_delik', seg=10)
            A['drenaj'].append([round(x, 2), round(y, 2)])
        o.disari(g.done(), 1000)                                                # aracin alt yuzu
        alan = _alan(dis) - sum((d[1] - d[0]) * (d[3] - d[2]) for d in delik[:len(holes)])
        A['paneller'][name] = dict(alan_cm2=round(alan, 1), hava_deligi=len(holes), atlanan_delik=atlanan, vida=nv, drenaj=len(drn),
                                   dil_kesik_orani=round(kesik, 2), kutle_g=round(alan * T * 1.27, 1))

    esik = {'L': [], 'R': []}
    for b in AI.get('alt_taban_baglanti', []):
        if b['ad'].startswith('esik_') and int(b['ad'][-1]) % 2 == 0:               # temizlik icin az vida: 5 insertten 1, 3, 5; 2 ve 4 kaldirma tutamaginin. (aralik 72 / 66 mm)
            esik[b['ad'][5]].append((b['p'][0], b['p'][1] - o.HL, b['p'][2], 'frame_hoops'))
    SK_ = o.anchors_load().get('sasi', {}).get('alt_kulak', [])                       # sasiden gelen insertli kulaklar (yan koruma, on tampon)

    def sasi_kulak(ad):
        return [(k['p'][0], k['p'][1] - o.HL, k['p'][2], k['karsi']) for k in SK_ if k['panel'] == ad]
    # --- orta paneller ---
    om = C['orta']
    ys = [p[1] for p in om['kabuk']]
    xk = lambda y: min(om['kabuk'], key=lambda p: abs(p[1] - y))[0]
    xi = lambda y: min(om['sasi'], key=lambda p: abs(p[1] - y))[0]
    yA, yB = ys[0], ys[-1]
    for sg, sd in ((1, 'L'), (-1, 'R')):
        def tf(pts):
            return pts if sg > 0 else [(-x, y) for x, y in pts]
        vid = esik[sd] + sasi_kulak('orta_' + sd)[::2]                                      # dis kenar: esik kirisi; ic kenar: sasi yan korumasi
        drn = [(sg * (xi(y) + .90), y) for y in (yA + 2.5, yA + 4.0, yB - 4.0, yB - 2.5)]
        q_ = TUTAMAK['pay']                                                                  # tutamak ceplerinin agizlari
        agiz = [(*sorted((sg * (TUTAMAK['x'][0] - q_), sg * (TUTAMAK['x'][1] + q_))), a - q_ - o.HL, b + q_ - o.HL) for a, b in TUTAMAK['s']]
        panel("alt_panel_orta_" + sd, tf(om['dis']), [tf(om['kabuk'])], [tf(om['sasi'])], agiz, vid, drn)
    # --- burun ---
    bm_ = C['burun']
    yb = bm_['yb']
    kab = bm_['kabuk']
    ytip = min(p[1] for p in kab)
    def tasiyici_alti(x, y):                    # on tasiyicinin alt yuzu: vida plastige dis acar
        d_, ad_, hp = S.hepsi.sonda((x, y, ZT + .05), (0, 0, 1), 6.0)
        return [(x, y, hp.z, ad_)] if hp is not None and ad_ == 'carrier_front' else []
    vid = sasi_kulak('burun') + tasiyici_alti(3.6, yb - 0.6) + tasiyici_alti(-3.6, yb - 0.6)
    drn = [(sx * x, y) for sx in (1, -1) for x, y in ((3.4, ytip + 1.2), (1.3, yb - 0.85), (4.6, yb - 0.85), (9.6, kab[0][1] - 0.9))]
    kab_tam = [(-x, y) for x, y in reversed(kab)][:-1] + kab
    panel("alt_panel_burun", bm_['dis'], [kab_tam], [bm_['sasi'], [(-x, y) for x, y in bm_['sasi']]], D['giris'], vid, drn)
    # --- kuyruk ---
    km = C['kuyruk']
    kab = km['kabuk']
    kab_tam = kab + [(-x, y) for x, y in reversed(kab)][1:]
    xr = max(p[0] for p in kab)
    y0 = min(p[1] for p in km['dis'])
    y1 = min(p[1] for p in kab)
    vid = [(b['p'][0], b['p'][1] - o.HL, b['p'][2], 'frame_nodes_K') for b in AI.get('alt_taban_baglanti', []) if b['ad'].startswith('kuyruk_')]
    panel("alt_panel_kuyruk", km['dis'], [kab_tam], [km['sasi'], [(-x, y) for x, y in km['sasi']]], D['cikis'], vid, [], pay=0.2)
    for g in (conta, dren):
        o.disari(g.done(), 1000)                                                    # alt yuzun derzinde / deliklerinde

    # ---- acik bolgeler (bilgi + test icin): salincak y araliklari, direksiyon ic kose ----
    fa0, fa1 = salincak_y(True)
    ra0, ra1 = salincak_y(False)
    A['acik_bolge'] = dict(on_salincak_y=[round(fa0, 2), round(fa1, 2)], arka_salincak_y=[round(ra0, 2), round(ra1, 2)],
                           on_x_sinir=round(o.LINER['F']['xin'] - 0.25, 2), arka_x_sinir=round(o.LINER['R']['xin'] - 0.05, 2),
                           aciklama="aks bolmeleri: salincak, saft, rot ve amortisor burada calisir; panel yok (islak bolge)")
    A['iskelet_arayuzu'] = bool(AI)
    A['toplam_alan_cm2'] = round(sum(p['alan_cm2'] for p in A['paneller'].values()), 1)
    A['toplam_kutle_g'] = round(sum(p['kutle_g'] for p in A['paneller'].values()), 1)
    A['baglanti'] = moduller.kayit()
    o.anchors_save('alt_taban', A)
    print("ALT TABAN: %d panel, %.0f cm2, ~%.0f g PETG, %d vida, %d drenaj, giris agzi %d, cikis yarigi %d; iskelet arayuzu %s" % (
        len(A['paneller']), A['toplam_alan_cm2'], A['toplam_kutle_g'], len(A['vida']), len(A['drenaj']), len(D['giris']), len(D['cikis']),
        "var" if AI else "yok"))
    for k, v in A['paneller'].items():
        print("   %-18s %s" % (k, v))


def _ice(yol, dis, d):
    """yol'u panelin icine dogru d kadar kaydirir (orta noktasi cokgenin icinde kalan taraf)."""
    a = iceri(yol, d)
    b = iceri(yol, -d)
    ka = sum(1 for p in a if icinde(p, dis))
    kb = sum(1 for p in b if icinde(p, dis))
    return a if ka >= kb else b


def build(coll):
    try:
        _build(coll)
    except Exception:
        import traceback
        traceback.print_exc()
        print("ALT TABAN: HATA - modul bos birakildi (tools/alt_taban_test.py eksik parcalari bildirir)")
