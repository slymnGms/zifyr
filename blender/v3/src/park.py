# -*- coding: utf-8 -*-
"""
10_Park: 12 park sensoru (gercek araclardaki dizilim): 4 on (F1..F4, soldan saga), 4 arka (R1..R4), her kosede bir
kose / yan sensoru (SFL, SFR, SRL, SRR).

Sensor: tampona gomme, gorunen yuzu O14,4 mm kapali (su gecirmez) ultrasonik donusturucu + arkasinda O16 mm surucu karti
(TUSS4470 sinifi analog on uc + kucuk MCU). 3 telli tek hatli arayuz: V+, GND, IO (tetik + yanki ayni hatta; sureyi bolge
karti olcer). Panel icindeki boy 11.6 mm. Belge: park-sensorleri.md.

Yerlesim govde.blend uzerine isin atilarak bulunur (yuzey noktasi + normal); cerceve halkasinin oturdugu daire ayni
panelde ve duzlemde mi, yariga / cama / LED'e mesafe, panel arkasindaki bosluk ve gorus konisi denetlenir.
Sonuclar: out/anchors.json -> park.{sensorler, config, koni, atesleme, delikler, soketler, denetim}.
"""
import math
import os

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import ortak as o
import demet
import moduller
import tasiyici
import tutucu as tt
from ortak import G, Q, X, Y, Z

o.MATDEF.update({
    'park_ring': dict(color=(0.006, 0.006, 0.007), rough=0.38),                 # cerceve halkasi: saten siyah
    'park_disc': dict(color=(0.030, 0.032, 0.037), rough=0.42),                 # donusturucu zari (govde renginde boyali aluminyum)
    'park_sil': dict(color=(0.05, 0.05, 0.055), rough=0.85),                    # silikon titresim yaligi
})

# ---------------------------------------------------------------------------- olculer (cm)
R_DISC = 0.72          # gorunen zar O14,4 mm (aday donusturucu PUI UTR-1440K-TT-R: O14,4 +-0,3 x 9)
R_SIL = 0.795          # silikon yalik disi: en buyuk govde (O14,7) + cepecevre 0,6 mm. Bosluk denetimi bunu kullanir
R_RING = 0.86          # cerceve halkasi dis O17.2 mm (1.6 mm genis ince halka)
RING_UP = 0.045        # halka yuzeyden 0.45 mm tasar (boya kalinligi duzeyi: "ayni hizada")
DISC_UP = 0.02         # zar halkadan 0.25 mm iceride
CAN_L = 0.90           # donusturucu govdesi O14,4 x 9 mm
R_PCB = 0.75           # surucu karti O15 mm (O16 onerisi F2'de IR tabancasina 0.3 mm giriyordu)
DEPTH = 1.16           # panel dis yuzeyinden kartin arkasina (panel ici <= 12 mm)
R_HOLE = 0.91          # govdede acilacak delik O18.2 mm: halka (O17.2) cepecevre 0.5 mm boslukla delikten gecer -> panel sensor sokulmeden cikar
MENZIL = (2.0, 150.0)  # istenen olcum araligi (cm); gercek kor bolge icin park-sensorleri.md
KONI_H, KONI_V = 35.0, 20.0

