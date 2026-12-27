# -*- coding: utf-8 -*-
"""etiket.py - basili parca ve kablo etiketleri (zifyr/etiketler.md) gercek boyda modele yapistirilir.

Doku: baski sayfasinin kendisi (etiket_doku.py). Yer: belgede kural var, parca parca yer yok; bu yuzden olculerek secilir:
duz ya da az bukulen yuzey, delik ve bilesen yok, ustunde en az .8 mm bosluk, kare kod mumkun olan en az sokumle gorunur.
Birimler model cm; etiket olculeri mm.
"""
import json
import math
import os
import re
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from .malzeme import DOKU

YER = os.path.join(DOKU, 'etiket')
KOK = os.path.dirname(DOKU)
MONTAJ = os.path.join(os.path.dirname(os.path.dirname(KOK)), 'assets', 'montaj.json')
KALIN = .015                                 # kagit + seffaf bant .15 mm
KAPAK = ['M-KAPUT', 'K-hood_nose', 'K-deck', 'K-airbrake', 'K-service_R', 'K-charge_flap']
DUZEY = ['kapaklar açık', 'gövde panelleri sökük', 'modül çıkarılmış']
# modulun ana parcasi etikete dar ya da yuvarlaksa bakilacak oteki parcalari
EK = {'M-ISKELET': ['frame_nodes', 'frame_hoops', 'kanal_govde', 'frame_nose_cradle'], 'PIL': ['pil_kilif', 'battery_tray'], 'M-SASI': ['side_guards', 'guc_braket'], 'M-HAVA': ['kopru_kanali', 'filtre_kaseti', 'on_perde'],
      'M-KANAT_L': ['fin_L', 'fincore_L'], 'M-KANAT_R': ['fin_R', 'fincore_R'], 'M-KAPUT': ['carrier_hood'], 'ALT-TABAN': ['alt_panel_orta_R', 'alt_panel_burun', 'alt_panel_kuyruk']}
# kartin kendisine sigmayan etiket en yakin tasiyiciya
KOMSU = {'GUC': ['guc_braket', 'deck_plate'], 'ANA': ['deck_plate'], 'PI': ['deck_plate'], 'PI_SERIT': ['deck_plate'], 'PI_5V': ['deck_plate'], 'GPS': ['deck_plate', 'kopru_kanali'], 'ESC': ['guc_braket', 'side_guards', 'chassis_plate'],
         'ZONE_F': ['carrier_front', 'frame_nose_cradle'], 'KAM_ON': ['kam_braket_on', 'carrier_front'], 'BURUN': ['nose_panel', 'frame_nose_cradle', 'carrier_front'], 'ZONE_R': ['carrier_rear'], 'KAM_ARKA': ['kam_braket_arka', 'carrier_rear'],
         'PORT': ['carrier_rear', 'frame_kulak_arka'], 'YAN_L': ['carrier_side_L', 'deck_plate'], 'YAN_R': ['carrier_side_R', 'deck_plate']}
RAPOR = os.path.join(KOK, 'out', 'etiket_yer.json')
BASKILI = {'pil_kilif': 'mat_label_kap_kirmizi'}  # yuzeyi yazili parca: bu malzemenin s araligina etiket konmaz (yazi kapanmasin)
SICAK = re.compile(r'^(pi5|esc|motor_\w+)$')    # sogutucusu olan: etiket ustune sarkmasin
YER_AZ = ['F_E5', 'K_USB', 'X4L', 'R_P2', 'R_P1', 'M_A', 'M_C', 'M_B']    # duz yeri az olan kablo once, bu sirayla: K_USB sogutucunun disinda; X4L, R_P2, R_P1 dolu arka sol kosede; uc motor teli yan yana
ACI_B = {'M_A': 305, 'M_B': 295, 'M_C': 10}   # b ucunda yapragin acisi: uc tel yan yana, tek tek secilince biri otekini kapatir; ucunun birden okundugu duzen birlikte tarandi
ORTUK = ['E19']
KARANLIK = ['J_ESC', 'J_HALL', 'J_BAL']               # en ucuz yeri derinde, cizimde okunmadi: gorus payi dusuk yer burada ek bedel oder
KOD_B = ['R_P1', 'M_A', 'M_B', 'M_C']                              # duz yeri b ucunda (kablolar.py duz_b): iki uctan ucuz olan secilir
FISLER = re.compile(r'^fis_')
EGIM = {0: 0, 15: 6, 30: 20, 45: 60}          # telefonun egik tutulmasinin bedeli
HAT = {}                                     # kod -> kablo hatti; kablo.kablo doldurur: {'F': [...], 'r':, 'cift': iki telse [(orta, yarim aralik)], 'bot': (a, b), 'ob': (a, b)}


