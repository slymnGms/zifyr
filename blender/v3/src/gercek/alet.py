# -*- coding: utf-8 -*-
"""
alet.py - gercekci parcalar icin ag kurucu. Birim mm (yerlestirme matrisi cm'e cevirir).

Her kenar kucuk bir pah + yumusak normal tasir: koseler isigi gercek dokum/kalip parcasi gibi yakalar.
    y = Y(); y.prizma(dort(5, 6, .1), 0, 1, 'epoksi', b1=.1); ob = y.bitir('U1', M)
"""
import bpy
import math
from mathutils import Vector, Matrix
from . import malzeme

PI = math.pi


# ---------------------------------------------------------------- 2B kesitler: [(x, y, nx, ny)], saat yonunun tersine
def yuvar(pts, r, k=1):
    """Cokgenin koselerini r ile yuvarlar; r sayi ya da kose basina liste. k: yay parca sayisi (1 = pah)."""
    n, out = len(pts), []
    al = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    if al < 0:
        pts = pts[::-1]
        if isinstance(r, (list, tuple)):
            r = list(r)[::-1]
    for i in range(n):
        p, a, b = Vector(pts[i]), Vector(pts[i - 1]), Vector(pts[(i + 1) % n])
        d0, d1 = (p - a), (b - p)
        l0, l1 = d0.length, d1.length
        d0, d1 = d0 / l0, d1 / l1
        n0, n1 = Vector((d0.y, -d0.x)), Vector((d1.y, -d1.x))
        ri = r[i] if isinstance(r, (list, tuple)) else r
        aci = d0.angle_signed(d1, 0.0)
        aci = -aci                                              # mathutils: saat yonu pozitif
        if abs(aci) < 1e-4:
            out.append((p.x, p.y, n0.x, n0.y))
            continue
        t = min(ri * math.tan(abs(aci) / 2), l0 * .48, l1 * .48)
        p0, p1 = p - d0 * t, p + d1 * t
        if k <= 1 or t < 1e-5:
            out += [(p0.x, p0.y, n0.x, n0.y), (p1.x, p1.y, n1.x, n1.y)]
            continue
        R = t / math.tan(abs(aci) / 2)
        sg = 1 if aci > 0 else -1
        c = p0 - n0 * R * sg
        for j in range(k + 1):
            q = aci * j / k
            nn = Vector((n0.x * math.cos(q) - n0.y * math.sin(q), n0.x * math.sin(q) + n0.y * math.cos(q)))
            w = c + nn * R * sg
            out.append((w.x, w.y, nn.x, nn.y))
    return out


def dort(w, h, r=.05, k=1, c=(0, 0)):
    x, y = w / 2, h / 2
    return yuvar([(c[0] - x, c[1] - y), (c[0] + x, c[1] - y), (c[0] + x, c[1] + y), (c[0] - x, c[1] + y)], min(r, w * .48, h * .48), k)


def daire(r, k=24, c=(0, 0), a0=0.0):
    return [(c[0] + r * math.cos(a0 + 2 * PI * i / k), c[1] + r * math.sin(a0 + 2 * PI * i / k), math.cos(a0 + 2 * PI * i / k), math.sin(a0 + 2 * PI * i / k)) for i in range(k)]


def iceri(prof, t):
    """Kesiti t kadar iceri alir; pah koseden buyukse noktalar kose acisinin ortasinda bulusur (kendini kesmez)."""
    n = len(prof)
    if n < 3 or abs(t) < 1e-9:
        return list(prof)
    out = [[x - nx * t, y - ny * t, nx, ny] for x, y, nx, ny in prof]
    if t < 0:
        return [tuple(q) for q in out]
    for i in range(n):
        j = (i + 1) % n
        ax, ay, n0x, n0y = out[i]
        bx, by, n1x, n1y = out[j]
        D = n0x * n1y - n0y * n1x
        if D < 1e-3:                                     # duz ya da icbukey kose
            continue
        c0, c1 = ax * n0x + ay * n0y, bx * n1x + by * n1y
        mx, my = (c0 * n1y - c1 * n0y) / D, (n0x * c1 - n1x * c0) / D
        if (mx - ax) * -n0y + (my - ay) * n0x < 0 or (mx - bx) * -n1y + (my - by) * n1x > 0:
            out[i][:2] = out[j][:2] = (mx, my)
    return [tuple(q) for q in out]


