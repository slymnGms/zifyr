"""Montaj kabul ölçütleri (mimari-tur3.md § 8, madde 1–5 ve 7): model + montaj sırası gerçekten kurulabiliyor mu?

    /Applications/Blender.app/Contents/MacOS/Blender -b blender/v3/out/montaj.blend --python blender/v3/tools/montaj_test.py

Girdi : açık .blend (zifyr koleksiyonu), out/anchors.json → baglanti (yoksa blender/v3/moduller.json), assets/montaj.json (şema 2)
Çıktı : out/montaj_test.json + okunur özet. Bir ölçüt kalırsa çıkış kodu 1.
Ortam : BAT_BAGLANTI, BAT_MONTAJ_JSON, BAT_TEST_OUT (dosya yolları);  BAT_TEST_KIR=<deney>  testin yakaladığını kanıtlamak için
        veriyi / modeli bile bile bozar (aşağıda KIR).  BAT_TEST_ADIM=m13,m18  yalnız bu adımların yol ve alet ölçümü (hızlı deneme).

Ölçütler
  1 tutunma  Her parça, takıldığı adımın sonunda, o ana kadar takılmış tutucuların (vida, pim, geçme, menteşe, mıknatıs, yapıştırma)
             zinciriyle sahnenin tabanına bağlı. Değmek sayılmaz. Ayrıca her tutucunun noktasında iki parça arası ≤ 0,3 mm.
  2 yol      Parça / modül takılış yolu (alt adımın 'yon' vektörü) boyunca adım adım kaydırılır; o ana kadar takılmış hiçbir şeye
             0,3 mm'den derin girmemeli. Geçme / pim birleşimi yalnız kendi ekseninde ve iki parçanın o eksendeki ortak boyunca
             serbesttir. Oturduğu yerde iç içe çift: aralarında tutucu kaydı varsa bilgi (ic_ice), yoksa yol hatası.
  kit        Hazır şasi kitinin ('hazir' aşamalı tutucular) kendi parçaları arasındaki yol / alet / iç içelik ayrı başlıkta bilgi
             olarak yazılır: geçti de sayılmaz, hata da; bizim parçamızla kit arasındaki her şey hatadır.
  3 alet     Her vidanın ekseninde, başından dışarı doğru Ø6 × 80 mm silindir o anda takılı parçalara değmemeli; araç / kızak
             adımlarında zemine de girmemeli.
  4 eksiksiz Modeldeki her düğüm tam bir montaj adımında yerine konur.
  5 kablo    Her kablo ucu her adımda ya takılı (karşı parçası aynı sahnede ve uç ona değiyor) ya park klipsinde (yakınında klips var).
             Montaj bitince parkta uç kalmaz. İki ucu ayrı köklere takılı kablo olmaz.
  7 hareket  BAT_Kontrol: fin, airbrake, shield, hood_nose, hood_mid, hood_deck, rear_service, charge_flap 0 → 1 süpürülür;
             hareket eden parça durana (ve başka hareketliye) 0,3 mm'den derin girmemeli. Opsiyonu kapalı (baglanti → opsiyon)
             fin / airbrake / shield ölçülmez: parça sabit ya da yok.
  8 kopuk    Her baskı parçası tek gövde, her pirinç yuva o gövdede (kopuk_ada.py).
  9 lastik   Dört lastiğin dönen zarfı, direksiyon (tam sol … tam sağ) × süspansiyon (sürüş yüksekliği … tam sıkışma) taramasında
             tekerlekle oynamayan her parçaya en az 2 mm uzak (teker_pay.py).
Kablolar (kb_, fis_, spiral_) esnektir: yol ve hareket ölçümünde engel sayılmaz; kaput kablosu (X7) hareket ölçümünde ayrıca izlenir.
Koordinat: model çerçevesi cm (x sol, s burundan kuyruğa, z yukarı); Blender y = s − 28,8.
"""
import json
import math
import os
import re
import sys
import time

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.join(HERE, '..')
KOK = os.path.join(V3, '..', '..')
sys.path.insert(0, HERE)
import kopuk_ada   # noqa: E402
import teker_pay   # noqa: E402
HL = 28.8 - bpy.data.objects['chassis_plate'].matrix_world.translation.y      # montaj.blend'de rig bütün aracı dingil ortasına kaydırır (şimdi 2,5 mm): sabit değil, modelden okunur
TOL = 0.03            # cm: 0,3 mm
ALET_R, ALET_BOY, VIDA_BAS = 0.3, 8.0, 0.35
KIR = os.environ.get('BAT_TEST_KIR', '')
YALNIZ = set(filter(None, os.environ.get('BAT_TEST_ADIM', '').split(',')))
T0 = time.time()


def yukle(yol):
    with open(yol, encoding='utf-8') as f:
        return json.load(f)


# ---------------------------------------------------------------- girdi
P_MONTAJ = os.environ.get('BAT_MONTAJ_JSON') or os.path.join(KOK, 'assets', 'montaj.json')
P_OUT = os.environ.get('BAT_TEST_OUT') or os.path.join(V3, 'out', 'montaj_test.json')
MJ = yukle(P_MONTAJ)
if MJ.get('surum') != 2:
    sys.exit('HATA: %s şema 2 değil; önce python3 tools/montaj_kilavuz.py' % P_MONTAJ)
BAG, BAG_YOL = None, os.environ.get('BAT_BAGLANTI')
if BAG_YOL:
    BAG = yukle(BAG_YOL)
else:
    for yol, anahtar in ((os.path.join(V3, 'out', 'anchors.json'), 'baglanti'), (os.path.join(V3, 'moduller.json'), None)):
        if os.path.exists(yol):
            d = yukle(yol)
            d = d.get(anahtar) if anahtar else d
            if d:
                BAG, BAG_YOL = d, yol
                break
if not BAG:
    sys.exit('HATA: bağlantı verisi yok (out/anchors.json → baglanti ya da blender/v3/moduller.json)')

root = bpy.data.collections.get('zifyr')
if not root:
    sys.exit('HATA: bu .blend içinde "zifyr" koleksiyonu yok')
OBJ = {o.name: o for c in root.children if c.name[:1].isdigit() for o in c.all_objects if o.type == 'MESH'}
KABLO_RX = re.compile(r'^(kb|fis|spiral)_')
KLIPS_RX = re.compile(r'^(klips|park_klips|kanal)_')


def B(p):
    """model (x, s, z) → Blender"""
    return Vector((p[0], p[1] - HL, p[2]))


def geo(o, dg):
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    me.vertices.foreach_get('co', co)
    M = np.array(ev.matrix_world)
    v = co.reshape(n, 3) @ M[:3, :3].T + M[:3, 3]
    polys = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    return v, polys