def _govde(obs):
    """Nesneleri tek gecici agda birlestirip isin agaci kurar."""
    V, T, n = [], [], 0
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in obs:
        me = ob.evaluated_get(dg).data if ob.modifiers else ob.data
        me.calc_loop_triangles()
        nv, nt = len(me.vertices), len(me.loop_triangles)
        if not nt:
            continue
        v, t = np.empty(nv * 3, np.float32), np.empty(nt * 3, np.int32)
        me.vertices.foreach_get('co', v)
        me.loop_triangles.foreach_get('vertices', t)
        M = np.array(ob.matrix_world)
        V.append(v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
        T.append((t + n) if ob.matrix_world.determinant() > 0 else (t.reshape(-1, 3)[:, ::-1].ravel() + n))
        n += nv
    v, t = np.concatenate(V).astype(np.float32), np.concatenate(T).astype(np.int32)
    me = bpy.data.meshes.new('_gecici')
    me.vertices.add(len(v))
    me.vertices.foreach_set('co', v.ravel())
    me.loops.add(len(t))
    me.loops.foreach_set('vertex_index', t)
    me.polygons.add(len(t) // 3)
    me.polygons.foreach_set('loop_start', np.arange(0, len(t), 3, dtype=np.int32))
    me.update(calc_edges=True)
    ob = bpy.data.objects.new('_gecici', me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    b = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return b, v, t.reshape(-1, 3)


def _yonler(v, t):
    """Yuzeyin alan agirlikli baslica normalleri."""
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    n = np.cross(b - a, c - a) / 2
    A = np.linalg.norm(n, axis=1)
    k = A > 1e-9
    n, A = n[k] / A[k, None], A[k]
    out = []
    bos = np.ones(len(A), bool)
    for _ in range(14):
        if A[bos].sum() < 5:
            break
        i = np.flatnonzero(bos)[np.argmax(A[bos])]
        for _t in range(3):
            y = (n @ (n[i] if _t == 0 else q)) > .94
            q = (n[y] * A[y, None]).sum(0)
            q /= np.linalg.norm(q)
        if A[y].sum() > 6:
            out.append(Vector(q))
        bos &= ~y
        bos[i] = False
    return out


def _cerceve(n):
    """n'e bakanin gordugu sag (u) ve yukari (v)."""
    yuk = Vector((0, 1, 0)) if abs(n.z) > .7 else Vector((0, 0, 1))
    v = (yuk - n * yuk.dot(n)).normalized()
    return v.cross(n).normalized(), v


def _kare(c, u, v, k, n=5):
    """Kare kodun merkezi ve n x n noktasi (ince kablo ve klips arada kalmasin)."""
    a = [2 * i / (n - 1) - 1 for i in range(n)]
    return [c] + sorted((c + u * x * k + v * y * k for x in a for y in a if x or y), key=lambda q: -(q - c).length)


BAKIS = [(0, 0)] + [(e, a * 45) for e in (15, 30, 45) for a in range(8)]


def _keser(A, B, D):
    """A[i]->B[i] dogru parcalarindan biri D dikdortgenlerinden birini keser mi. D: (merkez, sag, yukari, yarim en, yarim boy)."""
    if not len(D):
        return False
    A, B = np.array(A), np.array(B)
    c, u, v = (np.array([q[k] for q in D]) for k in range(3))
    w, h = np.array([q[3] for q in D]), np.array([q[4] for q in D])
    n = np.cross(u, v)
    a, b = ((A[:, None] - c) * n).sum(2), ((B[:, None] - c) * n).sum(2)
    t = a / np.where(np.abs(a - b) < 1e-9, 1e-9, a - b)
    P = A[:, None] + (B - A)[:, None] * t[..., None] - c
    return bool(((a * b < 0) & (t > .003) & (np.abs((P * u).sum(2)) < w) & (np.abs((P * v).sum(2)) < h)).any())


def _bakis(p, n, u, v, bvh, mesafe=20.0, D=()):
    """Kosesinden kosesine kare kodu (p: 5 nokta) goren en dik telefon yeri -> (egim, konum) ya da None."""
    c = p[0]
    for e, a in BAKIS:
        e_, a_ = math.radians(e), math.radians(a)
        d = (n * math.cos(e_) + (u * math.cos(a_) + v * math.sin(a_)) * math.sin(e_)).normalized()
        g = c + d * mesafe
        if all(bvh.ray_cast(q + (g - q).normalized() * .03, (g - q).normalized(), mesafe - 1)[0] is None for q in p) and not _keser([q + n * .03 for q in p], [g] * len(p), D):
            return e, g
    return None


def _pay(c, n, u, v, bvh, D):
    """Kodun onundeki 45 derecelik koninin acik kismi (0-1)."""
    Y = [(n * math.cos(e) + (u * math.cos(a) + v * math.sin(a)) * math.sin(e)).normalized() for e, a in ((math.radians(e), math.radians(a)) for e, a in BAKIS)]
    return sum(bvh.ray_cast(c + y * .03, y, 19.0)[0] is None and not _keser([c + n * .03], [c + y * 20], D) for y in Y) / len(Y)


class Yerlesim:
    def __init__(self, yaz=print):
        self.yaz = yaz
        bpy.context.view_layer.update()
        m = json.load(open(MONTAJ, encoding='utf-8'))
        self.modul = {}
        for ad, x in m['moduller'].items():
            for d in x['dugum']:
                self.modul[d] = ad
        self.taban = {ad: x['taban'] for ad, x in m['moduller'].items()}
        self.obs = [o for o in bpy.data.objects if o.type == 'MESH' and o.name != 'ground' and not o.name.startswith(('LED_', 'etk_')) and len(o.data.polygons)]
        govde = {ad for ad in self.taban if ad.startswith(('P-', 'M-KANAT')) or ad == 'ALT-TABAN'}
        self.hepsi = _govde(self.obs)[0]
        self.b0 = _govde([o for o in self.obs if self.modul.get(o.name) not in KAPAK])[0]
        self.b1 = _govde([o for o in self.obs if self.modul.get(o.name) not in set(KAPAK) | govde])[0]
        self.kabuk = _govde([o for o in self.obs if o.name.startswith('body_')])[0]
        self.b2, self.harita, self.dolu = {}, {}, {}
        self.nokta = []                      # yapistirilmis etiketlerin ornek noktalari
        self.D, self.gor = [], []            # yapismis etiket dikdortgenleri; (kod, sokum duzeyi, modul, kod noktalari, goz, kendi D sirasi)
        self.Dm = []                         # D'nin modulleri: modul cikarilinca yalniz kendi etiketleri kalir
        self.rapor = []

    def kapali(self):
        """Onune baska etiket gelen kodlar (yerlesim bittikten sonra)."""
        return [q[0] for q in self.gor if _keser(q[3], [q[4]] * len(q[3]), [d for i, (d, m) in enumerate(zip(self.D, self.Dm)) if i != q[5] and (q[1] < 2 or m == q[2])])]

    def baska_bakis(self, q, ek=()):
        """Duz etiketin (gor kaydi q) takili butun etiketler ve `ek` dikdortgenleri varken gorundugu durum ya da None."""
        r = next((r for r in self.rapor if r['kod'] == q[0] and r.get('goz') and r.get('normal')), None)
        if r is None:                        # kablo etiketi: yeri ve bakisi birlikte secilir
            return False
        n, v = Vector(r['normal']).normalized(), Vector(r['yukari']).normalized()
        D, Dm = self.D, self.Dm
        self.D, self.Dm = [x for j, x in enumerate(D) if j != q[5]] + list(ek), [x for j, x in enumerate(Dm) if j != q[5]] + [q[2]] * len(ek)
        g = self.gorunum(q[3], n, v.cross(n), v, q[2])
        self.D, self.Dm = D, Dm
        return g and (g, r)

    def yeniden_bak(self):
        """Telefon yeri etiket yapisirken secilir; sonradan onu kapanan duz etikete yeni yer bakilir (gerekirse bir sokum duzeyi ileri)."""
        for ad in self.kapali():
            i = next(i for i, q in enumerate(self.gor) if q[0] == ad)
            x = self.baska_bakis(self.gor[i])
            if x:
                g, r = x
                self.gor[i] = self.gor[i][:1] + (g[0],) + self.gor[i][2:4] + (g[2],) + self.gor[i][5:]
                r.update(gorunum=DUZEY[g[0]], duzey=g[0], egim=g[1], goz=[round(q, 3) for q in g[2]])

    def sokuk(self, mod):
        if mod not in self.b2:
            self.b2[mod] = _govde([o for o in self.obs if self.modul.get(o.name) == mod])[0]
        return self.b2[mod]

    def gorunum(self, p, n, u, v, mod, acik=False):
        """En az sokumle gorundugu durum: (duzey, egim, telefon yeri). acik: her duzeyi tart, (bedel, duzey, egim, yer, gorus payi); derinde ve karanlikta kalan yer pahalidir."""
        en = None
        for d in (0, 1, 2):
            if d < 2 and mod in KAPAK or d == 0 and mod and (mod.startswith(('P-', 'M-KANAT')) or mod == 'ALT-TABAN'):
                continue                     # sokulen kapagin / panelin ic yuzu yalniz elde gorunur
            if d == 1 and mod and (mod.startswith(('P-', 'M-KANAT')) or mod == 'ALT-TABAN'):
                continue
            if en and d * 70 >= en[0]:
                break
            b, D = (self.b0, self.b1)[d] if d < 2 else self.sokuk(mod), self.D if d < 2 else [q for q, m in zip(self.D, self.Dm) if m == mod]
            g = _bakis(p, n, u, v, b, D=D)
            if g and not acik:
                return d, g[0], g[1]
            if g:
                pay = _pay(p[0], n, u, v, b, D)
                bedel = d * 70 + EGIM[g[0]] + (1 - pay) * 40
                if en is None or bedel < en[0]:
                    en = (bedel, d, g[0], g[1], pay)
        return en

    # ------------------------------------------------------------ duz etiket
    def yuzey(self, T, ic):
        """T'nin her baslica yonu icin 1 mm izgara: (n, u, v, koken, H, iyi)."""
        if (T.name, ic) in self.harita:
            return self.harita[T.name, ic]
        b, v_, t_ = _govde([T])
        out = []
        c = Vector(v_.mean(0))
        for n in _yonler(v_, t_):
            if ic and n.dot(Vector((0, c.y * .55, 5.5)) - c) < .15 * (Vector((0, c.y * .55, 5.5)) - c).length:
                continue                     # govde parcasinda yalniz ic yuz
            u, v = _cerceve(n)
            P = v_ @ np.array([u, v, n]).T
            a, z = P.min(0), P.max(0)
            nx, ny = int((z[0] - a[0]) / .1) + 1, int((z[1] - a[1]) / .1) + 1
            H, iyi = np.full((ny, nx), np.nan), np.zeros((ny, nx), bool)
            ust = z[2] + .5
            for j in range(ny):
                for i in range(nx):
                    o = u * (a[0] + (i + .5) * .1) + v * (a[1] + (j + .5) * .1) + n * ust
                    h = b.ray_cast(o, -n)
                    if h[0] is None or abs(h[1].dot(n)) < .8:
                        continue
                    H[j, i] = ust - h[3]
                    g = self.hepsi.ray_cast(h[0] + n * .012, n, 12)
                    iyi[j, i] = g[0] is None or (g[3] > .08 and g[1].dot(n) < 0)
                    if not ic and iyi[j, i] and b.ray_cast(h[0] + n * .02, n, 7)[0] is not None:
                        iyi[j, i] = False         # parcanin kendi ic yuzu (hava kanali, kutu ici): etiket akisi bozar, gorunmez
            # komsu hucreye basamak: delik, kenar, bilesen
            for ek in (0, 1):
                f = np.abs(np.diff(H, axis=ek)) < .045
                s = [slice(None)] * 2
                s[ek] = slice(0, -1)
                iyi[tuple(s)] &= f
                s[ek] = slice(1, None)
                iyi[tuple(s)] &= f
            out.append((n, u, v, a, H, iyi))
        self.harita[T.name, ic] = out
        return out

    def ara(self, e, hedefler, merkez, tol=.03):
        """En ucuz yer: (maliyet, ...)."""
        W, B = e['w'], e['h']
        aday, taban = [], {}
        for sira, ad in enumerate(hedefler):
            T = bpy.data.objects.get(ad)
            if T is None:
                continue
            yazi = [(T.matrix_world @ T.data.vertices[k].co).y for p in T.data.polygons for k in p.vertices
                    if ad in BASKILI and T.data.materials[p.material_index].name.startswith(BASKILI[ad])]
            ic = ad.startswith(('body_', 'fin'))      # govde parcasinda etiket iceride kalir
            for yi, (n, u, v, a, H, iyi) in enumerate(self.yuzey(T, ic)):
                for don in range(4):
                    w, h = (W, B) if don % 2 == 0 else (B, W)
                    cw, ch = int(math.ceil(w)) + 1, int(math.ceil(h)) + 1
                    ny, nx = H.shape
                    if cw > nx or ch > ny:
                        continue
                    S = np.zeros((ny + 1, nx + 1), int)
                    S[1:, 1:] = np.cumsum(np.cumsum(iyi & ~self.dolu.get((ad, yi, ic), np.zeros_like(iyi)), 0), 1)
                    tam = S[ch:, cw:] - S[:-ch, cw:] - S[ch:, :-cw] + S[:-ch, :-cw] == cw * ch
                    sik = tam.sum() < 1500    # dar yerde her hucre denenir
                    for j, i in zip(*np.nonzero(tam)):
                        if not sik and (i % 2 or j % 2):
                            continue
                        q = H[j:j + ch:2, i:i + cw:2]
                        if tol > .1:              # egik oturan duz yuzey: duzlemi cikar, kalan gercek bukulme
                            if q.shape not in taban:
                                yy, xx = np.indices(q.shape)
                                A = np.stack([xx.ravel(), yy.ravel(), np.ones(q.size)], 1)
                                taban[q.shape] = (A, np.linalg.pinv(A))
                            A, Ai = taban[q.shape]
                            q = q - (A @ (Ai @ q.ravel())).reshape(q.shape) + q.mean()
                        f = q.max() - q.min()
                        if f > tol:
                            continue
                        c = u * (a[0] + (i + cw / 2) * .1) + v * (a[1] + (j + ch / 2) * .1) + n * float(q.mean())
                        yari = (abs(u.y) * cw + abs(v.y) * ch) * .05
                        if yazi and min(yazi) - yari < c.y < max(yazi) + yari:
                            continue
                        m = (c - merkez).length * 10
                        aday.append((m * .6 + f * 100 + {0: 0, 1: 4, 3: 6, 2: 12}[don] + sira * 12, T, yi, don, n, u, v, c, j, i, ch, cw, f, ic))
        aday.sort(key=lambda x: x[0])
        en, bak = None, 0
        son = None
        for x in aday:
            if en and x[0] > en[0] or bak > 160:
                break
            if son is not None and any(x[1] is s[1] and x[2] == s[2] and x[3] == s[3] and (x[7] - s[7]).length < .45 for s in son):
                continue
            son = (son or []) + [x]
            bak += 1
            _m, T, yi, don, n, u, v, c = x[:8]
            ic_ = x[13]
            sag, yuk = self.yon(u, v, don)
            if any(abs((c - q[0]).dot(n)) < .3 and _ust(c, sag, yuk, W * .05, B * .05, q) for q in self.D):
                continue
            q = self.harita[T.name, ic_][yi][4][x[8]:x[8] + x[10], x[9]:x[9] + x[11]]
            if _deler(self.hepsi, c, sag, yuk, W * .05, B * .05, (.05 + float(np.nanmax(q)) - c.dot(n),)):
                continue                      # izgara arasinda kalan ince ayak
            k = 1.32 / 2                      # kare kodun kendisi 33 x .4 mm
            m0 = c + sag * _kayma(e) * .1
            ps = _kare(m0, sag, yuk, k * 1.05, 11)      # 1,4 mm aralik: ustunden gecen ince cita da yakalanir
            g = self.gorunum(ps, n, sag, yuk, self.modul.get(T.name))
            if g is None:
                continue
            mal = x[0] + g[0] * 60 + g[1] * .6
            if e['kod'] in ORTUK:             # yazili yari da baska parcanin altinda kalmasin
                b_ = (self.b0, self.b1)[g[0]] if g[0] < 2 else self.sokuk(self.modul.get(T.name))
                P_ = [c + sag * W * .05 * i + yuk * B * .05 * j + n * .03 for i in (-.9, -.6, -.3, 0, .3, .6, .9) for j in (-.8, 0, .8)]
                mal += 150 * sum(b_.ray_cast(p, n, 19.0)[0] is not None for p in P_) / len(P_)
            if not ic_ and _bakis([m0 + n * .02], n, sag, yuk, self.hepsi, 60.0):
                mal += 150                    # kapali aracta disaridan gorunuyor (alt yuz): surtunur, disari etiket istenmiyor
            if en is None or mal < en[0]:
                en = (mal, x, g, ps)
        return en

    @staticmethod
    def yon(u, v, don):
        return [(u, v), (v, -u), (-u, -v), (-v, u)][don]

    def duz(self, e, hedefler, merkez, **k):
        en = self.ara(e, hedefler, merkez, **k)
        if en is None:
            return False
        _m, x, g, ps = en
        _c, T, yi, don, n, u, v, c, j, i, ch, cw, f, ic = x
        d = self.dolu.setdefault((T.name, yi, ic), np.zeros_like(self.harita[T.name, ic][yi][5]))
        d[max(0, j - 1):j + ch + 1, max(0, i - 1):i + cw + 1] = True
        sag, yuk = self.yon(u, v, don)
        b = _govde([T])[0]
        nx, ny = 24, 10
        ust = []
        for q in range(ny + 1):
            for p in range(nx + 1):
                o = c + sag * (p / nx - .5) * e['w'] * .1 + yuk * (q / ny - .5) * e['h'] * .1 + n * 3
                h = b.ray_cast(o, -n, 6)
                z = h[0] if h[0] is not None else o - n * 3
                kose = max(0, abs(p / nx - .5) * 2 - .86) * max(0, abs(q / ny - .5) * 2 - .7) * .12     # kose hafif kalkik
                ust.append(z + n * (.002 + kose))
        ob = ag(e, ust, nx, ny, lambda p, q: (p / nx, q / ny), [n] * len(ust), T)
        self.nokta += [q.copy() for q in ust[::3]]
        self.D.append((c + n * .01, sag, yuk, e['w'] * .05, e['h'] * .05))
        self.Dm.append(self.modul.get(T.name))
        self.gor.append((e['kod'], g[0], self.modul.get(T.name), [q + n * .03 for q in ps], g[2], len(self.D) - 1))
        self.rapor.append({'kod': e['kod'], 'ad': e['ad'], 'uc': '', 'parca': T.name, 'gorunum': DUZEY[g[0]], 'duzey': g[0], 'egim': g[1], 'goz': [round(q, 3) for q in g[2]], 'merkez': [round(q, 3) for q in c + sag * _kayma(e) * .1],
                           'yukari': [round(q, 3) for q in yuk], 'normal': [round(q, 3) for q in n], 'bukulme_mm': round(f * 10, 1), 'modul': self.modul.get(T.name), 'nesne': ob.name})
        return True

    # ------------------------------------------------------------ kablo bayragi
    def engel(self, ob):
        """Kablonun kendisi disindaki parcalar: (ad, alt kose, ust kose, nesne). Kesisim testiyle ayni liste."""
        if not hasattr(self, 'kutu'):
            self.kutu, self.agac = [], {}
            for o in bpy.data.objects:
                if o.type != 'MESH' or not len(o.data.polygons) or o.name == 'ground' or o.name.startswith('etk_'):
                    continue
                v = np.empty(len(o.data.vertices) * 3, np.float32)
                o.data.vertices.foreach_get('co', v)
                M = np.array(o.matrix_world)
                v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
                self.kutu.append((o.name, v.min(0), v.max(0), o))
        return [q for q in self.kutu if q[3] is not ob]

    def degen(self, ob, P, N, nx, ny):
        """Etiketin gercek agi (iki yuzu) hangi parcalarin icinden geciyor."""
        w = nx + 1
        n = len(P)
        V = list(P) + [p + q * KALIN for p, q in zip(P, N)]
        T = [(a + k, a + 1 + k, a + 1 + w + k, a + w + k) for k in (0, n) for j in range(ny) for a in range(j * w, j * w + nx)]
        A = np.array(V)
        lo, hi, t, out = A.min(0), A.max(0), None, []
        for ad, a, b, o in self.engel(ob):
            if (a > hi).any() or (b < lo).any():
                continue
            if ad not in self.agac:
                M = o.matrix_world
                self.agac[ad] = BVHTree.FromPolygons([M @ v.co for v in o.data.vertices], [tuple(f.vertices) for f in o.data.polygons])
            t = t or BVHTree.FromPolygons(V, T)
            if t.overlap(self.agac[ad]):
                out.append(ad)
        return out

    def altinda(self, C, d, Tn, a, b, boy):
        """Yapragin 3 cm altinda kalan sicak parca ve fis payi: (sicak, fis)."""
        say = [0, 0]
        for i in range(6):                    # i = 0: sarilan bolum
            for j in range(4):
                p = C + d * ((a + (b - a) * (i - .5) / 5) if i else 0) + Tn * boy * ((j + .5) / 4 - .5)
                for k, D in enumerate((SICAK, FISLER)):
                    say[k] += any(lo[0] < p.x < hi[0] and lo[1] < p.y < hi[1] and lo[2] < p.z < hi[2] + 3 and self._isin(ad, o, p) for ad, lo, hi, o in self.kutu if D.match(ad))
        return say[0] / 24, say[1] / 24

    def _isin(self, ad, o, p):
        if ad not in self.agac:
            M = o.matrix_world
            self.agac[ad] = BVHTree.FromPolygons([M @ v.co for v in o.data.vertices], [tuple(f.vertices) for f in o.data.polygons])
        return self.agac[ad].ray_cast(p, Vector((0, 0, -1)), 3.0)[0] is not None

    def bayrak(self, e, H):
        """Kare kodlu etiket a ucuna gider; orada gorunmuyor ya da sigmiyorsa b ucuna. Oteki etiket kalan uca."""
        w = 0 if e['uc'] == 'a' else 1 - H.get('kod_ucu', 0)
        en = self.yer_ara(e, H, w)
        if e['uc'] == 'a' and en[0] > 100 and H['F'][-1][4] >= 6.0:
            b = self.yer_ara(e, H, 1)
            if b[0] + (0 if e['ad'] in KOD_B else 50) < en[0]:
                en, w = b, 1
            H['kod_ucu'] = w
        self.yapistir(e, H, w, en)

    def yer_ara(self, e, H, w):
        from .kablo import _ara_nokta
        F, r = H['F'], H['r']
        L = F[-1][4]
        if w:
            F = [(p, -t, n, -b, L - s) for p, t, n, b, s in F[::-1]]
        ob = H['ob'][w]
        self.engel(ob)
        M, R = ob.matrix_world, ob.matrix_world.to_3x3()
        boy = e['h'] * .1                     # kablo boyunca
        kare = e['uc'] == 'a'
        kol = ((e['w'] - e['sarma'] - 22) * .1, 2.2) if kare else (1.7, 1.7)
        bot = H['bot'][w]
        sar = e['sarma'] * .1
        rs = r + .012
        mod = self.modul.get(ob.name)
        enk = boy / 2 + .1                    # fisin agzina en yakin yer
        # belge fisten 2-3 cm der; yakini dolu, sicak ya da gorunmezse kablonun kendi yarisinda kayar
        alt, ust = min(bot + enk, L / 2), max(min(bot + 8.0, L - H['bot'][1 - w] - boy / 2 - .2), min(L * .6, 12.0) if kare else 0)
        ust = min(ust, L - H['bot'][1 - w] - boy / 2 - .1)
        if ust < alt:
            alt = ust = max(boy / 2, min(L - boy / 2, bot + enk)) if L > boy else L / 2
        ucuz, yer = [], {}
        for i_ in range(int((ust - alt) / .3 + 1e-6) + 1):
            s = alt + .3 * i_
            q0, qa, qz = (_ara_nokta(F, s + d) for d in (0, -boy / 2, boy / 2))
            C, Tn = M @ q0[0], (R @ (qz[0] - qa[0])).normalized()
            egri = max(((M @ _ara_nokta(F, s + d)[0]) - C - Tn * ((M @ _ara_nokta(F, s + d)[0]) - C).dot(Tn)).length for d in (-boy / 2, -boy / 4, boy / 4, boy / 2))
            n0 = (R @ q0[2])
            n0 = (n0 - Tn * n0.dot(Tn)).normalized()
            b0 = Tn.cross(n0)
            h = Vector()
            if H['cift']:                     # iki tel: sarma kesiti iki yarim daire + iki duz kenar
                h = R @ min(H['cift'], key=lambda q: (q[0] - q0[0]).length)[1]
                h -= Tn * h.dot(Tn)
            uzak = max(0, s - bot - 3.0, (bot + 2.0 - s) * 3)      # fise yakin etiket parmaga yer birakmaz
            yer[s] = (C, Tn, egri, h)
            # sarilan bolum klipsin ya da baska parcanin icinden gecmesin
            hal = []
            for i in range(7):
                q = _ara_nokta(F, s + boy * (i / 6 - .5))
                hal.append([M @ q[0] + _zarf(rs + .02, h, (R @ (q[2] * math.cos(t * math.pi / 8) + q[3] * math.sin(t * math.pi / 8))).normalized()) for t in range(16)])
            sarili = any(self.hepsi.ray_cast(x, (y - x).normalized(), (y - x).length)[0] is not None for a_, b_ in zip(hal, hal[1:]) for x, y in zip(a_, b_))
            for g in ([ACI_B[e['ad']] / 15] if w and kare and e['ad'] in ACI_B else range(24)):
                a = 2 * math.pi * g / 24
                d = n0 * math.cos(a) + b0 * math.sin(a)
                r0 = _ilk(rs, h, d)           # yapragin basladigi yer
                bosluk = 9.0
                for i in range(1, 7):
                    for j in range(5):
                        p = C + d * (r0 + .14 + (max(kol) - .1) * i / 6) + Tn * boy * (j / 4 - .5)
                        k = self.hepsi.find_nearest(p, .3)
                        if k[0] is not None:
                            bosluk = min(bosluk, k[3])
                    if bosluk < .03:
                        break
                if bosluk >= .03 and self.nokta:
                    P = np.array(self.nokta)
                    for i in range(1, 7, 2):
                        for j in (0, 2, 4):
                            p = C + d * (r0 + .14 + (max(kol) - .1) * i / 6) + Tn * boy * (j / 4 - .5)
                            bosluk = min(bosluk, float(np.sqrt(((P - np.array(p)) ** 2).sum(1).min())))
                bosluk = min(bosluk, .3)
                mal = uzak * 8 + egri * 60 + (max(0, egri - .1) * 200 if kare else 0) - bosluk * 40 - d.z * 4 + (60 if bosluk < .08 else 0) + (100 if bosluk < .03 else 0) + (200 if sarili else 0)
                ucuz.append((mal, s, g, d, r0, bosluk))
        ucuz.sort(key=lambda q: q[:3])
        en = None
        ka = [q for q in self.gor if q[1] < 2 or q[2] == mod]
        for mal, s, _g, d, r0, bosluk in ucuz:
            if en is not None and mal >= en[0]:
                break
            C, Tn, egri, h = yer[s]
            yan = Tn.cross(d)
            orta = C + d * (r0 + max(kol) / 2)
            if _gecer((orta, d, Tn, max(kol) / 2, boy / 2), self.D):
                mal += 120                    # baska bir etiketin icinden geciyor
            sicak, fis = self.altinda(C, d, Tn, r0, r0 + max(kol), boy)
            mal += (100 + 150 * sicak if sicak > .05 else 0) + (10 + 40 * fis if fis > .1 else 0)      # sogutucu ya da ESC: etiket isinir; fis: cekmek icin etiketi kaldirmak gerekir
            if en is not None and mal >= en[0]:
                continue
            kb = (C + d * (r0 + .05 + max(kol) / 2), d, Tn, max(kol) / 2 - .02, boy / 2, (-.035, 0, .035))
            if _deler(self.hepsi, *kb):
                mal += 200                    # yaprak bir parcaya .35 mm'den yakin
                if _deler(self.kabuk, *kb):
                    mal += 600                # govde panelini delerse disaridan gorunur
            if en is not None and mal >= en[0]:
                continue
            if ka:                            # onunu kapattigi her kod icin; bir parcayi delmekten ucuz kalir
                kd = [(orta, d, Tn, max(kol) / 2 + .05, boy / 2 + .05)]
                A_, B_ = [p for q in ka for p in q[3]], [q[4] for q in ka for p in q[3]]
                if _keser(A_, B_, kd):
                    kapanan = [q for q in ka if _keser(q[3], [q[4]] * len(q[3]), kd)]
                    mal += 120 + 60 * len(kapanan)
                    if en is None or mal < en[0]:      # duz etiketin son gorundugu aciyi da kapatirsa: parcaya degmekten pahali
                        mal += 500 * sum(self.baska_bakis(q, kd) is None for q in kapanan)
            if en is not None and mal >= en[0]:
                continue
            c_ = self.sar(e, M, F, s, C, Tn, d, yan, rs, h, kol, sar, boy, kare)
            if self.degen(ob, *c_[:4]):
                mal += 400
            if en is not None and mal >= en[0]:
                continue
            gor = None
            if kare:
                for yz in (1, -1):           # kare kodun baktigi yan
                    nn, sg = yan * yz, d
                    c = C + d * (r0 + kol[0] / 2) + nn * .012
                    yk = nn.cross(sg)
                    ps = _kare(c, sg, yk, .68, 9)      # 1,7 mm aralik: 2 mm'lik kablo iki nokta arasindan gecemez
                    gg = self.gorunum(ps, nn, sg, yk, mod, acik=True)
                    if gg and (gor is None or gg[0] < gor[0][0]):
                        gor = (gg, yz, c, nn, yk, ps)
                mal += gor[0][0] if gor else 260
                if gor and e['ad'] in KARANLIK and gor[0][4] < .5:
                    mal += 120
                if gor and gor[0][2] >= 45 and egri > .1:
                    mal += 60                 # kivrik kagit en yatik bakista okunmuyor (K51 J_BAL)
            if en is None or mal < en[0]:
                en = (mal, s, C, Tn, d, yan, bosluk, egri, gor, h, r0)
        return (*en, (M, F, L, rs, kol, sar, boy, kare, bot, ob, mod))

    def yapistir(self, e, H, w, en):
        _m, s, C, Tn, d, yan, bosluk, egri, gor, h, r0, (M, F, L, rs, kol, sar, boy, kare, bot, ob, mod) = en
        r = H['r']
        P, N, nx, ny, kes, yuk, nn = self.sar(e, M, F, s, C, Tn, d, yan * (gor[1] if gor else 1), rs, h, kol, sar, boy, kare)
        o = ag(e, P, nx, ny, lambda p, q: (kes[p][2], q / ny), N, ob)
        self.nokta += [q.copy() for q in P[::3]]
        self.D.append((C + d * (r0 + max(kol) / 2), d, Tn, max(kol) / 2, boy / 2))
        self.Dm.append(mod)
        if gor:
            self.gor.append((e['kod'], gor[0][1], mod, [q + gor[3] * .03 for q in gor[5]], gor[0][3], len(self.D) - 1))
        self.yeniden_bak()
        cev = (2 * math.pi * r + 4 * h.length) * 10
        self.rapor.append({'kod': e['kod'], 'ad': e['ad'], 'uc': e['uc'], 'parca': ob.name, 'fise_mm': round((s - bot) * 10), 'kablo_boy_mm': round(L * 10), 'bosluk_mm': round(bosluk * 10, 1), 'egri_mm': round(egri * 10, 1), 'cevre_mm': round(cev, 1),
                           'sarma_mm': e['sarma'], 'maliyet': round(_m), 'uc_yeri': 'ab'[w], 'modul': mod, 'nesne': o.name,
                           **({'gorunum': DUZEY[gor[0][1]], 'duzey': gor[0][1], 'egim': gor[0][2], 'acik': round(gor[0][4], 2), 'goz': [round(q, 3) for q in gor[0][3]], 'merkez': [round(q, 3) for q in gor[2]], 'yukari': [round(q, 3) for q in yuk], 'normal': [round(q, 3) for q in nn]} if gor else {})})

    @staticmethod
    def sar(e, M, F, s, C, Tn, d, nn, rs, h, kol, sar, boy, kare):
        """Sarilmis etiketin agi. nn: kare kodun yuzu. -> noktalar, normaller, nx, ny, kesit, yukari, nn"""
        from .kablo import _ara_nokta
        yuk = nn.cross(d) if kare else Tn     # etiketin yukarisi kablo boyunca
        # kesit: kare ucu -> kablonun cevresi -> yazi ucu; sayfada soldan saga
        sag0 = yuk.cross(nn)                  # kare yuzune bakanin sagi; kare kod tarafinda kabloya dogru
        if kare and sag0.dot(d) > 0:
            yuk, sag0 = -yuk, -sag0
        kes = []
        if not kare:
            sag0 = yuk.cross(nn)
            if sag0.dot(d) > 0:
                nn = -nn
        W = e['w'] * .1
        n1, n2 = 10, 28 if h.length else 14
        r0 = _ilk(rs, h, d)
        for i in range(n1 + 1):
            t = i / n1
            kes.append((d * (r0 + kol[0] * (1 - t)) + nn * (.012 + .03 * (1 - t) ** 2), nn, kol[0] * t / W))
        # cevre: d'nin bir yanindan obur yanina, esit yay boylu
        G = 240
        ham = [_zarf(rs, h, d * math.cos(2 * math.pi * i / G) + nn * math.sin(2 * math.pi * i / G)) for i in range(G)]
        if h.length:                          # kesit d dogrusunda baslasin: zarfin noktalarini gercek acisina gore sirala
            aci = lambda p: math.atan2(p.dot(nn), p.dot(d)) % (2 * math.pi)      # noqa: E731
            ham = sorted(ham, key=aci)
        ham = [d * r0] + [p for p in ham if (p - d * r0).length > .02] + [d * r0]
        yay = [0.0]
        for a, b in zip(ham, ham[1:]):
            yay.append(yay[-1] + (b - a).length)
        k = 0
        for i in range(1, n2):
            t = .02 + (yay[-1] - .04) * i / n2
            while yay[k + 1] < t:
                k += 1
            p = ham[k].lerp(ham[k + 1], (t - yay[k]) / max(1e-9, yay[k + 1] - yay[k]))
            q = p - h * max(-1, min(1, p.dot(h) / h.length_squared)) if h.length else p
            kes.append((p, q.normalized(), (kol[0] + sar * i / n2) / W))
        for i in range(n1 + 1):
            t = i / n1
            kes.append((d * (r0 + kol[1] * t) + nn * (-.012 + .03 * t ** 2 * (1 if t < kol[0] / kol[1] else 1)), -nn, (kol[0] + sar + kol[1] * t) / W))
        ny = 8
        P, N = [], []
        yonu = 1 if yuk.dot(Tn) > 0 else -1
        for j in range(ny + 1):
            y = (j / ny - .5) * boy
            q = _ara_nokta(F, s + y * yonu)
            sap = (M @ q[0]) - C - Tn * ((M @ q[0]) - C).dot(Tn)
            for k_, n_, _u in kes:
                P.append(C + yuk * y + k_ + sap)
                N.append(n_)
        return P, N, len(kes) - 1, ny, kes, yuk, nn


def _kayma(e):
    """Kare kodun merkezi etiketin ortasindan ne kadar sagda (mm): uzun etikette kod solda, kucukte ortada."""
    return 8.2 - e['w'] / 2 if e['w'] > 20 else 0


def _zarf(rs, h, y):
    """Yaricapi rs olan, merkezleri +-h'de duran iki dairenin (h = 0: tek daire) dis zarfinda, y yonundeki destek noktasi."""
    a = y.dot(h)
    return y * rs + (h if a > 1e-9 else -h if a < -1e-9 else h * 0)


def _ilk(rs, h, d):
    """Merkezden d yonunde zarfin siniri."""
    H = h.length
    if H < 1e-6:
        return rs
    u = h / H
    x, y = abs(d.dot(u)), math.sqrt(max(0, 1 - d.dot(u) ** 2))
    if y > 1e-6 and rs / y * x <= H:
        return rs / y                         # duz kenar
    return H * x + math.sqrt(max(0, rs * rs - (H * y) ** 2))      # yarim daire


def _izgara(D):
    """Dikdortgeni kaplayan dogru parcalari (4 mm aralik; bukulme payi icin iki yana .8 mm kaydirilmis)."""
    c, u, v, w, h = D
    n = u.cross(v)
    A, B = [], []
    for k in (-.08, .08):
        for i in range(5):
            t = i / 2 - 1
            A += [c + n * k + u * w * t - v * h, c + n * k + v * h * t - u * w]
            B += [c + n * k + u * w * t + v * h, c + n * k + v * h * t + u * w]
    return A, B


def _deler(b, c, u, v, w, h, kay):
    """Dikdortgenin icinden b agacinda bir yuzey geciyor mu: iki yonde yaklasik 2,5 mm aralikli isinlar, duzlemden kay kadar kaydirilmis."""
    n = u.cross(v)
    for k in kay:
        for x, y, X, Y in ((u, v, w, h), (v, u, h, w)):
            m = max(3, int(Y * 2 / .25) + 1)
            for i in range(m):
                if b.ray_cast(c + n * k - x * X + y * Y * (2 * i / (m - 1) - 1), x, 2 * X)[0] is not None:
                    return True
    return False


def _gecer(D, L):
    """D etiketi L'dekilerden birinin icinden geciyor mu."""
    L = [q for q in L if (q[0] - D[0]).length < 6]
    return bool(L) and (_keser(*_izgara(D), L) or any(_keser(*_izgara(q), [D]) for q in L))


def _ust(c, u, v, w, h, q):
    """Ayni duzlemdeki iki dikdortgen ustuste mi (1 mm pay)."""
    for x in range(9):
        for y in range(5):
            f = c + u * w * (x / 4 - 1) + v * h * (y / 2 - 1) - q[0]
            if abs(f.dot(q[1])) < q[3] + .1 and abs(f.dot(q[2])) < q[4] + .1:
                return True
    return False


def ag(e, ust, nx, ny, uvf, N, T):
    """(nx+1)(ny+1) ust yuz + arka yuz + kenar; dunya noktalarindan T'ye bagli nesne."""
    ad = 'etk_' + e['kod'] + ('_' + e['uc'] if e['uc'] else '')
    M = T.matrix_world.inverted()
    n = len(ust)
    v = [M @ (p + q * KALIN) for p, q in zip(ust, N)] + [M @ p for p in ust]
    f, w = [], nx + 1
    for j in range(ny):
        for i in range(nx):
            a = j * w + i
            f.append((a, a + 1, a + 1 + w, a + w))
    m = len(f)
    f += [tuple(n + i for i in q[::-1]) for q in f]
    cev = [i for i in range(w)] + [j * w + nx for j in range(1, ny + 1)] + [ny * w + i for i in range(nx - 1, -1, -1)] + [j * w for j in range(ny - 1, 0, -1)]
    f += [(a, a + n, b + n, b) for a, b in zip(cev, cev[1:] + cev[:1])]
    me = bpy.data.meshes.new(ad)
    me.from_pydata(v, [], f)
    uv = me.uv_layers.new(name='UVMap')
    sx, sy = 210, 297
    for p in me.polygons:
        for li in p.loop_indices:
            i = me.loops[li].vertex_index
            if p.index < m:
                a, b = uvf(i % w, i // w)
                uv.data[li].uv = ((e['x'] + a * e['w']) / sx, 1 - (e['y'] + (1 - b) * e['h']) / sy)
            else:
                uv.data[li].uv = (.01, .01)  # sayfanin bos kenari
        p.use_smooth = p.index < 2 * m
    me.materials.append(malzeme(e['sayfa']))
    ob = bpy.data.objects.new(ad, me)
    (T.users_collection or [bpy.context.scene.collection])[0].objects.link(ob)
    ob.parent = T
    return ob


def malzeme(sayfa):
    ad = 'g_etiket_%d' % sayfa
    m = bpy.data.materials.get(ad)
    if m:
        return m
    m = bpy.data.materials.new(ad)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = bpy.data.images.load(os.path.join(YER, 'sayfa-%d.png' % sayfa), check_existing=True)
    t.interpolation = 'Cubic'
    r = nt.nodes.new('ShaderNodeMapRange')   # murekkep tam siyah, kagit tam beyaz degil
    r.inputs['To Min'].default_value, r.inputs['To Max'].default_value = .018, .78
    k = nt.nodes.new('ShaderNodeCombineColor')
    nt.links.new(t.outputs[0], r.inputs['Value'])
    s = nt.nodes.new('ShaderNodeMath')
    s.operation, s.inputs[1].default_value = 'MULTIPLY', .965
    nt.links.new(r.outputs[0], s.inputs[0])
    nt.links.new(r.outputs[0], k.inputs[0])
    nt.links.new(r.outputs[0], k.inputs[1])
    nt.links.new(s.outputs[0], k.inputs[2])
    nt.links.new(k.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .55                 # duz kagit
    b.inputs['Coat Weight'].default_value = .45               # ustune cekilen seffaf bant
    b.inputs['Coat Roughness'].default_value = .28
    g = nt.nodes.new('ShaderNodeTexNoise')
    g.inputs['Scale'].default_value = 3.0
    bp = nt.nodes.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value, bp.inputs['Distance'].default_value = .25, .01
    nt.links.new(g.outputs[0], bp.inputs['Height'])
    nt.links.new(bp.outputs[0], b.inputs['Coat Normal'])
    return m


def hepsi(yaz=print, yalniz=None):
    J = json.load(open(os.path.join(YER, 'etiketler.json'), encoding='utf-8'))
    E = J['etiket']
    y = Yerlesim(yaz)
    yok = []

    def orta(ad):
        o = bpy.data.objects[ad]
        return sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8
    # once baska yeri olmayanlar: tasiyicinin kendi etiketi, sonra buyuk kartlar
    ONCE = ['M-KAPUT', 'M-ON', 'M-ARKA', 'M-HAVA', 'PI', 'ANA', 'GUC', 'M-KAT']

    def hedefler(e):
        ad = e['dugum']
        if e['tur'] == 'modul':
            ad = y.taban.get(e['ad'])
            hed = [ad] + EK.get(e['ad'], [])
            hed += sorted(d for d, m in y.modul.items() if m == e['ad'] and d not in hed and not re.match(r'(kb_|fis_|vida_|klips_|estop_|led_|cob_|cam|park_|pil_|LED|win_|ir_|.*(_karti|zone_|fin_fis|battery_lipo|esc|motor|pi5|pi_5v|gnss|hall|liner|charge_port|sarj))', d))
        else:
            hed = [ad] + KOMSU.get(e['ad'], [])
        return [h for h in hed if bpy.data.objects.get(h)]
    TOL = (.03, .12, .3)
    # once tam boy, sonra yalniz kare kod: kucuk olan arta kalan yere sigar
    for e in sorted((e for e in E if e['tur'] != 'kablo'), key=lambda e: (e['boy'] == 'kucuk', ONCE.index(e['ad']) if e['ad'] in ONCE else 9, e['tur'] != 'kart')):
        if yalniz and not re.match(yalniz, e['kod']):
            continue
        hed = hedefler(e)
        if not hed:
            yok.append((e['kod'], e['ad'], 'parça modelde yok'))
        elif not any(y.duz(e, hed, orta(hed[0]), tol=t) for t in TOL):
            yok.append((e['kod'], e['ad'], '%s × 17 mm düz ve boş yer yok (%s): etiket/uret.py içinde KUCUK / YERSIZ listesine bak' % (('%.1f' % e['w']).replace('.', ','), ', '.join(hed[:3]))))
    # etiketi basilmayanlar: hala yer yok mu
    for e in J['yersiz']:
        hed = hedefler(e)
        if yalniz and not re.match(yalniz, e['kod']) or not hed:
            continue
        for w, boy in ((e['w'], '41,4 × 17 mm'), (J['kucuk_mm'], 'yalnız kare kod')):
            en = next((q for q in (y.ara(dict(e, w=w), hed, orta(hed[0]), tol=t) for t in TOL) if q), None)
            if en:
                yok.append((e['kod'], e['ad'], 'listede YERSIZ ama %s sığıyor: %s' % (boy, en[1][1].name)))
                break
        else:
            yok.append((e['kod'], e['ad'], 'etiketsiz: 17 × 17 mm’ye de yer yok (%s)' % ', '.join(hed[:3])))
    for e in sorted((e for e in E if e['tur'] == 'kablo'), key=lambda e: (e['uc'], YER_AZ.index(e['ad']) if e['ad'] in YER_AZ else 9)):
        if yalniz and not re.match(yalniz, e['kod']):
            continue
        H = HAT.get(e['ad'])
        if H is None:
            yok.append((e['kod'] + e['uc'], e['ad'], 'kablo modelde yok'))
            continue
        if e['uc'] == 'b' and H['F'][-1][4] < 6.0:
            yok.append((e['kod'] + 'b', e['ad'], 'kablo 6 cm’den kısa: belgeye göre tek etiket'))
            continue
        y.bayrak(e, H)
    json.dump({'yer': y.rapor, 'yok': yok}, open(RAPOR, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    yaz('ETIKET %d yapisti, %d yok' % (len(y.rapor), len(yok)))
    yaz('ETIKET onune baska etiket gelen kodlar: %s' % (', '.join(y.kapali()) or 'yok'))
    for q in yok:
        yaz('ETIKET YOK %s %s: %s' % q)
    return {r['nesne']: 1 for r in y.rapor}