def serit(pts, t, r=0.0, k=4):
    """Acik polilineden (x, z) t kalinliginda bukulmus sac kesiti (bacak, klips, kontak)."""
    P = [Vector(p) for p in pts]
    if r > 0 and len(P) > 2:
        q = [P[0]]
        for i in range(1, len(P) - 1):
            d0, d1 = (P[i] - P[i - 1]), (P[i + 1] - P[i])
            l0, l1 = d0.length, d1.length
            d0, d1 = d0 / l0, d1 / l1
            a = d0.angle(d1, 0.0)
            tt = min(r * math.tan(a / 2), l0 * .45, l1 * .45)
            for j in range(k + 1):
                u = j / k
                q.append((P[i] - d0 * tt) * (1 - u) ** 2 + P[i] * 2 * u * (1 - u) + (P[i] + d1 * tt) * u * u)
        q.append(P[-1])
        P = q
    sol, sag = [], []
    for i, p in enumerate(P):
        d = Vector((0, 0))
        if i:
            d += (p - P[i - 1]).normalized()
        if i < len(P) - 1:
            d += (P[i + 1] - p).normalized()
        d.normalize()
        n = Vector((-d.y, d.x))
        ust = (P[i + 1] - p).normalized() if i < len(P) - 1 else d
        kk = 1 / max(.5, abs(d.dot(ust)))
        sol.append(p + n * t / 2 * kk)
        sag.append(p - n * t / 2 * kk)
    return [tuple(p) for p in sag + sol[::-1]]


def cer(o=(0, 0, 0), x=(1, 0, 0), y=(0, 1, 0)):
    """Cerceve matrisi: yerel X -> x, Y -> y, Z -> x x y."""
    x, y = Vector(x).normalized(), Vector(y).normalized()
    m = Matrix((x, y, x.cross(y))).transposed().to_4x4()
    m.translation = Vector(o)
    return m


def tasi(x=0, y=0, z=0):
    return Matrix.Translation((x, y, z))


def dondur(a, eks='Z'):
    return Matrix.Rotation(math.radians(a), 4, eks)


YANK = cer((0, 0, 0), (1, 0, 0), (0, 0, 1))         # kesit (x, z) duzleminde, uzatma -y yonunde
_YAZI = {}


def _yazi_ag(metin):
    if metin in _YAZI:
        return _YAZI[metin]
    cu = bpy.data.curves.new('_y', 'FONT')
    cu.body = metin
    cu.size = 1.0
    cu.resolution_u = 3
    ob = bpy.data.objects.new('_y', cu)
    me = ob.to_mesh()
    v = [(p.co.x, p.co.y) for p in me.vertices]
    f = [tuple(p.vertices) for p in me.polygons]
    ob.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    if v:                                                        # buyuk harf boyu 1 olacak
        H = _buyuk_harf()
        v = [(x / H, y / H) for x, y in v]
    _YAZI[metin] = (v, f)
    return _YAZI[metin]


_BH = [0]


def _buyuk_harf():
    if not _BH[0]:
        cu = bpy.data.curves.new('_h', 'FONT')
        cu.body, cu.size = 'H', 1.0
        ob = bpy.data.objects.new('_h', cu)
        me = ob.to_mesh()
        _BH[0] = max(p.co.y for p in me.vertices)
        ob.to_mesh_clear()
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)
    return _BH[0]