# ---------------------------------------------------------------------------- yerlesim
# ad: (panel, x, z, taraf). Isin -/+Y yonunde atilir: yuzey noktasi tam bu x ve z'de bulunur; yon yuzey normalidir.
# On sira V bandinin alt yuzunde, eski yariklarla ayni sirada; arka sira z 5.70 (eski arka yarigin yuksekligi icinde;
# 6.06 olamadi: yuzgec servosu z 6.22'den, hava freni besigi z 6.55'ten basliyor). Sag taraf sol tarafin aynasidir.
# 2026-12-22 (2. duzen): yanlar gercekten yana bakar, on / arka dortlu yelpaze. taraf 'yan' ise ikinci deger x degil s'dir
# (isin yandan atilir). Yuzey normali istenen bakisi vermiyorsa BAKIS'taki yaw kullanilir: sensor acili cerceveye (kama) oturur.
_SOL = {
    'F1': ('body_bumper_FL', 12.40, 3.30, 'on'),        # dis: tampon egrisine dik (dogal -28.5 -> kama ile -35)
    'F2': ('body_bumper_F', 4.90, 3.10, 'on'),          # ic: orta faset isik cizgisi + yarikla dolu, bu yuzden V yuzunde, kama ile -15 (-12'de govde tunel duvarina giriyor)
    'SFL': ('body_side_L', 22.20, 6.50, 'yan'),         # on yan: on tekerin arkasinda yan panelde; kama ile 8 derece one (-82; daha fazlasinda on camurluk kabartisi koniyi keser)
    'R1': ('body_bumper_RL', 13.20, 5.70, 'arka'),      # dis: pah yuzu (dogal 27.7 derece disari)
    'R2': ('body_bumper_RL', 7.00, 5.70, 'arka'),       # ic: servis kapagi flansi (x < 6.0) ile yuzgec servosu arasi; kama ile 10 derece disari
    'SRL': ('body_side_L', 33.50, 6.50, 'yan'),         # arka yan: arka tekerin onunde yan panelde; kama ile 15 derece arkaya (-105)
}
# istenen bakis (yaw; 0 = ileri, + sag, 180 = geri). Yazilmayanlar yuzey normaline bakar. Kama acisi <= 18 derece.
# Omuz paneli ve arka tampon yaninda halkanin sigacagi duz yuzey yok (teker yuvasi + kirisimlar): yan sensorler bu yuzden
# iki tekerin arasinda, yan panelin duz yuzunde; one / arkaya 15 derece kamayla aracin butun yanini gorurler.
BAKIS = {'F1': -35.0, 'F2': -15.0, 'R2': -170.0, 'SFL': -82.0, 'SRL': -105.0}
KAMA_MAKS = 18.0
_AYNA = {'F1': 'F4', 'F2': 'F3', 'SFL': 'SFR', 'R1': 'R4', 'R2': 'R3', 'SRL': 'SRR'}
# bolge kartindaki kanal sirasi. Dort yan sensor yan panellerin yayli pim kontagindan (L3L / L3R) ZONE_M'e gider.
ZONES = {'ZONE_F': ['F1', 'F2', 'F3', 'F4'], 'ZONE_M': ['SFL', 'SRL', 'SRR', 'SFR'], 'ZONE_R': ['R1', 'R2', 'R3', 'R4']}
# atesleme dilimleri (kanal numaralari): ayni dilimde yalniz konileri kesismeyen sensorler
#   dilim 0: F1 F4 R1 R4   dilim 1: F3 R2 SFL SRR   dilim 2: F2 R3 SFR SRL
GRUPLAR = {'ZONE_F': [(0, 3), (2,), (1,)], 'ZONE_M': [(), (0, 2), (3, 1)], 'ZONE_R': [(0, 3), (1,), (2,)]}
SES = 343.0            # m/s, 20 C
DILIM_MS = 12.5        # bir atesleme dilimi (hesap: atesleme_plani)
MODULLER = ['sasi', 'elektronik', 'isiklar', 'govde', 'eklentiler', 'iskelet', 'alt_taban', 'havalandirma']
ESKI = ('sonar_',)      # kaldirilacak eski sonar donanimi: bosluk denetiminde ayri raporlanir


def hedefler():
    out = {}
    for ad, (panel, x, z, taraf) in _SOL.items():
        out[ad] = (panel, x, z, taraf, 1, BAKIS.get(ad))
        b = BAKIS.get(ad)
        out[_AYNA[ad]] = (panel[:-1] + 'R' if panel[-1] == 'L' else panel, x if taraf == 'yan' else -x, z, taraf, -1,
                          None if b is None else -b)      # body_service_R ortada: adi degismez
    return out


# ---------------------------------------------------------------------------- engel kumesi (pozlu)
class Kume:
    """Modul .blend dosyalarindaki mesh'lerden BVH; nesne adina gore ek donusum (acik kapak pozu) verilebilir."""

    def __init__(self, moduller, poz=None, haric=(), ek=(), sadece=None):
        poz = poz or {}
        vs, fs, self.adlar = [], [], []
        for m in moduller:
            path = os.path.join(o.OUT_DIR, m + ".blend")
            if not os.path.exists(path):
                continue
            with bpy.data.libraries.load(path, link=False) as (src, dst):
                dst.objects = list(src.objects)
            for ob in dst.objects:
                if ob is None:
                    continue
                me = ob.data if ob.type == 'MESH' else None
                if me is not None and not any(ob.name.startswith(h) for h in haric) and (
                        sadece is None or any(ob.name.startswith(h) for h in sadece)):
                    M = ob.matrix_world
                    for pre, T in poz.items():
                        if ob.name.startswith(pre):
                            M = T @ M
                    b = len(vs)
                    vs += [M @ v.co for v in me.vertices]
                    for p in me.polygons:
                        fs.append([b + i for i in p.vertices])
                        self.adlar.append(ob.name)
                bpy.data.objects.remove(ob)
                if me is not None and me.users == 0:
                    bpy.data.meshes.remove(me)
        for ad, v2, f2 in ek:
            b = len(vs)
            vs += v2
            fs += [[b + i for i in f] for f in f2]
            self.adlar += [ad] * len(f2)
        self.bvh = BVHTree.FromPolygons(vs, fs)

    def isin(self, p, d, maks=200.0):
        h = self.bvh.ray_cast(Vector(p), Vector(d).normalized(), maks)
        return None if h[0] is None else (h[0], h[1], self.adlar[h[2]], h[3])

    def cevre(self, p, r):
        """p'nin r yakinindaki yuzlerin en yakin noktalari: [(nokta, ad)]."""
        return [(h[0], self.adlar[h[2]]) for h in self.bvh.find_nearest_range(Vector(p), r)]