class Parca:
    __slots__ = ('ad', 'v', 'polys', 'lo', 'hi', '_bvh')

    def __init__(self, ad, v, polys):
        self.ad, self.v, self.polys = ad, v, polys
        self.lo, self.hi = (v.min(0), v.max(0)) if len(v) else (np.zeros(3), np.zeros(3))
        self._bvh = None

    @property
    def bvh(self):
        if self._bvh is None:
            self._bvh = BVHTree.FromPolygons(self.v.tolist(), self.polys, epsilon=0.0)
        return self._bvh

    def kaymis(self, d):
        return BVHTree.FromPolygons((self.v + d).tolist(), self.polys, epsilon=0.0)


def hepsini_oku():
    dg = bpy.context.evaluated_depsgraph_get()
    return {n: Parca(n, *geo(o, dg)) for n, o in OBJ.items()}


P = hepsini_oku()
P = {n: p for n, p in P.items() if len(p.polys)}


CAPRAZ = (Vector((.36, .48, .8)), Vector((-.61, .37, -.70)))


def icinde(bvh, q, d):
    """q kapalı ağın içinde mi: üç ışından (d ve iki sabit çapraz yön) en az ikisinin kesişim sayısı tek mi.
    Tek ışın bir kenarın tam üstünden ya da ince kabuğun içinden boylu boyunca geçince sayı bir şaşıyor, dışarıdaki nokta içeride sayılıyordu (yan panel ↔ burun köşesi 1,6-4,7 mm)."""
    return sum(_tek(bvh, q, s.normalized()) for s in (d,) + CAPRAZ) >= 2


def _tek(bvh, q, d):
    n, o = 0, q
    for _ in range(24):
        h = bvh.ray_cast(o + d * 1e-4, d, 200)
        if h[0] is None:
            break
        n += 1
        o = h[0]
    return n % 2 == 1