class Y:
    def __init__(self):
        self.v, self.n, self.f, self.fm, self.uv = [], [], [], [], []
        self.mats = []
        self.M = Matrix.Identity(4)
        self._yig = []

    # ---- cerceve yigini
    def it(self, M):
        self._yig.append(self.M)
        self.M = self.M @ M
        return self

    def cek(self):
        self.M = self._yig.pop()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.cek()

    def mi(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def nokta(self, p, n, uv=(0, 0)):
        self.v.append(self.M @ Vector(p))
        self.n.append((self.M.to_3x3() @ Vector(n)).normalized())
        self.uv.append(uv)
        return len(self.v) - 1

    def yuz(self, idx, m):
        idx = [a for i, a in enumerate(idx) if a != idx[i - 1]]
        if len(idx) > 2:
            self.f.append(tuple(idx))
            self.fm.append(self.mi(m))

    def halka(self, prof, z, n=None, uv=None):
        return [self.nokta((x, y, z), n or (nx, ny, 0), uv or (x, y)) for x, y, nx, ny in prof]

    def bag(self, a, b, m):
        k = len(a)
        for i in range(k):
            self.yuz((a[i], a[(i + 1) % k], b[(i + 1) % k], b[i]), m)

    # ---- ilkeller
    def prizma(self, prof, z0, z1, m, b0=0.0, b1=0.0, mt=None, mb=None, M=None, konik=0.0):
        """Kesiti z0..z1 arasi uzatir. b0/b1: alt/ust kenar pahi. mt/mb: ust/alt yuz malzemesi. konik: ustte iceri cekilme (kalip acisi)."""
        if M is not None:
            self.it(M)
        if z1 < z0:
            z0, z1, b0, b1, mt, mb = z1, z0, b1, b0, mb, mt
        ust = iceri(prof, konik) if konik else prof
        r1 = self.halka(prof, z0 + b0)
        r2 = self.halka(ust, z1 - b1)
        self.bag(r1, r2, m)
        t = self.halka(iceri(ust, b1), z1, (0, 0, 1))
        a = self.halka(iceri(prof, b0), z0, (0, 0, -1))
        if b1 > 0:
            self.bag(r2, t, m)
        if b0 > 0:
            self.bag(a, r1, m)
        self.yuz(t, mt or m)
        self.yuz(a[::-1], mb or m)
        if M is not None:
            self.cek()

    def kutu(self, c, s, m, b=.05, mt=None, M=None):
        """Merkezi c, boyutu s olan pahli kutu."""
        b = min(b, min(s) * .3)
        self.prizma(dort(s[0], s[1], b * 1.2, 1, (c[0], c[1])), c[2] - s[2] / 2, c[2] + s[2] / 2, m, b, b, mt=mt, M=M)

    def canak(self, prof, z0, z1, t, zt, m, mi=None, b=.05, M=None):
        """Ustu acik kap: dis duvar prof, et kalinligi t, ic taban zt."""
        if M is not None:
            self.it(M)
        mi = mi or m
        ic = iceri(prof, t)
        a = self.halka(iceri(prof, b), z0, (0, 0, -1))
        r1, r2 = self.halka(prof, z0 + b), self.halka(prof, z1 - b)
        t1, t2 = self.halka(iceri(prof, b), z1, (0, 0, 1)), self.halka(iceri(prof, t - b), z1, (0, 0, 1))
        k = len(prof)
        self.yuz(a[::-1], m)
        self.bag(a, r1, m)
        self.bag(r1, r2, m)
        self.bag(r2, t1, m)
        self.bag(t1, t2, m)
        i1 = [self.nokta((x, y, z1 - b), (-nx, -ny, 0)) for x, y, nx, ny in ic]
        i2 = [self.nokta((x, y, zt), (-nx, -ny, 0)) for x, y, nx, ny in ic]
        self.bag(t2, i1, m)
        self.bag(i1, i2, mi)
        d = [self.nokta((x, y, zt), (0, 0, 1)) for x, y, nx, ny in ic]
        self.yuz(d, mi)
        assert k
        if M is not None:
            self.cek()

    def don(self, pts, m, k=24, keskin=35, M=None, kapat=True):
        """(r, z) cizgisini z ekseni etrafinda dondurur (asagidan yukari, dis yuz sagda). m: ad ya da parca basina ad listesi."""
        if M is not None:
            self.it(M)
        n = len(pts)
        seg = [(Vector((pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]))) for i in range(n - 1)]
        nor = [Vector((s.y, -s.x)).normalized() if s.length > 1e-9 else Vector((1, 0)) for s in seg]
        ml = m if isinstance(m, (list, tuple)) else [m] * (n - 1)
        esik = math.cos(math.radians(keskin))
        for i in range(n - 1):
            hal = []
            for u, kom in ((i, i - 1), (i + 1, i + 1)):
                nn = nor[i]
                if 0 <= kom < n - 1 and nor[i].dot(nor[kom]) > esik:
                    nn = (nor[i] + nor[kom]).normalized()
                r, z = pts[u]
                if r < 1e-6:
                    hal.append([self.nokta((0, 0, z), (nn.x, 0, nn.y))] * k)
                else:
                    hal.append([self.nokta((r * math.cos(2 * PI * j / k), r * math.sin(2 * PI * j / k), z),
                                           (nn.x * math.cos(2 * PI * j / k), nn.x * math.sin(2 * PI * j / k), nn.y), (j / k, z)) for j in range(k)])
            self.bag(hal[0], hal[1], ml[i])
        if M is not None:
            self.cek()

    def loft(self, hal, m, kap0=False, kap1=True, M=None):
        """Es sayida noktali halkalar arasi yumusak yuzey (lehim, makaron gecisi)."""
        if M is not None:
            self.it(M)
        H = [[Vector(p) for p in h] for h in hal]
        k = len(H[0])
        nn = [[Vector((0, 0, 0)) for _ in range(k)] for _ in H]
        for a in range(len(H) - 1):
            for i in range(k):
                j = (i + 1) % k
                q = (H[a][j] - H[a][i]).cross(H[a + 1][i] - H[a][i]) + (H[a + 1][i] - H[a + 1][j]).cross(H[a][j] - H[a + 1][j])
                for u, w in ((a, i), (a, j), (a + 1, i), (a + 1, j)):
                    nn[u][w] += q
        R = [[self.nokta(p, n if n.length > 0 else (0, 0, 1)) for p, n in zip(h, nr)] for h, nr in zip(H, nn)]
        for a in range(len(R) - 1):
            self.bag(R[a], R[a + 1], m)
        for kp, h, ters in ((kap0, H[0], True), (kap1, H[-1], False)):
            if kp:
                q = (h[1] - h[0]).cross(h[2] - h[1])
                q = sum(((h[i] - h[0]).cross(h[(i + 1) % k] - h[0]) for i in range(k)), Vector())
                if ters:
                    q = -q
                c = [self.nokta(p, q if q.length > 0 else (0, 0, 1)) for p in h]
                self.yuz(c[::-1] if ters else c, m)
        if M is not None:
            self.cek()

    def tel(self, yol, r, m, k=10, uv=True, kap=True):
        """Yol boyunca yuvarlak kesit; UV: u cevre 0..1, v boy (yol birimi)."""
        P = [Vector(p) for p in yol]
        t0 = (P[1] - P[0]).normalized()
        nr = t0.orthogonal().normalized()
        boy, on = 0.0, None
        rl = r if isinstance(r, (list, tuple)) else [r] * len(P)
        for i, p in enumerate(P):
            t = ((P[i] - P[i - 1]).normalized() if i else t0) + ((P[i + 1] - P[i]).normalized() if i < len(P) - 1 else Vector((0, 0, 0)))
            t.normalize()
            nr = (nr - t * nr.dot(t)).normalized()
            b = t.cross(nr)
            if i:
                boy += (p - P[i - 1]).length
            h = []
            for j in range(k + 1):
                a = 2 * PI * j / k
                d = nr * math.cos(a) + b * math.sin(a)
                h.append(self.nokta(p + d * rl[i], d, (j / k, boy)))
            if on:
                for j in range(k):
                    self.yuz((on[j], on[j + 1], h[j + 1], h[j]), m)
            on = h
            if kap and i in (0, len(P) - 1):
                c = [self.nokta(p + (nr * math.cos(2 * PI * j / k) + b * math.sin(2 * PI * j / k)) * rl[i], t * (1 if i else -1)) for j in range(k)]
                self.yuz(c if i else c[::-1], m)

    def yazi(self, metin, h, m, M=None, hiza='c', en=None, z=.004, sikis=.92):
        """Buyuk harf boyu h mm olan yazi; M: yazinin cercevesi (orta nokta). en: en cok genislik."""
        if M is not None:
            self.it(M)
        v, f = _yazi_ag(metin)
        if v:
            x0, x1 = min(p[0] for p in v), max(p[0] for p in v)
            sx = h * sikis
            if en and (x1 - x0) * sx > en:
                sx = en / (x1 - x0)
            dx = {'c': (x0 + x1) / 2, 'l': x0, 'r': x1}[hiza]
            ix = [self.nokta(((x - dx) * sx, (y - .5) * h, z), (0, 0, 1)) for x, y in v]
            for q in f:
                self.yuz([ix[i] for i in q], m)
        if M is not None:
            self.cek()

    def kat(self, o2, M=None):
        """Baska bir Y'nin agini M ile ekler (kopya parca)."""
        if M is not None:
            self.it(M)
        b = len(self.v)
        N = self.M.to_3x3()
        self.v += [self.M @ p for p in o2.v]
        self.n += [(N @ q).normalized() for q in o2.n]
        self.uv += o2.uv
        im = [self.mi(m) for m in o2.mats]
        self.f += [tuple(i + b for i in q) for q in o2.f]
        self.fm += [im[i] for i in o2.fm]
        if M is not None:
            self.cek()

    def ag(self, ad):
        me = bpy.data.meshes.new(ad)
        me.from_pydata([tuple(p) for p in self.v], [], self.f)
        me.polygons.foreach_set('material_index', self.fm)
        me.polygons.foreach_set('use_smooth', [True] * len(self.f))
        ul = me.uv_layers.new(name='UVMap')
        li = [0] * len(me.loops)
        me.loops.foreach_get('vertex_index', li)
        ul.data.foreach_set('uv', [c for i in li for c in self.uv[i]])
        for m in self.mats:
            me.materials.append(malzeme.al(m))
        me.normals_split_custom_set([tuple(self.n[i]) for i in li])
        return me

    def bitir(self, ad, M=None, coll=None, ebeveyn=None):
        ob = bpy.data.objects.new(ad, self.ag(ad))
        if M is not None:
            ob.matrix_basis = M
        if coll:
            coll.objects.link(ob)
        if ebeveyn is not None:
            ob.parent = ebeveyn
        return ob