class HamYuzey:
    """Deliksiz dis yuzey (o.build_surface): sensor yerlesimi buna gore bulunur; panel adi govde hucrelerinden.
    (govde.blend'de sensor delikleri artik acik: isin delikten gecerdi.)"""

    def __init__(self):
        import govde as gv
        self._gv = gv
        bm = o.build_surface()
        self.bvh = o.bvh_of(bm)

    def isin(self, p, d, maks=200.0):
        h = self.bvh.ray_cast(Vector(p), Vector(d).normalized(), maks)
        return None if h[0] is None else (h[0], h[1], self._gv.part_of(h[0]), h[3])


def lastik(ad, sgn, s_ax, steer):
    """Direksiyon acisinda lastik zarfi (o.tyre_samples profili donel yuzey olarak)."""
    M = o.wheel_pose(sgn, s_ax, steer)
    pts = o.tyre_samples()
    k = len(pts) // 60
    vs = [M @ p for p in pts]
    fs = []
    for a in range(60):
        b = (a + 1) % 60
        for i in range(k - 1):
            fs.append([a * k + i, a * k + i + 1, b * k + i + 1, b * k + i])
        fs.append([a * k + k - 1, a * k, b * k, b * k + k - 1])           # ic yuz (jant tarafi) kapali say
    return ad, vs, fs


def dondur(eksen_adi, derece):
    p, d = o.lid_axis(eksen_adi)
    return Matrix.Translation(p) @ Matrix.Rotation(math.radians(derece), 4, d) @ Matrix.Translation(-p)


def pozlar():
    """Gorus konisi denetiminin uc pozu: ad -> (kapak donusumleri, direksiyon derece)."""
    M_ = o.MECH
    ab = o.airbrake_pivot()
    acik = {
        'body_hood_nose': dondur('hood_nose', M_['hood_nose']['angle']), 'hinge_tongue_nose': dondur('hood_nose', M_['hood_nose']['angle']),
        'body_service_R': dondur('rear_service', M_['rear_service']['angle']),
        'cam_glass_rear': dondur('rear_service', M_['rear_service']['angle']), 'win_ir_B': dondur('rear_service', M_['rear_service']['angle']),
        'body_charge_flap': dondur('charge_flap', M_['charge_flap']['angle']), 'charge_flap_arm': dondur('charge_flap', M_['charge_flap']['angle']),
        'body_airbrake': Matrix.Translation(ab) @ Matrix.Rotation(math.radians(M_['airbrake']['angle']), 4, X) @ Matrix.Translation(-ab),
    }
    servis = dict(acik)
    for k_ in ('body_service_R', 'cam_glass_rear', 'win_ir_B'):
        acik.pop(k_)
    # surus pozlari: hava freni + burun kaputu + sarj kapagi acik, direksiyon iki uca. 'servis': arka servis kapagi da acik
    # (arac dururken; kapaktaki R2 / R3 kapakla birlikte doner, o pozda denetlenmez).
    return {'kapali': ({}, 0.0), 'acik_sol': (acik, o.STEER_MAX), 'acik_sag': (acik, -o.STEER_MAX), 'servis': (servis, 0.0)}


# ---------------------------------------------------------------------------- yasak bolgeler
def yasaklar():
    """(ad, cokgen) listesi: sonar yariklari + isik cizgisi, camlar, kucuk pencereler, LED yariklari."""
    out = [('yarik_' + k, s['poly']) for k, s in o.sonar_slots().items()]
    out += [('isik_cizgisi_' + b['sid'], b['bar']) for b in o.intake_bars()]
    out += [(k, w['quad']) for k, w in o.windows().items()]
    out += [('win_' + k, w['quad']) for k, w in o.small_windows().items()]
    out += [('led_' + sl['seg'], sl['quad']) for sl in o.led_slots()]
    return out


