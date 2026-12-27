# -*- coding: utf-8 -*-
"""
isiklar.py - 3_Isiklar: govdedeki her isik yariginin icine oturan opal difuzor (T kesit: dudagi yariga girer,
tablasi kabugun ic yuzune yaslanir), 2,7 mm COB serit (ince PCB + sari fosfor) ve seridin yapistigi arka kapak.
4 zincir: on, kaput, yanlar, arka. Zincir basi konektorleri anchors.json'a yazilir.

Pikseller: ortak.LED_PX (cift piksellik parcalar, 6,25 mm sabit adim), pi/zifyr.py led_layout sirasiyla dizilir ve
out/led_pixels.json'a yazilir (konum, yon, normal, zone/side/pos, varsayilan renk). rig.py bu dosyadan
LED_chain0..3 nesnelerini kurar (kontrol-sozlesmesi.md). Difuzorler isik vermez; isigi piksel nesneleri verir.
"""
import json
import math
import os
from mathutils import Vector, Matrix
import ortak as o
import demet
import moduller
import tasiyici
import tutucu as tt
from ortak import MB, G, SKIN

CHAINS = ['front', 'hood', 'sides', 'rear']
HALKA_X = -2.6          # sarj halkasinin stop bandindan beslendigi kesim pedi (x, cm)
ZONES = ['v', 'intake', 'hood', 'gill', 'sill', 'fin', 'tail']
# varsayilan renkler: pi/zifyr.py _ZDEF (sRGB onaltilik)
ZDEF = {"v": 0xfff1e0, "intake": 0xff6000, "hood": 0xfff1e0, "gill": 0xfff1e0, "sill": 0xff1408, "fin": 0xff1408,
        "tail": 0xff1408}
GAIN = 9.0            # varsayilan renk parlakligi (malzeme gucu 1; bloom icin HDR deger)
PIXEL_FILE = os.path.join(o.OUT_DIR, "led_pixels.json")


def rgb(c):
    return [((c >> sh) & 255) / 255.0 for sh in (16, 8, 0)]


def run(a, b, w, n_out, n, lift=-0.03, bas=None):
    """a -> b cizgisi boyunca n piksel, gercek adimla (6,25 mm). bas: ilk pikselin on kenari a'dan bu kadar ileride; yoksa ortali."""
    L = (b - a).length
    h = min(o.LED_ADIM, L / n)                 # serit yariktan uzunsa uclari kabugun altinda kalir: gorunen isik yarigin icine sigar
    d = (b - a).normalized()
    s0 = (L - n * h) / 2 if bas is None else bas
    return [dict(p=a + d * (s0 + (i + .5) * h) + n_out * lift, d=d, n=n_out, w=w, l=h, t=(i + .5) / n) for i in range(n)]


def run_kirik(parcalar, n, lift=-0.03):
    """Tek serit, kirik cizgi boyunca: parcalar [(a, b, w, normal)] uc uca; n piksel bastan itibaren gercek adimla."""
    out, i, bas = [], 0, 0.0
    h = min(o.LED_ADIM, sum((p[1] - p[0]).length for p in parcalar) / n)
    for k, (a, b, w, n_out) in enumerate(parcalar):
        L, d = (b - a).length, (b - a).normalized()
        while i < n and ((i + .5) * h <= bas + L or k == len(parcalar) - 1):
            out.append(dict(p=a + d * ((i + .5) * h - bas) + n_out * lift, d=d, n=n_out, w=w, l=h, t=(i + .5) / n))
            i += 1
        bas += L
    return out