def derinlik(bvh_a, a_v, bvh_b, b_v, lo, hi, en_cok=260):
    """İki ağ kesişiyorsa: birinin köşeleri ötekinin içinde ne kadar derinde (cm). Ortak kutu içindeki köşelerden örnekler."""
    en = 0.0
    for v, bvh in ((a_v, bvh_b), (b_v, bvh_a)):
        m = np.all((v >= lo - 0.05) & (v <= hi + 0.05), axis=1)
        idx = np.nonzero(m)[0]
        if len(idx) > en_cok:
            idx = idx[:: max(1, len(idx) // en_cok)]
        for i in idx:
            q = Vector(v[i])
            loc, nor, _, dist = bvh.find_nearest(q, 1.5)
            if loc is not None and dist > en and (q - loc).dot(nor) < 0 and icinde(bvh, q, -nor):
                en = dist
    return en


def kenar_noktalari(v, polys, ks, lo, hi, en_cok=400):
    """Kesişen yüzlerin kenarları üstünde 0,8 mm aralıklı noktalar (ortak kutu içinde)."""
    out, gor = [], set()
    for k in ks:
        f = polys[k]
        for a, b in zip(f, tuple(f[1:]) + (f[0],)):
            e = (min(a, b), max(a, b))
            if e in gor:
                continue
            gor.add(e)
            pa, pb = v[a], v[b]
            dl = pb - pa
            t0, t1 = 0.0, 1.0
            for i in range(3):                       # kenarı ortak kutuya kırp
                if abs(dl[i]) < 1e-9:
                    if pa[i] < lo[i] or pa[i] > hi[i]:
                        t0, t1 = 1.0, 0.0
                    continue
                u0, u1 = sorted(((lo[i] - pa[i]) / dl[i], (hi[i] - pa[i]) / dl[i]))
                t0, t1 = max(t0, u0), min(t1, u1)
            if t0 >= t1:
                continue
            n = max(2, int(np.linalg.norm(dl) * (t1 - t0) / .08) + 1)
            out.append(pa + dl * np.linspace(t0, t1, n)[:, None])
    if not out:
        return np.zeros((0, 3))
    out = np.vstack(out)
    return out[:: max(1, len(out) // en_cok)]


def carp(m, d, s, bvh_m=None):
    """m parçası d kadar kaymışken s'ye girme derinliği (cm); kutular ayrıksa 0."""
    lo, hi = np.maximum(m.lo + d, s.lo), np.minimum(m.hi + d, s.hi)
    if np.any(lo > hi):
        return 0.0, bvh_m
    if bvh_m is None:
        bvh_m = m.kaymis(d) if np.any(d) else m.bvh
    ust = bvh_m.overlap(s.bvh)
    if not ust:
        return 0.0, bvh_m
    v = m.v + d
    dp = derinlik(bvh_m, v, s.bvh, s.v, lo, hi)
    if dp <= TOL:                                    # ince bir kol bir levhayı boydan boya keserse hiçbir KÖŞE içeride kalmaz: kesişen yüzlerin kenarlarına da bak
        dp = max(dp, derinlik(bvh_m, kenar_noktalari(v, m.polys, {a for a, _ in ust}, lo, hi), s.bvh, kenar_noktalari(s.v, s.polys, {b for _, b in ust}, lo, hi), lo, hi, 400))
    return dp, bvh_m


# ---------------------------------------------------------------- montaj sırasını oynat
MOD = MJ['moduller']
MOD_OF = {n: m for m, d in MOD.items() for n in d['dugum']}
ADIMLAR = [a for a in MJ['adimlar'] if a['bolum'] == 'montaj']
TASINAN = {it['modul'] for a in ADIMLAR for it in a['alt'] if it['tur'] == 'tasi' and not it.get('ters')}
SONUC = {k: [] for k in ('tutunma', 'tutucu_aralik', 'yol', 'ic_ice', 'alet', 'eksiksiz', 'kablo', 'hareket', 'kopuk', 'lastik', 'kit_yol', 'kit_ic_ice', 'kit_alet')}
# Hazır alınan şasi kiti: 'hazir' aşamalı tutucuların parçaları + şasi tabanı. Kitin kendi iç parçaları arasındaki yol / alet / iç içelik
# ayrı 'kit' başlığında bilgi olarak yazılır (kit fabrikada monte gelir, ölçüleri bizim değil); bizim parçamızla kit arası hata kalır.
TUT_BAG = {t['id']: t for t in BAG.get('tutucular', [])}
KIT = {t['parca'] for t in BAG.get('tutucular', []) if t.get('asama') == 'hazir'}
KIT |= {d.get('taban') for m, d in BAG.get('moduller', {}).items() if not d.get('baglandigi') and KIT}
CIFT = {}                                             # {parça, karşı} → o çifti birleştiren tutucular
for _t in BAG.get('tutucular', []):
    CIFT.setdefault(frozenset((_t.get('parca'), _t.get('karsi'))), []).append(_t)
GECME_TUR = ('gecme', 'pim')                          # ekseninde kayarak oturan birleşimler
OPSIYON = BAG.get('opsiyon') or {}
SAYI = {}


def hata(olcut, adim, **kw):
    SONUC[olcut].append(dict(adim=adim, **kw))


def adim_ad(a):
    return '%s (%d. adım: %s)' % (a['id'], ADIMLAR.index(a) + 1, a['baslik'])


class Durum:
    def __init__(self):
        self.yer = {}          # düğüm → konduğu adım sırası
        self.ust = {m: d.get('ust') for m, d in MOD.items() if m not in TASINAN and d.get('ust')}
        self.tut = []          # takılmış tutucular
        self.uc = {}           # (kablo, uç) → dict(durum, parca, p, park, dugum)

    def kok(self, m):
        g = set()
        while m in self.ust and m not in g:
            g.add(m)
            m = self.ust[m]
        return m

    def kok_of(self, n):
        m = MOD_OF.get(n)
        return self.kok(m) if m else None


def dondur(v, merkez, eksen, derece):
    """Noktaları (N×3, Blender çerçevesi) merkez çevresinde eksen ekseninde döndürür (Rodrigues)."""
    k = np.array(eksen, dtype=np.float64)
    k /= (np.linalg.norm(k) or 1)
    a = math.radians(derece)
    r = v - merkez
    return merkez + r * math.cos(a) + np.cross(k, r) * math.sin(a) + np.outer(r @ k, k) * (1 - math.cos(a))


def _v3(v, yoksa=(0, 0, 0)):
    """None → yoksa; liste ya da numpy dizisi → olduğu gibi ('or' numpy dizisinde çöker)."""
    return yoksa if v is None else v


def poz_uygula(m, q):
    """Oturmuş parçaya göre poz: merkez çevresinde eksen / aci dönüşü, sonra d ötelemesi. q None = oturmuş hâl."""
    if not q:
        return m
    v = dondur(m.v, np.array(B(_v3(q.get('merkez')))), _v3(q.get('eksen'), (1, 0, 0)), q.get('aci', 0)) if q.get('aci') else m.v
    return Parca(m.ad, v + np.array(_v3(q.get('d')), dtype=np.float64), m.polys)


def yol_pozlu(a, it, ns, duran, etiket):
    """Dönmeli yol (it['yol']: dıştan içe pozlar, sonuncudan sonra oturmuş hâl). Her poz ve aralarındaki örnekler
    (≤ 2,5 mm öteleme, ≤ 2° dönüş adımı) durana karşı denetlenir; eşik düz yoldakiyle aynı."""
    ns = [n for n in ns if n in P and not KABLO_RX.match(n)]
    duran = [P[n] for n in duran if n in P and not KABLO_RX.match(n)]
    pozlar = list(it['yol']) + [dict(d=[0, 0, 0], aci=0)]
    kotu, icice = {}, {}
    for n in ns:
        for s in duran:
            d0, _ = carp(P[n], np.zeros(3), s)
            if d0 > TOL:
                icice[(n, s.ad)] = d0
    ornek = 0
    for qa, qb in zip(pozlar, pozlar[1:]):
        da, db = np.array(_v3(qa.get('d')), dtype=np.float64), np.array(_v3(qb.get('d')), dtype=np.float64)
        aa, ab = qa.get('aci', 0), qb.get('aci', 0)
        ref = qa if qa.get('aci') else qb
        adim = max(2, int(math.ceil(max(np.linalg.norm(da - db) / 0.25, abs(aa - ab) / 2.0))) + 1)
        for i in range(adim):
            f = i / (adim - 1)
            q = dict(d=da + (db - da) * f, aci=aa + (ab - aa) * f, eksen=ref.get('eksen'), merkez=ref.get('merkez'))
            if f == 1 and qb is pozlar[-1]:
                break
            ornek += 1
            for n in ns:
                m = poz_uygula(P[n], q)
                for s in duran:
                    if np.any(np.maximum(m.lo, s.lo) > np.minimum(m.hi, s.hi)):
                        continue
                    if abs(q['aci']) <= max([g.get('yay_aci', 0) for g in CIFT.get(frozenset((n, s.ad)), ())] or [0]):
                        continue                      # yaylı mandal: tutucu kaydındaki yay_aci'ye kadar esneyerek geçer (açılma payı: pil_yol_test 4)
                    dp, _ = carp(m, np.zeros(3), s)
                    if dp > max(TOL, icice.get((n, s.ad), 0) + TOL) and dp > kotu.get((n, s.ad), (0, 0))[0]:
                        kotu[(n, s.ad)] = (dp, float(np.linalg.norm(q['d'])), q['aci'])
    SAYI['pozlu_yol_ornek'] = SAYI.get('pozlu_yol_ornek', 0) + ornek
    for (n, s), d0 in sorted(icice.items(), key=lambda x: -x[1]):
        if not CIFT.get(frozenset((n, s))) and not (n in KIT and s in KIT):
            hata('yol', a['id'], alt=etiket, parca=n, engel=s, derinlik_mm=round(d0 * 10, 2), yolda_cm=0, oturus=True,
                 neden='%s oturduğu yerde %s parçasının %.1f mm içinde; aralarında geçme / pim / yapıştırma kaydı yok' % (n, s, d0 * 10))
    for (n, s), (dp, k, ac) in sorted(kotu.items(), key=lambda x: -x[1][0]):
        hata('yol', a['id'], alt=etiket, parca=n, engel=s, derinlik_mm=round(dp * 10, 2), yolda_cm=round(k, 2), aci=round(ac, 1),
             neden='%s, dönmeli yolunda (yerine %.1f cm kala, %.0f° eğikken) %s parçasına %.1f mm giriyor' % (n, k, ac, s, dp * 10))


def kapak_ac(a, it, D):
    """Menteşeli kapak açılır (ya da kapanır): düğümler menteşe ekseninde döner ve o pozda kalır; açılırken dört ara açıda durana girmemeli."""
    me = it['mentese']
    ns = [n for n in it['dugum'] if n in P or n in ACIK]
    if it.get('kapat'):
        for n in ns:
            if n in ACIK:
                P[n] = ACIK.pop(n)
        return
    mk = np.array(B(me['p']))
    kk = {D.kok_of(n) for n in ns}
    duran = [P[n] for n in D.yer if n in P and n not in ns and D.kok_of(n) in kk and not KABLO_RX.match(n)]
    kotu = {}
    for f in (0.25, 0.5, 0.75, 1.0):
        for n in ns:
            if KABLO_RX.match(n):
                continue
            m = Parca(n, dondur(P[n].v, mk, me['eksen'], me['aci'] * f), P[n].polys)
            for s in duran:
                if np.any(np.maximum(m.lo, s.lo) > np.minimum(m.hi, s.hi)):
                    continue
                dp, _ = carp(m, np.zeros(3), s)
                d0, _ = carp(P[n], np.zeros(3), s)
                if dp > max(TOL, d0 + TOL) and dp > kotu.get((n, s.ad), (0, 0))[0]:
                    kotu[(n, s.ad)] = (dp, me['aci'] * f)
    for (n, s), (dp, ac) in sorted(kotu.items(), key=lambda x: -x[1][0]):
        hata('yol', a['id'], alt=it['ad'], parca=n, engel=s, derinlik_mm=round(dp * 10, 2), yolda_cm=0, aci=round(ac, 1),
             neden='%s, %.0f° açılırken %s parçasına %.1f mm giriyor' % (n, abs(ac), s, dp * 10))
    for n in ns:
        if n in P and n not in ACIK:
            ACIK[n] = P[n]
            P[n] = Parca(n, dondur(P[n].v, mk, me['eksen'], me['aci']), P[n].polys)


ACIK = {}                                             # açık duran kapak düğümü → kapalı hâli


def yon_of(it, n):
    if n in (it.get('yonler') or {}):
        return np.array(it['yonler'][n], dtype=np.float64)
    y = list(it.get('yon') or (0, 0, 8))
    if it.get('ayna') and n in P and (P[n].lo[0] + P[n].hi[0]) / 2 < 0:
        y[0] = -y[0]
    return np.array(y, dtype=np.float64)


def yol_adimlari(boy):
    ks = [0.05, 0.1, 0.18]
    x = 0.3
    while x < boy:
        ks.append(x)
        x += 0.25
    return ks + [boy]


def yol_tara(ns, y, duran, icice):
    """ns düğümleri y kadar uzaktan yerine gelirken durana en derin girişler: {(n, s): (derinlik, yolda)}."""
    kotu = {}
    boy = float(np.linalg.norm(y))
    if boy < 1e-6:
        return kotu
    e = y / boy
    glo = np.min([P[n].lo for n in ns], 0)
    ghi = np.max([P[n].hi for n in ns], 0)
    aday = [s for s in duran if not np.any(np.maximum(glo + np.minimum(y, 0), s.lo) > np.minimum(ghi + np.maximum(y, 0), s.hi))]
    if not aday:
        return kotu
    serbest = {}                                      # (n, s) → geçmenin kendi ekseninde serbest olduğu yol (cm); None = eksende değil
    for n in ns:
        for s in aday:
            gs = [g for g in CIFT.get(frozenset((n, s.ad)), ()) if g.get('tur') in GECME_TUR]
            if not gs:
                continue
            en = None
            for g in gs:
                ge = np.array(g.get('eksen') or (0, 0, 1), dtype=np.float64)
                ge /= (np.linalg.norm(ge) or 1)
                if abs(float(ge.dot(e))) > 0.97:        # takılış yönü geçmenin ekseninde: iki parçanın eksendeki ortak boyu kadar serbest
                    pa, pb = P[n].v @ ge, s.v @ ge
                    en = max(en or 0, max(0.0, min(pa.max(), pb.max()) - max(pa.min(), pb.min())) + 0.05)
            serbest[(n, s.ad)] = en
    for k in yol_adimlari(boy):
        d = e * k
        for n in ns:
            m = P[n]
            bm = None
            for s in aday:
                if (n, s.ad) in serbest:
                    if serbest[(n, s.ad)] is not None and k <= serbest[(n, s.ad)]:
                        continue                        # geçme: kendi ekseninde, kendi derinliğince
                    esik = TOL                          # eksen dışı ya da derinlikten sonra: oturuş payı yok
                else:
                    esik = max(TOL, icice.get((n, s.ad), 0) + TOL)
                dp, bm = carp(m, d, s, bm)
                if dp > esik and dp > kotu.get((n, s.ad), (0, 0))[0]:
                    kotu[(n, s.ad)] = (dp, k)
    return kotu


YON_ARA = bool(os.environ.get('BAT_TEST_YON'))
_R = 0.7071
ADAY_YON = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1), (_R, 0, _R), (-_R, 0, _R), (0, _R, _R), (0, -_R, _R),
            (_R, 0, -_R), (-_R, 0, -_R), (0, _R, -_R), (0, -_R, -_R), (_R, _R, 0), (-_R, _R, 0), (_R, -_R, 0), (-_R, -_R, 0)]


def yon_ara(a, etiket, ns, y, duran, icice):
    """Yardımcı (BAT_TEST_YON=1): takılışı engelli alt adım için 18 yönü dener; serbest olanları yazar. Sonucu değiştirmez."""
    boy = float(np.linalg.norm(y))
    ek = []
    for n in ns:
        for g in BAG.get('tutucular', []):
            if g.get('parca') == n and g.get('eksen'):
                ge = np.array(g['eksen'], dtype=np.float64)
                ek.append(tuple(-ge / (np.linalg.norm(ge) or 1)))
    sonuc = []
    for c in list(dict.fromkeys(ek)) + ADAY_YON:
        k = yol_tara(ns, np.array(c) * max(boy, 8.0), duran, icice)
        en = max([v[0] for v in k.values()], default=0)
        sonuc.append((round(en * 10, 1), tuple(round(x, 2) for x in c), max(k, key=lambda q: k[q][0])[1] if k else ''))
    sonuc.sort()
    print('YON %s | %s | %s… şimdi %s → %s' % (a['id'], etiket, ','.join(ns[:3]), tuple(np.round(y, 1)), ' ; '.join('%s %.1fmm %s' % (c, d, s) for d, c, s in sonuc[:4])))


def yol_olc(a, it, hareketli, duran, etiket):
    """hareketli: [(düğüm, yon vektörü)] ; duran: [düğüm]. En derin girişi çift başına raporlar."""
    hareketli = [(n, y) for n, y in hareketli if n in P and not KABLO_RX.match(n)]
    duran = [P[n] for n in duran if n in P and not KABLO_RX.match(n)]
    if not hareketli or not duran:
        return
    kotu, icice = {}, {}
    # oturmuş hâl
    for n, y in hareketli:
        m = P[n]
        for s in duran:
            d0, _ = carp(m, np.zeros(3), s)
            if d0 > TOL:
                icice[(n, s.ad)] = d0
    gruplar = {}
    for n, y in hareketli:
        gruplar.setdefault(tuple(np.round(y, 4)), []).append(n)
    for y, ns in gruplar.items():
        kotu.update(yol_tara(ns, np.array(y), duran, icice))
        if YON_ARA and any(not (n in KIT and s in KIT) for (n, s) in kotu if n in ns):
            yon_ara(a, etiket, ns, np.array(y), duran, icice)
    for (n, s), d0 in sorted(icice.items(), key=lambda x: -x[1]):
        kit = n in KIT and s in KIT
        bagli = [g['id'] for g in CIFT.get(frozenset((n, s)), ())]
        if kit:
            hata('kit_ic_ice', a['id'], alt=etiket, parca=n, engel=s, derinlik_mm=round(d0 * 10, 2), neden='%s ↔ %s oturduğu yerde %.1f mm iç içe' % (n, s, d0 * 10))
        elif bagli:                                   # birleştirilen çift (yuva deliği modellenmemiş soket, pim, yapıştırma): bilgi
            hata('ic_ice', a['id'], alt=etiket, parca=n, engel=s, derinlik_mm=round(d0 * 10, 2), tutucu=bagli)
        else:                                         # aralarında birleşim kaydı olmayan iki parça aynı yeri kaplıyor: takılamaz
            hata('yol', a['id'], alt=etiket, parca=n, engel=s, derinlik_mm=round(d0 * 10, 2), yolda_cm=0, oturus=True,
                 neden='%s oturduğu yerde %s parçasının %.1f mm içinde; aralarında geçme / pim / yapıştırma kaydı yok' % (n, s, d0 * 10))
    for (n, s), (dp, k) in sorted(kotu.items(), key=lambda x: -x[1][0]):
        kit = n in KIT and s in KIT
        hata('kit_yol' if kit else 'yol', a['id'], alt=etiket, parca=n, engel=s, derinlik_mm=round(dp * 10, 2), yolda_cm=round(k, 2),
             neden='%s, yerine %.1f cm kala %s parçasına %.1f mm giriyor' % (n, k, s, dp * 10))


SILINDIR = None


def alet_olc(a, it, t, duran, zemin):
    if t.get('tur') != 'vida' or not t.get('p'):
        return
    p, e = B(t['p']), Vector(t.get('e') or (0, 0, 1))
    if e.length < 1e-6:
        return
    e.normalize()
    u = e.orthogonal().normalized()
    w = e.cross(u)
    a0, a1 = p + e * VIDA_BAS, p + e * (VIDA_BAS + ALET_BOY)
    vs, polys, N = [], [], 12
    for c in (a0, a1):
        for i in range(N):
            ang = 2 * math.pi * i / N
            vs.append(tuple(c + (u * math.cos(ang) + w * math.sin(ang)) * ALET_R))
    for i in range(N):
        j = (i + 1) % N
        polys.append((i, j, N + j, N + i))
    polys.append(tuple(range(N)))
    polys.append(tuple(range(2 * N - 1, N - 1, -1)))
    sil = BVHTree.FromPolygons(vs, polys)
    sv = np.array(vs)
    slo, shi = sv.min(0), sv.max(0)
    engel = []
    for n in duran:
        if n == t.get('dugum') or n not in P or KABLO_RX.match(n):
            continue
        s = P[n]
        if np.any(np.maximum(slo, s.lo) > np.minimum(shi, s.hi)):
            continue
        h = s.bvh.ray_cast(a0, e, ALET_BOY)
        if h[0] is not None:
            engel.append((h[3], n))
        elif sil.overlap(s.bvh):
            # ilk değdiği yer: eksen çevresindeki 6 ışının en kısası
            ds = [s.bvh.ray_cast(a0 + (u * math.cos(k) + w * math.sin(k)) * ALET_R * 0.98, e, ALET_BOY)[3] for k in (0, 1.05, 2.09, 3.14, 4.19, 5.24)]
            ds = [x for x in ds if x is not None]
            engel.append((min(ds) if ds else 0.0, n))
    if zemin is not None and a1.z < zemin - 1e-6 and e.z < -0.2:
        engel.append(((zemin - a0.z) / e.z if e.z else 0, 'zemin'))
    if engel:
        engel.sort()
        d, n = engel[0]
        kit = TUT_BAG.get(t['id'], {}).get('asama') == 'hazir' and (n in KIT or n == 'zemin')
        hata('kit_alet' if kit else 'alet', a['id'], alt=it['ad'], vida=t['id'], engel=n, acik_mm=round(max(d, 0) * 10, 1),
             neden='%s vidasının ekseninde %.0f mm sonra %s var (gereken ≥ 80 mm)' % (t['id'], max(d, 0) * 10, n))


ALTLIK_YUKSEK = {'teker': 0.0, 'takoz': 8.0, 'kizak': 10.0, 'sehpa': 6.0}


def zemin_of(a, D):
    if a['altlik'] not in ALTLIK_YUKSEK:
        return None                                   # küçük modül: elde çevrilir
    ns = [n for n in D.yer if n in P and D.kok_of(n) in {D.kok(m) for m in a['sahne']}]
    return (min(P[n].lo[2] for n in ns) if ns else 0.0) - ALTLIK_YUKSEK[a['altlik']]


def uc_kontrol(a, D, kab, u, e, etiket):
    dn = MJ['kablolar'].get(kab, {}).get('dugum') or []
    kk = D.kok_of(dn[0]) if dn else None
    if e['durum'] == 'takili':
        if not e.get('parca'):
            return
        if e['parca'] not in D.yer:
            hata('kablo', a['id'], alt=etiket, kablo=kab, uc=u, neden='%s kablosunun %s ucu takılı deniyor ama %s henüz yerinde değil' % (kab, u, e['parca']))
        elif D.kok_of(e['parca']) != kk:
            hata('kablo', a['id'], alt=etiket, kablo=kab, uc=u, neden='%s: %s ucu başka bir kökteki parçaya (%s) takılı; kablo iki ayrı parçayı bağlıyor' % (kab, u, e['parca']))
        elif e.get('p') and e['parca'] in P:
            loc = P[e['parca']].bvh.find_nearest(B(e['p']), 50)
            if loc[0] is not None and loc[3] > 0.5:
                hata('kablo', a['id'], alt=etiket, kablo=kab, uc=u, uzak_mm=round(loc[3] * 10, 1),
                     neden='%s: %s ucu %s parçasından %.0f mm uzakta; fiş soketine değmiyor' % (kab, u, e['parca'], loc[3] * 10))
    elif e['durum'] == 'park' and e.get('bant'):
        return                                                       # tezgâhta takılan kuyruk kablosu: boş ucu modüle bantlanır (adımın adında yazar)
    elif e['durum'] == 'park':
        if not e.get('p'):
            hata('kablo', a['id'], alt=etiket, kablo=kab, uc=u, neden='%s: %s ucunun yeri veride yok (nokta 0,0,0); park klipsi ölçülemedi' % (kab, u))
            return
        q = B(e['p']) + Vector(e.get('park') or (0, 0, 0))
        en = None
        for n in D.yer:
            if KLIPS_RX.match(n) and n in P and D.kok_of(n) == kk:
                loc = P[n].bvh.find_nearest(q, 3.0)
                if loc[0] is not None and (en is None or loc[3] < en):
                    en = loc[3]
        if en is None:
            hata('kablo', a['id'], alt=etiket, kablo=kab, uc=u, neden='%s: %s ucu parkta bekliyor ama 30 mm içinde takılı bir klips yok; uç boşta sarkar' % (kab, u))
    else:
        hata('kablo', a['id'], alt=etiket, kablo=kab, uc=u, neden='%s: %s ucunun durumu tanımsız (%s)' % (kab, u, e['durum']))


def oynat():
    D = Durum()
    sayac = {}
    yerlesen_adim = {}
    for ai, a in enumerate(ADIMLAR):
        olc = not YALNIZ or a['id'] in YALNIZ
        zemin = None
        bu_adim = []
        for it in a['alt']:
            tur = it['tur']
            if it.get('ters'):
                continue
            if tur == 'kur':
                ns = [n for n in it['dugum']]
                for n in ns:
                    sayac[n] = sayac.get(n, 0) + 1
                    yerlesen_adim.setdefault(n, a['id'])
                if olc:
                    kokler = {D.kok_of(n) for n in ns}
                    for kk in kokler:
                        duran = [n for n in D.yer if D.kok_of(n) == kk]
                        if it.get('yol'):
                            yol_pozlu(a, it, [n for n in ns if D.kok_of(n) == kk], duran, it['ad'])
                        else:
                            yol_olc(a, it, [(n, yon_of(it, n)) for n in ns if D.kok_of(n) == kk], duran, it['ad'])
                for n in ns:
                    D.yer[n] = ai
                    bu_adim.append(n)
            elif tur == 'tasi':
                m = it['modul']
                agac = {x for x in MOD if D.kok(x) == D.kok(m)}
                hareketli = [n for n in D.yer if MOD_OF.get(n) in agac]
                hk = D.kok(it['hedef'])
                duran = [n for n in D.yer if D.kok_of(n) == hk and MOD_OF.get(n) not in agac]
                if olc:
                    y = np.array(it['yon'], dtype=np.float64)
                    yol_olc(a, it, [(n, y) for n in hareketli], duran, it['ad'])
                D.ust[m] = it['hedef']
                bu_adim += hareketli
                for x in it.get('yolda', []):            # modül eldeyken takılan fişler: oturunca yerinde olmalı
                    e = D.uc.get((x['kablo'], x['uc']))
                    if not e:
                        hata('kablo', a['id'], alt=it['ad'], kablo=x['kablo'], uc=x['uc'], neden='%s: yatırılmamış kablonun fişi takılıyor' % x['kablo'])
                        continue
                    e['durum'] = 'takili'
                    uc_kontrol(a, D, x['kablo'], x['uc'], e, it['ad'])
            elif tur == 'ac' and it.get('mentese'):
                if olc or True:
                    kapak_ac(a, it, D)
            elif tur == 'kablo':
                for k in it['kablolar']:
                    for n in k['dugum']:
                        sayac[n] = sayac.get(n, 0) + 1
                        yerlesen_adim.setdefault(n, a['id'])
                        D.yer[n] = ai
                    for u, e in k['uclar'].items():
                        D.uc[(k['ad'], u)] = dict(e)
                        uc_kontrol(a, D, k['ad'], u, e, it['ad'])
            elif tur == 'fis':
                for x in it['uclar']:
                    e = D.uc.get((x['kablo'], x['uc']))
                    if not e:
                        hata('kablo', a['id'], alt=it['ad'], kablo=x['kablo'], uc=x['uc'], neden='%s: yatırılmamış kablonun fişi takılıyor' % x['kablo'])
                        continue
                    e['durum'] = 'takili'
                    uc_kontrol(a, D, x['kablo'], x['uc'], e, it['ad'])
            # tutucular (kur / tasi içinde ya da vida alt adımında)
            for t in it.get('tutucular', []):
                if t.get('dugum'):
                    sayac[t['dugum']] = sayac.get(t['dugum'], 0) + 1
                    yerlesen_adim.setdefault(t['dugum'], a['id'])
                if olc and t.get('tur') == 'vida':
                    if zemin is None:
                        zemin = (zemin_of(a, D),)
                    kk = D.kok_of(t['parca'])
                    alet_olc(a, it, t, [n for n in D.yer if D.kok_of(n) == kk], zemin[0])
                if t.get('dugum'):
                    D.yer[t['dugum']] = ai
                D.tut.append(t)
        # ---- adım sonu: tutunma
        kom = {}
        for t in D.tut:
            kom.setdefault(t['parca'], set()).add(t['karsi'])
            kom.setdefault(t['karsi'], set()).add(t['parca'])
        vida_d = {t.get('dugum') for t in D.tut}
        gor = {}

        def bagli(n):
            taban = MOD.get(D.kok_of(n), {}).get('taban')
            if taban not in gor:
                s, kuyruk = {taban}, [taban]
                while kuyruk:
                    for y in kom.get(kuyruk.pop(), ()):
                        if y not in s:
                            s.add(y)
                            kuyruk.append(y)
                gor[taban] = s
            return n in gor[taban], taban

        dusen = {}
        for n in dict.fromkeys(bu_adim):
            if KABLO_RX.match(n) or n in vida_d or n not in D.yer:
                continue
            ok, taban = bagli(n)
            if not ok:
                dusen.setdefault(taban, []).append(n)
        for taban, ns in dusen.items():
            hata('tutunma', a['id'], taban=taban, parcalar=ns, adet=len(ns),
                 neden='%d parça adım sonunda %s tabanına tutucu zinciriyle bağlı değil: %s' % (len(ns), taban, ', '.join(ns[:8]) + (' …' if len(ns) > 8 else '')))
        # ---- adım sonu: kablo uçları
        for (kab, u), e in D.uc.items():
            if e['durum'] == 'takili' and e.get('parca'):
                dn = MJ['kablolar'].get(kab, {}).get('dugum') or []
                if dn and e['parca'] in D.yer and D.kok_of(e['parca']) != D.kok_of(dn[0]):
                    hata('kablo', a['id'], kablo=kab, uc=u, neden='%s: adım sonunda %s ucu başka kökteki %s parçasına bağlı' % (kab, u, e['parca']))
    if ACIK:
        hata('yol', ADIMLAR[-1]['id'], neden='montaj bitti, açık bırakılan kapak var: %s' % ', '.join(sorted(ACIK)[:6]))
        for n in list(ACIK):
            P[n] = ACIK.pop(n)
    for (kab, u), e in D.uc.items():
        if e['durum'] != 'takili':
            hata('kablo', ADIMLAR[-1]['id'], kablo=kab, uc=u, neden='%s: montaj bitti, %s ucu hâlâ parkta (karşı parça: %s)' % (kab, u, e.get('parca')))
    # ---- eksiksiz
    for n in sorted(OBJ):
        c = sayac.get(n, 0)
        if c == 0:
            hata('eksiksiz', None, parca=n, neden='%s hiçbir montaj adımında yerine konmuyor' % n)
        elif c > 1:
            hata('eksiksiz', yerlesen_adim[n], parca=n, neden='%s %d kez yerine konuyor' % (n, c))
    for n in sorted(sayac):
        if n not in OBJ:
            hata('eksiksiz', yerlesen_adim[n], parca=n, neden='%s kılavuzda var, modelde yok' % n)
    SAYI.update(dugum=len(OBJ), yerlesen=len([n for n in OBJ if sayac.get(n)]), tutucu=len(D.tut), kablo=len({k for k, _ in D.uc}))
    return D


def tutucu_aralik(D):
    """Her tutucunun noktasında iki parça arası: sırayla en yakın nokta izdüşümü (yerel en kısa aralık)."""
    for t in BAG.get('tutucular', []):
        a, b = P.get(t.get('parca')), P.get(t.get('karsi'))
        if not a or not b:
            hata('tutucu_aralik', None, tutucu=t.get('id'), neden='%s: %s ya da %s modelde yok' % (t.get('id'), t.get('parca'), t.get('karsi')))
            continue
        q = B(t.get('arayuz') or t['nokta'])              # uzun gövdeli vida: baş değil, iki parçanın birleştiği düzlem
        ua, ub = a.bvh.find_nearest(q, 100), b.bvh.find_nearest(q, 100)
        qa, qb = ua[0], ub[0]
        for _ in range(6):
            qb = b.bvh.find_nearest(qa, 100)[0]
            qa = a.bvh.find_nearest(qb, 100)[0]
        ar = (qa - qb).length
        uzak = max(ua[3], ub[3])
        if ar > TOL:
            hata('tutucu_aralik', None, tutucu=t['id'], aralik_mm=round(ar * 10, 2),
                 neden='%s (%s): %s ↔ %s arası %.1f mm (≤ 0,3 olmalı)' % (t['id'], t.get('tur'), t['parca'], t['karsi'], ar * 10))
        elif uzak > 1.0:
            hata('tutucu_aralik', None, tutucu=t['id'], uzak_mm=round(uzak * 10, 1),
                 neden='%s: tutucu noktası parçalardan %.0f mm uzakta (nokta yanlış yerde)' % (t['id'], uzak * 10))
    takili = {t['id'] for t in D.tut}
    eksik = [t['id'] for t in BAG.get('tutucular', []) if t['id'] not in takili]
    if eksik:
        hata('tutunma', None, tutucular=eksik, adet=len(eksik), neden='%d tutucu hiçbir adımda takılmıyor: %s' % (len(eksik), ', '.join(eksik[:10])))


KONTROL_OPS = dict(fin='yuzgec_servo', airbrake='hava_freni', shield='kalkan')
KONTROL = ['fin', 'airbrake', 'shield', 'hood_nose', 'hood_mid', 'hood_deck', 'rear_service', 'charge_flap']


def hareket():
    k = bpy.data.objects.get('BAT_Kontrol')
    if not k:
        hata('hareket', None, neden='BAT_Kontrol nesnesi yok; hareket ölçülemedi')
        return
    dg = bpy.context.evaluated_depsgraph_get()
    olculen = []
    atla = []
    for ad in KONTROL:
        if ad not in k.keys():
            continue
        if ad in KONTROL_OPS and not OPSIYON.get(KONTROL_OPS[ad]):
            atla.append(ad)                               # opsiyon kapalı: parça sabit ya da yok, hareket beklenmez
            continue
        olculen.append(ad)
        kotu = {}
        oynayan = set()
        for v in (0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875, 1.0):
            k[ad] = v
            k.update_tag()
            bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get()
            yeni = {}
            for n, o in OBJ.items():
                if n not in P:
                    continue
                M = np.array(o.evaluated_get(dg).matrix_world)
                v0 = P[n].v
                if len(v0) and not np.allclose(M, np.array(o.matrix_world), atol=1e-7):
                    pass
                vv, polys = geo(o, dg)
                if len(vv) == len(v0) and np.abs(vv - v0).max() > 1e-4:
                    yeni[n] = Parca(n, vv, polys)
            oynayan |= set(yeni)
            for n, m in yeni.items():
                if KABLO_RX.match(n) and not re.search(r'X7|kaput', n):
                    continue
                for sn, s in P.items():
                    if sn == n or KABLO_RX.match(sn):
                        continue
                    s2 = yeni.get(sn, s)
                    if sn in yeni and sn < n:
                        continue
                    lo, hi = np.maximum(m.lo, s2.lo), np.minimum(m.hi, s2.hi)
                    if np.any(lo > hi) or not m.bvh.overlap(s2.bvh):
                        continue
                    dp = derinlik(m.bvh, m.v, s2.bvh, s2.v, lo, hi)
                    d0, _ = carp(P[n], np.zeros(3), P[sn])
                    if dp > max(TOL, d0 + TOL) and dp > kotu.get((n, sn), (0, 0))[0]:
                        kotu[(n, sn)] = (dp, v)
        k[ad] = 0.0
        k.update_tag()
        bpy.context.view_layer.update()
        if not oynayan:
            hata('hareket', None, kontrol=ad, neden='%s: kontrol değişince hiçbir parça oynamıyor (rig bağlı değil)' % ad)
        for (n, sn), (dp, v) in sorted(kotu.items(), key=lambda x: -x[1][0]):
            hata('hareket', None, kontrol=ad, parca=n, engel=sn, derinlik_mm=round(dp * 10, 2), konum=v,
                 neden='%s = %.2f iken %s, %s parçasına %.1f mm giriyor' % (ad, v, n, sn, dp * 10))
    SAYI['hareket_kontrol'] = olculen
    SAYI['hareket_opsiyon_kapali'] = atla


# ---------------------------------------------------------------- bile bile bozma (test testi)
def kir():
    """BAT_TEST_KIR=tutucu:<id ön eki> | kablo:<ad> | yol:<adım>:<düğüm> | alet:<tutucu> | dugum:<ad> | kaydir:<düğüm>:<dx>,<ds>,<dz> | kopuk:<nesne> | lastik:<nesne>"""
    if not KIR:
        return
    tur, _, arg = KIR.partition(':')
    if tur == 'tutucu':                      # bir tutucuyu sıradan çıkar → parça tutunmamalı
        for a in ADIMLAR:
            for it in a['alt']:
                if 'tutucular' in it:
                    it['tutucular'] = [t for t in it['tutucular'] if not t['id'].startswith(arg)]
    elif tur == 'kablo':                     # bir ucu boşta bırak
        for a in ADIMLAR:
            for it in a['alt']:
                if it['tur'] == 'fis':
                    it['uclar'] = [x for x in it['uclar'] if x['kablo'] != arg]
    elif tur == 'yol':                       # bir parçayı takılışın tersinden (içinden geçerek) getir
        aid, n = arg.split(':')
        for a in ADIMLAR:
            if a['id'] == aid:
                for it in a['alt']:
                    if n in it.get('dugum', []) and it['tur'] in ('kur', 'tasi'):
                        it['yon'] = [-c for c in it['yon']]
    elif tur == 'alet':                      # vidayı ters yüzden sık
        for a in ADIMLAR:
            for it in a['alt']:
                for t in it.get('tutucular', []):
                    if t['id'].startswith(arg):
                        t['e'] = [-c for c in t['e']]
    elif tur == 'dugum':                     # bir düğümü kılavuzdan sil
        for a in ADIMLAR:
            for it in a['alt']:
                if it['tur'] == 'kur':
                    it['dugum'] = [n for n in it['dugum'] if n != arg]
    elif tur == 'kaydir':                    # modelde bir parçayı yerinden oynat
        n, v = arg.split(':')
        d = np.array([float(c) for c in v.split(',')])
        P[n].v += d
        P[n].lo, P[n].hi, P[n]._bvh = P[n].lo + d, P[n].hi + d, None
    elif tur == 'kopuk':                     # tek baskının bir üyesini gövdesinden 3 cm ayır
        OBJ[arg].matrix_world.translation.z += 3
        bpy.context.view_layer.update()
    elif tur == 'lastik':                    # tekerin önündeki bir parçayı 5 mm geriye, lastiğe doğru it
        OBJ[arg].matrix_world.translation.y += .5
        bpy.context.view_layer.update()
    else:
        sys.exit('HATA: BAT_TEST_KIR tanınmadı: ' + KIR)
    print('BİLE BİLE BOZULDU:', KIR)


kir()
D = oynat()
tutucu_aralik(D)
if not YALNIZ:
    hareket()
    SAYI['baski'], _k = kopuk_ada.tara(OBJ, BAG.get('tutucular', []))
    for k_ in _k:
        hata('kopuk', None, **k_)
    _t = teker_pay.tara(OBJ)
    SAYI['lastik'] = len(_t)
    SAYI['lastik_en_az_mm'] = round(min((q_[0] for q_ in _t.values()), default=-99), 2)
    if len(_t) < 40 or {c_ for c_, _n in _t} != set(teker_pay.KOSE):      # tarama boş dönerse geçti sayılmasın
        hata('lastik', None, neden='lastik taraması eksik: %d çift' % len(_t))
    for (c_, n_), q_ in sorted(_t.items(), key=lambda w_: w_[1][0]):
        if q_[0] < teker_pay.PAY_MM:
            hata('lastik', None, parca=n_, neden='wheel_%s ↔ %s %.2f mm (direksiyon %+.2f, süspansiyon %.2f)' % (c_, n_, *q_[:3]), mm=round(q_[0], 2))

OLCUT = [('1 tutunma', ['tutunma', 'tutucu_aralik']), ('2 yol', ['yol']), ('3 alet', ['alet']), ('4 eksiksiz', ['eksiksiz']), ('5 kablo', ['kablo']), ('7 hareket', ['hareket']), ('8 kopuk', ['kopuk']), ('9 lastik', ['lastik'])]
ozet = {ad: dict(gecti=not any(SONUC[k] for k in ks), hata=sum(len(SONUC[k]) for k in ks)) for ad, ks in OLCUT}
cikti = dict(model=bpy.data.filepath, baglanti=BAG_YOL, montaj=P_MONTAJ, bozma=KIR or None, yalniz=sorted(YALNIZ) or None, sayi=SAYI,
             taslak='TAHMIN' in str(BAG.get('_durum', '')).upper(), ozet=ozet, gecti=all(o['gecti'] for o in ozet.values()), sure_s=round(time.time() - T0, 1),
             bilgi=dict(ic_ice=len(SONUC['ic_ice']), kit=dict(yol=len(SONUC['kit_yol']), ic_ice=len(SONUC['kit_ic_ice']), alet=len(SONUC['kit_alet']))), **SONUC)
os.makedirs(os.path.dirname(P_OUT), exist_ok=True)
with open(P_OUT + '.tmp', 'w', encoding='utf-8') as f:
    json.dump(cikti, f, ensure_ascii=False, indent=1)
os.replace(P_OUT + '.tmp', P_OUT)

AD = {a['id']: adim_ad(a) for a in ADIMLAR}
print('\n===== MONTAJ TESTİ (mimari-tur3 § 8) =====')
print('model %s · %d düğüm (%d yerleşti) · %d tutucu takıldı · %d kablo · %.0f sn%s' % (
    os.path.basename(bpy.data.filepath), SAYI.get('dugum', 0), SAYI.get('yerlesen', 0), SAYI.get('tutucu', 0), SAYI.get('kablo', 0), time.time() - T0,
    ' · BAĞLANTI VERİSİ TASLAK (tahmini nokta / eksen)' if cikti['taslak'] else ''))
for ad, ks in OLCUT:
    hs = [h for k in ks for h in SONUC[k]]
    print('%-11s %s' % (ad, 'GEÇTİ' if not hs else 'KALDI  %d hata' % len(hs)))
    for h in hs[:12]:
        print('     %s%s' % (('[%s] ' % AD.get(h['adim'], h['adim'])) if h.get('adim') else '', h['neden']))
    if len(hs) > 12:
        print('     … %d hata daha: %s' % (len(hs) - 12, P_OUT))
nk = sum(len(SONUC[k]) for k in ('kit_yol', 'kit_ic_ice', 'kit_alet'))
if nk:
    print('kit (bilgi) hazır şasi kitinin kendi parçaları arasında: yol %d, oturuşta iç içe %d, alet %d (geçti sayılmaz, hata sayılmaz)' % (
        len(SONUC['kit_yol']), len(SONUC['kit_ic_ice']), len(SONUC['kit_alet'])))
    for h in (SONUC['kit_yol'] + SONUC['kit_alet'])[:4]:
        print('     [%s] %s' % (AD.get(h['adim'], h['adim']), h['neden']))
if SAYI.get('hareket_opsiyon_kapali'):
    print('bilgi       opsiyonu kapalı, hareketi ölçülmeyen: %s' % ', '.join(SAYI['hareket_opsiyon_kapali']))
if SONUC['ic_ice']:
    print('bilgi       birleştirilen çiftlerde oturuşta iç içe %d çift (yuva deliği modellenmemiş); en derini: %s' % (
        len(SONUC['ic_ice']), ', '.join('%s↔%s %.1f mm' % (h['parca'], h['engel'], h['derinlik_mm']) for h in sorted(SONUC['ic_ice'], key=lambda h: -h['derinlik_mm'])[:5])))
print('SONUÇ: %s → %s' % ('GEÇTİ' if cikti['gecti'] else 'KALDI', P_OUT))
sys.stdout.flush()
if not cikti['gecti']:
    os._exit(1)