def _nokta_parca(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (p - (a + ab * t)).length


def yasak_mesafe(p):
    best = (1e9, '-')
    for ad, poly in yasaklar():
        for i in range(len(poly)):
            d = _nokta_parca(p, poly[i], poly[(i + 1) % len(poly)])
            if d < best[0]:
                best = (d, ad)
    return best


# ---------------------------------------------------------------------------- yerlestirme
def yerlestir(govde, ad, panel, x, z, taraf, sgn=1, bakis=None):
    if taraf == 'yan':
        d = -X * sgn
        h = govde.isin(Vector((40 * sgn, x - o.HL, z)), d)
    else:
        d = Y if taraf == 'on' else -Y
        h = govde.isin(Q(x, -30 if taraf == 'on' else 90, z), d)
    assert h is not None, ad
    p, n, isim = h[0], h[1].normalized(), h[2]
    if n.dot(d) > 0:
        n = -n
    u = Z.cross(n).normalized()                 # yatay, yuzeyde (disaridan bakista saga)
    w = n.cross(u).normalized()                 # yuzeyde yukari
    hata = []
    if isim != panel:
        hata.append("panel %s (beklenen %s)" % (isim, panel))
    sap = egim = 0.0
    for k in range(16):
        a = k * math.pi / 8
        q = p + (u * math.cos(a) + w * math.sin(a)) * R_RING
        hh = govde.isin(q + n * 2.0, -n, 4.0)
        if hh is None or hh[2] != panel:
            hata.append("halka panel disinda (%s)" % (hh[2] if hh else 'bosluk'))
            break
        sap = max(sap, abs((hh[0] - p).dot(n)))
        egim = max(egim, math.degrees(min(hh[1].angle(n), math.pi - hh[1].angle(n))))
    if egim > 6.0:
        hata.append("halka kirisim ustunde (%.1f derece)" % egim)
    if sap > 0.035:          # 0.35 mm: baskida O18 duz oturma yuzu ile giderilir
        hata.append("yuzey duz degil (%.2f mm)" % (sap * 10))
    ym, yad = yasak_mesafe(p)
    if ym < R_RING + 0.12:
        hata.append("%s'e %.1f mm" % (yad, (ym - R_RING) * 10))
    ny, kama = n, 0.0
    if bakis is not None:                       # acili cerceve: eksen istenen yaw'a, yukselis yuzeyinkiyle ayni
        c_ = math.sqrt(max(0.0, 1 - n.z * n.z))
        a_ = Vector((-math.sin(math.radians(bakis)) * c_, -math.cos(math.radians(bakis)) * c_, n.z)).normalized()
        kama = math.degrees(a_.angle(n))
        if kama > KAMA_MAKS:
            hata.append("kama %.1f derece (> %.0f)" % (kama, KAMA_MAKS))
        if kama > 1.0:
            n = a_
            u = Z.cross(n).normalized()
            w = n.cross(u).normalized()
    return dict(ny=ny, kama=round(kama, 1), p=p, n=n, u=u, w=w, panel=isim, duzlem_mm=round(sap * 10, 2), kirisim_derece=round(egim, 1), yasak=(yad, round((ym - R_RING) * 10, 1)), hata=hata)


def arka_bosluk(kume, sv, kendi=None):
    """Sensor govdesi (zar yaligi O15.9 x 9 mm + kart O15, toplam 11.6 mm) ile panel arkasindaki komsular arasindaki
    en kucuk bosluk: (mm, ad). Silindir olarak olculur (eksenel + radyal). 'kendi' = kendi paneli: yalniz kabugun
    arkasindaki (eksenel > 4.2 mm) kisimlari (flans, tunel, LED cebi) sayilir."""
    best = (99.0, '-')
    p, n = sv['p'], sv['n']
    for dpt in (0.2, 0.5, 0.8, 1.1):
        for q, ad in kume.cevre(p - n * dpt, 2.2):
            ax = (p - q).dot(n)                              # yuzeyden iceri derinlik
            rad = ((q - p) + n * ax).length
            if kendi and ad == kendi and ax < 0.42:
                continue
            R = R_SIL if ax < CAN_L else R_PCB
            dr = max(0.0, rad - R)
            da = max(0.0, ax - DEPTH, -0.02 - ax)
            bos = math.hypot(dr, da) if (dr > 0 or da > 0) else rad - R
            if bos < best[0]:
                best = (bos, ad)
    return round(best[0] * 10, 1), best[1]


def koni_denetimi(kumeler, sv):
    """+-35 yatay / +-20 dusey, 5 derece adimli isin izgarasi (135 isin), 2..150 cm. Poz basina kesilen isinlar."""
    out = {}
    for poz, kume in kumeler.items():
        if poz == 'servis' and sv['panel'] == 'body_service_R':
            continue
        kes = []
        for ih in range(-7, 8):
            for iv in range(-4, 5):
                ah, av = math.radians(ih * 5.0), math.radians(iv * 5.0)
                d = (sv['n'] * (math.cos(av) * math.cos(ah)) + sv['u'] * (math.cos(av) * math.sin(ah)) + sv['w'] * math.sin(av))
                h = kume.isin(sv['p'] + sv['n'] * 0.08 + d * 0.0, d, MENZIL[1])
                if h is not None:
                    kes.append((round(h[3], 1), h[2], ih * 5, iv * 5))
        kes.sort()
        out[poz] = dict(kesilen=len(kes), isin=135, en_yakin=[list(k) for k in kes[:4]],
                        engeller=sorted({k[1] for k in kes}))
    return out


def atesleme_plani():
    gidis = 2 * MENZIL[1] / 100.0 / SES * 1000.0            # 150 cm gidis-donus: 8.75 ms
    darbe = 8 / 40.0                                         # 8 periyot @ 40 kHz = 0.2 ms
    dinleme = gidis + darbe + 0.55                           # + esik / zarf gecikmesi payi -> 9.5 ms
    sonme = DILIM_MS - dinleme                               # uzak yankilarin sonmesi icin bekleme
    cevrim = DILIM_MS * 3
    plan = dict(ses_m_s=SES, gidis_donus_ms=round(gidis, 2), darbe_ms=darbe, dinleme_ms=round(dinleme, 2),
                sonme_payi_ms=round(sonme, 2), dilim_ms=DILIM_MS, dilim_sayisi=3, cevrim_ms=cevrim,
                hz=round(1000.0 / cevrim, 1), belirsizlik_menzili_cm=round(DILIM_MS / 1000.0 * SES / 2 * 100, 0),
                bolgeler={})
    for zn, kanallar in ZONES.items():
        plan['bolgeler'][zn] = dict(kanal=kanallar, dilimler=[[kanallar[i] for i in g] for g in GRUPLAR[zn]])
    return plan


def kapsama(sensorler, yakin=15.0, uzak=150.0):
    """Plan gorunusunde 1 cm izgara: aracin onundeki / arkasindaki dikdortgen (arac genisligi x 15..150 cm) ve iki yandaki
    serit (arac boyu x 15..150 cm) icinde hicbir sensorun +-35 derece / 150 cm diliminde olmayan alan (cm2).
    Engel golgesi burada yok (koni_denetimi ayri bakar)."""
    YG, BOY = 16.2, 54.0                                     # yari genislik, boy (cm; s 0..54)
    sv = [(Vector((v['p'][0], v['p'][1] + o.HL)), Vector((v['n'][0], v['n'][1])).normalized()) for v in sensorler.values()]
    cosk = math.cos(math.radians(KONI_H))
    out = {}
    def tara(ad, xs, ss):
        bos = cift = n_ = bos100 = 0
        ornek, eny = None, 9e9
        for x in xs:
            for s_ in ss:
                q = Vector((x + .5, s_ + .5))
                k = 0
                for p_, a_ in sv:
                    d = q - p_
                    L = d.length
                    if L <= uzak and d.dot(a_) >= cosk * L:
                        k += 1
                n_ += 1
                if k == 0:
                    bos += 1
                    m = min(abs(q.y), abs(q.y - BOY)) if ad in ('on', 'arka') else abs(abs(q.x) - YG)
                    if m <= 100:
                        bos100 += 1
                    if ornek is None or m < eny:
                        eny, ornek = m, [round(q.x, 1), round(q.y, 1), round(m, 1)]
                elif k > 1:
                    cift += 1
        out[ad] = dict(alan_cm2=n_, gorulmeyen_cm2=bos, gorulmeyen_100_cm2=bos100, cift_yuzde=round(100.0 * cift / n_, 1), ornek=ornek)
    gx = range(-17, 17)
    tara('on', gx, range(-int(uzak), -int(yakin)))
    tara('arka', gx, range(int(BOY + yakin), int(BOY + uzak)))
    tara('sol', range(int(YG + yakin), int(YG + uzak)), range(0, int(BOY)))
    tara('sag', range(-int(YG + uzak), -int(YG + yakin)), range(0, int(BOY)))
    return out


# ---------------------------------------------------------------------------- geometri
def tasiyici_adi(ad):
    return 'carrier_front' if ad[0] == 'F' else 'carrier_rear' if ad[0] == 'R' else 'carrier_side_' + ad[-1]


def delik_r(sv):
    """Paneldeki delik yaricapi: duz sensorde halka + 0.5 mm; kamali sensorde gomme kovanin yuzeydeki izi."""
    return R_HOLE if sv['kama'] <= 1.0 else round((R_RING + 0.17) / math.cos(math.radians(sv['kama'])), 3)


def sensor(coll, ad, sv, TB=None):
    # 3. tur: kamali sensor disari TASMAZ; yuksek kenari yuzeyle ayni hizada, alcak kenari gomulu (gomme kovan). Sensor panelde degil,
    # modul tasiyicisina vidali tutucudadir; panel yalniz delinir.
    cik = (R_RING * math.sin(math.radians(sv['kama'])) + 0.02) if sv['kama'] > 1.0 else 0.0
    M = o.frame(sv['p'] - sv['ny'] * cik, sv['u'], sv['w'])   # yerel X = u, Y = w (yukari), Z = n (disari)
    g = G("park_" + ad, coll, M)
    seg = 32
    if cik:                                                  # gomme kovan: sensor ekseninde boru, agzi panel yuzeyiyle ayni duzlemde kesik
        Mi = M.inverted()
        p0, nl = Mi @ sv['p'], (Mi.to_3x3() @ sv['ny']).normalized()
        ri, ro = R_RING + 0.01, R_RING + 0.12

        def ust(x, y):
            return Vector((x, y, p0.z - (nl.x * (x - p0.x) + nl.y * (y - p0.y)) / nl.z))
        for k in range(seg):
            a0, a1 = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
            q = [(ri * math.cos(a0), ri * math.sin(a0)), (ri * math.cos(a1), ri * math.sin(a1)), (ro * math.cos(a1), ro * math.sin(a1)), (ro * math.cos(a0), ro * math.sin(a0))]
            g.loft([Vector((x, y, -0.2)) for x, y in q], [ust(x, y) for x, y in q], 'park_ring')
    # cerceve halkasi: disaridan ince siyah halka; icinde zar 0.25 mm geride (halka golgesi okunur)
    g.cyl((0, 0, (RING_UP - 0.20) / 2), R_RING, RING_UP + 0.20, 'park_ring', seg=seg)
    g.cyl((0, 0, RING_UP + 0.004), R_RING - 0.035, 0.008, 'park_ring', seg=seg, r2=R_RING - 0.06)       # dis pah
    g.cyl((0, 0, (DISC_UP - CAN_L) / 2 + 0.03), R_SIL, CAN_L, 'park_sil', seg=seg)                # silikon yalik
    g.cyl((0, 0, RING_UP + 0.002), R_SIL, 0.006, 'park_sil', seg=seg)                           # zar cevresinde ince conta cizgisi
    g.cyl((0, 0, RING_UP + 0.006 - 0.02), R_DISC, 0.05, 'park_disc', seg=seg)                           # gorunen zar O14,4
    g.cyl((0, 0, DISC_UP - CAN_L / 2 - 0.04), R_DISC, CAN_L, 'alu', seg=seg)                            # donusturucu govdesi
    g.cyl((0, 0, -(CAN_L + 0.09)), R_PCB, 0.08, 'pcb_black', seg=seg)                                    # surucu karti O15 x 0,8
    g.box((0.12, 0.10, -(CAN_L + 0.17)), (0.40, 0.40, 0.08), 'chip')                                     # TUSS4470 (QFN 4x4)
    g.box((-0.38, -0.12, -(CAN_L + 0.165)), (0.30, 0.30, 0.07), 'chip')                                  # MCU (QFN 3x3)
    g.box((0.05, -0.45, -(CAN_L + 0.16)), (0.5, 0.2, 0.06), 'ceramic')
    # 3 telli kuyruk lehim pedi (V+, GND, IO): kartin arkasindan eksenel cikar
    kp = Vector((0, 0.42, -DEPTH + 0.03))
    rec = demet.soket(g, 'park_' + ad, 'lehim', kp, -Z, Y)
    # tutucu: zar govdesini saran yaka + tasiyiciya giden kol (kokte 1 x M2)
    g.cyl((0, 0, -0.55), R_SIL + 0.08, 0.5, 'carrier', seg=seg)
    if TB is not None and tasiyici_adi(ad) in TB.bvh:
        ped = o.anchors_load().get('isiklar', {}).get('sensor_ped', {}).get(ad)
        if ped:                                                              # yakadan yana cikan kulak, tasiyicidaki pede disaridan 1 x M2 (tornavida govdenin 7 mm yaninda, eksene paralel)
            pp, pn, pr = Vector(ped['p']), Vector(ped['n']), Vector(ped['r'])
            Mi = M.inverted()
            a_ = pp - pr * (tasiyici.PED_R - R_DISC - .1) + pn * .1
            b_ = pp + pr * .45 + pn * .1
            Rl = (Mi.to_3x3() @ Matrix((pr, pn.cross(pr), pn)).transposed())
            g.box(Mi @ ((a_ + b_) / 2), ((b_ - a_).length, .9, .2), 'carrier', rot=Rl)
            tt.bagla(coll, 'v_park_%s_1' % ad, g.name, tasiyici_adi(ad), pp + pn * .2, -pn, 'M2x6', 'tezgah', t=.2)
        else:
            yan = M @ Vector((0, -(R_DISC + 0.1), -0.55))
            tasiyici.aski(coll, g, TB, tasiyici_adi(ad), yan, 'v_park_%s_1' % ad, 'M2x6', w=.5, h=.3, govde=M @ Vector((0, 0, -0.55)))
    moduller.tutucu('g_park_' + ad, 'gecme', 'park_' + ad, tasiyici_adi(ad), [round(c, 2) for c in (sv['p'].x, o.s_of(sv['p']), sv['p'].z)], [round(-c, 3) for c in sv['n']], 'yaka + M2', 'tezgah')
    o.disari(g.done(), .6)                                                  # halka ve disk panel yuzuyle ayni duzeyde
    return M @ Vector((kp.x, kp.y, -DEPTH)), rec


def build(coll):
    A = {}
    SK = demet.yeni_kayit()
    moduller.sifirla()
    TB = tasiyici.Taban('isiklar')
    govde = HamYuzey()
    sv = {ad: yerlestir(govde, ad, *h) for ad, h in hedefler().items()}
    # panel arkasi bosluk: kendi paneli ve eski sonar donanimi haric her sey
    PZ = pozlar()
    kumeler = {}
    for poz, (T, steer) in PZ.items():
        ek = [lastik('lastik_' + nm, sg, sa, steer if sa == o.FRONT_AXLE_S else 0.0)
              for nm, sg, sa in (('FL', 1, o.FRONT_AXLE_S), ('FR', -1, o.FRONT_AXLE_S), ('RL', 1, o.REAR_AXLE_S), ('RR', -1, o.REAR_AXLE_S))]
        kumeler[poz] = Kume(MODULLER, poz=T, haric=('park_',), ek=ek)
    sensorler, cfg, koni, delik, hatalar = {}, {}, {}, {}, []
    ic = Kume(MODULLER, haric=('park_',) + ESKI)                 # eski sonar donanimi haric (kaldirilacak)
    es = Kume(['elektronik', 'govde'], sadece=ESKI)               # yalniz eski sonar donanimi: ayri raporlanir
    for zn, kanallar in ZONES.items():
        for ch, ad in enumerate(kanallar):
            s = sv[ad]
            bos = arka_bosluk(ic, s, kendi=s['panel'])
            bos_e = arka_bosluk(es, s)
            kuyruk, _rec = sensor(coll, ad, s, TB)
            p, n = s['p'], s['n']
            yaw = math.degrees(math.atan2(-n.x, -n.y))
            if abs(yaw) > 179.95:
                yaw = 180.0
            tilt = math.degrees(math.asin(max(-1, min(1, n.z))))
            alt = KONI_V - tilt
            kd = koni_denetimi(kumeler, s)
            koni[ad] = kd
            grup = [gi for gi, g_ in enumerate(GRUPLAR[zn]) if ch in g_][0]
            sensorler[ad] = dict(p=p, n=n, u=s['u'], w=s['w'], panel=s['panel'], kuyruk_p=kuyruk, kuyruk_n=-n,
                                 x=round(p.x, 2), s=round(o.s_of(p), 2), z=round(p.z, 2), yaw=round(yaw, 1), tilt=round(tilt, 1),
                                 zone=zn, kanal=ch, dilim=grup, kama_derece=s['kama'], yuzey_n=[round(c, 4) for c in s['ny']], duzlem_mm=s['duzlem_mm'], yasak=list(s['yasak']),
                                 arka_bosluk_mm=list(bos), eski_sonar_bosluk_mm=list(bos_e), kirisim_derece=s['kirisim_derece'],
                                 zemin_alt_kenar_cm=round(p.z / math.tan(math.radians(alt)), 1) if alt > 0 else None,
                                 zemin_eksen_cm=round(p.z / math.tan(math.radians(-tilt)), 1) if tilt < -0.05 else None)
            for k_ in ('p', 'n', 'u', 'w', 'kuyruk_p', 'kuyruk_n'):
                sensorler[ad][k_] = [round(c, 4) for c in sensorler[ad][k_]]
            cfg[ad] = dict(f=round((o.REAR_AXLE_S - o.s_of(p)) / 100, 3), r=round(-p.x / 100, 3), a=round(yaw, 1),
                           z=round(p.z / 100, 3), tilt=round(tilt, 1), zone=zn, ch=ch)
            delik[ad] = dict(p=[round(c, 4) for c in p], n=[round(c, 4) for c in n], r=delik_r(s), panel=s['panel'])
            if bos[0] < 0.5:        # mm
                s['hata'].append("panel arkasi: %s'e %.1f mm" % (bos[1], bos[0]))
            kes = max(v['kesilen'] for k_, v in kd.items() if k_ != 'servis')
            if kes:
                s['hata'].append("koni: %d isin kesiliyor (%s)" % (kes, ', '.join(sorted({e for k_, v in kd.items() if k_ != 'servis' for e in v['engeller']}))))
            hatalar += ["%s: %s" % (ad, h_) for h_ in s['hata']]
            print("PARK %-3s %-14s x %+6.2f s %5.2f z %4.2f  yaw %+6.1f tilt %+4.1f  duzlem %.2f mm / %.1f der  yasak %s %+.1f mm  arka %s %.1f mm  eski %s %.1f mm  koni %s  zemin alt kenar %s cm%s" % (
                ad, s['panel'], p.x, o.s_of(p), p.z, yaw, tilt, s['duzlem_mm'], s['kirisim_derece'], s['yasak'][0], s['yasak'][1], bos[1], bos[0], bos_e[1], bos_e[0],
                '/'.join(str(kd[k_]['kesilen']) if k_ in kd else '-' for k_ in PZ), sensorler[ad]['zemin_alt_kenar_cm'], ('  !! ' + '; '.join(s['hata'])) if s['hata'] else ''))
    plan = atesleme_plani()
    print("PARK atesleme: dinleme %.2f ms, dilim %.1f ms x %d = cevrim %.1f ms (%.1f Hz)" % (
        plan['dinleme_ms'], plan['dilim_ms'], plan['dilim_sayisi'], plan['cevrim_ms'], plan['hz']))
    print("PARK denetim: %d hata%s" % (len(hatalar), ''.join('\n   ' + h for h in hatalar)))
    kap = kapsama(sensorler)
    A['kapsama'] = kap
    for k_, v in kap.items():
        print("PARK kapsama %-5s alan %6d cm2  gorulmeyen %5d cm2 (%%%.1f; 100 cm icinde %d cm2)  iki+ sensor %%%.0f  araca en yakin kor nokta (x, s, uzaklik) %s" % (
            k_, v['alan_cm2'], v['gorulmeyen_cm2'], 100.0 * v['gorulmeyen_cm2'] / v['alan_cm2'], v['gorulmeyen_100_cm2'], v['cift_yuzde'], v['ornek']))
    A['sensorler'] = sensorler
    A['config'] = cfg
    A['koni'] = koni
    A['atesleme'] = plan
    A['delikler'] = delik
    A['soketler'] = SK
    A['baglanti'] = moduller.kayit()
    A['olcu'] = dict(zar_cap_mm=R_DISC * 20, halka_cap_mm=R_RING * 20, kart_cap_mm=R_PCB * 20, panel_ici_boy_mm=DEPTH * 10,
                     delik_cap_mm=round(R_HOLE * 20, 1), menzil_cm=list(MENZIL), koni_yatay=KONI_H, koni_dusey=KONI_V)
    A['denetim'] = dict(hata=len(hatalar), liste=hatalar)
    o.anchors_save('park', A)