def build(coll):
    A = {}
    slots = o.led_slots()
    raw = o.build_surface()
    bvh = o.bvh_of(raw)
    diff = {}
    demet.yeni_kayit()
    moduller.sifirla()
    KEYS = ['front', 'hood', 'side_L', 'side_R', 'rear']
    cob = {c: MB() for c in KEYS}
    car = {c: MB() for c in KEYS}

    def key(sl):
        c = CHAINS[sl['chain']]
        return c if c != 'sides' else ('side_L' if sum(sl['quad'], Vector()).x > 0 else 'side_R')
    Zv = Vector((0, 0, 1))
    for sl in slots:
        q, n, D = sl['quad'], sl['n'], sl['depth']
        d = diff.setdefault(sl['name'], (MB(), 'opal'))[0]
        ch = key(sl)
        if sl['kind'] == 'face':
            # daralan kanal: disarida ince dudak, kabugun arkasinda dar tabla, cebin dibinde 2,7 mm serit
            tg = o.tray_geom(sl)
            if not sl['gizli']:
                d.prism(o.off_poly(q, n, -.012), n, -0.06, -SKIN)
                d.prism(o.off_poly(tg['inner'], n, -.02), n, -SKIN - 0.005, -SKIN - 0.15)
            cob[ch].prism(tg['strip'], n, -D + 0.035, -D, 0)
            cob[ch].prism(o.off_poly(tg['strip'], n, -.04), n, -D + 0.075, -D + 0.035, 1)
            car[ch].prism(tg['outer'], n, -D, -D - 0.1, 0)
        else:
            # serit ust kabugun ic yuzunde; L kesitli isik kilavuzu: dudak yariga girer, tabla seridin altinda
            st = o.top_strip(sl, bvh)
            sl['top_strip'] = st
            d.prism(o.off_poly(q, n, -.012), n, -0.06, -0.50)
            d.prism(st, Zv, -0.085, -0.18)
            cob[ch].prism(st, Zv, 0.0, -0.035, 0)
            cob[ch].prism(o.off_poly(st, Zv, -.04), Zv, -0.035, -0.08, 1)
            car[ch].prism(o.off_poly(st, Zv, .06), Zv, -0.18, -0.30, 0)      # serit + kilavuz tablasi: tasiyicinin rafi (panelde degil)
    # hava girisi cizgisi: sonar tunelinin tavaninda 2,7 mm serit, altinda kilavuz; disaridan 1.1 mm cubuk gorunur
    bars = o.intake_bars()
    for ib in bars:
        d = diff.setdefault('led_intake', (MB(), 'opal'))[0]
        n = ib['n']
        d.prism(ib['bar'], n, -0.04, -0.30)                 # gorunen kenar
        car['front'].prism(ib['guide'], n, -0.30, -0.63, 0)   # kilavuzun tunel icindeki kismi (maskeli)
        cob['front'].prism(ib['strip'], n, -0.33, -0.60, 0)
    raw.free()
    # yuzgec ust kenari: yandan isiyan serit, yarik yok (yuzgecle birlikte doner: rig.py rig_fin_* altina baglar)
    for side in ('L', 'R'):
        dd = {True: MB(), False: MB()}
        for q, n, mov in o.fin_led_quads(side):
            dd[mov].prism(q, n, 0.025, -0.02)
            dd[mov].prism(q, n, -0.02, -0.05)
            # 2,7 mm serit ust kenara (1,3-1,9 mm) yatik sigmaz: yuzgecin icinde DIK durur, isigi yandan ustteki opal cubuga verir
            a, b, y_ = o.fin_serit(q, mov)
            y_ = y_ * .055
            dd[mov].prism([a - y_, b - y_, b + y_, a + y_], n, -0.05, -0.05 - o.COB_W, 1)
        o.disari(dd[True].to_object('led_fin_' + side, ['opal', 'cob_pcb'], coll), 1000)            # donen bicak
        o.disari(dd[False].to_object('led_finbase_' + side, ['opal', 'cob_pcb'], coll), 1000)       # sabit on kisim
    for name, (mb, m) in diff.items():
        mb.to_object(name, [m], coll)

    # ---------------- pikseller (led_layout sirasi) ----------------
    by = {}
    for sl in slots:
        by.setdefault((sl['seg'], sl['side'], sl['idx']), sl)

    def srun(sl, flip=False, split=None):
        a, b, w = o.slot_axis(sl['quad'])
        if flip:
            a, b = b, a
        return run(a, b, max(0.12, w - 0.03), sl['n'], sl['px'], lift=-0.03 if not sl['gizli'] else -sl['depth'] + .10)

    def outward(px, sgn):
        """Parcayi merkezden disa (|x| artan) siraya cevir; sgn: +1 sol yari (x>0), -1 sag yari."""
        if (px[-1]['p'].x - px[0]['p'].x) * sgn < 0:
            px = px[::-1]
        return px

    chains = [[], [], [], []]
    # 0 on: V bandi sag pah ucundan sola (merkezden gecer), sonra hava girisi soldan saga
    vc = srun(by[('v_center', 0, 0)])
    vc.sort(key=lambda r: r['p'].x)                                   # sagdan (x<0) sola
    half = {}
    for sgn, sd in ((1, -1), (-1, 1)):                                # sd: sozlesme tarafi (sol -1, sag +1)
        cen = [r for r in vc if r['p'].x * sgn > 0]
        cen.sort(key=lambda r: abs(r['p'].x))
        wing = outward(srun(by[('v_wing', sd, 0)]), sgn)
        cham = outward(srun(by[('v_chamfer', sd, 0)]), sgn)
        seq = cen + wing + cham
        tot = sum(r['l'] for r in seq)
        acc = 0.0
        for r in seq:
            acc += r['l']
            u = (acc - r['l'] / 2) / tot
            r.update(zone='v', side=sd, pos=(sd * u + 1) / 2)
        half[sd] = seq
    chains[0] += half[1][::-1] + half[-1]
    ib = sorted(bars, key=lambda b_: -sum(b_['bar'], Vector()).x)    # sol (x>0) -> sag
    seq = []
    for b_ in ib:
        q = b_['bar']
        a, b = (q[0] + q[3]) / 2, (q[1] + q[2]) / 2
        if a.x < b.x:
            a, b = b, a
        seq += run(a, b, 0.11, b_['n'], o.LED_PX['intake'], lift=-0.035)
    for i, r in enumerate(seq):
        r.update(zone='intake', side=0, pos=(i + .5) / len(seq))
    chains[0] += seq
    # 1 kaput: arkadaki yariktan one; her yarik sol kol dis -> uc, sag kol uc -> dis. pos = ((4 - i) + t) / 5
    nh = o.HOOD_SLOTS['n']
    for i in range(nh):
        k = nh - 1 - i                                                # geometri sirasi: k = 0 en ondeki
        for sd, sgn in ((-1, 1), (1, -1)):
            arm = outward(srun(by[('hood_arm', sd, k)]), sgn)
            for j, r in enumerate(arm):
                t = (j + .5) / len(arm)
                r.update(zone='hood', side=sd, pos=((nh - 1 - i) + t) / nh)
            chains[1] += arm[::-1] if sd < 0 else arm
    # 2 yanlar: sol solungaclar (alt -> ust), esik (on -> arka), yuzgec (on -> uc); sagda tersi
    side_px = {}
    for sd, sgn, nm in ((-1, 1, 'L'), (1, -1, 'R')):
        seq = []
        ng = o.GILLS['n']
        for i in range(ng):
            g_ = srun(by[('gill', sd, i)])
            if g_[0]['p'].z > g_[-1]['p'].z:
                g_ = g_[::-1]
            for j, r in enumerate(g_):
                r.update(zone='gill', side=sd, pos=(i + (j + .5) / len(g_)) / ng)
            seq += g_
        s_ = srun(by[('sill', sd, 0)])
        if s_[0]['p'].y > s_[-1]['p'].y:
            s_ = s_[::-1]
        for j, r in enumerate(s_):
            r.update(zone='sill', side=sd, pos=(j + .5) / len(s_))
        seq += s_
        fq = o.fin_led_quads(nm)
        f_ = []
        for q, n, mov in fq:
            a, b = (q[0] + q[3]) / 2, (q[1] + q[2]) / 2
            rr = run(a, b, 0.2, n, o.LED_PX['fin'][mov], lift=0.03, bas=.02 if mov else None)
            for r in rr:
                r['fin'] = sd if mov else 0          # yalniz hareketli bicagin pikselleri bicakla doner
            f_ += rr
        for j, r in enumerate(f_):
            r.update(zone='fin', side=sd, pos=(j + .5) / len(f_))
        seq += f_
        side_px[sd] = seq
    chains[2] += side_px[-1] + side_px[1][::-1]
    # 3 arka: sol pah, orta bant, sag pah. pos = (u + 1) / 2
    tail = {}
    for sd, sgn in ((-1, 1), (1, -1)):
        pr = []
        for c in range(3):                                            # orta bant: iki kolu tek 42 piksellik serit, merkezden disa
            sl = by[('tail_center', sd, c)]
            a, b, w = o.slot_axis(sl['quad'])
            if (b.x - a.x) * sgn < 0:
                a, b = b, a
            pr.append((a, b, max(0.12, w - 0.03), sl['n']))
        cen = run_kirik(pr, o.LED_PX['tail_center'])
        cham = outward(srun(by[('tail_chamfer', sd, 0)]), sgn)
        for r in cen:
            r['tseg'] = 0
        for r in cham:
            r['tseg'] = 1
        seq = cen + cham
        tot = sum(r['l'] for r in seq)
        acc = 0.0
        for r in seq:
            acc += r['l']
            r.update(zone='tail', side=sd, pos=(sd * (acc - r['l'] / 2) / tot + 1) / 2)
        tail[sd] = seq
    chains[3] += tail[-1][::-1] + tail[1]

    out = []
    counts, zone_n, est = [], {}, 0.0
    for ch in chains:
        rows = []
        for r in ch:
            col = rgb(ZDEF[r['zone']])
            est += 0.02 * sum(c ** 2.2 for c in col)
            zone_n[r['zone']] = zone_n.get(r['zone'], 0) + 1
            rows.append(dict(p=[round(c, 4) for c in r['p']], d=[round(c, 4) for c in r['d']], n=[round(c, 4) for c in r['n']],
                             w=round(r['w'], 3), l=round(r['l'], 3), zone=ZONES.index(r['zone']), side=r['side'],
                             pos=round(r['pos'], 4), fin=r.get('fin', 0), tseg=r.get('tseg', 0),
                             color=[round(pow(c, 2.2), 4) for c in col]))
        out.append(rows)
        counts.append(len(rows))
    os.makedirs(o.OUT_DIR, exist_ok=True)
    tmp = PIXEL_FILE + ".yaz"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dict(chains=out, zones=ZONES), f)
    os.replace(tmp, PIXEL_FILE)
    total = sum(counts)
    A['pixels'] = dict(zip(CHAINS, counts))
    A['pixel_total'] = total
    A['pixel_zones'] = zone_n
    A['amps_worst'] = round(total * 0.06, 2)
    A['amps_default_scene'] = round(est, 2)
    print("LED piksel: zincir %s = %d  bolge %s" % (counts, total, zone_n))
    print("LED akim: en kotu (beyaz tam, 60 mA/px) %.1f A; uygulama tahmini (0.02 A x kanal^2.2, varsayilan renkler tam acik) %.1f A"
          % (total * 0.06, est))

    # zincir baslari: 3 pinli JST + kablo girisi
    def head(chain, pick, end):
        cand = [s for s in slots if s['chain'] == chain]
        sl = pick(cand)
        q, n = sl['quad'], sl['n']
        if sl['kind'] == 'top':
            st = sl['top_strip']
            c = sum(st, Vector()) / 4
            e = (st[1] + st[2]) / 2 if end > 0 else (st[0] + st[3]) / 2
            p = c + (e - c) * 0.8 - Zv * 0.3
            car[key(sl)].prism(o.circle(p, Zv, (e - c).normalized(), .28, 4), Zv, 0.0, -0.4, 1)
            A['led_head%d' % chain] = p - Zv * 0.45
            return
        c = sum(q, Vector()) / len(q)
        e = (q[1] + q[2]) / 2 if end > 0 else (q[0] + q[-1]) / 2
        p = c + (e - c) * 0.8 - n * (sl['depth'] + 0.1)
        car[key(sl)].prism(o.circle(p, n, (e - c).normalized(), .28, 4), n, 0.0, -0.4, 1)
        A['led_head%d' % chain] = p - n * 0.45

    cx = lambda s: (sum(s['quad'], Vector()) / len(s['quad']))
    head(0, lambda c: max([s for s in c if s['seg'] == 'v_wing' and cx(s).x < 0], key=lambda s: cx(s).x), 1)   # sag V kanadi
    head(1, lambda c: max([s for s in c if cx(s).x > 0], key=lambda s: cx(s).y), 1)               # en arkadaki yarigin sol kolu
    head(2, lambda c: min([s for s in c if s['name'] == 'led_gill_L'], key=lambda s: cx(s).y), -1)  # sol on solungac alti
    head(3, lambda c: [s for s in c if s['seg'] == 'tail_chamfer' and cx(s).x > 0][0], -1)        # stop bandi sol kosesi
    # sarj halkasi zincirin sonunda (50-57. piksel): veri, sag uctaki son pikselden bant boyunca, seridin on kenarina yatik 30 AWG telle doner;
    # 5 V ve GND ayni yerden, seridin kesim pedinden alinir. Oradan port kartina kisa kuyruk: kablolar.R_HALKA
    for sl in slots:
        if sl['chain'] != 3 or cx(sl).x > 0 or sl['kind'] != 'top':
            continue
        st = sl['top_strip']
        a, b = min(((st[0], st[1]), (st[3], st[2])), key=lambda k: k[0].y + k[1].y)      # on (arac icine bakan) kenar
        if a.x > b.x:
            a, b = b, a
        orta = sl['seg'] == 'tail_center' and b.x > -.5
        if orta:                                                      # kesim pedi: port kartinin sag yani
            b = a + (b - a) * ((HALKA_X - a.x) / (b.x - a.x))
            A['led_halka'] = b - Zv * .12
        w_ = Vector((0, -.05, 0))
        cob['rear'].prism([a, b, b + w_, a + w_], Zv, -.02, -.07, 0)
    for ch in KEYS:
        cob[ch].to_object("cob_" + ch, ['cob_pcb', 'cob_phos'], coll)
    tasiyici.engel_yukle()
    gs = {ch: tasiyici.g_from_mb(car[ch], "carrier_" + ch, coll, ['carrier', 'jst']) for ch in KEYS}
    raw2 = o.build_surface()
    bvh2 = o.bvh_of(raw2)
    tasiyici.YUZEY[:] = [bvh2]
    tasiyici.on(gs['front'], coll, slots, bars)
    tasiyici.arka(gs['rear'], coll, slots)
    for sg, sd in ((1, 'L'), (-1, 'R')):
        tasiyici.yan(gs['side_' + sd], coll, slots, sg, bvh2)
    # kaput LED seridinin ucu: X7 dogrudan seride lehimli (ara kart yok, elektrik/kablo-ikinci-bakis.md). 330 ohm (veri), 220 uF (O6,3 x 7,7 mm) ve
    # 100 nF seridin basinda, tek makaron icinde; kaputun ic yuzune yapisir. Kablo makarondan -x yonune cikar (yolu kablolar.X7).
    from ortak import Q
    ux, us = 2.85, 28.97
    uz = min(o.hood_z(x_, s_) for x_ in (ux - .5, ux + .5) for s_ in (us - .43, us + .06)) - SKIN - .004
    gk = o.G("kaput_led_ucu", coll)
    gk.cyl(Q(ux, us + .06, uz - .35), .35, 1.0, 'w_black', d=o.X, seg=20)                              # 220 uF, makaronlu
    gk.box(Q(ux, us - .24, uz - .27), (1.0, .38, .54), 'w_black')                                       # yanindaki teller, 330 ohm ve 100 nF
    gk.box(Q(ux + .46, us - .37, uz - .05), (.30, .30, .10), 'w_black')                                 # serit pedine giden kisa uc
    demet.soket(gk, 'LED_KAPUT', 'lehim', Q(ux - .5, 28.70, uz - .27), -o.X, o.Z, ciz=False)
    gk.done()
    ax, as_ = min(((x_, s_) for x_ in (ux - .48, ux + .48) for s_ in (us - .41, us + .06)), key=lambda q: o.hood_z(*q))      # kabugun en alcak noktasi: parca oraya degiyor
    moduller.tutucu('y_kaput_led_ucu', 'yapistirma', 'kaput_led_ucu', 'body_hood', (ax, as_, uz), (0, 0, 1), 'silikon yapistirici; makaronlu parcalar kaputla doner', 'tezgah')
    for sg, sd in ((1, 'L'), (-1, 'R')):
        cand = [s_ for s_ in slots if s_['name'] == 'led_gill_' + sd]
        if cand:
            sl = min(cand, key=lambda s_: (sum(s_['quad'], Vector()) / len(s_['quad'])).y)
            A['led_yan_' + sd] = list(sum(sl['quad'], Vector()) / len(sl['quad']) - sl['n'] * (sl['depth'] + .35))
    PN = tt.panel_noktalari(bvh2)
    for ch in ('front', 'rear'):
        tasiyici.panel_kulak(gs[ch], 'carrier_' + ch, PN)
    raw2.free()
    for g_ in gs.values():
        g_.done()
    A['soketler'] = dict(demet._AKTIF[0])
    A['sensor_ped'] = dict(tasiyici.PED)
    A['baglanti'] = moduller.kayit()
    o.anchors_save('isiklar', A)
